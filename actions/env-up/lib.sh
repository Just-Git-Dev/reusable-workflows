#!/usr/bin/env bash
# shellcheck disable=SC2034
# Shared helpers for the env-up doctor and verdict scripts (docs/env-up.md "The doctor").
# Sourced, never run. The first failure prints ONE `::error::` line (check id, what was found,
# the fix) and exits 1. A secret value is only ever tested for emptiness, never printed.

PASSED=0
SKIPPED=""
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# The one permission probe, shared with actions/preconditions (the whole repo is checked out at the tag).
# shellcheck source=/dev/null
. "$HERE/../preconditions/lib.sh"

# oneline <text>: collapse to one line, cap the length.
oneline() { printf '%s' "$1" | tr '\n\r' '  ' | cut -c1-400; }

# fail <id> <found> <fix>
fail() {
  echo "::error::$1 $(oneline "$2"). Fix: $3"
  exit 1
}

pass() { PASSED=$((PASSED + 1)); echo "ok   $1"; }
skip() { SKIPPED="${SKIPPED:+$SKIPPED }$1"; echo "skip $1 (no input)"; }

# probe <cmd...>: run it, keep stdout in PROBE_OUT, stderr in PROBE_ERR, status in PROBE_RC.
probe() {
  local o e
  o="$(mktemp)"; e="$(mktemp)"
  PROBE_RC=0
  "$@" >"$o" 2>"$e" || PROBE_RC=$?
  PROBE_OUT="$(cat "$o")"; PROBE_ERR="$(cat "$e")"
  rm -f "$o" "$e"
}

# missing: gcloud says the resource is absent. gcloud run words it "Cannot find service [x]",
# never NOT_FOUND (docs/env-up.md, the paragraph above the B-check table).
missing() { printf '%s' "$PROBE_ERR" | /usr/bin/grep -qiE 'NOT_FOUND|was not found|not found|Cannot find [a-z -]+ \['; }
api_disabled() { printf '%s' "$1" | /usr/bin/grep -qE 'SERVICE_DISABLED|has not been used in project'; }

# cannot_verify <id> <what> <fix>: a failed read that is not "missing" never says "missing".
cannot_verify() { fail "$1" "CANNOT-VERIFY $2: $PROBE_ERR" "$3"; }

# finish <label>: the success line and the skipped checks.
finish() {
  echo "doctor: $PASSED checks passed"
  [ -z "$SKIPPED" ] || echo "doctor: skipped (no input): $SKIPPED"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    { echo "### env-up $1"; echo "$PASSED checks passed"; [ -z "$SKIPPED" ] || echo "skipped (no input): $SKIPPED"; } >> "$GITHUB_STEP_SUMMARY"
  fi
}

# testperms <token> <permission...>: print the permissions NOT granted (testIamPermissions on the project).
# Sets TP_ERR on a non-200 answer. Read-only POST.
testperms() {
  local tok="$1"
  shift
  probe_permissions "$tok" "https://cloudresourcemanager.googleapis.com/v1/projects/${PROJECT_ID}:testIamPermissions" "$@" || return 1
}
