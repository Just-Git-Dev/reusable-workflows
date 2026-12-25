#!/usr/bin/env bash
# env-up verdict (environment repo-admin; WIF as SA): checks V1-V6 of docs/env-up.md.
# Read-only post-check: fails on the first gap, with its fix.
set -eo pipefail
# shellcheck source=/dev/null
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

: "${REGISTER:=repos.yaml}"
P="$PROJECT_ID"
DOM="iam.gserviceaccount.com"
# the deploy register: deploy_register_path, else register_path (D3)
SERVICES="$(python3 "$HERE/register_facts.py" services "${DEPLOY_REGISTER:-$REGISTER}")"

# The mode `accounts: project-owned` (D10) is read from the deploy register only. F6 and F7 made the accounts and
# the act-as lines in this run, so V1 and V2 wait, together, for what Google has not honoured yet.
MODE="$(python3 "$HERE/register_facts.py" accounts "${DEPLOY_REGISTER:-$REGISTER}")"
SCRIPTS="$HERE/../../scripts"            # this repo's scripts, by path: the caller's checkout never reaches sys.path

# round_gap <id> <found> <fix> <progress>: the first gap of a round (V1 is scanned before V2) is the one named.
round_gap() { [ -n "$GAP_ID" ] || { GAP_ID="$1"; GAP_FOUND="$2"; GAP_FIX="$3"; GAP_PROGRESS="$4"; }; }
in_list() { printf '%s' "$ACCTS" | jq -e --arg n "$1" 'has($n)' > /dev/null; }
marked() { printf '%s' "$ACCTS" | jq -e --arg n "$1" '.[$n].description | startswith("[project-owned] ")' > /dev/null; }
# wanted <d>: the accounts V1 asks for; a test sign-in account only while it is live
wanted() {
  printf '%s %s' "$1-run" "$1-deployer"
  case "$LIVE_TESTERS" in *" $1 "*) printf ' %s' "$1-tester" ;; esac
}

# wide_texts <kind>:<name> <account>: the words of a rule that names nothing, for the caller and for the register
wide_texts() {
  WIDE_KIND="${1%%:*}"; WIDE_NAME="${1#*:}"
  WIDE_KINDS=tags; [ "$WIDE_KIND" = tag ] || WIDE_KINDS=branches
  WIDE_FOUND="$WIDE_KIND rule \`$WIDE_NAME\`, which names no $WIDE_KIND (only *, ? and /): any $WIDE_KIND of that shape could sign in as $2"
}

