# repos-wif-link

Feature **F5** of [repos as code](repos-register.md): link each repo to the deploy identity it may
act as, and (added in v8.5.0) link a [test sign-in account](#test-sign-in-accounts) to one
repository and Environment. Reusable workflow `repos-wif-link.yml`; the decisions live in `scripts/repos_wif_plan.py`,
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
| `unregistered-binding` | a binding on a registered SA that the register does not list | nothing: reported (job warning), never removed, except a test sign-in account's own [sign-in line](#test-sign-in-accounts) |

**From `gcp.service_accounts` a repo links only its own deployers.** One writer per service-account
policy: from that list this workflow writes only `<d>-deployer` accounts, and repo R may link only `<d>-deployer` for a `cloud_run: <d>`
in R's own `deploys:`. Anything else makes the planner exit `1` with no plan, in both modes:
`github-releaser` gives `error: <repo>: github-releaser is not a project SA: ask JGD (wif_repos)`,
and another repo's deployer gives `... is not a deployer of a deployable of <repo>`. `repo-admin`
fails by name. Linking `repo-admin` would give every branch and pull-request job of a repo the
identity that creates SAs and sets IAM. The old `protected_service_accounts` input was removed
(owner ruling 2026-10-20). The rule is a mistake-guard; the exact audit on the access-provisioning side detects a breach.

The workflow never removes a binding (one exception, a
[test sign-in account's own sign-in line](#test-sign-in-accounts)), grants any other role, creates a service account (a missing
SA is an error; use [F6](repos-service-accounts.md)), or touches the pool or provider.

## In the mode `accounts: project-owned`

> Added in v8.2.0. Without the key everything above holds: no retry and no new warning. Keys and rules:
> [repos-register.md §12](repos-register.md#12-the-opt-in-mode-accounts-project-owned).

F5 stays the only writer of `<d>-deployer`'s policy, and the login link stays the only thing it
writes there. From `gcp.service_accounts` a repo still links only its own deployers. `<d>-run`, `repo-admin` and every shared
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
4. **Extra members on a deployer are reported, never removed.** Any other line on a deployer's policy is an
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

F5 adds what is missing and leaves the rest (except a tester's own sign-in line, below), so a second
run finds `in-sync` and writes nothing.

## Test sign-in accounts

> Added in v8.5.0 (not released yet), only in the mode. The kind, its key and its rules:
> [repos-register.md §13](repos-register.md#13-test-sign-in-accounts-test_signin).

For an entry with `test_signin: {repo, environment}`, F5 is the one writer of the policy of
`<d>-tester`. It wants **exactly one** line there, `roles/iam.workloadIdentityUser` for

`principal://iam.googleapis.com/projects/<number>/locations/global/workloadIdentityPools/<pool>/subject/repo:<org>/<repo>:environment:<env>`

That is one repository and one GitHub Environment, never a whole repository. `<repo>` need not be
in the register. If it is not the repository that calls env-up, the register F9 reads must list it
with that Environment, in `enforce`: a hand-made Environment alone fails env-up's verdict
([register, how to use it](repos-register.md#135-how-to-use-it)). F5 examines every derived tester, and also every other marked account whose name
ends `-tester`.

| State | What F5 does |
|---|---|
| live, line missing | `add-wif-binding` |
| live, the one wanted line | `in-sync` |
| `repo` or `environment` changed | adds the new subject line, then `remove-wif-binding` for the other subject line of this pool |
| `retire: true`, account exists | `remove-wif-binding` for every subject line of this pool |
| `retire: true`, account already deleted | `in-sync`; does not wait for it |
| key removed (marked `-tester`, not derived) | each line is `unregistered-binding`; nothing is removed |
| live, account missing | normal run: waited for (W1), then the propagation message. `report_only`: the error below |
| live or retired, the account exists without the marker | refused: exit `1`, no plan, in both modes |
| a `-tester` account that no entry derives and that is not marked | not examined: it is not the project's |

In `report` a removal is `drift{would: remove-wif-binding}`. In `enforce` it is written, with no
`prune` input. Only a line with this pool's `principal://.../subject/repo:` prefix can ever be
removed. Any other line (another role, another pool, a `principalSet`, a person) is
`unregistered-binding`: reported, never removed.

**Mode.** A tester's lines are planned in the mode of the repo whose `deploys` holds the key: that
repo's `mode`, else `defaults.mode`, else `report`, whether or not the repo lists
`gcp.service_accounts`. The sign-in repository plays no part: it may not be in the register.

**The `repo` of a plan entry.** For a derived tester it is the repo that holds the key. For a marked
`<x>-tester` that no entry derives it is the repo that deploys `<x>`, when `<x>` is a `cloud_run` of
the register, else `null`. The Report step does not count `null` as a repo examined.

**Refusals.** They are the texts F5 already has for a deployer, with the tester's name:

- missing, in a `report_only` run (a normal run waits first, and ends with the propagation message
  and the reason `the account is not found (has F6 created it?)`,
  [§12.5](repos-register.md#125-waiting-for-a-new-account-or-grant-propagation)):
  `error: <d>-tester: service account does not exist (F5 never creates one; use F6)`
- not marked, live or retired:
  `error: <d>-tester: not marked [project-owned]: F5 links only accounts that F6 created`

A retired tester whose account is already deleted is neither: F5 does not wait for it and plans
`in-sync`.

**The second check before writing.** `owned.json` also lists the testers. A deployer's entry keeps
exactly today's two keys, so a register without `test_signin` gives the same file as before. A
tester's entry has two more:

```json
{"links": {
  "payments-api-deployer": {"marked": true, "members": ["principalSet://iam.googleapis.com/projects/123/locations/global/workloadIdentityPools/p/attribute.repository/example-org/payments-api"]},
  "payments-api-tester": {"marked": true, "tester": true, "retired": false, "members": ["principal://iam.googleapis.com/projects/123/locations/global/workloadIdentityPools/p/subject/repo:example-org/project:environment:e2e"]},
  "ledger-worker-tester": {"marked": true, "tester": true, "retired": true, "members": []}
}}
```

- Only a derived tester whose account exists has an entry. A retired tester that is already deleted
  has none, and neither has a marked `-tester` that no entry derives: nothing is ever written there.
- `members` holds the one wanted subject of a live tester, and is empty for a retired one.
- `retired` comes from the register, never from the plan.
- **This pool's prefix** is
  `principal://iam.googleapis.com/projects/<number>/locations/global/workloadIdentityPools/<pool>/subject/repo:`.
  The apply step builds it from the workflow's own `project_number` and `pool` inputs, not from the
  plan and not from `owned.json`.

The apply step checks the whole plan before the first write, in this order:

1. The allow-list of verbs gains `remove-wif-binding`.
2. `add-wif-binding` on a `<d>-deployer`: as today. On an account that `owned.json` holds with
   `"tester": true`: the member must be the one in `members` and start with this pool's prefix, else
   `::error::refusing <n> sign-in line(s) on a test sign-in account that are not its one subject; nothing applied`.
   On any other name, a `-tester` that `owned.json` does not hold included: today's text,
   `refusing <n> binding(s) on a service account that is not a <deployable>-deployer; nothing applied`.
3. `remove-wif-binding` is accepted only when all of these hold: the account is in `owned.json` with
   `"tester": true` and `"marked": true`; the role is `roles/iam.workloadIdentityUser`; the member
   starts with this pool's prefix; the member is not in `members`. So every such line of a retired
   tester may go, and every such line but the wanted one of a live tester. Else
   `::error::refusing <n> removal(s) of a sign-in line that is not a test sign-in account's own replaced or retired subject; nothing applied`.
4. Today's check of every planned link against `links` runs after these, unchanged.

A removal is written like an addition, through the same wait (W1), with one difference: when the
line is already gone, gcloud answers `Policy binding ... not found!`. For a removal that is done:
the step logs `<email>: the sign-in line is already removed` and goes on. Any other "not found", and
that text on an addition, keeps the meaning above.

The step logs `add-wif-binding <account> <- <member>` for an addition and
`remove-wif-binding <account>: <member>` for a removal.

## Modes

The mode is the repo's `mode`, else `defaults.mode`, else `report`. For a test sign-in account it is
the repo that holds the `test_signin` key ([above](#test-sign-in-accounts)). In `report` the Apply step has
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
