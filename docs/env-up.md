# env-up

> **Released in v6.6.0.** This page is the design of record (2026-12-04) that `env-up.yml` was
> built from, test-first from the "Test cases" section.

Bring one environment of a project (for example `stage`) from "the project and its access exist"
to "every per-environment resource the platform owns exists", in one call, in a fixed order, and
stop at the first missing prerequisite with the exact fix. A project root repo calls it as
**`env-up env=<name>`**.

It writes nothing new of its own. It is a **doctor** plus a **chain** of workflows that already
exist (or ship beside it), each safe to re-run:

| Order | Step | Workflow | What it creates on a new environment |
|---|---|---|---|
| 0 | doctor | (this workflow) | nothing: read-only checks |
| 1 | F9 environments | [`repos-environments.yml`](repos-environments.md) | GitHub Environment `<env>` on each repo whose register entry lists it. F9 takes no environment name: it converges **every** registered Environment of every enforced repo, prod's included (D3) |
| 2 | F6 service accounts | [`repos-service-accounts.yml`](repos-service-accounts.md) | the `<d>-deployer` accounts (and `<d>-tester`, see [test sign-in](#the-sign-in-environment-check)) |
| 3 | F5 WIF link | [`repos-wif-link.yml`](repos-wif-link.md) | each repo's link to its own deployer, and each test sign-in account's one sign-in line |
| 4 | F7 deploy scope | [`repos-deploy-scope.yml`](repos-deploy-scope.md) | placeholder Cloud Run services, `run.developer` for the deployer, `allUsers` invoker where the register says `public: true` |
| 5 | F8 secrets | [`repos-secrets.yml`](repos-secrets.md) | the empty `<d>-env` secrets and their whole IAM policy |
| 6 | domain mappings | [`cloud-run-domain-mapping.yml`](cloud-run-domain-mapping.md) | Cloud Run domain mappings (never DNS) |
| 7 | Turnstile | [`ensure-turnstile.yml`](ensure-turnstile.md) | the environment's Turnstile widget and its two halves in Environment `<env>` |
| 8 | verdict | (this workflow) | nothing: read-only post-check |

**On an environment that is already up, a run writes nothing**: every step finds `in-sync`.

**In a register with `accounts: project-owned`** (added in v8.2.0) the order is the same. F6 also
creates `<d>-run`, F7 also writes who may act as it and who may call the service, and the doctor and
the verdict change as [D10](#design-decisions) says. Without the key nothing on this page changes.

Why this order, step by step: [repos-register.md §6, "Environment bring-up order"](repos-register.md#environment-bring-up-order).
Where this sits in the whole runbook (project creation, access, DNS, then this, then the hand
steps and the first deploy): the access-provisioning repo's runbook, `docs/SETUP.md` "Stand up a
staging project (a copy of prod)", its step 4 (private), and
[PLATFORM.md §2](PLATFORM.md#a-new-environment).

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
- **Not an access granter.** Service accounts the access side owns (`repo-admin`, `<d>-run` (except in
  `accounts: project-owned`, D10), `github-releaser`, and `domain-mapper` when mappings are used), their roles and the WIF pool come
  from the access-provisioning repo's Provision run; so will the project's API list and KMS keys,
  once that repo's "project baseline" engine work ships (designed, not yet released). The doctor
  checks they exist; it never creates them.
- **Not a DNS writer.** A DNS zone has one writer (the access-provisioning repo's DNS engine).
  env-up holds no DNS credential at all.
- **Not a mode switch.** The register decides `report` or `enforce` per repo
  ([repos-register.md §4](repos-register.md#4-report-vs-enforce)); env-up has no input that
  overrides it (decision D2).
- **Not a pruner.** F8 is always called with `prune: false`. Removing a policy line is a separate,
  reviewed F8 run. One exception (added in v8.5.0): F5 and F8 remove the lines of a test sign-in
  account that the register retires or replaces
  ([repos-register.md §13](repos-register.md#13-test-sign-in-accounts-test_signin)).
- **Not the secret-value path.** Third-party secret values (database URLs, API keys) are pasted
  into Environment `<env>` by the owner after env-up, then synced by the app's own
  `sync-bundle-key` caller running as `<d>-deployer`. The Google sign-in client (made by hand in the
  environment's own project) has **no secret**: its client id is public and goes into Environment
  `<env>` as a **variable**. An app that uses the server-side code flow instead keeps its client
  secret in its `<d>-env` bundle, never in a workflow input.

## Design decisions

**D1. Chaining: nested `uses:` of the released reusable workflows, pinned at a full commit SHA
stamped for this release.** Each chain step is a job `uses: Just-Git-Dev/reusable-workflows/.github/workflows/<x>.yml@<full sha>  # vX.Y.Z`,
where `vX.Y.Z` in the comment is the version env-up itself is released at and the SHA is a commit
whose code is that release's code.

- *Why not shelling out (running the other workflows' bodies, the `service-alerts` design B).*
  F5-F9 are whole jobs, each with its own WIF login, its own planner checkout at its stamped
  commit, its own `repo-admin` environment gate and its own "main only" refusal. Copying or
  extracting their bodies would create a second copy that drifts. `service-alerts` recorded its
  reason for design B as "B is correct whichever way 0c comes out" (0c being the unrun spike on
  whether `./` resolves inside a called workflow; DECISIONS, the service-alerts entry). D1 removes
  that question differently: a remote tag reference does not depend on how `./` resolves (next
  bullet), so design A is safe here and avoids the second copy.
- *Why not `uses: ./.github/workflows/<x>.yml`.* Which repository a local `./` reference
  resolves against inside a workflow called cross-repo is not stated by GitHub. For local
  **actions** it resolves against the caller's workspace (DECISIONS 2026-09-15, measured). Relying
  on it for workflows would need a blocking probe first. The remote SHA-stamped form needs none.
- *Reuses an existing mechanism.* Published workflows already call this repo's own composite
  actions remotely at a stamped commit SHA (`sync-bundle-key.yml:217`, `rotate-external-secret.yml:133`).
  `make release-stamp` writes each nested call as `@<sha>  # vX.Y.Z` in round 2 (pointing at
  round 1's commit), and `--check` fails on a stale or tag-form one.
- *Cost, accepted.* A branch build of `env-up.yml` calls the nested workflows at the stamped commit,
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
(checks A5a and A5b). This keeps the existing rule; nothing is superseded. (The `report_only` input of
F5 to F8, added in v8.2.0, can only lower a run to a report, never raise one, and env-up does not pass
it.) In `accounts: project-owned` there is no report step first: the register starts in `enforce`
([repos-register.md §12.7](repos-register.md#127-turning-it-on-or-off)).

**D3. One register; F5-F8 act on one environment per call, F9 on all.** The register (`repos.yaml`) is project-wide; what
changes per environment is the GCP project (`project_id`, `project_number`, `pool`) and the
`repo-admin` identity in it. F5-F8 already take those as inputs, so the same register serves every
environment. `public: true` is a register key on a `deploys` entry, not an F7 input.

**One register by default, optionally a second one for F5-F8** (owner ruling, 2026-12-07; v6.7.0).
A project may keep its registers split by role: one file lists the GitHub Environments (F9's
input) and another lists the deploy wiring of one environment (`deploys`, `service_accounts`,
`defaults.mode`; F5-F8's input). For example, `repos.yaml` lists `environments` only and
`deploy/repos.stage.yaml` lists the stage `deploys` only. The optional input
`deploy_register_path` names the second file. When it is set:

- F9 and the environment checks (A5a) read `register_path`;
- F6, F5, F7, F8, the deploy checks (A5b), `doctor-gcp` (B3, B5, B6) and the verdict (V1-V4) read
  `deploy_register_path`;
- the [sign-in Environment check](#the-sign-in-environment-check) takes its pairs from
  `deploy_register_path` and looks up a pair of another repository in `register_path`;
- A4 validates both files;
- added in v8.8.0: the [deployer's Environment check](#the-deployers-environment-check)
  takes its rows from `deploy_register_path` and looks up each Environment in `register_path`, and
  F5 is handed `register_path` as its `environments_register_path`.

When it is empty (the default), every reader uses `register_path`, exactly as before. A caller with
one register changes nothing. Neither file is merged into the other: a third, merged file would
drift from its sources, and each file's own guard (in the consumer) forbids the other's content on
purpose.

F9 is the exception: it is GitHub-side and takes no environment name (its inputs are `register`,
`environment` (the caller environment) and `client_id`). It converges **every** environment of
every enforced repo in the register, so a stage `env-up` also corrects drift on prod's GitHub
Environments (for example a hand-changed branch policy). That is F9's existing contract and the
register's meaning (it states the end state of all environments); env-up adds no filter to it.
Owner ruling R16, 2026-12-05: this is intended. An app's env-up runs F9 over ALL the GitHub
Environments its register lists, and the register wins: drift in another Environment (for example
a reviewer added to `prod` by hand) is corrected. So that nothing changes unseen, env-up's
summary (the verdict job's `$GITHUB_STEP_SUMMARY`) lists every change F9 made outside the target
environment `env`. F9 hands env-up its writes as the workflow_call output `changes` (see
[Outputs](#outputs-between-jobs)). The verdict lists, under the heading "Changes outside the
target environment (F9)", one line per row of `changes` whose `environment` differs from `env`:
the repo, the Environment and the action (`add-branch-policy`, `remove-branch-policy`,
`create-environment`). Rows for `env` itself are not listed there. If no row differs, the summary
says "No changes outside `<env>`." in one line. An empty output (an empty string, or `[]`) counts
as no changes. A malformed output (not JSON, not an array, or a row without a string `repo`,
`action` and `environment`) fails the verdict with an error naming the problem, because a summary
that cannot be trusted must not read as "none". Infra-provisioning knows GCP projects,
not environments; GitHub Environments are created only in app repos, by F9.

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
skipped step is listed as `skipped (no input)` in the summary, never as passed. A skipped
optional job must not skip the jobs after it: see the `if:` conditions under [Jobs](#jobs).

**D8. Domain mappings run as the `domain-mapper` identity, not `repo-admin` (owner ruling
2026-12-04).** The mapping job authenticates as the project's `domain-mapper` SA (input
`domain_mapper_service_account`), which holds the access side's existing least-privilege
`domainMapper` role and is WIF-bound to the same `repo-admin` GitHub Environment. `repoAdmin` is
not widened. See [cloud-run-domain-mapping.md](cloud-run-domain-mapping.md#identity-and-required-permissions).
The doctor checks this identity separately (B8, B9).

**D9. The chain writes for real.** env-up has no `dry_run` (above), and two of the workflows it
calls default differently: `ensure-turnstile` defaults `dry_run: true`, `cloud-run-domain-mapping`
`false`. So env-up passes `dry_run: false` **explicitly** to both, never relying on a default; a
Turnstile job left on its default would report `would create` forever while env-up ended green.

**D10. In `accounts: project-owned` env-up asks the access side for nothing per service (added in
v8.2.0).** The mode is read from the **deploy register** (D3); env-up has no input for it. What the
mode is: [repos-register.md §12](repos-register.md#12-the-opt-in-mode-accounts-project-owned).

The order, with what each step does in the mode:

| Order | Step | In the mode |
|---|---|---|
| 0 | doctor | B5 and B6 are not asked. B12 (no name is taken) and B13 (shared accounts exist) run in their place |
| 1 | F9 | unchanged |
| 2 | F6 | creates `<d>-run` and `<d>-deployer`, marked |
| 3 | F5 | login links on `<d>-deployer`; waits for an account F6 just made |
| 4 | F7 | who may act as each `<d>-run`, for all services; then per service the placeholder, its grants, then `public` or `invokers`; waits for a new account or grant |
| 5 | F8 | unchanged, but a missing `<d>-run` is an error; waits for a new account |
| 6, 7 | domain mappings, Turnstile | unchanged |
| 8 | verdict | V1 also covers `<d>-run`; V2 reads the lines F7 wrote; waits for both |

- **The first run normally ends green.** D6 does not apply: no line is left for the access side to
  add, so there is no second access run. Only a propagation delay over 7 minutes, or a real fault,
  stops it.
- **Waiting: 22 tries, 20 seconds apart (7 minutes), one progress line a minute**
  ([§12.5](repos-register.md#125-waiting-for-a-new-account-or-grant-propagation)). F5, F7 and F8 wait
  inside their own jobs. The verdict waits for V1 and V2 in the same way, with one shared count: each
  round reads the account list and the `<d>-run` policies that are not complete yet, and the 22nd
  round gives the V1 or V2 error. It ends as soon as both hold. The progress line names the first gap
  found in that round, V1 before V2: for a missing account the §12.5 line with its reason; for a late
  act-as line `waiting for <d>-run: <account> may not act as it yet (try <n> of 22, next in 20 s)`, with
  `<account>` as V2's error prints it. V3 and V4 do not wait. The doctor does
  not wait either: what it finds missing was never asked for by this run, and an answer after 7
  minutes would help nobody. When the access side was applied only minutes ago, start env-up again.
- **Job limits.** `doctor-github` (10 minutes) and `doctor-gcp` (15) stay. `verdict` goes from 15 to
  30: 7 minutes of sleep plus 22 rounds of reads. F7's own limit goes to 60. A calling job has no
  limit of its own to change.
- A run that stops on propagation is started again and converges: each step plans only what is
  missing.
- A login link can need the same few minutes before an app's first deploy or sync can use it. env-up
  cannot test that; a first app run that is refused right after env-up is simply run again.
- **A re-run on a finished environment writes nothing**, as in the default layout. Reported extras
  (an `unregistered-account` or `unregistered-binding`) are warnings: they do not fail env-up, and
  they are not writes.
- env-up never passes `report_only`. The weekly report of F5 to F8 is a separate caller
  ([repos-register.md §12.8](repos-register.md#128-report_only-and-the-weekly-run)).
- **Register facts.** `actions/env-up/register_facts.py` gains three read-only commands over the
  deploy register; the output of `services` and `a5` does not change. `accounts <register>` prints
  `project-owned`, or nothing. `act-as <register>` prints one `<d> <account>` line per
  `also_deployed_by` name. `outside-accounts <register>` prints the sorted unique names in
  `also_deployed_by` and `invokers` that do not end in `-run` or `-deployer`.

## Inputs

| Input | Required | Default | Passed to | Meaning |
|---|---|---|---|---|
| `env` | yes | | doctor, Turnstile | environment name, `^[a-z][a-z0-9-]{0,29}$`; `repo-admin` and `release` are refused. Not passed to F9, which has no such input (D3) |
| `workload_identity_provider` | yes | | doctor, F6, F5, F7, F8, mappings | WIF provider of this environment's project; `repo-admin` and `domain-mapper` are both bound through it (the access-side config has one pool `github-actions` and one provider `github` per project; the live binding of `domain-mapper` is measured on the first run, see open points) |
| `service_account` | yes | | doctor, F6, F5, F7, F8 | this environment's `repo-admin` SA email |
| `domain_mapper_service_account` | with `domain_mappings` | `''` | doctor, mappings (as its `service_account`) | this environment's `domain-mapper` SA email (D8); must be set exactly when `domain_mappings` is |
| `project_id` | yes | | doctor, F6, F5, F7, F8, mappings | this environment's GCP project id |
| `project_number` | yes | | doctor, F5 | digits only |
| `pool` | yes | | doctor, F5 | the pool id the repo principalSets live in |
| `register_path` | no | `repos.yaml` | doctor (A4, A5a), F9 (`register`); also every reader of `deploy_register_path` when that is empty | the register (D3). With one register, the only register |
| `deploy_register_path` | no | `''` (= `register_path`) | doctor (A4, A5b, B3, B5, B6), F6, F5, F7, F8, verdict | the register F5-F8 read, when the project keeps its deploy wiring in a second file (D3). Empty: those readers use `register_path` |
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
register's `report` mode). The mapping and Turnstile jobs get `dry_run: false` (D9).

## Secrets

Passed **by name** (never `secrets: inherit`, which is same-org only):

| Secret | Required | Passed to | Meaning |
|---|---|---|---|
| `app_key` | with `client_id` | F9, Turnstile | the automation App's private key (`RELEASE_APP_KEY` in `repo-admin`) |
| `github-token` | instead of the App | F9, Turnstile | a token instead of the App; exactly one credential mode, as F9 |
| `cf_turnstile_token` | when Turnstile runs | Turnstile | the Turnstile-only Cloudflare token the access side mints into the root repo |

No DNS token and no GCP key exist anywhere in this workflow.

`app_key` is read by the **caller** as `secrets.RELEASE_APP_KEY` in a `uses:` job, which has no
environment; `RELEASE_APP_KEY` is documented as an Environment secret of `repo-admin`
([repos-register.md §9](repos-register.md#9-the-repo-admin-environment)), and this repo has
recorded that an environment secret a caller does not pass "resolves to an empty string" in the
called workflow (DECISIONS, the 2026-10-13 cross-org release-flow RCA). F9's existing callers use
this same pattern. Which copy of the key such a caller actually reads is **not verified** (see open
points); B1 therefore tests only that `app_key` arrived non-empty and its fix text names both
places the caller can be reading it from.

## Jobs

Each arrow is a `needs:`; a failed job stops every later one.

```
doctor-github (no environment)
  -> doctor-gcp (environment: repo-admin)
    -> f9-environments -> f6-service-accounts -> f5-wif-link -> f7-deploy-scope
      -> f8-secrets -> domain-mappings (if domain_mappings) -> turnstile (if turnstile_widget_name)
        -> verdict (environment: repo-admin; runs if every earlier job succeeded or was skipped)
```

`verdict` also lists `f9-environments` in its `needs:` (beside `turnstile`), only so that it can
read F9's `changes` output; this adds no ordering, since F9 is already an ancestor.

## Outputs between jobs

env-up itself exposes no workflow_call output. One value passes between its jobs (R16, D3):

| Output | From | To | Shape | Meaning |
|---|---|---|---|---|
| `changes` | `f9-environments` (the F9 callee, [repos-environments.md](repos-environments.md#outputs)) | `verdict`, as the step variable `F9_CHANGES` | JSON array of `{repo, action, environment}`, one per write F9 made; `[]` when it made none | the verdict lists the rows whose `environment` is not the target `env` (D3) |

**The exact `if:` of the jobs after the first optional one.** GitHub skips a job whose `needs`
includes a skipped job unless its `if:` uses a status function (GitHub's documented `needs`
behaviour, from memory, not re-fetched). As drawn, an empty `domain_mappings` would therefore skip
`turnstile` and `verdict` silently. So:

| Job | `if:` |
|---|---|
| `domain-mappings` | `${{ !failure() && !cancelled() && inputs.domain_mappings != '' }}` |
| `turnstile` | `${{ !failure() && !cancelled() && inputs.turnstile_widget_name != '' }}` |
| `verdict` | `${{ !failure() && !cancelled() }}` |

`failure()` at job level is true when any ancestor job failed, so a failed F-job still stops
everything after it.

**Environments.** `doctor-github` names no environment (D5). `doctor-gcp` and `verdict` declare
`environment: ${{ inputs.environment }}`. The chain jobs are `uses:` jobs, and a job that calls a
reusable workflow cannot set `environment:` (DECISIONS 2026-10-22, "bootstrap-cf-service
environment input"); each called workflow sets it on its own job from its `environment` input, so
every `uses:` job passes `with: environment: ${{ inputs.environment }}`.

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
as `CANNOT-VERIFY` with the error text. `NOT_FOUND` in
the table means "gcloud says the resource is absent", whatever its wording: the API status
`NOT_FOUND`, "was not found" / "not found", or gcloud run's own `Cannot find <kind> [<name>]`
(for example `ERROR: (gcloud.run.services.describe) Cannot find service [issuer].`). Any other
failed read is `CANNOT-VERIFY`.

**One exception: a read of one service account** (B5, B6, V1 and V2 in the default layout). For a
missing account Google answers, at random, `NOT_FOUND` or `PERMISSION_DENIED ... (or it may not exist)`.
So a denied answer there is settled by the project's account list before it is called a fault: the
account is in the list, `CANNOT-VERIFY` with the original text; the list holds others, `NOT_FOUND`; the
list is empty, the same read is asked again (10 times in all); the list cannot be read, `CANNOT-VERIFY`
with both errors. The whole rule is in [repos-register.md §12.5a](repos-register.md#125a-a-denied-read-of-one-account-a-missing-account-can-look-like-a-permission-fault).
It needs `iam.serviceAccounts.list`, which `repo-admin` holds through `roles/iam.serviceAccountCreator`.
The helper is `scripts/repos_wait.py read-account`, called by `probe_sa` in `actions/env-up/lib.sh`.

Notation: `P` = `project_id`, `SA` = `service_account`, `R` = region of a `deploys` entry,
`d` = a `cloud_run` name from the deploy register, `<root>` = the calling repo. The **environment
register** is `register_path`; the **deploy register** is `deploy_register_path`, or `register_path`
when that is empty (D3). With one register both names mean the same file.

### Job `doctor-github` (no environment; `GITHUB_TOKEN`, `actions: read`)

| # | Check | Detected by (read-only) | Fix printed |
|---|---|---|---|
| A1 | run is on `main` | `[ "$GITHUB_REF" = refs/heads/main ]` | "dispatch env-up from `main`: the `repo-admin` identity admits only `main`" |
| A2 | inputs well-formed | `env` regex and not `repo-admin`/`release`; `project_number` all digits; `pool` `^[a-z0-9-]{4,32}$`; each `domain_mappings` line has exactly 3 fields; `domain_mapper_service_account` set exactly when `domain_mappings` is; Turnstile inputs all set or `turnstile_widget_name` empty; exactly one GitHub credential mode is configured (`client_id` set ⇔ `github-token` not used; checked again with the secret in B1) | "fix input `<name>` in the caller: <rule>" |
| A3 | Environment `repo-admin` exists on `<root>` with exactly one deployment policy, `main` (branch) | `gh api repos/$GITHUB_REPOSITORY/environments/repo-admin` (HTTP 404 = missing) then `gh api repos/$GITHUB_REPOSITORY/environments/repo-admin/deployment-branch-policies --jq '[.branch_policies[] \| "\(.name):\(.type)"]'` must equal `["main:branch"]` | the two `gh api` commands of [repos-register.md §9](repos-register.md#9-the-repo-admin-environment), "owner, once per project repo; then add `RELEASE_APP_KEY` to it" |
| A4 | the register(s) exist and are valid | the file at `register_path` exists, and so does the file at `deploy_register_path` when it is set and differs; `python3 .repos-src/scripts/repos_plan.py --feature register --register <path>` (F1's checker, at this workflow's stamped version) exits 0 on each | "fix `<path>` in `<root>` (F1 output follows)", naming the file that failed |
| A5a | the environment register makes F9 write | some repo lists `env` under `environments`; **every repo that lists `env` under `environments`** resolves to `mode: enforce` (F9's unit is the repo, so a repo left in `report` would get no Environment `<env>`, and the run would fail only later, at Turnstile); when `turnstile_widget_name` is set, both `turnstile_secret_repo` and `turnstile_sitekey_repo` list `env` under `environments`. Read by `register_facts.py a5` over the environment register | "add `<env>` to `environments` of <repo>" / "<repo> lists `<env>` but is in `report`: read a report run of F5-F9, then switch it to `enforce` by a register PR (repos-register.md §4)" |
| A5b | the deploy register makes F5-F8 write | every repo with a `deploys` entry resolves to `mode: enforce`; `defaults.mode` (F6's unit) or every SA entry's `mode` resolves to `enforce`. Read by `register_facts.py a5` over the deploy register (the same call as A5a; A5a is judged first) | "<repo> has a `deploys` entry and is in `report`: ... register PR (repos-register.md §4)" / "F6 (service accounts) resolves to `report`: set `defaults.mode: enforce` ..." |

### Job `doctor-gcp` (environment `repo-admin`; WIF as `SA`)

| # | Check | Detected by (read-only) | Fix printed |
|---|---|---|---|
| B1 | the GitHub credential is present | `client_id` non-empty AND `app_key` non-empty, or `github-token` non-empty, never both (values tested for emptiness only, never printed) | "the `app_key` the caller passed is empty: the caller reads `secrets.RELEASE_APP_KEY` in a job with no environment, so the key must be visible there (repos-register.md §9 documents it as an Environment secret of `repo-admin` on `<root>`; see the env-up open point on which copy a caller reads)" |
| B2 | WIF login as `SA` works | the auth step runs with `continue-on-error: true`; its `outcome` is `success`, then `gcloud auth print-access-token` is non-empty | "access-provisioning repo: `repo-admin` for `<P>` (SA + its `repo-admin` environment subject) is not applied: run its Provision for `<P>` (runbook step 2)" |
| B3 | the project's APIs are on | B3 is skipped (and listed as skipped) when the register has no `cloud_run` entry; otherwise it runs all three probes, then reports every disabled API. B3's **own** three probe calls, made before B4 on the register's first `cloud_run` name `d` and its `deploys` region `R`: `gcloud iam service-accounts describe d-run@P...` (iam), `gcloud run services describe d --region R --project P` (run), `gcloud secrets describe d-env --project P` (secretmanager). Any stderr containing `SERVICE_DISABLED` or `has not been used in project` fails B3; any other answer (found, `NOT_FOUND`, `PERMISSION_DENIED`) means the API is on and is not judged here (B5/B6 repeat the calls they need). | "access-provisioning repo: add `<api>` to `<P>`'s project baseline (`baseline.apis`) and run its Provision" (the baseline subsystem is designed, not yet released, in that repo; until it ships, that repo's runbook says how the API is turned on) |
| B4 | `SA` holds every permission the chain uses | `curl -X POST -H "Authorization: Bearer $(gcloud auth print-access-token)" https://cloudresourcemanager.googleapis.com/v1/projects/$P:testIamPermissions -d '{"permissions":[...]}'`; the answer must contain every permission asked. Asked: `iam.serviceAccounts.{create,get,update,getIamPolicy,setIamPolicy}`, `run.services.{create,get,getIamPolicy,setIamPolicy}`, `run.operations.get`, `secretmanager.secrets.{create,get,getIamPolicy,setIamPolicy}`; plus `artifactregistry.repositories.{getIamPolicy,setIamPolicy}` when an entry has `image_repository`. No domain-mapping permission: those belong to `domain-mapper` (D8, B8) | "access-provisioning repo: the `repoAdmin` role lacks <missing list>: change its role file (`bootstrap/roles/org/repoAdmin.yaml`, plus the matching `exemptPermissions_repoAdmin` list in `bootstrap/roles/roles.yaml` and that repo's role-definition test), then the org owner applies it with `bootstrap/manage-roles.sh`" |
| B5 | every runtime account exists | per `d`: `gcloud iam service-accounts describe d-run@P.iam.gserviceaccount.com --project P` (`NOT_FOUND` = missing) | "access-provisioning repo: declare `<d>-run` in `<P>`'s config (copy of prod) and run its Provision" |
| B6 | a service still to be created can be created | per `d` where `gcloud run services describe d --region R --project P` is `NOT_FOUND`: `gcloud iam service-accounts get-iam-policy d-run@P.iam.gserviceaccount.com --format=json` holds `roles/iam.serviceAccountUser` for `serviceAccount:SA` (the same rule F7 applies, `scripts/repos_deploy_plan.py:101-105`) | "access-provisioning repo: add `act_as: repo-admin` on `<d>-run` in `<P>`'s config and run its Provision (F7 creates a service only once it is live)" |
| B7 | the inputs `project_number` and `pool` name the pool of the sign-in | no call to Google: `workload_identity_provider` must be `projects/<number>/locations/global/workloadIdentityPools/<pool>/providers/<provider>`, its `<number>` equal to `project_number` and its `<pool>` equal to `pool`. Another shape fails; a difference fails and names both values. The pool exists, because B2 signed in through it. No role needs a permission on pools | "fix input `<name>` in the caller: ..." |
| B8 | `DM` (= `domain_mapper_service_account`) can log in and holds the mapping permissions (if `domain_mappings`) | a second WIF auth step in the same job, as `DM` through `workload_identity_provider`, `continue-on-error: true`, its `outcome` `success`; then `testIamPermissions` on `P` (as in B4) with `DM`'s token asking `run.domainmappings.{create,get}`, `run.authorizeddomains.list`, `run.services.get` | "access-provisioning repo: declare the `domain-mapper` SA in `<P>`'s config holding the `domainMapper` role, WIF-bound to `<root>`'s `repo-admin` Environment, and run its Provision (the role itself is changed only in `bootstrap/roles/org/domainMapper.yaml` and applied by the org owner with `bootstrap/manage-roles.sh`)" |
| B9 | `DM` is a verified owner of each mapped domain (if `domain_mappings`) | `GET https://run.googleapis.com/v1/projects/P/locations/R/authorizeddomains` with `DM`'s access token; each `<domain>` equals or ends in `.<id>` of a listed domain (the check `bootstrap-cf-service.yml:311-340` already runs) | "access-provisioning repo: add `DM` as an owner of `<base domain>` in its Search Console config; merging applies it" |
| B10 | each mapped domain's CNAME points at Google (if `domain_mappings`) | `dig +short -t CNAME <domain> @<dns_resolver>`, lower-cased, trailing dot removed, must equal `ghs.googlehosted.com`. An empty answer with A records present (`dig +short -t A`) gets the extra hint "the record is probably proxied" | "access-provisioning repo: add `<domain> CNAME ghs.googlehosted.com`, DNS-only (`proxied: false`), to its DNS zone file; merging applies it" |
| B11 | the Turnstile sources exist (if `turnstile_widget_name`) | `cf_turnstile_token` non-empty; `cloudflare_account_id` non-empty | "access-provisioning repo: add a Turnstile token profile for `<root>` and run its Cloudflare token mint" |

**In the mode `accounts: project-owned`** (D10, added in v8.2.0) the list is B1, B2, B3, B4, B12, B13,
B7, B8 to B11. B5 and B6 are listed as skipped: `<d>-run` is F6's to create, and F7 gives
`repo-admin` the right B6 looks for. Without the key B12 and B13 are neither run nor listed.

| # | Check | Detected by (read-only) | Fix printed |
|---|---|---|---|
| B4, in the mode | as above, and it also asks `iam.serviceAccounts.list` (F5 to F8 and B12 list accounts) | the same `testIamPermissions` call | when `list`, `create` or `get` on `iam.serviceAccounts` is missing, the **creator fix**: "access-provisioning repo: `repo-admin` in `<P>`'s config needs `roles/iam.serviceAccountCreator`; run its Provision". For any other permission: the B4 fix above, naming only those. Both kinds missing: one error line, the creator fix, then "; and ", then the B4 fix |
| B12 | no wanted account name is taken by someone else | one read: `gcloud iam service-accounts list --project P --format=json`. Then per `d`, `d-run`, then `d-deployer`, then (added in v8.5.0) `d-tester` when the entry has `test_signin`, live or retired: not in the list passes (F6 will create it); in the list with a description that starts with `[project-owned] ` passes; in the list without it fails | "rename the service in the register, have the account's owner delete it first, or put the marker back if F6 made it. F6 never adopts an account" (found: "`<name>` already exists in `<P>` and is not marked `[project-owned]`") |
| B13 | every shared account the register names exists | each name `register_facts.py outside-accounts` prints is in the list B12 read. Skipped when there is none | "access-provisioning repo: declare `<name>` in `<P>`'s config and run its Provision; if that ran minutes ago, start env-up again" (found: "`<name>` does not exist in `<P>`, and the register names it in `also_deployed_by` or `invokers`") |

B12 asks before anything is written what F6 would refuse later, after F9 had already run. It fails as
`CANNOT-VERIFY` with "the accounts of `<P>`" when the list cannot be read, and when the list does not
hold `SA` itself (then nothing it says can be trusted). The fix printed for both is the creator fix.
B13 makes no read of its own, so it has no `CANNOT-VERIFY`.

**A name deleted in the last 30 days does not block env-up.** It is not in the list, so B12 passes
and F6 creates it again, which Google allows. It is a new identity with none of the old roles
([repos-register.md §12.7](repos-register.md#127-turning-it-on-or-off)). `describe` would answer
`PERMISSION_DENIED ... (or it may not exist)` for such a name; that is why B12 reads the list.

**Skipped checks.** In the mode B5 and B6 print `skip B5 (accounts: project-owned)` and
`skip B6 (accounts: project-owned)`, and the summary gets its own line,
`doctor: skipped (accounts: project-owned): B5 B6`. `skip` in `actions/env-up/lib.sh` takes the reason
as an optional second argument. Without it the reason stays `no input`, so every line of today stays
the same; B13 with no name to check uses that one.

What the doctor deliberately does **not** check, and why:

- the sign-in client id (a variable; the client has no secret) and third-party secret values: they
  are entered **after** env-up, into the Environment env-up creates;
- `<d>-deployer` and the `deployed_by` lines: F6 creates the first, and the access side can grant
  the second only after that (D6). The verdict checks them. (In the mode B12 looks at both account
  names, but only to see that nobody else holds them);
- the Environment `<env>` itself: F9 creates it.

## The verdict

A read-only job after the last chain step, in `repo-admin`, as `SA`. It re-reads live state for
every `cloud_run` entry of the deploy register (D3) and fails on the first gap, with its fix:

| # | Check | Detected by | Fix printed |
|---|---|---|---|
| V1 | every `<d>-deployer` exists | `gcloud iam service-accounts describe d-deployer@P...` | "F6 did not create it: read the f6 job log" |
| V2 | every `deployed_by` line is live | `gcloud iam service-accounts get-iam-policy d-run@P... --format=json` holds `roles/iam.serviceAccountUser` for `serviceAccount:d-deployer@P...` | "access-provisioning repo: re-run its Provision for `<P>` now that F6 created `<d>-deployer`, then re-run env-up" |
| V3 | every registered service exists | `gcloud run services describe d --region R --project P` | "F7 has not created `<d>` yet: re-run env-up after the fix above" |
| V4 | every `<d>-env` with `env_secret: true` exists | `gcloud secrets describe d-env --project P` | "F8 did not create it: read the f8 job log" |

**In the mode `accounts: project-owned`** (D10, added in v8.2.0) V3 to V5 check the same things and
no fix text names the access-provisioning repo:

| # | Check | Detected by | Fix printed |
|---|---|---|---|
| V1 | `<d>-deployer` and `<d>-run` exist and are marked; so does (added in v8.5.0) `<d>-tester` of an entry with `test_signin` and no `retire: true`. A retired tester is not asked for | one `gcloud iam service-accounts list`, as in B12 | missing (found: "`<name>` does not exist in `<P>`"): "F6 did not create it: read the f6 job log". Not marked (found: "`<name>` exists in `<P>` but is not marked `[project-owned]`"): "the marker went away after the f6 job: put it back if F6 made the account, then re-run env-up". `CANNOT-VERIFY` ("the accounts of `<P>`"): "read the f6 job log, then re-run env-up" |
| V2 | every act-as line F7 writes is live | the policy of `d-run@P...` holds `roles/iam.serviceAccountUser` for `SA`, for `d-deployer@P...` and for each account `register_facts.py act-as` prints for `d` | found: "`<account>` may not act as `<d>-run`"; fix: "F7 did not write it: read the f7 job log, then re-run env-up". `CANNOT-VERIFY` ("the policy of `<d>-run`"): the same fix |
| V3 | as above | as above | "F7 did not create `<d>`: read the f7 job log, then re-run env-up" |

V1 and V2 wait as D10 says. An unmarked account is not waited for. An error other than "not found" on
the policy read is `CANNOT-VERIFY` at once.

A `cloud_run_job` entry (added in v8.9.0, not released yet) is not checked by env-up: the Job is
created by the project's first deploy, and the weekly `report_only` runs of F6 and F7 check it
([repos-register.md §15.5](repos-register.md#155-what-each-feature-does)).

The closing line reads "every account, act-as line, service and secret is present in `<P>`". The
verdict needs `SA` (the `service_account` input) in its step `env:` for V2. Callers (`public`,
`invokers`) are not re-read, as today: F7's own job fails when it cannot write one.

<a id="the-sign-in-environment-check"></a>

### The sign-in Environment check

> Added in v8.5.0, only in the mode. See
> [repos-register.md §13](repos-register.md#13-test-sign-in-accounts-test_signin).

A test sign-in is tied to one repository and one GitHub Environment. Google checks those two;
only the Environment's own rule in GitHub limits the branch. So the verdict checks every
`{repo, environment}` pair of `test_signin` in the deploy register.

**The check is V6.** The plan calls it V5, but V5 is already the code of the check on F9's `changes`
output, and that one keeps it. V6 runs after V5 and before the closing line, in register order, and
fails on the first gap. Every line is `::error::V6 <found>. Fix: <fix>`, as for V1 to V5.

A pair is **the caller** when `<org>/<repo>` (the deploy register's `org`, the pair's `repo`) equals
`GITHUB_REPOSITORY` exactly. Any other pair is another repository.

| The pair's `repo` | Check | Found | Fix |
|---|---|---|---|
| the caller | `gh api repos/<org>/<repo>/environments/<env>` with `GITHUB_TOKEN` answers `HTTP 404` | `<repo>: Environment <env> does not exist: a job that names it would create it with no rule, and any branch could sign in as <d>-tester` | `create Environment <env> on <org>/<repo> with a branch or tag rule, then re-run env-up` |
| the caller | the Environment exists; `deployment_branch_policy.custom_branch_policies` is not `true`, or `.../environments/<env>/deployment-branch-policies` lists no policy | `<repo>: Environment <env> has no branch or tag rule: any branch could sign in as <d>-tester` | `add a branch or tag rule to Environment <env> of <org>/<repo>, then re-run env-up` |
| the caller | either read (the second is asked with `?per_page=100`) fails with anything other than the `HTTP 404` of the first row, or answers with something that cannot be judged: an entry of `branch_policies` that is not an object with a non-empty `name` and a `type`, both strings (the text then is `a deployment branch policy has no name or no type`), or a `total_count` that is missing, not a number, or larger than the number of entries read (the text then is `the list of deployment branch policies is not whole`) | `CANNOT-VERIFY Environment <env> on <org>/<repo>: <the error text of gh>` | `the verdict reads it with GITHUB_TOKEN, as check A3 does: see that the caller grants actions: read, then re-run env-up` |
| the caller | a rule, of a branch or of a tag, has a name with no literal character: made only of `*`, `?` and `/` | ``<repo>: Environment <env> has the <kind> rule `<name>`, which names no <kind> (only *, ? and /): any <kind> of that shape could sign in as <d>-tester`` | `replace the <kind> rule <name> of Environment <env> of <org>/<repo> with the <kinds> that may sign in, then re-run env-up` |
| another repository | the `org` of the register F9 read is not the `org` of the deploy register | `<repo>: Environment <env>: <register> is for the org <other org>, not <org>: what it lists says nothing about <org>/<repo>` | `point register_path at a register of <org> that lists <env> under environments of <repo>, then re-run env-up` |
| another repository | the register F9 read (`register_path`) does not list `<env>` under `environments` of `<repo>` | `<repo>: Environment <env> is not in <register>: list it there, so that its rule is written and read` | `add <env> under environments of <repo> in <register>, with branches or tags, then re-run env-up` |
| another repository | the pair is listed, and `<repo>` does not resolve to `enforce` there (its `mode`, else `defaults.mode`, else `report`) | `<repo>: Environment <env> is listed in <register>, but <repo> is in report there: F9 wrote no rule in this run` | `switch <repo> to enforce by a register PR (repos-register.md section 4), then re-run env-up` |
| another repository | listed and in `enforce`, and a name under `branches` or `tags` of that Environment is made only of `*`, `?` and `/` | ``<repo>: Environment <env> is listed in <register> with the <kind> rule `<name>`, which names no <kind> (only *, ? and /): any <kind> of that shape could sign in as <d>-tester`` | `replace <name> under <kinds> of <env> of <repo> in <register> with the <kinds> that may sign in, then re-run env-up: F9 removes the old rule` |

`<register>` is the path of the register F9 read. `<the error text of gh>` is cut to one line, as
`cannot_verify` does for every check.

**Why the register is enough.** For another repository the verdict has no token that can read GitHub, and it
gets none: that would be a new permission. It leans on three facts instead. The register cannot list
an Environment without `branches` or `tags` (F9's validator refuses it). In `enforce` F9 creates
the Environment with custom policies on, or switches them on, and adds each rule. And the verdict
runs only when the F9 job of the same run did not fail. A repository in `report` breaks the second
fact: F9 then writes nothing, so the pair would pass although no rule was ever written. Hence the row
on `report`. The list also counts only for its own `org`: a repository of the same name in another
organisation is a different repository.

**A rule that names nothing.** GitHub matches a deployment branch or tag rule as a file name
pattern, in which `*` does not cross a `/`
([GitHub's rules for deployment branches](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments#deployment-branches-and-tags)).
So a name made only of `*`, `?` and `/` picks refs by their shape and by nothing else: `*` is every
branch without a `/`, `**/*` every branch, `??` every branch of two characters. V6 refuses all of them,
as a branch rule and as a tag rule: whoever can push such a tag could sign in. `<kind>` is `branch` or
`tag`, and `<kinds>` is `branches` or `tags`. `main`, `release/*` and `v*` hold a literal character
and pass. V6 does not judge how broad a rule with a literal character or a character class is: that is
the project's own choice. F9's own validator accepts a refused name in a register; V6 refuses it for a
sign-in Environment only.

**A list that is not whole is not a pass.** The policy list is asked with `per_page=100`, in one call.
If its `total_count` is missing, is not a number, or is larger than the number of entries read, a rule
may be unread, so V6 is `CANNOT-VERIFY`.

- **A rule means a named branch or tag rule**, the kind F9 writes. An Environment set to "protected
  branches only" has none and fails with the second row's text.
- A pair with `retire: true` is skipped, also when its account is already deleted: no read, no line.
- A missing Environment or a read that fails never passes.
- A removed key leaves no pair to check. F6, F5 and F8 report what is left.
- A changed `repo` or `environment` is checked as the new pair.
- The verdict job gains `actions: read`, and its step gets `GH_TOKEN: ${{ github.token }}`, as the
  `doctor-github` step has. Callers already grant `actions: read` for `doctor-github`.
- The doctor has no such check: it runs before F9 has created anything. Its B12 does cover the
  tester's account name.
- **What was looked at.** When the deploy register has at least one `test_signin`, the verdict
  prints, before its closing line:
  `verdict: <n> test sign-in Environment(s) checked, <m> retired pair(s) not read`.
  With no `test_signin` it prints no such line, reads nothing, and its output is what it was. The
  closing line does not change.
- The pairs come from one read-only command,
  `register_facts.py test-signin <deploy-register> <environment-register>`: one line for each entry
  with `test_signin`, `<d> <repo> <environment> <live|retired> <listed 1|0> <mode>`. `listed` and
  `mode` are judged in the environment register; `mode` is `-` when that register does not hold
  `<repo>`.

<a id="the-deployers-environment-check"></a>

### The deployer's Environment check

> Added in v8.8.0, in both layouts. The key, the pairs, the eight outcomes and
> `main_only`: [repos-register.md §14](repos-register.md#14-one-sign-in-environment-for-a-deployer-environment-main_only).

A deployer whose service has an `environment` key signs in from one GitHub Environment. The verdict
checks that Environment, and then reads the deployer's own policy to say how far the project has
moved. This is part of V6. It runs after the test sign-in pairs and before the closing line. Unlike
those, it is **not** limited to the mode.

**The rows** come from one read-only command,
`register_facts.py deployer-signin <deploy-register> <environment-register>`: one line per
`cloud_run` service of the deploy register, in register order. It only wraps
`repos_derive.derive_deployers` and `repos_derive.environment_fact`, so F5 and the verdict cannot
disagree. The Environment is looked up in the register F9 read (`register_path`).

| Row | What V6 does | Counted as |
|---|---|---|
| a repo lists the deployer, no key | reads nothing | **O**, open |
| a key, but no repo lists the deployer | reads nothing | **U**, key without a link |
| no key and not listed | reads nothing | not counted |
| a key and listed: a pair | the three steps below | **L**, **P** or **A**, or the run fails |

For a pair, in this order, failing on the first gap with `::error::V6 <found>. Fix: <fix>`:

**1. The register's entry, for every pair.** The outcome of `environment_fact` decides, for a pair
of the calling repo as for any other:

| Outcome | Found | Fix |
|---|---|---|
| `other-org` | the "is for the org" text of the table above | the same |
| `repo-absent`, `not-listed` | the "is not in" text | the same |
| `report` | the "is in report there" text | the same |
| `tag-rule` | ``<repo>: Environment <env> is main_only in <register>, but lists the <kind> rule `<name>`: only the default branch <default> may sign in as <d>-deployer`` | `remove <name> under <kinds> of <env> of <repo> in <register>, then re-run env-up` |
| `no-rule` | `<repo>: the environments list of <repo> is refused in <register>: <first error>: no rule of it can be trusted, and any branch could sign in as <d>-deployer` | `correct environments of <repo> in <register>, then re-run env-up` |
| `match-all` | the "names no" text, ending `could sign in as <d>-deployer` | the same |
| `ok` | nothing: go on | |

`<name>` is the first pattern that breaks the key, in the entry's order. `<first error>` comes from
`register_facts.py`, with the outcome, and the shell only prints it. It is the first line that
`repos_env_plan.validate_repo` gives for that repo, without its `error: <repo>: ` start; it may be
about another Environment of the same repo. When the validator gives no line, the outcome was decided
by `environment_fact` itself, for a `main_only` key
([repos-register.md §14.4](repos-register.md#144-the-listed-environment-check)). The text is then the
sentence of [§14.5](repos-register.md#145-main_only) for the first entry of the list that breaks the
key: `environment <name>: main_only must be true or false`, or
`environment <name>: main_only allows only the default branch <default>: remove the <kind> rule <pattern>`.
Those are the words F9's validator prints once it knows the key, so the text is the same before and
after, and its test need not wait for that change.

**2. The live rule, for a pair of the calling repo, in addition.** The four live checks of
[the table above](#the-sign-in-environment-check) run, with `<d>-deployer` where it says
`<d>-tester`. Then, when the entry of that Environment carries `main_only: true`, the live rule is
judged by the same function as the register's (`repos_derive.main_only_breaks`, through
`register_facts.py`; the shell holds no copy of the rule). A live tag rule, or a live rule for
another branch, fails:

- found: ``<repo>: Environment <env> is main_only in <register>, but its live rule holds the <kind> rule `<name>`: only the default branch <default> may sign in as <d>-deployer``
- fix: `remove the <kind> rule <name> from Environment <env> of <org>/<repo>, then re-run env-up`

For a pair of another repository the verdict cannot read the live rule, as for a tester. There F9
of the same run has already removed every pattern the register does not list.

**3. The deployer's policy.** One read,
`gcloud iam service-accounts get-iam-policy <d>-deployer@P... --format=json`, as `SA`. Only the
lines with `roles/iam.workloadIdentityUser` whose member lies under
`.../projects/<number>/locations/global/workloadIdentityPools/<pool>/` are judged: the sign-in
lines of this pool. A line with an IAM condition is counted like any other here: F5 refuses such a
policy, so the run is red before the verdict. "Its own repo" is the pair's repo, as in
[F5](repos-wif-link.md#what-f5-plans-for-a-pair).

| The sign-in lines of this pool | Result |
|---|---|
| no subject line of the pair | fails. Found: `<d>-deployer has no sign-in line for Environment <env> of <org>/<repo>`. Fix: `F5 did not write it: read the f5 job log, then re-run env-up` |
| the subject line, and a line of its own repo that a prune removes (its whole-repo line, an old subject line) | **P**, waiting for the prune. Exit `0` |
| the subject line, no such line, but another sign-in line of this pool | **A**, with another sign-in line. Exit `0`. No prune removes it; F5 reports it as `unregistered-binding`. It is one of three kinds, below |
| the subject line and nothing else | **L**, limited |
| the read fails | `CANNOT-VERIFY` ("the policy of `<d>-deployer`"). Fix: `read the f5 job log, then re-run env-up` |

**A line counted under A is one of three kinds.** F5 does not take any of them for a line of the
pair's own repo, so no run removes it:

- a line of **another repository**: its whole-repo line or one of its subject lines;
- a line for the **whole pool** (`principalSet://.../workloadIdentityPools/<pool>/*`), which is wider
  than any whole-repo line;
- a line of **this repository in another form**, for example a subject that holds owner and
  repository ids ([repos-register.md §13.6](repos-register.md#136-limits)). It does not start with
  the pair's subject prefix.

**A person removes it, and only after finding out who signs in with it.** The line of the third
kind may be the repo's only working sign-in: a repository whose token carries the id form signs in
through that line and not through the pair's. Such a repo must not have the key at all. The road is
in [repos-register.md §14.9](repos-register.md#149-how-a-project-moves), step 5. Until the line is
gone, F5 is not `in-sync` for the repo and the weekly run is red.

**"Limited" speaks of this pool and the sign-in role, and of nothing else.** A line of another
pool, or another role on the account, is not read into it. F5 reports those, and a repo is
`in-sync` in F5 only without them. So the proof after a prune is F5's `in-sync` together with L.

**A tag rule without `main_only` is counted, not failed.** A pair that passes, whose Environment
admits a tag and whose entry has no `main_only: true`, also counts under **T**. For the calling repo
that is a live tag rule; for another repository it is a `tags` list on the register's entry.

**The count line.** Always printed, in both layouts, after the test sign-in count line (when there
is one) and before the closing line. It goes to the log and, as one line, to the job summary:

`verdict: D deployer(s): L limited, P waiting for the prune, A with another sign-in line, O open, U key without a link, T with a tag rule`

with numbers for the letters, for example
`verdict: 4 deployer(s): 1 limited, 1 waiting for the prune, 1 with another sign-in line, 1 open, 0 key without a link, 1 with a tag rule`.

- **D** is L + P + A + O + U. A service with no key whose deployer no repo lists is not in it.
- **P goes to 0 after the prune.** A line that no prune removes is under A, never under P.
- **T** is counted beside the others: a pair under T is also under L, P or A.
- The line is printed with `D` at 0 too. It holds neither "V6" nor "test sign-in".
- It is never an annotation and never changes the exit code.

| The verdict is | When |
|---|---|
| green | every pair passes steps 1 to 3. Open deployers (O), pairs that wait for the prune (P), pairs with another sign-in line (A), keys without a link (U) and tag rules without `main_only` (T) are counted and never fail it |
| red | a pair's Environment is not `ok` in the register; for the calling repo, a live check fails; a `main_only` Environment has a tag rule or a second branch, in the register or, for the calling repo, live; a pair's subject line is missing; or a read fails (`CANNOT-VERIFY`) |

There is no annotation for O, P and U because the project clears each of them by its own steps
([repos-register.md §14.9](repos-register.md#149-how-a-project-moves)), and a project that sets no
key must not get a warning for it. A has none either, because F5 already warns about that line as
`unregistered-binding`; no step clears it, a person does. Such a project sees one new line, with every linked deployer
under O.

- **env-up hands F5 the register F9 reads**: its F5 call passes
  `environments_register_path: ${{ inputs.register_path }}`. It never passes `prune`.
- **The verdict needs the project number and the pool** in its step `env:`, to tell this pool's
  lines apart.
- **Not measured:** that `SA` may read a deployer's policy from the verdict job. It is the identity
  the F5 job reads the same policy with, in the same run, so a refusal here would be new.
- **A green verdict does not prove the token's subject.** That takes one deploy from the
  Environment ([deploy-cloud-run](deploy-cloud-run.md#the-sign-in-subject-is-printed-and-can-be-required)).
- The tests are named in [repos-register.md §14.12](repos-register.md#1412-tests-by-unit).

V5 is the check on F9's `changes` output (D3). The summary ends with what the runbook does next: the owner's hand steps (the sign-in client, whose
id goes into Environment `<env>` as a variable; third-party secret values into Environment
`<env>`), then the app's sync, provision and deploy.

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
      # register_path defaults to repos.yaml. A project that keeps its deploy wiring in a
      # second file names it here (D3); F9 keeps reading register_path:
      # deploy_register_path: deploy/repos.stage.yaml
      domain_mapper_service_account: domain-mapper@example-app-staging.iam.gserviceaccount.com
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
2. For each row A1-A5b and B1-B11: only that prerequisite missing → exit 1, exactly one `::error::`
   line, which names that check's id and its fix text; no check after it was called (the stub log
   ends at that check).
3. Two prerequisites missing (B5 and B10) → the error names B5 only (first in order).
4. A3: `repo-admin` exists with policies `main:branch` and `release/*:branch` → fails A3 (exactly
   one policy required).
5. A5a/A5b (one register): the repos with `deploys` are `mode: report` (inherited from
   `defaults`) → fails A5a naming the first such repo that lists `env`, with the register-PR fix
   (A5a is judged first). A repo with no `deploys` that lists `env` and is in `report` → fails
   A5a. Turnstile set and `turnstile_sitekey_repo` does not list `env` → fails A5a. `defaults.mode`
   (F6's unit) in `report` while every repo is `enforce` → fails A5b.
5a. Two registers (D3): an environment register with `environments` and no `deploys`, and a deploy
   register with `deploys` and `service_accounts` and no `environments` → A4, A5a and A5b pass.
   The same two files judged as ONE register (either alone) fail A5a or A5b, so the case is not
   vacuous. A5a fails on the environment register (a repo listing `env` in `report`; the
   Turnstile repo not listing `env`) while the deploy register is fine; A5b fails on the deploy
   register (a `deploys` repo in `report`; F6 in `report`) while the environment register is fine.
   A4 names the deploy file when it is missing or invalid. `doctor-gcp` and the verdict take their
   services from the deploy register (B5 probes `<d>-run` of a service only the deploy register
   lists). An empty `deploy_register_path` behaves exactly as one register.
6. B3: the stub answers `SERVICE_DISABLED` for `run.googleapis.com` → the fix names
   `baseline.apis`, not a permission; the stub log holds B3's three probes and no
   `testIamPermissions` call (B3 runs before B4).
7. B5: the stub answers `PERMISSION_DENIED` (not `NOT_FOUND`) → `CANNOT-VERIFY`, never "does not
   exist".
8. B6: service missing and the `<d>-run` policy lacks `SA` → fails B6; service present and the
   policy lacks `SA` → passes (only a new service needs the line).
9. B7: a `pool` other than the one in the provider path fails, naming both; so does another
   `project_number`; a provider path of another shape fails and shows it; a matching path passes and
   the stub log holds no `workload-identity-pools` call. The `doctor-gcp` step gets
   `workload_identity_provider` through `env:`.
10. B10: CNAME `GHS.GoogleHosted.com.` → passes (case and dot normalised); no CNAME but A records →
    fails with the "proxied" hint; CNAME to another host → fails naming that host.
11. Optional steps: empty `domain_mappings` → B8, B9, B10 skipped and listed as skipped; empty
    `turnstile_widget_name` → B11 skipped. Half the Turnstile inputs set → fails A2;
    `domain_mappings` set without `domain_mapper_service_account` (or the reverse) → fails A2.
11a. B4/B8 split: B4's `testIamPermissions` body asks no `run.domainmappings.*` permission; B8's
    asks exactly `run.domainmappings.create`, `run.domainmappings.get`,
    `run.authorizeddomains.list`, `run.services.get`, with `DM`'s token, not `SA`'s. B9's
    authorized-domains `GET` carries `DM`'s token.
12. No secret value reaches the log: with `app_key` and `cf_turnstile_token` set to a marker string,
    the marker never appears in stdout, stderr or the stub log.

**Verdict:**

13. Every deployer, `deployed_by` line, service and secret present → exit 0, no write in the log.
14. `deployed_by` missing on one `<d>-run` → exit 1 with the "re-run its Provision for `<P>`" fix.

**Structure (parse `env-up.yml` with PyYAML, no execution):**

15. Job order by `needs:` (`verdict` additionally needs `f9-environments`, 18b) is exactly doctor-github → doctor-gcp → f9 → f6 → f5 → f7 → f8 →
    domain-mappings → turnstile → verdict.
16. Every nested `uses:` is `Just-Git-Dev/reusable-workflows/.github/workflows/<x>.yml@<full sha>  # vX.Y.Z`
    with `vX.Y.Z` in the comment equal to the file's `WORKFLOW_VERSION` stamp, and no tag form left; `scripts/stamp_version.py --check`
    covers the file.
17. No job uses `secrets: inherit`; F8's call passes `prune: false` or omits it; no input named
    `mode`, `prune` or `dry_run` exists; the `domain-mappings` and `turnstile` jobs pass
    `dry_run: false` literally (D9); the `domain-mappings` job passes
    `service_account: ${{ inputs.domain_mapper_service_account }}`, never `inputs.service_account`.
18. `doctor-github` has no `environment:`; `doctor-gcp` and `verdict` have
    `environment: ${{ inputs.environment }}`; every `uses:` job has **no** `environment:` key and
    passes `with: environment: ${{ inputs.environment }}`.
18a. The `if:` of `domain-mappings`, `turnstile` and `verdict` equal the table under
    [Jobs](#jobs) (each begins `!failure() && !cancelled()`), so an empty `domain_mappings` with a
    widget set still runs `turnstile` and `verdict`. (That run itself is proven live, not in a
    step test: GitHub's skip propagation cannot be stubbed.)
18b. `verdict` lists `f9-environments` in `needs:` and passes
    `${{ needs.f9-environments.outputs.changes }}` to its verdict step as `F9_CHANGES` (through
    `env:`). The verdict script (D3): no changes (`[]` or empty) prints the one-line "No changes
    outside `<env>`."; changes only in `env` print the same one line and list no row; mixed
    changes list exactly the rows of other environments under the heading; malformed output
    fails the verdict.
19. No string `cloudflare.com` and no secret whose name contains `DNS` appear in the file.
20. `deploy_register_path` is an optional input with default `''`. F6, F5, F7 and F8 pass
    `register_path: ${{ inputs.deploy_register_path || inputs.register_path }}`; F9 passes
    `register: ${{ inputs.register_path }}`; `doctor-github`, `doctor-gcp` and `verdict` get
    `DEPLOY_REGISTER: ${{ inputs.deploy_register_path }}` beside `REGISTER` through `env:`.

**Mode `accounts: project-owned` (D10, added in v8.2.0):**

21. Key absent: cases 1 to 20 pass unchanged, and the output names neither B12 nor B13.
22. Mode on, empty project (no `<d>-run`, no `<d>-deployer`, no service): the doctor passes, prints
    `doctor: skipped (accounts: project-owned): B5 B6`, and the stub log holds no `get-iam-policy` on
    `<d>-run`.
23. B12: `<d>-run` in the list without the marker → fails B12 naming it; the same for `<d>-deployer`;
    both marked → passes; a description `[project-owned]x` (no space) or `[Project-owned] x` → fails.
    The list read is refused, or does not hold `SA` → `CANNOT-VERIFY` with the creator fix. The stub
    log holds one `list` and no B12 `describe`.
23a. A recently deleted `<d>-run`: not in the list, while the stub answers `describe` with
    `PERMISSION_DENIED ... (or it may not exist)` → B3 and B12 pass.
24. B13: a name in `also_deployed_by` that is not in the list → fails B13 naming it, without a sleep;
    an `invokers` name ending `-run` is not asked; no outside names → `skip B13 (no input)`.
25. B4 in the mode asks `iam.serviceAccounts.list`; without the key it does not. `list` missing → the
    creator fix; `run.services.create` missing → today's fix; both missing → one `::error::` line with
    both fixes, the creator fix first.
26. Verdict in the mode: all lines present → exit 0; the line missing for `SA`, for the deployer, or
    for an `also_deployed_by` account → V2 naming that account; `<d>-run` missing → V1; unmarked → V1
    with the marker text and no wait; the policy read is refused → V2 `CANNOT-VERIFY`. No text in the
    output holds "access-provisioning".
26a. Verdict wait (`REPOS_RETRY_SLEEP_SECONDS=0`): the act-as line appears in round 5 → exit 0, two
    progress lines with the act-as text of D10, "20 s" in them; it never appears → 22 rounds, then one V2
    error; V1 and V2 both late → still 22 rounds at most, and one line a minute, naming the V1 gap.
27. Two registers: the key in the deploy register turns the mode on; the key only in the environment
    register does not.
28. Order by `needs:` is the same as case 15; no call passes `report_only`; `verdict` has
    `timeout-minutes: 30` and `SA` in its step `env:`.

**Test sign-in accounts (added in v8.5.0):**

29. No `test_signin` in the deploy register: cases 1 to 28 pass unchanged; the output holds no
    `V6` and no "test sign-in" line, and the stub log holds no read of an Environment by the verdict.
30. B12: `<d>-tester` in the list without the marker fails B12 naming it, for a live and for a
    retired entry. V1: a live tester that is missing is waited for and then fails V1; a retired one
    that is missing passes.
31. V6, the caller: `HTTP 404` gives the "does not exist" text; no custom policies, or an empty
    policy list, gives the "no branch or tag rule" text; one branch rule passes; one tag rule
    passes; `HTTP 403` or `HTTP 500` on either read gives `V6 CANNOT-VERIFY`.
32. V6, another repository: not listed gives the "is not in" text; listed and in `report` gives the
    "is in report there" text; listed and in `enforce` passes, and the stub log holds no read of
    GitHub for it.
33. V6: a pair with `retire: true` is not read and is counted in the "not read" number.

Added with the three rules above, listed here so that the numbers before stay:

- 31a. V6, the caller: a branch rule or a tag rule `*`, `**`, `**/*`, `*/*`, `?`, `??`, `?*` or `?*/?`, alone or
  beside `main`, is refused and the text says which kind; `main`, `release/*`, `v*`, `*-stable`,
  `release/**/*` and `[ab]*` pass; an entry that cannot be judged gives `V6 CANNOT-VERIFY`, and so does a
  `total_count` that is missing, not a number or larger than the list; 100 rules are read by one call.
- 32a. V6, another repository: the same names under `branches` or `tags` in the register F9 read are refused;
  `main`, `release/*`, `v*` and a list with such tags only pass.
- 32b. V6, another repository: a register F9 read of another `org` gives the "is for the org" text.

**Idempotence (DoD item "env-up re-run on a finished stage: zero writes"):** proven live, not in
a step test: the second run on a finished environment shows `in-sync` only in every F-job summary,
`no-op` in the mapping job and `unchanged` in the Turnstile job. Record the run id.

## Open points for the builder

Verify these before relying on them; each is INFERRED, not measured:

- `dig` is on the `ubuntu-latest` image (else install `dnsutils` in the step).
- `GITHUB_TOKEN` with `actions: read` can read `GET /repos/{o}/{r}/environments/{name}` and its
  deployment-branch-policies on a private repo. No measured analogue exists in this repo (F9's
  read token is an App installation token, and F9's job grants `GITHUB_TOKEN` only
  `contents: read`); measure it on the first run. V6 (added in v8.5.0) leans on the same read: if
  it is refused, V6 fails as `CANNOT-VERIFY`, never passes.
- Which copy of `RELEASE_APP_KEY` a caller's `uses:` job (no environment) actually reads: the
  `repo-admin` Environment secret §9 documents, or a repository/organization-level copy.
  **Partly answered 2026-12-07** by a consumer's existing F9 v4.0.0 caller: its `uses:` job (no
  environment of its own) passes `app_id: ${{ vars.RELEASE_APP_ID }}` and
  `app_key: ${{ secrets.RELEASE_APP_KEY }}`, and its last run (2026-10-21) minted both App tokens,
  so the key arrived non-empty. That repo shows `RELEASE_APP_KEY` only in Environment
  `repo-admin`, with no repository-level copy; whether an organization-level copy exists is
  CANNOT-VERIFY (org secrets answer 403 without `admin:org`). Still INFERRED: that the App ID
  works as env-up's `client_id` (F9 v4.0.0's input was `app_id`). The consumer's first env-up run
  settles it; B1 and F9's mint step name the problem if it does not.
- `repo-admin` and `domain-mapper` authenticate through the same `workload_identity_provider`: the
  access side creates one pool and provider per project and both SAs admit the same `repo-admin`
  Environment subject (from the owner ruling's wording; not measured). If a project uses a
  separate provider, env-up needs a `domain_mapper_workload_identity_provider` input.
- An API-disabled project answers `SERVICE_DISABLED` before the permission check on
  `describe`, so B3 can classify it.
- `testIamPermissions` on the project answers for a caller with no `resourcemanager.projects.get`.
