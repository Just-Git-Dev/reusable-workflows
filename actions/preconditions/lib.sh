#!/usr/bin/env bash
# shellcheck disable=SC2034
# Shared permission probe (docs/preconditions.md). Sourced by check.sh and, through
# actions/env-up/lib.sh, by env-up's doctor. No `set -e` of its own: the caller's options apply.

# probe_permissions <token> <url> <permission...>
# POSTs {"permissions": [...]} to a testIamPermissions URL (read-only) and prints the permissions
# NOT granted, space separated. Sets TP_HTTP (the HTTP status; empty when curl itself failed) and
# TP_ERR (the reason, on a failure). Returns 0 on a 200 it could read, 1 on any other status or on a
# 200 that is not the expected JSON (bad-answer), 2 when curl failed (no-transport). The body's text
# is never searched for a permission name.
probe_permissions() {
  local tok="$1" url="$2" body resp code
  shift 2
  TP_HTTP=""
  TP_ERR=""
  body="$(printf '%s\n' "$@" | jq -R . | jq -sc '{permissions: .}')"
  resp="$(curl -sS --connect-timeout 10 --max-time 30 -w '\n%{http_code}' -X POST -H "Authorization: Bearer $tok" \
    -H 'Content-Type: application/json' -d "$body" "$url")" || { TP_ERR="curl failed"; return 2; }
  code="${resp##*$'\n'}"
  resp="${resp%$'\n'*}"
  TP_HTTP="$code"
  if [ "$code" != "200" ]; then TP_ERR="HTTP $code: $resp"; return 1; fi
  if ! printf '%s' "$resp" | jq -e 'type == "object" and ((.permissions // []) | type == "array")' >/dev/null 2>&1; then
    TP_ERR="HTTP 200: the answer is not the expected JSON"
    return 1
  fi
  printf '%s\n' "$@" | jq -R . | jq -sr --argjson got "$resp" '. - ($got.permissions // []) | join(" ")'
}
