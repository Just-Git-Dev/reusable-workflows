# repos-register — repos as code

A project lists every GitHub repository it owns in one file, `repos.yaml`, kept in its root
repo (`<org>/project` below). A family of small reusable workflows acts on that register:
validate it, create missing repos, report or enforce repo settings and variables, create the
project's own GCP service accounts, link a repo to a GCP deploy identity (repo-level WIF), and
scope each deploy identity to the one service it deploys.

This page is the **contract** for the register format, for each feature, and for the planner
output every feature shares. It is written before the workflows exist (design of record,
2026-10-20); each feature's own `docs/<workflow>.md` page lands with its workflow and links back
here. Nothing on this page is implemented until that page exists.

## Contents

1. [The design in five lines](#1-the-design-in-five-lines)
2. [The register — `repos.yaml`](#2-the-register--reposyaml)
3. [Schema `schemas/repos.v1.json`, in words](#3-schema-schemasreposv1json-in-words)
4. [Report vs enforce](#4-report-vs-enforce)
5. [The NEVER list](#5-the-never-list)
6. [Features F1-F9 (each works alone)](#6-features-f1-f9-each-works-alone)
7. [Planner / workflow split](#7-planner--workflow-split)
8. [The planner action list — the contract](#8-the-planner-action-list--the-contract)
9. [The `repo-admin` environment](#9-the-repo-admin-environment)
10. [Minimal caller](#10-minimal-caller)
11. [Branch protection — not supported yet](#11-branch-protection--not-supported-yet)
12. [The opt-in mode `accounts: project-owned`](#12-the-opt-in-mode-accounts-project-owned) (added in v8.2.0)
13. [Test sign-in accounts (`test_signin`)](#13-test-sign-in-accounts-test_signin) (added in v8.5.0)
14. [One sign-in Environment for a deployer (`environment`, `main_only`)](#14-one-sign-in-environment-for-a-deployer-environment-main_only) (added in v8.8.0)
15. [Cloud Run Jobs (`cloud_run_job`)](#15-cloud-run-jobs-cloud_run_job) (added in v8.9.0, not released yet)

Sections 1 to 11 describe the default layout. A register that sets `defaults.accounts: project-owned`
follows section 12 wherever the two differ.

## 1. The design in five lines

- **One register per project**, in the project's own root repo — never in a central repo.
- **One reusable workflow per feature.** A project calls only the ones it adopted. Each feature
  works alone, but bringing up an environment uses one fixed order
  ([§6, "Environment bring-up order"](#environment-bring-up-order)).
- **Each feature reads only its own keys** and ignores every other key, so no feature requires
  another, and a later feature adds a key without touching the rest.
- **Report first.** A repo starts in `mode: report` (differences listed, nothing changed) until
  the register switches it to `enforce`.
- **The NEVER list ([§5](#5-the-never-list)) is enforced in the planner**, not only in the
  workflow: a forbidden action cannot appear in a plan, so no workflow bug can apply one.

## 2. The register — `repos.yaml`

```yaml
version: 1
org: Example-Org                  # the GitHub org every repo below lives in
defaults:                         # applied to every repo unless the repo overrides the key
  mode: report                    # report | enforce
  visibility: private             # private | internal — checked and reported, never changed
  default_branch: main
  settings: {delete_branch_on_merge: true, allow_auto_merge: false}

service_accounts:                 # F6: SAs the project creates in its own GCP project
  - name: payments-api-deployer
    description: "CI deployer for payments-api only (owner: payments team, 2026-10-20)"
  - name: payments-api-run
    description: "Cloud Run runtime identity of payments-api (owner: payments team)"

repos:
  - name: payments-api
    kind: go-service              # free text today; a future skeleton feature keys on it
    description: "Payments HTTP API"
    variables: {GCP_WIF_PROVIDER: "projects/123/locations/global/workloadIdentityPools/p/providers/github"}
    gcp: {service_accounts: [payments-api-deployer]}    # F5: SAs this repo may act as
    deploys:                                            # F7: what this repo may deploy
      - cloud_run: payments-api
        region: europe-west1                            # runtime SA is derived: payments-api-run
        image_repository: europe-west1/services         # <location>/<GAR repository>
        env_secret: true                                # F8: secret payments-api-env (derived name)
        public: true                                    # F7: anyone may call it (allUsers run.invoker)
  - name: ledger-worker
    status: new                   # F2 creates it if missing
    mode: enforce                 # overrides defaults.mode for this repo only
    deploys:
      - gke: {cluster: europe-west1/main, namespace: ledger, workload: ledger-worker}  # reported unsupported
  - name: billing-web
    rename_from: legacy-billing   # the ONLY way a rename ever happens
```

### Which feature reads which key

| Key | Read by | Notes |
|---|---|---|
| `version`, `org` | every feature | `version` must be `1`; `org` is the owner of every repo listed |
| `defaults.*` | the feature that reads the defaulted key | a repo's own key wins over the default |
| `repos[].name` | every feature | the repo's identity; unique in the file |
| `repos[].mode` | F2-F7, F9 | `report` or `enforce` ([§4](#4-report-vs-enforce)) |
| `repos[].status`, `repos[].rename_from` | F2 create | `status: new` = create if missing |
| `repos[].description`, `visibility`, `default_branch`, `settings` | F3 settings | |
| `repos[].variables` | F4 variables | NON-secret values only |
| `repos[].gcp.service_accounts` | F5 WIF link | SAs must already exist; F5 never creates one |
| top-level `service_accounts:` | F6 service accounts | create-if-missing only |
| `repos[].deploys` | F7 deploy scope | Cloud Run entries; a GKE entry is reported `unsupported` |
| `repos[].deploys[].public` | F7 deploy scope | `true` = anyone may call this Cloud Run service (`allUsers` holds `roles/run.invoker` on it); absent = private; any other value is an error |
| `repos[].deploys[].env_secret` | F8 secrets | `true` = this Cloud Run entry gets the secret `<cloud_run>-env`; any other value is an error (the name is derived, never chosen) |
| `defaults.accounts` | F1, F5, F6, F7, F8, env-up | added in v8.2.0: `project-owned`, or absent (today's layout) ([§12](#12-the-opt-in-mode-accounts-project-owned)) |
| `repos[].deploys[].also_deployed_by` | F7, env-up | added in v8.2.0, only in `accounts: project-owned`: shared deploy accounts that may also act as `<d>-run` |
| `repos[].deploys[].invokers` | F7, env-up | added in v8.2.0, only in `accounts: project-owned`: service accounts that may call this service |
| `repos[].deploys[].cloud_run_job`, `runs_as`, `starter` | F1, F5, F6, F7, F8 (F5 and F8 validation only) | added in v8.9.0 (not released yet), only in `accounts: project-owned`: a Cloud Run Job, the account it must run as, and who may start it ([§15](#15-cloud-run-jobs-cloud_run_job)); the entry's `region` is the Job's |
| `repos[].deploys[].test_signin` | F1, F5, F6, F7 (validation), F8, env-up | added in v8.5.0, only in `accounts: project-owned`: derives the account `<d>-tester` ([§13](#13-test-sign-in-accounts-test_signin)) |
| `defaults.environment`, `repos[].deploys[].environment` | F1, F5, F6, F7, F8 (validation), env-up | added in v8.8.0, in both layouts: the one GitHub Environment whose jobs may sign in as `<d>-deployer` ([§14](#14-one-sign-in-environment-for-a-deployer-environment-main_only)) |
| `repos[].environments[].main_only` | F9, F5, env-up | added in v8.8.0, in both layouts: `true` = this Environment allows the default branch only ([§14.5](#145-main_only)) |
| `repos[].writers` | F9 in a `report_only` run; F1, F5, F6, F7, F8 (validation only) | added in v8.8.0, only in `accounts: project-owned`: the people and teams who may push to the repo, compared with GitHub ([§14.2](#142-validator-rules)) |
| `repos[].environments` | F9 environments | GitHub deployment environments of this repo and their branch/tag policy ([§6](#6-features-f1-f9-each-works-alone)); no secrets, no reviewers |
| `repos[].kind` | nobody yet | inventory only |

**Unknown keys are ignored by every feature** — at any level, including inside a repo entry. A
feature never fails on a key it does not own, and never emits an action for one. The schema
([§3](#3-schema-schemasreposv1json-in-words)) allows additional properties for the same reason.

**Removing a repo from the register means "stop managing it".** No feature emits any action for
a repo that is not listed: it is not deleted, archived, renamed or reset. The same holds for a
removed service account, variable, link or deploy entry.

## 3. Schema `schemas/repos.v1.json`, in words

The JSON Schema (draft 2020-12) ships as `schemas/repos.v1.json` in this repo, with the workflows.
F1 validates against it; every planner validates the parts it reads before planning.

- **Top level** — required: `version` (integer, const `1`), `org` (string, a GitHub login:
  `^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$`), `repos` (array, may be empty). Optional: `defaults`
  (object), `service_accounts` (array). Additional properties allowed (ignored).
- **`defaults`** — optional keys `mode`, `visibility`, `default_branch`, `settings`, same types
  as on a repo. Added in v8.2.0: `accounts` (const `project-owned`; absent = today's layout). It has
  no per-repo form. Its rules, and the two `deploys` keys that need it (`also_deployed_by`,
  `invokers`), are in [§12.2](#122-keys-and-validator-rules). Added in v8.8.0:
  `environment` (string, the Environment-name pattern of rule 12), allowed in both layouts
  ([§14](#14-one-sign-in-environment-for-a-deployer-environment-main_only)).
- **`repos[]`** — object; required: `name` (string, `^[A-Za-z0-9._-]{1,100}$`, unique across the
  array). Optional:
  - `kind` (string), `description` (string, ≤ 350 chars)
  - `status` (enum `new` | `existing`; absent = `existing`)
  - `rename_from` (string, same pattern as `name`, must differ from `name` and from every other
    entry's `name`)
  - `mode` (enum **`report` | `enforce`**)
  - `visibility` (enum **`private` | `internal`**). **`public` is not allowed** — a register that
    says `public` is invalid, not merely ignored.
  - `default_branch` (string, non-empty)
  - `settings` (object; v1 keys: `delete_branch_on_merge`, `allow_auto_merge`,
    `allow_squash_merge`, `allow_merge_commit`, `allow_rebase_merge`, `has_issues`, `has_wiki`,
    `has_projects`, `secret_scanning` — all boolean; other keys are ignored). `secret_scanning`
    drives BOTH secret scanning and its push protection (see F3 below)
  - `variables` (object, keys `^[A-Z_][A-Z0-9_]*$` and not starting with `GITHUB_`, values
    string). Secrets never go here.
  - `gcp` (object): `service_accounts` (array of SA names, pattern below, unique)
  - `deploys` (array). Each item has **exactly one** of:
    - (added in v8.9.0, not released yet) `cloud_run_job` (string, a Cloud Run job name), with
      `region` and `runs_as` required and `starter` optional
      ([§15](#15-cloud-run-jobs-cloud_run_job));
    - `cloud_run` (string, the service name) — then `region` (string) and
      are required, `image_repository` (`<location>/<repository>`) is optional.
      `runtime_service_account` is optional and **derived**: the runtime SA is always
      `<cloud_run>-run`; a value that is present must equal it, or F7 exits `1`.
      `env_secret` is optional and must be the boolean `true` when present (F8; the secret name
      `<cloud_run>-env` is derived, so a string such as `web-env` is refused). `test_signin` (added
      in v8.5.0, only in `accounts: project-owned`) is `{repo, environment}` with an optional
      `retire: true` ([§13](#13-test-sign-in-accounts-test_signin)). `environment` (added in v8.8.0, both layouts) is a string with the same Environment-name pattern
      ([§14](#14-one-sign-in-environment-for-a-deployer-environment-main_only)). `public` is optional
      and must be the boolean `true` when present (F7); a private service omits the key. A `cloud_run` name
      may appear under only one repo (a deployable belongs to exactly one repo; F1-F9 refuse a
      register that lists it twice);
    - `environments` (array, optional; F9). Each entry is an object with required `name`
      (string, `^[A-Za-z0-9._-]{1,100}$`, unique within the repo) and at least one of `branches`
      (array of non-empty branch-name patterns) or `tags` (array of non-empty tag-name patterns);
      anything else on the entry is ignored, except `main_only` (added in v8.8.0:
      a boolean, [§14.5](#145-main_only)). An entry with neither is an error. Required reviewers,
      wait timers and secrets are deliberately not keys (reviewers return HTTP 422 on a free
      private repo; secrets belong to `distribute-env-secrets` and the owner). The same `name` may
      appear under different repos;
    - `gke` (object, all required: `cluster` as `<location>/<name>`, `namespace`, `workload`). The
      schema accepts it so a register can record intent, but F7 does not act on it
      ([§6](#6-features-f1-f9-each-works-alone)).
  - **Names that reach a command line** (`cloud_run`, `region`, `image_repository`, every repo
    name and `rename_from`, `default_branch`, SA names, the `gke` fields) are checked against
    patterns and may never start with `-`, so no register value can turn into a flag: Cloud Run
    service `^[a-z]([-a-z0-9]{0,61}[a-z0-9])?$`, region `^[a-z]+-[a-z]+[0-9]$`, repo name
    `^[A-Za-z0-9._-]{1,100}$` that does not start with `-` and is not `.` or `..`. Free text
    (descriptions, variable values) is always the value of a `--field name=value` argument, never
    a positional, so it is not pattern-checked.

- **`service_accounts[]`** — object; required: `name` and `description`.
  - `name`: string, **6-30 chars, `^[a-z][a-z0-9-]*$`** (the GCP account-id rule; the schema
    pattern is `^[a-z][a-z0-9-]{4,28}[a-z0-9]$`, which also forbids a trailing hyphen as GCP does).
  - `description`: string, non-empty, ≤ 256 chars — **required** (fleet rule: every SA says what
    it is for, who owns it, when and why it was made).
  - optional `display_name` (string, ≤ 100 chars).
- **Deployer naming** (F7, not schema-enforced): one deployer SA per deployable, conventionally
  `<deployable>-deployer`; the name must still fit 30 chars, so long service names abbreviate.

## 4. Report vs enforce

| | `report` (the default) | `enforce` |
|---|---|---|
| What the planner emits | `drift` entries only — never a write action | the write actions |
| What the workflow does | lists every examined repo in the job summary with its drift or "in sync" | applies the actions in order, then lists them |
| Token | the narrowest read permission the feature has | the write permission |

**Every repo added to the register starts in `report`**, because `defaults.mode` is `report` and
a repo inherits it. A repo moves to `enforce` only by a reviewed register change. The mode is per
repo: one repo can be enforced while the rest are reported.

F1 has no mode (it writes nothing). F6 has no repo, so it reads `defaults.mode` (an SA entry may
carry its own `mode`, same enum). A derived test sign-in account (`<d>-tester`, [§13](#13-test-sign-in-accounts-test_signin),
added in v8.5.0) has no entry of its own: in F5, F6 and F8 its mode is that of the repo whose
`deploys` holds the `test_signin` key (that repo's `mode`, else `defaults.mode`, else `report`).

## 5. The NEVER list

No feature, in any mode, ever:

1. **deletes** a repository;
2. **archives** a repository;
3. **makes a repository public** (`visibility` is checked; `visibility: public` is invalid in the
   register). A Cloud Run service is a different thing: F7 lets anyone call one only when its
   `deploys` entry says `public: true` ([§6](#6-features-f1-f9-each-works-alone));
4. **renames** a repository unless that repo's entry says `rename_from:` explicitly;
5. **creates a service-account key** (deploys are keyless, WIF only);
6. **deletes a service account**;
7. **grants a project-level IAM role** (only resource-level bindings: on one SA, one Cloud Run
   service, one Artifact Registry repository, one `<d>-env` secret; project-level grants are the
   access-provisioning owner's, done by a human config change);
8. removes or changes a binding it did not add — F5 **adds**
   `roles/iam.workloadIdentityUser` principalSets and never removes one. The first exception (added in
   v8.5.0) is the sign-in line of a test sign-in account, `<d>-tester`: F5 removes a retired or
   replaced line, and F8 removes a retired tester's reader line without `prune`
   ([§13](#13-test-sign-in-accounts-test_signin)). The second exception (added in v8.8.0, not
   released yet): in a run with `prune: true`, F5 removes a paired deployer's whole-repo line or old
   subject line of its own repo, once the wanted line is live
   ([§14](#14-one-sign-in-environment-for-a-deployer-environment-main_only));
9. **writes the policy of, or creates or edits, a service account that is not the project's own.**
   One writer per service-account policy (owner ruling 21): the NAME says who writes it. A
   `^[a-z][a-z0-9-]*-deployer$` account is the project's (F5 links it, F6 creates and updates it);
   every other account (`repo-admin`, the CI accounts, every runtime `<d>-run`) belongs to the
   access-provisioning side, which is the only writer of its policy. `repo-admin` fails the suffix
   rule by name, so no list has to be kept in step. The old `protected_service_accounts` input was
   **removed** (owner ruling 2026-10-20: no release had shipped it). Why: linking `repo-admin` to a repo would hand its
   power to every branch and pull-request job of that repo, with no environment review in the way.
   This is a mistake-guard, not a barrier: `repo-admin` can still write project-wide, and the exact
   audit on the access-provisioning side is what detects a breach. In `accounts: project-owned`
   (added in v8.2.0) the project also owns `<d>-run`, and the marker, not the name alone, says who
   owns an account ([§12](#12-the-opt-in-mode-accounts-project-owned)), and `<d>-tester` of a
   service with `test_signin` is the project's too ([§13](#13-test-sign-in-accounts-test_signin));
   there is still one writer per policy;
10. **changes the visibility of an existing repository, in either direction** (F3 reports a
    difference and never writes it, in `report` and `enforce` mode alike; a human flips it in
    GitHub). Making a public repository private cannot be undone: stars and watchers are lost.
    Visibility is only ever set when F2 creates a repo.
11. **deletes an environment** (F9 plans no delete verb; deleting an environment deletes the
    secrets stored in it, which nothing here can restore). An environment the register does not
    list is reported (`unmanaged-environment`), never touched.

**Removing a repo (or SA, variable, link, deploy entry) from the register = stop managing it.**

**Where it is enforced:** in the planner. The planner's action vocabulary
([§8](#8-the-planner-action-list--the-contract)) contains no verb for any item above, and a
register that would need one (a `public` visibility, a `rename_from` that collides with an
existing repo) is refused with an error, not planned around. The workflow checks every action
name against the same allow-list before applying it — defence in depth, not the primary control.

<a id="6-features-f1-f9-adopt-any-one-alone"></a>

## 6. Features F1-F9 (each works alone)

Each feature works alone: no feature reads another's keys, and each row lists what you must have
to adopt that feature by itself. **But bringing up an environment uses one order**, because some
features act on what an earlier one created
([Environment bring-up order](#environment-bring-up-order), below the feature list).

| # | Workflow | Reads | Credential | Writes |
|---|---|---|---|---|
| F1 | `repos-register-check.yml` | the whole file, against the schema | none | nothing |
| F2 | `repos-create.yml` | `status`, `rename_from`, `visibility`, `default_branch`, `description` | App token: `administration:write`, `metadata:read` | GitHub repos |
| F3 | `repos-settings.yml` | `description`, `visibility`, `default_branch`, `settings` | report: `administration:read` + `metadata:read` (still read-only); enforce: `administration:write` | repo settings (never `visibility`) |
| F4 | `repos-variables.yml` | `variables` | report: `actions_variables:read`; enforce: `actions_variables:write` | repo variables |
| F5 | `repos-wif-link.yml` | `gcp.service_accounts` | GCP: the project's `repo-admin` SA via WIF (`id-token: write`) | SA IAM bindings |
| F6 | `repos-service-accounts.yml` | top-level `service_accounts` | GCP: `repo-admin` via WIF | service accounts |
| F7 | `repos-deploy-scope.yml` | `deploys` | GCP: `repo-admin` via WIF | Cloud Run service (create once) + resource-level IAM |
| F8 | `repos-secrets.yml` | `deploys[].env_secret` | GCP: `repo-admin` via WIF | Secret Manager secret `<d>-env` (create once, never its versions) + that secret's IAM policy |
| F9 | `repos-environments.yml` | `environments` | report: `actions:read`; enforce: `administration:write` on the repos it writes to. The org's automation App (`<org>-automation`) holds it, per the Q1 ruling ([§9](#9-the-repo-admin-environment)) | GitHub environments + their deployment branch/tag policies (never deletes one) |

GitHub-side features (F2-F4, F9) mint a GitHub App installation token narrowed with `permission-*`
inputs to exactly the row above, and run only in the `repo-admin` environment
([§9](#9-the-repo-admin-environment)). GCP-side features (F5-F7) hold no GitHub write.

**F1 — check the register.** Validates `repos.yaml` against `schemas/repos.v1.json` plus the
cross-entry rules the schema cannot express (unique names, `rename_from` collisions, `deploys`
referencing an SA name that is well-formed). Run it on every pull request that touches the
register. Adopt alone: a project that only wants an inventory calls F1 and nothing else.

**F2 — create repos.** For each `status: new` repo that does not exist: create it with the
register's visibility (default `private`), description and default branch. For each
`rename_from` whose old name exists and new name does not: rename. Idempotent — an existing repo
is `skip`ped ("exists, skipped"); a rename whose target already exists is `skip`ped if the old
name is gone, and refused if both exist. Needs the App installed on **all repositories** of the
org, or it cannot see the repo it just created.

**F3 — repo settings.** Compares description, visibility, default branch and `settings` with
live. Report lists the diff; enforce applies it, except **visibility, which is never written**: a
difference is always `drift{would: "update-repo", field: "visibility", from, to}`, even in
`enforce` mode, and the repo counts as drifting (no `in-sync`) until a human changes it in GitHub.
The report token holds `administration:read` beside `metadata:read` so the merge-setting fields
(`allow_*`, `delete_branch_on_merge`) can be read; it can write nothing. (Whether `metadata:read`
alone would return those fields is not stated in GitHub's permission table, which lists
`GET /repos/{owner}/{repo}` under Metadata only; unverified, so the broader read is requested.)
A `default_branch` that does not exist in the repo is reported, never created.

`settings.secret_scanning: true|false` drives secret scanning and push protection together
(`security_and_analysis.secret_scanning` and `.secret_scanning_push_protection`, both `enabled` or both
`disabled`, by one `update-repo{field: secret_scanning, from, to}` that PATCHes the nested
`security_and_analysis` object). Absent, the want is `true` when the LIVE repo is public and no opinion
(in-sync, no change) when it is private or internal. An explicit `true` on a private repo needs a paid
GitHub Advanced Security / Secret Protection licence: without it the PATCH is refused and the apply
fails loudly, so set it only where the licence exists. `false` wants both disabled. `from` is `true`
only if both are enabled (want `true`) or if either is enabled (want `false`). If the live repo does not
return `security_and_analysis`, or either `status` field, the result for this key is
`unsupported{key: secret_scanning, reason: "cannot-verify: ..."}`, never drift and never an update. The
write uses the same `administration:write` token as every F3 write.

**F4 — repo variables.** Same report/enforce for the NON-secret repository variables listed.
Variables live but not listed are not managed (left alone, not reported). Never deletes a
variable. Secrets are out of scope — they have their own distribution.

**F5 — link a repo to a deploy identity (repo-level WIF).** For each SA in a repo's
`gcp.service_accounts`, ensure the SA's IAM policy holds `roles/iam.workloadIdentityUser` for
`principalSet://iam.googleapis.com/projects/<number>/locations/global/workloadIdentityPools/<pool>/attribute.repository/<org>/<repo>`.
Inputs: the GCP project id and number, pool id, the `repo-admin` SA email and the WIF provider.
The SA must already exist — a missing SA is an error (F5 never creates one; that is F6). The
ORG-level pool and provider are set up once by the access-provisioning owner and are never
touched here; the provider's condition limits every link to repos of the same org.
**From `gcp.service_accounts` a repo links only its own deployers** (the one other sign-in link is a
test sign-in account, [§13](#13-test-sign-in-accounts-test_signin)) ([§5](#5-the-never-list), item 9): repo R may link only
`<d>-deployer` for a `cloud_run: <d>` in R's own `deploys:`. Anything else makes the planner exit `1`
with no plan at all (not a partial one), in report and enforce mode alike: `github-releaser`
gives `error: <repo>: github-releaser is not a project SA: ask JGD (wif_repos) ...`, and another
repo's deployer gives `... is not a deployer of a deployable of <repo> ...`. Linking a repo to a
shared access-provisioning CI identity is that side's `wif_repos`, not this register's.
**Added in v8.8.0:** when the service has an `environment`, F5 wants one subject
line for that Environment instead of the whole-repo line, and removes the whole-repo line only in a
run with `prune: true` ([§14](#14-one-sign-in-environment-for-a-deployer-environment-main_only)).

**F6 — the project's own service accounts.** Creates each listed SA that does not exist, with its
required description. Never deletes one, never creates a key, never grants it a project-level
role, and refuses (error, exit `1`, no plan) a register entry whose name is not a `-deployer`
account (`... is not a project SA`) or is not `<d>-deployer` for a `cloud_run: <d>` that some repo
in the register deploys (`github-deployer` with no `github` deployable is refused): it creates and
updates only the project's own deployers and never adopts any other account, even one that already
exists. F5 and F6 also refuse a register that lists a deployable under two repos, as F1-F4 and F7
do, and their apply steps re-check the `-deployer` suffix on the whole plan before any write. The access-provisioning config owns
those accounts and their descriptions. A listed SA that exists is `in-sync`, or `drift` if its
description or display name differ (enforce updates them).

**F7 — deploy scope.** First the same schema check as F1 (a refused register plans nothing, so
a service name like `--ingress=all` never reaches `gcloud`). Then, per `deploys:` entry, so a repo can deploy only its own service:
- **Cloud Run:** if the service does not exist (only the text `Cannot find service` says so; an empty or other answer stops the run, and the apply step describes again just before the deploy and stops if the service exists by then), create it once with a placeholder image (resource
  IAM needs the service to exist), running as the derived runtime SA `<deployable>-run`; then bind
  the deployer SA (`<deployable>-deployer`, the repo's `gcp.service_accounts` entry) with
  `roles/run.developer` **on that service** and `roles/artifactregistry.writer` **on
  `image_repository`** (GAR IAM is per repository, not per image — a dedicated repository per
  deployable is the stricter option).
- **Public services: `public: true`** (owner, 2026-10-23). F7 is the one writer of who may *call* a
  service. For an entry with `public: true` it adds `allUsers` → `roles/run.invoker` **on that
  service** (an `add-resource-binding`, gated like every other binding, after `create-service`).
  The service repo cannot do it: its deployer holds `run.developer`, which can read the service's
  policy but not set it, so `--allow-unauthenticated` in its `deploy_flags` only makes gcloud warn
  (deploy-cloud-run then fails its read-back, [deploy-cloud-run.md](deploy-cloud-run.md#public-services)).
  The grant runs from the org's `project` repo, never from the service repo. **F7 never removes it:**
  a service where `allUsers` holds `roles/run.invoker` but whose entry has no `public: true` is
  `drift{would: "remove-public-invoker", resource_type: "run.service", resource, region, role,
  member: "allUsers", reason}` in **every** mode (plus a run warning), and a person removes the
  grant or adds `public: true` (owner Q1, 2026-10-23). The apply step also checks, from the
  register itself rather than the planner, that each `allUsers` binding is on a `public: true`
  entry (`public.json`, written by the Plan step), so a planner bug cannot open another service.
  An org policy that restricts members to
  the org's domain refuses `allUsers`; the binding then fails in the apply step, loudly.
- **F7 writes no service-account policy** (ruling 21). The runtime SA `<deployable>-run` is
  declared by the access-provisioning side, which is the only writer of its policy; its config
  carries `deployed_by: <deployable>-deployer` (the deployer's `roles/iam.serviceAccountUser` on it)
  and, while a service is still to be created, an `act_as` line for `repo-admin`. F7 only **reads**
  that policy and reports `needs-jgd{resource_type: "iam.serviceAccount", resource, role, member,
  needs}` for each line that is not live (`needs` is `deployed_by: <deployable>-deployer` or
  `act_as: repo-admin`), in both modes; a runtime SA that does not exist yet reads as empty. The fix
  is one access-provisioning config change, never a write from here.
- **A new service waits for its `act_as` line.** `gcloud run deploy --service-account=<d>-run` needs
  repo-admin's `act_as` on that account, which F7 cannot grant. While the service does not exist
  and that line is not live (or `<d>-run` is absent), F7 plans **only** `needs-jgd` for the
  deployable (the `act_as` line and the `deployed_by` line): no `create-service`, no binding, in
  both modes, so the apply never reaches `gcloud run deploy` and never half-applies a register.
  The next run, once the line is live, creates and binds. An existing service is unaffected.
- **Derived ids must be valid GCP ids.** `<d>-deployer` and `<d>-run` must each be 6-30 chars; a
  deployable that breaks either (`a-run` is 5) is `error: <repo>: ...`, exit `1`, no plan.
- **The runtime SA is derived, not chosen.** `runtime_service_account` is optional; if present it
  must equal `<deployable>-run`, else exit `1`, `error: <repo>: ...`, no plan. So a repo can never
  point its service at another identity (such as `repo-admin`), and a deployable under two repos is
  refused in the register itself ([§3](#3-schema-schemasreposv1json-in-words)).
- **GKE is deferred.** No project uses GKE, and in-cluster Role/RoleBinding creation needs
  Kubernetes rights nothing here holds. A `deploys` entry with `gke` yields
  `unsupported{key: "gke", reason}` in both modes and nothing else; F7 never runs `kubectl`. It is
  built, with its own tests, the day a project moves to GKE.
- **The region comes from the register**, never from a live lookup: the `region` of the `deploys`
  entry travels in the `details` of every `run.service` binding, so the workflow needs no
  `run.services.list` permission, for new and existing services alike.
- **No legacy-grant scan.** F7 does not read project-level IAM. The scan only ever looked at the
  new `<deployable>-deployer` accounts, which hold no project-level write role (only the read-only
  listing role for sync-bundle-key, [repos-deploy-scope.md](repos-deploy-scope.md#what-it-reads)), so it could not report the
  shared accounts it was meant to migrate; moving a project off a shared account's project-level
  roles is a human change in the access-provisioning config.

**F8 — per-service secrets** (owner ruling 24; page [repos-secrets.md](repos-secrets.md)). Same
schema check as F1 first (a refused register plans nothing). For each `cloud_run: <d>` entry with
`env_secret: true`, F8 owns the secret `<d>-env` and its **whole** IAM policy (one writer per secret
policy, ruling 21's rule extended). The desired policy is exactly: `<d>-run` →
`roles/secretmanager.secretAccessor`; `<d>-deployer` → `secretAccessor`, `secretVersionManager`,
`viewer` (the sync role set; it includes `versions.destroy`, by owner choice). Per deployable: a
missing `<d>-deployer` is `error: <repo>: ... run F6 first` (exit `1`, no plan at all); a missing
`<d>-run` is `needs-jgd` and nothing else for that deployable; a missing secret is `create-secret`
(empty, no version); an existing one is `adopt`ed (never recreated, versions never read); a missing
policy line is `add-secret-binding`; a line that is not wanted is `drift{would:
"remove-secret-binding"}`, written only in `enforce` with `--prune` (except a retired tester's line). An entry with `test_signin` adds `<d>-tester` → `secretAccessor` to the desired policy ([§13](#13-test-sign-in-accounts-test_signin)). **F8 never** deletes a secret,
adds/reads/disables/destroys a version, touches a secret that is not `<d>-env` for a registered `d`,
or binds any other role. `env_secret` must be boolean `true`: a name is derived, never chosen.

**F9 — environments** (page [repos-environments.md](repos-environments.md)). Same schema check as
F1 first. For each repo with an `environments:` list, F9 makes the repo's GitHub environments
match it: a missing environment is `create-environment` (custom branch policies on, protected
branches off), a missing branch or tag policy is `add-branch-policy`, a policy on a listed
environment that the register does not list is `remove-branch-policy` (in `report`, a `drift`), an
environment that matches is `in-sync`, and an environment on the repo that the register does not
list is `unmanaged-environment` (report only, in both modes). **F9 never** deletes an environment
([§5](#5-the-never-list) item 11), writes a secret or variable into one, sets required reviewers
or wait timers, or touches a repo that is not in the register. It runs from the project repo
against the project's service repos; a service repo never calls it. Added in v8.8.0: an entry with `main_only: true` may hold the default branch only, and F9's validator refuses
any other pattern on it ([§14.5](#145-main_only)).

### Environment bring-up order

Each feature works alone, but environment bring-up (a new GCP project for `stage`, say) uses this
order: **F9 → F6 → F5 → F7 → F8**. [env-up](env-up.md) runs it in one call, after a read-only
doctor. The same register serves every environment; what changes per call is the project
(`project_id`, `project_number`, `pool`) and that project's `repo-admin` identity.

Before F9, the access-provisioning side has already created, in the new project: `repo-admin` and
its role, every runtime account `<d>-run` (with `act_as: repo-admin` on it while its service is
still to be created), the WIF pool, and, when the environment maps custom domains, the
`domain-mapper` account that [cloud-run-domain-mapping](cloud-run-domain-mapping.md) runs as. The
project's API list joins that set once the access side's project-baseline engine work ships
(designed, not yet released). None of F5-F9 creates any of those.

| Step | Feature | Needs, from an earlier step | Why it must wait (what happens if it runs early) |
|---|---|---|---|
| 1 | F9 environments | nothing from F5-F8 | First because it needs nothing, and everything after the chain runs inside the Environment it creates: the owner's secret values are pasted into Environment `<env>`, Turnstile writes into it, and the app's sync and deploy jobs run in it. |
| 2 | F6 service accounts | `repo-admin` (access side) | Creates the `<d>-deployer` accounts that steps 3-5 name. |
| 3 | F5 WIF link | F6's `<d>-deployer` | F5 binds each repo's principalSet on its deployer's policy, and "a missing SA is an error" ([repos-wif-link.md](repos-wif-link.md)). |
| 4 | F7 deploy scope | F6's `<d>-deployer`; `<d>-run` and its `act_as: repo-admin` (access side) | F7 grants `roles/run.developer` on the service to `<d>-deployer` (a binding to an account that does not exist fails at apply), and creates a new service only once `repo-admin` may act as `<d>-run` (`scripts/repos_deploy_plan.py`, `ready`). It also makes a `public: true` service public. |
| 5 | F8 secrets | F6's `<d>-deployer`; `<d>-run` (access side) | A missing deployer is an error, exit `1`, nothing planned for any repo ([repos-secrets.md](repos-secrets.md)); a missing runtime account is a `needs-jgd`. |

The hard dependencies are F6 → {F5, F7, F8}; F9 depends on nothing, and F5, F7 and F8 do not
depend on each other. The order between those is fixed anyway, so every bring-up reads the same
way and stops in the same place.

**After step 5, one access-side re-run.** The runtime account's `deployed_by: <d>-deployer` line
(the deployer's `roles/iam.serviceAccountUser` on `<d>-run`) is written only by the access side,
and it can be granted only once F6 has created the deployer. F7 reports it as `needs-jgd` until
then. The same re-run gives the deployer its read-only project-level listing role for
[sync-bundle-key](sync-bundle-key.md#required-iam) (granted to every SA named in a `deployed_by`
line; six read-only permissions: `run.services.list`, `run.services.get`, `run.jobs.list`,
`run.jobs.get`, `run.revisions.list`, `run.revisions.get`; designed, not yet released on the access side). So a new environment's first bring-up ends with "re-run the access-side Provision"; the next
bring-up run finds everything `in-sync` and writes nothing.

**In `accounts: project-owned`** (added in v8.2.0) the order is the same, but F6 creates `<d>-run`
too and F7 writes its act-as lines, so the access side declares neither and the re-run above is not
needed: the first bring-up ends green ([§12](#12-the-opt-in-mode-accounts-project-owned)).

**Report vs enforce is not part of the order.** Each feature runs in the register's mode
([§4](#4-report-vs-enforce)). A project switches a repo to `enforce` once, by a reviewed register
change after reading a report run; every environment brought up after that is born in `enforce`.

## 7. Planner / workflow split

Every feature is a **thin workflow over a pure planner**:

```
repos.yaml + live-state JSON  ──►  planner (pure: no network, no clock, no env)  ──►  action list JSON
                                                                                       │
workflow: fetch live state (gh api / gcloud) ─────────────────────────────────────────►  apply in order
```

- Planners: `scripts/repos_plan.py` (F1-F4), `scripts/repos_wif_plan.py` (F5),
  `scripts/repos_sa_plan.py` (F6), `scripts/repos_deploy_plan.py` (F7),
  `scripts/repos_secrets_plan.py` (F8), `scripts/repos_env_plan.py` (F9).
- Invocation: `python3 scripts/<planner>.py --feature <name> --register repos.yaml --state
  state.json` — stdout is the action list ([§8](#8-the-planner-action-list--the-contract)).
- Same input → same output, always. The planner reads only its two files; the workflow does every
  `gh api` / `gcloud` call. That is what lets fixture tests (`tests/run_repos_*_tests.py`) prove
  the decision logic and the NEVER list with no cloud and no GitHub.
- The live-state JSON shape and the CLI of each planner are stated in
  [§7.1](#71-planner-command-lines-and-live-state-json) and the naming rules in
  [§7.2](#72-naming-formats-ordering-and-modes); the action list below is common to all.

### 7.1 Planner command lines and live-state JSON

Every planner takes `--feature <name> --register <repos.yaml> --state <state.json>`, print the
[§8](#8-the-planner-action-list--the-contract) action list to stdout and exit `0`, or print
nothing to stdout, one `error: <repo|sa|register>: <reason>` line per error to stderr and exit
`1`. An unknown `--feature` exits non-zero with nothing on stdout. The register is read as YAML
(JSON is valid YAML, so a fixture may be JSON in a `.yaml` file).
F7 also needs `--repo-admin-sa-email`, the full email of the `repo-admin` service account (the
workflow's `service_account` input, the identity it authenticates as); without it F7 exits `2`.
F5, F6, F7 and F8 take the optional flag `--report-only` (added in v8.2.0): every entry is planned as
`mode: report` ([§12.8](#128-report_only-and-the-weekly-run)).
There is no `--protected-service-accounts` flag any more (owner ruling 2026-10-20; an unknown flag exits `2`).
Which accounts a planner may manage is decided by the `-deployer` name suffix
(`scripts/repos_protected.py`, `is_project_sa`), not by a list.

| Planner | `--feature` values | Notes on the inputs |
|---|---|---|
| `scripts/repos_plan.py` (F1-F4) | `register`, `create`, `settings`, `variables` | `--state` may be omitted for `register` (F1 needs no live state) |
| `scripts/repos_wif_plan.py` (F5) | `wif-link` | none |
| `scripts/repos_sa_plan.py` (F6) | `service-accounts` | none |
| `scripts/repos_deploy_plan.py` (F7) | `deploy-scope` | required `--repo-admin-sa-email <email>` |
| `scripts/repos_secrets_plan.py` (F8) | `secrets` | optional `--prune` (allow `remove-secret-binding` in enforce) |
| `scripts/repos_env_plan.py` (F9) | `environments` | none |

**F1-F4 live state** — one entry per repo the workflow looked up. A repo with `exists: false`, or
absent from `repos`, does not exist. Live repos the register does not list produce no action.

```json
{"repos": {"payments-api": {"exists": true, "description": "Payments HTTP API",
  "visibility": "private", "default_branch": "main",
  "settings": {"delete_branch_on_merge": true}, "variables": {"GCP_WIF_PROVIDER": "projects/123/..."}}}}
```

F1 (`register`) emits one `in-sync` entry (feature `register`) per repo when the register is valid.

**F5 live state** — keyed by SA account-id (the register's SA name):

```json
{"project_number": "123456789", "pool": "example-pool",
 "service_accounts": {"payments-api-deployer": {"exists": true,
   "policy": {"etag": "BwX...", "bindings": [{"role": "roles/iam.workloadIdentityUser", "members": ["principalSet://..."]}]}}}}
```

`project_number` is the GCP project **number** (a string), used in the principalSet. A name absent
from `service_accounts`, or with `exists: false`, is a missing SA and an error
(`error: <sa-or-repo>: ...`).

**F6 live state** — the SAs that exist live:

```json
{"service_accounts": [{"name": "payments-api-deployer", "description": "...", "display_name": "..."}]}
```

A register with no `service_accounts`, or an empty list, yields `[]`. Errors are named
`error: <sa>: ...`. Every F6 action has `repo: null`.

**F7 live state:**

```json
{"project_id": "example-proj",
 "cloud_run_services": {"payments-api": {"iam": [{"role": "roles/run.developer", "members": ["serviceAccount:..."]}]}},
 "service_accounts": {"payments-api-run": {"iam": []}},
 "gar_repositories": {"europe-west1/services": {"iam": []}}}
```

A Cloud Run service whose key is absent from `cloud_run_services` does not exist. `iam` is a list
of `{"role", "members"}` policy entries. `service_accounts` is keyed by runtime SA name and holds
that SA's own policy. Added in v8.9.0 (not released yet): `cloud_run_jobs`, one
`{"service_account", "iam"}` per live registered Job ([§15.4](#154-live-state-and-plan-shapes)). F7 reads no project-level IAM and no cluster. A deployer name longer than 30
characters is an error (`error: <repo>: ...`).

**F9 live state** — one entry per repo the workflow looked up, keyed by repo name. A repo with
`exists: false` is an error (F9 never creates a repo). Otherwise `environments` maps each
environment that exists on the repo to `{"custom_branch_policies": boolean, "policies": [{"name":
string, "type": "branch"|"tag"}]}`; an environment absent from the map does not exist. The workflow
builds it from `GET /repos/{o}/{r}/environments` and, per environment,
`GET .../deployment-branch-policies`. For an existing environment whose `custom_branch_policies`
is `false`, the apply step switches custom policies on (the same idempotent `PUT` that creates an
environment) before the first `add-branch-policy`; no extra verb is needed. In a `report_only` run a
repo that carries `writers` also has `"writers": [{"writer": string, "kind": "person"|"team",
"permission": "push"|"maintain"|"admin"}]`: only those who can push. Without that list the planner
refuses to compare.

**F8 live state:**

```json
{"project_id": "example-proj",
 "secrets": {"payments-api-env": {"iam": [{"role": "roles/secretmanager.secretAccessor", "members": ["serviceAccount:..."]}]}},
 "service_accounts": {"payments-api-deployer": {}, "payments-api-run": {}}}
```

A secret whose key is absent from `secrets` does not exist. `service_accounts` lists only the
accounts that exist (keyed by account name). The value is `{}`; in the mode `accounts: project-owned` it is `{"description": string}`, and the planner refuses an account without the marker. F8 reads no secret version and
no project-level IAM.

### 7.2 Naming formats, ordering and modes

- **Mode per repo** = the repo's `mode`, else `defaults.mode`, else `report`. For F6 the unit is
  the SA entry: its `mode`, else `defaults.mode`, else `report`. In `report` mode only non-write
  verbs are emitted; a write that would happen becomes `drift{would: <verb>, ...}` carrying that
  verb's details.
- **`in-sync` emission:** exactly one per examined repo (or SA) that has nothing to do, and none
  for a repo (or SA) that has any other action, including `drift`.
- **Deployer SA** (F7) is `<deployable>-deployer`, where the deployable is the
  Cloud Run service name.
- **Member formats.** F5 `member` is
  `principalSet://iam.googleapis.com/projects/<project_number>/locations/global/workloadIdentityPools/<pool>/attribute.repository/<org>/<repo>`.
  F7 `member` is `serviceAccount:<sa>@<project_id>.iam.gserviceaccount.com`.
- **`add-resource-binding.resource`** by `resource_type`: `run.service` is the service name;
  `artifactregistry.repository` is
  `<location>/<repo>` (the register's `image_repository`). A `run.service` binding also carries
  `region` in its `details` (the register's `region`); no other resource type does.
- **F7 action order per deployable:** `create-service` (if the service is missing),
  `roles/run.developer` on the service, `roles/artifactregistry.writer` on the repository, then
  the `needs-jgd` lines (`act_as: repo-admin` only while the service is missing, then
  `deployed_by: <d>-deployer`); F7 emits no `iam.serviceAccount` binding. A `gke` entry yields
  one `unsupported` (`key: "gke"`) and nothing else.
- **F5 `unregistered-binding`.** A binding on a registered SA that the register does not list is
  reported, in both modes, with the non-write verb
  `unregistered-binding{service_account, role, member}`. It is never removed. Precisely:
  - *Registered SA* = an SA named in at least one repo's `gcp.service_accounts`. An SA no repo
    lists is not examined, whatever its policy holds.
  - *Listed* = the binding's role is `roles/iam.workloadIdentityUser` AND its member is the F5
    `principalSet` of some repo that lists that SA. Anything else on a registered SA is
    unregistered: another role (even for a listed member), another repo, org or pool (a
    near-miss), a user or group member. One entry per (role, member) pair, in policy order.
  - *The `repo` field* is the first repo, in register order, that lists the SA; the SA is
    reported once, not once per repo. The entries follow that repo's own `add-wif-binding` or
    `drift`.
  - *In-sync.* An `unregistered-binding` counts as an action: it suppresses the `in-sync` of the
    repo it is attached to.
- **Validation scope.** Each planner validates only the keys it reads. F1-F3 reject
  `visibility: public`; F4-F7 do not read `visibility`, so they do not reject it.
- **F6 `display_name`** defaults to the SA name when the register omits it (used by
  `create-service-account`). A field is compared only when the register states it, so an SA with
  no `display_name` in the register is never reported as drifting on it.
- **Missing dependency.** Each planner test runner FAILS, never skips, when a required Python
  dependency (PyYAML, jsonschema) is missing.

## 8. The planner action list — the contract

**Output.** On success the planner prints, to stdout, one JSON **array** of action objects and
exits `0`. Every examined repo (or SA) yields at least one entry (`in-sync` when nothing
differs), so an empty array means the feature had nothing to examine. On any error it prints nothing to stdout, prints one line per
error to stderr as `error: <repo-or-sa-or-"register">: <reason>`, and exits `1`. **There is no
partial plan:** one error refuses the whole run.

**Each action object has exactly four keys**, in this order:

| Key | Type | Meaning |
|---|---|---|
| `feature` | string enum | `register`, `create`, `settings`, `variables`, `wif-link`, `service-accounts`, `deploy-scope`, `secrets`, `environments` |
| `repo` | string or `null` | the register's repo `name`; `null` only for F6 actions (an SA has no repo) |
| `action` | string enum | one verb from the table below |
| `details` | object | the verb's fields below; always present, `{}` when it has none |

**Order.** Repos in register order; within a repo, actions in the order they must be applied
(F2: `rename-repo` before `create-repo`; F7: `create-service` before its bindings). F6 actions
(`repo: null`) follow register order of `service_accounts:`. Tests compare parsed JSON, not bytes.

**Non-write verbs** (allowed in any mode):

| `action` | `details` |
|---|---|
| `in-sync` | `{}` — emitted once per examined repo (or SA) with nothing to do, so a summary can list every repo examined |
| `skip` | `{"reason": string}` — e.g. `"exists"`, `"rename already done"` |
| `drift` | `{"would": <write verb>, ...that verb's details}` — a difference in `report` mode; and in ANY mode: (F3) every `visibility` difference, because visibility is never written, and (F7) `would: "remove-public-invoker"` for a public service whose entry has no `public: true`, because F7 never removes a grant |
| `job-missing` | `{"job": string, "region": string, "reason": string}`: F7, added in v8.9.0 (not released yet): a registered Cloud Run Job does not exist yet. Emitted in both modes, exit `0`, not a finding ([§15.4](#154-live-state-and-plan-shapes)) |
| `unsupported` | `{"key": string, "reason": string}` — something this org, plan or feature cannot honour: branch protection, (F3) `key: "secret_scanning"` when the live repo does not return its `security_and_analysis` status (cannot-verify), or (F7) `key: "gke"`, a `deploys` entry the feature does not act on |
| `retired-account` | `{"service_account": string, "description": string}` (the short name; the live description, marker included), the shape of `unregistered-account`. F6, added in v8.5.0: a marked `<d>-tester` whose entry says `retire: true` and whose account still exists ([§13](#13-test-sign-in-accounts-test_signin)). Reported in both modes, never changed or deleted. It is a run warning and never fails a run, a `report_only` run included ([§12.8](#128-report_only-and-the-weekly-run)) |
| `unregistered-binding` | `{"service_account": string, "role": string, "member": string}` — F5: a binding on a registered SA that the register does not list; reported, never removed |
| `unlisted-writer` | `{"writer": string, "kind": "person" or "team", "permission": string}` — F9 in a `report_only` run, added in v8.8.0: a person or team that can push to a repo and is not in its `writers` ([repos-environments](repos-environments.md#what-it-finds-in-writers)) |
| `listed-writer-missing` | `{"writer": string, "kind": "person" or "team"}` — F9 in a `report_only` run, added in v8.8.0: an item of `writers` that cannot push |
| `environment-not-listed` | `{"service_account": string, "environment": string, "fact": string}` — F5, added in v8.8.0: a deployer whose sign-in Environment is not listed with a rule; `fact` is one of the seven failing outcomes of [§14.4](#144-the-listed-environment-check). Nothing is written on that account and the run fails, a `report_only` run included |
| `needs-jgd` | `{"resource_type": "iam.serviceAccount", "resource": string, "role": "roles/iam.serviceAccountUser", "member": string, "needs": string}` — F7: a line on the runtime SA `<d>-run`'s policy that the access-provisioning side must declare (`deployed_by: <d>-deployer`, or `act_as: repo-admin` while a service is still to be created); reported in both modes, never written. F8 uses the same verb for a missing runtime SA, with `{"resource_type": "iam.serviceAccount", "resource": "<d>-run@<project>...", "needs": "service account <d>-run"}` (no `role`/`member`) |
| `unmanaged-environment` | `{"environment": string}` — F9: an environment exists on a registered repo and the register does not list it; reported in both modes, never changed or deleted |
| `unregistered-account` | `{"service_account": string, "description": string}` (the short name; the live description, marker included) — F6, added in v8.2.0, only in `accounts: project-owned`: a live account carries the marker and the register does not list it; reported in both modes, never changed or deleted |
| `adopt` | `{"secret": string}` — F8: the secret `<d>-env` already exists and lacks a wanted policy line; it is never recreated and its versions are never read. Emitted in both modes |

**Write verbs** (emitted only for a repo or SA in `enforce` mode; one feature each; `update-repo` never carries `visibility`):

| `feature` | `action` | `details` |
|---|---|---|
| `create` | `create-repo` | `{"visibility": "private"\|"internal", "default_branch": string, "description": string\|null}` |
| `create` | `rename-repo` | `{"from": string, "to": string}` |
| `settings` | `update-repo` | `{"field": string, "from": any, "to": any}` — one action per differing field |
| `variables` | `set-variable` | `{"name": string, "from": string\|null, "to": string}` — `from: null` = create |
| `wif-link` | `add-wif-binding` | `{"service_account": string, "role": "roles/iam.workloadIdentityUser", "member": string}` |
| `wif-link` | `remove-wif-binding` | same fields; added in v8.5.0, only for a test sign-in account's own sign-in line ([§13](#13-test-sign-in-accounts-test_signin)). Added in v8.8.0: also for a paired deployer's whole-repo line or other subject line of its own repo, only with `prune: true` ([§14](#14-one-sign-in-environment-for-a-deployer-environment-main_only)) |
| `service-accounts` | `create-service-account` | `{"name": string, "display_name": string, "description": string}` |
| `service-accounts` | `update-service-account` | `{"name": string, "field": "description"\|"display_name", "from": string, "to": string}` |
| `deploy-scope` | `create-service` | `{"service": string, "region": string, "runtime_service_account": string (derived `<service>-run`), "image": "placeholder"}` |
| `deploy-scope` | `add-resource-binding` | `{"resource_type": "run.service"\|"artifactregistry.repository"\|"run.job", "resource": string, "role": string, "member": string}`; a `run.service` binding adds `"region": string` (from the register), and so does a `run.job` binding (added in v8.9.0, not released yet). `member` is a `serviceAccount:` except for one shape: `public: true` gives `run.service` + `roles/run.invoker` + `"allUsers"`; the apply refuses every other non-SA member |
| `secrets` | `create-secret` | `{"secret": string (`<d>-env`), "labels": {"managed-by": "repos-secrets", "deployable": string}}` |
| `secrets` | `add-secret-binding` | `{"secret": string, "role": one of the four F8 roles, "member": "serviceAccount:<d>-run@..." or "serviceAccount:<d>-deployer@..."}`; also `<d>-tester` (added in v8.5.0) |
| `environments` | `create-environment` | `{"environment": string}` — created with custom deployment policies on; its policies follow as `add-branch-policy` actions |
| `environments` | `add-branch-policy` | `{"environment": string, "name": string, "type": "branch"\|"tag"}` |
| `environments` | `remove-branch-policy` | same fields; a policy on a listed environment that the register does not list. In `report` a `drift` with `would: "remove-branch-policy"` |
| `secrets` | `remove-secret-binding` | same fields; emitted only in `enforce` with `--prune`, otherwise a `drift` with `would: "remove-secret-binding"` |

**Invariants every planner test may assert:**
- a repo in `report` mode yields only non-write verbs;
- no verb outside the two tables above is ever emitted (there is no delete, archive, unarchive,
  make-public, key-create or project-level-grant verb);
- `rename-repo` appears only for a repo whose entry has `rename_from`;
- `update-repo` never has `field: "visibility"` (a visibility difference is `drift`, in every mode);
- `add-wif-binding.role` is always `roles/iam.workloadIdentityUser`;
- `add-resource-binding.resource_type` is never a project;
- a repo absent from the register yields no action at all;
- the `environments` feature never emits a delete verb, nor a verb that writes a secret, a variable or a reviewer rule.

In `accounts: project-owned` three verbs carry more (added in v8.2.0): `add-resource-binding` and
`unregistered-binding` for F7, and the marker in F6's descriptions. The shapes are in
[§12.4](#124-live-state-and-plan-shapes-in-the-mode). With the key absent no planner ever emits them.

Example (F3, one repo enforced, one reported):

```json
[
  {"feature": "settings", "repo": "payments-api", "action": "update-repo",
   "details": {"field": "delete_branch_on_merge", "from": false, "to": true}},
  {"feature": "settings", "repo": "ledger-worker", "action": "drift",
   "details": {"would": "update-repo", "field": "description", "from": "", "to": "Ledger worker"}},
  {"feature": "settings", "repo": "billing-web", "action": "in-sync", "details": {}}
]
```

## 9. The `repo-admin` environment

The GitHub-side features act with the org's existing **automation GitHub App** (formerly the
release App), extended with `Administration: Read and write` and installed on all repositories,
using **the same private key releases use**. There is no second key (owner, 2026-10-21): every key
of an App mints tokens with the App's full permission set, so a second key would add one more
secret to rotate and no isolation. What bounds admin actions is the environment rule below, the
narrowed tokens and the planner's allow-list, not which key is used.

- In `<org>/project`: environment **`repo-admin`**, deployment branches **`main` only**, secret
  **`RELEASE_APP_KEY`** (a copy of the release key, as an environment secret). The App's **Client ID** (not its numeric
  App ID) is the repo variable **`RELEASE_APP_CLIENT_ID`**.
- **Why `repo-admin` is separate from `release` when both hold the same key.** On the GitHub side
  they are equivalent: the same key mints the same tokens. The split is load-bearing on the GCP side.
  The project's GCP `repo-admin` service account (create service accounts, set IAM on them, on Cloud
  Run services, registries and `<d>-env` secrets) admits only the WIF subject
  `repo:<org>/project:environment:repo-admin`. So release jobs can never obtain it, whatever they
  run. Merging the two environments would hand that identity to the whole release flow.
- **Bootstrapping `repo-admin` (once per project repo, before the first run).** F9 cannot create the
  environment its own job runs in, and a job that names a missing environment creates it with no
  branch rule. So the project creates it first, by API, in the same shape as `release`:
  `gh api -X PUT repos/<org>/project/environments/repo-admin -F 'deployment_branch_policy[protected_branches]=false' -F 'deployment_branch_policy[custom_branch_policies]=true'`,
  then `gh api -X POST repos/<org>/project/environments/repo-admin/deployment-branch-policies -f name=main -f type=branch`,
  then reads both back (exactly one policy, `main`). The org owner then adds the environment secret
  `RELEASE_APP_KEY` by hand.
- The reusable job declares `environment: ${{ inputs.environment }}` (default `repo-admin`), the
  same shape `release-drafts.yml` uses for its key, and F2-F4 and F9 enforce fail before minting a token unless
  the environment is `repo-admin` and `github.ref` is `refs/heads/main`.
- Pass the key **by name** into the workflows' `REPO_ADMIN_APP_KEY` input
  (`REPO_ADMIN_APP_KEY: ${{ secrets.RELEASE_APP_KEY }}`); `secrets: inherit` is same-org only.
  Instead of the App, a caller may pass one secret `github-token`, never both; the key and the
  `client-id` input are then omitted. A call with neither, both or half the App is refused (see
  [repos-settings.md](repos-settings.md)). In token mode the caller token is present in report runs
  too, and we never mint or revoke it.
- **The write token is narrowed to the repos it writes to.** F3, F4 and F9 mint the write token with
  the action's `repositories:` input set to exactly the repos the plan has write actions for
  (unique, plan order, comma separated; every one exists, because the planner only plans writes
  for live repos). When that list is empty no write token is minted and nothing is applied: an
  empty `repositories:` would mean every repository of the installation. The read token that
  fetches live state is not narrowed (it is read-only).
- App settings (permissions, installation scope, keys) are UI-only: the owner sets them; no
  workflow can.

### F9 (environments) credential

F9 takes the App's Client ID (`client_id`, an input) and the private key (`app_key`, a secret passed
by name) as inputs, or the secret `github-token` instead (never both), so the workflow does not depend on which App the project uses. It follows this
section's shape: the job runs in the `repo-admin` environment on `main` only; `report` mints a
read token (`actions: read`, `metadata: read`); `enforce` mints `administration: write` narrowed
to exactly the repos the plan has write actions for, and mints nothing when that list is empty.

**Ruling Q1 (owner, 2026-10-21):** F9's credential is the org's automation App (`<org>-automation`, formerly the release App), extended with
`Administration: write` (the design of record above), plus `Environments: write` for
`distribute-env-secrets`. No separate repo-admin App is created. The rename and the grant are
owner-side GitHub settings changes.

## 10. Minimal caller

A project adopting only F1 (on PRs) and F3 (on `main`) — every other feature is another job,
added when wanted:

```yaml
name: repos
on:
  pull_request:
    paths: [repos.yaml]
  push:
    branches: [main]
    paths: [repos.yaml]
  workflow_dispatch:
permissions:
  contents: read
jobs:
  check:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-register-check.yml@vX.Y.Z
    with:
      register: repos.yaml
  settings:
    if: github.ref == 'refs/heads/main'
    needs: check
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-settings.yml@vX.Y.Z
    with:
      register: repos.yaml
      client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
      environment: repo-admin
    secrets:
      REPO_ADMIN_APP_KEY: ${{ secrets.RELEASE_APP_KEY }}
```

Pin an exact `vX.Y.Z` release, never `@main` or `@v1`. The input names above are the design of
record; the feature's own docs page is authoritative once it ships.

## 11. Branch protection — not supported yet

Branch protection is **not** a v1 key. When added, it becomes an optional `repos[].protection`
object read by one more feature; until then a `protection` key is ignored like any unknown key.
That feature will detect whether the org's plan supports protection for the repo (free-plan
private repos answer HTTP 403 on the rulesets/protection API) and emit `unsupported` with the
reason instead of failing — never an error, never a silent pass.

## 12. The opt-in mode `accounts: project-owned`

> **Added in v8.2.0.** In v8.1.0 and earlier the three keys below are unknown keys and are ignored.
> "The mode" on this page means `defaults.accounts: project-owned`.

**What it is for.** In the default layout the access-provisioning side declares every runtime account
`<d>-run` and writes its policy. In the mode the project owns all accounts of its own services: it
creates `<d>-run` and `<d>-deployer`, and it says who may act as them. The access side then sets up
the project once and names no service.

**Off is today's behaviour.** With the key absent and `report_only` unset, every plan, every `gcloud`
call, every warning and every exit code is the same as in v8.1.0. Two small differences, neither of
which changes what is written:

- a register that carries `also_deployed_by` or `invokers` without the mode, or any other value in
  `defaults.accounts`, is refused (rules 1 and 2 below), because ignoring a request for access in
  silence is worse. v8.1.0 ignores the three keys like any unknown key;
- F7's job limit is 60 minutes instead of 30, for every caller, because a job limit is a fixed value in
  the workflow file. It is only an upper bound that stops a hung job: no run gets slower.

### 12.1 One writer per policy

| Policy | Writer, key absent | Writer in the mode |
|---|---|---|
| Project access list | access side | access side |
| On an account the access side declares (`repo-admin`, a shared deploy account, ...) | access side | access side; F5 and F7 refuse it as a target |
| On `<d>-deployer` | F5 (login link) | F5 (login link) |
| On `<d>-run` | access side | F7 (who may act as it) |
| On the Cloud Run service | F7; callers other than `allUsers`: access side | F7, callers included |
| On `<d>-tester` (added in v8.5.0) | refused | F5 (sign-in line) |
| On the secret `<d>-env` | F8 | F8 |

Ruling 21 ("one writer per service-account policy") stands. What changes is who the writer of
`<d>-run` is, and the mode moves that for the whole register, never for one repo.

### 12.2 Keys and validator rules

```yaml
defaults:
  mode: enforce
  accounts: project-owned           # the only allowed value; omit the key for today's layout

service_accounts:                   # both accounts of every cloud_run below, with real descriptions
  - name: payments-api-run
    description: "Cloud Run runtime identity of payments-api (owner: payments team, 2026-12-16)"
  - name: payments-api-deployer
    description: "CI deployer for payments-api only (owner: payments team, 2026-12-16)"
  - name: ledger-worker-run
    description: "Cloud Run runtime identity of ledger-worker (owner: payments team, 2026-12-16)"
  - name: ledger-worker-deployer
    description: "CI deployer for ledger-worker only (owner: payments team, 2026-12-16)"

repos:
  - name: payments-api
    gcp: {service_accounts: [payments-api-deployer]}
    deploys:
      - cloud_run: payments-api
        region: europe-west1
        public: true                            # anyone may call it
        also_deployed_by: [shared-releaser]     # may also act as payments-api-run
  - name: ledger-worker
    gcp: {service_accounts: [ledger-worker-deployer]}
    deploys:
      - cloud_run: ledger-worker
        region: europe-west1
        invokers: [payments-api-run]            # only these accounts may call it
        also_deployed_by: [shared-releaser]
```

| Key | Type | Default | Effect |
|---|---|---|---|
| `defaults.accounts` | the string `project-owned` | absent = off | turns the mode on for the whole register |
| `deploys[].also_deployed_by` | non-empty list of short account names | absent = nobody extra | F7 lets each one act as `<d>-run` (`roles/iam.serviceAccountUser` on that account). Nothing else: no right on the service, the secret or the registry |
| `deploys[].invokers` | non-empty list of short account names | absent = nobody | F7 gives each one `roles/run.invoker` on this service |

Short names only (`shared-releaser`, not an email). Every account is in the same GCP project.

**How the older keys behave in the mode.** `public: true`: unchanged. `env_secret`: unchanged.
`image_repository`: unchanged, and still optional. When it is absent F7 reads no registry and writes
no registry grant; the project must then get the image-pull and image-push rights somewhere else,
for example because its images sit in another project's registry. `description` on a service account:
still required; nothing fills it in, and the marker does not replace it. `runtime_service_account`:
unchanged (derived).

**The mode is per register, not per project.** One register used for two GCP projects puts both in
the mode. A project that wants it for one environment only keeps that environment's deploy wiring in
its own file ([env-up](env-up.md#design-decisions) D3, `deploy_register_path`). The key belongs in the
file that holds `deploys` and `service_accounts`; in a file without them it has no effect.

**One GCP project has one register with the key.** Two such registers for the same project would each
report the other's accounts as not registered, every week. No check can see this: a run reads one
register.

**Validator rules.** `repos_plan.validate_accounts_mode(reg)` holds them and raises `PlanError`.
`repos_plan.accounts_mode(reg)` returns `True` when `defaults.accounts` is exactly the string
`project-owned`, else `False`; it never raises, whatever shape the register has, because the fetch
steps call it before anything is validated. For a shell step, two options of `repos_plan.py` (they need no
`--feature`): `repos_plan.py --accounts-mode --register <file>` prints `project-owned` or an empty line and
always exits `0`, also for a register it cannot read or parse (the fetch step treats that as "without the key",
as today); `repos_plan.py --owned-names --register <file>` prints the JSON of the second check
([F6](repos-service-accounts.md)): `{"names": [...]}` in the mode, `{}` without it, exit `1` with the
`error:` lines when the register is refused. Both are run by path, never through `python3 -c`.
A value of `also_deployed_by` or `invokers` that is null, empty or holds a non-string is rule 4's
refusal (`holds null: ...`), never a crash. `validate_register_feature` calls the
first before its JSON Schema check, so F1, F7, F8 and the env-up doctor get it and an error names the
key. F5 and F6 call it themselves right after `validate_core`. F2, F3, F4 and F9 read none of these
keys and do not judge them. **The fetch steps of F5, F7 and F8 call `validate_core` and
`validate_accounts_mode` themselves, in the mode, before the first read and before any wait** (v8.2.0):
a mistake the register already shows (rule 4's `[null]`, `invokers: [allUsers]`, rule 7's missing
account) gives its text at once, exit `1`, no `gcloud` call, no 7-minute wait and no traceback. The
planner repeats the check. The schema states the types too. Names match the whole string (a trailing newline is refused).
`<who>` is the repo name, or the account name, or `register`; `[i]` is the entry's index.

| # | Refused | Error (`error: <who>: ` then this text) |
|---|---|---|
| 1 | `defaults.accounts` is present and is not exactly `project-owned` | `defaults.accounts must be project-owned (omit the key for the default layout)` |
| 2 | `also_deployed_by` or `invokers` while the mode is off | `deploys[i].<key> needs defaults.accounts: project-owned` |
| 3 | either key, or (added in v8.5.0) `test_signin`, on an entry without `cloud_run` | `deploys[i].<key> belongs to a cloud_run entry` |
| 4 | either key is not a non-empty list of unique names matching the account pattern. `allUsers`, `allAuthenticatedUsers`, an email and a `serviceAccount:` prefix all fail here | `deploys[i].<key> holds <value>: want a non-empty list of unique short service account names`; for `allUsers` and `allAuthenticatedUsers` add ` (public: true is the only way to let anyone call a service)` |
| 5 | `also_deployed_by` holds `repo-admin`, or a name ending `-run` or `-deployer` | `deploys[i].also_deployed_by holds <name>: name only a shared deploy account the access-provisioning side declares` |
| 6 | `public: true` and `invokers` on one entry | `deploys[i] has both public: true and invokers: anyone may already call a public service, drop one` |
| 7 | a `cloud_run: <d>` whose `<d>-run` or `<d>-deployer` is not in `service_accounts` (`<who>` is the missing account) | `missing from service_accounts: in accounts: project-owned the register declares <d>-run and <d>-deployer for every cloud_run` |
| 8 | a `service_accounts` name that is not `<d>-run` or `<d>-deployer` of a `cloud_run: <d>` in the register | `not the runtime or deploy account of a cloud_run in the register` |
| 9 | a `service_accounts` description over 240 bytes in UTF-8 | `description is <n> bytes, the limit is 240 in accounts: project-owned (Google allows 256 and the marker takes 16)` |
| 10 | a description that starts with `[project-owned]` | `description must not start with [project-owned]: F6 adds the marker` |
| 11 | an `invokers` name ending `-run` or `-deployer` that is not in `service_accounts` | `deploys[i].invokers holds <name>, which is not in service_accounts` |
| 12 | `test_signin` that is not an object with exactly `repo` and `environment` (and optionally `retire`), or whose `repo` fails the repo-name pattern, or whose `environment` fails `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$` | `deploys[i].test_signin holds <json>: want {repo: <a repo of this org>, environment: <its GitHub Environment>}` |
| 13 | `test_signin` on an entry without `env_secret: true` | `deploys[i].test_signin needs env_secret: true: the account exists only to read <d>-env` |
| 14 | `retire` present and not the boolean `true` | `deploys[i].test_signin.retire must be true (omit the key for a live account)` |
| 15 | `<d>-tester` shorter than 6 or longer than 30 characters | `<d>-tester is <n> characters; a derived account id must be 6-30` |
| 16 | the subject `repo:<org>/<repo>:environment:<env>` over 127 bytes | `the sign-in subject is <n> bytes, Google allows 127: shorten the Environment name` |
| 17 | a name ending `-tester` in `service_accounts` or in a repo's `gcp.service_accounts` | `<name> is a standard account, derived from test_signin; remove this line` |
| 18 | `also_deployed_by` or `invokers` holding a name that ends `-tester` | `deploys[i].<key> holds <name>: a test sign-in account reads one secret and nothing else` |
| 18 | `also_deployed_by` or `invokers` holding the starter name `<job>-invoker` of a `cloud_run_job` entry of this register (added in v8.9.0, not released yet). Another name ending `-invoker` is an ordinary shared account | `deploys[i].<key> holds <name>: a starter account starts one Cloud Run job and nothing else` |
| 19 | a second `test_signin` for one `cloud_run` name, in any other entry of the register, the same value or not (with two regions, one entry carries the key) | `deploys[i].test_signin is a second one for <d>, which deploys[j] already has: keep the key on one entry` |

Rules 12 to 19 were added in v8.5.0, except the `<job>-invoker` row of rule 18 (v8.9.0, not
released yet). Rules 2 and 3 cover `test_signin` too:
`deploys[i].test_signin needs defaults.accounts: project-owned` and
`deploys[i].test_signin belongs to a cloud_run entry`. Rule 4 does not judge `test_signin`: rule 12
checks its shape. On an entry without `cloud_run`, rules 12 and 14 still run and rules 13, 15 and 16
are skipped, because they need `<d>`.

In rule 17 `<who>` is the account name for a line under `service_accounts` (as in rules 8 to 10),
and the repo name for a line under that repo's `gcp.service_accounts`:
`error: api-tester: api-tester is a standard account, derived from test_signin; remove this line` and
`error: api: api-tester is a standard account, derived from test_signin; remove this line`. Within the
rule the `service_accounts` lines come first, then the repos in register order. A `<d>-tester` under
`service_accounts` breaks rule 17, and also rule 8 when no entry derives it.

Rules 3 to 19 are judged only in the mode. Rules E1 to E4, for the `environment` key (added in
v8.8.0), are judged in both layouts, and `writers` extends rule 2 and adds rule 20:
[§14.2](#142-validator-rules). Every broken rule is listed, not only the first: in the
table's order, and within one rule in register order. Four details:

- **Rule 1 broken:** rule 2 is not judged then, so a mistyped value gives one line, not one per key.
- **Rule 4's `<value>`** is JSON (`json.dumps`). It is the first bad item, for example `"allUsers"` with
  its quotes; the repeated name for a repeat; and the whole value when it is not a list or is empty
  (`[]`). One line per key. Rules 5 and 11 then judge only a key that passed rule 4, one line per name.
  Their `<name>`, and every account name in `<who>`, is printed without quotes.
- **The account pattern** is the one for `service_accounts[].name` in
  [§3](#3-schema-schemasreposv1json-in-words). In rule 7's text `<d>-run` and `<d>-deployer` are printed
  literally; `<who>` names the missing account, one line each.
- **A part with the wrong shape** (a `deploys` that is not a list, an account without a name) is skipped
  here. The checks that judge it today still do.

Why rule 5: a service's own deployer must never be able to run code as another service, so only a
shared account the access side declares may be added. An `invokers` name that does not end in `-run`
or `-deployer` is such an outside account too; F7 checks that it exists.

The rules for `cloud_run_job` entries (added in v8.9.0, not released yet) are J1 to J12 in
[§15.3](#153-validator-rules).

### 12.3 The marker

F6 writes every account it creates with a description that starts with exactly these 16 bytes
(shown in quotes, because the last one is a space):

```
"[project-owned] "
```

That is `[project-owned]` and one space, lower case, followed by the register's `description`. The
access side's audit reads the same 16 bytes. An account is **marked** when its live description
starts with them, and only then.

In code, all in `scripts/repos_protected.py`:

- `PROJECT_OWNED_MARKER`, the constant, and `is_marked(description)`, a plain "starts with" test
  (`False` for anything that is not a string). In a shell pattern `[` opens a character class, so env-up's scripts must quote the marker.
- `is_project_owned_name(name, deployables)`: true for `<d>-run` and `<d>-deployer` of a registered
  `<d>`, and (added in v8.5.0) for `<d>-tester` of a `<d>` whose entry has `test_signin`. Only F6 and
  the validator use it, and only in the mode. `repos_plan.py --owned-names` includes the testers that
  are not retired (F6 never writes to a retired one).
- **`is_project_sa` does not change.** It stays "ends in `-deployer`". F5 relies on it to refuse
  `<d>-run`; widening it would remove that guard from every register, also those without the key.

- The marker is how F5, F6 and F7 tell the project's account from one the access side declared.
  Neither side reads the other's config. The access side writes the marker in one case only, a
  hand-over of accounts that already exist (added in v8.9.0, not released yet,
  [§12.7](#127-turning-it-on-or-off)). F6 still never adopts an account.
- It is a mistake-guard, not a barrier. `repo-admin` can write any description and any account policy
  in the project. What it cannot do unseen is add an account: an unmarked one is an orphan in the
  access side's audit, and a marked one that is not in the register is in F6's report.
- Google counts description length in bytes. The default layout checks 256 characters
  ([§3](#3-schema-schemasreposv1json-in-words)); the mode checks 240 bytes.

### 12.4 Live state and plan shapes in the mode

Only these shapes change, and only in the mode. Test sign-in accounts (added in v8.5.0) add the
verb `remove-wif-binding` (F5; in `report` a `drift` with `would: "remove-wif-binding"`) and the
entry `retired-account` (F6), and F8 may plan `remove-secret-binding` for a retired tester without
`--prune` ([§13](#13-test-sign-in-accounts-test_signin)).

| Feature | Live state adds | Plan adds |
|---|---|---|
| F5 | `service_accounts.<name>.description`; the `<d>-deployer` of **every** `cloud_run`, linked by a repo or not | nothing new: `unregistered-binding` now also covers a deployer no repo links; its `repo` is then the repo that deploys `<d>` |
| F6 | nothing | `create-service-account` and `update-service-account` carry the marked description; `unregistered-account` |
| F7 | `service_accounts` holds every account the register names for a service, each as `{"exists": bool, "description": string, "iam": [...]}`; `iam` only for `<d>-run` | the two shapes below |
| F8 | each account in `service_accounts` carries `{"description": string}` (it is `{}` without the key) | an error where the default layout says `needs-jgd`; an error for an account without the marker ([repos-secrets.md](repos-secrets.md#in-the-mode-accounts-project-owned)) |

**Where "exists" and the description come from.** In the mode F5, F7 and F8 read
`gcloud iam service-accounts list` once instead of one `describe` per account. F6 reads the same list
in every layout; in the mode it does so through the same function, `list_accounts`
([§12.5](#125-waiting-for-a-new-account-or-grant-propagation)). The list must hold the
workflow's own `service_account`, else the fetch step fails:
`error: register: the live account list of <project> does not hold <repo-admin email>: the read cannot be trusted`.
A recently deleted account is simply not in the list, while `describe` answers `PERMISSION_DENIED`
for it.

**IAM conditions.** The state holds only role and member, so a planner cannot see a condition. The
fetch step looks, in the mode, at the policy of each `<d>-deployer` (F5), each `<d>-run` and each
service (F7). One condition there stops the run, exit `1`, nothing written, in both modes:
`error: <resource>: the policy carries an IAM condition; <workflow> cannot manage conditional bindings, nothing was changed`
(`<resource>` is the account's or the service's name, `<workflow>` is `repos-wif-link` or
`repos-deploy-scope`). F8 already refuses, in every layout. A registry is shared, so in the mode F7's
registry policies only get a warning, and the run goes on:
`::warning::<resource>: the policy carries an IAM condition; repos-deploy-scope reads a conditional line as if it had no condition`
(`<resource>` is the register's `image_repository` value).
**Without the key** F5 and F7 look for no condition and print no warning, as today.

**A policy answer must carry an `etag`.** In the mode, F5, F7 and F8 read each policy they use (an
account's, a Cloud Run service's, a secret's). An answer that is empty, is not a JSON object, or has no
`etag` key (`{}`) is a failed read: exit `1`, nothing written, naming the resource. It is never
"no lines", because the planner would then add lines that may already be there and would not name the
extra ones. A resource with no grant answers an object with an etag and no bindings, for example
`{"etag":"ACAB"}`; that is "no lines". An empty answer from `secrets describe` is also a failed read.
Read live on 2026-12-17: service accounts and Pub/Sub topics with no grant answer `{"etag":"ACAB"}`.
Not read live: Cloud Run services and secrets; for those the rule is the same, taken from the shape
of the other two. Without the key the reads are unchanged.

**Order in F7's plan.** In the mode the act-as lines of **all** services come first, in register
order; then each repo's other actions follow in register order, as in §8. So every act-as line is
already ageing while the first service is created, and the waits below do not add up per service.

F7's act-as line and caller line use the existing verb:

```json
{"action": "add-resource-binding", "details": {"resource_type": "iam.serviceAccount",
  "resource": "payments-api-run@example-proj.iam.gserviceaccount.com",
  "role": "roles/iam.serviceAccountUser", "member": "serviceAccount:shared-releaser@example-proj.iam.gserviceaccount.com"}}
{"action": "add-resource-binding", "details": {"resource_type": "run.service", "resource": "ledger-worker",
  "region": "europe-west1", "role": "roles/run.invoker", "member": "serviceAccount:payments-api-run@example-proj.iam.gserviceaccount.com"}}
```

F7's report of a line the register does not ask for (F5's shape is unchanged):

```json
{"action": "unregistered-binding", "details": {"resource_type": "iam.serviceAccount" or "run.service" or "run.job",
  "resource": string, "role": string, "member": string}}
```

with `"region"` added for a `run.service` and for a `run.job` (`run.job` added in v8.9.0, not released
yet). In the mode F7 and F8 never emit `needs-jgd`.

**`in-sync` in F7.** A repo gets `in-sync` only when the plan holds no other entry for it. An act-as line
that was moved to the front counts, and so does an `unregistered-binding`, as in F5
([§7.2](#72-naming-formats-ordering-and-modes)). A repo's `unregistered-binding` entries come after that
repo's own actions.

### 12.5 Waiting for a new account or grant (propagation)

Google does not honour a change at once. Its page "Access change propagation" gives for an allow
policy: "Typically 2 minutes, potentially 7 minutes or longer" (read 2026-12-17). So in the mode F5,
F7 and F8 try again when, and only when, Google gives one of three refusals. The default layout has no
retry, as today, and a `report_only` run never waits: nothing was just made.

| # | Refusal | Where | Recognised by (stderr, ignoring case) |
|---|---|---|---|
| W1 | an account is not found | F5, F7, F8: a wanted name is not in the account list. F5, F7: `gcloud iam service-accounts get-iam-policy` and `add-iam-policy-binding` on a listed account | for the two commands: `NOT_FOUND`, `not found` or `may not exist` |
| W2 | the account named as a **member** is not known yet | F7: `add-iam-policy-binding` on an account, on a service, and on a registry (with `image_repository`). F8: `gcloud secrets add-iam-policy-binding` | the member's email and `does not exist`, both in the text |
| W3 | `repo-admin` may not act as `<d>-run` yet | F7: `gcloud run deploy` of a new service, only that command | `iam.serviceaccounts.actas` |

The texts for W2 and W3 have not been seen live here; the first live run confirms them. A refusal with
another text is not retried, so a wrong guess fails at once, with Google's text. A text that fits two
rows is named by the first of W3, W2, W1.

**`may not exist` has two causes.** Google also uses those words for a missing permission
(`PERMISSION_DENIED ... (or it may not exist)`). So a real permission gap on one of the two W1 commands
is waited for as well, and ends after 7 minutes. The text cannot tell the two apart, so the message names
both causes (the third row of the `<reason>` table).

- **22 tries, 20 seconds apart**: one first try and 21 more, so 7 minutes of waiting, plus the time
  the commands take. It goes on at once when Google accepts.
- **Reads wait once, together.** The fetch step reads the list again each round until every wanted
  name is in it. It does not wait 7 minutes per account.
- **Writes wait one by one.** Each write has its own 22 tries. The first that runs out stops the job.
- **Any other error fails at once**, with Google's text, as today. The one exception is the permission
  gap described above. A missing Cloud Run service is a normal answer, not a refusal.
- Seven minutes is not a promise: Google says "or longer". A run that gives up is started again and
  goes on where it stopped.

**One progress line a minute**, printed before the sleep after tries 1, 4, 7, 10, 13, 16 and 19:
`waiting for <email>: <reason> (try <n> of 22, next in 20 s)`. The final message is:

```
::error::<email>: still refused after 22 tries, 20 s apart (7 minutes): <reason>. A new account or grant can take minutes to be honoured by Google (propagation). Run this again: it continues where it stopped.
```

Google's last error text, if a command gave one, follows on the next line. `<reason>` is the same in both
messages:

| Refusal | `<email>` | `<reason>` |
|---|---|---|
| W1, the account's name ends in `-run`, `-deployer` or (added in v8.5.0) `-tester` | the account | `the account is not found (has F6 created it?)` |
| W1, any other name | the account | `the account is not found (the access-provisioning side declares it)` |
| W1, any name, when the command's last text holds `may not exist` | the account | `the account is not found (has F6 created it?), or repo-admin lacks the permission for this call` |
| W2 | the member | `the member is not known yet` |
| W3 | `<d>-run` | `repo-admin may not act as it yet` |

The third row comes before the first two. It never applies to the account list, which gives no such text.
A live `<d>-tester` is a wanted name in F5 and F8, so it is waited for like the others and gets the
first row's reason. A retired one (`retire: true`) is never waited for.

When several accounts are missing, the fetch step prints one progress line a minute for each, and one
final line for each, in the order they were asked for. In a normal run this is how a really missing
account ends. The planners keep their own "does not exist" errors; a `report_only` run, which does not
wait, gives those.

**One helper for all of it:** `scripts/repos_wait.py`, used from the fetch steps (Python) and the
apply steps (shell).

- Constants `TRIES = 22` and `SLEEP_SECONDS = 20`. They are not workflow inputs. Tests set
  `REPOS_RETRY_SLEEP_SECONDS=0` in the environment; it changes only how long the helper sleeps. The
  messages always print the constants ("20 s", "7 minutes").
- **Streams.** Every line the helper prints itself goes to stderr, the `::error::` line included (GitHub
  reads it there too). stdout carries only the stdout of the accepted attempt. A refused attempt's text
  is not shown until the final message. The fetch steps call it without capturing stderr.
- `list_accounts(project, must_hold)` returns
  `{short name: {"description": str, "display_name": str}}` for the accounts of this project
  (`@<project>.iam.gserviceaccount.com`); a field Google leaves out is `""`. It exits `1` when the email
  `must_hold` is absent (the text in [§12.4](#124-live-state-and-plan-shapes-in-the-mode)), and when the
  `gcloud` call fails: `error: register: gcloud iam service-accounts list failed: <Google's text>`. It
  never waits. F6's fetch step uses it in the mode.
- `wait_for_accounts(project, must_hold, names, wait=True)` takes short names and returns the same map
  once every name is in it, else prints the final message and exits `1`. With `wait=False` it reads once
  and returns what it found. Each round is one `list_accounts` call.
- `repos_wait.py run --for W1 --for W2 --email <email> [--member <email>] -- <command...>` runs a
  command with the waits named by `--for` (`W1`, `W2` or `W3`, at least one). `--email` is the account the
  command is about. `--member` is the member it adds, without the `serviceAccount:` prefix, and is
  required with `--for W2`; a wrong command line exits `2`. How it ends:

  | The command | stdout | stderr | Exit code |
  |---|---|---|---|
  | is accepted | its stdout | its stderr, after any progress lines | `0` |
  | fails with another error | nothing | its stderr, after any progress lines | its own |
  | is refused 22 times | nothing | the progress lines, the final message, Google's last text | `1` |

- `repos_wait.py numbers` prints `22 20` on stdout (the second number follows the environment variable),
  for env-up's verdict.
- `repos_wait.py list-accounts --project <project> --must-hold <email>` is `list_accounts` for a shell
  step: the map as one JSON object on stdout (`{"payments-api-run": {"description": "...", "display_name": "..."}}`),
  every message on stderr, exit `0`; `1` for the two failures above; `2` for a wrong command line. It never waits.
  A fetch step calls it by path, as `python3 .repos-src/scripts/repos_wait.py list-accounts ...`. **No step of
  F5 to F8 runs inline `python3 -c` or `python3 -` without `-I`**, and their install step runs
  `python3 -I -m venv` and `python -I -m pip`: otherwise the caller's checkout is on `sys.path`, where a root
  file named `json.py`, `pathlib.py`, `venv.py` or `pip.py` is imported instead of the standard module.
  Scripts run by path only. (The other `repos-*.yml` files still have the old install step.)
- A command the helper cannot start (not installed) ends with one line, `error: register: cannot run <name>: <reason>`,
  and exit `127`, never a traceback. `wait_for_accounts` takes any iterable of names.

**Job limits.** One wait is 21 sleeps of 20 s, 7 minutes. F5 can wait three times (the account list, an
account policy that is not readable yet, then the writes): 63 sleeps, 21 minutes, run and green on
2026-12-17 in a stubbed run. F8 can wait twice (the account list, then a policy line): 42 sleeps, 14
minutes. Both fit inside today's 30 with the commands' own time. F7 can wait five times (the account list,
an account policy, the act-as lines, the first new service, then service and registry lines): 105
sleeps, 35 minutes, so `repos-deploy-scope.yml` gets `timeout-minutes: 60`. F6 does not wait and keeps 30. env-up's own jobs: [D10](env-up.md#design-decisions).

### 12.5a A denied read of one account (a missing account can look like a permission fault)

Read live on 2026-12-17, as the project Owner and as a reader login: for a service account that does
**not exist**, `gcloud iam service-accounts describe` and `get-iam-policy` answer, at random and about half
each, either `NOT_FOUND: Unknown service account ...` or `PERMISSION_DENIED: Permission
'iam.serviceAccounts.get' denied on resource ... (or it may not exist)`. Names that were never created do
it too, not only the 30 days after a delete. A live account answered right every time, and
`gcloud iam service-accounts list` was steady. So a "denied" on one account does not say whether the
permission is missing or the account is. Treating it as a hard failure stopped a first run on a new
project at random.

A read of **one** service account (describe, or its policy) goes through one helper,
`read_account` in `scripts/repos_wait.py` (shell: `repos_wait.py read-account`). Not through it: the
policy reads of the project-owned mode, where the list has already shown the account (F5 and F7 use the
W1 wait of §12.5; `env-up`'s verdict reads once and says CANNOT-VERIFY on a denial). The helper's rule:

1. The read succeeds: the answer is used. `NOT_FOUND` or `not found`: the account is **missing**, as before.
2. `PERMISSION_DENIED` on that read: the helper reads the account list of the project the account lives in
   (`gcloud iam service-accounts list`), once for this decision (a list is never kept from an earlier
   decision, so an account made by this run is seen).
   - the account is in the list: a real permission fault. The run stops with the original error.
   - the list is not empty and does not hold the account: **missing**.
   - the list is empty (exit 0, nothing in it): that is no evidence by itself. The same read is asked
     again, **10 times in all** (the first one counts). Any `NOT_FOUND`: missing. Any good answer: used.
     All ten denied: stop with the original error. No pause between the asks: this is Google answering
     at random, not a change that has not spread yet (that is §12.5).
   - the list cannot be read (the call fails, or is not a JSON list): stop, and show both errors, the
     original one and the list's.
3. `PERMISSION_DENIED` on anything that is **not** a read of one service account (a secret, a service, a
   registry, a pool, the account list itself) stays a hard stop. `PERMISSION_DENIED`, or `may not exist`,
   is never added to a general list of "absent" texts.
4. Any other error stays a hard stop, with its own text.
5. A missing account is never taken as "exists with no grants" where the code told these apart before.

The W1 wait of §12.5 is unchanged: it still retries an account that is in the list but whose policy is
refused with `may not exist`, up to 22 tries, for a new account: a just-created account is listed before
its reads work, so a "denied" there is the lag W1 exists for, while the rule above ("in the list: stop")
applies to the reads that do not wait (the default layout and the env-up checks).

`repos_wait.py read-account --project <project> --email <email> -- <read command...>` is the shell form:
the accepted answer on stdout and exit `0`; exit `4` with `NOT_FOUND: <email> ...` on stderr when the
account is missing; exit `1` with the text to show (both errors when the list could not be read) for every
stop; `2` for a wrong command line.

Which step reads one account, and what the helper changes there:

| Step | Read | Uses the helper |
|---|---|---|
| F5 `repos-wif-link`, F7 `repos-deploy-scope`, F8 `repos-secrets`, default layout | one `describe` or `get-iam-policy` per account | yes |
| F5, F7 in the mode | `get-iam-policy` of an account **the list holds** | no: the list already answered, and W1 waits for it |
| env-up doctor B5, B6 and verdict V1, V2 (default layout) | `describe`, `get-iam-policy` | yes |
| env-up doctor B3 | one `describe`, only to see `SERVICE_DISABLED` | no: it never reads a verdict from the answer |
| `bootstrap-pubsub`, `rotate-signing-keypair`, `sync-bundle-key` | `testIamPermissions` over REST | no: not a read of the account, and a denied answer there already refuses |

**Permission.** The list read needs `iam.serviceAccounts.list`. The login of every step above is
`repo-admin`, which holds it through `roles/iam.serviceAccountCreator` (§12.6). The list is read only after a
denied answer, so a login that lacks the permission stops exactly as it did before, with both errors
shown.

### 12.6 Permissions each step needs

`repo-admin` holds two roles: the predefined `roles/iam.serviceAccountCreator` and the custom role
`repoAdmin`. Read live on 2026-12-16, the first gives `iam.serviceAccounts.create`, `get` and `list`;
the second gives the other 14 below. **No permission is missing for the mode, and neither role
changes.**

| Step | Permissions | Held through |
|---|---|---|
| F6 | `iam.serviceAccounts.create` | `roles/iam.serviceAccountCreator` |
| F6 | `iam.serviceAccounts.update` | `repoAdmin` |
| F5, F6, F7, F8, env-up: list the accounts | `iam.serviceAccounts.list` | `roles/iam.serviceAccountCreator` |
| F5: login link (also adding and removing a tester's sign-in line); F7: act-as lines | `iam.serviceAccounts.getIamPolicy`, `setIamPolicy` | `repoAdmin` |
| F7: create a service | `run.services.create`, `get`, `run.operations.get` | `repoAdmin` |
| F7: create a service | `iam.serviceAccounts.actAs` on `<d>-run` | **neither role**: the act-as line F7 writes for `repo-admin` on that one account, just before (the reason for W3) |
| F7: `run.developer`, `public`, `invokers` | `run.services.getIamPolicy`, `setIamPolicy` | `repoAdmin` |
| F7: registry grant, only with `image_repository` | `artifactregistry.repositories.getIamPolicy`, `setIamPolicy` | `repoAdmin` |
| F8 | `secretmanager.secrets.create`, `get`, `getIamPolicy`, `setIamPolicy` | `repoAdmin` |

**Cloud Run Jobs** (added in v8.9.0, not released yet). A register with a
[`cloud_run_job`](#15-cloud-run-jobs-cloud_run_job) entry needs three more permissions, so here the
sentence above about `repoAdmin` does not hold:

| Step | Permissions | Held through |
|---|---|---|
| F7: read a Job and its policy | `run.jobs.get`, `run.jobs.getIamPolicy` | `repoAdmin` must hold them |
| F7: the Job line | `run.jobs.setIamPolicy` | `repoAdmin` must hold it |

Without them the fetch step fails with gcloud's denial. A register with no such entry needs none of
the three.

### 12.7 Turning it on or off

- **On, for a project that starts empty:** set the key in the register before the first bring-up. The
  access side sets its own opt-in for that project in the same change set, and declares no `<d>-run`.
- **Start in `enforce`.** Here "report first" ([§4](#4-report-vs-enforce)) has nothing to compare
  with: F6 in `report` creates no account, so F5, F7 and F8 cannot find any and fail after their wait.
  Run alone, F5 waits the full 7 minutes for an account that F6 only reported, then fails. In
  `report_only` they do not wait and fail at once. env-up's A5 check refuses such a register.
  Set `defaults.mode: enforce` from the start. Review the register PR with F1 instead; nothing live
  can be changed by mistake, because nothing unmarked is ever touched.
- **On, for a project that already runs:** supported through a hand-over (added in v8.9.0, not
  released yet; before that it is not supported). The steps, in order:
  1. The access side marks each existing account with the register's exact text: the description, at
     most 240 bytes, and a display name only if the register gives one.
  2. The register turns the mode on.
  3. F6 then finds every account marked and in sync.

  Between step 1 and step 2 the register is still without the mode, so every account-step run that
  lists a marked deployer exits `1` and plans nothing, the weekly run included. Merge the register
  change right after the accounts are marked.

  F6 itself still never adds the marker. An account that was not handed over is unmarked, so F6
  refuses it by name and changes nothing.

  What both sides hold to, shown for the accounts of `payments-api`, `ledger-api`, `reports-api` and
  the Job `nightly-sweep`:

  | Case | The register holds | Live |
  |---|---|---|
  | normal | a description and a display name | `[project-owned] ` plus the description; the display name as given |
  | no display name | a description only | `[project-owned] ` plus the description; the live display name is left alone |
  | non-ASCII text | a description and a display name with non-ASCII characters | both as given, the description with the marker; UTF-8 is unchanged |
  | trailing newline | a YAML block text that ends in a newline | written and compared without the newline |
  | exactly 240 bytes | a description of 240 bytes | accepted; 256 bytes live, Google's limit |
  | 241 bytes | a description of 241 bytes | refused by both sides, never cut |
  | derived starter | a `cloud_run_job` entry with `starter`; no line for the account | `[project-owned] ` plus the fixed text of [§15.2](#152-what-is-made) |
  | withdrawn hand-over | the description, without the mode | the description with no marker |

- **Off again:** not supported either. Without the key F6 refuses the `<d>-run` entries with today's
  error, and changes nothing. Added in v8.9.0 (not released yet): without the key, F6 also refuses a
  listed account that is still marked, so a routine run cannot undo a hand-over. It does so in
  `report`, in `enforce` and with `report_only`, and plans nothing:
  `error: <name>: the live account is marked [project-owned] but the register does not set defaults.accounts: project-owned: F6 does not remove the marker. Set the key, or have the access-provisioning side withdraw the hand-over`
- **An account that was deleted.** Google lets you create a new account with the name of a deleted
  one, also within the 30 days in which the old one could be undeleted. So F6 simply creates it again.
  It is a new identity: it holds none of the old roles, and the old one can no longer be undeleted
  while the new one exists. Google keeps the old lines as `deleted:serviceAccount:<email>?uid=<id>`.
  They give the new account nothing. F5, F7 and F8 add the lines again and report the old ones as
  extra.

### 12.8 `report_only`, and the weekly run

> Added in v8.2.0, on F5, F6, F7 and F8. Unset or `false` = today's behaviour.

In the mode the access side no longer reads the policies of `<d>-run`, `<d>-deployer` and `<d>-env`.
F5 also reads the policy of every marked `<d>-tester` ([§13](#13-test-sign-in-accounts-test_signin)).
A weekly `report_only` run of all four features takes over that check. Example: someone gives a person
`roles/iam.serviceAccountTokenCreator` on `payments-api-run`; the next weekly run fails and names the
line.

`report_only` is a boolean input (default `false`); each planner takes `--report-only`.

- **It never writes.** Every entry is planned as `mode: report`, whatever the register says, and the
  apply step is skipped. It can only lower a run to a report; nothing can raise one, so moving to
  `enforce` still takes a register change ([§4](#4-report-vs-enforce)).
- **It does not wait** for propagation.
- **It fails on a finding.** The summary is written first, then a last step, named
  `Fail on a finding (report_only)`, ends the job. It runs only with `report_only: true`:

| Exit code | When |
|---|---|
| `0` | nothing in the next row |
| `1`, after the summary | at least one `drift`, in any layout; or, in the mode, one `unregistered-binding` (F5, F7) or `unregistered-account` (F6). F8's extra readers are `drift` already. Added in v8.8.0, F5 only: one `environment-not-listed`, in any layout and in a normal run too; or, without the mode, one `unregistered-binding` on an account of the `deployers` map ([§14.8](#148-the-weekly-run)) |
| `1`, no plan | the register is refused, an account is missing or not marked, a policy carries a condition (as in a normal run), or the account list cannot be trusted |

The error is `::error::report_only: <D> difference(s), <X> extra`. **D** counts plan entries with the verb
`drift`, so one account whose description and display name both differ counts as 2. **X** counts
entries with the verb `unregistered-binding` or `unregistered-account`.

`retired-account` (F6, added in v8.5.0) is counted in neither number and never fails the run: the
owner chose that state. What a retired account can still do is counted by the other two jobs. F5
reports each sign-in line left on it as `drift` (its own subject lines) or `unregistered-binding`
(any other line), and F8 reports its reader line as `drift`. So the weekly run is red while a retired
tester can still sign in or read the secret, and green once it holds nothing. F6's summary and its
warning go on naming the account until a person deletes it.

The summary's first line ends with the same two numbers, in a `report_only` run only. For F5, F7 and F8
it is today's line with its last full stop replaced by
`; report_only: **D** difference(s), **X** extra.`, for example
`Examined **2** repo(s); **5** plan entr(ies); report_only: **1** difference(s), **0** extra.` F6's line is
in [repos-service-accounts.md](repos-service-accounts.md#report_only). Without the mode, F5's `unregistered-binding` is listed and warned about as
today and does not fail the run, and neither does `needs-jgd`: the access side still checks those.
The one exception, added in v8.8.0, is an extra line on a deployer that has an
`environment` key ([§14.8](#148-the-weekly-run)).

It fails where a normal run only warns, because nobody reads the summary of a green weekly run.

**The weekly caller**, in the project's root repo. The four jobs do not depend on each other, so one
finding does not hide another:

```yaml
name: access-weekly
on:
  schedule: [{cron: '17 4 * * 1'}]
  workflow_dispatch:
permissions:
  contents: read
  id-token: write
jobs:
  service-accounts:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-service-accounts.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
      report_only: true
  wif-link:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-wif-link.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
      project_number: '123456789'
      pool: example-pool
      report_only: true
  deploy-scope:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-deploy-scope.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
      report_only: true
  secrets:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-secrets.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
      report_only: true
```

A project with a second register adds `register_path` to all four. A scheduled run uses the default
branch, so it passes the "`main` only" check. If the `repo-admin` environment has required reviewers,
each job waits for one. What this run does not see:

- A role held on the whole project, which the access side still audits.
- A leftover with no register entry. If `env_secret: true` is taken out of the register while
  `<d>-env` still exists with a reader that is not wanted, F8 no longer looks at that secret, so all four
  runs stay green. The same holds for a service that is removed from the register. Remove those by
  hand, or keep the entry until the secret and the service are gone.
- A service that runs as another account than `<d>-run`. F7 reads and writes the policy of `<d>-run`
  and of the service, not which account the service runs as, so `report_only` stays green.

**Added in v8.8.0: a deployer with an `environment` key.** F5's weekly run is
also red on `environment-not-listed`, in any layout, and, without the mode, on an
`unregistered-binding` on an account of the `deployers` map. A register with no key fails and passes
as before, except as [§14.11](#1411-a-register-that-sets-no-key) names. A project with two registers also passes `environments_register_path` to the `wif-link`
job. The rules: [§14.8](#148-the-weekly-run).

### 12.9 Test cases

Numbered for the builders. "Off" cases run on the existing fixtures and expect today's output.

**Shared (`repos_plan`, `repos_protected`, schema, `repos_wait`)**

1. Off: every existing planner, fetch and apply case passes unchanged.
2. Each rule 1 to 11 of [§12.2](#122-keys-and-validator-rules) alone gives its text and exit `1`, from
   F1, F5, F6, F7 and F8. Two broken rules give two lines. The example register passes. Rule 1 broken
   with an `invokers` key present: one line. Rule 4: `[]`, a string, a repeat and `allUsers` each print
   the value as described there. `accounts_mode` of a register that is a list, or whose `defaults` is a
   string, is `False`.
3. Rule 9 counts bytes: 240 ASCII bytes pass, 241 fail, 200 characters that make 241 bytes fail.
4. `is_marked`: the marker passes; no space, another case or a leading space fails. `is_project_sa`
   still refuses `<d>-run`, in the mode too.
5. `repos_wait`: accepted on try 1 = no line, no sleep; accepted on try 5 = two progress lines, exit
   `0`; never accepted = 22 calls, 7 progress lines, the final message, exit `1`; another error = 1
   call, that error and its exit code; a W3 text is not retried under `--for W1`. With
   `REPOS_RETRY_SLEEP_SECONDS=0` the messages still say 20 s and 7 minutes. stdout is the accepted
   attempt's and parses as JSON after a retry; every progress line is on stderr. A last text with
   `PERMISSION_DENIED ... (or it may not exist)` gives the final message that names both causes; a plain
   `NOT_FOUND` gives the one for its name. Two missing accounts: two progress lines a minute and two
   final lines.
6. `list_accounts` without `must_hold` in the answer, and an empty answer, fail with the text in §12.4.
   A refused `gcloud` call fails with its own text. An account without a display name gives `""`; one of
   another domain is left out.

**F6** (details: [repos-service-accounts.md](repos-service-accounts.md))

7. `<d>-run` of a registered service is created with the marker in the mode, refused off.
8. A registered name held by an unmarked account: error, no plan, nothing written for the others.
9. A marked account outside the register: `unregistered-account`, a warning, exit `0`.
10. The apply step: with `plan.json` alone only `-deployer` writes pass; with `owned.json` a name
    outside it, or a description without the marker, refuses the whole plan.

**F5, F7, F8**

11. F7 from empty: all act-as lines of two services come before the first `create-service`; the order
    per service is that of [repos-deploy-scope.md](repos-deploy-scope.md#in-the-mode-accounts-project-owned);
    with `also_deployed_by` there are three act-as lines. No `needs-jgd`.
12. F7: no `image_repository` = no registry call; `invokers` gives one caller line per name and never
    `allUsers`.
13. F5 and F7 refuse an unmarked `<d>-deployer` or `<d>-run`; F7 refuses a missing outside account.
14. An extra line on `<d>-deployer` (also when no repo links it), on `<d>-run` and on the service is
    one `unregistered-binding` each, exit `0` in a normal run. F7: a repo whose only entry is an act-as
    line, or an `unregistered-binding`, gets no `in-sync`.
15. A condition on `<d>-deployer`, `<d>-run` or the service: in the mode exit `1` before the plan. On a
    registry: a warning and the plan. Off, for all four: no warning, today's plan.
16. F7's apply: an act-as, caller or Job line not in `owned.json`, an unmarked target, and such a line
    with no `owned.json` each refuse the whole plan. F5's apply: a link not in `owned.json`, or on an
    unmarked account, refuses the plan; with no file today's checks decide.
17. F7: `gcloud run deploy` refused twice with the act-as text, then accepted = one service, exit `0`.
18. F8 in the mode: an account without the marker is the error `<repo>: <account> is not marked [project-owned]: F8 writes no policy for an account that F6 did not create`, before any write; a missing `<d>-run` is the "run F6" error; the summary counts N and M, and M
    includes lines that `prune` removes in the same run.
19. A second run on the finished state of cases 7 and 11 plans no write.

**`report_only`, for each of F5 to F8**

20. An `enforce` register with a difference: no write command in the log, exit `1`, the summary is
    written and its first line ends with the two numbers. In sync: exit `0`. Without `report_only` the
    first line is today's.
21. In the mode an extra line or account alone gives exit `1`; off, F5's extra line gives exit `0`.
22. No sleep when an account is missing: one read, exit `1`.
23. F6, off, with a marked live account: the warning of
    [repos-service-accounts.md](repos-service-accounts.md#report_only), exit unchanged.

**Cloud Run Jobs and the hand-over** (added in v8.9.0, not released yet; check names in
[§15.8](#158-tests-by-unit))

24. Each rule J1 to J12 of [§15.3](#153-validator-rules) alone gives its text and exit `1`. A listed
    `<job>-invoker` is refused by rule 8.
25. F6: a starter is created with the marker and its fixed description; in `report` it is a `drift`;
    unmarked, it is refused; with `starter` taken out, it is an `unregistered-account`.
26. F7: a live Job gets the act-as lines, then the Job line; `overrides` picks the role; an entry
    without `starter` writes nothing.
27. F7: no Job gives `job-missing` and exit `0`, in a `report_only` run too.
28. F7: any other line on the Job or the starter is one `unregistered-binding`, never removed; a
    `report_only` run fails on it.
29. F7: a Job that runs as another account, a missing or unmarked starter, a missing outside account
    and a policy with a condition each stop the run.
30. Hand-over: each case of the table in [§12.7](#127-turning-it-on-or-off) is in sync, except 241
    bytes, which is refused.
31. F6 without the mode: a listed account that is marked is refused; unmarked, the plan is unchanged.

## 13. Test sign-in accounts (`test_signin`)

> **Added in v8.5.0**. Only in the mode of [§12](#12-the-opt-in-mode-accounts-project-owned).
> Nothing here has been run against a real project.

A test job often has to read the running service's configuration, for example to sign in to a
staging copy. This kind gives it an account of its own that reads one secret and does nothing else.

### 13.1 The key

```yaml
    deploys:
      - cloud_run: api
        region: europe-west1
        env_secret: true
        test_signin: {repo: project, environment: e2e}   # derives the account api-tester
```

`repo` is a repository of `org`. It need not be in the register. `environment` is the GitHub
Environment of that repository whose jobs may sign in. The only other key is `retire: true`
([§13.4](#134-switching-it-off)). The refusals are rules 2 and 12 to 19 of
[§12.2](#122-keys-and-validator-rules). The account is not written under `service_accounts:`.

### 13.2 What is made

`<d>` is the entry's `cloud_run` name.

| Part | Value | Writer | Read back by |
|---|---|---|---|
| account | `<d>-tester`, description `[project-owned] Test sign-in account of <d> (standard kind test_signin; derived by the register, do not edit)` | F6 | F6 |
| sign-in | on the policy of `<d>-tester`, exactly one line: `roles/iam.workloadIdentityUser` for `principal://iam.googleapis.com/projects/<number>/locations/global/workloadIdentityPools/<pool>/subject/repo:<org>/<repo>:environment:<env>` | F5 | F5; any other line is `unregistered-binding` |
| secret | on `<d>-env`: `roles/secretmanager.secretAccessor` for `<d>-tester`, a third wanted principal | F8 | F8; any other line is `drift{would: remove-secret-binding}` |
| branch or tag rule | the Environment's own rule in GitHub | F9 if the register it reads lists that repository and Environment; else a person | [env-up's verdict](env-up.md#the-verdict) |

The account holds nothing else: no role on the service, the registry, another secret or the
project. Rule 18 keeps it out of `also_deployed_by` and `invokers`. No IAM condition is written.

**Mode.** One key, one mode: in F5, F6 and F8 a tester is planned in the mode of the repo whose
`deploys` holds the key ([§4](#4-report-vs-enforce)). The sign-in repository plays no part in it,
because it may not be in the register. So a repo in `report` gets no account, no sign-in line and
no reader line, and each shows as `drift`.

### 13.3 What each feature does

| State | F6 | F5 | F8 | env-up verdict |
|---|---|---|---|---|
| live | creates and checks the account | keeps exactly the one sign-in line | adds and checks the reader line | V1 checks the account, V6 the Environment |
| live or retired, an account of that name exists without the marker | refused: exit `1`, no plan | refused: exit `1`, no plan | refused: exit `1`, no plan | the doctor's B12 stops the run before anything is written |
| `retire: true`, account exists | keeps it, `retired-account` | `remove-wif-binding` for its sign-in line | `remove-secret-binding` for its line, without `prune` | skips the pair |
| `retire: true`, account already deleted | `in-sync`, creates nothing | `in-sync`, does not wait | `in-sync`, adds no line | skips the pair |
| key removed first | `unregistered-account` | `unregistered-binding` for each line | `drift` for the reader line | nothing to check |
| `repo` or `environment` changed | no change to the account | adds the new line, removes the old one | no change | checks the new pair |

Removals are written only in `enforce`. In `report` they are `drift{would: ...}`. The pages have
the detail: [F6](repos-service-accounts.md#test-sign-in-accounts),
[F5](repos-wif-link.md#test-sign-in-accounts), [F8](repos-secrets.md#test-sign-in-accounts),
[env-up](env-up.md#the-verdict).

**Who creates the Environment.** F9 never acts on a repository that is not in the register. It
depends on the sign-in repository:

- **It is the repository that calls env-up.** List it with an `environments` entry, or make the
  Environment by hand, as the `repo-admin` Environment is made
  ([§9](#9-the-repo-admin-environment)). env-up reads its rule from GitHub.
- **It is any other repository.** A hand-made Environment is not enough, because env-up cannot read
  it. The register F9 reads must list that repository with that Environment under `environments`,
  with `branches` or `tags`, and the repository must be in `enforce`. F9 then writes the rules, and
  removes a rule that the list does not hold.

Either way, no branch or tag rule may be made only of `*`, `?` and `/`, such as `*` or `**/*`. F9 accepts such a
rule; the verdict refuses it for a sign-in Environment
([env-up](env-up.md#the-sign-in-environment-check)).

**It must exist with a
branch or tag rule before any job names it.** A job that names a missing Environment makes GitHub
create one with no rule, and then any branch of that repository can sign in as the tester.

### 13.4 Switching it off

Removing the key is not enough: F5 would have no line to remove and F8 removes nothing without
`prune`.

1. Set `retire: true` on the `test_signin` object and run. F5 removes the sign-in line. F8
   removes the reader line, without the `prune` input. F6 keeps the account and lists it as
   `retired-account`. Both apply steps accept such a removal only for an account that the Plan
   step's own reading of the register marks retired.
2. A person deletes the account. Then remove the key.
3. If the key is removed first, nothing is hidden. F5 examines every marked account whose name
   ends `-tester`, derived or not, and each line on a non-derived one is `unregistered-binding`.
   F8 reports its reader line as `drift`. F6 reports `unregistered-account`. The weekly run fails
   on all three.

Retired and already deleted is a normal end state, not an error.

### 13.5 How to use it

1. Create the Environment in the sign-in repository, with a branch or tag rule first
   ([§13.3](#133-what-each-feature-does)). **If that repository is not the one that calls env-up,**
   do this before anything else is written: list it in the register F9 reads, with that Environment
   under `environments` with `branches` or `tags`, in `enforce`. A hand-made Environment alone fails
   the verdict, and only after F6, F5 and F8 have written. Put in the Environment every secret its
   jobs read: an Environment secret kept only in another Environment reads as empty there.
2. Add `test_signin` to the service's entry.
3. In one change, move the `env-up` caller and the weekly `access-weekly` caller (and any direct
   caller of F5 to F8) to the same version.
4. Run env-up.
5. In the test job set `environment: <env>` and `permissions: id-token: write`, and sign in with
   your pool's provider as `<d>-tester@<project>.iam.gserviceaccount.com`. Then read `<d>-env`.

If the job also checks out another repository with an App token, the App key must be readable in
the new Environment. A read-only deploy key or a token that only reads that one repository is
safer than copying the App key there.

**An older version ignores the key in silence**, because unknown keys are ignored
([§2](#2-the-register--reposyaml)). On an old pin F6 reports the tester as
`unregistered-account`, F8 reports its line as `drift`, and F5 does not look. The account keeps
working. So retire the tester first, then pin back.

### 13.6 Limits

- The tester reads the whole `<d>-env` value.
- Google checks the repository and the Environment. GitHub, not Google, checks the branch or tag,
  through the Environment's rule.
- Whoever can push to a branch the rule allows can sign in. On an unprotected main that is every
  writer of the repository.
- GitHub says repositories created after 2026-07-15 use a subject that holds owner and repository
  ids. For such a repository the sign-in fails closed. This is not verified.
- Only a register in the mode can use the kind.
- A branch or tag rule made only of `*`, `?` and `/` is refused. The verdict does not judge how broad a
  rule with a literal character or a character class is.
- The verdict reads at most 100 rules of an Environment; a list that is not whole is `CANNOT-VERIFY`.
- For a repository other than the caller, the verdict cannot read GitHub. It passes only when the
  register F9 read has the deploy register's `org`, lists the pair with no such rule, that
  repository is in `enforce` there, and F9 ran in the same run
  ([env-up](env-up.md#the-sign-in-environment-check)). It does not see a rule that a person removes
  later.

### 13.7 Settled details

Settled on 2026-12-22, while phase 1 was built. Nothing here is open. Each row names the page that
holds the exact texts.

| Point | Answer | Where |
|---|---|---|
| Code of the verdict's Environment check | **V6**. V5 stays the check on F9's `changes` output | [env-up](env-up.md#the-sign-in-environment-check) |
| Mode of a tester in F5, F6 and F8 | the mode of the repo whose `deploys` holds the key | [§13.2](#132-what-is-made), [§4](#4-report-vs-enforce) |
| `retired-account` | `{"service_account", "description"}`; a warning, never a failure, also in a `report_only` run. F5 and F8 fail that run while the account still holds a line | [§8](#8-the-planner-action-list--the-contract), [§12.8](#128-report_only-and-the-weekly-run), [F6](repos-service-accounts.md#test-sign-in-accounts) |
| A `<d>-tester` that exists without the marker | F6, F5 and F8 refuse it, live or retired, each with the text it already has for `<d>-run` and `<d>-deployer` | [F6](repos-service-accounts.md#test-sign-in-accounts), [F5](repos-wif-link.md#test-sign-in-accounts), [F8](repos-secrets.md#test-sign-in-accounts) |
| A live tester that is missing | F5 and F8 wait for it (W1, reason "has F6 created it?"); a `report_only` run gives their "does not exist" errors | [§12.5](#125-waiting-for-a-new-account-or-grant-propagation), the two pages |
| One service listed twice (two regions) | at most one entry carries `test_signin`: rule 19 refuses a second one, identical or not | [§12.2](#122-keys-and-validator-rules) |
| `test_signin` on an entry without `cloud_run` | rule 3 | [§12.2](#122-keys-and-validator-rules) |
| `<who>` of rule 17 | the account under `service_accounts`, the repo under `gcp.service_accounts` | [§12.2](#122-keys-and-validator-rules) |
| Doctor B12 and verdict V1 | B12 covers every `<d>-tester`, live or retired. V1 covers the live ones | [env-up](env-up.md#the-verdict) |
| F5's `owned.json` | a tester entry adds `"tester": true` and `"retired": true\|false` | [F5](repos-wif-link.md#test-sign-in-accounts) |
| The file of F8's Plan step | `testers.json`: `{"testers": {"<d>": "live"\|"retired"}}` | [F8](repos-secrets.md#test-sign-in-accounts) |
| F8's "two-principal" text | unchanged for a service without a live tester; "three-principal" only for a service with one | [F8](repos-secrets.md#test-sign-in-accounts) |
| A failed read of an Environment, and a sign-in repository in `report` | `CANNOT-VERIFY`; and the verdict fails unless that repository is in `enforce` in the register F9 read | [env-up](env-up.md#the-sign-in-environment-check) |

## 14. One sign-in Environment for a deployer (`environment`, `main_only`)

> **Added in v8.8.0**. It works in both layouts, with and without
> `accounts: project-owned`. Nothing here has been run against a real project. A register that sets
> none of these keys is planned exactly as before, with one exception that
> [§14.11](#1411-a-register-that-sets-no-key) names.

Without the key, `<d>-deployer` accepts a sign-in from the whole repository: every branch and every
pull-request job can deploy and read `<d>-env`. With the key it accepts a sign-in from one GitHub
Environment of that repository and from nowhere else. Google then checks the repository and the
Environment. GitHub checks the branch, through the Environment's own rule. So the Environment must
exist, with a rule, before the wide sign-in line is removed. The checks of this section prove that
first.

Example: `payments-api-deployer` signs in only from Environment `stage` of `Example-Org/payments-api`.
A job on a feature branch that names no Environment is refused by Google. A job on a feature branch
that names `stage` is refused by GitHub, because `stage` allows `main` only.

### 14.1 The keys

```yaml
defaults:
  mode: enforce
  environment: stage              # every cloud_run service signs in from Environment "stage" of its own repo

repos:
  - name: payments-api
    gcp: {service_accounts: [payments-api-deployer]}
    environments:
      - {name: stage, branches: [main], tags: ['v*']}
      - {name: prod,  branches: [main], main_only: true}
    deploys:
      - cloud_run: payments-api
        region: europe-west1
  - name: ledger-worker
    gcp: {service_accounts: [ledger-worker-deployer]}
    environments:
      - {name: prod, branches: [main], main_only: true}
    deploys:
      - cloud_run: ledger-worker
        region: europe-west1
      - cloud_run: ledger-worker      # the same service in a second region
        region: europe-west4
        environment: prod             # counts for the whole service, so for both entries
```

| Key | Type | Allowed | Effect |
|---|---|---|---|
| `defaults.environment` | the name of a GitHub Environment | both layouts | the sign-in Environment of every `cloud_run` service that has no value of its own |
| `deploys[].environment` | the name of a GitHub Environment | on a `cloud_run` entry, both layouts | the sign-in Environment of that service |
| `environments[].main_only` | boolean | on an Environment's entry, both layouts | `true`: the rule may hold the repo's default branch and nothing else ([§14.5](#145-main_only)). `false` is the same as no key |
| `repos[].writers` | list of people and teams | only with `accounts: project-owned` | who may push to that repo. A `report_only` run of F9 compares it with GitHub ([§14.2](#142-validator-rules)) |

**One value per service.** A service listed twice (two regions) has one deployer, so it has one
Environment. The value is the one on any entry of the service, else `defaults.environment`, else
none. In the example `payments-api` resolves to `stage` (the default) and `ledger-worker` to `prod`
(the key on its second entry). A key on one entry never gives two Environments for one account.

**Which repository.** It is always an Environment of the repo whose `deploys` holds the entry. The
key holds a name only, never a repo.

**What it binds.** Only a deployer that a repo lists in `gcp.service_accounts`. Those are the
accounts F5 links ([§6](#6-features-f1-f9-each-works-alone)). A service with a key whose deployer no
repo lists is counted by env-up's verdict as "key without a link" and nothing is written for it.

**New requirement: the Environment is listed.** A deployer's Environment must be listed under
`environments` of that repo, with a rule, for a repo in `enforce`, in the register F9 reads. A
hand-made Environment is not enough. F5 and the verdict check it
([§14.4](#144-the-listed-environment-check)).

**Not the same key as** `test_signin.environment` ([§13](#13-test-sign-in-accounts-test_signin)),
which sits inside the `test_signin` object and names an Environment of another repository.

**One service must stay out.** `defaults.environment` covers every `cloud_run` service, an entry can
only replace it with another name, and no value means "none". A project in which one service cannot
move yet sets the key on each other entry and leaves `defaults.environment` out.

**A register that already holds the key.** Until v8.8.0 an `environment` under `defaults` or on a
`deploys` entry was an unknown key and was ignored ([§2](#2-the-register--reposyaml)). From v8.8.0 it
has this meaning. Search the registers for it before the pin moves
([§14.9](#149-how-a-project-moves), step 0).

### 14.2 Validator rules

Rules E1 to E4 live in `repos_plan.validate_accounts_mode` with rules 1 to 19
([§12.2](#122-keys-and-validator-rules)), and have the same form: `error: <who>: <text>`, every
broken rule listed, exit `1`, no plan. Unlike rules 3 to 19 they are judged **in both layouts**:
they run before that function returns for a register without the mode. Their lines come after rule
2's and before rule 3's, in the order E1, E4, E2, E3, and within one rule in register order. F1, F5,
F6, F7 and F8 call the function, so a bad name stops all of them.

| Id | Refused | `<who>` | Text after `error: <who>: ` |
|---|---|---|---|
| E1 | `environment` (under `defaults` or on an entry) that is not a string matching `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$`. The whole string must match; `null` is refused too | `register` for `defaults`, else the repo | `<where>.environment holds <json>: want the name of a GitHub Environment`. `<where>` is `defaults` or `deploys[i]`; `<json>` is the value as JSON |
| E2 | two entries for one `cloud_run` name that carry different `environment` values. Equal values pass. The key on one entry only passes | the repo | `deploys[i].environment holds <a>, but deploys[j] says <b> for the same service <d>: <d>-deployer signs in from one Environment`. `j` is the first entry of the service that carries the key, `i` a later one; both values are printed without quotes |
| E3 | the subject `repo:<org>/<repo>:environment:<env>` of a service's resolved Environment is over 127 bytes in UTF-8 | the repo | rule 16's text: `the sign-in subject is <n> bytes, Google allows 127: shorten the Environment name` |
| E4 | `environment` on a `deploys` entry that has no `cloud_run` | the repo | `deploys[i].environment belongs to a cloud_run entry` |

Examples:

- E1: `defaults: {environment: "my stage"}` gives
  `error: register: defaults.environment holds "my stage": want the name of a GitHub Environment`.
- E2: entry 0 says `stage` and entry 1 says `prod` for the service `ledger-worker`:
  `error: ledger-worker: deploys[1].environment holds prod, but deploys[0] says stage for the same service ledger-worker: ledger-worker-deployer signs in from one Environment`.
- E3: a subject of exactly 127 bytes passes; one more character in the Environment name gives
  `error: payments-api: the sign-in subject is 128 bytes, Google allows 127: shorten the Environment name`.
- E4: `{gke: {...}, environment: stage}` gives
  `error: ledger-worker: deploys[0].environment belongs to a cloud_run entry`.

Details:

- One mistake gives one line: a name that E1 refuses is not looked at again by E2 and E3.
- E3 is judged once per service, for the resolved value, whether or not a repo links the deployer.
  Beside an E1 or E2 mistake that is the first well-formed value among the service's entries. A
  service whose entries hold only malformed values has none, and the default does not step in.
  Rule 16 itself still covers testers only.
- On an entry without `cloud_run`, E1 and E4 both run; E2 and E3 need `<d>` and are skipped.
- Of the new keys, a register without the mode may set `environment` and `main_only`
  ([§14.5](#145-main_only)). `writers` needs the mode. The guard test names every key that stays
  refused, and `main_only` is not one of them.

**`writers`** is a key on a repo's entry, meant for the root repo: the people and teams who may
push to it. It is allowed only in the mode.

| # | Refused | Text after `error: <repo>: ` |
|---|---|---|
| 2 (extended) | `writers` on a repo while the mode is off | `writers needs defaults.accounts: project-owned` |
| 20 | in the mode, `writers` that is not a list of unique items, each a person or a team. A person is a GitHub login (`^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$`). A team is `<org>/<team-slug>` with the register's own `org` and a slug matching `^[a-z0-9][a-z0-9._-]{0,99}$`. Two items that differ only in letter case are a repeat. An empty list passes | `writers holds <json>: want a list of unique GitHub logins and <org>/<team-slug> teams`, with `<json>` as in rule 4: the first bad item, the repeated item, or the whole value when it is not a list |

Example: a register without `defaults.accounts` that says `writers: [alice]` under the repo
`project` gives `error: project: writers needs defaults.accounts: project-owned`.

Rule 2 reads its keys on `deploys` entries only, so `writers` needs a second, repo-level list of
keys there. As for the other keys, rule 2 is not judged when rule 1 is broken. In a project with two
registers ([env-up](env-up.md#design-decisions) D3) the key belongs in the register F9 reads, which
must then carry `defaults.accounts: project-owned` itself. That such a file, with no `deploys` and
no `service_accounts`, passes rules 1 to 19 follows from the rules as written; no test has shown it.

The `<org>` of a team is compared exactly, letter case included, here and in row 1 of
[§14.4](#144-the-listed-environment-check).

Examples for rule 20: `writers: [alice, Example-Org/platform]` passes. `writers: [alice, Alice]`
gives `error: project: writers holds "Alice": want a list of unique GitHub logins and <org>/<team-slug> teams`.
`writers: [Other-Org/platform]` is refused the same way, because the team is not of this `org`.

**Who reads `writers`.** A `report_only` run of F9, and no other run: it compares the list with
the people and teams that can push in GitHub, and an extra or a missing writer fails it
([repos-environments](repos-environments.md#what-it-finds-in-writers)). In every other run the key
is only checked for shape.

### 14.3 Pairs

`repos_derive.derive_deployers(reg)` is a pure function. It is **not** gated on the mode
(`derive()`, for testers, still returns `[]` without it). It gives one row per `cloud_run` service,
in register order:

```json
{"name": "payments-api-deployer", "service": "payments-api", "repo": "payments-api",
 "environment": "stage", "linked": true, "mode": "enforce"}
```

- `repo`: the repo whose `deploys` holds the service. A service has exactly one.
- `environment`: the resolved value of [§14.1](#141-the-keys), or `null`.
- `linked`: `true` when that repo lists `<d>-deployer` in `gcp.service_accounts`.
- `mode`: that repo's `mode`, else `defaults.mode`, else `report`.

A row is **keyed** when `environment` is not `null`. A **pair** is a row that is keyed and linked:
one account, one repo, one Environment. Call the function on a register that `validate_core` and
`validate_accounts_mode` accept; it judges nothing itself. The verdict runs those two only on a
register that holds an `environment` key; without one the rows are counted and nothing is judged.

### 14.4 The listed-Environment check

A job that names an Environment which does not exist makes GitHub create it with no rule. A subject
line for such an Environment would open the deployer to every branch again while every run stays
green. So a pair counts only when its Environment is listed, with a rule, for a repo in `enforce`.

One function decides it for every reader:
`repos_derive.environment_fact(env_reg, org, repo, env)`. `env_reg` is the register F9 reads; `org`
is the `org` of the register that holds the `deploys`. It returns exactly one of eight names. The
first row that applies wins:

| # | Outcome | When | F5 | Verdict V6 | F9 itself |
|---|---|---|---|---|---|
| 1 | `other-org` | `env_reg`'s `org` is not `org` | `environment-not-listed` | fails | not concerned: it acts on its own org |
| 2 | `repo-absent` | `env_reg` holds no repo of that name | `environment-not-listed` | fails | does not examine the repo |
| 3 | `not-listed` | the repo has no `environments` entry of that name (an entry that is only the name, as a plain string, counts as listed and falls to row 6) | `environment-not-listed` | fails | reports the live Environment, if any, as `unmanaged-environment` |
| 4 | `report` | the repo does not resolve to `enforce` in `env_reg` | `environment-not-listed` | fails | lists the actions and writes no rule |
| 5 | `tag-rule` | the entry carries `main_only: true` and its rule holds a tag, or a branch that is not the default one ([§14.5](#145-main_only)) | `environment-not-listed` | fails | its validator refuses the register: exit `1`, no plan |
| 6 | `no-rule` | `repos_env_plan.validate_repo` refuses that repo's `environments` list. This covers `branches: []`, an entry with no rule key, an entry that is a plain string, and two entries whose names differ only in letter case. Also, decided by the function itself: a `main_only` in that list that is not a boolean, or another entry of that repo that breaks `main_only` | `environment-not-listed` | fails | its validator refuses the register: exit `1`, no plan |
| 7 | `match-all` | a name under `branches` or `tags` is made only of `*`, `?` and `/` | `environment-not-listed` | fails | accepts it and writes the rule |
| 8 | `ok` | none of the above | plans the subject line | goes on to read the deployer's policy | writes the rule in `enforce` |

Examples, for the pair (`payments-api`, `stage`): the register F9 reads has `org: Other-Org` gives
`other-org`; it lists `payments-api` with `prod` only gives `not-listed`; it lists `stage` but
`payments-api` is in `report` gives `report`; `{name: stage, branches: []}` gives `no-rule`;
`{name: stage, branches: ['*']}` gives `match-all`; `{name: stage, branches: [main]}` in `enforce`
gives `ok`.

- **`tag-rule` is judged before `no-rule`, and from the entry itself.** For row 5 the function
  builds the `(pattern, type)` pairs from the entry's own `branches` and `tags`, in that order, and
  never from `validate_repo`'s return value. Reason: from this version F9's validator refuses a rule
  that breaks `main_only` and then returns nothing, so pairs taken from it would turn every such
  entry into `no-rule` on the day the validator changes.
- **A `main_only` that is not a boolean is `no-rule`**, for the entry that holds it and for every
  other Environment of that repo. The function decides this itself, and it also runs
  `main_only_breaks` over the other entries of the repo: an entry beside the wanted one that breaks
  the key gives `no-rule` for the wanted one. So its answers are the same before and after F9's
  validator learns the key.
- **`no-rule` looks at the whole list of that one repo**, as F9's validator does: a broken entry
  beside the wanted one means F9 wrote nothing for that repo. Another repo's mistake changes nothing.
- **The name `tag-rule` also covers a second branch** under `main_only`.
- **Every outcome but `ok` is handled the same way by F5**: no sign-in line is added, none is
  removed, the whole-repo line is never added again, and the plan holds one
  `environment-not-listed` entry that names the outcome
  ([F5](repos-wif-link.md#a-deployers-one-environment)). That entry fails the run, a `report_only`
  run included.
- **The verdict judges the register's entry for every pair**, a pair of the calling repo included.
  For such a pair it reads the live rule in addition.
- **The verdict's texts** are in [env-up](env-up.md#the-deployers-environment-check).
  `actions/env-up/register_facts.py` only wraps this function, so F5 and the verdict cannot disagree.
- **F9 does not call the function.** It runs its own validator on the register and compares the
  rule with GitHub. The last column says what it does in the same situation.

### 14.5 `main_only`

An Environment whose account can deploy to production, or read a production secret, allows the
default branch only. The project says which Environment that is, with one key on its entry:

```yaml
    environments:
      - {name: prod, branches: [main], main_only: true}
```

- **The key** is a boolean on the Environment's entry, in the register F9 reads. It is F9's key, not
  an accounts key, so it is accepted with and without the mode. Absent and `false` mean the same.
- **With it**, the rule may hold exactly one pattern: the repo's default branch, as a branch. Every
  tag pattern and every other branch pattern breaks it. The comparison is of the text, not of what a
  pattern matches: `mai*` is not `main`.
- **Without it**, a tag rule is allowed, counted and reported, and every run stays green. So a
  project that has not moved its release path is never red for it.

**One function, three readers.** `repos_derive.main_only_breaks(reg, repo, rule)` is pure. `reg` is
the register that holds the Environment's entry, `repo` that repo's entry, and `rule` a list of
`(pattern, type)` pairs with `type` `branch` or `tag`, the form `validate_repo` returns. It returns
the pairs the key does not allow, in the rule's order; an empty list means the rule keeps to
`main_only`. F9's validator, `environment_fact` (so F5, and the verdict through its wrapper) and the
verdict's judgement of a live rule all call it, and so does F9's `report_only` run for a live rule.
None of them holds a second copy of the rule.

**The signature of `validate_repo`, fixed for both builders.** Before this release it is
`validate_repo(repo, errors)`, with one caller. After it:

```python
def validate_repo(repo, errors, reg=None):
    """Return [(env_name, [(pattern, type), ...])] for a repo with `environments:`, or None."""
```

- `reg` is the register that holds `repo`. It is used for one thing, the default branch's name.
  `None` is read as a register with no `defaults`: the repo's own `default_branch`, else `main`.
- The return value and every existing error text are unchanged.
- **It is built in two changes.** The first one adds `environment_fact` (the register and derive
  files, with their tests). It also adds `reg=None` to this signature and changes nothing else in
  `scripts/repos_env_plan.py`, so the one present caller keeps working. From then on
  `environment_fact` calls `validate_repo(repo, errors, reg=env_reg)`.
- The second change is F9's: the function now judges `main_only`, and its own caller hands it
  `reg`. Neither change renames or reorders the parameters.

**The default branch's name is read in one place**, `repos_derive.default_branch(reg, repo)`. It is
`repos_plan.effective(reg, repo, "default_branch") or "main"`: the repo's `default_branch`, else
`defaults.default_branch`, else `main`. No reader asks GitHub for it. Example: with
`default_branch: trunk` on the repo, `branches: [trunk]` keeps to the key and `branches: [trunk, main]`
breaks it, because `main` is then just another branch. F3 reports a `default_branch` that differs
from GitHub's ([§6](#6-features-f1-f9-each-works-alone)).

| Reader | With `main_only: true` and a rule that breaks it | Without the key, a rule with a tag |
|---|---|---|
| F9's validator (`repos_env_plan.validate_repo`, with the signature above) | refuses the register: `error: <repo>: environment <name>: main_only allows only the default branch <default>: remove the <kind> rule <pattern>`, one line per pattern, `<kind>` `branch` or `tag` | accepts it |
| `environment_fact`, so F5 | `tag-rule`: `environment-not-listed`, the run fails, a `report_only` run included | `ok` |
| verdict V6 | fails, on the register's entry and, for a pair of the calling repo, on the live rule | counts the pair under T in its count line, exit `0` |

A `main_only` value that is not a boolean is refused by F9's validator:
`error: <repo>: environment <name>: main_only must be true or false`. That is the text of a direct
planner call. In F9's workflow, and in F1, the schema check runs first, and the schema types the key
as a boolean, so a person sees the schema's line instead, in F1's form
(`error: <repo>: repos.<i>.environments.<j>.main_only: 'yes' is not of type 'boolean'`).

Example: `{name: prod, branches: [main], tags: ['v*'], main_only: true}` under `payments-api` gives
`error: payments-api: environment prod: main_only allows only the default branch main: remove the tag rule v*`.

**When to set it.** After the service repo's release path has moved, in this order: the deploy
workflow runs from the default branch and takes the tag as an input; every job that signs in names
the Environment; the release account's whole-repo sign-in line is swapped for its Environment line;
and only then the tag pattern leaves the Environment's rule. Setting the key first stops releases.
Until then say it plainly to the team: with a tag rule, every writer who can push a tag can sign in.

### 14.6 The shared case table

One file drives the tests of all readers: `tests/fixtures-main-only/cases.json`.

```json
{"version": 1,
 "cases": [
   {"id": "main-and-tag",
    "default_branch": null,
    "entry": {"name": "prod", "branches": ["main"], "tags": ["v*"], "main_only": true},
    "live": null,
    "expect": {"f9": "refuse", "f9_live": null, "fact": "tag-rule", "v6": "fail", "tag_counted": false}}
 ]}
```

| Field | Meaning |
|---|---|
| `id` | unique in the file |
| `default_branch` | the repo's `default_branch` key, or `null` when the register sets none (the name is then `main`) |
| `entry` | the Environment's entry, as written under `environments` |
| `beside` | optional: further entries of the same repo, listed after `entry` |
| `live` | `null`, or the rule GitHub holds: a list of `{"name", "type"}` with `type` `branch` or `tag` |
| `expect.f9` | `accept` or `refuse`: F9's validator on a register with this entry |
| `expect.fact` | the outcome of `environment_fact` for a repo in `enforce`. F5's answer follows from it: `ok` = the subject line is planned and there is no `environment-not-listed`; anything else = one `environment-not-listed` with that outcome and no `add-wif-binding` |
| `expect.v6` | `pass` or `fail`: verdict V6 for a pair whose deployer already holds only its subject line. With `live: null` the pair is another repository and the register's entry decides. With a list it is the calling repo: the register's entry is judged first, then the live rule, which the stub answers with that list |
| `expect.tag_counted` | `true` when a passing V6 counts the pair under T |
| `expect.f9_live` | `null` when `live` is `null`. Else `pass` or `fail`: a `report_only` run of F9 on a repo whose live Environment holds that rule. `live-clean` is `pass`; `live-tag-under-clean-entry` is `fail`, as a widened rule that breaks `main_only`; `entry-tag-live-clean` is `fail`, because the register is refused before any read |

The cases, at least these:

| `id` | `default_branch` | `entry`, beside its name | `live` | F9 | fact | V6 | T |
|---|---|---|---|---|---|---|---|
| `main-alone` | none | `branches: [main]`, `main_only: true` | none | accept | `ok` | pass | no |
| `main-and-tag` | none | `branches: [main]`, `tags: ['v*']`, `main_only: true` | none | refuse | `tag-rule` | fail | no |
| `tag-alone` | none | `tags: ['v*']`, `main_only: true` | none | refuse | `tag-rule` | fail | no |
| `second-branch` | none | `branches: [main, 'release/*']`, `main_only: true` | none | refuse | `tag-rule` | fail | no |
| `default-not-main-alone` | `trunk` | `branches: [trunk]`, `main_only: true` | none | accept | `ok` | pass | no |
| `default-not-main-beside-main` | `trunk` | `branches: [trunk, main]`, `main_only: true` | none | refuse | `tag-rule` | fail | no |
| `tag-without-the-key` | none | `branches: [main]`, `tags: ['v*']` | none | accept | `ok` | pass | yes |
| `key-false-with-tag` | none | `branches: [main]`, `tags: ['v*']`, `main_only: false` | none | accept | `ok` | pass | yes |
| `key-with-empty-branches` | none | `branches: []`, `main_only: true` | none | refuse | `no-rule` | fail | no |
| `live-clean` | none | `branches: [main]`, `main_only: true` | `main` (branch) | accept | `ok` | pass | no |
| `live-tag-under-clean-entry` | none | `branches: [main]`, `main_only: true` | `main` (branch), `v*` (tag) | accept | `ok` | fail | no |
| `entry-tag-live-clean` | none | `branches: [main]`, `tags: ['v*']`, `main_only: true` | `main` (branch) | refuse | `tag-rule` | fail | no |
| `other-case-with-tag` | none | `branches: [main]`, `main_only: true`; beside it `Prod` with `tags: ['v*']` | none | refuse | `no-rule` | fail | no |
| `other-case-without-the-key` | none | `branches: [main]`; beside it `PROD` with `branches: ['*']` | none | refuse | `no-rule` | fail | no |

Rules for the tests:

- The file is written once, with the tests of `repos_plan` and `repos_derive`. The other test files
  read it and never edit it. A new case is added to the file, never to one reader's test.
- Four test files load it, each for its own column: `main_only_case_table_fact_column`
  (`tests/run_repos_derive_tests.py`), `main_only_case_table_f5_column`
  (`tests/run_repos_wif_plan_tests.py`), `main_only_case_table_validator_column`
  (`tests/run_repos_env_plan_tests.py`; it asserts `f9` and `f9_live`) and `main_only_case_table_v6_column`
  (`tests/run_env_up_tests.py`, the live rule included).
- **Each of them asserts how many cases it examined**, and that this number equals the number of
  cases in the file. A test that skips a case it cannot build fails. Example: with the 14 cases above,
  each of the four prints and asserts "14 of 14".
- No test holds an expected answer of its own for these cases. If a reader and the table disagree,
  the table or the code is wrong, and that is decided before the test is changed.

### 14.7 What each feature does

| Feature | What changes | Page |
|---|---|---|
| F1, F6, F7, F8 | they run rules E1 to E4 (and 2 and 20 for `writers`) and nothing else | [§14.2](#142-validator-rules) |
| F5 | for a pair it wants the one subject line instead of the whole-repo line; it removes a line only with the new input `prune`; its second check before a write gains the `deployers` map; a new input names the register F9 reads | [repos-wif-link](repos-wif-link.md#a-deployers-one-environment) |
| F9 | its validator knows `main_only`; the new input `report_only` reads the live rules, writes nothing, fails on a difference and compares `writers` with GitHub | [repos-environments](repos-environments.md#main_only), [its `report_only`](repos-environments.md#report_only) |
| env-up | it hands F5 the register F9 reads; the verdict examines every deployer pair and prints one count line | [env-up](env-up.md#the-deployers-environment-check) |
| `deploy-cloud-run` | it prints the token's subject before it signs in; the new input `require_environment_subject` makes another subject a failure | [deploy-cloud-run](deploy-cloud-run.md#the-sign-in-subject-is-printed-and-can-be-required) |

**F5 never removes a line by itself.** Setting the key adds the subject line and reports the
whole-repo line as a difference. The wide line goes only in a run that a person starts with
`prune: true`, in `enforce`, and only when the subject line was already live when that run read the
policy. So an add and a removal never share a run, and env-up, which never passes `prune`, never
removes one.

### 14.8 The weekly run

The weekly `report_only` run of F5 ([§12.8](#128-report_only-and-the-weekly-run)) is:

| Result | When |
|---|---|
| red | a `drift`, as before. For a pair that includes the whole-repo line and every other subject line of its own repo that waits for the prune |
| red | an `environment-not-listed`: a pair whose Environment is not `ok` |
| red, new for a register without the mode | an `unregistered-binding` on an account that is in the `deployers` map: nobody else looks at a paired deployer's policy |
| green | a register that sets no key, as before ([§14.11](#1411-a-register-that-sets-no-key) names the one exception) |

So the weekly run is red from the day the key is set until the prune has run. That is on purpose: it
shows a deployer that is still open. Not changed here: without the mode, an extra line on a deployer
that has **no** key is listed and warned about and does not fail the run, as before.

A project with two registers passes `environments_register_path` to the weekly F5 job, as it passes
`register_path`.

F9's `report_only` run is not part of the documented weekly caller. A project that wants the
Environment rules and `writers` read every week adds that job itself
([repos-environments](repos-environments.md#report_only)).

### 14.9 How a project moves

Each step is safe to run twice. The project's own session does them, in this order.

0. **Before the pin moves.** Search every register for an `environment` key under `defaults` or on a
   `deploys` entry: it gains a meaning. Read each linked deployer's policy for a subject line of its
   own repo: such a line is treated as a leftover ([§14.11](#1411-a-register-that-sets-no-key)). Then,
   in one change, move the `env-up` caller, the weekly caller and every direct caller of F5 to F9 to
   the same new version. Check: the verdict's count line shows O equal to the number of linked
   deployers, and nothing else changed.
1. **List the Environment** with `branches` under the service repo, in `enforce`, in the register F9
   reads. Run env-up. Check: a second run shows F9 `in-sync`. This comes before any job names the
   Environment: a job that names one which does not exist makes GitHub create it with no rule.
2. **Jobs.** Find every workflow that signs in as `<d>-deployer`: the deploy, and also the rollback,
   the promotion, a config update, and the project's own workflows. Every job of them names the
   Environment. Pull-request jobs drop the cloud sign-in: a dry run that needs a cloud identity runs
   on the default branch. Turn on `require_environment_subject` in the deploy call.
   - **Some shared workflows cannot run in a caller's Environment**, and a job that calls a
     reusable workflow cannot set one itself. Of the 29 workflows of this repo that sign in to
     Google (53 files examined), six have no job Environment. Five of them sign in without a key,
     as a deployer does: `rollback-service`, `promote-image`, `cloud-run-update`,
     `manage-config-secrets` and `deploy-gke-service`. The sixth, `deploy-cluster-keyed`, signs in
     with a stored key, which no sign-in line limits. The pages of the first two say so and name the
     way out: `deploy-cloud-run`, with `image` for a rollback.
   - **If a workflow that signs in as the deployer cannot run in the Environment**, move that use to
     one that can, or do not set the key for that service yet. After the prune such a workflow is
     refused at sign-in, and a rollback is the worst moment to find that out.
   - Check: a green run of each of them from the Environment, and a deploy log that shows
     `sign-in subject: repo:<org>/<repo>:environment:<env>`. **Another form: stop, and leave that
     service without the key.**
3. **Set the key** by a register PR and run env-up. If one service must stay out, set the key on
   each other entry and do not use `defaults.environment`: the default covers every service and no
   value opts one out. Check: one `add-wif-binding ...:environment:<env>` per deployer; from the next
   run only `drift{would: remove-wif-binding}`; the count line shows P equal to the number of pairs.
   The weekly run is red from here until step 5.
4. **The gate.** For each service repo, one green run from the Environment of **every** workflow
   found in step 2, not only the deploy. The deploy's printed subject is equal, character for
   character, to `deployers.<account>.subject` in F5's summary, after the `/subject/` part. Write
   down the runs of each repo. A green env-up run does not prove this.
5. **The prune.** First one F5 run without `prune`: read the lines it reports as
   `drift{would: remove-wif-binding}`. Those, and no others, will go. Then one direct F5 run on the
   default branch with `prune: true`, and with `environments_register_path` when the project has two
   registers. Do not start two such runs at once. Check: one `remove-wif-binding` per reported line;
   a second run is `in-sync` for the repo, which is the proof that nothing else is on the account;
   the count line of the next env-up shows L equal to the number of pairs.
   - **A pair that stays under A** holds a sign-in line that F5 does not take for this repo's:
     another repository's line, a line for the whole pool, or this repo's own line in another form
     (a subject with owner and repository ids). F5 lists it as `unregistered-binding` and never
     removes it, so the second run is not `in-sync` and the weekly run stays red.
   - **A person removes it, and first finds out who signs in with it.** No workflow of this repo
     does. Look in the first run of this step, before the prune: the line is listed there already.
     A line that another system's config wrote is removed in that config, or it comes back. A line
     made by hand is removed by hand, by whoever may change that account's policy, for example
     `gcloud iam service-accounts remove-iam-policy-binding <email> --role roles/iam.workloadIdentityUser --member '<member>'`.
   - **Warning.** This repo's own line in the id form may be the repo's only working sign-in. If
     the deploy of step 2 printed a subject in that form, the service must not have the key: go
     back, and leave that line alone.
6. **After.** The next deploy is green. A job outside the Environment is refused at sign-in. The
   weekly run is green.

**The way back.** Remove the key by a register PR, on the same version. F5 in `enforce` adds the
whole-repo line again. A second run with `prune: true` removes the subject line. The weekly run is
red between the two. Before step 5 nothing needs undoing: both lines are live, which is wider, not
broken.

**Locked out.** If a repo cannot sign in after the prune, the same two runs repair it. They sign in
as the admin identity from the root repo, not as the deployer.

**Never pin back while a key is set.** An older version ignores the key
([§2](#2-the-register--reposyaml)) and adds the whole-repo line again without a finding. Go back by
removing the key first.

**`main_only`** comes last and on its own time ([§14.5](#145-main_only)). No Environment needs it
before the release path has moved.

### 14.10 Limits

- **The token's subject form is not verified.** F5 writes `repo:<org>/<repo>:environment:<env>`.
  GitHub says repositories created after 2026-07-15 use a subject that holds owner and repository
  ids ([§13.6](#136-limits)). For such a repository the prune would lock the repo out. Step 4 is the
  proof, per repo. A repo with another form must not set the key.
- **No value opts one service out of `defaults.environment`.** A project in which one service
  cannot move sets the key per entry.
- **Only the deploy workflow prints the subject and can require it.** Every other workflow that
  signs in as the deployer must be found and run by the project (steps 2 and 4).
- **F5 touches only lines of the pair's own repo.** A sign-in line of another repository on the
  same account is reported and never removed, with or without `prune`.
- **Two prune runs at once are not guarded.** The F5 workflow has no concurrency group. Two runs
  started within seconds on different versions of the register (key set, key removed) could each
  remove the line the other wants. Start one, wait for it.
- **F5 cannot read GitHub.** It trusts the register for what is live. It judges the register's rule
  itself, so an entry with no rule or a rule open to every ref is refused in a direct run too. An
  Environment that is listed but missing, or wider than listed, is seen by F9: in `enforce` it is
  repaired the next time F9 runs, and a `report_only` run of F9 fails on it.
- **Google checks the repository and the Environment, GitHub the branch.** Whoever can push to a
  branch the rule allows can sign in. With a tag rule that is every writer who can push a tag, from
  any commit. `main_only` ends that for one Environment.
- **The default branch's name comes from the register**, not from GitHub
  ([§14.5](#145-main_only)).
- **For a pair of another repository the verdict reads the register, not GitHub.** It does not see a
  tag rule that a person adds by hand later. F9 in `enforce` removes such a rule the next time it
  runs.
- **"Limited" in the verdict's count line speaks of this pool and the sign-in role.** A line of
  another pool, or another role on the account, is not part of it. F5 reports those as
  `unregistered-binding`, and the repo is `in-sync` only without them.
- **Nobody checks an Environment that no pair uses, unless the project schedules it.** F5 and the
  verdict look at an Environment only through a deployer pair or a test sign-in pair. A `main_only`
  Environment that only another account uses, for example a release account that the access side
  links, is read by F9 alone: at an env-up run, or in a `report_only` run. No scheduled run reads it
  unless the project schedules that workflow with `report_only` itself.
- **The verdict's identity reads the deployer's policy.** It is the identity F5 already reads that
  policy with. That the read is allowed is taken from that, not measured on its own.
- **No second writer.** Outside the mode the access side names a deployer only in a `deployed_by`
  line on `<d>-run` and writes nothing on the deployer's own policy. What it does with a config that
  later declares `<d>-deployer` itself is not verified.

### 14.11 A register that sets no key

Nothing changes, in either layout, for a register that sets no key **and** whose linked deployers
hold no subject line of their own repo:

- F5's plan is the same, byte for byte, and so is `owned.json`: `{}` without the mode, today's
  `links` in it. No `deployers` key appears.
- No line is removed, with or without `prune`.
- Without the mode F5 refuses no policy for an IAM condition, as before.
- The weekly run fails and passes as before, and prints the same numbers.
- F9's validator accepts every register it accepted, with one exception: it now refuses two
  Environments of one repo whose names differ only in letter case (`prod` and `Prod`). To GitHub they
  are one Environment, so F9 removed the rule of the one while writing that of the other. Its `report_only` input is off by default, and
  env-up does not pass it.
- The verdict exits as before and writes no annotation. Its log and its summary gain one line, the
  count line, in which every linked deployer is "open".
- `deploy-cloud-run` gains one log line, `sign-in subject: ...`. `require_environment_subject` is
  off by default.

**The one exception.** A linked deployer with no key whose live policy already holds a subject line
of its own repo (`.../subject/repo:<org>/<repo>:...`), for example one that a person added by hand.
Before this version F5 reported that line as `unregistered-binding`, which does not fail the weekly
run without the mode. From this version F5 reads it as the leftover of a removed key
([the way back](#149-how-a-project-moves)): the account is in the `deployers` map, the line is
`drift{would: remove-wif-binding}`, the weekly run is red, and a policy of that account with an IAM
condition stops F5. The line is still removed only by a run with `prune: true`. Step 0 says to look
for such a line before the pin moves. A sign-in line of **another** repository changes nothing: it
stays `unregistered-binding`.

### 14.12 Tests, by unit

Written before the code, each failing first. Names are the contract.

**`tests/run_repos_plan_tests.py`, `tests/run_repos_derive_tests.py`**

- `environment_key_accepted_outside_the_mode`
- `other_new_keys_still_refused_outside_the_mode`: names each key, `writers` included
- `environment_rules_run_before_the_early_return`: a bad name fails F1 and F5 without the mode
- `environment_pattern_rule`, `two_entries_one_service_different_environment_refused`: E1 and E2, each
  in both layouts
- `key_on_one_entry_beats_the_default_for_the_whole_service`: one row per service (it replaces the
  earlier working name `entry_environment_wins_over_default`)
- `deployer_subject_over_127_bytes_refused`: passes at 127, fails at 128
- `deployer_pairs_derived_outside_the_mode`: rows exist while `derive()` is `[]`
- `environment_fact_states`: outcomes 1 to 4 and 6 to 8, with `branches: []`, no rule key and a
  string entry
- `environment_fact_reports_a_tag_rule_on_a_main_only_entry`: outcome 5
- `main_only_case_table_fact_column`

**`tests/run_repos_wif_plan_tests.py`**

- `deployer_subject_member_planned`, `deployer_subject_member_planned_outside_the_mode`
- `whole_repo_line_kept_without_prune`, `whole_repo_line_removed_with_prune`
- `apply_refuses_removal_of_a_line_from_another_pool`
- `apply_refuses_an_own_prefix_that_is_not_the_repos`: a map whose `own_prefix` is the bare pool
  prefix, ends in `<org>/`, or names another repo than the map's `repo` is refused, nothing applied
- `apply_fails_when_the_wanted_line_is_gone_after_the_last_removal`: the read after the last
  removal shows no wanted line, or fails: the step's text, exit `1`
- `prune_never_removes_a_line_of_another_repo`: a subject line and a whole-repo line of another repo
  on a paired account stay `unregistered-binding` with `prune: true`, the apply step refuses a plan
  that removes one, and such a line on an account with no key does not put it into the map
- `subject_line_not_planned_for_an_unlisted_environment`, `prune_plans_nothing_for_an_unlisted_environment`
- `owned_check_covers_deployers_outside_the_mode`: `deployers` present, `links` absent
- `no_environment_key_same_plan_as_today`: plan and `owned.json` byte-identical, on fixtures whose
  deployers hold no subject line of their own repo; another repo's subject line stays
  `unregistered-binding` and is never removed
- `prune_waits_for_a_live_subject_line`: no add and removal in one plan
- `environment_changed`, `key_removed_subject_line_pruned`
- `apply_refuses_a_whole_repo_add_on_a_paired_deployer`, `apply_refuses_removal_when_prune_input_is_false`,
  `apply_refuses_deployer_removal_without_owned_deployers`
- `direct_run_refuses_an_environment_with_no_rule`
- `report_only_fails_on_environment_not_listed`, `report_only_fails_on_an_extra_line_of_a_paired_deployer`:
  both without the mode
- `conditional_policy_refused_on_a_paired_deployer_outside_the_mode`
- `f5_fails_on_a_tag_rule_of_a_main_only_environment`: in normal and `report_only` runs
- `main_only_case_table_f5_column`
- F5's step tests also live in `tests/run_repos_mode_step_tests.py` (the fetch, plan and last
  steps) and `tests/run_repos_apply_step_tests.py` (the apply step). Both belong to the sign-in
  feature's change, with the file above. The first runs the last step with no `owned.json`: a missing
  file counts as no map. New there: a refused or partial second read before a removal removes
  nothing, and a broken `environments_register_path` gives its text and no plan

**`tests/run_repos_env_plan_tests.py`**

- `main_only_refuses_tags_and_every_branch_but_the_default`
- `main_only_key_accepted_outside_the_mode`
- `main_only_case_table_validator_column`: the columns `f9` and `f9_live`
- `f9_report_only_writes_nothing_and_fails_on_a_widened_rule`: an `enforce` register, a live tag rule
  that is not listed: no write call in the log, no write token, exit `1`, `widened: true`, both summary
  lines. In sync: exit `0`. A narrower rule: exit `1` with W at 0
- `f9_report_only_reports_an_unlisted_writer`: against a fake API, one extra person, one extra team,
  one missing person and one missing team; a member of a listed team and a read-only collaborator
  give no finding
- `f9_report_only_fails_on_a_refused_writers_read`: a 403 or a 404 on either read, and a failing
  second page: the "could not be read" text, exit `1`, no plan, and no "0 unlisted" line anywhere
- `f9_report_only_compares_nothing_without_a_writers_key`: no call to either endpoint, the "nothing
  was compared" line, exit `0` when the rules are in sync
- `writers_item_form` (in `tests/run_repos_plan_tests.py`): rule 20, a login, a team, a team of
  another org, a repeat by letter case, an empty list

**`tests/run_env_up_tests.py`**

- `v6_covers_every_deployer_pair`, `v6_deployer_pairs_examined_outside_the_mode`
- `v6_deployer_environment_not_listed_fails`, `v6_deployer_environment_without_a_rule_fails`,
  `v6_deployer_repo_in_report_mode_fails`
- `v6_open_deployer_is_counted_not_failed`: exit `0`, no annotation
- `v6_whole_repo_line_live_counts_as_waiting`: not "limited"
- `v6_key_without_a_link_is_counted`
- `v6_another_sign_in_line_has_its_own_count`: a line of another repo in this pool counts under A,
  never under P or L; D is the sum of its parts; the count line is in the job summary too
- `v6_tag_rule_counted_not_failed`, `v6_tag_rule_fails_when_main_only`
- `main_only_case_table_v6_column`

**The step tests of `deploy-cloud-run.yml`**

- `subject_line_printed_claim_only`
- `require_environment_subject_fails_on_another_form`

## 15. Cloud Run Jobs (`cloud_run_job`)

> **Added in v8.9.0** (not released yet). Only in the mode of
> [§12](#12-the-opt-in-mode-accounts-project-owned).
> Nothing here has been run against a real project.

A project often has a Cloud Run Job that something else must start, for example a Cloud Scheduler job
that runs `nightly-sweep` every night. This kind gives that start an account of its own,
`nightly-sweep-invoker`. It can start this one Job and nothing else. The register also says who may
attach the account to a Scheduler job or a task.

The project's own deploy creates the Job. Nothing here creates it.

### 15.1 The keys

```yaml
deploys:
  - cloud_run: payments-api
    region: europe-west1
  - cloud_run_job: nightly-sweep          # the project's own deploy creates the Job; F7 never does
    region: europe-west1
    runs_as: payments-api                 # a cloud_run name of this register: the Job must run as payments-api-run
    starter:                              # optional; derives the account nightly-sweep-invoker
      overrides: true                     # optional; only `true`; absent = plain start
      attached_by: [shared-releaser, payments-api-run]   # required in `starter`: who may attach the starter to a Scheduler job or a task
```

An entry with `cloud_run_job` has neither `cloud_run` nor `gke`.

| Name | Type | Default | Rule |
|---|---|---|---|
| `cloud_run_job` | string, a Cloud Run name (the schema's `serviceName`) | none; required for the kind | one entry per Job in the whole register |
| `region` | string (`regionName`) | none; required | |
| `runs_as` | string, a `cloud_run` name of this register | none; required | the live Job must run as `<runs_as>-run` |
| `starter` | mapping, keys `attached_by` and `overrides` only | absent = no starter, nothing is written for the Job | |
| `starter.attached_by` | non-empty list of unique short account names | none; required inside `starter` | never `repo-admin`, never a name ending `-deployer`, `-tester` or `-invoker`; a name ending `-run` must be in `service_accounts` |
| `starter.overrides` | the constant `true` | absent | `true` gives `roles/run.jobsExecutorWithOverrides`, absent gives `roles/run.jobsExecutor` |

### 15.2 What is made

`<job>` is the entry's `cloud_run_job` name.

| Part | Value | Writer | Read back by |
|---|---|---|---|
| account | `<job>-invoker`, 6 to 30 characters, description `[project-owned] Starter account of Cloud Run job <job> (standard kind starter; derived by the register, do not edit)` | F6 | F6 |
| act-as lines | on the policy of `<job>-invoker`: `roles/iam.serviceAccountUser` for each `attached_by` account | F7 | F7; any other line is `unregistered-binding` |
| Job line | on the Job: one executor role for `<job>-invoker` | F7 | F7; any other line is `unregistered-binding` |

F7 writes nothing else and never removes a line. The starter is not written under
`service_accounts:`. It has no GitHub sign-in and no project role. `repo-admin` gets no line on it.

**Mode.** As for a [test sign-in account](#13-test-sign-in-accounts-test_signin), the starter is
planned in the mode of the repo whose `deploys` holds the entry.

### 15.3 Validator rules

The rules are checked in this order after rule 20 of [§14.2](#142-validator-rules). J1 is checked
with rule 2. `<i>` is the entry's index, `<v>` is the value as JSON. The error is
`error: <repo>: ` then this text, and the exit code is `1`.

| Rule | When | Text after `error: <repo>: ` |
|---|---|---|
| J1 | mode off and an entry has `cloud_run_job` | `deploys[<i>].cloud_run_job needs defaults.accounts: project-owned` |
| J2 | `cloud_run_job` is not a string that `SERVICE_RE` fullmatches (a trailing newline included) | `deploys[<i>].cloud_run_job must be a Cloud Run job name` |
| J3 | a second entry, anywhere in the register, names the same Job | `cloud_run_job <job> is also declared by <first repo>: a Job belongs to exactly one entry` (reported on the second repo) |
| J4 | `runs_as` is not the `cloud_run` name of an entry of this register | `deploys[<i>].runs_as holds <v>: want the cloud_run name of a service in this register (the Job runs as its <name>-run account)` |
| J5 | `starter` is not a mapping, or holds a key other than `attached_by` and `overrides` | `deploys[<i>].starter holds <v>: want {attached_by: [...]} and optionally overrides: true` |
| J6 | `starter.overrides` is present and not `true` | `deploys[<i>].starter.overrides must be true (a plain start omits the key)` |
| J7 | `starter.attached_by` is not a list of unique short account names | `deploys[<i>].starter.attached_by holds <v>: want a non-empty list of unique short service account names` |
| J8 | an `attached_by` name is `repo-admin` or ends `-deployer`, `-tester` or `-invoker` | `deploys[<i>].starter.attached_by holds <name>: name a <d>-run account of this register or a shared account the access-provisioning side declares` |
| J8 | an `attached_by` name ends `-run` and is not in `service_accounts` | `deploys[<i>].starter.attached_by holds <name>, which is not in service_accounts` |
| J9 | `starter` is present and `<job>-invoker` is shorter than 6 or longer than 30 characters | `deploys[<i>].cloud_run_job <job>: the starter account <job>-invoker is <n> chars, must be 6-30` |
| J9 | an entry with `cloud_run` holds `runs_as` or `starter` | `deploys[<i>].<key> belongs to a cloud_run_job entry` |
| J10 | a `cloud_run_job` entry holds `env_secret`, `public`, `image_repository` or `runtime_service_account` | `deploys[<i>].<key> belongs to a cloud_run entry` (the account keys and `test_signin` are rule 3, `environment` is E4) |
| J11 | a `cloud_run_job` entry holds `gke` | `deploys[<i>].gke belongs to a gke entry` |
| J12 | a `cloud_run_job` entry has no `region`, or one that is not a string | `deploys[<i>].cloud_run_job <job> needs region` |
| J12 | its `region` does not look like `europe-west1` | `deploys[<i>].region must look like europe-west1` |

The schema also refuses every other key on a `cloud_run_job` entry, so a misspelt `starter` is
not silently ignored.

Rule 8 of [§12.2](#122-keys-and-validator-rules) refuses a `<job>-invoker` listed under
`service_accounts`.

### 15.4 Live state and plan shapes

F7's live state gains one key, and each starter in `service_accounts`:

```json
{"cloud_run_jobs": {"nightly-sweep": {"service_account": "payments-api-run@example-proj.iam.gserviceaccount.com", "iam": []}},
 "service_accounts": {"nightly-sweep-invoker": {"exists": true,
   "description": "[project-owned] Starter account of Cloud Run job nightly-sweep (standard kind starter; derived by the register, do not edit)",
   "iam": []}}}
```

`service_account` is the email the Job runs as. A Job whose key is absent does not exist.

F7's plan for a live Job with `overrides: true` and nothing written yet:

```json
{"action": "add-resource-binding", "details": {"resource_type": "iam.serviceAccount",
  "resource": "nightly-sweep-invoker@example-proj.iam.gserviceaccount.com",
  "role": "roles/iam.serviceAccountUser", "member": "serviceAccount:shared-releaser@example-proj.iam.gserviceaccount.com"}}
{"action": "add-resource-binding", "details": {"resource_type": "run.job", "resource": "nightly-sweep",
  "region": "europe-west1", "role": "roles/run.jobsExecutorWithOverrides",
  "member": "serviceAccount:nightly-sweep-invoker@example-proj.iam.gserviceaccount.com"}}
```

The act-as lines go first, with the other act-as lines.

| Entry | When | `details` |
|---|---|---|
| `job-missing` | the Job does not exist yet; in both modes; exit `0`; not a finding | `{"job", "region", "reason"}`; the reason is `the Job does not exist yet: the project's own deploy creates it; run repos-deploy-scope again afterwards` |
| `unregistered-binding` | every other line on the Job or on the starter; never removed; a failure in a `report_only` run | `{"resource_type": "run.job", "resource", "region", "role", "member"}`, or `resource_type: "iam.serviceAccount"` without `region` |

In `report` mode, and with `report_only`, each missing line is a `drift`.

The second check before writing (`owned.json`) gains:

```json
{"act_as": {"nightly-sweep-invoker": {"marked": true, "members": [
   "serviceAccount:shared-releaser@example-proj.iam.gserviceaccount.com",
   "serviceAccount:payments-api-run@example-proj.iam.gserviceaccount.com"]}},
 "jobs": {"nightly-sweep": {"role": "roles/run.jobsExecutorWithOverrides",
   "member": "serviceAccount:nightly-sweep-invoker@example-proj.iam.gserviceaccount.com", "region": "europe-west1"}}}
```

`cloud_run_jobs` and `jobs` are written only when the register has a `cloud_run_job` entry. So
for every other register both files hold what they held before.

### 15.5 What each feature does

| Feature | What it does with a `cloud_run_job` entry |
|---|---|
| F1 | validates it ([§15.3](#153-validator-rules)) |
| F5 | nothing |
| F6 | creates and marks `<job>-invoker`, only when the entry has `starter` ([F6](repos-service-accounts.md#starter-accounts-of-cloud-run-jobs)) |
| F7 | writes and checks the act-as lines and the Job line ([F7](repos-deploy-scope.md#cloud-run-jobs)) |
| F8 | nothing |
| F9 | nothing |
| env-up | the verdict does not check a starter or a Job line ([env-up](env-up.md#the-verdict)) |

**The first run.** The Job is usually not there yet, because the project's first deploy creates it.
F7 then plans the act-as lines and one `job-missing`, and the run prints
`::notice::Cloud Run job <job> does not exist yet; its starter line is written by the next run after the first deploy`.
Run `repos-deploy-scope` again after that deploy. The weekly `report_only` runs of F6 and F7
([§12.8](#128-report_only-and-the-weekly-run)) are the check afterwards.

**A first nightly job, step by step.** The example is the Job `nightly-sweep` of
[§15.1](#151-the-keys). The register can give none of the project-level rights named below; the
access-provisioning side gives them.

1. Add the `cloud_run_job` entry with its `starter` to the register, and merge it.
2. Run the account step, `repos-service-accounts`. It creates `nightly-sweep-invoker`.
3. Run the scope step, `repos-deploy-scope`. `repo-admin` first needs the three `run.jobs`
   permissions of [§15.7](#157-limits). The step writes who may attach the starter and reports that
   the Job was not found in its region. Run these two in this order: the scope step fails without the
   starter.
4. Create the Job with the project's first deploy, running as `payments-api-run` in the entry's
   region. The account that does this needs the right to create Cloud Run Jobs in the project
   (`run.jobs.create`, which `roles/run.developer` on the project holds), and must be allowed to act
   as `payments-api-run`. `repo-admin`, `payments-api-deployer` and each `also_deployed_by` account
   of `payments-api` may act as it. F7's line for a deployer is on one service, so it does not let
   that deployer create a Job: use an account that the access-provisioning side gave the right.
5. Run `repos-deploy-scope` again. It writes the line on the Job that lets the starter start it.
6. Create the Cloud Scheduler job as one of the `attached_by` accounts, because creating it means
   attaching the starter. That account also needs the right to create Scheduler jobs
   (`cloudscheduler.jobs.create`), and the Cloud Scheduler API must be on.

   ```bash
   gcloud scheduler jobs create http nightly-sweep --location=europe-west1 --schedule='0 2 * * *' \
     --project=example-proj --http-method=POST \
     --uri=https://run.googleapis.com/v2/projects/example-proj/locations/europe-west1/jobs/nightly-sweep:run \
     --oauth-service-account-email=nightly-sweep-invoker@example-proj.iam.gserviceaccount.com
   ```

   `02:00` is UTC unless `--time-zone` is set.

7. Check that it really runs. Start it once with
   `gcloud scheduler jobs run nightly-sweep --location=europe-west1 --project=example-proj`. Then
   `gcloud scheduler jobs describe nightly-sweep --location=europe-west1 --project=example-proj` must show a
   `lastAttemptTime` and no error code under `status`, and
   `gcloud run jobs executions list --job=nightly-sweep --region=europe-west1 --project=example-proj`
   must hold one more
   execution than before. Count the executions again after the first scheduled time. A green
   workflow run does not show that the Job runs.

### 15.6 Taking a starter out

There is no `retire` for a starter and no verb that removes a line. Take `starter` out of the
entry. F6 then reports the account as `unregistered-account`, and F7 reports its lines as
`unregistered-binding`. A person removes the lines and the account.

### 15.7 Limits

- Cloud Tasks queues are not built.
- Nothing removes a line.
- The Job is never created here.
- The project's `repo-admin` role must hold `run.jobs.get`, `run.jobs.getIamPolicy` and
  `run.jobs.setIamPolicy`. Without them the fetch step fails with gcloud's denial.
- Only a register in the mode can use the kind.

### 15.8 Tests, by unit

Written before the code, each failing first. Names are the contract.

**`tests/run_repos_plan_tests.py`**

- `schema-job-entry-accepted`, `schema-job-and-service-in-one-entry-refused`,
  `schema-starter-unknown-key-refused`, `schema-starter-without-attached-by-refused`
- `job-J1` to `job-J12_region_shape`, one per rule row; `job-entry-service-keys-refused`,
  `job-entry-misspelt-key-refused`, `rule18-starter-is-no-deploy-account`,
  `rule18-starter-is-no-caller`, `rule18-shared-invoker-name-passes`; `job-valid-register-passes`,
  `job-rules-reported-in-order`, `rule8-listed-starter-refused`, `owned-names-hold-the-starter`

**`tests/run_repos_derive_tests.py`**

- `starters-empty-outside-the-mode`, `starters-one-per-entry-with-starter`,
  `starter-description-is-the-fixture's`, `derive-unchanged-by-job-entries`

**`tests/run_repos_sa_plan_tests.py`**

- `starter-created-marked`, `starter-report-is-drift`, `starter-live-marked-in-sync`,
  `starter-live-unmarked-refused`, `starter-key-removed-reports-unregistered-account`
- `handover-fixture-checksum`, `handover-fixture-<id>-in-sync`,
  `handover-fixture-derived-starter-in-sync`, `handover-fixture-241-bytes-refused`,
  `handover-fixture-withdrawn-deployer-in-sync`
- `marked-deployer-outside-the-mode-refused`, `unmarked-deployer-outside-the-mode-unchanged`

**`tests/run_repos_deploy_plan_tests.py`**

- `job-both-lines-planned`, `job-plain-start-role`, `job-in-sync`, `job-missing`,
  `job-report-mode-is-drift`
- `job-extra-line-on-job`, `job-extra-line-on-starter`, `job-other-executor-role-is-extra`,
  `job-without-starter-reports-every-line`
- `job-runs-as-another-account-refused`, `job-starter-missing-refused`,
  `job-starter-unmarked-refused`, `job-attached-outside-account-missing-refused`
- `job-owned-state`, `job-other-planners-ignore-the-entry`, `no-job-entry-no-change`

**`tests/run_repos_mode_deploy_tests.py`**

- `job-fetch-reads-describe-and-policy`, `job-fetch-reads-attached-accounts`,
  `job-fetch-missing-job`, `job-fetch-describe-denied-fails`, `job-fetch-condition-stops`
- `job-apply-writes-both-lines-in-order`, `job-apply-refuses-a-line-the-register-does-not-ask-for`,
  `job-apply-refuses-a-role-outside-the-allow-list`
- `job-report-only-fails-on-an-extra-line`, `job-report-only-passes-when-the-job-is-missing`,
  `no-job-entry-no-new-call`
