# Decisions — reusable-workflows

## Index

232 entries total — 98 here, 134 in [`DECISIONS-ARCHIVE.md`](DECISIONS-ARCHIVE.md). Newest first; archived entries link across to that file.

- `2026-12-31` — [Removed the unused preconditions action and contract block, the v1-frozen check and the pin-gate scripts (BREAKING, not released)](#2026-12-31--removed-the-unused-preconditions-action-and-contract-block-the-v1-frozen-check-and-the-pin-gate-scripts-breaking-not-released)
- `2026-12-30` — [watch-scheduled: one issue per scheduled workflow that failed or never started (not released)](#2026-12-30--watch-scheduled-one-issue-per-scheduled-workflow-that-failed-or-never-started-not-released)
- `2026-12-30` — [github_environment on promote-image and rollback-service; image_digest on promote-image (not released)](#2026-12-30--github_environment-on-promote-image-and-rollback-service-image_digest-on-promote-image-not-released)
- `2026-12-29` — [A register may say who starts a Cloud Run job (cloud_run_job, derived starter), and F6 never strips a marker outside the mode (minor)](#2026-12-29--a-register-may-say-who-starts-a-cloud-run-job-cloud_run_job-derived-starter-and-f6-never-strips-a-marker-outside-the-mode-minor)
- `2026-12-29` — [distribute-env-secrets: a repository secret as an explicit second target kind](#2026-12-29--distribute-env-secrets-a-repository-secret-as-an-explicit-second-target-kind)
- `2026-12-26` — [Land Dependabot #296: rotate-external-secret mints with 3.5.0 (patch, v8.8.2)](#2026-12-26--land-dependabot-296-rotate-external-secret-mints-with-350-patch-v882)
- `2026-12-26` — [Land Dependabot #294: auth 3.1.0 closes a debug-log advisory; Dependabot now reads actions/* (RCA, patch)](#2026-12-26--land-dependabot-294-auth-310-closes-a-debug-log-advisory-dependabot-now-reads-actions-rca-patch)
- `2026-12-25` — [One Environment per deployer and main_only: built (minor, v8.8.0)](#2026-12-25--one-environment-per-deployer-and-main_only-built-minor-v880)
- `2026-12-25` — [env-up's verdict could skip the rest of its list after a read (RCA, patch)](#2026-12-25--env-ups-verdict-could-skip-the-rest-of-its-list-after-a-read-rca-patch)
- `2026-12-25` — [CI version checks read the output before grep -q (RCA, exit 141)](#2026-12-25--ci-version-checks-read-the-output-before-grep--q-rca-exit-141)
- `2026-12-24` — [A deployer signs in only from one Environment, and main_only (spec, documents only)](#2026-12-24--a-deployer-signs-in-only-from-one-environment-and-main_only-spec-documents-only)
- `2026-12-24` — [env-up B7 compares the inputs with the sign-in provider path instead of asking Google for the pool (RCA, patch)](#2026-12-24--env-up-b7-compares-the-inputs-with-the-sign-in-provider-path-instead-of-asking-google-for-the-pool-rca-patch)
- `2026-12-23` — [release-publish can start the deploy on main itself, and a re-run may finish it (dispatch mode, minor)](#2026-12-23--release-publish-can-start-the-deploy-on-main-itself-and-a-re-run-may-finish-it-dispatch-mode-minor)
- `2026-12-22` — [The alerts, dashboard, metrics and backup workflows get the optional environment input (minor)](#2026-12-22--the-alerts-dashboard-metrics-and-backup-workflows-get-the-optional-environment-input-minor)
- `2026-12-22` — [Test sign-in accounts: a standard kind in the register (phase 1, minor)](#2026-12-22--test-sign-in-accounts-a-standard-kind-in-the-register-phase-1-minor)
- `2026-12-19` — [bootstrap-pubsub: a dead-letter subscription was refused because the run's own account may not publish to the dead-letter topic (RCA, minor)](#2026-12-19--bootstrap-pubsub-a-dead-letter-subscription-was-refused-because-the-runs-own-account-may-not-publish-to-the-dead-letter-topic-rca-minor)
- `2026-12-18` — [A deployment status description over 140 characters was refused, and the step still said it recorded the deployment (RCA, patch)](#2026-12-18--a-deployment-status-description-over-140-characters-was-refused-and-the-step-still-said-it-recorded-the-deployment-rca-patch)
- `2026-12-18` — [rotate-external-secret App mode asked for a permission GitHub does not have (RCA, patch, v8.4.1)](#2026-12-18--rotate-external-secret-app-mode-asked-for-a-permission-github-does-not-have-rca-patch-v841)
- `2026-12-17` — [cleanup-secret-versions and retire-gar-packages get the optional environment input (v8.3.0)](#2026-12-17--cleanup-secret-versions-and-retire-gar-packages-get-the-optional-environment-input-v830)
- `2026-12-17` — [The config-manifest artifact is named per target and overwrites (v8.3.0)](#2026-12-17--the-config-manifest-artifact-is-named-per-target-and-overwrites-v830)
- `2026-12-17` — [Docker Hub fallback for the Buildx setup of the three deploy workflows (v8.3.0, on by default)](#2026-12-17--docker-hub-fallback-for-the-buildx-setup-of-the-three-deploy-workflows-v830-on-by-default)
- `2026-12-17` — [github_environment on the two Cloudflare deploy workflows (staging proof follows the release)](#2026-12-17--github_environment-on-the-two-cloudflare-deploy-workflows-staging-proof-follows-the-release)
- `2026-12-17` — [v8.2.0: project-owned accounts, new ops workflows, login to the named project, strict sweep](#2026-12-17--v820-project-owned-accounts-new-ops-workflows-login-to-the-named-project-strict-sweep)
- `2026-12-16` — [image-key: the content key follows Docker's own file walk, judged against real builds in CI](#2026-12-16--image-key-the-content-key-follows-dockers-own-file-walk-judged-against-real-builds-in-ci)
- `2026-12-15` — [roll-k8s-workload: the ten findings of the second v8.0.0 review (patch, v8.0.1)](#2026-12-15--roll-k8s-workload-the-ten-findings-of-the-second-v800-review-patch-v801)
- `2026-12-15` — [X3: deploy-gke-service and promote-image refuse reserved tag names](#2026-12-15--x3-deploy-gke-service-and-promote-image-refuse-reserved-tag-names)
- `2026-12-15` — [X2: the forward-only guard refuses when GitHub's API cannot be read (deploy-gke-service, promote-image)](#2026-12-15--x2-the-forward-only-guard-refuses-when-githubs-api-cannot-be-read-deploy-gke-service-promote-image)
- `2026-12-15` — [X1: the Google credentials file is moved out of the Docker build context (deploy-gke-service, deploy-cloud-run)](#2026-12-15--x1-the-google-credentials-file-is-moved-out-of-the-docker-build-context-deploy-gke-service-deploy-cloud-run)
- `2026-12-15` — [GKE and Kubernetes deploys wait for the rollout, go red on failure, and undo on kubectl; v8.0.0 (major)](#2026-12-15--gke-and-kubernetes-deploys-wait-for-the-rollout-go-red-on-failure-and-undo-on-kubectl-v800-major)
- `2026-12-15` — [zizmor owns the SHA-pin check; our own script is removed; no waiver can hide an unpinned action](#2026-12-15--zizmor-owns-the-sha-pin-check-our-own-script-is-removed-no-waiver-can-hide-an-unpinned-action)
- `2026-12-14` — [The macOS preflight-suite job no longer gates merges or releases; it still runs and shows red](#2026-12-14--the-macos-preflight-suite-job-no-longer-gates-merges-or-releases-it-still-runs-and-shows-red)
- `2026-12-14` — [Public pre-push plan closed: negative control blocked, non-provider secret patterns unavailable](#2026-12-14--public-pre-push-plan-closed-negative-control-blocked-non-provider-secret-patterns-unavailable)
- `2026-12-14` — [release.yml refuses to tag a commit whose "all green" check is not green](#2026-12-14--releaseyml-refuses-to-tag-a-commit-whose-all-green-check-is-not-green)
- `2026-12-14` — [Public pre-push keeps only fast publish checks; suites run in CI; all-green aggregator; secret scan](#2026-12-14--public-pre-push-keeps-only-fast-publish-checks-suites-run-in-ci-all-green-aggregator-secret-scan)
- `2026-12-14` — [preflight-suite CI: pin Python 3.12 and run in .venv](#2026-12-14--preflight-suite-ci-pin-python-312-and-run-in-venv)
- `2026-12-14` — [Preflight re-vendored: calls run inside lint, CI preflight step holds no GH_TOKEN](#2026-12-14--preflight-re-vendored-calls-run-inside-lint-ci-preflight-step-holds-no-gh_token)
- `2026-12-13` — [Release v7.2.0: first release with own inner calls and checkouts pinned by SHA (minor, Q9)](#2026-12-13--release-v720-first-release-with-own-inner-calls-and-checkouts-pinned-by-sha-minor-q9)
- `2026-12-13` — [Preflight runs the own-pin verifier (Option R) and stamp --check prints own-pins-examined](#2026-12-13--preflight-runs-the-own-pin-verifier-option-r-and-stamp---check-prints-own-pins-examined)
- `2026-12-13` — [release/v* branches get a ruleset mirroring main (PR only, merge commit only, no delete/force-push)](#2026-12-13--releasev-branches-get-a-ruleset-mirroring-main-pr-only-merge-commit-only-no-deleteforce-push)
- `2026-12-13` — [step-bodies CI job needs full history (stamp --check is CANNOT-VERIFY on a shallow clone)](#2026-12-13--step-bodies-ci-job-needs-full-history-stamp---check-is-cannot-verify-on-a-shallow-clone)
- `2026-12-12` — [release.yml reads back stamped SHAs before the tag push, not after (immutable tags)](#2026-12-12--releaseyml-reads-back-stamped-shas-before-the-tag-push-not-after-immutable-tags)
- `2026-12-12` — [CI run 45185525186 (PR #199, names job) red by design](#2026-12-12--ci-run-45185525186-pr-199-names-job-red-by-design)
- `2026-12-12` — [R3(a) also requires the called workflow or action to exist at the SHA (refines the byte-identical rule; RCA)](#2026-12-12--r3a-also-requires-the-called-workflow-or-action-to-exist-at-the-sha-refines-the-byte-identical-rule-rca)
- `2026-12-12` — [Own inner calls and checkouts are SHA-stamped at release: supersedes tag-only pinning; owner answers Q1-Q8](#2026-12-12--own-inner-calls-and-checkouts-are-sha-stamped-at-release-supersedes-tag-only-pinning-owner-answers-q1-q8)
- `2026-12-12` — [Workflow contract PR-5: the preconditions helper, shared probe, default_check](#2026-12-12--workflow-contract-pr-5-the-preconditions-helper-shared-probe-default_check)
- `2026-12-12` — [contracts.json lists each workflow's own entries only (plan C7.1; built in PR-5)](#2026-12-12--contractsjson-lists-each-workflows-own-entries-only-plan-c71-built-in-pr-5)
- `2026-12-12` — [release-publish: Deploy wait is one shared deadline bounded by the job timeout (F-058)](#2026-12-12--release-publish-deploy-wait-is-one-shared-deadline-bounded-by-the-job-timeout-f-058)
- `2026-12-12` — [Release tags are immutable (ruleset + immutable releases) and own inner calls will be SHA-stamped](#2026-12-12--release-tags-are-immutable-ruleset--immutable-releases-and-own-inner-calls-will-be-sha-stamped)
- `2026-12-12` — [Contract-block parser, contracts.json and catalog keys land with no adopter (I1b, PR-4)](#2026-12-12--contract-block-parser-contractsjson-and-catalog-keys-land-with-no-adopter-i1b-pr-4)
- `2026-12-11` — [GAR permission probe: only a 200 whose JSON lists the permission is a grant (RCA, I0)](#2026-12-11--gar-permission-probe-only-a-200-whose-json-lists-the-permission-is-a-grant-rca-i0)
- `2026-12-11` — [Workflow contract: documentation page and status table (docs only, nothing released)](#2026-12-11--workflow-contract-documentation-page-and-status-table-docs-only-nothing-released)
- `2026-12-11` — [zizmor: excessive-permissions is hidden by the default persona; PR-2 gates it (owner ruling)](#2026-12-11--zizmor-excessive-permissions-is-hidden-by-the-default-persona-pr-2-gates-it-owner-ruling)
- `2026-12-11` — [catalog: declared_permissions is the effective GITHUB_TOKEN grant, with permissions_source (RCA)](#2026-12-11--catalog-declared_permissions-is-the-effective-github_token-grant-with-permissions_source-rca)
- `2026-12-11` — [Re-vendor workflow-preflight: rw_pins version groups and holds](#2026-12-11--re-vendor-workflow-preflight-rw_pins-version-groups-and-holds)
- `2026-12-11` — [Workflow contract: each workflow is a function (owner rulings Q1-Q7, build go)](#2026-12-11--workflow-contract-each-workflow-is-a-function-owner-rulings-q1-q7-build-go)
- `2026-12-11` — [Consumer C's rehearsal without the paths_ignore workaround is green; TODO closed](#2026-12-11--consumer-cs-rehearsal-without-the-paths_ignore-workaround-is-green-todo-closed)
- `2026-12-10` — [Deploys take bundle key names from the committed secret-keys.txt, never the bundle (RCA, v7.1.0)](#2026-12-10--deploys-take-bundle-key-names-from-the-committed-secret-keystxt-never-the-bundle-rca-v710)
- `2026-12-10` — [release-flow v7.0.0: services.json ci[].paths_ignore is a config error (owner ruling)](#2026-12-10--release-flow-v700-servicesjson-cipaths_ignore-is-a-config-error-owner-ruling)
- `2026-12-10` — [env-up doctor: gcloud run's 'Cannot find service [X]' means missing, not CANNOT-VERIFY (RCA)](#2026-12-10--env-up-doctor-gcloud-runs-cannot-find-service-x-means-missing-not-cannot-verify-rca)
- `2026-12-10` — [Consumer security findings F-052..F-055: CodeQL on, preflight caches check, deploy build cache opt-in, secret_scanning register key](#2026-12-10--consumer-security-findings-f-052f-055-codeql-on-preflight-caches-check-deploy-build-cache-opt-in-secret_scanning-register-key)
- `2026-12-10` — [Own actions and workflows are pinned by exact tag only: release-plan shipped v6.8.1 with the pre-fix gate (RCA)](#2026-12-10--own-actions-and-workflows-are-pinned-by-exact-tag-only-release-plan-shipped-v681-with-the-pre-fix-gate-rca)
- `2026-12-09` — [check-release-gate: a check-run with conclusion and completed_at is finished even when GitHub leaves status in_progress (RCA)](#2026-12-09--check-release-gate-a-check-run-with-conclusion-and-completed_at-is-finished-even-when-github-leaves-status-in_progress-rca)
- `2026-12-09` — [CI verdicts: two unrecorded red runs (Dependabot #201 pin guards, staging-by-code calls preflight)](#2026-12-09--ci-verdicts-two-unrecorded-red-runs-dependabot-201-pin-guards-staging-by-code-calls-preflight)
- `2026-12-08` — [Owner ruling: only the deployed service reads a secret; a deploy workflow never does](#2026-12-08--owner-ruling-only-the-deployed-service-reads-a-secret-a-deploy-workflow-never-does)
- `2026-12-08` — [next-up round 2026-12-08: smoke-specs doc approved; 5xx standard and App-key entries closed](#2026-12-08--next-up-round-2026-12-08-smoke-specs-doc-approved-5xx-standard-and-app-key-entries-closed)
- `2026-12-07` — [catalog.json key_recipients: one generated list of workflows that may receive an App private key](#2026-12-07--catalogjson-key_recipients-one-generated-list-of-workflows-that-may-receive-an-app-private-key)
- `2026-12-07` — [run-db-job docs: migrate Job every release, ledger set check; rollback relies on expand/contract](#2026-12-07--run-db-job-docs-migrate-job-every-release-ledger-set-check-rollback-relies-on-expandcontract)
- `2026-12-07` — [ensure-turnstile: mint actions:read for the Environment-exists preflight (403 fix)](#2026-12-07--ensure-turnstile-mint-actionsread-for-the-environment-exists-preflight-403-fix)
- `2026-12-07` — [env-up v6.7.0: optional deploy_register_path, a second register for F5-F8 (A5 split into A5a/A5b)](#2026-12-07--env-up-v670-optional-deploy_register_path-a-second-register-for-f5-f8-a5-split-into-a5aa5b)
- `2026-12-05` — [CI preflight gets a read-only GH_TOKEN (self-callee rule could not ask GitHub)](#2026-12-05--ci-preflight-gets-a-read-only-gh_token-self-callee-rule-could-not-ask-github)
- `2026-12-05` — [R16: F9 exposes a changes output; env-up's verdict lists changes outside the target environment](#2026-12-05--r16-f9-exposes-a-changes-output-env-ups-verdict-lists-changes-outside-the-target-environment)
- `2026-12-05` — [RW fix pass after the staging-by-code doc review (R13 amended, R15, R16)](#2026-12-05--rw-fix-pass-after-the-staging-by-code-doc-review-r13-amended-r15-r16)
- `2026-12-04` — [env-up, cloud-run-domain-mapping and ensure-turnstile specs: nested-uses chaining, register-held modes, two passes, Environment-only Turnstile, domain-mapper identity](#2026-12-04--env-up-cloud-run-domain-mapping-and-ensure-turnstile-specs-nested-uses-chaining-register-held-modes-two-passes-environment-only-turnstile-domain-mapper-identity)
- `2026-12-04` — [sync-bundle-key tells PERMISSION_DENIED from NOT_FOUND on the bundle describe](#2026-12-04--sync-bundle-key-tells-permission_denied-from-not_found-on-the-bundle-describe)
- `2026-12-03` — [Bundle pin reads only the MOUNTED volume; an orphaned volume no longer reverts a rotation (v6.5.1)](#2026-12-03--bundle-pin-reads-only-the-mounted-volume-an-orphaned-volume-no-longer-reverts-a-rotation-v651)
- `2026-12-03` — [One secret-looking rule for the PR-time env lint and the deploy render; a `*_URL` name alone is plain config](#2026-12-03--one-secret-looking-rule-for-the-pr-time-env-lint-and-the-deploy-render-a-_url-name-alone-is-plain-config)
- `2026-12-03` — [release-flow merge guard tolerates GitHub's merge-commit link lag](#2026-12-03--release-flow-merge-guard-tolerates-githubs-merge-commit-link-lag)
- `2026-12-01` — [Land Dependabot #201 (mint action 3.4.0, check-release-gate 6.4.1, setup-go, setup-helm)](#2026-12-01--land-dependabot-201-mint-action-340-check-release-gate-641-setup-go-setup-helm)
- `2026-11-24` — [A GoFr service mounts the bundle where GoFr reads it natively (configs/.<APP_ENV>.env)](#2026-11-24--a-gofr-service-mounts-the-bundle-where-gofr-reads-it-natively-configsapp_envenv)
- `2026-11-23` — [A laptop pre-push check refuses consumer names](#2026-11-23--a-laptop-pre-push-check-refuses-consumer-names)
- `2026-11-20` — [image-identity record: create the output directory; accept locally built images (repo_digest "") (v6.4.1)](#2026-11-20--image-identity-record-create-the-output-directory-accept-locally-built-images-repo_digest--v641)
- `2026-11-14` — [logs.gofr_app_5xx added to gcp-logs (catalog 1.1.0); three dispatcher choices accepted by the owner](#2026-11-14--logsgofr_app_5xx-added-to-gcp-logs-catalog-110-three-dispatcher-choices-accepted-by-the-owner)
- `2026-11-14` — [Fleet API 5xx alerting standard = the service-alerts catalog (named GoFr app-5xx log rule + cloudrun.5xx_ratio)](#2026-11-14--fleet-api-5xx-alerting-standard--the-service-alerts-catalog-named-gofr-app-5xx-log-rule--cloudrun5xx_ratio)
- `2026-11-13` — [Release flow: caller-declared waiver pairs + plan labels output built (RW1)](#2026-11-13--release-flow-caller-declared-waiver-pairs--plan-labels-output-built-rw1)
- `2026-11-13` — [Optional environment input on cleanup-gar-images, cleanup-cloud-run-revisions, bootstrap-alerts](#2026-11-13--optional-environment-input-on-cleanup-gar-images-cleanup-cloud-run-revisions-bootstrap-alerts)
- `2026-11-13` — [manage-config-secrets refuses a gsm create of a *-env secret (ruling 24)](#2026-11-13--manage-config-secrets-refuses-a-gsm-create-of-a--env-secret-ruling-24)
- `2026-11-13` — [Stamp gate asserts its own pin coverage](#2026-11-13--stamp-gate-asserts-its-own-pin-coverage)
- `2026-11-13` — [Owner ruling: third-party image mirror and probe parked until the next upstream-image outage](#2026-11-13--owner-ruling-third-party-image-mirror-and-probe-parked-until-the-next-upstream-image-outage)
- `2026-11-13` — [Owner ruling: release-flow waivers extend to caller-declared pairs (waiver_pairs) + plan outputs PR labels](#2026-11-13--owner-ruling-release-flow-waivers-extend-to-caller-declared-pairs-waiver_pairs--plan-outputs-pr-labels)
- `2026-11-13` — [Owner rulings on TODO triage questions (RW3-RW6)](#2026-11-13--owner-rulings-on-todo-triage-questions-rw3-rw6)
- `2026-11-13` — [rotate-external-secret: state read stores stdout only (stderr warning no longer corrupts state)](#2026-11-13--rotate-external-secret-state-read-stores-stdout-only-stderr-warning-no-longer-corrupts-state)
- `2026-11-13` — [TODO.md re-org: triage verified against code, closed items evidenced](#2026-11-13--todomd-re-org-triage-verified-against-code-closed-items-evidenced)
- `2026-11-12` — [image-identity action: prove same image bytes by tarball hash, never docker .Id (v6.2.0)](#2026-11-12--image-identity-action-prove-same-image-bytes-by-tarball-hash-never-docker-id-v620)
- `2026-11-03` — [Release fast-track: publish retries polling reads, ci-verdict action, release-flow propose (v6.1.0, unreleased)](#2026-11-03--release-fast-track-publish-retries-polling-reads-ci-verdict-action-release-flow-propose-v610-unreleased)
- `2026-11-02` — [rotate-cloudflare-token: the verify failure names its cause (6003/6111 malformed header, empty secret)](#2026-11-02--rotate-cloudflare-token-the-verify-failure-names-its-cause-60036111-malformed-header-empty-secret)
- `2026-11-01` — [v6 auth: client-id replaces app-id, and a caller github-token as the alternative to the App (v6.0.0)](#2026-11-01--v6-auth-client-id-replaces-app-id-and-a-caller-github-token-as-the-alternative-to-the-app-v600)
- `2026-11-01` — [ci-green reads the push path filter from the workflow file; models paths allowlists (v6.0.0, unreleased)](#2026-11-01--ci-green-reads-the-push-path-filter-from-the-workflow-file-models-paths-allowlists-v600-unreleased)
- `2026-11-01` — [Remove rotate-worker-signing-secret (replaced by rotate-external-secret, ships in v6.0.0)](#2026-11-01--remove-rotate-worker-signing-secret-replaced-by-rotate-external-secret-ships-in-v600)
- `2026-10-29` — [Re-vendor workflow-preflight: PIN_DRIFT reads strategy.matrix values](DECISIONS-ARCHIVE.md#2026-10-29--re-vendor-workflow-preflight-pin_drift-reads-strategymatrix-values)
- `2026-10-28` — [PLATFORM.md: images build at the version tag, not on every push to main (fleet CI trigger policy)](DECISIONS-ARCHIVE.md#2026-10-28--platformmd-images-build-at-the-version-tag-not-on-every-push-to-main-fleet-ci-trigger-policy)
- `2026-10-26` — [rotate-external-secret review fixes: phase marker, resume-put, structural test (RCA)](DECISIONS-ARCHIVE.md#2026-10-26--rotate-external-secret-review-fixes-phase-marker-resume-put-structural-test-rca)
- `2026-10-23` — [bootstrap-cf-service: pre-flight authorized domains before any mapping change; retry the retarget smoke probe](DECISIONS-ARCHIVE.md#2026-10-23--bootstrap-cf-service-pre-flight-authorized-domains-before-any-mapping-change-retry-the-retarget-smoke-probe)
- `2026-10-23` — [Public Cloud Run service via F7 public: true; deploy-cloud-run reads the invoker back (v5.1.0, RCA)](DECISIONS-ARCHIVE.md#2026-10-23--public-cloud-run-service-via-f7-public-true-deploy-cloud-run-reads-the-invoker-back-v510-rca)
- `2026-10-22` — [rotate-external-secret: rotate externally shared secrets from the project repo with alternating slots (v5.2.0)](DECISIONS-ARCHIVE.md#2026-10-22--rotate-external-secret-rotate-externally-shared-secrets-from-the-project-repo-with-alternating-slots-v520)
- `2026-10-22` — [sync-bundle-key is merge-only; remove_keys replaces mode and confirm_removed (v5.0.0)](DECISIONS-ARCHIVE.md#2026-10-22--sync-bundle-key-is-merge-only-remove_keys-replaces-mode-and-confirm_removed-v500)
- `2026-10-22` — [bootstrap-cf-service environment input — environment-scoped WIF trust (RCA)](DECISIONS-ARCHIVE.md#2026-10-22--bootstrap-cf-service-environment-input--environment-scoped-wif-trust-rca)
- `2026-10-21` — [RCA: release stamp skipped action pins inside workflows](DECISIONS-ARCHIVE.md#2026-10-21--rca-release-stamp-skipped-action-pins-inside-workflows)
- `2026-10-21` — [v4.1.0 review fixes — composite-action inputs and the remap fail closed](DECISIONS-ARCHIVE.md#2026-10-21--v410-review-fixes--composite-action-inputs-and-the-remap-fail-closed)
- `2026-10-21` — [sync-bundle-key + rotate-worker-signing-secret as composite actions; rotator secret via env (RCA)](DECISIONS-ARCHIVE.md#2026-10-21--sync-bundle-key--rotate-worker-signing-secret-as-composite-actions-rotator-secret-via-env-rca)
- `2026-10-21` — [pinned gate allows own composite actions at an exact vX.Y.Z tag](DECISIONS-ARCHIVE.md#2026-10-21--pinned-gate-allows-own-composite-actions-at-an-exact-vxyz-tag)
- `2026-10-21` — [deploy-cloud-run image input — digest only](DECISIONS-ARCHIVE.md#2026-10-21--deploy-cloud-run-image-input--digest-only)
- `2026-10-21` — [bootstrap-cf-service retarget_from — a remap fails where a fresh map warns](DECISIONS-ARCHIVE.md#2026-10-21--bootstrap-cf-service-retarget_from--a-remap-fails-where-a-fresh-map-warns)
- `2026-10-21` — [sync-bundle-key: environment secrets do not reach the sync from another organisation (doc corrected)](DECISIONS-ARCHIVE.md#2026-10-21--sync-bundle-key-environment-secrets-do-not-reach-the-sync-from-another-organisation-doc-corrected)
- `2026-10-21` — [Doc fixes: app key names, rollback bundle_secret, sync never destroys](DECISIONS-ARCHIVE.md#2026-10-21--doc-fixes-app-key-names-rollback-bundle_secret-sync-never-destroys)
- `2026-10-21` — [repos-* workflows: one App key, no second REPO_ADMIN key (owner)](DECISIONS-ARCHIVE.md#2026-10-21--repos--workflows-one-app-key-no-second-repo_admin-key-owner)
- `2026-10-21` — [release.yml: tag push carries its own token after the credential-less checkout (v4.0.0 release failure RCA)](DECISIONS-ARCHIVE.md#2026-10-21--releaseyml-tag-push-carries-its-own-token-after-the-credential-less-checkout-v400-release-failure-rca)
- `2026-10-21` — [v4 critic round 2: template pin, secretKeyRef pins, update :latest wiring, fail-closed baseline](DECISIONS-ARCHIVE.md#2026-10-21--v4-critic-round-2-template-pin-secretkeyref-pins-update-latest-wiring-fail-closed-baseline)
- `2026-10-21` — [v4 owner rulings Q1-Q9 applied to docs](DECISIONS-ARCHIVE.md#2026-10-21--v4-owner-rulings-q1-q9-applied-to-docs)
- `2026-10-21` — [v3.8.1 live proof carried over: a consumer's run destroyed 2 versions with a quoted etag](DECISIONS-ARCHIVE.md#2026-10-21--v381-live-proof-carried-over-a-consumers-run-destroyed-2-versions-with-a-quoted-etag)
- `2026-10-21` — [F9 repos-environments: environments as code; credential is a PENDING owner decision (Q1)](DECISIONS-ARCHIVE.md#2026-10-21--f9-repos-environments-environments-as-code-credential-is-a-pending-owner-decision-q1)
- `2026-10-21` — [RW v4: pinning, replace mode, strict values, env files; rotators also pin; S0 and forward-only fallback](DECISIONS-ARCHIVE.md#2026-10-21--rw-v4-pinning-replace-mode-strict-values-env-files-rotators-also-pin-s0-and-forward-only-fallback)
- `2026-10-21` — [workflow-preflight + zizmor added to the gate](DECISIONS-ARCHIVE.md#2026-10-21--workflow-preflight--zizmor-added-to-the-gate)
- `2026-10-20` — [F8 repos-secrets: one writer per <service>-env secret policy (ruling 24)](DECISIONS-ARCHIVE.md#2026-10-20--f8-repos-secrets-one-writer-per-service-env-secret-policy-ruling-24)
- `2026-10-20` — [cleanup-secret-versions: pass etag verbatim (quotes kept) and fail when no mutation succeeded](DECISIONS-ARCHIVE.md#2026-10-20--cleanup-secret-versions-pass-etag-verbatim-quotes-kept-and-fail-when-no-mutation-succeeded)
- `2026-10-20` — [sync-bundle-key: value-safety guards and an opt-in strict_values mode](DECISIONS-ARCHIVE.md#2026-10-20--sync-bundle-key-value-safety-guards-and-an-opt-in-strict_values-mode)
- `2026-10-20` — [Secret values come only from GitHub secrets; no hand writes to Secret Manager](DECISIONS-ARCHIVE.md#2026-10-20--secret-values-come-only-from-github-secrets-no-hand-writes-to-secret-manager)
- `2026-10-20` — [Drop the deprecated protected_service_accounts input and flag (owner ruling)](DECISIONS-ARCHIVE.md#2026-10-20--drop-the-deprecated-protected_service_accounts-input-and-flag-owner-ruling)
- `2026-10-20` — [Ruling 21 review fixes: F5/F6 uniqueness, F7 waits for act_as, F6 own deployers only](DECISIONS-ARCHIVE.md#2026-10-20--ruling-21-review-fixes-f5f6-uniqueness-f7-waits-for-act_as-f6-own-deployers-only)
- `2026-10-20` — [One writer per service-account policy: suffix rule, derived runtime SA, F7 writes no SA policy (ruling 21)](DECISIONS-ARCHIVE.md#2026-10-20--one-writer-per-service-account-policy-suffix-rule-derived-runtime-sa-f7-writes-no-sa-policy-ruling-21)
- `2026-10-20` — [Repos-as-code review fixes: protected SAs, repo-admin self-grant, GKE deferred, visibility never written](DECISIONS-ARCHIVE.md#2026-10-20--repos-as-code-review-fixes-protected-sas-repo-admin-self-grant-gke-deferred-visibility-never-written)
- `2026-10-20` — [Repos as code: a per-project register and independent, report-first features](DECISIONS-ARCHIVE.md#2026-10-20--repos-as-code-a-per-project-register-and-independent-report-first-features)
- `2026-10-19` — [Local gate is CI: one make target per check, a committed pre-push hook](DECISIONS-ARCHIVE.md#2026-10-19--local-gate-is-ci-one-make-target-per-check-a-committed-pre-push-hook)
- `2026-10-19` — [R2 bucket workflows: shared ops bodies, immutable versions, forward-only latest](DECISIONS-ARCHIVE.md#2026-10-19--r2-bucket-workflows-shared-ops-bodies-immutable-versions-forward-only-latest)
- `2026-10-19` — [CI pins actionlint and shellcheck](DECISIONS-ARCHIVE.md#2026-10-19--ci-pins-actionlint-and-shellcheck)
- `2026-10-16` — [`v3.6.1` released (release-flow: untitled dispatch on a tag resolves to that tag)](DECISIONS-ARCHIVE.md#2026-10-16--v361-released-release-flow-untitled-dispatch-on-a-tag-resolves-to-that-tag)
- `2026-10-16` — [release-flow: an untitled dispatch on a vX.Y.Z tag resolves to that tag](DECISIONS-ARCHIVE.md#2026-10-16--release-flow-an-untitled-dispatch-on-a-vxyz-tag-resolves-to-that-tag)
- `2026-10-15` — [`v3.6.0` released (`cleanup-gar-images` opt-in `fail_on_inert`)](DECISIONS-ARCHIVE.md#2026-10-15--v360-released-cleanup-gar-images-opt-in-fail_on_inert)
- `2026-10-15` — [`cleanup-gar-images`: opt-in `fail_on_inert` makes an inert sweep fail the run](DECISIONS-ARCHIVE.md#2026-10-15--cleanup-gar-images-opt-in-fail_on_inert-makes-an-inert-sweep-fail-the-run)
- `2026-10-15` — [`v3.5.2` released (neutral service names, older `ops-subset` alias removed)](DECISIONS-ARCHIVE.md#2026-10-15--v352-released-neutral-service-names-older-ops-subset-alias-removed)
- `2026-10-15` — [Public repo names no consumer service — neutral role names, older `ops-subset` alias removed](DECISIONS-ARCHIVE.md#2026-10-15--public-repo-names-no-consumer-service--neutral-role-names-older-ops-subset-alias-removed)
- `2026-10-15` — [`v3.5.1` released (`release-flow` YAML 1.2 booleans)](DECISIONS-ARCHIVE.md#2026-10-15--v351-released-release-flow-yaml-12-booleans)
- `2026-10-15` — [`release-flow`: YAML specs read with YAML 1.2 booleans — `off` is not `false`](DECISIONS-ARCHIVE.md#2026-10-15--release-flow-yaml-specs-read-with-yaml-12-booleans--off-is-not-false)
- `2026-10-15` — [`v3.5.0` released (`release-flow` breaking-approved waiver)](DECISIONS-ARCHIVE.md#2026-10-15--v350-released-release-flow-breaking-approved-waiver)
- `2026-10-15` — [Release flow: a `breaking-approved` label waives an exact list of breaking changes (supersedes the no-approval ruling)](DECISIONS-ARCHIVE.md#2026-10-15--release-flow-a-breaking-approved-label-waives-an-exact-list-of-breaking-changes-supersedes-the-no-approval-ruling)
- `2026-10-15` — [Root release checks contracts between services only — no removal-approval list (2026-10-15)](DECISIONS-ARCHIVE.md#2026-10-15--root-release-checks-contracts-between-services-only--no-removal-approval-list-2026-10-15)
- `2026-10-13` — [`release-flow`: the release-PR check example triggers on manifests only (`releases/*.yaml`)](DECISIONS-ARCHIVE.md#2026-10-13--release-flow-the-release-pr-check-example-triggers-on-manifests-only-releasesyaml)
- `2026-10-13` — [`release-flow`: the App key is a declared secret passed BY NAME — `inherit` passes nothing across orgs](DECISIONS-ARCHIVE.md#2026-10-13--release-flow-the-app-key-is-a-declared-secret-passed-by-name--inherit-passes-nothing-across-orgs)
- `2026-10-13` — [`release-flow`: `app-id` must resolve at the caller — an environment-only variable is empty](DECISIONS-ARCHIVE.md#2026-10-13--release-flow-app-id-must-resolve-at-the-caller--an-environment-only-variable-is-empty)
- `2026-10-13` — [`v3.3.0` released (`release-flow`); the `checks` output schema was under-documented](DECISIONS-ARCHIVE.md#2026-10-13--v330-released-release-flow-the-checks-output-schema-was-under-documented)
- `2026-10-13` — [`release-flow`: the proven multi-repo release flow, shared — CLI action, four workflows, publish in per-service slots](DECISIONS-ARCHIVE.md#2026-10-13--release-flow-the-proven-multi-repo-release-flow-shared--cli-action-four-workflows-publish-in-per-service-slots)
- `2026-10-12` — [`refresh-api-spec` is a composite action: fetch, compare by meaning, one PR, merge only on the caller's checks](DECISIONS-ARCHIVE.md#2026-10-12--refresh-api-spec-is-a-composite-action-fetch-compare-by-meaning-one-pr-merge-only-on-the-callers-checks)
- `2026-10-09` — [`promote-image` `skip_existing_tag`: a same-digest re-run skips the retag, another digest fails](DECISIONS-ARCHIVE.md#2026-10-09--promote-image-skip_existing_tag-a-same-digest-re-run-skips-the-retag-another-digest-fails)
- `2026-10-08` — [`check-release-gate` is a composite action that only reads: newest GitHub Actions run, never waits](DECISIONS-ARCHIVE.md#2026-10-08--check-release-gate-is-a-composite-action-that-only-reads-newest-github-actions-run-never-waits)
- `2026-10-07` — [`TESTING-STANDARD` follows the rewritten testing skill: injected stand-ins, root-only cross-repo, release log, no schedule by default](DECISIONS-ARCHIVE.md#2026-10-07--testing-standard-follows-the-rewritten-testing-skill-injected-stand-ins-root-only-cross-repo-release-log-no-schedule-by-default)
- `2026-10-05` — [`mount_path` is required on the three bundle-remount workflows (next release is `v3.0.0`)](DECISIONS-ARCHIVE.md#2026-10-05--mount_path-is-required-on-the-three-bundle-remount-workflows-next-release-is-v300)
- `2026-10-04` — [Public repo names no private consumer: pseudonyms and placeholders, history left alone](DECISIONS-ARCHIVE.md#2026-10-04--public-repo-names-no-private-consumer-pseudonyms-and-placeholders-history-left-alone)
- `2026-09-23` — [`v2.10.0` is a minor: one new workflow, additive inputs on two](DECISIONS-ARCHIVE.md#2026-09-23--v2100-is-a-minor-one-new-workflow-additive-inputs-on-two)
- `2026-09-23` — [`logs.crash_loop` keys on GoFr's `jsonPayload.level`, because GoFr never sets `severity`](DECISIONS-ARCHIVE.md#2026-09-23--logscrash_loop-keys-on-gofrs-jsonpayloadlevel-because-gofr-never-sets-severity)
- `2026-09-23` — [`service-alerts`: alerts as data, rendered from a semantic spec, applied by the existing bodies](DECISIONS-ARCHIVE.md#2026-09-23--service-alerts-alerts-as-data-rendered-from-a-semantic-spec-applied-by-the-existing-bodies)
- `2026-09-23` — [`v2.9.0` is a minor: one new workflow, and callers opt in with their own job](DECISIONS-ARCHIVE.md#2026-09-23--v290-is-a-minor-one-new-workflow-and-callers-opt-in-with-their-own-job)
- `2026-09-18` — [`verify-metrics-arrival`: three outcomes, because a probe that cannot see must not read as happy](DECISIONS-ARCHIVE.md#2026-09-18--verify-metrics-arrival-three-outcomes-because-a-probe-that-cannot-see-must-not-read-as-happy)
- `2026-09-15` — [RCA: a routine "revision in use" killed the whole revisions sweep, because `set -uo pipefail` does not clear `-e`](DECISIONS-ARCHIVE.md#2026-09-15--rca-a-routine-revision-in-use-killed-the-whole-revisions-sweep-because-set--uo-pipefail-does-not-clear--e)
- `2026-09-15` — [`uses: ./actions/x` resolves against the CALLER's workspace, so the cleanup sweeps stay two workflows](DECISIONS-ARCHIVE.md#2026-09-15--uses-actionsx-resolves-against-the-callers-workspace-so-the-cleanup-sweeps-stay-two-workflows)
- `2026-09-13` — [RCA: 17 `DECISIONS.md` index links pointed at nothing, because the anchor ate a space the em dash left behind](DECISIONS-ARCHIVE.md#2026-09-13--rca-17-decisionsmd-index-links-pointed-at-nothing-because-the-anchor-ate-a-space-the-em-dash-left-behind)
- `2026-09-13` — [`TODO.md` gets a status index and an archive split; ten checkboxes were lying](DECISIONS-ARCHIVE.md#2026-09-13--todomd-gets-a-status-index-and-an-archive-split-ten-checkboxes-were-lying)
- `2026-09-07` — [`v2.7.0` is a minor, not a patch: the gate can newly fail a caller that never changed](DECISIONS-ARCHIVE.md#2026-09-07--v270-is-a-minor-not-a-patch-the-gate-can-newly-fail-a-caller-that-never-changed)
- `2026-09-07` — [`validate-alerts` enforces actionability: a page must carry triage, and clear](DECISIONS-ARCHIVE.md#2026-09-07--validate-alerts-enforces-actionability-a-page-must-carry-triage-and-clear)
- `2026-09-07` — [RCA: `bootstrap-alerts` rejected the JSON policies its own linter had just accepted](DECISIONS-ARCHIVE.md#2026-09-07--rca-bootstrap-alerts-rejected-the-json-policies-its-own-linter-had-just-accepted)
- `2026-09-06` — [RCA: `v2.6.1` shipped stamping `v2.6.0` — the release stamp is a step, not a property](DECISIONS-ARCHIVE.md#2026-09-06--rca-v261-shipped-stamping-v260--the-release-stamp-is-a-step-not-a-property)
- `2026-09-06` — [GAR cleanup was red on deletions that had succeeded: `del_one` now trusts a readback](DECISIONS-ARCHIVE.md#2026-09-06--gar-cleanup-was-red-on-deletions-that-had-succeeded-del_one-now-trusts-a-readback)
- `2026-09-05` — [The pin gate is verified by running it, not by grepping for it](DECISIONS-ARCHIVE.md#2026-09-05--the-pin-gate-is-verified-by-running-it-not-by-grepping-for-it)
- `2026-09-05` — [The `testing` skill becomes source of truth; TESTING-STANDARD.md follows it](DECISIONS-ARCHIVE.md#2026-09-05--the-testing-skill-becomes-source-of-truth-testing-standardmd-follows-it)
- `2026-09-01` — [RCA: testing the MQL layer found two bugs in it — a missing query list read as "zero, all fine", and a GNU-only word boundary](DECISIONS-ARCHIVE.md#2026-09-01--rca-testing-the-mql-layer-found-two-bugs-in-it--a-missing-query-list-read-as-zero-all-fine-and-a-gnu-only-word-boundary)
- `2026-09-01` — [`validate-alerts` executed MQL only: PromQL passed a lint and was never run](DECISIONS-ARCHIVE.md#2026-09-01--validate-alerts-executed-mql-only-promql-passed-a-lint-and-was-never-run)
- `2026-08-25` — [A testing standard ships as docs, before it ships as a reusable workflow](DECISIONS-ARCHIVE.md#2026-08-25--a-testing-standard-ships-as-docs-before-it-ships-as-a-reusable-workflow)
- `2026-08-24` — [`cloud-run-update`: empty means "do not touch", and it never deploys an image](DECISIONS-ARCHIVE.md#2026-08-24--cloud-run-update-empty-means-do-not-touch-and-it-never-deploys-an-image)
- `2026-08-24` — [`bootstrap-cf-dns`: the full-ruleset PUT was deleting another workflow's Origin Rules](DECISIONS-ARCHIVE.md#2026-08-24--bootstrap-cf-dns-the-full-ruleset-put-was-deleting-another-workflows-origin-rules)
- `2026-08-24` — [`bootstrap-cf-service`: two routes to one hostname, and the origin host stops being hand-copied](DECISIONS-ARCHIVE.md#2026-08-24--bootstrap-cf-service-two-routes-to-one-hostname-and-the-origin-host-stops-being-hand-copied)
- `2026-08-24` — [`deploy-cloudflare-worker`: wrangler owns the worker's config, this workflow owns everything around the deploy](DECISIONS-ARCHIVE.md#2026-08-24--deploy-cloudflare-worker-wrangler-owns-the-workers-config-this-workflow-owns-everything-around-the-deploy)
- `2026-08-24` — [RCA: the sweep demanded a project-wide role to check a typo, and collapsed multi-secret lists](DECISIONS-ARCHIVE.md#2026-08-24--rca-the-sweep-demanded-a-project-wide-role-to-check-a-typo-and-collapsed-multi-secret-lists)
- `2026-08-21` — [`setup-buildx-action` 4.3.0 merged without a release: a tag is a fleet event, a patch bump is not](DECISIONS-ARCHIVE.md#2026-08-21--setup-buildx-action-430-merged-without-a-release-a-tag-is-a-fleet-event-a-patch-bump-is-not)
- `2026-08-21` — [v2.4.0: `buildcache` leaves the default keep-set — a moving tag the default policy forbids](DECISIONS-ARCHIVE.md#2026-08-21--v240-buildcache-leaves-the-default-keep-set--a-moving-tag-the-default-policy-forbids)
- `2026-08-21` — [Three workflows shipped undocumented; a generator cannot catch absence from a hand-maintained list](DECISIONS-ARCHIVE.md#2026-08-21--three-workflows-shipped-undocumented-a-generator-cannot-catch-absence-from-a-hand-maintained-list)
- `2026-08-20` — [Three writers of one secret blob held three different locks (bug fix)](DECISIONS-ARCHIVE.md#2026-08-20--three-writers-of-one-secret-blob-held-three-different-locks-bug-fix)
- `2026-08-17` — [Delayed destruction (`version_destroy_ttl`) exists — it simplifies the sweeper but does not replace it](DECISIONS-ARCHIVE.md#2026-08-17--delayed-destruction-version_destroy_ttl-exists--it-simplifies-the-sweeper-but-does-not-replace-it)
- `2026-08-17` — [`keep_enabled_count` on the writers: disable is inline, destroy stays in the sweeper](DECISIONS-ARCHIVE.md#2026-08-17--keep_enabled_count-on-the-writers-disable-is-inline-destroy-stays-in-the-sweeper)
- `2026-08-16` — [`cleanup-secret-versions`: quarantine, not deletion — and the `:latest`-resolves-at-deploy premise was wrong](DECISIONS-ARCHIVE.md#2026-08-16--cleanup-secret-versions-quarantine-not-deletion--and-the-latest-resolves-at-deploy-premise-was-wrong)
- `2026-08-13` — [`cleanup_latest_tag` (v2.2.0): a stranded `:latest` is cleaned by the sweep that strands it, as a convergence rule](DECISIONS-ARCHIVE.md#2026-08-13--cleanup_latest_tag-v220-a-stranded-latest-is-cleaned-by-the-sweep-that-strands-it-as-a-convergence-rule)
- `2026-08-13` — [Fleet repinned to v2.1.2: drift is closed to zero on a behaviour-neutral tag, deliberately](DECISIONS-ARCHIVE.md#2026-08-13--fleet-repinned-to-v212-drift-is-closed-to-zero-on-a-behaviour-neutral-tag-deliberately)
- `2026-08-13` — [`retire-gar-packages` handles immutability, and preserves it rather than deciding it](DECISIONS-ARCHIVE.md#2026-08-13--retire-gar-packages-handles-immutability-and-preserves-it-rather-than-deciding-it)
- `2026-08-12` — [A locked repo the sweep cannot unlock degrades to untagged-only instead of failing](DECISIONS-ARCHIVE.md#2026-08-12--a-locked-repo-the-sweep-cannot-unlock-degrades-to-untagged-only-instead-of-failing)
- `2026-08-12` — [`cleanup-gar-images` v2.1.0: the sweep now ENABLES immutable tags, it does not merely restore them](DECISIONS-ARCHIVE.md#2026-08-12--cleanup-gar-images-v210-the-sweep-now-enables-immutable-tags-it-does-not-merely-restore-them)
- `2026-08-11` — [`cleanup-gar-images` plans are mostly impossible fleet-wide; one caller stalled completely (bug fix)](DECISIONS-ARCHIVE.md#2026-08-11--cleanup-gar-images-plans-are-mostly-impossible-fleet-wide-one-caller-stalled-completely-bug-fix)
- `2026-08-11` — [`badge_insert`: default-on badges may still be given to a repo, but it is now a nameable choice](DECISIONS-ARCHIVE.md#2026-08-11--badge_insert-default-on-badges-may-still-be-given-to-a-repo-but-it-is-now-a-nameable-choice)
- `2026-08-11` — [`cleanup-gar-images` v2.0.0: retention is release-relative, not age-based](DECISIONS-ARCHIVE.md#2026-08-11--cleanup-gar-images-v200-retention-is-release-relative-not-age-based)
- `2026-08-11` — [Hard-error audit: a badge push failure could fail a caller's CI (bug fix)](DECISIONS-ARCHIVE.md#2026-08-11--hard-error-audit-a-badge-push-failure-could-fail-a-callers-ci-bug-fix)
- `2026-08-11` — [The GAR 105-vs-103 delta is a wall-clock boundary crossing, not a logic change (root cause; corrects the earlier correction)](DECISIONS-ARCHIVE.md#2026-08-11--the-gar-105-vs-103-delta-is-a-wall-clock-boundary-crossing-not-a-logic-change-root-cause-corrects-the-earlier-correction)
- `2026-08-11` — [Opt-in `node_modules` caching on `ci-node` and `deploy-cloudflare-pages`; Pages gains a separate `install_command`](DECISIONS-ARCHIVE.md#2026-08-11--opt-in-node_modules-caching-on-ci-node-and-deploy-cloudflare-pages-pages-gains-a-separate-install_command)
- `2026-08-11` — [Release version sweep automated: doc pins + a `WORKFLOW_VERSION` stamp, enforced twice](DECISIONS-ARCHIVE.md#2026-08-11--release-version-sweep-automated-doc-pins--a-workflow_version-stamp-enforced-twice)
- `2026-08-11` — [`deploy-cloudflare-pages` gains an opt-in, blocking post-deploy smoke check](DECISIONS-ARCHIVE.md#2026-08-11--deploy-cloudflare-pages-gains-an-opt-in-blocking-post-deploy-smoke-check)
- `2026-08-11` — [`cleanup-gar-images` unlocks and relocks immutable tags, and fails closed on both ends](DECISIONS-ARCHIVE.md#2026-08-11--cleanup-gar-images-unlocks-and-relocks-immutable-tags-and-fails-closed-on-both-ends)
- `2026-08-11` — [Onboarding retrospective: a generated contract file, an agent guide, and CI that keeps both honest](DECISIONS-ARCHIVE.md#2026-08-11--onboarding-retrospective-a-generated-contract-file-an-agent-guide-and-ci-that-keeps-both-honest)
- `2026-08-11` — [the `cleanup-gar-images` "keep-only" invariant is not true (correction)](DECISIONS-ARCHIVE.md#2026-08-11--the-cleanup-gar-images-keep-only-invariant-is-not-true-correction)
- `2026-08-11` — [Default-on badges must not fail CI for callers without a coverage report (bug fix)](DECISIONS-ARCHIVE.md#2026-08-11--default-on-badges-must-not-fail-ci-for-callers-without-a-coverage-report-bug-fix)
- `2026-08-11` — [README badges on by default; the badge job stops dictating caller permissions](DECISIONS-ARCHIVE.md#2026-08-11--readme-badges-on-by-default-the-badge-job-stops-dictating-caller-permissions)
- `2026-08-11` — [Private npm registry auth on `ci-node` + `deploy-cloudflare-pages`, delegated to `setup-node`](DECISIONS-ARCHIVE.md#2026-08-11--private-npm-registry-auth-on-ci-node--deploy-cloudflare-pages-delegated-to-setup-node)
- `2026-07-28` — [`promote-image` races the build it promotes from: bounded `source_wait_seconds`, plus the first executable `run:`-body tests (bug fix)](DECISIONS-ARCHIVE.md#2026-07-28--promote-image-races-the-build-it-promotes-from-bounded-source_wait_seconds-plus-the-first-executable-run-body-tests-bug-fix)
- `2026-07-28` — [`run-db-job` built; `docker_target` added; the runner-side prebuild hook deliberately left out](DECISIONS-ARCHIVE.md#2026-07-28--run-db-job-built-docker_target-added-the-runner-side-prebuild-hook-deliberately-left-out)
- `2026-07-27` — [`deploy-cloud-run` Summary step fails a successful job when there is no service URL (bug fix)](DECISIONS-ARCHIVE.md#2026-07-27--deploy-cloud-run-summary-step-fails-a-successful-job-when-there-is-no-service-url-bug-fix)
- `2026-07-27` — [Secret-distribution workflows refuse values too short to be a credential](DECISIONS-ARCHIVE.md#2026-07-27--secret-distribution-workflows-refuse-values-too-short-to-be-a-credential)
- `2026-07-27` — [build-once/promote-to-prod: `build_only`, release-relative GAR retention, and the first tests in this repo](DECISIONS-ARCHIVE.md#2026-07-27--build-oncepromote-to-prod-build_only-release-relative-gar-retention-and-the-first-tests-in-this-repo)
- `2026-07-27` — [`DECISIONS.md` restructured: index + age-based archive (no deletions)](DECISIONS-ARCHIVE.md#2026-07-27--decisionsmd-restructured-index--age-based-archive-no-deletions)
- `2026-07-27` — [Fleet-wide caller repin to `v1.15.0`, driven by an annotation sweep](DECISIONS-ARCHIVE.md#2026-07-27--fleet-wide-caller-repin-to-v1150-driven-by-an-annotation-sweep)
- `2026-07-27` — [`ci-go`/`ci-node`: opt-in README badges close the last test-and-lint parity gap](DECISIONS-ARCHIVE.md#2026-07-27--ci-goci-node-opt-in-readme-badges-close-the-last-test-and-lint-parity-gap)
- `2026-07-24` — [actions-group major bumps (#18): Node-24 runner floor is the only breaking change](DECISIONS-ARCHIVE.md#2026-07-24--actions-group-major-bumps-18-node-24-runner-floor-is-the-only-breaking-change)
- `2026-07-24` — [`retire-gar-packages` shellcheck SC2020 breaking CI on every PR (bug fix)](DECISIONS-ARCHIVE.md#2026-07-24--retire-gar-packages-shellcheck-sc2020-breaking-ci-on-every-pr-bug-fix)
- `2026-07-15` — [`ci-go` secret renamed `github_token` → `go_private_token` (bug fix)](DECISIONS-ARCHIVE.md#2026-07-15--ci-go-secret-renamed-github_token--go_private_token-bug-fix)
- `2026-07-15` — [forward-only extended to the stage build workflows (opt-in)](DECISIONS-ARCHIVE.md#2026-07-15--forward-only-extended-to-the-stage-build-workflows-opt-in)
- `2026-07-15` — [forward-only guard on `promote-image` (phase 3; opt-in)](DECISIONS-ARCHIVE.md#2026-07-15--forward-only-guard-on-promote-image-phase-3-opt-in)
- `2026-07-15` — [live-commit stamping across deploy/promote (phase 2 of the release-process plan)](DECISIONS-ARCHIVE.md#2026-07-15--live-commit-stamping-across-deploypromote-phase-2-of-the-release-process-plan)
- `2026-07-15` — [`rollback-service` built; no pin (push-based, not GitOps); triggers stay caller-owned](DECISIONS-ARCHIVE.md#2026-07-15--rollback-service-built-no-pin-push-based-not-gitops-triggers-stay-caller-owned)
- `2026-07-15` — [release-process model documented; transient rollback fenced out-of-band](DECISIONS-ARCHIVE.md#2026-07-15--release-process-model-documented-transient-rollback-fenced-out-of-band)
- `2026-07-14` — [key-based auth for `promote-image` (quizzing-pro prod parity)](DECISIONS-ARCHIVE.md#2026-07-14--key-based-auth-for-promote-image-quizzing-pro-prod-parity)
- `2026-07-14` — [quizzing-pro convergence: parity audit + `manage-config-secrets`](DECISIONS-ARCHIVE.md#2026-07-14--quizzing-pro-convergence-parity-audit--manage-config-secrets)
- `2026-07-14` — [Deploy-reusable gaps surfaced by the consumer B/A caller migration (v1.5.0)](DECISIONS-ARCHIVE.md#2026-07-14--deploy-reusable-gaps-surfaced-by-the-consumer-ba-caller-migration-v150)
- `2026-07-14` — [Capability parity with `zopsmart/workflows`, verified from live callers (v1.4.0)](DECISIONS-ARCHIVE.md#2026-07-14--capability-parity-with-zopsmartworkflows-verified-from-live-callers-v140)
- `2026-07-14` — [Fleet-wide audit; reverse the "deploy/CI kept per-repo" call](DECISIONS-ARCHIVE.md#2026-07-14--fleet-wide-audit-reverse-the-deployci-kept-per-repo-call)
- `2026-07-13` — [Add `rotate-signing-keypair` (v1.2.0, with `rotate-worker-signing-secret`)](DECISIONS-ARCHIVE.md#2026-07-13--add-rotate-signing-keypair-v120-with-rotate-worker-signing-secret)
- `2026-07-13` — [Add `rotate-worker-signing-secret` (v1.2.0)](DECISIONS-ARCHIVE.md#2026-07-13--add-rotate-worker-signing-secret-v120)
- `2026-07-10` — [Make the library genuinely public: de-brand, harden, release properly](DECISIONS-ARCHIVE.md#2026-07-10--make-the-library-genuinely-public-de-brand-harden-release-properly)
- `2026-07-10` — [`sync-bundle-key`: never disable a version a live service still reads](DECISIONS-ARCHIVE.md#2026-07-10--sync-bundle-key-never-disable-a-version-a-live-service-still-reads)
- `2026-07-01` — [Create shared cross-org reusable-workflows host](DECISIONS-ARCHIVE.md#2026-07-01--create-shared-cross-org-reusable-workflows-host)

## 2026-12-31 — Removed the unused preconditions action and contract block, the v1-frozen check and the pin-gate scripts (BREAKING, not released)

BREAKING (next release is a major): the released action `actions/preconditions` is removed, with the contract block it read (`scripts/contract_block.py`, `actions/preconditions/contracts.json`, `docs/preconditions.md`, `docs/workflow-contract.md`) and the `catalog.json` keys `contract`, `probe_types`, `contract_checks` and `actions.preconditions`. `key_recipients` and every other catalog key stay. Callers already pinned to a release tag are not affected.

Why: unused (owner yes, 2026-12-31). No workflow ran the action outside its own tests, no workflow carried a contract block (every `contract` was null, `probe_types` empty), and the self-test job was never added to `ci.yml`. The one real user was env-up, which sourced its permission probe: `probe_permissions` now lives in `actions/env-up/lib.sh`, unchanged, with its own tests in `tests/run_env_up_tests.py`. Its held tests went with it, so `tests/held.py` has no open unit; its TODO items and owner questions (PR5-Q1, PR5-Q2) are closed by removal. The rule that a release needing a new permission is a major stays.

Also removed: `scripts/check_v1_frozen.py`, its two make targets and the `v1-alias-frozen` CI job. Evidence: the tag ruleset "release tags are immutable" (id 29344566, active, `refs/tags/v*`) blocks deletion, update and non-fast-forward with no bypass actor, so GitHub already refuses to move or delete `v1`.

Also removed, in its own commit: `scripts/pin_gate_behaviour.sh` and `scripts/pin_gate_extract.py`. They tested the hand-written pin check in consumer repos' `workflow-hygiene.yml`, were run by hand only, and workflow-preflight's lint now does that check.

Bring back: restore from commit `d0ccc6a`, the one before the removal.

## 2026-12-30 — watch-scheduled: one issue per scheduled workflow that failed or never started (not released)

**Decision.** A new reusable workflow, `watch-scheduled`: a repo schedules it, it reads that repo's own Actions API and keeps one issue per scheduled workflow. Not released.

- **What:** an issue for a scheduled workflow that failed, was cancelled, timed out, is stuck, is switched off or never started; closed when a later scheduled run is green.
- **Why:** a red or missing scheduled run reaches nobody, and a notify job inside a run cannot see a run that never started (retro items 3 and 6).
- **Four designs:** a notify job per workflow (cannot see a cancelled run or a missing one), a scheduled watch in the repo (chosen), an event-driven notifier (no event where there is no run), an observer outside the repo (ruled out). Only the chosen one is allowed and sees a run that never started; one caller covers every scheduled workflow, present and future.
- **Consistent with "Do not build consumer monitoring" (2026-08-11):** the watch runs in the caller's repo, with the caller's job token, and reads that one repo.
- **Inline script, no inner `uses:`:** a new inner call would make this a release change (README, "Cutting a release").
- **Four inputs.** Cut on 2026-12-30: `max_age_hours`, watching files without a schedule, `workflows`, `close_when_green`, `remind_hours` and the outputs; the owner asked for scheduled jobs only.
- **Candidates come from the branch's directory,** not the workflows list, which keeps deleted and branch-only files as active.
- **Only scheduled runs are read,** so a hand-started run neither opens nor closes; a green run closes only when it began at or after the problem.
- **Stuck is the oldest waiting run,** not the newest: with a daily schedule the newest is never 24 hours old.
- **Only issues and comments by `github-actions[bot]` count;** anybody can write the marker on a public repo.
- **A failed write makes the run red;** problems alone do not. Each call of the watch step has 60 seconds and the step 8 minutes, so a hanging run fails before the job is cancelled and can still be reported.
- **`pull-requests: read`** is for the merge time of a new file; without it every slow merge gives a false "missed".
- **The default branch name** appears once, in the "it landed on" text, as the spec's text has it.
- **What it cannot see:** first that the watch itself never starts, a known limit; all fourteen points are in `docs/watch-scheduled.md`.
- **No contract block:** none exists in any workflow yet and the catalog gate refuses a first one without a checker.
- **Not proven:** no run on GitHub. That needs a release, then a dry run and one real failed run in a consumer's repo, which also settles the bot's login, PyYAML and the zone database on the runner, and `GITHUB_WORKFLOW_REF`.

## 2026-12-30 — github_environment on promote-image and rollback-service; image_digest on promote-image (not released)

**Decision.** `promote-image` and `rollback-service` take an optional input `github_environment`, with the job line of `deploy-cloud-run`; `promote-image` gets the output `image_digest`. Not released.

- **Why:** a job that calls a shared workflow cannot name an Environment, so the workflow has to. The same setting has now been added in several separate rounds.
- **Default keeps today's behaviour:** empty gives `null`, so no Environment and the same sign-in subject.
- **The name** is the one of 2026-12-17: `environment` already means the label of the Deployment record here.
- **The equal-names refusal is in `promote-image` only:** it has the forward-only reader of deployment records. `rollback-service` reads none, so equal names are not refused there.
- **Rollback to an existing revision** is closed by the same job line: both modes are steps of one job.
- **The concurrency key is unchanged** although it has no service in it: a new key changes who waits for whom for present callers, the two files must keep one identical key, and the Kubernetes workflows have the same question, to be decided together.
- **The digest step is separate and never fails the job:** the retag is already done and the roll must still run. The read is limited to 60 seconds. Present `promote-image` callers therefore see one extra registry read and possibly a warning.
- **A class guard** (test G11) names the four shared workflows that still sign in to Google with no Environment: cloud-run-update, deploy-cluster-keyed, deploy-gke-service, manage-config-secrets.
- **Not proven:** no run in a real Environment exists for either workflow. The sign-in subject form is not verified for repositories created after 2026-07-15.
- **Not done:** printing or requiring the subject, a new concurrency key, the four workflows (each in `TODO.md`).

## 2026-12-29 — distribute-env-secrets: a repository secret as an explicit second target kind

**Decision.** The owner said yes on 2026-12-29 to a second target kind, on condition that the copied key is narrow (it reads one shared library and writes nothing). The consumer has to prove that; the workflow cannot.

- **Environment secrets stay the default** and existing mappings behave identically; cases that pin today's calls and output hold that.
- **`scope: repository` per row, no input switch:** the choice is visible in the reviewed mapping, one file can hold both kinds, and no run-time flag can turn an Environment row into a repository write.
- **`source_value`:** passing an Environment-held secret to a called workflow by name is documented and proven; `toJSON(secrets)` carrying it is neither.
- **Two tokens, and the Environment mint gated on `repos != ''`:** each token holds only its kind's permission on only its kind's repos, and an empty repositories list would ask for the App's whole installation.
- **Public targets are refused:** a repository secret there has no branch rule or reviewer gate, in a repo anyone can fork and propose changes to.
- **No check for an Environment secret of the same name:** it would need the Environments permission on the repository token.
- **Read-back** proves that the name exists and `updated_at` moved, never the value. It retries (5 reads, 3 s apart) because the read may lag the write.
- **`only_repo`** makes a pilot possible. It is a tool, not a control: nothing requires it.
- **Not superseded:** ruling Q2 (2026-10-21) and ensure-turnstile T1/T2 (2026-12-04).
- **Rejected:** an organisation secret limited to selected repos.
- **Release:** the owner's separate decision.

## 2026-12-29 — A register may say who starts a Cloud Run job (cloud_run_job, derived starter), and F6 never strips a marker outside the mode (minor)

**What.** In `accounts: project-owned` a `deploys` entry may be a `cloud_run_job` (`region`, `runs_as`, optional `starter`). The register derives `<job>-invoker`: F6 creates and marks it, F7 writes who may attach it (`roles/iam.serviceAccountUser`) and the one executor role it holds on the Job. F7 never creates the Job (`job-missing` until the project's deploy has), writes nothing for a Job that runs as another account than `<runs_as>-run`, and removes nothing: other lines are `unregistered-binding`. Outside the mode F6 now refuses the whole run when a listed account's live description is marked.

**Why.** Adding a scheduled or queued Job should not need the access-provisioning side. The starter is derived, like the test sign-in account, so a register cannot point the permission at another identity. The refusal: outside the mode the wanted description has no marker, so a routine run planned `update-service-account` and would have undone a hand-over. A refusal and not a skip, so the state is seen.

**Supersedes** docs/repos-register.md section 12.7, "On, for a project that already runs: not supported": it becomes supported through a hand-over by the access side (the text is rewritten in the documentation change of this feature).

**After review.** A register's own starter is refused in `also_deployed_by` and `invokers` (another `-invoker` name is a shared account); a `cloud_run_job` entry is closed to other keys and needs `region`; a missing Job is a `::warning::` in the Report step (the run stays green); the second check also compares the region.

**Not built.** Cloud Tasks queues; a verb that removes a line; a `retired` state for starters (without `starter`, F6 reports the account and F7 its lines, and a person removes them). This kind has not been run against a real project.

## 2026-12-26 — Land Dependabot #296: rotate-external-secret mints with 3.5.0 (patch, v8.8.2)

**Decision.** `actions/rotate-external-secret` moves create-github-app-token from 3.3.0 to 3.5.0, the version every other mint step uses since v8.8.1. Released as v8.8.2 (owner, 2026-12-26). This was the last old pin, and the first one Dependabot offered after it learned to read `actions/*`.

**Proof.** The 3.3.0 to 3.4.0 diff was read on 2026-12-01 and the 3.4.0 to 3.5.0 diff on 2026-12-26 (entries of those dates). No input this action passes changed. The mint step runs only when `client_id` is set.

**CI verdict, run 51891660521 (attempt 1).** Three jobs were red with one cause: the run started at 03:39 UTC and the v8.8.1 tag was cut at 03:44, so the stamp check held a change to released code, by design (README, "Cutting a release"). Attempt 2, after the tag, was green with no code change.

## 2026-12-26 — Land Dependabot #294: auth 3.1.0 closes a debug-log advisory; Dependabot now reads actions/* (RCA, patch)

**Decision.** Take the three bumps of Dependabot #294 and complete them by hand: google-github-actions/auth 3.0.0 to 3.1.0, actions/create-github-app-token 3.4.0 to 3.5.0, golangci/golangci-lint-action 9.3.0 to 10.0.0. The PR alone was red (run 51765348006).

**Symptom.** Two test jobs failed: the mint SHA test and the deploy-split baseline. Separately, `actions/sync-bundle-key/action.yml` still used auth 3.0.0 twice, and the PR did not touch it.

**Root cause.** The two tests pin exact SHAs on purpose, so a person reads the diff before a sign-in action moves. The missed file is a config gap: `directory: /` makes Dependabot read `.github/workflows` and a root `action.yml` only, never `actions/*/action.yml`.

**Why it wasn't caught.** No check compared Dependabot's folders with the composite actions we ship. `TODO.md` already noted one stale pin of this kind (rotate-external-secret, mint 3.3.0) as a single item.

**Fix.** Pins, the two tests and two doc examples moved; `dependabot.yml` now lists `/` and `/actions/*`.

**Prevention.** `test_every_composite_action_folder_is_covered` (tests/run_zizmor_pin_waivers_tests.py), seen red before the config change. The rotate-external-secret pin is left to Dependabot's next run, which now reads it.

**Why now.** auth 3.0.0 and earlier has advisory GHSA-c257-r45h-xgvv (medium, published 2026-12-18): with debug logging on, request headers with bearer tokens and some bodies were written to the log. 3.1.0 is the fixed version.

**Proof of the pins.** Each SHA equals its tag (read from the GitHub API 2026-12-26). golangci-lint-action 10 is a move to ES modules with no input change. create-github-app-token 3.5.0 makes `private-key` optional: with an empty key it tries GitHub's OIDC sign-in, but only where the job has `id-token: write`. No workflow file here that mints an App token asks for that permission; a composite action runs with its caller's permissions.

**CI verdict, same run.** `preflight test suite (macos-latest)` was cancelled after 15 minutes: "The job was not acquired by Runner of type hosted". Runs 51657310887 and 51333661231 had the same cancelled job as their only red one. GitHub capacity, no fix here.

## 2026-12-25 — One Environment per deployer and main_only: built (minor, v8.8.0)

The code for the spec entry of 2026-12-24 below. Not released yet.

- **What.** The register keys, F5 (`prune`, `environments_register_path`), F9 (`main_only`, `report_only`, `writers`), env-up's V6 for deployers with its count line, and `require_environment_subject` on deploy-cloud-run. A register that sets none of the keys gets the plan it got before.
- **One case table.** `tests/fixtures-main-only/cases.json` (14 cases) drives the shared function, F5, F9 and V6, so the readers cannot drift apart unseen.
- **Settled while building.** The planner's flag is `--environments-register`. Around a removal, a wanted line that carries an IAM condition does not count as present. F9's state holds only the writers who can push. In a `report_only` run F9 counts the listed Environments only. V6 validates the deploy register only when it holds an `environment` key: a register without one is counted, not judged.
- **Found by the review before release.** (1) Environment names were compared with letter case, and GitHub ignores it (its documentation; not measured here). With `prod` as `main_only` and `Prod` with a tag rule beside it, a tag could sign in while env-up was green. F9's validator now refuses such a pair, in every register, so F5 and V6 answer `no-rule`. (2) The list of writes in F5's apply step was built inside `< <(...)`, where a failure is lost: the step would write nothing and pass. It is built before the loop now. The other apply steps with that shape are a `TODO.md` item.
- **Release order.** env-up hands its inner F5 call an input that v8.7.0 does not know, so the inner pins and `WORKFLOW_SOURCE_SHA` must move in the release itself.
- **Not measured.** The App permission for the two `writers` reads, and the verdict's read of a deployer's policy. Both fail closed.

## 2026-12-25 — env-up's verdict could skip the rest of its list after a read (RCA, patch)

**Symptom.** None seen in a run. Found in review of the new deployer check: with two deployers and a CLI that reads its stdin, the verdict printed "1 deployer(s): 1 limited" and passed.

**Root cause.** The checks loop over a list on their stdin, and `probe` and `probe_sa` in `actions/env-up/lib.sh` started `gcloud` and `gh` with that same stdin. A CLI that reads it takes the remaining rows, and the loop ends early with success. The released loop over test sign-in pairs has the same shape. Whether the real CLIs read it on these calls was not measured.

**Why it wasn't caught.** The stub of the tests never read its stdin.

**Fix.** Both helpers run the command with `</dev/null`.

**Prevention.** `v6_a_read_never_eats_the_list` in `tests/run_env_up_tests.py`: the stub reads its stdin, for `gcloud` and for `gh`. Red before the fix, both cases.

## 2026-12-25 — CI version checks read the output before grep -q (RCA, exit 141)

**Symptom.** Run 51643064134 on `main`, after a change to documents only: the job `roll-k8s-workload live (kind)` failed in 4 seconds, in the step `install pinned kubectl`, with exit 141. `all green` was red.

**Root cause.** `kubectl version --client | grep -q "v..."`. `grep -q` stops reading at the first match. When the tool is still printing its next line it gets SIGPIPE, and `pipefail` turns that into exit 141. Pure timing: the 24 runs before it did not hit it.

**Why it wasn't caught.** The download and its checksum were fine, and the line passes almost always. No check looked for the shape.

**Fix.** All 9 version checks of `ci.yml` read the whole output first: `grep -q ... <<<"$(tool version)"`. Redirecting `grep` to `/dev/null` is no fix: GNU grep then stops early too.

**Prevention.** `test_no_version_check_pipes_the_tool_into_grep_q` in `tests/run_ci_make_tests.py`, red before the fix. It also fails when it finds fewer than 9 such checks. Not covered: `dig +short ... | head -1` in `actions/` has the same shape and is a `TODO.md` item.

## 2026-12-24 — A deployer signs in only from one Environment, and main_only (spec, documents only)

Documents only: no code, no test, no schema, no release. The pages mark all of it "added in v8.8.0 (not released yet)". The spec is `docs/repos-register.md` §14, with its parts on the F5, F9, env-up and deploy-cloud-run pages. It is written so that the builders can write failing tests from it.

- **What.** A register may set `environment` under `defaults` or on a `cloud_run` entry, with or without `accounts: project-owned`. F5 then wants one subject line (one repo, one GitHub Environment) on `<d>-deployer` instead of the whole-repo line. The old line is removed only by a run with the new input `prune: true`. An Environment's entry may carry `main_only: true`: its rule may then hold the default branch only. A repo may carry `writers`, in the mode only.
- **Why.** The owner ruled on 2026-12-23 that no account signs in from every branch, and that a project outside the mode does not wait for the mode to limit its deployers. On 2026-12-24 the owner chose one register key, read by F9, F5 and the verdict, as the way a check knows that an Environment reaches production. A tag rule on such an Environment lets every writer who can push a tag sign in.
- **Superseded, narrowly: "F5 never removes a binding"** (the F5 page, and the header of `scripts/repos_wif_plan.py`). The entry of 2026-12-22 (test sign-in accounts) made the first exception. This is the second: a paired deployer's whole-repo line or old subject line, only with `prune: true`, only in `enforce`, and only when the wanted line was live in the state that run read. The old rule's reason, that a reported line is safer than a removed one, still holds for every other line, so every other line is still only reported.
- **Kept: one writer per service-account policy** (ruling 21, archive, 2026-10-20). F5 stays the only writer of a deployer's policy; nothing else is given a write there.
- **Reused.** The name `prune` and "env-up never prunes" from F8. "Move every caller in one change" from the test sign-in steps. The release rule of 2026-12-12: the code lands as one release pull request, because env-up's inner F5 call gains an input.
- **Names fixed here; they were proposals in the design.** The eighth outcome of the Environment check is `tag-rule` (it also covers a second branch). The shared function is `repos_derive.main_only_breaks(reg, repo, rule)`.
- **Also fixed here, where the design gave no name or text.** Rule ids E1 to E4, and rule 20 for the shape of `writers`. The details of the plan entry `environment-not-listed` and the step `Fail on an Environment that is not listed`. The fields of the `deployers` map. The fields of `tests/fixtures-main-only/cases.json` and its twelve cases. The refusal texts of F9's validator, of F5's apply step, of the verdict and of deploy-cloud-run. The item form of `writers` (rule 20), the two writer verbs, and the texts and summary lines of F9's `report_only` run.
- **Settled here, where the design was silent.** (1) `tag-rule` is judged before `no-rule`: once F9's validator refuses a rule that breaks `main_only`, the other order would hide every such entry as `no-rule`. (2) In the verdict's count line D is the sum of its parts, L + P + A + O + U; a service with no key and no link is not a deployer this check looks at. (3) `main_only` is a boolean and `false` equals no key; any other type is refused, so a quoted "true" cannot pass for protection. (4) `marked` in the `deployers` map is `null` without the mode. (5) A condition found without the mode is recorded as `conditional: true` on the account's state entry, and the key is left out when there is none, so an unconditioned state file does not change. (6) A subject that cannot be read is a warning unless `require_environment_subject` is set, so no existing deploy can start failing on it. Each is cheap to change before the first test is written, and not after. (7) In the mode, `links.<account>.members` holds the wanted line of an account of the `deployers` map; without that, today's check of every planned link would refuse the subject add. (8) F5's summary lists the `deployers` map, because the proof of the subject compares a deploy's printed subject with it. (9) In `report_only: <D> difference(s), <X> extra`, X keeps its meaning, every extra line, so a register with no key prints the numbers it printed before; without the mode only an extra line on an account of the map makes the run fail. (10) A narrower Environment rule also fails F9's `report_only` run, as any `drift` fails that of F5 to F8; the count of widened ones is printed beside it. (11) The case table gains `expect.f9_live` for its two live cases, so F9's reading run is driven by the same table.
- **Corrected against the code.** The verdict reads an Environment's live rule only for a pair of the calling repo (`actions/env-up/verdict.sh`, `check_caller_environment`). For any other repository it has no token and reads the register. So "the verdict fails on a live tag rule" holds for the calling repo only, and the pages say so. For another repository F9 in `enforce` removes an unlisted pattern in the same env-up run.
- **Checked in source at 43639ee.** `derive()` is empty without the mode. Rule 2 reads its keys on `deploys` entries only, and the function returns right after it for a register without the mode. Rule 16 loops over testers only. `--owned` prints `{}` without the mode. The apply step checks only the name of a deployer for an add, and refuses every removal that is not a marked tester's. The fetch step keeps role and members and drops conditions. F9's workflow has no `report_only` input. `validate_repo` takes the repo only and reads no default branch; `repos_plan.effective(reg, repo, "default_branch") or "main"` is already used by the repo-creation planner. The verdict job and the F5 job sign in with the same `service_account` input. `main_only` has no match in the tree.
- **Not verified, and the pages say so.** The form of a repository's token subject (the proof is one deploy per repo). That the verdict's identity may read a deployer's policy (it is F5's identity; not measured from that job). That a tag push runs the tagged commit's workflow file (GitHub's description; not tested here). That a register with the mode key and no `deploys` passes rules 1 to 19 (it follows from the rules; no test shows it). What the access side does with a config that later declares a `<d>-deployer` itself.
- **F9 gets `report_only`, and `writers` is compared with GitHub (answered on 2026-12-24).** The approved plan names two controls for a root repo, the list of its writers and a run that reads, so it was never open whether they are built. `repos-environments.yml` gains `report_only` (boolean, default `false`): it reads the live rules, writes nothing, mints no write token and fails on any difference; a difference that lets a ref in is marked `widened`, and a live tag or second branch on a `main_only` Environment is one of them. In the same run each repo that carries `writers` is compared with its direct collaborators and teams that hold push or more: `unlisted-writer` and `listed-writer-missing` each fail the run. An item is a login, or `<org>/<team-slug>` for a team. Organisation owners and the organisation's base permission are not compared: an owner cannot be removed from one repo and the run has no right to list owners. A repo with no key is not compared, and the summary says so in a line of its own. A refused or partial read fails with its own text and is never a pass. **No schedule comes with it:** the documented weekly caller gets no F9 job, because that puts the App key into a scheduled run; a project adds the job itself. So the named limit reads: a `main_only` Environment that no deployer or tester pair uses is read by no scheduled run unless the project schedules F9 with `report_only`. Not verified: that `metadata: read` plus `administration: read` are enough for the two reads, and what `affiliation=direct` leaves out (GitHub's API description, not measured).
- **One signature for two builders.** `repos_env_plan.validate_repo(repo, errors, reg=None)`. The change that adds `environment_fact` adds the parameter, with no change of behaviour, so the one present caller (`scripts/repos_env_plan.py:138`) keeps working; the F9 change then uses it for `main_only`. `None` reads as a register with no `defaults`.
- **Rejected.** An Environment per `deploys` entry: two region entries would give one account two subjects. A separate validator for the new keys: one missed call plans from a bad name. Validating the whole Environment register in F5: another repo's mistake would stop it. Trusting the workflow file for the subject: it shows what the job names, not what Google sees. A copy of the `main_only` rule in each reader: three copies drift, so one function and one case table drive all of them, and each test asserts how many cases it examined.
- **Narrowed after review: F5 touches only lines of the pair's own repo.** This departs from the approved plan, whose section 9.3 has the prune cover this pool's other subject lines on that account; tell the owner at the merge, with the weekly-job point below. The design let a prune remove any subject line of the pool on a paired account. A prune meant for one service could then remove, on another account, the only sign-in line of another repository. Now F5 adds, reports and removes only the pair's own whole-repo line and its own subject lines (`.../subject/repo:<org>/<repo>:`). A sign-in line of another repo is never removed, is an extra line on a keyed account, and never puts an account with no key into the `deployers` map. An account with no key is in the map only when it holds a subject line of its own repo, which is the way back; §14.11 names that as the one case in which a register with no key sees a change. Two costs. A line F5 does not take for the repo's own (another repo's, the whole pool's, or the repo's own in the id form) needs a person: the pages say who removes it, and that the id-form line may be the repo's only working sign-in. And after a repository is renamed, the lines of the old name are another repo's lines to F5: they stay until a person removes them. The apply step checks `own_prefix` against the prefix it builds itself from the map's `repo`, and reads the policy once more after the last removal, so a run that leaves an account with no sign-in line is red.
- **Other workflows that sign in as the deployer.** Examined on 2026-12-24: 53 workflow files, 29 sign in to Google, 6 have no job Environment. Five of those sign in without a key, as a deployer does (`rollback-service`, `promote-image`, `cloud-run-update`, `manage-config-secrets`, `deploy-gke-service`); `deploy-cluster-keyed` uses a stored key. A project finds every workflow, its own included, that signs in as the deployer; one that cannot run in the Environment means no key for that service yet; and the proof before the prune is one green run of each of them, not only of the deploy. None of these workflows is changed here.
- **No opt-out value.** A project in which one service cannot move sets the key per entry and not in `defaults`. `null` stays refused.
- **The verdict judges the register's entry for every pair**, the calling repo included, and reads the live rule for the calling repo in addition. The case table has a row for "the entry breaks the key, the live rule is clean".
- **The count line gained a word.** It is now `L limited, P waiting for the prune, A with another sign-in line, O open, U key without a link, T with a tag rule`. "Limited" speaks of this pool and the sign-in role only, and the page says so. A line that no prune removes is under A, so P reaches 0 after the prune. The line also goes to the job summary, as the approved plan says of the count.
- **A departure from the approved plan that waits for the owner.** The plan says F9's reading run joins the weekly caller. This spec builds the input and adds no job to the documented weekly caller, because the later build order leaves the schedule, and with it the App key in a scheduled run, to the owner. Until the owner decides, nothing reads Environment rules or `writers` on a schedule unless a project adds the job itself. Tell the owner at the merge.
- **Two prune runs at once are a named limit, not guarded.** The F5 workflow has no concurrency group (0 matches); adding one is left to the code change, and the pages tell a person to start one run and wait.
- **The steps changed order.** The Environment is listed, with its rule, before any job names it: a job that names a missing Environment makes GitHub create it with no rule.
- **Semver.** Minor when it is built: every key and input is optional, and nothing is removed without `prune: true`. A register that sets no key gets the same plan, byte for byte, unless a deployer already holds a subject line of its own repo (§14.11 names that exception).

## 2026-12-24 — env-up B7 compares the inputs with the sign-in provider path instead of asking Google for the pool (RCA, patch)

- **Symptom.** Every env-up run warned `CANNOT-VERIFY pool` at B7 and then printed `ok   B7`. A caller whose `pool` input named the wrong pool would sign in through the right one, pass the doctor, and F5 would write the sign-in lines for the wrong pool.
- **Root cause.** B7 asked Google to describe the pool named by the input. Every pool permission is hard-denied to every role, so the answer was always `PERMISSION_DENIED`, which B7 turned into a warning. The pool name and the sign-in provider path are two inputs, and nothing compared them.
- **Why it was not caught.** The test "9 B7" expected the denial to warn and exit 0, so the permanent state counted as a pass. The stubbed pool answered for any name, and no case gave the two inputs different values.
- **Fix.** B7 makes no call to Google. The provider path must be `projects/<number>/locations/global/workloadIdentityPools/<pool>/providers/<provider>`, and its number and pool must equal `project_number` and `pool`; else the run stops and names both values. The `doctor-gcp` step now gets `workload_identity_provider` through `env:`. Owner's answer N4, B2 (2026-12-23).
- **Prevention.** Tests for a wrong pool name, a wrong project number, a path of another shape, a matching path with no pool call, and the step's `env:`.
- **Rejected.** Keeping the warning, dropping the check (nothing would catch the wrong name), and allowing a pool read as an exemption from the hard deny. No role gets a new permission.
- **Semver.** Patch: no input changes. A caller whose two inputs disagree with the provider path now stops where it passed before.

## 2026-12-23 — release-publish can start the deploy on main itself, and a re-run may finish it (dispatch mode, minor)

Plan: `plans/2026-12-23-release-publish-starts-deploy.md`. Built for the coming minor release. No release is cut by this entry.

- **Why.** The owner decided (answer N10 of `plans/2026-12-22-service-accounts.md`) that a production Environment allows `main` only. A run started by `release: published` is on the tag ref, so such an Environment would refuse it after the Release is already public.
- **What.** A per-service opt-in, the object form of `deploy_workflow` with `start: dispatch`. `release-publish` publishes, starts the deploy on the base branch and follows exactly the run it started. The deploy run calls two new pieces of this repo: `actions/release-source` (the tag is the commit it was started for, on `main`, before any sign-in) and `release-live-check.yml` (the image was built from that commit; the serving revision runs it). Images built by `deploy-cloud-run` get the label `org.opencontainers.image.revision`. Release mode, the string form, is unchanged.
- **The second input.** N10 names the tag as the input; the call carries the tag and the commit, so the run is bound to the manifest's commit, not only to a tag name.
- **A warning, not a refusal.** A service in the string form whose deploy workflow no longer starts on the release event gets a plan-stage warning (Q2W). Refusing would be a new refusal for a caller who changed nothing, which is a major here.
- **Supersedes** the write allowlist of exactly three calls, from [the 2026-10-13 `release-flow` entry](DECISIONS-ARCHIVE.md#2026-10-13--release-flow-the-proven-multi-repo-release-flow-shared--cli-action-four-workflows-publish-in-per-service-slots): a fourth, the dispatch, bound to the slot's repo, file and branch and to an exact body. Its reason still holds: no tag, no ref, no delete, and H9 (the root never dispatches a dry run) still holds because the body carries only `tag` and `commit`.
- **Narrows** "a re-run never publishes" (the re-run refusal of the same 2026-10-13 entry): it still never sends the publish, but in dispatch mode it may start the deploy of a public Release that has no run. The publish is no longer the start, so a gap between the two needs a way out.
- **Cut from the design.** A second look for another deploy after the deploy run: with the triggers read from the right copies it could only fire on a misreading, and its reads could pass the shared deadline.
- **Rejected.** Dispatch before publish (a deployed version could stay a draft, and `not published` would stop meaning that nothing happened). A documented snippet instead of the shared action (copies drift, a wrong copy fails open, its refusals cannot be tested). One live check after the deploy only (a wrong image would be found after production changed). Reading the latest ready revision (passes with the old commit live after a rollback that pins traffic). A proof through the Deployments list (needs a new permission, so a major, and it is the workflow's own claim). `promote-image` and `rollback-service` for the label and the rollback (neither can run in an Environment).
- **Owner decisions, 2026-12-23.** The build is approved. When an old release's image is no longer in the registry, the owner chose stop over build it again: `deploy-cloud-run` gets the optional input `require_existing_image`, default off, because an old version name on a new, untested build in an incident would go unnoticed. The cost: going back further than the kept releases takes a revert and a release. Still open, and not needed for the first service that moves: what a release gate may sign in with once the account is narrowed, and whether services report their commit at the health URL. Releasing needs the owner's separate word.
- **Two trials, run 2026-12-23 on the build branch, both passed.** A dispatch with `return_run_details` answered HTTP 200 with `workflow_run_id` (a person's token; GitHub also sent `Deprecation` and `Sunset: 2028-03-10` headers for API version 2022-11-28). "Re-run failed jobs" re-ran the failed and the cancelled job, could download the artifact of attempt 1, and the default jobs list of attempt 2 still held the jobs that were not run again, so no `filter=all`. Not covered: a start with an App installation token.
- **Limits.** Only `image` services on Cloud Run can move. A writer of a service repo who changes its deploy workflow on `main` on purpose can get past the checks. Nothing here is proven against a live service.
- **After the reviews.** The plan check also refuses a deploy file that would skip every release job, give a run title the publish cannot match, sign in although `release-source` refused, or deploy a second time through a chain of calls: each would have shown only after the Release was public. One change reaches release mode: a connection cut in the middle of an answer is now a network error that is tried again, where it was a traceback.
- **For the release notes.** New images carry the revision label, and it wins over a `LABEL` of the same name in a consumer's own Dockerfile (Docker's rule, not tried here).
- **Semver.** Minor: no new required input, no changed default, no new permission.

## 2026-12-22 — The alerts, dashboard, metrics and backup workflows get the optional environment input (minor)

- **What.** `service-alerts` (job `alerts`), `validate-alerts` (job `validate`), `bootstrap-dashboards` (job `apply`), `verify-metrics-arrival` (job `verify`) and `neon-backup` (job `backup`) get the optional input `environment` (string, not required, default `''`), with the same description and the same job-level `environment: ${{ inputs.environment != '' && inputs.environment || null }}` as the cleanup workflows. Each is that workflow's only job, and it signs in to Google. Each docs page gains a "Running in an environment" section. `tests/run_cleanup_environment_tests.py` now checks nine workflows; it keeps its name.
- **Why.** A job that calls a reusable workflow cannot set its own GitHub Environment, so a caller could not make the account these workflows use trust only an Environment limited to `main`.
- **Default keeps today's behaviour.** Empty means `null`, so the job has no Environment. No step changed.
- **Limits, stated in the docs.** `service-alerts` signs in under `dry_run` too, so a pull request run cannot use a main-only Environment. In `validate-alerts` the Environment belongs to the job: it applies to the offline lint as well (empty `gcp_project`), so a pull request lint passes no `environment`. `neon-backup` declares no `workflow_call` secret (the password comes from Secret Manager), so no GitHub secret is involved.
- **Semver.** Additive input, minor release.

## 2026-12-22 — Test sign-in accounts: a standard kind in the register (phase 1, minor)

Plan: `plans/2026-12-22-service-accounts.md`, phase 1 only. The owner approved phase 1 on 2026-12-22. No release is cut by this entry. This branch builds it: the register key and its rules, the account in F6, the sign-in line in F5, the reader line in F8 and the check V6 in env-up, each with step tests. Nothing is proven live. A review before the PR tightened V6: it refuses a branch or tag rule made only of `*`, `?` and `/`, a policy entry or a list it cannot judge in full, and a register of another org; and F5 treats a removal whose line is already gone as done.

- **A standard kind, not a hand-made account.** A consumer's test job needs to read one service's `<d>-env`. A hand-listed account could be created but neither linked (F5 links only own deployers) nor granted read (F8 owns the whole secret policy) without a second writer. So one register key, `test_signin: {repo, environment}`, derives `<d>-tester`; its name, description, sign-in and single grant are fixed, and one writer per policy still holds.
- **One repository plus one Environment.** The repository is named because a consumer's test workflow runs outside the service's repository. Google checks the sign-in subject, which holds repository and Environment. It does not check the branch: GitHub does, through the Environment's rule. So the Environment must exist with a rule before a job names it.
- **Why `retire: true` exists.** Removing the key would leave the sign-in and the reader line in place: F5 would not look and F8 removes nothing without `prune`. A marked line in the register is what lets both remove exactly the tester's own lines.
- **The env-up verdict makes the Environment check, not the doctor.** The doctor runs before F9, so on a new project the Environment does not exist yet, and a job that names a missing one would create it with no rule.
- **Minor release.** A new optional key; a register without it plans the same as before. No new permission. An older pin ignores the key in silence, so retire the tester before pinning back.

## 2026-12-19 — bootstrap-pubsub: a dead-letter subscription was refused because the run's own account may not publish to the dead-letter topic (RCA, minor)

- **Symptom.** A consumer ran the workflow with the documented 12-permission role and a manifest with a `dead_letter`. Topics and grants were written, then Google refused the subscription: "Principal initiating the request does not have pubsub.topics.publish permission on the requested dead letter topic". The run stopped half way.
- **Root cause.** Google requires the principal that sets a subscription's dead-letter topic to hold `pubsub.topics.publish` on it (its pages "Dead-letter topics" and "Access control", read 2026-12-19). The workflow gave that right to Google's agent only; its own account had it nowhere.
- **Why it wasn't caught.** The page listed "the 12 permissions are enough, the dead-letter setting included" as unproven and left the proof to the first real run, which was a consumer's. The fake gcloud took a dead-letter topic from any caller, so every test agreed with the bug. The pre-check tests project-level permissions and cannot see a topic-level need.
- **Fix.** One more line in the closed list: publisher on a dead-letter topic to the run's own account (the `service_account`, as given), written before the subscriptions, checked by `check_plan` against the manifest's own dead-letter topics. A refused dead-letter subscription write is sent again on Google's own sentence (both fragments `pubsub.topics.publish` and `dead letter topic`), 7 tries 20 s apart in the whole run. A login that is not an account address gets a notice, no grant and no stop. Job limit 65. Release label: minor.
- **Found in review, same change.** The hand fix (`add-iam-policy-binding`) is printed only when the refused grant is the calling account's own dead-letter grant and Google answers 403; a 409, 401, 5xx or no answer says to re-run, and the account being declared under `publishers` does not hide it. The final refusal says the 7 tries are the total in the run. A second account running the workflow on one project sees the first one's grant as "not in the manifest": on a dead-letter topic the warning now says it may be another account that runs this workflow, and the page gives the example. What is planned, granted and counted did not change.
- **Prevention.** The fake gcloud enforces Google's rule in every scenario and prints the sentence of the real run; `GOOGLE_RULES` marks each imitated rule and text as seen or assumed. A parity check ties the page's permission list and grants table to the code. Eleven in-suite mutants (A to K) each have a scenario that must fail with the mutant.

Choices and the reason for each:
- **No permission probe.** Google's reference calls `testIamPermissions` "not for authorization checking" and says it "may fail open"; the retry of the write itself is the only honest test, and it decides nothing before the write.
- **The own grant stays after the run: built this way on our recommendation, awaiting the owner's confirmation before merge.** The workflow never removes a grant (it warns and keeps), removing it would be its first removal, and the account holds `setIamPolicy` and could take the role back anyway.
- **Not a 13th project permission.** That would let the account publish to every topic, would reverse the written choice that publish is absent, and a newly needed permission is a major release. The own grant reaches only the manifest's dead-letter topics and needs nothing new.
- **Minor release.** No new permission and no new precondition, but an unchanged, converged caller gets a new policy write that can be refused (precedent: v2.7.0, DECISIONS-ARCHIVE.md). No release is cut by this entry.
- **7 tries, not the 22 of the account wait.** That wait is for a new account; this one is for a grant on an account that exists, and 7 more minutes do not fit a one-hour token (sum on the page: step 3,544 s). Job limit 60 to 65.
- **Still assumed.** The wording of a refused update, whether an attempts-only update needs publish, how long a topic grant takes, the token's life; the page lists each with what the run does if the guess is wrong. One sample so far: on 2026-12-19 a consumer with the publish grant declared by hand created its dead-letter subscription in the same run as the new grant, with no wait.
- **The red CI run of the test-first commit** (tests 33 to 42 failing, 43 to 45 passing) was red by design and is made green by the workflow commit.

Verdicts on other runs, no fix needed:
- CI runs 50106913577, 50075252861, 50072912349, 50069658455 and 50066784852 (all 2026-12-17): only `preflight test suite (macos-latest)` was cancelled, after 15 minutes with no steps. All five carry the annotation "The job was not acquired by Runner of type hosted even after multiple attempts" (read 2026-12-19): GitHub had no free macOS runner, the same shape as run 50056131441. Every CI run since 2026-12-18 06:21 UTC was green on 2026-12-19.

Proofs from real runs, **as reported by the consumer's session, not verified by us** (2026-12-19):
- v8.4.2, first real deploy (run 50409231207): an API and an event worker in one run, both deployments with a success status. The dead-letter subscription was created in the same run as a new publish grant declared by hand, with no wait.
- v8.4.1 App mode: dry run 50327802088, real run 50327965051 (the variable write works), sync run 50328031314. The login key pair on v8.3.0: run 50328436529.
- v8.4.0 `github_environment` on the Worker deploy: dry run 50299398613, real run 50299657957.
- v8.4.0 `github_environment` on the Pages deploy: run 50409565088, the deploy job is green. The run is red only in the consumer's own check job (Playwright on `ubuntu-latest`, which is 26.04; they pin `ubuntu-24.04`).
- Learned (run 50328753822): Cloudflare refuses Python's default `urllib` User-Agent with error 1010, so a check against a proxied address must send its own name. One consumer so far.

## 2026-12-18 — A deployment status description over 140 characters was refused, and the step still said it recorded the deployment (RCA, patch)

- **Symptom.** A consumer deployed an image by digest. The `Record GitHub Deployment` step created the Deployment and printed `recorded GitHub Deployment #N`, but the Deployment had no status at all. The forward-only guard reads the newest Deployment whose status is `success`, so it did not see that deploy and compared with an older one, or with nothing.
- **Root cause.** `deploy-cloud-run`, `deploy-gke-service`, `promote-image` and `rollback-service` posted the status with `description="deploy ${IMAGE}"` (`promote …`, or `$DESC` with the rollback reason). GitHub limits a status description to 140 characters; a digest reference made it 141 and the API refused. The call ended in `>/dev/null 2>&1 || echo "::warning::… status update failed."`, so the reason was thrown away, and the `recorded` notice printed on the next line whatever happened. The Deployment's own description accepted the same 141 characters.
- **Why it wasn't caught.** No test ran the step body: the suites check the step's place, its `if:` and its permissions, never what the body sends. No stub `gh` refused a long description the way GitHub does. The generic warning gave an operator nothing to act on, and the notice after it read as success.
- **Fix.** The four steps cut only the status description, to at most 140 characters (`jq` slices to 140 characters, then drops whole characters while the text is over 140 bytes, so it is valid text in any locale). The Deployment keeps the full description. When the status call fails, the warning carries the API's answer on one line (newlines and carriage returns replaced, `::` neutralised, shortened to 300, the token masked), and the `recorded` notice is not printed. The step still exits 0: the deploy already happened.
- **Prevention.** `tests/run_deployment_status_tests.py` (100 cases, in `make step-bodies`) runs the real step body of each of the four workflows against a stub `gh` that refuses over 140 characters: 141, 140 and 139 characters, multibyte text, a refused status, an answer that injects `::error::` or echoes the token. `run_deploy_split_tests.py` pinned the old body by hash, so it now skips that one step's body check and points here. Cutting to 140 bytes is stricter than the 140 characters GitHub documents; it was chosen so the result is valid whichever unit GitHub counts.
- **Not verified.** The fix has not run against the real GitHub API. The limit fits what was seen: the refused text was exactly 141 characters and that Deployment has zero statuses; the API's own answer was thrown away, so it was never read. Whether GitHub counts characters or bytes is not confirmed. Deployments recorded earlier without a status stay invisible to the guard until the next successful deploy to that environment posts one (the guard takes the first `success` state and skips a Deployment with no status, `deploy-cloud-run.yml` forward-only step); nothing here repairs them. Other length-limited fields found, not changed: the `--description` of service accounts in `repos-service-accounts.yml` and the repository `description` in `repos-create.yml`.

## 2026-12-18 — rotate-external-secret App mode asked for a permission GitHub does not have (RCA, patch, v8.4.1)

- **Symptom.** A consumer's first run in App mode (a dry run, pinned to v8.2.0) stopped at `Mint App token` with 422 "The permissions requested are not granted to this installation", although its App holds every permission the docs ask for. The log also warned `Unexpected input(s) 'permission-variables'`.
- **Root cause.** `actions/rotate-external-secret/action.yml` passed `permission-variables: write`. `create-github-app-token` turns every `permission-*` input into a permission of that name (`lib/get-permissions-from-inputs.js`, the same at both pins we use), so it asked for `variables`. GitHub's name is `actions_variables`. App mode of this action could not work in any release since v5.2.0 (bdb454a, 2026-10-26). Token mode mints nothing and was not affected.
- **Why it wasn't caught.** `tests/run_rotate_external_tests.py` asserted the wrong name, so the test agreed with the bug. No test compared a name with the real list, the runner only warns, and App mode had never run against GitHub. `repos-variables` and `ensure-turnstile` already used the right name.
- **Fix.** `permission-actions-variables: write`. The access is the one the docs already state (Variables: write). The runner still warns, because the action does not declare this input but does forward it; that warning is expected.
- **Prevention.** `tests/run_auth_mode_tests.py` checks every mint in every workflow and composite action (21 and 1 today): each `permission-*` name must be one the mint action declares, or `actions-variables`, the one real permission it forwards without declaring. "Declared names only" was rejected: it would refuse the correct name. The declared list is a copy, so a new permission means adding it there.
- **Proven 2026-12-18.** A consumer's dry run on v8.4.1 minted the token and read the state. Its first try failed for another reason: the App was not installed on one of the two repos. The variable write is still to be proven by a real run.

## 2026-12-17 — cleanup-secret-versions and retire-gar-packages get the optional environment input (v8.3.0)

- **What.** `cleanup-secret-versions` (job `cleanup`) and `retire-gar-packages` (job `retire`) get the optional input `environment` (string, not required, default `''`) that `cleanup-gar-images` and `cleanup-cloud-run-revisions` have had since v6.3.0. The job sets `environment: ${{ inputs.environment != '' && inputs.environment || null }}`, copied from the siblings. Both docs gain the input row and a "Running in an environment" section. `tests/run_cleanup_environment_tests.py` (in `step-bodies`) checks all four workflows: the input, its type and default, and the exact expression on every job that logs in to GCP.
- **Why.** A job that calls a reusable workflow cannot set its own GitHub Environment, so a caller cannot make its cleanup service account trust only an Environment limited to `main`; the trust had to cover every branch of the repo. With the input, the called job joins the Environment and the OIDC subject becomes the Environment subject. The four cleanup workflows now behave alike.
- **Default keeps today's behaviour.** Empty means `null`, so the job has no Environment and existing callers see no change: same subject, same run. No other step changed.
- **Docs say.** The Environment and its deployment-branch rule must exist before a job names it, because GitHub creates a missing Environment on first use with no rule, which would accept every branch.
- **Ships in v8.3.0.** Additive input, minor release.

## 2026-12-17 — The config-manifest artifact is named per target and overwrites (v8.3.0)

- **What.** `deploy-cloud-run` and `cloud-run-update` upload the config manifest as `config-manifest-<kind>-<gcp_project>-<gcp_region>-<service>` (`<kind>` is `deploy` or `update`) and set `overwrite: true`. The file inside stays `config-manifest.json`. No input is added or changed. Docs: `docs/deploy-cloud-run.md` (Manifest), `docs/cloud-run-update.md`, `docs/runtime-config.md`.
- **Symptom.** A consumer planning such a run reported that one caller run calling these workflows twice (two services, or an update plus a deploy) goes red on the second upload step, after the service is already live, and the caller's later jobs are skipped. Found by reading the workflows, not seen in a run; not reproduced by us.
- **Root cause.** Both workflows uploaded under the fixed name `config-manifest`, without `overwrite`. An artifact name is unique within one workflow run. At the pinned `actions/upload-artifact` (cf430e0, v7.0.2) the README says "If false, the action will fail if an artifact for the given name already exists", and the bundled toolkit fails when the backend's CreateArtifact is not ok.
- **Why it wasn't caught.** Every test ran one workflow call per run. `tests/run_cloud_run_update_env_tests.py` even pinned the fixed name as correct. Nothing modelled a caller that calls the workflow twice, and the name was never looked at as a shared resource across calls.
- **Fix.** The name carries the kind and the target, so two services, two regions, two projects, and an update plus a deploy of one service all differ. `overwrite: true` makes the same target twice in one run, or "Re-run failed jobs", replace the artifact instead of failing: the last upload wins (stated in the docs). The action deletes an existing artifact of that name first and does not fail when none exists (`src/upload/upload-artifact.ts` line 68, `deleteArtifactIfExists`); that delete uses the runner's own artifact token, not `GITHUB_TOKEN`, so no permission is added. The action rejects only `" : < > | * ? \ /` and CR/LF in a name and sets no length limit in its source; GCP project, region and service names contain none of those.
- **Prevention.** New test `tests/run_manifest_artifact_name_tests.py` (28 cases, in `make step-bodies`): it renders the name from the workflow's own expression and asserts that 16 targets (kind x 2 projects x 2 regions x 2 services) each get a distinct name, that `overwrite: true` is set in both, and that the name has no refused character. It also pins each upload step in full (exactly one upload-artifact step in the job, its `if:`, the exact `with` keys and values, and the same SHA-pinned action in both workflows); five mutations of `cloud-run-update.yml` (`archive: false`, a second upload step, `if: false`, another action SHA, no `retention-days`) passed the earlier 21-case test and fail this one. `tests/run_cloud_run_update_env_tests.py` now expects the `config-manifest-update-` prefix; `tests/run_deploy_split_tests.py` compares the upload step's `with:` to its v8.1.0 baseline except for `name` and `overwrite`.
- **Why the concurrency key matters here.** `overwrite: true` deletes the old artifact and then creates the new one, which is not atomic (actions/upload-artifact issue 506), so parallel uploads of one name could still clash. The project-plus-service concurrency key of both workflows keeps calls for one target in sequence, so the same name is never uploaded in parallel. The key leaves out the region, so one service in two regions also shares a queue (one running, one waiting; a third call cancels the waiting one); the docs say so and the keys are unchanged. Issue 506 was read by the independent reviewer of this change.
- **Readers of the artifact.** The local clones of three consumer projects were searched: none downloads or reads the artifact by name. A reader outside them (a script or workflow that downloads `config-manifest`) needs the new name. This is a rename of an output, called out in the v8.3.0 release note.
- **Not verified.** The failure itself was not reproduced here and the new behaviour was not run on a real runner (no GitHub run); the claims about the action are from its source at the pinned commit. A legacy domain-scoped project id such as `example.com:project` contains a colon, which the action refuses in a name; none of the consumer projects we know of has one, and a caller outside them that does would see the upload step fail.

## 2026-12-17 — Docker Hub fallback for the Buildx setup of the three deploy workflows (v8.3.0, on by default)

- **What.** `deploy-cloud-run`, `deploy-gke-service` and `deploy-cluster-keyed` get one optional input, `docker_hub_fallback` (boolean). The first `setup-buildx` step keeps its pin and gets an `id` and `continue-on-error: ${{ inputs.docker_hub_fallback }}`. A second `setup-buildx` step, same pinned SHA, runs only when the first failed. It takes the builder image from `mirror.gcr.io` and tells BuildKit to ask the mirror first for `docker.io` images. A third step prints one warning and one summary line. The build step is not touched: one build, one push, one digest. Release: v8.3.0, minor (additive optional input).
- **Why.** On 2026-12-16 Docker Hub refused pulls on and off for about an hour. Consumer B's deploy failed inside `setup-buildx` in 0.4 seconds ("authentication required"), and the same deploy passed 13 minutes later with no change. The failure was a fast refusal, not a timeout, so a retry of ours would have been refused again and the second step's own trigger (the first step's outcome) is the better signal than a probe.
- **Owner answer, 2026-12-17.** `docker_hub_fallback` defaults to `true`, and a caller switches it off with `false`. The owner chose this because the goal is that an outage does not fail these builds, and an opt-in would protect only callers who read the release note. The cost is stated in the docs: neither builder image is checked by buildx today (that check is opt-in, `BUILDX_DEFAULT_POLICY`, unset here), so a fallback run loses no check; if buildx turns the check on, a failed check would also start the fallback and boot the unchecked mirror copy. A `FROM` by tag may lag behind Docker Hub. (Corrected after review, 2026-12-17: this bullet first said the Docker Hub image is checked and the mirror one is not, and the owner was told that as a cost.)
- **Release order, owner 2026-12-17.** This unit does not wait for unit B (`github_environment` on the two Cloudflare deploy workflows). If unit B's staging proof has passed when this unit is ready, both ship in v8.3.0. If not, this unit ships alone as v8.3.0 and unit B follows as v8.4.0.
- **Rejected.** A probe plus a new composite action (a probe imitates the pull; it needed a new public action and an answer to how an unreleased action is pinned). A retry of ours (the toolkit already retries transient errors, and the real failure was a refusal). Mirror always on (every normal build would resolve tags through the mirror; the lag has no stated bound). Retrying or duplicating the build step (two pushes and two stamps, and a compile error repeated). Daemon `registry-mirrors` (needs root on a caller's runner and does not reach BuildKit's pulls). Changing the service-image defaults of `ci-go` / `ci-node` to the mirror (a default change for every caller; the docs note it instead). Opt-in default `false` (a deploy during an outage fails as on 2026-12-16 unless the caller turned it on beforehand).
- **The 2026-11-13 ruling stays parked.** "Owner ruling: third-party image mirror and probe parked" parks our own copy of images (GAR or GHCR) for the case of an image vanishing upstream. This change uses Google's public cache only while Docker Hub is refusing. It does not supersede that ruling. This is a reading, stated here, not asked as a question.
- **Refinement of "called bare".** The archive entry says `setup-buildx` is called bare, with no `with:`. The first step stays bare. The second, conditional step carries two `with:` keys (`driver-opts`, `buildkitd-config-inline`).
- **Not covered (stated in full in the three deploy docs, the two CI docs, and `AGENTS.md` section 4).** Docker Hub pulls in a caller's own CI steps. Service images in `ci-go` / `ci-node` (`postgres`, `mysql`, `redis`), which the runner pulls before any step. A run where Buildx setup passes and Docker Hub then refuses the build's own pulls. A push to Docker Hub (`registry_type: dockerhub` in `deploy-cluster-keyed`) and private Docker Hub images (in `deploy-cloud-run` and `deploy-gke-service`, which have no Docker Hub login, a private `FROM` fails with or without the fallback and its name also reaches Google in a fallback run; in `deploy-cluster-keyed` with a Docker Hub login it may not fail, because BuildKit asks the mirror first and then Docker Hub with that login). A setup failure unrelated to Docker Hub now costs one more attempt; the job fails only if the second setup fails too, and the warning says "the first Buildx setup failed" rather than naming Docker Hub. In a real deploy (not `dry_run`) of `deploy-cluster-keyed` with `registry_type: dockerhub` the login comes before Buildx, so such a refusal probably stops the job there (inferred). This repo's own `ci.yml` pulls are one TODO line.
- **Review fixes, 2026-12-17.** The warning now reads "because the first Buildx setup failed (see its error above; usually Docker Hub refusing pulls)", since any first-step failure starts the fallback; a fallback run keeps the first step's red annotation on a green job (stated in the docs). `hub-outage-live` runs on `ubuntu-latest` (containerd store), the runner of the three workflows; its first proof was on `ubuntu-24.04`; run 50061594322 then passed both legs on `ubuntu-latest`. G1 now also requires exactly two `setup-buildx` steps, both before the build, and the build's `if:` as before (three mutations passed the old guard).
- **Run 50056131441, macos-latest preflight job.** Cancelled after 15 minutes because GitHub had no free macOS runner; the job never ran, so no fix is needed. The same happened in `main`'s run 50065820288 after the merge of #275 (annotation: "not acquired by Runner of type hosted ... capacity constraints"); every other job there passed, and this job does not gate.
- **Not verified when this was written (updated 2026-12-17 after runs 50052959808 and 50056131441, both on ubuntu-24.04: items 2 and 4, the two-posts part of 3 and the reachability part of 5 are proven there; still unproven: `continue-on-error` fed by the input, since both proofs use a literal; run 50061594322 proved both legs on `ubuntu-latest`).** (1) The owner's approval of the goal was taken from the brief. (2) The second step end to end on a hosted runner: a builder booted from the mirror image under buildx v0.39.1. (3) GitHub's step rules as used (`outcome`, `continue-on-error` from a boolean input, the implicit "nothing failed" in an `if:`) and two `setup-buildx` posts in one job: read, not run. (4) That a made-up Docker Hub login makes public pulls fail fast from a hosted runner. (5) That `mirror.gcr.io` is reachable from hosted runners, and how it behaved during the outage beyond the two tags checked from a laptop. (6) How far a mirror tag can lag: not observed, not bounded by Google. (7) Part of one test file (`tests/run_deploy_split_tests.py`, past line 345) was not read.

## 2026-12-17 — github_environment on the two Cloudflare deploy workflows (staging proof follows the release)

- **What.** `deploy-cloudflare-pages` and `deploy-cloudflare-worker` get the optional input `github_environment` (string, default `''`), the same input and the same one-line `environment:` expression that `deploy-cloud-run` has had since v8.2.0, so their one job can run in a GitHub Environment of the calling repository and a token kept there reaches it. Empty changes nothing. Why: a job that `uses:` a shared workflow cannot declare `environment:` itself, and neither called job had one, so a token kept in an Environment never reached it. Asked for by consumer A, whose staging calls need only a stored token in an Environment; the account id comes from a repository variable. Release: v8.4.0 expected. The owner's rule of 2026-12-17 was v8.3.0 if the staging proof below had passed by then; it had not, so v8.3.0 shipped without this input. It ships in v8.4.0, before the proof (next bullet). Minor, additive.
- **The staging proof has NOT run. It follows the release, it no longer gates the merge (owner, 2026-12-17).** This entry first made the proof a condition of the merge. That order could not work: the proof needs consumer A's caller on its main branch, and consumer A's workflow lint refuses a pin to a commit that has no release tag, so no caller could be merged that names this PR's head commit. Decided: merge, release v8.4.0 with the missing proof stated in its release notes, run the proof against the tag, and fix forward in v8.4.1 if it fails. The risk is limited to callers that set the new input; with the default nothing changes. A worker dry run proves nothing: wrangler 4.42.0 skips its login check under `--dry-run` (read in its source; the caller's lockfile picks the version, so others are inferred) and is green with an empty token. Required, in consumer A's repository and by its own session: a real staging deploy through each of the two workflows, called at the v8.4.0 tag's commit SHA, `github_environment` set, the token passed by name; no repository or organisation secret of that name (names listed at both levels), so only the Environment can have supplied it; on the worker `dry_run: false` and `watch_paths` empty, since a skipped deploy is green without reading the token. Pass: on the worker `skipped` is not `true` and wrangler deployed; on pages `deployment_url` is set. The result is to be added here, without names. The worker runs first, then pages.
- **No OIDC login.** Both workflows grant only `contents: read`, so the job can ask for no identity token in any Environment. The input covers a stored token only. The docs say so.
- **Which jobs, when a workflow has several.** Every job that reads a secret. Both workflows have exactly one job, `deploy`, and it reads them (2 workflows examined, 1 job each). A test enforces the rule, so a job added later is caught.
- **Empty (the default).** The expression gives `null`: no Environment, as today. `null`, not `''`, for the reason in the cloud-run comment.
- **The name.** Kept `github_environment`. Not because the catalog has one name: 26 workflows feed their job's `environment:` from an input called `environment`, and before this change only `deploy-cloud-run` and `run-db-job` used `github_environment` (35 job-level `environment:` lines in 28 workflows read, recounted after v8.3.0). The reasons: it is the name used by the two workflows whose expression is copied, and on the worker a bare `environment` beside `wrangler_environment` would be taken for the wrangler one. `wrangler_environment` picks a section of `wrangler.toml` (`--env`); `github_environment` picks where the job runs. Equal values are normal and are not refused: cloud-run's refusal exists because forward-only reads deployment records, and the worker has no such reader. The worker's docs page has a two-row table telling them apart. Pages has no clash.
- **A missing or mistyped Environment, or one without the secret.** GitHub creates a missing Environment with no rule and no secret (GitHub's documentation). If no repository or organisation secret has that name, the token is empty and the deploy fails at Cloudflare's login: safe. If one has, it is used instead and the deploy goes green with no reviewer and no branch rule (inferred from GitHub's precedence rule; not run). These two workflows do not check: the Environment exists by the time a step runs. A check exists elsewhere: `actions/sync-bundle-key/guard-branch-policy.sh` reads the Environment and refuses one with no deployment branch policy; it needs `actions: read` (read in the script and in `docs/runtime-config.md`, not run here). It is not reused in this change because both workflows grant only `contents: read` (read in the files), and a called workflow cannot ask for more than its caller grants (GitHub's documentation; verified for the example callers in these docs, which grant `contents: read`). Adding `actions: read` could therefore make existing callers fail at start-up; that no real caller does is inferred, not checked, since their repositories are not readable from here. An opt-in guard is a TODO line. Docs rule, pinned by a test: keep the token only in the Environment, under a name that no repository or organisation secret has, and create the Environment first with its rule.
- **GitHub's own deployment record.** Switched off by `deployment: false`, as in v8.2.0. The cost: an Environment with a custom protection-rule app does not work with it (GitHub's documentation says "not compatible", and its page on controlling deployments lists "Job fails with error" for a custom protection rule under `deployment: false`, as the reviewer reported; that page was not opened here, and the failure was not observed by us).
- **Reviewers and wait timers.** They apply before any step. On the worker an approval is therefore asked even when `watch_paths` would then skip the deploy. The job-level `if:` for bot pushes is evaluated first, so a skipped job asks nobody. The docs say both.
- **The secret is `required: true`.** The caller passes it by name and an Environment-only value arrives (GitHub's documentation; seen in the two v8.2.0 proofs with a `required: false` probe). `required: true` checks only that the caller passes it, not that it has a value, so an empty one fails at Cloudflare's login, not at the call. The staging proof is the first run with `required: true`.
- **Variables of the Environment** still do not arrive: `vars.X` under `with:` is read in the calling job, which is in no Environment. So the pages page's statement about environment variables stays true, extended with: an Environment's secrets can reach the job. Pages' required `account_id` keeps coming from a repository or organisation variable. The worker's account id is a secret and can live in the Environment.
- **Concurrency** (both groups are workflow-level; unchanged). Worker (no cancel): a run waiting for approval holds the group, the next run waits behind it, and a third cancels the second, since a group keeps one pending run (GitHub's documentation; that a waiting run counts as running is inferred). Pages (cancel): a newer run cancels the waiting one (inferred). One docs sentence per page; no code change. Lost deploy through the queue on the worker: v1.2.4 waits for approval, v1.2.5 (changes the worker) is pending, v1.2.6 cancels it, compares with v1.2.5 and skips green; inferred from GitHub's concurrency rules, not observed. The worker page says so.
- **What the Environment rule gates.** The ref that STARTED the run, not the code deployed: both workflows take a `ref` input, so a run started from an allowed `main` can deploy any ref. With only a `v*` rule a run dispatched from `main` is refused; the pages show `gh workflow run <caller>.yml --ref vX.Y.Z` and a note under each re-deploy example.
- **Reviewers and wait timers need a plan that offers them.** GitHub documents them as available only for public repositories on Free, Pro and Team (not run here). `repos-environments` sets a branch or tag rule, not reviewers. The pages say so.
- **`watch_paths` on the worker, once a deploy can be refused.** It compares with the highest other `vX.Y.Z` tag, not with the last tag that was deployed (read in the code and simulated). A change in v1.2.4 whose deploy is rejected, expires or is refused by the branch rule is never shipped by v1.2.5, which does not touch the worker and skips green. A late re-run of v1.2.4 is compared with the highest other tag (read in the `changed` step): if nothing newer touched the worker it skips, green; if a newer tag did, it prints "Changes detected" and deploys the OLD code over the newer. The docs say so as a warning. The docs give two ways out: re-run the refused tag before the next one is pushed, or leave `watch_paths` empty on a caller whose Environment has rules (every run then deploys, and the next tag that touches a watched path ships the change too). The code fix is a TODO line, not this change: it would supersede the comparison decided in `DECISIONS-ARCHIVE.md`, which copied the callers' own gate and did not weigh a failed deploy.
- **Docs written with this entry, as the released behaviour:** the two Cloudflare pages, and the stale Environment section of `docs/deploy-cloud-run.md` (the "to prove" paragraph becomes the result, the Cloudflare workflows are named as ones that take a secret, the table row for a secret passed by name is a plain Yes, the repository-secret fallback becomes a warning, the proof run is marked done with its result filled in from the v8.2.0 entries), and one clause in `AGENTS.md`.
- **Done in ec42227:** the input and the job line, with `catalog.json`. **Not done.** The staging proof, which has NOT run (no result is implied). The code fix for the worker's tag comparison. The other 11 shared workflows that take a secret and have no job-level `environment:` (information only; one TODO line). Not verified: the fall-back to a same-name repository or organisation secret (inferred); an Environment-only value into a `required: true` secret (documented, never run; the staging proof runs it); that a waiting run holds its concurrency group; that pages' `wrangler-action` fails on an empty token (the pages page says "expected to fail" and marks it not run). An opt-in `actions: read` guard for these two workflows is a TODO line.

## 2026-12-17 — v8.2.0: project-owned accounts, new ops workflows, login to the named project, strict sweep

- **What.** v8.2.0 adds `bootstrap-pubsub` and `ensure-firebase-auth` (both new, so the stamp test now counts 50
  reusables, not 48), the register mode `defaults.accounts: project-owned`, a private mode for `bootstrap-r2-bucket`, a
  job Environment for `deploy-cloud-run` and `run-db-job`, image reuse in `deploy-cloud-run`, and the new inputs of `sync-bundle-key` and
  `rotate-signing-keypair`. Everything is off until a caller sets a new input or the register key.
- **`rotate-signing-keypair` got an `environment` input** (review finding B25; it is not in the plan's unit list). Why: an
  account that may log in only from an Environment could otherwise never use that workflow.
- **Changes that reach a caller who sets nothing new.** (1) The image sweep (`cleanup-gar-images`) is strict: it stops,
  deleting nothing, when it cannot read everything that runs. Before, it could go on with a part of the list. (2) The job
  limit of `repos-deploy-scope` is 60 minutes, not 30; it is only an upper bound for a hung job. (3) A register that holds
  `also_deployed_by` or `invokers`, or a value other than `project-owned` in `defaults.accounts`, without turning the mode
  on is refused (rules 1 and 2 of `validate_accounts_mode`; dispatcher ruling 2026-12-17, option A). The two live registers on
  GitHub were read: neither uses any of the three names. v8.1.0 ignored these keys. (4) `repos-deploy-scope` no longer
  deploys its placeholder when the read of a service was empty or unclear; v8.1.0 would have put the placeholder over a live
  service in that case. In the project-owned mode only, `repos-secrets` refuses an account that `repos-service-accounts` did
  not create.
- **One wait everywhere.** The register chain, env-up's verdict and Pub/Sub wait 22 tries, 20 seconds apart, for a new
  account or grant to be visible (the plan said 6 tries). The Pub/Sub job limit is 60 minutes, so six
  different new accounts fit with 25 topics and 25 subscriptions.
- **The wrong-project fix.** 12 workflows (`bootstrap-alerts`, `bootstrap-dashboards`, `cleanup-cloud-run-revisions`,
  `cleanup-gar-images`, `cleanup-secret-versions`, `manage-config-secrets`, `neon-backup`, `retire-gar-packages`,
  `rotate-signing-keypair`, `service-alerts`, `validate-alerts`, `verify-metrics-arrival`) now log in to the project the
  caller names in `gcp_project` (`manage-config-secrets` falls back to `cluster_project`). Why: the login action writes
  `GCP_PROJECT` and four sibling names to `GITHUB_ENV` from the login account's own project when no `project_id` is given,
  and a `GITHUB_ENV` value beats a job-level `env:` in every later step. A caller whose login account lived in another
  project than `gcp_project` silently read, listed and (in the sweeps) deleted in the wrong project; nothing failed. If the
  account lives in the project named, nothing changes. Guard: `tests/run_login_project_tests.py` reads every workflow and
  composite action, counts the logins, and fails when a login that exports its variables does not name the project the job
  `env:` gives (under `step-bodies`).
- **The wrapper's refusal step.** `sync-bundle-key.yml` pins its action by SHA, still to v8.1.0 until the release rounds
  move the pin. A caller that sets a new input while the pin is v8.1.0 would have it ignored. A step now refuses that,
  before any login. The stamp switches the step off, so stamp and action pin must both be v8.2.0 in the tagged commit.
- **A live read caught what the stubs had not.** The Cloud Run Admin API answers `JobList` for jobs, not `JobsList`. The
  sweep's first strict reading used the wrong name and every stub agreed with it; a read against a real project (3 services,
  1 job) showed it. The code and the test answers now use the real shape; the follow-up page (`metadata.continue`) was also
  seen to work. Not seen live: paging of jobs, the last page, a filled `unreachable`.
- **Proof run (Environment secrets for a called workflow).** The second proof passed on 2026-12-17: a called workflow in the
  same repository (a consumer's private repository) ran with an Environment and read its secret.
  The first, on 2026-12-16, showed that a private repository on the GitHub Free plan can use Environment secrets and branch
  rules, so the line "Free: only public repositories" on `docs/deploy-cloud-run.md` is wrong in practice and is corrected
  with this release.
- **Cross-organisation proof: passed on 2026-12-17.** A private repository of another organisation, on the GitHub Free plan,
  called a probe workflow of this repository at a pinned commit (reported by the caller; its run links stay private).
  With an Environment name, the called job read that Environment's secret and its login subject named the Environment.
  With an empty name, GitHub accepted the job, ran it without an Environment, gave it no secret and created none. With
  `deployment: false`, the secret was readable and no deployment record was written; without it, one was. So the planned
  form was kept and no fallback was needed. Not covered: a `v*` tag rule on an Environment, and a real cloud login.
- **The sweep protects everything that runs (owner, 2026-12-17).** It keeps the image of every container of a service or
  job, and of every revision a service sends traffic to or tags, and of its latest ready revision. Before, it saw only the
  first container of the newest version. Why: after a rollback, traffic stays on an older revision, and the sweep could
  delete the image that was serving. For such a revision it keeps the union of every digest Google reports and of the
  image its spec names; nothing replaces anything else. The final review found why: with one source preferred, an answer
  that carried the digest in another field lost the serving image. So a moved tag is followed for these revisions. A job's
  template is read as written, so deploy jobs by digest. A revision that a service names and the list does not hold stops the run after one second look. The account
  needs `run.revisions.list`, which `roles/run.viewer` has. Read live: revisions with one container, all on the newest
  one. Only simulated: several containers, traffic on an older revision, a tagged target, a second page of revisions.
- **The test data for the sweep was renamed, not re-recorded.** A digest must now be `sha256:` plus 64 hex characters, so the
  11 short made-up digests in `tests/fixtures-cleanup-live` became the hash of their old name. The saved v8.1.0 result is
  otherwise the same, apart from its sort order.
- **An access policy without an `etag` is a failed read** in `bootstrap-pubsub`, and in the register chain in the
  project-owned mode. A policy nobody has written still has one: a new Pub/Sub topic answered `{"etag": "ACAB"}` on
  2026-12-17. New subscriptions, Cloud Run services and secrets were not read in that state.
- **A missing service account can answer "denied".** For an account that does not exist, `gcloud iam service-accounts
  describe` and `get-iam-policy` answer NOT_FOUND or `PERMISSION_DENIED ... (or it may not exist)` at random, about half
  each (measured 2026-12-17, read-only, also for the project's owner). The register steps and `env-up` stopped on the
  second, so a first run on a new project stopped at random. Those reads now go through
  `repos_wait.read_account`, except where the account is already known to be in the list and the wait below applies: a denied answer is settled by the project's account list (`docs/repos-register.md`
  12.5a). "Denied" is still never a general word for "missing". The wait for a new account stays: such an account is in the
  list before its reads work. Not caught before: the test stubs only ever answered NOT_FOUND.
- **CI: `step-bodies` split in two (run 50008015054).** The job was cancelled at its 10-minute limit; no test had failed. The
  new test files add about 7 minutes, and the laptop runs had never timed the whole target. The slow ones now run as
  `step-bodies-ops`, with a limit of 20 minutes. Its first full run (50022167281) then failed because
  `run_deploy_split_tests.py` runs `actionlint` and the job had none: the laptop has it, and the cancelled run never
  reached that file. The job now installs the pinned one. On the release pull request the same file failed once more
  (run 50026262209): it compared the version stamp with v8.1.0's, so it could only pass until the next release. It now
  compares that the stamp is there, not its value. To prevent this class: a test that compares with an older release must
  leave out what every release rewrites.
- **Not in this release.** Two v8.1.0 bugs are in `TODO.md`, not fixed here.

## 2026-12-16 — image-key: the content key follows Docker's own file walk, judged against real builds in CI

- **What.** A new action, `actions/image-key`, names a Docker image by what goes into its build, so the same content is
  built once. No workflow calls it yet.
- **Released on its own, in v8.1.0** (owner, 2026-12-16). The pieces that will use the key (a proof that an image was
  healthy on stage, and a check that the registry's tags are locked) need a test against a locked registry that does not
  exist yet, and follow in a later minor. The price: from v8.1.0 a change of the key format is a major release.
- **Why the `.dockerignore` is the only skip list.** A separate list could name a file the image does contain, and an old
  image would be reused with stale content and no sign of it. A file Docker is never sent cannot be in the image.
- **Why a port of Docker's walk.** The first design used "the last line that matches the path or a parent wins". A review
  of Docker's source before the build found that Docker decides what to send with a different rule, and opens files with
  that simpler one. With `*`, `!app/config`, `app`, Docker sends `app/config` but it arrives **empty** in a green build.
  Confirmed by a real build in CI (PR 269). So the key follows the walk, and an ignore file where the two rules disagree
  on a file is refused.
- **Why a CI job that builds.** Agreement with Docker cannot be shown by testing our own function against itself.
  `buildx-live` compares the matcher with what Buildx really sent, against the current stable BuildKit, with two wrong
  matchers as controls.
- **Found by that job.** Docker fails the build when a pattern holds a control character; the matcher accepted it. It is
  now refused.

**Review before the merge (same day): one way to reuse a stale image, and several Dockerfile forms that hid an image.**

- **Symptom.** With `*` and `!vendor/lib/src` in the ignore file and a submodule at `vendor/lib`, two commits that pin
  different submodule commits got the same key. Separately, the base check passed an unpinned image after a byte order
  mark, after a line ending in two backslashes, after `<<WORD` inside quotes, in a `--mount` written with quotes or
  `From=`, and in the `//`, JSON and after-`#!` forms of the syntax line.
- **Root cause.** Git lists a submodule as one entry, so a walk over the commit's tree cannot see a `!` line reach inside
  it. The base check split lines on spaces instead of reading them as Docker's parser does.
- **Why it wasn't caught.** The submodule test had no ignore file, and the Docker comparison uses an empty stand-in. The
  base check's tests held only tidy Dockerfiles, written from our own idea of the syntax and not from Docker's source.
- **Fix.** With any `!` line, every submodule under the context is keyed by its pin. The base check is now a port of
  BuildKit v0.35.2's line, flag, mount and heredoc rules, and refuses when the end of an instruction cannot be told.
  Nothing had been released.
- **A second review caught the first version of that port.** It missed `<< EOF` with a space, which Docker accepts: a
  Python heredoc with `from os import` was refused, and a stage name inside a heredoc could hide an unpinned image. The
  lexer that reads that blank had not been among the sources ported. It is now, and the check was compared with
  BuildKit's own parser on 1.2 million random Dockerfiles with no unpinned image passed.
- **Also changed.** A `target` input, because two stages of one Dockerfile got the same key; added now because the key
  format is fixed from v8.1.0. `exported_dir` compares the executable bit and link text. The page says the build must use
  only the commit's files, and lists what is not covered (remote `ADD`, named contexts, the checkout's LFS and submodule
  settings).
- **Prevention.** Tests for the forms above, a test that `action.yml` passes every input `key.py` reads, and the Docker
  comparison no longer counts a network or disk failure as agreement.
- **Not verified.** The base check was compared with BuildKit's parser, not with a real build, and that comparison does
  not run in CI (`TODO.md`).
- **Red runs on the branch.** 49780249331: by design, the tests were pushed before the action. 49785894656: the
  control-character difference above, fixed in the next push.

## 2026-12-15 — roll-k8s-workload: the ten findings of the second v8.0.0 review (patch, v8.0.1)

**Symptom.** v8.0.0 shipped with ten known findings, none a false green, a wrong undo or a zero timeout. The three that mattered: (1) `promote-image` wrote the target tag and only then refused a flag in `helm_extra_args`, saying "Nothing was changed"; (2) the usage example in the docs was refused by the action itself; (3) a direct caller without `started_at` retried a busy Helm release until the job died. The rest: a rollout healthy in the last seconds of the wait was red; a refused write was reported as "applied but not allowed to check"; `--atomic=1` was not recognised; a lost undo request was reported as "not applied" when nobody knew; two tests proved nothing; the docs offered `--wait=hookOnly` without a version; and `--dry-run=none` in `helm_extra_args` could turn a dry run into a real upgrade.

**Root cause.** Mostly one: `mode: validate` and `mode: roll` each had their own idea of a valid input, so a check added to one was missing from the other. The others are single wrong rules, each named in the contract now.

**Why it wasn't caught.** The tests ran the scripts with a hand-written environment, so nothing compared what `action.yml` and the workflows pass with what a script needs, and nothing ran the docs' example.

**Fix.** `helm-args.sh` is the one reader of `helm_extra_args`, used by both modes, and the four workflows pass `helm_release`, `helm_extra_args` and `dry_run` to the validate step. An unknown budget bounds the busy retry by `rollout_timeout_seconds`. The wait always asks once more in its last seconds. "Applied but not allowed to check" needs a refused `get`, `list` or `watch`, no refused write, and not Helm's own read before an apply ("could not get information about the resource", `pkg/kube/client.go` in Helm 3.19.0 and 4.0.0).

**Two choices that differ from the review.** Under `dry_run`, `--dry-run=client`, `=server` and `=true` in `helm_extra_args` still pass; only values that may not be a dry run are refused, because `--dry-run=server` worked in v8.0.0 and a patch must not break it. And `--wait=hookOnly` is not "Helm 4 only": Helm 4.0.x refuses it too. It needs 4.1.0 or later (read from `pkg/cmd/flags.go` at 19 tags, 4.0.0 to 4.3.3).

**Stricter for direct callers of the action (found by the review of this fix).** A Helm caller that uses the action itself, not one of the four workflows, can now be refused by `mode: validate` where v8.0.0 passed: when the release is named only on the roll step, or when `dry_run: true` is set only on the roll step and `helm_extra_args` on both holds a flag that is allowed only in a dry run. The fix for the caller is to pass the same Helm inputs to both steps. The action cannot tell "not passed" from "passed empty", so it cannot warn the one and refuse the other without a new input. The release notes must name this.

**Prevention.** Cases P1-P10 in `tests/run_roll_k8s_workload_tests.py`. P1 builds the validate step's environment from `action.yml` itself and compares each workflow's validate and roll inputs; P2 runs the docs' example. Eleven mutants, each putting one old defect back, were run once by hand; the suite goes red on every one.

## 2026-12-15 — X3: deploy-gke-service and promote-image refuse reserved tag names

**What (unit X3).** `deploy-gke-service` (`image_tag`) and `promote-image` (`target_tag`) refuse a tag that starts with `k<digits>-`, `proven-` or `noworkload-`. The pattern is `^(k[0-9]+-|proven-|noworkload-)`, case-sensitive: `k8s-x` and `kiosk-1` pass, `k8-x` does not. In `deploy-gke-service` the check follows the `TAG=` line of "Resolve image ref"; in `promote-image` it runs after the semver check on the resolved target, so a pushed git tag name is covered too. An empty `image_tag` still falls back to the commit SHA. Commit `fac0501`.

**Why.** Owner addition, 2026-12-15: a later design will use those prefixes for its own tags. Refusing a name that worked before belongs in a major release, so it ships in v8.0.0.

**Scope, widened the same day.** The approved plan named `deploy-gke-service` and `promote-image`. Owner ruling, 2026-12-15: `deploy-cluster-keyed` and `deploy-cloud-run` refuse the same names in `image_tag`, in this same major, because both also write a caller's tag and adding the refusal later would need another major. So all four workflows that write a caller-chosen tag refuse them. In `deploy-cloud-run` the resolved tag is checked, the ref-name fallback included, except when `image` names a prebuilt digest: then no tag is written. `rollback-service` is out (it writes no tag, and refusing a `rollback_tag` could block a rollback), and so is `promote-image`'s `source_tag`.

**Tests.** `tests/run_deploy_env_tests.py`: per workflow, the three prefixes refused, `k8s-x`, `kiosk-1`, `v1.2.3`, a 40-hex SHA and `Proven-x` pass, empty input passes. The promote cases run with `REQUIRE_SEMVER=false`; with the default `true` the semver check already refuses these names and the test would be green on the old file.

## 2026-12-15 — X2: the forward-only guard refuses when GitHub's API cannot be read (deploy-gke-service, promote-image)

**What (unit X2).** With `enforce_forward_only`, `deploy-gke-service` and `promote-image` now refuse when GitHub's API cannot be read. The three reads of the guard (the Deployments list, the status read, the commit read) take the form `deploy-cloud-run` already had, with its messages: a read that fails is red ("could not list Deployments ... Refusing; re-run, or set `enforce_forward_only:false` to override"). A genuine first deploy still passes: a list that was read successfully and is empty, or holds no successful deployment, is "no baseline, allowed", as before. Commit `2bc6955`. The plan carried X2 as a separate unit that the owner was told of and could drop at approval; the plan records no drop.

**RCA.**
- **Symptom.** With `enforce_forward_only` on, a rate limit, a GitHub outage or a job token without `deployments: read` made the guard print "no baseline" and an out-of-order deploy passed.
- **Root cause.** The three reads discarded their errors: the list inside a `for` with `2>/dev/null` (a failed call is an empty list), the status read ending in `|| echo ''`, the commit read ending in `|| echo ''`. Only the compare call failed closed.
- **Why it wasn't caught.** The fix had been made in one of three copies (`deploy-cloud-run`), and the tests covered only that copy.
- **Fix.** The Cloud Run text copied into the two files.
- **Prevention.** `tests/run_deploy_env_tests.py` runs the error cases against all three copies (list fails, status read fails, commit read fails: all refused; empty list, no success in the list: allowed; a success behind the candidate: unchanged) and asserts that the three read blocks are the same text, so a copy cannot drift again.

**Ownership.** A second, unbuilt plan lists the same fix (the list call only) and adds a mode input on the same step. X2 owns the fail-closed fix; that plan keeps its mode input and builds on these lines.

**Known limit.** The guard still reads only the newest 30 deployments (`TODO.md`).

## 2026-12-15 — X1: the Google credentials file is moved out of the Docker build context (deploy-gke-service, deploy-cloud-run)

**What (unit X1).** `deploy-gke-service` and `deploy-cloud-run` now move the Google credentials file out of the workspace right after the login step. A new step, "Move the Google credentials file out of the workspace", moves `gha-creds-*.json` to `$RUNNER_TEMP`, writes the new path for `GOOGLE_GHA_CREDS_PATH`, `GOOGLE_APPLICATION_CREDENTIALS` and `CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE` to `$GITHUB_ENV`, and does nothing when the login wrote no file. It sits before `setup-gcloud`, so every later `gcloud` step reads the new path. The build step and the caller's `.dockerignore` are not touched. `deploy-cluster-keyed` logs in after its build and is not affected. Commit `531c527`.

**Why.** `google-github-actions/auth` writes the file into the workspace on purpose (its reason is Docker-container actions), and the image build uses the workspace as its context. For workload identity the file holds no Google key. It holds the job's GitHub token-request address and bearer token, so whoever reads it while the job runs can ask GitHub for a token as this job. A Dockerfile with `COPY . .` and no ignore entry would put it in a pushed layer. Not chosen: `create_credentials_file: false` (gcloud and the Docker login need the file); adding the name to the caller's `.dockerignore` during the run; asking callers to list it; logging in after the build (the push needs the login). The plan carried X1 as a separate unit that the owner was told of and could drop at approval; the plan records no drop.

**RCA.**
- **Symptom.** A credentials file can land in an image layer.
- **Root cause.** A third-party action writes into the workspace by default, the build context is the workspace, and the login comes before the build.
- **Why it wasn't caught.** The file is created by a default nobody set. No test looked at what is in the workspace at build time. The Cloud Run copy was found and parked in `TODO.md`; the GKE copy was not noticed.
- **Fix.** The move step above, in both workflows, with a line on each doc page.
- **Prevention.** `tests/run_creds_out_of_context_tests.py` (in `make step-bodies`): a wiring check over every workflow that the move step stands between the auth action and any later image build, which prints how many workflows, jobs and builds it examined and fails on zero; and a behaviour check that the step body leaves no `gha-creds-*.json` in a fake workspace, leaves a file in the temp directory and three lines in the environment file, and does nothing when the variable is unset.

**NOT verified.** That the login action's own cleanup (its after-step) deletes the file at its new path. That the later gcloud steps take the path only from those three environment variables. Both need one real run with Google login, a `dry_run` deploy in a calling repository by its owning session. The cleanup question is in `TODO.md`.

**Verified 2026-12-16, for `deploy-cloud-run`.** Three green runs of v8.0.1 in a calling organisation (one build-only, two stage deploys). Each log shows the three variables change to the runner's temp directory, the later steps run with the new path, and the login action end with "Removed exported credentials at" the new path. `deploy-gke-service` has the same step and has not run for real yet.

## 2026-12-15 — GKE and Kubernetes deploys wait for the rollout, go red on failure, and undo on kubectl; v8.0.0 (major)

**What.** The four workflows that change a Kubernetes workload (`deploy-gke-service`, `promote-image`, `deploy-cluster-keyed`, `rollback-service`) now wait for the rollout through one new action, `actions/roll-k8s-workload`, which replaces the 8 pasted deploy steps. It changes the image, waits, checks the workload still has this run's image, and only then reports success. Each workflow gets two optional inputs: `rollout_timeout_seconds` (default 300; 0 = do not wait) and `undo_on_failure` (default true; kubectl only). Plan: `plans/2026-12-15-gke-rollout-wait.md`; page: `docs/roll-k8s-workload.md`.

**Owner decisions, 2026-12-15** (they reached the plan through the coordinating session, which said the owner gave D1-D3 to it directly; the plan did not hear them from the owner):
- D1: the automatic undo is on by default, for the kubectl path only in this release. A failed Helm deploy waits, goes red, skips the success marker and prints the exact recovery command. A Helm undo is a `TODO.md` item.
- D2: `rollback-service` undoes like every other deploy.
- D3: if the workload was already failing to come up when the run began, nothing is put back and the message says why. This holds for every workflow.
- Earlier and also settled: the wait is on by default; the release is a major; no release without the owner's explicit word.
- Choices built as stated in the plan, not separate owner rulings: a cancelled job is not undone; callers can turn the undo off; a paused Deployment is refused before any change when the run waits; the default wait stays 300 s.

**Why a major release (v8.0.0).** The existing ruling (`docs/workflow-contract.md`, "Release type" rules; `README.md` release section) says a release in which any workflow starts needing a permission it did not need before, or a precondition it now fails without, is a major release. This change adds both: a run that was green over a broken rollout is now red, a Helm deployer needs read access to ReplicaSets, a kubectl deployer needs `list` and `watch` on deployments, and a wrong `deploy_method` is refused. Accepted cost: a healthy service that needs longer than the wait is undone until its caller raises `rollout_timeout_seconds`. No backport to the v1 line. Nothing reaches a project until it moves to v8; each project's own session does that.

**RCA.**
- **Symptom.** A deploy, promote or rollback to Kubernetes is green while the new pods crash, cannot pull the image or never become ready. The environment's GitHub Deployment shows success on a commit that is not serving, and forward-only then refuses the last good commit.
- **Root cause.** The roll steps treated "the API server accepted the new template" as "the workload is running it". No step asked the cluster for the result.
- **Why it wasn't caught.** No test executed a roll body, and linters cannot see a missing command. The body was pasted into four files. The docs never said what a green run means. Cloud Run waits by default, which made the two paths look equivalent. Few callers reach a Kubernetes roll.
- **Fix.** One shared action that changes the workload, waits, confirms the workload still holds the requested image, prints safe diagnostics on failure, puts the old version back on the kubectl path when the failure is proven, and exits non-zero. The annotation and the marker are written only after a confirmed rollout.
- **Prevention.** Behaviour tests with stubbed kubectl and helm (`tests/run_roll_k8s_workload_tests.py`); a coverage check that confines cluster-changing commands to the action's named functions (`tests/run_k8s_wait_coverage_tests.py`); one CI job on a throwaway `kind` cluster, required for merge (`tests/live/roll_k8s_live.sh`); a "What a green run means / what a red run leaves behind" section on each doc page.

**Proof so far.** The live kind job passed 19 of 19 cases on its first run (CI runs 49533198059 and 49536251955). In the first run the stubbed test runner crashed, because `.scratch` does not exist on a fresh CI checkout, so its 394 checks had not run there; fixed in `681ccae`, where the runner creates `.scratch` before its self-checks. The hard-coded inner-ref count in `tests/run_stamp_tests.py` went from 11 to 19 (two calls, validate and roll, in each of the four workflows).

The live job also settled points the plan listed as unverified: the server refuses the undo after someone else's change (`change-before-undo`), an identity without `list` and `watch` ends `unverified` on a healthy rollout (`no-list-watch-healthy`), and Helm 3 without read access to ReplicaSets ends `unverified` (`helm3-no-replicasets`).

**Review round.** An adversarial review of the finished diff found 12 problems, all fixed before the release (commit `6f1cab8`), each with a test shown red first. The two that would have blocked it were on the Helm path: only the first line of `helm_extra_args` was read while every line reached Helm, so a `--wait=false` on line 2 gave a verified green that had waited for nothing; and a failed upgrade whose history could not be read afterwards said "Nothing was changed". Why the first tests missed them: every stub case used one-line arguments, and the unreadable-history case covered only a successful upgrade. Choices made there: `rollout status` runs in calls of at most 30 s so the Deployment is read in between, and a version seen complete during the wait is never undone; an unknown `--wait=<value>`, and a namespace flag in `helm_extra_args`, are refused before any change; an empty `namespace` or `svc_name` is refused before `promote-image` writes a tag; a Helm dry run prints the manifest, as it did before this change. The live suite grew from 19 to 21 cases.

**Not proven.** Helm 4's wait without read access to ReplicaSets (only Helm 3 was run that way); which Helm major `azure/setup-helm` installs; a run on a real GKE cluster. The plan's section 10 lists the rest. Follow-ups are in `TODO.md` (Helm undo, two rollouts per deploy, and others).

## 2026-12-15 — zizmor owns the SHA-pin check; our own script is removed; no waiver can hide an unpinned action

**What.** `scripts/check_pinned_actions.py`, its tests, `make pinned` and the CI job "third-party actions are SHA-pinned" are removed. zizmor's `unpinned-uses` rule owns the SHA-pin check. A new step in `make zizmor`, `scripts/zizmor_pin_waivers.py`, runs zizmor with `--no-ignores` and fails on any unpinned `uses:`, even one hidden by a `# zizmor: ignore[...]` comment or an ignore in `zizmor.yml`. Waivers of other rules still work.

**Why.** The script duplicated checks that already run in the hook and in CI (owner, 2026-12-15: use the open source tool where it covers ours). Measured before removal with zizmor 1.31.1, on 36 made-up cases and on own refs broken one at a time in a throwaway clone:

| Case our script rejected | Caught without it by |
|---|---|
| tag, branch, short SHA | zizmor `unpinned-uses` |
| own ref: version comment wrong or missing, or no `WORKFLOW_VERSION` in the file | `make version-sweep` |
| own ref: uppercase SHA | `workflow_preflight.py lint` |
| bad pin in a workflow with broken YAML | `actionlint` |
| tag waived by an ignore comment, in a workflow | `workflow_preflight.py lint` |
| the same, in a composite action | nothing; hence the new step |

zizmor also catches `{uses: owner/repo@tag}`, which the script missed, and accepts a quoted SHA, which the script rejected.

**Not covered, before or after:** `uses: docker://image:tag`. The repo has none. Upstream moved Docker image checks to `unpinned-images` (zizmor PR 2222, merged 2026-07-24); zizmor 1.31.1 reported nothing for it in our test.

**Kept.** The test that `dependabot.yml` ignores own refs moved to `tests/run_zizmor_pin_waivers_tests.py`.

**Alternatives rejected.** Keep the script: two definitions of one rule. A `grep` for ignore comments: it misses an ignore in `zizmor.yml`. Change zizmor itself: `--no-ignores` already gives what is needed, and the version-stamp rule is specific to this repo.

## 2026-12-14 — The macOS preflight-suite job no longer gates merges or releases; it still runs and shows red

**What.** The macOS leg of the preflight suite moves out of the `preflight-suite` matrix into its own job, `preflight-suite-macos`, which `all-green` does not need. It still runs on every PR and push, keeps the check name `preflight test suite (macos-latest)` and keeps its true conclusion (red on failure). The Linux job keeps the id `preflight-suite` and stays in `all-green.needs`, so the `needs:` list does not change. `tests/run_ci_make_tests.py` gains a named allowlist, `NON_GATING`, and the "needs every job" test becomes "needs every job except the allowlisted ones", with a second test that proves the check fails when any other job is left out. A third test pins the two preflight jobs equal (name, runner, timeout, permissions, steps).

**Why.** Hosted macOS runners were not assigned twice in one hour. Run 49316358070 attempt 1: the macOS job started 15:02:10Z and was cancelled 15:17:10Z with 0 steps, while the Linux leg had succeeded at 15:05:08Z; `all green` started 15:17:12Z and failed. On the re-run the macOS leg took about 4.5 minutes and `all green` started right after it, so `all green` waits for that leg. Run 49309471181 showed the same starvation. A merge was blocked by a runner GitHub did not hand out, not by a defect.

How a starved macOS leg blocked a release: the cancelled leg makes `all green` conclude failure, and `release-green` refuses at once on a completed, non-success `all green` until the leg is re-run and a newer `all green` succeeds. The 900 s deadline is counted from the release job's own start, so it only matters when a release starts while `all green` is still waiting on the queued leg.

**Mechanism and rejected options.** Chosen: a separate job `all-green` does not need. Rejected: `continue-on-error` on the macOS matrix leg (the job id still covers both legs, so `all green` still waits; and it may hide the red); teaching `needs-green` to ignore macOS (one result per job id, and it still waits); moving the job to its own workflow file (more test surface, the gate tests read `ci.yml` only, and its run would still be red in the run list).

**The rule.** An allowlist entry may drop a platform, never a check: each non-gating job must have a gating twin that runs the same make targets. The helper also rejects `continue-on-error` or `if:` on a non-gating job or its steps, a stale entry, a thin reason, and any gating job that needs a non-gating one.

**Supersedes in part.**
- "Public pre-push keeps only fast publish checks; suites run in CI; all-green aggregator; secret scan" (2026-12-14): "a new `all-green` job needs every other job" now reads "every other job except a named, reasoned allowlist". The reason still holds for every check; the preflight suite keeps gating on Linux. A macOS-only regression can now merge, visibly red; the owner accepted that (option B).
- "Public pre-push plan closed: negative control blocked, non-provider secret patterns unavailable" (2026-12-14), the verdict "No change: a cancelled job fails `all green`, so a real PR hit by it needs a re-run": the starvation recurred within the hour and blocked a PR.

**Standing verdict (owner 2026-12-14, answer (a)).** A macOS job that ends `cancelled` with 0 steps and the "not acquired by Runner" annotation is GitHub runner capacity: it needs no per-run verdict line and may be re-run or left. Any macOS failure in which at least one step ran is a real failure and gets the normal RCA and a prompt fix, even though it does not block, because this job is the only macOS CI of the vendored workflow-preflight, which runs in the pre-push hook; a real macOS red means the hook may be broken on laptops.

**Not changed.** No settings change: `main` protection and ruleset 29399737 already require exactly `["all green"]`. No release: CI-only, no `workflow_call` contract change. No backport: `release/v3`'s `ci.yml` has no macOS leg. Consequence to remember: a red `CI` run can sit beside a mergeable PR; read the `all green` check, never the run's colour. (Corrected 2026-12-15: this line also offered `gh pr checks --required`. Until `all green` exists, and it is created only after the jobs it needs finish, that command answers "no required checks reported", the same as for an unprotected repo, so it cannot confirm green.)

**Proven live (PR #263, control PR #264, closed unmerged).**
- **The real PR, run 49332120445:** `all green` succeeded at 16:17:35Z while the macOS job ran until 16:19:19Z, so it no longer waits for macOS.
- **macOS red does not block, run 49332346739:** the macOS job failed on a wrong shellcheck checksum, `all green` succeeded, and the merge state was `UNSTABLE`, which means mergeable.
- **Linux red still blocks, run 49334916974:** the ubuntu job failed on a wrong checksum, `all green` failed, and the merge state was `BLOCKED`.
- **`main` after the merge, run 49337198024 on `6ebd7ca`:** 22 of 22 jobs succeeded; `all green` ended at 16:40:32Z, before the macOS job started at 16:47:40Z. `make release-green` on that commit exits 0, and both required-check settings still read exactly `["all green"]` (read 2026-12-15).

## 2026-12-14 — Public pre-push plan closed: negative control blocked, non-provider secret patterns unavailable

**What:** the last checks of the public pre-push plan (`plans/2026-12-14-public-prepush-fast-checks.md` §6) are run and recorded, and its checklist is closed. No code changes.

**Negative control (item 14).** Draft PR #261 added one test that always fails, in `tests/run_ci_make_tests.py`. The fast pre-push hook let it through: "9 of 9 checks ran and passed", as designed, because the suites now run only in CI. In CI run 49309471181 the `local gate matches CI` job failed on that test. `all green` failed, and the PR's merge state read `BLOCKED`, because `main` requires only `all green`. The PR was closed unmerged and its branch deleted.

**Settings read back (items 12, 13).** `main`'s branch protection requires exactly `["all green"]`. Ruleset 29399737 on `refs/heads/release/v*` requires exactly `["all green"]`.

**Timing (item 7).** Real pushes printed "prepush: OK, 9 of 9" in 15 s and in 27 s. One took 132 s, while the laptop's shared heavy-job queue was busy. A push to the template printed "8 of 8" in 8 s.

**Live probe of GitHub's non-provider patterns (item 11): not available.** A throwaway public repo in the same org was used:
- the API accepted a PATCH that turned on secret scanning, push protection and non-provider patterns;
- the read-back showed the first two `enabled` and `secret_scanning_non_provider_patterns` still `disabled`;
- a freshly generated RSA private key was then pushed: the push was accepted, and no alert appeared in 15 minutes (the alerts query answered HTTP 200, so an empty list is a real "none").

So this repo cannot rely on GitHub to catch a generic secret such as a private key. The setting was not switched on here or on the template, which would only have read back `disabled` too. The local scanner (`make secrets`, run by the pre-push hook and in CI) stays the only check for that class of secret.

**Verdict, cancelled CI job in run 49309471181.** `preflight test suite (macos-latest)` was cancelled after 15 minutes, with no steps and no log. Its annotation reads "The job was not acquired by Runner of type hosted even after multiple attempts", with a notice about macOS arm64 capacity. So it is GitHub's runner capacity, not this repo's code; the job takes about 4.5 minutes on `main`. No change: a cancelled job fails `all green`, so a real PR hit by it needs a re-run of that job before it can merge.

## 2026-12-14 — release.yml refuses to tag a commit whose "all green" check is not green

**What:** `release.yml` refuses to tag a commit whose `all green` CI check is not green. A new step, just before "Create and push the tag", runs `make release-green` with the checkout's HEAD, which is the commit about to be tagged. `scripts/check_release_green.py` reads that commit's check-runs and lets the newest one named `all green` decide. It passes only on completed + success. It fails on everything else:
- the check is missing;
- the check is still running at the deadline;
- the check has any other conclusion;
- the fetch errors;
- the SHA is not 40-hex.

A failed conclusion fails at once, without waiting out the deadline. Every outcome prints how many check-runs it examined. No path skips the check when it is absent.

**Why:** owner answer Q3 (i), 2026-12-14. Pre-push no longer runs the suites, so CI is the only place they run, and a release must not tag a commit CI has not passed. The aggregator was backported to `release/v3` first, so a v3 release does not refuse forever on a check its branch never runs.

**Deadline:** 900 s, polling every 15 s. Main's slowest CI job took 269 s, and the margin covers a queued runner or a re-run. The job's `timeout-minutes` goes from 10 to 25, and a test keeps it at least deadline + 10 min.

**Permission:** the job gains `checks: read`, which the check-runs-for-a-ref API needs. It does not gain `actions: read`, because the runs API is not used.

**Tests:** `tests/release_flow_workflows/test_release_green.py` holds 17 tests: 12 for the checker with an injected fetch, and 5 for release.yml's shape. Red first (the module was missing), now green; `make release-flow` runs it. Live controls, read-only, from the laptop:
- on `d124694` it examined 24 check-runs, `all green` succeeded, rc 0;
- on `a08dc20`, which predates the aggregator, it found no `all green` and refused at the deadline, rc 1.

**CI now also runs on pushes to `release/v*`** (gap found while verifying). `ci.yml` ran on pushes to `main` only. A release commit on `release/v<N>` lands by a merge, so it never got an `all green`: the backport merge `0449897` had no CI run. Every release from that line would have refused. `main`'s `ci.yml` gains `release/v*` under `push.branches` so a new release line inherits it. The same change goes into `release/v3` by its own PR. A test in `tests/run_ci_make_tests.py` holds it: red first, then green, on both lines. This PR must merge only after the `release/v3` PR has merged and a `release/v3` push has shown an `all green` run.

## 2026-12-14 — Public pre-push keeps only fast publish checks; suites run in CI; all-green aggregator; secret scan

**What:** the pre-push hook runs `make prepush`: the fast publish checks (`PREPUSH_CHECKS` = tools actionlint canary shellcheck preflight zizmor pinned), then the laptop-only `LOCAL_CHECKS` (`names`, and the new `secrets`). Every suite is in `CI_ONLY_CHECKS` and runs only in GitHub CI; `CHECKS` (what ci.yml must call) is derived from the two CI lists. `make ci` is retired to a stub that exits 2 and names `make prepush`. A new `all-green` job needs every other job and fails on any non-success; it is meant to become the single required check on `main`. `secrets` is a pinned gitleaks 8.30.1 scan of only the commits being pushed (diffs and commit messages), vendored from the fleet `public-secret-guard` skill, with its own CI job `secrets-selftest`. The `git push --no-verify` advice is gone from the hook, `make hooks` and the README. Plan: `plans/2026-12-14-public-prepush-fast-checks.md`.

**Why:** owner rule 2026-12-14: a public repo runs its suites in GitHub CI, not on the laptop, and its pre-push keeps only fast publish checks, because a pushed branch of a public repo is public at once. Before this, the hook ran `make ci`, about 270 s of CI-runner step time including every suite; the fast set is about 21 s of the same measure (real laptop wall time is recorded in the PR). The ten required checks on `main` covered 10 of 20 contexts, so a red suite outside them could merge; the aggregator closes that for every job, present and future.

**Supersedes in part** the 2026-10-19 "Local gate is CI" entry (archive): one make target per check and "ci.yml calls the targets" stay; "the hook runs `make ci`" and the `make ci` aggregate end. The reason behind that entry (checks retyped by hand locally went red in CI) cannot recur: the hook still runs the same make targets, never a retyped command. The 2026-12-14 `CI_ONLY_CHECKS` addendum is reused whole.

**Rulings during the build:** (1) the four image-identity jobs run no make target; their `ci-only` waivers say "runs no make target" and why, rather than adding a make step to each. (2) `all-green` checks out the repo before `make needs-green`. (3) `pinned` and `version-sweep` run on the system Python (stdlib scripts) with no `venv` prerequisite, so the hook never reaches the CI-only `venv`. (4) gitleaks' config is NOT vendored: `make tools-gitleaks` downloads the pinned release's default config beside the binary, sha256-checked like the binary, and each scan removes only its global path allowlist in memory (so lockfiles and `node_modules/` are scanned). An earlier commit on this branch did vendor it; GitHub secret scanning then raised alert #1 on a Google API key in that file's own allowlist of published example keys (not ours; resolved as a false positive), and the file matched one of its own rules. Fetching it at install keeps key-shaped text out of this public repo and leaves `.secret-scan-waivers.json` empty.

**Not yet done (separate steps):** `all-green` becomes required on `main` and four names join the release-branch ruleset (owner settings); `all-green` is backported to `release/v3` before `release.yml` is taught to wait for it; GitHub's non-provider secret patterns are switched on after a live probe.

## 2026-12-14 — preflight-suite CI: pin Python 3.12 and run in .venv

**What:** the `preflight-suite` CI job pins Python 3.12 (`actions/setup-python` v7.1.0, SHA resolved from the tag via the GitHub API), and `make preflight-suite` depends on `venv` and runs the three suites with `$(PY)`.

**Why:** the job's first run (PR #256, run 49239634306) failed 477 of 527 tests on macos-latest with `PyYAML is required`: the bare `python3` there is Homebrew's 3.15, which has no PyYAML (the ubuntu image ships it in its system Python, so Linux hid this). Running in `.venv` uses the same `requirements-ci.txt` pins as every other test target; pinning 3.12 keeps those pins on the interpreter they were verified on, and avoids building wheels the newest Python may not have yet. The secondary `TypeError: 'NoneType' object is not callable` lines on macOS came after those same failed assertions; a re-run decides whether they also go away.

The run's other failure (one Linux-only lock test) was a test-harness bug fixed at the canonical source in `~/.claude` and re-vendored here.

**RCA.** Symptom: macOS suite almost entirely red. Root cause: CI job ran on an unpinned interpreter without the suite's one dependency. Why not caught: the job was new and had never run before this PR. Fix: above. Prevention: the job's interpreter and deps now come from the same pins as the rest of CI.

## 2026-12-14 — Preflight re-vendored: calls run inside lint, CI preflight step holds no GH_TOKEN

**What:** re-vendored workflow-preflight at the "calls by default" version. `lint` now runs the call-contract check itself, so the Makefile's separate `calls` line is gone, and the CI preflight step no longer holds `GH_TOKEN`.

**Why:** the canonical tool reads public callees with anonymous `git` (one `ls-remote` per callee repo, a shallow fetch only for a pinned commit it has not stored yet), and answers this repo's own next-version tag question with the same `ls-remote`. The token existed only so `calls` could ask GitHub about that next-version tag (the removed comment said so); a step that needs no token should not hold one. In CI an unreadable callee now fails the step (exit 2) instead of passing with a warning.

**Risk and how it is checked:** whether anything else `make preflight` runs reads `GH_TOKEN` was not proven beforehand. This PR's CI is the test: if a step fails for want of the token, the token goes back in this PR with a comment naming the command that needs it.

No release: the workflows' input contract does not change.

**Addendum, the vendored suite runs in CI (same day).** The vendored tool's own tests (`scripts/test_workflow_preflight.py`, `test_command_calls.py`, `test_hookaudit.py`, about 20 minutes) ran nowhere but on a laptop. New `ci.yml` job `preflight-suite` runs them on ubuntu-latest and macos-latest with `contents: read`, no token (the suite is hermetic) and a 45 minute timeout. The suite drives the real pinned actionlint and shellcheck and refuses any other version, so the job installs both from checksummed releases per OS instead of brew (brew ships the latest); the darwin checksums were computed from the release assets. It is `ci-only`: owner rule of 2026-12-14 is that a public repo runs its test suites in GitHub CI, not on the laptop, and the pre-push hook runs `make ci`, so the job is not in `ALL_CHECKS`. It is declared in a new Makefile list `CI_ONLY_CHECKS` and waived `ci-only` in `.workflow-preflight.json`, naming `make preflight-suite` as the on-demand local run. `tests/run_ci_make_tests.py` now accepts a ci.yml `make` target in `CHECKS` or `CI_ONLY_CHECKS`, and a new test requires each CI-only target to be called by ci.yml, absent from `make ci`, and waived with a reason naming its `make` target; nothing else was loosened.

## 2026-12-13 — Release v7.2.0: first release with own inner calls and checkouts pinned by SHA (minor, Q9)

**What.** v7.2.0 is the first release whose own inner calls (11 `uses:` lines) and 30 checkouts of this repo name a commit SHA, written by `make release-stamp` in two rounds on branch `stamp/v7.2.0`: this entry's commit is S0, round 1 is C1, round 2 is C2. It is merged with a merge commit (never a squash, which would drop C1 and leave 7 refs naming a commit outside `main`) and tagged by `release.yml` in the same sitting. Plan: `plans/2026-12-12-sha-stamp-inner-pins.md` §0.7 and §8.

**Why a minor (owner, Q9, 2026-12-12).** A script compared inputs (required, default, type), secrets, outputs and the grant a caller must allow for all 48 published workflows: 0 differ from v7.1.0. The changes since v7.1.0 (`v7.1.0..origin/main`, 15 commits):

| Commit | Caller-visible change | Level |
|---|---|---|
| `ec834b9`, `a9dbe61`, `7214af4`, `b66bef6`, `b3a2548`, `ef2b773`, `f7742b0` | docs, TODO, plans, own gates only | none |
| `b8b8039`, `7138d3f` | re-vendored `workflow_preflight.py`, `stamp --check` count line, CI lint job full history (own gates) | none |
| `060fb26` | grants moved from workflow level to the job in 23 workflows; the union a caller must allow is unchanged; `catalog.json` gains `permissions_source` and `declared_permissions` changes value for 39 jobs | minor |
| `ccc9171` | GAR permission probe: only a 200 that lists the permission is a grant | minor (owner, Q9) |
| `ead5b64` | `catalog.json` keys `contract`, `probe_types`, `contract_checks` (all empty) | minor |
| `8b3c53e` | release-publish waits for Deploy on one shared deadline, about 45 min | patch |
| `7d522cc` | new action `actions/preconditions`, called by no workflow; env-up's probe capped at 30 s | minor |
| `c1599df` + this release | own inner calls and checkouts by SHA; README "What a pin covers" | minor |

No row adds a required input, removes an input, changes a default or adds a permission. The one candidate for a major, `ccc9171` (a behaviour change on a destructive path), the owner ruled a minor.

**What callers are told (release note; no caller is named).**
- Nothing to change: no input, secret, output or required permission differs from v7.1.0. Grants are now written per job; a caller that grants what it granted for v7.1.0 is still right.
- Run logs show a commit SHA where they showed `@v7.1.0`, for inner actions, nested workflows and the checkout of this repo.
- `catalog.json`: `declared_permissions` now holds the effective grant where it said `inherits-caller` for 39 jobs; `permissions_source` is new; new keys `contract`, `probe_types`, `contract_checks` are empty.
- GAR image cleanup with `dry_run: false`, two runs change. (1) Locked repo (immutable tags on): v7.1.0 failed at "Unlock immutable tags" and deleted nothing; v7.2.0 deletes untagged manifests in the documented degraded mode and keeps every tagged image; with the default `cleanup_latest_tag: true` the run then still fails at "Clean up stranded :latest tag", which refuses to run in degraded mode; it passes with warnings only when `cleanup_latest_tag` is false or `immutable_tags_policy` is `unlock`. This is the one case where more is deleted than before. (2) Unlocked repo with `immutable_tags_policy: enforce`: v7.1.0 swept, then failed "FAILED TO LOCK"; v7.2.0 deletes the same images, warns that the repo is left unlocked, and passes. Package retirement is unchanged in effect. The cure in every case is the one the warning names: grant `artifactregistry.repositories.update`.
- Other fixes: release-publish waits for a slow Deploy, about 45 min in all; env-up's doctor gives up on a hung permission probe after 30 s. New action `actions/preconditions`: nothing to adopt.

**Dependabot #242** (setup-node bump in 3 published workflows, none the target of an own inner ref) is left to merge after the tag; it needs no re-stamp.

## 2026-12-13 — Preflight runs the own-pin verifier (Option R) and stamp --check prints own-pins-examined

**Decision.** The preflight tool now RUNS this repo's own-pin verifier instead of checking that it is named in the local gate (owner, 2026-12-13: fleet spec 0a Q1 yes, Q2 A). `.workflow-preflight.json` sets `self_callee.verifier: "make version-sweep"`. `lint` and `calls` run it and refuse (`VERIFIER_FAILED`) unless it exits 0 and prints `own-pins-examined: N` with N equal to the number of own pins lint deferred.

**Why.** "Named in the local gate" only proved the command was listed, not that it examined the pins. A listed verifier could be a no-op and every own pin would be deferred unchecked.

**What changes here.**
- The plan's Q2 answer, acceptance 5.6 (6) and the wave 3b acceptance carry dated amendments; the original text is kept.
- `scripts/stamp_version.py --check` prints `own-pins-examined: N` on its pass path only, as the last line before exit 0. A failing exit (bad pin, shallow clone, `--expect` mismatch) prints none, so a Makefile that ignores the exit code cannot get a bad pin deferred. Tests in `tests/run_stamp_tests.py`, shown red first and mutation-checked with the print placed before the verdict.
- The CI `lint` job checks out with `fetch-depth: 0` (the verifier is `--check`, which refuses a shallow clone), guarded by `tests/run_ci_make_tests.py`.
- `scripts/workflow_preflight.py` and its companions are re-vendored with the canonical `vendor.sh`, never hand-edited. The re-vendor also brings in code the canonical tool gained since the last vendoring: a `secret-reads` subcommand, and `scripts/command_calls.py` with its tests (about 1,670 lines). `make preflight` does not run `secret-reads`.

**Consequence.** v7.2.0 waits for this change to be on `main` (wave 3b precedes the stamp, because `scripts/` is runtime). Between a stamp merge and its tag, the CI `lint` job now goes red through `VERIFIER_FAILED`, as `version-sweep` already does. The `make zizmor` step after preflight in that job is then skipped, so zizmor gives no signal on such PRs.

**CodeQL alerts 26 and 28 (`py/clear-text-logging-sensitive-data`), dismissed as false positives (owner, 2026-12-13).** Both alerts sit on the `print()` calls in the vendored `finish()`. In the PR's SARIF (analysis 2385887412), each of the four taint sources is the NAME `secret_reads`: the config key, its waivers, a constant and the `SecretReads` class. Every printed value is a finding code, a workflow:job id, a file:line, or a string read statically from the repo's YAML or config. The tool never resolves a secret and never reads one. This departs from the owner's 2026-12-12 choice of a code fix for alert 27, and the owner chose it knowingly. Alert 27 had a real data path that could be restructured. Here the only "fix" would rename a public config key so the CodeQL name heuristic stops matching it. Every repo that vendors the tool will raise the same two alerts.

## 2026-12-13 — release/v* branches get a ruleset mirroring main (PR only, merge commit only, no delete/force-push)

**Decision (owner, 2026-12-13: "ok").** `refs/heads/release/v*` gets a repository ruleset, id 29399737, "release branches: PR only, merge commit, never deleted". It mirrors `main`'s branch protection:
- changes only by pull request, with 0 approvals required (single maintainer, same as `main`) and review threads resolved;
- the same 10 required CI checks as `main`, strict (the branch must be up to date). `ci.yml` runs on every `pull_request`, so the checks run on PRs into a release branch;
- "Create a merge commit" is the only merge method. A squash would destroy the stamp-round commits whose SHAs the stamped pins point at (README "Cutting a release");
- no deletion and no force-push. There are no bypass actors, the same as the tag ruleset 29344566.

Creating a branch is NOT blocked, so `release/v<N>` can still be started from a tag.

**Why.** v7.2.0 adds backport releases: `release.yml -f branch=release/v<N>`. Before this ruleset, `release/v3` had no protection (API 404). A direct push there could be tagged after passing only the stamp gate and the stamp tests, skipping actionlint, zizmor, the pinned check and the fixtures. With the ruleset, a backport passes the same gate as `main`.

**Read back** at creation (gh api POST .../rulesets): enforcement active, include `refs/heads/release/v*`, rules deletion, non_fast_forward, pull_request (allowed_merge_methods ["merge"]), required_status_checks.

**Alternatives rejected.** Classic branch protection cannot limit the merge method per branch (main must keep squash), so a ruleset is used. A creation rule is not used, because it would block starting a new release line.

## 2026-12-13 — step-bodies CI job needs full history (stamp --check is CANNOT-VERIFY on a shallow clone)

**RCA (CI run 49010951067, PR #252, job "step bodies (stubbed commands)").**
- **Symptom:** env-up structure case 16 "stamp_version.py --check passes" failed in CI with CANNOT-VERIFY (shallow clone); green on the laptop.
- **Root cause:** the step-bodies job checked out at the default depth 1. `stamp_version.py --check` refuses a shallow clone by design (it compares inner SHA pins against history). The version-sweep job already had `fetch-depth: 0`; step-bodies gained a caller of `--check` (run_env_up_tests.py) on this branch, and its checkout was not updated.
- **Why it wasn't caught:** `make ci` runs on a full clone, so laptop and CI differ in repo state, not in toolchain. The parity check compares tools, not clone depth.
- **Fix:** `fetch-depth: 0` on the step-bodies job, with a comment naming the reason.
- **Prevention:** any job whose tests call `stamp_version.py` needs full history. The same class was found independently in the preflight Option R design review (lint job shallow); that spec now requires the adopter's lint job to fetch full history and gives the shallow case a clear message.

## 2026-12-12 — release.yml reads back stamped SHAs before the tag push, not after (immutable tags)

**Decision.** `release.yml`'s stamped-SHA read-back moved from after the tag push to before it, and now reads the commit about to be tagged (`git rev-parse HEAD`) with local `git merge-base --is-ancestor` instead of `gh api compare`. The examined>0 guard stays.

**Why.** Tags are immutable here (ruleset: no update, no deletion, no bypass), so a check after the push can only leave a permanent tag with no Release. Two ways it could: a tag-form `release/v3` branch (0 stamped SHAs) passes the old gate and fails the read-back, and a transient `gh api compare` error. Checked before the push, either failure tags nothing and the fix is to repair the branch and dispatch again.

**Why local git.** HEAD is the branch tip already on GitHub and the checkout is `fetch-depth: 0`, so "S is an ancestor of HEAD" establishes the same fact the API call did, with no network call and so no retry to bound. Covered by `tests/release_flow_workflows/test_push_credentials.py` (order, 0-SHA, ancestor and non-ancestor cases run against a throwaway repo).

**Source.** Final review of the branch, finding 1 (MEDIUM).

## 2026-12-12 — CI run 45185525186 (PR #199, names job) red by design

CI run 45185525186 (PR #199, 2026-11-23, `names` job) was red by design: it ran before the `NAME_DENYLIST` secret existed, to prove that a missing list fails. The check later moved laptop-only (see the 2026-11-23 entry "A laptop pre-push check refuses consumer names"). No action needed.

## 2026-12-12 — R3(a) also requires the called workflow or action to exist at the SHA (refines the byte-identical rule; RCA)

**Context.** The 2026-12-12 entry "Own inner calls and checkouts are SHA-stamped at release" says "the comment now means byte-identical to vN". That left a hole: R3(a) was specified and built as a diff between the pinned commit and the release commit, and a target that is absent at both ends has an empty diff. A ref `@<sha>  # vN` to a workflow or action that does not exist at that SHA passed `--check`, `--check --expect` and the stamp.

**Decision.** This **refines** that sentence: the comment now means byte-identical to vN **and present** at that SHA. `Gate._problem` returns "<target> does not exist at <sha> (R3a)" after the R2 checks (commit, ancestry) and before the diff, so an unknown or non-ancestor SHA keeps its R2 label. Under a tag anchor, when the target is also absent at the tag's commit, the message adds rule 4a's sentence ("new since vN; it ships with the next release: `make release-stamp VERSION=<next>`", one helper shared with the stamp's refusal); otherwise it carries `hint()`. `check()` and the sweep already call `Gate.problem`, so `--check`, `--check --expect` and the stamp enforce it together. README "What the gate checks" item (3) says so.

**RCA.** Symptom: a ref to a target missing at its SHA passed every check. Root cause: R3(a) was a diff, and absent equals absent. Why it was not caught: no fixture pinned a target at a commit where it is absent while the diff was empty. Fix: the clause above. Prevention: case 25 of `tests/run_stamp_tests.py`, sub-cases (i), (ii), (iv) red-then-green, (iii) and (v) as placement guards.

**Also in this change (wave 4b, unit B1).** Rule 4a: under a tag anchor the stamp writes the tag's commit for an invalid ref whose target exists there, and refuses the whole run, before any output line or file write, when a call targets something added after the tag (all such targets named). Migration: re-stamping v7.1.0 pins env-up.yml's 7 tag-form calls to ec8b54f.

## 2026-12-12 — Own inner calls and checkouts are SHA-stamped at release: supersedes tag-only pinning; owner answers Q1-Q8

**Context.** The 2026-12-12 entry "Release tags are immutable (ruleset + immutable releases) and own inner calls will be SHA-stamped" ruled that own inner calls become `@<full 40-char sha>  # vX.Y.Z`, written at release time. The plan `plans/2026-12-12-sha-stamp-inner-pins.md` works that out. It overrides one part of the 2026-12-10 entry "Own actions and workflows are pinned by exact tag only", whose RCA (a Dependabot-maintained SHA pin shipped an old release gate) stays true and shapes the design. Verified read-only: 11 own `uses:` lines and 30 own checkouts at `ref: ${{ env.WORKFLOW_VERSION }}` in 18 workflows; the repo allowed squash merges only.

**Decision.** What this supersedes (plan section 1.7):

- Part of 2026-12-10 "the checker refuses own SHA pins": its reasons (the stamp could not sweep a SHA; Dependabot maintained it) no longer hold. Its tie between the gate ref and `WORKFLOW_VERSION` is kept, through the `# vX.Y.Z` comment plus the tree rule.
- The reasoning at `scripts/check_pinned_actions.py:17-22` (owner rulings 2026-10-21 and R15 2026-12-05): a new action exists at S0, the commit just before the stamp.
- The promise at `ci.yml:175-178` that an unrelated PR is never failed by a release happening; between a release PR's merge and its tag, PRs that change released code are held (Q6b).
- The comment now means "byte-identical to vN", not "this SHA is tag vN". Docs keep the tag form `@vX.Y.Z`; a doc cannot know its own release's SHA.

The owner's answers, 2026-12-12:

1. **Q1, A.** Each release lands as one PR merged with "Create a merge commit", updated from `main` by merge only, stamped last and merged promptly. Merge commits were switched on the same day and read back as `allow_merge_commit: true`, `allow_squash_merge: true`, `allow_rebase_merge: false`. Ordinary PRs stay squash by convention.
2. **Q2, yes to both changes to the shared workflow checker.** (a) A repo may name its own verifier for pins back into itself; the checker skips its tag rule for those pins only, prints how many it skipped and which command covers them, refuses if that command is not in the local gate, and accepts the setting only from the repo the pins point into. (b) A pin back into the same repo at a commit that exists only in the local clone is read from the clone; a commit found neither locally nor on GitHub still fails.
3. **Q3, X.** A PR that adds a new inner call, or changes a callee's inputs together with its caller, is the release PR: feature commits first, then `make release-stamp VERSION=<next>`; round 1 pins the new call to the feature commit. No placeholder ref on `main`.
4. **Q4, include.** Unit B ships in the first stamped release: the same stamp and round write `WORKFLOW_SOURCE_SHA` for all 30 own checkouts, so a caller's SHA pin fixes both the YAML and the scripts it checks out.
5. **Q5, yes, applied.** Branch ruleset 29360578 "no branches named like a release tag" blocks creating `refs/heads/v[0-9]*`, no bypass; read back as active, target branch, rule `creation`, and proven by a refused probe push of `refs/heads/v0.0.0-probe` (GH013). It closes the checkout hole where `actions/checkout` resolves a bare ref to a branch before a tag.
6. **Q6, yes to both, (a) amended the same day.** (a) The first stamped release is cut straight after the build lands, as the first live run. The owner first chose a v7.1.1 with nothing else in it; once it was clear that `main` already held 12 unreleased commits since v7.1.0 (among them the release-publish Deploy-wait fix and the unadopted preconditions helper), the owner chose one release that carries everything, numbered by the release gate (likely a minor), over cutting an unstamped release first. (b) Every release is tagged in the same sitting as its merge; until then CI holds PRs that change released code (docs, tests and plans pass), and each held PR is updated or re-run after the tag.
7. **Q7, yes.** `release.yml` gains a `branch` input, default `main`, accepting only `main` or `release/v<N>`, so a backport goes through the release gate. Stated default: `release/v3` keeps tag-form inner calls until a v3.8.3 is needed (TODO item added).
8. **Q8, yes.** This repo's `zizmor.yml` policy for own refs becomes "hash", superseding fleet ruling 2 for this repo's own files only; the comment citing the ruling is rewritten.

**Why.** The ruleset is a setting an admin can switch off without a trace in the code; the stamp makes the pin true in the code itself. The layered stamp (round 1 at S0, round 2 at C1) is needed because `env-up.yml` calls `ensure-turnstile.yml`, which calls an action, so two levels need two layers. A squash destroys C1, hence Q1-A. Without Q2 the repo's own required gate would report `TAG_SHA_MISMATCH` on every stamped pin, since S can never be the tag's own commit.

**Rejected (plan 5.8).**

- Pin to the previous release: the 2026-12-10 failure by construction.
- Two commits with all refs at commit 1: fails for the two-level call chain.
- Keeping S when content is unchanged: SHAs drift apart and stop being explainable.
- S = last commit that touched P: a reader cannot check it.
- An extra tag or custom ref for C1.
- Local `./` refs.
- A comment form preflight does not parse (it reports a missing comment).
- Verifying a tree hash after a tag checkout at all 30 sites: fails closed, but a moved name breaks every caller, and it needs a step per site.
- Checking out at the OIDC `job_workflow_sha`, as `service-alerts.yml` does: exact and stamp-free, but 10 of the 18 workflows would newly need `id-token: write` from every caller, a major release by this repo's rule.
- Q1 B (two squash PRs per release) and C (`release.yml` builds and tags off `main`); Q3 Y (placeholder ref).

## 2026-12-12 — Workflow contract PR-5: the preconditions helper, shared probe, default_check

PR-5 of the workflow contract (plan `plans/2026-12-11-workflow-contract.md`, units R2, I2, R5, and the generator side of C7.1 and C7.2).

**What landed.** The run-time helper `actions/preconditions` (`action.yml`, `check.sh`, `lib.sh`, `docs/preconditions.md`) with no adopter: no workflow calls it and `.github/workflows/` is untouched. Its tests, `tests/run_preconditions_tests.py`, run under `make step-bodies`. `catalog.json` gains the action's entry; `actions/preconditions/contracts.json` is unchanged because no workflow is adopted.

**The shared probe.** `probe_permissions <token> <url> <permission...>` lives in `actions/preconditions/lib.sh`. env-up's `testperms` is now a call of it with the project URL; its output and its `TP_ERR` texts are unchanged (`tests/run_env_up_tests.py` pins them and stays green untouched). Two differences: a 200 that is not the expected JSON now returns 1 with a `TP_ERR`, where it used to fail inside `jq` with none; and each probe call is capped by curl at 10 s to connect and 30 s in all (code review), so env-up's doctor gives up on a hung API after 30 s instead of at the job timeout. Also from the code review: under `strict`, a re-ask may replace a proven `missing` only with `granted`; a re-ask that fails to answer keeps the `missing`.

**`default_check` (C7.2).** The helper only receives `PC_CHECK`, already resolved, and could not tell the workflow's default from the caller's choice. `parse_contract` now carries `default_check` (the `default:` of the `precondition_check` input, `warn` or `strict`, else `null`) and `contracts_json` copies it. The helper's effective setting is `PC_CHECK` when not empty, else `default_check`; it stops on effective `warn` with a `strict` default and an empty reason. This holds under every answer to PR5-Q2.

**Own entries only (C7.1).** See the entry "2026-12-12 — contracts.json lists each workflow's own entries only" for the decision and its reasons; nothing of it is restated here. `contracts_json` now leaves out every entry that carries `via`.

**RCA for the flattening.** Symptom: a caller's list in `contracts.json` held its callees' entries, unmarked, so a caller's `mode: requires` step would have probed its callees' needs and a caller with two jobs calling one callee listed `bundle-read` twice. Root cause: `contracts_json` wrote the traced list, and `_runtime_entry` dropped `via`. Why it was not caught: R1b's `contracts.json` cases fed `contracts_json` a hand-built dict and never a traced contract (`tests/run_gen_catalog_tests.py`, the cases of "contract block: nested trace, digest, contracts.json"), and the real file holds no entry yet. Fix: one filter in `contracts_json`. Prevention: cases N1-N3 (red first, then green) build contracts with `parse_contract` on the nested fixtures; N5 pins that a hand-written `via` is an unknown key, which is what makes the filter safe.

**Merge ruling (owner, 2026-12-12).** The dispatcher may squash-merge PR-5 once the critic returns SHIP and every PR check is green, with no further owner ask. Source, as the dispatcher states it: the owner typed the ruling in the dispatcher's session on 2026-12-12. It changes nothing the permission system asks for at merge time.

**Held.** R5's held tests stay red until I4 (they name `contract-drift`, `release.yml` and the `preconditions-selftest` job, none of which exist). The assertion that `tests/run_preconditions_tests.py` runs under a target of `make ci` is unheld and turned green with the `Makefile` line.

## 2026-12-12 — contracts.json lists each workflow's own entries only (plan C7.1; built in PR-5)

**Decision (design only; the code change is PR-5's):** `actions/preconditions/contracts.json` lists each workflow's OWN `requires` entries. The entries the generator traces from a callee through a nested `uses:` stay in `catalog.json`, with `via:`, and are left out of `contracts.json`. Spec text: `plans/2026-12-11-workflow-contract.md`, build-readiness item C7.1.

**What was true before.** `contracts_json` in `scripts/contract_block.py` wrote the whole traced list and dropped the `via` mark, so a caller's list held its callees' entries with nothing to tell them from its own, and a caller with two jobs calling one callee held one id twice. Reproduced on the fixtures `nested-caller.yml` and `nested-callee.yml` on 2026-12-12. The real file holds no entry yet and no tag contains the commit that added it, so no release carried such a list. PR-4's review raised it (critic Q9); no earlier decision asked for the flattening.

**Why own entries only.**
- Each workflow already checks its own needs, in its own job, after its own login. With the flattened list a callee's need is asked twice.
- A callee's guard probed in the caller's job would stop the caller, under `warn` too, for a destructive step that lives in another job.
- A callee's `when_state` and `report` entries would be counted in the caller as "left to a `mode: one` step" the caller does not have.
- The generator's placement rules read the workflow's own block. The run-time file now holds exactly what the generator checked, so one step cannot have two answers.
- The traced list is partial by design: an entry whose identity, `{x}` or `when` key is not passed down as a plain input is dropped and the caller is marked `complete: false`.

**What `mode: requires` selects.** From the named workflow's own list only: the entries of the named identity that have no `when_state` and are not `report` entries. The rule is the same in a caller and in a callee. A caller with no own entry has `requires: []` and no `mode: requires` step.

**Dedupe rule.** Nothing is merged anywhere. Inside one workflow's list in `contracts.json` an id is unique (the generator already fails on a repeat) and the helper stops on a repeat instead of taking the first. In `catalog.json` two traced entries may share an id and a `via`; a reader matches them by content (`identity`, `permission`, `resource`, `when`), never by id.

**Rejected.** Keeping `via` in `contracts.json` and filtering in `check.sh`: the filter would be needed in every place the helper reads the list, one missed place is a silent extra probe, and nothing at run time uses a traced entry. Flattening and dropping repeats by id: two callees can use one id for two different permissions.

**Left open, for the owner (plan, "PR-5: owner questions").** Whether a chain workflow should check all its callees' permissions at its start, and whether a caller's `precondition_check: warn` reaches the workflows a chain calls. Neither blocks PR-5.

**Tests owed with the change:** N1-N5 (generator side) and P1-P7 (helper side), named in the plan's Phase B amendments 6 and 7.

## 2026-12-12 — release-publish: Deploy wait is one shared deadline bounded by the job timeout (F-058)

**Symptom.** release-publish reported `published-deploy-failed` ("timed out after 15 min") for a service whose Deploy run later succeeded (fleet finding F-058). The Deploy had to run its own Tests job first and took longer than 15 min.

**Root cause.** `publish.py` gave each Deploy wait a fixed `DEPLOY_TIMEOUT_S = 15 * 60`, sized from the 10 min measured for a Deploy that does not run Tests (n=59). Each rerun got a fresh 15 min, so the worst case was retries x wait.

**Why it wasn't caught.** The tests pinned the 15 min figure itself (`test_deploy_timeout` asserted 15-16 min) and only a never-completing run, never a slow run that does complete. The measurement predated Deploys that run Tests.

**Fix.** The wait is one SHARED deadline across the first wait and every rerun: `DEPLOY_TIMEOUT_S = JOB_TIMEOUT_S (55 min) - SAFETY_MARGIN_S (5 min) - proof worst case (health/assets, ~3.8 min) - the last poll's overshoot (sleep + API call) - one spare API call`, about 45 min. A shared deadline (not per attempt) because three per-attempt waits at that size would outlive the job and the 60 min App token. `WORST_CASE_S` is now ~50 min (< 55, still test-pinned). On expiry the status is `published-deploy-failed` with "timed out ... all attempts together". Tests added: a Deploy completing after 22+ min is LIVE; a rerun after a long wait gets only the remaining time.

**Prevention.** Tests now cover a slow-but-successful Deploy and the shared deadline; `test_slot_chaining` (tests/release_flow_workflows/test_workflow_shape.py) reads `JOB_TIMEOUT_S` from publish.py and asserts all six publish-N `timeout-minutes` equal it, and `WORST_CASE_S < 55 min` is asserted in two test files. Review follow-up: a rerun is never started with under `MIN_RERUN_S` (10 min) of budget left (it would be abandoned and might still go live), and the deadline starts at the top of `publish_repo`; `DEPLOY_TIMEOUT_S` = 2695 s, `WORST_CASE_S` = 3000 s (50 min).

## 2026-12-12 — Release tags are immutable (ruleset + immutable releases) and own inner calls will be SHA-stamped

**Context.** Since v6.8.2 this repo's own inner calls are pinned by exact tag, not SHA (2026-12-10 "Own actions and workflows are pinned by exact tag only"): a Dependabot-maintained SHA pin had shipped an old release gate, and `stamp_version.py` could only sweep the `@vX.Y.Z` form. A consumer's security review (2026-12-12) pointed out the cost of that choice: a caller that pins `release-plan.yml` by SHA still runs `actions/check-release-gate@v7.1.0` inside it, with the caller's GitHub App token. The repo had no tag ruleset and immutable releases were off, so anyone with write access could move `v7.1.0` and the moved code would run with that token. Verified read-only on main `ead5b64`: 11 own-repo `uses:` lines are tag pins (release-plan.yml, rotate-external-secret.yml, ensure-turnstile.yml, sync-bundle-key.yml, and 7 in env-up.yml), `rulesets` was `[]`, immutable releases `enabled: false`.

**Decision (owner, 2026-12-12): do both.**

1. *Done now, repo settings:* a tag ruleset "release tags are immutable" (id 29344566) on `refs/tags/v*` blocks deletion, update and non-fast-forward with no bypass list, and immutable releases are enabled (read back `enabled: true`). A published `vX.Y.Z` can no longer be moved or deleted, so a tag pin now names fixed code. Not tested by moving a real tag: a probe tag would itself be undeletable.
2. *To build:* `stamp_version.py` stamps each own-repo inner call as `@<full sha>  # vX.Y.Z` at release, so the pin holds even if the repo settings are later changed. This needs the inner calls to point at a commit that already holds the stamped code (the release commit cannot name its own SHA), and `check_pinned_actions.py` must then accept an own SHA pin that carries a matching version comment, reversing part of the 2026-12-10 rule. Designed in its own plan; nothing changes in workflow files in this entry.

**Why both.** The ruleset closes the hole today with no release, but it is a setting an admin can switch off without a trace in the code. The SHA stamp makes the pin true in the code itself, which is what a caller reads when it audits a pin. The 2026-12-10 failure (a stale SHA) is avoided because the stamp writes the SHA at release time from the same sweep that writes the tag, instead of leaving it to Dependabot.

**Also recorded here.** TODO item "release-publish fixed Deploy wait" (same branch): `release-publish` waits a fixed 15 minutes for the Deploy run, which times out when Deploy has to run Tests itself.

## 2026-12-12 — Contract-block parser, contracts.json and catalog keys land with no adopter (I1b, PR-4)

The contract-block parser, the `contract` catalog key, the `probe_types` and `contract_checks` top-level keys and `actions/preconditions/contracts.json` land in PR-4 (unit I1b) with no adopter: no workflow carries a block yet, so every workflow shows `contract: null`, `probe_types` is empty and `contract_checks` is `{drift_rules: null, passed_digest: null}`.

Why now: the parser, the fail-loud rules (unknown keys, `{x}` naming no input, guard and recovery rules, `mode: one` and verdict-step placement, `workflow:` equals the file, the zero-entry rule, `contracts_path`) and the generated `contracts.json` are what the helper action (I2) and the drift gate (I3) are built against. Landing them first, with the red tests of R1b, means those units start from a settled catalog shape and a checked file instead of a guess. Shipping with no adopter keeps the PR free of behaviour change for every consumer: the only new tracked artefact is `contracts.json`, whose content is the empty shape.

Choices a later session should not reopen:
- `PROBE_TYPES` ships empty. A row arrives with the first adopter, because a row's status is a claim backed by evidence (plan section 5). The tests pass their own table.
- `RECOVERY_WORKFLOWS` ships as `("rollback-service",)` (plan section 1: "starts as `rollback-service` alone"); `parse_contract` takes it as the keyword `recovery_workflows`, like every other table (build-readiness C6). `recovery_path` is true exactly when the workflow is in that table; the earlier "or an effect carries `unguarded_reason: recovery-path`" form was dropped, the plan does not support it (`workflow_errors` already rejects that reason outside the table).
- `gen_catalog.contract()` only parses; validation (`workflow_errors`, `contracts_path_check`) runs in `build_all()`. Every finding, including a `ContractError` from `parse_contract` (unclosed or second fence, a `requires` item that is not a map), becomes an `::error::` line naming the workflow, nothing is written, and the exit is 1. PR-4 review fixed the second kind, which had been an uncaught traceback. Review 2 closed the rest of the class: a list or a map where one value belongs (`type: [secret]`) is rejected once, at parse time, in `extract_block`, and a checker that exists but cannot be imported is an `::error::` line, not a traceback; each of these, and the YAML, fence and mapping findings, has a generator gate asserting rc 1, the `::error::` line, and both generated files unchanged. Known exceptions (review 3, all in `TODO.md`): a nested callee's `when` that is not a map still ends in a traceback (rc 1, nothing written: fail-closed, not an `::error::` line); a composite-action block's parse errors are dropped by the "not supported yet" check; `guards_destructive` is not checked to be a boolean.
- A contract block in a composite `action.yml` is an error for now; action contracts and their `contracts.json` section (`actions: {}`) come with the first adopted action.
- The checker seam catches only `ModuleNotFoundError` whose `name` is `check_contract_drift`, so a broken checker is never read as "no checker".

Deferred, on purpose: R1c/I1c, the two placement rules that need a login step ("a `mode: requires` step after its login", "a `mode: inputs` step before it"). They need the login steps from `command_calls.reach()` and the generator holds no matcher for the auth action, so they wait for it. The helper-outputs list reads `actions/preconditions/action.yml` once I2 creates it and falls back to the three fixed names (`result`, `http`, `results`) until then.

## 2026-12-11 — GAR permission probe: only a 200 whose JSON lists the permission is a grant (RCA, I0)

**Owner plan:** the workflow-contract plan (2026-12-11), unit I0 (with R0's tests), released alone as PR-1. The release type is asked at release.

**RCA.**
- **Symptom:** on the two GAR workflows (`cleanup-gar-images`, `retire-gar-packages`) the step "Verify permission to toggle immutability" could record `can_update=true` when the permission check was REFUSED. A 403 whose error text says "Permission 'artifactregistry.repositories.update' denied" counted as a grant; so did a 200 that is not JSON but mentions the name.
- **Root cause:** the step took the whole response as text and ran `grep -q 'artifactregistry.repositories.update'` on it, with no HTTP status. The permission name appears in the error message of a refusal, so the grep matched the refusal. A grant must be a 200 whose JSON lists the name.
- **Why it wasn't caught:** the step tests stubbed curl with only two bodies, the granted JSON and `{}`. No test gave the stub a status code, an error body that names the permission, or a body that is not JSON.
- **Fix:** both steps capture the response in the form of `testperms` (`actions/env-up/lib.sh`): `-w '\n%{http_code}'`, split into status and body. Only status 200 plus a body that `jq` can read and whose `.permissions` list holds the name is a grant. Any other status, and any body `jq` cannot read, goes to the existing "missing" branch. A curl failure still fails the step. No message text changed: messages A and B and retire's error stay byte for byte on 403, 5xx and non-JSON, and no line naming the HTTP status was added. `run_perm_step` in `tests/run_step_tests.py` gained `http`, `body` and `transport_fail`.
- **Prevention:** `gar_probe_cases` in `tests/run_step_tests.py` covers a 403 naming the permission, a 200 naming it off the list, and a 200 that is not JSON, in both workflows and in both cleanup states. It also pins the unchanged outcomes (403 and 5xx without the name, transport failure, cleanup's three outcomes with their text byte for byte, the policy-step paths that run no probe). The group-0 behaviour (the probe becomes a helper step) is written now as HELD red tests behind the new `tests/held.py` marker, which counts and lists them on every run and fails when one turns green with its marker still on or names a unit that is no longer open.

**Accepted limits (reviewed, no change):** `jq -e` judges only the last JSON value of a body, so a 200 holding two JSON documents with the grant in the second would pass; Google does not answer that way. A missing `jq` reads as "missing" with the usual message, because adding a "jq not found" line would be new text; both workflows run on `ubuntu-latest`, where `jq` is installed, and retire gains this `jq` dependency.

**Trade-off accepted:** a probe answer that is not a clean 200 grant is now a "missing" for both workflows, so cleanup degrades (locked) or warns (unlocked, `enforce`) on a transient 5xx, as it already did for an unmatched body. Retire fails closed on it, as it already did.

**CodeQL alert 27 (`py/clear-text-logging-sensitive-data`), fixed in code (owner chose a code fix over dismissal, 2026-12-12):** this PR routes every harness `check()` through `held.record()`, so all failure details meet at one `emit(f"  FAIL {name} {detail}")` line. CodeQL traced one flow into it: the source is `tests/run_gen_catalog_tests.py:248`, the `key_recipients` record (a dict with a field named `secret`, which holds a secret NAME, not a value) passed as the detail of "the recipient's secret follows the repointed key". The fix is at the source. A first attempt (the record's field names plus a `repointed` boolean) still raised the alert, because CodeQL marks anything read under a key containing "secrets" (`get("distribute-env-secrets")`) as sensitive, including its field names. The detail is now a fixed text naming the expected value, plus "(record missing)" when the record is absent; nothing read from the record reaches the log. The sink, `held.py`, is unchanged and no suppression was added. The ten alerts dismissed on 2026-12-10 ("used in tests") stay dismissed; they had no shared sink.

## 2026-12-11 — Workflow contract: documentation page and status table (docs only, nothing released)

**What:** added `docs/workflow-contract.md`, the consumer-facing page for the workflow contract, with a status table (one row per part, all `planned`), a link from `README.md` and from `docs/PLATFORM.md` section 7, and `workflow-contract` in the standalone-page set of `scripts/check_docs_coverage.py` (the page has no workflow or action of its own).

**Why:** the design and the owner's rulings are in [Workflow contract: each workflow is a function (owner rulings Q1-Q7, build go)](#2026-12-11--workflow-contract-each-workflow-is-a-function-owner-rulings-q1-q7-build-go) (2026-12-11, this file). Documentation comes before the red tests and the code, so consumers can read what is planned, and the status table keeps the page honest: a row has three states (`planned`, `on main, not yet released`, `released in vX.Y.Z`): the pull request that ships a part sets `on main, not yet released`, and the release commit that cuts the tag sets `released in vX.Y.Z`, so no row names a tag that does not exist. Nothing in the page is in a release yet. No workflow, action, catalog or test changes here.

**Owner rulings taken during the page's review (2026-12-11, plan revision 9, refreshed here):** (1) Q3 applies now, to every reusable workflow: a release in which any workflow starts needing a permission it did not need before is a major release, with no wait for contract blocks; README Versioning and `docs/PLATFORM.md` section 7 say so. (2) When the PR-time checker rule ships, its status row names the copy a consumer takes, `scripts/workflow_preflight.py` at an RW tag. Also corrected: five workflows (not four) take `service_account` as optional.

## 2026-12-11 — zizmor: excessive-permissions is hidden by the default persona; PR-2 gates it (owner ruling)

**Ruling (owner, 2026-12-11): widen PR-2 so `excessive-permissions` is an active check.** While confirming the zizmor audit for the grant fix, a positive control showed that `make zizmor` (default persona) reports NOTHING for `permissions: write-all`, at workflow level or on the job, in a `workflow_call` workflow (zizmor 1.31.1). The rule is hidden as a pedantic finding. So "zizmor is green" never covered grants. With `--persona pedantic` the same tree has 31 findings (auditor gives the same 31 plus other rules).

**Mechanism.** zizmor has no per-rule persona, so `make zizmor` now also runs `scripts/zizmor_excessive_permissions.py`: a second run with `--persona pedantic --format json`, filtered to `excessive-permissions` findings that `zizmor.yml` does not ignore. Every other pedantic rule is dropped, so none can fail or add noise. It prints how many files it examined and refuses 0. Two fixtures in `tests/fixtures/zizmor-excessive-permissions/` (`write-all` at workflow level, and on the job, both `workflow_call`) are a positive control: if either is not reported the script exits 1 ("gate is INACTIVE"), so the check cannot go quietly inactive again.

**Resolution of the 31 findings.** 27 are relocations: in 23 workflows the grant sat at workflow level (id-token, deployments, packages, or contents: write for release) and is now in the job's own block with the same scope, so the effective grant is identical and no caller is affected; `permissions_source` in the catalog moves from workflow to job. `env-up.yml` is also a relocation, not a removal: five of its jobs call reusable workflows whose jobs declare `id-token: write`, so the caller job must keep it (a caller's grant caps the callee); those five jobs (f6-service-accounts, f5-wif-link, f7-deploy-scope, f8-secrets, domain-mappings) now carry it, and the other jobs (f9-environments, turnstile) no longer inherit it, which narrows them; that is safe because their callees `repos-environments.yml` and `ensure-turnstile.yml` at `v7.1.0` (the pin env-up uses), and the `ensure-turnstile` action, have no OIDC or gcloud use and declare only `contents: read`. 4 are waivers in `zizmor.yml` for `ci-go.yml` and `ci-node.yml`, as `file.yml:line` entries so a later `write-all` on any other job is still reported: their badge jobs have no permissions block on purpose and inherit the caller's grant (2026-08-11); a top-level block would cap them below the caller's grant and break the badge push. `undocumented-permissions` and `anonymous-definition` are untouched.

**Why it wasn't caught earlier.** The rule was hidden by the default persona, and a green `make zizmor` was read as "grants audited".

## 2026-12-11 — catalog: declared_permissions is the effective GITHUB_TOKEN grant, with permissions_source (RCA)

**Symptom.** `catalog.json` reported `declared_permissions: inherits-caller` for a job that has no `permissions:` block of its own, although its workflow sets a top-level `permissions:`. A caller reading the catalog (and `AGENTS.md`) concluded the job takes whatever the caller grants, and could grant less than the job really runs with.

**Root cause.** `scripts/gen_catalog.py` read only the job's own block (`job.get("permissions", "inherits-caller")`) and never the workflow-level one. A job with no block of its own gets the workflow's top-level grant, not the caller's, so the string was wrong for every such job.

**Why it wasn't caught.** No test covered the grant fields, and the catalog check only compares the generator's output with the file, so a wrong rule regenerates cleanly. `AGENTS.md` described the wrong rule and reviewers read it as the contract.

**Fix.** `declared_permissions` keeps its name and now holds the EFFECTIVE grant: the job's own block, else the workflow-level block, else `inherits-caller`. A new sibling key `permissions_source` (`job`, `workflow` or `caller`) says which. The key set only grows by one, but the VALUE of `declared_permissions` changed for jobs with no block of their own: 39 of 72 catalog jobs changed value from `inherits-caller` to a grant; after the relocation above, 13 jobs take their grant from the workflow block, 57 from their own job block and 2 from the caller (the two badge jobs), counted from `catalog.json`. Readers of the key inside this repo are `AGENTS.md` only (reworded first); readers in consumer repos are UNVERIFIED, so the release note must say in words that the value changed. `permissions: {}` is kept as a grant of nothing, not as `inherits-caller`.

**Prevention.** `tests/run_gen_catalog_tests.py` pins the three sources, the empty block and the scalar form, and that every catalog job carries `permissions_source`. The red and the green land in one PR.

## 2026-12-11 — Re-vendor workflow-preflight: rw_pins version groups and holds

**What:** re-vendored `scripts/workflow_preflight.py` and `scripts/test_workflow_preflight.py` from the
canonical checker at claude-config `a0bc43f9` (checker hash `97b9a2cfdd1a`). `hookaudit.py`, `test_hookaudit.py`
and `laptop_status.sh` already matched canonical (no diff). The canonical change is the `rw_pins` config
(version groups and holds for pins of this repo's reusable workflows, with their finding codes); 862 lines
added, 13 removed across the two files. No other canonical change is in the range (`git log` over the
scripts path between the base and head commits lists only this change's syncs).

**Why:** keep the vendored copy equal to canonical, so this repo's gate runs the same rules as the fleet and a
consumer that adopts `rw_pins` is checked by the same code.

**Verified:** `lint --offline` with the canonical checker before and after (base and head commits extracted)
gives byte-identical output on this repo (50 workflows, 236 uses, 0 findings): this repo's config has no
`rw_pins`, so no verdict changes. `make ci` green, including `names`. `vendor.sh --check`: 5 compared, 0 drifted.
No input contract changes, so no tag and no release.
## 2026-12-11 — Workflow contract: each workflow is a function (owner rulings Q1-Q7, build go)

**Why:** the owner's model (2026-12-11) is that each reusable workflow is a function: the inputs at the
top are its contract, the workflow checks that the login it was handed can do what it needs, and one
optional input carries any exception. The 13 free-text `# Required IAM` comments could not be read by
a tool, two GAR probes trusted an error body, and `catalog.json` misreported 39 jobs' permissions.
Plan: [plans/2026-12-11-workflow-contract.md](plans/2026-12-11-workflow-contract.md) (revision 8;
first committed here at revision 5 after four critic rounds, refreshed to revision 8 the same day: the
build-readiness decisions and the companion secret-read plan's ask 4, which its owner confirmed). The
owner answered Q1-Q7 and gave the build go on 2026-12-11.

Owner rulings (the owner's answer in brackets; Q4, Q5 and Q7 were "ok" to the recommendation):
- Q1 (A): each workflow's needs are written as a fixed-shape contract block in its header comment,
  replacing the free-text comments; the generator fails on a malformed block or on a need with no
  check step.
- Q2 (B): the override is `precondition_check` (`strict` or `warn`) plus `precondition_check_reason`,
  the same name on every workflow.
- Q3 (A): a release in which a workflow needs a new permission is always a major release, accepting
  that at least 1 release in 12 would have been one.
- Q4 (ok, B): a check guarding a step that could stop halfway can never be turned into a warning; it
  ships switched off outside the two GAR workflows and is switched on in that workflow's strict major.
  A permission check never stops a rollback (recovery list: `rollback-service` only; additions are the
  owner's call).
- Q5 (ok, B): `warn` to `strict` is one major per group, 7 in all, each gated on every calling consumer
  reporting at least one clean real run with the number of runs examined.
- Q6 (B): a least-privilege real-run pilot on the 3 secret-reading workflows, as its own plan, after
  their group ships, in a sandbox project the owner provides.
- Q7 (ok, A then C): Cloudflare, R2 and npm needs are declared plus a valid-token check; a read probe is
  added only where a real failure has been recorded.

**Alternatives rejected:** a second contract file per workflow (two files to review, drift); a GCP-only
override name; minor releases for new permissions; one big strict switch at the end.

## 2026-12-11 — Consumer C's rehearsal without the paths_ignore workaround is green; TODO closed

**Closes** the TODO "v6.0.0 ci-green `paths` allowlist: consumer C removes its `paths_ignore: ["**"]`
workaround and re-runs its rehearsal".

**Evidence (read back by devops, 2026-12-11):** consumer C's release rehearsal run 48681712660 is green: every
stage passed, publish-1..6 were skipped, and its own read-back found zero writes. Its reusable jobs ran at
`babcbe6c`, which is `v6.9.1`'s commit. The run's head commit `8457368` is ahead of `f76edd7` (2026-12-10),
which dropped the four `changelog-hygiene` `paths_ignore: ["**"]` entries. So the rehearsal ran without the
workaround.

**Correction to the TODO wording:** "dropped all four" was true only for those four. The issuer's `tests.yml`
entry kept a different `paths_ignore` (`["**.md","docs/**"]`) until consumer C moved to v7.1.0 (its root
commit `b3bc1b7`). Under v7.0.0+ that would have been a config error. That move voids the rehearsal for the
next real release, which re-rehearses on v7.1.0 (the consumer's own gate, not an RW item).

## 2026-12-10 — Deploys take bundle key names from the committed secret-keys.txt, never the bundle (RCA, v7.1.0)

**Owner, 2026-12-10:** build it now, keep the 2026-12-08 ruling, no IAM change. Released as v7.1.0
(an added input with a default; the manifest stays informational).

**RCA.**
- **Symptom:** consumer C's stage deploy (one service's `stage.yml` run 48581453947, RW v6.9.1) failed
  PERMISSION_DENIED at `deploy-cloud-run` step "Read bundle key names".
- **Root cause:** that step (and its copy in `cloud-run-update`) ran `gcloud secrets versions access`
  on the env bundle as the DEPLOY identity, only to list key names for `config-manifest.json`.
  Consumer C's stage bundle policy grants accessor only to the run SA (+ deployer/rotator) as the
  2026-12-08 ruling requires, so the deploy was correctly refused. The ruling had logged this
  step as the one place the workflows still broke it ("Not done yet" item, backlogged).
- **Why it wasn't caught:** the step tests stub gcloud to succeed, so they never modelled a deploy
  identity without accessor. No consumer ran the ruling's exact IAM until 2026-12-10.
- **Fix:** both workflows take a new input `secret_keys_file` (default `deploy/secret-keys.txt`,
  the same file and default as `sync-bundle-key`). The step reads key names from the caller's
  checkout with no gcloud call. The parse matches `scripts/deploy_env_lint.py` (strip, skip blank and
  `#`); a non-name line (e.g. a pasted `KEY=value`) is skipped with a warning and never printed. A
  missing file is a notice, not a failure, because the names were informational. An absolute
  path, a `..` path or a symlink is refused. `cloud-run-update` now also checks out the caller
  when `env_secret` is set, not only when `env_file` is.
- **Prevention:** `bundle_key_cases` in `tests/run_deploy_env_tests.py` (also run for
  cloud-run-update) runs the step against a gcloud stub that returns PERMISSION_DENIED and asserts
  no gcloud call. It also asserts statically that no step of either workflow contains
  `secrets versions access`, so a key-name read cannot come back unnoticed.

**Trade-off accepted:** the manifest's bundle rows are now "the keys the sync writes", not every
key in the bundle. Keys only the rotator writes are absent. Listing them would need the value
read the ruling forbids. Documented in `docs/runtime-config.md` item 3 and `docs/deploy-cloud-run.md`
§ Manifest. The "Pin env bundle" step still runs `gcloud secrets versions list` (metadata only, no
value), which the ruling allows.

This closes the 2026-12-08 ruling's "Not done yet" line. The old entry is not edited.

## 2026-12-10 — release-flow v7.0.0: services.json ci[].paths_ignore is a config error (owner ruling)

**Context.** Since v6.0.0 ci-green reads each workflow's push path filter (`on.push.paths` /
`on.push.paths-ignore`) from the workflow file at the listed sha. The services.json `ci[].paths_ignore`
field stayed optional, and when declared it had to equal the file exactly. Its only remaining effect
was a second place to state the filter, one that could disagree with the file. Consumer C's
rehearsal failed on exactly that mismatch; it has since dropped all four of its declarations.

**Decision (owner ruling 2026-12-10, "Error now").** Any `paths_ignore` in a `ci` entry, any value
including `[]` and `["**"]`, is a config error: "drop paths_ignore; the workflow file's
on.push.paths-ignore is read". A `ci` entry now allows only `workflow`, and `Service.ci` is a
tuple of file names. ci-green always reads the file. The declared-vs-file comparison and its test
are gone. The fake's per-workflow filter moved from the config fixture into
`fake_github.FILE_PUSH`.

**Why an error and not a silent ignore.** An ignored field would let a consumer believe its
declaration still meant something. `config-check` already runs offline, with no token, on the
release PR (`release-pr-check.yml`), so the mistake fails there rather than mid-rehearsal.

**Breaking, so v7.0.0.** It narrows the services.json input contract. Nothing else rides along: the
queued "strict_values default-on next major" carry-over was stale (default-on since v4.0.0,
`sync-bundle-key.yml`).

**Migration trap: base-config order.** `release-pr-check` reads services.json from the BASE commit.
So a consumer must drop `paths_ignore` in one PR on its v6 pin, then bump to v7 in a later PR.
Done in a single PR, the v7 check rejects the base config. This is written up in
`docs/release-flow.md` "Upgrading to v7".

**Alternatives rejected.** (a) A deprecation warning in v6.x first: the owner ruled "error now", and
the field already fails loudly when it disagrees with the file. (b) Keep the field but require `[]`:
that keeps a meaningless knob in the contract.

Plan: `plans/2026-12-10-v7-reject-paths-ignore.md`.

## 2026-12-10 — env-up doctor: gcloud run's 'Cannot find service [X]' means missing, not CANNOT-VERIFY (RCA)

**RCA.**
- **Symptom:** a consumer's env-up stage run failed in `doctor (gcp)` with `B6 CANNOT-VERIFY service issuer …: ERROR: (gcloud.run.services.describe) Cannot find service [issuer].` while rebuilding stage from empty, the exact case B6 exists for (F7 creates the service). Every later job skipped.
- **Root cause:** `missing()` in `actions/env-up/lib.sh` matched only `NOT_FOUND|was not found|not found`. gcloud run reports an absent service as `Cannot find service [X]`, so an absent service read as "I may not look" and B6 failed instead of going on to the act-as check. The verdict's V3 shares the helper and would have said CANNOT-VERIFY too.
- **Why it wasn't caught:** every fixture used a synthetic `NOT_FOUND` stderr, not gcloud's real wording, and the spec's table said "is `NOT_FOUND`", which reads like a literal string. No run had yet started from an empty project with the doctor on.
- **Fix:** the spec (`docs/env-up.md`, above the B-check table) now defines `NOT_FOUND` as "gcloud says the resource is absent, whatever its wording" and names `Cannot find <kind> [<name>]`; `missing()` also matches `Cannot find [a-z -]+ \[`. New tests use the real stderr from the failed run for B6 (pass, and fail-on-policy) and V3; three were red before the fix (129 checks, 3 failed), all green after.
- **Prevention:** TODO: fixtures carry real gcloud stderr per resource kind (services, jobs, secrets, service accounts, domain mappings), captured from live runs, instead of a synthetic `NOT_FOUND`.

The `Cannot find` wording for kinds other than a service (jobs, domain mappings) is inferred from the same gcloud run phrasing, not observed.

## 2026-12-10 — Consumer security findings F-052..F-055: CodeQL on, preflight caches check, deploy build cache opt-in, secret_scanning register key

**Context.** A consumer ran CodeQL and zizmor on its repos and reported four findings whose fix
belongs here (fleet register F-052..F-055). The owner asked for them to be fixed as code
hygiene, not suppressed. Plan: `plans/2026-12-10-security-findings-f052-f055.md`.

**Decisions.**
- **CodeQL default setup is ON for this repo** (owner, 2026-12-10). The first analysis raised 26
  alerts. Six are F-052 (the vendored `workflow_preflight.py` and its tests). The rest were
  triaged: `actions/env-up/register_facts.py:92` renamed (`ts_secret_repo` held a repo name, never a
  secret; nothing ever leaked); 13 test-helper alerts dismissed "used in tests" (a generic
  `check()` printing fixture detail, temp-dir fixture writes); 5 `incomplete-url-substring`
  alerts dismissed "false positive" (they assert on log text, they sanitise no URL); the
  `sync-bundle-key.yml:221` `toJSON(secrets)` alert dismissed "won't fix" (F-053, by design).
- **F-052:** fixed by restructuring in the canonical preflight, then re-vendored: the
  `secrets-named:` line is now `named-slots:`; the call/contract keys that fed `finish()` were
  renamed off secret-like names; the callee cache write goes through `write_public_cache()`; test
  fixtures renamed. The `SECRET_VALUE` canary stays on purpose. **Proof is the alerts closing on
  the next analysis of main**, not the tests; until then F-052 is unverified. **Result (2026-12-10,
  analysis of a3b58b7):** #14, #25, #26 (shipped code) and #13 closed as fixed; #10-#12 (test
  fixture writes) stayed open and were dismissed "used in tests" (owner ruling). 0 open alerts.
- **F-054: a build cache restored in a publish/deploy job is a finding.** New preflight check
  `caches` (PUBLISH_CACHE / UNRESOLVED / WAIVER_INVALID). A publish job is the owner's
  definition: `id-token: write`, or `packages: write`, or `contents: write` plus a tag/release step,
  or a docker push / gcloud deploy step; job permissions win, else workflow permissions. It keys on
  job permissions and steps because zizmor's `cache-poisoning` keys on release triggers, which a
  `workflow_call` body never has. Enforced here (`caches.enforce: true`).
- **The five deploy workflows turn the build cache off by default** (owner Q-A, option A): new
  input `build_cache` (default false) gates buildx `cache-from`/`cache-to`, setup-node `cache:`
  and `package-manager-cache`, and the node_modules `actions/cache` step. setup-node v7.1.0
  caches automatically when package.json names npm (`package-manager-cache` defaults true,
  read from its action.yml at the pinned SHA), so the worker deploy needed the gate too though it
  had no `cache:` line. The three buildx jobs are waived as UNRESOLVED in
  `.workflow-preflight.json`: the value is decided by the caller at run time. zizmor's
  `cache-poisoning` ignore for deploy-cloudflare-pages stays (it reads steps statically; reason
  updated). Callers lose cache speed until they opt in. Minor release.
- **F-055: `settings.secret_scanning` in the repos register** drives secret scanning and push
  protection together. Absent: enabled for a live public repo, no opinion for a private one
  (needs a paid licence; an explicit `true` there fails the apply loudly). Missing live
  `security_and_analysis` is `cannot-verify` (reported through the existing `unsupported` verb),
  never drift. No new App permission: the PATCH needs `administration: write`, which the apply
  token already holds (GitHub OpenAPI; App-token read of the field is inferred, proven by the
  first live run). Owner ruling (2026-12-10): an explicit `secret_scanning: false` stays allowed on
  a public repo; the register owner may turn scanning off deliberately, and the planner applies it.
- **F-053:** doc only, `docs/sync-bundle-key-action.md` "How secrets are handled": why the whole
  `secrets` context is passed and how a caller dismisses the alert.

**Rejected.** Suppression comments for F-052 (owner: fix, don't hide). Waiving the deploy caches
with caches left on (Q-A option B: the risk stays).

## 2026-12-10 — Own actions and workflows are pinned by exact tag only: release-plan shipped v6.8.1 with the pre-fix gate (RCA)

**What.** `release-plan.yml` calls `actions/check-release-gate@vX.Y.Z` (the release's own tag, swept by `stamp_version.py`) instead of a commit SHA. `scripts/check_pinned_actions.py` now FAILS a SHA pin of this repo's own action or workflow; the exact tag is required. The shape test checks the gate ref equals the workflow's own `WORKFLOW_VERSION`.

**RCA.**
- *Symptom:* v6.8.1 was cut to ship the #224 gate fix, but `release-plan.yml` at v6.8.1 still pinned `check-release-gate@e13d4ab` (v6.4.1), whose `check.sh` has no `completed_at` logic. A consumer running the release flow would not get the fix. Found by a read-only diff before any consumer moved (2026-12-10).
- *Root cause:* this one own-action ref was a SHA pin maintained by Dependabot (#201 bumped it 3.7.0 to 6.4.1). `stamp_version.py` sweeps only the `@vX.Y.Z` form, so a release never refreshed it, and Dependabot moves it only after a release exists.
- *Why it wasn't caught:* the pin checker explicitly accepted an own SHA pin ("own action SHA passes"), and the shape test asserted the exact stale SHA. Nothing compared the gate code release-plan runs with the gate code the same release ships.
- *Fix:* tag form for the one SHA-pinned own ref (it was the only one: grep over `.github`, `actions`, docs); the stamp now counts it (91 doc pins, was 90). Red first: the two "own SHA" checker cases flipped to fail and failed against the old checker.
- *Prevention:* the checker refuses own SHA pins everywhere, and the shape test ties the gate to the workflow's own version.

**Release.** Owner 2026-12-10: cut v6.8.2 on main AND a v3.8.2 backport (the check.sh fix plus this repin, cut from v3.8.1), so a consumer still on v3.8.1 gets the gate fix without the v6.0.0 input breaks.
: released work no longer marked pending; DECISIONS archived before 2026-11-01

**Context:** a review of the steering docs (owner request 2026-12-09) found text that described
shipped work as pending, and a decision log nine times over its size rule.

**What changed and why:**

- README and PLATFORM.md said "v4 is coming (pending release; not yet tagged)". v4.0.0 is tagged
  and the latest release is v6.8.0, so the notice now reads as a note for callers coming from v3.
- `env-up`, `ensure-turnstile` and `cloud-run-domain-mapping` were marked "Spec, not yet
  released" in the README catalog, PLATFORM.md and their own pages. All three workflow files are
  in the v6.6.0 tag. The banners now say "Released in v6.6.0".
- AGENTS.md said the workflow files run to ~7,500 lines; they are ~20,000 (50 files).
- TODO.md: the closed App-key recipient item (shipped in v6.8.0, #218) moved to TODO-ARCHIVE.md,
  and Index line 2 now points at its open follow-ups. The 5xx alerting item and Index line 1 say
  that the rule shipped in v6.4.0 (#194) and that the consumer moves remain.
- DECISIONS.md was 5,672 lines; the decision-log rule archives by age past ~600. Entries dated
  before 2026-11-01 moved to DECISIONS-ARCHIVE.md with `decisions index --archive-before
  2026-11-01` (124 of 157; 33 remain). Entry text is byte-identical before and after (167
  entries compared).
- The file also carried a second, stale copy of the index ("109 entries total, 99 here") below
  the real one: 109 lines, every title already in the real index. `decisions index --check` does
  not see it, and after the archive move its in-page links broke `make doc-anchors`. Removed.

**Checked:** `decisions index --check` (33 here, 134 archived); `make catalog docs-coverage
doc-anchors version-sweep names` green on the branch.

**Not changed:** the comments in `scripts/gen_catalog.py` and `ci.yml` that still say ~7,500
lines; any workflow file.

## 2026-12-09 — check-release-gate: a check-run with conclusion and completed_at is finished even when GitHub leaves status in_progress (RCA)

**What.** `actions/check-release-gate/check.sh` treats a check-run that has both a `conclusion` and a `completed_at` as finished, whatever its `status` says. It judges the run on its conclusion and prints a `::warning::` naming the contradiction. A run missing either field is still "not finished (never waited on)". Spec: `docs/check-release-gate.md` §Design. Tests: 3 new groups in `tests/run_check_release_gate_tests.py`.

**RCA.**
- *Symptom:* a consumer's release rehearsal failed `plan / service-gates` with "not finished: status=in_progress (never waited on)" for a service whose gate had passed. The gate workflow run was completed/success, with every job completed.
- *Root cause:* GitHub left that run's `release-gate` check-run at `status: in_progress` with `conclusion: success` and `completed_at` set. Read live on 2026-12-09; the consumer reported it unchanged five hours later. The check read `status` alone, so a run GitHub had finished counted as running.
- *Why it wasn't caught:* the spec covered only the consistent states. The tests modelled `in_progress` only with `conclusion: null`, and nothing modelled a contradictory check-run.
- *Fix:* spec first (the case is now stated), then red tests (the stale success passes with a warning, a stale failure fails on its conclusion, a half state is still not finished), then the code.
- *Prevention:* the fixtures now model the contradictory state. The warning makes each occurrence visible in the run log, so a repeat shows up.

**Why not wait or re-read.** The gate never polls (§Design: a poller can hang a release). The state was stable for hours, so a re-read after a short wait would not have helped. `conclusion` and `completed_at` are written when the run ends, so both being set is the stronger signal.

**Alternative rejected:** reading the workflow run's status instead. That costs another API call per service, and the check-run is what the gate is defined over.

**Release.** Shipped in v6.8.1 (owner, 2026-12-10: "cut patch release" so the consumer can pin the fix). The stamp PR touches only version pins.

## 2026-12-09 — CI verdicts: two unrecorded red runs (Dependabot #201 pin guards, staging-by-code calls preflight)

Two red CI runs in this repo had no recorded verdict. Neither needs action. Checked 2026-12-09 with `cifail --run <id>`.

- **45976566859** (CI on Dependabot #201, 2026-11-27). Two tests failed: `test_service_gates_uses_the_pinned_check_release_gate` and `test_the_mint_action_is_pinned_to_the_proven_sha`. These tests pin the exact SHAs of the mint action and the release gate on purpose, so a bump that changes those SHAs is meant to turn them red until a person reviews it. The 2026-12-01 "Land Dependabot #201" entry moved the pins with the bump. Verdict: red by design, fixed by the #201 landing.
- **47499211054** (CI on `staging-by-code`, 2026-12-05). `workflow_preflight.py calls` returned 7 CANNOT-VERIFY findings: `gh` had no `GH_TOKEN`, so it could not read the remote callees pinned at v6.6.0. The next push to the branch went green 44 minutes later, and the branch merged as #212. Verdict: fixed on the branch before merge.

## 2026-12-08 — Owner ruling: only the deployed service reads a secret; a deploy workflow never does

**Ruling (owner, 2026-12-08).**
1. A secret's value is read only by the deployed service at runtime. A workflow that deploys or sets up an environment never reads one, not even to list its key names.
2. A secret is never read across environments, not even to compare one environment's value with another's.
3. A bundle holds only the secret part of a setting, for example a database password. The rest of the setting (user, host, database name) is plain per-environment config in `deploy/env.<stage>.yaml`. This restates home 2 and home 3 of `docs/runtime-config.md`.
4. Fallback, where reading the parts instead of a URL would need a lot of code change: the bundle may carry a database URL, but only one GENERATED by a bundle-sync style workflow from the parts (the password from a GitHub environment secret, the host and user from the committed file or variables), never written by hand. This relaxes the "No connection URLs" paragraph of `docs/runtime-config.md` for that case only. Any check that compares environments compares the plain parts and never fetches the secret.

**Exceptions.** The workflows whose job is to change secret values may read them: `sync-bundle-key` (read the current bundle, change one key, write a new version) and `rotate-signing-keypair`. They do not deploy or set up an environment. An ops job that needs a credential to do its work, such as `neon-backup` reading its database connection secret, may also read it (owner, same day).

**Why it came up.** A consumer's staging deploy checked for config leaked from production by reading the staging bundle as the release identity. Granting that identity read on the bundle was refused: rule 2 forbids the comparison, and a check on the plain per-environment config catches the same leak without opening a secret. If the database host and user are plain config, a leaked production password cannot reach production unless the host is wrong too, and the host is checkable in a committed file.

**What does not change.** IAM. The deploy identity still holds `secretAccessor` on its own bundle, because `sync-bundle-key` runs as that identity. The rule is enforced by what the deploy workflows do, not by a missing permission.

**Not done yet (backlog).** `deploy-cloud-run.yml` ("Read bundle key names") and `cloud-run-update.yml` still read the bundle during a deploy to list its key names. They should take the names from the committed `deploy/secret-keys.txt` instead. `TODO.md:"only the deployed service reads a secret"`.

## 2026-12-08 — next-up round 2026-12-08: smoke-specs doc approved; 5xx standard and App-key entries closed

**What:** `/next-up` round 2026-12-08 across the devops workspace (this repo + infra-provisioning). Queue: `plans/next-up-2026-12-08.md` (this repo: item 4); sibling `infra-provisioning/plans/next-up-2026-12-08.md` (items 1-3).

**Why:** the owner's backlog review. Eight ranked entries were examined (4 per repo, alternating by rank). The owner approved item 4 here (the smoke-specs ref rule in `docs/release-flow.md`, to a local commit) and items 1-3 in infra-provisioning.

**Closures in this repo:**
- "receive the App private key": proven done. It was already ticked DONE 2026-12-07 (PR #218, v6.8.0 #219, `catalog.json` `key_recipients`); only its stale Index rank line is removed.
- "fleet API 5xx alerting standard": closed on validated evidence after the owner said "validate and decide" (catalog rule `logs.gofr_app_5xx`, golden `autoClose: 1800s`, `docs/alertspec.md` default-on; PR #194, v6.4.0 #195). The consumer adoption part stays as a pointer under Waiting / blocked "On a consumer". The entry moved to TODO-ARCHIVE.

**Ruling recorded:** a looks-done item is validated with evidence and decided without asking whenever the evidence can settle it (owner 2026-12-08); the `next-up` skill now says so (claude-config 59ac5ff7).

## 2026-12-07 — catalog.json key_recipients: one generated list of workflows that may receive an App private key

**Context:** 11 shared workflows take a GitHub App private key. Each consumer kept a hand-written test of which shared workflows may receive its key, under which secret name and in which environment, and this repo kept its own hand list in `tests/run_auth_mode_tests.py` (it missed `ensure-turnstile` and `env-up`). A consumer's adoption of `repos-environments` and `env-up` needed hand edits to that list.

**Decision:** `scripts/gen_catalog.py` generates a `key_recipients` section in `catalog.json`: per workflow, the key secret, how it reaches the mint (`direct`, `action:<name>`, `workflow:<file>`) and the environment rule (default name; whether any other name is refused). It is found by tracing the secret into `actions/create-github-app-token`'s `private-key:` input, directly, through a composite action, and through nested `uses:` of other shared workflows, at most 2 hops. The trace (`trace_app_key_secrets`) is pure (workflow text + a loader callback) so the fleet preflight can carry a copy. A callee that cannot be loaded fails the generator; it never reads as "not a key". `tests/run_auth_mode_tests.py` now reads this list. New `tests/run_gen_catalog_tests.py` runs under `make catalog` (so in both `make ci` and ci.yml).

**Why:** one generated list that cannot drift replaces per-consumer and in-repo hand lists. Only `private-key:` is the signal: a key-named secret that is not an App key (an R2 access key) is not listed, and a value handed to a script through `env:` is not followed.

**Not changed:** no workflow input contract; additive catalog section only (release is a separate ask).

## 2026-12-07 — run-db-job docs: migrate Job every release, ledger set check; rollback relies on expand/contract

**Context:** a fleet rule (owner, 2026-12-07) makes the migrate Job a required step before every service deploy, and has the Job check the migration ledger against the image after migrating.

**Decision:** `docs/run-db-job.md` no longer suggests skipping the migrate Job when `migrations/` is unchanged. It now recommends running it on every release with `max_retries: 0`, a post-migrate ledger-vs-image set check (behind or gap fail, ahead warns), secrets through `set_secrets` rather than `env_vars`, and expand-now-contract-later migrations. `docs/rollback-service.md` says that a rollback never runs a migration and depends on that compatibility rule.

**Why:** a `git diff` gate sees only the commit range, so a fresh or lagging environment would skip migrations it needs, and the Job is where the ledger check runs. Docs only: no input contract changes, so no release.

## 2026-12-07 — ensure-turnstile: mint actions:read for the Environment-exists preflight (403 fix)

**What:** both ensure-turnstile App-token mints now also request `actions: read`. The spec
(docs/ensure-turnstile.md) replaces its "no `actions: read` is requested" paragraph with a
per-call permission table read from GitHub's `server-to-server-permissions.json`. The
structural test (case 13) asserts the new exact set.

**RCA (bug fix).**
- **Symptom:** the first live caller of v6.7.0 (a consumer's env-up run, 2026-12-07) failed at
  "Preflight, Environments exist": `cannot read Environment 'stage' on <org>/<repo>: Resource not
  accessible by integration (HTTP 403)`. Nothing was written to Cloudflare or to either repo.
- **Root cause:** `GET repos/{o}/{r}/environments/{name}` is served ONLY by the repository
  "Actions" permission (read). GitHub's permission data lists `actions` and nothing else for it,
  and the REST page says the same. The spec claimed the same data file lists both Environments and
  Actions, so it requested `environments` only. The code followed the spec; the spec was wrong.
- **Why it wasn't caught:** the claim was recorded as checked but never read back. The suite
  stubs `gh`, so no test can see a real permission set. The spec's own fallback ("if the first
  live run answers 403, add it") turned the live run into the test.
- **Fix:** add `permission-actions: read` to both mints. Every other call was re-checked against
  the same data file and is covered: secret listings by Secrets read, variable listings by
  Variables read (token key `actions_variables`), and Environment reads and writes by Environments.
  The runner's "Unexpected input 'permission-actions-variables'" warning is cosmetic: the action
  forwards every `INPUT_PERMISSION-*` variable (`lib/get-permissions-from-inputs.js` at the pinned SHA).
- **Prevention:** a permission claim in a spec cites the endpoint's entry in GitHub's permission
  data, read in the same session, as the new table does. Still open: whether the installed App
  holds Actions, Secrets and Variables read is not recorded here. If it does not, the mint fails
  first, with a clear error.

## 2026-12-07 — env-up v6.7.0: optional deploy_register_path, a second register for F5-F8 (A5 split into A5a/A5b)

**What:** `env-up` gets an optional input `deploy_register_path` (default `''`). F9 and the
environment checks (A5a) read `register_path`. F6, F5, F7, F8, the deploy checks (A5b),
`doctor-gcp` (B3/B5/B6) and the verdict (V1-V4) read `deploy_register_path`, falling back to
`register_path` when it is empty. A4 validates both files when they differ. The old A5 splits into
A5a (environment register) and A5b (deploy register); with one register both run on the same file,
so the doctor-github pass count goes from 5 to 6. Minor release, v6.7.0: a caller with one register
changes nothing.

**Why (owner ruling 2026-12-07, "Second input"):** consumer A keeps two registers on purpose. One
lists GitHub Environments (F9's input) only; the other lists one environment's deploy wiring (F5-F8's
input) only. Each file's own guard in that repo forbids the other's content. v6.6.0 passed one
`register_path` to every job, so A5 refused either file alone (the environment file has no `deploys`
and no SA modes; the deploy file lists no `environments`). That blocked the consumer's stage
bring-up. F5-F9 already take a register path each, so the change lives entirely in env-up's wiring
and doctor.

**Rejected:**
- A third, merged register generated for env-up: it drifts from its two sources and adds a sync
  step the consumer must remember.
- Lifting the consumer's guards so one file holds both: the split is deliberate on their side, and
  it is their file to rule on.
- Making the second register required: breaks every one-register caller for no gain.

**Also recorded (docs only):** the App-credential open point is partly answered by a consumer's
F9 v4.0.0 caller run (2026-10-21): the key arrives in a `uses:` job with no environment while the
repo shows it only in Environment `repo-admin`. That the App ID works as env-up's `client_id`
stays INFERRED until the first env-up run.

Plan: `plans/2026-12-07-env-up-deploy-register.md`. Spec: `docs/env-up.md` D3, Inputs, A4/A5a/A5b,
test cases 5, 5a and 20.

## 2026-12-05 — CI preflight gets a read-only GH_TOKEN (self-callee rule could not ask GitHub)

RCA.
- **Symptom:** PR #212's `actionlint + shellcheck` job failed at `workflow-preflight` with 7 CANNOT-VERIFY lines. They covered every env-up call to one of our own workflows at v6.6.0 ("To use GitHub CLI in a GitHub Actions workflow, set the GH_TOKEN environment variable"). Local `make ci` passed all 31 checks.
- **Root cause:** the next-version self-callee rule (cf17859) asks GitHub through `gh` whether the next tag exists yet. In CI, `gh` has no token unless the step sets `GH_TOKEN`, so the question fails and the rule correctly reports CANNOT-VERIFY rather than passing.
- **Why it wasn't caught:** the laptop's `gh` is logged in, so local `make ci` answered the question. CI-vs-laptop parity checks that the same targets run, not that they run with the same credentials.
- **Fix:** the `workflow-preflight` step in ci.yml sets `GH_TOKEN: ${{ github.token }}`. The workflow's token is already `contents: read`.
- **Prevention:** the workflow-preflight skill's `self_callee` config row now says CI needs `GH_TOKEN`, so the next repo to turn the rule on sets it up front.

## 2026-12-05 — R16: F9 exposes a changes output; env-up's verdict lists changes outside the target environment

F9 (`repos-environments.yml`) gains an optional workflow_call output `changes`, a JSON array of `{repo, action, environment}`, one per write the run made (`[]` when none). env-up's verdict receives it (`needs: [turnstile, f9-environments]`, env var `F9_CHANGES`) and lists, under "Changes outside the target environment (F9)", every row whose environment differs from `env`; when none differ it prints one line, "No changes outside `<env>`.". Rows for the target environment are not listed.

Why: owner ruling R16 (2026-12-05). F9 converges every registered Environment, so a stage env-up can change prod's Environment (the register wins); that must not happen unseen.

Spec was silent on bad output, so: an empty or unset output counts as none, a malformed one (not a JSON array of objects with string repo, action, environment) fails the verdict (check V5), because a summary that cannot be trusted must not read as "none".

Contract: adding an optional output to F9 is a minor contract change; it ships with the next release stamp. Tests: tests/run_env_up_tests.py cases 20, 21, 18b and the amended 15. Docs: env-up.md (D3, Outputs between jobs, test 18b), repos-environments.md (Outputs).

## 2026-12-05 — RW fix pass after the staging-by-code doc review (R13 amended, R15, R16)

**RW fix pass after the staging-by-code doc review (owner rulings R13 amended, R15, R16; 2026-12-05).**

- R13 amended: the deployer listing role has six read-only permissions; `run.services.get` is added because the keep-set runs `gcloud run services describe` on every service, and `run.developer` covers only the caller's own. Written into sync-bundle-key, repos-deploy-scope, repos-register, MIGRATION-v4 and rotate-signing-keypair.
- R15: `scripts/check_pinned_actions.py` accepts this repo's own reusable workflows pinned at an exact `vX.Y.Z` (as its own actions already were). Why: env-up chains seven of them and a commit SHA cannot work, because the release stamp rewrites the tag in the same commit. A branch, a partial tag, a pre-release tag and a non-`.yml` path still fail (tests added).
- ensure-turnstile keeps its token without `actions: read`: GitHub's permission table for "Get an environment" lists both Environments and Actions as sufficient, so T3's read works with `environments: read|write`. Confirm on the first live run; add `actions: read` only if it answers 403.
- R16 (spec only so far): env-up's F9 step covers ALL Environments of the register; the verdict summary will list every change made outside the target environment. The code (an F9 output plus a verdict-job summary) is still to do.
- Doc corrections: the Search Console fix reads "merging applies it"; B3 skip and all-three-probes behaviour stated; the domain-mapper fix row says when it fires (new test 15c); the WIF provider wording cites the access-side config.
- Wired env-up, cloud-run-domain-mapping and ensure-turnstile tests into `make step-bodies`.
- Review finding 3 (a stage run touching prod Environments) is settled by R16, not re-opened.

## 2026-12-04 — env-up, cloud-run-domain-mapping and ensure-turnstile specs: nested-uses chaining, register-held modes, two passes, Environment-only Turnstile, domain-mapper identity

Specs of record for three unreleased workflows: `docs/env-up.md`, `docs/cloud-run-domain-mapping.md`, `docs/ensure-turnstile.md` (commit a369daa, amended after a doc-review pass the same day). The `.yml` files land in a later PR; until then `scripts/check_docs_coverage.py` fails on these three pages, accepted because the workflows ship in the same PR as the specs reach `main`.

**Chaining by nested `uses:` at the release tag (env-up D1).** Each chain step is a job `uses: Just-Git-Dev/reusable-workflows/.github/workflows/<x>.yml@vX.Y.Z` at env-up's own stamped version. Not design B (running copied bodies, as `service-alerts` does): F5-F9 are whole jobs with their own WIF login, planner checkout, environment gate and main-only refusal, and a second copy would drift. `service-alerts` chose B because "B is correct whichever way 0c comes out" (the unrun `./` spike); a remote tag reference does not depend on how `./` resolves, so that reason does not carry over. `scripts/stamp_version.py` already sweeps nested workflow pins, so no new release machinery. Cost accepted: a branch build of env-up calls the nested workflows at the tag.

**F8 `enforce` and F7 `public` stay register keys (env-up D2, D3).** The plan's "F8 report then enforce" is read as the project's one-time adoption step (a register PR after a report run), not an env-up input: no F-workflow has a mode input and "a repo moves to `enforce` only by a reviewed register change" (repos-register §4). env-up has no `mode`, `prune` or `dry_run` input; its doctor (A5) refuses a register that would make the chain a no-op, including any repo that lists the env but is in `report`. `public: true` stays a key on a `deploys` entry. Nothing is superseded.

**Two env-up passes on a new environment (D6).** A runtime account's `deployed_by: <d>-deployer` line can be granted by the access side only after F6 created the deployer, so the first env-up on a new environment ends red at the verdict naming the access-side Provision re-run, and the second ends green with zero writes. Ending green earlier would report an environment as up while no deployer can deploy.

**Turnstile writes only Environment `<env>` (ensure-turnstile T1-T3).** No repo-level write for any env, prod included (a deliberate change from the consumer's app-local version). Instead of stage-only names, the workflow proves no fallback exists: it refuses when the name exists as a repo-level or org-level secret/variable visible to the repo. It never creates an Environment (F9 is the one writer); its token carries `environments: write` to write inside one, after the doc-review found the original "no environments permission" contradicted this repo's own distribute-env-secrets. A dry run mints a read-only token so its preflights are real, as F9's report mode does. env-up passes `dry_run: false` explicitly to the Turnstile and mapping jobs (their defaults differ).

**Domain mappings run as a `domain-mapper` identity, not `repo-admin` (owner ruling 2026-12-04).** The first draft widened `repoAdmin` with `run.domainmappings.*`; that reversed, unnamed, the earlier owner ruling that created the least-privilege `domainMapper` custom role "instead of widening repo-admin". Ruling: reuse it. Each env project gets a `domain-mapper` SA holding `domainMapper`, WIF-bound to the root repo's `repo-admin` Environment; env-up takes `domain_mapper_service_account`, the doctor checks that identity separately (B8 permissions, B9 Search Console ownership), and `repoAdmin` is unchanged. Roles are applied by the access side's `manage-roles.sh`, never its anchor.

**Deployers' read-only listing role (owner ruling 2026-12-04).** sync-bundle-key's keep-set lists every service, job and revision in the project; a deployer bound only on its own service gets a 403 there. The access side grants every SA named in a `deployed_by` line a project-level custom role with exactly `run.services.list`, `run.jobs.list`, `run.jobs.get`, `run.revisions.list`, `run.revisions.get` (not `roles/run.viewer`, and not a narrowed keep-set, which would lose the safety net for an unlisted job mounting the bundle). This amends the repos-deploy-scope line "deployers hold no project roles" to "no project-level write role".

Open, for the builder (env-up "Open points"): which copy of `RELEASE_APP_KEY` a `uses:` caller job reads; whether the org automation App holds `Secrets: read` and `Variables: read` for ensure-turnstile's preflights.

## 2026-12-04 — sync-bundle-key tells PERMISSION_DENIED from NOT_FOUND on the bundle describe

**Decision.** `actions/sync-bundle-key/read-current-bundle.sh` now classifies a failed `gcloud secrets describe` from its stderr instead of treating every failure as "does not exist". PERMISSION_DENIED (or "Permission denied" / 403) prints an error naming the secret, the active account, "permission denied" and the hint that the bundle's IAM is granted by the repos-secrets workflow (F8, `docs/repos-secrets.md`), and exits non-zero. NOT_FOUND keeps the existing "does not exist" message. Any other error prints gcloud's stderr verbatim and exits non-zero. stdout is discarded and stderr is read only to classify.

**RCA.**
- Symptom: a consumer's stage sync failed with "Secret <d>-env does not exist", and they went looking for a missing secret. The secret existed; the caller SA had no access.
- Root cause: the first describe ran with `>/dev/null 2>&1` and the `if !` branch assumed every failure meant absence. Stage `<d>-env` secrets are born with empty IAM until repos-secrets (F8) grants the `<d>-deployer` SA access, so PERMISSION_DENIED was the common case.
- Why it wasn't caught: the step tests stubbed describe as success or as a bare failure, so no test distinguished the failure kinds. The script was moved verbatim into the action, which kept the shortcut.
- Fix: stderr captured to a temp file and classified into permission denied, not found and other, per the spec above. `tests/run_sync_bundle_key_tests.py` (17 cases, wired into `make step-bodies`) was red first: 7 failed against the old script.
- Prevention: a probe whose failure picks the message must be tested with each failure class (permission, absent, other). Never collapse an error into one cause with `2>&1 >/dev/null`.

## 2026-12-03 — Bundle pin reads only the MOUNTED volume; an orphaned volume no longer reverts a rotation (v6.5.1)

**What:** the current bundle pin is read only from a volume that is MOUNTED (named in a container's
`volumeMounts`) or an env `secretKeyRef`, in `deploy-cloud-run`, `cloud-run-update` and
`rollback-service`. A bundle volume with no mount is ignored with a `::warning::` naming it and the
`--remove-volume` fix; two different mounted pins refuse, naming both. Patch release v6.5.1 (no input
change). Spec: `docs/deploy-cloud-run.md` § Pinning the bundle; plan
`plans/2026-12-03-bundle-pin-mounted-volume.md`.

**Owner rulings (2026-12-03):** Q1 copies of the jq in the three workflows plus ONE shared fixture
table (`tests/fixtures/bundle_pin_cases.yaml`) that all three suites run, so the copies cannot drift.
No `scripts/` checkout, because the pin step runs even without `env_file`, where that checkout is
absent. Q2 two disagreeing mounted pins fail closed: a wrong guess silently reverts a rotation. Q3 an
unmounted volume is warned about, never deleted by the run.

**RCA**
- *Symptom:* a consumer whose deploys pass `--remove-secrets=<path>` had revisions with two volumes on
  the bundle secret, one unmounted (report 2026-12-03). The deploy could re-pin the stale version.
- *Root cause:* the three lookups took the FIRST item over every volume on the bundle secret, mounted
  or not (`.[0]` / `first`), and a numeric pin is kept as-is. `--remove-secrets` drops the mount but
  keeps the volume, so a stale, first-listed orphan won after a rotation moved only the mounted volume.
  The revert is inferred from the code, not reproduced live.
- *Why it wasn't caught:* every test fixture had exactly one volume, and no fixture carried a
  `volumeMounts` list at all, so "mounted" was never a tested property. `rotate-signing-keypair`
  already did the join; the deploy-side lookups were written separately.
- *Fix:* the mounted-join jq (same shape as `rotate-signing-keypair`'s `pins($s)`) plus a
  "more than one distinct pin → error" check, in all three workflows. Fixtures now include mounts.
- *Prevention:* the shared 8-case table (orphan before mounted, only-orphan, two mounted disagree or
  agree, env ref only, mounted latest, volume vs env ref disagree) runs through all three workflows.
  Red before the fix: 6 failures in each suite (126/78/41 cases), green after.

`cleanup-secret-versions` still counts orphans as pins: that keeps MORE versions enabled, the safe
direction, so it is unchanged.

## 2026-12-03 — One secret-looking rule for the PR-time env lint and the deploy render; a `*_URL` name alone is plain config

**Decision (owner ruling 2026-12-03).** The "secret-looking plain-env entry" rule now lives once, in `scripts/env_secret_rule.py`. `deploy-env-lint` (rule 7) and the "Render env file" step of `deploy-cloud-run` and `cloud-run-update` all run that file at the same `WORKFLOW_VERSION`. Each deploy workflow does a sparse checkout of `scripts/`, as the lint already did. An entry is secret-looking when its key contains `PASSWORD`, `SECRET` or `TOKEN`, or when it is a connection-string key (`REDIS_URL`, `DATABASE_URL`, `DB_URL`, `*_DSN`), or when its value holds a URL with userinfo (`scheme://user@` / `scheme://user:pass@`). The blanket "any key ending in `_URL`" name rule is gone. Spec: docs/deploy-env-lint.md rule 7; deploy-cloud-run.md#render and cloud-run-update.md now point to it.

**RCA.**
- Symptom: a consumer added `APP_BASE_URL` (its public web origin, not a secret) to `deploy/env.<stage>.yaml`. Every PR's `deploy-env-lint` passed. The next release's deploy then failed three times with "secret-looking key(s) in the plain env file: APP_BASE_URL", and the release burned its versions.
- Root cause: the rule had two independent copies that disagreed. The deploy render (since v4.0.0, plus a third copy in `cloud-run-update`) refused `PASSWORD|SECRET|TOKEN` anywhere in a name and any `*_URL`. The lint refused only `*_PASSWORD` and four connection-string names. The spec described the render as "repeating the deploy-env-lint rule", which it never did, so the spec was wrong as well.
- Why it wasn't caught: each copy had its own test with its own example keys. No test put the same entries through both, and nothing stopped a fourth copy.
- Fix: the shared module above. One verdict table, `tests/fixtures/env_secret_cases.yaml` (14 entries: refused, allowed, and values that must never be printed), drives the lint, deploy and update suites. The render tests also assert that the step holds no inline copy of the rule. Red first: 6 + 6 + 6 failures on the old code (APP_BASE_URL refused at render; SECRET/TOKEN/userinfo missed by the lint). `make ci` then passed: 31 of 31 checks, lint 50, deploy 116, update 68 cases.
- Prevention: one implementation, plus one shared table every consumer is tested against. A rule enforced at two stages (PR and deploy) must be a single file at a single version, never two copies.

**Why narrower, not "copy the deploy rule into the lint".** A `*_URL` name is not evidence of a secret. Public origins (`APP_BASE_URL`, `PUBLIC_API_URL`) are plain config, and banning them pushes non-secrets into the bundle. The real leak, credentials inside a URL, is now caught by value whatever the key is called, which the old name rule missed (for example `SENTRY_ENDPOINT: https://user:pw@…`). The deploys only get looser, so no consumer's deploy can newly fail. The lint gets stricter (SECRET/TOKEN names, userinfo values), but only on entries the deploy already refused or that hold credentials.

## 2026-12-03 — release-flow merge guard tolerates GitHub's merge-commit link lag

**Decision (owner ruling 2026-12-03).** When `commits/{sha}/pulls` returns `[]`, `guard.check_merge` no longer fails at once. It first takes the one merged PR into the base branch whose `merge_commit_sha` is the pushed commit, from one page of the 100 most recently updated closed PRs. If neither lookup finds a PR, it repeats both every 30 s for up to 10 min, then fails as a direct push. Two or more PRs still fails at once, and a PR found either way passes every other guard check unchanged. Spec: docs/release-flow.md, Stages step 2, "Link lag".

**RCA.**
- Symptom: a consumer's release run failed in its plan job with "commit … belongs to 0 PRs, want exactly 1 (a direct push to the base branch must not release)" for a commit that was a real PR merge. The failed run burned three service versions, which had to be re-tagged.
- Root cause: GitHub links a merge commit to its PR asynchronously. During the 2026-12-02 webhooks/Actions incident, `commits/{sha}/pulls` returned `[]` for 8+ minutes, and the guard read the first `[]` as a final verdict.
- Why it wasn't caught: the spec said only "exactly one merged PR", and the fake GitHub links every commit at once, so no test modelled a delay.
- Fix: the fallback lookup plus a bounded retry, with injectable `sleep`/`clock`. `test_guard.py` covers both paths. Proven by mutation: removing the fallback, the retry, or the merge-sha match each turns the suite red, and an unchanged copy stays green. Full suite: 542 tests OK.
- Prevention: any GitHub read the release flow takes as a verdict on something that just happened (a link, a check run, a label) is checked for eventual consistency before it is trusted. The fake can now serve closed PRs, so a delay is testable.

**Why the fallback is safe at the security boundary.** `merge_commit_sha` is set only on a merged PR, and `merged_at` is required. A direct push cannot create a merged PR whose merge commit is the pushed sha. The check-run, base-branch and workflow-path checks still run on the PR found.

## 2026-12-01 — Land Dependabot #201 (mint action 3.4.0, check-release-gate 6.4.1, setup-go, setup-helm)

**Decision.** Landed Dependabot #201: actions/setup-go 7.0.0 to 7.1.0, azure/setup-helm 5.0.1 to 5.1.0, actions/create-github-app-token 3.3.0 to 3.4.0 (19 uses, mints credentials), and our own check-release-gate pin 3.7.0 to 6.4.1. The two release-flow tests that pin the mint SHA and the gate SHA, and the pin in docs/check-release-gate.md, were moved with it.

**Proof for the mint action.** Tag v3.4.0 resolves (annotated-tag deref checked) to f418cff399f7aef4c2f0ad47e25ca7a6abbdd6fc, the SHA in the PR. The 3.3.0 to 3.4.0 compare touches only CI workflows, package files, tests and the rebuilt dist; the release notes list an undici security bump and CI action bumps. No token scope, permissions, owner or repositories handling changed. The other bumped SHAs were verified the same way.

**check-release-gate.** `git diff v3.7.0 v6.4.1 -- actions/check-release-gate` is empty (action.yml and check.sh unchanged), so the input contract is the same and the caller's `with:` needed no edit. No documented reason to hold the old pin was found.

**Verification.** actionlint exit 0; `make release-flow` 622 tests, 0 failures.

## 2026-11-24 — A GoFr service mounts the bundle where GoFr reads it natively (configs/.<APP_ENV>.env)

**What.** `docs/runtime-config.md` recommends that a GoFr service mount its secrets bundle as `<workdir>/configs/.<APP_ENV>.env` (the `mount_path` input of the bundle writers), and move its baked `configs/.env` settings into image environment variables first.

**Why (owner ruling, 2026-11-23).** GoFr already reads `configs/.<APP_ENV>.env` on top of `configs/.env`, with real environment variables winning (verified in GoFr's `pkg/gofr/config/godotenv.go`). Mounting there means a service carries no loader of its own: one less piece of code per consumer, and the same precedence everywhere. A Cloud Run secret volume hides the directory it lands on (Cloud Run docs, "Overriding a directory"), so the baked `configs/.env` must be empty of needed keys before the switch; Dockerfile `ENV` keeps those values baked and identical in every environment, which is what home 1 means.

**Rejected.** A service-side loader that reads the mounted file from a separate directory (code to maintain in every consumer, its own precedence rules). Mounting the file anywhere else: GoFr's default loader would not read it, so the service would need code again.

## 2026-11-23 — A laptop pre-push check refuses consumer names

**Context.** This repo is public and names no consumer; pseudonyms "consumer A-D" are allowed (owner rulings 2026-10-04 and 2026-10-15). That rule was enforced by a manual grep before each push. The sibling provisioning template, guarded by the same habit, still collected 59 such lines (removed 2026-11-23). Something must refuse the push instead.

**Decision.** A laptop-only `names` check, run by `make ci` (so the pre-push hook runs it) after the CI-mirrored `CHECKS`, listed in a separate `LOCAL_CHECKS`. `scripts/check_names.py` is vendored from the fleet skill `public-name-guard`. It scans tracked file paths and text (CODEOWNERS exempt) and the messages of the commits being pushed (`origin/main..HEAD`). It prints `file:line: pattern #k`, never the matched text. Patterns are word-bounded: a bare substring matched "fatally" in `cleanup-gar-images.yml`.

**Why the list is not in this repo.** The list of forbidden names is itself a mention. It lives in a laptop file outside every repo.

**Why no list fails (owner, 2026-11-23).** A guard that skips when unconfigured passes silently on the one machine that forgot it.

**Why laptop-only, not CI (owner, 2026-11-24).** A CI job was built and dropped before merge: "let's just keep it as laptop hook, we'll not overcomplicate it for now". CI would have needed the list as a repo secret (a variable prints unmasked in public logs), re-set on every list change, and would fail every fork PR. Accepted gaps: PR titles and descriptions, files edited on github.com, pushes from another machine or with `--no-verify`. `names` sits outside `CHECKS`, so `tests/run_ci_make_tests.py` (which makes `CHECKS` equal ci.yml) and the preflight parity config stay exact.

**Why older history is not scanned.** It still holds names, and the owner ruled out a rewrite.

## 2026-11-20 — image-identity record: create the output directory; accept locally built images (repo_digest "") (v6.4.1)

**What:** `image-identity` `record` now (1) creates the directory that holds `path` before `docker save`, and (2) accepts an image with no registry digest: it reads `{{json .RepoDigests}}` and records `repo_digest: ""` when the list is empty or null, instead of `{{index .RepoDigests 0}}`, which errors on an empty list. A failed `docker image inspect` (no such image) still fails. Docs and `action.yml` now say `images` may be pulled or built locally. Ships as v6.4.1, because v6.2.1 is already taken by an unrelated fix.

**Why:** a consumer's release gate builds the candidate image in the job (no registry credentials) and then records it. Two release tags failed with nothing deployed. First, `docker save` failed with "invalid output path: directory ... does not exist", because adopters had dropped the `mkdir` that used to sit beside their own `docker save`. Second, the action crashed with "cannot read RepoDigests[0] ... index out of range", because an image that was never pushed or pulled has no RepoDigests on the runner's classic store. v6.2.0 refused such images on purpose ("this action exists to prove what was *pulled*"), but `verify` only ever displays `repo_digest` and never compares it. The proof is the tarball sha256 plus the config digest from `manifest.json`. So the refusal guarded nothing, and it blocked a valid use.

**RCA:**
- Symptom: record failed on a locally built image in two consecutive release-gate runs.
- Root cause: `record` assumed the caller had created the output directory, and that every image has a registry digest, which held only for images that were pulled.
- Why it wasn't caught: the unit tests' docker stub always returned a digest, and `shutil.copy` into an existing temp dir. The CI round-trip jobs use a pulled busybox. The consumer's release gate runs only on a tag push, so its pre-release check could not exercise it.
- Fix: `os.makedirs(dirname(path))` when the dirname is non-empty; `{{json .RepoDigests}}` parsed as a list, `""` when empty or null; inspect errors still fatal.
- Prevention: the stub now mimics docker for both template forms (an empty list makes `index` fail exactly as docker does). New tests cover a locally built image (`[]` and `null`), an inspect error, a missing nested output directory, and a bare-filename path.

**Alternatives rejected:** omitting the `repo_digest` key for local images (an empty string keeps the output shape stable for consumers that index it); a new input to opt in to local images (the refusal protected nothing, so a flag would only add surface).

## 2026-11-14 — logs.gofr_app_5xx added to gcp-logs (catalog 1.1.0); three dispatcher choices accepted by the owner

Adds catalog rule `logs.gofr_app_5xx` (pack `gcp-logs`, on by default, page, rate limit 1800s) per the fleet API 5xx alerting standard. Catalog version 1.0.0 to 1.1.0 (a rule added to a pack is a minor). `cloudrun.5xx_ratio` defaults are unchanged.

Three dispatcher choices, made while the owner was away. **Ruling (owner, 2026-11-15, "ok"): all three are accepted as shipped**, and the rule ships in v6.4.0:

1. No project id in the filter. The shipped filter is `logName:"run.googleapis.com%2Fstdout" AND jsonPayload.message.response>=500` (has-operator on logName), not the pilot's `logName="projects/<project>/logs/..."`, because alertgen is never given the project id and plumbing one in means a CLI flag, a workflow change and a placeholder. The has-operator is the documented Logging query form and the repo already uses it for another log read; it has not been proven in a live alert policy.
2. No label extractors. The pilot's `uri` / `status` labels are not shipped; supporting them is new renderer surface (new catalog key, `labelExtractors`, `spec_hash`). Filed in TODO.md.
3. Release-note callout lives in the PR body under a "Release notes" heading (earlier minors carried theirs as a body section on the release) plus one line in docs/alertspec.md "Catalog versioning". There is no CHANGELOG file.

Callers start receiving app-5xx alerts on upgrade; the field path is verified on GoFr v1.63.0 only; opt out with `logs.gofr_app_5xx: {enabled: false}`.

## 2026-11-14 — Fleet API 5xx alerting standard = the service-alerts catalog (named GoFr app-5xx log rule + cloudrun.5xx_ratio)

**Ruling (owner, 2026-11-14, answer "A"):** the fleet standard for API 5xx alerting is the `service-alerts` catalog, not hand-written policy files. One consumer piloted two layers by hand and proved both live (layer 1 by a positive control that sent the email, layer 2 by a replay). Both layers map onto the catalog:

- **Layer 1, any single app 5xx:** a new named catalog rule (working name `gofr.logs.app_5xx`) that matches GoFr's access-log line `jsonPayload.message.response>=500` on the service's Cloud Run stdout log, with labels `uri` and `status` and a notification rate limit. Today this can only be done with `logs.error_match` plus a hand-supplied filter; naming it makes it one line in a spec.
- **Layer 2, high 5xx rate:** the existing `cloudrun.5xx_ratio` (> 5% over 10m, min 20 requests). **Ruling (owner, 2026-11-14): its defaults stay as they are.** The pilot's 5m / min 10 was proven only by replay, and changing a default changes every caller's alert; a consumer that wants the tighter numbers overrides them in its spec.
- **Ruling (owner, 2026-11-14): the new layer-1 rule is ON by default** for every service, like `logs.crash_loop`. Under "Catalog versioning" adding a rule to a pack is a minor, called out at the top of the release notes; that callout must say that callers start receiving app-5xx alerts on upgrade and how to turn the rule off (`{enabled: false}`).
- **Dispatcher choices (owner away, not owner rulings):** the rule lives in the `gcp-logs` pack as `logs.gofr_app_5xx` (log rules are GCP-only and the pack's ids are `logs.*`; the filter is GoFr's access-log shape), severity `page`, notification rate limit 1800 s and auto-close 1800 s (the pilot's proven values).
- Each consumer, the pilot included, moves its 5xx alerting onto the catalog. The GoFr field path is verified on v1.63.0 only, so each switch-over confirms it on that consumer's GoFr version (a positive control) before relying on it.

**Why A over the alternatives:** copying the pilot's two files into each consumer (B) gives three copies that drift and skip the catalog's tests; waiting (C) leaves two consumers with no app-level 5xx alert. The catalog exists for exactly this ("alerts as data", 2026-09-23 entry).

**Trap carried in from the pilot:** a newly created log-match policy did not fire on an entry written ~50 s after creation; a second entry ~10 min later fired. The cutoff is unmeasured. A positive control must wait several minutes after the policy is created, or a correct policy looks broken.

Status: ruling only. On /away the owner authorised building this and merging green PRs (no release or tag); the build is test-first.

## 2026-11-13 — Release flow: caller-declared waiver pairs + plan labels output built (RW1)

**Built (RW1, branch `feat/rw1-waiver-pairs`; release pending the owner's explicit ask, would be a minor).** The ruling above is implemented as planned in `plans/2026-11-13-caller-waiver-kinds.md`: optional `waiver_pairs` input on `release-pr-check` and `release-plan`, and a `release-plan` output `labels`. `RELEASE_FLOW_TREE` restamped; `WORKFLOW_VERSION` unchanged (v6.2.1).

**Owner answers to the open questions:** Q1 = a workflow input on BOTH workflows (not a `services.json` key); drift between the two copies is safe because the Release refuses before any write. Q2 = the provider of a declared pair must be a configured service; the consumer side is a free name; an unknown provider (a typo) is exit 2 on the first run. Q3 = `labels` is the PR's labels at merge time, from label events replayed strictly before `merged_at` (R5's rule for every label); a rehearsal reads the open PR's current labels, and a rehearsal without `manifest-ref` gives `[]`.

**Design choices a future session must not re-litigate:**
- A declared pair that is also a configured contract is refused (exit 2). Otherwise a caller could switch off R3's live-consumer check for a real contract by redeclaring it. Malformed items and duplicates are exit 2 as well.
- R3 for a declared pair is met by its presence in `waiver_pairs` (the ruling's text). Accepted trade-off: if the caller's own stage does not run `spec-compat --pair ... --consumer-side live` for that pair, approved lines for it are never matched against findings. A contracts pair keeps the live-consumer requirement.
- `breaking-approval --labels-out FILE` writes the labels from the SAME PR read as the approval list, so a label change cannot race between two reads. Issue events are now read on every real release (before: only when a block existed).
- `breaking-matrix` loads `--config` only when `--waiver-pairs` is non-empty, so existing callers behave exactly as before.
- Caller trap, documented: a declared-pair stage in drafts' `needs` must always run (`verdict.py` fails any non-`success` needed job except the contracts job when `checks` is `[]`); never `if:`-skip it.

**Why not the alternatives:** a `services.json` key (Q1 = B) would change the ruling's word "input" and need a `config.py` schema change; a provider outside the release has no case (spec-compat compares a candidate provider spec).
## 2026-11-13 — Optional environment input on cleanup-gar-images, cleanup-cloud-run-revisions, bootstrap-alerts

**Change.** New optional string input `environment` (default `''` = no environment) on `cleanup-gar-images.yml`, `cleanup-cloud-run-revisions.yml` and `bootstrap-alerts.yml`, applied as the job-level `environment:` of the single GCP-authenticating job of each. Existing callers that pass nothing are unchanged. Minor version (new optional input); not stamped in this change.

**Why.** A consumer binds its GCP WIF to a main-only GitHub environment, and a caller job that `uses:` a reusable workflow cannot declare `environment:` itself, so the called workflow must.

**Form.** `${{ inputs.environment != '' && inputs.environment || null }}`, identical to `bootstrap-cf-service.yml`'s (2026-10 entry), so it does not rely on how GitHub treats `environment: ''`. The release package's `environment` input has a non-empty default, so it does not prove the empty case.

**Docs.** Each `docs/<workflow>.md` lists the input and states that with an environment the OIDC subject becomes `repo:<owner>/<repo>:environment:<name>`, so the consumer's WIF binding must use it.

**Test.** `environment_input_cases` in `tests/run_step_tests.py` (red first: input absent).

## 2026-11-13 — manage-config-secrets refuses a gsm create of a *-env secret (ruling 24)

**Change.** The `Materialize secrets` step of `manage-config-secrets.yml` refuses, before any write and in a dry run too, a `gsm` create of a secret whose name ends `-env` (blob: `secret_name`; individual: `secret_name` + payload key, all checked before the first write). Error names `repos-secrets` and ruling 24.

**Why.** Ruling 24 (2026-10-20): `repos-secrets` is the ONE writer of `<service>-env` secrets; only `docs/manage-config-secrets.md` stated it. TODO "create of a".

**Open.** The brief says "create": an already-existing `*-env` secret is not refused (a version add proceeds). A stricter "no write at all" is the owner's call.

**Test.** `manage_env_guard_cases` in `tests/run_step_tests.py` (red first: svc-env was created and versioned).

## 2026-11-13 — Stamp gate asserts its own pin coverage

**Change.** `scripts/stamp_version.py --check` now lists every git-tracked text file and, with a deliberately loose regex (`LOOSE_PIN_RE`: any owner, any ref shape incl. branch, SHA, quoted), fails on any file carrying a `uses: <owner>/reusable-workflows/...@<ref>` pin that is outside `pin_files()`. It prints how many files it examined.

**Why.** An uncovered file was indistinguishable from a passing one (the 2026-10-21 RCA was this exact gap). TODO "assert its own COVERAGE".

**Found on first run.** The loose scan finds 5 files the TODO's "no live instance" check missed: 3 test fixtures or behaviour scripts and 2 historical plans. They are listed in `COVERAGE_EXEMPT` with a reason each, so exclusion is an explicit decision; an exemption whose file no longer carries a pin is itself reported, so the list cannot rot.

**Test.** `tests/run_stamp_tests.py` `test_coverage_*` (red first: `coverage_problems` did not exist).

## 2026-11-13 — Owner ruling: third-party image mirror and probe parked until the next upstream-image outage

**Owner words:** "let it be for now - we will get to it if we have an outage again in future."

**Ruling:** neither a third-party image mirror nor the image-resolve probe is built now. Both are parked in TODO "Third-party image vanishing upstream", and the trigger to revisit is the next outage caused by a pinned image disappearing upstream. The open choices are recorded there: GAR or GHCR for a mirror, and whether to build the probe first. **Why:** one incident so far (MinIO, 2026-09-24), and the owner prefers to spend effort elsewhere until it recurs.

## 2026-11-13 — Owner ruling: release-flow waivers extend to caller-declared pairs (waiver_pairs) + plan outputs PR labels

**Owner words:** "B".

**Ruling:** build caller-declared waiver kinds. A new optional `waiver_pairs` input declares non-`contracts` pairs that the same breaking-approved label waives through R1-R3. For such a pair, R3 ("a live check entry per listed pair") is satisfied by its presence in the caller-declared list. The plan stage also outputs the merged release PR label list, so a caller needs no labels job of its own. Rejected: A (each consumer keeps its own labels job and stage, which duplicates the waiver logic) and C (a stub `checks` entry per kind: heavier for callers, no extra safety). **Why:** R3 exists to stop approvals of something unchecked or stale, and a declared list gives the same anchor. Minor version; existing callers are unaffected.

## 2026-11-13 — Owner rulings on TODO triage questions (RW3-RW6)

The owner answered the TODO-triage questions RW3-RW6 on 2026-11-13 with "part 1 accept all". Evidence and recommendations: `.scratch/todo-triage/owner-questions.md`.

**RW3, provenance: closed.** Commit 360d70a (#90) states provenance `mode=min` and `sbom=false` explicitly on all three build surfaces, which is Option C in `plans/provenance-and-release-gate.md`. Signed build attestations (option D) are parked in TODO.md Waiting / blocked until a consumer needs verifiable provenance.

**RW4, build-once rollout: moved out.** The pilot, roll-out and post-pilot-proof checklists left TODO.md. Consumer adoption is each project's own work; the reusable side shipped in v1.17.0. `infra-provisioning` keeps a one-line pointer under "Handed elsewhere" (its "Consumer follow-ups" section no longer exists).

**RW5, pre-commit gates: moved to fleet tooling.** The three "Pre-commit gates that check the wrong thing" items are developer tooling, not workflow bodies. They now live in `~/.claude/TODO.md`.

**RW6, zizmor `github-app` ignores: reworded.** No permission set is needed: every token mint already sets `permission-*`. The rule flags repository scope (`owner:` with no `repositories:`). `repos-create` stays org-wide because it creates repos that do not exist yet, so its ignore is accepted. For `repos-settings` and `repos-variables` the open item is whether to narrow the read-only mint to the registry's repo list. `zizmor.yml` reason text and the TODO item now say this.

## 2026-11-13 — rotate-external-secret: state read stores stdout only (stderr warning no longer corrupts state)

**What:** `actions/rotate-external-secret/read-state.sh` now keeps only `gh variable get`'s stdout as state. stderr goes to a temp file and is read only to classify a failure (404 = empty bootstrap state; anything else fails the step with the stderr text). A warning on a successful read is surfaced as a `::notice::` and not stored. The spec (`docs/rotate-external-secret.md`) now states this rule.

**RCA**
- **Symptom:** latent; no live incident recorded. If `gh` prints a warning on stderr and exits 0 (an update notice, a deprecation), the warning text is prepended to the stored state, e.g. `A new release of gh is available{"current":"SIG_A",…}`. `decide.sh` then refuses the state as bad JSON, so rotation stops until someone edits the variable by hand.
- **Root cause:** `OUT=$(gh … 2>&1)` merged stderr into the value that was used as data. The `2>&1` was there so the failure branch could grep for "404"; the success branch reused the same merged capture.
- **Why it wasn't caught:** the test `gh` stub wrote to stderr only on failure, so no case had stderr output on a successful read. The same bug class shipped in a consumer's release workflow on 2026-11-11 (rule: claude-config `skills/github-actions` §3d).
- **Fix:** capture stdout only (`2>"$ERRF"`); read `$ERRF` only on failure. A red-first test feeds a stub that warns on stderr and exits 0, and a second test checks that the stderr text appears in the error message.
- **Prevention:** a sweep of `actions/`, `.github/workflows/` and `scripts/` for `$(… 2>&1)` found one other capture: `distribute-env-secrets.yml:196`. It sends stdout to /dev/null and uses stderr only as the error text, which is the correct shape.

## 2026-11-13 — TODO.md re-org: triage verified against code, closed items evidenced

**What:** TODO.md reorganized: 469 → 242 lines. A ranked Index now sits at the top, followed by ready work grouped by theme, then waiting items, a "belongs elsewhere" list and a reference section. 4 items closed as DONE and 4 as OBSOLETE; each closure has evidence in `plans/2026-11-13-todo-triage.md`. Several items had been closed by commits without ever being ticked. For example, 360d70a (#90) shipped provenance + sbom inputs and ruled out a ruleset for the release gate.

**Why:** the file had grown into a mixed log of history, live work and facts, so "what can we pick up?" had no quick answer. Each item was verified against the code and git, not against its own wording.

**Ruling recorded here (previously only in TODO prose): do not build consumer monitoring (2026-08-11).** A scheduled caller-drift scan was built and de-scoped the same day. This repo is public and most callers are private, so an org-wide scanner shipped from a public repo is the wrong trade.

**Trap:** read commit bodies as well as the TODO when triaging; a commit can close an item without ticking it.

## 2026-11-12 — image-identity action: prove same image bytes by tarball hash, never docker .Id (v6.2.0)

**What:** a new composite action, `actions/image-identity`, with `mode: record | verify` (docs/image-identity.md). `record` runs in the job that pulled the images. It `docker save`s them into one tarball and outputs that tarball's sha256. It also reads each ref's config digest from the tarball's own `manifest.json`, in both the classic and the containerd/OCI layouts. `verify` runs in the consuming job. It re-hashes the downloaded tarball against `tar_sha256`, `docker load`s it, and confirms every recorded ref is present. It fails closed: an empty value, an unparseable manifest, a missing ref or a hash mismatch is an error, never "equal". This ships in v6.2.0, a minor release: a new action, and no existing input contract changes. Plan: `plans/2026-11-12-runners-lint-image-identity.md` (unit U2).

**Why:** consumers prove "smoke tested exactly what was pulled" by comparing `docker image inspect --format '{{.Id}}'` across jobs. That value depends on the image store. On the classic store (ubuntu-24.04) it is the config digest; on the containerd store (ubuntu-26.04, which is what `ubuntu-latest` now resolves to) it is the manifest digest. Saving on one label and loading on the other gave a false mismatch on identical bytes. That burned a consumer's release pair on 2026-11-11. A hash of the tarball is independent of the store, and it proves exactly the property the check exists for: the bytes are identical.

**Owner ruling (2026-11-12):** one action with two modes, not two actions.

**Choices:**
- Refs are mapped through `RepoTags`. `docker save` of a digest ref records no tag, so `record` refuses `name@sha256:…` with a hint to `docker tag` it first.
- ci.yml runs the action by local path. zizmor's `self-repository` rule wants `$/actions/…`, but actionlint 1.7.12 rejects that form. So `self-repository` is ignored for ci.yml only.
- Four CI jobs run the real round trip both ways: record on 24.04 → verify on latest, and the reverse. They use a busybox image pinned by digest. They carry `ci-only` parity waivers.

**Known blind spot (documented in the workflow-preflight skill):** the new `runners` lint reads only a job's own `run:` text, so it does not see docker inside this action. That is correct here, because the action never reads `.Id`.

**Also in this change:** re-vendored workflow-preflight (stale since 7be1b9f), which adds the report-only `runners` subcommand. On this repo it examined 79 jobs in 47 workflows: 0 findings.

## 2026-11-03 — Release fast-track: publish retries polling reads, ci-verdict action, release-flow propose (v6.1.0, unreleased)

**What.** Three additive changes for faster releases, shipping together as v6.1.0 (the input contract is unchanged; every change adds something):

- **F1, publish retries a polling read.** While publish waits for the deploy run (and, for `download` kind, for the assets), a GET that fails with HTTP 5xx or a network error counts as one more empty poll, inside the same deadline. Five in a row stop it. A 4xx is never retried; a write (publish PATCH, rerun-failed-jobs) is never retried.
- **F2, `actions/ci-verdict`.** A service's `release-gate` asks "did CI already pass on this exact code?" and skips only the steps the project marks as CI duplicates. Spec: `docs/ci-verdict.md`.
- **F3, `release-flow propose`.** A local command that waits for the service gates, runs the plan-stage validation, writes the one manifest and opens the root release PR, then enables auto-merge only when the PR check is a required status check. Spec: `docs/release-flow.md` §Proposing a release.

**Why.** The 2026-11-03 review of three consumer projects (private notes) found the same three slow-downs in each: (1) one HTTP 504 on the deploy-runs list stopped a release after its first service was already live, and because a re-run never publishes, that one blip cost a whole new release PR with bumped versions; (2) every gate re-ran unit, race and lint suites that CI had passed on the same code, about 100-340 billed min/mo per project and 4-6 min of gate time; (3) the gap between a green gate and an opened release PR was 1-49 min in one project and often overnight in another, and five failed releases came from hand ordering slips (PR before the tag, a dotted manifest name).

**Why only reads retry (F1).** A GET is idempotent: re-asking costs one call. A write that timed out may still have happened at GitHub, so retrying a PATCH could not publish twice (the body is fixed) but retrying a rerun could re-run a deploy twice, and the safety model is that the write surface is exactly three calls, each made once. The retry sits inside the existing deadline, so `WORST_CASE_S` (sized under the 60 min App token lifetime) does not move.

**Why "same sha or same tree" (F2, owner answer A3).** Some consumers run CI on push to main, so the tag commit has its own run; one runs its api CI on PRs only by design, so its tag commit never has one. A git tree id is a hash of the content, so a PR head whose tree equals the tag commit's tree is byte-for-byte the code CI tested. Any other case, and any API error, is "not tested" and the full suite runs: a miss costs minutes, a false yes would ship untested code. Two refinements from the pre-merge review: (i) a run that FINISHED red on the tag commit itself is final, so a green tree-equal PR head does not override it (the exact code has failed CI once); (ii) only `push`, `pull_request` and `merge_group` runs count. ci-green (H8) reads `push` runs only, because it wants the tag commit's own main-branch run; ci-verdict must also read PR runs for the tree rule. But a `pull_request_target` or `workflow_dispatch` run's `head_sha` need not be the code its job checked out, so those runs are ignored. Only the steps a project marks (`if: steps.verdict.outputs.reuse != 'true'`) may be skipped; integration on the built image always runs (owner answer A4).

**Why propose is local, not a workflow (owner answer A1).** A service repo may not trigger the root repo (global rule Repo Awareness: a service knows only itself). The alternative, a scheduled root workflow polling every 15 min, costs about 2,900 billed min/mo, more than all three projects' gate savings. A local command run by the project's own session right after its tag push costs 0 Actions minutes. It builds the commit with git plumbing from `origin/<base_branch>`, so the caller's working tree and index are never touched.

**Why auto-merge, and why it is guarded (owner answer A2).** The owner chose auto-merge so the approval moves from the merge click to the tag push. `gh pr merge --auto` on a branch with no required check merges at once, untested, so propose reads the branch protection and rulesets back and enables auto-merge only when the PR check is listed as required; if it cannot read them, auto-merge stays off. Auto-merge adds no risk for breaking changes: without the `breaking-approved` label and block, the plan stage fails before drafts, nothing is written, and the same tags can be released through a corrected PR. Under Claude's auto mode `gh pr merge` may be denied; propose then prints the exact `!` command for the owner.

**Plan.** `plans/2026-11-03-release-fast-track.md`.

## 2026-11-02 — rotate-cloudflare-token: the verify failure names its cause (6003/6111 malformed header, empty secret)

**What:** `rotate-cloudflare-token.yml`'s verify step now names the cause it can tell apart instead of always saying "Token may be expired or revoked": an empty secret fails before any call, a `6003`/`6111` response says the `Authorization` header was malformed (whitespace/newline, or not a scoped API token — e.g. a Global API Key sent as `Bearer`), any other non-200 keeps the expired/revoked/invalid wording, and every non-200 lists Cloudflare's own `code: message` pairs including `error_chain`. The response file moved from `/tmp` to `$RUNNER_TEMP`. Spec: `docs/rotate-cloudflare-token.md` "When the verify step fails"; pinned by `tests/run_step_tests.py` `cf_token_verify_cases`.

**Why:** a consumer's session spent time chasing an expired token when the real cause was a credential of the wrong kind; the old message pointed the reader at the wrong fix. The 6003/6111 meaning is from public reports of the same error chain (header format rejected), not from Cloudflare's own docs, so the message lists the possible causes rather than asserting one, and always prints the raw codes.

**RCA.** *Symptom:* a 6003/6111 verify failure read "Token may be expired or revoked". *Root cause:* the step mapped every non-200 to one message and never read `errors[]`. *Why not caught:* the verify step had no step-body test. *Fix:* as above. *Prevention:* the step now has a stubbed-curl test over each branch of the failure table.

## 2026-11-01 — v6 auth: client-id replaces app-id, and a caller github-token as the alternative to the App (v6.0.0)

**What.** v6.0.0 (breaking). Nine workflows that need a GitHub credential beyond `GITHUB_TOKEN`
(`release-plan`, `release-drafts`, `release-publish`, `repos-create`, `repos-environments`,
`repos-settings`, `repos-variables`, `distribute-env-secrets`, `rotate-external-secret` and its
composite action) take EITHER a GitHub App (`client-id` + its private key, minted in the run) OR
one caller secret `github-token`. The `app-id`/`app_id` input is gone; `client-id`/`client_id`
replaces it and takes the App's Client ID, not its numeric ID. Plan:
`plans/2026-11-01-v6-auth-client-id-and-token.md`.

**Why.** The pinned `actions/create-github-app-token` v3.3.0 marks `app-id` deprecated in favour of
`client-id` (TODO §"App-token mint", 2026-10-28). Renaming changes the value a caller passes, so
it is an input-contract break and waits for a major; the owner bundled it with a token mode
(owner 2026-11-01) so a caller without an App can still use these workflows.

**Owner rulings, 2026-11-01, as sentences.**
- Q1: token mode uses one `github-token` for every job of the release flow; there is no separate
  read token. A caller token gets none of our narrowing (no per-job permissions, no repository
  limit, not revoked at job end); its scope is the caller's responsibility, and App mode remains
  the least-privilege option. The docs say so, and a doc-pin test keeps that sentence.
- Q2: `rotate-external-secret` is the 9th workflow with both modes; `validate-inputs.sh` no longer
  demands a numeric App ID (it accepts an empty value or `^[A-Za-z0-9.]+$`; the Client ID format
  is not verified against a GitHub spec).
- Q3: any App field set counts as "App given". Half an App plus `github-token` is refused as
  "both"; half an App alone is refused as "App incomplete: missing <field>". Nothing is guessed.
- Q4: `app-id` is renamed outright, with no deprecated alias; v5.2.0 was the deprecation window.
- Both passed or neither passed fails with a clear error (owner, away batch).

**How — the guard.** One step, `Refuse unless exactly one credential mode`, byte-identical as
the first step of EVERY job that mints a token (each declares the caller's environment) and as
`actions/rotate-external-secret/validate-auth.sh`. Not in the first job: the plan's first draft
put it in release-plan `plan` and the drafts/publish `verdict` jobs, which declare no
`environment:`. A key or token kept only on the caller's environment is empty there (2026-10-13
entry), so a valid App caller would have been refused as "missing private key". The pre-merge
critic caught it; the tests now require the guard in each minting job and that each such job
declares `environment:`. Env only
(`CLIENT_ID`, `KEY_SET`, `TOKEN_SET` as `!= ''` booleans), so no expression reaches the shell. Four
fixed messages, checked in order: both; neither; missing client-id; missing private key. It is
inline rather than a shared composite action because the write jobs may run nothing but checkout,
the mint and download-artifact (`test_write_jobs_run_nothing_third_party_and_install_nothing`),
and a shared action would be one more remote ref for `stamp_version.py` to rewrite.

**How — mints and consumers.** Every mint is skipped unless the client id is set (the action's
`private-key` is required, so it cannot be called empty). Every consumer reads
`steps.<mint>.outputs.token || secrets.github-token`; the guard ensures only one is non-empty.

**Scope tests are App-mode only.** `WriteScopeTests` and the read-scope test check the mint
steps' `with:`; they keep their meaning for App mode. Token mode is not scope-checked, by design:
the token's scope is the caller's.

**Supersedes in part.** 2026-10-13 "the App key is a declared secret … `RELEASE_APP_KEY`
(required)": the key is now optional (required only in App mode, enforced by the guard).
2026-10-21 "one App key": unchanged.

**Evidence.** Red first (commit 5f99772): `make release-flow` 501 run, 15 failed, all v6
assertions; `tests/run_auth_mode_tests.py` 135 examined, 125 failed; distribute 1/14 and
rotate-external 17/196 failed. Green (PR #175): `make release-flow` 504/0,
`tests/run_auth_mode_tests.py` 346/0, rotate-external 196/0, distribute 14/0, 14 of 14 PR checks.
**Wave 0 (live, 2026-11-01):** GitHub accepts a `workflow_call` secret named `github-token`: run
41332572887 passed and the called workflow received it (length 377). The negative control, a
secret named `github_token`, was refused at parse ("workflow file issue"), run 41332572557. So
the hyphen name stands. **Live guard check (owner substitute for the three `repos-settings`
runs, which cannot run from a devops repo):** passed against v6.0.0 (tag 3dd44ec), run
41336548857 on throwaway branch `probe/v6-guard-live` (0b3341d, deleted after). Two matrix
legs called `actions/rotate-external-secret` with dummy inputs. "both" (client-id + key +
github-token) was refused with `pass the App or github-token, not both`; "neither" was refused
with `no credentials: pass the App (client-id and its private key) or github-token`. In each leg
4 of 20 steps ran (boolean check, the guard failing, and the `if: always()` shred and summary)
and 16 were skipped, Mint App token among them. The probe branch was pushed with `--no-verify`
(owner approved): the pre-push gate treats every workflow file as a catalog workflow that needs
README/docs coverage, and repo CI runs only on `main`, tags and PRs, so nothing went unchecked
on a path to `main`.

## 2026-11-01 — ci-green reads the push path filter from the workflow file; models paths allowlists (v6.0.0, unreleased)

**Context.** H8 `ci-green` (`actions/release-flow/releaseflow/ci.py`) walked back to a green
ancestor only when the services.json `ci` entry declared `paths_ignore`. A workflow filtered by
an `on.push.paths:` allowlist has no run on most commits, so "no run" read as "missing".
Consumer C hit it in a release rehearsal (peer report, recorded in TODO.md; not re-verified
here) and worked around it with `"paths_ignore": ["**"]`, which turns the changed-files check
into a no-op. Plan: `plans/2026-11-01-ci-green-paths-allowlist.md`.

**Decision (owner, 2026-11-01, Q1-Q4 of the plan).**
1. ci-green reads the push path filter FROM THE WORKFLOW FILE at the listed sha
   (`on.push.paths` / `on.push.paths-ignore`), not from services.json. Why not "declare `paths`
   in services.json plus a drift check": the drift check must parse the same YAML anyway, so a
   second declared copy only adds something that can be wrong.
2. Rule with no run at the sha: walk first-parent ancestors (MAX_WALK 20) to the nearest run,
   which must be green; then `paths-ignore`: every changed file matches it; `paths`: no changed
   file is selected by it; no filter: missing.
3. `!` in `paths` follows GitHub: patterns in order, the last match decides. A `!` in
   `paths-ignore` is not modelled and fails closed.
4. Fail closed with the reason, never fall back to "no filter": file unreadable at the sha,
   YAML error, PyYAML missing, push not a trigger, push filtered by tags only, both filters set,
   a filter that is not a list of strings. `on: push` / `on: [push, ...]` are push with no
   filter (GitHub defines it; the plan's test list had "list-form `on:` fails closed", narrowed
   here because the form is fully defined, and failing it would break plain `on: [push,
   pull_request]` workflows that have no filter to model).
5. A services.json `paths_ignore`, when still declared, must equal the file's
   `on.push.paths-ignore` exactly (same list, same order); the file is then read even when a
   run exists. A mismatch fails naming both values. Consumer C's `["**"]` therefore fails.

**Cost and scope.** The file is read only when it can matter: no run at the sha, or a declared
`paths_ignore` to cross-check. A workflow with a run and nothing declared reads no file and
needs no PyYAML (tested), so today's common case costs no extra API call. PyYAML is installed only
in the release-plan resolve job (read-only token). The drafts job re-runs ci-green before the
first write but holds a WRITE token, and `test_workflow_tokens` forbids any install there (a
compromised PyPI package must not reach Releases). Owner 2026-11-01 chose: plan hands its
filters to drafts as the `ci-filters` output (inside the `needs` JSON drafts already gets, so
callers change nothing); drafts uses only those and fails closed on a missing one. Sound because
a file at a fixed sha cannot change between plan and drafts. Rejected: relying on the runner
image's own PyYAML (unverified, an invisible dependency on image contents) and skipping the
filter re-check in drafts (weaker write-time check). The plan's step 5 ("add PyYAML to
release-drafts") missed this control; `make ci` caught it. YAML is parsed with the
YAML-1.2-booleans loader from `ops_subset.py`, so a bare `on:` key stays `"on"`. Known limit: an
allowlist workflow whose files last changed more than 20 first-parent commits back fails "no run
found within 20" (fail closed, named).

**Why major (v6.0.0).** A config that passed (`paths_ignore` differing from the file) now fails,
and an unreadable trigger now fails where it used to read "missing" or pass. By the repo's
semver rule (semver tracks the input contract) that is breaking. Owner 2026-11-01: v6.0.0 ships
ONCE with three breaking items: this change; `app-id` -> `client-id` plus a caller-supplied
token as an alternative to the GitHub App; and removing the deprecated
`rotate-worker-signing-secret`. This is not released by itself. Owner 2026-11-01: v6 work merges
into main as each item is done (no long-lived v6 branch); a v5.x patch needed before v6.0.0 is
cut from a branch off the v5.2.0 tag.

**Consumer migration (for the v6.0.0 release notes).** Remove any services.json `ci`
`paths_ignore` that differs from the workflow file's `on.push.paths-ignore` (simplest: remove
it; the file is read). Consumer C removes its `["**"]` workaround before upgrading.

## 2026-11-01 — Remove rotate-worker-signing-secret (replaced by rotate-external-secret, ships in v6.0.0)

**Decision.** Remove the deprecated `rotate-worker-signing-secret` reusable workflow
(`.github/workflows/rotate-worker-signing-secret.yml`), its composite action
(`actions/rotate-worker-signing-secret/`), both docs pages, and the tests that only existed for them
(`tests/run_rotator_action_tests.py`; its cases in the concurrency, env-wiring, step, sync-v4, stamp and
rotate-external tests). Owner approved 2026-11-01.

**Why.** It was deprecated in v5.2.0 and replaced by `rotate-external-secret`, which rotates the same
Worker-shared secret from the project repo with two alternating slots and needs no GCP identity.
Provenance: the workflow and action were created by the 2026-10-21 composite-action entry; nothing in the
repo `uses:` them except their own wrapper, so removal has no in-repo runtime dependency.

**Release.** Ships in v6.0.0 as a breaking item; v6 is not released, no tag exists yet. Callers pinned to a
v5.x tag are unaffected because those tags keep the files.

**Consumer migration.** Move to `rotate-external-secret` (docs/rotate-external-secret.md).

**Left unchanged on purpose.** Historical records: existing DECISIONS entries, plans/, docs/MIGRATION-v4.md,
TODO-ARCHIVE.md. `catalog.json` regenerated with `scripts/gen_catalog.py`.