# V6, a pair of the caller's own repo: the Environment exists and has a named branch or tag rule, read with
# GITHUB_TOKEN. Anything but a readable answer, or the 404 of the Environment itself, is CANNOT-VERIFY.
# <account> is the one that signs in from it. On return PROBE_OUT holds the list of the live rules.
check_caller_environment() {
  local account="$1" repo="$2" env="$3" what fix none none_fix wide
  what="Environment $env on $ORG/$repo"
  fix="the verdict reads it with GITHUB_TOKEN, as check A3 does: see that the caller grants actions: read, then re-run env-up"
  none="$repo: Environment $env has no branch or tag rule: any branch could sign in as $account"
  none_fix="add a branch or tag rule to Environment $env of $ORG/$repo, then re-run env-up"
  probe gh api "repos/$ORG/$repo/environments/$env"
  # shellcheck disable=SC2153
  if [ "$PROBE_RC" -ne 0 ]; then
    if printf '%s' "$PROBE_ERR" | /usr/bin/grep -q 'HTTP 404'; then
      fail V6 "$repo: Environment $env does not exist: a job that names it would create it with no rule, and any branch could sign in as $account" \
        "create Environment $env on $ORG/$repo with a branch or tag rule, then re-run env-up"
    fi
    cannot_verify V6 "$what" "$fix"
  fi
  printf '%s' "$PROBE_OUT" | jq -es 'length == 1 and (.[0] | type == "object" and has("deployment_branch_policy"))' > /dev/null 2>&1 \
    || { PROBE_ERR="the answer is not an Environment"; cannot_verify V6 "$what" "$fix"; }
  printf '%s' "$PROBE_OUT" | jq -e '.deployment_branch_policy.custom_branch_policies == true' > /dev/null \
    || fail V6 "$none" "$none_fix"
  probe gh api "repos/$ORG/$repo/environments/$env/deployment-branch-policies?per_page=100"
  [ "$PROBE_RC" -eq 0 ] || cannot_verify V6 "$what" "$fix"
  printf '%s' "$PROBE_OUT" | jq -es 'length == 1 and (.[0].branch_policies | type == "array")' > /dev/null 2>&1 \
    || { PROBE_ERR="the answer is not a list of deployment branch policies"; cannot_verify V6 "$what" "$fix"; }
  # an entry that cannot be judged is a failed read, never a pass
  printf '%s' "$PROBE_OUT" | jq -e '.branch_policies | all(.[]; type == "object" and (.name | type) == "string" and .name != "" and (.type | type) == "string")' > /dev/null 2>&1 \
    || { PROBE_ERR="a deployment branch policy has no name or no type"; cannot_verify V6 "$what" "$fix"; }
  # an unread rule could be any rule: a list that is not whole is never a pass
  printf '%s' "$PROBE_OUT" | jq -e '(.total_count | type) == "number" and .total_count <= (.branch_policies | length)' > /dev/null \
    || { PROBE_ERR="the list of deployment branch policies is not whole"; cannot_verify V6 "$what" "$fix"; }
  printf '%s' "$PROBE_OUT" | jq -e '.branch_policies | length > 0' > /dev/null || fail V6 "$none" "$none_fix"
  # a name of only `*`, `?` and `/` picks refs by their shape alone, so it names none; branch or tag alike
  wide="$(printf '%s' "$PROBE_OUT" | jq -r 'first(.branch_policies[] | select(.name | test("\\A[*?/]+\\z")) | (if .type == "tag" then "tag:" else "branch:" end) + .name) // empty')"
  [ -z "$wide" ] || { wide_texts "$wide" "$account"; fail V6 "$repo: Environment $env has the $WIDE_FOUND" \
    "replace the $WIDE_KIND rule \`$WIDE_NAME\` of Environment $env of $ORG/$repo with the $WIDE_KINDS that may sign in, then re-run env-up"; }
}

# V6, what the register F9 read says about a pair: one text per outcome, for a tester and for a deployer.
fail_other_org() {
  fail V6 "$1: Environment $2: $REGISTER is for the org $F9_ORG, not $ORG: what it lists says nothing about $ORG/$1" \
    "point register_path at a register of $ORG that lists $2 under environments of $1, then re-run env-up"
}
fail_not_listed() {
  fail V6 "$1: Environment $2 is not in $REGISTER: list it there, so that its rule is written and read" \
    "add $2 under environments of $1 in $REGISTER, with branches or tags, then re-run env-up"
}
fail_report() {
  fail V6 "$1: Environment $2 is listed in $REGISTER, but $1 is in report there: F9 wrote no rule in this run" \
    "switch $1 to enforce by a register PR (repos-register.md section 4), then re-run env-up"
}
# fail_wide <repo> <environment> <kind>:<name> <account>
fail_wide() {
  wide_texts "$3" "$4"
  fail V6 "$1: Environment $2 is listed in $REGISTER with the $WIDE_FOUND" \
    "replace \`$WIDE_NAME\` under $WIDE_KINDS of $2 of $1 in $REGISTER with the $WIDE_KINDS that may sign in, then re-run env-up: F9 removes the old rule"
}

