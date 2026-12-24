# repos-environments

Feature **F9** of [repos as code](repos-register.md): create the GitHub **environments** a service
repo needs, with their deployment branch (or tag) rule, from the `environments:` list in the
project's `repos.yaml`. Reusable workflow `repos-environments.yml`; the decisions live in
`scripts/repos_env_plan.py`, the workflow only fetches live state and applies the plan. The
register, the live-state JSON and the action list are defined in
[repos-register.md](repos-register.md) (sections 2, 3, 7 and 8).

```yaml
uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-environments.yml@v8.7.0
```

## Why it exists

A job that names an environment which does not exist **creates it with no branch rule**, so any
branch could then deploy to it. The point of an environment such as `prod` is "main only"; this
feature creates the environment first, with the rule, so that is never the case. v4 jobs also
refuse an environment that has no rule. Secrets are not part of this feature: they are written by
the repo's owner by hand, or by [distribute-env-secrets](distribute-env-secrets.md), and only
into an environment that already exists.

## The register key

Per repo, additive; every other feature ignores it:

```yaml
repos:
  - name: svc-a
    environments:
      - {name: prod,            branches: [main]}
      - {name: stage,           branches: [main], tags: ['v*']}
      - {name: stage-seed, branches: [main]}
```

`name` is required and unique within the repo. GitHub ignores letter case in Environment names, so
`prod` and `Prod` are one Environment: a list that holds both is refused (since v8.8.0). At least one of `branches` and `tags` is required;
each is a list of non-empty patterns. Added in v8.8.0 (not released yet): the optional boolean
[`main_only`](#main_only). Required reviewers, wait timers, secrets and variables are
not keys. A repo with no `environments:` is not examined by F9, and an environment the register
does not list is reported, never changed ([The NEVER list](#the-never-list)).

## `main_only`

> Added in v8.8.0 (not released yet). Accepted with and without `accounts: project-owned`. The full
> rule, its other readers and the shared test table:
> [repos-register.md §14.5](repos-register.md#145-main_only) and
> [§14.6](repos-register.md#146-the-shared-case-table).

**What a tag rule lets in.** A tag can point at any commit, and a tag push runs the workflow file of
that commit. So with a rule such as `tags: ['v*']`, every writer of the repo who can push a tag can
run a job in the Environment, from a commit of their own. This is how GitHub describes tag pushes;
it was not tested here. An Environment whose account can deploy to production, or read a production
secret, should therefore allow the default branch only. One key says so:

```yaml
repos:
  - name: svc-a
    environments:
      - {name: prod,  branches: [main], main_only: true}
      - {name: stage, branches: [main], tags: ['v*']}     # no key: the tag rule stays allowed
```

| Entry | F9's validator |
|---|---|
| `main_only: true`, the rule holds the default branch and nothing else | accepts |
| `main_only: true`, the rule holds a tag pattern or another branch pattern | refuses the register, exit `1`, no plan, one line per pattern: `error: <repo>: environment <name>: main_only allows only the default branch <default>: remove the <kind> rule <pattern>` (`<kind>` is `branch` or `tag`) |
| `main_only: false`, or no key | as before: any `branches` and `tags` |
| `main_only` that is not a boolean | refuses: `error: <repo>: environment <name>: main_only must be true or false`. In this workflow the register check runs first, so a person sees the schema's line for the same mistake ([repos-register.md §14.5](repos-register.md#145-main_only)) |

Example: `{name: prod, branches: [main, 'release/*'], main_only: true}` under `svc-a` gives
`error: svc-a: environment prod: main_only allows only the default branch main: remove the branch rule release/*`.

- **The default branch's name comes from this register**: the repo's `default_branch`, else
  `defaults.default_branch`, else `main`. F9 does not ask GitHub for it. One shared function,
  `repos_derive.main_only_breaks`, holds the rule and that lookup; the validator calls it and gets
  the register for it. The pattern is compared as text: `mai*` is not `main`.
- **What F9 does with the live Environment does not change.** A live pattern that the register does
  not list is `remove-branch-policy` in `enforce` and a `drift` in `report`, as before. So a tag rule
  that a person adds by hand to a `main_only` Environment is removed by the next `enforce` run, like
  any other pattern that is not listed.
- **Two more readers.** [F5](repos-wif-link.md#a-deployers-one-environment) and
  [env-up's verdict](env-up.md#the-deployers-environment-check) read the same key for a deployer's
  sign-in Environment, and fail on a rule that breaks it.
- **When to set it:** after the repo's release path runs from the default branch
  ([repos-register.md §14.5](repos-register.md#145-main_only)). Set earlier, it stops releases by tag.

**Limit: an Environment that no sign-in pair uses.** F5 and the verdict look at an Environment only
when a deployer or a test sign-in account of the register signs in from it. A `main_only`
Environment that only another account uses is covered by F9 alone: its register entry by the
validator above, its live rule when F9 runs: in env-up, or in a [`report_only`](#report_only) run. No
scheduled run reads it unless the project schedules this workflow with `report_only` itself. Without
that, a tag rule added by hand to such an Environment is seen, and in `enforce` removed, at the next
env-up run, not before.

## What it does, per repo and environment

| State found | Action |
|---|---|
| repo in the register does not exist | **error**, exit `1`, no plan at all (F9 never creates a repo; that is F2) |
| environment missing | `create-environment`, then one `add-branch-policy` per listed pattern |
| environment exists, custom branch policies off | switched on, then `add-branch-policy` for each missing pattern |
| a listed pattern missing | `add-branch-policy` |
| a policy present that the register does not list | `remove-branch-policy` (in `report`: `drift{would: "remove-branch-policy"}`) |
| everything as listed | `in-sync` |
| environment on the repo that the register does not list | `unmanaged-environment`, in both modes, never changed |

`mode` follows the register ([§4](repos-register.md#4-report-vs-enforce)): `report` (the default)
lists the actions and writes nothing; `enforce` applies them. Run `report` first and read the list.
The apply uses `PUT /repos/{owner}/{repo}/environments/{name}` with custom branch policies on and
protected-branches off, then `POST .../deployment-branch-policies` for each pattern (`type`
`branch` or `tag`). Both are idempotent: a second run is all `in-sync`.

The write token carries `administration: write` plus `actions: read` (the same read the planning token
has): removing a stale branch policy first LISTs the environment's policies, and that read needs it.
Before each `PUT` the step `GET`s the environment and merges. If it exists, the `PUT` body resends its
current `wait_timer`, `reviewers` (as `{type, id}`) and `prevent_self_review` beside
`deployment_branch_policy`, so existing protection is carried through unchanged whether or not GitHub
treats an omitted field as a reset. If the `GET` is a 404 the environment is new and the body holds only
`deployment_branch_policy`. Any other `GET` failure stops the step before the `PUT`.

## The NEVER list

F9, in any mode, never:

1. deletes an environment (deleting one deletes the secrets stored in it, which cannot be
   restored; this is item 11 of the register's [NEVER list](repos-register.md#5-the-never-list));
2. writes a secret or variable into an environment;
3. sets required reviewers or a wait timer (the reviewer rule is refused with HTTP 422 on a free
   private repo, so it is not offered at all);
4. creates a repo, or acts on a repo that is not in the register.

The planner has no verb for 1 to 3. An environment that `unmanaged-environment` reports is left
exactly as it is; retiring it is a decision for a human, after checking what it holds.

## `report_only`

> Added in v8.8.0 (not released yet). Unset or `false` = the behaviour above, unchanged.

A run with `report_only: true` reads the live Environments, writes nothing and fails on a finding.
It is the run that sees an Environment rule a person widened by hand, and the run that compares
`writers` with GitHub. It has the meaning the input has on F5 to F8
([repos-register.md §12.8](repos-register.md#128-report_only-and-the-weekly-run)); the planner takes
`--report-only`.

- **It never writes.** Every repo is planned as `report`, whatever the register says. No write
  token is minted and the apply step is skipped. The `changes` output is `[]`.
- **It can only lower a run to a report.** Moving a repo to `enforce` still takes a register change.
- **It runs like any other F9 run:** in the `repo-admin` environment, on the default branch, with
  the same credential.

### What it finds in the rules

Every difference between a listed Environment and GitHub is a `drift`, as in a `report` run today.
A difference is **widened** when the live Environment lets in a ref that the register does not
list. In a `report_only` run the planner adds `"widened": true` to the details of such an entry:

| Live state of a listed Environment | Plan entry | Widened |
|---|---|---|
| it does not exist (a job that names it would create it with no rule) | `drift{would: create-environment}`, then one `drift{would: add-branch-policy}` per listed pattern | the first entry yes, the others no |
| custom branch policies are off, so it has no named rule at all | one `drift{would: add-branch-policy}` per listed pattern | the first entry yes, the others no |
| a live pattern that the register does not list | `drift{would: remove-branch-policy}` | yes |
| a listed pattern is missing, the other patterns are as listed | `drift{would: add-branch-policy}` | no: the live rule is narrower |
| everything as listed | `in-sync` | |

Example: the register lists `{name: prod, branches: [main]}` and someone adds the tag rule `v*` in
GitHub's settings. The run plans `drift{would: remove-branch-policy, name: v*, type: tag, widened: true}`
and fails.

So **W** counts each such Environment once for a missing or an open rule, and once per pattern that
is not listed. Example: `{name: prod, branches: [main]}` is listed and the Environment does not exist:
two entries, D is 2 and W is 1.

**A `main_only` Environment.** A register entry that breaks the key is refused before any read, as
in every run ([above](#main_only)). A **live** rule that breaks it, a tag or a second branch, is
always an unlisted pattern, so it is widened. The run names it on a line of its own, decided by the
same function as everywhere else (`repos_derive.main_only_breaks`, on the live rule):

`::error::<repo>: Environment <env> is main_only, but its live rule holds the <kind> rule <name>`

An Environment on the repo that the register does not list stays `unmanaged-environment`: reported,
never a failure.

### What it finds in `writers`

`writers` is a key on a repo's entry, meant for the root repo, whose writers can use the project's
admin identity ([repos-register.md §14.2](repos-register.md#142-validator-rules)). In a
`report_only` run, and only there, each repo that carries the key is compared with GitHub.

```yaml
repos:
  - name: project
    writers: [alice, bob, Example-Org/platform]    # two people and one team
```

| Point | Rule |
|---|---|
| a person | a GitHub login, for example `alice` |
| a team | `<org>/<team-slug>`, with the register's own `org`, for example `Example-Org/platform`. The slash tells a team from a person |
| who counts as a writer, live | a person who is a **direct** collaborator of the repo with `push`, `maintain` or `admin` (GitHub's `permissions.push` is true), and a team that holds `push`, `maintain` or `admin` on the repo. Read and triage do not count |
| a member of a listed team | not compared one by one: the team is the item. A person who can push only through a team is not a direct collaborator |
| organisation owners | not compared. An owner can push to every repo of the organisation and cannot be removed from one repo, and this run has no right to list owners. An owner who is also added to the repo directly is a direct collaborator and is compared |
| the organisation's base permission | not compared. If it gives every member write access, this run does not see it |
| letter case | logins and team names are compared without regard to case |
| a repo with no `writers` key | nothing is compared for it. `writers: []` is a key: it says nobody has direct push access |

Two findings, each one plan entry and one error line, and each fails the run:

| Verb | Details | Line |
|---|---|---|
| `unlisted-writer` | `{"writer": string, "kind": "person" or "team", "permission": "push", "maintain" or "admin"}` | `::error::<repo>: the <kind> <writer> can push (<permission>) and is not in writers` |
| `listed-writer-missing` | `{"writer": string, "kind": "person" or "team"}` | `::error::<repo>: the <kind> <writer> is in writers and cannot push` |

Example: the list above, while GitHub shows `alice` (admin), `carol` (push) and the team
`platform` (push), gives `unlisted-writer` for `carol` and `listed-writer-missing` for `bob`.

**The reads.** Two per repo with the key, every page of each:
`GET /repos/<org>/<repo>/collaborators?affiliation=direct` and `GET /repos/<org>/<repo>/teams`.

**The token.** Today's read token is an App installation token with `metadata: read` and
`actions: read`, for the repos that carry `environments`; or it is the caller's `github-token`. In
a `report_only` run in which a repo carries `writers`, the App token also asks for
`administration: read`, and its repos include each repo with the key. The App already holds
`Administration: write` for `enforce`, and it must be installed on that repo. **Not verified:**
that these permissions are enough for the two reads, what exactly `affiliation=direct` leaves out,
and the `permission` values of the teams list. They are taken from GitHub's description of its API
and were not measured.

**A read that is refused is never a pass.** If either read fails, on any page, for any reason, the
fetch step ends the job, exit `1`, with no plan:

`::error::<org>/<repo>: the writers could not be read (<the error text of gh, one line>): nothing was compared, and this is not a pass. The token must be able to list the repo's collaborators and teams (docs/repos-environments.md, report_only)`

An answer that cannot be judged (an entry with no `login`, no `slug` or no permission) is the same
failure. An empty list that GitHub really returned is an answer: every listed writer is then
missing.

**What it is worth.** It finds an honest mistake: a person added as a writer and forgotten. A
writer of the root repo can change the list and the workflow together, so it is not a control
against that person.

### What the run prints, and when it fails

The summary's first line is today's line with its last full stop replaced, in a `report_only` run
only. A second line is about `writers`. It is always there, so that "nothing compared" cannot be
read as "nothing found":

```
Examined **2** repo(s) and **3** environment(s); **0** write action(s) in the plan; report_only: **1** difference(s), **1** widened.
Writers: compared **1** repo(s); **1** unlisted, **1** missing.
```

With no `writers` key in the register the second line is
`Writers: no repo carries a writers key; nothing was compared.`

In a `report_only` run the count of Environments is the number of listed ones the run read; in any
other run it also counts the unmanaged ones it reports, as before. The summary is written first. Then a last step, `Fail on a finding (report_only)`, ends the job:

| Exit code | When |
|---|---|
| `0` | no `drift`, no `unlisted-writer`, no `listed-writer-missing` |
| `1`, after the summary | at least one of them. The text is `::error::report_only: <D> difference(s), <W> widened; writers: <U> unlisted, <M> missing`. **D** counts `drift` entries, **W** those with `widened: true` |
| `1`, no plan | the register is refused (a `main_only` entry that breaks the key included), a repo of the register does not exist, or a read of `writers` is refused |
| `1`, as today | no repo with an `environments` key was examined. New: a register whose only F9 key is `writers` is not such a failure in a `report_only` run |

A narrower rule fails the run too, because it is a difference: a deploy from a listed branch would
be refused. **W** says how many of the differences let something in.

**No schedule comes with it.** The documented weekly caller
([repos-register.md §12.8](repos-register.md#128-report_only-and-the-weekly-run)) has no F9 job. A
project that wants this read every week adds one itself; that puts the App key into a scheduled
run, which is the project's decision.

## Inputs / secrets

| Name | Kind | Default | Notes |
|---|---|---|---|
| `register` | input | `repos.yaml` | path of the register |
| `environment` | input | `repo-admin` | the project repo's environment the job runs in; `main` only |
| `report_only` | input | `false` | added in v8.8.0 (not released yet): boolean; `true` reads only, compares `writers`, and fails on a finding ([above](#report_only)) |
| `client_id` | input (opt) | — | Client ID of the GitHub App that creates the environments (not the numeric App ID) |
| `app_key` | secret (opt) | — | the App private key, passed by name |
| `github-token` | secret (opt) | — | a caller token, instead of the App |

Whether the run is `report` or `enforce` comes from each repo's `mode` in the register, as for the
other GitHub-side features. In `report` the workflow mints a read token (`actions: read`,
`metadata: read`) and writes nothing. In `enforce` it mints `administration: write` narrowed to
exactly the repos the plan has write actions for, and mints no write token when that list is
empty. The job fails before minting a token unless it runs in the configured environment on
`refs/heads/main`. The run summary lists every repo and environment examined; zero examined fails.

## Outputs

| Name | Shape | Meaning |
|---|---|---|
| `changes` | JSON array of `{repo, action, environment}` | one object per write F9 made (`create-environment`, `add-branch-policy`, `remove-branch-policy`), in plan order, with `environment` the name of the GitHub Environment written. `[]` when F9 made no write (in `report`, or when everything is in sync). |

The output is optional for callers (a caller that ignores it is unaffected; adding it is a minor
contract change). [env-up](env-up.md) reads it to list, in its summary, every change F9 made
outside the environment being brought up (env-up D3).

## Credential

The App's Client ID and key are inputs, so the workflow does not assume which App is used.

Two modes: the App (`client_id` plus `app_key`) OR the secret `github-token`, never both. The guard
step refuses a call that gets neither, both, or half the App, before any token is minted. It prints one of:

- `pass the App or github-token, not both`
- `no credentials: pass the App (client-id and its private key) or github-token`
- `App incomplete: missing client-id`
- `App incomplete: missing private key`

In token mode the one caller token is present in `report` runs too (App mode mints a read-only
token there), and this workflow never mints or revokes it: its scope and lifetime are the caller's
responsibility.

**Ruling Q1 (owner, 2026-10-21):** the credential is the org's automation App (`<org>-automation`, formerly the release App). It holds
`Administration: write` for `enforce` (and `Actions: read` for `report`), alongside the
permissions it already holds. No separate repo-admin App exists. The App is installed on the
service repos, and `enforce` mints `administration: write` narrowed to the repos the plan writes
to. The rename and the permission grant are owner-side GitHub settings changes.
## Copy-paste

```yaml
name: repos-environments
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  environments:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-environments.yml@v8.7.0
    with:
      client_id: ${{ vars.RELEASE_APP_CLIENT_ID }}
    secrets:
      app_key: ${{ secrets.RELEASE_APP_KEY }}
```

Token mode (no App): drop `client_id` and `app_key`, pass one token instead.

```yaml
    with: {}
    secrets:
      github-token: ${{ secrets.REPO_ADMIN_TOKEN }}
```
