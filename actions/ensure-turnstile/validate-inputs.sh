#!/usr/bin/env bash
# Refuse malformed inputs and empty sources before any token is minted or any call is made.
# Env-only inputs (never interpolated): see the step's env: in the workflow.
# Page: docs/ensure-turnstile.md.
set -eo pipefail

bad=0
fail() { echo "::error::$1"; bad=1; }

for v in ENV_NAME WIDGET_NAME DOMAINS WIDGET_MODE SECRET_REPO SECRET_NAME SITEKEY_REPO SITEKEY_VAR ACCOUNT_ID; do
  [ -n "${!v}" ] || fail "input for ${v} is empty"
done
[ -n "$CF_TURNSTILE_TOKEN" ] || fail "secret cf_turnstile_token is empty: the access side has not written it to the calling repo"
[[ "$ENV_NAME" =~ ^[a-z][a-z0-9-]{0,29}$ ]] || fail "env must match ^[a-z][a-z0-9-]{0,29}$"
[[ "$SECRET_REPO" =~ ^[A-Za-z0-9._-]+$ && "$SITEKEY_REPO" =~ ^[A-Za-z0-9._-]+$ ]] \
  || fail "secret_repo and sitekey_repo must be bare repo names in the caller's org"
for v in DRY_RUN ROTATE; do
  [[ "${!v}" == "true" || "${!v}" == "false" ]] || fail "${v} must be true or false"
done
exit "$bad"
