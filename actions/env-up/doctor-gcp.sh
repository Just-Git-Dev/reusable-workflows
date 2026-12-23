#!/usr/bin/env bash
# env-up doctor, job `doctor-gcp` (environment repo-admin; WIF as SA): checks B1-B11 of docs/env-up.md.
# Read-only (gcloud describe/get-iam-policy, testIamPermissions, GET authorizeddomains, dig).
# Inputs arrive through the step's env:. Secret values are tested for emptiness only, never printed.
# The two WIF auth steps ran before this one, the domain-mapper login first, so SA's credentials
# are the ones gcloud uses; their outcomes arrive as WIF_OUTCOME / DM_WIF_OUTCOME and DM_TOKEN.
set -eo pipefail
# shellcheck source=/dev/null
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

: "${REGISTER:=repos.yaml}"
: "${DNS_RESOLVER:=1.1.1.1}"
P="$PROJECT_ID"
RUN_DOMAIN="iam.gserviceaccount.com"

# B1: exactly one GitHub credential mode, and its value is non-empty
B1_FIX="the \`app_key\` the caller passed is empty: the caller reads \`secrets.RELEASE_APP_KEY\` in a job with no environment, so the key must be visible there (repos-register.md section 9 documents it as an Environment secret of \`repo-admin\` on the calling repo; a repository or organization secret of that name is what a job without an environment reads)"
if [ -n "${CLIENT_ID:-}" ]; then
  [ -n "${APP_KEY:-}" ] || fail B1 "client_id is set but app_key arrived empty" "$B1_FIX"
  [ -z "${CRED_GITHUB_TOKEN:-}" ] || fail B1 "both client_id and github-token are set" "$B1_FIX"
else
  [ -n "${CRED_GITHUB_TOKEN:-}" ] || fail B1 "no GitHub credential arrived (client_id empty and github-token empty)" "$B1_FIX"
fi
pass B1

# B2: WIF login as SA works
B2_FIX="access-provisioning repo: \`repo-admin\` for \`$P\` (SA + its \`repo-admin\` environment subject) is not applied: run its Provision for \`$P\` (runbook step 2)"
[ "${WIF_OUTCOME:-}" = "success" ] || fail B2 "the WIF login as $SA ended '${WIF_OUTCOME:-unset}'" "$B2_FIX"
probe gcloud auth print-access-token
# shellcheck disable=SC2153
[ "$PROBE_RC" -eq 0 ] && [ -n "$PROBE_OUT" ] || fail B2 "gcloud holds no access token for $SA" "$B2_FIX"
SA_TOKEN="$PROBE_OUT"
pass B2

# the deploy register's deploys (deploy_register_path, else register_path; D3):
# "<name> <region> <env_secret> <image_repository>"
SERVICES="$(python3 "$HERE/register_facts.py" services "${DEPLOY_REGISTER:-$REGISTER}")"
IMAGE_REPO=0
while read -r _ _ _ img; do [ "${img:-0}" = 1 ] && IMAGE_REPO=1; done <<< "$SERVICES"
# The mode `accounts: project-owned` (D10) is read from the deploy register only. The register was just read
# for SERVICES, so an unreadable one has already stopped this script: "not in the mode" is never a guess.
MODE="$(python3 "$HERE/register_facts.py" accounts "${DEPLOY_REGISTER:-$REGISTER}")"
PO_REASON="accounts: project-owned"
# the scripts of this repo, by path: the caller's checkout never reaches sys.path
SCRIPTS="$HERE/../../scripts"

# B3: the project's APIs are on (own probes, on the first service)
if [ -z "$SERVICES" ]; then
  skip B3
else
  read -r d R _ _ <<< "$(printf '%s\n' "$SERVICES" | head -1)"
  probe gcloud iam service-accounts describe "${d}-run@${P}.${RUN_DOMAIN}" --project "$P"
  off=""
  api_disabled "$PROBE_ERR" && off="iam"
  probe gcloud run services describe "$d" --region "$R" --project "$P"
  api_disabled "$PROBE_ERR" && off="${off:-run}"
  probe gcloud secrets describe "${d}-env" --project "$P"
  api_disabled "$PROBE_ERR" && off="${off:-secretmanager}"
  [ -z "$off" ] || fail B3 "the $off API is off in $P" "access-provisioning repo: add \`${off}.googleapis.com\` to \`$P\`'s project baseline (\`baseline.apis\`) and run its Provision"
  pass B3
fi

