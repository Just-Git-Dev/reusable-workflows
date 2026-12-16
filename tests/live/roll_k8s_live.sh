#!/usr/bin/env bash
# tests/live/roll_k8s_live.sh: the live check of actions/roll-k8s-workload (docs/roll-k8s-workload.md).
# It creates a throwaway `kind` cluster, builds two tiny images, and runs the action's two scripts
# (roll-kubectl.sh, roll-helm.sh) BY PATH against real objects: the only place where the API server's
# own rejection of a failed JSON-patch `test` is seen, and the undo rests on it. `make k8s-live` runs
# it, in CI only (the job `k8s-live` of .github/workflows/ci.yml installs the pinned tools).
#
# Needs on PATH: kind, kubectl, jq, docker, and (in the environment) the pins that ci.yml's
# `install pinned ...` steps export:
#   RW_NODE_IMAGE  the kind node image, by digest      RW_BUSYBOX    the busybox the test images use, by digest
#   RW_HELM3_DIR   a directory holding a Helm 3 `helm`  RW_HELM4_DIR  a directory holding a Helm 4 `helm`
# Optional: RW_ACTION_DIR (default actions/roll-k8s-workload of this checkout), RW_WORK (scratch
# directory; default $RUNNER_TEMP or .scratch), RW_KEEP_CLUSTER=1 (leave the cluster up).
#
# Every case asserts the action's exit code, its outputs `state` and `verified`, and the real object
# read back from the cluster. It keeps going after a failed case, prints the action's log for each
# failed one, and exits non-zero when any case failed or when the number of cases examined is not
# EXPECTED_CASES (so a case that silently stopped running is a failure, not a pass).
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ACTION_DIR="${RW_ACTION_DIR:-$ROOT/actions/roll-k8s-workload}"
WORK="${RW_WORK:-${RUNNER_TEMP:-$ROOT/.scratch}/k8s-live}"
CHART_DIR="$ROOT/tests/live/chart"
WRAPPER_DIR="$ROOT/tests/live/bin"
CLUSTER=rw-live
# 12 kubectl cases + 2 cases of kubectl and kubelet behaviour (not of the action) + 3 Helm cases for each
# of Helm 3 and Helm 4 + 3 Helm 3 only (ReplicaSets forbidden, --wait=false on line 2, dry run).
EXPECTED_CASES=23

: "${RW_NODE_IMAGE:?RW_NODE_IMAGE is not set (the kind node image, by digest)}"
: "${RW_BUSYBOX:?RW_BUSYBOX is not set (busybox, by digest)}"
: "${RW_HELM3_DIR:?RW_HELM3_DIR is not set}"
: "${RW_HELM4_DIR:?RW_HELM4_DIR is not set}"

IMG_G1=rwlive/good:g1   # the earlier, healthy image
IMG_G2=rwlive/good:g2   # the new healthy image
IMG_G3=rwlive/good:g3   # "somebody else's" healthy image
IMG_SIDE=rwlive/good:side
IMG_B1=rwlive/bad:b1    # a broken image: its command is `false`
IMG_B2=rwlive/bad:b2

REAL_KUBECTL="$(command -v kubectl)"
ORIG_PATH="$PATH"
kc() { "$REAL_KUBECTL" "$@"; }

TOTAL=0
PASSED=0
FAILED_IDS=()
CASE_ID=""
CASE_DIR=""
CASE_CHECKS=0
CASE_FAILS=()
ACTION_RC=0

say() { printf '%s\n' "$*"; }

# ---------------------------------------------------------------- assertions

expect() { # label actual expected
  CASE_CHECKS=$((CASE_CHECKS + 1))
  [ "$2" = "$3" ] || CASE_FAILS+=("$1: expected '$3', got '$2'")
}
expect_nonzero() { # label value
  CASE_CHECKS=$((CASE_CHECKS + 1))
  [ "$2" != 0 ] || CASE_FAILS+=("$1: expected a non-zero value, got 0")
}
expect_in() { # label file fixed-string
  CASE_CHECKS=$((CASE_CHECKS + 1))
  grep -qF -- "$3" "$2" 2>/dev/null || CASE_FAILS+=("$1: '$3' not found in $(basename "$2")")
}
expect_not_in() { # label file fixed-string
  CASE_CHECKS=$((CASE_CHECKS + 1))
  if grep -qF -- "$3" "$2" 2>/dev/null; then CASE_FAILS+=("$1: '$3' found in $(basename "$2")"); fi
}
expect_true() { # label command...  (the command is the condition)
  local label="$1"; shift
  CASE_CHECKS=$((CASE_CHECKS + 1))
  "$@" || CASE_FAILS+=("$label: condition false: $*")
}

# Poll a condition, never sleep blind: wait_until SECONDS command...
wait_until() {
  local end=$(($(date +%s) + $1)); shift
  until "$@" >/dev/null 2>&1; do
    [ "$(date +%s)" -lt "$end" ] || return 1
    sleep 1
  done
}

verb_count() { grep -c "^$1 " "$CASE_DIR/kubectl.log" 2>/dev/null || true; }
out() { { grep "^$1=" "$CASE_DIR/gh_output" 2>/dev/null || true; } | tail -1 | cut -d= -f2-; }