# V6, step 3 of a deployer pair: its own policy, the sign-in lines of this pool only. Sets STATE to L (limited),
# P (a line of its repo waits for the prune) or A (another line, which no prune removes); fails without its line.
judge_deployer_policy() {
  local d="$1" repo="$2" env="$3" pool subjects
  probe_sa "$P" "${d}-deployer@${P}.${DOM}" gcloud iam service-accounts get-iam-policy "${d}-deployer@${P}.${DOM}" --project "$P" --format=json
  [ "$PROBE_RC" -eq 0 ] || cannot_verify V6 "the policy of \`${d}-deployer\`" "read the f5 job log, then re-run env-up"
  pool="//iam.googleapis.com/projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL}/"
  subjects="principal:${pool}subject/repo:${ORG}/${repo}:"
  STATE="$(printf '%s' "$PROBE_OUT" | jq -r --arg pool "$pool" --arg own "$subjects" \
    --arg want "${subjects}environment:${env}" --arg whole "principalSet:${pool}attribute.repository/${ORG}/${repo}" '
      [.bindings[]? | select(.role == "roles/iam.workloadIdentityUser") | .members[]?
        | select(startswith("principal:" + $pool) or startswith("principalSet:" + $pool))] as $lines
      | ($lines - [$want]) as $rest
      | if ($lines | index([$want])) == null then "none"
        elif any($rest[]; startswith($own) or . == $whole) then "P"
        elif ($rest | length) > 0 then "A"
        else "L" end')" \
    || { PROBE_ERR="the answer is not a policy"; cannot_verify V6 "the policy of \`${d}-deployer\`" "read the f5 job log, then re-run env-up"; }
  [ "$STATE" != none ] \
    || fail V6 "${d}-deployer has no sign-in line for Environment $env of $ORG/$repo" "F5 did not write it: read the f5 job log, then re-run env-up"
}

# V6, every deployer pair, in both layouts (docs/env-up.md "The deployer's Environment check"). A keyless or
# unlinked deployer is only counted. Prints the count line into COUNT_LINE.
check_deployers() {
  local d repo env linked outcome main_only tags detail kind default name live
  local limited=0 waiting=0 another=0 open=0 unlinked=0 tagged=0
  while read -r d repo env linked outcome main_only tags detail; do
    [ -n "$d" ] || continue
    if [ "$env" = - ]; then
      [ "$linked" != 1 ] || open=$((open + 1))
      continue
    fi
    if [ "$linked" != 1 ]; then unlinked=$((unlinked + 1)); continue; fi
    case "$outcome" in
      ok) ;;
      other-org) fail_other_org "$repo" "$env" ;;
      repo-absent | not-listed) fail_not_listed "$repo" "$env" ;;
      report) fail_report "$repo" "$env" ;;
      match-all) fail_wide "$repo" "$env" "$detail" "$d-deployer" ;;
      tag-rule)
        read -r kind default name <<< "$detail"
        fail V6 "$repo: Environment $env is main_only in $REGISTER, but lists the $kind rule \`$name\`: only the default branch $default may sign in as $d-deployer" \
          "remove \`$name\` under $([ "$kind" = tag ] && echo tags || echo branches) of $env of $repo in $REGISTER, then re-run env-up" ;;
      no-rule)
        fail V6 "$repo: the environments list of $repo is refused in $REGISTER: $detail: no rule of it can be trusted, and any branch could sign in as $d-deployer" \
          "correct environments of $repo in $REGISTER, then re-run env-up" ;;
      *) fail V6 "$repo: Environment $env: CANNOT-VERIFY (unknown outcome $outcome)" "read this job log, then re-run env-up" ;;
    esac
    if [ "$ORG/$repo" = "${GITHUB_REPOSITORY:-}" ]; then
      check_caller_environment "$d-deployer" "$repo" "$env"
      # a live tag rule is what admits a tag here, whatever the register lists
      tags=0
      printf '%s' "$PROBE_OUT" | jq -e 'any(.branch_policies[]; .type == "tag")' > /dev/null && tags=1
      if [ "$main_only" = 1 ]; then
        live="$(printf '%s' "$PROBE_OUT" | python3 "$HERE/register_facts.py" live-rule "$REGISTER" "$repo")"
        if [ -n "$live" ]; then
          read -r kind default name <<< "$live"
          fail V6 "$repo: Environment $env is main_only in $REGISTER, but its live rule holds the $kind rule \`$name\`: only the default branch $default may sign in as $d-deployer" \
            "remove the $kind rule \`$name\` from Environment $env of $ORG/$repo, then re-run env-up"
        fi
      fi
    fi
    [ -n "${PROJECT_NUMBER:-}" ] && [ -n "${POOL:-}" ] \
      || { PROBE_ERR="PROJECT_NUMBER or POOL arrived empty (the verdict step needs them in its env)"; cannot_verify V6 "the policy of \`${d}-deployer\`" "read the f5 job log, then re-run env-up"; }
    judge_deployer_policy "$d" "$repo" "$env"
    case "$STATE" in
      L) limited=$((limited + 1)) ;;
      P) waiting=$((waiting + 1)) ;;
      A) another=$((another + 1)) ;;
    esac
    [ "$tags" != 1 ] || tagged=$((tagged + 1))
  done <<< "$DEPLOYERS"
  COUNT_LINE="verdict: $((limited + waiting + another + open + unlinked)) deployer(s): $limited limited, $waiting waiting for the prune, $another with another sign-in line, $open open, $unlinked key without a link, $tagged with a tag rule"
  echo "$COUNT_LINE"
}

