#!/usr/bin/env bash
# actions/roll-k8s-workload, step "Roll workload (helm)" (docs/roll-k8s-workload.md, "What happens, in
# order: Helm path"). Reads IMAGE, RELEASE, CHART, NS, SVC, VALUES, EXTRA, DRY_RUN, OPERATION,
# ROLLOUT_TIMEOUT_SECONDS, JOB_TIMEOUT_MINUTES and STARTED_AT. Nothing is rolled back: the run waits,
# goes red, and prints the command to go back. The only command that changes the cluster is
# `helm upgrade`, in upgrade_release.
# shellcheck disable=SC2034 # the R_* variables are written to the outputs by finish in lib.sh
set -euo pipefail
set -f # EXTRA is split on whitespace below; a "*" in it must not become file names

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
. "$HERE/lib.sh"
# shellcheck source=/dev/null
. "$HERE/helm-args.sh" # parse_extra and check_extra, and the variables they set
init_lib

IMAGE="${IMAGE:-}" RELEASE="${RELEASE:-}" CHART="${CHART:-}" NS="${NS:-}" SVC="${SVC:-}"
VALUES="${VALUES:-}" EXTRA="${EXTRA:-}" DRY_RUN="${DRY_RUN:-false}"
ROLLOUT=0
LAST_REV=-1      # L: newest revision before the run (0 first install, -1 unknown)
HIST="" HIST_MISSING=0
BUDGET_LEFT=0 UPGRADE_RC=0 UPGRADE_ERR=""

# read_history: HIST is `helm history` as JSON (3 tries). HIST_MISSING=1 when the answer says "release: not found".
read_history() {
  local i
  HIST="" HIST_MISSING=0
  for i in 1 2 3; do
    capture helm history "$RELEASE" --namespace "$NS" ${CONN[@]+"${CONN[@]}"} --max 20 -o json
    if [ "$CAP_RC" -eq 0 ] && jq -e 'type == "array"' >/dev/null 2>&1 <<<"$CAP_OUT"; then
      HIST="$CAP_OUT"
      return 0
    fi
    case "$CAP_ERR" in *"release: not found"*) HIST_MISSING=1; return 1 ;; esac
  done
  return 1
}

# read_last_revision: L from the history. Only "release: not found" means a first install.
read_last_revision() {
  if read_history; then
    LAST_REV="$(jq -r 'map(.revision) | max // 0' <<<"$HIST")"
  elif [ "$HIST_MISSING" -eq 1 ]; then
    LAST_REV=0
  else
    LAST_REV=-1
    warn "the release history of ${RELEASE} could not be read, so this run cannot tell which revision it creates."
  fi
}

# budget_left: seconds of the job's time left for Helm.
budget_left() {
  compute_budget
  BUDGET_LEFT="$BUDGET"
}

# upgrade_release: the one `helm upgrade`. The caller's --timeout is overridden because ours comes last.
# Under the outer limit Helm gets SIGINT at the budget, handles it and marks the release failed.
upgrade_release() {
  local -a limit=() waitflag=() dry=() values=() tflag=()
  local t
  if [ "$DRY_RUN" = true ]; then
    dry=(--dry-run)
  elif [ "$WAITS" -eq 1 ] && [ "$ROLLOUT" -gt 0 ]; then
    if [ "$CALLER_WAIT" -eq 0 ]; then waitflag=(--wait); fi
    t="$ROLLOUT"
    if [ "$BUDGET_LEFT" -lt "$t" ]; then t="$BUDGET_LEFT"; fi
    tflag=(--timeout "${t}s")
    if command -v timeout >/dev/null 2>&1; then
      limit=(timeout -s INT -k 20 "$BUDGET_LEFT")
    fi
  fi
  if [ -n "$VALUES" ]; then values=(--values "$VALUES"); fi
  UPGRADE_RC=0
  # shellcheck disable=SC2086
  ${limit[@]+"${limit[@]}"} helm upgrade --install "$RELEASE" "$CHART" --namespace "$NS" --set "image=${IMAGE}" ${values[@]+"${values[@]}"} ${waitflag[@]+"${waitflag[@]}"} ${dry[@]+"${dry[@]}"} $EXTRA ${tflag[@]+"${tflag[@]}"} >"$OUTF" 2>"$ERRF" || UPGRADE_RC=$?
  UPGRADE_ERR="$(cat "$ERRF" 2>/dev/null || true)"
}

