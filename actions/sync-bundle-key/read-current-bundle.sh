#!/usr/bin/env bash
# Read the newest ENABLED bundle version into /tmp/bundle.env.
# Env-only inputs (never interpolated): see the step's env: in action.yml.
# Step body moved verbatim from the v4.0.0 reusable workflow; docs/sync-bundle-key-action.md.
set -eo pipefail

# Classify a describe failure from stderr (stdout is discarded; stderr is read only to classify).
# Any failure used to read as "does not exist", which sent a caller SA lacking IAM hunting for a
# missing secret.
DESCRIBE_ERR=$(mktemp)
if ! gcloud secrets describe "$BUNDLE_SECRET" --project="$GCP_PROJECT" >/dev/null 2>"$DESCRIBE_ERR"; then
  # `HTTP 403`, not a bare 403: a project number in a NOT_FOUND message can contain "403".
  if grep -qiE 'PERMISSION_DENIED|Permission denied|HTTP 403' "$DESCRIBE_ERR"; then
    ACTIVE=$(gcloud config get-value account 2>/dev/null || true)
    echo "::error::Permission denied reading secret $BUNDLE_SECRET in $GCP_PROJECT as ${ACTIVE:-<unknown account>}. The secret may exist; this account lacks access. The bundle's IAM is granted by the repos-secrets workflow (F8, docs/repos-secrets.md): run it to grant the deployer SA access."
    cat "$DESCRIBE_ERR" >&2
  elif grep -qE 'NOT_FOUND|not found' "$DESCRIBE_ERR"; then
    echo "::error::Secret $BUNDLE_SECRET does not exist in $GCP_PROJECT. Create it first."
  else
    cat "$DESCRIBE_ERR" >&2
  fi
  rm -f "$DESCRIBE_ERR"
  exit 1
fi
rm -f "$DESCRIBE_ERR"
# `--limit=1` rather than `| head -1`: head closing the pipe can
# SIGPIPE gcloud, which under pipefail would fail the step.
CURRENT_VERSION=$(gcloud secrets versions list "$BUNDLE_SECRET" \
  --project="$GCP_PROJECT" --filter='state=ENABLED' \
  --sort-by=~createTime --limit=1 --format='value(name)')
if [ -n "$CURRENT_VERSION" ]; then
  gcloud secrets versions access "$CURRENT_VERSION" \
    --secret="$BUNDLE_SECRET" --project="$GCP_PROJECT" > /tmp/bundle.env
  echo "current_version=$CURRENT_VERSION" >> "$GITHUB_OUTPUT"
  echo "Current enabled version: $CURRENT_VERSION"
else
  : > /tmp/bundle.env
  echo "No enabled version yet — starting from an empty bundle."
fi
