# repos-service-accounts

Feature **F6** of [repos as code](repos-register.md): the project's own service accounts. Reusable
workflow `repos-service-accounts.yml`; the decisions live in `scripts/repos_sa_plan.py`, the
workflow only fetches live state and applies the plan. The register, the live-state JSON and the
action list are defined in [repos-register.md](repos-register.md) (sections 6, 7 and 8).

## What it does, per entry of `service_accounts:`

| Situation | Enforce | Report |
|---|---|---|
| SA missing | `gcloud iam service-accounts create <name> --display-name ... --description ...` | `drift{would: create-service-account}` |
| SA exists, description or display name differs | `gcloud iam service-accounts update <email> --description ...` or `--display-name ...` | `drift{would: update-service-account}` |
| SA exists and matches | `in-sync` | `in-sync` |
| SA exists live but is not in the register | no action | no action |

Name rule: 6-30 chars, `^[a-z][a-z0-9-]*$`, no trailing hyphen. `description` is required (what it
is for, who owns it, when and why it was made). `display_name` defaults to the name on create and
is compared only when the register states it. An invalid entry refuses the whole run.

A register entry whose name is not a `^[a-z][a-z0-9-]*-deployer$` account is an error (`... is not
a project SA`): the run is refused with no plan. F6 creates and updates only the project's own
deployers and never adopts another account, even an existing one (`repo-admin`, `github-releaser`,
a runtime `<d>-run`); the access-provisioning config owns those accounts and their descriptions.
Added in v8.9.0 (not released yet): a hand-over by the access side is the one way an existing account
becomes marked ([repos-register.md §12.7](repos-register.md#127-turning-it-on-or-off)).
The old `protected_service_accounts` input was removed (owner ruling 2026-10-20).

The workflow never deletes a service account, never creates a key and never grants any role.
The accounts it manages are those under `service_accounts:`, plus (added in v8.5.0) the derived
[test sign-in accounts](#test-sign-in-accounts) and (added in v8.9.0, not released yet) the derived
[starter accounts](#starter-accounts-of-cloud-run-jobs).

**A marked account without the mode** (added in v8.9.0, not released yet). If a listed account is live
and marked, but the register does not set `defaults.accounts: project-owned`, F6 refuses the run. It
does so in `report`, in `enforce` and with `report_only`, and plans nothing, so that it does not strip
the marker:

```
error: payments-api-deployer: the live account is marked [project-owned] but the register does not set defaults.accounts: project-owned: F6 does not remove the marker. Set the key, or have the access-provisioning side withdraw the hand-over
```

## In the mode `accounts: project-owned`

> Added in v8.2.0. Without the key everything above holds, unchanged. Keys, rules and the marker:
> [repos-register.md §12](repos-register.md#12-the-opt-in-mode-accounts-project-owned).

F6 also owns the runtime accounts. It accepts `<d>-run` beside `<d>-deployer`, each only for a
`cloud_run: <d>` in the register, and the register must list both for every service. Any other name is
still refused. The name rule is a new function, used only in the mode
(`repos_protected.is_project_owned_name`); `is_project_sa` stays as it is, because F5 uses it too.
`create-service-account` writes the description as `[project-owned] ` plus the
register's text.

| Live state of a registered name | Enforce | Report |
|---|---|---|
| missing | `create-service-account` | `drift{would: create-service-account}` |
| exists, marked, text or display name differs | `update-service-account`; `from` and `to` are the full descriptions, marker included | `drift{would: update-service-account}` |
| exists, marked, matches | `in-sync` | `in-sync` |
| **exists, not marked** | refused: error, exit `1`, no plan, nothing written for any account | same |

The refusal reads:

```
error: payments-api-run: an account of this name already exists and is not marked [project-owned]: F6 never adopts an account. Rename the service in the register, have the account's owner delete it first, or put the marker back if F6 made it
```

It is not retried and there is no flag to override it. The last case is an account F6 made whose
marker a person removed: the project's owner puts the 16 bytes back by hand. After a deletion F6 can
create the name again at once; it is a new identity
([§12.7](repos-register.md#127-turning-it-on-or-off)).

**Marked accounts the register does not list.** After the registered entries, F6 lists every live
account whose description starts with the marker and whose name is neither in `service_accounts:`
nor a derived `<d>-tester` or (added in v8.9.0, not released yet) a derived `<job>-invoker`, sorted
by name, one `unregistered-account` each, in both modes. Each is also a run warning, printed by the Report
step: `::warning::<name> is marked [project-owned] but the register does not list it: add it to the register, or have a person delete it`.
F6 never deletes or edits it. The usual cause is a service taken out of the register. In a normal run
the warnings do not change the exit code, so a leftover account cannot block a bring-up.

**The read must be trustworthy.** "None found" is only worth something if the list was complete. So in
the mode the fetch step fails when the live list does not contain the workflow's own `service_account`:
`error: register: the live account list of <project> does not hold <repo-admin email>: the read cannot be trusted`.
The step reads the list through `repos_wait.py list-accounts --project <project> --must-hold <email>`
(the shell form of `list_accounts`), which makes this check and returns the
description and the display name ([§12.5](repos-register.md#125-waiting-for-a-new-account-or-grant-propagation)).
It learns the mode from `repos_plan.py --accounts-mode --register <file>` and writes `owned.json` with
`repos_plan.py --owned-names --register <file>`; no step runs inline `python3 -c`.
In the mode a description is compared and written without its trailing newlines (a YAML block text ends in one,
which the apply step cannot carry), so a second run plans no update. Without the key nothing changes.
`state.json` keeps today's shape, with only the accounts of this project in it. Without the key the step
runs today's command. A register the step cannot read as YAML counts as "without the key" there: the Plan step
refuses it, as today. F6 never waits: an account that is missing is one to create.

**Second check before writing.** The Plan step writes `owned.json` from the register, not from the
planner's output: `{"names": ["payments-api-deployer", "payments-api-run", ...]}`, the `<d>-run` and
`<d>-deployer` of every `cloud_run`, sorted, plus (added in v8.5.0) the `<d>-tester` of every entry
with `test_signin` and no `retire: true`, plus (added in v8.9.0, not released yet) every derived
`<job>-invoker`. Without the key it writes `{}`. The apply step checks the whole
plan against it before the first write. Every create or update must name an account in `names`, and
every description it writes must start with the marker. Else nothing is applied:
`::error::refusing <n> write(s) on an account the register does not own, or with a description that lacks the marker; nothing applied`.
With no file, or no `names` in it, today's check holds (`-deployer` only, today's message).
A file that is there but cannot be read (not a JSON object, empty, or `names` that is not a list) is not
"off": the run stops, nothing applied: `::error::owned.json cannot be read as {"names": [...]}; nothing applied`.
F5 and F7 stop the same way.

## Test sign-in accounts

> Added in v8.5.0. The kind, its key and its rules:
> [repos-register.md §13](repos-register.md#13-test-sign-in-accounts-test_signin).

A `cloud_run: <d>` entry with `test_signin` makes F6 plan `<d>-tester` beside the listed accounts.
Nobody writes it under `service_accounts:`. F6 writes exactly this description:
`[project-owned] Test sign-in account of <d> (standard kind test_signin; derived by the register, do not edit)`.
The display name is the account's name, as for an entry without `display_name`.

| State | What F6 does |
|---|---|
| live, account missing | `create-service-account` (in `report`, `drift{would: create-service-account}`) |
| live, account exists and is marked | checked like any other: `in-sync`, or `update-service-account` |
| `retire: true`, account exists and is marked | keeps it and lists it as `retired-account`. F6 never deletes it |
| `retire: true`, account already deleted | `in-sync`, creates nothing |
| live or retired, an account of that name exists without the marker | refused: error, exit `1`, no plan, nothing written for any account |
| key removed, account exists | `unregistered-account`, with a warning; a `report_only` run fails |
| `repo` or `environment` changed | no change: the account is the same |

**Mode.** A derived tester has no `service_accounts:` entry that could carry a `mode`. Its mode is
that of the repo whose `deploys` holds the key: that repo's `mode`, else `defaults.mode`, else
`report`. F5 and F8 use the same one, so a repo in `report` gets no write from any of the three.
The sign-in repository plays no part: it may not be in the register.

**Not marked.** F6 never adopts an account, and a tester is no exception, live or retired. The text
is the one of the mode, with the tester's name:

```
error: payments-api-tester: an account of this name already exists and is not marked [project-owned]: F6 never adopts an account. Rename the service in the register, have the account's owner delete it first, or put the marker back if F6 made it
```

**`retired-account`.** One entry for each retired tester that exists and is marked, in both modes,
and nothing else for that account: no create and no update, also when its description differs. Its
`details` have the shape of `unregistered-account`:
`{"service_account": "<d>-tester", "description": "<the live description, marker included>"}`.
The Report step prints one warning for each, in every run:
`::warning::<d>-tester is retired and still exists: have a person delete it, then remove test_signin from the register`.
It is not a finding. It changes no exit code and is counted in neither number of a `report_only`
run, because the owner chose that state. A retired account that can still sign in or read the secret
does fail the weekly run, in F5 and F8, which see its lines
([§12.8](repos-register.md#128-report_only-and-the-weekly-run)).

**Second check before writing.** `repos_plan.py --owned-names` lists a live tester and leaves a
retired one out: F6 never writes to a retired account, so a planned write on one is refused with
the text above ("an account the register does not own").

To switch one off, see [§13.4](repos-register.md#134-switching-it-off).

## Starter accounts of Cloud Run Jobs

> Added in v8.9.0 (not released yet). Only in the mode. Nothing here has been run against a real
> project. The kind, its key and its rules:
> [repos-register.md §15](repos-register.md#15-cloud-run-jobs-cloud_run_job).

A `cloud_run_job: <job>` entry with `starter` makes F6 plan `<job>-invoker` beside the listed
accounts, as it plans a tester. Nobody writes it under `service_accounts:`. For the Job
`nightly-sweep`, F6 writes exactly this description:
`[project-owned] Starter account of Cloud Run job nightly-sweep (standard kind starter; derived by the register, do not edit)`.
The display name is the account's name. The mode is that of the repo whose `deploys` holds the entry.

| State | What F6 does |
|---|---|
| account missing | `create-service-account` (in `report`, `drift{would: create-service-account}`) |
| account exists and is marked | checked like any other: `in-sync`, or `update-service-account` |
| an account of that name exists without the marker | refused, with the "F6 never adopts an account" text |
| `starter` removed, account exists | `unregistered-account`, with a warning; a `report_only` run fails |

There is no `retire` for a starter. F6 never deletes it.

<a id="report_only"></a>

## The weekly report run (`report_only`)

`report_only: true` (added in v8.2.0) never writes and fails on a finding. F5, F6, F7 and F8 all have
it, and one weekly caller runs the four: meaning, exit codes and caller are in
[repos-register.md §12.8](repos-register.md#128-report_only-and-the-weekly-run).

For F6 the findings are a `drift` and, in the mode, an `unregistered-account`. A `retired-account` is
not one ([above](#test-sign-in-accounts)). The access side's audit
counts marked accounts as the project's and does not judge them, so this run is what notices one that
nobody registered. In a `report_only` run, and only then, this line replaces today's first summary line:
`Examined **N** registered and **M** live service account(s); report_only: **D** difference(s), **X** extra.`
N is the number of `service_accounts:` entries plus (added in v8.5.0) the entries with `test_signin`,
live or retired, plus (added in v8.9.0, not released yet) the derived starters. M is the number of accounts in the live state. The first line of a normal run counts
the same N.

Without the mode F6 plans no `unregistered-account`. If a live account carries the marker all the same
(the key was taken out of the register), a `report_only` run warns once per account, from the fetch
step so that it shows even when the register is refused, and the exit code does not change:
`::warning::<name> is marked [project-owned] but the register cannot be read or does not set defaults.accounts: project-owned`.
A normal run without the mode stays silent about it, as today.

## Modes

Per entry: the entry's `mode`, else `defaults.mode`, else `report`. A derived `<d>-tester` takes the
mode of the repo that holds its `test_signin` key ([above](#test-sign-in-accounts)). In `report` the job summary
lists the count of service accounts examined and every plan entry; nothing changes. In `enforce`
the write actions run in plan order and the first failure stops the job.

## Inputs

| Input | Required | Default | Meaning |
|---|---|---|---|
| `workload_identity_provider` | yes | | WIF provider used to authenticate |
| `service_account` | yes | | the repo-admin SA email |
| `project_id` | yes | | GCP project the service accounts live in |
| `register_path` | no | `repos.yaml` | register file in the caller repo |
| `report_only` | no | `false` | added in v8.2.0: boolean; `true` reports only and fails on a finding ([The weekly report run](#report_only)) |
| `environment` | no | `repo-admin` | GitHub environment holding the approval gate |

## Caller example

```yaml
jobs:
  service-accounts:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-service-accounts.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
```