# ---------------------------------------------------------------- reading the real objects

dget() { kc -n "$1" get deployment api -o json; }
live_image() { dget "$1" | jq -r '.spec.template.spec.containers[] | select(.name=="api") | .image'; }
# APP_VERSION of the regular containers and, with `all`, of the init container too.
live_envs() { # all|containers ns
  local sel='.spec.template.spec | (.containers[], ((.initContainers // [])[]))'
  [ "$1" = containers ] && sel='.spec.template.spec | .containers[]'
  dget "$2" | jq -r "[$sel | {n: .name, v: (((.env // []) | map(select(.name==\"APP_VERSION\")) | .[0].value) // \"-\")}] | map(\"\\(.n)=\\(.v)\") | join(\",\")"
}
annotation() { dget "$1" | jq -r '.metadata.annotations["jgd.dev/commit"] // ""'; }
deployment_complete() { # the four-field test of the doc, plus every replica asked for
  dget "$1" | jq -e '.status.observedGeneration >= .metadata.generation and (.status.updatedReplicas // 0) == .spec.replicas and (.status.replicas // 0) == (.status.updatedReplicas // 0) and (.status.availableReplicas // 0) == (.status.updatedReplicas // 0)' >/dev/null
}
progressing_reason() { dget "$1" | jq -r '[.status.conditions[]? | select(.type=="Progressing") | .reason] | .[0] // ""'; }
pod_uids() { kc -n "$1" get pods -l app=api -o json | jq -r '[.items[] | select(.metadata.deletionTimestamp==null) | .metadata.uid] | sort | join(",")'; }
# "<how many of the given pods still exist> <their total restart count>"
pods_state() { # ns uids
  kc -n "$1" get pods -l app=api -o json | jq -r --arg u "$2" '($u | split(",")) as $ids | [.items[] | select(.metadata.deletionTimestamp==null) | select(.metadata.uid as $x | $ids | index($x)) | ([.status.containerStatuses[]?.restartCount] | add // 0)] | "\(length) \(add // 0)"'
}
rollout_started() { [ "$(progressing_reason "$1")" != NewReplicaSetAvailable ]; }
deadline_exceeded() { [ "$(progressing_reason "$1")" = ProgressDeadlineExceeded ]; }

# ---------------------------------------------------------------- building the scene

deploy_manifest() { # ns image strategy history-limit progress-deadline
  local history="" deadline=""
  [ -z "${4:-}" ] || history="  revisionHistoryLimit: $4"
  [ -z "${5:-}" ] || deadline="  progressDeadlineSeconds: $5"
  cat <<EOF
apiVersion: apps/v1
kind: Deployment
metadata: {name: api, namespace: $1}
spec:
  replicas: 2
  strategy: {type: ${3:-RollingUpdate}}
${history}
${deadline}
  selector: {matchLabels: {app: api}}
  template:
    metadata: {labels: {app: api}}
    spec:
      terminationGracePeriodSeconds: 1
      initContainers:
        - {name: init, image: $IMG_SIDE, command: ["true"], env: [{name: APP_VERSION, value: v0}]}
      containers:
        - name: api
          image: $2
          env: [{name: APP_VERSION, value: v0}]
          readinessProbe: {exec: {command: ["test", "-f", "/ready"]}, periodSeconds: 1}
        - name: sidecar
          image: $IMG_SIDE
          env: [{name: APP_VERSION, value: v0}]
          readinessProbe: {exec: {command: ["test", "-f", "/ready"]}, periodSeconds: 1}
EOF
}

# A namespace and a healthy Deployment `api` (2 replicas) on the earlier image.
setup_deployment() { # ns [strategy] [history-limit] [progress-deadline]
  kc create namespace "$1" >/dev/null || CASE_FAILS+=("setup: namespace $1 not created")
  deploy_manifest "$1" "$IMG_G1" "${2:-RollingUpdate}" "${3:-}" "${4:-}" | kc apply -f - >/dev/null \
    || CASE_FAILS+=("setup: deployment not applied")
  kc -n "$1" rollout status deployment/api --timeout=120s >/dev/null 2>&1 \
    || CASE_FAILS+=("setup: deployment never became ready")
}

