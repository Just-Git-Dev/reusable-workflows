#!/usr/bin/env bash
# Refuse an unknown payload_source (a typo must not silently read a different secret).
# Env-only inputs (never interpolated): see the step's env: in action.yml.
# Step body moved verbatim from the v4.0.0 reusable workflow; docs/sync-bundle-key-action.md.
set -eo pipefail

case "$PAYLOAD_SOURCE" in
  caller|environment) ;;
  *) echo "::error::payload_source must be 'caller' or 'environment' (got '${PAYLOAD_SOURCE}')." >&2; exit 1 ;;
esac

# secret_name_prefix (v8.2.0): empty = off. GitHub stores secret names in upper case, and a name
# starting GITHUB_ is reserved. docs/sync-bundle-key.md "Prefixed secret names".
if [ -n "${SECRET_NAME_PREFIX:-}" ]; then
  if ! [[ "$SECRET_NAME_PREFIX" =~ ^[A-Z][A-Z0-9_]*_$ ]] || [[ "$SECRET_NAME_PREFIX" == GITHUB_* ]]; then
    echo "::error::secret_name_prefix must be upper-case letters, digits and underscores, and end in an underscore (got '${SECRET_NAME_PREFIX}')." >&2
    exit 1
  fi
  if [ "$PAYLOAD_SOURCE" != "environment" ]; then
    echo "::error::secret_name_prefix needs payload_source: environment." >&2
    exit 1
  fi
fi
