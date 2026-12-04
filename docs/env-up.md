# env-up

> **Spec — not yet released.** This page is the design of record (2026-12-04) for a workflow that
> does not exist yet. The builder writes red tests from the "Test cases" section, then
> `env-up.yml`. Until that file ships, nothing here is implemented.

Bring one environment of a project (for example `stage`) from "the project and its access exist"
to "every per-environment resource the platform owns exists", in one call, in a fixed order, and
stop at the first missing prerequisite with the exact fix. A project root repo calls it as
**`env-up env=<name>`**.

It writes nothing new of its own. It is a **doctor** plus a **chain** of workflows that already
exist (or ship beside it), each safe to re-run:

| Order | Step | Workflow | What it creates on a new environment |
|---|---|---|---|
| 0 | doctor | (this workflow) | nothing: read-only checks |
| 1 | F9 environments | [`repos-environments.yml`](repos-environments.md) | GitHub Environment `<env>` on each repo whose register entry lists it |
| 2 | F6 service accounts | [`repos-service-accounts.yml`](repos-service-accounts.md) | the `<d>-deployer` accounts |
| 3 | F5 WIF link | [`repos-wif-link.yml`](repos-wif-link.md) | each repo's link to its own deployer |
| 4 | F7 deploy scope | [`repos-deploy-scope.yml`](repos-deploy-scope.md) | placeholder Cloud Run services, `run.developer` for the deployer, `allUsers` invoker where the register says `public: true` |
| 5 | F8 secrets | [`repos-secrets.yml`](repos-secrets.md) | the empty `<d>-env` secrets and their whole IAM policy |
| 6 | domain mappings | [`cloud-run-domain-mapping.yml`](cloud-run-domain-mapping.md) | Cloud Run domain mappings (never DNS) |
| 7 | Turnstile | [`ensure-turnstile.yml`](ensure-turnstile.md) | the environment's Turnstile widget and its two halves in Environment `<env>` |
| 8 | verdict | (this workflow) | nothing: read-only post-check |

**On an environment that is already up, a run writes nothing**: every step finds `in-sync`.

