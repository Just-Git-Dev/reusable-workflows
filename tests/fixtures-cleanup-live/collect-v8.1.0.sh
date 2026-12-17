set -euo pipefail
: > /tmp/live-digests.txt

resolve() {
  local ref="$1"
  if [[ "$ref" == *@sha256:* ]]; then
    echo "${ref#*@}"
  else
    gcloud artifacts docker images describe "$ref" \
      --format='value(image_summary.digest)' 2>/dev/null || echo ""
  fi
}

record() {
  local kind="$1" name="$2" img="$3"
  [ -z "$img" ] && return 0
  case "$img" in
    "$REPO_PATH"/*) ;;
    *) echo "skip (other repo): $kind/$name -> $img"; return 0 ;;
  esac
  local dig
  dig=$(resolve "$img")
  if [ -z "$dig" ]; then
    echo "::error::Could not resolve live image for $kind/$name ($img). Aborting for safety."
    exit 1
  fi
  echo "$dig" >> /tmp/live-digests.txt
  echo "live: $kind/$name -> $img ($dig)"
}

for svc in $(gcloud run services list --region="$GCP_REGION" --project="$GCP_PROJECT" \
               --format='value(metadata.name)'); do
  IMG=$(gcloud run services describe "$svc" --region="$GCP_REGION" --project="$GCP_PROJECT" \
          --format='value(spec.template.spec.containers[0].image)' 2>/dev/null || echo "")
  record service "$svc" "$IMG"
done

for job in $(gcloud run jobs list --region="$GCP_REGION" --project="$GCP_PROJECT" \
               --format='value(metadata.name)'); do
  IMG=$(gcloud run jobs describe "$job" --region="$GCP_REGION" --project="$GCP_PROJECT" \
          --format='value(spec.template.spec.template.spec.containers[0].image)' 2>/dev/null || echo "")
  record job "$job" "$IMG"
done

sort -u -o /tmp/live-digests.txt /tmp/live-digests.txt
COUNT=$(wc -l < /tmp/live-digests.txt | tr -d ' ')
echo "Collected $COUNT live digest(s)."
if [ "$COUNT" -eq 0 ]; then
  echo "::error::No live digests resolved for $REPO_PATH. Aborting for safety."
  exit 1
fi