# A service account limited to the given Role rules, and a kubeconfig that logs in as it.
limited_kubeconfig() { # ns file rules(one flow-style YAML item per line)
  local ns="$1" file="$2" rules="$3" server ca token
  kc -n "$ns" create serviceaccount limited >/dev/null
  kc -n "$ns" apply -f - >/dev/null <<EOF
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: {name: limited, namespace: $ns}
rules:
$rules
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: {name: limited, namespace: $ns}
roleRef: {apiGroup: rbac.authorization.k8s.io, kind: Role, name: limited}
subjects: [{kind: ServiceAccount, name: limited, namespace: $ns}]
EOF
  server="$(kc config view --minify -o jsonpath='{.clusters[0].cluster.server}')"
  ca="$(kc config view --raw --minify -o jsonpath='{.clusters[0].cluster.certificate-authority-data}')"
  token="$(kc -n "$ns" create token limited --duration=1h)"
  cat >"$file" <<EOF
apiVersion: v1
kind: Config
clusters: [{name: kind, cluster: {server: "$server", certificate-authority-data: "$ca"}}]
users: [{name: limited, user: {token: "$token"}}]
contexts: [{name: limited, context: {cluster: kind, user: limited, namespace: $ns}}]
current-context: limited
EOF
}
# get and patch on deployments, but no list or watch.
RULES_GET_PATCH='  - {apiGroups: ["apps"], resources: ["deployments"], verbs: ["get", "patch"]}'
# Everything a Helm install of the tiny chart needs, except any read access to ReplicaSets.
RULES_HELM_NO_RS='  - {apiGroups: [""], resources: ["secrets"], verbs: ["get", "list", "create", "update", "delete"]}
  - {apiGroups: [""], resources: ["pods"], verbs: ["get", "list", "watch"]}
  - {apiGroups: ["apps"], resources: ["deployments"], verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]}'

# ---------------------------------------------------------------- running the action

# run_roll NS [NAME=value ...]: the kubectl script with today's env names (D's) plus overrides.
run_roll() {
  local ns="$1"; shift
  : >"$CASE_DIR/gh_output"; : >"$CASE_DIR/gh_summary"
  env MODE=roll DEPLOY_METHOD=kubectl OPERATION=deploy WORKLOAD_TYPE=deployment DRY_RUN=false \
    SVC=api NS="$ns" APP_VERSION="" COMMIT="" \
    ROLLOUT_TIMEOUT_SECONDS=30 UNDO_ON_FAILURE=true JOB_TIMEOUT_MINUTES=30 STARTED_AT="$(date +%s)" \
    GITHUB_OUTPUT="$CASE_DIR/gh_output" GITHUB_STEP_SUMMARY="$CASE_DIR/gh_summary" "$@" \
    bash "$ACTION_DIR/roll-kubectl.sh" >"$CASE_DIR/log" 2>&1
  ACTION_RC=$?
}

# run_helm NS RELEASE [NAME=value ...]
run_helm() {
  local ns="$1" rel="$2"; shift 2
  : >"$CASE_DIR/gh_output"; : >"$CASE_DIR/gh_summary"
  env MODE=roll DEPLOY_METHOD=helm OPERATION=deploy WORKLOAD_TYPE=deployment DRY_RUN=false \
    SVC="$rel" NS="$ns" RELEASE="$rel" CHART="$CHART_DIR" VALUES="" EXTRA="" APP_VERSION="" COMMIT="" \
    ROLLOUT_TIMEOUT_SECONDS=30 UNDO_ON_FAILURE=true JOB_TIMEOUT_MINUTES=30 STARTED_AT="$(date +%s)" \
    GITHUB_OUTPUT="$CASE_DIR/gh_output" GITHUB_STEP_SUMMARY="$CASE_DIR/gh_summary" "$@" \
    bash "$ACTION_DIR/roll-helm.sh" >"$CASE_DIR/log" 2>&1
  ACTION_RC=$?
}

check_outcome() { # state verified zero|nonzero
  expect "state" "$(out state)" "$1"
  expect "verified" "$(out verified)" "$2"
  if [ "$3" = zero ]; then expect "exit code" "$ACTION_RC" 0; else expect_nonzero "exit code" "$ACTION_RC"; fi
}

# ---------------------------------------------------------------- the kubectl cases

case_healthy() {
  local ns=$CASE_ID
  setup_deployment "$ns"
  run_roll "$ns" IMAGE="$IMG_G2" APP_VERSION=v1 COMMIT=c-healthy ROLLOUT_TIMEOUT_SECONDS=60
  check_outcome rolled-out true zero
  expect "image on the object" "$(live_image "$ns")" "$IMG_G2"
  expect "APP_VERSION on the containers" "$(live_envs containers "$ns")" "api=v1,sidecar=v1"
  expect "annotation" "$(annotation "$ns")" c-healthy
  expect "output image" "$(out image)" "$IMG_G2"
  expect "output previous_image" "$(out previous_image)" "$IMG_G1"
  expect "no patch" "$(verb_count patch)" 0
  expect_in "step summary" "$CASE_DIR/gh_summary" "### Rollout"
  expect_true "rollout complete" deployment_complete "$ns"
}

# The case the plan names first: a broken image ends `undone` with the earlier image AND APP_VERSION
# back on every container, and the old pods were never restarted.
case_broken_is_undone() {
  local ns=$CASE_ID before
  setup_deployment "$ns"
  before="$(pod_uids "$ns")"
  run_roll "$ns" IMAGE="$IMG_B1" APP_VERSION=v1 COMMIT=c-undo
  check_outcome undone false nonzero
  expect "image on the object" "$(live_image "$ns")" "$IMG_G1"
  expect "APP_VERSION on every container" "$(live_envs all "$ns")" "api=v0,sidecar=v0,init=v0"
  expect "annotation" "$(annotation "$ns")" ""
  expect "output image" "$(out image)" "$IMG_G1"
  expect "output previous_image" "$(out previous_image)" "$IMG_G1"
  expect "one patch" "$(verb_count patch)" 1
  expect "old pods still there, never restarted" "$(pods_state "$ns" "$before")" "2 0"
  expect_true "healthy again" wait_until 60 deployment_complete "$ns"
}

