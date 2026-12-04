#!/usr/bin/env bash
# List, create or rotate the Turnstile widget, then hand its two halves to Environment ENV_NAME.
# Every write is `--env ENV_NAME`; nothing is written when the state already matches (T1, T4).
# The widget secret is masked the moment it is parsed and travels by stdin only (T5).
# Env-only inputs (never interpolated): see the step's env: in the workflow.
# Page: docs/ensure-turnstile.md.
set -euo pipefail

echo "::add-mask::$CF_TURNSTILE_TOKEN"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
base="https://api.cloudflare.com/client/v4/accounts/${ACCOUNT_ID}/challenges/widgets"
summary="${GITHUB_STEP_SUMMARY:-/dev/null}"

# cf <method> <url> <out-file> [body-file]: the bearer goes to curl as a config on stdin, never
# argv. Fails on a non-2xx status AND on `success: false`; on failure it prints the status and the
# API's error list only, never the body (a create/rotate body holds the secret).
cf() {
  local method="$1" url="$2" out="$3" body="${4:-}" code
  local args=(--silent --show-error --request "$method" --output "$out" --write-out '%{http_code}' --config -)
  args+=(--header 'Content-Type: application/json')
  [ -z "$body" ] || args+=(--data "@$body")
  code="$(printf 'header = "Authorization: Bearer %s"\n' "$CF_TURNSTILE_TOKEN" | curl "${args[@]}" "$url")" || code="curl-failed"
  if [[ ! "$code" =~ ^2[0-9][0-9]$ ]] || [ "$(jq -r '.success' "$out" 2>/dev/null)" != "true" ]; then
    echo "::error::Cloudflare $method ${url##*/accounts/} answered HTTP $code: $(jq -c '.errors // "no error list"' "$out" 2>/dev/null || echo "unparseable body")"
    return 1
  fi
}

# 1. List every page (per_page 50) and match by name.
: > "$work/all.json"
page=1
while :; do
  cf GET "${base}?page=${page}&per_page=50" "$work/page.json"
  jq -c '.result[]' "$work/page.json" >> "$work/all.json"
  got="$(jq -r '.result | length' "$work/page.json")"
  [ "$got" -ge 50 ] || break
  page=$((page + 1))
done
examined="$(wc -l < "$work/all.json" | tr -d ' ')"
matches="$(jq -c --arg n "$WIDGET_NAME" 'select(.name == $n)' "$work/all.json" | wc -l | tr -d ' ')"
echo "examined $examined widget(s), $matches named $WIDGET_NAME"
[ "$matches" -le 1 ] || { echo "::error::$matches widgets are named $WIDGET_NAME; delete the duplicates in the Cloudflare dashboard"; exit 1; }

found="no"; sitekey=""
if [ "$matches" -eq 1 ]; then
  found="yes"
  sitekey="$(jq -r --arg n "$WIDGET_NAME" 'select(.name == $n) | .sitekey' "$work/all.json")"
  if [ -z "$sitekey" ] || [ "$sitekey" = "null" ]; then echo "::error::the listed widget has no sitekey"; exit 1; fi
  for d in $DOMAINS; do
    if ! jq -e --arg n "$WIDGET_NAME" --arg d "$d" 'select(.name == $n) | .domains | index($d) != null' "$work/all.json" >/dev/null; then
      echo "::warning::widget '$WIDGET_NAME' does not serve '$d'; it is never edited here: fix it in the dashboard"
    fi
  done
  # An existing widget never returns its secret: without a rotate, the Environment must already hold it.
  if [ "$ROTATE" != "true" ]; then
    gh api "repos/${ORG}/${SECRET_REPO}/environments/${ENV_NAME}/secrets" > "$work/envsecrets.json"
    if ! jq -e --arg n "$SECRET_NAME" '.secrets[]? | select(.name == $n)' "$work/envsecrets.json" >/dev/null; then
      echo "::error::widget '$WIDGET_NAME' exists but $SECRET_NAME is absent in Environment ${ENV_NAME} of ${ORG}/${SECRET_REPO}. Cloudflare returns a widget secret only at create and rotate: re-run with rotate_secret: true"
      exit 1
    fi
  fi
fi

# 2. T4: read the live site key, so an idempotent run is a zero-write run.
sitekey_differs() { # <sitekey>
  local live errf rc=0
  errf="$work/get.err"
  live="$(gh variable get "$SITEKEY_VAR" --env "$ENV_NAME" --repo "${ORG}/${SITEKEY_REPO}" 2>"$errf")" || rc=$?
  if [ "$rc" -ne 0 ]; then
    /usr/bin/grep -qiE '404|not found' "$errf" || { echo "::error::cannot read $SITEKEY_VAR: $(head -c 300 "$errf")"; exit 1; }
    return 0   # missing: write it
  fi
  [ "$live" != "$1" ]
}

