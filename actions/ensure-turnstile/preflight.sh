#!/usr/bin/env bash
# T3 + T2 preflight, run before any Cloudflare call, with a read-capable App token (also on a dry run).
#   T3: Environment ENV_NAME must exist on both repos; this workflow never creates one (F9 does).
#   T2: no repo-level or org-level secret/variable of the same name may exist, because a job in
#       the Environment that lacks the name would silently read that value instead.
# Env-only inputs (never interpolated): see the step's env: in the workflow.
# Page: docs/ensure-turnstile.md.
set -eo pipefail

errf="$(mktemp)"
trap 'rm -f "$errf"' EXIT

for repo in "$SECRET_REPO" "$SITEKEY_REPO"; do
  if ! gh api "repos/${ORG}/${repo}/environments/${ENV_NAME}" >/dev/null 2>"$errf"; then
    if /usr/bin/grep -qiE '404|not found' "$errf"; then
      echo "::error::Environment '${ENV_NAME}' does not exist on ${ORG}/${repo}; this workflow never creates one: run repos-environments (F9) first"
    else
      echo "::error::cannot read Environment '${ENV_NAME}' on ${ORG}/${repo}: $(head -c 300 "$errf")"
    fi
    exit 1
  fi
done

# names <repo> <endpoint> <jq-key>: the names the endpoint lists for that repo.
names() {
  gh api --paginate "repos/${ORG}/$1/actions/$2" 2>"$errf" | jq -r ".$3[]?.name"
}

examined=0
# check_name <repo> <wanted-name> <secrets|variables>: refuse when a repo- or org-level one exists.
check_name() {
  local repo="$1" want="$2" kind="$3" prefix label list
  for prefix in "" "organization-"; do
    list="$(names "$repo" "${prefix}${kind}" "$kind")" \
      || { echo "::error::cannot list ${prefix}${kind} of ${ORG}/${repo}: $(head -c 300 "$errf")"; exit 1; }
    examined=$((examined + 1))
    if printf '%s\n' "$list" | /usr/bin/grep -qxF -- "$want"; then
      label="repo-level"
      [ -z "$prefix" ] || label="organization-level"
      echo "::error::a ${label} ${kind%s} '${want}' is visible to ${ORG}/${repo}; a job in '${ENV_NAME}' that lacks it would read that value: choose a name used only in Environments"
      exit 1
    fi
  done
}
check_name "$SECRET_REPO" "$SECRET_NAME" secrets
check_name "$SITEKEY_REPO" "$SITEKEY_VAR" variables
echo "preflight ok: 2 Environments exist, ${examined} listings show no repo-level or org-level fallback"
