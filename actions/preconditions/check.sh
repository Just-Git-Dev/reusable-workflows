#!/usr/bin/env bash
# actions/preconditions: ask whether the logged-in identity holds what a workflow's contract lists
# (docs/preconditions.md, docs/workflow-contract.md section 3). Reads PC_WORKFLOW, PC_INPUTS, PC_MODE,
# PC_IDENTITY, PC_ID, PC_CHECK, PC_REASON and PC_CONTRACTS_PATH; writes the outputs result, http and
# results to $GITHUB_OUTPUT. Every text it prints is in the "Messages" table of docs/preconditions.md.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
. "$HERE/lib.sh"

# Strict re-ask for a `missing` answer: 3 re-asks, 20 seconds apart (U3 is unmeasured: an engineering default).
RETRIES=3
RETRY_WAIT=20

die() { echo "::error::preconditions: $*"; exit 1; }
need() { [ -n "${!1:-}" ] || die "$1 is required in mode $PC_MODE"; }

PC_WORKFLOW="${PC_WORKFLOW:-}"; PC_INPUTS="${PC_INPUTS:-}"; PC_MODE="${PC_MODE:-}"
PC_IDENTITY="${PC_IDENTITY:-}"; PC_ID="${PC_ID:-}"; PC_CHECK="${PC_CHECK:-}"; PC_REASON="${PC_REASON:-}"
CONTRACTS="${PC_CONTRACTS_PATH:-}"
[ -n "$CONTRACTS" ] || CONTRACTS="$HERE/contracts.json"
OUT="${GITHUB_OUTPUT:-/dev/null}"

case "$PC_MODE" in
  inputs | requires | one) ;;
  *) die "unknown mode '$PC_MODE' (inputs, requires or one)" ;;
esac
need PC_WORKFLOW
need PC_INPUTS
printf '%s' "$PC_INPUTS" | jq -e 'type == "object"' >/dev/null 2>&1 || die "PC_INPUTS is not a JSON object"
jq -e . "$CONTRACTS" >/dev/null 2>&1 || die "cannot read $CONTRACTS as JSON"
schema="$(jq -r '.schema' "$CONTRACTS")"
[ "$schema" = "1" ] || die "contracts.json schema '$schema' is not supported (this helper reads schema 1)"
W="$(jq -c --arg w "$PC_WORKFLOW" '.workflows[$w] // empty' "$CONTRACTS")"
[ -n "$W" ] || die "unknown workflow '$PC_WORKFLOW' (not in contracts.json)"

DEFAULT="$(jq -r '.default_check // ""' <<<"$W")"
case "$DEFAULT" in
  warn | strict) ;;
  *) die "workflow '$PC_WORKFLOW' has no default_check in contracts.json" ;;
esac
case "$PC_CHECK" in
  "" | warn | strict) ;;
  *) die "check must be empty, warn or strict (got '$PC_CHECK')" ;;
esac
EFF="${PC_CHECK:-$DEFAULT}"
if [ "$EFF" = warn ] && [ "$DEFAULT" = strict ] && [ -z "$PC_REASON" ]; then
  die "precondition_check is warn but the default of '$PC_WORKFLOW' is strict: precondition_check_reason must say why"
fi
RECOVERY="$(jq -r '.recovery_path // false' <<<"$W")"
LABEL="$EFF"
[ "$RECOVERY" != true ] || LABEL=recovery

STOPS=0
ENTRIES='{}'
RESULT=""
HTTP_OUT=""
N=0 C=0 T=0 D=0 S=0 WN=0 M=0 V=0
TOK=""
TMP="$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/preconditions.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

record() { # record <key> <result> <http> <status>
  ENTRIES="$(jq -c --arg k "$1" --arg r "$2" --arg h "$3" --arg s "$4" '. + {($k): {result: $r, http: $h, status: $s}}' <<<"$ENTRIES")"
}

write_outputs() { # write_outputs <examined>
  local results
  results="$(jq -nc --arg mode "$PC_MODE" --argjson e "$ENTRIES" --argjson n "$1" --argjson m "$M" --argjson v "$V" \
    '{mode: $mode, entries: $e, examined: $n, missing: $m, cannot_verify: $v}')"
  { echo "result=$RESULT"; echo "http=$HTTP_OUT"; echo "results=$results"; } >>"$OUT"
}

