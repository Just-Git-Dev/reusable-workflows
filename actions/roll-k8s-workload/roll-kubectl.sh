#!/usr/bin/env bash
# actions/roll-k8s-workload, step "Roll workload (kubectl)" (docs/roll-k8s-workload.md, "What happens, in
# order: kubectl path"). Reads IMAGE, SVC, NS, WORKLOAD_TYPE, APP_VERSION, COMMIT, DRY_RUN, OPERATION,
# ROLLOUT_TIMEOUT_SECONDS, UNDO_ON_FAILURE, JOB_TIMEOUT_MINUTES and STARTED_AT. Writes the outputs of the
# action through finish (lib.sh) before every exit.
#
# Every command that changes the cluster stands once, in one named function: change_workload
# (set image, set env), undo_change (patch) and stamp_commit (annotate). No trap: the step is
# exec'ed, so a cancelled job is never undone (the by-hand command is printed before the wait).
# shellcheck disable=SC2034 # the R_* variables are written to the outputs by finish in lib.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
. "$HERE/lib.sh"
init_lib

IMAGE="${IMAGE:-}" SVC="${SVC:-}" NS="${NS:-}" COMMIT="${COMMIT:-}" APP_VERSION="${APP_VERSION:-}"
OPERATION="${OPERATION:-deploy}" DRY_RUN="${DRY_RUN:-false}" UNDO_ON_FAILURE="${UNDO_ON_FAILURE:-true}"
ROLLOUT=0
KIND=deployment
DRY=()

# The before picture (read_before).
HAVE_BEFORE=0 BEFORE_OBJ="" BEFORE_FILE="" PREV_IMAGE="" HEALTHY_BEFORE=0 BEFORE_DEADLINE=0
BEFORE_READY=0 BEFORE_WANTED=0 SELECTOR=""
# This run's change (change_workload).
THIS_IMAGE="" CRON_IMAGE="" LAST_OBJ="" LAST_GEN=0 GEN_OK=1 CHANGED_ANY=0
# The wait (plan_wait, wait_rollout).
WAIT_SECONDS=0 CUT=0 WAIT_OK=0 WAIT_END=time WAIT_LINE="" WAIT_START=0 SEEN_COMPLETE=0
# The last Deployment read (read_deployment), and where main goes next.
DEP="" DEP_MISSING=0
NO_WAIT=0 NEXT=stamp FINAL_STATE="" FINAL_VERIFIED=false RULE_MSG=""

# ---- reading a Deployment -------------------------------------------------------------------------

# dep_image <json>: the image of the container named SVC.
# cron_image <CronJob JSON>: the image of the container named SVC.
cron_image() {
  jq -r --arg c "$SVC" '[.spec.jobTemplate.spec.template.spec.containers[]? | select(.name == $c) | .image] | first // empty' <<<"$1" 2>/dev/null || true
}

dep_image() {
  jq -r --arg c "$SVC" '[.spec.template.spec.containers[]? | select(.name == $c) | .image] | first // empty' <<<"$1"
}

