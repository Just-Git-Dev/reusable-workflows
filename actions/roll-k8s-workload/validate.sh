#!/usr/bin/env bash
# actions/roll-k8s-workload, step "Validate rollout inputs" (docs/roll-k8s-workload.md, Inputs).
# Reads MODE, OPERATION, DEPLOY_METHOD, WORKLOAD_TYPE, CHART, ROLLOUT_TIMEOUT_SECONDS, UNDO_ON_FAILURE and,
# under mode roll on the kubectl path, NS, SVC and IMAGE. Changes nothing. In mode validate it writes
# the output started_at.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
. "$HERE/lib.sh"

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

if [ "$MODE" = roll ] && [ "$DEPLOY_METHOD" = kubectl ]; then
  [ -n "${NS:-}" ] || bad "namespace must not be empty in mode roll"
  [ -n "${SVC:-}" ] || bad "svc_name must not be empty in mode roll"
  [ -n "${IMAGE:-}" ] || bad "image must not be empty in mode roll"
fi

if [ "$MODE" = validate ]; then
  printf 'started_at=%s\n' "$(now)" >>"$OUT_FILE"
fi