# ---- mode inputs -------------------------------------------------------------------------------
if [ "$PC_MODE" = inputs ]; then
  names="$(jq -r '.inputs // {} | keys[]' <<<"$W")"
  [ -n "$names" ] || die "the step selects zero entries to check (workflow '$PC_WORKFLOW', mode inputs, identity '$PC_IDENTITY')"
  idents="$(jq -r '[.requires[].identity] | unique[]' <<<"$W")"
  K=0
  N=0
  while IFS= read -r name; do
    N=$((N + 1))
    val="$(jq -r --arg n "$name" --argjson inp "$PC_INPUTS" '$inp[$n] | if . == null then "" elif type == "string" then . else tostring end' <<<'null')"
    rules="$(jq -c --arg n "$name" '.inputs[$n]' <<<"$W")"
    bad=()
    if [ "$(jq -r '.non_empty // false' <<<"$rules")" = true ] && [ -z "$val" ]; then bad+=("must not be empty"); fi
    if jq -e 'has("one_of")' >/dev/null <<<"$rules"; then
      if ! jq -e --arg v "$val" '.one_of | index($v) != null' >/dev/null <<<"$rules"; then
        bad+=("'$val' is not one of $(jq -r '.one_of | join(", ")' <<<"$rules")")
      fi
    fi
    if jq -e 'has("pattern")' >/dev/null <<<"$rules"; then
      pat="$(jq -r '.pattern' <<<"$rules")"
      [[ $val =~ ^($pat)$ ]] || bad+=("'$val' does not match $pat")
    fi
    if [ "${#bad[@]}" -eq 0 ]; then
      record "$name" ok "" checked
      continue
    fi
    K=$((K + 1))
    record "$name" violated "" checked
    is_ident=false
    grep -qxF "$name" <<<"$idents" && is_ident=true
    for what in "${bad[@]}"; do
      if [ "$EFF" = strict ] || { [ "$is_ident" = true ] && [ "$what" = "must not be empty" ]; }; then
        echo "::error::input $name: $what"
        STOPS=1
      else
        echo "::warning::input $name: $what"
      fi
    done
  done <<<"$names"
  echo "preconditions: examined $N inputs with rules ($K violated), mode=$LABEL"
  write_outputs "$N"
  exit "$STOPS"
fi

# ---- modes requires and one ----------------------------------------------------------------------
dup="$(jq -r '[.requires[].id] | group_by(.) | map(select(length > 1)) | (.[0][0] // empty)' <<<"$W")"
[ -z "$dup" ] || die "workflow '$PC_WORKFLOW' lists the id '$dup' more than once"

if [ "$PC_MODE" = requires ]; then
  need PC_IDENTITY
  SELECTED="$(jq -c --arg i "$PC_IDENTITY" '[.requires[] | select(.identity == $i and (.when_state | not) and .on_missing != "report")]' <<<"$W")"
  LEFT="$(jq -r --arg i "$PC_IDENTITY" '[.requires[] | select(.identity == $i and (.when_state or .on_missing == "report")) | .id] | join(" ")' <<<"$W")"
  if [ "$(jq '[.[] | select(.check == "runtime")] | length' <<<"$SELECTED")" -eq 0 ]; then
    die "the step selects zero entries to check (workflow '$PC_WORKFLOW', mode requires, identity '$PC_IDENTITY')"
  fi
  WN="$(wc -w <<<"$LEFT" | tr -d ' ')"
  [ "$WN" -eq 0 ] || echo "::notice::precondition: left to a mode: one step: $LEFT"
else
  need PC_ID
  SELECTED="$(jq -c --arg id "$PC_ID" '[.requires[] | select(.id == $id)]' <<<"$W")"
  [ "$(jq 'length' <<<"$SELECTED")" -gt 0 ] || die "workflow '$PC_WORKFLOW' has no entry with id '$PC_ID'"
fi
N="$(jq 'length' <<<"$SELECTED")"