# A change lands between the read and the undo (the wrapper makes it repeatable): the real API server
# rejects the whole patch, the other image stays, and APP_VERSION is NOT restored (all or nothing).
case_change_before_undo() {
  local ns=$CASE_ID
  setup_deployment "$ns"
  echo "-n $ns set image deployment/api api=$IMG_G3" >"$RW_HOOK_DIR/on-patch"
  run_roll "$ns" IMAGE="$IMG_B1" APP_VERSION=v1 COMMIT=c-supersede
  check_outcome superseded false nonzero
  expect "the other image is untouched" "$(live_image "$ns")" "$IMG_G3"
  expect "APP_VERSION not restored" "$(live_envs containers "$ns")" "api=v1,sidecar=v1"
  expect "one patch" "$(verb_count patch)" 1
  expect_in "the change landed first" "$CASE_DIR/kubectl.log" "hook-fired on-patch"
  expect "annotation" "$(annotation "$ns")" ""
}

# A second change made during the wait: superseded, nothing undone.
case_change_during_wait() {
  local ns=$CASE_ID
  setup_deployment "$ns"
  echo "-n $ns set image deployment/api api=$IMG_G3" >"$RW_HOOK_DIR/on-rollout-status"
  run_roll "$ns" IMAGE="$IMG_B1" COMMIT=c-during
  check_outcome superseded false nonzero
  expect "the other image is untouched" "$(live_image "$ns")" "$IMG_G3"
  expect "no patch" "$(verb_count patch)" 0
  expect_in "the change landed during the wait" "$CASE_DIR/kubectl.log" "hook-fired on-rollout-status"
  expect "annotation" "$(annotation "$ns")" ""
}

# A Deployment already failing before the run: no undo, however the new image fares.
case_already_failing() {
  local ns=$CASE_ID
  setup_deployment "$ns"
  kc -n "$ns" set image deployment/api "api=$IMG_B1" >/dev/null
  expect_true "the earlier rollout is stuck" wait_until 60 rollout_started "$ns"
  run_roll "$ns" IMAGE="$IMG_B2" COMMIT=c-failing
  check_outcome failed false nonzero
  expect "no patch" "$(verb_count patch)" 0
  expect "image is this run's" "$(live_image "$ns")" "$IMG_B2"
  expect_in "rule 2 sentence" "$CASE_DIR/log" "already not healthy before this run began"
  expect_not_in "no by-hand command" "$CASE_DIR/log" "put it back by hand"
  expect "annotation" "$(annotation "$ns")" ""
}

# An old ProgressDeadlineExceeded is still on the Deployment while healthy pods roll: no early failure.
case_old_deadline_while_healthy() {
  local ns=$CASE_ID
  setup_deployment "$ns" RollingUpdate "" 10
  kc -n "$ns" set image deployment/api "api=$IMG_B1" >/dev/null
  expect_true "the old deadline is on the Deployment" wait_until 90 deadline_exceeded "$ns"
  run_roll "$ns" IMAGE="$IMG_G2" COMMIT=c-olddeadline ROLLOUT_TIMEOUT_SECONDS=90
  check_outcome rolled-out true zero
  expect "image on the object" "$(live_image "$ns")" "$IMG_G2"
  expect "no patch" "$(verb_count patch)" 0
  expect "annotation" "$(annotation "$ns")" c-olddeadline
}

# The first `rollout status` fails once at once (an API blip): the wait resumes.
case_api_blip() {
  local ns=$CASE_ID
  setup_deployment "$ns"
  : >"$RW_HOOK_DIR/fail-rollout-status"
  run_roll "$ns" IMAGE="$IMG_G2" COMMIT=c-blip ROLLOUT_TIMEOUT_SECONDS=60
  check_outcome rolled-out true zero
  expect_in "the blip happened" "$CASE_DIR/kubectl.log" "hook-fired fail-rollout-status"
  CASE_CHECKS=$((CASE_CHECKS + 1))
  [ "$(verb_count rollout-status)" -ge 2 ] || CASE_FAILS+=("rollout status was called $(verb_count rollout-status) time(s), expected at least 2")
  expect "no patch" "$(verb_count patch)" 0
  expect "image on the object" "$(live_image "$ns")" "$IMG_G2"
}

# A service account without list/watch: `rollout status` cannot confirm, so a healthy rollout is
# `unverified`, and a broken one is still `undone` (the undo needs only get and patch).
case_no_list_watch_healthy() {
  local ns=$CASE_ID kcfg="$CASE_DIR/limited.kubeconfig"
  setup_deployment "$ns"
  limited_kubeconfig "$ns" "$kcfg" "$RULES_GET_PATCH"
  run_roll "$ns" KUBECONFIG="$kcfg" IMAGE="$IMG_G2" COMMIT=c-nolw JOB_TIMEOUT_MINUTES=2
  check_outcome unverified false nonzero
  expect "image on the object" "$(live_image "$ns")" "$IMG_G2"
  expect "no patch" "$(verb_count patch)" 0
  expect "annotation" "$(annotation "$ns")" ""
}

