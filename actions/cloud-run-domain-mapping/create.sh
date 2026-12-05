#!/usr/bin/env bash
# Create the mappings the check step planned, in input order. Never writes DNS, never deletes.
# Env-only inputs: PROJECT DRY_RUN RUNNER_TEMP. Spec: docs/cloud-run-domain-mapping.md.
set -eo pipefail

PLAN="${RUNNER_TEMP}/mapping-plan.tsv"
[ -s "$PLAN" ] || { echo "Nothing to create."; exit 0; }
while IFS=$'\t' read -r d s r; do
  if [ "$DRY_RUN" = "true" ]; then
    echo "would create: gcloud beta run domain-mappings create --service=${s} --domain=${d} --region=${r} --project=${PROJECT}"
    continue
  fi
  gcloud beta run domain-mappings create --service="$s" --domain="$d" --region="$r" --project="$PROJECT"
  echo "created: ${d} -> ${s}. The certificate lands on Google's schedule; re-run to read it."
done < "$PLAN"
