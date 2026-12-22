# repos-secrets

Feature **F8** of [repos as code](repos-register.md): each Cloud Run service the register lists
with `env_secret: true` gets exactly one Secret Manager secret, `<service>-env`, whose **whole IAM
policy has one writer: this workflow** (owner ruling 24, extending the one-writer rule for
service-account policies to secrets). Reusable workflow `repos-secrets.yml`; the decisions live in
`scripts/repos_secrets_plan.py`, the workflow only fetches live state and applies the plan. The
register, the live-state JSON and the action list are defined in
[repos-register.md](repos-register.md) (sections 6, 7 and 8).

## The rule

- **A secret named `<service>-env`, for a `cloud_run: <service>` the register lists, belongs to the
  project.** Only F8 creates it and writes its policy. The name is derived like `<service>-deployer`
  and `<service>-run`, never chosen: a repo that deploys `api` can never name `web-env`.
- **The policy is two principals** (the project writes both lines), or three for a service with
  [`test_signin`](#test-sign-in-accounts) (added in v8.5.0):

  | Principal | Roles | Why |
  |---|---|---|
  | `<service>-run` (the runtime SA) | `roles/secretmanager.secretAccessor` | the running service reads the secret |
  | `<service>-deployer` (the repo's own deployer) | `roles/secretmanager.secretAccessor`, `roles/secretmanager.secretVersionManager`, `roles/secretmanager.viewer` | the value sync (`sync-bundle-key`) reads the blob, adds a version, disables old ones, and `describe`s the secret |

  The deployer's three roles are Google's predefined roles, which include `versions.destroy`: the
  syncing identity MAY destroy versions, but the sync only disables (see
  [sync-bundle-key](sync-bundle-key.md)); destruction is the opt-in job of `cleanup-secret-versions`
  (`enable_destroy`, gated by a quarantine). There is no custom no-destroy role.
- **Values are never touched here.** F8 holds no `secretmanager.versions.*` permission: it cannot
  add, read, disable, enable or destroy a version. Values come only from the owning repo's
  workflow ([sync-bundle-key](sync-bundle-key.md)), never by hand.

## What it does, per `deploys:` entry with `env_secret: true`

| State found | Action |
|---|---|
| deployer SA `<service>-deployer` missing | **error**, exit `1`, nothing planned for any repo: run F6 first |
| runtime SA `<service>-run` missing | `needs-jgd` for that service, nothing else planned for it (the access-provisioning side declares `<service>-run`) |
| secret `<service>-env` missing | `create-secret` (empty, no version; replication from the `replication` input; labels `managed-by=repos-secrets` and `deployable=<service>`) |
| secret present, a wanted line missing | **adopt**: `adopt` is reported first, the secret is never recreated and its versions are never read |
| a wanted (role, member) line missing | `add-secret-binding` |
| a (role, member) line that is not wanted | `drift{would: "remove-secret-binding"}`; written as `remove-secret-binding` only in `enforce` AND with `prune: true` |
| everything as wanted | `in-sync` |

`env_secret` must be the boolean `true`; any other value, including a string such as `web-env`, is an
error (the name is derived, never chosen).

## In the mode `accounts: project-owned`

> Added in v8.2.0. Without the key everything on this page holds, unchanged. The mode:
> [repos-register.md §12](repos-register.md#12-the-opt-in-mode-accounts-project-owned).

F8 stays the one writer of the secret's policy, with the same two principals (and the test sign-in
account where [`test_signin`](#test-sign-in-accounts) is set), the same roles and the same `prune`
rule. Three things change:

1. **F8's report is the only check on who reads `<service>-env`.** The access side derives the
   expected readers from its own config. In the mode that config names no service, so its secret audit
   prints "skipped, project-owned" and examines nothing. What F8 already does therefore matters more:
   every (role, member) line that is not wanted is `drift{would: "remove-secret-binding"}` and a run
   warning, in `report` and `enforce`. (With `prune: true` in `enforce` it is removed instead, as
   today.) The exit code stays `0` in a normal run. So that "none" can be told from "not looked at",
   the summary adds one line in the mode: `Examined **N** secret(s); **M** extra policy line(s).` N
   counts the secrets that exist. M counts the extra lines found, including those this run removes.
   The weekly [`report_only`](repos-register.md#128-report_only-and-the-weekly-run) run looks again
   and fails on an extra line. One limit stays: F8 sees lines on the secret itself, not a role held on
   the whole project.
   A policy answer without an `etag` (`{}`) or an empty answer is a failed read: exit `1`, nothing planned
   ([repos-register.md §12.4](repos-register.md#124-live-state-and-plan-shapes-in-the-mode)). `{"etag":"ACAB"}` is "no lines".
2. **A missing `<service>-run` is an error, not `needs-jgd`.** The project makes that account in the
   mode, so asking the access side would be wrong advice. Exit `1`, nothing planned for any repo, like
   a missing deployer: `error: <repo>: service account <service>-run does not exist: run F6
   (repos-service-accounts) first`.
3. **It waits for a new account.** F8 reads the account list instead of one `describe` per account.
   "Account not found" (W1) in that list, and "member not known yet" (W2) when it adds a policy line,
   are tried 22 times, 20 seconds apart (7 minutes). Then the job fails with the propagation message
   ([§12.5](repos-register.md#125-waiting-for-a-new-account-or-grant-propagation)). A `report_only`
   run does not wait and gives the error of item 2.

4. **It refuses an account that is not marked.** `<service>-run` and `<service>-deployer` must carry
   the `[project-owned]` marker, as in F5 and F7. F8 is a workflow of its own: a person may start it
   without F6, F5 and F7 before it, and in the weekly run the four jobs are independent. Exit `1`,
   nothing planned for any repo, nothing written: `error: <repo>: <account> is not marked
   [project-owned]: F8 writes no policy for an account that F6 did not create`. The fetch step passes
   the description of each account to the planner for this (the account list holds it already). A
   `report_only` run gives the same error.

Known limit, in every layout: `prune` cannot remove the line of a deleted account
(`deleted:serviceAccount:...`). The apply step's member check refuses that form and applies nothing, so
a person removes such a line.

## Test sign-in accounts

> Added in v8.5.0 (not released yet), only in the mode. The kind, its key and its rules:
> [repos-register.md §13](repos-register.md#13-test-sign-in-accounts-test_signin).

An entry with `test_signin` (it needs `env_secret: true`) adds a third wanted principal to
`<service>-env`: `<service>-tester`, with `roles/secretmanager.secretAccessor` and no other role.
It can read the whole value.

| State | What F8 does |
|---|---|
| live, line missing | `add-secret-binding` |
| live, line present | `in-sync` |
| `retire: true`, line present | `remove-secret-binding`, without `prune` (in `report`, `drift{would: remove-secret-binding}`) |
| `retire: true`, account already deleted | `in-sync`, adds no line |
| key removed, line present | `drift{would: remove-secret-binding}`; removed only with `prune: true` |
| `repo` or `environment` changed | no change: the reader line names the account |

Delete a retired account only after a run has removed its line: `prune` cannot remove the line of a
deleted account (see the known limit above).

**The second check before writing.** The Plan step writes, from the register and not from the plan,
which services have a live or a retired tester. The apply step then holds three rules:

- `add-secret-binding` accepts `<service>-tester` with `secretAccessor` only. Anything else stops
  with `refusing <n> binding(s) outside the three-principal policy`.
- `remove-secret-binding` without `prune` is accepted for a retired tester's line.
- A live tester's line is one the policy is meant to hold and cannot be removed. A retired one can.

## The NEVER list

F8 never, in any mode:

1. deletes a secret;
2. adds, reads (accesses), enables, disables or destroys a secret version;
3. touches a secret that is not `<service>-env` for a `cloud_run: <service>` in the register;
4. binds a role other than the four above, or any role to a principal other than those above (a
   test sign-in account gets `secretAccessor` only);
5. grants a project-level role (every binding is on one secret);
6. removes a binding unless the run is `enforce` AND `prune: true`. One exception (added in
   v8.5.0): the line of a [retired test sign-in account](#test-sign-in-accounts) is removed in
   `enforce` without `prune`.

The planner's action vocabulary has no verb for 1 and 2 (`create-secret`, `add-secret-binding` and
`remove-secret-binding` are the only writes). The apply step re-checks the **whole plan** before its
first write: allowed verbs only, every secret name ends in `-env`, every role is one of the four, every
member is a `serviceAccount:` of the form `<service>-run` / `<service>-deployer` (or a
[`<service>-tester`](#test-sign-in-accounts)) in the project, and
`remove-secret-binding` is refused unless `prune` is true (or the line is a retired tester's), and
never removes a line the policy is meant to hold. One bad action means nothing is applied. The names are matched with `\A..\z` anchors (jq's `$`
matches before a trailing newline). The live-state fetch refuses (error, nothing written) a `<service>-env`
policy that carries an IAM condition: conditional bindings are not modelled.

## Modes

The mode is the repo's `mode`, else `defaults.mode`, else `report`. In `report` the planner emits
only `drift`, `adopt`, `needs-jgd` and `in-sync` and writes nothing, so the report proves the plan
(ruling 4). In `enforce` the writes run in plan order and the first failure stops the job. `prune`
(workflow input, default `false`) follows the fleet's no-prune-by-default convention: without it, extra
members are only reported. A retired test sign-in account is the one exception.

## Inputs

| Input | Required | Default | Meaning |
|---|---|---|---|
| `workload_identity_provider` | yes | | WIF provider used to authenticate |
| `service_account` | yes | | the repo-admin SA email (needs `secretmanager.secrets.create/get/getIamPolicy/setIamPolicy`) |
| `project_id` | yes | | GCP project of the secrets and service accounts |
| `register_path` | no | `repos.yaml` | register file in the caller repo |
| `prune` | no | `false` | remove policy lines F8 would not write (enforce only) |
| `replication` | no | `automatic` | `automatic`, or a region (user-managed replication in that region) for a newly created secret |
| `report_only` | no | `false` | added in v8.2.0: boolean; `true` reports only, ignores `prune`, and fails on a finding ([§12.8](repos-register.md#128-report_only-and-the-weekly-run)) |
| `environment` | no | `repo-admin` | GitHub environment holding the approval gate |

## What it reads

Only resource-level read calls: `gcloud secrets describe` and `get-iam-policy` on each
`<service>-env`, and `gcloud iam service-accounts describe` on `<service>-deployer` and
`<service>-run` (in the mode `accounts: project-owned`, `gcloud iam service-accounts list` once
instead). No version is listed or accessed, no project-level IAM is read.

## Adopting a secret that already exists

Existing `<service>-env` secrets are adopted in place: versions untouched, only the policy converges.
Adopt in `report` first and read the plan; run `enforce` without `prune`, switch each syncing
caller to the service's `-deployer` account, prove a real sync, and only then run `enforce` with
`prune: true` so the earlier writers are removed. Nothing ever runs with neither identity bound.

## Caller example

```yaml
jobs:
  secrets:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-secrets.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
```
