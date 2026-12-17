#!/usr/bin/env bash
# tests/live/hub_outage_live.sh: the live proof of `docker_hub_fallback` against the real Docker Hub refusing
# (plans/2026-12-17-docker-hub-fallback.md section 5). CI only: the job `hub-outage-live` of
# .github/workflows/ci.yml runs it through two make targets, once per leg of its matrix.
#
#   refuse   (make hub-refuse)       On the `refused` leg, write a made-up Docker Hub login into the runner's
#                                    Docker config; Docker Hub then refuses even public pulls at once ("incorrect
#                                    username or password"). A no-op on the `healthy` leg. It REFUSES to run unless
#                                    GITHUB_ACTIONS=true: on a laptop it would overwrite the real Docker login.
#   check    (make hub-outage-live)  After the two setup-buildx steps: what they did, which image the builder is,
#                                    the fixture build, and on the `refused` leg the two controls without which a
#                                    pass proves nothing (C1: the refusal is real and fast; C2: without the mirror
#                                    config the same builder is refused, so the config is what let the build pass).
#
# Environment: HUB_LEG (healthy|refused), and for `check` HUB_FIRST and HUB_MIRROR, the outcomes of the two setup
# steps (`success`, `failure`, `skipped`). Optional: RW_WORK (scratch directory; default $RUNNER_TEMP or .scratch).
#
# The checks keep going after a failed one, print what each saw, and the script exits non-zero when any failed or
# when fewer ran than the leg expects (a check that silently stopped running is a failure, not a pass).
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WORK="${RW_WORK:-${RUNNER_TEMP:-$ROOT/.scratch}/hub-outage-live}"
FIXTURE="$ROOT/tests/fixtures/hub-outage-live"
DEFAULT_IMAGE="moby/buildkit:buildx-stable-1"
MIRROR_IMAGE="mirror.gcr.io/moby/buildkit:buildx-stable-1"
C2_BUILDER="hub-outage-nomirror"
# Docker Hub's two refusals seen on 2026-12-16: the login text, or a 429.
REFUSAL='incorrect username or password|toomanyrequests|429 Too Many Requests'
# checks a leg runs: healthy 4 (two outcomes, the builder image, the fixture build); refused those 4 plus C1,
# C2's builder booting, C2's refused build, C2's builder removed
EXPECTED_HEALTHY=4
EXPECTED_REFUSED=8

say() { printf '%s\n' "$*"; }

LEG="${HUB_LEG:-}"

# ---------------------------------------------------------------- refuse

refuse() {
  if [ "${GITHUB_ACTIONS:-}" != "true" ]; then
    say "hub-refuse: refusing to run outside GitHub Actions: it overwrites the Docker login in \${DOCKER_CONFIG:-\$HOME/.docker}/config.json"
    exit 2
  fi
  if [ "$LEG" = "healthy" ]; then
    say "hub-refuse: healthy leg, nothing to do"
    return 0
  fi
  local dir="${DOCKER_CONFIG:-$HOME/.docker}" user pass auth
  # assembled here so no literal credential sits in the repo; plainly invented
  user="invented""-hub-outage""-user"
  pass="not""-a""-real""-password"
  auth="$(printf '%s:%s' "$user" "$pass" | base64 | tr -d '\n')"
  mkdir -p "$dir"
  printf '{"auths":{"https://index.docker.io/v1/":{"auth":"%s"}}}\n' "$auth" > "$dir/config.json"
  say "hub-refuse: refused leg, wrote a made-up Docker Hub login to $dir/config.json"
}

# ---------------------------------------------------------------- check

RAN=0
FAILED=0
pass() { RAN=$((RAN + 1)); say "ok   $1"; }
fail() { RAN=$((RAN + 1)); FAILED=$((FAILED + 1)); say "FAIL $1"; shift; for l in "$@"; do say "       $l"; done; }

# expect_eq label actual wanted
expect_eq() {
  if [ "$2" = "$3" ]; then pass "$1: $2"; else fail "$1" "saw '$2', want '$3'"; fi
}

head_of() { head -n "${2:-5}" "$1" | cut -c1-300; }

builder_images() { docker ps --filter name=buildx_buildkit --format '{{.Image}}' | sort -u | tr '\n' ' ' | sed 's/ $//'; }

cleanup_c2() { docker buildx rm "$C2_BUILDER" > /dev/null 2>&1 || true; }

