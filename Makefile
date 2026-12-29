# Fast publish checks: the pre-push hook AND ci.yml run them; the suites run in CI only (owner rule
# 2026-12-14). ci.yml calls the same targets, so the two cannot drift (tests/run_ci_make_tests.py
# fails if they do). Tool pins below must equal SC_VERSION / AL_VERSION / PROM_VERSION in ci.yml.
SHELL := bash
.SHELLFLAGS := -eo pipefail -c

SHELLCHECK_VERSION := 0.11.0
ACTIONLINT_VERSION := 1.7.12
ZIZMOR_VERSION := 1.31.1
PROMTOOL_VERSION := 3.13.1
# From the v3.13.1 release's sha256sums.txt; linux-amd64 must equal PROM_SHA256 in ci.yml.
PROMTOOL_SHA256_darwin-arm64 := 28d1f1224b2a22f84c801487fad4b3bd58f94a8cb58cf9340557e787030c9703
PROMTOOL_SHA256_darwin-amd64 := bc6cef4bdbeb3d0974ac161684dd2a0c4d4e341a13a4a634917b1c09d0f33fc5
PROMTOOL_SHA256_linux-amd64 := 962b812371aff838d152b6ff2d56fdb7a6396f5542f48ebf73421b9721f0d103
# A fetched promtool (see tools-promtool) goes first on PATH for every target.
export PATH := $(CURDIR)/.tools/bin:$(PATH)

# Fast publish checks: the pre-push hook AND ci.yml run them (owner rule 2026-12-14); order here is
# the hook's run order. Add a check by adding a target, listing it here and calling it in ci.yml.
PREPUSH_CHECKS := tools actionlint canary shellcheck preflight zizmor
# Laptop-only, run by the hook after PREPUSH_CHECKS. secrets scans only the pushed commits.
LOCAL_CHECKS := names secrets
# ci.yml runs these; the laptop runs one on demand (make <target>), never as a set (owner rule
# 2026-12-14: a public repo runs its test suites in GitHub CI). Each must carry a
# `"waiver": "ci-only"` naming its target in .workflow-preflight.json (tests/run_ci_make_tests.py).
# version-sweep is also reached from the hook, as preflight's configured verifier.
CI_ONLY_CHECKS := venv catalog docs-coverage doc-anchors version-sweep stamp-tests v1-frozen \
  v1-selftest doc-examples plan-fixtures secret-plan-fixtures repos-plan-fixtures \
  concurrency-groups step-bodies step-bodies-ops release-gate refresh-api-spec release-flow release-source release-live-check image-identity \
  compile-actions tools-promtool alertgen alert-catalog ci-gate-tests preflight-suite \
  needs-green secrets-selftest k8s-live buildx-live hub-refuse hub-outage-live
# Everything ci.yml must call. Derived; no aggregate target runs it.
CHECKS := $(PREPUSH_CHECKS) $(CI_ONLY_CHECKS)

# Commits whose messages `make names` scans. The pre-push hook pins the tree to the pushed commit,
# so origin/main..HEAD is exactly what is being pushed.
NAMES_RANGE ?= origin/main..HEAD

# CI runs python3.12; prefer it, then 3.13 (the laptop's python3 may be newer).
PYBIN := $(shell command -v python3.12 || command -v python3.13 || command -v python3)
VENV := .venv
PY := $(VENV)/bin/python
# Set EXPECT=vX.Y.Z (ci.yml does, on a tag push) to also assert the tree agrees with that tag.
EXPECT ?=

.PHONY: prepush ci hooks $(CHECKS) $(LOCAL_CHECKS) tools-gitleaks

# The pre-push hook's gate: the fast publish checks only, in the lists' order.
prepush:
	@if [ "$$(git config core.hooksPath 2>/dev/null)" != ".githooks" ]; then \
	  echo "prepush: warning: pre-push hook not installed; run 'make hooks'"; fi
	@start=$$(date +%s); n=0; for t in $(PREPUSH_CHECKS) $(LOCAL_CHECKS); do \
	  echo "== prepush: $$t"; \
	  make --no-print-directory $$t || { echo "prepush: FAILED at target '$$t' ($$n of $(words $(PREPUSH_CHECKS) $(LOCAL_CHECKS)) checks passed before it)"; exit 1; }; \
	  n=$$((n+1)); \
	done; echo "prepush: OK, $$n of $(words $(PREPUSH_CHECKS) $(LOCAL_CHECKS)) checks ran and passed, $$(( $$(date +%s) - start ))s"