# dep_healthy <json>: the "healthy before the run" test of the docs.
dep_healthy() {
  jq -e '
    (.status.observedGeneration // 0) >= .metadata.generation
    and (([.status.conditions[]? | select(.type == "Available")] | first | .status) == "True")
    and (([.status.conditions[]? | select(.type == "Progressing")] | first) as $p
         | if $p == null then (.status.replicas // 0) == (.status.updatedReplicas // 0)
           else $p.reason == "NewReplicaSetAvailable" end)' <<<"$1" >/dev/null 2>&1
}

# dep_complete <json>: the four fields of "the status shows the rollout complete".
dep_complete() {
  jq -e '
    (.status.observedGeneration // 0) >= .metadata.generation
    and (.status.updatedReplicas // 0) == (.spec.replicas // 0)
    and (.status.replicas // 0) == (.status.updatedReplicas // 0)
    and (.status.availableReplicas // 0) == (.status.updatedReplicas // 0)' <<<"$1" >/dev/null 2>&1
}

# dep_deadline <json>: the Deployment carries a ProgressDeadlineExceeded.
dep_deadline() {
  jq -e 'any(.status.conditions[]?; .type == "Progressing" and .reason == "ProgressDeadlineExceeded")' <<<"$1" >/dev/null 2>&1
}

# dep_new_deadline <json>: a ProgressDeadlineExceeded that was not there before the run, set after the
# controller saw this run's generation.
dep_new_deadline() {
  [ "$BEFORE_DEADLINE" -eq 0 ] || return 1
  jq -e --argjson g "$LAST_GEN" '
    (.status.observedGeneration // 0) >= $g
    and any(.status.conditions[]?; .type == "Progressing" and .reason == "ProgressDeadlineExceeded")' <<<"$1" >/dev/null 2>&1
}

# read_deployment [tries]: DEP is the Deployment as JSON. Fails when it cannot be read; DEP_MISSING=1 when it does not exist.
# A failed read of more than one try prints kubectl's last stderr line; a one-try read is a poll and prints nothing.
read_deployment() {
  local tries="${1:-3}" i
  DEP="" DEP_MISSING=0
  for ((i = 0; i < tries; i++)); do
    capture kubectl --namespace "$NS" get deployment "$SVC" -o json
    if [ "$CAP_RC" -eq 0 ] && jq -e '.metadata.generation' >/dev/null 2>&1 <<<"$CAP_OUT"; then
      DEP="$CAP_OUT"
      return 0
    fi
    case "$CAP_ERR" in *NotFound*)
      DEP_MISSING=1
      if [ "$tries" -gt 1 ]; then say_cmd_err "kubectl get deployment" "$CAP_ERR"; fi
      return 1
      ;;
    esac
  done
  if [ "$tries" -gt 1 ]; then say_cmd_err "kubectl get deployment" "$CAP_ERR"; fi
  return 1
}

# byhand_ok: a by-hand command is printed only when there was a working version to go back to and the
# earlier image is not the same reference as this run's.
byhand_ok() { [ "$HEALTHY_BEFORE" -eq 1 ] && [ "$PREV_IMAGE" != "$THIS_IMAGE" ]; }

byhand_text() {
  printf 'To put it back by hand: kubectl -n %s set image deployment/%s %s=%s. That command does not restore APP_VERSION.' \
    "$NS" "$SVC" "$SVC" "$PREV_IMAGE"
}

# with_byhand <sentence>: the sentence, then the by-hand command when one makes sense.
with_byhand() {
  if byhand_ok; then printf '%s %s' "$1" "$(byhand_text)"; else printf '%s' "$1"; fi
}

# ---- step 1: the before picture -------------------------------------------------------------------

read_before() {
  if [ "$KIND" != deployment ] || [ "$DRY_RUN" = true ] || [ "$ROLLOUT" -eq 0 ]; then
    return 0
  fi
  if ! read_deployment 3; then
    if [ "$DEP_MISSING" -eq 1 ]; then
      finish failed false "deployment ${NS}/${SVC} was not found; nothing was changed."
    fi
    finish refused false "the workload could not be read; nothing was changed."
  fi
  HAVE_BEFORE=1
  BEFORE_OBJ="$DEP"
  mk_tmp
  BEFORE_FILE="$TMPF"
  printf '%s' "$BEFORE_OBJ" >"$BEFORE_FILE"
  LAST_GEN="$(jq -r '.metadata.generation' <<<"$DEP")"
  PREV_IMAGE="$(dep_image "$DEP")"
  R_PREV="$PREV_IMAGE"
  R_IMAGE="$PREV_IMAGE"
  BEFORE_READY="$(jq -r '.status.readyReplicas // 0' <<<"$DEP")"
  BEFORE_WANTED="$(jq -r '.spec.replicas // 0' <<<"$DEP")"
  SELECTOR="$(jq -r '(.spec.selector.matchLabels // {}) | to_entries | map("\(.key)=\(.value)") | join(",")' <<<"$DEP")"
  if dep_healthy "$DEP"; then HEALTHY_BEFORE=1; fi
  if dep_deadline "$DEP"; then BEFORE_DEADLINE=1; fi
  if [ -z "$PREV_IMAGE" ]; then
    finish failed false "container ${SVC} was not found in deployment ${NS}/${SVC}; nothing was changed."
  fi
  if [ "$(jq -r '.spec.paused // false' <<<"$DEP")" = true ]; then
    finish paused false "${NS}/${SVC} is paused, so the change could never roll out. Nothing was changed. Resume it (kubectl -n ${NS} rollout resume deployment/${SVC}) and re-run."
  fi
}

# ---- steps 2 and 3: the change --------------------------------------------------------------------

# change_failed <command>: either change command exited non-zero. The server may have applied it before
# the error, so read the workload again and report what it holds. Nothing is put back.
change_failed() {
  local img="an unknown image"
  if [ "$KIND" = deployment ] && read_deployment 3; then
    img="$(dep_image "$DEP")"
    R_IMAGE="$img"
  fi
  finish failed false "$1 failed. The workload now has ${img}. Nothing was put back, because this run cannot prove which change is its own."
}

# record_change <command>: keeps the object a change command returned. Nothing printed means no change.
record_change() {
  local gen
  if [ "$CAP_RC" -ne 0 ]; then
    say_cmd_err "$1" "$CAP_ERR"
    change_failed "$1"
  fi
  if [ "$KIND" = cronjob ]; then
    if [ -n "$CAP_OUT" ]; then
      CHANGED_ANY=1
      CRON_IMAGE="$(cron_image "$CAP_OUT")"
    fi
    return 0
  fi
  if ! jq -e '.metadata.generation' >/dev/null 2>&1 <<<"$CAP_OUT"; then
    return 0
  fi
  CHANGED_ANY=1
  gen="$(jq -r '.metadata.generation' <<<"$CAP_OUT")"
  if [ "$HAVE_BEFORE" -eq 1 ] && [ "$gen" -ne $((LAST_GEN + 1)) ]; then GEN_OK=0; fi
  LAST_GEN="$gen"
  LAST_OBJ="$CAP_OUT"
}

change_workload() {
  local rc=0
  kubectl set image "${KIND}/${SVC}" "${SVC}=${IMAGE}" --namespace "$NS" ${DRY[@]+"${DRY[@]}"} -o json >"$OUTF" 2>"$ERRF" || rc=$?
  cap_done "$rc"
  record_change "kubectl set image"
  if [ -n "$APP_VERSION" ] && [ "$KIND" = deployment ]; then
    rc=0
    kubectl set env "deployment/${SVC}" "APP_VERSION=${APP_VERSION}" --namespace "$NS" ${DRY[@]+"${DRY[@]}"} -o json >"$OUTF" 2>"$ERRF" || rc=$?
    cap_done "$rc"
    record_change "kubectl set env"
  fi
  return 0
}

# ---- step 4: the runs that do not wait -----------------------------------------------------------

# skip_wait: dry run, CronJob and rollout_timeout_seconds 0 go straight to the one annotate.
skip_wait() {
  local img
  if [ "$DRY_RUN" = true ]; then
    NO_WAIT=1 FINAL_STATE=dry-run
  elif [ "$KIND" = cronjob ]; then
    NO_WAIT=1 FINAL_STATE=cron-updated
    capture kubectl --namespace "$NS" get cronjob "$SVC" -o json
    if [ "$CAP_RC" -ne 0 ]; then
      say_cmd_err "kubectl get cronjob" "$CAP_ERR"
      finish unverified false "the CronJob could not be read back, so this run cannot confirm the image. Nothing was undone."
    fi
    img="$(cron_image "$CAP_OUT")"
    R_IMAGE="$img"
    if [ "$img" != "$THIS_IMAGE" ]; then
      finish superseded false "another change replaced this run's image: this run set ${THIS_IMAGE}, the CronJob now has ${img}. This run's commit is not live. Nothing was written and nothing was undone."
    fi
  elif [ "$ROLLOUT" -eq 0 ]; then
    NO_WAIT=1 FINAL_STATE=not-waited
    R_IMAGE="$THIS_IMAGE"
    warn "rollout not verified: rollout_timeout_seconds is 0."
  fi
  return 0
}

# ---- step 5: the wait ----------------------------------------------------------------------------

# plan_wait: WAIT_SECONDS = min(rollout_timeout_seconds, time budget), at least 10 s when the budget cut it.
plan_wait() {
  local allowed
  compute_budget
  WAIT_SECONDS="$ROLLOUT"
  CUT=0
  if [ "$BUDGET_KNOWN" -eq 1 ]; then
    allowed="$BUDGET"
    if [ "$allowed" -lt 10 ]; then allowed=10; fi
    if [ "$ROLLOUT" -gt "$allowed" ]; then
      WAIT_SECONDS="$allowed"
      CUT=1
      warn "the wait was cut from ${ROLLOUT} s to ${WAIT_SECONDS} s by timeout_minutes: ${JOB_TIMEOUT_MINUTES}; a wait cut by the job's time is never followed by an undo."
    fi
  fi
}

notice_before_wait() {
  if byhand_ok; then
    say "If this run is cancelled while waiting, nothing is put back. $(byhand_text)"
  else
    say "If this run is cancelled while waiting, nothing is put back."
  fi
}

# wait_rollout <wait|settle> <seconds>: runs `rollout status` again until it passes or the time is up.
# Only in mode wait does a new ProgressDeadlineExceeded end it early. WAIT_OK, WAIT_END (passed, deadline,
# time) and WAIT_LINE are the result. --timeout is never below 1. Slow reads and the last ask can carry the
# total a few seconds past <seconds>; the job's budget keeps 60 s for that.
# With 5 s or less left it sleeps only until 2 s are left and then always asks once more, so a rollout that
# becomes healthy in the last seconds is seen. `last`: 0 not there yet, 1 that ask is owed, 2 it was made; after
# it, a call that fails at once is repeated each second until the time is up.
wait_rollout() {
  local mode="$1" total="$2" deadline left t last=0
  WAIT_OK=0 WAIT_END=time WAIT_LINE=""
  if [ "$mode" = wait ]; then SEEN_COMPLETE=0; fi
  WAIT_START="$(now)"
  deadline=$((WAIT_START + total))
  while :; do
    left=$((deadline - $(now)))
    if [ "$left" -lt 1 ]; then
      if [ "$last" -ne 1 ]; then break; fi
      left=1 # the owed ask always happens, even when a slow read used the time
    fi
    if [ "$last" -eq 1 ]; then last=2; fi
    # One call never runs longer than 30 s, so the Deployment is read between calls; the total is unchanged.
    t="$left"
    if [ "$t" -gt 30 ]; then t=30; fi
    capture kubectl --namespace "$NS" rollout status "deployment/${SVC}" --timeout="${t}s"
    if [ "$CAP_RC" -eq 0 ]; then
      WAIT_OK=1 WAIT_END=passed
      break
    fi
    WAIT_LINE="$(last_line "${CAP_ERR:-$CAP_OUT}")"
    left=$((deadline - $(now)))
    if [ "$left" -lt 1 ]; then break; fi
    if [ "$mode" = wait ] && read_deployment 1; then
      if [ "$(dep_image "$DEP")" = "$THIS_IMAGE" ] && dep_complete "$DEP"; then SEEN_COMPLETE=1; fi
      if dep_new_deadline "$DEP"; then
        WAIT_END=deadline
        break
      fi
    fi
    left=$((deadline - $(now))) # the read above took time too
    if [ "$left" -gt 5 ]; then
      sleep 5
    elif [ "$last" -eq 2 ]; then
      sleep 1
    else
      last=1
      if [ "$left" -gt 2 ]; then sleep $((left - 2)); fi
    fi
  done
  if [ "$mode" = wait ]; then R_WAITED=$(($(now) - WAIT_START)); fi
}

# ---- step 6: decide -------------------------------------------------------------------------------

# rule_failure: RULE_MSG is the sentence of the lowest-numbered undo rule that does not hold (empty: all hold).
rule_failure() {
  local proven=0
  RULE_MSG=""
  if [ "$WAIT_END" = deadline ] || { [ "$WAIT_END" = time ] && [ "$CUT" -eq 0 ]; } || dep_new_deadline "$DEP"; then
    proven=1
  fi
  if [ "$UNDO_ON_FAILURE" != true ]; then
    RULE_MSG="NOT put back: undo_on_failure is false."
  elif [ "$HEALTHY_BEFORE" -eq 0 ]; then
    if [ "$OPERATION" = rollback ]; then
      RULE_MSG="The workload is on the rollback target ${THIS_IMAGE}, which did not start. The version before it (${PREV_IMAGE}) was already failing, so there is no working version to put back. Nothing was put back."
    else
      RULE_MSG="The workload was already not healthy before this run began (${BEFORE_READY} of ${BEFORE_WANTED} ready), so there is no working version to put back. Nothing was put back."
    fi
  elif [ "$GEN_OK" -eq 0 ]; then
    RULE_MSG="Another change reached the Deployment at the same time as this run's, so this run cannot tell its own change apart. Nothing was put back."
  elif [ "$CHANGED_ANY" -eq 0 ] || { [ "$PREV_IMAGE" = "$THIS_IMAGE" ] && [[ "$PREV_IMAGE" != *@sha256:* ]]; }; then
    RULE_MSG="The image reference did not change (a re-used tag); putting back a reference cannot put back the earlier content. Nothing was put back."
  elif [ "$proven" -eq 0 ]; then
    RULE_MSG="The wait was cut from ${ROLLOUT} s to ${WAIT_SECONDS} s by timeout_minutes: ${JOB_TIMEOUT_MINUTES}; that is not proof of failure. Nothing was put back; raise timeout_minutes."
  fi
}

# read_digest: best effort. The digest the ready pods report for the container, when they all report one.
read_digest() {
  local d
  if [ -z "$SELECTOR" ]; then return 0; fi
  capture kubectl --namespace "$NS" get pods --selector "$SELECTOR" -o json
  if [ "$CAP_RC" -ne 0 ]; then return 0; fi
  d="$(jq -r --arg c "$SVC" '
    [.items[]? | .status.containerStatuses[]? | select(.name == $c and .ready == true)
     | ((.imageID // "") | (capture("(?<d>sha256:[0-9a-f]{64})")? | .d) // "")]
    | unique | if length == 1 and .[0] != "" then .[0] else empty end' <<<"$CAP_OUT" 2>/dev/null || true)"
  R_DIGEST="$d"
}

# decide: ends the run (finish) for every state but a success and an undo. A success sets FINAL_STATE
# and FINAL_VERIFIED; an undo sets NEXT=undo.
decide() {
  local cur wanted msg
  if ! read_deployment 3; then
    finish unverified false "the Deployment could not be read after the wait, so this run cannot confirm the rollout. Nothing was undone."
  fi
  cur="$(dep_image "$DEP")"
  R_IMAGE="$cur"
  R_REVISION="$(jq -r '.metadata.annotations["deployment.kubernetes.io/revision"] // empty' <<<"$DEP")"
  if [ "$cur" != "$THIS_IMAGE" ]; then
    finish superseded false "another change replaced this run's image: this run set ${THIS_IMAGE}, the workload now has ${cur}. This run's commit is not live. Nothing was written and nothing was undone."
  fi
  if [ "$WAIT_OK" -eq 1 ]; then
    wanted="$(jq -r '.spec.replicas // 0' <<<"$DEP")"
    if [ "$wanted" -eq 0 ]; then
      warn "no pod was started; this image is unproven."
      FINAL_STATE=no-replicas FINAL_VERIFIED=false
    elif [ "$CHANGED_ANY" -eq 0 ]; then
      notice "the image reference did not change; no rollout was started."
      read_digest
      FINAL_STATE=unchanged FINAL_VERIFIED=true
    else
      read_digest
      FINAL_STATE=rolled-out FINAL_VERIFIED=true
    fi
    return 0
  fi
  if dep_complete "$DEP" || [ "$SEEN_COMPLETE" -eq 1 ]; then
    msg="the wait could not confirm the rollout, but the Deployment reports it complete. The usual cause is an identity that may not list/watch deployments. Nothing was undone."
    if [ "$SEEN_COMPLETE" -eq 1 ]; then msg="${msg} It was seen complete during the wait."; fi
    finish unverified false "$msg"
  fi
  say "rollout status: ${WAIT_LINE:-no answer}"
  diagnose "$SELECTOR" "$DEP"
  rule_failure
  if [ -n "$RULE_MSG" ]; then
    finish failed false "$(with_byhand "$RULE_MSG")"
  fi
  NEXT=undo
}

# ---- step 7: the undo ----------------------------------------------------------------------------

# build_undo_patch: the JSON patch that puts back the undo list. Each container it touches is tested by
# name; the image of the container named SVC is always tested; each APP_VERSION entry this run changed is
# tested as stored, then restored whole (or removed where it did not exist).
build_undo_patch() {
  local prog
  read -r -d '' prog <<'JQ' || true
. as $after
| def pod: .spec.template.spec;
def idx($c): ($c.env // []) | map(.name) | index("APP_VERSION");
def ops_for($k):
  (($after | pod | .[$k]) // []) as $ac
  | (($before[0] | pod | .[$k]) // []) as $bc
  | [ range(0; $ac | length) as $i
      | $ac[$i] as $a
      | ($bc | map(select(.name == $a.name)) | first) as $b
      | idx($a) as $ia
      | idx($b // {}) as $ib
      | "/spec/template/spec/\($k)/\($i)" as $base
      | ( if $ia != null and ($ib == null or $a.env[$ia] != $b.env[$ib]) then
            [{op: "test", path: "\($base)/env/\($ia)", value: $a.env[$ia]},
             ( if $ib == null then {op: "remove", path: "\($base)/env/\($ia)"}
               else {op: "replace", path: "\($base)/env/\($ia)", value: $b.env[$ib]} end )]
          else [] end ) as $envops
      | ( if $k == "containers" and $a.name == $svc then
            [{op: "test", path: "\($base)/image", value: $a.image}]
            + ( if $b.image != $a.image then [{op: "replace", path: "\($base)/image", value: $b.image}] else [] end )
          else [] end ) as $imgops
      | if ($imgops | length) + ($envops | length) > 0
        then [{op: "test", path: "\($base)/name", value: $a.name}] + $imgops + $envops
        else [] end
    ] | add // [];
ops_for("containers") + ops_for("initContainers")
JQ
  # The before picture goes in through a file (--slurpfile): one argument cannot be longer than 128 KiB on Linux.
  jq -c --arg svc "$SVC" --slurpfile before "$BEFORE_FILE" "$prog" <<<"$LAST_OBJ"
}

# undo_applied <Deployment JSON> <patch>: succeeds when the Deployment already holds every value the patch
# would put back (the image, and each APP_VERSION entry by name; an entry the patch removes is absent).
undo_applied() {
  jq -e --argjson ops "$2" '
    . as $o
    | [$ops[] | select(.op != "test")] as $acts
    | ($acts | length) > 0
      and all($acts[];
        (.path | split("/")[1:] | map(tonumber? // .)) as $p
        | if $p[-1] == "image" then ($o | getpath($p)) == .value
          else (($o | getpath($p[0:5]) | .env // []) | map(select(.name == "APP_VERSION")) | first) as $e
               | if .op == "remove" then $e == null else $e == .value end
          end)' <<<"$1" >/dev/null 2>&1
}

# tests_differ <Deployment JSON> <patch>: succeeds when a field the patch tests no longer holds.
tests_differ() {
  jq -e --argjson ops "$2" '
    . as $o | any($ops[] | select(.op == "test");
      . as $t | ($o | getpath($t.path | split("/")[1:] | map(tonumber? // .))) != $t.value)' <<<"$1" >/dev/null 2>&1
}

# undo_change: one request. Rejected because a tested field changed: superseded. Rejected otherwise, once
# more after a fresh read, then undo-failed.
undo_change() {
  local patch="" rc patch_rc=0 patch_err=""
  patch="$(build_undo_patch 2>/dev/null || true)"
  if [ -z "$patch" ] || [ "$patch" = "[]" ]; then
    finish undo-failed false "Rollout of ${THIS_IMAGE} to ${NS}/${SVC} failed after ${R_WAITED} s and the undo was not applied (the patch could not be built). The workload still has ${THIS_IMAGE}, which is not healthy. $(byhand_text) Or run rollback-service."
  fi
  for _ in 1 2; do
    rc=0
    kubectl patch "deployment/${SVC}" --namespace "$NS" --type=json -p "$patch" >"$OUTF" 2>"$ERRF" || rc=$?
    cap_done "$rc"
    # The patch's own status and stderr, kept before any re-read overwrites them.
    patch_rc="$CAP_RC"
    patch_err="$CAP_ERR"
    if [ "$patch_rc" -eq 0 ]; then return 0; fi
    say_cmd_err "kubectl patch" "$patch_err"
    if ! read_deployment 3; then
      # The server may have applied the patch before the client got its error, and no read can tell.
      R_IMAGE=""
      finish undo-failed false "Rollout of ${THIS_IMAGE} to ${NS}/${SVC} failed after ${R_WAITED} s and it is unknown whether the undo was applied (kubectl patch exited ${patch_rc} and the workload could not be read). The workload has ${THIS_IMAGE} or ${PREV_IMAGE}. Check it in the cluster. $(byhand_text) Or run rollback-service."
    fi
    R_IMAGE="$(dep_image "$DEP")"
    # The server may have applied the patch before the client got its error: then the undo is applied.
    if undo_applied "$DEP" "$patch"; then return 0; fi
    if tests_differ "$DEP" "$patch"; then
      finish superseded false "another change replaced this run's values just before the undo; nothing was undone."
    fi
  done
  finish undo-failed false "Rollout of ${THIS_IMAGE} to ${NS}/${SVC} failed after ${R_WAITED} s and the undo was not applied (kubectl patch exited ${patch_rc} twice). The workload still has ${R_IMAGE}, which is not healthy. $(byhand_text) Or run rollback-service."
}

# ---- step 8: the settle check --------------------------------------------------------------------

# settle_seconds: min(rollout_timeout_seconds, the time left in the job's budget), never below 10.
settle_seconds() {
  local s="$ROLLOUT"
  compute_budget
  if [ "$BUDGET_KNOWN" -eq 1 ] && [ "$BUDGET" -lt "$s" ]; then s="$BUDGET"; fi
  if [ "$s" -lt 10 ]; then s=10; fi
  printf '%s' "$s"
}

settle_decide() {
  local cur m="$1"
  R_DIGEST=""
  if ! read_deployment 3; then
    finish undo-unsettled false "Rollout of ${THIS_IMAGE} to ${NS}/${SVC} failed after ${R_WAITED} s. The earlier values (${PREV_IMAGE}) were put back, but the workload could not be read within ${m} s to see whether it is healthy. Check it in the cluster."
  fi
  cur="$(dep_image "$DEP")"
  R_IMAGE="$cur"
  R_REVISION="$(jq -r '.metadata.annotations["deployment.kubernetes.io/revision"] // empty' <<<"$DEP")"
  if [ "$cur" != "$PREV_IMAGE" ]; then
    finish superseded false "after the undo another change replaced the workload's image: it now has ${cur}. Nothing more was changed by this run."
  fi
  # Healthy: the status shows the rollout complete, or rollout status itself passed (a scale-up
  # still under way keeps the four counts apart, but the wait has said the rollout is done).
  if [ "$WAIT_OK" -eq 1 ] || dep_complete "$DEP"; then
    if [ "$OPERATION" = rollback ]; then
      finish undone false "Rollout of ${THIS_IMAGE} to ${NS}/${SVC} failed after ${R_WAITED} s. The rollback target ${THIS_IMAGE} did not start. The workload was put back to ${PREV_IMAGE}, the version this rollback was meant to replace. It is NOT on the rollback target. The workload is healthy again. This run is red; no Deployment record and no annotation were written. Fix the image and re-run."
    fi
    finish undone false "Rollout of ${THIS_IMAGE} to ${NS}/${SVC} failed after ${R_WAITED} s. The workload was put back to ${PREV_IMAGE} and is healthy again. This run is red; no Deployment record and no annotation were written, so the environment still shows the earlier commit as live. Fix the image and re-run."
  fi
  finish undo-unsettled false "Rollout of ${THIS_IMAGE} to ${NS}/${SVC} failed after ${R_WAITED} s. The earlier values (${PREV_IMAGE}) were put back, but the workload was not seen healthy within ${m} s. Check it in the cluster."
}

# ---- step 9: the one annotate --------------------------------------------------------------------

stamp_commit() {
  local rc=0
  if [ -z "$COMMIT" ]; then return 0; fi
  kubectl annotate "${KIND}/${SVC}" "jgd.dev/commit=${COMMIT}" --overwrite --namespace "$NS" ${DRY[@]+"${DRY[@]}"} >"$OUTF" 2>"$ERRF" || rc=$?
  cap_done "$rc"
  if [ "$CAP_RC" -ne 0 ]; then
    say_cmd_err "kubectl annotate" "$CAP_ERR"
    finish unverified false "the rollout is done, but kubectl annotate exited ${CAP_RC}, so the commit annotation was not written. The workload holds ${R_IMAGE:-the new image}."
  fi
  return 0
}

main() {
  local m
  [ -n "$NS" ] && [ -n "$SVC" ] && [ -n "$IMAGE" ] ||
    finish refused false "namespace, svc_name and image must not be empty. Nothing was changed."
  case "${WORKLOAD_TYPE:-deployment}" in
    deployment) KIND=deployment ;;
    cron) KIND=cronjob ;;
    *) finish refused false "workload_type must be 'deployment' or 'cron'. Nothing was changed." ;;
  esac
  if [ "$DRY_RUN" = true ]; then DRY=(--dry-run=client); fi
  rollout_seconds

  read_before
  change_workload
  # As stored, not as typed: a webhook may rewrite a tag to a digest. Nothing printed = already IMAGE.
  if [ "$KIND" = cronjob ]; then THIS_IMAGE="${CRON_IMAGE:-$IMAGE}"
  elif [ -n "$LAST_OBJ" ]; then THIS_IMAGE="$(dep_image "$LAST_OBJ")"
  else THIS_IMAGE="$PREV_IMAGE"; fi
  skip_wait
  if [ "$NO_WAIT" -eq 0 ]; then
    plan_wait
    notice_before_wait
    wait_rollout wait "$WAIT_SECONDS"
    decide
    if [ "$NEXT" = undo ]; then
      undo_change
      m="$(settle_seconds)"
      wait_rollout settle "$m"
      # Every outcome of the settle check is red: settle_decide always ends the run.
      settle_decide "$m"
    fi
  fi
  stamp_commit
  finish "$FINAL_STATE" "$FINAL_VERIFIED"
}

main
