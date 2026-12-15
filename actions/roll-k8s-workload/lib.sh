# shellcheck shell=bash
# shellcheck disable=SC2034 # the variables are read by the scripts that source this file
# actions/roll-k8s-workload: what validate.sh, roll-kubectl.sh and roll-helm.sh share (docs/roll-k8s-workload.md).
# Sourced, never run. It holds the clock, the time budget, the rule for printing Kubernetes text, the
# failure diagnostics and `finish`, which writes the outputs before every exit. It contains no command
# that changes a cluster.

OUT_FILE="${GITHUB_OUTPUT:-/dev/null}"
SUMMARY_FILE="${GITHUB_STEP_SUMMARY:-/dev/null}"
ERRF="" OUTF=""
KCONN=()          # kubectl connection flags (the Helm path fills it from helm_extra_args)
CAP_OUT="" CAP_ERR="" CAP_RC=0
BUDGET=0 BUDGET_KNOWN=0

# What finish writes. image, previous_image, image_digest and revision are set by the scripts.
R_STATE="" R_VERIFIED="false" R_IMAGE="" R_PREV="" R_DIGEST="" R_REVISION="" R_WAITED=0

# The clock. Only `date +%s` and `sleep` are used, so the tests can fake both.
now() { date +%s; }

TMPS=() TMPF=""   # temp files made by mk_tmp; finish removes them

init_lib() {
  ERRF="$(mktemp)"
  OUTF="$(mktemp)"
}

# mk_tmp: TMPF is a new temp file that finish removes. Call it in the main shell, never in $( ).
mk_tmp() {
  TMPF="$(mktemp)"
  TMPS+=("$TMPF")
}

# cap_done <rc>: loads the files a change command wrote into CAP_OUT, CAP_ERR and CAP_RC. The change
# commands are written out in full in the scripts (not through `capture`) so that each one is
# found where it stands.
cap_done() {
  CAP_RC="$1"
  CAP_OUT="$(cat "$OUTF" 2>/dev/null || true)"
  CAP_ERR="$(cat "$ERRF" 2>/dev/null || true)"
}

# ---- text that may be printed -------------------------------------------------------------------

# clean: one line, no control characters, and nothing that can start a workflow command.
clean() {
  printf '%s' "$*" | tr '\n\r\t' '   ' | tr -d '\000-\010\013\014\016-\037\177' |
    sed -e 's/::/: :/g' -e 's/##\[/# #[/g'
}

# clip <text> [max]: clean, then cut to max characters (default 300).
clip() {
  local t
  t="$(clean "$1")"
  printf '%s' "${t:0:${2:-300}}"
}

# oneline: a value for $GITHUB_OUTPUT or the summary. A newline in it could add an output.
oneline() { printf '%s' "$*" | tr '\n\r' '  ' | tr -d '\000-\010\013\014\016-\037\177'; }

say() { printf '%s\n' "$(clean "$*")"; }

# say_cmd_err <command> <stderr text>: one line "<command>: <last line of the text>". Nothing for empty text.
say_cmd_err() {
  local l
  l="$(last_line "${2:-}")"
  if [ -n "$l" ]; then say "$1: $l"; fi
  return 0
}
warn() { printf '::warning::%s\n' "$(clean "$*")"; }
notice() { printf '::notice::%s\n' "$(clean "$*")"; }

# safe_message <source> <reason> <message>: the one rule for Kubernetes text. The reason is always
# printed; the message only when the reason is on the list of its source.
safe_message() {
  local src="$1" reason="$2" msg="$3" list="" show=0
  case "$src" in
    events) list=" FailedScheduling Pulling Pulled ErrImagePull ImagePullBackOff BackOff Killing OOMKilling FailedMount ScalingReplicaSet ProgressDeadlineExceeded " ;;
    waiting) list=" ContainerCreating PodInitializing ErrImagePull ImagePullBackOff ErrImageNeverPull InvalidImageName CrashLoopBackOff CreateContainerConfigError " ;;
    conditions) list=" MinimumReplicasAvailable MinimumReplicasUnavailable NewReplicaSetAvailable NewReplicaSetCreated FoundNewReplicaSet ReplicaSetUpdated ProgressDeadlineExceeded DeploymentPaused DeploymentResumed " ;;
  esac
  case "$list" in *" $reason "*) show=1 ;; esac
  # The kubelet uses the reason Failed for any container that could not start, with the runtime's
  # own error text as the message: only a pull failure is safe to print.
  if [ "$src" = events ] && [ "$reason" = Failed ]; then
    case "$msg" in "Failed to pull image"*) show=1 ;; esac
  fi
  if [ "$show" -eq 1 ] && [ -n "$msg" ]; then
    printf '%s: %s' "$(clip "$reason" 63)" "$(clip "$msg" 300)"
  elif [ "$show" -eq 1 ]; then
    clip "$reason" 63
  else
    printf '%s: message withheld; read it in the cluster' "$(clip "$reason" 63)"
  fi
}