# Retired: a stale "run make ci before pushing" must fail loudly, not run suites on the laptop.
ci:
	@echo "make ci is retired: the hook runs \`make prepush\`; the suites run in GitHub CI on the pull request; to reproduce one CI job run \`make <target>\`" >&2; exit 2

hooks:
	git config core.hooksPath .githooks
	@echo "pre-push hook installed (core.hooksPath=.githooks)"

# Fails when a local linter differs from the version CI pins: another version is not the same gate.
tools:
	@bad=0; \
	got=$$(shellcheck --version 2>/dev/null | sed -n 's/^version: //p'); \
	[ "$$got" = "$(SHELLCHECK_VERSION)" ] || { echo "tools: shellcheck '$$got' != pinned $(SHELLCHECK_VERSION); install: brew install shellcheck (or the v$(SHELLCHECK_VERSION) release from github.com/koalaman/shellcheck)"; bad=1; }; \
	got=$$(actionlint --version 2>/dev/null | sed -n 1p); \
	[ "$$got" = "$(ACTIONLINT_VERSION)" ] || { echo "tools: actionlint '$$got' != pinned $(ACTIONLINT_VERSION); install: go install github.com/rhysd/actionlint/cmd/actionlint@v$(ACTIONLINT_VERSION) (or the release from github.com/rhysd/actionlint)"; bad=1; }; \
	[ $$bad = 0 ] && echo "tools: shellcheck $(SHELLCHECK_VERSION), actionlint $(ACTIONLINT_VERSION)"

# promtool is the alertgen oracle: a different version is a different judge. Separate from `tools`
# because only the alertgen CI job installs it.
#
# When PATH has no promtool of exactly that version, the pinned release for this OS/arch is
# fetched into the gitignored .tools/bin (first on PATH, see above), its sha256 verified against
# the values from the release's sha256sums.txt. A checksum mismatch or an unsupported platform
# fails loudly. CI installs promtool itself first, so this never downloads there.
tools-promtool:
	@have() { promtool --version 2>/dev/null | sed -n 's/^promtool, version \([^ ]*\).*/\1/p'; }; \
	if [ "$$(have)" != "$(PROMTOOL_VERSION)" ]; then \
	  arch=$$(uname -m); case "$$arch" in x86_64) arch=amd64;; aarch64) arch=arm64;; esac; \
	  plat=$$(uname -s | tr 'A-Z' 'a-z')-$$arch; \
	  case "$$plat" in \
	    darwin-arm64) sha=$(PROMTOOL_SHA256_darwin-arm64);; \
	    darwin-amd64) sha=$(PROMTOOL_SHA256_darwin-amd64);; \
	    linux-amd64) sha=$(PROMTOOL_SHA256_linux-amd64);; \
	    *) echo "tools-promtool: unsupported platform '$$plat' (have: darwin-arm64 darwin-amd64 linux-amd64); install promtool $(PROMTOOL_VERSION) by hand and put it first on PATH"; exit 1;; \
	  esac; \
	  echo "tools-promtool: '$$(have)' != pinned $(PROMTOOL_VERSION); fetching the $$plat release into .tools/"; \
	  tb=prometheus-$(PROMTOOL_VERSION).$$plat.tar.gz; mkdir -p .tools/bin; \
	  curl -sSfL -o ".tools/$$tb" "https://github.com/prometheus/prometheus/releases/download/v$(PROMTOOL_VERSION)/$$tb"; \
	  got=$$( (sha256sum ".tools/$$tb" 2>/dev/null || shasum -a 256 ".tools/$$tb") | cut -d' ' -f1); \
	  [ "$$got" = "$$sha" ] || { echo "tools-promtool: CHECKSUM MISMATCH for $$tb: got $$got, want $$sha"; rm -f ".tools/$$tb"; exit 1; }; \
	  tar -xzf ".tools/$$tb" -C .tools --strip-components=1 "prometheus-$(PROMTOOL_VERSION).$$plat/promtool"; \
	  mv .tools/promtool .tools/bin/promtool; rm -f ".tools/$$tb"; \
	fi; \
	[ "$$(have)" = "$(PROMTOOL_VERSION)" ] || { echo "tools-promtool: promtool '$$(have)' != pinned $(PROMTOOL_VERSION) after fetch"; exit 1; }; \
	echo "tools-promtool: promtool $(PROMTOOL_VERSION)"

