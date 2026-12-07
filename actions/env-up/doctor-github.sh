#!/usr/bin/env bash
# env-up doctor, job `doctor-github` (no environment): checks A1-A5b of docs/env-up.md.
# Read-only. Inputs arrive through the step's env: (never interpolated into the script).
set -eo pipefail
# shellcheck source=/dev/null
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

: "${REGISTER:=repos.yaml}"
: "${REPOS_SRC:=.repos-src}"

# A1: run is on main
[ "$GITHUB_REF" = "refs/heads/main" ] \
  || fail A1 "the run is on '$GITHUB_REF'" "dispatch env-up from \`main\`: the \`repo-admin\` identity admits only \`main\`"
pass A1

# A2: inputs well-formed
bad() { fail A2 "input \`$1\` is malformed" "fix input \`$1\` in the caller: $2"; }
[[ "$ENV_NAME" =~ ^[a-z][a-z0-9-]{0,29}$ ]] || bad env "must match ^[a-z][a-z0-9-]{0,29}\$"
case "$ENV_NAME" in repo-admin | release) bad env "\`repo-admin\` and \`release\` are refused" ;; esac
[ "${CALLER_ENV:-repo-admin}" = "repo-admin" ] || bad environment "must be \`repo-admin\`"
[[ "$PROJECT_NUMBER" =~ ^[0-9]+$ ]] || bad project_number "digits only"
[[ "$POOL" =~ ^[a-z0-9-]{4,32}$ ]] || bad pool "must match ^[a-z0-9-]{4,32}\$"
if [ -n "${DOMAIN_MAPPINGS:-}" ]; then
  while IFS= read -r line; do
    case "$line" in '' | \#*) continue ;; esac
    # shellcheck disable=SC2086
    set -- $line
    [ "$#" -eq 3 ] || bad domain_mappings "each line is exactly '<domain> <service> <region>' (found: $line)"
  done <<< "$DOMAIN_MAPPINGS"
  [ -n "${DM_SA:-}" ] || bad domain_mapper_service_account "must be set when domain_mappings is"
else
  [ -z "${DM_SA:-}" ] || bad domain_mapper_service_account "must be set exactly when domain_mappings is"
fi
if [ -n "${TS_NAME:-}" ]; then
  for pair in "turnstile_domains:${TS_DOMAINS:-}" "turnstile_secret_repo:${TS_SECRET_REPO:-}" \
    "turnstile_sitekey_repo:${TS_SITEKEY_REPO:-}" "turnstile_sitekey_variable:${TS_SITEKEY_VAR:-}" \
    "cloudflare_account_id:${TS_ACCOUNT:-}"; do
    [ -n "${pair#*:}" ] || bad "${pair%%:*}" "must be set when turnstile_widget_name is"
  done
fi
if [ -n "${CLIENT_ID:-}" ] && [ -n "${CRED_GITHUB_TOKEN:-}" ]; then
  bad client_id "exactly one credential mode: client_id with app_key, or github-token, not both"
fi
if [ -z "${CLIENT_ID:-}" ] && [ -z "${CRED_GITHUB_TOKEN:-}" ]; then
  bad client_id "one credential mode is required: client_id with app_key, or github-token"
fi
pass A2

# A3: Environment repo-admin on the root repo, exactly one policy: main (branch)
# shellcheck disable=SC2016
A3_FIX='run the two `gh api` commands of repos-register.md section 9 (owner, once per project repo; then add `RELEASE_APP_KEY` to it)'
probe gh api "repos/${GITHUB_REPOSITORY}/environments/repo-admin"
if [ "$PROBE_RC" -ne 0 ]; then
  if printf '%s' "$PROBE_ERR" | /usr/bin/grep -q 'HTTP 404'; then
    fail A3 "Environment \`repo-admin\` does not exist on ${GITHUB_REPOSITORY}" "$A3_FIX"
  fi
  cannot_verify A3 "Environment repo-admin on ${GITHUB_REPOSITORY}" "$A3_FIX"
fi
probe gh api "repos/${GITHUB_REPOSITORY}/environments/repo-admin/deployment-branch-policies" \
  --jq '[.branch_policies[] | "\(.name):\(.type)"]'
[ "$PROBE_RC" -eq 0 ] || cannot_verify A3 "the deployment policies of repo-admin" "$A3_FIX"
policies="$(printf '%s' "$PROBE_OUT" | jq -c . 2>/dev/null || true)"
[ "$policies" = '["main:branch"]' ] \
  || fail A3 "Environment \`repo-admin\` has policies ${policies:-unreadable}, exactly [\"main:branch\"] is required" "$A3_FIX"
pass A3

# The deploy register (F5-F8, A5b): deploy_register_path, else register_path (D3).
DEPLOY_REGISTER="${DEPLOY_REGISTER:-$REGISTER}"

# A4: the register(s) exist and are valid (F1's checker, at this workflow's stamped version)
a4() {
  local fix="fix \`$1\` in the calling repo (F1 output follows)"
  [ -f "$1" ] || fail A4 "\`$1\` does not exist" "$fix"
  probe python3 "$REPOS_SRC/scripts/repos_plan.py" --feature register --register "$1"
  [ "$PROBE_RC" -eq 0 ] || fail A4 "the register \`$1\` is invalid" "$fix $(oneline "$PROBE_OUT $PROBE_ERR")"
}
a4 "$REGISTER"
[ "$DEPLOY_REGISTER" = "$REGISTER" ] || a4 "$DEPLOY_REGISTER"
pass A4

# A5a (environment register: F9, Turnstile) and A5b (deploy register: F5-F8); A5a is judged first
if found="$(python3 "$HERE/register_facts.py" a5 "$REGISTER" "$DEPLOY_REGISTER" "$ENV_NAME" "${TS_NAME:+${TS_SECRET_REPO:-}}" "${TS_NAME:+${TS_SITEKEY_REPO:-}}")"; then
  pass A5a
  pass A5b
else
  case "$found" in
    A5a\ *) fail A5a "the environment register \`${REGISTER}\` would make F9 a no-op or the chain fail late" "${found#A5a }" ;;
    A5b\ *) pass A5a; fail A5b "the deploy register \`${DEPLOY_REGISTER}\` would make F5-F8 a no-op" "${found#A5b }" ;;
    *) fail A5a "CANNOT-VERIFY the registers (register_facts.py a5 failed)" "$(oneline "$found")" ;;
  esac
fi

finish doctor-github
