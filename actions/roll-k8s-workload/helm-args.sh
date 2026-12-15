# shellcheck shell=bash
# shellcheck disable=SC2034 # the variables are read by the scripts that source this file
# actions/roll-k8s-workload: how helm_extra_args is read (docs/roll-k8s-workload.md, Helm path step 1).
# Sourced after lib.sh, never run. validate.sh and roll-helm.sh both use it, so mode validate refuses exactly
# what mode roll refuses. It reads EXTRA, DRY_RUN and ROLLOUT and changes nothing.

CONN=()          # the caller's connection flags, for every Helm read
CTX=""           # the caller's kube context: the only one printed
WAITS=1          # Helm waits (the action adds --wait, or the caller's flag does)
WAIT_FLAG=""     # the caller's flag that turned waiting off
CALLER_WAIT=0    # helm_extra_args has a flag that waits
CALLER_TIMEOUT=0
BAD_WAIT="" BAD_NS=""   # the first --wait=<unknown> and the first namespace flag in helm_extra_args
BAD_DRY=""              # the first --dry-run=<value> that is not surely a dry run
ATOMIC=0                # helm_extra_args asks Helm to roll back by itself
EXTRA_REFUSAL=""        # set by check_extra

# parse_extra: reads EXTRA word by word for the wait flag, --timeout and the connection flags. It splits
# exactly as the command line in upgrade_release does (default IFS), so a flag on the second line or after a
# tab counts. The caller has turned globbing off (set -f).
parse_extra() {
  local -a w
  local i=0 a v
  # shellcheck disable=SC2206
  w=($EXTRA)
  while [ "$i" -lt "${#w[@]}" ]; do
    a="${w[$i]}"
    case "$a" in
      --wait | --wait=true | --wait=watcher | --wait=legacy) CALLER_WAIT=1 ;;
      --wait=false | --wait=hookOnly) WAITS=0 WAIT_FLAG="$a" ;;
      --wait=*) BAD_WAIT="${BAD_WAIT:-$a}" ;;
      --namespace | --namespace=* | -n | -n*) BAD_NS="${BAD_NS:-$a}" ;;
      --dry-run | --dry-run=client | --dry-run=server | --dry-run=true) ;;
      --dry-run=*) BAD_DRY="${BAD_DRY:-$a}" ;;
      # Helm reads both as one boolean flag; the last one counts. The values are the ones Go's ParseBool takes.
      --atomic | --rollback-on-failure) ATOMIC=1 ;;
      --atomic=* | --rollback-on-failure=*)
        case "${a#*=}" in
          1 | t | T | true | TRUE | True) ATOMIC=1 ;;
          0 | f | F | false | FALSE | False) ATOMIC=0 ;;
        esac
        ;;
      --timeout | --timeout=*) CALLER_TIMEOUT=1 ;;
      --kubeconfig | --kube-context | --kube-apiserver | --kube-token | --kube-as-user | --kube-as-group | --kube-ca-file | --kube-tls-server-name)
        v="${w[$((i + 1))]:-}"
        CONN+=("$a" "$v")
        if [ "$a" = --kube-context ]; then CTX="$v"; fi
        i=$((i + 1))
        ;;
      --kubeconfig=* | --kube-context=* | --kube-apiserver=* | --kube-token=* | --kube-as-user=* | --kube-as-group=* | --kube-ca-file=* | --kube-tls-server-name=*)
        CONN+=("$a")
        if [ "${a%%=*}" = --kube-context ]; then CTX="${a#*=}"; fi
        ;;
      --kube-insecure-skip-tls-verify | --kube-insecure-skip-tls-verify=*) CONN+=("$a") ;;
    esac
    i=$((i + 1))
  done
  # kubectl spells two of these differently; only the diagnostics use it.
  i=0
  while [ "$i" -lt "${#CONN[@]}" ]; do
    case "${CONN[$i]}" in
      --kubeconfig) KCONN+=(--kubeconfig "${CONN[$((i + 1))]:-}") ;;
      --kubeconfig=*) KCONN+=("${CONN[$i]}") ;;
      --kube-context) KCONN+=(--context "${CONN[$((i + 1))]:-}") ;;
      --kube-context=*) KCONN+=("--context=${CONN[$i]#*=}") ;;
    esac
    i=$((i + 1))
  done
}

# check_extra: after parse_extra. EXTRA_REFUSAL is the sentence that refuses helm_extra_args, or empty.
check_extra() {
  EXTRA_REFUSAL=""
  if [ "$DRY_RUN" = true ]; then
    # Helm takes the last --dry-run it is given, and the caller's comes after the action's.
    if [ -n "$BAD_DRY" ]; then
      EXTRA_REFUSAL="$(clip "$BAD_DRY" 40) in helm_extra_args: dry_run is true, and only --dry-run=client, --dry-run=server and --dry-run=true keep it a dry run. Nothing was changed."
    fi
    return 0
  fi
  if [ "$ROLLOUT" -eq 0 ]; then return 0; fi
  if [ -n "$BAD_WAIT" ]; then
    EXTRA_REFUSAL="$(clip "$BAD_WAIT" 40) in helm_extra_args is not one of --wait=true, --wait=watcher, --wait=legacy, --wait=false or --wait=hookOnly, so this run cannot tell whether Helm waits. Nothing was changed."
  elif [ -n "$BAD_NS" ]; then
    EXTRA_REFUSAL="$(clip "$BAD_NS" 40) in helm_extra_args: the namespace input sets the namespace, and the release history would be read from another namespace than the release. Nothing was changed."
  fi
}