# V1 and V2 in the mode: one shared count of rounds (22, from `repos_wait.py numbers`); each round reads the account
# list once and the policy of every <d>-run that is not complete yet. It ends as soon as both hold.
wait_for_accounts_and_lines() {
  local numbers tries sleep_s n d name who member err complete who_list
  [ -n "${SA:-}" ] || { PROBE_ERR="SA arrived empty (the verdict step needs it in its env)"; cannot_verify V1 "the accounts of $P" "read the f6 job log, then re-run env-up"; }
  numbers="$(python3 "$SCRIPTS/repos_wait.py" numbers)" || fail V1 "CANNOT-VERIFY the waiting numbers (repos_wait.py numbers failed)" "read the f6 job log, then re-run env-up"
  read -r tries sleep_s <<< "$numbers"
  case "$tries" in '' | *[!0-9]*) fail V1 "CANNOT-VERIFY the waiting numbers ($(oneline "$numbers"))" "read the f6 job log, then re-run env-up" ;; esac
  ACTAS="$(python3 "$HERE/register_facts.py" act-as "${DEPLOY_REGISTER:-$REGISTER}")"
  DONE=" "                                   # the services whose act-as lines are all live
  for ((n = 1; n <= tries; n++)); do
    err="$(mktemp)"
    if ! ACCTS="$(python3 "$SCRIPTS/repos_wait.py" list-accounts --project "$P" --must-hold "$SA" 2> "$err")"; then
      PROBE_ERR="$(cat "$err")"; rm -f "$err"
      cannot_verify V1 "the accounts of $P" "read the f6 job log, then re-run env-up"
    fi
    rm -f "$err"
    # shellcheck disable=SC2034
    printf '%s' "$ACCTS" | jq -e 'type == "object"' > /dev/null 2>&1 \
      || { PROBE_ERR="the account list is not a JSON object"; cannot_verify V1 "the accounts of $P" "read the f6 job log, then re-run env-up"; }
    GAP_ID=""; GAP_FOUND=""; GAP_FIX=""; GAP_PROGRESS=""
    # V1: an account that is there but not marked is never waited for
    while read -r d _; do
      [ -n "$d" ] || continue
      for name in $(wanted "$d"); do
        if in_list "$name" && ! marked "$name"; then
          fail V1 "\`$name\` exists in \`$P\` but is not marked \`[project-owned]\`" "the marker went away after the f6 job: put it back if F6 made the account, then re-run env-up"
        fi
      done
    done <<< "$SERVICES"
    # V1: an account that is not there yet
    while read -r d _; do
      [ -n "$d" ] || continue
      for name in $(wanted "$d"); do
        in_list "$name" || round_gap V1 "\`$name\` does not exist in \`$P\`" "F6 did not create it: read the f6 job log" \
          "waiting for ${name}@${P}.${DOM}: the account is not found (has F6 created it?)"
      done
    done <<< "$SERVICES"
    # V2: every act-as line F7 writes, for each service whose two accounts exist and that is not complete yet
    while read -r d _; do
      [ -n "$d" ] || continue
      case "$DONE" in *" $d "*) continue ;; esac
      in_list "${d}-run" || continue
      in_list "${d}-deployer" || continue
      probe gcloud iam service-accounts get-iam-policy "${d}-run@${P}.${DOM}" --project "$P" --format=json
      # shellcheck disable=SC2153
      if [ "$PROBE_RC" -ne 0 ]; then
        missing || cannot_verify V2 "the policy of ${d}-run" "F7 did not write it: read the f7 job log, then re-run env-up"
        round_gap V2 "\`${d}-deployer\` may not act as \`${d}-run\` (its policy is not found)" "F7 did not write it: read the f7 job log, then re-run env-up" \
          "waiting for ${d}-run: ${d}-deployer may not act as it yet"
        continue
      fi
      complete=1
      who_list="$SA ${d}-deployer $(printf '%s\n' "$ACTAS" | awk -v d="$d" '$1 == d {print $2}' | tr '\n' ' ')"
      # shellcheck disable=SC2086
      for who in $who_list; do
        member="$who"
        case "$who" in *@*) ;; *) member="${who}@${P}.${DOM}" ;; esac
        printf '%s' "$PROBE_OUT" | jq -e --arg m "serviceAccount:${member}" \
          'any(.bindings[]?; .role == "roles/iam.serviceAccountUser" and ((.members // []) | index($m)))' > /dev/null && continue
        complete=0
        round_gap V2 "\`$who\` may not act as \`${d}-run\`" "F7 did not write it: read the f7 job log, then re-run env-up" \
          "waiting for ${d}-run: $who may not act as it yet"
        break
      done
      [ "$complete" = 0 ] || DONE="${DONE}${d} "
    done <<< "$SERVICES"
    [ -n "$GAP_ID" ] || return 0
    [ "$n" -lt "$tries" ] || fail "$GAP_ID" "$GAP_FOUND" "$GAP_FIX"
    # one progress line a minute: tries 1, 4, 7 ... 19 of 22. The text says 20 s whatever the test variable does.
    if [ $((n % 3)) -eq 1 ] && [ "$n" -le $((tries - 3)) ]; then
      echo "$GAP_PROGRESS (try $n of $tries, next in 20 s)" >&2
    fi
    if [ "${sleep_s:-0}" != 0 ]; then sleep "$sleep_s"; fi
  done
}

