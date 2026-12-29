# TODO — reusable-workflows

## Index — what to pick up next

Ranked by value for effort. Re-triaged 2026-11-13 against `c5131d3`; closed and superseded items
moved to [TODO-ARCHIVE.md](TODO-ARCHIVE.md) (same log, split by state only). Sizes: S < half a
day, M about a day, L several.

1. **M** — `TODO.md:"follow-ups (critic, 2026-12-07"` — the App-key recipient list shipped in v6.8.0 (#218); these are the parts it left out.
2. **S** — `TODO.md:"bare conditional"` — the Summary-step rule, as a CI grep.
3. **S** — `TODO.md:"four checks have no dedicated test"` — validate-alerts test gaps.
4. **M** — `TODO.md:"IAM conditions"` — repos-secrets conditional-binding redesign.
5. **S** — `TODO.md:"re-check the other ignores"` — zizmor ignores that a fix or a reason can retire.
6. **S then M** — `TODO.md:"delayed destruction"` — spike (a)-(c) before any build.
7. **M** — `TODO.md:"Audit the remaining gates"` — derived comparands / assumed scopes.
8. **M** — `TODO.md:"when they are on an old version"` — needs its three questions answered first.
9. **L** — `TODO.md:"template-injection: move"` — one workflow per PR.
10. **S** — `TODO.md:"CI runs the release-flow tests"` — a doc line names the wrong CI job for the release-flow tests.

Waiting on someone else: see [Waiting / blocked](#waiting--blocked).

## Ready — release and stamp gates

- [ ] **A missing or odd `region` of a SERVICE entry reaches the fetch step unchecked** (`repos-deploy-scope.yml`, "Fetch
      live state"): the accounts-mode rules check `region` on `cloud_run_job` entries only, the schema runs later, in Plan. Size S.
- [ ] **`dig +short ... | head -1` can fail by timing alone** (exit 141 under pipefail when several records come
      back; same shape as DECISIONS 2026-12-25 "version checks"): `actions/env-up/doctor-gcp.sh`,
      `actions/cloud-run-domain-mapping/check.sh`. Read the output first. Not seen in a run. Size S.
- [ ] **An apply loop fed by `< <(jq ...)` loses that jq's failure**: it writes nothing and the step stays green (DECISIONS
      2026-12-25 "One Environment per deployer", found by review, reproduced for repos-wif-link and fixed there). Same shape:
      `repos-create`, `repos-deploy-scope`, `repos-environments`, `repos-secrets`, `repos-service-accounts`,
      `repos-settings`, `repos-variables`, `manage-config-secrets`. Build the list before the loop. Size S.
- [ ] **Audit the remaining gates for the same two shapes** — comparands that are all derived, and
      scopes that are assumed rather than computed. `validate-alerts` is done
      (`plans/validate-alerts-audit-2026-09-15.md`: both shapes not found). Remaining:
      `check_docs_coverage.py`, `check_v1_frozen.py`,
      `deploy_env_lint.py`, and release-flow ci-green. Size M.
- [ ] **Encode the Summary-step rule:** a `{ … } >> $GITHUB_STEP_SUMMARY` group must not end in a
      bare conditional — it is the script's last statement, so its status becomes the step's
      (the 2026-07-27 deploy-cloud-run bug). Either a shellcheck-style grep in CI, or a
      `run_step_tests.py` case per Summary step asserting rc=0 with an empty env. The grep is
      cheaper and catches all of them at once. Size S.
- [ ] **neon-backup: two databases dumped in one run in the same second get the same artifact name** (`<name_prefix>-backup-<UTC second>`, no database name), so the second upload fails (found 2026-12-17 with the config-manifest fix). Size S. (`.github/workflows/neon-backup.yml:246`)
- [ ] **release-plan: the fixed artifact name `release-manifest` makes two calls in one run clash** (found 2026-12-17 with the config-manifest fix). Size S. (`.github/workflows/release-plan.yml:348`)

## Ready — release flow

- [ ] `release/v3` keeps tag-form inner calls (owner default, 2026-12-12, plan
      `plans/2026-12-12-sha-stamp-inner-pins.md` Q7): it is protected by the tag ruleset and the
      branch ruleset only. Port the SHA stamp to that line only if a v3.8.3 is actually needed.
      Size M if triggered.
- [ ] `docs/release-flow.md` §Testing says CI runs the release-flow tests "in `step-bodies`". The
      Makefile runs them in the `release-flow` target, and `step-bodies` lists no release-flow
      runner (`Makefile:170-175`). Fix the sentence. Found while planning RW1. Size S.
- [ ] `release-publish.yml` step "Publish the draft, wait for the Deploy, prove it live" waits a fixed
      15 min (`DEPLOY_TIMEOUT_S` in `actions/release-flow/releaseflow/publish.py:31`, not a caller input).
      When a consumer's tag commit is path-ignored by its Tests (e.g. CHANGELOG-only), its Deploy waits
      5 min, then runs Tests itself (~8.5 min), ~16 min in all: the wait times out ~37 s early, the
      published draft's Deploy still goes green, and the later drafts are never published. Fix: poll the
      Deploy run until it completes, bounded by the job's 55-min timeout and the App token's 60-min life;
      document that a release tag commit must not be path-ignored by Tests. Size S-M.

- [ ] **Release mode still says `not published` when the answer to the publish `PATCH` is lost**, though the Release may be public; dispatch mode reads the Release first. (`actions/release-flow/releaseflow/publish.py`)
- [ ] **`pages` and `download` services cannot use dispatch mode** (C4): the live check exists for Cloud Run only, so they cannot move their deploy to a main-only Environment. (`actions/release-flow/releaseflow/config.py`, `.github/workflows/release-live-check.yml`)
- [ ] **No live check for a GKE image service**, so it cannot use dispatch mode, and nothing refuses it before its deploy. (`.github/workflows/release-live-check.yml`)
- [ ] **A re-run in dispatch mode finishes one service only**: a re-run that could also publish the later drafts would save a new release PR and a red run. (`actions/release-flow/releaseflow/publish.py`, `.github/workflows/release-publish.yml`)
- [ ] **The promote and rollback concurrency key has no service in it**: three runs for one image and label cancel the middle one; decide one key per rolled target together with the Kubernetes item. (`.github/workflows/promote-image.yml`, `.github/workflows/rollback-service.yml`)
- [ ] **`promote-image` and `rollback-service` neither print nor can require the sign-in subject** (`require_environment_subject` exists on `deploy-cloud-run` only). (`.github/workflows/promote-image.yml`, `.github/workflows/rollback-service.yml`)
- [ ] **The Environment run of `promote-image` and `rollback-service` is not proven**: after a release, a real staging rollback in both modes at the release tag, in a consumer's repo: `github_environment` set, signing in as an account that trusts only the Environment subject, green and on the old image or revision. (`.github/workflows/rollback-service.yml`)
- [ ] **Four workflows sign in to Google with no Environment input**: cloud-run-update, deploy-gke-service, deploy-cluster-keyed (key-based only), manage-config-secrets; decide each. (`tests/run_promote_rollback_environment_tests.py`, G11)

## Ready — secrets and access workflows

- [ ] `scripts/deploy_env_lint.py` — rule-7 lint/deploy parity is partial: the PR lint reads only
      `deploy/env.*.yaml` + `secret-keys.txt`, but the deploy render (`deploy-cloud-run.yml` /
      `cloud-run-update.yml` "Render env file") applies `secret_looking_keys` to env_file MERGED
      with `generated_env` (caller-built, often from `${{ vars.* }}`). A `FOO_DSN=…` added via
      `generated_env`, or a var holding `https://u@host`, passes the PR lint and is refused at
      deploy. Also `scripts/env_secret_rule.py` docstring (line ~6, "a key that passes the PR lint
      is never refused at deploy") overclaims: true for the env file only. Fix options: narrow the
      docstring; and/or let the lint take the caller's `generated_env` key names (values unknown at
      PR time). Consumer report 2026-12-03, verified in code at v6.5.1; recorded, not built. Size S-M.

- [ ] `.github/workflows/repos-secrets.yml` — IAM conditions: the fetch step and `live_lines`
      (`scripts/repos_secrets_plan.py`) drop `condition`, and gcloud add/remove run without
      `--condition`, so a conditional `<d>-run` line would read in-sync in F8 while the engine's
      secret_audit flags it forever. F8 now refuses a conditional `<d>-env` policy (error, no
      write). Open: the redesign — carry `condition` into state, treat conditional lines as extra,
      `--condition=None` on add. Size M.
- [ ] `key_recipients` follow-ups (critic, 2026-12-07; nothing in today's tree hits them):
      (a) name each key workflow's `github-token` secret too (asked by the original item, now in
      TODO-ARCHIVE.md "Archived 2026-12-09", and not built);
      (b) the trace's `uses:` patterns in `scripts/gen_catalog.py` (and its twin in workflow_preflight.py)
      match only this exact owner/repo capitalisation, and `private-key: ${{ env.X }}` is not
      followed, so such a recipient drops out of catalog.json silently instead of failing generation;
      (b2) the trace's `_uses_expr` (both twins) matches `secrets.X` case-sensitively on the callee
      side, so a callee writing `secrets.app_key` against a declared `APP_KEY` is missed;
      (c) `environment_rule` assumes the key job runs in `environment: ${{ inputs.environment }}`
      and nested callees get that input; assert both instead of assuming. Size S.
- [ ] `cleanup-secret-versions.yml` — adopt Secret Manager **delayed destruction** and drop the
      audit-log clock. `gcloud secrets update <secret> --version-destroy-ttl=30d` (API field
      `version_destroy_ttl`, min 1d / max 1000d) makes a destroy land as `DISABLED` +
      `scheduledDestroyTime`, cancellable before that time. The delay is then enforced
      server-side, so the sweep can drop `quarantine_days`, `roles/logging.viewer`, and the
      "disable event not found ⇒ HELD forever" branch. See DECISIONS 2026-08-17 (it simplifies
      the sweeper but does not replace it). **Spike first, none of it confirmed:**
      (a) is a version awaiting `scheduledDestroyTime` still billed at $0.06/mo? If so the saving
      is deferred by the TTL, not avoided.
      (b) which role grants `secretmanager.secrets.update`? Setting the TTL mutates the *secret*,
      so `roles/secretmanager.secretVersionManager` may not cover it, and secret *configuration*
      arguably belongs with `manage-config-secrets`.
      (c) a version awaiting destruction is `DISABLED`, so the sweep would re-select it next run:
      no-op, error, or does it reset the clock?
- [ ] `.github/workflows/deploy-cloud-run.yml` — every deploy of a file-mounted bundle secret
      (`env_secret` + `env_mount_path`) leaves the previous Cloud Run secret volume behind,
      unmounted. Reported 2026-12-03 by consumer B on v6.5.1 (`services describe` before/after two
      deploys: one orphan per deploy, both key 1; removing its own `--remove-secrets` flag did not
      stop it). No stale version is served, since v6.5.1 pins only from MOUNTED volumes and warns
      about the orphan, but orphans pile up until someone runs `--remove-volume`. Likely mechanism
      (unverified): `--update-secrets=<file path>=<secret>:<N>` makes gcloud create a fresh
      auto-named volume each time. Fix options: reuse the mounted volume's name, or remove
      unmounted volumes of that secret after the deploy. Probably every file-mount caller.

## Ready — workflow security (zizmor ignores)

zizmor was added to the gate with per-rule, per-file ignores in `zizmor.yml` (reasons in DECISIONS
2026-10-21). Each ignore is debt to pay down, not policy.

- [ ] **`zizmor.yml` — re-check the other ignores** (github-app, unpinned-images, unsound-ternary,
      github-env, cache-poisoning) and remove each one a fix can retire. Where the reason is
      permanent (a caller-chosen service image; a deliberate empty-string ternary in a job name),
      say so as accepted. github-app: no permission set is needed (every mint already sets
      `permission-*`); the rule flags repository scope (`owner:` with no `repositories:`).
      repos-create stays org-wide (it creates repos that do not exist yet), so its ignore is
      accepted. Open for repos-settings and repos-variables: narrow the read-only mint to the
      registry's repo list, or accept it. Size S.
- [ ] `.github/workflows/*.yml` — **template-injection: move** each `${{ }}` used inside `run:`
      into an `env:` entry and reference `"$VAR"`. 10 files ignored; 30 findings on 2026-11-13
      (`zizmor --offline --no-config`). Exercise each deploy body before dropping its ignore; one
      workflow per PR, best-tested first. Size L.
- [ ] `.github/workflows/release-plan.yml` — **credential job runs an install**: the job that mints
      the release App key also runs `pip install pyyaml` (L216, L469). Rule (a consumer's ruling,
      2026-11-20): a job holding the release credential runs no install or build. Fix: install in a
      job without the key, or vendor the YAML parse; then mint. Reported by consumer R. Size S.

## Ready — new capability

- [x] **Closed 2026-12-22 (DECISIONS "Test sign-in accounts"): register "tool accounts" became the `test_signin` kind, specified in `docs/repos-register.md` §13; phase 1 of `plans/2026-12-22-service-accounts.md` is built, not proven live.**

- [ ] **No check that a repo with a scheduled workflow has a watch caller**: a rule for the fleet checker (`scripts/workflow_preflight.py`). Size S.
- [ ] **The watch cannot report its own death** (`docs/watch-scheduled.md`, "What it cannot see", point 1): a known limit; an outside observer would need a new owner ruling.
- [ ] **watch-scheduled is not proven on GitHub** (DECISIONS 2026-12-30 "watch-scheduled"): a dry run and one real failed run in a consumer's repo, after a release.
- [ ] **`ensure-firebase-auth.yml` cannot turn a sign-in provider OFF** (found 2026-12-22, a consumer switching phone sign-in off): add an optional `disabled_providers` input that PATCHes the provider to disabled and fails if it is back on; backward-compatible minor release. Also add this trap to `docs/ensure-firebase-auth.md`: with `sms_allowed_regions` empty, a registered test phone number is refused too (HTTP 400 `OPERATION_NOT_ALLOWED : SMS unable to be sent until this region enabled by the app developer`, seen in a browser 2026-12-21; the dry run read back 10 test numbers and no regions), and allowing a region so test numbers work also allows real, billed SMS to that region. That Firebase checks the region before the test-number list is inferred; no Google doc states it. Parked behind the wave-tooling plan until the owner says otherwise. Size S.
- [ ] **This repo's own `ci.yml` Docker Hub pulls** (`ci.yml:420,468,795,803`, and `buildx-live` at `:823`) still fail in a Docker Hub outage. Most are digest-pinned, so a mirror fallback would be exact there; `buildx-live` pulls `moby/buildkit:buildx-stable-1` by tag, and `hub-outage-live`'s healthy leg pulls three images by tag (`moby/buildkit:buildx-stable-1`, the `docker/dockerfile:1` frontend, `busybox:latest`), so a fallback is not exact for those. Size S.
- [ ] **preconditions helper takes the token from the job's LAST login** (`actions/preconditions/check.sh`,
      `get_token`, `gcloud auth print-access-token`): env-up logs in twice in one job
      (`.github/workflows/env-up.yml`), so a `mode: requires` step for the first identity placed after both
      logins probes as the second and can report `granted` for the wrong identity. Before the first
      two-login adopter: compare the token's principal with the identity input's value and stop on a
      mismatch, or make the generator require each `mode: requires` step to sit before the next login
      (mechanism unverified for WIF credential-file logins). Size S.
- [ ] **generator: reject `on_missing: report` + `check: declared`** (`scripts/contract_block.py`, ~:358):
      such an entry's result is always empty, so the verdict step reading it can never pass. Size S.
- [ ] **preconditions tests: three gaps from the PR-5 code review** (`tests/run_preconditions_tests.py`):
      no missing, then flake, then granted case, so a loop that stops at the first flake would still pass;
      no resource holding `&` or `\` for the jq URL fill; nothing asserts curl gets `--connect-timeout`/`--max-time`.
- [ ] **credential inputs are not recognised by the preconditions helper** (`actions/preconditions/check.sh`,
      identity-input rule; plan section 3 says "identity or credential input"): C7's shape has no
      credential marker, so only identity inputs get the empty-input stop. Decide in the plan whether
      C7 gains a marker. Size S.
- [ ] **repo-wide check: every `$GITHUB_ACTION_PATH/<file>` an action execs by path is committed
      100755** (`actions/*/action.yml`, `tests/`): `actions/preconditions/check.sh` was 100644 and
      only a by-path run would have shown it. Size S.

- [ ] **env-up test fixtures carry REAL gcloud stderr per resource kind** (`tests/run_env_up_tests.py`):
      services, jobs, secrets, service accounts, WIF pools, domain mappings, each captured from a
      live run, replacing the synthetic `NOT_FOUND` strings. The synthetic text hid that gcloud run
      says `Cannot find service [X]` (DECISIONS 2026-12-10 env-up RCA). Size S.
- [ ] **Alert rule kinds for a Cloud Run JOB** (`alertspec/v1`, `service-alerts`): (a) a failed
      execution (non-zero exit, including a lock-wait exit code), and (b) a log-absence rule: no
      `<success line>` log entry in N hours (e.g. 26 h for a daily job). Consumer R's prod go-live
      waits on it; its `alerts.yaml` would hold parameters only. Requested 2026-11-20. Size M.
- [ ] **`sync-bundle-key.yml` rolls services only**: a Cloud Run JOB that uses the same image and
      secret as a service keeps its old secret-version pin after a rotation (output is
      `services_rolled`). Add a jobs target (`gcloud run jobs update --update-secrets`), or document
      that jobs must be rolled by the caller. Requested by consumer R, 2026-11-20. Size S.

- [ ] **Tell callers, in their own run, when they are on an old version.** `WORKFLOW_VERSION`
      ships in every reusable's `env:` (a called workflow cannot discover its own ref at runtime:
      `GITHUB_WORKFLOW_REF`/`_SHA` describe the caller, and there is no `job_workflow_sha`). What
      remains is a cheap, **never-failing** step that compares `WORKFLOW_VERSION` to the latest
      release and writes a `::notice::` + step-summary line when behind. Open questions for the
      plan: which workflows carry it (all, or only the deploy paths — one API call per run);
      whether it needs a token (`/releases/latest` is public but rate-limited by runner IP, so it
      must degrade silently); an opt-out input for callers who deliberately hold a pin. Size M.
- [ ] **`validate-alerts`: four checks have no dedicated test** — `combiner`, the channel
      placeholder, the `autoClose` range, and the log-condition rate limit. Add one red-first case
      each (re-filed here 2026-11-13 from infra-provisioning's TODO, where it sat as a pointer).
      Size S.
- [ ] **label_extractors for log rules.** A consumer's pilot used `uri` / `status` labels on
      its app-5xx log policy; `logs.gofr_app_5xx` ships without them. Needs a new catalog key,
      renderer support (`conditionMatchedLog.labelExtractors`) and the `spec_hash` input
      (`alerting/alertgen/render_gmp.py`, `alerting/catalog/gcp-logs.yaml`). Unranked, for the owner.
- [x] **Settle how `contracts.json` carries nested callee entries, before I2 reads it** (PR-4 review,
      critic Q9). Today a caller's `requires` list holds its callees' entries flattened in, without
      `via`, so a caller's `mode: requires` step would also probe its callees' needs, and two callees
      can put one id in the list twice. Plan C7 is silent. Decide (keep `via` and filter by it, or list
      only own entries) with a test, as part of I2. (`scripts/contract_block.py` contracts_json,
      `actions/preconditions/contracts.json`)
      **Decided 2026-12-12, not built yet:** own entries only (plan C7.1, `DECISIONS.md` entry of that
      date). PR-5 makes the change with red tests N1-N3 first and ticks this item.
- [ ] **A chain workflow must pass `precondition_check` and its reason on to the workflows it calls,
      or not: no rule exists** (found 2026-12-12 while settling C7.1). Under C7.1 a callee checks its
      own needs under its OWN override input, so a caller's `warn` does not reach it unless the chain
      forwards the value. Owner question PR5-Q2 in `plans/2026-12-11-workflow-contract.md`, needed
      before group 0 adds the override inputs. Under its recommended option (c): the inputs'
      `default:` becomes `''`, the generator's source for `default_check` moves to a contract key,
      the plan's semver line on defaults changes, and one generator rule (a chain passes both inputs
      on) lands with its R1 case. The helper does not change (plan C7.2). (`scripts/contract_block.py`)
- [ ] **Generator rule: every adopted workflow declares `precondition_check` with a default of `warn`
      or `strict`** (plan C7.2, rule 3). Today a workflow without it gets `default_check: null` in
      `contracts.json` and the helper stops at run time; the stop belongs at generate time. Lands
      before group 0, with the unit that implements PR5-Q2; R1b's fixtures need the input added.
      (`scripts/contract_block.py` `_block_errors`)
- [ ] **No unit adds `source: manual` and its reason key to the contract block's allowed keys**
      (critic round 2 on the PR-5 plan, LOW-C). The plan's drift section relies on `source: manual`,
      and C7.1's route for a caller's own guard needs it, but `ENTRY_KEYS` has neither key and
      neither R3 nor I3 owns `scripts/contract_block.py`. Name the unit and the reason key's name
      in the brief of R3 and I3. (`scripts/contract_block.py`)
- [ ] **`docs/workflow-contract.md` status table: every row still reads `planned`** (`:20-28`, seen
      2026-12-12 at `ead5b64`), although PR-1, PR-2 and PR-4 are on `main`. Plan C3 says the unit that
      ships a part flips its row to `on main, not yet released`. Which rows are due was not worked out
      here (candidates: the contract block and `contract` key, `permissions_source`, the zizmor audit,
      the Artifact Registry probe fix). Size S, docs only.
- [ ] **Three contract-block gaps left by PR-4 review 3** (all LOW, before the first adopter):
      (a) `scripts/gen_catalog.py` composite-action check uses `extract_block(text)[0] is not None`
      and drops parse errors, so a malformed block in an `action.yml` passes silently; use
      `body, errs = extract_block(text)` and error on either, with a gate test. (b)
      `scripts/contract_block.py` nested trace calls `r["when"].items()` on a callee entry: a
      non-map `when` there is an AttributeError traceback (fail-closed) instead of an `::error::`
      line. (c) `guards_destructive` is truthy-read, never checked to be a boolean, so a quoted
      `"false"` counts as a guard; add it to `_scalar_errors`. Red test first for each.

## Ready — Kubernetes rollout wait follow-ups (found 2026-12-15)

Found while building `plans/2026-12-15-gke-rollout-wait.md`; none built there. Unranked.

- [ ] **Automatic undo on the Helm path** (deferred by the owner, 2026-12-15; v8.0.0 undoes kubectl only). Use an
      explicit `helm rollback <release> <revision>`, not `--atomic` (deprecated in Helm 4, and it uninstalls a
      failed first install) and not `--rollback-on-failure` (absent in Helm 3). Pick the newest `deployed`
      revision, because a `superseded` one may have failed. A rollback can leave `pending-rollback`.
      `helm rollback` does not check for another operation in progress (none in `pkg/action/rollback.go` at
      Helm v4.0.0 or v3.19.0), so it has no equivalent of the kubectl test-and-set. A first install has
      nothing to go back to. (`actions/roll-k8s-workload/`)
- [ ] **`cleanup-gar-images` may delete an image that production on Kubernetes still runs.** Found while
      planning the rollout wait: the sweep knows tags and ages, not what a cluster runs, and an undo or a
      rollback needs the earlier image to still exist. Decide what it must keep before the next sweep change.
      (`.github/workflows/cleanup-gar-images.yml`)
- [ ] **`make shellcheck` scans only `actions/`, not `tests/live/`**, so `tests/live/roll_k8s_live.sh` is never
      shellchecked. Widen the file list in the `shellcheck` target (keep its zero-files guard).
      (`Makefile`, `tests/live/roll_k8s_live.sh`)
- [x] **Closed 2026-12-16: the login action's own cleanup deletes the credentials file at its new path.**
      Read in the logs of three green runs of `deploy-cloud-run` v8.0.1 in a calling organisation
      (`DECISIONS.md`, entry X1). `deploy-gke-service` has the same move step but has not run for real yet.
      (`.github/workflows/deploy-gke-service.yml`, `.github/workflows/deploy-cloud-run.yml`)
- [ ] **`--dry-run` in `helm_extra_args` with `dry_run` false and `rollout_timeout_seconds: 0` is a green deploy that
      changed nothing**, and the workflow then records a GitHub Deployment for it. With a wait the same flag is red
      (`unverified`). Refuse it and point at the `dry_run` input; that is a new refusal, so decide the release
      level first. (`actions/roll-k8s-workload/helm-args.sh`)
- [ ] **Two rollouts per deploy when `app_version` is set** (the image and the `APP_VERSION` env change are two
      patches). (`actions/roll-k8s-workload/`)
- [ ] **`azure/setup-helm` pins no Helm version in four workflows**, so the Helm major is whatever the action
      installs. (`.github/workflows/deploy-gke-service.yml`, `promote-image.yml`, `deploy-cluster-keyed.yml`,
      `rollback-service.yml`)
- [ ] **The concurrency groups of the four Kubernetes workflows differ for the same workload.** The image check
      detects an overtaken run and the undo cannot run over it; one key per workload would serialise them.
      (`.github/workflows/deploy-gke-service.yml`, `deploy-cluster-keyed.yml`)
- [ ] **A failed rollout records nothing on the GitHub environment**; a `failure` deployment status would show
      it. (`actions/roll-k8s-workload/`)
- [ ] **The Kubernetes guards have no fallback to the annotation, unlike Cloud Run.**
      (`.github/workflows/deploy-gke-service.yml`, `.github/workflows/deploy-cloud-run.yml`)
- [ ] **kubectl reads in `actions/roll-k8s-workload/` have no request timeout**, so a stalled API call is bounded
      only by the job's `timeout_minutes` (no outputs, no diagnostics). Consider `--request-timeout`.
- [ ] **A one-call window between the image check and the annotate** in `actions/roll-k8s-workload/`: another
      deploy landing in it is not noticed.
- [ ] **`promote-image` retags before it rolls**: a promote whose rollout fails leaves the release tag on an
      image that is not live. (`.github/workflows/promote-image.yml`)
- [ ] **Summary steps interpolate `${{ inputs.svc_name }}` and `${{ inputs.namespace }}` in `run:`** instead of
      passing them through `env:`. (`.github/workflows/deploy-gke-service.yml`,
      `.github/workflows/deploy-cluster-keyed.yml`)
- [ ] **The forward-only guard reads only the newest 30 deployments (`per_page=30`)**; an environment with more
      than 30 newer non-successful records would lose its baseline and be allowed as a first deploy.
      (`.github/workflows/deploy-gke-service.yml`, `.github/workflows/promote-image.yml`,
      `.github/workflows/deploy-cloud-run.yml`)

## Decisions needed

Owner decisions that block an item, one bullet each, naming the item it blocks. `/next-up`
reads this section (`.next-up.json`) and writes a decision deferred with "later" here.

- **PR5-Q2: does a caller's `precondition_check: warn` reach the workflows a chain calls?** Blocks
  "A chain workflow must pass `precondition_check` and its reason on". Recommended: option (c), both
  inputs default to empty (= the workflow's own default) and a chain passes them on as they came.
  Needed before group 0 adds the override inputs. Text: `plans/2026-12-11-workflow-contract.md`,
  "PR-5: owner questions".
- **PR5-Q1: should a chain workflow check all its callees' permissions at its start?** Blocks
  nothing today (recommended: no, each workflow checks itself). Same section of the plan.

## Waiting / blocked

**On a consumer (live proofs)**
- [ ] Belongs elsewhere: infra-provisioning calls `watch-scheduled` once it is released (covers
      `distribute-github-app-key.yml`, which has no notify job, and every "never started").
- [ ] Fleet API 5xx standard (`logs.gofr_app_5xx`, v6.4.0; closed here 2026-12-08, see TODO-ARCHIVE):
      each consumer adopts it, with a positive control per GoFr version, waiting several minutes
      after the policy is created (DECISIONS "Fleet API 5xx alerting standard").
- [ ] v5.1.0 public Cloud Run via F7: on the first adopter's `repos-deploy-scope` run with
      `public: true`, record the run id, check the Plan step printed
      `public services in the register: [...]`, and read the invoker back (`allUsers`
      `roles/run.invoker` on that service only).
- [ ] `v3.5.0` breaking-approved rehearsal, verified read-only: on a real breaking PR the check
      goes red without the label, green with it, red with one line edited. Waits on consumer C's
      first tagged provider release that removes something.

**On demand (build when a caller needs it)**
- [ ] `.github/workflows/release-{plan,drafts,publish}.yml` — fall back to
      `vars.RELEASE_APP_CLIENT_ID` inside the environment-scoped mint jobs when `client-id` is
      empty, so the Client ID can sit beside `RELEASE_APP_KEY` on the environment. Since v6 an
      empty `client-id` means token mode, so the fallback must not change what the guard sees.
      Additive (a minor). Only when a second consumer hits it.
- [ ] Service alerts **v2.11 slice** (`plans/service-alerts.md`): `prune` (owner-scoped),
      `probe.health_body` uptime check (opt-in, it keeps instances warm), the `gofr-http-client` /
      `gofr-pubsub` / `gofr-cron` packs once their metrics exist to verify against, `absence`,
      raw `promql:` (GMP-only), the drift WARN for hand-written policies, and `render_dynatrace`.
- [ ] `actions/image-key/key.py` — run the base-image check against BuildKit's own parser in CI, on the
      current stable release, as `buildx-live` does for the matcher. Done once by hand for v0.35.2
      (2026-12-16); without a job, a later change in BuildKit's parser goes unseen.
- [ ] **Standard alerts on every useful GoFr metric, on each backend** (owner, 2026-12-16: backlog;
      extends the v2.11 slice above, plan both together). Today the catalog covers HTTP, SQL and Redis
      and renders to Google Managed Prometheus; Dynatrace is a documented mapping only
      (`docs/alertspec.md` "Portability"). Not covered, though GoFr's source has the metrics: outbound HTTP
      (`app_http_service_response`, `app_http_retry_count`, `app_http_circuit_breaker_state`), pub/sub
      (`app_pubsub_*`), cron (`app_cron_job_*`), file stores (`app_file_stats`), the other datasources
      (`app_mongo_stats` and its siblings), gRPC and GraphQL. Before a pack is written: prove the series
      reaches the backend on one live service, and prefer thresholds relative to the service's normal
      level for volume spikes. For `app_file_stats` (facts from the GoFr side, 2026-12-16): alert on `type`
      `CREATE`, `CREATE_WITH_OPTIONS` or `OPEN`; not on `provider="FILE"` (reads and writes of every
      store carry it today; gofr-dev/gofr#4902, not merged yet, gives them the real store name); `WRITE` counts Go calls, not objects; there is no
      bucket label; S3 and SFTP record nothing yet. A GoFr metric sees only GoFr services, so bucket
      cost alerts stay on the cloud provider's metric.
- [ ] `.github/workflows/service-alerts.yml` — the data check fails a rule whose service had no
      traffic for a whole day only when EVERY service in it is empty; a per-service gap is only a
      warning. Revisit if quiet services turn out to hide real breakage.
- [ ] `.github/workflows/repos-{create,environments,variables,settings,register-check}.yml` — the install
      step lacks `-I` on `python3 -m venv` and `-m pip`, so a `venv.py` in the caller's repo root would run.
      The four register workflows with accounts, login links, deploy scope and secrets have it since v8.2.0.
- [ ] `.github/workflows/repos-deploy-scope.yml` — Apply re-checks only the act-as and caller lines of the
      plan. A changed plan file could name a service the register does not have. `owned.json` could carry
      the services, so that Apply refuses any other.
- [ ] `.github/workflows/promote-image.yml` — (optional) **artifact quarantine**: let a bad
      digest/tag be marked quarantined so `promote-image` refuses to promote that specific
      artifact, without freezing all promotion. See the 2026-07-15 no-pin decision.
- [ ] **GSM→k8s wiring/provisioning workflow.** `manage-config-secrets.yml` manages values only
      and deliberately does not wire a GSM secret into pods. A separate reusable should provision
      that path — Secret Manager CSI driver + `SecretProviderClass`, or an External Secrets
      Operator `ExternalSecret`/`SecretStore`.
- [ ] `manage-config-secrets.yml` — implement the reserved `eso` backend (errors "not
      implemented" today): emit an `ExternalSecret` CR referencing the GSM secret written by the
      `gsm` backend. Counterpart of the wiring workflow above.
- [ ] `ci-node.yml` / `deploy-cloudflare-pages.yml` — generalise private-registry auth beyond a
      single npm registry. `setup-node`'s `registry-url` writes exactly one registry line, so a
      repo pulling from two private registries hand-rolls its own `.npmrc`. A list input would
      mean owning the `.npmrc` ourselves. Documented as a known limitation in both docs pages;
      revisit when a second registry shows up.

**Parked**
- [x] **Closed 2026-12-15 by unit X1 (v8.0.0, DECISIONS "X1: the Google credentials file is moved out of the Docker build context"): `deploy-cloud-run` and `deploy-gke-service` move the file out of the workspace right after login; this item's own options were not taken.** `.github/workflows/deploy-cloud-run.yml` — the auth step (L331) leaves `create_credentials_file` at its default, so a `gha-creds-*.json` lands in the workspace before the image build with `context: ${{ inputs.context }}` (L445). A caller whose Dockerfile does `COPY . .` with no `.dockerignore` entry could bake it into the image. Found 2026-12-02 by a critic reviewing the WIF article; the file location is verified, the severity (what the file holds, and whether any caller copies it) is not. Check that, then consider `create_credentials_file: false` (if the build needs no ADC) or a documented `.dockerignore` line.
- [ ] Signed build attestations (option D in plans/provenance-and-release-gate.md) — parked; not planned until a consumer needs verifiable provenance.
- [ ] **Third-party image vanishing upstream — mirror and probe both PARKED** (owner 2026-11-13: "let it be for now - we'll get to it if we have an outage again in future"). Trigger: the next outage caused by a pinned image disappearing upstream. Then decide (a) the registry for a mirror: GAR, which Cloud Run pulls from but laptops need `gcloud` auth for; or GHCR, which pulls anonymously but Cloud Run cannot pull from directly. And (b) whether to build first the caller-run probe: `docker manifest inspect` on every pinned compose/Dockerfile/workflow ref, with a positive-control ref and the three-outcome shape of `verify-metrics-arrival`, never an org-wide scanner. Background: MinIO, 2026-09-24: `quay.io/minio/minio:RELEASE.2025-09-07T16-13-09Z`, `quay.io/minio/mc:latest` and `minio/minio:latest` all failed `docker manifest inspect`, and local stacks hid it behind the image cache.


## Reference — operating facts (not tasks)

Proposed homes in brackets; move them and delete this section.

- **Do not build consumer monitoring.** A scheduled caller-drift scan was built and de-scoped the
  same day (2026-08-11): this repo is public, most callers are private, and shipping an org-wide
  scanner from a public repo is the wrong trade. [a DECISIONS.md entry — none exists today]
- **Caller pin drift is measured, not remembered:** `python3 scripts/fleet_drift.py --orgs <orgs>`.
  The repin itself is consumer-repo work, and each pin needs its own diff read (semver tracks the
  input contract). [docs/release-process.md]
- **Stage environments are out of scope** (owner's call): the `main` job stays build-only; where a
  stage later exists, add the deploy step there. [DECISIONS.md or docs/promote-image.md]
- **The current tag is looked up, not remembered** — `gh release list`. Consumers pin an exact
  `vX.Y.Z`; `@v1` is a frozen legacy alias and `@main` is never acceptable. [README]
- **Editing any `.github/workflows/*` file through the API needs the token's `workflow` OAuth
  scope.** `repo` alone 404s, which looks like a missing file. Fix: `gh auth refresh -s workflow`.
  [docs/PLATFORM.md]
- cleanup-gar-images.yml (step "probe update permission", ~L789) and retire-gar-packages.yml (~L246) call testIamPermissions and grep the body with no HTTP status check, so a 403/5xx reads as "not granted"; use the status-checked form in actions/env-up/lib.sh `testperms`
- rotate-signing-keypair.yml:464-476 and actions/sync-bundle-key/add-bundle-version.sh:10-17 (v8.1.0 bug, left out of v8.2.0): `versions add` works, `versions list` then fails or is empty, so `new_version` is unset and the undo step never runs; fix idea: read the version from `versions add`'s own output
- run-db-job.yml:190 (v8.1.0 bug, left out of v8.2.0): any failure of `gcloud run jobs describe` is read as "the job does not exist", so the workflow tries to create it; only a not-found answer may mean that
- DECISIONS-ARCHIVE.md:4096 and tests/fixtures-secrets/s11-consumer-real-shape.json:59 hold a consumer's private service name (the same word in both) that `make names` does not catch: replace it with an invented name in both files, then find out why the names scan misses it (list, pattern or file scope) and add the case to its test
- deploy-cloudflare-pages, deploy-cloudflare-worker and others: other shared workflows that take a secret and have no job-level `environment:` (50 examined, 13 found, the two Cloudflare deploys aside): bootstrap-cf-dns, bootstrap-r2-bucket, ci-go, ci-node, deploy-cluster-keyed, deploy-gke-service, manage-config-secrets, publish-r2-artifact (2 jobs), rotate-cloudflare-token; in deploy-gke-service an `environment` input is on no job (that it is only a label there is inferred); decide per workflow whether each needs `github_environment` (Google sign-in jobs with no Environment are pinned by tests/run_promote_rollback_environment_tests.py G11)
- deploy-cloudflare-worker.yml:257 (`watch_paths` compares with the highest other vX.Y.Z tag): after a failed or refused deploy the next tag that leaves `watch_paths` alone skips green, and a late re-run of the failed tag either skips (nothing newer touched the worker) or deploys the OLD code over a newer one; fix: compare with the last ref whose deploy succeeded, superseding DECISIONS-ARCHIVE.md:2592; with it, that a run waiting for approval holds the concurrency group (GitHub's `queue: max` not evaluated)
- deploy-cloudflare-pages.yml and deploy-cloudflare-worker.yml: opt-in guard that refuses a `github_environment` with no deployment branch policy, reusing `actions/sync-bundle-key/guard-branch-policy.sh`; needs `actions: read`, which these workflows do not grant (they grant `contents: read`), so it must be opt-in and callers must be checked first
- .github/workflows/distribute-env-secrets.yml: an Environment row's `repo` and `name` get no format check; `repo: " "` passes, and a blank repositories list makes the mint ask for the App's whole installation
- .github/workflows/distribute-env-secrets.yml: sources that feed only Environment rows are not masked line by line (left out on purpose so existing callers' logs stay identical)
- docs/distribute-env-secrets.md and .github/workflows/distribute-env-secrets.yml (Mint App token): the page says a dry run needs no write permission, but the Environment mint asks `environments: write` in a dry run too
