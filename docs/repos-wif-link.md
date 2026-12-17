# repos-wif-link

Feature **F5** of [repos as code](repos-register.md): link each repo to the deploy identity it may
act as. Reusable workflow `repos-wif-link.yml`; the decisions live in `scripts/repos_wif_plan.py`,
the workflow only fetches live state and applies the plan. The register, the live-state JSON and
the action list are defined in [repos-register.md](repos-register.md) (sections 6, 7 and 8).

## What it does

For each service account in a repo's `gcp.service_accounts`, the SA's IAM policy must hold
`roles/iam.workloadIdentityUser` for that repo's principalSet
(`principalSet://iam.googleapis.com/projects/<number>/locations/global/workloadIdentityPools/<pool>/attribute.repository/<org>/<repo>`).

| Plan entry | Meaning | Applied by |
|---|---|---|
| `add-wif-binding` | the pair is not linked (enforce) | `gcloud iam service-accounts add-iam-policy-binding <sa> --member <principalSet> --role roles/iam.workloadIdentityUser` |
| `drift{would: add-wif-binding}` | the pair is not linked (report) | nothing |
| `in-sync` | every pair of the repo is linked and nothing else is on its SAs | nothing |
| `unregistered-binding` | a binding on a registered SA that the register does not list | nothing: reported (job warning), never removed |

**A repo links only its own deployers.** One writer per service-account policy: this workflow
writes only `<d>-deployer` accounts, and repo R may link only `<d>-deployer` for a `cloud_run: <d>`
in R's own `deploys:`. Anything else makes the planner exit `1` with no plan, in both modes:
`github-releaser` gives `error: <repo>: github-releaser is not a project SA: ask JGD (wif_repos)`,
and another repo's deployer gives `... is not a deployer of a deployable of <repo>`. `repo-admin`
fails by name. Linking `repo-admin` would give every branch and pull-request job of a repo the
identity that creates SAs and sets IAM. The old `protected_service_accounts` input was removed
(owner ruling 2026-10-20). The rule is a mistake-guard; the exact audit on the access-provisioning side detects a breach.

The workflow never removes a binding, grants any other role, creates a service account (a missing
SA is an error; use [F6](repos-service-accounts.md)), or touches the pool or provider.

## In the mode `accounts: project-owned`

> Added in v8.2.0. Without the key everything above holds: no retry and no new warning. Keys and rules:
> [repos-register.md §12](repos-register.md#12-the-opt-in-mode-accounts-project-owned).

F5 stays the only writer of `<d>-deployer`'s policy, and the login link stays the only thing it
writes there. A repo still links only its own deployers. `<d>-run`, `repo-admin` and every shared
deploy account are refused as before: nothing logs in from GitHub as a runtime account. Who may act
as `<d>-run` is [F7's](repos-deploy-scope.md#in-the-mode-accounts-project-owned) to write.

What is added:

1. **An unmarked target is refused.** F5 also reads each deployer's description, from the account
   list. One without the marker belongs to someone else (an account the access side declares never
   carries it), so the run stops, exit `1`, no plan, in both modes:
   `error: <d>-deployer: not marked [project-owned]: F5 links only accounts that F6 created`.
   A deployer policy answer without an `etag` (`{}`) or an empty answer is a failed read: exit `1`, no plan
   ([repos-register.md §12.4](repos-register.md#124-live-state-and-plan-shapes-in-the-mode)). `{"etag":"ACAB"}` is "no lines".
2. **It is checked again before writing.** The Plan step writes `owned.json` from the register and the
   live state, not from the planner's output:
   `{"links": {"payments-api-deployer": {"marked": true, "members": ["principalSet://..."]}}}`.
   Without the key it writes `{}`. In the mode every planned link must be in it and marked, else
   nothing is applied:
   `::error::refusing <n> login link(s) that the register does not ask for, or on an account without the marker; nothing applied`.
   Today's `-deployer` check runs first, in every layout. With no file, or no `links` in it, today's
   checks are the only ones. `marked` repeats the planner's own marker check (it stops on an unmarked
   account before `owned.json` is written, so `marked` is never `false` there): a guard against a later
   edit of the plan or the file, not a second, independent look at the live state.
3. **Every deployer is examined**, also one that no repo links. The access side does not audit these
   accounts in the mode, so F5 is the only one looking.
4. **Extra members are reported, never removed.** Any other line on a deployer's policy is an
   `unregistered-binding` and a run warning, as today. The exit code stays `0` in a normal run; a
   weekly [`report_only`](repos-register.md#128-report_only-and-the-weekly-run) run fails on it.
5. **A policy with an IAM condition is refused** in the fetch step. A conditional login line would
   otherwise read as held while the login may be refused. Without the key F5 does not look for a
   condition, as today. Text: [§12.4](repos-register.md#124-live-state-and-plan-shapes-in-the-mode).
6. **It waits for a new account.** "Account not found" (W1) is tried 22 times, 20 seconds apart (7
   minutes), in the fetch step and at each write. Then the job fails with the propagation message
   ([§12.5](repos-register.md#125-waiting-for-a-new-account-or-grant-propagation)). An account that F6
   really did not create ends the same way, after the same wait. So does a missing permission of
   `repo-admin` on the account's policy, because Google words it as "may not exist": the message then
   names both causes.

F5 adds what is missing and leaves the rest, so a second run finds `in-sync` and writes nothing.

## Modes

The mode is the repo's `mode`, else `defaults.mode`, else `report`. In `report` the Apply step has
nothing to do and the job summary lists every repo examined (with the count). In `enforce` the
`add-wif-binding` actions run in plan order and the first failure stops the job.

## Inputs

| Input | Required | Default | Meaning |
|---|---|---|---|
| `workload_identity_provider` | yes | | WIF provider used to authenticate |
| `service_account` | yes | | the repo-admin SA email |
| `project_id` | yes | | GCP project of the service accounts |
| `pool` | yes | | org-level workload identity pool id used in the principalSet |
| `project_number` | yes | | the GCP project NUMBER (digits) of `project_id`; an input, so the repo-admin SA needs no `projects.get` |
| `register_path` | no | `repos.yaml` | register file in the caller repo |
| `report_only` | no | `false` | added in v8.2.0: boolean; `true` reports only and fails on a finding ([§12.8](repos-register.md#128-report_only-and-the-weekly-run)) |
| `environment` | no | `repo-admin` | GitHub environment holding the approval gate |

## Caller example

```yaml
jobs:
  wif-link:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-wif-link.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
      pool: example-pool
      project_number: '123456789'
```