check() {
  mkdir -p "$WORK"
  local first="${HUB_FIRST:-}" mirror="${HUB_MIRROR:-}" want_first want_mirror want_image
  if [ "$LEG" = "healthy" ]; then
    want_first=success; want_mirror=skipped; want_image="$DEFAULT_IMAGE"
  else
    want_first=failure; want_mirror=success; want_image="$MIRROR_IMAGE"
  fi
  say "hub_outage_live: leg=$LEG first=$first mirror=$mirror"

  expect_eq "the first setup step's outcome" "$first" "$want_first"
  expect_eq "the mirror setup step's outcome" "$mirror" "$want_mirror"
  expect_eq "the builder's image" "$(builder_images)" "$want_image"

  local rc
  docker buildx build --progress=plain "$FIXTURE" > "$WORK/fixture.txt" 2>&1 && rc=0 || rc=$?
  if [ "$rc" -eq 0 ]; then pass "the fixture build passed"; else fail "the fixture build failed (rc=$rc)" "$(head_of "$WORK/fixture.txt" 8)"; fi

  if [ "$LEG" = "refused" ]; then
    local t0 elapsed
    # C1: the refusal is real, and fast
    t0=$SECONDS
    docker pull "$DEFAULT_IMAGE" > "$WORK/c1.txt" 2>&1 && rc=0 || rc=$?
    elapsed=$((SECONDS - t0))
    if [ "$rc" -eq 0 ]; then
      fail "C1 docker pull $DEFAULT_IMAGE succeeded: Docker Hub is not refusing" "$(head_of "$WORK/c1.txt" 3)"
    elif ! grep -Eiq "$REFUSAL" "$WORK/c1.txt"; then
      fail "C1 docker pull failed, but not with Docker Hub's refusal (rc=$rc)" "$(head_of "$WORK/c1.txt" 5)"
    elif [ "$elapsed" -ge 10 ]; then
      fail "C1 the refusal took ${elapsed}s, want under 10s" "$(head_of "$WORK/c1.txt" 3)"
    else
      pass "C1 docker pull refused in ${elapsed}s: $(grep -Ei "$REFUSAL" "$WORK/c1.txt" | head -n 1 | cut -c1-200)"
    fi

    # C2: the same builder image WITHOUT the mirror config. It must boot, and then the build must be refused.
    local booted=0
    cleanup_c2
    docker buildx create --name "$C2_BUILDER" --driver docker-container \
      --driver-opt "image=$MIRROR_IMAGE" > "$WORK/c2-create.txt" 2>&1 && rc=0 || rc=$?
    if [ "$rc" -ne 0 ]; then
      fail "C2 the throwaway builder was not created (rc=$rc)" "$(head_of "$WORK/c2-create.txt" 5)"
    else
      docker buildx inspect "$C2_BUILDER" --bootstrap > "$WORK/c2-boot.txt" 2>&1 && rc=0 || rc=$?
      if [ "$rc" -eq 0 ] && grep -Eq '^[[:space:]]*Status:[[:space:]]*running' "$WORK/c2-boot.txt"; then
        booted=1
        pass "C2 the throwaway builder booted (Status: running)"
      else
        fail "C2 the throwaway builder did not boot (rc=$rc, no 'Status: running')" "$(head_of "$WORK/c2-boot.txt" 8)"
      fi
    fi
    if [ "$booted" -eq 1 ]; then
      docker buildx build --builder "$C2_BUILDER" --progress=plain "$FIXTURE" > "$WORK/c2-build.txt" 2>&1 && rc=0 || rc=$?
      if [ "$rc" -eq 0 ]; then
        fail "C2 the build PASSED without the mirror config: the mirror config proves nothing" "$(head_of "$WORK/c2-build.txt" 5)"
      elif ! grep -Eiq "$REFUSAL" "$WORK/c2-build.txt"; then
        fail "C2 the build failed, but not with Docker Hub's refusal (rc=$rc)" "$(head_of "$WORK/c2-build.txt" 8)"
      else
        pass "C2 the build was refused without the mirror config: $(grep -Ei "$REFUSAL" "$WORK/c2-build.txt" | head -n 1 | cut -c1-200)"
      fi
    else
      fail "C2 the build was not tried: the builder never booted"
    fi
    if docker buildx rm "$C2_BUILDER" > "$WORK/c2-rm.txt" 2>&1; then
      pass "C2 the throwaway builder was removed"
    else
      fail "C2 the throwaway builder was not removed" "$(head_of "$WORK/c2-rm.txt" 3)"
    fi
  fi

  local want=$EXPECTED_HEALTHY
  [ "$LEG" = "refused" ] && want=$EXPECTED_REFUSED
  say "hub_outage_live: $RAN checks ran (leg $LEG expects $want), $FAILED failed"
  if [ "$FAILED" -ne 0 ]; then exit 1; fi
  if [ "$RAN" -ne "$want" ]; then say "hub_outage_live: FAIL: $RAN checks ran, want $want"; exit 1; fi
  say "hub_outage_live: PASS"
}

MODE="${1:-}"
case "$MODE" in
  refuse | check) ;;
  *) say "usage: hub_outage_live.sh refuse|check"; exit 2 ;;
esac
# first, before anything: on a laptop `refuse` would overwrite the real Docker login
if [ "$MODE" = "refuse" ] && [ "${GITHUB_ACTIONS:-}" != "true" ]; then
  say "hub-refuse: refusing to run outside GitHub Actions: it overwrites the Docker login in \${DOCKER_CONFIG:-\$HOME/.docker}/config.json"
  exit 2
fi
case "$LEG" in
  healthy | refused) ;;
  *) say "hub_outage_live: HUB_LEG must be healthy or refused, got '${LEG}'"; exit 2 ;;
esac

if [ "$MODE" = "refuse" ]; then
  refuse
else
  trap cleanup_c2 EXIT
  check
fi
