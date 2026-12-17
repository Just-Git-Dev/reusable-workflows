#!/usr/bin/env bash
# Only with run_service_account, before any write (a dry run too): ask Google whether that account may
# do everything the run needs from Cloud Run, and print every gap before stopping. Read-only: it asks
# `testIamPermissions`, it changes nothing. docs/sync-bundle-key.md "The check before any write".
# Env-only inputs (never interpolated): see the step's env: in action.yml.
# The key pair workflow carries this body inline, byte for byte (tests/run_two_logins_tests.py).
set -eo pipefail

# Every Cloud Run call goes through this function. With run_service_account set (RUN_SERVICE_ACCOUNT)
# it runs under the second login's credentials file for that one command and never falls back to the
# first login. Empty = plain gcloud, as before v8.2.0. docs/sync-bundle-key.md "Two logins".
# 0 when run_service_account is not in use or its credentials file is there. Otherwise prints the error
# on stdout and returns 1. Called first by roll, keep-set and undo, because their gcloud calls send
# stderr to files and would hide the message.
run_login_ready() {
  [ -n "${RUN_SERVICE_ACCOUNT:-}" ] || return 0
  if [ -z "${RUN_CREDENTIALS_FILE:-}" ] || [ ! -s "$RUN_CREDENTIALS_FILE" ]; then
    echo "::error::run_service_account is set but its credentials file is missing. Refusing to use service_account for a Cloud Run call."
    return 1
  fi
}
run_gcloud() {
  if [ -z "${RUN_SERVICE_ACCOUNT:-}" ]; then
    gcloud "$@"
    return
  fi
  run_login_ready >&2 || return 1
  CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE="$RUN_CREDENTIALS_FILE" gcloud "$@"
}