# B4: SA holds every permission the chain uses (no domain-mapping permission: those are domain-mapper's)
PERMS=(iam.serviceAccounts.create iam.serviceAccounts.get iam.serviceAccounts.update
  iam.serviceAccounts.getIamPolicy iam.serviceAccounts.setIamPolicy
  run.services.create run.services.get run.services.getIamPolicy run.services.setIamPolicy run.operations.get
  secretmanager.secrets.create secretmanager.secrets.get secretmanager.secrets.getIamPolicy secretmanager.secrets.setIamPolicy)
[ "$IMAGE_REPO" = 0 ] || PERMS+=(artifactregistry.repositories.getIamPolicy artifactregistry.repositories.setIamPolicy)
# in the mode F5 to F8 and B12 list the accounts too
[ "$MODE" != project-owned ] || PERMS+=(iam.serviceAccounts.list)
missing_perms="$(testperms "$SA_TOKEN" "${PERMS[@]}")" || { PROBE_ERR="$TP_ERR"; cannot_verify B4 "SA's permissions on $P" "access-provisioning repo: check the \`repoAdmin\` role binding of $SA on $P"; }
b4_fix() { echo "access-provisioning repo: the \`repoAdmin\` role lacks $1: change its role file (\`bootstrap/roles/org/repoAdmin.yaml\`, plus the matching \`exemptPermissions_repoAdmin\` list in \`bootstrap/roles/roles.yaml\` and that repo's role-definition test), then the org owner applies it with \`bootstrap/manage-roles.sh\`"; }
if [ -n "$missing_perms" ]; then
  if [ "$MODE" = project-owned ]; then
    # the account permissions have their own fix: the creator role (D10, B4 in the mode)
    creator_missing=""; other_missing=""
    for p in $missing_perms; do
      case "$p" in
        iam.serviceAccounts.list | iam.serviceAccounts.create | iam.serviceAccounts.get) creator_missing="${creator_missing:+$creator_missing }$p" ;;
        *) other_missing="${other_missing:+$other_missing }$p" ;;
      esac
    done
    creator_fix="access-provisioning repo: \`repo-admin\` in \`$P\`'s config needs \`roles/iam.serviceAccountCreator\`; run its Provision"
    if [ -n "$creator_missing" ] && [ -n "$other_missing" ]; then
      fail B4 "SA lacks: $missing_perms" "$creator_fix; and $(b4_fix "$other_missing")"
    elif [ -n "$creator_missing" ]; then
      fail B4 "SA lacks: $missing_perms" "$creator_fix"
    fi
  fi
  fail B4 "SA lacks: $missing_perms" "$(b4_fix "$missing_perms")"
fi
pass B4

if [ "$MODE" = project-owned ]; then
  # B5 and B6 ask the access side for <d>-run and the act-as line; in the mode F6 creates <d>-run and F7 writes the
  # line (D10). B12 and B13 ask in their place what F6 and F7 would refuse later.
  skip B5 "$PO_REASON"
  skip B6 "$PO_REASON"

  # B12: no wanted account name is taken by someone else. One read of the list; it must hold SA itself.
  CREATOR_FIX="access-provisioning repo: \`repo-admin\` in \`$P\`'s config needs \`roles/iam.serviceAccountCreator\`; run its Provision"
  ACCT_ERR="$(mktemp)"
  if ! ACCTS="$(python3 "$SCRIPTS/repos_wait.py" list-accounts --project "$P" --must-hold "$SA" 2> "$ACCT_ERR")"; then
    PROBE_ERR="$(cat "$ACCT_ERR")"; rm -f "$ACCT_ERR"
    cannot_verify B12 "the accounts of $P" "$CREATOR_FIX"
  fi
  rm -f "$ACCT_ERR"
  if ! printf '%s' "$ACCTS" | jq -e 'type == "object"' > /dev/null 2>&1; then
    PROBE_ERR="the account list is not a JSON object"
    cannot_verify B12 "the accounts of $P" "$CREATOR_FIX"
  fi
  # the services with a test sign-in account, live or retired: F6 refuses an unmarked one of either
  PAIRS="$(python3 "$HERE/register_facts.py" test-signin "${DEPLOY_REGISTER:-$REGISTER}" "$REGISTER")"
  TESTERS=" $(printf '%s\n' "$PAIRS" | awk 'NF {print $1}' | tr '\n' ' ')"
  while read -r d _; do
    [ -n "$d" ] || continue
    names="${d}-run ${d}-deployer"
    case "$TESTERS" in *" $d "*) names="$names ${d}-tester" ;; esac
    for name in $names; do
      printf '%s' "$ACCTS" | jq -e --arg n "$name" 'has($n)' > /dev/null || continue   # not in the list: F6 will create it
      printf '%s' "$ACCTS" | jq -e --arg n "$name" '.[$n].description | startswith("[project-owned] ")' > /dev/null \
        || fail B12 "\`$name\` already exists in \`$P\` and is not marked \`[project-owned]\`" "rename the service in the register, have the account's owner delete it first, or put the marker back if F6 made it. F6 never adopts an account"
    done
  done <<< "$SERVICES"
  pass B12

  # B13: every shared account the register names exists (read from the list B12 made; no read of its own)
  OUTSIDE="$(python3 "$HERE/register_facts.py" outside-accounts "${DEPLOY_REGISTER:-$REGISTER}")"
  if [ -z "$OUTSIDE" ]; then
    skip B13
  else
    while read -r name; do
      printf '%s' "$ACCTS" | jq -e --arg n "$name" 'has($n)' > /dev/null \
        || fail B13 "\`$name\` does not exist in \`$P\`, and the register names it in \`also_deployed_by\` or \`invokers\`" "access-provisioning repo: declare \`$name\` in \`$P\`'s config and run its Provision; if that ran minutes ago, start env-up again"
    done <<< "$OUTSIDE"
    pass B13
  fi
