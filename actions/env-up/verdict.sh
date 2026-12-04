#!/usr/bin/env bash
# env-up verdict (environment repo-admin; WIF as SA): checks V1-V4 of docs/env-up.md.
# Read-only post-check: fails on the first gap, with its fix.
set -eo pipefail
# shellcheck source=/dev/null
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

: "${REGISTER:=repos.yaml}"
P="$PROJECT_ID"
DOM="iam.gserviceaccount.com"
SERVICES="$(python3 "$HERE/register_facts.py" services "$REGISTER")"

while read -r d R env_secret _; do
  [ -n "$d" ] || continue
  # V1: the deployer exists
  probe gcloud iam service-accounts describe "${d}-deployer@${P}.${DOM}" --project "$P"
  if [ "$PROBE_RC" -ne 0 ]; then
    missing && fail V1 "\`${d}-deployer\` does not exist in $P" "F6 did not create it: read the f6 job log"
    cannot_verify V1 "${d}-deployer in $P" "read the f6 job log"
  fi
  # V2: the deployed_by line is live
  probe gcloud iam service-accounts get-iam-policy "${d}-run@${P}.${DOM}" --project "$P" --format=json
  [ "$PROBE_RC" -eq 0 ] || cannot_verify V2 "the policy of ${d}-run" "access-provisioning repo: re-run its Provision for \`$P\`, then re-run env-up"
  printf '%s' "$PROBE_OUT" | jq -e --arg m "serviceAccount:${d}-deployer@${P}.${DOM}" \
    'any(.bindings[]?; .role == "roles/iam.serviceAccountUser" and ((.members // []) | index($m)))' > /dev/null \
    || fail V2 "\`${d}-deployer\` may not act as \`${d}-run\` (no deployed_by line)" "access-provisioning repo: re-run its Provision for \`$P\` now that F6 created \`${d}-deployer\`, then re-run env-up"
  # V3: the service exists
  probe gcloud run services describe "$d" --region "$R" --project "$P"
  if [ "$PROBE_RC" -ne 0 ]; then
    missing && fail V3 "service \`$d\` does not exist in $P" "F7 has not created \`$d\` yet: re-run env-up after the fix above"
    cannot_verify V3 "service $d in $P" "read the f7 job log"
  fi
  # V4: the <d>-env secret exists (env_secret: true only)
  if [ "$env_secret" = 1 ]; then
    probe gcloud secrets describe "${d}-env" --project "$P"
    if [ "$PROBE_RC" -ne 0 ]; then
      missing && fail V4 "secret \`${d}-env\` does not exist in $P" "F8 did not create it: read the f8 job log"
      cannot_verify V4 "${d}-env in $P" "read the f8 job log"
    fi
  fi
done <<< "$SERVICES"

echo "verdict: every deployer, deployed_by line, service and secret is present in $P"
NEXT="Next (the runbook): the owner's hand steps (the sign-in client, whose id goes into Environment \`${ENV_NAME:-<env>}\` as a variable; third-party secret values into Environment \`${ENV_NAME:-<env>}\`), then the app's sync, provision and deploy."
echo "$NEXT"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  { echo "### env-up verdict"; echo "all present in $P"; echo; echo "$NEXT"; } >> "$GITHUB_STEP_SUMMARY"
fi