case_no_list_watch_broken() {
  local ns=$CASE_ID kcfg="$CASE_DIR/limited.kubeconfig"
  setup_deployment "$ns"
  limited_kubeconfig "$ns" "$kcfg" "$RULES_GET_PATCH"
  run_roll "$ns" KUBECONFIG="$kcfg" IMAGE="$IMG_B1" APP_VERSION=v1 COMMIT=c-nolw2 JOB_TIMEOUT_MINUTES=2
  check_outcome undone false nonzero
  expect "image on the object" "$(live_image "$ns")" "$IMG_G1"
  expect "APP_VERSION on every container" "$(live_envs all "$ns")" "api=v0,sidecar=v0,init=v0"
  expect "one patch" "$(verb_count patch)" 1
  expect_true "healthy again" wait_until 60 deployment_complete "$ns"
}

# Recreate: the old pods stop first, so the undo cannot prevent the outage but must still end healthy.
case_recreate() {
  local ns=$CASE_ID
  setup_deployment "$ns" Recreate
  run_roll "$ns" IMAGE="$IMG_B1" APP_VERSION=v1 COMMIT=c-recreate
  check_outcome undone false nonzero
  expect "image on the object" "$(live_image "$ns")" "$IMG_G1"
  expect "APP_VERSION on every container" "$(live_envs all "$ns")" "api=v0,sidecar=v0,init=v0"
  expect_true "healthy again" wait_until 90 deployment_complete "$ns"
}

# revisionHistoryLimit 0: the undo uses the before picture, not ReplicaSet history.
case_history_limit_zero() {
  local ns=$CASE_ID
  setup_deployment "$ns" RollingUpdate 0
  run_roll "$ns" IMAGE="$IMG_B1" APP_VERSION=v1 COMMIT=c-history
  check_outcome undone false nonzero
  expect "image on the object" "$(live_image "$ns")" "$IMG_G1"
  expect "APP_VERSION on every container" "$(live_envs all "$ns")" "api=v0,sidecar=v0,init=v0"
  expect_true "healthy again" wait_until 60 deployment_complete "$ns"
}

# The settle check after a missed-deadline undo: the Deployment reports ProgressDeadlineExceeded, which
# ends the wait early and triggers the undo; right after the patch the old condition can still be on the
# Deployment, and the settle check must not stop on it (it ends only on a pass or on the time).
case_settle_after_missed_deadline() {
  local ns=$CASE_ID w
  setup_deployment "$ns" RollingUpdate "" 10
  run_roll "$ns" IMAGE="$IMG_B1" APP_VERSION=v1 COMMIT=c-settle ROLLOUT_TIMEOUT_SECONDS=120
  check_outcome undone false nonzero
  expect "image on the object" "$(live_image "$ns")" "$IMG_G1"
  expect "APP_VERSION on every container" "$(live_envs all "$ns")" "api=v0,sidecar=v0,init=v0"
  w="$(out waited_seconds)"
  CASE_CHECKS=$((CASE_CHECKS + 1))
  if [[ "$w" =~ ^[0-9]+$ ]] && [ "$w" -lt 100 ]; then :; else CASE_FAILS+=("waited_seconds '$w': the missed deadline should end the wait well before 120 s"); fi
  expect_true "healthy again" wait_until 60 deployment_complete "$ns"
}

# ---------------------------------------------------------------- the Helm cases

helm_history() { helm history "$2" --namespace "$1" --max 20 -o json; }
helm_rev_count() { helm_history "$1" "$2" | jq 'length'; }
helm_last() { helm_history "$1" "$2" | jq -r ".[-1].$3"; }
helm_install() { # ns release image: a direct, waited install of the tiny chart
  helm upgrade --install "$2" "$CHART_DIR" --namespace "$1" --set "image=$3" --wait --timeout 90s >"$CASE_DIR/setup-helm.log" 2>&1
}
helm_pending() { [ "$(helm_last "$1" "$2" status)" = pending-upgrade ]; }
helm_ready() { # ns release
  kc -n "$1" get deployment "$2" -o json | jq -e '(.status.availableReplicas // 0) == .spec.replicas and .status.observedGeneration >= .metadata.generation' >/dev/null
}
helm_image() { kc -n "$1" get deployment "$2" -o json | jq -r '.spec.template.spec.containers[0].image'; }

case_helm_first_install() {
  local ns=$CASE_ID rel=app
  kc create namespace "$ns" >/dev/null
  run_helm "$ns" "$rel" IMAGE="$IMG_G1" ROLLOUT_TIMEOUT_SECONDS=60
  check_outcome rolled-out true zero
  expect "revisions" "$(helm_rev_count "$ns" "$rel")" 1
  expect "newest revision" "$(helm_last "$ns" "$rel" status)" deployed
  expect "image on the object" "$(helm_image "$ns" "$rel")" "$IMG_G1"
}