else

# B5: every runtime account exists
if [ -z "$SERVICES" ]; then skip B5; else
  while read -r d _ _ _; do
    probe_sa "$P" "${d}-run@${P}.${RUN_DOMAIN}" gcloud iam service-accounts describe "${d}-run@${P}.${RUN_DOMAIN}" --project "$P"
    if [ "$PROBE_RC" -ne 0 ]; then
      missing && fail B5 "\`${d}-run\` does not exist in $P" "access-provisioning repo: declare \`${d}-run\` in \`$P\`'s config (copy of prod) and run its Provision"
      cannot_verify B5 "${d}-run in $P" "access-provisioning repo: grant SA the right to read service accounts in $P"
    fi
  done <<< "$SERVICES"
  pass B5
fi

# B6: a service still to be created can be created (SA may act as <d>-run)
if [ -z "$SERVICES" ]; then skip B6; else
  while read -r d R _ _; do
    probe gcloud run services describe "$d" --region "$R" --project "$P"
    [ "$PROBE_RC" -ne 0 ] || continue
    missing || cannot_verify B6 "service $d in $P" "access-provisioning repo: grant SA the right to read Cloud Run services in $P"
    probe_sa "$P" "${d}-run@${P}.${RUN_DOMAIN}" gcloud iam service-accounts get-iam-policy "${d}-run@${P}.${RUN_DOMAIN}" --project "$P" --format=json
    [ "$PROBE_RC" -eq 0 ] || cannot_verify B6 "the policy of ${d}-run" "access-provisioning repo: grant SA the right to read the policy of ${d}-run"
    printf '%s' "$PROBE_OUT" | jq -e --arg m "serviceAccount:$SA" \
      'any(.bindings[]?; .role == "roles/iam.serviceAccountUser" and ((.members // []) | index($m)))' > /dev/null \
      || fail B6 "service \`$d\` is not created yet and SA may not act as \`${d}-run\`" "access-provisioning repo: add \`act_as: repo-admin\` on \`${d}-run\` in \`$P\`'s config and run its Provision (F7 creates a service only once it is live)"
  done <<< "$SERVICES"
  pass B6
fi

fi

# B7: the inputs name the pool of the sign-in. No call to Google: no role may hold a permission on pools,
# and B2 already signed in through the provider, so its pool exists. F5 writes its lines for these inputs.
PROVIDER_RE='^projects/([0-9]+)/locations/global/workloadIdentityPools/([^/]+)/providers/[^/]+$'
[[ "$WORKLOAD_IDENTITY_PROVIDER" =~ $PROVIDER_RE ]] \
  || fail B7 "\`workload_identity_provider\` is \`$WORKLOAD_IDENTITY_PROVIDER\`, not \`projects/<number>/locations/global/workloadIdentityPools/<pool>/providers/<provider>\`" "fix input \`workload_identity_provider\` in the caller: the provider's full resource name, with the project number"
SIGNIN_NUMBER="${BASH_REMATCH[1]}" SIGNIN_POOL="${BASH_REMATCH[2]}"
[ "$PROJECT_NUMBER" = "$SIGNIN_NUMBER" ] \
  || fail B7 "input \`project_number\` is \`$PROJECT_NUMBER\` but the sign-in provider is in project \`$SIGNIN_NUMBER\`" "fix input \`project_number\` in the caller: it must be the number in \`workload_identity_provider\`"
[ "$POOL" = "$SIGNIN_POOL" ] \
  || fail B7 "input \`pool\` is \`$POOL\` but the sign-in provider is in pool \`$SIGNIN_POOL\`" "fix input \`pool\` in the caller: it must be the pool in \`workload_identity_provider\`"