# Build .venv from the pinned requirements on first run; rebuild when the file changes.
venv: $(VENV)/.stamp
$(VENV)/.stamp: requirements-ci.txt
	$(PYBIN) -m venv $(VENV)
	$(PY) -m pip install --quiet --disable-pip-version-check -r requirements-ci.txt
	touch $@

# actionlint runs shellcheck over every `run:` body; the explicit path stops it falling back to another one.
actionlint: tools
	actionlint -shellcheck="$$(command -v shellcheck)"

# Positive control: a wrong -shellcheck path makes actionlint report success with no shellcheck at all.
canary: tools
	@d=.ci-canary; rm -rf $$d; mkdir -p $$d/.github/workflows; trap 'rm -rf $$d' EXIT; \
	printf 'on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - run: |\n          f=$$(ls)\n          rm $$f\n' \
	  > $$d/.github/workflows/canary.yml; \
	cd $$d; out=$$(actionlint -shellcheck="$$(command -v shellcheck)" .github/workflows/canary.yml 2>&1 || true); \
	grep -q SC2086 <<<"$$out" || { echo "::error::canary SC2086 not reported; shellcheck is not running inside actionlint"; echo "$$out"; exit 1; }; \
	echo "canary: SC2086 reported (examined 1 canary workflow)"

# actionlint only reads .github/workflows/, so a composite action's script under actions/ is never
# shellchecked by the target above. Fails on zero files once actions/ exists.
shellcheck: tools
	@files=$$(find actions -name '*.sh' -type f | sort); n=$$(printf '%s\n' "$$files" | grep -c . || true); \
	echo "shellchecking $$n script(s) under actions/"; \
	if [ -d actions ] && [ "$$n" -eq 0 ]; then echo "::error::actions/ exists but no *.sh found — the glob is broken"; exit 1; fi; \
	shellcheck $$files

# catalog.json is generated; it stays true only by failing here when a contract changes unregenerated.
# The generator's own tests run first (key_recipients trace, --check on a copy of the tree).
catalog: venv
	$(PY) tests/run_gen_catalog_tests.py
	$(PY) scripts/gen_catalog.py --check

# A new workflow appears in catalog.json and looks fine while never reaching the README or docs/.
docs-coverage: venv
	$(PY) scripts/check_docs_coverage.py

# Dead in-page anchors in DECISIONS.md fail silently on click, so they need a gate.
doc-anchors: venv
	$(PY) scripts/check_doc_anchors.py

# On a PR this only asserts the tree agrees with ITSELF; with EXPECT set (tag push) also with the tag.
version-sweep:
	@export EXPECT; \
	$(PYBIN) scripts/stamp_version.py --check $${EXPECT:+--expect "$$EXPECT"}

# Stamp a release: one `stamp_version.py vN` round per pass with a commit between
# (`release: stamp vN (round k)`), until a round reports "pending 0" (the stamp's own report line,
# see tests/run_stamp_tests.py pending_of); gives up after 5 rounds, then runs the release gate
# check. Run on a branch from main; merge the result by merge commit.
release-stamp: venv
	@[ -n "$(VERSION)" ] || { echo "usage: make release-stamp VERSION=vX.Y.Z"; exit 2; }; \
	mkdir -p .scratch; out=.scratch/release-stamp.out; k=1; \
	while [ $$k -le 5 ]; do \
	  $(PY) scripts/stamp_version.py "$(VERSION)" > $$out 2>&1; rc=$$?; cat $$out; [ $$rc -eq 0 ] || exit $$rc; \
	  git add -A; \
	  git diff --cached --quiet || git commit -q -m "release: stamp $(VERSION) (round $$k)"; \
	  if grep -qiE 'pending[^0-9]{0,3}0([^0-9]|$$)|(^|[^0-9])0 pending' $$out; then \
	    rm -f $$out; \
	    exec $(PYBIN) scripts/stamp_version.py --check --expect "$(VERSION)"; \
	  fi; \
	  k=$$((k+1)); \
	done; \
	rm -f $$out; \
	echo "release-stamp: still pending after 5 rounds"; exit 1