# The test sign-in pairs, only in the mode: V1 asks for the live accounts, V6 checks their Environments.
PAIRS=""
[ "$MODE" != project-owned ] \
  || PAIRS="$(python3 "$HERE/register_facts.py" test-signin "${DEPLOY_REGISTER:-$REGISTER}" "$REGISTER")"
LIVE_TESTERS=" $(printf '%s\n' "$PAIRS" | awk '$4 == "live" {print $1}' | tr '\n' ' ')"

[ "$MODE" != project-owned ] || wait_for_accounts_and_lines

while read -r d R env_secret _; do
  [ -n "$d" ] || continue
  if [ "$MODE" != project-owned ]; then
    # V1: the deployer exists
    probe_sa "$P" "${d}-deployer@${P}.${DOM}" gcloud iam service-accounts describe "${d}-deployer@${P}.${DOM}" --project "$P"
    if [ "$PROBE_RC" -ne 0 ]; then
      missing && fail V1 "\`${d}-deployer\` does not exist in $P" "F6 did not create it: read the f6 job log"
      cannot_verify V1 "${d}-deployer in $P" "read the f6 job log"
    fi
    # V2: the deployed_by line is live
    probe_sa "$P" "${d}-run@${P}.${DOM}" gcloud iam service-accounts get-iam-policy "${d}-run@${P}.${DOM}" --project "$P" --format=json
    [ "$PROBE_RC" -eq 0 ] || cannot_verify V2 "the policy of ${d}-run" "access-provisioning repo: re-run its Provision for \`$P\`, then re-run env-up"
    printf '%s' "$PROBE_OUT" | jq -e --arg m "serviceAccount:${d}-deployer@${P}.${DOM}" \
      'any(.bindings[]?; .role == "roles/iam.serviceAccountUser" and ((.members // []) | index($m)))' > /dev/null \
      || fail V2 "\`${d}-deployer\` may not act as \`${d}-run\` (no deployed_by line)" "access-provisioning repo: re-run its Provision for \`$P\` now that F6 created \`${d}-deployer\`, then re-run env-up"
  fi
  # V3: the service exists
  probe gcloud run services describe "$d" --region "$R" --project "$P"
  if [ "$PROBE_RC" -ne 0 ]; then
    if [ "$MODE" = project-owned ]; then
      missing && fail V3 "service \`$d\` does not exist in $P" "F7 did not create \`$d\`: read the f7 job log, then re-run env-up"
    else
      missing && fail V3 "service \`$d\` does not exist in $P" "F7 has not created \`$d\` yet: re-run env-up after the fix above"
    fi
    cannot_verify V3 "service $d in $P" "read the f7 job log"
  fi
  # V4: the <d>-env secret exists (env_secret: true only)
  if [ "$env_secret" = 1 ]; then
    probe gcloud secrets describe "${d}-env" --project "$P"
    if [ "$PROBE_RC" -ne 0 ]; then
      missing && fail V4 "secret \`${d}-env\` does not exist in $P" "F8 did not create it: read the f8 job log"
      cannot_verify V4 "${d}-env in $P" "read the f8 job log"
    fi
  fi
