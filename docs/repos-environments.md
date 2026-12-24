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

`name` is required and unique within the repo. At least one of `branches` and `tags` is required;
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
| `main_only` that is not a boolean | refuses: `error: <repo>: environment <name>: main_only must be true or false` |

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
validator above, its live rule when env-up runs F9. No scheduled run reads it, because this workflow
has no `report_only` input. A tag rule added by hand to such an Environment is therefore seen, and in
`enforce` removed, at the next env-up run, not before.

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

## Inputs / secrets

| Name | Kind | Default | Notes |
|---|---|---|---|
| `register` | input | `repos.yaml` | path of the register |
| `environment` | input | `repo-admin` | the project repo's environment the job runs in; `main` only |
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