stamp-tests: venv
	$(PY) tests/run_stamp_tests.py

# `v1` is a frozen legacy alias; needs the tag resolvable (CI checks out with fetch-depth 0).
v1-frozen: venv
	$(PY) scripts/check_v1_frozen.py

v1-selftest: venv
	$(PY) scripts/check_v1_frozen.py --self-test

# Every complete ```yaml workflow example in docs/ is extracted and linted (a copy-paste example once
# failed at startup for everyone who used it). The examples go in a mktemp dir OUTSIDE the repo:
# actionlint resolves `./.github/workflows/x.yml` refs against the enclosing git repo.
doc-examples: tools venv
	@d=$$(mktemp -d); trap 'rm -rf "$$d"' EXIT; \
	$(PY) scripts/extract_doc_examples.py "$$d"; \
	actionlint -shellcheck="$$(command -v shellcheck)" "$$d"/.github/workflows/*.yml

# actionlint's shellcheck does not descend into `<<'PY'` heredocs: these run the shipped algorithms.
plan-fixtures: venv
	$(PY) tests/run_plan_tests.py

secret-plan-fixtures: venv
	$(PY) tests/run_secret_plan_tests.py

# Repos-as-code planners (docs/repos-register.md): pure planners, fixture-tested with no cloud.
repos-plan-fixtures: venv
	$(PY) tests/run_repos_plan_tests.py
	$(PY) tests/run_repos_derive_tests.py
	$(PY) tests/run_repos_wif_plan_tests.py
	$(PY) tests/run_repos_sa_plan_tests.py
	$(PY) tests/run_repos_deploy_plan_tests.py
	$(PY) tests/run_repos_secrets_tests.py
	$(PY) tests/run_repos_apply_step_tests.py
	$(PY) tests/run_repos_env_plan_tests.py
	$(PY) tests/run_repos_sa_step_tests.py
	$(PY) tests/run_repos_wait_tests.py
	$(PY) tests/run_repos_mode_step_tests.py
	$(PY) tests/run_repos_mode_deploy_tests.py
	$(PY) tests/run_repos_mode_secrets_tests.py

# Bundle writers of the same blob serialise only if their concurrency-group strings are identical.
concurrency-groups: venv
	$(PY) tests/run_concurrency_tests.py

# Step bodies run against stubbed commands and a fake clock; shellcheck lints them but never runs them.
step-bodies: venv
	$(PY) tests/run_step_tests.py
	$(PY) tests/run_sync_v4_tests.py
	$(PY) tests/run_rotate_external_tests.py
	$(PY) tests/run_deploy_env_tests.py
	$(PY) tests/run_distribute_env_tests.py
	$(PY) tests/run_deploy_env_lint_tests.py
	$(PY) tests/run_rollback_pin_tests.py
	$(PY) tests/run_creds_out_of_context_tests.py
	$(PY) tests/run_cloud_run_update_env_tests.py
	$(PY) tests/run_manifest_artifact_name_tests.py
	$(PY) tests/run_step_env_wiring_tests.py
	$(PY) tests/run_auth_mode_tests.py
	$(PY) tests/run_sync_bundle_key_tests.py
	$(PY) tests/run_env_up_tests.py
	$(PY) tests/run_cloud_run_domain_mapping_tests.py
	$(PY) tests/run_ensure_turnstile_tests.py
	$(PY) tests/run_preconditions_tests.py
	$(PY) tests/run_action_steps_tests.py
	$(PY) tests/run_roll_k8s_workload_tests.py
	$(PY) tests/run_deployment_status_tests.py
	$(PY) tests/run_k8s_wait_coverage_tests.py
	$(PY) tests/run_login_project_tests.py
	$(PY) tests/test_image_key.py
	$(PY) tests/run_docker_hub_fallback_tests.py
	$(PY) tests/run_cleanup_environment_tests.py

# The slow step-body tests, a CI job of their own so that `step-bodies` stays inside its time limit.
step-bodies-ops: venv
	$(PY) tests/run_bootstrap_pubsub_tests.py
	$(PY) tests/run_bootstrap_r2_private_tests.py
	$(PY) tests/run_ensure_firebase_auth_tests.py
	$(PY) tests/run_two_logins_tests.py
	$(PY) tests/run_cleanup_live_projects_tests.py
	$(PY) tests/run_deploy_split_tests.py
	$(PY) tests/run_promote_rollback_environment_tests.py
	$(PY) tests/run_watch_scheduled_tests.py

release-gate: venv
	$(PY) tests/run_check_release_gate_tests.py

refresh-api-spec: venv
	$(PY) tests/run_refresh_api_spec_tests.py

release-flow: venv
	$(PY) tests/run_release_flow_tests.py

release-source: venv
	$(PY) tests/run_release_source_tests.py

release-live-check: venv
	$(PY) tests/run_release_live_check_tests.py

# release.yml's pre-tag gate: waits for the `all green` check-run of the commit being tagged and
# fails unless it succeeded (scripts/check_release_green.py; its tests run under release-flow).
# Not a CHECK: it needs a token and a pushed commit, so release.yml calls it, not ci.yml.
# Usage: GH_TOKEN=... make release-green REPO=owner/name SHA=<40-hex>
release-green:
	$(PYBIN) scripts/check_release_green.py --repo "$(REPO)" --sha "$(SHA)"

# actions/image-identity/identity.py against a stubbed docker and hand-built tarballs (both image-store
# layouts); no Docker needed. The real two-store round trip is the ci.yml image-identity-* jobs.
image-identity: venv
	$(PY) tests/test_image_identity.py

# Every Python file under actions/ must at least compile; counts what it examined.
compile-actions: venv
	@files=$$(find actions -name '*.py' -not -path '*/testdata/*' | sort); n=$$(printf '%s\n' "$$files" | grep -c . || true); \
	[ "$$n" -gt 0 ] || { echo "::error::no Python files under actions/ (the glob is broken)"; exit 1; }; \
	$(PY) -m py_compile $$files; \
	echo "compiled $$n file(s)"

# Spec validation, golden renders, promtool oracle (fails, not skips, without promtool).
alertgen: tools-promtool venv
	$(PY) tests/run_alertgen_tests.py

alert-catalog: venv
	$(PY) scripts/gen_alert_catalog.py --check

# This repo is public and names no consumer (pseudonyms "consumer A-D" only; DECISIONS 2026-11-23).
# Laptop-only (LOCAL_CHECKS, run by `make prepush`): the list is NOT in the repo, it is $$NAME_DENYLIST_FILE or
# ~/.config/jgd/public-denylist.txt; no list = FAIL. Prints file:line + pattern number, never the
# text. Vendored from the fleet skill public-name-guard: never edit scripts/check_names.py here.
# Self-test first (stdlib only, no venv), then the check.
names:
	$(PYBIN) scripts/test_check_names.py
	NAMES_RANGE="$(NAMES_RANGE)" $(PYBIN) scripts/check_names.py --root .

# The vendored workflow-preflight test suites, about 20 minutes. CI-only (ci.yml job
# preflight-suite on ubuntu, gating, and preflight-suite-macos, not gating); not in PREPUSH_CHECKS, so the pre-push hook never runs it. This
# target is the on-demand local run. Needs the pinned shellcheck and actionlint on PATH (`make tools`).
# Runs in .venv: the suite needs PyYAML, and a bare python3 (macOS CI: Homebrew's) may not have it.
preflight-suite: venv
	$(PY) scripts/test_workflow_preflight.py
	$(PY) scripts/test_command_calls.py
	$(PY) scripts/test_hookaudit.py

# The live check of actions/roll-k8s-workload: a throwaway `kind` cluster, the action's two scripts run by
# path against real objects (tests/live/roll_k8s_live.sh; the cases are in plans/2026-12-15-gke-rollout-wait.md
# section 5.2). CI only: ci.yml's job k8s-live installs the pinned kind, kubectl, two Helms and the digest-pinned
# images, then exports RW_NODE_IMAGE, RW_BUSYBOX, RW_HELM3_DIR and RW_HELM4_DIR, which the script requires.
k8s-live:
	bash tests/live/roll_k8s_live.sh

# The live check of the image key's file matcher against Docker itself: a real build of `FROM scratch` +
# `COPY . /` per case, whose output must list what the matcher lists (tests/dockerignore_parity.py). CI only:
# ci.yml's job buildx-live sets up the pinned Buildx, and the script needs a Docker daemon with it.
buildx-live: venv
	$(PY) tests/dockerignore_parity.py

# The live proof of `docker_hub_fallback` against the real Docker Hub refusing (plans/2026-12-17-docker-hub-fallback.md
# section 5; tests/live/hub_outage_live.sh). CI only: ci.yml's job hub-outage-live runs both targets once per leg
# (HUB_LEG=healthy|refused), the second after the two setup-buildx steps, with HUB_FIRST and HUB_MIRROR set to their
# outcomes. hub-refuse writes a made-up Docker Hub login into the Docker config on the refused leg, so it REFUSES to
# run unless GITHUB_ACTIONS=true: on a laptop it would overwrite the real login.
hub-refuse:
	bash tests/live/hub_outage_live.sh refuse

hub-outage-live:
	bash tests/live/hub_outage_live.sh check

# The gate's own tests: ci.yml == the Makefile lists, and the pre-push hook guards.
ci-gate-tests: venv
	$(PY) tests/run_ci_make_tests.py
	$(PY) tests/run_pre_push_hook_tests.py

# Vendored workflow-preflight (scripts/workflow_preflight.py, config .workflow-preflight.json):
# pinned lint + canary + SHA pins, CI-vs-laptop job parity, reusable-workflow call contracts, and
# the static half of the secret/variable reference check. lint runs the call-contract check itself,
# so there is no separate `calls` line. Network, all anonymous (no token, no gh login): one git
# ls-remote per callee repo for tags and the next-version tag, a shallow fetch only for a pinned
# commit not yet in the scratch store, and, on a fresh checkout, the pip install that builds .venv
# for the own-pin verifier (`make version-sweep`; self_callee.verifier in .workflow-preflight.json).
# A callee that cannot be read blocks: exit 2, with a message naming the cause.
preflight: tools
	python3 scripts/workflow_preflight.py lint
	python3 scripts/workflow_preflight.py parity
	python3 scripts/workflow_preflight.py refs --static
	python3 scripts/workflow_preflight.py caches

# zizmor security audit of the workflows and composite actions, default persona, policy in
# zizmor.yml. --offline: the online audits need a token, and a PR from a fork must not be handed
# one. The second command gates excessive-permissions, which the default persona hides (see its docstring).
# zizmor_pin_waivers.py fails on an unpinned `uses:` that an ignore comment hides: a moved tag on an
# action is a supply-chain event, so that rule takes no waiver.
# Only the lint job installs zizmor, so its version check lives here, not in `tools`.
# Asserts files exist so "no findings" cannot mean "looked at nothing".
zizmor:
	@got=$$(zizmor --version 2>/dev/null | awk '{print $$2}'); \
	[ "$$got" = "$(ZIZMOR_VERSION)" ] || { echo "zizmor: '$$got' != pinned $(ZIZMOR_VERSION); install: brew install zizmor (or the v$(ZIZMOR_VERSION) release from github.com/zizmorcore/zizmor)"; exit 1; }
	@n=$$(ls .github/workflows/*.yml | wc -l | tr -d ' '); [ "$$n" -gt 0 ] || { echo "zizmor: no workflows found"; exit 1; }
	zizmor --offline --no-progress --config zizmor.yml .github/workflows actions
	python3 scripts/zizmor_excessive_permissions.py
	python3 tests/run_zizmor_excessive_permissions_tests.py
	python3 scripts/zizmor_pin_waivers.py
	python3 tests/run_zizmor_pin_waivers_tests.py
	@echo "zizmor: audited $$(ls .github/workflows/*.yml | wc -l | tr -d ' ') workflow files plus actions/"

# The local secret scanner, vendored from the fleet skill public-secret-guard (never edit
# scripts/check_secrets.py here). Scans only the commits being pushed (PUSH_RANGES_FILE, set by the
# hook; unset means HEAD --not --remotes). Laptop-only (LOCAL_CHECKS).
secrets: tools-gitleaks
	$(PYBIN) scripts/check_secrets.py --root .

# Fetch the pinned gitleaks into the gitignored .tools/bin (checksum verified; idempotent).
tools-gitleaks:
	$(PYBIN) scripts/check_secrets.py --install

# The scanner's own tests (ci.yml job secrets-selftest).
secrets-selftest:
	$(PYBIN) scripts/test_check_secrets.py

# ci.yml's all-green aggregator: fails unless every job it needs succeeded (every job but the
# NON_GATING ones in tests/run_ci_make_tests.py).
needs-green:
	$(PYBIN) scripts/check_needs_green.py