# A failed upgrade is red, nothing is rolled back, and the printed command names the right revision and
# works when typed.
case_helm_failed_upgrade() {
  local ns=$CASE_ID rel=app cmd
  kc create namespace "$ns" >/dev/null
  helm_install "$ns" "$rel" "$IMG_G1" || CASE_FAILS+=("setup: helm install failed")
  run_helm "$ns" "$rel" IMAGE="$IMG_B1" ROLLOUT_TIMEOUT_SECONDS=30
  check_outcome failed false nonzero
  expect "revisions (nothing rolled back)" "$(helm_rev_count "$ns" "$rel")" 2
  expect "newest revision" "$(helm_last "$ns" "$rel" status)" failed
  expect "the broken image is still on the object" "$(helm_image "$ns" "$rel")" "$IMG_B1"
  cmd="$(grep -o 'helm rollback [^`"]*' "$CASE_DIR/log" | grep -- '--namespace' | head -1 | sed 's/[. ]*$//')"
  expect_in "printed command names revision 1" <(printf '%s\n' "$cmd") "helm rollback $rel 1 "
  expect_in "printed command carries the namespace" <(printf '%s\n' "$cmd") "--namespace $ns"
  if [ -n "$cmd" ] && bash -c "$cmd" >"$CASE_DIR/typed.log" 2>&1; then
    expect "typed command: newest revision" "$(helm_last "$ns" "$rel" status)" deployed
    expect "typed command: revisions" "$(helm_rev_count "$ns" "$rel")" 3
    expect "typed command: image on the object" "$(helm_image "$ns" "$rel")" "$IMG_G1"
    expect_true "typed command: healthy again" wait_until 60 helm_ready "$ns" "$rel"
  else
    CASE_FAILS+=("the printed command did not run: '$cmd' ($(tail -2 "$CASE_DIR/typed.log" 2>/dev/null | tr '\n' ' '))")
  fi
}

# A busy release is waited for: another upgrade holds it (pending-upgrade) while the action starts.
case_helm_busy_release() {
  local ns=$CASE_ID rel=app bg t0 took
  kc create namespace "$ns" >/dev/null
  helm_install "$ns" "$rel" "$IMG_G1" || CASE_FAILS+=("setup: helm install failed")
  helm upgrade "$rel" "$CHART_DIR" --namespace "$ns" --set "image=$IMG_B1" --wait --timeout 40s >"$CASE_DIR/holder.log" 2>&1 &
  bg=$!
  expect_true "the holder has the release" wait_until 30 helm_pending "$ns" "$rel"
  t0=$(date +%s)
  run_helm "$ns" "$rel" IMAGE="$IMG_G2" ROLLOUT_TIMEOUT_SECONDS=60
  took=$(($(date +%s) - t0))
  wait "$bg" 2>/dev/null
  check_outcome rolled-out true zero
  CASE_CHECKS=$((CASE_CHECKS + 1))
  [ "$took" -ge 10 ] || CASE_FAILS+=("the run took ${took} s: it did not wait for the busy release")
  expect "newest revision" "$(helm_last "$ns" "$rel" status)" deployed
  expect "image on the object" "$(helm_image "$ns" "$rel")" "$IMG_G2"
}

# Helm 3 only: an identity that cannot read ReplicaSets applies the release but cannot check it.
case_helm_no_replicasets() {
  local ns=$CASE_ID rel=app kcfg="$CASE_DIR/limited.kubeconfig"
  kc create namespace "$ns" >/dev/null
  limited_kubeconfig "$ns" "$kcfg" "$RULES_HELM_NO_RS"
  run_helm "$ns" "$rel" KUBECONFIG="$kcfg" IMAGE="$IMG_G1" ROLLOUT_TIMEOUT_SECONDS=30
  check_outcome unverified false nonzero
  expect "revisions" "$(helm_rev_count "$ns" "$rel")" 1
  expect "the Deployment was applied" "$(helm_image "$ns" "$rel")" "$IMG_G1"
  expect_in "the message names ReplicaSets" "$CASE_DIR/log" "ReplicaSets"
}

# Helm 3 only: a --wait=false on the SECOND line of helm_extra_args turns waiting off.
case_helm_wait_false_line2() {
  local ns=$CASE_ID rel=app
  kc create namespace "$ns" >/dev/null
  run_helm "$ns" "$rel" IMAGE="$IMG_G1" ROLLOUT_TIMEOUT_SECONDS=30 EXTRA=$'--description live\n--wait=false'
  check_outcome not-waited false zero
  expect "revisions" "$(helm_rev_count "$ns" "$rel")" 1
  expect_in "the warning names the flag" "$CASE_DIR/log" "--wait=false"
}

# Helm 3 only: a dry run prints the rendered manifest (between stop-commands lines) and changes nothing.
case_helm_dry_run() {
  local ns=$CASE_ID rel=app
  kc create namespace "$ns" >/dev/null
  run_helm "$ns" "$rel" IMAGE="$IMG_G1" DRY_RUN=true
  check_outcome dry-run false zero
  expect_in "the manifest is in the log" "$CASE_DIR/log" "kind: Deployment"
  expect_in "inside a stop-commands block" "$CASE_DIR/log" "::stop-commands::"
  expect "no release was created" "$(helm history "$rel" --namespace "$ns" -o json 2>&1 | grep -c 'release: not found')" 1
}