get_token() {
  [ -z "$TOK" ] || return 0
  TOK="$(gcloud auth print-access-token 2>/dev/null)" || TOK=""
  [ -n "$TOK" ] || die "gcloud holds no access token (is the login step before this one?)"
}

probe_one() { # sets ANS (granted|missing|bad-answer|no-transport) and HTTP
  local rc=0 missing
  probe_permissions "$TOK" "$URL" "$PERM" >"$TMP/missing" || rc=$?
  missing="$(cat "$TMP/missing")"
  HTTP="$TP_HTTP"
  case "$rc" in
    0) if [[ " $missing " == *" $PERM "* ]]; then ANS=missing; else ANS=granted; fi ;;
    1) ANS="bad-answer" ;;
    *) ANS=no-transport; HTTP="" ;;
  esac
}

when_state_of() { # prints true, false, or ERR<TAB>... for an entry
  jq -r --argjson inp "$PC_INPUTS" '
    (.when // {}) | to_entries
    | map(.key as $k | .value as $lit
          | ($lit | if type == "array" then (if length > 0 then (.[0] | type) else "null" end) else type end) as $lt
          | if $inp[$k] == null then {e: "absent", k: $k}
            elif ($inp[$k] | type) != $lt then {e: "type", k: $k, a: ($inp[$k] | type), l: $lt}
            else {m: (if ($lit | type) == "array" then ($lit | any(.[]; . == $inp[$k])) else ($inp[$k] == $lit) end)} end)
    | (map(select(.e)) | .[0]) as $err
    | if $err then ($err | if .e == "absent" then "ERR\tabsent\t\(.k)" else "ERR\ttype\t\(.k)\t\(.a)\t\(.l)" end)
      else (if all(.[]; .m) then "true" else "false" end) end' <<<"$1"
}

process_entry() { # process_entry <entry json>
  local e="$1" id perm res _ ptype check onmiss guard sel purl
  IFS=$'\t' read -r id perm res _ ptype check onmiss guard < <(jq -r '[.id, .permission, .resource, .identity, (.type // "-"), .check, .on_missing, (.guards_destructive | tostring)] | @tsv' <<<"$e")
  [ "$ptype" != "-" ] || ptype=""
  sel="$(when_state_of "$e")"
  case "$sel" in
    ERR*absent*) die "entry '$id' of '$PC_WORKFLOW' has a when on input '$(cut -f3 <<<"$sel")', which the caller's inputs do not hold" ;;
    ERR*) die "entry '$id' of '$PC_WORKFLOW': input '$(cut -f3 <<<"$sel")' is $(cut -f4 <<<"$sel") where the when literal is $(cut -f5 <<<"$sel")" ;;
    false)
      S=$((S + 1))
      echo "::notice::precondition $id: skipped, its when is false"
      record "$id" skipped "" skipped
      RESULT=skipped
      HTTP_OUT=""
      return 0
      ;;
  esac
  if [ "$check" = declared ]; then
    D=$((D + 1))
    echo "::notice::precondition $id: declared, not probed ($perm on $res)"
    record "$id" "" "" declared
    return 0
  fi
  # the resource, with {x} filled from the inputs
  local miss
  miss="$(jq -r --argjson inp "$PC_INPUTS" '[.resource | match("\\{([^{}]*)\\}"; "g").captures[0].string | select($inp[.] == null)] | .[0] // empty' <<<"$e")"
  [ -z "$miss" ] || die "entry '$id' of '$PC_WORKFLOW': the resource names input '$miss', which the caller's inputs do not hold"
  res="$(jq -r --argjson inp "$PC_INPUTS" '. as $e | reduce ([.resource | match("\\{([^{}]*)\\}"; "g").captures[0].string] | unique[]) as $k ($e.resource; gsub("\\{" + $k + "\\}"; ($inp[$k] | tostring)))' <<<"$e")"
  purl="$(jq -r --arg t "$ptype" '.probe_types[$t].probe_url // empty' "$CONTRACTS")"
  [ -n "$ptype" ] && [ -n "$purl" ] || die "entry '$id' of '$PC_WORKFLOW' has no type listed in probe_types"
  local pstatus
  pstatus="$(jq -r --arg t "$ptype" '.probe_types[$t].status' "$CONTRACTS")"
  # a literal split-and-join: neither bash's `&` replacement rule (5.2) nor quote handling (3.2) applies
  URL="$(jq -nr --arg u "$purl" --arg r "$res" '$u | split("{resource}") | join($r)')"
  PERM="$perm"
  get_token
  probe_one
  if [ "$pstatus" = trial ]; then
    T=$((T + 1))
    local got="-"
    [ "$ANS" != granted ] || got="$PERM"
    echo "::notice::precondition-trial: id=$id type=$ptype http=${HTTP:--} asked=1 granted=$got"
    record "$id" "$ANS" "$HTTP" trial
    RESULT="$ANS"; HTTP_OUT="$HTTP"
    return 0
  fi
  C=$((C + 1))
  if [ "$onmiss" != report ] && [ "$EFF" = strict ] && [ "$RECOVERY" != true ] && [ "$ANS" = missing ]; then
    local i missing_http="$HTTP"
    for ((i = 0; i < RETRIES; i++)); do
      sleep "$RETRY_WAIT"
      probe_one
      # only a granted answer replaces the proven missing; a flake on a re-ask never does
      [ "$ANS" != granted ] || break
      ANS=missing
      HTTP="$missing_http"
    done
  fi
  record "$id" "$ANS" "$HTTP" checked
  RESULT="$ANS"; HTTP_OUT="$HTTP"
  if [ "$onmiss" = report ]; then
    echo "::notice::precondition $id: result=$ANS http=${HTTP:--}"
    return 0
  fi
  [ "$HTTP" != 404 ] || echo "::warning::precondition $id: the resource does not exist (http=404): $res"
  [ "$ANS" != granted ] || return 0
  local why="($ANS, http=${HTTP:--})"
  local isguard=false
  [ "$guard" != true ] || isguard=true
  if [ "$ANS" = missing ]; then M=$((M + 1)); else V=$((V + 1)); fi
  if [ "$RECOVERY" = true ]; then
    if [ "$ANS" = missing ]; then echo "::warning::precondition $id: $PERM is not granted on $res"
    else echo "::warning::precondition $id: CANNOT-VERIFY $PERM on $res $why"; fi
    return 0
  fi
  local stop_missing="::error::precondition $id: $PERM is not granted on $res; nothing was changed"
  local stop_unver="::error::precondition $id: could not verify $PERM on $res $why; nothing was changed"
  local degraded="::warning::precondition $id: degraded: $PERM is not granted on $res; the workflow goes on in its degraded form"
  local degraded_unver="::warning::precondition $id: CANNOT-VERIFY $PERM on $res $why; treated as missing, degraded: the workflow goes on in its degraded form"
  if [ "$isguard" = true ] && [ "$onmiss" = fail ]; then
    if [ "$ANS" = missing ]; then echo "$stop_missing"; else echo "$stop_unver"; fi
    STOPS=1
  elif [ "$isguard" = true ]; then # degrade
    case "$ANS" in
      missing) echo "$degraded" ;;
      bad-answer) echo "$degraded_unver" ;;
      *) echo "$stop_unver"; STOPS=1 ;;
    esac
  elif [ "$onmiss" = degrade ]; then
    if [ "$ANS" = missing ]; then echo "$degraded"; else echo "$degraded_unver"; fi
  else # plain, fail
    case "$ANS" in
      missing)
        if [ "$EFF" = strict ]; then echo "$stop_missing"; STOPS=1; else echo "::warning::precondition $id: $PERM is not granted on $res"; fi
        ;;
      *) echo "::warning::precondition $id: CANNOT-VERIFY $PERM on $res $why" ;;
    esac
  fi
}

while IFS= read -r entry; do
  process_entry "$entry"
done < <(jq -c '.[]' <<<"$SELECTED")

echo "preconditions: examined $N entries ($C checked, $T trial, $D declared only, $S skipped by when), $WN left to a mode: one step, $M missing, $V cannot-verify, mode=$LABEL"
if [ "$PC_MODE" != one ]; then RESULT=""; HTTP_OUT=""; fi
write_outputs "$N"
exit "$STOPS"
