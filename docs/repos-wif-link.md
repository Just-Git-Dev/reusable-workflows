# repos-wif-link

Feature **F5** of [repos as code](repos-register.md): link each repo to the deploy identity it may
act as, and (added in v8.5.0) link a [test sign-in account](#test-sign-in-accounts) to one
repository and Environment. Added in v8.8.0 (not released yet): a deployer whose service has an
`environment` key is linked to [one Environment](#a-deployers-one-environment) instead of the whole repo. Reusable workflow `repos-wif-link.yml`; the decisions live in `scripts/repos_wif_plan.py`,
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

The workflow never removes a binding (two exceptions: a
[test sign-in account's own sign-in line](#test-sign-in-accounts), and, added in v8.8.0 (not released
yet), a [paired deployer's old line](#a-deployers-one-environment) in a run with `prune: true`), grants any other role, creates a service account (a missing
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

## A deployer's one Environment

> Added in v8.8.0 (not released yet), in both layouts. The keys, their rules, the check of the
> Environment and the steps for a project are in
> [repos-register.md §14](repos-register.md#14-one-sign-in-environment-for-a-deployer-environment-main_only).
> A register with no `environment` key gives the same plan and the same `owned.json` as before, byte
> for byte, unless a deployer already holds a subject line of its own repo
> ([§14.11](repos-register.md#1411-a-register-that-sets-no-key)).

A **pair** is a `cloud_run` service that has an `environment` (its own, else `defaults.environment`)
and whose deployer a repo lists in `gcp.service_accounts`. For a pair F5 wants **exactly one**
sign-in line on `<d>-deployer`, `roles/iam.workloadIdentityUser` for

`principal://iam.googleapis.com/projects/<number>/locations/global/workloadIdentityPools/<pool>/subject/repo:<org>/<repo>:environment:<env>`

`<repo>` is the repo that holds the `deploys` entry. This is the form F5 already writes for a test
sign-in account. The whole-repo line of that repo then is a difference, not a wanted line.

Example: with `defaults.environment: stage`, `payments-api-deployer` gets the line ending
`subject/repo:Example-Org/payments-api:environment:stage`, and its old line ending
`attribute.repository/Example-Org/payments-api` is reported until a person prunes it.

### What F5 plans for a pair

"A line of its own repo" below is one of two things on the deployer's policy, with the sign-in
role: the whole-repo line of the pair's own repo, or a subject line of that repo, which starts with
`principal://.../workloadIdentityPools/<pool>/subject/repo:<org>/<repo>:`. F5 adds, reports and
removes only such lines. A sign-in line of any other repository on the same account is never
removed: it is an extra line, reported as `unregistered-binding`. So is a line for the whole pool,
and a subject line of the same repo in another form (one that holds owner and repository ids): it
does not start with that prefix. A person removes such a line, after finding out who signs in with
it ([the steps](repos-register.md#149-how-a-project-moves), step 5).

| State | Plan |
|---|---|
| the Environment is not `ok` ([the eight outcomes](repos-register.md#144-the-listed-environment-check)) | one `environment-not-listed`. Nothing is added and nothing is removed on that account, with or without `prune`. A missing whole-repo line is **not** added again |
| `ok`, the subject line is missing | `add-wif-binding` for the subject (in `report`: `drift{would: add-wif-binding}`). Every other line of its own repo is `drift{would: remove-wif-binding}`, also with `prune: true` |
| `ok`, the subject line is live, another line of its own repo is live | each such line is `drift{would: remove-wif-binding}`. With `prune: true`, the repo in `enforce` and no `report_only`: `remove-wif-binding` |
| `ok`, the subject line is the only line on the account | `in-sync` |
| any other line (another role, another pool, a whole-repo line or a subject line of another repo, a person) | `unregistered-binding`: reported, never removed |

- **An add and a removal never share a run.** A removal is planned only when the wanted line was
  already live in the state this run read. The run that adds the subject line reports the old line;
  the next run with `prune: true` removes it.
- **A changed Environment** is the same: the new subject line is added, the old one is
  `drift{would: remove-wif-binding}` until a run with `prune: true`.
- **The key is removed (the way back).** A linked deployer with no key whose policy still holds a
  subject line of its own repo is treated as a pair whose wanted line is the whole-repo line. F5 adds
  that line through its usual path when it is missing. Each subject line of its own repo is
  `drift{would: remove-wif-binding}`, and `remove-wif-binding` with `prune: true` once the whole-repo
  line is live. A subject line of another repo does not make the account such a pair.
- **Order** on one account: the add first, then the removals or their `drift` entries, then
  `unregistered-binding`.
- **Mode.** The pair is planned in the mode of the repo that holds the `deploys` entry. In `report`
  every write is a `drift`. With one register, a keyed repo in `report` never gets that far: its
  Environment is `report` too ([row 4](repos-register.md#144-the-listed-environment-check)), so the
  plan holds `environment-not-listed` and the run fails. Set the repo to `enforce` first; a
  `report_only` run shows what it would write.

The new plan entry (it counts as an action, so the repo gets no `in-sync`):

```json
{"feature": "wif-link", "repo": "payments-api", "action": "environment-not-listed",
 "details": {"service_account": "payments-api-deployer", "environment": "stage", "fact": "not-listed"}}
```

### The run stops on an Environment that is not listed

A new step, `Fail on an Environment that is not listed`, runs after the Report step and before the
Apply step, in a normal run and in a `report_only` run. When the plan holds at least one
`environment-not-listed` it prints one line per entry and a closing line, and ends the job with
exit `1`. Nothing is applied in that run, for any account:

```
::error::<repo>: Environment <env> of <d>-deployer is <fact> in <environments register>
::error::environment-not-listed: <n> deployer(s); nothing applied
```

The summary is written first, as for every finding. Before this version the Apply step was only
skipped in a `report_only` run and the weekly step counted `drift` and extra lines only.

### `prune` and `environments_register_path`

| Input | Default | Meaning |
|---|---|---|
| `prune` | `false` | boolean. `true` lets this run remove a paired deployer's other lines of its own repo. The planner takes `--prune`. It changes nothing for a tester, whose replaced line is removed without it, and nothing for an account that is not in the `deployers` map |
| `environments_register_path` | `''` (= `register_path`) | the register F9 reads, in the caller repo. F5 reads the `environments` lists from it, and nothing else. A project with one register leaves it empty |

`prune: true` is a person's run: one direct call on the default branch, after the proof of the
subject ([the steps](repos-register.md#149-how-a-project-moves), steps 4 and 5).
[env-up](env-up.md) never passes it, as it never passes F8's `prune`, and hands F5 its own
`register_path` as `environments_register_path`. With `report_only: true` the input has no effect.

**A bad `environments_register_path` stops the run.** The value gets the check `register_path`
has today, before the checkout: anything but a plain relative path is
`::error::environments_register_path '<value>' is not a plain relative path`, exit `1`. When the input
is set, the file must exist, parse as YAML and be a mapping. Else the planner prints
`error: register: environments_register_path <path>: <reason>`, with `<reason>` one of
`the file does not exist`, `not valid YAML` or `not a mapping`, and exits `1` with no plan. It is never
read as "the repo is absent".

### The `deployers` map of `owned.json`

The Plan step's second look (`--owned`) gains a top key. As `links`, it is built from the registers
and the live state, never from the plan:

```json
{"deployers": {
  "payments-api-deployer": {
    "repo": "payments-api",
    "subject": "principal://iam.googleapis.com/projects/123/locations/global/workloadIdentityPools/p/subject/repo:Example-Org/payments-api:environment:stage",
    "whole_repo": "principalSet://iam.googleapis.com/projects/123/locations/global/workloadIdentityPools/p/attribute.repository/Example-Org/payments-api",
    "own_prefix": "principal://iam.googleapis.com/projects/123/locations/global/workloadIdentityPools/p/subject/repo:Example-Org/payments-api:",
    "fact": "ok",
    "wanted": "principal://iam.googleapis.com/projects/123/locations/global/workloadIdentityPools/p/subject/repo:Example-Org/payments-api:environment:stage",
    "wanted_live": true,
    "marked": null}}}
```

| Field | Value |
|---|---|
| `repo` | the repo that lists the deployer |
| `subject` | the subject line of the pair; `null` for an account with no key |
| `whole_repo` | the whole-repo line of `repo` |
| `own_prefix` | what every subject line of `repo` starts with: this pool's subject prefix, then `<org>/<repo>:` |
| `fact` | the outcome of the Environment check; `null` for an account with no key |
| `wanted` | `subject` when `fact` is `ok`; `whole_repo` for an account with no key; `null` for a keyed account whose `fact` is not `ok` |
| `wanted_live` | `true` when the state this run read holds `wanted` with the sign-in role; `false` when `wanted` is `null` |
| `marked` | in the mode, whether the account carries the marker; `null` without the mode, where no marker exists |

**It is shown.** The Report step's summary lists every account of the map with its `subject`, `fact` and
`wanted_live`, so a person can compare the subject with the one a deploy prints.

**Which accounts are in it.** A deployer that a repo lists and whose service has a key. And a
listed deployer with no key whose live policy holds a subject line of its own repo, so that the way
back can be cleaned. No other account: a sign-in line of another repo never puts an account into
the map.

**The shape of the file.**

- No such account: the file is what it was. `{}` without the mode, `{"links": {...}}` in it.
- Without the mode, at least one: `{"deployers": {...}}`, and **no** `links` key. The Apply step
  reads `has("links")` to switch on the marker check and the wait for a new account, and both stay
  off without the mode.
- In the mode, at least one: `links` as before, plus `deployers`. In `links`, the `members` of such
  an account is its `wanted` line, or an empty list when it has none. The older check of `links` then
  accepts exactly the add that the new check accepts.
- A missing `owned.json`, or one with no `deployers` key, counts as no map.

### The second check before a write, for a deployer of the map

The Apply step checks the whole plan before the first write. For an account in `deployers`:

1. **An add must be the wanted line.** `add-wif-binding` passes only when its member equals
   `wanted` exactly. Before this version only the account's name was checked. Else
   `::error::refusing <n> sign-in line(s) on a deployer that are not the one line the register asks for; nothing applied`.
   Example: a plan that adds the whole-repo line to a paired deployer is refused.
2. **A removal passes only when all of these hold:**
   - the workflow input `prune` is `true`;
   - `wanted_live` is `true`;
   - the role is `roles/iam.workloadIdentityUser`;
   - the member is not `wanted`;
   - the member is a line of the account's own repo: it equals `whole_repo`, or it starts with
     `own_prefix`;
   - both of those values are the ones the step works out itself. It builds this pool's two
     prefixes from its own `project_number` and `pool` inputs, never from the plan. `whole_repo` must
     be the `.../attribute.repository/` prefix followed by `<org>/<repo>`, and `own_prefix` must be
     the `.../subject/repo:` prefix followed by the same `<org>/<repo>` and one `:`. `<repo>` is the
     map's `repo` for that account, and `<org>/<repo>` holds one `/` and no `:`. Starting with the
     pool's prefix is not enough. Example: an `own_prefix` that ends `/subject/repo:` or
     `/subject/repo:Example-Org/` is refused, because it would match every repo's lines;
   - in the mode, `marked` is `true`.

   Else
   `::error::refusing <n> removal(s) of a deployer's sign-in line: a removal needs prune: true, the wanted line live, and a line of its own repo that is not the wanted one; nothing applied`.
   Example: the same plan with `prune: false` on the workflow is refused, whatever the plan says.
3. **A removal on any other account** is judged as before: only a test sign-in account's own line
   passes. So a plan that removes a deployer's line while `owned.json` has no `deployers` is refused
   with the tester's text.
4. **Just before each removal the policy is read again.** If `wanted` is no longer there, the step
   stops: `::error::<email>: the wanted sign-in line is no longer live; nothing more is removed`.
   A read that is refused, or an answer without an `etag`, is not "still there". The step stops
   before the removal:
   `::error::<email>: the policy could not be read again before a removal (<text>); nothing more is removed`.
5. **After the last removal on an account the policy is read once more.** If `wanted` is not there,
   the step fails:
   `::error::<email>: the wanted sign-in line is not live after the last removal; a run in enforce adds it again`.
   A read that fails here fails the step too, with
   `::error::<email>: the policy could not be read after the last removal (<text>)`.
   So a run that leaves an account with no sign-in line is never green. Example: two prune runs at
   once, on a register with the key and one without it, each remove the line the other wants; both
   end red.

The log lines are the ones a tester has: `add-wif-binding <account> <- <member>` and
`remove-wif-binding <account>: <member>`.

### A policy with an IAM condition, without the mode

In the mode a conditional policy is refused in the fetch step, as before. Without the mode the fetch
step used to drop conditions unread. It now records one on the account's state entry,
`"conditional": true` beside `exists`, and leaves the key out when there is none. The planner
refuses an account of the `deployers` map that carries it, exit `1`, no plan:

`error: <d>-deployer: the policy carries an IAM condition; repos-wif-link cannot manage conditional bindings, nothing was changed`

An account that is not in the map is planned as before, condition or not.

### The weekly run

A `report_only` run fails on `drift` as before, so it is red while a pair's old line waits for the
prune. It also fails, in the step above, on `environment-not-listed`. And without the mode it now
fails on an `unregistered-binding` on an account of the `deployers` map: outside the mode nobody
else reads a deployer's own policy. The text `report_only: <D> difference(s), <X> extra` and the summary line keep their meaning: **X**
counts every extra line, in both layouts. Only what fails the run changes. An
extra line on a deployer with no key is listed and warned about and does not fail the run without
the mode, as before.

### Limits

- **The subject form is not verified for every repository.** F5 writes
  `repo:<org>/<repo>:environment:<env>`. If a repository's token carries another subject, the
  sign-in fails once the whole-repo line is gone. So the prune has a gate that F5 cannot check
  itself: one green deploy from the Environment whose log prints the same subject
  ([deploy-cloud-run](deploy-cloud-run.md#the-sign-in-subject-is-printed-and-can-be-required)). A repo
  with another form must not set the key.
- **F5 cannot read GitHub.** It trusts the register for what is live, and judges the register's
  rule itself.
- **Other workflows that sign in as the deployer are the project's to find.** A rollback, a
  promotion or a config update that signs in as the same account from outside the Environment is
  refused once the whole-repo line is gone
  ([the steps](repos-register.md#149-how-a-project-moves), step 2).
- **No value opts one service out of `defaults.environment`.** A project in which one service
  cannot move sets the key per entry.
- **Two prune runs at once are not guarded.** The workflow has no concurrency group. Start one run
  and wait for it.
- **Never pin back while a key is set.** An older version ignores the key and adds the whole-repo
  line again, without a finding.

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
| `prune` | no | `false` | added in v8.8.0 (not released yet): boolean; `true` lets the run remove a paired deployer's old sign-in lines ([above](#prune-and-environments_register_path)) |
| `environments_register_path` | no | `''` (= `register_path`) | added in v8.8.0 (not released yet): the register F9 reads, for the check of a deployer's Environment |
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
