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
The old `protected_service_accounts` input was removed (owner ruling 2026-10-20).

The workflow never deletes a service account, never creates a key and never grants any role.

## In the mode `accounts: project-owned`

> Added in v8.2.0. Without the key everything above holds, unchanged. Keys, rules and the marker:
> [repos-register.md §12](repos-register.md#12-the-opt-in-mode-accounts-project-owned).

F6 also owns the runtime accounts. It accepts `<d>-run` beside `<d>-deployer`, each only for a
`cloud_run: <d>` in the register, and the register must list both for every service. Any other name is
still refused. `create-service-account` writes the description as `[project-owned] ` plus the
register's text.

| Live state of a registered name | Enforce | Report |
|---|---|---|
| missing | `create-service-account` | `drift{would: create-service-account}` |
| exists, marked, text or display name differs | `update-service-account`; `from` and `to` are the full descriptions, marker included | `drift{would: update-service-account}` |
| exists, marked, matches | `in-sync` | `in-sync` |
| **exists, not marked** | refused: error, exit `1`, no plan, nothing written for any account | same |

The refusal reads:

```
error: payments-api-run: an account of this name already exists and is not marked [project-owned]: F6 never adopts an account. Rename the service in the register, or have the account's owner retire it first
```

It is not retried and there is no flag to override it. If a person removed the marker from an account
F6 made, the same error appears; the project's owner puts the 16 bytes back by hand.

**Marked accounts the register does not list.** After the registered entries, F6 lists every live
account whose description starts with the marker and whose name is not in `service_accounts:`, sorted
by name, one `unregistered-account` each, in both modes. Each is also a run warning:
`<name> is marked [project-owned] but the register does not list it: add it to the register, or have a person delete it`.
F6 never deletes or edits it. The usual cause is a service taken out of the register. In a normal run
the warnings do not change the exit code, so a leftover account cannot block a bring-up.

**The read must be trustworthy.** "None found" is only worth something if the list was complete. So in
the mode the fetch step fails when the live list does not contain the workflow's own `service_account`:
`error: register: the live account list of <project> does not hold <repo-admin email>: the read cannot be trusted`.

**Second check before writing.** The apply step re-checks the whole plan, from the register and not
from the planner: a write must name a `<d>-run` or `<d>-deployer` of a registered service, and a
created or updated description must start with the marker. One bad action means nothing is applied.
Without the key the check stays `-deployer` only.

## The weekly report run

The access side's audit counts marked accounts as the project's and does not judge them, so this run
is what notices one that nobody registered. It is the same workflow with `report_only: true` (added in
v8.2.0).

`report_only: true` treats every entry as `mode: report`, whatever the register says. It can only
lower a run to a report; nothing can raise one, so moving to `enforce` still takes a register change
([repos-register.md §4](repos-register.md#4-report-vs-enforce)). The apply step does not run. It works
without the mode too; there it simply finds no `unregistered-account`.

The job summary starts with
`Examined **N** registered and **M** live service account(s); **D** difference(s), **U** marked but not registered.`
and then lists every plan entry.

| Exit code of a `report_only` run | When |
|---|---|
| `0` | every registered account is `in-sync` and no marked account is unregistered |
| `1`, after the summary is written | at least one `drift` or one `unregistered-account`; the error is `report_only: <D> difference(s), <U> marked account(s) not in the register` |
| `1`, no plan | the register is refused, a registered name is held by an unmarked account, or the live list cannot be trusted |

It fails, where a normal run only warns, because nobody reads the summary of a green weekly run.
With `report_only: false` (the default) exit codes are as before.

```yaml
name: service-accounts-weekly
on:
  schedule: [{cron: '17 4 * * 1'}]
  workflow_dispatch:
permissions:
  contents: read
  id-token: write
jobs:
  report:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-service-accounts.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
      report_only: true
```

A scheduled run uses the default branch, so it passes the "`main` only" check. If the `repo-admin`
environment has required reviewers, the weekly run waits for one.

## Modes

Per entry: the entry's `mode`, else `defaults.mode`, else `report`. In `report` the job summary
lists the count of service accounts examined and every plan entry; nothing changes. In `enforce`
the write actions run in plan order and the first failure stops the job.

## Inputs

| Input | Required | Default | Meaning |
|---|---|---|---|
| `workload_identity_provider` | yes | | WIF provider used to authenticate |
| `service_account` | yes | | the repo-admin SA email |
| `project_id` | yes | | GCP project the service accounts live in |
| `register_path` | no | `repos.yaml` | register file in the caller repo |
| `report_only` | no | `false` | added in v8.2.0: boolean; `true` reports only and fails on a finding ([The weekly report run](#the-weekly-report-run)) |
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
