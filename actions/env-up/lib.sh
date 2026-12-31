#!/usr/bin/env bash
# shellcheck disable=SC2034
# Shared helpers for the env-up doctor and verdict scripts (docs/env-up.md "The doctor").
# Sourced, never run. The first failure prints ONE `::error::` line (check id, what was found,
# the fix) and exits 1. A secret value is only ever tested for emptiness, never printed.

PASSED=0
SKIPPED=""
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# oneline <text>: collapse to one line, cap the length.
oneline() { printf '%s' "$1" | tr '\n\r' '  ' | cut -c1-400; }

# fail <id> <found> <fix>
fail() {
  echo "::error::$1 $(oneline "$2"). Fix: $3"
  exit 1
}

pass() { PASSED=$((PASSED + 1)); echo "ok   $1"; }
# skip <id> [reason]: without a reason the reason is `no input`, as it always was. A check skipped for
# another reason (the mode `accounts: project-owned`) is kept apart: finish prints one line per reason.
SKIPPED_WHY=""
skip() {
  if [ -z "${2:-}" ]; then
    SKIPPED="${SKIPPED:+$SKIPPED }$1"
    echo "skip $1 (no input)"
  else
    SKIPPED_WHY="${SKIPPED_WHY:+$SKIPPED_WHY$'\n'}$2|$1"
    echo "skip $1 ($2)"
  fi
}

# probe <cmd...>: run it, keep stdout in PROBE_OUT, stderr in PROBE_ERR, status in PROBE_RC.
PROBE_SA=""
probe() {
  local o e
  o="$(mktemp)"; e="$(mktemp)"
  PROBE_RC=0; PROBE_SA=""
  # no stdin: a caller loops over a list on its stdin, and a CLI that reads it would eat the rest unseen
  "$@" </dev/null >"$o" 2>"$e" || PROBE_RC=$?
  PROBE_OUT="$(cat "$o")"; PROBE_ERR="$(cat "$e")"
  rm -f "$o" "$e"
}

# probe_sa <project> <email> <cmd...>: probe for a read of ONE service account (describe, or its policy). A
# PERMISSION_DENIED is settled by the project's account list (docs/repos-register.md 12.5a): a missing account
# is the helper's exit 4 and nothing else (PROBE_SA, read by `missing`), because the text of a stop can hold "not
# found" too, for example when the list itself fails. Every stop keeps the text to show.
probe_sa() {
  local project="$1" email="$2" o e rc=0
  shift 2
  o="$(mktemp)"; e="$(mktemp)"
  python3 -I "$HERE/../../scripts/repos_wait.py" read-account --project "$project" --email "$email" -- "$@" </dev/null >"$o" 2>"$e" || rc=$?
  PROBE_RC=0
  [ "$rc" -eq 0 ] || PROBE_RC=1
  PROBE_SA=stop
  [ "$rc" -ne 4 ] || PROBE_SA=missing
  PROBE_OUT="$(cat "$o")"; PROBE_ERR="$(cat "$e")"
  rm -f "$o" "$e"
}

# missing: gcloud says the resource is absent. gcloud run words it "Cannot find service [x]",
# never NOT_FOUND (docs/env-up.md, the paragraph above the B-check table).
missing() {
  if [ -n "$PROBE_SA" ]; then [ "$PROBE_SA" = missing ]; return; fi
  printf '%s' "$PROBE_ERR" | /usr/bin/grep -qiE 'NOT_FOUND|was not found|not found|Cannot find [a-z -]+ \['
}
api_disabled() { printf '%s' "$1" | /usr/bin/grep -qE 'SERVICE_DISABLED|has not been used in project'; }

# cannot_verify <id> <what> <fix>: a failed read that is not "missing" never says "missing".
cannot_verify() { fail "$1" "CANNOT-VERIFY $2: $PROBE_ERR" "$3"; }

# finish <label>: the success line and the skipped checks.
finish() {
  echo "doctor: $PASSED checks passed"
  [ -z "$SKIPPED" ] || echo "doctor: skipped (no input): $SKIPPED"
  skipped_for_reasons "doctor: skipped"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    { echo "### env-up $1"; echo "$PASSED checks passed"; [ -z "$SKIPPED" ] || echo "skipped (no input): $SKIPPED"
      skipped_for_reasons "skipped"; } >> "$GITHUB_STEP_SUMMARY"
  fi
}

# skipped_for_reasons <prefix>: one `<prefix> (<reason>): <ids>` line per reason given to `skip`, in first-seen order.
skipped_for_reasons() {
  local reasons r ids line
  [ -n "$SKIPPED_WHY" ] || return 0
  reasons="$(printf '%s\n' "$SKIPPED_WHY" | cut -d'|' -f1 | awk '!seen[$0]++')"
  while IFS= read -r r; do
    ids=""
    while IFS= read -r line; do
      [ "${line%%|*}" = "$r" ] && ids="${ids:+$ids }${line#*|}"
    done <<< "$SKIPPED_WHY"
    echo "$1 ($r): $ids"
  done <<< "$reasons"
}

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

# testperms <token> <permission...>: print the permissions NOT granted (testIamPermissions on the project).
# Sets TP_ERR on a non-200 answer. Read-only POST.
testperms() {
  local tok="$1"
  shift
  probe_permissions "$tok" "https://cloudresourcemanager.googleapis.com/v1/projects/${PROJECT_ID}:testIamPermissions" "$@" || return 1
}