# recovery <new-revision-exists>: prints the status word and revision, then how to go back. Never runs it.
recovery() {
  local r="" kind="deployed" back nb="NOT rolled back."
  if [ "$ATOMIC" -eq 1 ]; then
    nb=""
    say "$(atomic_note)"
  fi
  capture helm status "$RELEASE" --namespace "$NS" ${CONN[@]+"${CONN[@]}"} -o json
  if [ "$CAP_RC" -eq 0 ]; then
    say "Helm release ${RELEASE}: $(jq -r '"revision \(.version), status \(.info.status)"' <<<"$CAP_OUT" 2>/dev/null || echo 'status unreadable')"
  else
    say "Helm release ${RELEASE}: status could not be read."
  fi
  if ! read_history; then
    say "${nb:+$nb }The history could not be read. To go back: run helm history ${RELEASE} --namespace ${NS}, pick the newest revision whose status is deployed, then run helm rollback ${RELEASE} <revision> --namespace ${NS} --wait. That command is not run for you."
    return 0
  fi
  r="$(jq -r '[.[] | select(.status == "deployed")] | max_by(.revision) | .revision // empty' <<<"$HIST")"
  if [ -z "$r" ]; then
    kind=superseded
    r="$(jq -r '[.[] | select(.status == "superseded")] | max_by(.revision) | .revision // empty' <<<"$HIST")"
  fi
  if [ -z "$r" ]; then
    say "${nb:+NOT rolled back: }There is no earlier release to go back to. Fix the chart or the image and re-run; the next run upgrades over the failed release."
    return 0
  fi
  back="helm rollback ${RELEASE} ${r} --namespace ${NS}"
  if [ -n "$CTX" ]; then back="${back} --kube-context ${CTX}"; fi
  back="${back} --wait"
  say "${nb:+$nb }To go back: ${back}"
  if [ "$kind" = superseded ]; then
    say "Revision ${r} is the newest that is superseded, not deployed: it may be one that had failed and was later replaced. Check helm history ${RELEASE} before you use it."
  else
    say "Revision ${r} is the newest that is deployed."
  fi
  say "That command is not run for you. It can itself stop halfway and leave the release pending-rollback; if it does, run it again."
}

atomic_note() {
  printf 'helm_extra_args asks Helm to roll back by itself; check helm history %s --namespace %s to see what is live.' "$RELEASE" "$NS"
}

# refused_read: succeeds when Helm's error is a refused READ, so the release was applied and only the check
# failed. Kubernetes writes `... is forbidden: User "x" cannot <verb> resource "y" ...`. One refused write means
# the release was not applied in full. "could not get information about the resource" is the read Helm makes
# just before it applies an object, so that object was not applied either. Pre-upgrade and pre-install hooks run
# before Helm applies anything.
refused_read() {
  local verb seen=1
  [[ "$UPGRADE_ERR" == *forbidden* ]] || return 1
  case "$UPGRADE_ERR" in
    *"could not get information about the resource"* | *"pre-upgrade hooks failed"* | *"pre-install hooks failed"*) return 1 ;;
  esac
  while read -r _ verb; do
    case "$verb" in
      get | list | watch) seen=0 ;;
      *) return 1 ;;
    esac
  done < <(grep -oE 'cannot [a-z]+' <<<"$UPGRADE_ERR" || true)
  return "$seen"
}

