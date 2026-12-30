# `deploy-cloudflare-worker.yml`

Deploy a Cloudflare Worker with `wrangler deploy`, from a worker directory inside the
caller's repo.

```yaml
uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloudflare-worker.yml@v8.10.0
```

## What it does and does not own

**Routes, bindings, vars, and the worker's own name are not inputs.** They live in the
worker directory's `wrangler.toml`, wrangler applies them on every deploy, and modelling
them here would create a second source of truth that drifts silently — the workflow's copy
would be advisory while wrangler's copy would be real.

What this workflow owns is everything *around* the deploy:

| Concern | How |
|---|---|
| Which ref ships | `ref`, plus an optional `require_semver_ref` gate |
| Whether to ship at all | `watch_paths` — skip when the worker did not change |
| Build inputs | `node_version`, `install_command` |
| Correctness gate | `test_command` — a non-zero exit blocks the deploy |
| Which config | `wrangler_environment`, `dry_run` |
| Did it actually work | `smoke_url` + `smoke_expect` |

### wrangler is not installed by this workflow

`npx` resolves it from the worker directory's own lockfile, so the version that deploys
your worker is the version you committed and Dependabot updates — not a floating latest
that can change under you between two identical runs. `wrangler_version` overrides this,
and exists only for a worker that has no wrangler dependency of its own.

## Inputs

`catalog.json` is the authoritative contract (generated from the YAML, checked in CI). The
notable ones:

