# Decisions — reusable-workflows

## Index

169 entries total — 159 here, 10 in [`DECISIONS-ARCHIVE.md`](DECISIONS-ARCHIVE.md). Newest first; archived entries link across to that file.

- `2026-12-09` — [CI verdicts: two unrecorded red runs (Dependabot #201 pin guards, staging-by-code calls preflight)](#2026-12-09--ci-verdicts-two-unrecorded-red-runs-dependabot-201-pin-guards-staging-by-code-calls-preflight)
- `2026-12-08` — [Owner ruling: only the deployed service reads a secret; a deploy workflow never does](#2026-12-08--owner-ruling-only-the-deployed-service-reads-a-secret-a-deploy-workflow-never-does)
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
- `2026-10-29` — [Re-vendor workflow-preflight: PIN_DRIFT reads strategy.matrix values](#2026-10-29--re-vendor-workflow-preflight-pin_drift-reads-strategymatrix-values)
- `2026-10-28` — [PLATFORM.md: images build at the version tag, not on every push to main (fleet CI trigger policy)](#2026-10-28--platformmd-images-build-at-the-version-tag-not-on-every-push-to-main-fleet-ci-trigger-policy)
- `2026-10-26` — [rotate-external-secret review fixes: phase marker, resume-put, structural test (RCA)](#2026-10-26--rotate-external-secret-review-fixes-phase-marker-resume-put-structural-test-rca)
- `2026-10-23` — [bootstrap-cf-service: pre-flight authorized domains before any mapping change; retry the retarget smoke probe](#2026-10-23--bootstrap-cf-service-pre-flight-authorized-domains-before-any-mapping-change-retry-the-retarget-smoke-probe)
- `2026-10-23` — [Public Cloud Run service via F7 public: true; deploy-cloud-run reads the invoker back (v5.1.0, RCA)](#2026-10-23--public-cloud-run-service-via-f7-public-true-deploy-cloud-run-reads-the-invoker-back-v510-rca)
- `2026-10-22` — [rotate-external-secret: rotate externally shared secrets from the project repo with alternating slots (v5.2.0)](#2026-10-22--rotate-external-secret-rotate-externally-shared-secrets-from-the-project-repo-with-alternating-slots-v520)
- `2026-10-22` — [sync-bundle-key is merge-only; remove_keys replaces mode and confirm_removed (v5.0.0)](#2026-10-22--sync-bundle-key-is-merge-only-remove_keys-replaces-mode-and-confirm_removed-v500)
- `2026-10-22` — [bootstrap-cf-service environment input — environment-scoped WIF trust (RCA)](#2026-10-22--bootstrap-cf-service-environment-input--environment-scoped-wif-trust-rca)
- `2026-10-21` — [RCA: release stamp skipped action pins inside workflows](#2026-10-21--rca-release-stamp-skipped-action-pins-inside-workflows)
- `2026-10-21` — [v4.1.0 review fixes — composite-action inputs and the remap fail closed](#2026-10-21--v410-review-fixes--composite-action-inputs-and-the-remap-fail-closed)
- `2026-10-21` — [sync-bundle-key + rotate-worker-signing-secret as composite actions; rotator secret via env (RCA)](#2026-10-21--sync-bundle-key--rotate-worker-signing-secret-as-composite-actions-rotator-secret-via-env-rca)
- `2026-10-21` — [pinned gate allows own composite actions at an exact vX.Y.Z tag](#2026-10-21--pinned-gate-allows-own-composite-actions-at-an-exact-vxyz-tag)
- `2026-10-21` — [deploy-cloud-run image input — digest only](#2026-10-21--deploy-cloud-run-image-input--digest-only)
- `2026-10-21` — [bootstrap-cf-service retarget_from — a remap fails where a fresh map warns](#2026-10-21--bootstrap-cf-service-retarget_from--a-remap-fails-where-a-fresh-map-warns)
- `2026-10-21` — [sync-bundle-key: environment secrets do not reach the sync from another organisation (doc corrected)](#2026-10-21--sync-bundle-key-environment-secrets-do-not-reach-the-sync-from-another-organisation-doc-corrected)
- `2026-10-21` — [Doc fixes: app key names, rollback bundle_secret, sync never destroys](#2026-10-21--doc-fixes-app-key-names-rollback-bundle_secret-sync-never-destroys)
- `2026-10-21` — [repos-* workflows: one App key, no second REPO_ADMIN key (owner)](#2026-10-21--repos--workflows-one-app-key-no-second-repo_admin-key-owner)
- `2026-10-21` — [release.yml: tag push carries its own token after the credential-less checkout (v4.0.0 release failure RCA)](#2026-10-21--releaseyml-tag-push-carries-its-own-token-after-the-credential-less-checkout-v400-release-failure-rca)
- `2026-10-21` — [v4 critic round 2: template pin, secretKeyRef pins, update :latest wiring, fail-closed baseline](#2026-10-21--v4-critic-round-2-template-pin-secretkeyref-pins-update-latest-wiring-fail-closed-baseline)
- `2026-10-21` — [v4 owner rulings Q1-Q9 applied to docs](#2026-10-21--v4-owner-rulings-q1-q9-applied-to-docs)
- `2026-10-21` — [v3.8.1 live proof carried over: a consumer's run destroyed 2 versions with a quoted etag](#2026-10-21--v381-live-proof-carried-over-a-consumers-run-destroyed-2-versions-with-a-quoted-etag)
- `2026-10-21` — [F9 repos-environments: environments as code; credential is a PENDING owner decision (Q1)](#2026-10-21--f9-repos-environments-environments-as-code-credential-is-a-pending-owner-decision-q1)
- `2026-10-21` — [RW v4: pinning, replace mode, strict values, env files; rotators also pin; S0 and forward-only fallback](#2026-10-21--rw-v4-pinning-replace-mode-strict-values-env-files-rotators-also-pin-s0-and-forward-only-fallback)
- `2026-10-21` — [workflow-preflight + zizmor added to the gate](#2026-10-21--workflow-preflight--zizmor-added-to-the-gate)
- `2026-10-20` — [F8 repos-secrets: one writer per <service>-env secret policy (ruling 24)](#2026-10-20--f8-repos-secrets-one-writer-per-service-env-secret-policy-ruling-24)
- `2026-10-20` — [cleanup-secret-versions: pass etag verbatim (quotes kept) and fail when no mutation succeeded](#2026-10-20--cleanup-secret-versions-pass-etag-verbatim-quotes-kept-and-fail-when-no-mutation-succeeded)
- `2026-10-20` — [sync-bundle-key: value-safety guards and an opt-in strict_values mode](#2026-10-20--sync-bundle-key-value-safety-guards-and-an-opt-in-strict_values-mode)
- `2026-10-20` — [Secret values come only from GitHub secrets; no hand writes to Secret Manager](#2026-10-20--secret-values-come-only-from-github-secrets-no-hand-writes-to-secret-manager)
- `2026-10-20` — [Drop the deprecated protected_service_accounts input and flag (owner ruling)](#2026-10-20--drop-the-deprecated-protected_service_accounts-input-and-flag-owner-ruling)
- `2026-10-20` — [Ruling 21 review fixes: F5/F6 uniqueness, F7 waits for act_as, F6 own deployers only](#2026-10-20--ruling-21-review-fixes-f5f6-uniqueness-f7-waits-for-act_as-f6-own-deployers-only)
- `2026-10-20` — [One writer per service-account policy: suffix rule, derived runtime SA, F7 writes no SA policy (ruling 21)](#2026-10-20--one-writer-per-service-account-policy-suffix-rule-derived-runtime-sa-f7-writes-no-sa-policy-ruling-21)
- `2026-10-20` — [Repos-as-code review fixes: protected SAs, repo-admin self-grant, GKE deferred, visibility never written](#2026-10-20--repos-as-code-review-fixes-protected-sas-repo-admin-self-grant-gke-deferred-visibility-never-written)
- `2026-10-20` — [Repos as code: a per-project register and independent, report-first features](#2026-10-20--repos-as-code-a-per-project-register-and-independent-report-first-features)
- `2026-10-19` — [Local gate is CI: one make target per check, a committed pre-push hook](#2026-10-19--local-gate-is-ci-one-make-target-per-check-a-committed-pre-push-hook)
- `2026-10-19` — [R2 bucket workflows: shared ops bodies, immutable versions, forward-only latest](#2026-10-19--r2-bucket-workflows-shared-ops-bodies-immutable-versions-forward-only-latest)
- `2026-10-19` — [CI pins actionlint and shellcheck](#2026-10-19--ci-pins-actionlint-and-shellcheck)
- `2026-10-16` — [`v3.6.1` released (release-flow: untitled dispatch on a tag resolves to that tag)](#2026-10-16--v361-released-release-flow-untitled-dispatch-on-a-tag-resolves-to-that-tag)
- `2026-10-16` — [release-flow: an untitled dispatch on a vX.Y.Z tag resolves to that tag](#2026-10-16--release-flow-an-untitled-dispatch-on-a-vxyz-tag-resolves-to-that-tag)
- `2026-10-15` — [`v3.6.0` released (`cleanup-gar-images` opt-in `fail_on_inert`)](#2026-10-15--v360-released-cleanup-gar-images-opt-in-fail_on_inert)
- `2026-10-15` — [`cleanup-gar-images`: opt-in `fail_on_inert` makes an inert sweep fail the run](#2026-10-15--cleanup-gar-images-opt-in-fail_on_inert-makes-an-inert-sweep-fail-the-run)
- `2026-10-15` — [`v3.5.2` released (neutral service names, older `ops-subset` alias removed)](#2026-10-15--v352-released-neutral-service-names-older-ops-subset-alias-removed)
- `2026-10-15` — [Public repo names no consumer service — neutral role names, older `ops-subset` alias removed](#2026-10-15--public-repo-names-no-consumer-service--neutral-role-names-older-ops-subset-alias-removed)
- `2026-10-15` — [`v3.5.1` released (`release-flow` YAML 1.2 booleans)](#2026-10-15--v351-released-release-flow-yaml-12-booleans)
- `2026-10-15` — [`release-flow`: YAML specs read with YAML 1.2 booleans — `off` is not `false`](#2026-10-15--release-flow-yaml-specs-read-with-yaml-12-booleans--off-is-not-false)
- `2026-10-15` — [`v3.5.0` released (`release-flow` breaking-approved waiver)](#2026-10-15--v350-released-release-flow-breaking-approved-waiver)
- `2026-10-15` — [Release flow: a `breaking-approved` label waives an exact list of breaking changes (supersedes the no-approval ruling)](#2026-10-15--release-flow-a-breaking-approved-label-waives-an-exact-list-of-breaking-changes-supersedes-the-no-approval-ruling)
- `2026-10-15` — [Root release checks contracts between services only — no removal-approval list (2026-10-15)](#2026-10-15--root-release-checks-contracts-between-services-only--no-removal-approval-list-2026-10-15)
- `2026-10-13` — [`release-flow`: the release-PR check example triggers on manifests only (`releases/*.yaml`)](#2026-10-13--release-flow-the-release-pr-check-example-triggers-on-manifests-only-releasesyaml)
- `2026-10-13` — [`release-flow`: the App key is a declared secret passed BY NAME — `inherit` passes nothing across orgs](#2026-10-13--release-flow-the-app-key-is-a-declared-secret-passed-by-name--inherit-passes-nothing-across-orgs)
- `2026-10-13` — [`release-flow`: `app-id` must resolve at the caller — an environment-only variable is empty](#2026-10-13--release-flow-app-id-must-resolve-at-the-caller--an-environment-only-variable-is-empty)
- `2026-10-13` — [`v3.3.0` released (`release-flow`); the `checks` output schema was under-documented](#2026-10-13--v330-released-release-flow-the-checks-output-schema-was-under-documented)
- `2026-10-13` — [`release-flow`: the proven multi-repo release flow, shared — CLI action, four workflows, publish in per-service slots](#2026-10-13--release-flow-the-proven-multi-repo-release-flow-shared--cli-action-four-workflows-publish-in-per-service-slots)
- `2026-10-12` — [`refresh-api-spec` is a composite action: fetch, compare by meaning, one PR, merge only on the caller's checks](#2026-10-12--refresh-api-spec-is-a-composite-action-fetch-compare-by-meaning-one-pr-merge-only-on-the-callers-checks)
- `2026-10-09` — [`promote-image` `skip_existing_tag`: a same-digest re-run skips the retag, another digest fails](#2026-10-09--promote-image-skip_existing_tag-a-same-digest-re-run-skips-the-retag-another-digest-fails)
- `2026-10-08` — [`check-release-gate` is a composite action that only reads: newest GitHub Actions run, never waits](#2026-10-08--check-release-gate-is-a-composite-action-that-only-reads-newest-github-actions-run-never-waits)
- `2026-10-07` — [`TESTING-STANDARD` follows the rewritten testing skill: injected stand-ins, root-only cross-repo, release log, no schedule by default](#2026-10-07--testing-standard-follows-the-rewritten-testing-skill-injected-stand-ins-root-only-cross-repo-release-log-no-schedule-by-default)
- `2026-10-05` — [`mount_path` is required on the three bundle-remount workflows (next release is `v3.0.0`)](#2026-10-05--mount_path-is-required-on-the-three-bundle-remount-workflows-next-release-is-v300)
- `2026-10-04` — [Public repo names no private consumer: pseudonyms and placeholders, history left alone](#2026-10-04--public-repo-names-no-private-consumer-pseudonyms-and-placeholders-history-left-alone)
- `2026-09-23` — [`v2.10.0` is a minor: one new workflow, additive inputs on two](#2026-09-23--v2100-is-a-minor-one-new-workflow-additive-inputs-on-two)
- `2026-09-23` — [`logs.crash_loop` keys on GoFr's `jsonPayload.level`, because GoFr never sets `severity`](#2026-09-23--logscrash_loop-keys-on-gofrs-jsonpayloadlevel-because-gofr-never-sets-severity)
- `2026-09-23` — [`service-alerts`: alerts as data, rendered from a semantic spec, applied by the existing bodies](#2026-09-23--service-alerts-alerts-as-data-rendered-from-a-semantic-spec-applied-by-the-existing-bodies)
- `2026-09-23` — [`v2.9.0` is a minor: one new workflow, and callers opt in with their own job](#2026-09-23--v290-is-a-minor-one-new-workflow-and-callers-opt-in-with-their-own-job)
- `2026-09-18` — [`verify-metrics-arrival`: three outcomes, because a probe that cannot see must not read as happy](#2026-09-18--verify-metrics-arrival-three-outcomes-because-a-probe-that-cannot-see-must-not-read-as-happy)
- `2026-09-15` — [RCA: a routine "revision in use" killed the whole revisions sweep, because `set -uo pipefail` does not clear `-e`](#2026-09-15--rca-a-routine-revision-in-use-killed-the-whole-revisions-sweep-because-set--uo-pipefail-does-not-clear--e)
- `2026-09-15` — [`uses: ./actions/x` resolves against the CALLER's workspace, so the cleanup sweeps stay two workflows](#2026-09-15--uses-actionsx-resolves-against-the-callers-workspace-so-the-cleanup-sweeps-stay-two-workflows)
- `2026-09-13` — [RCA: 17 `DECISIONS.md` index links pointed at nothing, because the anchor ate a space the em dash left behind](#2026-09-13--rca-17-decisionsmd-index-links-pointed-at-nothing-because-the-anchor-ate-a-space-the-em-dash-left-behind)
- `2026-09-13` — [`TODO.md` gets a status index and an archive split; ten checkboxes were lying](#2026-09-13--todomd-gets-a-status-index-and-an-archive-split-ten-checkboxes-were-lying)
- `2026-09-07` — [`v2.7.0` is a minor, not a patch: the gate can newly fail a caller that never changed](#2026-09-07--v270-is-a-minor-not-a-patch-the-gate-can-newly-fail-a-caller-that-never-changed)
- `2026-09-07` — [`validate-alerts` enforces actionability: a page must carry triage, and clear](#2026-09-07--validate-alerts-enforces-actionability-a-page-must-carry-triage-and-clear)
- `2026-09-07` — [RCA: `bootstrap-alerts` rejected the JSON policies its own linter had just accepted](#2026-09-07--rca-bootstrap-alerts-rejected-the-json-policies-its-own-linter-had-just-accepted)
- `2026-09-06` — [RCA: `v2.6.1` shipped stamping `v2.6.0` — the release stamp is a step, not a property](#2026-09-06--rca-v261-shipped-stamping-v260--the-release-stamp-is-a-step-not-a-property)
- `2026-09-06` — [GAR cleanup was red on deletions that had succeeded: `del_one` now trusts a readback](#2026-09-06--gar-cleanup-was-red-on-deletions-that-had-succeeded-del_one-now-trusts-a-readback)
- `2026-09-05` — [The pin gate is verified by running it, not by grepping for it](#2026-09-05--the-pin-gate-is-verified-by-running-it-not-by-grepping-for-it)
- `2026-09-05` — [The `testing` skill becomes source of truth; TESTING-STANDARD.md follows it](#2026-09-05--the-testing-skill-becomes-source-of-truth-testing-standardmd-follows-it)
- `2026-09-01` — [RCA: testing the MQL layer found two bugs in it — a missing query list read as "zero, all fine", and a GNU-only word boundary](#2026-09-01--rca-testing-the-mql-layer-found-two-bugs-in-it--a-missing-query-list-read-as-zero-all-fine-and-a-gnu-only-word-boundary)
- `2026-09-01` — [`validate-alerts` executed MQL only: PromQL passed a lint and was never run](#2026-09-01--validate-alerts-executed-mql-only-promql-passed-a-lint-and-was-never-run)
- `2026-08-25` — [A testing standard ships as docs, before it ships as a reusable workflow](#2026-08-25--a-testing-standard-ships-as-docs-before-it-ships-as-a-reusable-workflow)
- `2026-08-24` — [`cloud-run-update`: empty means "do not touch", and it never deploys an image](#2026-08-24--cloud-run-update-empty-means-do-not-touch-and-it-never-deploys-an-image)
- `2026-08-24` — [`bootstrap-cf-dns`: the full-ruleset PUT was deleting another workflow's Origin Rules](#2026-08-24--bootstrap-cf-dns-the-full-ruleset-put-was-deleting-another-workflows-origin-rules)
- `2026-08-24` — [`bootstrap-cf-service`: two routes to one hostname, and the origin host stops being hand-copied](#2026-08-24--bootstrap-cf-service-two-routes-to-one-hostname-and-the-origin-host-stops-being-hand-copied)
- `2026-08-24` — [`deploy-cloudflare-worker`: wrangler owns the worker's config, this workflow owns everything around the deploy](#2026-08-24--deploy-cloudflare-worker-wrangler-owns-the-workers-config-this-workflow-owns-everything-around-the-deploy)
- `2026-08-24` — [RCA: the sweep demanded a project-wide role to check a typo, and collapsed multi-secret lists](#2026-08-24--rca-the-sweep-demanded-a-project-wide-role-to-check-a-typo-and-collapsed-multi-secret-lists)
- `2026-08-21` — [`setup-buildx-action` 4.3.0 merged without a release: a tag is a fleet event, a patch bump is not](#2026-08-21--setup-buildx-action-430-merged-without-a-release-a-tag-is-a-fleet-event-a-patch-bump-is-not)
- `2026-08-21` — [v2.4.0: `buildcache` leaves the default keep-set — a moving tag the default policy forbids](#2026-08-21--v240-buildcache-leaves-the-default-keep-set--a-moving-tag-the-default-policy-forbids)
- `2026-08-21` — [Three workflows shipped undocumented; a generator cannot catch absence from a hand-maintained list](#2026-08-21--three-workflows-shipped-undocumented-a-generator-cannot-catch-absence-from-a-hand-maintained-list)
- `2026-08-20` — [Three writers of one secret blob held three different locks (bug fix)](#2026-08-20--three-writers-of-one-secret-blob-held-three-different-locks-bug-fix)
- `2026-08-17` — [Delayed destruction (`version_destroy_ttl`) exists — it simplifies the sweeper but does not replace it](#2026-08-17--delayed-destruction-version_destroy_ttl-exists--it-simplifies-the-sweeper-but-does-not-replace-it)
- `2026-08-17` — [`keep_enabled_count` on the writers: disable is inline, destroy stays in the sweeper](#2026-08-17--keep_enabled_count-on-the-writers-disable-is-inline-destroy-stays-in-the-sweeper)
- `2026-08-16` — [`cleanup-secret-versions`: quarantine, not deletion — and the `:latest`-resolves-at-deploy premise was wrong](#2026-08-16--cleanup-secret-versions-quarantine-not-deletion--and-the-latest-resolves-at-deploy-premise-was-wrong)
- `2026-08-13` — [`cleanup_latest_tag` (v2.2.0): a stranded `:latest` is cleaned by the sweep that strands it, as a convergence rule](#2026-08-13--cleanup_latest_tag-v220-a-stranded-latest-is-cleaned-by-the-sweep-that-strands-it-as-a-convergence-rule)
- `2026-08-13` — [Fleet repinned to v2.1.2: drift is closed to zero on a behaviour-neutral tag, deliberately](#2026-08-13--fleet-repinned-to-v212-drift-is-closed-to-zero-on-a-behaviour-neutral-tag-deliberately)
- `2026-08-13` — [`retire-gar-packages` handles immutability, and preserves it rather than deciding it](#2026-08-13--retire-gar-packages-handles-immutability-and-preserves-it-rather-than-deciding-it)
- `2026-08-12` — [A locked repo the sweep cannot unlock degrades to untagged-only instead of failing](#2026-08-12--a-locked-repo-the-sweep-cannot-unlock-degrades-to-untagged-only-instead-of-failing)
- `2026-08-12` — [`cleanup-gar-images` v2.1.0: the sweep now ENABLES immutable tags, it does not merely restore them](#2026-08-12--cleanup-gar-images-v210-the-sweep-now-enables-immutable-tags-it-does-not-merely-restore-them)
- `2026-08-11` — [`cleanup-gar-images` plans are mostly impossible fleet-wide; one caller stalled completely (bug fix)](#2026-08-11--cleanup-gar-images-plans-are-mostly-impossible-fleet-wide-one-caller-stalled-completely-bug-fix)
- `2026-08-11` — [`badge_insert`: default-on badges may still be given to a repo, but it is now a nameable choice](#2026-08-11--badge_insert-default-on-badges-may-still-be-given-to-a-repo-but-it-is-now-a-nameable-choice)
- `2026-08-11` — [`cleanup-gar-images` v2.0.0: retention is release-relative, not age-based](#2026-08-11--cleanup-gar-images-v200-retention-is-release-relative-not-age-based)
- `2026-08-11` — [Hard-error audit: a badge push failure could fail a caller's CI (bug fix)](#2026-08-11--hard-error-audit-a-badge-push-failure-could-fail-a-callers-ci-bug-fix)
- `2026-08-11` — [The GAR 105-vs-103 delta is a wall-clock boundary crossing, not a logic change (root cause; corrects the earlier correction)](#2026-08-11--the-gar-105-vs-103-delta-is-a-wall-clock-boundary-crossing-not-a-logic-change-root-cause-corrects-the-earlier-correction)
- `2026-08-11` — [Opt-in `node_modules` caching on `ci-node` and `deploy-cloudflare-pages`; Pages gains a separate `install_command`](#2026-08-11--opt-in-node_modules-caching-on-ci-node-and-deploy-cloudflare-pages-pages-gains-a-separate-install_command)
- `2026-08-11` — [Release version sweep automated: doc pins + a `WORKFLOW_VERSION` stamp, enforced twice](#2026-08-11--release-version-sweep-automated-doc-pins--a-workflow_version-stamp-enforced-twice)
- `2026-08-11` — [`deploy-cloudflare-pages` gains an opt-in, blocking post-deploy smoke check](#2026-08-11--deploy-cloudflare-pages-gains-an-opt-in-blocking-post-deploy-smoke-check)
- `2026-08-11` — [`cleanup-gar-images` unlocks and relocks immutable tags, and fails closed on both ends](#2026-08-11--cleanup-gar-images-unlocks-and-relocks-immutable-tags-and-fails-closed-on-both-ends)
- `2026-08-11` — [Onboarding retrospective: a generated contract file, an agent guide, and CI that keeps both honest](#2026-08-11--onboarding-retrospective-a-generated-contract-file-an-agent-guide-and-ci-that-keeps-both-honest)
- `2026-08-11` — [the `cleanup-gar-images` "keep-only" invariant is not true (correction)](#2026-08-11--the-cleanup-gar-images-keep-only-invariant-is-not-true-correction)
- `2026-08-11` — [Default-on badges must not fail CI for callers without a coverage report (bug fix)](#2026-08-11--default-on-badges-must-not-fail-ci-for-callers-without-a-coverage-report-bug-fix)
- `2026-08-11` — [README badges on by default; the badge job stops dictating caller permissions](#2026-08-11--readme-badges-on-by-default-the-badge-job-stops-dictating-caller-permissions)
- `2026-08-11` — [Private npm registry auth on `ci-node` + `deploy-cloudflare-pages`, delegated to `setup-node`](#2026-08-11--private-npm-registry-auth-on-ci-node--deploy-cloudflare-pages-delegated-to-setup-node)
- `2026-07-28` — [`promote-image` races the build it promotes from: bounded `source_wait_seconds`, plus the first executable `run:`-body tests (bug fix)](#2026-07-28--promote-image-races-the-build-it-promotes-from-bounded-source_wait_seconds-plus-the-first-executable-run-body-tests-bug-fix)
- `2026-07-28` — [`run-db-job` built; `docker_target` added; the runner-side prebuild hook deliberately left out](#2026-07-28--run-db-job-built-docker_target-added-the-runner-side-prebuild-hook-deliberately-left-out)
- `2026-07-27` — [`deploy-cloud-run` Summary step fails a successful job when there is no service URL (bug fix)](#2026-07-27--deploy-cloud-run-summary-step-fails-a-successful-job-when-there-is-no-service-url-bug-fix)
- `2026-07-27` — [Secret-distribution workflows refuse values too short to be a credential](#2026-07-27--secret-distribution-workflows-refuse-values-too-short-to-be-a-credential)
- `2026-07-27` — [build-once/promote-to-prod: `build_only`, release-relative GAR retention, and the first tests in this repo](#2026-07-27--build-oncepromote-to-prod-build_only-release-relative-gar-retention-and-the-first-tests-in-this-repo)
- `2026-07-27` — [`DECISIONS.md` restructured: index + age-based archive (no deletions)](#2026-07-27--decisionsmd-restructured-index--age-based-archive-no-deletions)
- `2026-07-27` — [Fleet-wide caller repin to `v1.15.0`, driven by an annotation sweep](#2026-07-27--fleet-wide-caller-repin-to-v1150-driven-by-an-annotation-sweep)
- `2026-07-27` — [`ci-go`/`ci-node`: opt-in README badges close the last test-and-lint parity gap](#2026-07-27--ci-goci-node-opt-in-readme-badges-close-the-last-test-and-lint-parity-gap)
- `2026-07-24` — [actions-group major bumps (#18): Node-24 runner floor is the only breaking change](#2026-07-24--actions-group-major-bumps-18-node-24-runner-floor-is-the-only-breaking-change)
- `2026-07-24` — [`retire-gar-packages` shellcheck SC2020 breaking CI on every PR (bug fix)](#2026-07-24--retire-gar-packages-shellcheck-sc2020-breaking-ci-on-every-pr-bug-fix)
- `2026-07-15` — [`ci-go` secret renamed `github_token` → `go_private_token` (bug fix)](#2026-07-15--ci-go-secret-renamed-github_token--go_private_token-bug-fix)
- `2026-07-15` — [forward-only extended to the stage build workflows (opt-in)](#2026-07-15--forward-only-extended-to-the-stage-build-workflows-opt-in)
- `2026-07-15` — [forward-only guard on `promote-image` (phase 3; opt-in)](#2026-07-15--forward-only-guard-on-promote-image-phase-3-opt-in)
- `2026-07-15` — [live-commit stamping across deploy/promote (phase 2 of the release-process plan)](#2026-07-15--live-commit-stamping-across-deploypromote-phase-2-of-the-release-process-plan)
- `2026-07-15` — [`rollback-service` built; no pin (push-based, not GitOps); triggers stay caller-owned](#2026-07-15--rollback-service-built-no-pin-push-based-not-gitops-triggers-stay-caller-owned)
- `2026-07-15` — [release-process model documented; transient rollback fenced out-of-band](#2026-07-15--release-process-model-documented-transient-rollback-fenced-out-of-band)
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

109 entries total — 99 here, 10 in [`DECISIONS-ARCHIVE.md`](DECISIONS-ARCHIVE.md). Newest first; archived entries link across to that file.

- `2026-10-20` — [cleanup-secret-versions: pass etag verbatim (quotes kept) and fail when no mutation succeeded](#2026-10-20--cleanup-secret-versions-pass-etag-verbatim-quotes-kept-and-fail-when-no-mutation-succeeded)
- `2026-10-20` — [sync-bundle-key: value-safety guards and an opt-in strict_values mode](#2026-10-20--sync-bundle-key-value-safety-guards-and-an-opt-in-strict_values-mode)
- `2026-10-20` — [Secret values come only from GitHub secrets; no hand writes to Secret Manager](#2026-10-20--secret-values-come-only-from-github-secrets-no-hand-writes-to-secret-manager)
- `2026-10-20` — [Drop the deprecated protected_service_accounts input and flag (owner ruling)](#2026-10-20--drop-the-deprecated-protected_service_accounts-input-and-flag-owner-ruling)
- `2026-10-20` — [Ruling 21 review fixes: F5/F6 uniqueness, F7 waits for act_as, F6 own deployers only](#2026-10-20--ruling-21-review-fixes-f5f6-uniqueness-f7-waits-for-act_as-f6-own-deployers-only)
- `2026-10-20` — [One writer per service-account policy: suffix rule, derived runtime SA, F7 writes no SA policy (ruling 21)](#2026-10-20--one-writer-per-service-account-policy-suffix-rule-derived-runtime-sa-f7-writes-no-sa-policy-ruling-21)
- `2026-10-20` — [Repos-as-code review fixes: protected SAs, repo-admin self-grant, GKE deferred, visibility never written](#2026-10-20--repos-as-code-review-fixes-protected-sas-repo-admin-self-grant-gke-deferred-visibility-never-written)
- `2026-10-20` — [Repos as code: a per-project register and independent, report-first features](#2026-10-20--repos-as-code-a-per-project-register-and-independent-report-first-features)
- `2026-10-19` — [Local gate is CI: one make target per check, a committed pre-push hook](#2026-10-19--local-gate-is-ci-one-make-target-per-check-a-committed-pre-push-hook)
- `2026-10-19` — [R2 bucket workflows: shared ops bodies, immutable versions, forward-only latest](#2026-10-19--r2-bucket-workflows-shared-ops-bodies-immutable-versions-forward-only-latest)
- `2026-10-19` — [CI pins actionlint and shellcheck](#2026-10-19--ci-pins-actionlint-and-shellcheck)
- `2026-10-16` — [`v3.6.1` released (release-flow: untitled dispatch on a tag resolves to that tag)](#2026-10-16--v361-released-release-flow-untitled-dispatch-on-a-tag-resolves-to-that-tag)
- `2026-10-16` — [release-flow: an untitled dispatch on a vX.Y.Z tag resolves to that tag](#2026-10-16--release-flow-an-untitled-dispatch-on-a-vxyz-tag-resolves-to-that-tag)
- `2026-10-15` — [`v3.6.0` released (`cleanup-gar-images` opt-in `fail_on_inert`)](#2026-10-15--v360-released-cleanup-gar-images-opt-in-fail_on_inert)
- `2026-10-15` — [`cleanup-gar-images`: opt-in `fail_on_inert` makes an inert sweep fail the run](#2026-10-15--cleanup-gar-images-opt-in-fail_on_inert-makes-an-inert-sweep-fail-the-run)
- `2026-10-15` — [`v3.5.2` released (neutral service names, older `ops-subset` alias removed)](#2026-10-15--v352-released-neutral-service-names-older-ops-subset-alias-removed)
- `2026-10-15` — [Public repo names no consumer service — neutral role names, older `ops-subset` alias removed](#2026-10-15--public-repo-names-no-consumer-service--neutral-role-names-older-ops-subset-alias-removed)
- `2026-10-15` — [`v3.5.1` released (`release-flow` YAML 1.2 booleans)](#2026-10-15--v351-released-release-flow-yaml-12-booleans)
- `2026-10-15` — [`release-flow`: YAML specs read with YAML 1.2 booleans — `off` is not `false`](#2026-10-15--release-flow-yaml-specs-read-with-yaml-12-booleans--off-is-not-false)
- `2026-10-15` — [`v3.5.0` released (`release-flow` breaking-approved waiver)](#2026-10-15--v350-released-release-flow-breaking-approved-waiver)
- `2026-10-15` — [Release flow: a `breaking-approved` label waives an exact list of breaking changes (supersedes the no-approval ruling)](#2026-10-15--release-flow-a-breaking-approved-label-waives-an-exact-list-of-breaking-changes-supersedes-the-no-approval-ruling)
- `2026-10-15` — [Root release checks contracts between services only — no removal-approval list (2026-10-15)](#2026-10-15--root-release-checks-contracts-between-services-only--no-removal-approval-list-2026-10-15)
- `2026-10-13` — [`release-flow`: the release-PR check example triggers on manifests only (`releases/*.yaml`)](#2026-10-13--release-flow-the-release-pr-check-example-triggers-on-manifests-only-releasesyaml)
- `2026-10-13` — [`release-flow`: the App key is a declared secret passed BY NAME — `inherit` passes nothing across orgs](#2026-10-13--release-flow-the-app-key-is-a-declared-secret-passed-by-name--inherit-passes-nothing-across-orgs)
- `2026-10-13` — [`release-flow`: `app-id` must resolve at the caller — an environment-only variable is empty](#2026-10-13--release-flow-app-id-must-resolve-at-the-caller--an-environment-only-variable-is-empty)
- `2026-10-13` — [`v3.3.0` released (`release-flow`); the `checks` output schema was under-documented](#2026-10-13--v330-released-release-flow-the-checks-output-schema-was-under-documented)
- `2026-10-13` — [`release-flow`: the proven multi-repo release flow, shared — CLI action, four workflows, publish in per-service slots](#2026-10-13--release-flow-the-proven-multi-repo-release-flow-shared--cli-action-four-workflows-publish-in-per-service-slots)
- `2026-10-12` — [`refresh-api-spec` is a composite action: fetch, compare by meaning, one PR, merge only on the caller's checks](#2026-10-12--refresh-api-spec-is-a-composite-action-fetch-compare-by-meaning-one-pr-merge-only-on-the-callers-checks)
- `2026-10-09` — [`promote-image` `skip_existing_tag`: a same-digest re-run skips the retag, another digest fails](#2026-10-09--promote-image-skip_existing_tag-a-same-digest-re-run-skips-the-retag-another-digest-fails)
- `2026-10-08` — [`check-release-gate` is a composite action that only reads: newest GitHub Actions run, never waits](#2026-10-08--check-release-gate-is-a-composite-action-that-only-reads-newest-github-actions-run-never-waits)
- `2026-10-07` — [`TESTING-STANDARD` follows the rewritten testing skill: injected stand-ins, root-only cross-repo, release log, no schedule by default](#2026-10-07--testing-standard-follows-the-rewritten-testing-skill-injected-stand-ins-root-only-cross-repo-release-log-no-schedule-by-default)
- `2026-10-05` — [`mount_path` is required on the three bundle-remount workflows (next release is `v3.0.0`)](#2026-10-05--mount_path-is-required-on-the-three-bundle-remount-workflows-next-release-is-v300)
- `2026-10-04` — [Public repo names no private consumer: pseudonyms and placeholders, history left alone](#2026-10-04--public-repo-names-no-private-consumer-pseudonyms-and-placeholders-history-left-alone)
- `2026-09-23` — [`v2.10.0` is a minor: one new workflow, additive inputs on two](#2026-09-23--v2100-is-a-minor-one-new-workflow-additive-inputs-on-two)
- `2026-09-23` — [`logs.crash_loop` keys on GoFr's `jsonPayload.level`, because GoFr never sets `severity`](#2026-09-23--logscrash_loop-keys-on-gofrs-jsonpayloadlevel-because-gofr-never-sets-severity)
- `2026-09-23` — [`service-alerts`: alerts as data, rendered from a semantic spec, applied by the existing bodies](#2026-09-23--service-alerts-alerts-as-data-rendered-from-a-semantic-spec-applied-by-the-existing-bodies)
- `2026-09-23` — [`v2.9.0` is a minor: one new workflow, and callers opt in with their own job](#2026-09-23--v290-is-a-minor-one-new-workflow-and-callers-opt-in-with-their-own-job)
- `2026-09-18` — [`verify-metrics-arrival`: three outcomes, because a probe that cannot see must not read as happy](#2026-09-18--verify-metrics-arrival-three-outcomes-because-a-probe-that-cannot-see-must-not-read-as-happy)
- `2026-09-15` — [RCA: a routine "revision in use" killed the whole revisions sweep, because `set -uo pipefail` does not clear `-e`](#2026-09-15--rca-a-routine-revision-in-use-killed-the-whole-revisions-sweep-because-set--uo-pipefail-does-not-clear--e)
- `2026-09-15` — [`uses: ./actions/x` resolves against the CALLER's workspace, so the cleanup sweeps stay two workflows](#2026-09-15--uses-actionsx-resolves-against-the-callers-workspace-so-the-cleanup-sweeps-stay-two-workflows)
- `2026-09-13` — [RCA: 17 `DECISIONS.md` index links pointed at nothing, because the anchor ate a space the em dash left behind](#2026-09-13--rca-17-decisionsmd-index-links-pointed-at-nothing-because-the-anchor-ate-a-space-the-em-dash-left-behind)
- `2026-09-13` — [`TODO.md` gets a status index and an archive split; ten checkboxes were lying](#2026-09-13--todomd-gets-a-status-index-and-an-archive-split-ten-checkboxes-were-lying)
- `2026-09-07` — [`v2.7.0` is a minor, not a patch: the gate can newly fail a caller that never changed](#2026-09-07--v270-is-a-minor-not-a-patch-the-gate-can-newly-fail-a-caller-that-never-changed)
- `2026-09-07` — [`validate-alerts` enforces actionability: a page must carry triage, and clear](#2026-09-07--validate-alerts-enforces-actionability-a-page-must-carry-triage-and-clear)
- `2026-09-07` — [RCA: `bootstrap-alerts` rejected the JSON policies its own linter had just accepted](#2026-09-07--rca-bootstrap-alerts-rejected-the-json-policies-its-own-linter-had-just-accepted)
- `2026-09-06` — [RCA: `v2.6.1` shipped stamping `v2.6.0` — the release stamp is a step, not a property](#2026-09-06--rca-v261-shipped-stamping-v260--the-release-stamp-is-a-step-not-a-property)
- `2026-09-06` — [GAR cleanup was red on deletions that had succeeded: `del_one` now trusts a readback](#2026-09-06--gar-cleanup-was-red-on-deletions-that-had-succeeded-del_one-now-trusts-a-readback)
- `2026-09-05` — [The pin gate is verified by running it, not by grepping for it](#2026-09-05--the-pin-gate-is-verified-by-running-it-not-by-grepping-for-it)
- `2026-09-05` — [The `testing` skill becomes source of truth; TESTING-STANDARD.md follows it](#2026-09-05--the-testing-skill-becomes-source-of-truth-testing-standardmd-follows-it)
- `2026-09-01` — [RCA: testing the MQL layer found two bugs in it — a missing query list read as "zero, all fine", and a GNU-only word boundary](#2026-09-01--rca-testing-the-mql-layer-found-two-bugs-in-it--a-missing-query-list-read-as-zero-all-fine-and-a-gnu-only-word-boundary)
- `2026-09-01` — [`validate-alerts` executed MQL only: PromQL passed a lint and was never run](#2026-09-01--validate-alerts-executed-mql-only-promql-passed-a-lint-and-was-never-run)
- `2026-08-25` — [A testing standard ships as docs, before it ships as a reusable workflow](#2026-08-25--a-testing-standard-ships-as-docs-before-it-ships-as-a-reusable-workflow)
- `2026-08-24` — [`cloud-run-update`: empty means "do not touch", and it never deploys an image](#2026-08-24--cloud-run-update-empty-means-do-not-touch-and-it-never-deploys-an-image)
- `2026-08-24` — [`bootstrap-cf-dns`: the full-ruleset PUT was deleting another workflow's Origin Rules](#2026-08-24--bootstrap-cf-dns-the-full-ruleset-put-was-deleting-another-workflows-origin-rules)
- `2026-08-24` — [`bootstrap-cf-service`: two routes to one hostname, and the origin host stops being hand-copied](#2026-08-24--bootstrap-cf-service-two-routes-to-one-hostname-and-the-origin-host-stops-being-hand-copied)
- `2026-08-24` — [`deploy-cloudflare-worker`: wrangler owns the worker's config, this workflow owns everything around the deploy](#2026-08-24--deploy-cloudflare-worker-wrangler-owns-the-workers-config-this-workflow-owns-everything-around-the-deploy)
- `2026-08-24` — [RCA: the sweep demanded a project-wide role to check a typo, and collapsed multi-secret lists](#2026-08-24--rca-the-sweep-demanded-a-project-wide-role-to-check-a-typo-and-collapsed-multi-secret-lists)
- `2026-08-21` — [`setup-buildx-action` 4.3.0 merged without a release: a tag is a fleet event, a patch bump is not](#2026-08-21--setup-buildx-action-430-merged-without-a-release-a-tag-is-a-fleet-event-a-patch-bump-is-not)
- `2026-08-21` — [v2.4.0: `buildcache` leaves the default keep-set — a moving tag the default policy forbids](#2026-08-21--v240-buildcache-leaves-the-default-keep-set--a-moving-tag-the-default-policy-forbids)
- `2026-08-21` — [Three workflows shipped undocumented; a generator cannot catch absence from a hand-maintained list](#2026-08-21--three-workflows-shipped-undocumented-a-generator-cannot-catch-absence-from-a-hand-maintained-list)
- `2026-08-20` — [Three writers of one secret blob held three different locks (bug fix)](#2026-08-20--three-writers-of-one-secret-blob-held-three-different-locks-bug-fix)
- `2026-08-17` — [Delayed destruction (`version_destroy_ttl`) exists — it simplifies the sweeper but does not replace it](#2026-08-17--delayed-destruction-version_destroy_ttl-exists--it-simplifies-the-sweeper-but-does-not-replace-it)
- `2026-08-17` — [`keep_enabled_count` on the writers: disable is inline, destroy stays in the sweeper](#2026-08-17--keep_enabled_count-on-the-writers-disable-is-inline-destroy-stays-in-the-sweeper)
- `2026-08-16` — [`cleanup-secret-versions`: quarantine, not deletion — and the `:latest`-resolves-at-deploy premise was wrong](#2026-08-16--cleanup-secret-versions-quarantine-not-deletion--and-the-latest-resolves-at-deploy-premise-was-wrong)
- `2026-08-13` — [`cleanup_latest_tag` (v2.2.0): a stranded `:latest` is cleaned by the sweep that strands it, as a convergence rule](#2026-08-13--cleanup_latest_tag-v220-a-stranded-latest-is-cleaned-by-the-sweep-that-strands-it-as-a-convergence-rule)
- `2026-08-13` — [Fleet repinned to v2.1.2: drift is closed to zero on a behaviour-neutral tag, deliberately](#2026-08-13--fleet-repinned-to-v212-drift-is-closed-to-zero-on-a-behaviour-neutral-tag-deliberately)
- `2026-08-13` — [`retire-gar-packages` handles immutability, and preserves it rather than deciding it](#2026-08-13--retire-gar-packages-handles-immutability-and-preserves-it-rather-than-deciding-it)
- `2026-08-12` — [A locked repo the sweep cannot unlock degrades to untagged-only instead of failing](#2026-08-12--a-locked-repo-the-sweep-cannot-unlock-degrades-to-untagged-only-instead-of-failing)
- `2026-08-12` — [`cleanup-gar-images` v2.1.0: the sweep now ENABLES immutable tags, it does not merely restore them](#2026-08-12--cleanup-gar-images-v210-the-sweep-now-enables-immutable-tags-it-does-not-merely-restore-them)
- `2026-08-11` — [`cleanup-gar-images` plans are mostly impossible fleet-wide; one caller stalled completely (bug fix)](#2026-08-11--cleanup-gar-images-plans-are-mostly-impossible-fleet-wide-one-caller-stalled-completely-bug-fix)
- `2026-08-11` — [`badge_insert`: default-on badges may still be given to a repo, but it is now a nameable choice](#2026-08-11--badge_insert-default-on-badges-may-still-be-given-to-a-repo-but-it-is-now-a-nameable-choice)
- `2026-08-11` — [`cleanup-gar-images` v2.0.0: retention is release-relative, not age-based](#2026-08-11--cleanup-gar-images-v200-retention-is-release-relative-not-age-based)
- `2026-08-11` — [Hard-error audit: a badge push failure could fail a caller's CI (bug fix)](#2026-08-11--hard-error-audit-a-badge-push-failure-could-fail-a-callers-ci-bug-fix)
- `2026-08-11` — [The GAR 105-vs-103 delta is a wall-clock boundary crossing, not a logic change (root cause; corrects the earlier correction)](#2026-08-11--the-gar-105-vs-103-delta-is-a-wall-clock-boundary-crossing-not-a-logic-change-root-cause-corrects-the-earlier-correction)
- `2026-08-11` — [Opt-in `node_modules` caching on `ci-node` and `deploy-cloudflare-pages`; Pages gains a separate `install_command`](#2026-08-11--opt-in-node_modules-caching-on-ci-node-and-deploy-cloudflare-pages-pages-gains-a-separate-install_command)
- `2026-08-11` — [Release version sweep automated: doc pins + a `WORKFLOW_VERSION` stamp, enforced twice](#2026-08-11--release-version-sweep-automated-doc-pins--a-workflow_version-stamp-enforced-twice)
- `2026-08-11` — [`deploy-cloudflare-pages` gains an opt-in, blocking post-deploy smoke check](#2026-08-11--deploy-cloudflare-pages-gains-an-opt-in-blocking-post-deploy-smoke-check)
- `2026-08-11` — [`cleanup-gar-images` unlocks and relocks immutable tags, and fails closed on both ends](#2026-08-11--cleanup-gar-images-unlocks-and-relocks-immutable-tags-and-fails-closed-on-both-ends)
- `2026-08-11` — [Onboarding retrospective: a generated contract file, an agent guide, and CI that keeps both honest](#2026-08-11--onboarding-retrospective-a-generated-contract-file-an-agent-guide-and-ci-that-keeps-both-honest)
- `2026-08-11` — [the `cleanup-gar-images` "keep-only" invariant is not true (correction)](#2026-08-11--the-cleanup-gar-images-keep-only-invariant-is-not-true-correction)
- `2026-08-11` — [Default-on badges must not fail CI for callers without a coverage report (bug fix)](#2026-08-11--default-on-badges-must-not-fail-ci-for-callers-without-a-coverage-report-bug-fix)
- `2026-08-11` — [README badges on by default; the badge job stops dictating caller permissions](#2026-08-11--readme-badges-on-by-default-the-badge-job-stops-dictating-caller-permissions)
- `2026-08-11` — [Private npm registry auth on `ci-node` + `deploy-cloudflare-pages`, delegated to `setup-node`](#2026-08-11--private-npm-registry-auth-on-ci-node--deploy-cloudflare-pages-delegated-to-setup-node)
- `2026-07-28` — [`promote-image` races the build it promotes from: bounded `source_wait_seconds`, plus the first executable `run:`-body tests (bug fix)](#2026-07-28--promote-image-races-the-build-it-promotes-from-bounded-source_wait_seconds-plus-the-first-executable-run-body-tests-bug-fix)
- `2026-07-28` — [`run-db-job` built; `docker_target` added; the runner-side prebuild hook deliberately left out](#2026-07-28--run-db-job-built-docker_target-added-the-runner-side-prebuild-hook-deliberately-left-out)
- `2026-07-27` — [`deploy-cloud-run` Summary step fails a successful job when there is no service URL (bug fix)](#2026-07-27--deploy-cloud-run-summary-step-fails-a-successful-job-when-there-is-no-service-url-bug-fix)
- `2026-07-27` — [Secret-distribution workflows refuse values too short to be a credential](#2026-07-27--secret-distribution-workflows-refuse-values-too-short-to-be-a-credential)
- `2026-07-27` — [build-once/promote-to-prod: `build_only`, release-relative GAR retention, and the first tests in this repo](#2026-07-27--build-oncepromote-to-prod-build_only-release-relative-gar-retention-and-the-first-tests-in-this-repo)
- `2026-07-27` — [`DECISIONS.md` restructured: index + age-based archive (no deletions)](#2026-07-27--decisionsmd-restructured-index--age-based-archive-no-deletions)
- `2026-07-27` — [Fleet-wide caller repin to `v1.15.0`, driven by an annotation sweep](#2026-07-27--fleet-wide-caller-repin-to-v1150-driven-by-an-annotation-sweep)
- `2026-07-27` — [`ci-go`/`ci-node`: opt-in README badges close the last test-and-lint parity gap](#2026-07-27--ci-goci-node-opt-in-readme-badges-close-the-last-test-and-lint-parity-gap)
- `2026-07-24` — [actions-group major bumps (#18): Node-24 runner floor is the only breaking change](#2026-07-24--actions-group-major-bumps-18-node-24-runner-floor-is-the-only-breaking-change)
- `2026-07-24` — [`retire-gar-packages` shellcheck SC2020 breaking CI on every PR (bug fix)](#2026-07-24--retire-gar-packages-shellcheck-sc2020-breaking-ci-on-every-pr-bug-fix)
- `2026-07-15` — [`ci-go` secret renamed `github_token` → `go_private_token` (bug fix)](#2026-07-15--ci-go-secret-renamed-github_token--go_private_token-bug-fix)
- `2026-07-15` — [forward-only extended to the stage build workflows (opt-in)](#2026-07-15--forward-only-extended-to-the-stage-build-workflows-opt-in)
- `2026-07-15` — [forward-only guard on `promote-image` (phase 3; opt-in)](#2026-07-15--forward-only-guard-on-promote-image-phase-3-opt-in)
- `2026-07-15` — [live-commit stamping across deploy/promote (phase 2 of the release-process plan)](#2026-07-15--live-commit-stamping-across-deploypromote-phase-2-of-the-release-process-plan)
- `2026-07-15` — [`rollback-service` built; no pin (push-based, not GitOps); triggers stay caller-owned](#2026-07-15--rollback-service-built-no-pin-push-based-not-gitops-triggers-stay-caller-owned)
- `2026-07-15` — [release-process model documented; transient rollback fenced out-of-band](#2026-07-15--release-process-model-documented-transient-rollback-fenced-out-of-band)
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

## 2026-10-29 — Re-vendor workflow-preflight: PIN_DRIFT reads strategy.matrix values

**What:** re-vendored `scripts/workflow_preflight.py` and `scripts/test_workflow_preflight.py` from the
canonical checker. The copy was several canonical changes behind (475-line diff), and the trigger is
parity `PIN_DRIFT` now reading `strategy.matrix` values: a `with:` value that is exactly `${{ matrix.KEY }}`
is checked against every literal matrix value of KEY, `include:` entries too.

**Why:** keep the vendored copy equal to canonical, so this repo's gate runs the same rules as the
rest of the fleet. A matrix leg pinned off the config version used to be invisible to parity.

**Verified:** `make preflight` green with the new copy (lint 48 workflows / 199 uses, parity 14 jobs
mapped, calls, refs 75 references). The vendored tests pass: 167, 3 skipped (VendorTests, no vendor.sh here). This
repo has no matrix version fields, so no verdict changes. Not vendored: `laptop_status.sh` and
`hookaudit.py`. This repo has never carried them, the checker does not import them, and adopting
them is a separate decision.

## 2026-10-28 — PLATFORM.md: images build at the version tag, not on every push to main (fleet CI trigger policy)

**What:** `docs/PLATFORM.md` §2 gains a "When CI runs" paragraph, and its CI step now says "every
PR" (a repo with no PRs runs it in its tag gate) instead of "every PR/push". No workflow changed.

**Why:** a fleet CI trigger policy (owner, 2026-10-28) moves tests and image builds off push-to-main:
unit and hygiene run on the pull request (or in the tag gate where a repo has no PRs), and the image
is built once when a version tag is cut, then promoted by digest. This supersedes the
"build on every push to main" half of the 2026-07-27 build-once entry. Build-once and
promote-by-retag stand, and `build_only` on `deploy-cloud-run` remains the build step; only the event
that starts the build moves.

## 2026-10-26 — rotate-external-secret review fixes: phase marker, resume-put, structural test (RCA)

Critic review of the rotate-external-secret branch (`.scratch/rw-rebase/critic.md`), five findings fixed.

**RCA of F1 (high): the env secret could be written while the state still said "nothing pending".**
Symptom: none seen in production; found in review. A run died (transient 5xx on the state write, rate limit
or cancel) after the Worker PUT and the environment-secret write but before `pending` was recorded. State
stayed `{current A, pending "", rotated_at <old>}` with both Worker slots present and the environment secret
holding the NEW value. Root cause: the order was PUT, write env, record pending, and the retire branch trusted
"both slots, no pending, grace reached" to mean "the other slot is the old value". With a stale `rotated_at`
the next daily run deleted the new slot while a service sync could already have shipped it: every signature
rejected until the following day's rotation. The old doc line called this case safe. Swapping the order is no
fix (pending recorded, env write failed: the sync would ship the OLD value, promote the new slot, retire the
old one). Why it was not caught: tests drove each script with hand-injected state, so no test followed the
failure of one step into the next run's decision. Fix: the state carries a `phase`. `pending` and `phase=put`
are recorded before the PUT, `phase=env` after the environment write. `pending` with `put` is the new branch `resume-put`: a Worker secret cannot be read back, so it generates a fresh
value, overwrites (or creates) the pending slot, writes the environment secret, marks `env` and syncs.
`pending` with `env` is the old pending-sync. Retire fires only when `pending` is empty, which now arises
only after a promote. Residual window (documented): a service sync between the earlier env write and
resume-put shipped a value that resume-put replaces; its immediate sync fixes it. Prevention: F2.

**F2: a structural test reads `action.yml`** (step order, each step's `if:`, the env wiring of the state
steps, notably Promote's current coming from the pending slot) and proves itself with in-test mutations
(Promote from `decide.current`, Record pending after the PUT, Retire gated on noop, Promote under `always()`);
two leak checks that grepped strings the code never uses were rewritten to assert real properties.

**F3: sync success is trusted without a read-back** (no GCP identity, Worker secrets are unreadable). So the
contract is stated (success MUST mean bundle written AND signer rolled) and a truthy `dry_run` key in
`sync_inputs_json` is refused. **F4:** the deprecation notice named v5.1.0; the feature ships in v5.2.0.
**F5:** `grace_hours` 0 let a re-run right after a promote retire the old slot at once; the floor is 1.

## 2026-10-23 — bootstrap-cf-service: pre-flight authorized domains before any mapping change; retry the retarget smoke probe

**Symptom.** A consumer's hostname served nothing for about 2.5 h after a `retarget_from` run; the service itself stayed healthy. The run deleted the live mapping, then `domain-mappings create` failed with `run.authorizeddomains.list` denied; after the grant it failed again ("domain does not appear to be verified ... no verified domains"). A later single smoke probe, right after CertificateProvisioned, got curl rc=35 (TLS handshake) and failed a run whose move had worked.

**Root cause.** (1) The documented permission list omitted `run.authorizeddomains.list`, which `domain-mappings create` needs. (2) The docs never said the calling account must be a Search Console **Owner** (not a "Full" user) of the base domain; every earlier mapping had been made by a human Owner, and verification is per account, not per project. (3) The re-target deletes before anything proves the caller can create. Contributing: a single-shot probe fails while the edge is still serving the new cert.

**Why it wasn't caught.** The consumer's role tests asserted the documented list; dry-run exercised no permission; first live use was a production hostname; ownership lives outside IAM.

**Fix.** Docs and header list `run.authorizeddomains.list` plus a "Domain ownership is not IAM" section. A new pre-flight step (dns-only, retarget or not, also on dry run) GETs `run.googleapis.com/v1/projects/<p>/locations/<r>/authorizeddomains` with the caller's token, asserts HTTP 200, and refuses unless a listed domain equals the hostname or is a dot-suffix parent of it (missing `domains` key = empty). The retarget smoke probe retries connection/TLS failures every 15 s for up to 10 min (env `PROBE_TIMEOUT`/`PROBE_INTERVAL`, for tests); a wrong status after connecting still fails at once. Side effect: the probe no longer builds "000000" from curl's `-w` output plus `|| echo 000`, so the non-retarget "no response yet" warning now actually fires.

**Prevention.** "Caller cannot create the mapping" is now a pre-flight failure with nothing deleted. Tests cover the parent-domain match (including `notexample.com`), 403, empty list, and the probe retry matrix. UNVERIFIED: the endpoint's behaviour for an account with no domains is taken as `{}` per a live observation, not documented by Google. Non-retarget runs keep their single-shot probe (warn on no response), unchanged by design.

## 2026-10-23 — Public Cloud Run service via F7 public: true; deploy-cloud-run reads the invoker back (v5.1.0, RCA)

**Decision.** A Cloud Run service is made public by F7 (`repos-deploy-scope`), from a new
`public: true` key on its `deploys` entry, and `deploy-cloud-run` now reads the service policy back
when `deploy_flags` asks for `--allow-unauthenticated`. Additive, v5.1.0.

**Why F7 owns it.** F7 already writes the service's resource-level IAM as `repo-admin`, from the
org's `project` repo under environment `repo-admin`, which is also where the domain mapping runs.
The access-provisioning side models no service bindings. The service repo's deployer holds
`run.developer` on its own service: it can read who may call the service (`getIamPolicy`) but not
change it (no `setIamPolicy`). Giving it `run.admin` would let every service repo open itself to the
internet, so the grant stays with the one writer. No new verb: the grant is an `add-resource-binding`
of `run.service` + `roles/run.invoker` + `allUsers`, the only non-service-account member the apply
step accepts, so "no verb makes anything public" still holds.

**Turning `public` off (owner Q1, 2026-10-23).** F7 never removes a grant. A service where `allUsers`
holds `roles/run.invoker` but whose entry has no `public: true` is `drift{would:
"remove-public-invoker"}` in every mode, with a run warning, and a person removes it. The fetch step
already read the service policy, so no new read was needed.

**Read-back, not a grep (owner Q2, 2026-10-23).** The check reads the real policy and fails unless
`allUsers` holds `roles/run.invoker`; an unreadable policy fails too. Grepping gcloud's warning would
break the day the wording changes, and would miss any other reason the policy did not take.

**Review fixes (critic, 2026-10-23).** (1) The check is the job's LAST step: the revision is already
serving when it runs, and a failure placed earlier skipped the Deployment marker the forward-only
guard reads, so a later older deploy would have passed as forward. (2) The last of
`--allow-unauthenticated` / `--no-allow-unauthenticated` decides, so an override is not a false
failure. (3) Defence in depth: the Plan step lists the register's `public: true` services into
`public.json` straight from the register, and the apply step refuses an `allUsers` binding on any
other service, so a planner bug cannot open an unlisted service (before this, the worst planner bug
could only grant a service account `run.developer`).

**RCA: deploy-cloud-run went green on a service that answered 403 to every request.**

- **Symptom.** Consumer B's new service deployed green with `--allow-unauthenticated` in
  `deploy_flags`, and every request got 403.
- **Root cause.** The workflow assumed `gcloud run deploy --allow-unauthenticated` either sets the
  policy or fails. With a deployer that lacks `run.services.setIamPolicy` (F7's deployer holds only
  `run.developer`: 89 permissions, `getIamPolicy` present, `setIamPolicy` absent), gcloud prints a
  warning and exits 0. Separately, F7 creates every service with `--no-allow-unauthenticated` and
  had no way to say a service should be public, so there was no sanctioned path at all.
- **Why it wasn't caught.** The step tests stub gcloud and check the argv sent, never the state that
  results. Nobody checked the flag against the permissions of the deployer F7 creates.
- **Fix.** F7 `public: true` grants the invoker binding; deploy-cloud-run's new step "Check public
  access" reads the policy after the deploy and fails with the fix (`public: true`, run F7 from the
  `project` repo).
- **Prevention.** Tests: `tests/run_repos_deploy_plan_tests.py` (`public_*`, `q1_*`),
  `tests/run_repos_apply_step_tests.py` (the invoker shape and seven refused neighbours),
  `tests/run_deploy_env_tests.py` (`public_cases`). Rule for new steps: when a cloud CLI can
  "succeed" with a warning, check the resulting state, not the exit code.
- **Live proof (2026-10-28).** The first production deploy of a consumer service through the
  release that carries "Check public access" ran the step to success, and the service answered
  publicly with its new version afterwards. The run is recorded in that consumer's private release
  ledger.

## 2026-10-22 — rotate-external-secret: rotate externally shared secrets from the project repo with alternating slots (v5.2.0)

Owner rulings 2026-10-22, plan `plans/2026-10-22-rotate-external-secret.md`. Added the reusable
workflow and composite action `rotate-external-secret` (v5.2.0, additive); `rotate-worker-signing-secret`
is deprecated (notice step, docs banners) and removed in v6.

**Rulings 1-13, summarised.** Only secrets shared with an EXTERNAL system (Cloudflare tokens and Worker
secrets, third-party credentials) are rotated from the org's project repo; bundle sync of human-set values
and `cleanup-secret-versions` stay per service; internal-only keys (a signing keypair verified through the
service's own JWKS) are not moved, so a private key never also lives in a GitHub environment secret. The
flow: generate, set on the external system while the old value stays valid, write the service repo's
environment secret via the org's relay GitHub App, dispatch the service's own sync, wait (at most 30
minutes) for the run named by a unique `correlation_id` to succeed, retire the old value after a grace
period (input, default 24 h). Any failure before retirement leaves the old value valid. First version:
Cloudflare Worker secrets only.

**Why alternating slots.** Two Worker secret names (`slot_a`, `slot_b`) alternate, so the new value goes
into the empty slot and the old one stays live untouched. The old value is therefore never read back or
stored anywhere (the previous rotator copied it into a PREVIOUS slot and had to hold it in the bundle).

**Why a state variable and a daily cron.** The grace period (24 h) outlives a job (6 h), so the old slot
is retired by a LATER run. One non-secret repo variable `{current, pending, rotated_at}` lets a daily run
advance a small state machine (pending-sync / retire / rotate / adopt / no-op / refuse) and makes every
failure resumable: `pending` stays set until the sync succeeds, and nothing is retired while it is set.
Ambiguity (state names a missing slot, both slots and no state, unreadable state) refuses and changes
nothing. The wrapper job timeout is a constant 40 minutes because `wait_minutes` is capped at 30 and a
workflow expression cannot add 10.

**Why no GCP identity.** The service's own sync is the ONLY writer of its Secret Manager bundle (merge-only
since v5.0.0, so other keys are never dropped). The rotation holds the value as an environment secret of
the service repo but never touches the bundle, so the cross-repo bundle race disappears.

**Secret handling.** The new value is masked at generation, kept only in a 0600 file under `RUNNER_TEMP`
shredded in an `always()` step, and reaches `gh secret set` and Cloudflare on stdin; it is never a step
output, env var or summary line. `dry_run` defaults to true and every write script also refuses to run
under it.

## 2026-10-22 — sync-bundle-key is merge-only; remove_keys replaces mode and confirm_removed (v5.0.0)

Decision (owner ruling 2026-10-22: "the secret update script should just take the bundle and replace
the secrets being updated without changing/deleting other keys"): `sync-bundle-key` (composite action
and wrapper workflow) is merge-only in v5.0.0 (breaking, input contract). The `mode` and
`confirm_removed` inputs are removed. The new bundle is always the current bundle overlaid with the
payload; every other key is kept byte-for-byte. A new input `remove_keys` (CSV, default empty) is the
only way a key leaves the bundle: names trimmed, case-sensitive, env-name pattern; a name also in the
payload is refused, a name not in the bundle warns. This REVERSES the v4.0.0 decision (entry "RW v4:
pinning, replace mode, ...") that made `mode: replace` the default and made `secret_keys_file` the
desired state of the bundle. The `carry_keys` proposal in TODO.md is dropped as superseded.

Why: with `payload_source: environment`, a rotator-owned key (written by the rotators, held only in
the bundle) could be neither listed (the sync refused: no environment secret) nor left unlisted
(replace dropped it), so such callers fell back to `mode: merge` and lost removal. The rotators
(`replace-key.sh`) already patch one key and leave the rest; the owner wants the sync to behave the
same way. Reported by a consumer, 2026-10-22.

What is lost: implicit removal by deleting a line from the key list, and the whole-bundle desired-state
check (a listed key in neither the payload nor the bundle was refused). The P1 refusal of a listed key
missing from the job's secrets stays (it protects the payload, not the bundle).

What replaces it: `remove_keys`. Naming the key IS the confirmation, so `confirm_removed` is
redundant: the v4 guard existed to stop an accidental edit of the list from dropping keys, and under
merge-only nothing can be dropped by omission. Safety property checked, not weakened: a removal now
needs a positive, named, same-run act instead of an absence. A dry run still prints the removed names.

`secret_keys_file` now only names the keys to read from the job's secrets (environment source) and is
not read at all for the caller source (it was already unused in merge mode). An identical payload still
adds a version and rolls, as before. Migration note: docs/sync-bundle-key.md "Migrating from v4".
Not released here; version stamping is the release flow's job.

## 2026-10-22 — bootstrap-cf-service environment input — environment-scoped WIF trust (RCA)

**RCA: `bootstrap-cf-service` had no `environment` input, so an environment-scoped WIF trust could not authenticate.**

- **Symptom.** A consumer whose least-privilege domain-mapping service account is WIF-trusted only to
  the subject `repo:<org>/<repo>:environment:<name>` could not use `retarget_from` (v4.1.0): the
  Google auth step was rejected.
- **Root cause.** `retarget_from` assumed the caller's SA trust was repo/ref-scoped. A caller job that
  `uses:` a reusable workflow cannot set `environment:` itself, and the callee did not declare one, so
  the OIDC token minted in the callee carried no `environment` claim.
- **Why it wasn't caught.** The tests stub gcloud/curl and never mint a token; no review asked what
  subject the caller's trust expects.
- **Fix.** New optional input `environment` (string, default `''`), used as the job-level
  `environment:` of the single job `bootstrap`. Existing callers are unchanged. Chosen form:
  `${{ inputs.environment != '' && inputs.environment || null }}`. No file in this repo uses an
  empty environment (the sibling workflows default to a non-empty name), so "empty = none" had no
  precedent here; the conditional makes it explicit instead of relying on how GitHub treats `''`.
  actionlint accepts it.
- **Prevention.** Structural test in `tests/run_step_tests.py` asserts the input and the job wiring.
  Docs now say a caller with an environment-scoped trust passes `environment:`. Any new workflow that
  authenticates to GCP should offer `environment` from the start.

## 2026-10-21 — RCA: release stamp skipped action pins inside workflows

**RCA — the release stamp did not sweep action pins inside workflows (caught before v4.1.0 shipped).**

**Symptom.** Running `stamp_version.py v4.1.0` left both new wrapper workflows calling
`Just-Git-Dev/reusable-workflows/actions/<name>@v4.0.0`, and `--check --expect v4.1.0` still
reported the tree as consistent. Released as it was, workflow v4.1.0 would have called the action
at v4.0.0, where it does not exist, so every run of both wrappers would have failed.

**Root cause.** `scan()` and `sweep()` collected `…@vX.Y.Z` pins only from `doc_files()` (docs/,
README, AGENTS). Until v4.1.0 no published workflow called this repo by tag. The one self-call,
`release-plan.yml`, pins a SHA, so pins in docs were all that existed.

**Why it wasn't caught.** The plan and the C builder both stated that the stamp "sweeps
`actions/<name>@vX.Y.Z`". That was true of the regex and false of the set of files it was applied
to. Nobody checked the file set, and no test asserted that a workflow file is swept. The pre-merge
review accepted the same claim. The gap showed only when the stamp ran for real and the wrapper
lines were grepped afterwards.

**Fix.** A new `pin_files(root)` returns the docs plus the published (`workflow_call`) workflows.
`scan` and `sweep` both use it, so a stale in-workflow pin is now swept AND fails `--check`.

**Prevention.** `tests/run_stamp_tests.py::test_workflow_action_pins_are_swept_and_checked`
asserts that both wrappers are in the swept set and that their pins are collected by the scan. The
release step reads back the wrapper `uses:` lines after the stamp, before the tag.

## 2026-10-21 — v4.1.0 review fixes — composite-action inputs and the remap fail closed

**What:** the fixes from the pre-merge review of v4.1.0, made before anything shipped. They tighten
the rules for composite actions and the remap so that a mistake fails closed.

- **Secret names from `toJSON(secrets)` are matched case-insensitively.** GitHub secret names are
  case-insensitive and are often stored in uppercase. The exception is the caller-listed
  `secret_keys_file` keys, which are matched exactly because they become the payload's key names.
- **Boolean action inputs accept only `true` or `false`, and a first step validates them.** A
  composite input is a string. GitHub's `if:` compares case-insensitively and bash `=` does not, so
  `dry_run: True` used to be dry for one and live for the other, and `yes`/`1` were live writes.
- **The remap records `T_DELETE` only after the delete succeeded.** Before this fix, a failed
  delete (a missing `run.domainmappings.delete`) printed a map-back command that would have deleted
  the mapping that still works. The map-back now works in both states: `delete … || true`, then
  `create`.
- **The CAA check runs before Converge.** Its only purpose is to warn before the outage starts.
- **A checkout inside a composite action goes to a dedicated workspace subdirectory**
  (`.rw-sync-bundle-key`), never the workspace root. The root checkout's `clean: true` wiped the
  caller's own tree, which the old isolated reusable job never had to care about.
- **A digest reference needs three path segments** (`<project>/<repo>/<name>`), and the pin gate's
  own-action name must start with an alphanumeric character.

## 2026-10-21 — sync-bundle-key + rotate-worker-signing-secret as composite actions; rotator secret via env (RCA)

**What:** `sync-bundle-key` and `rotate-worker-signing-secret` are now composite actions
(`actions/<name>/action.yml` plus one shell script per step). The old reusable workflows are thin
wrappers whose single job calls the action at the same release tag. Existing callers keep the
same inputs, secrets and outputs.

**Why the action is the single source of truth:** an environment-level secret cannot cross an org
boundary into a reusable workflow (proven in PR #151). It does reach a step of the job that
declares `environment:`, and a composite action runs as steps of the CALLER's job. So a caller in
another org runs the action in its own environment job and passes `secrets_json: ${{ toJSON(secrets) }}`.
Keeping both a workflow body and an action body would let the two drift apart. The logic therefore
lives once, in scripts, which `make shellcheck` lints (inline action `run:` bodies are not
linted). The workflow stays as a wrapper so the existing callers' contract does not break.
WIF is unchanged, because the bindings key on `attribute.repository` (the caller repo) either way.

**Accepted limits:** a composite action cannot declare `concurrency:`, and no context exposes the
caller job's concurrency group. The action therefore always names the group the caller must
declare (`bundle-write-<project>-<secret>`). A direct caller gets it as a `::warning::`. A run
through our own wrapper, which declares the group itself and passes `concurrency_declared: 'true'`,
gets a `::notice::` (owner ruling, 2026-10-21). The action cannot read its own job's environment name either, so the caller
repeats it in the `environment` input for the branch-policy guard.

**D also fixes a secret-handling bug (RCA).**


**Symptom.** `rotate-worker-signing-secret.yml` wrote `${{ steps.gen.outputs.new_secret }}` (and
`${{ steps.cur.outputs.old_secret }}`) directly inside four `run:` bodies (bundle patch, the Worker
PRIMARY and PREVIOUS slot pushes). No run failed; the value was part of the rendered script text.

**Root cause.** GitHub substitutes `${{ }}` expressions into the step's script source BEFORE bash
starts. The secret therefore sat in the script text (anywhere the rendered script is shown or
logged, e.g. debug logging), masking only protected the log lines, and a value holding quotes,
`$(...)`, backticks or a backslash would have been parsed as shell, or as broken JSON in the Worker
payload. Today's value is `openssl rand -hex` output, so it was safe by accident, but the old
secret is read from the bundle and is arbitrary.

**Why it wasn't caught.** The step-body tests extract a body and run it with env vars; a body with
an unresolved `${{ }}` was never executed against a hostile value, and no check forbade expressions
in `run:`. zizmor's template-injection audit does not flag step OUTPUTS that are known-safe-looking.
The value being hex hid the problem in practice.

**Fix.** The logic moved into `actions/rotate-worker-signing-secret/*.sh`. The new and old secrets
and the Cloudflare token reach scripts only through `env:` (`NEW_SECRET`, `OLD_SECRET`,
`CF_API_TOKEN`) and are read as `"$VAR"`; they stay masked and travel between steps as heredoc
outputs. The Worker payload is built with `jq -n --arg`, so any value is valid JSON data.

**Prevention.** `tests/run_rotator_action_tests.py` (in `make step-bodies`) fails if any `${{ }}`
appears in a `run:` of the action or wrapper, or in any script, and runs the Worker-push scripts
with a hostile value (`a"b$(touch pwned)...`) asserting valid JSON and no execution.

## 2026-10-21 — pinned gate allows own composite actions at an exact vX.Y.Z tag

**What:** `scripts/check_pinned_actions.py` (the `pinned` gate) now accepts
`Just-Git-Dev/reusable-workflows/actions/<name>@vX.Y.Z` — this repo's own composite actions at an
exact release tag. Every other ref still needs a 40-hex SHA: third-party actions, a partial tag
(`@v4`), a branch, a pre-release tag, a look-alike org, and our own reusable WORKFLOWS. Cases in
`tests/run_pinned_actions_tests.py`, run by `make pinned`.

**Why (owner ruling, 2026-10-21):** v4.1.0 turns `sync-bundle-key` and
`rotate-worker-signing-secret` into composite actions wrapped by the old workflows. The wrapper
must call the action REMOTELY (a `./` ref resolves to the caller's repo), and it cannot SHA-pin an
action that first exists in its own release commit. The tag form is what `stamp_version.py`
already sweeps at release, so workflow vX.Y.Z always runs action vX.Y.Z. It matches the zizmor
"Fleet ruling 2" policy for calls into our own repo. Rejected: checking out this repo at the
running workflow's SHA (an extra step on every run, and the context value was unverified), and a
two-step release (v4.1.0 could not pass its own CI).

**Trade-off accepted:** a tag is mutable where a SHA is not. The release flow is the only writer
of `vX.Y.Z` tags in this repo, and consumers pin those same tags for the workflows already.

## 2026-10-21 — deploy-cloud-run image input — digest only

**What:** `deploy-cloud-run` gains `image`: deploy a prebuilt image, skipping docker configure,
buildx and build & push, while keeping the full deploy path (checkout, env render, bundle pin,
Deploy, Deployment record, manifest, summary). A new `Verify prebuilt image` step describes the
image in Artifact Registry and fails if it is absent; the manifest's IMAGE_DIGEST falls back to it.

**Why digest-only (owner ruling 4, 2026-10-21):** the use case is a gate that tests an image and
must deploy exactly those bytes. A tag can be moved between the gate's test and this deploy; a
digest cannot. So `image` must match
`^[a-z0-9.-]+-docker\.pkg\.dev/[^@:[:space:]]+@sha256:[0-9a-f]{64}$` and a tag reference is refused.
`image` + `build_only` is refused as a contradiction; `also_tag_latest`, `docker_target` and
`build_args` are ignored with a notice (`context`/`dockerfile`/`platforms` have defaults, so they
cannot be detected as set and are ignored silently).

**Not done, on purpose:** comparing the image's OCI revision label with the checked-out commit —
images from other build systems may carry none. The caller passes the same tag for both. Use
`promote-image` instead when only the image should move (it skips env/bundle/labels/manifest).

## 2026-10-21 — bootstrap-cf-service retarget_from — a remap fails where a fresh map warns

**What:** `bootstrap-cf-service` gains `retarget_from`: when the hostname is mapped to exactly that
service, the run pre-flights the target (exists, Ready, 100% traffic on its latest revision, its
run.app URL answers `smoke_path` with `smoke_status || 200`), deletes the mapping, creates it on
`service`, waits for the managed cert and probes the hostname. Default `''` refuses as before.

**Why a remap FAILS where a fresh map only WARNS:** on a fresh map nothing was serving the hostname
before, so a slow cert means "not live yet", and a warning keeps a green run from meaning "Google was
quick today". On a remap the old service is already unmapped when the cert wait starts, so every
minute past the timeout is an outage — the run fails, and the summary prints the outage window and
the exact map-back command. There is no auto-rollback: mapping back is a second cert issue with the
same outage, so it is the operator's call, not the workflow's.

**Owner rulings (2026-10-21), not re-litigated:** reuse `smoke_path`/`smoke_status` (no
`probe_path`/`expected_status`; `smoke_path` required with `retarget_from`); reuse
`certificate_timeout_seconds` (default 1800; docs advise 3600 for a remap) — no new timeout input.
Inferred, not in the ruling: `retarget_from` refused with `mode: proxied` (no domain mapping to move);
a remap forces the cert wait even with `wait_for_certificate: false`, and floors the poll at 30s.
A re-run after a completed remap (`current == service`) is a no-op whose cert wait and probe stay
strict, because strictness keys off the input. CAA records that exclude `pki.goog` only warn.
IAM: `run.domainmappings.delete` + `run.services.get` via a documented custom role, never `run.admin`.

## 2026-10-21 — sync-bundle-key: environment secrets do not reach the sync from another organisation (doc corrected)

**What changed.** docs/sync-bundle-key.md no longer calls `payload_source: caller` "the supported
path" for environment secrets. It now states that neither path reads environment secrets from a
caller in another organisation.

**Evidence.** A consumer's review found the documented example was wrong: `payload_json` was
built from `${{ secrets.X }}` in a `uses:` job, plus an `environment:` input. GitHub's
reusable-workflow docs (read 2026-10-21) say that the caller job "can't use the `environment`
keyword", and that a callee job with `environment:` receives an environment value only for a
secret the caller passes. Two cross-org dry runs of `payload_source: environment` (v4.0.0) then
refused with "No environment secret for listed key(s)". That happened both for a key held in the
environment and for a key held only at repo level. Both failed closed and wrote nothing.

**Consequence.** The caller path silently reads repo/org copies, which may be stale. The
environment path gets nothing cross-org. Cross-org callers keep values a sync must read at repo
level until a design change lands (TODO "Owner rulings to build"). No code changed; the refusal
in environment mode is already fail-closed.

## 2026-10-21 — Doc fixes: app key names, rollback bundle_secret, sync never destroys

A consumer migration review found three doc/code contradictions; in each the code is the truth, so the docs were fixed (one workflow header comment, no logic):
1. App id/key names: distribute-env-secrets and repos-environments docs (and the workflow's header comment) used vars.APP_ID / secrets.AUTOMATION_APP_KEY; the canonical convention is vars.RELEASE_APP_ID / secrets.RELEASE_APP_KEY.
2. rollback-service: an empty bundle_secret with mode=to_revision is refused (exit 2, nothing changed), not skipped; the only skip is a target revision that mounts no version of the secret.
3. repos-secrets / sync-bundle-key: the value sync only disables old versions; destruction belongs to cleanup-secret-versions (opt-in enable_destroy, quarantine-gated). The deployer roles merely include versions.destroy.

## 2026-10-21 — repos-* workflows: one App key, no second REPO_ADMIN key (owner)

**Decision (owner, 2026-10-21).** The `repos-*` workflows use the automation App's existing
release key. The `repo-admin` environment holds a copy of it as `RELEASE_APP_KEY`, and callers
pass it into the unchanged `REPO_ADMIN_APP_KEY` input. This reverses the "second key" in the
2026-10-19 repos-register entry.

**Why.** A GitHub App private key carries no permissions of its own: every key of one App mints
tokens with the App's full permission set. Once the App holds `Administration: write` (Q1), the
release key can mint admin tokens whatever the second key does. So the second key bought only
independent revocation, at the cost of one more secret per org to create, store and rotate. What
actually bounds admin actions is unchanged: the `repo-admin` + `main`-only refusal before any
mint, tokens narrowed by `permission-*` and `repositories:`, and the planner's allow-list.

**Considered.** A separate App holding Administration: write, with the release App without it,
is the only design that isolates admin from release power. It reverses Q1 ("no separate
repo-admin App"); not taken.

**Contract.** No input changed, so this goes in v4.0.0 with no version bump: the secret input is
still named `REPO_ADMIN_APP_KEY`. Only the doc copy-paste examples (now
`${{ secrets.RELEASE_APP_KEY }}`), `repos-register.md` §9 and the three input descriptions
changed.

## 2026-10-21 — release.yml: tag push carries its own token after the credential-less checkout (v4.0.0 release failure RCA)

**Context.** The first release after #146, v4.0.0 (run 39588229527), failed at "Create and push
the tag" with `fatal: could not read Username for 'https://github.com'`. No tag and no release
were created, so nothing is half-published.

**RCA.**
- *Symptom:* `release.yml` cannot push its tag; every release since #146 fails.
- *Root cause:* #146 (zizmor in the gate) added `persist-credentials: false` to the release
  checkout to fix the artipacked finding. The tag push relied on the credential that checkout
  used to persist, so it lost its auth.
- *Why it wasn't caught:* nothing exercises `release.yml` before a real release, and no shape
  test linked "credential-less checkout" to "a later `git push`". The zizmor fix was right on
  its own terms; its consequence lived three steps further down.
- *Fix:* the push step takes `GH_TOKEN: ${{ github.token }}` and passes it as a one-command
  `http.extraheader` (masked), so the credential still never lands in `.git/config`, which keeps
  the zizmor protection.
- *Prevention:* `tests/release_flow_workflows/test_push_credentials.py` scans every workflow:
  a `git push` in a job whose checkout persists no credentials must take a token through its
  own `env:` and use it. Confirmed red against the #146 file. It fails if it examines zero push
  steps, so a scan that stops matching cannot pass vacuously.

**Why not drop `persist-credentials: false`.** That would re-open the artipacked finding and
need a zizmor ignore; scoping the token to the one push is the narrower grant.

## 2026-10-21 — v4 critic round 2: template pin, secretKeyRef pins, update :latest wiring, fail-closed baseline

**Decision.** Fix round 2 of the v4 critic findings. The partial-roll undo treats the service
template and the latest ready/created revisions as live, not only revisions with traffic. All
pin readers (both rotators and sync, deploy-cloud-run, cloud-run-update) read both
`volumes[].secret.items[].key` and `env[].valueFrom.secretKeyRef{name,key}`. The `:latest`
refusal now also runs without `env_secret` (live template or caller flags, matched by mount, not
by a loose substring) and `cloud-run-update` wires `extra_args` into its pin step. The
forward-only label fallback fails closed on a describe error. The keep-set reads traffic-holding
and tagged revisions by name and scans services and jobs in every region.

**Why.** The critic's probes showed each as a silent data-loss or silent-bypass path: a pin held
only through a secretKeyRef was disabled (probe P1), a ready-but-0%-traffic revision's pin was
disabled by the undo (P2), and the refusal read variables its step never set (`DEPLOY_FLAGS`,
`EXTRA`), so `--update-secrets=/app/.env=svc-env:latest` passed.

**Why it was not caught.** `run_body` injects env straight into a step body and never reads the
YAML `env:` block, so a body reading an unwired variable stayed green. New
`tests/run_step_env_wiring_tests.py` (in `make step-bodies`) fails when a v4 step body reads a
variable that neither the body, the step, the job nor GitHub defines. It also caught
`deploy-cloud-run` reading an unset `SECRETS`.

**Rulings.** `BOOTSTRAP` in sync-bundle-key's roll step is read optionally on purpose (unset ==
false, parity with the keypair rotator) and is allow-listed in the wiring test with that reason.
Without `env_secret`, `cloud-run-update` now refuses ANY update of a service whose live template
mounts a `*-env` bundle at `:latest` (per MIGRATION-v4 / plan 4.1), including an unrelated scale
change; `pin_env: false` is the opt-out.

## 2026-10-21 — v4 owner rulings Q1-Q9 applied to docs

Owner rulings Q1-Q9 (2026-10-21) replace every pending-decision block in the v4 docs. Q1/Q2: one credential, the org automation App (<org>-automation, formerly the release App), holding Administration: write and Environments: write. Q4: rollback-service to_revision (doc owned elsewhere). Q5: delete old production environments after a per-environment provenance check. Q6: committed deploy/target.<stage>.yaml. Q7: stage = main + v* tags, stage-seed = main only. Q8: pin_env: false ships, warned. Q9: all in v4.0.0, no v3.10.0, so docs pin @v4.0.0 and callers create environments before their first v4 sync.

## 2026-10-21 — v3.8.1 live proof carried over: a consumer's run destroyed 2 versions with a quoted etag

Context: carried over from the v3.8.1 work (cleanup-secret-versions etag handling) so the evidence
is not lost.

Record: v3.8.1 was proven live by a consumer's run 39461189744. It destroyed 2 secret versions, the
quoted etag was accepted by Secret Manager, and a GCP read-back confirmed the result.

Status: informational; no behaviour change.

## 2026-10-21 — F9 repos-environments: environments as code; credential is a PENDING owner decision (Q1)

Context: GitHub environments must exist, with their branch rules, before any v4 job names one.
Reusing the repos-register pattern avoids new machinery.

Decision: F9 `repos-environments`: environments are declared per repo in the project's `repos.yaml`,
planned by the existing planner pattern and applied from the project repo onto service repos
(top-down). F9 never deletes an environment. Its credential is taken as inputs (`app_id` plus key) so
the build does not depend on the answer to Q1.

PENDING OWNER DECISION (Q1): which credential creates environments. The register's current design
extends the release App with `Administration: write`, which the owner has refused for one project.
Recommended option: a new per-org repo-admin App scoped to service repos only, with its key in a
protected environment of the project repo. Until the owner answers, F9 enforce runs and the retention
setting are blocked; report mode and the build are not. Q2 (who writes environment secrets for
`distribute-env-secrets`) follows Q1.

Status: design of record; supersedes nothing. Revisit this entry when Q1 is answered.

## 2026-10-21 — RW v4: pinning, replace mode, strict values, env files; rotators also pin; S0 and forward-only fallback

Superseded 2026-10-22 (for `mode: replace` and `confirm_removed` only) by "sync-bundle-key is merge-only; remove_keys replaces mode and confirm_removed (v5.0.0)".

Context: the platform strategy wants every revision to record exactly which secret-bundle version and
which env file it ran, and a removed key to actually disappear. At v3.9.0 none of that exists:
`sync-bundle-key` rolls every service onto `<bundle>:latest`, upserts only, and `strict_values`
defaults to false; `deploy-cloud-run` has no env-file input. The pinning phase the strategy planned
for v3.9 never shipped (v3.9.0 was F8), so v4 is the first release of pinning.

Decision: v4.0.0 (major, input contract) flips three defaults (pinning on, `mode: replace`,
`strict_values: true`), adds `environment` to the sync, env-file deploys through gcloud
`--env-vars-file deploy/env.<stage>.yaml`, revision labels, a `config-manifest.json` artifact, and a
loud rollback refusal when a revision's pinned bundle version is disabled. Docs: `runtime-config.md`
(model) and `MIGRATION-v4.md` (per-caller checklist). Three guards: S0 refuses a job that names a
GitHub environment which does not exist (GitHub would otherwise auto-create it with no protection);
forward-only falls back to the service's `jgd_commit` label when the environment has no successful
deployment (see below); `mode: replace` keeps only keys listed in `deploy/secret-keys.txt`.

Finding the first brief missed: `rotate-signing-keypair` and `rotate-worker-signing-secret` ALSO
write the bundle and roll onto `:latest`. Pinning only the sync would let the next key rotation
silently un-pin every service, so v4 pins in all three writers, and the keys those two generate must
be listed in `deploy/secret-keys.txt` or `mode: replace` would drop them.

Finding: renaming a deploy environment (for example `production` to `prod`) silently disables the
forward-only guard once, because the guard allows any deploy when the environment has no successful
deployment. The label fallback closes that window.

Alternatives: pinning only the sync (rejected, rotators un-pin it); deploying with Google's deploy
action (rejected, it has no file input, and the owner already ruled `--env-vars-file`).

Status: design of record, wave 0 docs. Not released; whether v3.10.0 ships first is a pending owner
decision (plan Q9). Open owner questions Q4 (rollback path) and Q8 (`pin_env: false` escape) still apply.

## 2026-10-21 — workflow-preflight + zizmor added to the gate

Added two gates to `make ci` and the ci.yml `lint` job: the fleet's vendored workflow-preflight
(`scripts/workflow_preflight.py`, config `.workflow-preflight.json`; runs lint, parity, calls and
`refs --static`) and zizmor 1.31.1 (policy `zizmor.yml`, default persona, offline, over
`.github/workflows` and `actions/`).

Why: the owner approved wave W3 and zizmor on 2026-10-21 after the prior-art survey. Preflight
catches CI-vs-laptop tool and job drift (all 14 ci.yml jobs are mapped to the make target the
laptop runs); zizmor audits workflows that mint cloud credentials and dump databases for injection,
excess permissions and credential persistence, which actionlint does not cover. zizmor is pinned
and checksummed like actionlint; `make zizmor` checks the installed version itself (not in
`make tools`) because only the lint job installs it.

Fixed on the way: `persist-credentials: false` on 31 checkouts (zizmor's own autofix, additive
only, no existing line changed). The two README-badge checkouts in ci-go.yml and ci-node.yml
that `git push` keep the token and say so with an explicit `persist-credentials: true`. No
`inputs:`/`secrets:`/`outputs:` contract changed.

Not fixed, ignored per rule AND per file with a reason in `zizmor.yml` (72 findings; this is
the follow-up list, not an endorsement):
- template-injection (57, 11 files): `${{ inputs.* }}` spliced into `run:` bodies. Values come
  from the calling repo's own workflow, not an external actor; moving ~45 sites into `env:` in
  deploy bodies the step tests only partly cover is its own change.
- github-app (4): repos-create/settings/variables mint App tokens with no `permission-*` inputs;
  narrowing needs the exact permission set per App from the owner.
- unpinned-images (6): service-container images are caller inputs.
- unsound-ternary (2): job display names. github-env (1): release-flow puts its own directory on
  PATH. cache-poisoning (2): the Pages deploy publishes the caller's own build.

zizmor cannot express "exact vX.Y.Z" for calls into this org's reusable workflows, so zizmor.yml
allows any ref pin there and preflight `lint`/`calls` enforces the exact-tag-or-SHA rule.

## 2026-10-20 — F8 repos-secrets: one writer per <service>-env secret policy (ruling 24)

Context: owner ruling 24 (2026-10-20): every service secret has exactly one writer, decided by its
name, and the value is written only by the owning repo's workflow. Extends ruling 21 (one writer per
service-account policy) from SA policies to secret policies.

Decision: a new feature F8 `repos-secrets` (workflow + pure planner `scripts/repos_secrets_plan.py`).
A Cloud Run register entry with `env_secret: true` owns the secret `<d>-env` (derived, never chosen).
F8 creates it empty if missing, adopts it if present (versions never touched; F8 has no
`versions.*`), and writes its WHOLE policy: `<d>-run` gets `secretAccessor`; `<d>-deployer` gets
`secretAccessor` + `secretVersionManager` + `viewer`. Any other line is `drift`; it is removed only
in `enforce` with `prune: true` (fleet no-prune-by-default). Missing deployer = error (run F6);
missing `<d>-run` = `needs-jgd`.

Why the predefined trio and not a custom no-destroy role: owner answers Q3/Q4 - the syncing identity
MAY destroy versions (disabled versions are billed like enabled ones), and `sync-bundle-key` will
destroy every disabled version except the newest. `secretVersionManager` covers add/disable/destroy,
`secretAccessor` the read-modify-write read, `viewer` the `secrets.get` that `describe` needs.
Why the project writes both lines (Q2): two writers on one policy is the shape ruling 21 rejected.
`env_secret` is a boolean so a repo can never name another service's secret.

Rejected: a custom `secretBundleSyncer` role; a second SA per service; a direct repo principalSet.
`manage-config-secrets` docs now say it must not create `*-env` secrets (no code guard yet; TODO).

## 2026-10-20 — cleanup-secret-versions: pass etag verbatim (quotes kept) and fail when no mutation succeeded

**Decision.** `cleanup-secret-versions` passes the etag to `gcloud secrets versions disable|destroy --etag` exactly as the API returned it (quotes kept), and the Execute step fails when the plan had mutations and none succeeded. Partial success stays a warning; the step summary states planned vs succeeded.

**RCA.**
- Symptom: a consumer's run ended SUCCESS with disabled=0 destroyed=0; both gcloud calls had failed `FAILED_PRECONDITION: The etag provided in the request does not match the resource's current etag`.
- Root cause: the plan stored `(v.get("etag") or "").strip('"')`. Secret Manager returns the etag with literal quotes (`"\"165292b156ce2f\""` in `--format=json`), so the stripped value never matched. Separately, a failed mutation was only a `::warning::`, so an all-failed run concluded green.
- Why it wasn't caught: no test executed the Execute step or the version-collection step. The plan fixtures used opaque etags, and nothing modelled an API that rejects a non-identical etag.
- Fix: removed the strip; Execute now compares planned vs succeeded and exits 1 with an `::error::` when planned > 0 and succeeded = 0; it writes the counts to the step summary.
- Prevention: tests/run_step_tests.py now runs both steps against a gcloud stub that holds the quoted etag and rejects any other --etag, plus all-failed, partial, empty-plan, dry-run and destroy-off cases.

**Evidence on the --etag format (unverified against the live API).** The gcloud reference for `secrets versions destroy` (cloud.google.com/sdk/gcloud/reference/secrets/versions/destroy) says only "Current entity tag (ETag) of the secret version" with an illustrative `--etag=123`. The Secret Manager ETag page (docs.cloud.google.com/secret-manager/docs/etags) says a matching etag succeeds and a mismatch is FAILED_PRECONDITION, and does not state quoting. So the docs are silent on quoting. The quoted form is what describe returns, and passing the API's value back unmodified is the only choice consistent with that. NOT proven that the quoted form succeeds live; the first real run on a consumer is the proof. If it still fails FAILED_PRECONDITION, the run now fails loudly instead of reporting success.

**Alternatives.** Keeping the strip (known failing). Dropping --etag (loses the stale-plan guard on irreversible destroy).

**Local test note.** Host bash is 3.2 (no `${x,,}`); the new cases were run under python:3.12-slim (bash 5). Not a repo change.

## 2026-10-20 — sync-bundle-key: value-safety guards and an opt-in strict_values mode

**Context.** A consumer's env blob carried a hand-written, wrong connection string; the owner ruled
(2026-10-20, see "Secret values come only from GitHub secrets") that values reach Secret Manager only
through `sync-bundle-key` / `manage-config-secrets`. That makes `sync-bundle-key` the single path, so
its merge must be byte-exact. A local run of its merge code found four gaps; the pre-release review
then found that refusing more payloads would break callers.

**Decision.** Always on, because each one already produced a corrupted file in v3.7.0: (1) the replace
path passes key and value to awk through `ENVIRON`, not `-v` (which processes backslash escapes);
(2) a newline, CR or NUL in a key, or an interior newline, CR or NUL in a value, is refused, naming the key only (trailing newlines of a value stay accepted and are stripped by the merge, exactly as in v3.7.0); (3) keys are matched
literally, not as a regex; (4) an append onto a bundle with no trailing newline adds one first.
Opt-in via a new `strict_values` input (boolean, default false): keys must match
`^[A-Za-z_][A-Za-z0-9_]*$`, and empty, whitespace-only and whole-value placeholder values (`-`,
changeme, todo, xxx..., `<...>`, `${...}`) are refused even at `min_value_length: 0`. Docs recommend
`strict_values: true`; a future major flips the default.

**Why not strict by default.** README.md ("a behaviour change on a destructive path is a major bump")
makes refusing payloads that v3.7.0 wrote correctly a major change. Probed in review: a key `my-key`,
an empty value at `min_value_length: 0` and one-line values like `<p>hi</p>` or `${A}:${B}` were all
accepted and corrupted nothing. Dependabot raises a minor bump and dispatch-only callers would break at
their next rotation. With the default false, v3.8.0 is a minor.

**Not shipped.** An opt-in `destroy_old_disabled_versions` step (destroy every DISABLED version but the
newest, because disabled versions are billed) was written and then pulled: it reverses the 2026-08-17
ruling "disable is inline, destroy stays in the sweeper" without addressing that entry's reasons, and the
review found hazards (it can destroy what the same run just disabled or the last good version after a
rollback, its dry run under-reports, no etag or `latest` re-check). Owner decision 2026-10-20: old versions are destroyed by the EXISTING `cleanup-secret-versions` sweeper with `enable_destroy: true` on a schedule, which already has the quarantine clock, the `--etag` re-check and the consumer scan; sync-bundle-key stays disable-only. Disabled versions are billed, so consumers should schedule it. The pulled code is in commit 56ff8c0 (TODO.md "Secret Manager", closed as superseded).

**Consequences.** Minor bump (v3.8.0): one new optional input. Docs: `docs/sync-bundle-key.md` (value
safety, `strict_values`, IAM now lists `secretmanager.secrets.get`).

## 2026-10-20 — Secret values come only from GitHub secrets; no hand writes to Secret Manager

**Owner ruling.** Every secret value in Secret Manager comes from a GitHub Actions secret of the app repo, or is generated inside a rotate-* workflow (owner 2026-10-20: generated keys are allowed). Values come from the app repo's GitHub Actions
secrets, written by a workflow (`sync-bundle-key` / `manage-config-secrets`). No one writes
Secret Manager directly by hand. The owner's words: "we should have them from github secrets.
don't want direct access to GSM".

**Why.** A consumer's production cache had never worked: its env blob carried a connection string
that someone had typed in by hand when the blob was first created, months before the sync workflow existed. Every later sync
kept that line, because `sync-bundle-key` is read-modify-write and upserts only the keys in its
payload. No GitHub secret held the value, so nothing showed that it was wrong or where it came
from. The read-modify-write design is still right, since a sync of one key must not drop the
others. The gap was that no rule said every key needs a source.

**What changes.** `docs/PLATFORM.md` §1 states the rule. Consumers move every hand-written blob
key into a GitHub secret plus the sync payload (owned by each consumer's repo, not this one).

**Not done yet (follow-ups).** Taking human write access to Secret Manager away is an access
change for the access-provisioning repo, not this one. The workflow's value-safety gaps
(backslash, multi-line, key matched as a regex, placeholder values) are in `TODO.md` under
"Secret Manager".

## 2026-10-20 — Drop the deprecated protected_service_accounts input and flag (owner ruling)

**Context.** The earlier ruling-21 entries kept the `protected_service_accounts` workflow input and the `--protected-service-accounts` planner flag as an accepted-but-ignored no-op, so that no existing caller would break. The review found that no repos-* workflow has been released, so there is no caller.

**Decision.** The owner ruled on 2026-10-20 that the deprecated input and flag are dropped now: `protected_service_accounts` is removed from `repos-wif-link`, `repos-service-accounts` and `repos-deploy-scope`, and `--protected-service-accounts` is removed from the F5, F6 and F7 planners (an unknown flag now exits 2). `repos_protected.py` keeps only the `-deployer` suffix rule.

**Supersedes.** The "kept as deprecated no-op" part of the "One writer per service-account policy" entry (its Contract paragraph) and the "Not changed" paragraph of the "Ruling 21 review fixes" entry. Everything else in those entries stands.

**Why.** Removing a `workflow_call` input is free before the first release and would cost a major version after it. With no caller, the no-op only taught a dead knob.

## 2026-10-20 — Ruling 21 review fixes: F5/F6 uniqueness, F7 waits for act_as, F6 own deployers only

**Context.** The adversarial review of ruling 21 (Option A) found that F5 and F6 skipped the deployable-uniqueness check, F7 planned a doomed `gcloud run deploy`, and several smaller gaps.

**Decision.**
- F5 and F6 call `repos_plan.validate_core` (the same check as F1-F4 and F7): a deployable under two repos is refused. Docs and the F5 test that enshrined two repos linking one deployer are corrected.
- F7 gating: for a NEW service whose runtime SA `<d>-run` is absent or lacks repo-admin's `act_as`, only `needs-jgd` is planned for that deployable (no `create-service`, no binding, no GAR binding), in both modes. F7 cannot grant `act_as`, so the deploy could never succeed and the step went red on every run, after earlier repos' writes had landed. An existing service is unaffected.
- F6 creates only `<d>-deployer` for a `cloud_run: <d>` some repo in the register deploys, not any `*-deployer` name.
- F7 errors early when `<d>-run` or `<d>-deployer` is outside 6-30 chars (`a-run` is 5: JGD could never declare it).
- A non-string `cloud_run` in F5 is a clean `error:` line, not a traceback. `PROJECT_SA_RE` / `SA_RE` use `fullmatch` (a trailing newline was accepted by `$`).
- F5 and F6 apply steps re-check the `-deployer` suffix on the whole plan before any write (jq `\A...\z`), like F7's allow-list. The own-deployable half stays a planner rule: the apply step has the plan, not the register.
- `repos-deploy-scope.yml` no longer passes `--repo-admin-sa-email` twice.

**Not changed.** The deprecated `protected_service_accounts` input is kept as a no-op (spec 4 / 7(11)); the reviewer noted no released caller exists, so whether to drop it now is an open owner question.

**Why.** One writer per SA policy only holds if the project side cannot name another repo's identity (F5/F6) and cannot start a write it knows will be denied (F7).

## 2026-10-20 — One writer per service-account policy: suffix rule, derived runtime SA, F7 writes no SA policy (ruling 21)

**Context.** Owner ruling 21 (Option A, "one writer per service-account policy"): the access-provisioning side (JGD) writes every service account it declares; the project's automation writes only `<deployable>-deployer` accounts. The name says who owns an account, so neither side reads the other.

**Decision.**
- `scripts/repos_protected.py` becomes an `is_project_sa()` suffix rule (`^[a-z][a-z0-9-]*-deployer$`). `repo-admin` fails it by name, which subsumes the earlier hard-code. The `protected_service_accounts` input / `--protected-service-accounts` flag is a deprecated no-op.
- F5: repo R may link only `<d>-deployer` for a `cloud_run: <d>` in R's own `deploys:`; anything else is refused whole ("... is not a project SA: ask JGD (wif_repos)").
- F6: creates and updates only `-deployer` accounts, never adopts another name.
- F7: the runtime SA is derived as `<d>-run` (`runtime_service_account` optional, must equal it when present). F7 writes no SA policy: the `repo-admin` serviceAccountUser self-grant and the deployer actAs write are gone; it reads `<d>-run`'s policy and reports `needs-jgd` (`deployed_by: <d>-deployer`, and `act_as: repo-admin` while the service is to be created). The apply allow-list drops `iam.serviceAccount`.
- `validate_core`: a `cloud_run` name may appear under only one repo. Schema: `runtime_service_account` no longer required.

**Supersedes.** The 2026-10-20 entries that added the `protected_service_accounts` input (list merged with `repo-admin`) and the F7 `repo-admin` self-grant on the runtime SA. The "co-own without fighting" premise behind both is replaced by one writer per SA policy.

**Why.** The self-grant and the project-side links on JGD accounts were two writers on one policy: the audit could not tell a legitimate project line from drift, and F7 would prune-and-re-add against it. A caller-supplied protected list was author-controlled and had to be kept in step by hand; a fixed suffix rule has nothing to keep in step. It stays a mistake-guard, not a barrier (`repo-admin` still holds project-wide `setIamPolicy`); detection is the exact audit on the JGD side.

**Contract.** Kept as accepted-but-ignored inputs, not removed: `protected_service_accounts` on `repos-wif-link`, `repos-service-accounts` and `repos-deploy-scope`, because a removed `workflow_call` input fails every caller that still passes it. Behaviour change for callers: a register that links a non-deployer SA, lists a deployable under two repos, or sets a non-derived `runtime_service_account` is now refused. New F7 action `needs-jgd` (non-write).

## 2026-10-20 — Repos-as-code review fixes: protected SAs, repo-admin self-grant, GKE deferred, visibility never written

**Context.** An adversarial review of the repos-as-code family (F1-F7) found one blocker and
several major issues, and the owner added rulings 18-20. This entry records the fixes and why.

**Decision.**
- **Protected service accounts (blocker).** `repo-admin` is always protected, hard-coded in the
  planners; the `protected_service_accounts` workflow input (comma or newline list) adds more.
  Linking one (F5), managing one (F6) or using one as a runtime SA or deployer (F7) is an error:
  exit 1, no plan, in both modes. Why: linking `repo-admin` to a repo would hand its power to every
  branch and pull-request job of that repo with no environment review.
- **Repo-admin self-grant (ruling 18).** The `repo-admin` role has no project-wide act-as. Before
  F7 creates a Cloud Run service it adds `roles/iam.serviceAccountUser` for repo-admin on that one
  runtime SA, only when missing, so every "may run as X" is a visible line on X. The repo-admin
  email is a required planner flag (`--repo-admin-sa-email`), fed by the existing `service_account`
  workflow input; the apply allow-list covers the new binding.
- **GKE deferred (ruling 19).** The apply path for in-cluster roles is deleted. A `gke` entry is
  reported `unsupported`, in both modes. It is built when a project moves to GKE.
- **Visibility never written (ruling 20).** F3 reports a visibility difference as `drift` in every
  mode and never writes it; making a public repo private cannot be undone.
- **Schema checks on F7 and name patterns.** F7 validates the register like F1 before planning.
  Service, region, repo, image-repository and Kubernetes names have patterns; no identifier may
  start with `-` or be `.`/`..`, so a value cannot become a command-line flag. Free text stays
  unpatterned because it is only ever a `--field name=value` value.
- **Fewer permissions for repo-admin.** F7 takes the region from the register (no service-list
  permission), F5 takes the project number as an input (no project describe), and the project
  IAM read plus the `legacy-grant` report are removed: that scan only ever looked at the new
  per-service deployers, which hold no project roles, so it could not report the shared accounts
  it was meant to migrate. This narrows the contract: `legacy-grant` is no longer a verb.
- **Report token.** F3's report mode mints `administration:read` beside `metadata:read` (still
  read-only). GitHub's permission table lists the repo GET under Metadata only, so whether the
  merge-setting fields need more is unverified; the broader read is requested to be safe.
- **Tests.** The apply step of F7 is covered by stubbed-command tests with the same assertions as
  F2 and F5; F7's apply re-checks the whole plan before the first write.

**Not done / open.** Narrowing the F3/F4 App tokens with the action's `repositories:` input: the
input exists at the pinned version, but a register repo that does not exist yet (`status: new`) may
make token minting fail; this needs an owner decision (see the hand-back note).

**Consequences.** Callers of F5 must pass `project_number`; callers may pass
`protected_service_accounts`. Register values that start with `-` or break the name patterns are
now refused by F1 and F7.

## 2026-10-20 — Repos as code: a per-project register and independent, report-first features

**What:** design of record for "repos as code" — a per-project `repos.yaml` register in the
project's own root repo, and seven independent reusable workflows over it (check, create,
settings, variables, WIF link, service accounts, deploy scope). Contract:
[`docs/repos-register.md`](docs/repos-register.md). Docs only in this change; schema, planners,
tests and workflows follow (red tests first).

**Why a register in each project, not here:** this repo is public and project-agnostic — every
value is a `workflow_call` input. A project's list of repos is project data, so it lives with the
project, and the workflows only read it.

**Why one workflow per feature, each reading only its own keys:** a project must be able to adopt
any single feature (the register alone as an inventory, or settings without repo creation) in any
order. Unknown keys are ignored by every feature, so a later feature (branch protection,
skeletons) adds a key without a breaking change to the others.

**Why report-first:** the first run against existing repos is a diff, not a change. Every repo
starts `mode: report` and moves to `enforce` only by a reviewed register change; the report runs
on the narrowest read permission.

**Why pure planners:** the decisions that matter (create only when missing, rename only via
`rename_from`, never touch an unlisted repo) are logic, not API calls. A planner that takes
register + live-state JSON and returns an action list can be proven by fixture tests with no
GitHub and no cloud — the same seam as the GAR and secret-version sweep plans
(`tests/run_plan_tests.py`, `tests/run_secret_plan_tests.py`). The action-list shape is fixed in
`docs/repos-register.md` §8 so test authors and implementers share one contract.

**Why the never-do list lives in the planner, not only the workflow:** delete, archive,
make-public, rename-without-`rename_from`, SA key creation, SA deletion and project-level grants
have no verb in the planner's vocabulary, so no workflow bug can apply one. The workflow also
checks each action name against the allow-list (defence in depth, not the primary control).

**Credential:** the org's existing release App, extended with `Administration: write`, with a
second key in a `main`-only `repo-admin` environment, passed by name — the same environment
input pattern as `release-drafts.yml`. Each job narrows its token with `permission-*`.

**Known follow-up for the implementer:** `scripts/check_docs_coverage.py` treats every
`docs/*.md` without a matching workflow as an orphan; `repos-register` must join its
standalone-page set (or its first workflow must land) before CI goes green, and each `repos-*`
workflow still needs its own `docs/<name>.md` page and README row.

## 2026-10-19 — Local gate is CI: one make target per check, a committed pre-push hook

**Context.** In the sibling provisioning repo four PR runs went red on 2026-10-19 for checks the local run had skipped: local checks were retyped by hand and drifted from `ci.yml`. This repo had the same shape: 16 CI jobs of inline commands, and a README "run these locally" list that named four of them. One inline check was also wrong on a laptop: the SHA-pin check was `grep -rnP`, and BSD grep has no `-P`, so locally it errored and the step still read as passing. Owner decision, 2026-10-19: the local gate IS CI, by construction, in every repo.

**Decision.** One definition per check: a make target. `make ci` runs all 26 in CI's order, stops at the first failure naming the target, and prints "N of N checks". `ci.yml` calls those same targets; only CI plumbing (checkout, the pinned shellcheck, actionlint and promtool installers) stays in YAML. `.githooks/pre-push`, installed by `make hooks`, runs `make ci`; it refuses a dirty tree or a pushed ref whose sha is not HEAD, scrubs git's env, and skips pure deletions. `tests/run_ci_make_tests.py` fails if a `run:` step is not `make <target>`, if a step and the Makefile's `CHECKS` disagree, or if a tool pin in `ci.yml` differs from the Makefile's; `tests/run_pre_push_hook_tests.py` covers the hook; both run in CI as `make ci-gate-tests`. Python deps are pinned in `requirements-ci.txt` (a repo-local `.venv`, the same file CI installs). `make tools` and `make tools-promtool` fail with an install hint unless shellcheck, actionlint and promtool equal CI's pins (0.11.0, 1.7.12, 3.13.1). Four mechanical changes keep the checks portable without changing what they check: the SHA-pin grep became `scripts/check_pinned_actions.py` (which also reports how many lines it examined); the doc-example extractor heredoc became `scripts/extract_doc_examples.py`; `mapfile` (absent from macOS bash 3.2) became `find | sort` into a variable; `raven-actions/actionlint` was replaced by a checksummed actionlint install plus `make actionlint`, since the action both installed and ran it. The version-sweep tag mode is `make version-sweep` with `EXPECT=<tag>` set from the workflow env.

**Trade-offs.** promtool stays exact-pinned (a newer one is a different judge), so `make tools-promtool` fetches the pinned release for the host OS/arch into the gitignored `.tools/bin`, verifies its sha256 (values from the release's sha256sums.txt; a mismatch or an unsupported platform fails) and puts it first on PATH. The pre-push hook peels an annotated tag's sha to its commit before comparing with HEAD, and has no env seam for replacing its gate (tests put a fake `make` on PATH). The doc-example lint runs from a `mktemp` dir because actionlint resolves local `./.github/workflows/x.yml` refs against the enclosing git repo.

**Not changed.** No `workflow_call` body or input contract changes, so no release. What each check checks is unchanged.

## 2026-10-19 — R2 bucket workflows: shared ops bodies, immutable versions, forward-only latest

**Context.** A first consumer needed to serve release files from a Cloudflare R2 bucket on a custom
domain. Both halves are generic ops bodies with nothing project-specific in them, so they belong
here as shared `workflow_call` workflows rather than as copies in each app repo.

**Decision.** Two workflows. `bootstrap-r2-bucket` converges the bucket, its custom domain and the
`r2.dev` switch (off: a second, uncached public address for the same objects), and proves the public
path with an upload / public GET / delete probe. The probe uploads through the Cloudflare REST API
(`PUT .../r2/buckets/{name}/objects/{key}`, 300 MB cap), so the one API token suffices and no S3 keys
are needed. `publish-r2-artifact` publishes an Actions artifact over the S3 API. Two rules are
binding. Version objects are immutable: each upload records its sha256 in object metadata, and a
re-run compares by HeadObject (same hash = no-op, different or unrecorded hash = fail), so a re-run
is safe and a changed release cannot silently replace shipped bytes. `latest/` only moves forward:
it is overwritten only when the new version is strictly higher semver than `latest/version.txt`,
with `version.txt` written last, under a bucket+prefix concurrency group. Re-publishing an old patch
therefore never rolls the channel back.

**Review amendments (PR #135).** (1) The concurrency group moved off the upload onto a second job
(`latest`: decide, verify, advance). With `cancel-in-progress: false` GitHub keeps one pending run
per group, so a third queued run cancels the pending second and a locked upload job would drop that
release; version uploads are immutable and idempotent and need no lock, while a cancelled
latest-move is harmless because the next run re-decides. Output names are unchanged
(`version_url` from `upload`, `latest_moved` from `latest`). (2) `latest/` advances only after the
version objects are read back through `public_base_url` (cache-busted) and their sha256 matches;
the read-back of `latest/` after the move is an extra check, not the gate. (3) Semver is compared
part by part as integers (the packed-integer compare mis-ordered `v1.0.1000000` against `v1.1.0`);
the regex rejects leading zeros and caps each part at 9 digits so bash arithmetic cannot overflow.
(4) The S3 key secrets are scoped to the steps that call `aws`, not the job env. (5) The bootstrap
probe arms its delete before the PUT, so a lost response still cleans up; a 404 on delete counts as
deleted. (6) The "R2 rejects the CRC headers" comment was reworded to what is documented:
Cloudflare's aws-cli guidance sets `when_required`. Not fixed, and documented under Limits: the
head-then-put is not atomic across repositories or manual uploads. The tests that asserted only
`"app.zip" in out` (always printed by the inventory) now assert the specific error text.

**Pins.** Docs and the `WORKFLOW_VERSION` stamp use the current release (`v3.6.1`), not the next
one: `stamp_version.py --check` requires every pin to agree, and the release sweep moves them all.

**Release.** New workflows, so a minor release; none is cut here.

## 2026-10-19 — CI pins actionlint and shellcheck

**Context.** `raven-actions/actionlint` is SHA-pinned, but its `version` input defaults to
`latest`, so each run fetched the newest actionlint. The action passes no shellcheck version at all:
it runs whatever `shellcheck` is on PATH, which is the runner image's copy and moves with each
image update. So lint rules could change with no commit here. Owner decision, 2026-10-19: pin both
everywhere in the fleet, starting with the devops repos.

**Decision.** `version: 1.7.12` on both actionlint steps. A step before each one downloads the
shellcheck v0.11.0 release, checks its SHA-256, which matches GitHub's published asset digest,
asserts `--version`, and puts it first on PATH. actionlint also gets that path explicitly
(`flags: -shellcheck=…`). A wrong path does not fail: actionlint prints `Rule "shellcheck" was
disabled` and exits 0 (reproduced locally). So a canary step after the action runs the same
actionlint binary and shellcheck path on a one-step workflow with a known SC2086, and fails unless
SC2086 is reported. Tested both ways locally. The versions match what the maintainers' laptops run
(actionlint 1.7.12, shellcheck 0.11.0), so a local lint and CI agree. A rule change now arrives only
by bumping these values.

**Not changed.** No workflow_call body changes, so no release.

## 2026-10-16 — `v3.6.1` released (release-flow: untitled dispatch on a tag resolves to that tag)

**What.** `v3.6.1` carries the 2026-10-16 change "release-flow: an untitled dispatch on a vX.Y.Z
tag resolves to that tag". It is a patch: no input changes, and the only behaviour change is that
`plan / resolve` accepts a case it used to fail. Since `v3.5.2` the release workflows changed
only their `WORKFLOW_VERSION` stamps (checked with `git diff v3.5.2 v3.6.0 -- actions/
.github/workflows/release*.yml`), so a caller on `v3.5.2` can move straight to `v3.6.1`.

**Why now.** Consumer A's release rehearsal was blocked by this case. The owner approved the
spec change and the release on 2026-10-16.

## 2026-10-16 — release-flow: an untitled dispatch on a vX.Y.Z tag resolves to that tag

**What:** `release-flow` resolve: a successful `workflow_dispatch` deploy whose title carries no
version now counts as its `head_branch` when that ref is itself a `vX.Y.Z` tag, the same rule
legacy `release`/`push` runs already had. A dispatch on a branch or sha still fails the release.
Spec: `docs/release-flow.md` § "Live" means a successful deploy.

**Why:** A deploy workflow from before `run-name` deploys the ref it runs on (consumer A's
website `deploy.yml` at v0.3.9: `workflow_dispatch: {}`, no inputs, checks out `github.ref`).
Dispatched on a tag, what prod runs is known exactly; failing it blocked a release over
information we had. The "nothing may guess" intent stands: a branch/sha dispatch is still a FAIL.

**RCA**
- *Symptom:* consumer A's release rehearsal failed in `plan / resolve`: "website: a successful
  hand-dispatched deploy ('Deploy') has no version in its title". The run was a hand dispatch on
  tag v0.3.9, made to prove a re-minted Pages token.
- *Root cause:* the spec and `_live_from_deploys` treated every untitled dispatch as unknowable
  and checked the event before the ref. That was correct for branch dispatches. The case of a
  pre-`run-name` workflow dispatched on a tag was never considered.
- *Why it wasn't caught:* the tests covered untitled dispatches on `main` only. One test
  (`test_default_dryrun_marker_is_not_the_custom_one`) used a tag ref by accident and passed for
  the branch reason.
- *Fix:* check the `head_branch` semver before the dispatch FAIL; new test
  `test_legacy_dispatch_on_a_tag_without_title_is_that_tag`; the accidental fixture moved to `main`.
- *Prevention:* the rule is now written per ref kind (tag vs branch/sha) in the spec, and each
  kind has a test.

**Trade-off:** a pre-`run-name` deploy workflow that took a version INPUT overriding its ref
would be misread. None is known: every flow deploy.yml with a version input carries `run-name`.

## 2026-10-15 — `v3.6.0` released (`cleanup-gar-images` opt-in `fail_on_inert`)

**What.** `v3.6.0` carries the 2026-10-15 change "`cleanup-gar-images`: opt-in `fail_on_inert` makes an inert sweep fail the run" (PR #131). It is a minor release: two new optional inputs (`fail_on_inert`, `allow_inert_images`), default behaviour unchanged. `cleanup-gar-images.yml` is otherwise unchanged since `v2.8.0` apart from version stamps and one comment (checked with `git diff v2.8.0 v3.5.2`), so a caller still on `v2.8.0` can move that one workflow to `v3.6.0` without other changes.

**Why now.** The owner approved releasing on merge (2026-10-15), so callers can opt in straight away: bump the pin to `@v3.6.0` and set `fail_on_inert: true`.

## 2026-10-15 — `cleanup-gar-images`: opt-in `fail_on_inert` makes an inert sweep fail the run

**What.** `cleanup-gar-images` gains two optional inputs, `fail_on_inert` (boolean, default `false`) and `allow_inert_images` (comma-separated image names, the last path segment). An image is inert when it has zero release-tagged images. The plan JSON now always records `inert` and `inert_allowed`, the summary has an "Inert images" section, and a new last step `Fail on inert images` ends the run red when `inert` is non-empty. Deletion behaviour is unchanged. Additive inputs, so a minor release (`v3.6.0`) when cut.

**Why.** Consumer B had one image tagged `0.1.x` (no `v`). The default `release_tag_pattern` never matched it, so the sweep was inert for that image: 2.68 GB stayed for weeks while every daily run finished green at `deleted=0`. The existing `::warning::` sits on a green run, and nobody reads those.

**Why opt-in.** A pre-release service is legitimately inert, so failing by default would turn every young repo red. Callers opt in with `fail_on_inert: true` and exempt known cases with `allow_inert_images`. Only zero releases counts: fewer releases than `build_retention_releases` (no boundary yet) stays a warning.

**Why it fails at the end.** The step runs after deletions and after `Ensure immutable-tag end-state`, so healthy images are still cleaned and the repository is re-locked before the run goes red. It uses `!cancelled()` plus the flag, and skips quietly if no plan file exists (the plan step failing already reddens the run).

**Why dry runs fail too.** A scheduled preview should surface an inert image as well; otherwise the first sign would be the first applied run.

**Owner ask.** Approved 2026-10-15 (plan: `plans/2026-10-15-cleanup-gar-fail-on-inert.md`).

## 2026-10-15 — `v3.5.2` released (neutral service names, older `ops-subset` alias removed)

**What.** `v3.5.2` carries the 2026-10-15 change "Public repo names no consumer service" (PR #129). It is a patch release: the workflow input contract is unchanged. The release-flow CLI drops the older second name for `ops-subset`, which no current caller uses (checked read-only before removal). The rest is neutral names in tests, fixtures and docs. The release-flow tree changed, so callers that want it move their pin to `v3.5.2`.

**Caller changes to adopt it.** Only the pin, as long as the caller already calls `ops-subset` (every known caller does).

**Owner ask.** Released on the owner's explicit "merge it and cut v3.5.2" (2026-10-15).

## 2026-10-15 — Public repo names no consumer service — neutral role names, older `ops-subset` alias removed

**Ruling (owner, 2026-10-15).** This public repo must not mention any consumer's services. The
2026-10-04 clean-up removed org names and project ids. Service names, used as one consumer's
topology, stayed. They were in the release-flow package's tests and testdata, the alert
generator's fixtures and goldens, doc examples, and the DECISIONS/TODO logs.

**What changed.**
- Every such name became a neutral role: `core`, `gateway`, `web`, `site`, `tool`, `lib`. Test
  data, image names, metric names and secret names in fixtures followed. The two testdata specs
  had been reduced from a real service spec. They keep their paths, schemas and `$ref`s, but
  every description and example value is now neutral, so the tests check the same shapes as
  before.
- The release-flow loader module is now named `ops_subset.py`, after the command it serves.
- The CLI's second, older name for `ops-subset` is removed. Its only caller moved to
  `ops-subset` first; that was checked read-only at the caller's root main, and the other
  consumers' workflow folders have no call to it.
- Alert-generator goldens were regenerated by the generator, not hand-edited. A normalised diff
  shows only names, ordering and `spec_hash` changes.
- Forward-only, as on 2026-10-04: git history, tags and old PRs are not rewritten.

**Not changed.** The `gcp_region` default `asia-southeast1` (owner: a region is not a service).
Generic words keep their meaning: "the GitHub API", "a CLI", the OIDC `issuer`, GCP
`roles/*.viewer`, and other consumers' already-pseudonymised entries.

**Why not a CI guard for the names?** A guard would have to list the names it bans, and the
list would itself be a mention in this public repo. The check stays where it was: a grep before
push, from a list kept outside the repo.

**Semver.** The workflow input contract is unchanged. The CLI lost one alias name that no
current caller uses. That ships in the next release whenever one is cut. Callers pinned to
v3.5.1 or earlier are unaffected.

## 2026-10-15 — `v3.5.1` released (`release-flow` YAML 1.2 booleans)

**What.** `v3.5.1` carries the YAML 1.2 boolean fix for the release-flow spec loader (PR #127, see
the entry "`release-flow`: YAML specs read with YAML 1.2 booleans"). It is a patch release: the
input contract is unchanged. A JSON spec compared with a YAML spec no longer reports a false
"enum narrowed" for an unquoted `off`/`on`/`yes`/`no`. The release-flow CLI tree is now
`6a57e27`, so callers move their pin to `v3.5.1` to get the fix.

**Caller changes to adopt it.** Only the pin. No new input, secret or permission.

**Owner ask.** Released on the owner's explicit "merge it and cut v3.5.1" (2026-10-15).

## 2026-10-15 — `release-flow`: YAML specs read with YAML 1.2 booleans — `off` is not `false`

**Context.** Consumer C reported on 2026-10-15 that `release-flow spec-compat` showed 2 false
"enum narrowed" findings when it compared a served `openapi.json` with a raw `swagger.yaml`. The
enum values in question were an unquoted `off`.

**RCA.**
- *Symptom:* a JSON spec compared with a YAML spec of the same API reported request enums as
  narrowed.
- *Root cause:* `ops_subset.load()` (shared by `spec-compat` and `ops-subset`) read YAML with
  `yaml.safe_load`, which follows YAML 1.1. In YAML 1.1 an unquoted `on`/`off`/`yes`/`no`, in any
  case, is a boolean. JSON keeps `"off"` as a string, so the enum `["off", …]` turned into
  `[False, …]` on the YAML side, and the subset test saw `"off"` disappear.
- *Why it wasn't caught:* every test and every real caller compared two specs of the same
  format. When both sides are YAML they are misread the same way, so the bug never showed. The
  mixed-format case was never exercised.
- *Fix:* YAML is now read with a `SafeLoader` subclass whose boolean resolver accepts only
  `true`/`false` (any case), as YAML 1.2 does. Everything else in the safe loader is unchanged,
  and the global `SafeLoader` is not modified.
- *Prevention:* `test_spec_load.py` loads one spec as YAML and as JSON and asserts the two are
  equal. It also runs `spec-compat` in both directions and requires rc 0, and asserts that real
  booleans still parse. It was red before the fix (false "enum narrowed") and is green after.
  `docs/release-flow.md` §Contract checks now states that the two inputs may be in different
  formats.

**Rejected.** Telling callers to render YAML to JSON first. Consumer C already does this as a
workaround, but every new caller would rediscover the problem. Moving to a YAML 1.2 library
(`ruamel.yaml`) would add a dependency for a fix that needs one resolver. Other YAML 1.1
quirks, such as sexagesimal `1:20` read as an int, are not fixed: no spec has hit one, and the
fix is kept to the reported class.

## 2026-10-15 — `v3.5.0` released (`release-flow` breaking-approved waiver)

**What.** `v3.5.0` carries the `breaking-approved` waiver for release-flow `spec-compat` (PR #124,
see the entry below). It is a minor release: the input contract only gains things (the
`release-plan` output `breaking`, the `spec-compat` flags `--pair` / `--consumer-side`, the env var
`RELEASE_BREAKING`, three new CLI subcommands). The release-flow CLI tree changed to `edded69`, so
callers move their pin to `v3.5.0` to get it.

**Caller changes to adopt it.** On `release-pr.yml`, add `labeled` and `unlabeled` to the
`pull_request` types. On the contracts step, add `--pair "$PAIR" --consumer-side "$SIDE"` with
`SIDE: ${{ matrix.consumer_side }}` and `RELEASE_BREAKING: ${{ needs.plan.outputs.breaking }}`.
No new secret and no new permission. A caller that does not adopt it behaves as before.

**Owner ask.** Released on the owner's explicit "release" (2026-10-15).

## 2026-10-15 — Release flow: a `breaking-approved` label waives an exact list of breaking changes (supersedes the no-approval ruling)

**Supersedes** the 2026-10-15 entry "Root release checks contracts between services only — no
removal-approval list". Its between-services-only half stands. Its no-approval half is reversed.

**Context.** Under the earlier ruling, any removal that breaks a live consumer took two releases.
After the consumer's session relayed a fuller ruling, the owner confirmed in the devops session
(2026-10-15) that the shared flow should get a label-gated, exact-list waiver. Plan:
`plans/2026-10-15-breaking-approved-waiver.md`.

**Decision (owner rulings 1-6).** (1) A removal that breaks a live consumer is a BREAKING change
and is flagged. Approved, it ships in one release; otherwise it takes two. (2) The owner approves
by adding the label `breaking-approved` to the root release PR before merge. (3) The approval
covers only the EXACT list of breaks, written in a ```` ```breaking ```` block in the PR body.
(4) Every waived break is printed in the Release run's job summary. (5) A spec-compat crash
(exit 2), or zero operations examined, stays red with the label. (6) Accepted risk, signed by the
label: between the provider deploy and the consumer deploy, the live consumer talks to a provider
without the removed item. Rules R1-R6 are in `docs/release-flow.md` §Contract checks.

**Where the list is checked (Q-A, owner).** Before merge, a rehearsal on the open release PR.
After merge, the real Release, before its first write. `release-pr-check` checks only the shape
(label and block together, grammar, configured pairs), from the event payload, with no token.
**Why not recompute the breaks in `release-pr-check`:** that would put the release App key into a
`pull_request`-triggered workflow, whose workflow file the PR itself can edit. It would also need
a per-caller way to find the specs, which the shared config does not have. The rehearsal already
runs the caller's own contracts with zero writes.

**Two refinements found while building (not in the approved plan; reported to the owner):**
- *The waiver applies only to the live-consumer check* (`checks` entry with `consumer_side:
  live`). One pair can appear in several publish states. Where the consumer is the candidate, it
  was built without the removed item, so a per-call "stale entry fails" rule would turn every
  approved release red. A break found there means the new consumer itself needs what the new
  provider removed. That is a broken release, not the ruling-6 window, so nothing waives it. With
  the consumer live, the provider must be the candidate, so each pair has at most one such check.
  That keeps "every waived finding == the block" exact. Cost: the caller also passes
  `--consumer-side ${{ matrix.consumer_side }}`.
- *The merge guard judges the NEWEST `release-pr` run on the PR head* (largest check-run id),
  not every run. The author flow adds a body edit and a label on the SAME head sha, which leaves
  an older red run beside the green one. Under the old "every same-named run is success" rule,
  that red run would block the release whether GitHub returns it or not. Which runs the
  check-runs endpoint returns by default is unverified, so the guard is correct either way. Every
  same-named run must still come from GitHub Actions and from the release-pr workflow. When any
  run lacks an id, the old rule applies (fail closed).

**Evidence for "no new permission".** GitHub's "Permissions required for GitHub Apps" page lists
`GET /repos/{owner}/{repo}/issues/{issue_number}/events` under **Pull requests: read** as well as
Issues: read (docs-checked 2026-10-15). The plan job already has `pull-requests: read`.

**Residual risk, accepted.** The Release reads the PR body when its plan job starts, seconds after
the merge. REST shows no record of body edits, so an edit made in those seconds is not detected.
Even so, R4 still requires the waived set to equal the findings exactly.

**Release.** rw `v3.5.0`, a minor release (additive input contract, new CLI tree). Released only
on an explicit ask.

## 2026-10-15 — Root release checks contracts between services only — no removal-approval list (2026-10-15)

> **Partly superseded (same day):** the no-approval half is reversed by the entry above,
> "Release flow: a `breaking-approved` label waives an exact list of breaking changes". The
> between-services-only half stands.

**Context.** A consumer's root release refused a deliberate removal from a provider's OpenAPI
spec, and two patch versions were burned before publish. The caller ran `spec-compat` twice per
provider: check A against the live consumer's pinned copy of the provider spec, and check B
against the live provider's own spec. Check B can never pass a removal, even after a full
deprecation cycle, because the live provider always still lists what is being removed. The
consumer's session proposed a per-release approval list in the release manifest.

**Decision (owner).** Each service is responsible for its own release; the root repo only
coordinates the overall release. So the root release checks contracts BETWEEN services (check A)
and nothing else. Check B is the service's own release policy and moves into that service's own
CI. There is no approval list: no manifest field, and no new `spec-compat` option.

**Why.** An approval list would make the root release more complicated, and it would put a
per-service decision (may this service drop a field?) into the coordinating repo. With check B
gone, a removal that another service depends on goes through in two releases. First the consumer
drops the item from its pinned copy. Then the provider removes it, and check A passes. The
grounds for that are the CLI's docstring (it fails only for what the baseline lists); the loop
itself was not traced.

**Reversal.** Earlier the same day the owner had ruled for an approval option in the shared tool.
They replaced it once the scope rule above was stated.

**Follow-ups.** TODO.md §"Release flow — `spec-compat` has no way to acknowledge": document the
rule and the two-release sequence in `docs/release-flow.md`. The consumer's session moves check B
out of its root `release.yml`.

## 2026-10-13 — `release-flow`: the release-PR check example triggers on manifests only (`releases/*.yaml`)

**Context.** The doc's `release-pr.yml` caller example triggered on `paths: ['releases/**']`. A consumer's
config-only PR (editing `releases/services.json` and `releases/README.md`) therefore ran
`release-pr-check`, which requires exactly one new manifest and nothing else, and went red although
nothing was wrong with it.

**Decision (owner-approved).** The example now triggers on `releases/*.yaml`, the same filter as the
`release.yml` example's push trigger. A release PR always adds a manifest, so it is still checked, and
a manifest PR that also edits config still fails the check. Only a PR with no manifest at all stops
triggering it, and such a PR also never starts a release on merge. A test keeps the two examples'
`paths:` identical. Docs only, no release.

## 2026-10-13 — `release-flow`: the App key is a declared secret passed BY NAME — `inherit` passes nothing across orgs

**Symptom.** A consumer's second `release-flow` rehearsal on `v3.3.0` (with `app-id` now resolving)
stopped at the first mint: "The 'private-key' input must be set to a non-empty string". It made zero
writes. The key existed on the consumer's `release` environment, and its caller passed
`secrets: inherit` as our doc said to.

**Root cause.** The consumer's root repo is in a different GitHub org from this repo. GitHub's docs:
"Workflows that call reusable workflows in the same organization or enterprise can use the `inherit`
keyword", and "If the caller workflow doesn't pass an environment secret, the secret resolves to an
empty string in the reusable workflow". So across orgs `inherit` passes nothing, and the key is empty.
Callers could not pass it by name instead, because plan, drafts and publish declared no
`workflow_call` secret.

**Why it wasn't caught.** The 2026-10-13 "why callers pass `secrets: inherit`" correction rested on a
consumer's run in which `inherit` did fix the empty key, but that call was same-repo, so same-org. It
was generalised to every caller without asking what made it work. Two tests then pinned the design
("declares no secret"). And `README.md` §Conventions already said a cross-org caller cannot use
`secrets: inherit`; nobody checked the new design against it.

**Fix.** plan, drafts and publish each declare exactly one `workflow_call` secret, `RELEASE_APP_KEY`
(required). Callers pass it by name: `secrets: {RELEASE_APP_KEY: ${{ secrets.RELEASE_APP_KEY }}}`.
GitHub documents that a secret can be passed by name "even if it only exists in the environment".
This works in the same org and across orgs, and hands over one secret instead of all of them.
`release-pr-check` still declares none. The doc's caller example and the secrets paragraph now say
the same. The key-confinement rule otherwise stands: the key is named only as a mint step's
`private-key`, never in an `env:`, and no job passes it onward. `actions/release-flow` is unchanged,
so `RELEASE_FLOW_TREE` stays `b3e7f6c`.

**Prevention.** `test_doc_callers_pass_the_key_by_name_never_inherit` fails if the doc's caller
example uses `inherit`, or if plan, drafts or publish are called without the key by name.
Key confinement now pins the declared secret set exactly. Unproven until a consumer's rehearsal
passes the mint: that a by-name environment secret reaches the env-scoped job (GitHub documents it;
no run here has shown it yet).

**Version.** Adding a required secret changes the contract. No caller is live on `v3.3.0`: the
first consumer's adoption PR is unmerged and the second is a draft, and both are cross-org, so
`inherit` never worked for either. Proposed as `v3.4.0`; tag only on the owner's explicit OK.

## 2026-10-13 — `release-flow`: `app-id` must resolve at the caller — an environment-only variable is empty

**Context.** A consumer's first `release-flow` rehearsal (on `v3.3.0`) stopped at the first App-token
mint: "The 'client-id' (or deprecated 'app-id') input must be set to a non-empty string". It made zero
writes. The consumer kept `RELEASE_APP_ID` only as a variable on its `release` environment. The doc
said GitHub "resolves that environment's variables in the called workflow". That is true for
expressions *inside* the environment-scoped jobs, but `app-id` is an input, and its `with:`
expression is evaluated in the caller job. A job that `uses:` a reusable workflow has no environment,
so the value was empty. The consumer's old local release workflow read the variable inside an
`environment: release` job, which is why the problem never showed before.

**Decision.** Correct the doc instead of changing the workflows. `app-id` must resolve at the caller,
as a repo/org variable or a literal; the id is not secret. No release: the workflow bodies and
`RELEASE_FLOW_TREE` are unchanged, so the consumer's pin and everything the rehearsal already proved
(the tree-hash pin, the manifest sha256 check, the CLI self-test) stay valid.

**Rejected for now.** Falling back to `vars.RELEASE_APP_ID` inside the mint jobs. It would let the id
sit beside the key on the environment, but it costs a minor release, a new tree hash and a re-pin
for every caller, all to save one non-secret repo variable. Kept in TODO.md, to do only if a
second consumer hits the same thing.

## 2026-10-13 — `v3.3.0` released (`release-flow`); the `checks` output schema was under-documented

**Released.** `v3.3.0` was cut on 2026-10-13 via `release.yml` after the stamp PR (#117). The
tag object is `b1a17df` and it peels to `be0a4de`, verified by `git ls-remote`. The minor bump
ships the new `release-flow` action and the four `release-*` workflows (#116); no existing
input changed. All four tagged workflows carry `WORKFLOW_VERSION: v3.3.0` and a
`RELEASE_FLOW_TREE` equal to `git rev-parse v3.3.0:actions/release-flow` (`b3e7f6c`), so the
runtime content pin holds for the tag.

**Doc correction, same day (from the first adopter).** `docs/release-flow.md` documented the
`checks` output as `{consumer, consumer_ref, provider, provider_ref, states}`. The CLI's
`contract-states` (`states.py`) has always also emitted `provider_live_ref` and
`consumer_side`, and the adopter's contract steps depend on both. Only the doc was wrong, so the
fix is docs only and needs no release.

## 2026-10-13 — `release-flow`: the proven multi-repo release flow, shared — CLI action, four workflows, publish in per-service slots

**Decision.** A project's proven multi-repo release flow moves here as one package: a composite
action `actions/release-flow/` (the `release-flow` CLI) and four reusable workflows
(`release-pr-check`, `release-plan`, `release-drafts`, `release-publish`). Every
project-specific value becomes `releases/services.json` config or a workflow input. A new
service kind, `download`, proves a desktop download live by the Release's assets. A
`rehearsal` input runs the whole flow with zero writes. Design: `docs/release-flow.md`; plan:
`plans/2026-10-13-release-flow.md`.

**Why shared.** The owner ruled on 2026-10-12 that a second project adopts the flow with no copy
of its own, and widened it on 2026-10-13 to include the workflow. A copy per project drifts on
exactly the questions that matter here, such as what "live" means and which writes are allowed.

**Why the caller keeps contracts and smoke.** A reusable workflow cannot call a workflow its
caller names, and each project checks contracts its own way. The shared stages take
`toJSON(needs)` and refuse to draft or publish unless every upstream job the caller listed
succeeded. A caller that forgets an `if:` therefore cannot skip a gate.

**Publish runs in six fixed slots, one job per service (this changes the approved plan).** The
plan said one job would walk the order. But an App installation token lives 60 minutes, and one
service's publish can take ~50 (the original pins `WORST_CASE_S < 55 min` for this reason).
One job across four services can therefore outlive its token mid-release. Fixed slots keep
three properties: a fresh token per service, the write scope limited to that one repo (the
original's least privilege, which the plan had traded away), and ordered stop-on-first-failure,
which a matrix does not promise. The cost is repeated YAML and a cap of six services, enforced
at plan.

**Why the CLI is checked out and pinned by tree hash.** `./actions/x` resolves against the
caller (2026-09-15). A tag `uses:` fails the SHA-pin gate, and a SHA pin cannot name its own
release commit. So each workflow checks out this repo at its stamped `WORKFLOW_VERSION` and
asserts the `actions/release-flow` tree hash equals a `RELEASE_FLOW_TREE` baked into the file.
A caller that pins the workflow by SHA then runs exactly the reviewed CLI, even if a tag moved.

**Why callers pass `secrets: inherit` (corrected the same day, before any code shipped).**
*Superseded later on 2026-10-13: `inherit` is same-org only; the key is now a declared secret
passed by name. See "the App key is a declared secret passed BY NAME" above.* The
first draft said a called job that declares `environment:` receives that environment's secrets
with nothing passed. A consumer's own measured run contradicts it. In a called workflow,
`environment:` resolved the environment's variables, but its secret came through EMPTY ("The
'private-key' input must be set to a non-empty string"). `secrets: inherit` from the caller
fixed it, and a later hand-dispatched run proved that. So callers of plan, drafts and publish
pass `inherit`, and the workflows declare no secret. The key still lives only in the caller's
environment and is named only as a mint step's `private-key`. Cost: `inherit` also hands over
any repo and org secrets, so a root repo should hold none that the release does not need.

**Behaviour kept identical:** the 3-call write allowlist, burn-on-failure, annotated-tag peel,
ci-green, the H7 deploy retry, live-from-successful-deploys, and the re-run refusal. The ported
tests pass with only renames.

## 2026-10-12 — `refresh-api-spec` is a composite action: fetch, compare by meaning, one PR, merge only on the caller's checks

**Decision.** A new composite action `actions/refresh-api-spec/` keeps a consumer's committed copy
of a provider's OpenAPI document current. The consumer calls it from its own scheduled workflow.
It fetches the document from a configured URL, compares it with the copy by meaning, and on a
change writes the copy, runs the caller's `update_command` and `check_command`, force-pushes the
fixed branch `spec-refresh/<name>`, opens (or reuses) one PR, and merges it only if the checks
passed. A failed check leaves the PR open with the last 60 lines of output as a comment and fails
the run. Adding an action is a minor change: next release v3.2.0, cut only on an explicit ask.
**Released as `v3.2.0`** (2026-10-12, on the owner's ask; PR #114 squash-merged as `160453b`,
stamp included in that PR). Live positive control pending the first adopting repo.
Plan: `plans/2026-10-12-refresh-api-spec.md`.

**Why.** The owner's QA ruling (K4, 2026-10-12) has each consumer keep a copy of each provider's
API definition, refreshed either by hand (path a) or by a scheduled fetch with an automatic merge
(path b), with no service repo reading another. Path (b) is the same loop in every repo, so it
belongs here once.

- **Composite action, not a reusable workflow.** The checks are the caller's own and need its
  toolchain and installed dependencies. Those only exist inside the caller's job, after its setup
  steps. A reusable workflow would have to re-implement every repo's setup. The ruling's text said
  "shared workflow"; it is a shared action.
- **Compared by meaning.** A provider may serve JSON while the copy is YAML, or the same JSON with
  other spacing or key order. Both sides go through `yq` to sorted, compact JSON. Only a real change
  makes a commit, and the copy is written back in its own format.
- **Refuses a non-spec.** GoFr's catch-all `/.well-known/{name}` answers 200 with the Swagger UI
  HTML page. The action needs HTTP 200, a non-empty body, and a mapping with a top-level `openapi`
  or `swagger` key. A wrong URL is a red run, never a merged HTML "spec".
- **One fixed branch.** Repeated failures update one PR instead of piling up new ones. An open PR
  whose change has since reverted upstream is left alone with a notice; closing it is a human call.
- **Clean tree, default-branch head.** The update step's changes are committed with `git add -A`,
  so the action refuses a dirty tree and a checkout that is not the default branch's head.
- **Merge pinned with `--match-head-commit`**, so a branch moved between push and merge is not
  merged unchecked.

**Rejected.** A per-repo copy of the loop (drifts). A reusable workflow (cannot run the caller's
checks in the caller's toolchain). Byte comparison (churns on formatting, fails JSON-vs-YAML).
Closing the PR automatically when the document reverts (hides a change a human may want to see).
Relying on CI in the PR to gate the merge: a PR opened with `GITHUB_TOKEN` triggers no workflows,
so the action runs the checks itself, and callers must not require a status check on the branch.

**Tests.** `tests/run_refresh_api_spec_tests.py` runs the shipped `refresh.sh` with real `curl`
against a local HTTP server, a temporary repo pushing to a bare remote, and a `gh` stub: 19 groups,
78 assertions. Red first: script absent, then a no-op script failed 46 assertions. Writing the
tests found two real faults before release: an inherited `GIT_AUTHOR_NAME` overrode `-c user.name`
(identity now set by env), and `yq` kept JSON flow style when writing a YAML copy (now `-P`).
Live positive control is after release, in the first adopting repo.

## 2026-10-09 — `promote-image` `skip_existing_tag`: a same-digest re-run skips the retag, another digest fails

**Decision.** `promote-image` gains `skip_existing_tag` (bool, default `false`). When it is on, the
Retag step reads the source digest and describes `:<target_tag>` before any `add-tag`:
- tag absent → retag.
- tag on the same digest → skip the retag with a notice; the roll and the Deployment record still run.
- tag on another digest → fail, naming both.
- a describe error that is not "not found" → fail.

`:latest` is exempt and always moves. Adding an optional input with today's behaviour as the
default is a minor change (v3.x, released only on an explicit ask). There is no v2 backport. Plan:
`plans/2026-10-09-promote-skip-existing-tag.md`.

**Why.** A release run that retagged and then failed at the roll could not be re-run: the re-run
calls `add-tag` again, and on an immutable repository consumer C reported `FAILED_PRECONDITION`
even for the same digest (not re-verified here). Consumer C's release flow re-runs a failed deploy
(at most twice), so the re-run has to be safe. The check runs before `add-tag`, so it is correct
whether or not the registry rejects a same-digest re-add.

The other-digest case fails rather than skips, because the tag already names a different image.
Rolling the source under that name would deploy something the tag does not mean. A describe error
fails rather than counting as "absent", because reading an error as a zero is the false-zero trap.
Without that, an auth fault would send the run on to the very `add-tag` this input exists to avoid.

**Rejected.** Treating the registry's `FAILED_PRECONDITION` as success after the fact. It relies on
an error string and cannot tell "same digest" from "another digest". Making it the default, which
would change behaviour for existing callers mid-major. Applying the rule to `:latest`, whose whole
purpose is to move, so "exists on another digest" is normal for it.

**Tests.** `tests/run_step_tests.py` runs the shipped step body against a stubbed `gcloud`, with
21 new checks (cases a–g plus an empty source digest). Default-off retagging an existing tag is the
positive control: it passed before and after the change. 13 of the 21 failed before the
implementation; the 8 that passed assert behaviour the old body already had (retag when absent,
exit 0, no write in dry run).

## 2026-10-08 — `check-release-gate` is a composite action that only reads: newest GitHub Actions run, never waits

**Context.** A multi-repo project releases its services from a root repo. Each service runs
its own `release-gate` check on the commit it is about to tag, before its release PR. The root
release must refuse to draft or publish a service whose gate did not pass on the exact tagged
commit. Every project needs that same reader, and one copy per project drifts. Plan:
`plans/2026-10-08-check-release-gate.md`.

**Decision.** Ship it as a **composite action**, `actions/check-release-gate/`, the repo's
first `actions/` directory. It is not a reusable workflow.

- **Why a composite action.** The token is minted from a GitHub App key that is a secret
  scoped to the caller's `release` environment. A `workflow_call` cannot be handed an
  environment-scoped secret. A composite action runs inside the caller's own
  `environment: release` job, so the caller mints the token and passes it in. The owner chose
  this over the original "reusable workflow" wording (2026-10-08).
- **Why read-only and never waiting.** The gate runs before the release PR, so by the time the
  root release runs the verdict is already final. `queued`/`in_progress` therefore FAILS rather
  than being polled. A poller would hang a release on the slowest gate and hide a service that
  was tagged before its gate finished. The action never starts or re-runs anything either: the
  release App's only Actions write is re-running its own failed Deploy jobs.
- **Why the newest run from `github-actions` is the one that counts.** Any App with
  `checks:write` can post a same-named check, so a check from another app is ignored and
  reported as missing. A re-run gets a later `started_at` and a higher `id`, so "newest" (sorted
  by `started_at`, then `id`) means a red-then-fixed gate passes and a green-then-red gate
  fails. The order the API lists runs in is never trusted.
- **Only `completed` + `success` passes.** `neutral` and `skipped` fail too: a gate that
  skipped itself did not verify anything. Zero services fails. Any API error other than a 404
  on the tag fails closed, with the HTTP status named.
- **The tag must still resolve to the listed commit**, with annotated tags peeled for at most
  5 hops. A gate that passed on the old commit says nothing about a moved tag.
- **Every service is reported, then the step fails once,** with `examined N services, M
  passed`, so one red service never hides a second.

**CI for the first `actions/` directory.** Each extension was shown failing on a planted
violation, then restored.

- `check_docs_coverage.py` requires `docs/<name>.md` and a README link per
  `actions/<name>/action.yml`.
- `gen_catalog.py` emits an `actions` section.
- The `pinned-actions` grep also scans `actions/`: an action's steps run in the caller's job
  with the caller's token.
- The lint job shellchecks `actions/**/*.sh`, because actionlint only reads
  `.github/workflows/`. It fails on zero files, so a moved script cannot drop out silently.

**Version stamp: actions carry none, but their doc pins are swept and checked.** The
`WORKFLOW_VERSION` stamp exists so a called workflow can tell its caller it is stale, and no
action here reports that. Skipping actions silently would instead have let a stale
`actions/<name>@vX.Y.Z` doc pin pass `--check`. So `PIN_RE` now also matches
`actions/<name>@`, which puts action pins in both the sweep and the `--check` agreement.
`tests/run_stamp_tests.py` covers it and fails against the old regex.

**Verification.** `tests/run_check_release_gate_tests.py` runs the shipped `check.sh` against
a `gh` stub. It was confirmed red against an exit-0 stub (59 failing assertions), then green
(72). Live positive control, read-only, against this repo's annotated `v3.0.0` tag
(commit `c45c0f7`):

- `check_name="actionlint + shellcheck"` → pass. This exercises URL-encoding and the peel.
- `release-gate` → `no release-gate run`.
- A wrong sha → `tag moved`.
- A nonexistent tag → `tag missing`, from a real 404.

**Release.** Adding an action is a minor bump, so the next tag is `v3.1.0`. It is cut only on
the owner's explicit ask. **Released as `v3.1.0`** (2026-10-09, on the owner's ask; stamp #112
`08b6f72`). First consumer use: the gate passed on three root Release runs on 2026-10-09.

## 2026-10-07 — `TESTING-STANDARD` follows the rewritten testing skill: injected stand-ins, root-only cross-repo, release log, no schedule by default

**What.** `docs/TESTING-STANDARD.md` follows the reference fleet's rewritten testing skill, in
generic words (per 2026-09-05: the skill is the source of truth and the standard follows it).
The changes:
- Stand-ins are injected per dependency. Hand-written fakes are published and conformance-tested
  by the provider.
- Outside services sit behind adapters, with a fake on PR. Real checks use test accounts only.
- End-to-end lives only in the root repo, tagged by depth.
- PR tier = unit, contract and mocked browser. Integration runs at the tag, and a same-commit
  verdict counts.
- Release = a root PR appending to a release log. It re-runs the consumer contract checks, runs
  `smoke`, then creates draft Releases and publishes them.
- Only the root repo reads other repos. Releases are created by a per-project App with
  `contents: write`, fenced by rulesets.
- The CI host-port overlay is removed; the test runner joins the compose network.
- The mocked-tier directory is renamed `smoke/` → `mocked/`, so `smoke` is only the depth tag.

A scheduled full run stays a valid trigger option, marked "not used by the reference fleet",
because the standard does not impose one adopter's choice. `docs/release-process.md` gains a
short note that an adopter may record what is live in an append-only root release log instead
of reading the latest linear tag.

**Why.** The reference fleet's QA strategy was re-ruled on 2026-10-07. Its doctrine ("third
parties real at every tier") disagreed with practice, nothing re-validated any fake, and E2E
re-proved rules the services already proved. The build-once/promote model (2026-07-27/28) is
reused unchanged: a tag still retags and the Release triggers promotion. No consumer is named,
per 2026-10-04.

## 2026-10-05 — `mount_path` is required on the three bundle-remount workflows (next release is `v3.0.0`)

**Decision.** `rotate-signing-keypair`, `rotate-worker-signing-secret` and `sync-bundle-key` no
longer default `mount_path` to `/app/configs/.prod.env`; the input is now required. Removing a
default is an input-contract change, so the next release is a major, `v3.0.0`.

**Why.** All three re-apply the secrets bundle with `--update-secrets="${MOUNT_PATH}=…"`, which
adds a mount and never removes one. The default pointed inside `/app/configs`, the directory the
single-source env layout (TODO.md, "Service env settings typed twice") must keep clear for the
baked `configs/.env`. A caller on that layout who forgot the input would re-hide the baked file and
silently lose its settings. The fleet already mounts the bundle at three different paths, so no
single default is right for everyone; a missing value now fails when the call is parsed instead of
writing a wrong mount.

**Rejected.** Changing the default to `/secrets/app.env` (still a guess, and it breaks silently the
other way for a service not on the new layout). Docs-only warning (leaves the trap in place).

**Upgrade.** Callers that already pass `mount_path` change nothing. A caller relying on the old
default adds `mount_path: /app/configs/.prod.env` to keep today's behaviour, or the new path once
the service moves to the single-source layout. Audit 2026-10-05: of seven consumer call sites, two
relied on the default. `run-db-job`'s `set_secrets` example text moved to `/secrets/app.env` too
(text only, not a contract change).

**Released as `v3.0.0`** on the owner's explicit ask (2026-10-05, "merge and release"). Beyond
this change it carries only docs/TODO edits and one SHA-pinned action-group bump (#92) since
`v2.10.0`, so callers that already pass `mount_path` can bump with no other edits.

## 2026-10-04 — Public repo names no private consumer: pseudonyms and placeholders, history left alone

**Decision.** This repository is public, so its current files must not name private consumer
projects. Every consumer name (org, repo, GCP project id, service name, domain, customer) was
replaced with a stable pseudonym, "consumer A" to "consumer D", or with a placeholder such as
`<consumer-A-org>/api`, `<consumer-B-project-id>` or `<service>-files-cdn`. The same pseudonym
means the same consumer in every file, so the prose keeps its meaning. No workflow behaviour,
default or test assertion changed.

**Rejected: rewriting git history.** The owner chose to leave history, tags, releases and old
PRs unchanged. A rewrite would re-point 41 immutable release tags, and it still would not erase
the names from merged PR pages, from forks, or from clones already made, so it costs a lot and
removes little.

**Rule from now on.** Write "consumer A/B/C/D" or a placeholder, never a real consumer name, in
any file here: docs, plans, comments, test fixtures, `DECISIONS.md` and `TODO.md` alike.

## 2026-09-23 — `v2.10.0` is a minor: one new workflow, additive inputs on two

**What.** `v2.10.0` ships:
- `service-alerts.yml` and the AlertSpec compiler/catalog (#95), including the
  `logs.crash_loop` fix (#96);
- new optional inputs on `bootstrap-alerts` (`dry_run`, `policies_artifact`) and
  `validate-alerts` (`policies_artifact`).

Every new input defaults to the old behaviour. An existing bootstrap-alerts caller whose files
carry no `managed_by: alertgen` label takes exactly the old path, so no caller has to change:
a minor, not a major. The catalog ships at `1.0.0`, its first version, so there is no
threshold change to flag.

**Cut on the owner's explicit ask** (2026-09-23, "cut v2.10.0, then tell consumer C"), so consumer C
pins a tag rather than a merge SHA for the first live run.

## 2026-09-23 — `logs.crash_loop` keys on GoFr's `jsonPayload.level`, because GoFr never sets `severity`

**What.** `logs.crash_loop`'s filter was
`severity>=CRITICAL OR textPayload:"panic:" OR jsonPayload.message:"panic:"`. It is now
`severity>=CRITICAL OR jsonPayload.level="FATAL" OR textPayload:"panic:"`. The docs'
`logs.error_match` example no longer filters on `severity`.

**Why.** consumer C's session found this, and I checked it independently:
- **Source (GoFr v1.61.0).** `logging/logger.go:60` writes the level as `json:"level"`. Cloud
  Logging takes severity only from a `severity` key, so every GoFr entry is stored at DEFAULT.
- **Recovered panics.** A recovered handler panic (`middleware/logger.go:317-335`) is logged
  at level ERROR with a stack trace, never as the text `panic:`.
- **Live, <consumer-C-project-id>, since 2026-09-21T14:00Z, read-only:**
  - `severity>=CRITICAL`: 0
  - `textPayload:"panic:"`: 0
  - `jsonPayload.level="FATAL"`: 6
  - `jsonPayload.level="ERROR"`: at least 300 (the query was capped)

So the shipped rule would have missed six real fatal exits. The old docs example
(`… AND severity>=ERROR`) could never fire on a GoFr app, and it was written to be copied.

**The docs example is now text-only, not `jsonPayload.level="ERROR" AND …`.** My first version
of this fix narrowed on the level, and I suggested the same narrowing to consumer C. Consumer C
declined, with evidence. Its text filter's 500 outage entries break down as ERROR 493,
FATAL 6, WARN 1. The WARN is a DB failure the app itself downgraded to "transient". An ERROR
clause therefore drops the worst entries: the same bug, one field along. The rule for GoFr
log filters is to match the failure text and never a level-like field.

`severity>=CRITICAL` stays for apps that do set severity. The unreleased catalog stays at
1.0.0: nothing has been tagged, so no caller has pinned the old filter by version. Consumer C
pinned the merge SHA before this change.

## 2026-09-23 — `service-alerts`: alerts as data, rendered from a semantic spec, applied by the existing bodies

**What.** A new reusable, `service-alerts.yml`, plus `alerting/alertgen/` (the compiler) and
`alerting/catalog/` (6 packs, 12 rules). Apps write an AlertSpec — packs, overrides, custom
rules; `docs/alertspec.md` — and get Cloud Monitoring PromQL / log-match policies.
`bootstrap-alerts` gains `dry_run`, `policies_artifact` and a managed update; `validate-alerts`
gains `policies_artifact`. All additive. Plan: `plans/service-alerts.md`.

**Why a semantic spec, not OpenSLO or raw PromQL.** The owner asked for a config not tied to
GMP. OpenSLO puts a raw per-vendor query in every SLI (`metricSource.spec`), so it would need
one query per backend and gives no portability. Its alerting objects are burn-rate alerts on
SLOs, not threshold alerts. Dynatrace has no PromQL at all, so raw `promql:` is refused
outright rather than accepted and later found unportable. Each `kind` has a DQL mapping
(documented, not built): GoFr's explicit-bucket histograms keep their buckets in Dynatrace.

**Why thresholds carry units.** GoFr records HTTP in seconds, SQL in milliseconds and Redis in
microseconds (checked in the v1.61.0 source), and Cloud Run latency is milliseconds. A bare `5`
on a latency is a 1000× guess, and a wrong guess silences the alert. So a bare number on a
duration metric is an error, and a bare ratio above 1 is an error (write `5%`).

**Why it runs the other workflows' bodies (design B) instead of calling them (design A).**
The plan made spike 0c (does `./` resolve inside a called workflow?) decide between the two.
The spike was **not run**: B is correct whichever way 0c comes out, and A was only correct if
0c came out one way. The 2026-09-15 finding is that `./actions/x` resolves in the caller's
workspace, which points against A anyway. B checks this repository out at the OIDC
`job_workflow_sha` claim (the called workflow's own commit) and runs the four named `run:`
bodies through `alerting/extract_step.py`. That script refuses a body containing `${{ }}`,
because nothing would evaluate it outside its own workflow. `policies_artifact` still ships on
both workflows so a caller can compose them by hand.

**Why a live-data check before apply.** An alert over a metric that doesn't exist is valid
PromQL, passes every lint, and can never fire. Every rule's un-thresholded series must return
data from the last day. Otherwise the run fails with CANNOT VERIFY, unless a custom rule is
marked `may_be_absent`. Zero on every probe fails as "wrong project or identity", never as
"no data".

**Why policies are found by owner + rule_id labels, not displayName.** Updates are keyed on
`spec_hash`. A hand-written policy holding a managed displayName is an error, not a skip:
skipping would leave the old hand-written condition in place while the run reported success.

**Pre-merge adversarial review found five defects; all are fixed and each has a test.**
- Two rules could render to one file/rule_id, so one policy was silently lost. Now an error;
  service names must follow Cloud Run's rule, and group keys join with `_`.
- `cloudrun.memory_p99` inherited a "20 requests" guard that counted memory samples, so it
  never fired. It now has a promtool case.
- A recreated notification channel never reached managed policies, because the hash is taken
  over the placeholder. Live channels are now compared directly.
- Custom rules silently ignored keys meant for another kind (`bad:` on `rate` → all traffic).
- Per-service `enabled` enabled the wrong services.

Also: gcloud's `--filter` may word-match, so the applier re-checks labels exactly. The drift
check now catches a hand-added condition. The step-test fixture used to pass the drift test
without its edit. The data-check probe proves that the `bad` label exists. `for: 0s` is
omitted, because the API drops it.

**Evidence.** `tests/run_alertgen_tests.py` (260 checks). It includes `promtool test rules`
over synthetic series as the semantic oracle, which fires at 10% 5xx on 100 requests and stays
quiet at 1 failure in 3 requests, at 0/0, and on health-path-only 5xx. A deliberately wrong
threshold makes the oracle fail. It also runs the shipped validate-alerts lint over every
render, and pushes alertgen's real output through the shipped apply body. The new
`run_step_tests.py` checks were run against the pre-change workflows and failed there (RED)
for the expected reasons.

**Not verified live yet (owner-gated; see `TODO.md`).**
- `job_workflow_sha` in a called workflow's token (spike 0d). GitHub documents it; the step
  fails closed if it is missing. **Update 2026-09-23: verified live** (<consumer-C-org>/project run
  35840428112). It is present, and for a tag pin it holds the annotated tag object's SHA
  (1687ae3 for `v2.10.0`), not the peeled commit's. checkout peels it, so the pin is still
  exact.
- The gcloud `--filter` on `userLabels.*`.
- Whether log-match policies need `logging.notificationRules.create`.

The first <consumer-C-project-id> `dry_run` settles the first two, and the first apply settles the third.

## 2026-09-23 — `v2.9.0` is a minor: one new workflow, and callers opt in with their own job

**What.** `v2.9.0` ships `verify-metrics-arrival.yml` (entry below). Nothing else changed since
`v2.8.0`; no existing workflow's inputs, defaults or behaviour moved — so a minor, not a major.

**Adoption is an explicit caller job, not a step inside `deploy-cloud-run.yml`.** Three shapes
were weighed: (a) an optional trailing job inside `deploy-cloud-run.yml`, reached by a pin bump;
(b) a central scheduled sweep run by the platform, needing no caller change at all; (c) each
caller adds its own `uses: …/verify-metrics-arrival.yml` job after its deploy. Chosen: **(c)**,
the owner's call. What made (a) weak on the evidence: not every caller deploys through
`deploy-cloud-run.yml` — a caller with a hand-rolled deploy has no pin to bump, so (a) silently
never reaches it; the probe runs as a read-only identity distinct from the deploy SA, which
would add a second credential pair to a deploy workflow whose inputs are all deploy-scoped;
and by the time a trailing job could run the image is already live, so "deploy failed" would
mean "deploy succeeded, metrics check failed". (c) mirrors the rule `deploy-cloud-run.yml` already
states for the other side of the deploy — app-specific PRE-deploy gates stay caller-owned jobs
(its header, L17-18) — and puts the post-deploy gate where each caller can see and wire it.

## 2026-09-18 — `verify-metrics-arrival`: three outcomes, because a probe that cannot see must not read as happy

New reusable workflow. Handed over from the consumer A umbrella session; the owner ruled it a
**platform** concern rather than a consumer A one — the incident was consumer A's, the failure class is
generic. Filed first as `TODO.md` § "Post-deploy probe — prove the observability pipeline
actually DELIVERS (opened 2026-09-18)", which this closes.

**The incident.** consumer A's api ran for *weeks* exporting zero metrics: `OTEL_RESOURCE_ATTRIBUTES`
lacked `gcp.project_id`, so every 30s export was assembled, authenticated, sent, and rejected
with `InvalidArgument`. Every gate stayed green throughout — deploy, the Cloud Run startup probe,
`/.well-known/alive`, `migrate-smoke`, `storage-probe` — because the only evidence was a log line
*inside* the container, and the thing that would have raised the alarm was the pipeline that was
down.

> A broken write path announces itself; a broken observability path removes the very signal that
> would announce it.

Above the container log, "exporter broken" and "quiet system" are indistinguishable. It survived a
direct review of this exact area: the gofr v1.61.0 bump was argued and shipped on the reasoning
that unbounded `path` labels would degrade Cloud Monitoring — while no metric had ever arrived
there. **Configuration that expresses an intent is not evidence the intent is met.** So the probe
asks the question at the far end of the pipeline, from outside the container.

**The decision: three outcomes, not two.** PASS, FAIL-no-metrics, and FAIL-**cannot-verify**. The
third is the whole point. A probe that returns zero because it queried the wrong project, under an
account without the permission, or against a project whose Monitoring API is off must fail loudly
— never read as "no metrics yet", and never pass. Without that distinction this is one more green
tick that measures nothing, which is the exact class of bug it exists to catch. It extends the
house rule already written into `validate-alerts.yml` (`401`/`403` hard-fails, *"Never treat
'could not check' as 'checked and fine'"*), rather than inventing a second convention.

Mechanically, that distinction is bought by an **unfiltered positive control**: a
`metricDescriptors.list` with no filter, `pageSize=1`. Every live project carries Google's own
built-in descriptors, so a non-empty answer proves the project id resolves, the credentials work,
the SA holds `monitoring.metricDescriptors.list`, and the API is enabled — all four at once. An
empty control is therefore not a quiet project but a project we are not looking at, and is
reported as cannot-verify.

**Why a list of prefixes, and the union.** The handover named one prefix,
`prometheus.googleapis.com/`. Verifying `<consumer-C-project-id>` live on 2026-09-18 hit the trap the probe is
meant to survive: `custom.googleapis.com/` → 0, `workload.googleapis.com/` → 0,
`prometheus.googleapis.com/` → **7** (Managed Prometheus publishes under `prometheus.`). A wrong
single prefix returns a truthful-looking zero. So `metric_prefixes` defaults to the four prefixes
application metrics can land under and PASS is the **union** — one non-empty prefix is enough.

**Why two checks.** Descriptor existence catches *never worked* (consumer A's bug) but cannot catch a
*new* breakage, because descriptors persist ~24h after ingestion stops. The exporter log grep
catches that within minutes. It reads the **serving** revision specifically: grepping a superseded
revision reports on code that is no longer running, so it would go green over a broken deploy and
red over a fixed one.

**"Is there at least one?", never "how many".** `metricDescriptors.list` paginates and `<consumer-A-project-id>`
holds 8,925 descriptors. Every call uses `pageSize=1` and tests the array for non-emptiness, which
removes pagination as a correctness concern rather than handling it.

**Two traps that would have sunk a naive version**, both measured in this workspace on 2026-09-18
and both recorded here because each produces a *confidently wrong answer rather than an error*:

- `gcloud monitoring metrics-descriptors` **does not exist**. It errors `Invalid choice`, and
  `| wc -l` over the empty stdout returns `0` — i.e. it reports "no metrics ever arrived". Hence
  the REST API with the HTTP status asserted.
- A wrong prefix or scope returns a **0 identical to a true 0**. See the `<consumer-C-project-id>` numbers above.

**Tests.** Six paired cases in `tests/run_step_tests.py`, executing the shipped `run:` bodies. The
pairing is the design: control-403 and empty-control (cannot-verify) against all-prefixes-empty
(no-metrics) proves the two are distinguishable; one-non-empty-prefix against all-empty proves the
*union* decides and not the first prefix; error-on-superseded-revision against
error-on-serving-revision proves the log check reads the serving one. Without each pair's second
subject the assertion would hold for the wrong reason. That paid off immediately — the
superseded-revision case exposed a bug in the *test stub* (its service fixture lived at the path
`gcloud run services describe` redirects to, so the fixture was truncated before the stub read
it), which had made the serving-revision case pass for the wrong reason.

**Adoption.** No caller is wired here — that is a change in each app repo. It needs a service
account that can both list metric descriptors and read logs, which no SA in the fleet currently
can; `infra-provisioning` grants that as the `observability-read` capability, WIF-only, starting
with `<consumer-A-org>`. **consumer B is deliberately excluded**: it imports no GCP metrics exporter, so it
exports nothing at all and the probe would red every release until that is fixed.

## 2026-09-15 — RCA: a routine "revision in use" killed the whole revisions sweep, because `set -uo pipefail` does not clear `-e`

Found by the first executable tests `cleanup-cloud-run-revisions.yml` has ever had, written the
same day. The defect had shipped through seven releases.

**Symptom.** In the `Execute deletions` step, the first `gcloud run revisions delete` that failed
for *any* reason aborted the entire step with `rc=1` and no stdout. The `elif` branches that
classify `in use` and `not found` as tolerable never ran; `$GITHUB_OUTPUT` never received
`deleted=`/`skipped=`, so the workflow's published outputs were empty; and every remaining
revision in the plan went undeleted. The job went red having done part of its work.

**Root cause.** `del_one()` did:

```bash
err=$(gcloud run revisions delete "$rev" … 2>&1); rc=$?
```

GitHub runs `shell: bash` as `bash --noprofile --norc -eo pipefail {0}`. The body's own
`set -uo pipefail` sets `-u` and `pipefail` but does **not** clear the inherited `-e` — only
`set +e` would. Under `-e`, a bare assignment whose command substitution fails is itself a fatal
command, so the shell exited *at the assignment*, before `rc` was even read. The tolerance logic
below it was unreachable code.

Reproduced under GitHub's exact invocation: `bash --noprofile --norc -eo pipefail` → dies, `rc=1`,
no output. The identical script under `-o pipefail` alone → `OK skipped(in-use)`, `rc=0`.

**Why it wasn't caught.** Three independent reasons, and the third is the general lesson:

1. **No test ever executed the body.** This workflow had zero coverage; `cleanup-gar-images` had
   five step tests, `retire-gar-packages` four.
2. **`actionlint` and `shellcheck` both pass it.** The line is valid shell. The defect lives in
   the *interaction* between a flag the runner injects and a `set` line that looks like it governs
   the whole step but only adds to it. Nothing static can see that.
3. **Production was green, and that was not evidence.** All 36 recent runs across the three
   consumers succeeded — because every delete happened to succeed. The plan step already excludes
   traffic-holding revisions, so a failing delete needs a race (a revision gaining traffic between
   plan and exec, a tagged target, a concurrent sweep). The bug was latent, not absent. **A sweep
   that has never had to skip anything has never tested its skip path.**

**Fix.** `rc=0; err=$(…) || rc=$?`. Putting the assignment on the left of `||` makes it a tested
command, which `-e` does not fire on. Committed with a comment saying why it is load-bearing, so
it is not "simplified" back. The eight new checks fail against the unfixed body and pass against
the fixed one, which is what demonstrates they would have caught it.

**Prevention.** The sibling sweep was audited rather than assumed: `cleanup-gar-images.yml` has
the *same* bare assignment at `:807` and `:832` but is safe, because its `del_one` is exported
(`:841`) and invoked **only** through `xargs … bash -c` (`:858`, `:863`) — a fresh shell that
never inherits `-e`. There is no inline call path. `retire-gar-packages.yml` and
`cleanup-secret-versions.yml` do not use the pattern at all. So the class is closed, not just this
instance.

The durable rule: **an `err=$(cmd); rc=$?` idiom is only safe under `-e` when it runs in a shell
that does not have `-e`.** Inline in a step body, it needs `|| rc=$?`. The `xargs bash -c` form
hides the distinction, which is exactly why one of these two files was wrong and the other was not.

⚠️ Consumers pin `@v2.7.0`, which still contains the defect. This fix reaches them only on the
next release plus a repin.

## 2026-09-15 — `uses: ./actions/x` resolves against the CALLER's workspace, so the cleanup sweeps stay two workflows

A plan to extract `cleanup-gar-images.yml` and `cleanup-cloud-run-revisions.yml` into **composite
actions** was abandoned after a blocking probe. Recording it here because the finding is a
property of GitHub Actions that is not in its documentation, it cost two CI runs to establish, and
the next person to reach for this design will otherwise re-derive it — or worse, ship it.

**The motivation.** A consumer running both sweeps pays **two jobs** — two runner acquisitions,
two WIF handshakes, two `Set up gcloud`. Composite actions run as *steps in the caller's job*, so
both sweeps could share one auth and one setup. `uses: ./actions/cleanup-gar` was the wanted form:
it needs no release stamping, and it is excluded from the `pinned-actions` CI gate by the `[^./]`
in that regex.

**The doubt.** GitHub's docs do not state which repository `./` resolves against when a reusable
workflow is called **cross-repo**. Neither the reuse-workflows page nor its Limitations section
addresses local-action resolution inside a called workflow. If it resolved against the *consumer's*
workspace, every consumer of both workflows would break at once — so this was made a blocking
probe rather than an assumption.

**Result: it resolves against the CALLER.** A throwaway `actions/probe` plus a `workflow_call`
workflow on a branch here, called from `<consumer-C-org>/project` (run **34952087036**):

> `Uses: Just-Git-Dev/reusable-workflows/.github/workflows/probe-local-action.yml@refs/heads/probe/local-action`
> `##[error]Can't find 'action.yml', 'action.yaml' or 'Dockerfile' under`
> `'/home/runner/work/project/project/actions/probe'. Did you forget to run actions/checkout`
> `before running your local action?`

The path is the **consumer's** workspace (`work/project/project`), not this repository. Note the
runner had already resolved the reusable *workflow* from this repo correctly; only the local
*action* reference fell through to the caller.

**A remote SHA-pinned action DOES work, with no checkout.** Second probe, same branch, same caller
(run **34952240998**): `Just-Git-Dev/reusable-workflows/actions/probe@79744a4b…` printed its
marker. `Download action repository 'Just-Git-Dev/reusable-workflows@79744a4b…'` appears in the
log — remote action resolution does not depend on the workspace, which is why
`infra-provisioning-template`'s composite works the way it does.

**Why the refactor was dropped anyway.** The SHA-pinned route is viable but costs a permanent
**two-commit release dance** on every future edit to either sweep (the pin must name a commit that
already contains the action, so it cannot be the release commit), plus teaching
`scripts/stamp_version.py` a second kind of pin, plus a tagged workflow referencing action code
from an untagged commit. Re-costing against that price changed the answer:

- The saving is ~66 billed min/month, not the ~90 first assumed — `<consumer-A-org>/project` runs these
  **weekly**, not daily. Only `<consumer-C-org>` and `consumer B` are nightly.
- Deleting the consumers' `resolve` jobs saves ~**120** billed min/month — nearly double — and
  needs no new mechanism at all, just an expression in `jobs.<id>.with`.
- ⚠️ The dollar value is **unverified**: <consumer-C-org> is a `team` plan (3,000 included min/month),
  <consumer-A-org> and consumer B are `free` (2,000 each). The org billing endpoint is HTTP 410 and needs
  `admin:org`, which this token lacks. If the orgs are under quota the saving is **$0**.

So the sweeps stay two workflows, and the work went into the consumers instead (PRs
`<consumer-C-org>/project#17`, `<consumer-B-org>/project#45`, `<consumer-A-org>/project#149`, all merged 2026-09-15).

**Trap for whoever revisits this.** If you do build composite actions here, two `if:` conditions
invert silently on the way in. Composite-action inputs are **strings**, so
`if: inputs.dry_run == false` (correct today, where `workflow_call` types it as a boolean) stops
matching, and `if: inputs.cleanup_latest_tag` becomes truthy even when the value is `'false'` —
a non-empty string. Both appear in `cleanup-gar-images.yml` (four times and once respectively).
A sweep that quietly stops honouring `dry_run` deletes for real.

Both probe branches were created through the API — so no local working tree was touched — and
deleted afterwards, verified.

## 2026-09-13 — RCA: 17 `DECISIONS.md` index links pointed at nothing, because the anchor ate a space the em dash left behind

**Symptom.** 17 of the 58 index links in `DECISIONS.md` resolved nowhere — clicking one stayed
put. The entries were all present and correctly titled; only the links were wrong. Two other
patterns existed side by side: the 2026-09-07 block used `#2026-09-07--v2…` (two hyphens) and
the 2026-08-11 block used `#2026-08-11-private…` (one), so the file disagreed with itself.

**Root cause.** GitHub builds a heading anchor by lowercasing the *rendered* text, deleting
characters that are neither word characters, whitespace, nor hyphens, then replacing each
remaining space with a hyphen. It does **not** collapse runs of whitespace. A heading
`## 2026-08-11 — Private npm…` therefore loses the `—` but keeps *both* spaces around it and
anchors as `2026-08-11--private-npm…`. The index lines that were wrong had collapsed that pair
to a single hyphen.

**Why it wasn't caught.** Nothing checked. The index is hand-maintained prose, the links only
fail on click, and the two conventions coexisted for a month without either looking anomalous.

**Fix.** Every index anchor is now regenerated from its own heading rather than retyped, with
markdown links rendered to their text first — a heading ending `— [ADR-003](docs/adr/…)`
contributes `adr-003` to the anchor and not the URL. 17 rewritten here, 41 already correct.

**Prevention.** `scripts/check_doc_anchors.py` parses every in-page `#anchor` link in
`DECISIONS.md`, `DECISIONS-ARCHIVE.md`, `TODO.md`, `TODO-ARCHIVE.md` and `README.md`, and
asserts each resolves to a heading in that same file. Wired into `ci.yml` next to
`check_docs_coverage.py`, so it runs on every PR rather than when someone remembers.

It was proven to fail before it was trusted: reintroducing the exact shipped defect on one
index line (collapsing the date's `--` to `-`) makes it exit 1 naming that line, and it
returns to 0 when restored. A gate green on its first run has proven nothing.

**Two measurement errors worth recording**, both the same shape as the bug:
- The first checker ignored that a markdown link in a heading renders to its text, so it
  reported one *correct* link as broken. The true count is **39 across both repos, not 40**.
- The generator that produced this cleanup's new `TODO.md` indexes had the identical
  whitespace-collapsing bug. It was caught before commit only because the checker was written
  first and run against my own output.

## 2026-09-13 — `TODO.md` gets a status index and an archive split; ten checkboxes were lying

`TODO.md` had grown to 625 lines with no navigation: the only way to find live work was to
read it. Two entries also carried an **open** checkbox over text that said the work was done
(`node_modules` caching, build-once/promote for frontends). Both are the repo's
"resolution above, `~~struck~~` original below" convention — the content was right, the
checkbox state was not, so `grep -c '^- \[ \]'` overstated the backlog by 2.

**Decided.** Three changes, applied together:

1. **Checkbox state must match the text.** The two struck originals are now `[x]`. The
   convention of keeping the original below its resolution stays — it is good history — but a
   preserved original is closed, not open. Open count: 31 → **29**.
2. **Fully-closed sections move to [`TODO-ARCHIVE.md`](TODO-ARCHIVE.md)** — the same
   split-by-state-only treatment `DECISIONS.md` already gets, and for the same reason: the log
   stays complete and greppable while the working file stays readable. Two sections, 7 closed
   items, 65 lines out. `TODO.md`: 625 → **560** lines.
3. **A `## Index` at the top**, listing each section with a status (ACTIVE / REFERENCE), an
   anchor link and its open count.

**Rejected: line numbers in the index.** They were the obvious mirror of how the sections were
being referenced, and they rot on the first edit — this file already carried a stale
"see … line 326 below" pointing at a wrapped `DECISIONS.md.` continuation, broken well before
this restructure. Anchor links survive edits. The stale pointer was removed rather than
repaired, since the rule it referenced is stated in `CLAUDE.md` anyway.

**Status is per section, not per item.** A section is ACTIVE unless every item in it is closed
(→ archive), it is waiting on someone outside the repo (BLOCKED), it is deliberately not being
worked (PARKED), or it is reference prose rather than a work list (REFERENCE). Keep the index
current by hand when a section opens or closes; it is one line.

**Verification.** Item conservation was asserted mechanically, not eyeballed: 57 checkbox items
before, 57 after across both files, plus a line-multiset diff proving no prose was dropped. The
diff surfaced exactly one removed line — the stale cross-reference above — which is how the
check earned its keep.

**Not done:** no item was reworded, reprioritised, or closed on judgement. Only state that the
text already asserted was corrected.

## 2026-09-07 — `v2.7.0` is a minor, not a patch: the gate can newly fail a caller that never changed

**Decision.** The alerts parser fix and the actionability gate ship together as **`v2.7.0`**,
a minor bump, even though no `workflow_call` input was added, removed or made required.

**Why not a patch.** Semver here tracks the *input contract*, and by that reading alone this
would be a patch. But the actionability gate makes `validate-alerts` reject policy files it
previously accepted: a consumer pinning the new tag with an unchanged repo can go red. The
audit says none of the 12 live policies will (all already comply — see the entry below), yet
"no caller is affected today" is a measurement, not a guarantee for callers we do not own.
A minor is the signal that a pin bump warrants reading the diff.

**Not re-cut as a patch on `v2.6.x`.** The frozen `v1` alias and the existing `v2.6.2` pins
stay exactly where they are; nothing is republished under a tag consumers already resolved.


## 2026-09-07 — `validate-alerts` enforces actionability: a page must carry triage, and clear

**Context.** Asked to make sure the platform carries no useless — non-actionable — alerts.
The rule already existed as owner practice: an expected 401 was deleted from consumer C as an
alert on 2026-09-06 because a correct rejection is not something anyone acts on (and its
filter counted every `/auth/*` 401 regardless of cause). Nothing encoded it, so it held only
as long as someone remembered it at review time.

**What was audited first, not assumed.** All 12 policy files across the three consumers were
read: consumer B 5, <consumer-repo> 5, auth 2. Every one already carries `documentation.content`
(104–2003 chars) and `alertStrategy.autoClose: 1800s`. So there is no backlog of
non-actionable alerts to clear — the practice is universal, and only the *enforcement* was
missing. That is the ideal shape for a new gate: it ratchets existing behaviour rather than
demanding a migration.

**Decision.** `validate-alerts.yml` gains three rules, alongside the "notifies nobody" rule
they extend:

1. `documentation.content` must be present — otherwise the page is a bare title with no
   impact, no first check and no runbook.
2. …and at least **80 characters**, and not merely a restatement of `displayName`.
3. `alertStrategy.autoClose` must be set — previously only range-checked when present. An
   incident that never clears stays open forever and masks the next occurrence, so the alert
   stops carrying information.

**Where the floor came from.** 80, against a shipped minimum of 104 (consumer B's
`policy-latency-p95`). The bar catches the empty and the one-liner; it does not grade prose,
and it is not a proxy for quality. Deliberately set *below* the fleet minimum so the gate
lands green everywhere — a gate nobody can merge past is a gate someone disables. Raising it
means clearing the backlog first.

**What this deliberately does NOT do.** It cannot decide whether a *condition* deserves to
page. A linter has no way to know that a 401 on an unauthenticated route is expected
behaviour rather than an incident — precisely the judgement behind the
`auth_bearerless_reject` deletion, which none of these rules would have caught. Claiming
otherwise would be worse than the gap, because it would retire the human review that actually
catches this class. `docs/validate-alerts.md` states the limit and carries the two review
questions the gate cannot ask (would the responder act differently at 03:00; can the
condition fire for a healthy state).

**Verification.** Burned in both directions per the testing skill's gate rules. **Must fire:**
no documentation, a one-line documentation, documentation restating the title, and a missing
`autoClose` — each asserted by the message it emits, not merely by a moved exit code.
**Must stay silent:** a fully documented policy, and every pre-existing `validate-alerts` test
(the shared `policy_yaml` fixture now carries documentation, so the whole suite is the
silent half of the burn). The threshold itself is pinned by a boundary pair — 79 chars fails,
81 passes — without which `DOC_MIN_CHARS` could have been zero and every other case would
still have gone green.

**Then verified against reality rather than fixtures.** The lint was extracted as shipped and
run over each consumer's *real* alerts directory: consumer B `checked=5` rc=0, <consumer-repo>
`checked=5` rc=0, auth `checked=2` rc=1 — auth failing only on its two pre-existing gaps (no
channel file, no `notificationChannels`, both already in `TODO.md`) with **zero actionability
failures**. Synthetic fixtures of the right length would have proven nothing about the fleet.

**Also corrected here.** `validate-alerts.yml` claimed in a comment and an error message that
"the apply loop extracts displayName with awk" / "greps for it". That stopped being true with
the same-day fix above; both now describe matching, and cite the entry.

## 2026-09-07 — RCA: `bootstrap-alerts` rejected the JSON policies its own linter had just accepted

**Context.** A peer session handed over consumer C's app-metric SLO alerts: `<consumer-C-project-id>` has
uptime alerting only, and the OTel→GMP metrics `app_http_response` / `app_sql_*` have no
coverage. Investigating what the platform owed that work surfaced a prior question — why
does `auth` not call `bootstrap-alerts` at all? Its `.github/workflows/` has no alerts
caller (only `cleanup-gar-images` and `cleanup-cloud-run-revisions`, both `@v2.6.2`); it
hand-rolled `infra/alerts/apply-alerts.sh` instead, reproducing the skip-if-exists trap
that `force_update` already solves here.

**Symptom.** A caller pointing `policy_glob` at a JSON policy set passes `validate-alerts`
and then fails the apply with `::error::No displayName found in <file>` — naming the one
field that is plainly present and correctly spelled in the file.

**Root cause.** The linter and the applier did not agree on what a policy file *is*.
`validate-alerts.yml` parses with `yaml.safe_load`, which accepts JSON (JSON is a subset of
YAML). `bootstrap-alerts.yml` scraped the name with
`awk '/^displayName:/ { sub(...); print; exit }'` — a **column-0-anchored, YAML-only**
match. Against `  "displayName": "..."` it matches nothing, `$DISPLAY` is empty, and the
step's own empty-check fires with a message that describes the file rather than the parse.
Both the "Ensure notification channel" and "Apply alert policies" steps carried it.

This is a supported path, not a misuse: `policy_glob` and `channel_file` are
caller-settable inputs, gcloud's `--policy-from-file` takes JSON, and JSON is exactly what
`gcloud alpha monitoring policies describe` emits — so exporting a live policy and
committing it is the obvious adoption route.

**Why it wasn't caught.** `bootstrap-alerts.yml` had **zero coverage in
`tests/run_step_tests.py`** — the suite tests `validate-alerts`' lint and both of its
query-execution layers, but never executed a `bootstrap-alerts` step body. actionlint and
shellcheck both pass the awk line; it is valid shell that is wrong at runtime, which is the
precise gap `run_step_tests.py` exists to close (see 2026-09-01). And no in-repo fixture was
JSON, so the format asymmetry had nothing to show up against. Neither repo's CI could see
it either, because the two halves live in different workflows and only the linter half was
ever run against a real policy set.

**Fix.** Both steps now read `displayName` with the **same** `yaml.safe_load` the linter
uses, via a small reader written to a temp file once per step (hoisted out of the policy
loop). PyYAML is preinstalled on the runner image — `validate-alerts.yml` already depends on
that with no pip step, so this adds no install. The error messages now distinguish
*unparseable* / *not a mapping* / *no top-level displayName*, so the next failure names the
actual defect. Defaults are unchanged (`policy-*.yaml`, `email-channel.yaml`): this is a bug
fix, not an input-contract change, and existing YAML callers are untouched.

**Prevention.** `tests/run_step_tests.py` gains 16 checks executing both step bodies as
shipped — the YAML path as a regression guard, the JSON path for the bug, idempotence
(skip-by-`displayName`) and `force_update` on the JSON path, and three negative cases
proving the fix did **not** convert a real error into a pass. Per the anti-vacuity rule the
suite was proven **red first**: run against `git show HEAD:` (the pre-fix body), the JSON
policy case failed with the exact `No displayName found` message above and the JSON channel
case failed too, while the YAML case stayed green — confirming the bug was JSON-only and the
new checks actually bind. The durable lesson is the general one: **when two workflows gate
the same artifact, they must share a parser, not merely a convention** — a linter that is
more permissive than its applier turns a green gate into a false promise.

**Not done here (deliberate).** Writing the consumer C SLO policies themselves is app-repo
work — under the ownership split in the workspace `CLAUDE.md`, app repos own their
resources and `reusable-workflows` owns only the shared ops bodies. The auth-side adoption
steps (add `NOTIFICATION_CHANNEL_PLACEHOLDER` to each policy file, add a thin caller, retire
`apply-alerts.sh`) are documented in `docs/bootstrap-alerts.md` and tracked in `TODO.md`.

## 2026-09-06 — RCA: `v2.6.1` shipped stamping `v2.6.0` — the release stamp is a step, not a property

**Symptom.** At tag `v2.6.1`, **all 26 workflow files** carried `WORKFLOW_VERSION: v2.6.0`.
Reported by a consumer session that noticed it on `cleanup-cloud-run-revisions.yml`; the audit
showed it was every file, not one.

**Root cause.** The stamp is hand-maintained and bumped in a **dedicated release commit**, and
that commit was never made. Every prior release has one — `chore(release): stamp v2.4.1` (#67),
`v2.5.0` (#74), `v2.6.0` (#79); `v2.4.0` folded the bump into its feature PR. `v2.6.1` was tagged
**directly onto the fix commit** `4034d3d` (#83). The tag was cut from a commit that had never
been prepared as a release.

**Why it wasn't caught — IT WAS CAUGHT. The gate fired red and the release was cut anyway.**
Two earlier versions of this entry got this wrong, in opposite directions, and both are retracted:

1. First claim: *"nothing asserts the relationship."* **False.** `ci.yml` triggers on
   `tags: ['v*.*.*']` and its "Check the sweep" step runs
   `python3 scripts/stamp_version.py --check --expect "${{ github.ref_name }}"` whenever
   `github.ref_type == 'tag'`. The tag comparand has existed all along.
2. Second claim: *"a gate exists but is vacuous — it compares two derived values and was green."*
   **Also false**, and it was the more confident claim. On PR events it does compare stamps to doc
   pins; on a **tag push** it compares both against the tag itself.

What actually happened, from the run log: the `v2.6.1` tag push triggered CI run **34029676674**
on 2026-09-06T11:14. Ten jobs passed. The eleventh — *"version stamps and doc pins agree"* —
**failed**, with an error naming both the problem and its remedy:

> `repo is swept to v2.6.0 but the tag being released is v2.6.1. Run`
> `python3 scripts/stamp_version.py v2.6.1` `and merge that before tagging.`

The release was published without reading that run. **The control worked exactly as designed and
was ignored.** The v2.6.2 tag push (run at 12:02) passed the same check, which confirms the gate
is live and correct rather than merely present.

**So the root cause is not a missing control, a fragile mechanism, or a vacuous check.** It is a
release procedure that treats tagging as the last step, when tagging is the step that *starts*
the only verification that can catch this. Every prior release passed because its sweep commit
had already landed — not because anyone checked the tag run.

**Prevention — mostly already built.** Nothing new needs writing: the gate exists, is wired to
tag pushes, and produces an actionable error. What is missing is procedural — **do not publish a
release until the tag-push CI run is green.** Filed in `TODO.md` as a runbook step. A GitHub
ruleset requiring the tag-push check before a release can be published would make it structural
rather than remembered, and that is worth pricing.

**One real gap survives all this.** `docs/PLATFORM.md` carries three pins at **`v1.23.0`** that
neither the sweep nor the check touches — `PIN_RE` requires a literal
`Just-Git-Dev/reusable-workflows/...`, and PLATFORM.md's examples use a `<org>/` placeholder. The
file *is* in the sweep's file set (`docs/*.md`); its pins are invisible to the **regex**. That is
a genuine two-derived-comparands blind spot: the gate proves the pins it can see agree, and says
nothing about coverage. Filed separately.

**A note on how this surfaced, because it is the most useful part.** It came from a consumer
session reading a file for an unrelated reason — while this repo's own CI had already flagged it,
in red, on the tag push, hours earlier. The report understated it (one file, chronic drift);
auditing seven prior tags made it a one-release regression; fixing it revealed the doc-pin half;
and only *then* did checking the tag run reveal that the control had caught it all along.

Three successive claims in this entry were wrong — "provenance only", "nothing asserts it", "the
gate is vacuous" — each stated with more confidence than the evidence supported, and each
corrected only because someone looked one step further. The lesson is not about stamps or gates.
**A red CI run on a tag is not a formality to be read after publishing; it is the release
gate.** And when reconstructing why something was not caught, check whether it *was* caught
before theorising about missing controls — the run log settles in one query what three rounds of
reasoning got wrong.

## 2026-09-06 — GAR cleanup was red on deletions that had succeeded: `del_one` now trusts a readback

**Symptom.** `Cleanup GAR images` failed two consecutive nightly runs on `<consumer-C-org>/project`
(run 33989209302 and its predecessor), reporting `13 deletion(s) failed for unexpected
reasons` and skipping the summary step. All 13 errors read:

```
PERMISSION_DENIED: Permission denied on operation
projects/<consumer-C-project-id>/locations/asia-southeast1/operations/<id> (or it may not exist)
```

**Root cause.** That 403 is not the delete being refused. `gcloud artifacts docker images
delete` is **asynchronous**: it issues the delete, receives an operation id, then polls that
*operation resource* — and the poll can fail after the image is already gone. The 403 is on the
operation, not on the image. `del_one()` matched two known-benign stderrs (`referenced by
parent manifests`, `not found`) and bucketed everything else as `FAIL`, so a post-success
artifact failed the step.

**Proven, not assumed.** All 13 digests were independently confirmed absent —
`gcloud artifacts docker images describe` answers `Image not found` for every one. Verified
twice, from two sides, because the first claim of "all 13" cited only three spot-checks. Two
independent verifications agreeing is the reason this is recorded as fact rather than as a
likely explanation.

**Fix.** On an unrecognised stderr, read the image back with `images describe`; an explicit
not-found counts as a successful delete. This is not a new pattern — it is the rule
"Ensure immutable-tag end-state" already applies to the lock ("trust the readback, not the exit
code"): what matters is the state the registry is actually in.

**Deliberately strict, because the obvious version of this fix is dangerous.** Only an explicit
not-found readback counts. A readback that 403s, times out, or answers anything else stays
`FAIL`. The lazy form — "if describe fails, assume deleted" — would launder every unknown error
into a success, including a genuine permission loss, which is a far worse failure than the
noise it removes. There is a test for exactly that case.

**Counted into `deleted`, and also reported on its own.** Into, because `deleted` is a published
`workflow_call` output documented as "actually deleted", and a readback-confirmed delete is a
real delete — excluding it would make that output silently under-report. Separately, because a
run that only converges via readback is still telling you the operation poll is misbehaving, and
that signal vanishes the moment it reads identically to a clean delete. So `recovered=N` appears
in the log line, a `::warning::` names the count and lists the digests, and the step summary
breaks it out. Loud, but not red.

**Why it was worth fixing rather than tolerating.** Nothing was left unlocked — the immutable-tag
re-enable is a separate `always()` step and did run. The cost was legibility: a job that is red
every night is a job whose red is unreadable, and the next genuine failure would have arrived in
a run list whose last thirty entries were already red.

**Not a pin problem.** `del_one()` is byte-identical on v2.3.1 (what the caller pins) and on
main/v2.6.0 — diffed before writing any code. Bumping the consumer's pin would have changed
nothing, which is worth stating because a stale pin was the first hypothesis.

**Guarded by** `tests/run_step_tests.py` — 16 new checks against a stubbed gcloud that can fail
a delete and answer a describe independently. Confirmed non-vacuous: reverting the workflow while
keeping the tests turns 7 of them red. The negative cases (image still present, readback 403s,
kept-parent, already-gone) pass either way by design — they assert behaviour that must not change.

---

## 2026-09-05 — The pin gate is verified by running it, not by grepping for it

**Context.** Consumer repos carry a `pinned` gate in `workflow-hygiene.yml` that rejects
unpinned third-party actions while exempting first-party
`Just-Git-Dev/reusable-workflows/...@vX.Y.Z` refs, because semver there tracks the input
contract (2026-07-01, ADR-001). Three sessions in one day tried to confirm that exemption had
landed across the fleet by grepping for its *implementation*:

```bash
grep -c "grep -v 'Just-Git-Dev/reusable-workflows/'" <file>
```

Two of the three got `0` and concluded the fix was missing — one filed it as a P1 against four
repos. Both zeroes were measurement errors: one session guessed a filename that does not exist,
the other ran from the wrong directory. `grep -c` returns `0` for "path does not resolve", not
an error, so absence of the file and absence of the fix are indistinguishable in its output.

**Decision.** Ship `scripts/pin_gate_behaviour.sh` and verify the gate behaviourally. It
extracts the `Reject mutable action refs` step's `run:` body from each repo's own
`workflow-hygiene.yml` (`scripts/pin_gate_extract.py`, stdlib only) and executes it against
four inputs: the repo's real tree, a planted `actions/checkout@v4`, a planted first-party
`@v2.6.0`, and a planted `Just-Git-Dev/other-repo@main`. Verdicts come from the gate's own exit
status.

**Why, beyond "the grep was wrong".**

- *A grep for an implementation is not a test of a behaviour.* It reports green for a `grep -v`
  that is present but broken, and red for a correct regex-only implementation. It errs in both
  directions, which is worse than a check that errs in one.
- *The harness must run the repo's gate, not a copy of it.* The first draft pasted the pipeline
  into the test. That draft would have gone green against a repo whose real gate was broken —
  reproducing the exact defect it was written to detect. The file header says never to
  reintroduce a local copy.
- *Under GNU grep, in a container.* Dev laptops here resolve `grep` to ugrep, whose `-P` differs
  from CI's. A host pass is not evidence about CI.
- *The fourth assertion exists to catch a widened exemption.* Assertions 1-3 all still pass if
  someone broadens the exclusion from the `reusable-workflows` path to the whole `Just-Git-Dev`
  org. Only a first-party ref that *must* be rejected distinguishes an exemption from a hole.
- *Vacuity is reported, not silently banked.* "The gate accepts the real tree" proves nothing in
  a repo with zero first-party callers — 7 of the 14 audited. Those print `VACUOUS` and name the
  assertion actually carrying their coverage.
- *`--self-test` mutates a known-good gate three ways* (exemption deleted, exemption widened to
  the org, matcher neutered) and requires the harness to go red on each, alongside an unmutated
  control that must stay green. A checker whose red path nobody has watched fire is not evidence.

**Not wired to CI, deliberately.** Its subjects are sibling consumer repos absent from this
repo's checkout, so a CI job here would find nothing to test and go green — the inert-gate
failure the script exists to catch. It is an operator tool: run it by hand when the gate changes
or when a repo's copy is in doubt.

**Result.** 14 repos across consumer C, consumer A and consumer B: all four assertions pass in every one, and
the P1 was withdrawn. The alleged bug was never real; had it been, the `no-exemption` mutant in
the self-test shows exactly the output it would have produced.

**Two defects found by running the harness rather than reading it.** It reused a single staging
path, so two back-to-back runs raced Docker Desktop's file sharing and the second saw an empty
mount — it now stages per-PID. And an empty mount iterated the literal glob and printed a `FAIL`
attributed to a repo it had never read; it now exits 2. A harness that can return a verdict
about a tree it did not read is worse than one that crashes.
## 2026-09-05 — The `testing` skill becomes source of truth; TESTING-STANDARD.md follows it

**What.** `docs/TESTING-STANDARD.md` now declares the `testing` skill as source of truth and
positions itself as that skill's umbrella-repo application. Seven rules derived from auditing
Consumer C, consumer A and consumer B were written into the skill; this document gained a pointer on each
principle the skill now owns (P1, P2, P3, P5, P6, P7, P9), one new failure mode (§1.7), one new
principle (11), a sixth layer in the layer cake, three scorecard blocks and seven anti-pattern
rows. README's "ten principles" was corrected to eleven.

**Why one of them had to win.** The two documents had converged independently on the same rules
— this file's Principle 1 is the skill's §9, Principle 7 is its §14 — and were beginning to
diverge on others: Principle 2's SUT-span rule was strictly sharper than the skill's "E2E lives
in the umbrella", while the skill had material (the skip taxonomy, guard self-tests, the
test-result cache) this file lacked. Two documents drifting on one subject is the failure both
of them warn about. The skill is the one loaded into every session on every project, so it is
the one that must be right; a document that only some repos read cannot be the authority.

**Why this document still exists.** The skill is project-agnostic. The failure modes here —
a gate that spans repos it does not contain, a cross-repo checkout credential, a guard that is
inert in CI because nothing checks out the sibling — only appear at a repository boundary, and
that is what this file is for. Where a principle is the skill's rule wearing a cross-repo hat it
now says so and cites the section, rather than restating it in words that will drift.

**What the audit actually found**, for the record, since it is what these edits are made of:
- `<consumer-C-org>/gateway`'s `await_ci` exits 0 when no CI run exists for the tagged SHA, which is the
  shape that let the core service promote a red CI to prod in v0.106.0. **It is not an unported fix**,
  which is what a first pass here recorded and what this bullet said until the claim was
  checked: `gateway/.github/workflows/deploy.yml:173-186` carries a dated (2026-08-31) note saying
  the asymmetry with the core service is deliberate and must not be "made consistent" without
  re-checking why — the core service needs its walk-back because `core/tests.yml` has
  `paths-ignore`, while `gateway/ci.yml` has none and triggers on `branches: ['**']`, so the branch
  is unreachable there. It is a real §1.7 hazard for a different reason: the fact that makes it
  safe lives in a different file in a different repo, so adding a `paths-ignore` to `gateway/ci.yml`
  reopens the v0.106.0 hole silently. Rationale: root `DECISIONS.md` 2026-08-31.
- `<consumer-B-repo>/api/scripts/check-request-struct-coverage.sh` resolves `../ui/e2e` and exits 0 when
  it is absent. No CI job checks out `ui`, so it has never run there — while ADR-033 and
  `ui/e2e/README.md` both describe it as a CI gate. That is §1.7, and it is why §1.7 is here.
- 1 of 15 consumer B guards has a `--self-test`. The unburned ones include the ADR-047
  cross-tenant backstop, whose failure mode is a regex that silently matches nothing.
- 193 skips across the three projects, concentrated on tests named as *proofs*, and the worst
  shape is a skip guarded by the test's own two-subject precondition.

**Not changed.** Principles 4, 8 and 10 are umbrella-specific and have no skill counterpart;
they stand as written. Nothing in the skill was weakened to accommodate this file.

## 2026-09-01 — RCA: testing the MQL layer found two bugs in it — a missing query list read as "zero, all fine", and a GNU-only word boundary

Mirroring the new PromQL tests onto the MQL execution layer (the follow-up opened earlier the
same day) was expected to be mechanical. It found two live defects instead — which is the
argument for having written them, and a reminder that the untested half of a pair is untested
regardless of how closely it resembles the tested half.

**Symptom** — neither had reached a user. Both were found by the first tests ever pointed at
this step:
1. With `mql_queries.txt` absent, the step printed `All 0 MQL query/queries validated.` and
   exited **0**.
2. The `| condition` strip silently did nothing under any non-GNU `sed`, so the alerting-only
   clause would be POSTed to `timeSeries.query`, which rejects it — every MQL policy failing
   validation for a reason that is not the policy's fault.

**Root cause**
1. `done < "$TMPD/mql_queries.txt"` was assumed to abort the step when the file is missing. It
   does not: under `set -e` the failed redirect kills the loop, not the script, and execution
   continues to the success print with `COUNT=0`. The PromQL layer, written hours earlier, had
   an explicit guard for exactly this — the assumption was never carried back to the older step.
2. `sed -E '…condition\b…'`. `\b` is a **GNU extension**, not POSIX ERE. GitHub's ubuntu
   runners ship GNU sed, so the pattern works in production and the defect is invisible there.
   Any other sed treats it as a literal `b`, the line never matches, and the strip becomes a
   no-op with no error.

**Why it wasn't caught** — `validate-alerts` had **zero** tests until today. It could not have
them: every step wrote to hardcoded `/tmp` paths that `tests/run_step_tests.py` cannot isolate.
So the repo's own validation workflow was the one workflow whose bodies had never been executed
by anything but a live run. Both bugs are also the sort CI structurally cannot see — #1 needs a
state (no query list) that only arises if the lint didn't run, and #2 is invisible on the exact
platform CI uses.

**Fix**
1. The MQL step now checks for the query list explicitly and exits 1 if it is absent, matching
   the PromQL layer: an empty list is the normal no-MQL-policies case; a *missing* one means the
   lint did not run, and "could not check" is never "checked and fine."
2. The word boundary is spelled out as `condition([[:space:]]|$)` — POSIX ERE, identical
   behaviour on GNU and BSD sed. Verified both ways.

Both fixes address the root cause rather than the symptom: the guard makes the failure mode
impossible to reach silently, and the portable pattern removes the platform dependency instead
of documenting it.

**Prevention** — 23 further step-body tests, so both execution layers now hold the same
contract under test: valid query passes and is counted; the query travels in the right shape
(JSON body for MQL, url-encoded form for PromQL) to the right endpoint; `| condition` is
stripped but the pipeline survives; empty list passes with a zero count; missing list fails
with none; `400` fails and surfaces the API's message; `403` exits and writes no count; an
unexpected status is a failure; every query runs, and one bad one among many fails the step.
Each of four mutations — removing the guard, reverting `\b`, downgrading `403` to a warning,
treating `400` as a pass — was confirmed to fail them. The wider lesson is already in
`TODO.md`: **"clean locally" and "clean in CI" are different claims**, and this is the second
instance this week (shellcheck 0.11.0 disagreeing with the runner's was the first).


## 2026-09-01 — `validate-alerts` executed MQL only: PromQL passed a lint and was never run

**The gap.** Layer 2 ran `projects.timeSeries.query` for `conditionMonitoringQueryLanguage`
and nothing else. `conditionPrometheusQueryLanguage` was in the accepted-kinds set, so it
cleared the offline structural lint and then fell through the execution branch untouched — a
PromQL policy earned a green tick from a workflow whose entire reason for existing is that a
lint cannot catch a semantically invalid query. That is THE PATTERN this repo keeps hitting: a
clean report over a surface nothing actually read.

**Why now, ahead of any caller.** No policy in the fleet uses PromQL today, so this fixes
nothing currently broken. It is deliberately pre-emptive: metrics ingested through Managed
Prometheus/OTel land as `prometheus.googleapis.com/<name>/<kind>` and are queried in PromQL, so
every application-level alert policy the fleet is about to grow takes this path (see
`infra-provisioning/DECISIONS.md` 2026-09-01). Landing the gate first means the first such
policy cannot merge lint-only. Fixing it after would mean trusting whatever had already shipped.

**What it does.** `conditionPrometheusQueryLanguage` queries are collected by the lint
alongside the MQL ones and POSTed to the Prometheus-compatible read endpoint,
`v1/projects/<p>/location/global/prometheus/api/v1/query`. New `promql_checked` output
mirroring `mql_checked`, plus `promql_found` in the summary. No new inputs, no new IAM:
`monitoring.timeSeries.list` covers both read paths, so an existing caller gains the check with
no change at all.

Two rules the new layer holds that are worth stating, because both are ways a validator lies:

- **A 2xx is not consent.** The Prometheus API can answer `200` carrying
  `{"status":"error", …}`. Reading only the HTTP code — the obvious implementation, and what
  the MQL layer can get away with because `timeSeries.query` does not do this — would pass a
  rejected query. The step parses the envelope.
- **"Could not check" is never "checked and fine."** `401`/`403` exits the step and writes *no*
  `promql_checked` at all, rather than reporting `0` validated queries as a pass. Same rule as
  the MQL layer, restated because it is the one that decays first.

**Testability was a design constraint, not an afterthought.** The step bodies wrote to
hardcoded `/tmp` paths, which `tests/run_step_tests.py` cannot isolate — which is why
`validate-alerts` had **zero** tests despite being the repo's validation workflow. All three
steps now resolve their scratch paths through `${RUNNER_TEMP:-/tmp}` (the idiom
`deploy-cloudflare-pages` already uses). That seam is what makes the 21 new step-body tests
possible; they execute the shipped bodies verbatim, and three mutations — deleting the
envelope check, downgrading `403` to a warning, dropping the lint's query collection — were
each confirmed to fail them.

**Not done here:** no version bump. `scripts/stamp_version.py --check` asserts the tree agrees
with *itself*, so the stamp moves at release-sweep time, not in this PR. The additive output
makes the next release a minor.


## 2026-08-25 — A testing standard ships as docs, before it ships as a reusable workflow

`docs/TESTING-STANDARD.md` is the first document here that is not about a workflow in
this repo. It describes the **umbrella-repo testing pattern**: how a repository gates
code it does not contain, the six mechanisms by which a CI gate ends up green without
ever having run, and ten principles plus an adoption scorecard derived from fixing them.

Two decisions are embedded in shipping it this way.

**It goes in `reusable-workflows`, not in an app repo or the private access repo.** The
audit that produced it covered three platforms; a document filed in one of them is
invisible to the other two. This repo is already the fleet's public, shared-ops surface
and the only one every platform reads. It is also the repo whose `ci-go`/`ci-node`
bodies the standard tells callers to adopt — the guidance and the mechanism now sit
together. The document is deliberately **project-agnostic**: no org, repo, service or
hostname appears in it, so it can be published as-is or dropped into a template repo by
someone outside this fleet. The three per-project remediation briefs live separately, in
`infra-provisioning/projects/<key>/TESTING-HANDOFF.md`.

**It is documentation, not a workflow — for now, and on purpose.** The obvious next step
is an `e2e-compose.yml` reusable: sibling checkout by ref, mandatory credential presence
check, ref echo, `compose run --rm --build`, artifact upload on failure, teardown on
always. That would collapse several hundred lines of near-duplicate YAML across two
umbrella repos. It is not being written yet, because the two existing implementations
still disagree on the shape of the thing being abstracted — one drives four compose tiers
inline from workflow YAML, the other drives a single shared `stack.sh` through a shim. An
input contract frozen across that disagreement would encode the disagreement. The
standard's §3.3 verb contract (`up · down · seed · reset-data · test · logs`) is the
convergence target; once both umbrellas call a driver rather than compose directly, the
reusable has one shape to serve and can be cut against a real second caller instead of a
hypothesis. Same rule as everywhere else here: everything in this repo is a
`workflow_call` input, and a body written for one caller is not yet reusable.

---

## 2026-08-24 — `cloud-run-update`: empty means "do not touch", and it never deploys an image

**Decision.** New reusable applying configuration to an existing Cloud Run service — runtime
identity, sizing, scaling, env vars, mounted secrets, probes — with a health gate. It is the
last of the four convergence reusables built today.

**It never deploys an image.** `deploy-cloud-run` and `promote-image` own which revision runs;
this owns how that revision is configured. Splitting them is what makes a config change
reviewable without a rebuild, and keeps rollback a pure image operation.

**The central property: an unset input produces no flag.** `gcloud run services update` leaves
any flag it is not given untouched, and this workflow preserves that rather than substituting
its own defaults. The alternative — always sending every flag — has a specific, quiet failure
mode: a caller bumping `max_instances` also resets memory, concurrency and probes to whatever
this file happens to say. A step test asserts a bare run sends nothing but the service, project
and region.

`cpu_boost` is therefore a **string** (`'true'`/`'false'`/`''`), not a boolean: a boolean
cannot express "leave it alone", and Cloud Run's boost setting is exactly the kind of thing a
caller updating scaling has no opinion about.

**The env-var delimiter is chosen at runtime, not hardcoded.** gcloud's `^delim^k=v delim k=v`
form exists because values contain commas. The <consumer-C-org> caller this replaces hardcoded `@` —
fine for its values, and a silent corruption for anyone whose values contain an email address.
The workflow picks the first of `@ # % | ~ ! +` absent from every value, and **fails loudly**
if all of them occur. Guessing would produce environment variables nobody declared, which is
worse than a failed run.

**`extra_args` is a deliberate escape hatch, one flag per line.** Cloud Run has far more flags
than deserve typed inputs, and a reusable that must be released every time someone needs
`--set-cloudsql-instances` is a bottleneck. One flag per line (rather than a single string)
keeps a value containing spaces intact instead of word-splitting it.

**The health gate generalises <consumer-C-org>'s `sql.status` check.** Its caller asserts
`.data.sql.status == "UP"` because GoFr lazy-connects to Postgres: a bad DSN passes the startup
probe and fails on the first query — the May 2026 v2-DSN incident. `health_jq` +
`health_expect` express that for any service: apply a jq filter to the health body and require
a value. A status-code check alone cannot catch an endpoint that returns 200 while reporting a
dependency as down.

**Built with no caller to adopt it.** Every caller is in <consumer-C-org>, which is frozen on a billing
issue, so this ships with green CI and step tests but **no runtime signal** — nothing has run
it against a real service. That is a deliberate, user-approved trade (build now, adopt later),
and worth remembering when the first real run happens: treat it as unproven in execution, the
same way `resource_roles.secrets` was until an apply actually exercised it.

---

## 2026-08-24 — `bootstrap-cf-dns`: the full-ruleset PUT was deleting another workflow's Origin Rules

**Decision.** New reusable for zone-level Cloudflare state — DNS records plus Origin Rules —
collapsing `<consumer-B-org>/project`'s `bootstrap-cf-dns.yml` and `bootstrap-cf-origin-rules.yml`
and `<consumer-A-org>/project`'s `bootstrap-cf-dns.yml`. Records and rules are JSON-array inputs,
because `workflow_call` inputs cannot be objects and a per-record input set would cap the
number of records a caller may declare.

**The finding, from reading the two callers side by side.** `bootstrap-cf-origin-rules.yml`
does a **full-ruleset PUT**: "replaces the entire origin ruleset each run with the canonical
set of rules defined here". `bootstrap-cf-service-proxy.sh` *splices* a per-hostname rule
into that same ruleset. Both target `<consumer-B-domain>`. A zone has exactly one entrypoint ruleset
per phase, so **running the origin-rules workflow deletes the service workflow's rule**, with
no error and no output saying so — the hostname simply stops reaching its origin.

We have not confirmed this has happened on the live zone (that needs a Cloudflare token we do
not hold here); the collision is read off the two implementations, which is enough to design
against.

So the new workflow edits **by expression**: declared rules are upserted, undeclared rules are
preserved with their server-assigned fields stripped. That is what lets it and
`bootstrap-cf-service` share a zone. `prune_unmanaged_origin_rules: true` restores the old
declarative behaviour for a zone with a single owner, and logs a warning naming every rule it
drops — the old behaviour was not wrong, it was just silent.

**TXT records are matched on content, not just name.** consumer A's caller already did this and
Consumer B's did not, and consumer A's is right: several TXT records legitimately share a name (SPF,
DMARC, one token per verifying vendor). Matching on name+type alone updates whichever the API
returns first, which can be another vendor's token. Generalising the stricter rule costs
nothing and removes a way to silently break someone else's domain verification.

**`replaces` rather than a global "clean up conflicting types" switch.** consumer B's caller
deletes a stale `AAAA` before writing a `CNAME` at the same name — how a hostname moves off a
worker route. Expressed per record, the destructive act is visible next to the record that
needs it; a zone-wide boolean would apply it to records that never asked.

**Everything is validated before the first write.** A run that creates three records and dies
on a malformed fourth leaves the zone in a state nobody declared, and re-running does not
obviously fix it. Validation names the offending index.

**A jq scoping bug the step tests caught.** The preserve filter was
`select(([$d[].expression] | index(.expression)) == null)` — inside the pipeline `.` is the
array just built, so `.expression` indexes an array with a string and jq aborts. Fixed by
binding first: `select(.expression as $e | ([$d[].expression] | index($e)) == null)`.
actionlint and shellcheck both pass on the broken version: neither looks inside a jq program.
This is the second time in this session that a defect invisible to the linters was found only
by executing the shipped step body.

**Not done:** no caller is migrated; the three inline workflows stay until their own repos'
PRs. Whether consumer B's live zone currently has a missing Origin Rule is worth checking with a
token when someone has one.

---

## 2026-08-24 — `bootstrap-cf-service`: two routes to one hostname, and the origin host stops being hand-copied

**Decision.** New reusable, absorbing `<consumer-B-org>/project`'s `infra/cloudflare/bootstrap-cf-service-dns-only.sh`
(192 lines) and `bootstrap-cf-service-proxy.sh` (226 lines) together with the two thin
workflows that wrapped them. One workflow, `mode: dns-only | proxied`.

**Why one workflow with a mode, when `AGENTS.md` forbids a `target:` switch.** The rule is
one reusable per *target type*, and both modes have the same target: a public hostname for
one Cloud Run service. They differ in the route taken to it — Google-terminated TLS behind a
domain mapping, versus Cloudflare-terminated TLS behind a proxied CNAME and a Host-override
Origin Rule — and that choice is forced by the zone's Cloudflare plan, not by what the caller
is trying to achieve. A caller on Free and a caller on Pro want the identical outcome. Two
workflows would make every caller learn which of two names matches their billing tier.

This is also why `bootstrap-cf` did **not** become one workflow: its other callers manage
zone-level DNS records and Origin Rules, which are a genuinely different target. That split
is `bootstrap-cf-dns`.

**The origin host is now resolved, not pasted.** `bootstrap-cf-service-proxy.sh` required the
operator to supply `CLOUD_RUN_URL` — the `*.run.app` host — by hand on every dispatch, and
the caller workflow had no GCP credentials at all. That value changes when a service is
recreated, and a stale one points the Origin Rule at a dead origin with **nothing failing**
until traffic does. The workflow now reads it from the live service and strips the scheme.
`cloud_run_url` survives as an input purely for the no-GCP-access case, documented as the
hazard it is.

Because that is the *only* reason a proxied run needs GCP, WIF is optional: `mode: proxied`
plus an explicit `cloud_run_url` runs no auth step. `dns-only` always needs it — the domain
mapping *is* the route.

**Two things deliberately warn instead of failing.**

- *Certificate wait.* Google issues the managed cert once it observes the CNAME — minutes to
  half an hour on a first provision. On timeout the mapping and the DNS record are already
  correct, so failing would make a green run mean "Google was quick today" rather than "the
  hostname is configured".
- *Zone SSL mode.* It is zone-wide. A per-service workflow that flipped it would change every
  other hostname on the zone as a side effect. Below Full it breaks validation to the
  `*.run.app` origin and leaves a man-in-the-middle gap — worth reporting loudly, not worth
  fixing from here.

**The Origin Rule splice is the dangerous part, so it is the most tested.** A zone has exactly
one entrypoint ruleset per phase and it is written *whole*: a read-modify-write that forgets
someone else's rule deletes it silently, zone-wide. Step tests assert that an unrelated
hostname's rule survives, that server-assigned fields (`id`, `version`, `last_updated`, `ref`
— Cloudflare 400s if echoed back) are stripped from kept rules, that a re-run refreshes our
rule in place rather than stacking a duplicate, and that a missing entrypoint is created
rather than PUT to.

**Concurrency is per hostname, not per service or per zone.** Per zone would serialise
unrelated hostnames; per service would let two runs for one hostname race on both the DNS
record and the entrypoint ruleset. `cancel-in-progress` is off for the same reason as
`deploy-cloudflare-worker`.

**Not done:** the two callers are not migrated, and the two shell scripts are not deleted
from `<consumer-B-org>/project`. Both happen in that repo's own PR, after this is tagged.

---

## 2026-08-24 — `deploy-cloudflare-worker`: wrangler owns the worker's config, this workflow owns everything around the deploy

**Decision.** New reusable, collapsing `<consumer-B-org>/api`'s two inline worker deploys
(`deploy-api-proxy-worker.yml`, `deploy-files-worker.yml`). It takes a `worker_directory` and
runs `wrangler deploy`; it takes **no** input for routes, bindings, vars or the worker name.

**Why not model the worker's config.** Those all live in `wrangler.toml`, and wrangler applies
them on every deploy whether or not this workflow has an opinion. Adding inputs for them would
produce two sources of truth where only one is load-bearing: the workflow's copy would be
advisory, the file's copy would be real, and the two would drift without anything failing. The
same argument the `AGENTS.md` "one reusable per target type" rule makes about `target:`
switches applies to configuration the tool already owns.

So the boundary is: **wrangler owns what the worker IS, this workflow owns whether/when/from
what it ships** — ref selection, the change-skip, install, the test gate, dry-run, and the
smoke check.

**wrangler is deliberately not installed.** `npx` resolves it from the worker directory's own
lockfile, so the deploying version is one that was committed and that Dependabot updates.
Installing a floating `wrangler@latest` would mean two identical runs could deploy through
different tooling. `wrangler_version` exists only for a worker with no wrangler dependency.

**`watch_paths` — and why the checkout is unconditionally deep.** Both callers hand-rolled a
"skip if unchanged since the previous tag" gate, because a caller wired to `v*.*.*` runs on
every release tag including the many that touch nothing it cares about. Generalising it here
also delivers the `watch_paths` change-skip that TODO.md had filed as a post-migration
follow-up. `fetch-depth: 0` is unconditional rather than keyed off `watch_paths`: a shallow
clone contains no previous tag, so a conditional depth would make the skip silently wrong for
exactly the callers who enabled it — every run would look like a first release and deploy.

**`node_version` defaults to `22`, not to current LTS `24`.** Both production workers pin 22.
A reusable whose adoption also moves the runtime a worker is built on is asking callers to
change two variables in one PR, and to debug the result if it breaks. The default matches
what runs today; moving to 24 is a separate, deliberate one-line change.

**Concurrency is not `cancel-in-progress`.** Unlike a Pages build, cancelling wrangler
mid-upload can leave the worker live against a half-applied set of bindings. A queued deploy
costs a minute.

**Two portability defects were found by writing the step tests, not by CI:**

1. The change-skip step used `mapfile`, which is bash 4+. macOS ships bash 3.2, so
   `run_step_tests.py` — which executes the *shipped* body — could not run on a developer's
   laptop at all. GitHub runners have bash 5, so CI would have stayed green and the gap would
   have surfaced only as "the tests don't work on my machine". Replaced with a `while read`
   loop.
2. `run_step_tests.py`'s new git helper failed for anyone with `tag.annotate=true` set
   globally (`fatal: no tag message?` from a plain `git tag`). Tests must not depend on
   ambient developer config, so the helper now passes `-c tag.annotate=false -c
   tag.gpgSign=false -c commit.gpgSign=false`.

The deploy step's flag assembly was also rewritten from `[ -n "$X" ] && args+=(…)` to explicit
`if` blocks. The AND-list form is correct where it sits, but it exits non-zero when the test
fails, so it fails the step the moment anyone appends nothing after it — the same shape as the
Summary-step AND-list bug that `run_step_tests.py` was built for.

**Not done:** the two callers are not migrated. Callers move one repo at a time, in their own
PRs, after this is tagged.

---

## 2026-08-24 — RCA: the sweep demanded a project-wide role to check a typo, and collapsed multi-secret lists

Found while adopting `cleanup-secret-versions` on consumer B and <consumer-A-org> — the first callers
it has ever had. It shipped in v2.3.0 on 2026-08-16 and nobody had run it, so both defects
were latent in a workflow that CI called green.

**Symptom.** Two, in the one step (`Collect target secrets`):

1. The step opened with an unconditional `gcloud secrets list --project=…`. Under
   `set -euo pipefail` a caller without **project-level** `secretmanager.secrets.list` dies
   there, before the sweep starts — even when it named exactly the secrets it holds
   resource-scoped grants on. The workflow's own IAM contract never mentioned that
   permission, so the failure would arrive as a `PERMISSION_DENIED` for a role the docs
   said was not needed.
2. `secrets_list: app-secrets,api-env` collapsed into the single bogus name
   `app-secretsapi-env`. `tr ',' '\n' | tr -d '[:space:]'` splits on the comma and then
   deletes **every** whitespace character — including the newlines the split just made.
   `[:space:]` was the wrong class; `[:blank:]` (space + tab) is the one that strips
   ` a, b ` without rejoining the lines. Single-secret callers — every real one, since
   both target projects hold exactly one secret — never saw it.

**Root cause.** Both come from validating by *enumeration* instead of by *identity*. The
step proved a name existed by listing the project and diffing with `comm`, which needs a
project-wide read, needs the names in a sorted file, and made the newline handling
load-bearing in a way nothing tested. Bug 2 was masked by bug 1's own error path: the
collapsed name failed the `comm` check and aborted with "names secrets that do not exist",
which reads like a caller typo rather than a workflow defect.

**Why it wasn't caught.** No caller. The 16 plan fixtures cover the sweep's dangerous half —
the keep-set, the quarantine clock, the `latest` invariant — and `run_step_tests.py` covers
other workflows' bash bodies, but nothing executed *this* step. Reviewing bash for a
character-class bug is exactly what review is worst at. And a zero-caller workflow gets no
runtime signal at all: CI proved the YAML parsed and the plan logic was right, which is not
the same as proving the thing can run.

**Fix.** Validate each named secret with `gcloud secrets describe`, which needs
`secretmanager.secrets.get` **on that secret** — a permission a resource-scoped caller
already holds. `secrets list` now runs only on the `secrets_list: ''` path, which is the one
that genuinely must enumerate (and already warns about its blast radius). `[:space:]` →
`[:blank:]`. The error message covers denied as well as absent, because `describe` cannot
distinguish them and both mean stop.

**Why this matters beyond one workflow.** The fleet moved to resource-scoped IAM in
ADR-005 precisely so an ops identity is not handed project-wide roles. A reusable that
demands a project-level role to check a typo quietly undoes that — the caller either grants
too much or cannot adopt the workflow. Reusables should ask for the narrowest scope their
work actually needs, and say so in permissions rather than role names.

**Prevention.** Five checks in `run_step_tests.py` execute the shipped step body against a
stubbed `gcloud` whose `secrets list` **fails** with `PERMISSION_DENIED`: named secrets
still resolve; a multi-secret list resolves to N distinct names; a typo still aborts and is
named; and the empty-list path still enumerates and still warns. The IAM contract in the
workflow header and in `docs/cleanup-secret-versions.md` is now stated as permissions, with
the resource-scope note and the one project-level exception spelled out.

## 2026-08-21 — `setup-buildx-action` 4.3.0 merged without a release: a tag is a fleet event, a patch bump is not

**Change.** Dependabot PR #63 bumped `docker/setup-buildx-action` 4.2.0 → 4.3.0 (SHA and trailing
version comment together, as the pin convention requires) in `deploy-cloud-run.yml`,
`deploy-cluster-keyed.yml` and `deploy-gke-service.yml`. All ten required checks green; merged as
`cb012a2`, main CI success.

**The decision was not the merge — it was the non-release.** These are workflow *bodies*, and a
consumer pinned at `@v2.4.0` runs the workflow as it existed at that tag. So the bump reaches
nobody until a new release is cut. The obvious move was `v2.4.1`; we deliberately did not.

- **Nothing consumer-visible changed.** The input contract is untouched, and semver here tracks the
  input contract. A patch action bump inside a `run:`-less setup step changes no behaviour a caller
  can observe.
- **It would have instantly staled two repos that were repinned hours earlier.**
  `<consumer-B-org>/project` and `<consumer-A-org>/project` moved to `@v2.4.0` the same day. Cutting `v2.4.1`
  makes both out-of-date immediately, for no gain.
- **The release ceremony is disproportionate.** Cutting one is four steps — stamp sweep PR
  (`scripts/stamp_version.py`) → merge → tag → `gh release create` — plus a repin PR per caller
  afterwards. Paying that per Dependabot bump means the fleet spends more time repinning than the
  bumps are worth.

**So: Dependabot bumps ride to the next functional release rather than driving one.** The bump sits
on `main` and ships with whatever lands next. The risk this accepts is the one worth naming — an
*urgent* action bump (a CVE in a pinned action) must NOT inherit this rule; that one cuts a patch
release immediately, because "it's on main" is not a fix for anybody still pinned.

## 2026-08-21 — v2.4.0: `buildcache` leaves the default keep-set — a moving tag the default policy forbids

**The incoherence.** `keep_tags` defaulted to `latest,buildcache` while
`immutable_tags_policy` defaults to `enforce`. `buildcache` is only meaningful for a BuildKit
**registry** cache (`cache-to: type=registry,ref=…:buildcache`), which is a **moving** tag —
every build overwrites it. Immutable tags permit *creating* a tag but never *moving* one, so on
an enforcing repository the first `cache-to` push succeeds and every later one fails: the cache
freezes at its first push and silently stops helping. Nothing errors; builds just quietly stop
getting cache hits. The default keep-set was protecting a tag that, under the default policy,
could not usefully exist.

**Half the original TODO was already answered.** It also flagged `latest` as a moving tag in the
same default. That was resolved on 2026-08-13 by `cleanup_latest_tag`: **`keep_tags` protects
the DIGEST during the sweep; `cleanup_latest_tag` removes the stranded POINTER after it.**
Different objects, hence no conflict — dropping `latest` from `keep_tags` would let the sweep
delete the digest, and under build-once/promote a released digest also carries `:<sha>` and
`vX.Y.Z`, so that would take a release with it. Only `buildcache` was ever open.

**The fleet decided it, and the scan method is worth recording.** `gh search code` returns
**empty** for these private repos — two control searches for strings that certainly exist came
back with nothing, so "no results" there is not evidence of absence. Scanned instead by fetching
every workflow file through the git-trees + contents APIs: **19 active repos, 91 workflow files.
Zero registry build caches.** Every cache in the fleet is `type=gha` (<consumer-B-org>/api,
<consumer-A-org>/api, <consumer-C-org>/gateway, <consumer-C-org>/project) — GitHub's Actions cache, which never creates a
tagged image in Artifact Registry. The only `buildcache` string anywhere is a comment. Of the
three `cleanup-gar-images` callers, two run `enforce` (<consumer-A-org>, <consumer-C-org>), one `preserve`
(consumer B), and **none overrides `keep_tags`**.

**Decision: opt-in, not default.** `keep_tags` now defaults to `latest`. A registry cache and
`immutable_tags_policy: enforce` are mutually exclusive, so choosing the cache means choosing
`preserve`/`unlock` — and making `buildcache` opt-in puts that decision with the caller who
actually runs one, at the moment they run it. Live impact is nil: no such tag exists in the
fleet and all three callers pin `@v2.3.1`, so nothing changes for them until they repin.

*Rejected: leave the default and only fix the docs.* Cheapest, and the keep genuinely costs
nothing at runtime — shielding a tag that isn't there is harmless. But it leaves two defaults
telling a new caller opposite stories about whether moving tags are part of the model, and the
docs are the wrong place to resolve a contradiction the inputs themselves state.

**A warning, because the docs are not where people are looking.** Setting `keep_tags` to include
`buildcache` under `enforce` is still legal — it is the caller's call — but the resolver now
warns at run time, mirroring how the workflow already warns about a missing update permission. It
never fails. The check normalises whitespace before matching, because the plan step's `csv()`
strips it and `latest, buildcache` is a valid keep-set — without that, the check would silently
miss the exact spaced form it exists to catch. Eight step-body assertions cover it, including
that `mybuildcache`, `buildcache-old` and `buildcaches` do **not** trip it.

**Rode along:** `SERVICE_ACCOUNT` was interpolated by two immutability warnings but never set on
their step, so both always printed the generic "the deploy service account" fallback — defeating
the point of a message whose whole job is naming the identity an operator must grant a role to.
Same file, same feature area, so it ships here rather than accruing another release.

## 2026-08-21 — Three workflows shipped undocumented; a generator cannot catch absence from a hand-maintained list

Found in an org-wide cleanup review of the four `Just-Git-Dev` repos.

**`bootstrap-dashboards`, `cleanup-cloud-run-revisions` and `validate-alerts` had no
`docs/<name>.md` page and no README row.** The only way to discover them was to list
`.github/workflows/`. The README meanwhile asserts, in prose, "Each workflow has a
`docs/<name>.md` page with its full input/secret contract" — so the docs were not merely
incomplete, they contained a false claim about their own completeness.

**Why nine CI jobs missed it.** Every existing gate checks the *content* of something
already tracked. `gen_catalog.py --check` regenerates `catalog.json` **from** the workflow
files, so all three appeared there and looked perfectly healthy — a generator sees what
exists, never what is missing from a list maintained by hand. `doc-examples` lints the
examples that are present. `version-sweep` checks the pins that are present. Absence from a
hand-maintained list is structurally invisible to all of them, so it needed its own gate:
`scripts/check_docs_coverage.py`, wired in as `every workflow is documented`. It checks both
directions — a workflow with no docs page or README link, and a docs page whose workflow was
deleted or renamed. Confirmed red on the pre-fix tree before being wired in; a gate never
observed failing is not yet a gate.

The three pages are written from each workflow's own header comments, which were good — the
rationale existed, it just lived where only someone already reading the YAML would find it.
Two things worth having in the README rather than a file header: `cleanup-cloud-run-revisions`
must be scheduled **before** `cleanup-gar-images` (an idle revision costs no compute but pins
a GAR digest, so the GAR sweep cannot reclaim it), and `validate-alerts` exists because the
Monitoring API has **no** `validateOnly` mode — `alertPolicies.create` takes exactly one
parameter, so actually creating the policy is the only server-side check, and the workflow
substitutes an offline structural lint plus real MQL execution for it.

**Eight workflows had a bare filename as their `name:`** (`ci-go`, `deploy-cloud-run`,
`promote-image`, …), so `catalog.json` — the file a consuming repo's agent reads instead of
~7,500 lines of YAML — mixed filenames with prose titles, and those eight rendered as a bare
slug in every caller's Actions UI. All eight now carry a `… (reusable)` title matching the
other fourteen; `catalog.json` regenerated.

## 2026-08-20 — Three writers of one secret blob held three different locks (bug fix)

Released as **v2.3.1**. `sync-bundle-key`, `rotate-signing-keypair` and
`rotate-worker-signing-secret` now declare a byte-identical
`concurrency.group: bundle-write-${{ inputs.gcp_project }}-${{ inputs.bundle_secret }}`,
replacing `secrets-rotation-…`, `keypair-rotation-…` and
`signing-rotation-…-${{ inputs.bundle_key }}`.

**Symptom.** None observed — this was found by reading, not by an incident. Two of the three
workflows running concurrently against one `app-secrets` bundle would each read version N,
patch their own keys, and add version N+1 and N+2; whichever wrote second would silently drop
the other's keys. The failure surfaces later and somewhere else — a worker that stops verifying
signatures, with nothing in either run's log suggesting why.

**Root cause.** A `concurrency.group` is an opaque string, and the three workflows were written
at different times, each naming its group after *itself* (`keypair-rotation`, `signing-rotation`)
rather than after the resource it mutates. All three do the same read-modify-write of the same
blob, so the resource — not the operation — is the thing that needs the lock. The third
compounded it by keying on `bundle_key`: two runs patching different keys inside one bundle
still collide on the whole-blob write, so a per-key lock is no lock at all.

**Why it wasn't caught.** Nothing mechanical could see it. `actionlint` validates that a
`concurrency:` block is well-formed, not that two well-formed blocks refer to the same lock;
three plausible, self-consistent prefixes are indistinguishable from a deliberate choice to run
them in parallel. Nor did run history disprove it: no overlap has been observed, because the
exposure needs a quarterly or annual scheduled rotation to land on a manual sync — rare enough
to stay invisible for a long time and still be real. Consumer B's caller-level
`group: secrets-rotation` covered two of its four callers, which is the kind of partial mitigation
that makes the gap look closed.

**Fix.** One group string in all three files, keyed on `gcp_project` + `bundle_secret`.
`cancel-in-progress` stays `false`: a writer cancelled mid-run may already have added a version,
which is worse than queueing behind one.

**Prevention.** `tests/run_concurrency_tests.py` asserts the three group expressions are
*identical strings* — the only assertion that means anything about a lock — that the key is
absent from them, and that none of the three cancels the others. Wired into CI as its own job.
The test file lists the writers explicitly, so a fourth writer of this blob has to be added to
the list by hand; that is the intended prompt.

**Known residual, not fixable here.** GitHub scopes a concurrency group to the repository that
*declares* it, which for a `workflow_call` reusable is the **caller's** repo. Two different caller
repos writing the same bundle are still not serialised. Recorded in the docs rather than worked
around: the alternative is a lock outside GitHub (a GSM-etag CAS retry, or a lease secret), which
is a materially bigger change than the exposure justifies while one repo owns each bundle.

## 2026-08-17 — Delayed destruction (`version_destroy_ttl`) exists — it simplifies the sweeper but does not replace it

Recorded as a finding, not a change: nothing in this repo sets or reads `version_destroy_ttl`
today, and no workflow was modified for it. `grep` across all 22 workflows, `docs/` and this log
returned nothing for it before this entry.

**What it is.** Secret Manager supports **delayed destruction**, configured per secret:
`gcloud secrets create|update SECRET_ID --version-destroy-ttl=DURATION` (API field
`version_destroy_ttl`), minimum 1 day, maximum 1000 days, removed with
`--remove-version-destroy-ttl`. With it set, destroying a version does not delete the material —
the version moves to **`DISABLED`** and gains a **`scheduledDestroyTime`**, and destruction is
cancelled by enabling *or* disabling the version any time before that. Verified against Google's
docs rather than recalled, per the standard this repo adopted on 2026-08-16.

Note the state precisely: the version is `DISABLED` with `scheduledDestroyTime` set.
`SECRET_VERSION_DESTROY_SCHEDULED` is the name of the Pub/Sub *notification*, not a version
state — a workflow must detect scheduling by the field, not by a state string.

**What it corrects.** The 2026-08-16 entry built the quarantine on Admin Activity audit logs
because Secret Manager stores no disabled-at timestamp. That premise is still true, but the
conclusion drawn from it — that the clock must be reconstructed client-side — was reached without
knowing this feature exists. `scheduledDestroyTime` is a plain metadata field, so with a TTL
configured the delay is enforced *server-side and cannot be wrong*, and
`cleanup-secret-versions` could drop `quarantine_days`, `roles/logging.viewer`, and the
"disable event not found ⇒ HELD forever" branch. That is a real simplification of shipped code
and is filed in `TODO.md`.

**Why it does not remove the need for the sweeper**, which is the question it prompted.
`version_destroy_ttl` is an **undo window, not a retention policy**. The TTL clock starts when
something calls `DestroySecretVersion`; nothing inside Secret Manager ever makes that call. With
the TTL set and no sweeper, versions accumulate exactly as they do today and the TTL never fires
because nothing arms it. (GSM's only automatic destruction is secret-level expiry, which deletes
the entire secret — a different tool.)

**Why the writers still do not absorb it.** Two of the original objections genuinely dissolve
under a TTL: destruction stops being irreversible, and the audit-log clock stops being needed. A
third weakens — a destroyed-under-TTL version lands in `DISABLED`, the same immediate blast
radius as the disable the writers already perform without a consumer scan. The coverage argument
also proved narrower than first stated: versions are only created by writes, so a writer-owned
sweep is eventually correct for any secret still being rotated.

What decided it is reviewability. The sweep's safety model is *run it dry, read the plan, then
opt in* — `dry_run` defaults true and `enable_destroy` defaults false. That requires an
invocation with **no side effects**. Inside a writer there is no such invocation: `dry_run`
suppresses the write, and with it the disable and the destroy, so the plan is never computed;
and `dry_run: false` reaches the destroy only by minting a credential, rolling Cloud Run and
flipping the Cloudflare Worker slots. Reviewing a destroy plan would require performing a
production rotation. AGENTS.md §5 exists because on 2026-08-11 a retention change was *reasoned*
safe and a dry-run measurement showed the opposite; that measurement has to be cheap and
side-effect-free or it stops being taken. Secondary: a retention bug would fail a rotation
mid-flight rather than a sweep, and dormant or externally-written secrets (`manage-config-secrets`,
hand edits) would never be swept at all.

**Open before acting on any of this** — both filed in `TODO.md`, neither verified:
whether a version awaiting `scheduledDestroyTime` is still billed (if it is, the cost saving
that started this is deferred by the TTL, not avoided), and which role grants
`secretmanager.secrets.update` — setting the TTL mutates the *secret*, not a version, so
`roles/secretmanager.secretVersionManager` may not cover it. There is also an interaction to
check: a version awaiting destruction is `DISABLED`, so the sweep's current DISABLED-selection
would re-enter it as a candidate on the next run.

## 2026-08-17 — `keep_enabled_count` on the writers: disable is inline, destroy stays in the sweeper

`sync-bundle-key`, `rotate-signing-keypair` and `rotate-worker-signing-secret` each disabled
exactly one version after a successful roll — the one they had just superseded, hard-coded.
That is now `keep_enabled_count` (default `'1'`), a keep-set: the newest N ENABLED versions
survive and everything older is disabled.

**Why not put the whole retention story in the writers.** The question raised was whether
`cleanup-secret-versions` needed to exist at all, or whether the update flow could own version
lifecycle end to end. The state machine's two halves have genuinely different requirements, and
that is what decided it:

- **Disable** needs only the version list and `secretVersionManager`, which every writer already
  holds. It was already inline. Generalising it to a keep-set costs nothing new.
- **Destroy** needs a quarantine clock and a consumer scan. Secret Manager stores no disabled-at
  timestamp, so the clock comes from Admin Activity audit logs (`roles/logging.viewer`), and
  number-pinned Cloud Run consumers are only visible with `roles/run.viewer`. Granting both to
  the identities that mint credentials widens their blast radius for no gain.

Decisive beyond IAM: **a writer-owned sweep only runs when you write.** `app-secrets` rotates
quarterly and annually, and the two sync callers are dispatch-only. Retention that fires when
rotation fires never reaches the secrets that most need it — the ones nobody rotates — and
never covers versions written by `manage-config-secrets` or by hand. A retention bug would also
fail a *rotation* run, which is the safety-critical path.

**A run cannot destroy what it just disabled**, either: the quarantine clock starts at the
`DisableSecretVersion` event, so dwell is zero by construction. Inline destroy would always be
operating on a tail left by earlier runs, which is the sweeper's job by another name.

**On cost, since it was raised.** Disabled versions *are* billed — $0.06 per version per month,
as recorded in the 2026-08-16 entry. But total Secret Manager spend across all three projects
measured ~$0.78/month on 2026-08-16, so destroying the entire tail saves single-digit dollars a
year. Cost is the weakest argument for destruction; reducing the number of retrievable
plaintexts is the real one, and it is `cleanup-secret-versions` that acts on it.

**The behaviour change, stated rather than claimed away.** At `keep_enabled_count: '1'` this is
identical to the old single-version disable *only when the secret carries no pre-existing
ENABLED tail*. That is the steady state these workflows maintain, so in practice the default is
a no-op — but a secret written outside them can carry a tail, and the first run will now disable
all of it. AGENTS.md §5 exists because on 2026-08-11 this repo's docs claimed a retention change
"could only ever delete less" and a dry-run measurement showed the opposite; that lesson applies
here, so the step emits a `::warning::` naming the count whenever it disables more than one, and
the docs tell upgraders to dry-run both pins. Every action remains reversible with
`gcloud secrets versions enable`.

`0` is rejected outright: it would disable every version and leave `latest` unresolvable. The
newest ENABLED version is never in the disable set, so the step cannot silently repoint `latest`
— the live-rollback failure mode the 2026-08-16 entry documents.

Covered by nine assertions per workflow in `tests/run_step_tests.py`, executed against the
shipped step bodies: keep-set arithmetic at 1 and 2, the tail sweep and its warning, the
newest-version guard, rejection of `0` and of non-numeric input, that no path ever calls
`versions destroy`, and that the step is ordered after the Cloud Run roll.

## 2026-08-16 — `cleanup-secret-versions`: quarantine, not deletion — and the `:latest`-resolves-at-deploy premise was wrong

**What.** New reusable `cleanup-secret-versions.yml`, closing the TODO filed as #51: four
reusables add Secret Manager versions (`manage-config-secrets`, `rotate-signing-keypair`,
`rotate-worker-signing-secret`, `sync-bundle-key`) and none ever removed one, so every
rotation increased the number of retrievable plaintexts.

**Why a quarantine rather than a delete-set.** `cleanup-gar-images` can afford to be wrong:
a deleted image rebuilds from its commit. A destroyed secret version cannot — *"After a
version is destroyed, you can't access the secret data or restore the version to another
state."* So the sweep moves `ENABLED → DISABLED → DESTROYED` with a mandatory dwell time,
and `enable_destroy` defaults to **false**. Out of the box the workflow only performs
actions that `gcloud secrets versions enable` can undo. Holding a version disabled for a
month costs $0.06; getting it wrong costs a credential.

**The premise correction, which is the substantive finding.** The design note in TODO.md
recorded that Cloud Run mounts `:latest` and that this "resolves at *deploy* time", and
concluded that `not :latest ≠ not in use`. The conclusion was right; the stated reason was
wrong, and wrong in the unsafe direction. Per Google's Cloud Run docs, verified rather than
recalled:

- **Volume mounts** — *"When reading a volume, Cloud Run always fetches the secret value
  from the Secret Manager"*, and *"during runtime, if a secret is inaccessible, attempts to
  read the mounted volume fail."* Resolution is at **runtime, on every read**.
- **Env vars** — *"resolved at instance startup time."*

Every Cloud Run service across `<consumer-C-project-id>`, `<consumer-B-project-id>` and `<consumer-A-project-id>` uses the **volume**
form. So there is no "safe until the next deploy" grace window that the original premise
implied: a wrong destroy breaks a **running** service on its next read. The keep-set is
therefore stricter than specced, not looser.

**The `latest` invariant.** `latest` resolves server-side to the highest-numbered ENABLED
version, which makes *disabling* the newest enabled version a silent live rollback — it
repoints `latest` at an older payload with no deploy and no signal. The version `latest`
resolves to is consequently never actionable: hard-coded, not an input, asserted as a
plan-time invariant, and re-resolved immediately before each destroy. The guard is
mathematically redundant with the keep-count in the steady state; it earns its place only
when a rotation lands between the two collection calls, which is precisely when an
irreversible mistake would otherwise happen. A fixture
(`s15-latest-diverges-from-highest-enabled`) exists solely to keep it load-bearing —
mutation testing showed that without it, removing the guard broke nothing.

**The quarantine clock comes from audit logs, because the resource has no clock.** A secret
version carries `createTime`, `state` and `etag` and nothing else — there is no
disabled-at timestamp to read. Admin Activity logs record `DisableSecretVersion`, retain it
400 days and cannot be disabled, so that is the source; the most recent event governs a
version that was disabled, re-enabled and disabled again. A version with no discoverable
disable event is **held**, never destroyed: absence of evidence is not evidence of an
old-enough disable. This is why `roles/logging.viewer` is required.

**`secretmanager.secretAccessor` is deliberately not required.** The sweep reads metadata
only and never reads a payload, so it cannot leak one.

**Fail-safe.** Zero live consumers for a target secret aborts the run, mirroring
`cleanup-gar-images`' "no live digests resolved" — a broken scan, a wrong `gcp_region` or a
missing role all present identically to an unused secret, and are far more likely.
`require_consumers: false` is the explicit opt-out for secrets consumed outside Cloud Run.

**Verification.** 16 fixtures in `tests/fixtures-secrets/`, run against the heredoc
extracted from the workflow itself (no second copy to drift), wired into CI as
`secret-plan-fixtures`. The suite was mutation-tested — dropping the `latest` guard, an
off-by-one on the quarantine boundary, substituting `max(version)` for the resolved
`latest`, ignoring consumer pins, and destroying on an unknown clock each now fail at least
one fixture; the first two survived the initial suite and drove two extra fixtures. The
full collection-plus-plan pipeline was additionally driven against live `<consumer-C-project-id>`,
`<consumer-B-project-id>` and `<consumer-A-project-id>` data read-only: the `<consumer-B-project-id>` plan (disable `5`, destroy
`8,6,4,3,2,1`) matches fixture `s11` exactly, and `<consumer-C-project-id>`'s `core-env:1` is correctly
held at 6.7 days of a 30-day quarantine.

**Also caught, and worth recording as a lint win:** shellcheck's SC2259 flagged
`gcloud … | python3 - <<'PY'` in two collection steps. The heredoc claims stdin, so the pipe
was silently overridden and the script would have parsed its own source instead of the
gcloud output. Both now write to a file and read that. actionlint's shellcheck does not
descend into heredoc *bodies*, but it does see the redirection — the bug was invisible to
the fixture suite, which only covers the plan block.

## 2026-08-13 — `cleanup_latest_tag` (v2.2.0): a stranded `:latest` is cleaned by the sweep that strands it, as a convergence rule

**Context.** `<consumer-C-org>/gateway`, `<consumer-A-org>/api` and `<consumer-C-org>/core` stopped pushing `:latest`
on 2026-08-12 so that `<consumer-C-project-id>/backend` and `<consumer-A-project-id>/backend` could be locked with immutable
tags. The builds changed, but the **last-pushed `:latest` tag stayed**. In a locked repository
that is permanent: the tag pins its digest alive, `keep_tags` (default `latest,buildcache`)
shields it from the sweep, and an immutable repository refuses to move or remove it. Nothing
converges — every future sweep keeps it, forever.

**Discovered while scoping this: the premise could not be verified with anything that existed.**
The raw `images list --include-tags` output is captured into a Python variable and never
printed, and the plan JSON enumerates only `to_delete` and `blocked_by_parent` — a keep-set
digest appears nowhere. `<owner-email>` gets `IAM_PERMISSION_DENIED` on
`artifacts repositories describe` for **both** projects, and only `github-cleaner` holds
`artifactregistry.admin`, reachable exclusively via WIF inside Actions. So there was no read
path to confirm the tags were still there. That shaped the design: **`dry_run: true` is now the
read path**, reporting which packages carry `:latest` and on which digests, mutating nothing.
As of this entry **the tags have still never been observed.**

**Decision.** Add a `cleanup_latest_tag` boolean to `cleanup-gar-images`, **default `true`**,
rather than build a separate `delete-gar-tags` reusable.

**Why fold it into the sweep.** It already owns everything the job needs: WIF auth as the SA
with `artifactregistry.admin`, the `--include-tags` listing, and the whole detect → pre-flight →
unlock → act → `always()` re-lock window. A new reusable would have duplicated that immutability
sequence — the exact duplication `retire-gar-packages` was careful about. Decisively, **both
callers are already wired**: `workflow_dispatch` only fires from a repo's default branch, so a
standalone workflow (or even a throwaway read-only diagnostic) would have cost two PRs of churn
per repo before it could run once.

**It deletes a tag reference, never a digest — and that is the whole point.** The apparent
shortcut, dropping `latest` from `keep_tags` and letting the sweep take the digest, is **not
equivalent**. Under build-once/promote a released digest carries both a `:<sha>` tag and
`vX.Y.Z`, so deleting it would take a release with it. `gcloud artifacts docker tags delete`
removes only the pointer.

**Why a default of `true` is safe, and why it is gated rather than trusted.** `:latest` is
legitimately live in some repositories — that is exactly what `immutable_tags_policy: preserve`
exists for ("a repository whose build still pushes a moving tag such as `:latest`"). An
ungated default-true would delete a working tag there. So the step acts only where `:latest`
**cannot** be live: under `enforce` (a moving tag is unpushable, so any `:latest` present is
stranded by definition), or under `preserve` on an already-locked repository. Under `unlock`,
or `preserve` on an unlocked repository, it declines and says so.

That gate also dissolves the apparent contradiction with `keep_tags: latest,buildcache`:
**`keep_tags` protects the digest during the sweep; `cleanup_latest_tag` removes the stranded
pointer after it.** They operate on different things, in that order.

**Reframed from one-shot to convergence rule — a correction to the first design.** This began
as a CSV `delete_tags` input defaulting to empty, ignored on `schedule` so that a value left in
a caller's `with:` block could not arm a recurring tag deleter. As a purpose-named boolean
gated on the policy, that guard became wrong: the step deletes `:latest`, then finds nothing,
forever. It is idempotent and self-limiting, so it belongs on the schedule like the rest of the
sweep. The practical consequence is that **the two stranded tags will clear themselves on the
next scheduled sweep after the repin, with no caller change and no manual dispatch.**

**The CSV was dropped as speculative.** The only same-class candidate is `buildcache`, the other
entry in the default `keep_tags` — but the PR that would have introduced it
(`<consumer-C-org>/core#2`, registry build cache) was closed as obsolete on 2026-08-12, so it was
probably never pushed. That could not be confirmed: a `gh search code` sweep of both orgs
returned nothing for `buildcache`, but a control query for `cleanup-gar-images` also returned
nothing, so the search does not index these private repos and **proves nothing either way**.
Adding a second boolean if `buildcache` ever appears beats carrying a free-form input nobody
uses.

**Two further deliberate divergences:**

1. **It runs after the sweep, before the re-lock.** After, because the plan is computed long
   before any tag is touched — that is what preserves plan/apply parity, the property that let
   both repos' applied runs match their reviewed dry-run digest sets byte-for-byte during the
   v2.0.0 migration. The consequence is intended and documented: once the tag is gone its
   digest is untagged and is reclaimed by the **next** sweep, not this one. Before the re-lock,
   because deleting a tag in a locked repository is refused exactly like deleting a tagged
   image, and needs the same unlock window.
2. **It fails rather than degrades.** The sweep's pre-flight degrades on locked+no-permission —
   skip tagged images, exit green — which is right for a retention policy, where losing
   retention on some images beats failing the job. It is the wrong trade for a cleanup the
   caller asked for: exiting green having removed nothing is the "green tick means it did not
   run" failure. Same reasoning that gave `retire-gar-packages` no degraded mode.

**Matching is exact, deliberately not `--filter=tag:latest`.** gcloud's `:` is a has/contains
operator, not equality, so a repository carrying `latest-rc` could read as having `latest` —
and the delete would then fail on a tag that never existed. Nothing would be destroyed (the
delete targets the literal `pkg:latest`, never the digest the lookup returned), but a confusing
red run is not an acceptable substitute for a clean no-op. Uses `value(tag,version)` + `awk`
string equality instead.

**Tests first, RED confirmed** (`step 'Clean up stranded :latest tag' not found`), then 30
green: the dry-run read path, apply, convergence on a second run, exact-match rejection of
`latest-rc`, multi-package sweep, all four policy/lock combinations, the degraded failure, and
structural assertions pinning the input's default and type, the absence of the old CSV input,
that the step is **not** restricted to `workflow_dispatch`, and its **position** between
`Execute deletions` and `Ensure immutable-tag end-state` — the ordering is load-bearing and a
future edit could silently move it.

**Release note.** Unlike the last several fleet repins, which were adopted on explicitly
verified behaviour-neutral grounds, **this one changes behaviour on upgrade** for callers using
the default `enforce` policy: their next sweep removes `:latest`. That is the intent, but it
means a v2.2.0 repin is not a no-op and should not be described as one.

**Outcome (same day).** Released v2.2.0, repinned both GAR callers (`<consumer-C-org>/project#10`,
`<consumer-A-org>/project#72`), and applied. **The tags were real** — the first `dry_run: true`
dispatch was the first time anyone had ever observed them:

| package | `:latest` digest |
|---|---|
| `<consumer-C-project-id>/backend/core` | `sha256:54efb487939aefb9f477bbdc5362e0244a2ee699de7dfb5b5fd942952ae08b53` |
| `<consumer-C-project-id>/backend/gateway` | `sha256:ef66703bf2122144f73b30702813fd390e3afeffbd8bf01851107e4d2672f2b6` |
| `<consumer-A-project-id>/backend/api` | `sha256:4a751f54654ba40e1b61058888c6881cc3669930dcf71794fc1cfd44fe094366` |

Applied runs `31701095105` (consumer C) / `31701099146` (consumer A), both green. Both emitted
`immutable-tag policy: enforce`, `repository has immutable tags enabled`, `permission to toggle
immutable tags confirmed` and `immutable tags re-enabled` — so the policy gate acted rather than
declining, and the unlock/re-lock window closed correctly on both. That is also a **fresh
independent confirmation that both repositories are locked**, which until now rested only on the
2026-08-12 workflow readback.

**Convergence proven on live infrastructure, not just in tests.** Verification dry runs
`31701325700` / `31701329799` report `not present, nothing to do` for all three packages. The
step is now a permanent no-op on both repos.

**Still not verified:** whether those three digests are live on Cloud Run, i.e. whether the next
sweep reclaims them or holds them as live. The delete-set summary goes to
`$GITHUB_STEP_SUMMARY`, not stdout, so it is absent from `gh run view --log` — a real gap in the
log-based read path worth knowing about.

**Noted, not fixed (scope):** `SERVICE_ACCOUNT` is referenced in three messages in this
workflow but never set, so the two pre-existing uses always print the generic fallback. Wired
it in the new step (and test-pinned); the other two are in `TODO.md`.

## 2026-08-13 — Fleet repinned to v2.1.2: drift is closed to zero on a behaviour-neutral tag, deliberately

**Context.** `fleet_drift.py` reported 13 of 15 call sites at `@v2.0.0` and 2 at `@v2.1.1`.
None were flagged STALE or MUTABLE — the tool was reporting lag, not breakage.

**Decision.** Repin **all 15** to `v2.1.2` in one sweep, including the two already at v2.1.1,
so the fleet lands at exactly one version rather than two-versions-of-nearly-current.

**Why repin at all, when nothing was behaviourally stale.** Verified before doing it, rather
than inferred from the release notes: for all 8 workflows those 13 sites call, the *only* diff
between `v2.0.0` and `v2.1.1` is the `WORKFLOW_VERSION` stamp line. So this bought no
behaviour — and that is the argument for doing it, not against. Accumulated lag is what made
the 2026-07-27 sweep find 18 of 27 lines six-plus releases back: drift is cheap to close while
it is uniform and cosmetic, and expensive once a real change is buried under it. A fleet at one
version also means the *next* drift report is signal.

**Why v2.1.2 and not v2.1.1.** The retirement fix (entry below) was in flight the same day.
Cutting it first and repinning once to the result is one sweep instead of two, and leaves no
window where the fleet is pinned to a tag that is already superseded.

**How the mechanical risk was bounded.** A repin sweep across 6 repos is exactly the shape of
change that quietly rewrites something it should not. The script rewrote only refs matching
`Just-Git-Dev/reusable-workflows/.github/workflows/<name>.yml@vX.Y.Z` — third-party action pins
untouched — and asserted per repo that the number of changed lines NOT containing
`Just-Git-Dev/reusable-workflows` was **0**. It was 0 in all six. The 15 rewritten pins also
reconcile exactly against the 15 the pre-sweep scan found.

**Result.** All 6 PRs merged; `fleet_drift.py` re-run against live state reports 15/15 at
`v2.1.2`, zero stale, zero mutable.

**`<consumer-C-org>/web` was included, knowingly.** Its tag-deploy path is still unproven end-to-end (an
open follow-up). The repin cannot change its behaviour — version stamp only — but the first
real `v*.*.*` tag will now exercise a line touched today. Called out here so that, if that
deploy misbehaves, this is not mistaken for the cause and the actual unproven surface is
looked at first.

## 2026-08-13 — `retire-gar-packages` handles immutability, and preserves it rather than deciding it

**Context.** Enforcing immutable tags fleet-wide (v2.1.0, entries below) locked
`<consumer-C-project-id>/backend` and `<consumer-A-project-id>/backend`. `retire-gar-packages` deletes whole packages via
`gcloud artifacts packages delete`, which a locked repository refuses for any package holding a
tagged image — and the executor `exit 1`s on that raw error. The workflow was left a trap:
green in `dry_run`, red on the first apply, with a gcloud message naming neither the cause nor
the fix. Latent only because no repo in either org calls it today (verified by grepping all 50
workflow files across <consumer-C-org> + <consumer-A-org>), which is exactly the kind of thing that is
discovered by the person retiring a service under time pressure.

**Decision.** Give it the same detect → pre-flight → unlock → act → `always()` restore sequence
as `cleanup-gar-images`, with two deliberate differences.

**Difference 1 — no policy input.** `cleanup-gar-images` takes `immutable_tags_policy`
(`enforce`/`preserve`/`unlock`) because it *owns* a repository's retention posture and runs on
a schedule; deciding the end state is its job. A retirement is a one-off surgical delete, and
nothing about removing a dead service's package is an argument for changing whether the repo is
protected. So there is exactly one end state — **as it was found** — and no knob. A caller who
wants to change a repo's protection has a one-line gcloud command for that.

**Difference 2 — no degraded mode.** The 2026-08-12 entry below degrades a locked sweep to
untagged-only because half a sweep is real work. That reasoning does not port: a package delete
takes every tag with it or fails, so there is no partial version to fall back to. A locked repo
whose SA cannot unlock it therefore **fails the pre-flight, before anything is deleted**, with
an error that names immutability, says nothing has been deleted, and gives both fixes (grant
`artifactregistry.repositories.update`, or unlock out-of-band). The failure mode being guarded
against is the same one as always — not partiality, but a run that stops halfway and does not
say why.

The executor also now captures stderr and recognises the immutability error, so if the unlock
is ever skipped or does not take, the message says so instead of surfacing raw gcloud.

**Header IAM corrected.** It advertised `roles/artifactregistry.repoAdmin`. That still covers
deleting packages, but not `repositories.update`, so it cannot unlock — the same
name-versus-permissions trap recorded on 2026-08-12. Now documents
`roles/artifactregistry.admin`, with the repoAdmin caveat spelled out.

**Not a contract change.** No input added or changed; `catalog.json` is byte-identical after a
regen. Per this repo's rule that semver tracks the *input contract*, this is a patch.

**Tested.** 17 new checks in `run_step_tests.py` drive all four new step bodies against stubbed
`gcloud`/`curl`: detection (locked / unlocked / undescribable-reads-as-unlocked), the
pre-flight's fail-closed path and its wording, restore-and-verify-by-readback, the
never-locked repo being left alone with no update call, and the executor naming immutability on
failure. Written first and confirmed red (`step 'Check tag immutability' not found`).

## 2026-08-12 — A locked repo the sweep cannot unlock degrades to untagged-only instead of failing

**Context.** v2.1.0 (entry below) kept the 2026-08-11 rule that a repository which *started*
locked fails the run when the SA cannot unlock it. For `<consumer-C-project-id>/backend` and
`<consumer-A-project-id>/backend` that branch had never been reachable — they were never locked. Enforcing
immutability makes it reachable, so a permission the platform did not need yesterday becomes
load-bearing for every future sweep: revoke `artifactregistry.admin` and both nightly sweeps
go red.

**Decision.** On a locked repository with no update permission, **delete the untagged
manifests and skip every tagged candidate**, warning loudly, exit 0. Immutability blocks
deleting tagged images, not untagged ones, so there is real work still available.

**Why this is not the "half-succeed" outcome the 2026-08-11 entry rejected.** That entry was
about a sweep discovering the problem *mid-flight* — partial deletions, an unlocked repo, and
nothing in the run saying so. Here the limitation is known **before** anything is deleted, the
tagged phase is skipped wholesale rather than attempted and failing one error at a time, and
both the log and the step summary name the count and the missing grant. The failure mode being
guarded against was silence, not partiality.

**Why not fail closed anyway.** The thing a locked, un-sweepable repository actually does is
accumulate untagged buildx children — which is the growth this job exists to stop, and which
degrading still handles. Trading that for a red pipeline buys nothing except an outage.

**Why not exit 0 doing nothing.** A green no-op is what hid `<consumer-A-project-id>` growing to 580 MB over
six days. The degraded run is explicitly not that: it does the available work and reports the
gap in the summary, and the pre-existing "planned N, deleted 0" warning is suppressed here
because on a degraded run it would read as a keep-set bug rather than a missing grant.

**Consequence for IAM.** `infra-provisioning` moved both `github-cleaner` SAs from
`artifactregistry.repoAdmin` to `artifactregistry.admin` the same day — repoAdmin manages
artifacts, not repository settings, and lacks `repositories.update`. That grant buys
enforcement; this change means losing it degrades protection rather than breaking cleanup.

**Tested.** The executor is now driven directly in `run_step_tests.py` against a stubbed
gcloud with a 2-tagged/2-untagged plan: a normal run deletes all four, a degraded run deletes
exactly the two untagged ones, stays green, warns, and reports the skip count.

## 2026-08-12 — `cleanup-gar-images` v2.1.0: the sweep now ENABLES immutable tags, it does not merely restore them

**Context.** The 2026-08-11 entry below built detect → unlock → sweep → relock, and stated
the principle as *"a repository without immutability never has its settings touched."*
That principle had an unnoticed consequence: **a repository that was never locked is never
protected, and nothing in the platform ever locks it.** It surfaced when the `<consumer-C-project-id>/backend`
GAR console still showed immutability disabled after the 2026-08-12 sweep. Nothing was
broken — run `31573158323` shows detection returning false and both toggle steps skipped
(zero occurrences of `--immutable-tags` in the run log) — but "relock is on by default" had
been read as "the platform makes repositories immutable", and it never did.

**Decision.** Make the sweep the enforcement point. `immutable_tags_policy` (default
`enforce`) replaces the `relock_immutable_tags` boolean: an applied run ends with the
repository **locked whether or not it started that way**. `preserve` is the old behaviour;
`unlock` is the old opt-out. `relock_immutable_tags: false` still resolves to `unlock`, so
no caller breaks — only an explicit `false` is distinguishable from a boolean default,
which is exactly the value with an unambiguous meaning.

**Why the sweep, rather than provisioning.** It is the one job that already holds
`artifactregistry.repositories.update`, already knows how to work around the lock, and
already runs on a schedule against every repository worth protecting. Putting enforcement
in `infra-provisioning` would mean granting a second identity the same power to satisfy the
ownership split, for a setting that is a property of the artifact lifecycle this workflow
already owns.

**The permission verdict is deliberately asymmetric**, and this is the subtle part:

- **Started locked, permission missing ⇒ fail, nothing deleted.** Unchanged. The sweep
  genuinely cannot work, and half-doing it is the worst outcome.
- **Started unlocked, permission missing, policy `enforce` ⇒ warn, sweep anyway.**
  Enforcement is a guarantee being *gained*; failing to gain it loses nothing that existed
  a minute ago. Failing the run would convert every repository whose SA lacks
  `roles/artifactregistry.admin` from "sweeps fine, unprotected" to "red pipeline" — a
  self-inflicted outage in exchange for no additional safety.

Symmetric fail-closed was the tempting choice, since the 2026-08-11 design is built on
failing closed. It is wrong here because the two failures are not the same event.

**The real cost, and why the fleet needed three edits first.** An immutable repository
rejects *any* push that moves an existing tag — which includes `:latest`. Three pipelines
push `:latest` into the two repositories being locked (`<consumer-C-org>/gateway` `deploy.yml`,
`<consumer-A-org>/api` `deploy.yml`, and `<consumer-C-org>/core` via `promote-image`'s `also_tag_latest`).
Turning enforcement on without removing them would have failed the *builds*, not the sweep,
and only on the second push. Nothing consumes those tags — Cloud Run deploys reference
semver/sha — so they were retired rather than the policy weakened. **This is documented as
the way the new default bites**, because the failure appears in an unrelated repository's
deploy job.

**Tested.** `run_step_tests.py` gained the policy resolver (enum validation, deprecated-alias
folding), the pre-flight's two verdicts, and the end-state matrix — including the case that
motivated the asymmetry (missing permission on a repo that started unlocked must not fail)
and the one that must never regress (a readback saying "still unlocked" fails the job).

## 2026-08-11 — `cleanup-gar-images` plans are mostly impossible fleet-wide; one caller stalled completely (bug fix)

**Symptom.** A caller (`<consumer-A-org>/project`, pinned `@v1.15.0`) ran the daily sweep for six
consecutive days at `deleted=0`, `failed=0`, exit 0 — a green check every morning while its
GAR repo grew to 580 MB / 78 image versions. The plan was never empty: it queued 8, then 8,
8, 12, 14, 16 candidates. Every one was skipped at execution.

**Root cause — two defects that lock together.**

1. **Age came from `updateTime`.** GAR bumps `updateTime` when a tag is *moved off* a
   digest, so each new release re-ages the previous ones and effective retention becomes
   *threshold + churn interval*. `v0.4.0`, pushed 2026-06-30, read as 28d on 2026-08-11
   against a 30d limit because `latest` left it on 07-14. **This is a delay, not a
   universal stall** — see the correction below; the stall happens only where tags churn
   faster than `tagged_max_age_days`, which is exactly this caller's release cadence.
2. **Untagged children of a surviving index were queued.** A buildx push is an OCI index:
   the tag names a manifest list whose `linux/amd64` and `unknown/unknown` (attestation)
   children are untagged manifests. They trip `untagged_max_age_days` immediately, but GAR
   refuses to delete a child while its parent exists (`referenced by parent manifests`).
   Measured on the caller's repo: **52 untagged versions, 52 child links, zero orphans** —
   every "untagged" image the sweep saw was structurally undeletable.

Together they are absorbing: (1) holds parent indexes past their threshold, so (2) pins
their children for as long as that lasts. On a repo whose churn outruns the threshold —
this caller — the two close the loop completely and the sweep can only attempt things that
cannot happen. Elsewhere it degrades rather than stalls: a few real deletions per run,
around a plan that is mostly impossible.

**Why it wasn't caught.** The executor classifies `referenced by parent manifests` as
`OK skipped(kept-parent)` — correct for the cascade case, but it made a plan that was 100%
impossible indistinguishable from a healthy run. Nothing compared *planned* against
*achieved*. The 12 existing fixtures all built images with `days_ago`, which writes
`createTime`/`uploadTime`/`updateTime` to the *same* stamp, so no test could see which field
the age rule read, and no fixture modelled the index/child relationship at all.

**Fix.**
- Age from `createTime` (then `uploadTime`, then `updateTime`) — the field that answers the
  question the rule is asking.
- A new step resolves index → child links from the registry v2 API and the plan drops any
  candidate held by a **surviving** parent, reporting it under `blocked_by_parent`. A child
  whose parent is doomed in the same run stays queued, because phase 1 cascades.
- Best-effort by design: an unreachable registry yields an empty map and the previous
  behaviour (queue, absorb the error) — this must never become a new way for a sweep to fail.
- `planned > 0 && deleted == 0` now emits a workflow warning.

**Measured across the fleet, not reasoned** (AGENTS.md §5, and the correction entry below
it). The first draft of this entry claimed the sweep "never deletes anything" and that no
tagged image can ever age out. **That generalised one caller to the fleet and was wrong** —
`<consumer-B-org>/project` deletes ~3 per run and `consumer C` cleared 125 in one. Both plan builders
were then run against real dumps of all three registries:

| repo | before (queued) | of which impossible | after (queued) | newly deleted | reported as held |
|---|---|---|---|---|---|
| `<consumer-A-project-id>` | 20 | 18 | 3 | 1 (`v0.4.0`, 42d) | 18 |
| `<consumer-B-project-id>` | 20 | 20 | 3 | 1 (`v0.0.104`, 31d) | 18 |
| `<consumer-C-project-id>` | 112 | 111 | 9 | 2 (`v0.31.0` 32d, `v0.18.1` 31d) | 105 |

Two things that only the measurement shows. **The child defect is fleet-wide** — 50/50 and
200/200 untagged manifests on `<consumer-B-project-id>` and `<consumer-C-project-id>` are index children, and 18 of the
19 `kept-parent` skips in consumer B's 2026-08-11 run are confirmed children by digest. Those
repos looked healthy because a handful of real deletions hid a plan that was ~95% noise.
**The age change is small, not sweeping** — one or two extra images per repo, each 31–42
days old and outside the keep-set. It is still *more* deletion, so it remains a behaviour
change and callers should dry-run before repinning; it is not the mass prune the first
draft implied.

**Tested.** `t26` gives one image divergent per-field timestamps (created 90d, updated 3d)
and requires it to be deleted; `t25` models the buildx shape — index + amd64 + attestation
across a kept, a doomed and an orphan case — and asserts the split between `to_delete` and
`blocked_by_parent`. Both fail against the pre-fix source and pass after. `run_plan_tests.py`
now always writes the child map, so the suite cannot read a stray `/tmp` file from the host.
## 2026-08-11 — `badge_insert`: default-on badges may still be given to a repo, but it is now a nameable choice

**The open question from the hard-error audit, now decided.** The badge job *inserts* badges
after the first `# ` heading when a README has none, so the first default-branch build after
upgrading commits `chore(ci): update README badges` into a repo that never asked for badges.
Live since `v1.21.0` for every caller with `contents: write`.

**Decision: add `badge_insert`, default `true`.** Behaviour is unchanged for everyone —
nothing about existing callers moves — but the insertion stops being an unnamed side effect of
a different input. A caller who does not want to be given badges sets one boolean instead of
turning the whole feature off.

**Why not update-only-by-default.** That was the tempting option: no repo is ever committed to
unasked. But refresh-only makes default-on inert — no repo ever *gains* badges without someone
hand-seeding a badge line, which is the discoverability the default flip existed to buy. The
cost being avoided is one commit, once, in a repo whose owner granted `contents: write`.

**Why not leave it unnamed.** Because "the tool did something to my repo that no input
described" is the complaint, and `update_badges: false` answers it only by removing the
feature. A named opt-out is the smallest thing that makes the behaviour legible.

Docs for both workflows describe it; `catalog.json` regenerated so the contract is machine-
readable. A stale claim in `docs/ci-node.md` — that a missing coverage report fails the job
whenever badges are on — was corrected in the same pass: since `v1.21.1` that is an error only
when `coverage_threshold` is non-zero, and a warning otherwise.

## 2026-08-11 — `cleanup-gar-images` v2.0.0: retention is release-relative, not age-based

**The change.** Retention is now defined by release history. Per image name every artifact is
a **RELEASE** (carries a tag matching `release_tag_pattern`) or a **BUILD** (everything else —
sha tags, `:latest`-only images, other schemes, untagged manifests). Keep the last
`keep_semver_count` releases, plus every build newer than the `build_retention_releases`-th
most recent release, plus untagged children of kept releases. Delete the rest once it is more
than `grace_period_days` older than the oldest release-policy-retained image.

Out: `sha_tag_pattern`, `sha_retention_releases`, `untagged_max_age_days`,
`tagged_max_age_days`. In: `release_tag_pattern`, `build_retention_releases`,
`grace_period_days`, and a floor of 2 on `keep_semver_count`.

**Why the age model had to go, rather than be fixed.** Three defects found in one day were all
the same defect wearing different clothes:

- A repo whose tags churn faster than `tagged_max_age_days` never ages anything out, so
  `<consumer-A-org>/project` ran green at `deleted=0` for six consecutive days while its registry grew
  to 580 MB.
- Two dry runs 2m27s apart produced different plans because two untagged digests crossed the
  15-day line between them — and the difference was investigated as a behaviour change in the
  workflow. It was the clock.
- The window that was supposed to protect promotion sources recognised images by
  `sha_tag_pattern`, so on the two registries that publish no sha tags it protected **nothing**
  and age made every decision unobserved.

Each was individually fixable. What they have in common is that *wall-clock age is not the
thing anyone actually means*. Nobody wants "delete images older than 30 days"; they want "keep
the last few releases and whatever has been built since". Encoding the real intent removes the
whole class.

**What the user specified, and where the implementation differs.** The rule as given was: keep
the last 2 releases and the non-release versions since the last release, falling back to the
2nd-last when the last release is the newest artifact. The conditional is not implemented —
`build_retention_releases: 2` always anchors at the 2nd-most-recent release, which is a
superset of that rule (it keeps strictly more, and coincides in the fallback case). A fixed
boundary is far easier to reason about at 3am than one that moves depending on what was pushed
last, and nothing the rule wanted kept is deleted.

**`grace_period_days` is anchored to the artifacts, not to `now`.** An artifact outside the
keep-set is deleted once it is more than N days *older than the oldest image the release policy
retained*. That is the reading of "older than (last retained image + grace period)" that ages
add up in, and it is the only one implementable without persistent state — the sweep sees a
registry listing, not history. Its real value is that the plan stops depending on the clock:
the 105-vs-103 investigation cannot recur.

Live digests and `keep_tags` protections deliberately **do not** move that anchor. They keep
their own digest, but if they moved the cutoff, one service pinned to a year-old image would
silently disable the sweep for the entire repo.

**The fail-safe is the point, not a side effect.** Fewer releases than the window needs ⇒ no
boundary ⇒ nothing is deleted, at any age. A repo that has never released, or whose
`release_tag_pattern` is wrong, is left alone. The cost is that a misconfigured repo is
indistinguishable from a healthy pre-release one — so a package with no release-tagged
artifacts now emits a `::warning::`. Six silent green days is the failure this pairs against.

**One clock.** v1 read three different notions of time in adjacent blocks: the keep-set ranked
on raw `updateTime`, the boundary on the oldest available field, the age rule on `createTime`.
So the keep-set and the window could disagree about which release was second-most-recent.
Everything now reads `created()`.

**Children of kept parents are kept, not reported.** #46 established that GAR refuses to delete
a child while its parent lives, and reported them under `blocked_by_parent`. v2 goes further:
if we are keeping the parent, the child belongs in the keep-set. `blocked_by_parent` remains
for the genuinely unexpected case. This is why #46 had to land first — v2 consumes its
parent/child map rather than duplicating the manifest walk.

**Breaking, and deliberately loudly so.** The four removed inputs are removed, not
accepted-and-ignored: a caller who believes they still have a 15-day grace period and does not
is worse off than one whose run refuses to start. Every caller pins an exact tag, so nobody
moves until they choose to.

**Expect a bigger first sweep.** v2 deletes more than v1 on an actively-released repo, because
v1 was silently retaining a backlog. Dry-run both pins per caller before repinning, per
AGENTS.md §5.

**Tests.** The v1 fixture suite asserted age-threshold behaviour that no longer exists; all 15
were retired and 14 written, each naming the v1 fixture whose intent it carries. The structural
probe changed too: v1 re-ran every fixture with the window off and asserted keep-only, which v2
has no switch for. v2 re-runs each fixture with a longer window and with a large grace period
and asserts neither deletes anything the default does not — both monotonicity claims the policy
makes.

## 2026-08-11 — Hard-error audit: a badge push failure could fail a caller's CI (bug fix)

Result of the hard-error audit `TODO.md` asked for before any future default flip. Every
`::error::` site in the 21 reusables (133 emissions across 68 steps) was classified by its
guard chain: is this reachable by a caller who never opted into the feature?

**Symptom.** None observed in the wild — found by audit. `ci-go`/`ci-node`'s `badges` job
ended `cat "$ERR" >&2; exit 1` for any push failure that did not match the read-only-token
regex (`403|permission|denied|not authorized|read-only|protected branch`). Badges are **on by
default** since `v1.21.0`, so a caller that never asked for them, but did grant
`contents: write`, gets a **red CI run over a cosmetic README commit** whenever the push fails
for any other reason: a protected branch whose rejection message doesn't match those words, a
required status check, a second concurrent push after the one rebase retry. The
`git pull --rebase` on the retry path was also unguarded, so under `set -e` a rebase conflict
failed the step outright before reaching any of the handling.

**Root cause.** The `v1.21.0` flip to default-on re-triaged the *permission* error path — the
one that was already known — into a warning, and stopped there. Every other failure branch in
that step kept the semantics it was written with when badges were opt-in, where failing loudly
was the right call because the caller had explicitly asked for the feature.

**Why it wasn't caught — and this is the interesting part.** It *was* covered.
`run_step_tests.py` executes this exact step body against a stubbed git remote, and carried an
assertion named **`genuine failure still exits 1`**. The behaviour was not an oversight; it was
pinned by a passing test. The test was written when badges were opt-in, where failing loudly
was correct, and the `v1.21.0` default flip never revisited it — so the suite went on
certifying opt-in semantics for a default-on feature, and its green tick actively discouraged
looking. Changing the code without changing that assertion is what surfaced it.

**Fix.** No badge failure fails the run. The rebase is guarded, and the terminal branch warns,
prints the underlying error on stderr, and exits 0. The information is preserved; it just
stops gating the build. Docs for both workflows now state this as a property, not a footnote.

**Prevention.** The generalisable rule, now stated in both docs: **a cosmetic, default-on
feature may never fail a caller's build.** And the sharper one, from how this hid: **flipping a
default invalidates the tests written for the opt-in era.** A test asserting `exit 1` encodes
"the caller asked for this"; when the caller no longer has to ask, that assertion has to be
re-derived, not inherited. The suite is now updated to assert the new contract, including that
the error is still surfaced. The wider audit found no other fatal path reachable
without opting in — the 22 always-reachable fatal steps are all core-purpose (resolve an image
ref, validate inputs, apply the alerts you asked to apply), and the remaining fatal paths are
gated by a caller's own configuration (`dry_run`, `deploy_target`, `deploy_method`,
`wif_provider`). The audit script is not shipped: it is a one-off structural pass, and a
permanent version would need to model guard semantics well enough to avoid false confidence.

**Left open, deliberately (needs a decision, not a fix).** The badge job *inserts* badges after
the first `# ` heading when none exist, so the first default-branch build after upgrading
commits `chore(ci): update README badges` to a repo that never asked. That is live today for
every caller with `contents: write`. Changing it is a behaviour change for existing callers,
so it is recorded in `TODO.md` rather than decided here.

## 2026-08-11 — The GAR 105-vs-103 delta is a wall-clock boundary crossing, not a logic change (root cause; corrects the earlier correction)

**Closes the open question** left by the "keep-only invariant is not true" entry below.

**What the evidence is.** Both dry-run plans were recovered from the actual runs
(`<consumer-C-org>/project` run `31492420279` at 12:41 on `v1.15.0`, run `31492618604` at 12:43 on
`v1.21.1`) and diffed digest by digest. The two extra entries are:

```
api@sha256:01ce4ed…  tags: []  age_days: 15  reason: untagged>=15d
api@sha256:67a9d23…  tags: []  age_days: 15  reason: untagged>=15d
```

`untagged_max_age_days` is **15**, and the test is `age_days >= 15`. Both images sit
*exactly* on the boundary.

**Why that is a proof, not a hypothesis.** In the earlier run those digests were untagged,
not in the keep-set (the keep-set only ever grew — see below) and not selected, which is
possible only if `age_days < 15` at 12:42. In the later run `age_days == 15`. The threshold is
evaluated against `now` at plan time, and the two plans printed 2m27s apart. They aged past
the cut-off *between the two runs*. Two crossing together is what a single CI build produces:
it pushes both digests within a couple of minutes, so they cross a day-boundary together.

**So the keep-only invariant does hold — for the same input.** Independently checked three
ways: the delete loop and the live-digest collection step are **byte-identical** across the
two tags (`git diff v1.15.0 v1.21.1` touches neither); the keep-set can only grow
(`EFF_SEMVER_COUNT = max(KEEP_SEMVER_COUNT, N+1)`, the sha pass only calls `keep.add`);
and running **both tags' plan code over the same 13 fixtures** gives a delete-set that is a
strict subset at HEAD on every one. The earlier entry's claim — that the invariant is false —
was itself an inference from two numbers, and it was wrong. The measurement it rested on was
sound; the *comparison* was confounded, because the independent variable was not the only
thing that changed between the two runs.

**What this means for a repin proof.** A plan diff across two pins is only meaningful if
nothing else moved, and wall-clock time always moves. Any image within a day of a threshold
can flip between two runs minutes apart. So: a repin dry-run diff that shows only untagged
images at exactly the threshold age is **noise**, not evidence of a behaviour change. A diff
showing tagged images, live digests, or ages away from the boundary is real.

**What shipped.** `tests/fixtures/t23-untagged-age-boundary.json` pins the `>=` semantics at
14.99 / 15.01 days, so the boundary is now asserted rather than remembered. The per-fixture
monotonicity probe already in `run_plan_tests.py` (re-runs each fixture with
`SHA_RETENTION_RELEASES=0` and fails if the window run deletes anything extra) is what
executably guards the keep-only property — it passed throughout, including on the day the
invariant was declared broken. That signal was there and was not consulted.

**Lesson, refined.** "Measure, don't reason" was applied — and still produced a wrong
conclusion, because the measurement did not control its variable. The full form is: measure,
**and hold everything else fixed**, or you have measured the wrong difference.

## 2026-08-11 — Opt-in `node_modules` caching on `ci-node` and `deploy-cloudflare-pages`; Pages gains a separate `install_command`

**What changed.** New `cache_node_modules` input (default `false`) on both workflows: caches
`<working_directory>/node_modules` and **skips the install** on an exact lockfile hit.
`deploy-cloudflare-pages` also gains `install_command` (default `''`, i.e. today's behaviour).

**Why.** `node_cache` is `setup-node`'s cache of `~/.npm` only — npm still unpacks and links
the tree every run, which for a large app is most of the install. `eazyupdates-ui`'s outgoing
GKE workflow caches the tree itself and puts it at ~1.2 GB, so migrating it onto these
reusables as-is would have been a measurable build-time regression.

**Why the skip is mandatory, not an extra.** `npm ci` removes `node_modules` before
installing, so caching the tree while still running the install buys exactly nothing. The
value is entirely in not running the install — which is also the entire risk, because
lifecycle scripts (`postinstall`, `prisma generate`, `husky`, `playwright install`) then never
run. That is why it is opt-in, documented at length, and prints a `::notice::` when it skips:
a silently-skipped install is a miserable thing to debug from a build failure downstream.

**Why Pages needed a second input.** Its default `build_command` is `npm ci && npm run build`
— one string that installs *and* builds — so there was no install step to skip. Rather than
change that default (a behaviour change for every existing caller), `install_command` is
opt-in and empty by default. `cache_node_modules` without it is a **hard error at the top of
the job**: the alternative is deploying a build that quietly never used the cache the caller
asked for, and a wrong "this is cached" belief costs more than a failed run.

**Key design, deliberately strict:**

- **No `restore-keys`.** A prefix fallback restores a tree built from a *different* lockfile
  and then skips the install that would have reconciled it. A lockfile change must be a clean
  miss. (`eazyupdates-ui`'s own version had no fallback either — for the same reason.)
- **Keyed on the version `setup-node` resolved**, not the requested spec, so `lts/*` sliding
  to a new major misses rather than restoring native modules built against the old ABI.
- **Top-level `node_modules` only** — nested monorepo trees are explicitly not covered, and
  the docs say so rather than leaving a caller to discover a half-restored workspace.

**Not tested executably.** `tests/run_step_tests.py` runs `run:` bodies; this change is
`uses:`/`if:` expressions with no shell to exercise. Coverage is actionlint + the doc-example
lint. The behaviour worth asserting — a hit skips the install — needs a real runner.

## 2026-08-11 — Release version sweep automated: doc pins + a `WORKFLOW_VERSION` stamp, enforced twice

**What changed.** `scripts/stamp_version.py` sweeps the release version into both places
it appears: the `@vX.Y.Z` example pins across `docs/` + `README.md` (36 of them), and a new
`WORKFLOW_VERSION` key in each of the 21 reusables' top-level `env:`. CI gains a
`version-sweep` job, and `ci.yml` now also triggers on `v*.*.*` tags. `tests/run_stamp_tests.py`
covers the rewrites. Repo swept to `v1.24.0` — the tag this ships in.

**Why.** Every release since `v1.20.0` needed a manual `perl -pi` over the docs; skipping it
is how 39 pins once sat on twelve different tags. A chore that only a human remembers is a
chore that eventually doesn't happen.

**Why a stamp at all.** A called workflow cannot discover which version of *itself* is
running — a probe on 2026-08-11 established that `GITHUB_WORKFLOW_REF`/`_SHA` describe the
**caller**, and the `github` context carries no `job_workflow_sha` key (actionlint's model
doesn't know it either, and actionlint gates CI). Baking the version in at release time is
the only mechanism left, and it is the prerequisite for telling a caller it is out of date.

**Why two different checks rather than "is the newest pin older than the latest release".**
That phrasing was the obvious one and is wrong: it fails every unrelated PR opened in the
window between a release and its sweep, punishing people who touched nothing. Instead:

- **on PR/push** — `--check` asserts only that the tree agrees with *itself*. No network, no
  release ordering, no false failure.
- **on tag push** — `--check --expect <tag>` additionally asserts the tree agrees with the
  tag being cut. A skipped sweep fails the release, at the one moment it is actually wrong.

The sweep therefore belongs in the PR **before** the tag. Between merge and tag, `main`
advertises a version that isn't released yet; that window is inherent to stamping and is
bounded by the tag guard.

**Deliberately not swept:** the `v1` alias. It is a frozen legacy pointer, so a doc that
names it means it — the regex requires a full `vX.Y.Z` and leaves `@v1` alone (tested).

## 2026-08-11 — `deploy-cloudflare-pages` gains an opt-in, blocking post-deploy smoke check

**Context.** A successful `wrangler pages deploy` means the upload succeeded. It says
nothing about whether the site works. `<consumer-C-org>/web` learned this on **2026-06-29**, when a
stale bundle sat in production with a broken client-routed path and nothing noticed; it
hand-rolled a polling check afterwards, and that check is part of why the repo never
migrated onto this reusable. Six callers had the same gap.

**Decision.** Lift it: `smoke_path` (opt-in), `smoke_expect`, `smoke_status`, and a bounded
retry. Blocking when set — a check that reports without failing would not have caught the
original outage.

**Retry is not optional.** Pages deploys are eventually consistent, so a single request
false-fails on slow propagation. Defaults are 8 attempts at 5s, exiting the moment the
response is healthy rather than always spending the budget.

**The URL default matters more than it looks.** It tests **this run's deployment URL**, so
it verifies the bundle just uploaded. Pointing it at a custom domain is supported but only
correct for production-branch deploys: a preview deploy does not move the custom domain, so
a check against it would test the *previous* release and pass regardless of what shipped —
a check that cannot fail is worse than no check.

**Markers, not hashes.** Documented to use a root element id or `<title>`; hashed asset
filenames change every build.

**Tested.** `run_step_tests.py` runs the shipped body against a stubbed curl: healthy first
response (one request only), 404→404→200 propagation (passes, stops at three), persistent
bad status (fails, exhausts attempts, names the URL), **200 with a missing marker** — the
outage case — and a missing deployment URL failing with an explanation.

**Unblocks** migrating `<consumer-C-org>/web` off `cloudflare/wrangler-action@v4`, a mutable tag on a
workflow holding a Pages deploy token.

## 2026-08-11 — `cleanup-gar-images` unlocks and relocks immutable tags, and fails closed on both ends

> **Partly superseded 2026-08-12** (see the v2.1.0 entry above). "A repository without
> immutability never has its settings touched" is no longer true under the default
> `immutable_tags_policy: enforce`; everything else here still holds.

**Context.** GAR repositories can enforce **immutable tags**, which is how a `:v1.2.3` tag
stays a trustworthy deploy target — nothing can move it to a different digest. Verified
from `gcloud artifacts repositories update --help`: *"Tags cannot be deleted or moved to a
different image digest, and tagged images cannot be deleted."* Untagged versions remain
deletable. So on such a repository this sweep would **half-succeed**: untagged versions
deleted, every aged-out tagged image failing. For a destructive job that is the worst shape
— partial, and repeated weekly.

**Decision.** Detect immutability, unlock, sweep, relock. Automatic: no input turns the
*handling* on, because the sweep either can do its job or cannot, and a flag to half-do it
is not useful. The relock is opt-out (`relock_immutable_tags`, default `true`).

**The unlock window is the whole risk, so the design is built around closing it.**

- **Detect first.** A repository without immutability never has its settings touched.
- **Pre-flight the permission before deleting anything**, via `:testIamPermissions` on
  `artifactregistry.repositories.update` (there is no `gcloud artifacts repositories
  test-iam-permissions` subcommand). Missing ⇒ fail with **nothing deleted**. Discovering
  it mid-sweep is the bad outcome: partial deletions *and* an unlocked repository.
- **Relock under `if: always()`** — the deletion step exits 1 on unexpected failures, and a
  repo left unlocked by a *failed* sweep is a silent loss of the guarantee.
- **Verify by readback, not exit code**, and **fail the job** if the repository is still
  unlocked, printing the exact `gcloud` command. An unlocked repo must never be a quiet
  outcome.
- **`dry_run` never toggles.** Concurrency was already keyed per project+repo, so two runs
  cannot interleave and have one relock while the other is mid-delete.

**Why IAM is the real gate.** Rather than an input deciding whether this workflow may
change repository settings, the service account's permissions decide. A repo whose settings
should not be touched simply does not grant `artifactregistry.repositories.update`, and the
workflow fails with an actionable message. That is harder to get wrong than a boolean, and
it cannot be flipped by editing a caller.

**Opt-out is documented as dangerous, not neutral.** `relock_immutable_tags: false` warns
loudly and prints the re-enable command; the docs say plainly it must not be used in a
scheduled sweep.

**Tested.** `run_step_tests.py` executes the shipped relock body against a stubbed gcloud:
happy path, **update reports success but readback says unlocked** (must fail), update fails
while readback says protected (must pass — trust the readback), genuine failure, and the
opt-out path (warns, touches nothing, exits 0).

## 2026-08-11 — Onboarding retrospective: a generated contract file, an agent guide, and CI that keeps both honest

**Context.** Migrating one app (`eazyupdates-ui`) and repinning four caller repos in a day
produced five failures worth generalising. None were caused by a workflow being wrong; all
were caused by **what a consumer could not discover**:

1. **A shipped example that could not work.** The `v1.20.0` copy-paste example granted
   `contents: read` and called `ci-node`, whose badge job declared `contents: write`. GitHub
   aborts such a run at startup with no logs. `actionlint` cannot see cross-workflow
   permission caps, and the example was prose, so nothing checked it.
2. **A default flip that broke the first real caller.** `update_badges: true` switched
   coverage measurement on everywhere, and a missing report was a hard error (`v1.21.1`).
3. **A documented invariant that was never measured.** "keep-only, so it can only ever
   delete less" was false; a dry-run diff showed 103 → 105 candidates.
4. **Pin drift as the normal state.** 39 example pins across twelve tags, oldest six
   releases behind; `<consumer-A-org>/webapp` frozen at `v1.15.0` by trap 1.
5. **An EOL default.** `node_version: '20'`, three months past end-of-life, reached every
   caller that omitted the input.

**Decision.** Three artifacts, chosen because each attacks a *class* of these rather than an
instance.

**`catalog.json` — generated, CI-verified.** Every workflow's inputs, types, defaults,
required flags, secrets, outputs and per-job declared permissions, derived from the shipped
YAML by `scripts/gen_catalog.py`. A consuming agent reads one JSON file instead of ~7,500
lines of YAML, and the file cannot drift: CI fails when a contract changes without
regeneration. It deliberately **omits the version to pin** — embedding it would recreate the
staleness problem between releases, so `AGENTS.md` tells the reader to resolve the latest
release at read time.

**`AGENTS.md` — the judgement layer.** What `catalog.json` cannot express: which workflow
fits which task, the one-file-per-repo caller shape, and a §4 of traps that each cost real
debugging time (permission caps failing silently, `environment:` being illegal on a caller
job, tokens belonging in `secrets:` not `with:`, static hosts having no runtime config). §5
requires a contract diff before any repin and a **dry-run plan diff** before repinning a
destructive workflow — the direct lesson of failure 3.

**CI that keeps both honest.** Two new jobs: `catalog.json is current`, and
`doc examples are valid workflows`, which extracts every fenced YAML block in `docs/` that
has both `on:` and `jobs:` — 25 of them today — and runs `actionlint` over each. That turns
examples from prose into code. It would not have caught failure 1 (a permission cap is
invisible to a linter), which is exactly why that trap is written out longhand in §4
instead.

**What was rejected.** A `~/.claude/skills/` skill: it would help one operator on one
machine, while the people onboarding are in other repos and other orgs. `AGENTS.md` in the
public repo reaches every consumer's agent and every human, and sits next to the thing it
describes.

**Known gap.** Nothing here detects a *caller* falling behind — the drift report in
`TODO.md` remains the missing piece, and today's work is more evidence it should be built:
every problem above was found by a human noticing, not by a system.

## 2026-08-11 — the `cleanup-gar-images` "keep-only" invariant is not true (correction)

> **Superseded the same day — this entry's conclusion is wrong.** The invariant does hold for
> identical input; the two runs compared here were 2m27s apart and both extra digests had
> aged past the untagged threshold in between. See *"The GAR 105-vs-103 delta is a wall-clock
> boundary crossing"* above for the recovered plans and the proof. Kept unedited below,
> because how the wrong conclusion was reached is the useful part.

**What we claimed.** The 2026-07-27 build-once entry, and `TODO.md` after it, described the
release-relative sha retention added in `v1.17.0` as **keep-only — "so it can only ever
delete less."** That claim was reasoning about the intent of the change, not a measurement,
and it was then used to justify treating `cleanup-gar-images` repins as low risk.

**What a measurement shows.** Repinning `<consumer-C-org>/project` from `v1.15.0` to `v1.21.1`,
dry-run on both pins against the same `backend` repo minutes apart (310 images, 2 live
digests):

| | `v1.15.0` | `v1.21.1` |
|---|---|---|
| kept | 20 | 24 |
| delete candidates | **103** | **105** |

Diffed by digest: **2 digests are in the new plan and not the old, 0 the other way.** A
strict superset. Both additions are untagged `api` images, so the practical risk is low —
nothing tagged, nothing live — but the invariant is wrong, and it was load-bearing.

**Why it matters more than two images.** The claim is exactly what let a repin look safe
without evidence. `TODO.md` separately prescribed a dry-run proof per GAR repo; had that not
existed, this would have shipped on the strength of a sentence someone wrote from intent.
The lesson is the same one `v1.21.1` taught a few hours earlier: **a property that was
reasoned about is not a property that was measured**, and the difference only shows up
against a real caller.

**Action.** The claim is corrected in `TODO.md` with the measured numbers, and repinning a
`cleanup-gar-images` caller now explicitly requires a dry-run plan diff first. The root
cause of the two extra deletions is **not yet established** — the plausible mechanism is
that classifying sha-tagged images against the new window changes which untagged digests
fall outside the protected set, but that is untested. Deliberately recorded as open rather
than papered over.

## 2026-08-11 — Default-on badges must not fail CI for callers without a coverage report (bug fix)

**Symptom.** `<consumer-A-org>/webapp`, repinned to `v1.21.0`, failed its first run:
`::error::coverage summary "coverage/coverage-summary.json" not found`. Install, lint and
test all passed — including the jump to Node 24 — and the run started cleanly, so the
`v1.21.0` permission fix worked. The Coverage step is what failed.

**Root cause.** The Coverage step runs when `coverage_threshold != 0` **or**
`update_badges` is on. Defaulting `update_badges` to `true` therefore switched coverage
measurement on for every caller, and a missing Istanbul `json-summary` was a hard
`::error::` + `exit 1`. That was defensible while badges were opt-in — you asked for badges,
so emit the report — but as a default it fails every caller whose `test_command` does not
produce coverage. Consumer A's is `npm test -- --run`: vitest, no `--coverage`.

**Why it wasn't caught.** When making default-on safe I reasoned through the paths that run
against repos that never opted in, and softened the missing-`readme_path` error for exactly
this reason — then missed the sibling case one step earlier in the same job. The step tests
added in `v1.21.0` covered the push, not the coverage gate. Linting and a green
reusable-workflows CI cannot catch it either: it only appears when a real caller without a
coverage reporter runs.

**Fix.** A missing report is fatal **only when `coverage_threshold > 0`** — an explicit gate
the caller asked for. Otherwise it emits a `::warning::` naming the reporter flag and exits
0; the badge step already omits the coverage badge when no value is available and still
writes the suppression badge. `ci-go` needs no equivalent change: it generates its own
profile with `go test -coverprofile`, so the report cannot be absent, and it only fails on
the threshold.

**Prevention.** `tests/run_step_tests.py` now executes the shipped Coverage body across all
five paths — missing report with and without a gate, present report under and over
threshold, and the value it emits. The broader lesson is recorded in `TODO.md`: flipping a
default turns every previously opt-in error path into a default one, and each needs
re-triaging as "would this be fair to a caller who never asked?"

## 2026-08-11 — README badges on by default; the badge job stops dictating caller permissions

**Context.** `update_badges` shipped opt-in (v1.16.0/v1.17.0) with the badge job declaring
`permissions: contents: write`. That declaration is static — permissions cannot be
conditional — and GitHub validates a **called** workflow's permissions against the caller
**at startup, before any job-level `if:` is evaluated**. So a caller granting
`contents: read` failed the entire run with `startup_failure` and no logs, *even with
`update_badges: false`*. `<consumer-A-org>/webapp` hit this on a real upgrade and froze at
`v1.15.0` with a comment explaining why; the copy-paste example shipped in `v1.20.0` had
the same defect, patched in `v1.20.1`.

**Decision.** Badges default to **on** (opt out with `update_badges: false`), and the
permission trap is removed first — flipping the default before fixing it would have broken
every caller that had not granted write, which is most of them.

**Three changes make default-on safe.** The workflow-level `permissions: contents: read`
is gone and the badge job declares nothing, so it **inherits whatever the caller granted**;
the build/test jobs declare `contents: read` explicitly, so least privilege is unchanged
where it matters. The push then degrades: a permissions rejection emits a `::warning::`
naming both the fix and the opt-out, and exits 0. And a missing `readme_path` became a
warning-and-skip instead of `::error::` + exit 1 — defensible when someone opted in,
unacceptable when the feature runs against repos that never asked.

**Insert, not update-only** (user's call). Badges are inserted after the first `# ` heading
when absent, so the first upgrade lands a `github-actions[bot]` commit on callers' default
branches. Update-only was the conservative alternative and was rejected: it would mean the
feature never reaches anyone who has not already opted in, which defeats defaulting it on.

**The degradation is tested, not asserted.** `tests/run_step_tests.py` gained cases that
execute the shipped `Commit + push` body against a stubbed git: clean push, read-only token
(exits 0, warns, names `contents: write` and the opt-out, does not retry), concurrent-push
rebase-and-retry, genuine failure (still exits 1, error surfaced), and no-change. It also
asserts the `ci-node` and `ci-go` bodies are byte-identical, since the two silently drifting
is the likely way this regresses.

## 2026-08-11 — Private npm registry auth on `ci-node` + `deploy-cloudflare-pages`, delegated to `setup-node`

**Context.** Planning the `zopsmart/eazyupdates-ui` migration from GKE/nginx to Cloudflare
Pages surfaced the first hard blocker to reusing our own CI/deploy workflows: the app
depends on `@zopsmart/zs-components`, published to GitHub Packages. Its existing workflow
hand-writes `~/.npmrc` with a PAT before `npm ci`. Neither `ci-node` nor
`deploy-cloudflare-pages` could authenticate to any registry, so the caller could not have
been migrated at all — a capability gap, not a preference.

**Decision.** Add `npm_registry_url` + `npm_registry_scope` inputs and an optional
`npm_auth_token` secret to both workflows, and wire them to `actions/setup-node`'s
`registry-url` / `scope` inputs plus a step-level `NODE_AUTH_TOKEN`. Ships as `v1.20.0`.

**Why a secret, not an input.** `workflow_call` **inputs are not masked in logs**; secrets
are. A token passed as an input would be one `set -x` or a verbose npm error away from
appearing in a public run log. The registry URL and scope are not credentials and stay
inputs.

**Why delegate to `setup-node` rather than write `.npmrc` ourselves.** We already depend on
the action, and its behaviour was verified at our pinned SHA (`8207627…`, v7.0.0) rather
than assumed: `src/main.ts:65-67` only calls `configAuthentication` when `registry-url` is
non-empty, and `src/authutil.ts` writes `$RUNNER_TEMP/.npmrc` containing
`//<host>/:_authToken=${NODE_AUTH_TOKEN}` plus `@scope:registry=<url>`, exporting
`NPM_CONFIG_USERCONFIG`. The token is expanded by npm at install time, so setting it as
step-level `env:` works even though `setup-node` ran earlier. Owning that file ourselves
would mean owning yarn/pnpm compatibility too, for no gain.

**That guard is what makes this non-breaking**, and it is the reason the defaults are empty
strings rather than anything cleverer: an existing caller that passes neither input gets a
runner state byte-identical to before — no `.npmrc`, no `NPM_CONFIG_USERCONFIG`. The added
`NODE_AUTH_TOKEN: ''` on the install step is inert, since nothing references it unless a
registry was configured (and npm errors on *unset* config references, not empty ones).
`ci-node` gained its first `secrets:` block; a `required: false` secret is invisible to
existing callers, including those using `secrets: inherit`.

**Placement of the token differs by workflow, deliberately.** `ci-node` has a dedicated
install step, so the token goes there and nowhere else. `deploy-cloudflare-pages` has no
install step — its `build_command` defaults to `npm ci && npm run build` — so the token
goes on the build step. Narrower is better: a token on a step that never installs is
exposure without purpose.

**Also in this tag: the default `node_version` moves `20` → `24`.** Node 20 reached
**end-of-life on 2026-04-30** (verified against `nodejs/Release`'s `schedule.json`, not from
memory), so the default was handing every caller that omits the input a runtime with no
security patches — and the docs were teaching it, with `'20'` in four examples. 24 is the
active LTS (EOL 2028-04-30); 22 remains supported until 2027-04-30 for anyone who wants a
smaller jump.

Strictly, changing a default is behaviour-affecting rather than a contract change, which
argues for a major. It ships in a minor because the blast radius was measured, not assumed:
of the migrated callers, **only `<consumer-B-org>/website` omits `node_version`, and its
`build_command` is `'true'` — it never executes Node.** Every other Pages/CI caller pins
`'22'` explicitly and is unaffected. Callers who genuinely need the old runtime can pin
`node_version: '20'`, though they should not. Called out in the release notes.

**Shipped alongside, in the same tag:** a copy-paste **CI + stage + prod** example in
`docs/deploy-cloudflare-pages.md`, and a sweep of **every** example pin in `docs/` and
`README.md` to `v1.20.0`. The sweep is the more consequential of the two: all 39
`uses: …@vX.Y.Z` lines were spread across twelve tags, the oldest `v1.4.0` — six-plus
releases behind — so a reader copying almost any example silently adopted a stale input
contract. That is the same drift the 2026-07-27 caller repin found in real repos, and the
docs were quietly teaching it. The example is checked, not just written: its YAML block is
extracted, parsed and run through `actionlint` clean.

The single-workflow shape it documents is deliberate. Callers wanting "one workflow for
CI/CD" get it by composing `ci-node` and `deploy-cloudflare-pages` as two jobs joined by
`needs:` — **not** by adding test/lint inputs to the deploy workflow. Gates chained into
`build_command` (as two fleet callers do today) collapse into one opaque step with no
coverage gate, no service containers and no per-stage reporting, and do nothing on pull
requests, where you want the gates but must not deploy. `needs:` is a real dependency;
`&&` in a shell string is not.

**Known limits, documented rather than engineered around.** `setup-node` writes exactly one
registry line, so a repo pulling scoped packages from two private registries must still
hand-roll `.npmrc`; and because its file is the npm *user* config, a repo-committed
`.npmrc` outranks it. Generalising to multiple registries is in `TODO.md`, deliberately
deferred — no caller needs it, and the moment we support a list we are back to owning the
file. For GitHub Packages the token needs `read:packages` and must be a PAT when the
package lives in a different repo than the caller; `GITHUB_TOKEN` does not reach it.

## 2026-07-28 — `promote-image` races the build it promotes from: bounded `source_wait_seconds`, plus the first executable `run:`-body tests (bug fix)

**Context.** The build-once model (see the 2026-07-27 entry) splits what used to be one
job into two independent workflow *runs*: a push to `main` builds `:<sha>`, and a release
tag promotes it. Nothing connects them — `needs:` cannot span runs — so the handoff is
ordered only by wall-clock luck. Cutting the release in the same breath as the merge (the
normal human motion, and what a release-on-merge automation does by construction) lands
the promote first, and it fails on a healthy build.

### RCA

**Symptom** — a release tag cut right after a merge fails in `promote-image` with
`source image not found: …:<sha>`. Re-running the same release minutes later succeeds
with no code change, which is the signature of a race rather than a config error.

**Root cause** — the source-image preflight was a *single* `gcloud container images
describe` (`promote-image.yml`, "Retag" step). It encodes an assumption the architecture
does not provide: that the build for this commit has already pushed by the time the
promote starts. Splitting build from promote into separate runs removed the ordering
guarantee that the old single-job build-and-deploy had, and the preflight was never
revisited — a contract mismatch introduced by the build-once split, not a bad line.

**Why it wasn't caught** — three gaps compounded. (1) The build-once rollout is still
pre-pilot (`TODO.md`: no repo converted yet), so the two-run handoff had never run
against a real registry. (2) A race only reproduces under a specific interleaving; the
happy path is indistinguishable. (3) Nothing in CI could *execute* a `run:` body —
actionlint/shellcheck lint the script but never run it, the gap `TODO.md` already
recorded after the `deploy-cloud-run` Summary bug shipped the same way.

**Fix** — a new `source_wait_seconds` input (default `0` = probe once and fail, the
historical behaviour). When set, a "Wait for source image" step polls for `:source_tag`
with 10s → 20s → 30s-capped backoff, clamped so the last sleep cannot overshoot the
budget, and probes once more *after* the deadline. Exhausting the budget fails with a
message naming the image, the budget, and the build run to go look at — the actual
diagnosis, since after the wait a missing image means the build failed, not that it was
slow. `timeout_minutes` is validated against the wait up front: a budget the job timeout
cannot accommodate is a config error, not a mysterious cancellation. The wait is skipped
under `dry_run` (a plan should report presence, not block on it), and the immediate
failure path now names `source_wait_seconds` in its error.

**Prevention** — `tests/run_step_tests.py` plus a `step-bodies` CI job: it extracts a
named step's `run:` script from the shipped YAML and executes it under `bash -eo
pipefail` against stubbed `gcloud`/`date`/`sleep`, with time faked so the backoff
schedule is asserted exactly and the suite is instant. Mutation-checked — removing the
30s cap or the budget clamp each turn the suite red. This closes the `TODO.md` item
"CI cannot execute a workflow *step*" for any body worth covering, not just this one.

**Why wait on the artifact, not on the build run.** The alternative was polling the
GitHub API for the workflow run on the same SHA, which fails fast (seconds) when the
build *failed* instead of burning the whole budget. Rejected: it couples `promote-image`
to a caller-supplied workflow filename and job naming, and it asserts the wrong thing —
the retag needs the image to exist, and "a run succeeded" is a proxy for that, not the
thing itself. Waiting on the artifact stays correct no matter which workflow, trigger, or
repo produced it, which is what "callers own their trigger" demands. The cost is bounded
and paid only on the failure path.

**Not fixed here (caller-side).** A caller that would rather not wait at all can gate the
tag on the build with `workflow_run` instead of `push: tags` — documented in
`docs/promote-image.md` as the alternative, not adopted as the default because it is
per-repo boilerplate across all five repos and re-derives the tag from the run payload.

Ships as **`v1.19.0`**, together with the `run-db-job`/`docker_target` entry below —
one tag, both additive, defaults preserve today's behaviour. (`v1.18.0` is already cut
against the `min_value_length` secrets work; `v1.16.0` remains claimed by the badges
work.) The two are unrelated in subject but land on `main` in the same merge, and semver
here tracks the input contract, not the topic.

## 2026-07-28 — `run-db-job` built; `docker_target` added; the runner-side prebuild hook deliberately left out

**Context.** Driven by the `<consumer-B-org>/api` conversion — the last of the five in the
build-once rollout and, per `TODO.md`, the hardest: it drives three Cloud Run resources
off one image. Auditing what that caller actually needs turned up **fewer** gaps than
expected, and one input we chose not to add.

**Two of the four apparent gaps needed no change here.**

- *Three resources off one image.* `deploy-cloud-run` already exposes `service_url` as a
  workflow output, so a caller chains eventworker → api with
  `needs.<job>.outputs.service_url`. Multi-service orchestration is caller-side
  composition, not a missing feature.
- *Post-deploy health assertion* (poll `/…/health` until it reports the deployed tag).
  Caller-side. The library has no business knowing an app's health-check shape.

**Built: `run-db-job`.** Converge a Cloud Run **Job** from an already-built image, then
execute with `--wait`. Already on `TODO.md` under "Reusables still to build". Design
notes worth keeping:

- **Create-or-update, not create-then-ignore.** `describe` picks the verb, so a fresh
  project needs no bootstrap and re-runs are not errors.
- **A non-zero task exit fails the workflow.** That is the entire value — it lets a
  caller gate the service roll on `needs:` so a new revision never meets a schema it
  predates.
- **Failure diagnostics are part of the contract.** `gcloud run jobs execute` reports
  *that* an execution failed, never why, so the workflow prints the execution status and
  a Logs Explorer link. It also names the empty-log case explicitly — a batch binary
  wired to a discarded logger is indistinguishable from a silent crash (cost a caller
  ~1h on `<consumer-B-org>/api` v0.0.7).
- **No `jgd_commit` stamp, no GitHub Deployment record** — deliberately unlike
  `deploy-cloud-run`/`promote-image`/`rollback-service`. Forward-only reads an
  environment's live commit from what its *services* serve; a one-shot Job is not "live",
  so stamping one would write a second, conflicting answer into that baseline.
- Ordering (migrate → service) stays in the caller via `needs:`, consistent with how
  pre-deploy gates are already expressed.

**Added: `docker_target`** on `deploy-cloud-run` — a passthrough to
`build-push-action`'s `target:`, default `''`, which is what the action already assumes
(last stage). For Dockerfiles carrying several leaves.

**Not added: a runner-side prebuild hook — and this is the substantive call.**
`<consumer-B-org>/api` compiles Go on the runner and `COPY`s the binary into a `app-prebuilt`
stage, because BuildKit cache mounts are not exported by `cache-to: type=gha`, so an
in-image `go build` starts cold every run. A reusable workflow is a separate job that
does its own checkout, so that binary cannot cross the boundary — supporting it means
either a Go toolchain step in this workflow (`prebuild_run:` can't reach
`actions/setup-go`'s cache, which is the whole point, so it degrades to a typed
language input) or an artifact-transport pair of inputs.

Rejected for now on three grounds. **(1)** Language creep: `deploy-cloud-run` is
deliberately language-agnostic, and `ci-go`/`ci-node` are where language knowledge
lives. **(2)** Correctness moves out of reach: with caller-supplied shell this workflow
cannot verify the artifact matches the Dockerfile's target platform, and a `GOARCH`
mismatch builds clean and dies on Cloud Run with `exec format error`. **(3)** The premise
is unmeasured — the caller's on-runner build currently takes 111–116s, not the ~27s it
was designed around, because `actions/setup-go` reports an exact cache hit and therefore
never re-saves, freezing a build cache compiled with different flags. Under build-once
that compile also moves off the release path onto `main` pushes.

So: fix the cache on the caller side, measure, and only then decide. If runner-side
compilation proves worth preserving, the shape to add is **artifact transport**
(`prebuilt_artifact` + `prebuilt_path`) — the one that doesn't teach a cloud-deploy
workflow about programming languages. Adding an input to a shared library on a
projection is how the caller got here in the first place.

**Compatibility.** Both changes are additive with defaults that reproduce current
behaviour, and every caller pins a tag, so nothing moves until a caller repins.
*Caveat:* the consumer list was **not** fully enumerated — `gh search code` returns
nothing for the private orgs, and only two callers were confirmed directly
(`<consumer-C-org>/core` @v1.17.1, `<consumer-B-org>/image-service` @v1.15.0). Additive-only is what
makes that acceptable rather than verified.

Ships as **`v1.19.0`**, in the same tag as the `promote-image` race fix above.

## 2026-07-27 — `deploy-cloud-run` Summary step fails a successful job when there is no service URL (bug fix)

Ships as **`v1.17.1`**. Found by the first real `build_only` run (`<consumer-C-org>/core`), not by CI.

**Symptom.** The `build_only` job built the image, pushed it, and set its `image` output — then
the job went red. The failing step was `Summary`, after all real work had succeeded. The image
`api:48cf1c6a…` was in Artifact Registry and correct; only the reporting step failed, so a
working pipeline looked broken and the dependent `promote` job would not run.

**Root cause.** The step ends with

```bash
{ …; [ -n "${URL:-}" ] && echo "- Service URL: $URL"; } >> "$GITHUB_STEP_SUMMARY"
```

The `{ … }` group is the **last statement in the script**, so the script's exit status *is* the
group's, and the group's status is that of its last command. With `URL` empty the trailing
AND-list evaluates false and returns 1 → the step exits 1.

This is **not** `set -e`. `set -e` explicitly exempts a command inside an AND-list, and the first
attempt to reproduce it appeared to pass — because that test had another statement after the
group, which masked the real mechanism. Same construct, opposite result, purely from position.
The reproduction only became faithful once the group was genuinely last.

**Why it was not caught.** `actionlint`/shellcheck do not flag a trailing AND-list (it is valid
and often intentional), and this repo has no way to execute a workflow step — the new fixture
harness covers the `cleanup-gar-images` plan logic only. More to the point, **the bug needs
`URL` to be empty, and before `build_only` that only happened under `dry_run: true`** — a path
nobody had exercised on this workflow. So `build_only` did not introduce the defect, it made a
latent one reachable on the normal path. `dry_run: true` was already silently broken.

**Fix.** Use `if [ -n "$URL" ]; then … fi` so the group's final command always succeeds.
Structural, not a `|| true` suppression: `|| true` would have hidden a real failure in the same
position later.

**Fixed alongside, same block:** `- Mode: \`$MODE\`${DRY_RUN:+ (dry run)}` always printed
"(dry run)", because `DRY_RUN` holds the *string* `false`, which is non-empty. Every summary this
workflow has ever written claimed to be a dry run. It was on the TODO as cosmetic; it is in scope
now because the line was being rewritten anyway.

**Prevention.** The general rule, worth applying beyond this step: **a `{ … } >> $GITHUB_STEP_SUMMARY`
group must not end in a bare conditional.** Two sibling instances were checked —
`manage-config-secrets.yml:361` and `sync-bundle-key.yml:145` — and both are safe: each sits
inside a `while` loop with further statements after it, so neither is the script's last command.
No change needed there. What is still missing is any ability to execute a step in CI; the fixture
harness only reaches embedded Python. Logged in TODO.md.

## 2026-07-27 — Secret-distribution workflows refuse values too short to be a credential

Ships as **`v1.18.0`** (`v1.16.0` is claimed by the unreleased `ci-go`/`ci-node` badges work,
`v1.17.0` by build-once/promote-to-prod).

`sync-bundle-key.yml` and `manage-config-secrets.yml` both validated `payload_json` as
"non-empty JSON object" + "every value is a string" and nothing else. Those two checks are
satisfied by the literal string `-`.

That is not hypothetical. A consumer A rotation run in May 2026 **succeeded** while distributing
exactly that value as the R2 credentials; it sat in the `app-secrets` bundle for two months and
surfaced only as the 2026-07-26 object-storage outage. Every layer behaved "correctly" — the
workflow distributed what it was given, Cloud Run mounted it, the app read it. Nothing along the
path had an opinion about whether the value could possibly be a credential.

**New input `min_value_length`, default `8`**, on both workflows: any payload value shorter than
the floor fails the run before anything is written or rolled.

- **Default is on, not off.** An opt-in guard protects only the caller who remembers to opt in,
  which is never the caller who is about to ship a placeholder. Consumers pinned to `v1.15.0` are
  unaffected until they repin, so nothing breaks silently — the floor arrives as a deliberate
  version bump, and `min_value_length: 0` is the documented escape hatch for a caller with a
  legitimately short value.
- **8 characters**, matching the floor consumer A's api already enforces at boot (`mustCredEnv`), so
  the distribution path and the consumption path agree rather than each inventing a threshold.
- **The error names the KEY, never the value.** Values are masked secrets; printing a too-short
  one to the run log to explain the failure would be its own leak.
- **Length only — no placeholder pattern-matching.** A denylist of `-`, `changeme`, `TODO` is
  unbounded and gives false confidence. Length is a crude but total check: it cannot be argued
  with, and every real credential clears it.

This does not make a *wrong-but-plausible* credential detectable — a revoked or mis-scoped key is
still well-formed and still distributes. That case is covered downstream by the consumer's boot
probe, not here.
## 2026-07-27 — build-once/promote-to-prod: `build_only`, release-relative GAR retention, and the first tests in this repo

Ships as **`v1.17.0`** (`v1.16.0` is already claimed by the unreleased `ci-go`/`ci-node`
badges work).

**The defect, restated.** The premise going in was that the container repos double-build —
once for stage, once at release. They do not. All five (`<consumer-B-org>/api`,
`<consumer-B-org>/image-service`, `<consumer-C-org>/gateway`, `<consumer-C-org>/core`, `<consumer-A-org>/api`) are a single
`deploy.yml` triggered only on `push: tags`, and there is no stage. The real problem is worse
than a wasted build: **the artifact that ships to production is built at release time, from
source, and has never run anywhere before production.** A re-run or a re-cut tag produces
different bytes than whatever was reviewed — base-image drift, dependency resolution,
`GOPROXY=direct` fallbacks. So the fix is not "stop rebuilding", it is "move the build to
merge-on-`main` and make the release a retag".

**`build_only` on `deploy-cloud-run`.** `deploy_mode` was `update-image | deploy` — both
deploy — so there was no way for `main` to publish `image:<sha>` using the shared build path.
`build_only: true` pushes and stops. It deliberately mirrors `promote-image.yml`'s existing
`deploy_target: none` so the two reusables read as symmetric halves of one flow rather than
two unrelated escape hatches. `service` became optional (validated at runtime: required unless
`build_only`), and `build_only` runs key concurrency per-commit instead of per-service — a
`main` build must not serialise behind a production roll of the same service.

**GAR retention had to change first, and it was the part that could lose data.** Under
build-once the `:<sha>` image *is* the promotion source, but `cleanup-gar-images` treated it as
an ordinary tagged image and deleted it on `tagged_max_age_days` alone; nothing in the keep-set
(live digests + N recent semvers + `keep_tags`) protects an unpromoted build. Shipping
`build_only` without this would have introduced a silent, cycle-time-dependent failure: a slow
release destroys the artifact the release is supposed to promote. New rule, per package: keep
sha images newer than the `sha_retention_releases`-th most recent release.

**Ordered by time, not semver precedence — this is the non-obvious call.** A sha image carries
no semver, so the boundary comparison is time-based no matter what; the only question is how the
*releases* are ranked. Semver ranking breaks on backports: `v3.0.0` released 100 days ago plus a
freshly cut `v2.9.0` would rank `v2.9.0` second and put the boundary at *today*, deleting a
genuine unpromoted `main` build from 60 days ago. Time ordering keeps it. Encoded as fixture T7
so the reasoning survives as an executable regression guard, not a comment.

**Implemented as a keep-only pass, and that structure is the point.** The block may only
`keep.add(...)` — it never appends to `to_delete`, never removes from `keep`, and runs before the
delete loop. This makes "never deletes more than today" true *by construction* rather than by
case analysis, which is what let it ship **on by default**: enabling it can only ever delete
less. Off-by-default would have left silent-destruction as the default behaviour for anyone
adopting build-once. `sha_retention_releases: 0` reproduces the old delete-set exactly (fixture
T13). Timestamps are asymmetric on purpose — `newest()` on the sha side, `oldest()` on the
boundary release — so every ambiguity resolves toward keeping. `buildTime` is excluded because
reproducible builds report 1970-01-01, which would pin every boundary to the epoch.

**Rejected: making window membership sufficient to delete.** Falling outside the window is *not*
grounds for deletion; age is still required. The AND is what preserves monotonicity — without it,
a package that cuts two releases in a day would immediately widen its own delete-set.

**Known asymmetry, documented rather than fixed:** a package with fewer than
`sha_retention_releases + 1` releases has no boundary, so *every* sha image is kept regardless of
age. There is nothing to prove such a sha was superseded. A package that never releases will
accumulate; the doc says to set `sha_retention_releases: 0` there.

**Also fixed while in this code: a latent crash, confirmed by running it.** `semver_imgs.sort()`
compared `(updateTime, version)` tuples, so a single image missing `updateTime` raised
`TypeError: '<' not supported between 'NoneType' and 'str'` and aborted the entire sweep — not a
hypothetical, reproduced against the old code as fixture T18.

**First tests in this repo, and the shape was forced.** The delete-plan algorithm is ~120 lines
of Python inside a `python3 <<'PY'` heredoc that `actionlint`'s shellcheck does not enter — the
code deciding what gets permanently deleted from a registry was entirely unlinted and untested.
It cannot move to `scripts/*.py`: every `actions/checkout` in a reusable workflow checks out the
**caller's** repo, so a script shipped here would not exist at runtime. (Same trap as the
local-composite-action finding recorded 2026-07-15.) So `tests/run_plan_tests.py` **extracts the
heredoc from the workflow file and executes that exact source** against synthetic registries via
a new `PLAN_FIXTURE` env seam. No duplicated algorithm, therefore no drift — if the workflow
changes, the tests test the change.

**The suite was mutation-tested, not just written.** Seven deliberate mutations were injected
into the extracted source (revert the sort fix, rank by semver, disable the pass, flip
`newest`/`oldest` on either side, off-by-one the boundary, drop the `EFF_SEMVER_COUNT` floor,
fail-open on a bad regex); the first pass caught only 5 of 7, and fixtures T21 (divergent
per-field timestamps) and T22 (`keep_semver_count` below the floor) were added specifically to
close the two gaps. Asserting a green suite without checking it can fail would have proved
nothing. The runner additionally re-runs *every* fixture with `sha_retention_releases: 0` and
asserts the window run never deletes anything the legacy run would not — the keep-only invariant
checked structurally rather than case by case.

**Fail closed on a bad `sha_tag_pattern`** (`::error::` + exit 1) rather than silently disabling
the window, matching the existing "zero live digests ⇒ abort" stance. A typo'd pattern that
quietly turned protection off is exactly the failure mode this rule exists to prevent.

## 2026-07-27 — `DECISIONS.md` restructured: index + age-based archive (no deletions)

**Change.** Added a `## Index` (one line per entry, newest first, anchor-linked) at the top of
`DECISIONS.md` and moved the 10 entries older than 2026-07-14 into a sibling
`DECISIONS-ARCHIVE.md`. The index lists archived entries too, behind a `<details>` fold, so it
remains the single answer to "what decisions exist?". Doc maps updated to say *navigate via the
index, never `cat` the file*.

**Why.** The log had reached 1129 lines / 72 KB (infra-provisioning: 712 / 51 KB). At that size
the default read is ~18k tokens, so any agent or human who opens it to append one entry pays for
the entire history — and the newest entries, the ones most likely to matter, are the furthest
from the top. This was measured, not assumed: a review of what consumed context in the
2026-07-27 session put full reads of these two files second only to an unbatched fleet audit.

**Nothing was deleted, and that was the constraint.** The split is by age only; both files are in
the working tree and both are greppable. Verified mechanically rather than by eye: all 20 entries
in each repo were parsed before and after and compared body-for-body — 0 missing, 0 modified.
"It's still in git history" was explicitly rejected as a substitute — an archived file is
greppable by the next agent, a deleted one is only recoverable by someone who already knows to
look for it.

**Rejected: splitting by version or by topic.** Every entry here is from a single month, so a
year-based split does nothing, and a topic split would force a judgement call on every future
entry and break the chronological narrative that makes reversals ("this corrects the same-day
decision above") legible. Age is the only axis that needs no ongoing decisions.

**Tradeoff.** Two files instead of one means a `grep` for a decision must cover both, and the
index needs updating whenever an entry is added. The index is cheap to maintain and the archive
threshold is intentionally coarse — expect to re-split roughly annually, not per release. The
generalised rule (index at ~400 lines, archive at ~600) is recorded in the `decision-log` skill.

## 2026-07-27 — Fleet-wide caller repin to `v1.15.0`, driven by an annotation sweep

**Change.** Repinned every `Just-Git-Dev/reusable-workflows` caller across the platform to
`@v1.15.0` — 26 `uses:` lines in 8 repos, pin-only, **all merged**: `<consumer-B-org>/project#28`,
`<consumer-B-org>/api#27`, `<consumer-B-org>/ui#7`, `<consumer-B-org>/image-service#5`, `<consumer-B-org>/admin-ui#2`,
`<consumer-B-org>/website#2`, `<consumer-A-org>/project#23`, `<consumer-C-org>/project#3`. **`quizzing-pro/api`
deliberately excluded — see below.**

**Why.** A sweep of check-run *annotations* (not just conclusions) over the last 3 runs of
every caller workflow surfaced recurring `Node.js 20 actions are deprecated` warnings on
`ci-go`, `neon-backup`, `deploy-cloud-run`, `deploy-cloudflare-pages` and
`deploy-cluster-keyed` jobs. Every instance traced to a **stale caller pin, not a defect in
the reusable**: `main`/`v1.15.0` already carries the Node-24-era versions
(`checkout@v7.0.1`, `setup-go@v7.0.0`, `setup-node@v7.0.0`, `upload-artifact@v7.0.1`,
`build-push-action@v7.3.0`, `wrangler-action@v4.0.0`). Four of those six arrived in the
Dependabot group bump #18; `upload-artifact@v7.0.1` came in #4 (`3358d35`) and
`wrangler-action@v4.0.0` in #3 (`818c957`) — all six are present at the `v1.15.0` tag.
**18 of the fleet's 27 caller `uses:` lines** were still on `@v1.4.0`/`@v1.5.0`. GitHub
forces Node 24 as the default on 2026-06-16 (already in effect — the annotations say
"being forced to run on Node.js 24"); removal of the Node 20 runtime is announced only as
"later in the fall of 2026", with no firm date. Either way this had a deadline attached.

**The deeper problem this exposes: pin drift is invisible.** Nothing in this repo or the
caller repos notices that a caller is six releases behind — the annotation sweep was manual
and ad hoc. Callers silently miss fixes for months; `bootstrap-alerts`' failure-isolation fix
and `deploy-cloud-run`'s unquoted-`extra_deploy_flags` word-splitting fix were both shipped
and both unconsumed by repos that needed them. Filed in `TODO.md` as a candidate for a
scheduled cross-org pin-drift report.

**Compatibility was proven, not assumed.** Before touching anything, the
`on.workflow_call` `inputs`/`secrets` block of each reusable was parsed at the caller's
current pin and at `v1.15.0` and diffed: no removed inputs, no removed secrets, no newly
required inputs, for all 22 (workflow, old-pin) pairs checked — the 17 distinct pairs actually
repinned, plus `quizzing-pro`'s 4 held-back pairs and the <consumer-C-org> `@v1` pair. This mattered
concretely — `ci-go`'s
`github_token`→`go_private_token` secret rename (v1.11.0) is a real breaking change for any
caller in the `v1.6.0`–`v1.10.0` window; the check confirmed our callers sit at `v1.5.0` and
`v1.11.0`, i.e. either side of it, so none are affected. Guessing here would have broken
`<consumer-B-org>/api`.

**What is *not* proven:** contract compatibility is static. Runtime behaviour on `v1.15.0` is
only exercised by each workflow's next real run. This is stated in every PR body rather than
implied. Several of these are rotation workflows that run rarely or (see below) never.

**Chose `v1.15.0`, not "wait for `v1.16.0`".** `v1.16.0` is gated on the README-badges
dogfood landing in `quizzing-pro/api#2045`, which is itself gated on human merge. Coupling a
deadline-bearing Node-20 fix to an unrelated release gate would have held 26 pin lines hostage to
one PR. The badges work reaches these callers on the next sweep.

**`quizzing-pro/api` held back on purpose.** Its references to 4 distinct reusables
(`ci-go`, `deploy-cluster-keyed`, `manage-config-secrets`, `promote-image`) are at
`@v1.11.0`, but its `main.yaml` is concurrently edited by the open `#2045` (which pins the
`ci-go` job to SHA `3d60a0d`, the squash-merge of #22 on `main`, as the badges dogfood) and
`#2041`. Repinning that file now would conflict with the
very PR that unblocks `v1.16.0`, and would move a live GKE prod deploy/promote path in a
drive-by chore PR. It gets repinned to the tag as part of the `v1.16.0` cut instead.

**A mutable ref was hiding in the fleet.** `<consumer-C-org>/project`'s `cleanup-gar-images.yml` was
pinned to **`@v1`** — the frozen legacy alias this repo's own consumer rule says never to point
new callers at. `v1` resolves to `b96d0e3`, the *original* 5-workflow commit, so that caller had
been running the first-ever version of `cleanup-gar-images` continuously, and would have silently
changed behaviour the moment anyone moved the alias. Now `@v1.15.0`. This is the exact failure the
"pin an exact `vX.Y.Z`" rule exists to prevent, and it survived undetected in a live caller —
further argument for the automated drift report filed in `TODO.md`, which should flag mutable refs
as well as stale ones.

**Process note — the first sweep was incomplete, and that is the point.** The initial pass
enumerated `Just-Git-Dev`, `consumer B`, `<consumer-A-org>`, `<consumer-D-org>`, `quizzing-pro`, `zop-mannai`
and **missed the `<consumer-C-org>` org entirely**, despite <consumer-C-org> being one of the three projects
`infra-provisioning` onboards. It was caught only because a human named it. A hand-maintained
org list is exactly the wrong source of truth for a fleet audit; the drift report should derive
its org list from something authoritative (e.g. `infra-provisioning/projects/*` plus the CF/GitHub
target configs) rather than from whatever was typed that day.

**Also found, not fixed here** (logged to `infra-provisioning/TODO.md`): `rotate-cloudflare-token`
warns that consumer B's CF token lacks `Pages -> Edit`, `R2 -> Edit` and `Workers Scripts -> Edit`
(three HTTP 403s) while the job still reports success; and four rotation workflows have **never
been run at all**, so their IAM paths are unproven in either direction.

## 2026-07-27 — `ci-go`/`ci-node`: opt-in README badges close the last test-and-lint parity gap

**Change.** Both `ci-*` workflows gained a default-off `update_badges` path (plus
`readme_path`, `badge_branch`; `ci-node` also gained `coverage_threshold` +
`coverage_summary_path`, which it had no coverage plumbing for at all). When on, a
third `badges` job rewrites shields.io Coverage + suppression-count badges into the
caller's README and commits the change back on default-branch pushes.

**Why.** `ci-go.yml`'s own header claims it "match[es] zopsmart/workflows test-and-lint
so callers lose nothing on migration". Reading the legacy source rather than a summary
of it showed that was not true: `zopsmart/workflows/.github/workflows/_test-go.yaml`
lines 264-318 install `gobadge`, rewrite the README, count `nolint`s, commit and push —
and `zopsmart/hiring-portal-api`'s README line 3 is exactly those two badges, baked into
the committed markdown. A case-insensitive grep for `badge`/`nolint` across this repo
returned zero hits. A caller migrating off legacy would have silently lost a visible
feature; that blocks the stated goal (`docs/convergence-audit.md`) of dropping
`zopsmart/workflows` entirely.

**This is not hypothetical — a caller has already regressed.** `quizzing-pro/api` was
migrated onto `ci-go.yml@v1.11.0` (its `main.yaml` now mentions `zopsmart/workflows` only
in comments), and its README still carries `Coverage-90.3%` and `nolint_count-78` —
numbers **frozen at the moment of migration**, because nothing has updated them since.
By contrast `quizzing-pro/engine`, still on `zopsmart/workflows/test-and-lint.yaml@main`,
has a badge that is still live. The gap is already costing us on the exact repos the
convergence effort has touched, and it worsens silently with every further migration.
`quizzing-pro/api` is therefore the dogfood target: it is already on our `ci-go`, it has
both badge shapes present (exercising the replace-in-place path against genuine legacy
markup), and its `nolint` count will visibly drop from 78 under the narrower grep —
making deviation 3 below observable rather than merely asserted.

**Options weighed.** (a) A **status/pass-fail lint badge** — cheaper, but not what
legacy produced; a repo migrating would see its `nolint_count-7` badge become something
else. Rejected for parity. (b) A **gist/endpoint badge** (dynamic JSON in a gist,
shields.io `endpoint` URL) — no write access to the caller's repo needed, so branch
protection is a non-issue. Rejected because it changes the README contents on migration
(the URL is different), needs a gist + a PAT with `gist` scope per org, and puts the
badge's availability behind a second service. (c) **Commit-back**, chosen: identical
end state to legacy, no new credential, no external dependency.

**Tradeoffs.** Commit-back is the honest weak point and it is documented as such in
both docs: **branch protection on the default branch will reject the push**, and the
calling job must itself grant `permissions: contents: write` because a reusable
workflow's permissions are capped by its caller. Both are why the feature is
**default-off** — every existing caller keeps a read-only token and is completely
unaffected. Write is scoped to the `badges` job alone; `go`/`go-db`/`node`/`node-db`
stay `contents: read`.

**Four deliberate deviations from the legacy implementation, each a fix:**

1. `go install …/gobadge@latest` → **inline `sed`**. This repo SHA-pins third-party
   actions precisely because these workflows mint creds; an `@latest` tool that
   rewrites a file which is then committed with a write token is the same class of
   supply-chain exposure. The badge is a URL string — it does not need a Go program.
2. `ad-m/github-push-action@v0.8.0` → **plain `git push`**. `convergence-audit.md`
   already lists legacy's `github-push-action@master` as debt to retire; this avoids
   inheriting it. A rebase-once retry covers two callers landing on `main` back to back.
3. `grep -r -E '//\s*nolint' .` → **`grep -rIE --include='*.go' --exclude-dir=vendor`**.
   Legacy counted `.git/`, `vendor/` and binary files, and `\s` is a GNU extension.
   **Our count will be lower than legacy's for the same repo — that is the bug being
   fixed, not a regression**, and it is called out in `docs/ci-go.md` so a migrating
   caller is not surprised by the number dropping.
4. Coverage **measuring is decoupled from gating**. Previously `-coverprofile` only ran
   when `coverage_threshold != 0`; a badge needs the number with no gate. The threshold
   comparison is still applied only when the threshold is non-zero, so existing
   behaviour is byte-for-byte unchanged.

**Correctness.** Badges are matched on alt text and replaced in place, so an existing
legacy badge line is updated rather than duplicated, and a run that changes nothing
makes no commit. That idempotency is the property most likely to break, so the extracted
`run:` bodies were exercised in a GNU-userland container against a README with (a) no
badges, (b) legacy zopsmart badges, (c) already-current badges, plus no-`# `-heading,
zero-suppressions, absent-coverage and missing-README cases — and end-to-end against a
local bare remote, asserting two consecutive passes yield exactly one commit.

**Not yet verified: the push itself.** Nothing about `contents: write`, caller
permission capping, or the push can be exercised locally. Logged in `TODO.md` as a
release gate — `v1.16.0` is not to be tagged until `update_badges` has run on a real
caller against a sandbox `badge_branch`.

**Release.** All new inputs are optional with defaults that preserve current behaviour
exactly → **minor** bump, `v1.16.0`.

## 2026-07-24 — actions-group major bumps (#18): Node-24 runner floor is the only breaking change

**Change.** Dependabot #18 bumped six actions (all SHA-pinned): `actions/checkout`
7.0.0→7.0.1 (patch) plus five **majors** — `setup-go` 6.5.0→**7.0.0**, `setup-node`
6.4.0→**7.0.0**, `docker/setup-buildx-action` 3.12.0→**4.2.0**, `docker/build-push-action`
6.19.2→**7.3.0**, `azure/setup-helm` 4.3.1→**5.0.1**. Merged, then release-notes audited
before cutting a tag.

**Audit result — one load-bearing breaking change: the Node-24 runtime.** Every one of
the five majors is the same ESM/Node-24 migration wave: `runs.using: node24`, which
**requires Actions Runner ≥ v2.327.1**. Everything else was verified non-impacting *for
our usage*:
- `setup-go`/`setup-node` v7 — confirmed against the pinned `action.yml`s that every input
  we pass still exists (`go-version`, `go-version-file`, `cache`; `node-version`, `cache`,
  `cache-dependency-path`). No input renames. We don't set `registry-url`, so the
  setup-node `NODE_AUTH_TOKEN` change is moot.
- `setup-buildx` v4 removed deprecated inputs/outputs — we call it **bare** (no `with:`,
  no `id:`, no outputs referenced), so unaffected.
- `build-push` v7 removed the `DOCKER_BUILD_NO_SUMMARY` / `DOCKER_BUILD_EXPORT_RETENTION_DAYS`
  envs — grep confirms we set neither. All inputs we pass (`context`, `file`, `platforms`,
  `push`, `build-args`, `secrets`, `tags`, `cache-from`, `cache-to`) are unchanged.
- `setup-helm` v5 — used bare (no `version`), behavior unchanged (installs latest).

**Exposure + fix.** All jobs are `runs-on: ubuntu-latest` (GitHub-hosted, already on
runner ≥ 2.336) **except** `ci-go`/`ci-node`, whose `runs_on` input is consumer-supplied
(default `ubuntu-latest`). A consumer pointing those at a **self-hosted runner older than
v2.327.1** will now fail with a runner-too-old error — the one real behavioral change.
Documented the floor at both consumer-facing surfaces: the `runs_on` input `description`
(+ a code comment) in `ci-go.yml`/`ci-node.yml`, and the inputs table in
`docs/ci-go.md`/`docs/ci-node.md`. No invocation changes were needed.

**Release.** No input-contract change, but a new runtime *requirement* for self-hosted
`ci-go`/`ci-node` consumers → cut as a **minor** bump with the runner-floor note called out
in the release notes, not a patch.

## 2026-07-24 — `retire-gar-packages` shellcheck SC2020 breaking CI on every PR (bug fix)

**Symptom.** The `actionlint + shellcheck` CI check went red on `main` immediately after
`retire-gar-packages.yml` landed (run 30076527607), and every subsequent PR — including
the Dependabot actions-group bump (#18) — inherited the same single failure even though
none of them touch that file:
`retire-gar-packages.yml:138:9: SC2020:info: tr replaces sets of chars, not words`.

**Root cause.** The "Verify named packages are dead + plan" step split the `packages`
input with `tr ', ' '\n\n'` — a single `tr` given a *multi-char* SET1 (`, `). That is
correct behavior (comma→newline, space→newline as a char set), but shellcheck's SC2020
flags any multi-char `tr` set as a likely word-replacement mistake, and this repo's CI
fails on **any** shellcheck finding, info-level included.

**Why it wasn't caught.** `actionlint + shellcheck` *is* a required, strict status check
on `main` — but required checks only gate **PR merges**, not direct pushes. Commit
`4706789` has **no associated PR** (verified via the commits→pulls API): the workflow was
pushed **straight to `main`**. The required check ran on that push and *did* report
`failure`, but with `enforce_admins: false` an admin push bypasses both the required
review and the required-check gate, so the red landed anyway. It was also not linted
locally first (`actionlint` was available and would have caught it).

**Fix.** Split into two single-char translations — `tr ',' '\n' | tr ' ' '\n'` — which is
unambiguous, identical in behavior, and does not trip SC2020. `actionlint` now passes
clean locally. No input-contract change (internal script only) → no version bump; folds
into the next tag.

**Prevention.** Land all changes via PR (the required checks already block a red merge —
they only failed to help here because this skipped the PR path). Consider setting
`enforce_admins: true` on `main` so admins can't push past the gate, and run `actionlint`
locally before pushing. Logged to TODO.

> **Release note (2026-07-15): the entries below dated 2026-07-15 all ship in a single
> tag, `v1.11.0`.** Nothing was tagged between `v1.7.0` and this release. The per-phase
> version numbers in the individual entries (`v1.8.0` rollback-service, `v1.9.0`
> live-commit stamping, `v1.10.0` prod forward-only, `v1.11.0` stage forward-only) are
> **logical phase markers**, not separate published tags — they were developed in
> sequence and cut together as `v1.11.0`, which also folds in the `ci-go` secret-rename
> fix. Intermediate numbers `v1.8.0`–`v1.10.0` are intentionally skipped in the tag
> series.

## 2026-07-15 — `ci-go` secret renamed `github_token` → `go_private_token` (bug fix)

**Symptom.** The quizzing-pro migration PR (#2041) pinning `ci-go.yml@v1.7.0` failed
to load with *"secret name `github_token` within `workflow_call` can not be used since
it would collide with system reserved name."* — a **parse-time** rejection, so v1.7.0
was un-callable by anyone, not just that repo.

**Root cause.** GitHub reserves `github_token`/`GITHUB_TOKEN` (case-insensitive) as a
secret name inside `workflow_call` — the auto-injected `secrets.GITHUB_TOKEN` owns it.
Declaring a same-named `secrets:` entry is invalid. We named the private-modules token
`github_token` out of habit; it can't be that name.

**Why it wasn't caught.** `actionlint` does not flag the reserved-name collision (it
lints syntax/shell, not this GitHub-side rule), and we had no caller exercising
`go_private` end-to-end before publishing v1.7.0 — the collision only surfaces when a
caller actually invokes the reusable.

**Fix.** Renamed the secret to `go_private_token` (both `secrets.` references + input
description + error text), with an inline comment on the `secrets:` block warning off
the reserved name. Updated `docs/ci-go.md` (secret name + a note + the
`secrets: { go_private_token: ${{ secrets.GITHUB_TOKEN }} }` caller snippet).

**Prevention.** Doc note + code comment record the rule at the collision site. Callers
map their own `GITHUB_TOKEN` (or a cross-repo PAT) into `go_private_token`.

**Contract change, but the broken workflow was un-callable.** The secret name is part
of the input contract, so it needs a fresh tag. The `github_token` secret was
introduced in **v1.6.0** and still present in **v1.7.0** — both are DOA (any caller of
`ci-go` at those tags hits the parse error), so no *working* caller depends on the old
name and this is a **fix, not a break** (no major bump). It ships in the single
**v1.11.0** release cut this session (see the reconciling note at the top of this file).
quizzing-pro/api #2041 re-pins `ci-go` to `@v1.11.0` and renames its `secrets:` key
`github_token` → `go_private_token` (value stays `${{ secrets.PAT }}`).

## 2026-07-15 — forward-only extended to the stage build workflows (opt-in)

**Lifted the forward-only guard onto `deploy-cloud-run` + `deploy-gke-service`** so
stage rejects out-of-order deploys too, not just prod. Same opt-in
`enforce_forward_only`, same "block iff behind" rule, same fail-closed. On the stage
workflows the guard runs **before the build** (it needs only `github.token` + the
checked-out commit), so a blocked deploy wastes no build.

**Why the rule works unchanged on the shared stage env.** "Block iff `behind`"
permits `diverged` — and a `main` squash commit is `diverged` (not `behind`) versus a
`development` tip. So the intentional stage lineage switch (development-tip →
release-candidate) passes, while an actual older/replayed commit is blocked. The
single rule covers stage and prod without a per-env mode, as the model predicted.

**Duplicated the guard step; did NOT extract a composite action — verified, not
assumed.** A `./` local composite action referenced from a *reusable* workflow
resolves against the **caller's** checkout, not the workflow's own repo (confirmed:
GitHub community discussions [#18601](https://github.com/orgs/community/discussions/18601),
[#25289](https://github.com/orgs/community/discussions/25289)). The workarounds
(have every caller check out *our* repo + supply a token, or self-reference by full
`owner/repo/...@sha`) push fragility onto cross-org consumers — the opposite of this
library's contract. So the ~30-line guard is duplicated across the three workflows,
each staying self-contained and independently consumable. Cost: three copies to keep
in sync — the core logic (baseline lookup → compare → block iff behind → fail closed)
is identical; they differ only in the `HEAD` source (`commit_sha`/`github.sha` on
promote, the built `git rev-parse HEAD` on the deploys) and the "release" vs "deploy"
wording.

**Additive/opt-in → v1.11.0.**

## 2026-07-15 — forward-only guard on `promote-image` (phase 3; opt-in)

**Shipped the forward-only guard** — `promote-image` can now reject an out-of-order
(older) release. Completes the three-phase plan (rollback → stamping → guard).
Opt-in via `enforce_forward_only` (default off — runs in others' prod).

**Live-commit source = latest successful GitHub Deployment for the env, not the
running service.** Both were options (the service label/annotation is ground-truth
for what's running). Chose the Deployment record because it is **auth-agnostic** —
read with `github.token`, no cloud auth — so the guard runs *first* and *fails
fast*, before the WIF/key auth and the retag. Reading the live commit off the
service would need cloud auth active before the guard, which the key-based path only
sets up right before the roll (ordering headache). Trade-off accepted: the record
can drift from reality if someone deploys fully out-of-band — but out-of-band deploys
are already against policy, and phase-2 stamping keeps the record in lock-step with
every sanctioned roll.

**Rule = "block iff `behind`."** Compare `live...candidate` via the GitHub compare
API; block only `behind` (candidate is an ancestor of live). `ahead`/`identical`/
`diverged` pass. One rule gives strict latest-only on prod (linear `main` never
diverges) *and* permits a stage lineage switch (a `main` squash is `diverged` vs a
`development` tip, not `behind`) — the same simplification the model called for. No
baseline (first release) ⇒ allow.

**Fails closed.** A compare API error / unknown commit **blocks** rather than
allowing — a safety guard must not wave a release through on a transient error.
Operationally the escape hatch is a re-run or `enforce_forward_only: false`. Chose
fail-closed over fail-open because a silent backward prod deploy is worse than a
blocked release.

**Concurrency re-keyed to per-env** (`deploy-<proj>-<image>-<environment>`, matching
`rollback-service`) so a promote and a rollback for one env can't race — the gap
flagged when `rollback-service` shipped. Falls back to the legacy per-`target_tag`
key when `environment` is empty, so **existing callers are unchanged**.

**Additive/opt-in → v1.10.0.** No behaviour change unless a caller sets
`enforce_forward_only` (and, for the concurrency change, `environment`).

## 2026-07-15 — live-commit stamping across deploy/promote (phase 2 of the release-process plan)

**Shipped stamping in `deploy-cloud-run`, `deploy-gke-service`, `promote-image`** —
the prerequisite for the forward-only guard (phase 3), which needs to read back
"what commit is live" per environment. Each roll now stamps the source commit and,
opt-in, records a GitHub Deployment (the "both" recording choice, matching
`rollback-service`).

- **What is stamped.** Cloud Run → resource label `jgd_commit=<sha>` (label keys are
  slash-free, so no `jgd.dev/…`); GKE (kubectl path) → annotation
  `jgd.dev/commit=<sha>` (annotations allow slashes + arbitrary values). Helm path:
  no annotation (resource name isn't knowable generically) — relies on the
  Deployment record. `commit` is `git rev-parse HEAD` post-checkout for the build
  workflows (the exact built commit, honouring `checkout_ref`), and
  `commit_sha`/`github.sha` for `promote-image` (no checkout there).
- **GitHub Deployment is opt-in via `environment`, and best-effort.** The step only
  fires when `environment != ''`, so **existing callers are untouched** (no new
  required input, no noise). It is wrapped so a Deployments API failure (e.g. the
  caller didn't grant `deployments: write`) **warns but never fails the deploy** —
  the roll already happened; an audit-record hiccup must not break shipping. Body is
  built with `jq` and sends `required_contexts:[]` so creation isn't blocked by the
  (old) commit's status checks.
- **`deployments: write` added** to all three `permissions:` blocks. In a reusable
  this is a ceiling intersected with the caller's grant — absent the grant, the
  best-effort step just warns. Safe to add.
- **Backward-compatible, additive inputs** (`environment`, `record_github_deployment`;
  `commit_sha` on promote). New label/annotation is inert for callers that don't read
  it. → **v1.9.0.**

Phase 3 (opt-in forward-only guard reading these stamps + per-env concurrency
re-key) remains in `TODO.md`.

## 2026-07-15 — `rollback-service` built; no pin (push-based, not GitOps); triggers stay caller-owned

**Shipped `rollback-service.yml`** — the out-of-band transient-rollback bridge the
release-process doc called for. Rolls a running Cloud Run / GKE service back onto an
already-built image (by `vX.Y.Z` tag or `sha256:` digest), **no rebuild, no retag**.
Mirrors `promote-image`'s dual-auth (WIF / key-based) and roll surface
(kubectl/helm/cloud-run), minus the retag, plus live-commit stamping. First of the
three-phase plan (rollback → live-commit stamping → forward-only guard).

**Decision — no pin/freeze.** The design doc originally mandated a pin (fast
rollback freezes promotion so nothing clobbers it). On review that was **imported
from GitOps-reconciler thinking** (Argo/Flux constantly drive cluster state to
"latest tag in git", so a manual rollback is reverted within seconds unless the
reconciler is frozen). This stack is **push-based**: Cloud Run serves the deployed
revision and GKE holds the ReplicaSet image — **no reconciler re-derives desired
state**, so nothing autonomously undoes a rollback. The only re-clobber path is a
human manually re-promoting the bad tag mid-incident. A blanket pin is a heavy fix
for that (it also freezes the *fix*, creating the unpin lifecycle we disliked). If
guarding is ever wanted, **quarantine the specific bad artifact** in `promote-image`
(refuse that digest/tag) — the permanent fix is a *new* tag, so it promotes with no
unpin dance. `rollback-service` therefore sets no pin; quarantine logged in `TODO.md`.

**Live-commit recording = annotation/label + GitHub Deployment (both).** So a later
forward-only check can read back "what is live" per env after a rollback:
Cloud Run resource label `jgd_commit=<sha>` (label keys are slash-free), GKE
annotation `jgd.dev/commit=<sha>`, and a `success` GitHub Deployment on the commit
for the environment (git-native, queryable; opt-out via `record_github_deployment`).
Stamping is skipped when `commit_sha` is empty — callers are pushed to pass it.

**Triggers stay caller-owned — for stage AND prod.** Confirmed both stage
("push to `development`") and prod ("release on `main`") are **defaults, not enforced
by the reusables**. Every workflow here is `workflow_call`; the caller wires the
trigger (tag on `development`, push to `main`, `workflow_dispatch`, … all valid).
`rollback-service` follows suit — `workflow_call` only, caller adds the
`workflow_dispatch`. release-process.md reworded to frame both flows as overridable
defaults.

**Version.** New workflow = additive input contract → **v1.8.0** (doc examples pin
it). No change to existing workflows.

## 2026-07-15 — release-process model documented; transient rollback fenced out-of-band

**Context.** `promote-image` (retag `:<sha>`→`:vX.Y.Z`, no rebuild, roll prod)
already implements the *mechanism* of stage→prod promotion, but the surrounding
**model** — trunk-based flow, what feeds stage, forward-only, and where rollback
fits — was undocumented. Wrote [docs/release-process.md](docs/release-process.md)
to capture it. This entry records the reasoning behind the choices in that doc.

**Trunk-based, build-once, promote-by-retag.** `development` + `main` both feed the
**same stage env**; prod is a retag of a stage-proven digest. Kept because it
guarantees prod runs the identical bytes stage tested — the property `promote-image`
was built for. The load-bearing simplification: the promote decision keys on
**"does `main`'s tip already have a stage-green digest?"**, *not* on the merge
strategy. That single predicate handles ff (already green → promote) and
squash/merge-commit (new SHA → build, stage, then promote) uniformly — which is what
lets callers keep **squash merges** without breaking build-once. Building from
`main`'s own tip (not `development`'s) means stage tests the *exact* prod artifact
even when squash mints a new commit, which is strictly stronger than testing
`development` and shipping `main`.

**Forward-only, all environments.** Rule: reject a deploy whose candidate commit is
an *ancestor of* (already contained in) the env's live commit. On the shared stage
env this must permit a *divergent* commit (a `main` squash is not a descendant of
`development`'s tip) — a strict "must descend" rule would block the release candidate
from reaching stage. On prod the same rule auto-strengthens to strict "latest-only"
because `main` is linear and prod releases only from `main`. **Not yet enforced** —
`promote-image` gates semver but not ancestry; logged in `TODO.md`.

**Rollback split into two actions, and transient rollback fenced OUT of the promote
flow.** The promote pipeline is forward-only and immutable-tag driven; a fast
rollback is a temporary *backward* artifact move. Mixing them would corrupt the
forward-only invariant, so they are kept separate by design:
- **Permanent fix = `git revert` + new linear tag.** The revert commit is a
  *descendant* of the bad commit, so it is forward on the tree and flows through the
  normal promote path unchanged. This is the git-native, cleanly-tracked incident
  record.
- **Transient fast rollback = out-of-band bridge.** Re-select an existing
  prod-proven digest in seconds (no rebuild), valid only until the revert tag ships.
  It **must pin/freeze** the env so normal tag-driven promotion can't re-derive
  "latest tag" and clobber the rollback mid-incident — the pin is the whole point.

**Two steady-states considered for the bridge.** (a) *Tag-driven primary + transient
bridge* — prod = latest linear tag; rollback is an exception path with a temporary
pin. (b) *Always pointer-driven (full GitOps)* — prod = whatever a committed pointer
file says, forever; promote and rollback are one uniform mechanism with no divergence
window. **Chose (a).** It matches how `promote-image` already works (immutable
`vX.Y.Z` tags), keeps the steady state simple, and confines the pointer/pin apparatus
to the incident window instead of maintaining a parallel deploy-state source of truth.
Cost accepted: during the bridge window live-state isn't derivable from tags alone,
which is exactly why the pin is mandatory.

**Fast rollback is only as safe as migrations are backward-compatible** (expand/
contract, N/N+1). A non-backward-compatible migration in the bad release makes the
prior image unrunnable against the migrated schema — then the bridge is off the table
and you must roll forward with a data fix. This is a caller-side discipline the
pipeline can't enforce.

**Separate manual rollback workflow — noted, not built.** A standalone,
manually-triggered reusable (tag/digest input → roll the service + set the pin) would
package the bridge cleanly. Deliberately left as an **independent, future** workflow —
it is orthogonal to the release pipeline and not a dependency of this documentation.
Logged in `TODO.md`.
