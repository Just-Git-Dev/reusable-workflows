set -euo pipefail
DIGESTS="${LIVE_DIGESTS_FILE:-/tmp/live-digests.txt}"
: > "$DIGESTS"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
: > "$WORK/main-digests.txt"
: > "$WORK/summary.txt"
PROBLEMS=0
SLOTS_IN_USE=0

# One problem: our line, then Google's own error between stop-commands and its resume line,
# so a text that starts with `::` cannot act as a workflow command.
problem() {
  local where="$1" what="$2" who="$3" detail="${4:-}" stop
  echo "::error::could not read running images in ${where}: ${what} (as ${who}). Nothing was deleted."
  if [ -n "$detail" ]; then
    stop=$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')
    echo "::stop-commands::${stop}"
    printf '%s\n' "$detail" | head -c 2000
    echo
    echo "::${stop}::"
  fi
  PROBLEMS=$((PROBLEMS + 1))
}

# Tags become digests with the MAIN login, which can already read the repository.
resolve() {
  local ref="$1"
  : > "$WORK/resolve-err"
  if [[ "$ref" == *@sha256:* ]]; then
    echo "${ref#*@}"
    return 0
  fi
  local dig
  if ! dig=$(gcloud artifacts docker images describe "$ref" \
               --format='value(image_summary.digest)' 2>"$WORK/err" </dev/null); then
    cat "$WORK/err" > "$WORK/resolve-err"
    return 1
  fi
  if [ -z "$dig" ]; then
    echo "the registry answered without a digest" > "$WORK/resolve-err"
    return 1
  fi
  echo "$dig"
}

# One list, every page. Items are collected into $out. Returns 1 after printing the problem.
read_list() {
  local proj="$1" region="$2" kind="$3" tok="$4" sa="$5" out="$6"
  local api what want cont="" seen=" " code url detail
  if [ "$kind" = services ]; then
    api="serving.knative.dev/v1"; what="the list of services"; want=ServiceList
  else
    api="run.googleapis.com/v1"; what="the list of jobs"; want=JobList
  fi
  echo '[]' > "$out"
  while :; do
    url="https://${region}-run.googleapis.com/apis/${api}/namespaces/${proj}/${kind}"
    if [ -n "$cont" ]; then
      url="${url}?continue=$(jq -rn --arg c "$cont" '$c|@uri')"
    fi
    : > "$WORK/page.json"
    code=$(printf 'header = "Authorization: Bearer %s"\n' "$tok" \
             | curl -sS --max-time 120 -K - -o "$WORK/page.json" -w '%{http_code}' "$url" 2>"$WORK/err") || code=000
    if [ "$code" != 200 ]; then
      detail=$(jq -r '.error.message // empty' "$WORK/page.json" 2>/dev/null || true)
      [ -n "$detail" ] || detail="HTTP ${code} $(head -c 500 "$WORK/page.json") $(cat "$WORK/err")"
      problem "${proj}/${region}" "$what" "$sa" "$detail"
      return 1
    fi
    # Exactly the list that was asked for, with no error in it, and every field the loop reads
    # of the right type.
    if ! jq -e --arg want "$want" 'type == "object" and .kind == $want and (has("error") | not)
                and ((if has("items") then .items else [] end) | type == "array" and all(type == "object"))
                and ((if has("metadata") then .metadata else {} end) | type == "object"
                     and ((if has("continue") then .continue else "" end) | type == "string"))' \
           "$WORK/page.json" >/dev/null 2>&1; then
      problem "${proj}/${region}" "$what" "$sa" "the answer is not the ${want} that was asked for: $(head -c 300 "$WORK/page.json")"
      return 1
    fi
    if jq -e '(.unreachable // []) | length > 0' "$WORK/page.json" >/dev/null 2>&1; then
      problem "${proj}/${region}" "$what" "$sa" "unreachable: $(jq -c '.unreachable' "$WORK/page.json")"
      return 1
    fi
    if ! jq -s '.[0] + (.[1].items // [])' "$out" "$WORK/page.json" > "$WORK/merged.json" \
       || ! cont=$(jq -r '.metadata.continue // ""' "$WORK/page.json"); then
      problem "${proj}/${region}" "$what" "$sa" "the answer could not be merged: $(head -c 300 "$WORK/page.json")"
      return 1
    fi
    mv "$WORK/merged.json" "$out"
    [ -n "$cont" ] || return 0
    case "$seen" in
      *" ${cont} "*)
        problem "${proj}/${region}" "$what" "$sa" "the same continue token came back twice"
        return 1 ;;
    esac
    seen="${seen}${cont} "
  done
}

