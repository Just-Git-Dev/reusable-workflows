#!/usr/bin/env bash
# Refuse unless this runs in the repo-admin Environment on main. Env-only inputs.
# Spec: docs/cloud-run-domain-mapping.md (Inputs, `environment`).
set -eo pipefail

[ "$ENVIRONMENT" = "repo-admin" ] || { echo "::error::environment is '${ENVIRONMENT}', this workflow runs only in repo-admin"; exit 1; }
[ "$REF" = "refs/heads/main" ] || { echo "::error::ref is '${REF}'; this workflow runs only on refs/heads/main"; exit 1; }
echo "Guard ok: repo-admin on main."