done <<< "$SERVICES"

# D3: F9 converges every environment; list what it changed outside the target. Empty or unset =
# none; malformed = a failed verdict (a summary that cannot be trusted must not read as "none").
E="${ENV_NAME:-<env>}"
CH="${F9_CHANGES:-}"
[ -n "$CH" ] || CH="[]"
printf '%s' "$CH" | jq -e 'type == "array" and all(.[]; type == "object" and (.repo | type) == "string" and (.action | type) == "string" and (.environment | type) == "string")' > /dev/null 2>&1 \
  || fail V5 "the F9 changes output is malformed (want a JSON array of {repo, action, environment} strings)" "read the f9 job log, then re-run env-up"
OUTSIDE="$(printf '%s' "$CH" | jq -r --arg e "$E" '.[] | select(.environment != $e) | "- \(.repo): \(.environment): \(.action)"')"

# V6: every live `test_signin` pair, in register order. Another repo than the caller cannot be read with
# GITHUB_TOKEN: its pair must be listed, and in enforce, in the register F9 read, so that F9 wrote its rule.
ORG="$(python3 "$HERE/register_facts.py" org "${DEPLOY_REGISTER:-$REGISTER}")"
F9_ORG="$(python3 "$HERE/register_facts.py" org "$REGISTER")"
if [ -n "$PAIRS" ]; then
  checked=0; retired=0
  while read -r d repo env state listed mode wide; do
    if [ "$state" = retired ]; then retired=$((retired + 1)); continue; fi
    if [ "$ORG/$repo" = "${GITHUB_REPOSITORY:-}" ]; then
      check_caller_environment "$d-tester" "$repo" "$env"
    elif [ "$F9_ORG" != "$ORG" ]; then
      fail_other_org "$repo" "$env"
    elif [ "$listed" != 1 ]; then
      fail_not_listed "$repo" "$env"
    elif [ "$mode" != enforce ]; then
      fail_report "$repo" "$env"
    elif [ "$wide" != - ]; then
      fail_wide "$repo" "$env" "$wide" "$d-tester"
    fi
    checked=$((checked + 1))
  done <<< "$PAIRS"
  echo "verdict: $checked test sign-in Environment(s) checked, $retired retired pair(s) not read"
fi

DEPLOYERS="$(python3 "$HERE/register_facts.py" deployer-signin "${DEPLOY_REGISTER:-$REGISTER}" "$REGISTER")"
check_deployers

if [ "$MODE" = project-owned ]; then
  echo "verdict: every account, act-as line, service and secret is present in $P"
else
  echo "verdict: every deployer, deployed_by line, service and secret is present in $P"
fi
NEXT="Next (the runbook): the owner's hand steps (the sign-in client, whose id goes into Environment \`${ENV_NAME:-<env>}\` as a variable; third-party secret values into Environment \`${ENV_NAME:-<env>}\`), then the app's sync, provision and deploy."
echo "$NEXT"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### env-up verdict"; echo "all present in $P"; echo
    echo "$COUNT_LINE"; echo
    if [ -n "$OUTSIDE" ]; then
      echo "#### Changes outside the target environment (F9)"; echo; echo "$OUTSIDE"
    else
      echo "No changes outside \`$E\`."
    fi
    echo; echo "$NEXT"
  } >> "$GITHUB_STEP_SUMMARY"
fi
