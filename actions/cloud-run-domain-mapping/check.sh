#!/usr/bin/env bash
# Check every mapping (apex, ownership, service, CNAME, mapping state) and write the plan.
# All checks for all mappings run before anything is created; this script never writes to GCP
# or DNS. Env-only inputs: MAPPINGS PROJECT SA DNS_RESOLVER STUCK_AFTER_HOURS RUNNER_TEMP.
# Spec: docs/cloud-run-domain-mapping.md ("What it does, per mapping", "The fixes it prints").
set -eo pipefail

PLAN="${RUNNER_TEMP}/mapping-plan.tsv"
: > "$PLAN"
errors=0
err() { echo "::error::$1"; errors=$((errors + 1)); }

[[ "$STUCK_AFTER_HOURS" =~ ^[0-9]+$ ]] || { echo "::error::stuck_after_hours must be a whole number, got '${STUCK_AFTER_HOURS}'."; exit 1; }
[[ "$DNS_RESOLVER" =~ ^[A-Za-z0-9.:-]+$ ]] || { echo "::error::dns_resolver '${DNS_RESOLVER}' is not a plain host or address."; exit 1; }

# Parse everything first: a malformed line refuses the run before any gcloud call.
domains=(); services=(); regions=()
n=0
while IFS= read -r line || [ -n "$line" ]; do
  n=$((n + 1))
  line="${line%$'\r'}"
  trimmed="${line#"${line%%[![:space:]]*}"}"
  [ -n "$trimmed" ] || continue
  [ "${trimmed:0:1}" != "#" ] || continue
  read -r -a f <<<"$trimmed"
  if [ "${#f[@]}" -ne 3 ]; then
    echo "::error::mappings line ${n} ('${trimmed}') must be '<domain> <service> <region>' (3 fields, got ${#f[@]})."
    exit 1
  fi
  if ! [[ "${f[0]}" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ && "${f[1]}" =~ ^[a-z][a-z0-9-]*$ && "${f[2]}" =~ ^[a-z0-9-]+$ ]]; then
    echo "::error::mappings line ${n} ('${trimmed}') has an invalid domain, service or region."
    exit 1
  fi
  domains+=("$(printf '%s' "${f[0]}" | tr '[:upper:]' '[:lower:]')"); services+=("${f[1]}"); regions+=("${f[2]}")