| Input | Default | Notes |
|---|---|---|
| `worker_directory` | *required* | Directory holding `wrangler.toml`. |
| `worker_name` | `worker_directory` | Concurrency group + summary only. The deployed name comes from `wrangler.toml`. |
| `ref` | trigger ref | Set it to re-deploy a specific tag from a `workflow_dispatch`. |
| `require_semver_ref` | `false` | Fail fast unless the ref is `vX.Y.Z`. |
| `watch_paths` | `''` (always deploy) | See below. |
| `node_version` | `'22'` | **Not** current LTS — see below. |
| `install_command` | `npm ci \|\| npm install` | Empty skips installing. |
| `test_command` | `''` | Runs after install, before deploy. |
| `wrangler_environment` | `''` | `--env`: picks a section of `wrangler.toml`. Not the GitHub Environment — see [Running in a GitHub Environment](#running-in-a-github-environment). |
| `github_environment` | `''` | the GitHub Environment of the **calling** repository the job runs in, so a token kept there reaches it. Empty ⇒ no Environment, exactly as before — see [Running in a GitHub Environment](#running-in-a-github-environment). |
| `wrangler_version` | `''` | Empty ⇒ from your lockfile. Prefer empty. |
| `dry_run` | `false` | `wrangler deploy --dry-run`: builds and validates, uploads nothing. |
| `build_cache` | `false` | allow setup-node's automatic package-manager cache (it turns itself on only when `package.json`'s `packageManager` or `devEngines.packageManager` names npm; yarn and pnpm do not auto-cache, so for them `build_cache` has no effect here). Off by default — see [Build cache](#build-cache) |
| `smoke_url` / `smoke_expect` / `smoke_status` | `''` / `''` / `200` | Skipped when the deploy was skipped or dry. |

**Secrets:** `cloudflare_api_token` (required) needs **Account → Workers Scripts → Edit**.
If the worker binds R2, KV, D1 or Queues, the token needs Edit on those too — wrangler
reconciles bindings as part of the deploy, so a token that can only write scripts fails
*after* the script upload, leaving the worker live with stale bindings.
`cloudflare_account_id` is optional when `wrangler.toml` sets `account_id`. Both are secrets, so both
can be kept in a GitHub Environment — see [Running in a GitHub Environment](#running-in-a-github-environment).

### `node_version` defaults to 22, not to current LTS

Both production workers pin `22` today. Defaulting to `24` would mean that adopting this
workflow silently changes the runtime a worker is built on — a migration should not move
two variables at once. Pass `'24'` when you want that move, deliberately and on its own.

### `watch_paths` — skip a deploy that would change nothing

Callers wired to a `v*.*.*` tag push get a run for **every** release tag, including the many
that touch nothing the worker cares about. `watch_paths` diffs the deployed tag against the
previous `vX.Y.Z` tag and skips when none of the listed paths changed. The job still
succeeds, and `outputs.skipped` is `true`.

```yaml
watch_paths: |
  cf-worker-files/
  .github/workflows/deploy-files-worker.yml
```

Include the caller workflow file itself if a change to it should force a deploy.

**A refused or failed deploy is not remembered.** The diff is against the highest *other* `vX.Y.Z` tag, not
against the last tag that was deployed. Say `v1.2.4` changes the worker and its deploy fails, expires, or is
refused by an Environment's branch rule. `v1.2.5` does not touch the worker, so it skips, green, and the change
never ships. This is true today for any failed deploy; Environment rules (see
[below](#running-in-a-github-environment)) make it routine. Two ways out:

- **Re-run the refused tag before the next one is pushed.** Once `v1.2.5` exists, `v1.2.4` is compared with
  `v1.2.5`. If nothing newer touched the worker, the re-run skips, green. If a newer tag did change the worker,
  it prints "Changes detected" and deploys the **old** code over the newer.
- **Leave `watch_paths` empty** on a caller whose Environment has rules. Every run then deploys. The next tag
  that touches a watched path ships the change too.

> **Warning.** Never re-run an old tag after a newer one exists: it can replace newer code with older.

Three behaviours worth knowing, each covered by a step test:

- **The first tag never skips.** With no earlier tag there is nothing to diff, so it deploys.
- **Any one path changing deploys.** The skip needs *all* of them unchanged.
- Blank and padded lines in the block scalar are ignored, not treated as paths.

The checkout is unconditionally `fetch-depth: 0`. Making the depth depend on `watch_paths`
would leave the skip quietly wrong for anyone who set it — a shallow clone has no previous
tag, so every run would look like a first release.

## Build cache

A GitHub Actions cache entry written by any run on the default branch (for example a dispatched rehearsal, or any other workflow that runs on the default branch or the release ref and writes the same cache key or scope, such as a test job or one triggered by `pull_request_target`, `issue_comment` or `workflow_run`) is restored by the next real deploy. That deploy is the job that ships what it builds, and it holds the Cloudflare API token, so a poisoned entry ends up in production (cache poisoning). The default is therefore off; the cost is slower builds. With it off, setup-node runs with `package-manager-cache: false`. Set `build_cache: true` to restore it, only if you accept that risk, and after checking every workflow that writes to that cache key or scope on the ref the deploy reads.

Example: `with: { build_cache: true }` for a worker whose `package.json` `packageManager` names npm.

## Copy-paste: deploy a worker on every release tag

```yaml
name: Deploy files worker

on:
  push:
    tags: ['v*.*.*']
  workflow_dispatch:
    inputs:
      tag:
        description: 'Existing vX.Y.Z tag to re-deploy'
        required: true
        type: string

permissions:
  contents: read

jobs:
  deploy:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloudflare-worker.yml@v8.10.0
    with:
      worker_directory: cf-worker-files
      worker_name: <service>-files-cdn
      ref: ${{ inputs.tag }}
      require_semver_ref: true
      watch_paths: |
        cf-worker-files/
        .github/workflows/deploy-files-worker.yml
      test_command: npm test
      smoke_url: https://files.example.com/healthz
      summary_notes: |
        - Route: files.example.com/*
        - Bucket binding: FILES_BUCKET
        - Signing secrets are rotated by `rotate-signing-secret.yml`.
    secrets:
      cloudflare_api_token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
      cloudflare_account_id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
```

`ref: ${{ inputs.tag }}` is empty on a tag push, which is exactly right — the workflow then
falls back to the ref that triggered the run.

**Started only on the base branch with a tag input** (no tag push), `ref: ${{ inputs.tag }}` is required:
without it the workflow falls back to the branch name, and `require_semver_ref` refuses the run.

With `github_environment` and only a `v*` rule, a manual run of this example from `main` is refused, because
the rule reads the ref that started the run, not `ref`. See
[Running in a GitHub Environment](#running-in-a-github-environment).

## Running in a GitHub Environment

Use `github_environment` when the Cloudflare token is kept in a GitHub Environment of the repository that
calls, so that its branch or tag rule, and on some plans its reviewers and wait timers, apply to the deploy. A job that `uses:` a workflow
cannot declare `environment:` itself, so the called job does. The Environment is always one of **the
repository that calls**, never of this one. The same input exists on
[`deploy-cloud-run`](deploy-cloud-run.md#running-in-a-github-environment), where the rules below are
explained in full.

```yaml
jobs:
  deploy-stage:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloudflare-worker.yml@<tag>
    with:
      worker_directory: worker
      wrangler_environment: staging
      github_environment: stage
    secrets:
      cloudflare_api_token: ${{ secrets.STAGE_ONLY_CLOUDFLARE_TOKEN }}  # this name exists only in the Environment
```

**Two inputs, two meanings.** They may hold equal values, and that is normal; nothing refuses it.

| Input | What it picks |
|---|---|
| `wrangler_environment` | a section of `wrangler.toml` (`wrangler deploy --env`): which worker, bindings and routes are deployed |
| `github_environment` | where the job runs: which GitHub Environment's secrets, reviewers and branch rules apply |

- **Empty (the default) = today's behaviour, exactly.** The job runs in no Environment. The job gets `null`,
  not an empty name, because GitHub does not document what an empty name does.
- **The branch or tag rule is compared with the ref that started the run, not with the code deployed.** Both
  workflows take a `ref` input, so a run started from an allowed `main` can deploy any ref. A release by tag
  needs a tag rule such as `v*`, and with only that rule a run dispatched from `main` is refused. Start it
  from the tag: `gh workflow run <caller-workflow>.yml --ref vX.Y.Z`.
- **Create the Environment first, with its rule** ([repos-environments](repos-environments.md)). GitHub
  creates a missing or mistyped Environment with no rule and no secret, and this workflow does not check:
  the Environment exists by the time a step runs. What follows depends on the secret's name. Keep the token only in the Environment, under a name that no repository or organisation secret has. If one has that name, it can be used instead, and the deploy goes green with no reviewer and no branch rule (GitHub's precedence rule says the Environment's value wins only when it exists; this was not run). With no such secret, the token is empty and the deploy fails at Cloudflare's login, which is safe.
- **GitHub's own deployment record is switched off** (`deployment: false`, as on `deploy-cloud-run`). An
  Environment with a *custom protection-rule app* does not work with it: GitHub's documentation calls the two
  "not compatible", and the job fails.
- **Reviewers and wait timers** are available only for public repositories on GitHub Free, Pro and Team
  (GitHub's documentation), and [repos-environments](repos-environments.md) sets a branch or tag rule, not
  reviewers. Where they exist, they apply before any step. The job-level `if:` that skips bot pushes is evaluated
  first, so a skipped job asks nobody. But `watch_paths` is read inside the job: an approval is asked even when
  `watch_paths` would then skip the deploy.

**No OIDC login is possible here.** This workflow grants only `contents: read`, so the job can ask for no
identity token in any Environment. It needs a stored token, which is what `cloudflare_api_token` is.

**Secrets arrive, variables do not.** The caller passes each secret by name, and GitHub documents that a secret
passed by name arrives from the Environment even if it exists nowhere else. That is documented by GitHub, not
run by us for this workflow. `cloudflare_api_token` is `required: true`, which checks only that the caller
passes it, not that it has a value: an empty one fails at Cloudflare's login, not at the call. A `vars.X` under
`with:` is read in the calling job, which is in no Environment, so it never comes from the Environment's
variables. The account id is a secret here, so it can live in the Environment.

**A dry run does not check the token.** In wrangler 4.42.0, read in its source, the login check is skipped
under `--dry-run`, so a `dry_run: true` call is green with an empty token. The caller's lockfile picks the
wrangler version, so for other versions this is expected, not read. Prove a token with a real deploy, `dry_run: false` and `watch_paths` empty,
since a skipped deploy is also green without reading the token.

**The `watch_paths` trap.** A refused deploy is not remembered: see [`watch_paths`](#watch_paths--skip-a-deploy-that-would-change-nothing)
for the two ways out.

## Concurrency

`cf-worker-deploy-<worker>-<env>`, **without** `cancel-in-progress`. Unlike a Pages build,
cancelling here can interrupt wrangler mid-upload and leave the worker running against a
half-applied set of bindings. A queued second deploy costs a minute; a half-applied one
costs an incident.

With `github_environment` set, a run waiting for approval holds the group (inferred, not observed). The next
run waits behind it, and a third cancels the second, since a group keeps one pending run. That can lose a
deploy: `v1.2.4` waits for approval, `v1.2.5` (it changes the worker) is pending, and `v1.2.6` cancels it. Then
`v1.2.6` compares itself with `v1.2.5`, sees no change, and skips, green. The change in `v1.2.5` never ships
(inferred from GitHub's concurrency rules, not observed). Approve or reject a waiting run before pushing the
next tag.

## Notes

- Bot-authored pushes (`dependabot[bot]`, `renovate*`) are skipped — they cannot hold deploy
  credentials, so the run would fail confusingly rather than usefully.
- `test_command` is the only gate between a bad handler and production: a worker has no
  staging environment unless you build one with `wrangler_environment`.