pass B7

# B8-B10: domain mappings (only when domain_mappings is set)
if [ -z "${DOMAIN_MAPPINGS:-}" ]; then
  skip B8; skip B9; skip B10
else
  MAPPINGS="$(printf '%s\n' "$DOMAIN_MAPPINGS" | /usr/bin/grep -vE '^[[:space:]]*(#|$)')"

  # B8: DM can log in and holds the mapping permissions
  B8_FIX="access-provisioning repo: declare the \`domain-mapper\` SA in \`$P\`'s config holding the \`domainMapper\` role, WIF-bound to the calling repo's \`repo-admin\` Environment, and run its Provision (the role itself is changed only in \`bootstrap/roles/org/domainMapper.yaml\` and applied by the org owner with \`bootstrap/manage-roles.sh\`)"
  [ "${DM_WIF_OUTCOME:-}" = "success" ] || fail B8 "the WIF login as $DM_SA ended '${DM_WIF_OUTCOME:-unset}'" "$B8_FIX"
  [ -n "${DM_TOKEN:-}" ] || fail B8 "no access token for $DM_SA" "$B8_FIX"
  dm_missing="$(testperms "$DM_TOKEN" run.domainmappings.create run.domainmappings.get run.authorizeddomains.list run.services.get)" \
    || { PROBE_ERR="$TP_ERR"; cannot_verify B8 "$DM_SA's permissions on $P" "$B8_FIX"; }
  [ -z "$dm_missing" ] || fail B8 "$DM_SA lacks: $dm_missing" "$B8_FIX"
  pass B8

  # B9: DM is a verified owner of each mapped domain
  for R in $(printf '%s\n' "$MAPPINGS" | awk '{print $3}' | sort -u); do
    probe curl -sS -w '\n%{http_code}' -H "Authorization: Bearer $DM_TOKEN" \
      "https://run.googleapis.com/v1/projects/${P}/locations/${R}/authorizeddomains"
    code="${PROBE_OUT##*$'\n'}"
    body="${PROBE_OUT%$'\n'*}"
    if [ "$PROBE_RC" -ne 0 ] || [ "$code" != 200 ]; then
      PROBE_ERR="HTTP ${code:-?} $PROBE_ERR $body"
      cannot_verify B9 "authorized domains of $P in $R" "access-provisioning repo: add \`$DM_SA\` as an owner of the domain in its Search Console config and run its Search Console workflow"
    fi
    while read -r dom _ reg; do
      [ "$reg" = "$R" ] || continue
      printf '%s' "$body" | jq -e --arg d "$dom" 'any(.domains[]?; .id as $i | $d == $i or ($d | endswith("." + $i)))' > /dev/null \
        || fail B9 "$DM_SA is not a verified owner of \`$dom\`" "access-provisioning repo: add \`$DM_SA\` as an owner of \`${dom#*.}\` (the base domain) in its Search Console config and run its Search Console workflow"
    done <<< "$MAPPINGS"
  done
  pass B9

  # B10: each mapped domain's CNAME points at Google
  while read -r dom _ _; do
    B10_FIX="access-provisioning repo: add \`$dom CNAME ghs.googlehosted.com\`, DNS-only (\`proxied: false\`), to its DNS zone file; merging applies it"
    cname="$(dig +short -t CNAME "$dom" "@${DNS_RESOLVER}" | head -1 | tr "[:upper:]" "[:lower:]")"
    cname="${cname%.}"
    if [ -z "$cname" ]; then
      a="$(dig +short -t A "$dom" "@${DNS_RESOLVER}" | head -1)"
      hint=""
      [ -z "$a" ] || hint=" (A records are present: the record is probably proxied)"
      fail B10 "\`$dom\` has no CNAME${hint}" "$B10_FIX"
    fi
    [ "$cname" = "ghs.googlehosted.com" ] || fail B10 "\`$dom\` CNAME points at \`$cname\`, expected ghs.googlehosted.com" "$B10_FIX"
  done <<< "$MAPPINGS"
  pass B10
fi

# B11: the Turnstile sources exist
if [ -z "${TS_NAME:-}" ]; then
  skip B11
else
  [ -n "${CF_TURNSTILE_TOKEN:-}" ] && [ -n "${TS_ACCOUNT:-}" ] \
    || fail B11 "the Turnstile token or the Cloudflare account id arrived empty" "access-provisioning repo: add a Turnstile token profile for the calling repo and run its Cloudflare token mint"
  pass B11
fi

finish doctor-gcp