Why this order, step by step: [repos-register.md §6, "Environment bring-up order"](repos-register.md#environment-bring-up-order).
Where this sits in the whole runbook (project creation, access, DNS, then this, then the hand
steps and the first deploy): the access-provisioning repo's runbook, `docs/SETUP.md` "Stand up a
new environment" (private), and [PLATFORM.md §2](PLATFORM.md#a-new-environment).

## Contents

1. [What env-up is not](#what-env-up-is-not)
2. [Design decisions](#design-decisions)
3. [Inputs](#inputs)
4. [Secrets](#secrets)
5. [Jobs](#jobs)
6. [The doctor](#the-doctor)
7. [The verdict](#the-verdict)
8. [Caller example](#caller-example)
9. [Test cases](#test-cases)
10. [Open points for the builder](#open-points-for-the-builder)

## What env-up is not

- **Not a project creator.** The GCP project, its billing link and its budget are an owner hand
  step before anything here.
- **Not an access granter.** Service accounts the access side owns (`repo-admin`, `<d>-run`,
  `github-releaser`), their roles, the WIF pool and the project's API list and KMS keys come from the
  access-provisioning repo's Provision run. The doctor checks they exist; it never creates them.
- **Not a DNS writer.** A DNS zone has one writer (the access-provisioning repo's DNS engine).
  env-up holds no DNS credential at all.
- **Not a mode switch.** The register decides `report` or `enforce` per repo
  ([repos-register.md §4](repos-register.md#4-report-vs-enforce)); env-up has no input that
  overrides it (decision D2).
- **Not a pruner.** F8 is always called with `prune: false`. Removing a policy line is a separate,
  reviewed F8 run.
- **Not the secret-value path.** Third-party secret values (database URLs, API keys) and the
  sign-in client are pasted into Environment `<env>` by the owner after env-up, then synced by the
  app's own `sync-bundle-key` caller running as `<d>-deployer`.

## Design decisions

**D1. Chaining: nested `uses:` of the released reusable workflows, pinned at this release's own
tag.** Each chain step is a job `uses: Just-Git-Dev/reusable-workflows/.github/workflows/<x>.yml@vX.Y.Z`,
where `vX.Y.Z` is the version env-up itself is released at.

- *Why not shelling out (running the other workflows' bodies, the `service-alerts` design B).*
  F5-F9 are whole jobs, each with its own WIF login, its own planner checkout at its stamped
  version, its own `repo-admin` environment gate and its own "main only" refusal. Copying or
  extracting their bodies would create a second copy that drifts. `service-alerts` chose design B
  because the bodies it reuses are four `run:` steps with no job-level gates
  (DECISIONS 2026-09-15 and the service-alerts entry); that reason does not hold here.
- *Why not `uses: ./.github/workflows/<x>.yml`.* Which repository a local `./` reference
  resolves against inside a workflow called cross-repo is not stated by GitHub. For local
  **actions** it resolves against the caller's workspace (DECISIONS 2026-09-15, measured). Relying
  on it for workflows would need a blocking probe first. The remote tag form needs none.
- *Reuses an existing mechanism.* Published workflows already call this repo's own composite
  actions remotely at a tag (`sync-bundle-key.yml:217`, `rotate-external-secret.yml:133`).
  `scripts/stamp_version.py` sweeps `Just-Git-Dev/reusable-workflows/.github/workflows/<f>.yml@vX.Y.Z`
  pins inside published workflows (`PIN_RE`, `pin_files()`), so a release moves every nested pin
  with the stamp and `--check` fails on a stale one. No new release machinery.
- *Cost, accepted.* A branch build of `env-up.yml` calls the nested workflows at the stamped tag,
  not at the branch. A test of a changed F-workflow through env-up therefore needs a release.
- *Nesting depth.* Caller → `env-up` → `repos-*` is two levels of reusable nesting, inside
  GitHub's documented limit (INFERRED from GitHub's documentation, not measured here).

**D2. The register's mode is honoured; env-up never runs "report then enforce" by itself.** The
plan of record says "F8 report → enforce". No F-workflow has a mode input: the mode is the repo's
`mode`, else `defaults.mode`, else `report` (`docs/repos-secrets.md` "Modes",
`docs/repos-register.md` §4), and "a repo moves to `enforce` only by a reviewed register change".
So "report → enforce" is the **project's one-time adoption step** (a register PR after reading a
report run), done once per project, before its first `env-up`. A project already in `enforce`
for prod brings up every new environment in `enforce` directly, which is ruling 24's "stage is born
in the end state". The doctor refuses a run whose register would make the chain a no-op
(check A5). This keeps the existing rule; nothing is superseded.

**D3. One register, one environment per call.** The register (`repos.yaml`) is project-wide; what
changes per environment is the GCP project (`project_id`, `project_number`, `pool`) and the
`repo-admin` identity in it. F5-F8 already take those as inputs, so the same register serves every
environment. `public: true` is a register key on a `deploys` entry, not an F7 input.

**D4. The doctor gates the whole chain.** It runs every check before step 1, in the order of the
table below, and stops at the first failure. A missing DNS record therefore blocks F9 too. This
matches the runbook, where DNS (and every other prerequisite) comes before `env-up`.

**D5. The doctor runs as two jobs, the first in NO environment.** A job that names a missing
environment makes GitHub create it with no branch rule (`repos-register.md` §9). So the first
doctor job checks that `repo-admin` exists with exactly the `main` policy **before** any job names
it. Only the second doctor job (and the chain) runs in `repo-admin`, where the WIF identity and the
App key live.

**D6. Outstanding access-side grants fail the run at the end, with the fix.** F7 can only report
the runtime account's `deployed_by: <d>-deployer` line as `needs-jgd`; the access side can grant it
only after F6 has created `<d>-deployer`. So the **first** `env-up` on a new environment normally
ends red at the verdict with "re-run the access-provisioning Provision for `<project>`", and the
second ends green with zero writes. Ending green would report an environment as up while no
deployer can deploy to it.

**D7. Optional steps are skipped by empty input.** No `domain_mappings` → step 6 and its doctor
checks are skipped. No `turnstile_widget_name` → step 7 and its doctor checks are skipped. A
skipped step is listed as `skipped (no input)` in the summary, never as passed.

## Inputs

| Input | Required | Default | Passed to | Meaning |
|---|---|---|---|---|
| `env` | yes | | doctor, F9 check, Turnstile | environment name, `^[a-z][a-z0-9-]{0,29}$`; `repo-admin` and `release` are refused |
| `workload_identity_provider` | yes | | doctor, F6, F5, F7, F8, mappings | WIF provider of this environment's `repo-admin` SA |
| `service_account` | yes | | doctor, F6, F5, F7, F8, mappings | this environment's `repo-admin` SA email |
| `project_id` | yes | | doctor, F6, F5, F7, F8, mappings | this environment's GCP project id |
| `project_number` | yes | | doctor, F5 | digits only |
| `pool` | yes | | doctor, F5 | the pool id the repo principalSets live in |
| `register_path` | no | `repos.yaml` | doctor, F9 (`register`), F6, F5, F7, F8 | the register |
| `environment` | no | `repo-admin` | all GitHub-gated jobs | the caller environment; must be `repo-admin` |
| `client_id` | no | `''` | doctor, F9, Turnstile | the automation App's client id (App mode) |
| `placeholder_image` | no | F7's default | F7 | image a new service is first created with |
| `replication` | no | `automatic` | F8 | replication of a newly created `<d>-env` |
| `domain_mappings` | no | `''` | doctor, mappings | one mapping per line: `<domain> <service> <region>`; blank lines and `#` lines skipped |
| `dns_resolver` | no | `1.1.1.1` | doctor, mappings | resolver the CNAME check asks |
| `turnstile_widget_name` | no | `''` | doctor, Turnstile | empty = skip the Turnstile step |
| `turnstile_domains` | no | `''` | Turnstile | space-separated hostnames of the widget |
| `turnstile_secret_repo` | no | `''` | doctor, Turnstile | repo (in this org) whose Environment `<env>` gets the widget secret |
| `turnstile_secret_name` | no | `TURNSTILE_SECRET` | doctor, Turnstile | its secret name |
| `turnstile_sitekey_repo` | no | `''` | doctor, Turnstile | repo whose Environment `<env>` gets the site key |
| `turnstile_sitekey_variable` | no | `''` | doctor, Turnstile | its variable name |
| `cloudflare_account_id` | no | `''` | doctor, Turnstile | Cloudflare account of the widget (not secret) |

There is deliberately no `prune`, no `mode` and no `dry_run` input (D2; a report run is the
register's `report` mode).

## Secrets

Passed **by name** (never `secrets: inherit`, which is same-org only):

| Secret | Required | Passed to | Meaning |
|---|---|---|---|
| `app_key` | with `client_id` | F9, Turnstile | the automation App's private key (`RELEASE_APP_KEY` in `repo-admin`) |
| `github-token` | instead of the App | F9, Turnstile | a token instead of the App; exactly one credential mode, as F9 |
| `cf_turnstile_token` | when Turnstile runs | Turnstile | the Turnstile-only Cloudflare token the access side mints into the root repo |

No DNS token and no GCP key exist anywhere in this workflow.

## Jobs

Each arrow is a `needs:`; a failed job stops every later one.

```
doctor-github (no environment)
  -> doctor-gcp (environment: repo-admin)
    -> f9-environments -> f6-service-accounts -> f5-wif-link -> f7-deploy-scope
      -> f8-secrets -> domain-mappings (if domain_mappings) -> turnstile (if turnstile_widget_name)
        -> verdict (environment: repo-admin; runs if every earlier job succeeded or was skipped)
```

The steps are strictly serial, although only F6 → {F5, F7, F8} is a hard dependency
(repos-register.md §6). Serial keeps one readable log and one failure point.

- Caller permissions: the calling job grants `contents: read`, `actions: read` and
  `id-token: write`; a nested job can narrow these, never widen them.
- `concurrency: env-up-<env>`, `cancel-in-progress: false`. The group name must not equal any
  nested workflow's group, or the nested job waits on its own caller.
- If `repo-admin` carries required reviewers, GitHub asks for approval per job that names it
  (INFERRED from GitHub's environment model; reviewers can approve several pending jobs at once).
- Every `run:` body takes its values through `env:`, never `${{ }}` inside the script, so
  `tests/` can extract and run it.

## The doctor

Checks run in this order; the **first** failure prints one `::error::` line naming the check, what
was found, and the fix (which workflow or hand step, in which repo), then exits `1`. A check that
cannot tell "missing" from "I may not look" (a permission error) never reports "missing": it fails
as `CANNOT-VERIFY` with the error text, except where the table says it warns.

Notation: `P` = `project_id`, `SA` = `service_account`, `R` = region of a `deploys` entry,
`d` = a `cloud_run` name from the register, `<root>` = the calling repo.

### Job `doctor-github` (no environment; `GITHUB_TOKEN`, `actions: read`)

| # | Check | Detected by (read-only) | Fix printed |
|---|---|---|---|
| A1 | run is on `main` | `[ "$GITHUB_REF" = refs/heads/main ]` | "dispatch env-up from `main`: the `repo-admin` identity admits only `main`" |
| A2 | inputs well-formed | `env` regex and not `repo-admin`/`release`; `project_number` all digits; `pool` `^[a-z0-9-]{4,32}$`; each `domain_mappings` line has exactly 3 fields; Turnstile inputs all set or `turnstile_widget_name` empty; exactly one GitHub credential mode is configured (`client_id` set ⇔ `github-token` not used; checked again with the secret in B1) | "fix input `<name>` in the caller: <rule>" |
| A3 | Environment `repo-admin` exists on `<root>` with exactly one deployment policy, `main` (branch) | `gh api repos/$GITHUB_REPOSITORY/environments/repo-admin` (HTTP 404 = missing) then `gh api repos/$GITHUB_REPOSITORY/environments/repo-admin/deployment-branch-policies --jq '[.branch_policies[] \| "\(.name):\(.type)"]'` must equal `["main:branch"]` | the two `gh api` commands of [repos-register.md §9](repos-register.md#9-the-repo-admin-environment), "owner, once per project repo; then add `RELEASE_APP_KEY` to it" |
| A4 | the register exists and is valid | file at `register_path` exists; `python3 .repos-src/scripts/repos_plan.py --feature register --register <path>` (F1's checker, at this workflow's stamped version) exits 0 | "fix `repos.yaml` in `<root>` (F1 output follows)" |
| A5 | the register makes the chain write | some repo lists `env` under `environments`; every repo with a `deploys` entry resolves to `mode: enforce`; `defaults.mode` (F6's unit) or every SA entry's `mode` resolves to `enforce`. Read with `python3 -c` over the parsed register | "add `<env>` to `environments` of <repo>" / "<repo> is in `report`: read a report run of F5-F8, then switch it to `enforce` by a register PR (repos-register.md §4)" |

### Job `doctor-gcp` (environment `repo-admin`; WIF as `SA`)

| # | Check | Detected by (read-only) | Fix printed |
|---|---|---|---|
| B1 | the GitHub credential is present | `client_id` non-empty AND `app_key` non-empty, or `github-token` non-empty, never both (values tested for emptiness only, never printed) | "the org owner adds `RELEASE_APP_KEY` to Environment `repo-admin` of `<root>` (repos-register.md §9)" |
| B2 | WIF login as `SA` works | the auth step runs with `continue-on-error: true`; its `outcome` is `success`, then `gcloud auth print-access-token` is non-empty | "access-provisioning repo: `repo-admin` for `<P>` (SA + its `repo-admin` environment subject) is not applied: run its Provision for `<P>` (runbook step 2)" |
| B3 | the project's APIs are on | the first per-entry calls of B5/B6 (`gcloud iam service-accounts describe`, `gcloud run services describe`, `gcloud secrets describe <d>-env`); any stderr containing `SERVICE_DISABLED` or `has not been used in project` | "access-provisioning repo: add `<api>` to `<P>`'s project baseline (`baseline.apis`) and run its Provision" |
| B4 | `SA` holds every permission the chain uses | `curl -X POST -H "Authorization: Bearer $(gcloud auth print-access-token)" https://cloudresourcemanager.googleapis.com/v1/projects/$P:testIamPermissions -d '{"permissions":[...]}'`; the answer must contain every permission asked. Asked: `iam.serviceAccounts.{create,get,update,getIamPolicy,setIamPolicy}`, `run.services.{create,get,getIamPolicy,setIamPolicy}`, `run.operations.get`, `secretmanager.secrets.{create,get,getIamPolicy,setIamPolicy}`; plus `artifactregistry.repositories.{getIamPolicy,setIamPolicy}` when an entry has `image_repository`; plus `run.domainmappings.{create,get}` and `run.authorizeddomains.list` when `domain_mappings` is set | "access-provisioning repo: the `repoAdmin` role lacks <missing list>: edit `bootstrap/roles/roles.yaml`, then the owner runs the anchor" |
| B5 | every runtime account exists | per `d`: `gcloud iam service-accounts describe d-run@P.iam.gserviceaccount.com --project P` (`NOT_FOUND` = missing) | "access-provisioning repo: declare `<d>-run` in `<P>`'s config (copy of prod) and run its Provision" |
| B6 | a service still to be created can be created | per `d` where `gcloud run services describe d --region R --project P` is `NOT_FOUND`: `gcloud iam service-accounts get-iam-policy d-run@P.iam.gserviceaccount.com --format=json` holds `roles/iam.serviceAccountUser` for `serviceAccount:SA` (the same rule F7 applies, `scripts/repos_deploy_plan.py:101-105`) | "access-provisioning repo: add `act_as: repo-admin` on `<d>-run` in `<P>`'s config and run its Provision (F7 creates a service only once it is live)" |
| B7 | the WIF pool exists | `gcloud iam workload-identity-pools describe <pool> --project P --location global`; `NOT_FOUND` fails; `PERMISSION_DENIED` is a **warning** `CANNOT-VERIFY pool` and the run continues (F5 does not need to read the pool) | "access-provisioning repo: `wif` for `<P>` is not applied: run its Provision" |
| B8 | `SA` is a verified owner of each mapped domain (if `domain_mappings`) | `GET https://run.googleapis.com/v1/projects/P/locations/R/authorizeddomains` with the access token; each `<domain>` equals or ends in `.<id>` of a listed domain (the check `bootstrap-cf-service.yml:311-340` already runs) | "access-provisioning repo: add `SA` as an owner of `<base domain>` in its Search Console config and run its Search Console workflow" |
| B9 | each mapped domain's CNAME points at Google (if `domain_mappings`) | `dig +short -t CNAME <domain> @<dns_resolver>`, lower-cased, trailing dot removed, must equal `ghs.googlehosted.com`. An empty answer with A records present (`dig +short -t A`) gets the extra hint "the record is probably proxied" | "access-provisioning repo: add `<domain> CNAME ghs.googlehosted.com`, DNS-only (`proxied: false`), to its DNS zone file; merging applies it" |
| B10 | the Turnstile sources exist (if `turnstile_widget_name`) | `cf_turnstile_token` non-empty; `cloudflare_account_id` non-empty | "access-provisioning repo: add a Turnstile token profile for `<root>` and run its Cloudflare token mint" |

What the doctor deliberately does **not** check, and why:

- the sign-in client and third-party secret values: they are entered **after** env-up, into the
  Environment env-up creates;
- `<d>-deployer` and the `deployed_by` lines: F6 creates the first, and the access side can grant
  the second only after that (D6). The verdict checks them;
- the Environment `<env>` itself: F9 creates it.

## The verdict

A read-only job after the last chain step, in `repo-admin`, as `SA`. It re-reads live state and
fails on the first gap, with its fix:

| # | Check | Detected by | Fix printed |
|---|---|---|---|
| V1 | every `<d>-deployer` exists | `gcloud iam service-accounts describe d-deployer@P...` | "F6 did not create it: read the f6 job log" |
| V2 | every `deployed_by` line is live | `gcloud iam service-accounts get-iam-policy d-run@P... --format=json` holds `roles/iam.serviceAccountUser` for `serviceAccount:d-deployer@P...` | "access-provisioning repo: re-run its Provision for `<P>` now that F6 created `<d>-deployer`, then re-run env-up" |
| V3 | every registered service exists | `gcloud run services describe d --region R --project P` | "F7 has not created `<d>` yet: re-run env-up after the fix above" |
| V4 | every `<d>-env` with `env_secret: true` exists | `gcloud secrets describe d-env --project P` | "F8 did not create it: read the f8 job log" |

The summary ends with what the runbook does next: the owner's hand steps (sign-in client, secret
values into Environment `<env>`), then the app's sync, provision and deploy.

## Caller example

In the project root repo. Values differ per environment; one job per environment keeps them
literal.

```yaml
name: env-up
on:
  workflow_dispatch:
    inputs:
      env:
        type: choice
        options: [stage]
permissions:
  contents: read
  actions: read
  id-token: write
jobs:
  stage:
    if: inputs.env == 'stage'
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/env-up.yml@vX.Y.Z
    with:
      env: stage
      workload_identity_provider: projects/123456789012/locations/global/workloadIdentityPools/github/providers/github
      service_account: repo-admin@example-app-staging.iam.gserviceaccount.com
      project_id: example-app-staging
      project_number: "123456789012"
      pool: github
      client_id: ${{ vars.RELEASE_APP_CLIENT_ID }}
      domain_mappings: |
        auth.stage.example.dev  issuer  europe-west1
        api.stage.example.dev   api     europe-west1
      turnstile_widget_name: example-login-stage
      turnstile_domains: stage.example.dev
      turnstile_secret_repo: api
      turnstile_sitekey_repo: ui
      turnstile_sitekey_variable: STAGE_TURNSTILE_SITE_KEY
      cloudflare_account_id: ${{ vars.CLOUDFLARE_ACCOUNT_ID }}
    secrets:
      app_key: ${{ secrets.RELEASE_APP_KEY }}
      cf_turnstile_token: ${{ secrets.CF_TURNSTILE_TOKEN }}
```

## Test cases

Step-body tests in the `tests/run_*.py` style: extract the named step's `run:` body from
`env-up.yml` with `tests/action_steps.py`, run it under `bash -eo pipefail` with stub `gcloud`,
`gh`, `curl` and `dig` on `PATH`. Each stub logs every call (argv) to a file and answers from a
per-test table. Add the runner to `make step-bodies`. Each case is first seen failing.

**Doctor (`doctor-github`, `doctor-gcp`):**

1. All prerequisites present → exit 0, prints `doctor: N checks passed` with N equal to the number
   of checks that ran (a skipped optional check is counted as skipped, not passed); the call log
   holds no write verb (`create`, `add-iam-policy-binding`, `set`, `-X PUT`, `-X POST` other than
   `testIamPermissions`).
2. For each row A1-A5 and B1-B10: only that prerequisite missing → exit 1, exactly one `::error::`
   line, which names that check's id and its fix text; no check after it was called (the stub log
   ends at that check).
3. Two prerequisites missing (B5 and B9) → the error names B5 only (first in order).
4. A3: `repo-admin` exists with policies `main:branch` and `release/*:branch` → fails A3 (exactly
   one policy required).
5. A5: the repo with `deploys` is `mode: report` (inherited from `defaults`) → fails A5 naming the
   repo and the register-PR fix.
6. B3: the stub answers `SERVICE_DISABLED` for `run.googleapis.com` → the fix names
   `baseline.apis`, not a permission.
7. B5: the stub answers `PERMISSION_DENIED` (not `NOT_FOUND`) → `CANNOT-VERIFY`, never "does not
   exist".
8. B6: service missing and the `<d>-run` policy lacks `SA` → fails B6; service present and the
   policy lacks `SA` → passes (only a new service needs the line).
9. B7: `PERMISSION_DENIED` → a warning and exit 0; `NOT_FOUND` → exit 1.
10. B9: CNAME `GHS.GoogleHosted.com.` → passes (case and dot normalised); no CNAME but A records →
    fails with the "proxied" hint; CNAME to another host → fails naming that host.
11. Optional steps: empty `domain_mappings` → B8, B9 skipped and listed as skipped; empty
    `turnstile_widget_name` → B10 skipped. Half the Turnstile inputs set → fails A2.
12. No secret value reaches the log: with `app_key` and `cf_turnstile_token` set to a marker string,
    the marker never appears in stdout, stderr or the stub log.

**Verdict:**

13. Every deployer, `deployed_by` line, service and secret present → exit 0, no write in the log.
14. `deployed_by` missing on one `<d>-run` → exit 1 with the "re-run its Provision for `<P>`" fix.

**Structure (parse `env-up.yml` with PyYAML, no execution):**

15. Job order by `needs:` is exactly doctor-github → doctor-gcp → f9 → f6 → f5 → f7 → f8 →
    domain-mappings → turnstile → verdict.
16. Every nested `uses:` is `Just-Git-Dev/reusable-workflows/.github/workflows/<x>.yml@vX.Y.Z` with
    `vX.Y.Z` equal to the file's `WORKFLOW_VERSION` stamp; `scripts/stamp_version.py --check`
    covers the file.
17. No job uses `secrets: inherit`; F8's call passes `prune: false` or omits it; no input named
    `mode`, `prune` or `dry_run` exists.
18. `doctor-github` has no `environment:`; every other GCP job has `environment: ${{ inputs.environment }}`.
19. No string `cloudflare.com` and no secret whose name contains `DNS` appear in the file.

**Idempotence (DoD item "env-up re-run on a finished stage: zero writes"):** proven live, not in
a step test: the second run on a finished environment shows `in-sync` only in every F-job summary,
`no-op` in the mapping job and `unchanged` in the Turnstile job. Record the run id.

## Open points for the builder

Verify these before relying on them; each is INFERRED, not measured:

- `dig` is on the `ubuntu-latest` image (else install `dnsutils` in the step).
- `GITHUB_TOKEN` with `actions: read` can read `GET /repos/{o}/{r}/environments/{name}` and its
  deployment-branch-policies on a private repo (F9's report token uses `actions: read` for the same
  reads, repos-register.md §6).
- An API-disabled project answers `SERVICE_DISABLED` before the permission check on
  `describe`, so B3 can classify it.
- `testIamPermissions` on the project answers for a caller with no `resourcemanager.projects.get`.