# ---------------------------------------------------------------- kubectl and kubelet behaviour
# These two cases test kubectl and the kubelet, not the action: callers of the action rely on both.

# `kubectl get <absent> --ignore-not-found -o json` is a clean "not there" (exit 0, nothing printed), and
# the same call by an identity that may not read the kind is an error, not a "not there".
case_get_absent_ignore_not_found() {
  local ns=$CASE_ID rc=0 got err="$CASE_DIR/get.err" kcfg="$CASE_DIR/limited.kubeconfig"
  kc create namespace "$ns" >/dev/null
  got="$(kc -n "$ns" get deployment absent --ignore-not-found -o json 2>"$err")" || rc=$?
  expect "exit code for an absent object" "$rc" 0
  expect "output for an absent object" "$got" ""
  limited_kubeconfig "$ns" "$kcfg" '  - {apiGroups: [""], resources: ["configmaps"], verbs: ["get"]}'
  rc=0
  got="$("$REAL_KUBECTL" --kubeconfig "$kcfg" -n "$ns" get deployment absent --ignore-not-found -o json 2>"$err")" || rc=$?
  expect_nonzero "exit code for an identity that may not read" "$rc"
  expect "no object printed for that identity" "$got" ""
  expect_in "the refusal says forbidden" "$err" "forbidden"
}

# An image written name:tag@sha256:<digest> is pulled by the node itself, by the digest (the tag is not
# consulted), and the pod's imageID carries that digest.
case_image_tag_and_digest() {
  local ns=$CASE_ID digest="${RW_BUSYBOX#*@}" image pod id
  image="busybox:1.37@$digest"
  kc create namespace "$ns" >/dev/null
  kc -n "$ns" apply -f - >/dev/null <<EOF
apiVersion: apps/v1
kind: Deployment
metadata: {name: api, namespace: $ns}
spec:
  replicas: 1
  selector: {matchLabels: {app: api}}
  template:
    metadata: {labels: {app: api}}
    spec:
      terminationGracePeriodSeconds: 1
      containers:
        - {name: api, image: "$image", imagePullPolicy: IfNotPresent, command: ["sleep", "3600"]}
EOF
  expect_true "rollout complete" kc -n "$ns" rollout status deployment/api --timeout=180s
  expect "image on the object" "$(live_image "$ns")" "$image"
  pod="$(kc -n "$ns" get pods -l app=api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)"
  id="$(kc -n "$ns" get pod "$pod" -o jsonpath='{.status.containerStatuses[0].imageID}' 2>/dev/null)"
  case "$id" in
    *"$digest"*) expect "the pod's imageID carries the digest" ok ok ;;
    *) expect "the pod's imageID carries the digest" "$id" "...$digest" ;;
  esac
}

# ---------------------------------------------------------------- the runner

run_case() { # id description function
  CASE_ID="$1"; CASE_DIR="$WORK/cases/$1"
  CASE_CHECKS=0; CASE_FAILS=()
  rm -rf "$CASE_DIR"; mkdir -p "$CASE_DIR/hooks"
  export RW_HOOK_DIR="$CASE_DIR/hooks" RW_KUBECTL_LOG="$CASE_DIR/kubectl.log"
  : >"$RW_KUBECTL_LOG"
  TOTAL=$((TOTAL + 1))
  "$3"
  if [ "${#CASE_FAILS[@]}" -eq 0 ]; then
    PASSED=$((PASSED + 1))
    say "PASS  $1: $2 ($CASE_CHECKS checks)"
  else
    FAILED_IDS+=("$1")
    say "FAIL  $1: $2"
    local f
    for f in "${CASE_FAILS[@]}"; do say "        - $f"; done
    say "::group::action log for $1 (exit code $ACTION_RC, outputs: $(tr '\n' ' ' <"$CASE_DIR/gh_output" 2>/dev/null))"
    cat "$CASE_DIR/log" 2>/dev/null
    say "--- kubectl calls the action made ---"
    cut -c1-300 "$CASE_DIR/kubectl.log"
    say "::endgroup::"
  fi
  kc delete namespace "$1" --wait=false >/dev/null 2>&1 || true
}

use_helm() { # 3|4
  local dir="$RW_HELM3_DIR"
  [ "$1" = 4 ] && dir="$RW_HELM4_DIR"
  export PATH="$WRAPPER_DIR:$dir:$ORIG_PATH"
  case "$(helm version --short 2>/dev/null)" in
    v"$1".*) ;;
    *) say "::error::the helm on PATH is not Helm $1: $(helm version --short 2>&1)"; exit 2 ;;
  esac
}