# The two logins must not share one credentials file: the second would overwrite the first.
if [ -n "${GOOGLE_APPLICATION_CREDENTIALS:-}" ] && [ "${RUN_CREDENTIALS_FILE:-}" = "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
  echo "::error::run_service_account's credentials file is the same file as service_account's. Refusing: the two logins must not share one. Nothing was written."
  exit 1
fi

# The token comes from the run account's file and goes to curl through its config on stdin, never
# through argv, and is never printed.
TOKEN=$(run_gcloud auth print-access-token) || exit 1
if [ -z "$TOKEN" ]; then
  echo "::error::could not get an access token for run_service_account ${RUN_SERVICE_ACCOUNT}. Nothing was written."
  exit 1
fi
RESP=$(mktemp)
trap 'rm -f "$RESP"' EXIT
API_CODE=""
# api METHOD URL [JSON]: the HTTP status lands in API_CODE, the body in $RESP.
api() {
  : > "$RESP"
  if [ -n "${3:-}" ]; then
    API_CODE=$(printf 'header = "Authorization: Bearer %s"\n' "$TOKEN" \
      | curl -sS --max-time 30 --retry 2 -K - -X "$1" -H 'Content-Type: application/json' --data "$3" \
          -o "$RESP" -w '%{http_code}' "$2") || API_CODE=000
  else
    API_CODE=$(printf 'header = "Authorization: Bearer %s"\n' "$TOKEN" \
      | curl -sS --max-time 30 --retry 2 -K - -X "$1" -o "$RESP" -w '%{http_code}' "$2") || API_CODE=000
  fi
  # A 200 whose body is not a JSON object (empty, text, a list, null) is a failed read, never "nothing
  # missing": the code is changed so the callers' "not 200" branch stops the run and prints it.
  if [ "$API_CODE" = "200" ] && ! jq -e 'type == "object"' "$RESP" > /dev/null 2>&1; then
    API_CODE="200, answer not readable"
  fi
}

ERRORS=0
EXAMINED=0
# check_perms URL LABEL PERMISSION...: one testIamPermissions call; prints each gap, counts it.
check_perms() {
  local url="$1" label="$2" want body missing
  shift 2
  want=$(printf '%s\n' "$@" | jq -R . | jq -sc .)
  body=$(jq -nc --argjson p "$want" '{permissions: $p}')
  api POST "${url}:testIamPermissions" "$body"
  EXAMINED=$((EXAMINED + 1))
  if [ "$API_CODE" != "200" ]; then
    echo "::error::could not check run_service_account ${RUN_SERVICE_ACCOUNT} on ${label} (HTTP ${API_CODE}). Nothing was written."
    ERRORS=$((ERRORS + 1))
    return 0
  fi
  missing=$(jq -r --argjson p "$want" '($p - (.permissions // [])) | join(", ")' "$RESP")
  if [ -n "$missing" ]; then
    echo "::error::run_service_account ${RUN_SERVICE_ACCOUNT} lacks ${missing} on ${label}. Nothing was written."
    ERRORS=$((ERRORS + 1))
  fi
}

CRM="https://cloudresourcemanager.googleapis.com/v1/projects/${GCP_PROJECT}"
# The keep-set scan lists and reads services, jobs and revisions across the whole project.
check_perms "$CRM" "projects/${GCP_PROJECT}" \
  run.services.list run.services.get run.jobs.list run.jobs.get run.revisions.list run.revisions.get

PROJECT_NUMBER=""
SEEN_REPOS=" "
IFS=',' read -ra SERVICES <<< "$SERVICES_CSV"
NAMED=0
for svc in "${SERVICES[@]}"; do
  svc="${svc#"${svc%%[![:space:]]*}"}"   # ltrim
  svc="${svc%"${svc##*[![:space:]]}"}"   # rtrim
  [ -z "$svc" ] && continue
  NAMED=$((NAMED + 1))
  SVC_URL="https://run.googleapis.com/v2/projects/${GCP_PROJECT}/locations/${GCP_REGION}/services/${svc}"
  SVC_LABEL="projects/${GCP_PROJECT}/locations/${GCP_REGION}/services/${svc}"
  api GET "$SVC_URL"
  EXAMINED=$((EXAMINED + 1))
  if [ "$API_CODE" = "404" ]; then
    if [ "${BOOTSTRAP:-false}" = "true" ]; then
      echo "::warning::service ${svc} not found in ${GCP_PROJECT}/${GCP_REGION}; skipped during bootstrap."
    else
      echo "::error::service ${svc} not found in ${GCP_PROJECT}/${GCP_REGION}. Nothing was written."
      ERRORS=$((ERRORS + 1))
    fi
    continue
  fi
  if [ "$API_CODE" != "200" ]; then
    echo "::error::could not check run_service_account ${RUN_SERVICE_ACCOUNT} on ${SVC_LABEL} (HTTP ${API_CODE}). Nothing was written."
    ERRORS=$((ERRORS + 1))
    continue
  fi
  SVC_SA=$(jq -r '.template.serviceAccount // ""' "$RESP")
  IMAGES=$(jq -r '[.template.containers[]?.image // empty] | unique | .[]' "$RESP")
  # The roll makes a new revision, and Cloud Run then checks the account that asked for it.
  check_perms "$SVC_URL" "$SVC_LABEL" run.services.update
  if [ -z "$SVC_SA" ]; then
    # No account named on the service: Cloud Run runs it as the project's default compute account.
    if [ -z "$PROJECT_NUMBER" ]; then
      api GET "$CRM"
      EXAMINED=$((EXAMINED + 1))
      if [ "$API_CODE" != "200" ]; then
        echo "::error::could not check run_service_account ${RUN_SERVICE_ACCOUNT} on projects/${GCP_PROJECT} (HTTP ${API_CODE}). Nothing was written."
        ERRORS=$((ERRORS + 1))
      else
        PROJECT_NUMBER=$(jq -r '.projectNumber // ""' "$RESP")
        if [ -z "$PROJECT_NUMBER" ]; then
          echo "::error::could not check run_service_account ${RUN_SERVICE_ACCOUNT} on projects/${GCP_PROJECT} (HTTP 200, answer not readable). Nothing was written."
          ERRORS=$((ERRORS + 1))
        fi
      fi
    fi
    [ -n "$PROJECT_NUMBER" ] && SVC_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
  fi
  if [ -n "$SVC_SA" ]; then
    check_perms "https://iam.googleapis.com/v1/projects/-/serviceAccounts/${SVC_SA}" \
      "projects/-/serviceAccounts/${SVC_SA}" iam.serviceAccounts.actAs
  fi
  # Reading the image again: only Artifact Registry images, and not Google's public samples.
  while IFS= read -r img; do
    [ -n "$img" ] || continue
    if [[ "$img" =~ ^([a-z0-9-]+)-docker\.pkg\.dev/([^/]+)/([^/]+)/ ]]; then
      loc="${BASH_REMATCH[1]}"; proj="${BASH_REMATCH[2]}"; repo="${BASH_REMATCH[3]}"
      [ "$loc" = "us" ] && [ "$proj" = "cloudrun" ] && continue
      key="${proj}/${loc}/${repo}"
      case "$SEEN_REPOS" in *" $key "*) continue ;; esac
      SEEN_REPOS="${SEEN_REPOS}${key} "
      res="projects/${proj}/locations/${loc}/repositories/${repo}"
      check_perms "https://artifactregistry.googleapis.com/v1/${res}" "$res" \
        artifactregistry.repositories.downloadArtifacts
    else
      # gcr.io hosts can be Artifact Registry repositories, but the check does not map them: say so.
      echo "::notice::image ${img} of service ${svc} is not checked: not an Artifact Registry host the check reads."
    fi
  done <<< "$IMAGES"
done

# The roll refuses an empty list after the write: stop here, before it. Bootstrap mode lets the roll
# continue with a warning, so the check does the same.
if [ "$NAMED" -eq 0 ]; then
  if [ "${BOOTSTRAP:-false}" = "true" ]; then
    echo "::warning::services_csv holds no service name."
  else
    echo "::error::services_csv holds no service name. Nothing was written."
    ERRORS=$((ERRORS + 1))
  fi
fi

if [ "$ERRORS" -gt 0 ]; then
  echo "run_service_account ${RUN_SERVICE_ACCOUNT}: ${ERRORS} gap(s) in ${EXAMINED} resource(s) examined. Stopping before any write."
  exit 1
fi
echo "run_service_account ${RUN_SERVICE_ACCOUNT} passed: examined ${EXAMINED} resource(s)."
