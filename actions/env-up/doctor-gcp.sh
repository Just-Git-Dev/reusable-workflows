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
missing_perms="$(testperms "$SA_TOKEN" "${PERMS[@]}")" || { PROBE_ERR="$TP_ERR"; cannot_verify B4 "SA's permissions on $P" "access-provisioning repo: check the \`repoAdmin\` role binding of $SA on $P"; }
[ -z "$missing_perms" ] || fail B4 "SA lacks: $missing_perms" "access-provisioning repo: the \`repoAdmin\` role lacks $missing_perms: change its role file (\`bootstrap/roles/org/repoAdmin.yaml\`, plus the matching \`exemptPermissions_repoAdmin\` list in \`bootstrap/roles/roles.yaml\` and that repo's role-definition test), then the org owner applies it with \`bootstrap/manage-roles.sh\`"
pass B4

# B5: every runtime account exists
if [ -z "$SERVICES" ]; then skip B5; else
  while read -r d _ _ _; do
    probe gcloud iam service-accounts describe "${d}-run@${P}.${RUN_DOMAIN}" --project "$P"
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
    probe gcloud iam service-accounts get-iam-policy "${d}-run@${P}.${RUN_DOMAIN}" --project "$P" --format=json
    [ "$PROBE_RC" -eq 0 ] || cannot_verify B6 "the policy of ${d}-run" "access-provisioning repo: grant SA the right to read the policy of ${d}-run"
    printf '%s' "$PROBE_OUT" | jq -e --arg m "serviceAccount:$SA" \
      'any(.bindings[]?; .role == "roles/iam.serviceAccountUser" and ((.members // []) | index($m)))' > /dev/null \
      || fail B6 "service \`$d\` is not created yet and SA may not act as \`${d}-run\`" "access-provisioning repo: add \`act_as: repo-admin\` on \`${d}-run\` in \`$P\`'s config and run its Provision (F7 creates a service only once it is live)"
  done <<< "$SERVICES"
  pass B6
fi

# B7: the WIF pool exists
probe gcloud iam workload-identity-pools describe "$POOL" --project "$P" --location global
if [ "$PROBE_RC" -ne 0 ]; then
  if missing; then
    fail B7 "the WIF pool \`$POOL\` does not exist in $P" "access-provisioning repo: \`wif\` for \`$P\` is not applied: run its Provision"
  elif printf '%s' "$PROBE_ERR" | /usr/bin/grep -q 'PERMISSION_DENIED'; then
    echo "::warning::CANNOT-VERIFY pool $POOL in $P: $(oneline "$PROBE_ERR")"
  else
    cannot_verify B7 "pool $POOL in $P" "access-provisioning repo: \`wif\` for \`$P\` is not applied: run its Provision"
  fi
fi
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