# One service or job: its image must exist, and a tag of this repository must resolve.
record() {
  local kind="$1" name="$2" img="$3" where="$4" sa="$5" dig
  if [ -z "$img" ]; then
    problem "$where" "$kind $name" "$sa"
    return 0
  fi
  case "$img" in
    "$REPO_PATH"/*) ;;
    *) echo "skip (other repo): $kind/$name -> $img"; return 0 ;;
  esac
  if ! dig=$(resolve "$img"); then
    problem "$where" "$kind $name, image $img" "$sa" "$(cat "$WORK/resolve-err")"
    return 0
  fi
  echo "$dig" >> "$DIGESTS"
  [ "$where" != "$GCP_PROJECT/$GCP_REGION" ] || echo "$dig" >> "$WORK/main-digests.txt"
  IMAGES=$((IMAGES + 1))
  echo "live: $kind/$name -> $img ($dig)"
}

# Read one project: services, then jobs. $4 is the credentials file ('' = the main login).
read_project() {
  local proj="$1" region="$2" sa="$3" cred="$4" allow_empty="$5" is_main="$6"
  local where="${proj}/${region}" before="$PROBLEMS" tok kind name img n_svc=0 n_job=0
  IMAGES=0
  if [ -n "$cred" ]; then
    tok=$(CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE="$cred" gcloud auth print-access-token 2>"$WORK/err") || tok=""
  else
    tok=$(gcloud auth print-access-token 2>"$WORK/err") || tok=""
  fi
  if [ -z "$tok" ]; then
    problem "$where" "the list of services" "$sa" "$(cat "$WORK/err")"
    problem "$where" "the list of jobs" "$sa" "$(cat "$WORK/err")"
    return 0
  fi
  for kind in services jobs; do
    if read_list "$proj" "$region" "$kind" "$tok" "$sa" "$WORK/items-$kind.json"; then
      local one=${kind%s} rows="$WORK/rows-$kind.tsv" want_rows got_rows
      # Rows go to a file first, so jq's own status is seen and a gcloud call cannot read them.
      rm -f "$rows.failed"
      # Fields are joined with the unit separator, a character `read` does not treat as blank,
      # so an empty name cannot slide the image into its place.
      jq -r --arg kind "$kind" '
        def s: if type == "string" then gsub("[\u0000-\u001f\u007f]"; "?") else "" end;
        .[] | [((try .metadata.name catch "") // "" | s),
               ((try (if $kind == "services" then .spec.template.spec.containers[0].image
                      else .spec.template.spec.template.spec.containers[0].image end) catch "") // "" | s)]
        | join("\u001f")' "$WORK/items-$kind.json" > "$rows" || : > "$rows.failed"
      want_rows=$(jq 'length' "$WORK/items-$kind.json") || want_rows=-1
      got_rows=$(wc -l < "$rows" | tr -d ' ')
      if [ -e "$rows.failed" ] || [ "$want_rows" != "$got_rows" ]; then
        problem "$where" "the list of ${kind}" "$sa" "${got_rows} of ${want_rows} entries could be read"
        continue
      fi
      while IFS=$'\037' read -r name img; do
        record "$one" "$name" "$img" "$where" "$sa"
        if [ "$kind" = services ]; then n_svc=$((n_svc + 1)); else n_job=$((n_job + 1)); fi
      done < "$rows"
    fi
  done
  echo "- \`${proj}\` (${region}): ${n_svc} service(s), ${n_job} job(s), ${IMAGES} image(s) from this repository" >> "$WORK/summary.txt"
  if [ "$is_main" = false ] && [ "$PROBLEMS" -eq "$before" ] && [ $((n_svc + n_job)) -eq 0 ]; then
    if [ "$allow_empty" = true ]; then
      echo "::warning::${where} has 0 services and 0 jobs (allow_empty)."
    else
      echo "::error::${where} was read and has 0 services and 0 jobs. Check the region. If nothing is deployed there yet, set \"allow_empty\": true on its entry. Nothing was deleted."
      PROBLEMS=$((PROBLEMS + 1))
    fi
  elif [ "$is_main" = false ] && [ "$allow_empty" = true ] && [ "$PROBLEMS" -eq "$before" ]; then
    echo "::notice::${where} is no longer empty: remove allow_empty."
  fi
}

# A slot in use needs its credentials file. Never fall back to the main login.
for n in 1 2 3; do
  p="SLOT_${n}_PROJECT"; c="SLOT_${n}_CRED"
  [ -n "${!p:-}" ] || continue
  SLOTS_IN_USE=$((SLOTS_IN_USE + 1))
  if [ ! -s "${!c:-}" ]; then
    r="SLOT_${n}_REGION"
    echo "::error::live_image_projects: the login for ${!p}/${!r} left no credentials file. Nothing was deleted."
    exit 1
  fi
done

read_project "$GCP_PROJECT" "$GCP_REGION" "$SERVICE_ACCOUNT" "" false true
for n in 1 2 3; do
  p="SLOT_${n}_PROJECT"; r="SLOT_${n}_REGION"; s="SLOT_${n}_SA"; a="SLOT_${n}_ALLOW_EMPTY"; c="SLOT_${n}_CRED"
  [ -n "${!p:-}" ] || continue
  read_project "${!p}" "${!r}" "${!s}" "${!c}" "${!a:-false}" false
done

if [ "$SLOTS_IN_USE" -gt 0 ]; then
  {
    echo "### Projects read for running images"
    echo
    cat "$WORK/summary.txt"
    echo
  } >> "$GITHUB_STEP_SUMMARY"
fi
if [ "$PROBLEMS" -gt 0 ]; then
  echo "::error::${PROBLEMS} problem(s) reading what runs. Nothing was deleted."
  exit 1
fi

sort -u -o "$DIGESTS" "$DIGESTS"
COUNT=$(wc -l < "$DIGESTS" | tr -d ' ')
echo "Collected $COUNT live digest(s)."
# The stop still looks at gcp_project alone: a listed project cannot hide an empty production.
MAIN_COUNT=$(sort -u "$WORK/main-digests.txt" | wc -l | tr -d ' ')
if [ "$MAIN_COUNT" -eq 0 ]; then
  echo "::error::No live digests resolved for $REPO_PATH. Aborting for safety."
  exit 1
fi