# fail_run: helm upgrade exited non-zero (or was stopped). "No new revision" is said only when the history was
# read AFTER the failure and L is known; every other case is unknown and gets the recovery text.
fail_run() {
  local state=failed known=0 new=0 has_next=0 newest tail="; nothing was rolled back." unknown=""
  say "helm upgrade: $(last_line "$UPGRADE_ERR")"
  diagnose "app.kubernetes.io/instance=${RELEASE}" ""
  if read_history; then
    if [ "$LAST_REV" -ge 0 ]; then
      known=1
      newest="$(jq -r 'map(.revision) | max // 0' <<<"$HIST")"
      if [ "$newest" -gt "$LAST_REV" ]; then new=1; fi
      if jq -e --argjson n "$((LAST_REV + 1))" 'any(.[]; .revision == $n)' >/dev/null 2>&1 <<<"$HIST"; then has_next=1; fi
    fi
  elif [ "$HIST_MISSING" -eq 1 ] && [ "$LAST_REV" -eq 0 ]; then
    finish failed false "the first install of ${RELEASE} failed and no release remains. There is no earlier release to go back to."
  fi
  if [ "$known" -eq 1 ] && [ "$new" -eq 0 ]; then
    finish failed false "Helm created no new revision. Nothing was changed."
  fi
  if [ "$known" -eq 1 ] && [ "$has_next" -eq 1 ] && refused_read; then state=unverified; fi
  recovery
  if [ "$state" = unverified ]; then
    if [ "$ATOMIC" -eq 1 ]; then unknown=" $(atomic_note)"; fi
    finish unverified false "Helm applied revision $((LAST_REV + 1)) but was not allowed to check it: it needs read access to every kind in the chart, including ReplicaSets.${unknown}"
  fi
  if [ "$known" -eq 0 ]; then unknown=", and this run could not tell whether Helm created a new revision"; fi
  if [ "$ATOMIC" -eq 1 ]; then tail=". $(atomic_note)"; fi
  finish failed false "helm upgrade of ${RELEASE} failed${unknown}. See the recovery command above${tail}"
}

busy_sentence() {
  printf 'another Helm operation on %s is still in progress. Nothing was changed. If no run is active, a killed run left it; helm history shows it.' "$RELEASE"
}

# refuse_floor: less than 30 s of the job's time is left right before a helm upgrade that waits.
refuse_floor() {
  if [ "$1" -eq 1 ]; then finish refused false "$(busy_sentence)"; fi
  finish refused false "less than 30 s of the job's time is left for helm upgrade; raise timeout_minutes. Nothing was changed."
}

# print_dry_stdout: Helm's stdout of a dry run, so a manifest line cannot act as a workflow command.
print_dry_stdout() {
  local tok
  if [ ! -s "$OUTF" ]; then return 0; fi
  tok="$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')"
  printf '::stop-commands::%s\n' "$tok"
  cat "$OUTF"
  printf '\n::%s::\n' "$tok"
}

# confirm: helm upgrade exited 0 and Helm waited. Is this run's revision the newest and deployed?
confirm() {
  local newest status
  if [ "$LAST_REV" -lt 0 ] || ! read_history; then
    finish unverified false "helm upgrade succeeded but the release history could not be read, so this run cannot confirm its revision is live."
  fi
  newest="$(jq -r 'map(.revision) | max // 0' <<<"$HIST")"
  status="$(jq -r --argjson n "$newest" '.[] | select(.revision == $n) | .status' <<<"$HIST" | head -n 1)"
  if [ "$newest" -gt $((LAST_REV + 1)) ]; then
    finish superseded false "a newer revision ${newest} of ${RELEASE} replaced this run's revision $((LAST_REV + 1)). This run's commit is not live. Nothing was undone."
  fi
  if [ "$newest" -eq $((LAST_REV + 1)) ] && [ "$status" = deployed ]; then
    R_IMAGE="$IMAGE"
    return 0
  fi
  finish unverified false "helm upgrade succeeded, but the newest revision of ${RELEASE} is ${newest} with status ${status:-unknown}, not revision $((LAST_REV + 1)) deployed."
}

