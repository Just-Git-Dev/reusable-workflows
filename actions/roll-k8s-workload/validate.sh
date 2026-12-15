#!/usr/bin/env bash
# actions/roll-k8s-workload, step "Validate rollout inputs" (docs/roll-k8s-workload.md, Inputs).
# Reads MODE, OPERATION, DEPLOY_METHOD, WORKLOAD_TYPE, CHART, ROLLOUT_TIMEOUT_SECONDS, UNDO_ON_FAILURE, DRY_RUN,
# NS and (kubectl) SVC in both modes and, under mode roll on the kubectl path, IMAGE. Under mode validate on the
# Helm path it also reads RELEASE and EXTRA; in mode roll, roll-helm.sh checks those two itself, so that a
# refusal there still writes the outputs. Changes nothing. In mode validate it writes the output started_at.
set -euo pipefail
set -f # EXTRA is split on whitespace; a "*" in it must not become file names

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
. "$HERE/lib.sh"
# shellcheck source=/dev/null
. "$HERE/helm-args.sh"

bad() { printf '::error::roll-k8s-workload: %s\n' "$(clean "$*")"; exit 1; }

MODE="${MODE:-}"
case "$MODE" in
  validate | roll) ;;
  *) bad "mode must be validate or roll, got: $(clip "$MODE" 40)" ;;
esac

case "${OPERATION:-}" in
  deploy | rollback) ;;
  *) bad "operation must be deploy or rollback, got: $(clip "${OPERATION:-}" 40)" ;;
esac

if [ "${DEPLOY_METHOD:-}" = "kubectl" ]; then
  case "${WORKLOAD_TYPE:-}" in
    deployment | cron) ;;
    *) bad "workload_type must be 'deployment' or 'cron', got: $(clip "${WORKLOAD_TYPE:-}" 40)" ;;
  esac
elif [ "${DEPLOY_METHOD:-}" = "helm" ]; then
  [ -n "${CHART:-}" ] || bad "helm_chart is required when deploy_method=helm"
else
  bad "deploy_method must be kubectl or helm, got: $(clip "${DEPLOY_METHOD:-}" 40)"
fi

whole_number "${ROLLOUT_TIMEOUT_SECONDS:-}" ||
  bad "rollout_timeout_seconds must be a whole number of 0 or more, got: $(clip "${ROLLOUT_TIMEOUT_SECONDS:-}" 40)"

case "${UNDO_ON_FAILURE:-}" in
  true | false) ;;
  *) bad "undo_on_failure must be true or false, got: $(clip "${UNDO_ON_FAILURE:-}" 40)" ;;
esac

case "${DRY_RUN:-}" in
  true | false) ;;
  *) bad "dry_run must be true or false, got: $(clip "${DRY_RUN:-}" 40)" ;;
esac

# Both modes: a caller that writes something before the roll (a retag) must fail before it writes.
[ -n "${NS:-}" ] || bad "namespace must not be empty"
if [ "$DEPLOY_METHOD" = kubectl ]; then
  [ -n "${SVC:-}" ] || bad "svc_name must not be empty"
fi
if [ "$MODE" = roll ] && [ "$DEPLOY_METHOD" = kubectl ]; then
  [ -n "${IMAGE:-}" ] || bad "image must not be empty in mode roll"
fi
if [ "$MODE" = validate ] && [ "$DEPLOY_METHOD" = helm ]; then
  [ -n "${RELEASE:-}" ] || bad "the Helm release has no name: set helm_release or svc_name"
  # shellcheck disable=SC2034 # parse_extra and check_extra in helm-args.sh read both
  EXTRA="${EXTRA:-}" ROLLOUT=$((10#$ROLLOUT_TIMEOUT_SECONDS))
  parse_extra
  check_extra
  [ -z "$EXTRA_REFUSAL" ] || bad "$EXTRA_REFUSAL"
fi

if [ "$MODE" = validate ]; then
  printf 'started_at=%s\n' "$(now)" >>"$OUT_FILE"
fi