done <<<"$MAPPINGS"
[ "${#domains[@]}" -gt 0 ] || { echo "::error::mappings has no entries."; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

for i in "${!domains[@]}"; do
  d="${domains[$i]}"; s="${services[$i]}"; r="${regions[$i]}"
  echo "== ${d} -> ${s} (${r})"

  # 1. apex: a label count, not a public-suffix lookup (known limitation, see the spec).
  IFS=. read -r -a labels <<<"$d"
  if [ "${#labels[@]}" -le 2 ]; then
    err "${d}: apex mappings need A/AAAA records; out of scope."
    continue
  fi

  # 2. ownership: SA must be a verified owner of a domain covering <domain>.
  token=$(gcloud auth print-access-token 2>/dev/null) || token=""
  if [ -z "$token" ]; then
    err "${d}: could not get an access token for ${SA}. Fix: access-provisioning repo: declare the domain-mapper SA in ${PROJECT}'s config holding domainMapper, WIF-bound to the root repo's repo-admin Environment, and run its Provision."
    continue
  fi
  resp="${work}/auth-${i}.json"
  code=$(curl -sS -o "$resp" -w '%{http_code}' --max-time 30 \
           -H "Authorization: Bearer ${token}" \
           "https://run.googleapis.com/v1/projects/${PROJECT}/locations/${r}/authorizeddomains" || true)
  if [ "$code" != "200" ]; then
    err "${d}: listing authorized domains returned HTTP ${code:-000}. Fix: access-provisioning repo: declare the domain-mapper SA in ${PROJECT}'s config holding domainMapper (run.authorizeddomains.list), WIF-bound to the root repo's repo-admin Environment, and run its Provision."
    continue
  fi
  covered=false
  while IFS= read -r ad; do
    [ -n "$ad" ] || continue
    if [ "$d" = "$ad" ] || [ "${d%."$ad"}" != "$d" ]; then covered=true; break; fi
  done < <(jq -r '.domains[]?.id // empty' "$resp")
  if [ "$covered" != "true" ]; then
    listed=$(jq -r '[.domains[]?.id] | join(", ")' "$resp")
    err "${d}: no verified domain of ${SA} covers it (verified: ${listed:-none}). Fix: access-provisioning repo: add ${SA} as an owner of ${d#*.} in its Search Console config and run its Search Console workflow."
    continue
  fi

  # 3. target service: NOT_FOUND is missing; anything else is CANNOT-VERIFY, never "missing".
  se="${work}/svc-${i}.err"
  if ! gcloud run services describe "$s" --region="$r" --project="$PROJECT" --format=json >/dev/null 2>"$se"; then
    if /usr/bin/grep -q 'NOT_FOUND' "$se"; then
      err "${d}: run F7 (repos-deploy-scope) first: ${s} does not exist in ${PROJECT}/${r}."
    else
      err "${d}: CANNOT-VERIFY that ${s} exists in ${PROJECT}/${r}: $(head -c 300 "$se" | tr '\n' ' ')"
    fi
    continue
  fi

  # 4. CNAME must already point at Google (a mapping made first can sit without a certificate).
  cname=$(dig +short CNAME "$d" "@${DNS_RESOLVER}" | head -n1 | tr '[:upper:]' '[:lower:]')
  cname="${cname%.}"
  if [ "$cname" != "ghs.googlehosted.com" ]; then
    found="${cname:-none}"
    hint=""
    if [ -z "$cname" ]; then
      a=$(dig +short A "$d" "@${DNS_RESOLVER}" | head -n1)
      [ -z "$a" ] || hint=" (probably proxied: only A records answer, ${a})"
    fi
    err "${d}: CNAME is not ghs.googlehosted.com. Fix: access-provisioning repo: add '${d} CNAME ghs.googlehosted.com', DNS-only (proxied: false), to its DNS zone file; merging applies it. Found: ${found}${hint}"
    continue
  fi

  # 5. mapping state.
  me="${work}/map-${i}.err"; mj="${work}/map-${i}.json"
  if gcloud beta run domain-mappings describe --domain="$d" --region="$r" --project="$PROJECT" --format=json >"$mj" 2>"$me"; then
    other=$(jq -r '.spec.routeName // ""' "$mj")
    if [ "$other" != "$s" ]; then
      err "${d}: mapped to ${other}; this workflow never re-targets."
      continue
    fi
    ready=$(jq -r '[.status.conditions[]? | select(.type=="Ready" and .status=="True")] | length' "$mj")
    certok=$(jq -r '[.status.conditions[]? | select(.type=="CertificateProvisioned" and .status=="True")] | length' "$mj")
    if [ "$ready" -ge 1 ] && [ "$certok" -ge 1 ]; then
      echo "no-op: ${d} is mapped to ${s} and its certificate is ready."
      continue
    fi
    msg=$(jq -r '[.status.conditions[]? | select(.type=="CertificateProvisioned" or .type=="Ready") | .message // empty] | first // "no condition message"' "$mj")
    created=$(jq -r '.metadata.creationTimestamp | sub("\\.[0-9]+"; "") | fromdateiso8601' "$mj")
    now=$(date +%s)
    age_h=$(( (now - created) / 3600 ))
    if [ "$age_h" -ge "$STUCK_AFTER_HOURS" ]; then
      err "${d}: stuck. The mapping is ${age_h} h old with no certificate (${msg}): delete it by hand, then re-run; this workflow never deletes."
    else
      echo "::warning::pending: ${d} is mapped to ${s}, ${age_h} h old, certificate not ready yet (${msg})."
    fi
  elif /usr/bin/grep -qi 'NOT_FOUND\|not found' "$me"; then
    printf '%s\t%s\t%s\n' "$d" "$s" "$r" >> "$PLAN"
    echo "plan: create ${d} -> ${s}"
  else
    err "${d}: CANNOT-VERIFY the mapping state: $(head -c 300 "$me" | tr '\n' ' ')"
  fi
done

if [ "$errors" -gt 0 ]; then
  echo "::error::${errors} mapping check(s) refused; nothing was created."
  exit 1
fi
echo "All ${#domains[@]} mapping(s) passed their checks; $(wc -l < "$PLAN" | tr -d ' ') to create."