main() {
  local start busy=0 s
  [ -n "$NS" ] && [ -n "$RELEASE" ] && [ -n "$CHART" ] ||
    finish refused false "namespace, the release and helm_chart must not be empty. Nothing was changed."
  rollout_seconds
  parse_extra
  check_extra
  if [ -n "$EXTRA_REFUSAL" ]; then finish refused false "$EXTRA_REFUSAL"; fi
  if [ "$DRY_RUN" != true ] && [ "$ROLLOUT" -gt 0 ] && [ "$WAITS" -eq 0 ]; then
    warn "rollout not verified: ${WAIT_FLAG} in helm_extra_args turns waiting off."
  fi
  if [ "$DRY_RUN" != true ] && [ "$ROLLOUT" -eq 0 ]; then
    warn "rollout not verified: rollout_timeout_seconds is 0."
    WAITS=0
  fi
  if [ "$DRY_RUN" = true ]; then WAITS=0; fi
  start="$(now)"

  if [ "$WAITS" -eq 1 ]; then
    budget_left
    if [ "$BUDGET_LEFT" -lt 30 ]; then
      finish refused false "less than 30 s of the job's time is left for helm upgrade; raise timeout_minutes. Nothing was changed."
    fi
    if [ "$CALLER_TIMEOUT" -eq 1 ]; then
      warn "a --timeout in helm_extra_args is ignored: rollout_timeout_seconds sets it."
    fi
    if ! command -v timeout >/dev/null 2>&1; then
      warn "the runner has no timeout command: Helm runs with its own --timeout only."
    fi
    read_last_revision
  fi

  while :; do
    budget_left
    # The 30 s floor, right before every helm upgrade that waits: after the history read and the busy sleep.
    if [ "$WAITS" -eq 1 ] && [ "$BUDGET_LEFT" -lt 30 ]; then
      R_WAITED=$(($(now) - start))
      refuse_floor "$busy"
    fi
    upgrade_release
    if [ "$UPGRADE_RC" -eq 0 ]; then break; fi
    # A busy release: when the run waits, wait, read the revision again, try again, while 30 s of budget remain.
    # With an unknown budget it tries for rollout_timeout_seconds at most: nothing else would end the loop.
    # Whether it waits or not, it ends as refused, never as a failed upgrade.
    if [[ "$UPGRADE_ERR" == *"another operation (install/upgrade/rollback) is in progress"* ]]; then
      if [ "$WAITS" -eq 1 ]; then
        busy=1
        budget_left
        s=$((BUDGET_LEFT - 30))
        if [ "$BUDGET_KNOWN" -eq 0 ]; then s=$((ROLLOUT - ($(now) - start) - 1)); fi
        if [ "$s" -ge 0 ]; then
          if [ "$s" -gt 10 ]; then s=10; fi
          if [ "$s" -lt 1 ]; then s=1; fi
          sleep "$s"
          read_last_revision
          continue
        fi
      fi
      R_WAITED=$(($(now) - start))
      finish refused false "$(busy_sentence)"
    fi
    break
  done
  R_WAITED=$(($(now) - start))
  if [ "$DRY_RUN" = true ]; then print_dry_stdout; fi
  if [ "$UPGRADE_RC" -ne 0 ] && [ "$DRY_RUN" = true ]; then
    say "helm upgrade: $(last_line "$UPGRADE_ERR")"
    finish failed false "helm upgrade --dry-run failed. Nothing was changed."
  fi
  if [ "$UPGRADE_RC" -ne 0 ]; then fail_run; fi
  if [ "$DRY_RUN" = true ]; then finish dry-run false; fi
  if [ "$WAITS" -eq 0 ]; then finish not-waited false; fi
  confirm
  finish rolled-out true
}

main