# 3. Dry run: print the plan, write nothing.
if [ "$DRY_RUN" = "true" ]; then
  if [ "$found" = "no" ]; then plan="would create the widget, write $SECRET_NAME to $SECRET_REPO and $SITEKEY_VAR to $SITEKEY_REPO (Environment $ENV_NAME)"
  else
    key="unchanged"; ! sitekey_differs "$sitekey" || key="would write site key $SITEKEY_VAR to $SITEKEY_REPO (Environment $ENV_NAME)"
    if [ "$ROTATE" = "true" ]; then plan="would rotate the secret (old one valid 2 h), write $SECRET_NAME to $SECRET_REPO; site key: $key"
    else plan="$SECRET_NAME left alone; site key: $key"; fi
  fi
  echo "dry run: $plan"
  { echo "### Turnstile widget, Environment $ENV_NAME (dry run, nothing written)"
    echo "- widget \`$WIDGET_NAME\`: found=$found"
    echo "- $plan"; } >> "$summary"
  exit 0
fi

# 4. Write. put_secret takes the value by argument inside this shell only; it goes out on stdin.
put_secret() {
  echo "::add-mask::$1"
  printf '%s' "$1" | gh secret set "$SECRET_NAME" --env "$ENV_NAME" --repo "${ORG}/${SECRET_REPO}"
}
secret_written="no"; key_written="no"
if [ "$found" = "no" ]; then
  jq -n --arg n "$WIDGET_NAME" --arg m "$WIDGET_MODE" --arg d "$DOMAINS" \
    '{name: $n, mode: $m, domains: ($d | split(" ") | map(select(. != "")))}' > "$work/create.json"
  cf POST "$base" "$work/resp.json" "$work/create.json"
  secret="$(jq -r '.result.secret' "$work/resp.json")"
  sitekey="$(jq -r '.result.sitekey' "$work/resp.json")"
  if [ -z "$secret" ] || [ "$secret" = "null" ] || [ -z "$sitekey" ] || [ "$sitekey" = "null" ]; then
    echo "::error::create answered success without a sitekey and secret"; exit 1
  fi
  echo "::add-mask::$secret"
  rm -f "$work/resp.json"
  put_secret "$secret" || { echo "::error::widget created but the write of $SECRET_NAME to ${SECRET_REPO} failed; re-run with rotate_secret: true"; exit 1; }
  secret_written="yes"
  echo "created widget, sitekey $sitekey"
elif [ "$ROTATE" = "true" ]; then
  jq -n '{invalidate_immediately: false}' > "$work/rotate.json"
  cf POST "$base/${sitekey}/rotate_secret" "$work/resp.json" "$work/rotate.json"
  secret="$(jq -r '.result.secret' "$work/resp.json")"
  if [ -z "$secret" ] || [ "$secret" = "null" ]; then echo "::error::rotate answered success without a secret"; exit 1; fi
  echo "::add-mask::$secret"
  rm -f "$work/resp.json"
  put_secret "$secret" || { echo "::error::secret rotated but the write of $SECRET_NAME to ${SECRET_REPO} failed; re-run with rotate_secret: true (each rotation keeps the previous secret valid 2 h)"; exit 1; }
  secret_written="yes"
  echo "rotated secret for sitekey $sitekey"
fi

if [ "$found" = "no" ] || sitekey_differs "$sitekey"; then
  printf '%s' "$sitekey" | gh variable set "$SITEKEY_VAR" --env "$ENV_NAME" --repo "${ORG}/${SITEKEY_REPO}"
  key_written="yes"
fi

{
  echo "### Turnstile widget, Environment $ENV_NAME"
  echo "- widget \`$WIDGET_NAME\`: found=$found"
  if [ "$secret_written" = "no" ] && [ "$key_written" = "no" ]; then
    echo "- unchanged: nothing written"
  else
    echo "- site key (public) \`$sitekey\`: $SITEKEY_VAR $([ "$key_written" = yes ] && echo "written to" || echo "already current on") $SITEKEY_REPO"
    if [ "$secret_written" = "yes" ]; then
      echo "- $SECRET_NAME written to $SECRET_REPO. NOT yet in the backend's \`<d>-env\` bundle: run the backend's sync-bundle-key caller for \`$ENV_NAME\` (as \`<d>-deployer\`), within the 2 h overlap window after a rotation."
    else
      echo "- $SECRET_NAME in $SECRET_REPO left alone"
    fi
  fi
} >> "$summary"