prepare() {
  local cmd
  for cmd in kind kubectl jq docker; do
    command -v "$cmd" >/dev/null || { say "::error::$cmd is not installed"; exit 2; }
  done
  [ -f "$ACTION_DIR/roll-kubectl.sh" ] && [ -f "$ACTION_DIR/roll-helm.sh" ] \
    || { say "::error::the action's scripts are not in $ACTION_DIR"; exit 2; }
  mkdir -p "$WORK/cases"
  chmod +x "$WRAPPER_DIR/kubectl"
  export RW_REAL_KUBECTL="$REAL_KUBECTL"
  export KUBECONFIG="$WORK/admin.kubeconfig"
  say "tools: $(kind version | head -1); kubectl $(kc version --client -o json | jq -r .clientVersion.gitVersion); $("$RW_HELM3_DIR/helm" version --short); $("$RW_HELM4_DIR/helm" version --short)"

  docker build -q --build-arg "BASE=$RW_BUSYBOX" -t "$IMG_G1" "$ROOT/tests/live/images/good" >/dev/null || exit 2
  docker build -q --build-arg "BASE=$RW_BUSYBOX" -t "$IMG_B1" "$ROOT/tests/live/images/bad" >/dev/null || exit 2
  local t
  for t in "$IMG_G2" "$IMG_G3" "$IMG_SIDE"; do docker tag "$IMG_G1" "$t"; done
  docker tag "$IMG_B1" "$IMG_B2"

  kind delete cluster --name "$CLUSTER" >/dev/null 2>&1 || true
  kind create cluster --name "$CLUSTER" --image "$RW_NODE_IMAGE" --wait 180s --kubeconfig "$KUBECONFIG" || exit 2
  [ "${RW_KEEP_CLUSTER:-}" = 1 ] || trap 'kind delete cluster --name "$CLUSTER" >/dev/null 2>&1' EXIT
  kind load docker-image --name "$CLUSTER" "$IMG_G1" "$IMG_G2" "$IMG_G3" "$IMG_SIDE" "$IMG_B1" "$IMG_B2" || exit 2

  # kubectl must be within one minor version of the server.
  local c s
  c="$(kc version -o json | jq -r '.clientVersion.minor' | tr -dc 0-9)"
  s="$(kc version -o json | jq -r '.serverVersion.minor' | tr -dc 0-9)"
  say "kubectl minor $c, server minor $s"
  if [ -z "$c" ] || [ -z "$s" ] || [ "$((c - s))" -gt 1 ] || [ "$((s - c))" -gt 1 ]; then
    say "::error::kubectl (minor '$c') is not within one minor of the server (minor '$s')"; exit 2
  fi
}

main() {
  prepare
  export PATH="$WRAPPER_DIR:$RW_HELM3_DIR:$ORIG_PATH"

  run_case healthy "a healthy image ends rolled-out" case_healthy
  run_case broken-undone "a broken image is undone: image and APP_VERSION back, old pods untouched" case_broken_is_undone
  run_case change-before-undo "a change between the read and the undo: the server rejects the patch, superseded" case_change_before_undo
  run_case change-during-wait "a second change during the wait: superseded, nothing undone" case_change_during_wait
  run_case already-failing "a Deployment already failing before the run is not undone" case_already_failing
  run_case old-deadline "an old ProgressDeadlineExceeded while healthy pods roll: no early failure" case_old_deadline_while_healthy
  run_case api-blip "a wrapper fails the first rollout status once: the wait resumes" case_api_blip
  run_case no-list-watch-healthy "no list/watch: a healthy rollout is unverified" case_no_list_watch_healthy
  run_case no-list-watch-broken "no list/watch: a broken rollout is undone" case_no_list_watch_broken
  run_case recreate "Recreate strategy: a broken image is undone" case_recreate
  run_case history-zero "revisionHistoryLimit 0: a broken image is undone" case_history_limit_zero
  run_case settle-deadline "the settle check after a missed-deadline undo is not ended by the old condition" case_settle_after_missed_deadline
  run_case get-absent "kubectl get of an absent object with --ignore-not-found: exit 0, empty; an identity that may not read still fails" case_get_absent_ignore_not_found
  run_case image-tag-digest "an image written name:tag@digest is pulled by the node, and the pod's imageID carries the digest" case_image_tag_and_digest

  local v
  for v in 3 4; do
    use_helm "$v"
    run_case "helm$v-first-install" "Helm $v: a first install is rolled-out" case_helm_first_install
    run_case "helm$v-failed-upgrade" "Helm $v: a failed upgrade is red, not rolled back, and the printed command works" case_helm_failed_upgrade
    run_case "helm$v-busy-release" "Helm $v: a busy release is waited for" case_helm_busy_release
    if [ "$v" = 3 ]; then
      run_case helm3-no-replicasets "Helm 3: no read access to ReplicaSets gives unverified" case_helm_no_replicasets
      run_case helm3-wait-false-line2 "Helm 3: --wait=false on the second line of helm_extra_args gives not-waited" case_helm_wait_false_line2
      run_case helm3-dry-run "Helm 3: a dry run prints the manifest and changes nothing" case_helm_dry_run
    fi
  done

  say ""
  say "examined $TOTAL cases (expected $EXPECTED_CASES): $PASSED passed, $((TOTAL - PASSED)) failed"
  [ "${#FAILED_IDS[@]}" -eq 0 ] || say "failed: ${FAILED_IDS[*]}"
  if [ "$TOTAL" -ne "$EXPECTED_CASES" ]; then
    say "::error::examined $TOTAL cases, expected $EXPECTED_CASES"
    return 1
  fi
  [ "$PASSED" -eq "$TOTAL" ]
}

main "$@"
