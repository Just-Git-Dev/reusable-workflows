#!/usr/bin/env bash
# Delete the second login's credentials file. The auth action's own clean-up removes only the file it
# exported, and the second login exports none, so this one is ours to remove (always(), on failure too).
# Env-only inputs (never interpolated): see the step's env: in action.yml.
# The key pair workflow carries this body inline, byte for byte (tests/run_two_logins_tests.py).
set -eo pipefail

[ -n "${RUN_CREDENTIALS_FILE:-}" ] || exit 0
case "${RUN_CREDENTIALS_FILE##*/}" in
  gha-creds-*.json) ;;
  *)
    echo "::warning::not removing '${RUN_CREDENTIALS_FILE##*/}': it is not a gha-creds-*.json file."
    exit 0 ;;
esac
rm -f -- "$RUN_CREDENTIALS_FILE"
echo "Removed the run_service_account credentials file."