# capture <command...>: CAP_OUT is its stdout, CAP_ERR its stderr, CAP_RC its status. Never ends the script.
capture() {
  local rc=0
  CAP_OUT="$("$@" 2>"$ERRF")" || rc=$?
  CAP_ERR="$(cat "$ERRF" 2>/dev/null || true)"
  CAP_RC=$rc
}

# last_line <text>: the last non-empty line, cleaned and cut.
last_line() {
  local l
  l="$(printf '%s\n' "$1" | sed -e '/^[[:space:]]*$/d' | tail -n 1)"
  clip "$l" 300
}

# ---- the time budget ----------------------------------------------------------------------------

# compute_budget: BUDGET = job_timeout_minutes * 60 - (now - started_at) - 60, read fresh each time.
# When either number is missing the budget is unknown: BUDGET_KNOWN=0 and nothing is cut.
compute_budget() {
  local jtm="${JOB_TIMEOUT_MINUTES:-}" st="${STARTED_AT:-}"
  if [[ "$jtm" =~ ^[0-9]+$ && "$st" =~ ^[0-9]+$ ]]; then
    BUDGET_KNOWN=1
    BUDGET=$((10#$jtm * 60 - ($(now) - 10#$st) - 60))
  else
    BUDGET_KNOWN=0
    BUDGET=86400
  fi
}

# ---- inputs -------------------------------------------------------------------------------------

# whole_number <text>: succeeds for 0 or more, as plain digits (at most 9, so arithmetic cannot overflow).
whole_number() { [[ "$1" =~ ^[0-9]{1,9}$ ]]; }

# rollout_seconds: ROLLOUT = rollout_timeout_seconds as a number (leading zeros are not octal).
rollout_seconds() {
  local v="${ROLLOUT_TIMEOUT_SECONDS:-300}"
  whole_number "$v" || finish refused false "rollout_timeout_seconds must be a whole number of 0 or more, got: $(clip "$v" 40). Nothing was changed."
  ROLLOUT=$((10#$v))
}

# ---- diagnostics --------------------------------------------------------------------------------

# rows <jq program> <json>: the program must print one line per row, fields joined by "|", with no
# newline, tab or "|" inside a field (the jq helper `flat` below does that).
FLAT='def flat: (if . == null then "" else tostring end) | gsub("[\\n\\r\\t|]"; " ");'

# diag_deployment <Deployment JSON>: counts and conditions. Condition messages go through safe_message.
diag_deployment() {
  local json="$1" type status reason msg
  jq -e . >/dev/null 2>&1 <<<"$json" || return 0
  say "Deployment ${NS}/${SVC}: $(jq -r '"wanted \(.spec.replicas // 0), replicas \(.status.replicas // 0), updated \(.status.updatedReplicas // 0), ready \(.status.readyReplicas // 0), available \(.status.availableReplicas // 0)"' <<<"$json")"
  while IFS='|' read -r type status reason msg; do
    [ -n "$type" ] || continue
    say "  condition ${type}=${status} $(safe_message conditions "$reason" "$msg")"
  done < <(jq -r "$FLAT"' .status.conditions[]? | [(.type|flat), (.status|flat), (.reason|flat), (.message|flat)] | join("|")' <<<"$json" 2>/dev/null || true)
}

# diagnose <label selector> [Deployment JSON]: what a failed rollout printed, best effort. A refused read only
# shortens it. Never `kubectl describe`, never the pod spec, never a termination message.
diagnose() {
  local sel="$1" dep="${2:-}" rs='{}' pods='{}' ev='{}' names kind a b c d e f g msg pf rf
  say "Diagnostics for ${NS}/${SVC} (best effort; a refused read only shortens this):"
  [ -z "$dep" ] || diag_deployment "$dep"
  if [ -n "$sel" ]; then
    capture kubectl ${KCONN[@]+"${KCONN[@]}"} --namespace "$NS" get replicasets --selector "$sel" -o json
    [ "$CAP_RC" -ne 0 ] || rs="$CAP_OUT"
    capture kubectl ${KCONN[@]+"${KCONN[@]}"} --namespace "$NS" get pods --selector "$sel" -o json
    [ "$CAP_RC" -ne 0 ] || pods="$CAP_OUT"
  fi
  jq -e . >/dev/null 2>&1 <<<"$rs" || rs='{}'
  jq -e . >/dev/null 2>&1 <<<"$pods" || pods='{}'
  while IFS='|' read -r kind a b; do
    [ -n "$kind" ] || continue
    say "  replicaset ${a}: ${b}"
  done < <(jq -r "$FLAT"' .items[]? | ["R", (.metadata.name|flat), "replicas \(.status.replicas // 0), ready \(.status.readyReplicas // 0)"] | join("|")' <<<"$rs" 2>/dev/null || true)
  while IFS='|' read -r kind a b c d e f g msg; do
    case "$kind" in
      P) say "  pod ${a}: phase ${b}" ;;
      C) say "  pod ${a} container ${b}: ready=${c} restarts=${d} waiting=$(safe_message waiting "$e" "$msg") terminated=${f:-none} last=${g:-none}" ;;
    esac
  done < <(jq -r "$FLAT"' .items[]? | . as $p
      | (["P", ($p.metadata.name|flat), ($p.status.phase|flat), "", "", "", "", "", ""] | join("|")),
        (( ($p.status.initContainerStatuses // []) + ($p.status.containerStatuses // []) )[]
          | ["C", ($p.metadata.name|flat), (.name|flat), (.ready|flat), (.restartCount|flat),
             ((.state.waiting // {}).reason|flat),
             (((.state.terminated // {}) | if .reason then "\(.reason)/\(.exitCode)" else "" end)|flat),
             (((.lastState.terminated // {}) | if .reason then "\(.reason)/\(.exitCode)" else "" end)|flat),
             ((.state.waiting // {}).message|flat)] | join("|"))' <<<"$pods" 2>/dev/null || true)
  # The last 30 events of the Deployment, its ReplicaSets and its pods.
  capture kubectl ${KCONN[@]+"${KCONN[@]}"} --namespace "$NS" get events --sort-by=.lastTimestamp -o json
  [ "$CAP_RC" -ne 0 ] || ev="$CAP_OUT"
  jq -e . >/dev/null 2>&1 <<<"$ev" || ev='{}'
  # The JSON goes to jq through files: one argument cannot be longer than 128 KiB on Linux.
  mk_tmp
  pf="$TMPF"
  printf '%s' "$pods" >"$pf"
  mk_tmp
  rf="$TMPF"
  printf '%s' "$rs" >"$rf"
  names="$(jq -nc --slurpfile p "$pf" --slurpfile r "$rf" --arg d "$SVC" \
    '[$p[0].items[]?.metadata.name] + [$r[0].items[]?.metadata.name] + [$d]' 2>/dev/null || echo '[]')"
  while IFS='|' read -r a b c d msg; do
    [ -n "$b" ] || continue
    say "  event ${a} ${b} ${d} $(safe_message events "$c" "$msg")"
  done < <(jq -r --argjson names "$names" "$FLAT"'
      [.items[]? | select(.involvedObject.name as $n | $names | index($n))]
      | sort_by(.lastTimestamp // .eventTime // "") | .[-30:][]
      | [(.lastTimestamp // .eventTime | flat), (.type|flat), (.reason|flat),
         ("\(.involvedObject.kind // "")/\(.involvedObject.name // "")" | flat), (.message|flat)] | join("|")' <<<"$ev" 2>/dev/null || true)
}

# ---- the ending ---------------------------------------------------------------------------------

# finish <state> <verified> [message]: writes the outputs and the step summary, prints the one closing
# ::error:: line of a red run, and exits. Called on every way out, so the outputs always exist.
finish() {
  local state="$1" verified="$2" msg="${3:-}" rc=1 workload
  R_STATE="$state"
  R_VERIFIED="$verified"
  case "$state" in
    rolled-out | unchanged | no-replicas | cron-updated | not-waited | dry-run) rc=0 ;;
  esac
  {
    printf 'state=%s\n' "$(oneline "$R_STATE")"
    printf 'verified=%s\n' "$(oneline "$R_VERIFIED")"
    printf 'image=%s\n' "$(oneline "$R_IMAGE")"
    printf 'previous_image=%s\n' "$(oneline "$R_PREV")"
    printf 'image_digest=%s\n' "$(oneline "$R_DIGEST")"
    printf 'revision=%s\n' "$(oneline "$R_REVISION")"
    printf 'waited_seconds=%s\n' "$(oneline "$R_WAITED")"
  } >>"$OUT_FILE"
  {
    printf '### Rollout\n\n'
    printf -- '- state: %s\n' "$(oneline "$R_STATE")"
    printf -- '- verified: %s\n' "$(oneline "$R_VERIFIED")"
    printf -- '- image: %s\n' "$(oneline "$R_IMAGE")"
    printf -- '- previous_image: %s\n' "$(oneline "$R_PREV")"
    printf -- '- waited_seconds: %s\n' "$(oneline "$R_WAITED")"
  } >>"$SUMMARY_FILE"
  if [ "$rc" -ne 0 ]; then
    workload="${NS:-}/${SVC:-${RELEASE:-}}"
    printf '::error::%s: state %s after %s s; the workload holds %s. %s\n' "$(clean "$workload")" \
      "$(clean "$state")" "$(clean "$R_WAITED")" "$(clean "${R_IMAGE:-an unknown image}")" "$(clean "$msg")"
  elif [ -n "$msg" ]; then
    notice "$msg"
  fi
  [ -z "$ERRF" ] || rm -f "$ERRF" "$OUTF"
  if [ "${#TMPS[@]}" -gt 0 ]; then rm -f "${TMPS[@]}"; fi
  exit "$rc"
}
