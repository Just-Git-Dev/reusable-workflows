# run-db-job

Create-or-update a **Cloud Run Job** from an **already-built** image, then execute it
and wait for it to finish. No build, no push — the image must already exist in
Artifact Registry.

The batch counterpart to [`deploy-cloud-run`](deploy-cloud-run.md): same image, same
`gcloud`/WIF plumbing, but the resource is a Job (runs to completion, then exits)
rather than a Service (stays up serving traffic).

## When to use it

- **Schema migrations before a service roll** — the canonical case. Run the Job, wait
  for exit 0, and only then let the new revision go live, so the app never sees a
  schema it predates.
- **One-shot backfills, seeders, reconciliation sweeps** — anything that shares the
  app image and picks its mode from container args.
- **Defining a Job that something else triggers** (Cloud Scheduler, Eventarc). Set
  `execute: false` to converge the definition without running it.

For rolling a *service*, use [`deploy-cloud-run`](deploy-cloud-run.md). For retagging
an image between environments, [`promote-image`](promote-image.md).

## Create-or-update, then execute

The Job definition is converged idempotently — `gcloud run jobs describe` decides
between `create` and `update`, so neither the first run in a fresh project nor a
re-run needs a bootstrap step.

### What an update keeps and what it replaces

The converge is **not fully declarative**: an input you leave empty is *omitted*, not
sent empty, so the result depends on whether the Job already existed.

| Input | Given, Job exists (`update`) | Empty, Job exists (`update`) | Job missing (`create`) |
|---|---|---|---|
| `env_vars` | `--set-env-vars`: **replaces every env var** on the Job; one not listed is removed | flag omitted: the Job's current env vars are **kept** | only the listed vars |
| `set_secrets` | `--set-secrets`: **replaces every secret ref** on the Job | kept | only the listed refs |
| `args` | replaced | kept (`--args=` would clear them, so it is never sent) | image entrypoint decides |
| `runtime_service_account` | replaced | kept | the project's **default** compute SA |
| `image`, `cpu`, `memory`, `max_retries`, `task_timeout` | always sent, so always set | (these always have a value) | set |

Two consequences:

- **List every env var on every run.** Passing only the one var you are changing
  removes all the others from the Job. There is no merge mode (`--update-env-vars`) here.
- **Emptying an input does not remove the setting.** To drop every env var from an
  existing Job, clear it by hand (`gcloud run jobs update <job> --clear-env-vars`) or
  pass the flag through `job_flags`. Otherwise a Job created by hand or by an older
  caller keeps settings that this caller never sends. Set `runtime_service_account`
  explicitly, so a first run in a fresh project does not land on the default SA.

Execution then runs with `--wait`. **A non-zero task exit fails the workflow**, which
is the whole point: a caller gating a service roll on `needs:` must not proceed past a
broken migration.

On failure the workflow prints the execution's status and a Logs Explorer link before
exiting, because `gcloud run jobs execute` reports only that the execution failed and
not why.

> **Make sure your task actually logs to stdout/stderr.** A batch binary wired to a
> discarded logger produces a failed execution with an empty log — indistinguishable
> from a silent crash, and expensive to debug. This has bitten a caller before
> (`<consumer-B-org>/api` v0.0.7, ~1h lost to a silent `migrate` exit).

## Ordering is the caller's job

This workflow does one thing. Sequencing — migrate Job first, service second — is
expressed in the caller with `needs:`, the same way pre-deploy gates already are:

```yaml
jobs:
  migrate:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/run-db-job.yml@v8.10.0
    # ...
  api:
    needs: migrate
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    # ...
```

## No live-commit stamping — deliberate

Unlike `deploy-cloud-run` / `promote-image` / `rollback-service`, this records no
`jgd_commit` label and no GitHub Deployment. Forward-only (see
[release-process.md](release-process.md)) is defined per **environment**, and an
environment's live commit is what its *services* are serving. A Job is a one-shot
task, not a thing that is "live", so stamping one would put a second, conflicting
answer into the baseline the forward-only guard reads back.

This holds with `github_environment` set as well: GitHub would normally write a deployment for a job that
runs in an Environment, and that is switched off.

## Inputs

| Name | Default | Notes |
|---|---|---|
| `gcp_project` | (req) | Project owning the Cloud Run Job |
| `gcp_region` | `asia-southeast1` | Job region |
| `wif_provider` | (req) | Workload Identity Federation provider resource name |
| `service_account` | (req) | Releaser SA to impersonate via WIF |
| `job` | (req) | Cloud Run Job name |
| `image` | (req) | Fully-qualified image ref. Typically the `image` output of a `deploy-cloud-run` build. A digest reference (`…@sha256:…`) works too, from any project's registry, and cannot move: see [Run the exact image that was built](#run-the-exact-image-that-was-built) |
| `github_environment` | `''` | **added in v8.2.0.** The GitHub Environment of the calling repo the job runs in. Empty = none, as today. It has nothing to do with `env_vars`. See [Running in a GitHub Environment](#running-in-a-github-environment) |
| `args` | `''` | Container args, gcloud's comma-delimited list (e.g. `migrate`). Empty ⇒ flag omitted, image entrypoint decides |
| `runtime_service_account` | `''` | SA the **task** runs as. Distinct from `service_account`, which is the deployer. Empty ⇒ project default |
| `env_vars` | `''` | Passed verbatim to `--set-env-vars`, which **replaces** all of an existing Job's env vars; empty keeps them. See [What an update keeps and what it replaces](#what-an-update-keeps-and-what-it-replaces). Use gcloud's custom-delimiter form for values containing commas: `^\|^K=V\|K2=V2` |
| `set_secrets` | `''` | Passed verbatim to `--set-secrets` (e.g. `/secrets/app.env=app-secrets:latest`) |
| `cpu` | `1` | Task CPU |
| `memory` | `512Mi` | Task memory |
| `max_retries` | `1` | Retries before the task is marked failed |
| `task_timeout` | `600s` | Per-task timeout |
| `job_flags` | `''` | Escape hatch: extra `gcloud run jobs create/update` flags, **one per line**. Spaces within a line are preserved |
| `execute` | `true` | Execute after converging. `false` converges the definition only — for Scheduler/Eventarc-triggered Jobs |
| `dry_run` | `false` | Print the commands without executing them |
| `timeout_minutes` | `20` | Job timeout |

### Outputs

| Name | Notes |
|---|---|
| `execution` | Name of the execution that ran, or empty when `execute: false` / `dry_run` |

## Auth

Keyless only — WIF, consistent with `deploy-cloud-run`. The releaser SA needs
`roles/run.developer` on the project (create/update/execute Jobs) and
`roles/iam.serviceAccountUser` on `runtime_service_account` when one is set.

### Running in a GitHub Environment

> **Added in v8.2.0.**

`github_environment: stage` runs this workflow's job in the calling repo's Environment `stage`, for an account
that accepts a login only from there. It is the same input, with the same rules and the same form, as in
[deploy-cloud-run](deploy-cloud-run.md#running-in-a-github-environment). Empty = no Environment, the same login
token and no deployment, exactly as today. This workflow takes no secret, so the question of whether an
Environment's secrets arrive does not come up.

It is the Environment of the GitHub job. It sets nothing on the Cloud Run Job.

### Run the exact image that was built

After a build in another project, pass the digest (the `image_digest` output is added in v8.2.0):

```yaml
      image: asia-southeast1-docker.pkg.dev/my-project-registry/backend/api@${{ needs.build.outputs.image_digest }}
```

Put this job between the two calls of
[Build in one project, deploy in another](deploy-cloud-run.md#build-in-one-project-deploy-in-another), with
`gcp_project` set to the target project. The migration then runs from the same bytes as the service.

## Example — migrate Job gating a service roll

Mirrors the build-once model: `deploy-cloud-run` publishes the image, the Job runs
against it, and the service rolls only if the Job exits 0.

```yaml
name: Deploy
on:
  push:
    tags: ['v*.*.*']

permissions:
  contents: read
  id-token: write

jobs:
  build:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    with:
      build_only: true
      gcp_project: <consumer-B-project-id>
      gar_repo: backend
      image_name: app
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}

  migrate:
    needs: build
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/run-db-job.yml@v8.10.0
    permissions:
      contents: read
      id-token: write
    with:
      gcp_project: <consumer-B-project-id>
      job: <service>-migrate
      image: ${{ needs.build.outputs.image }}
      args: migrate
      max_retries: 0
      runtime_service_account: <service>-api-run@<consumer-B-project-id>.iam.gserviceaccount.com
      env_vars: ^|^APP_ENV=prod|CMD_LOGS_FILE=/dev/stderr|DB_HOST=${{ vars.DB_HOST }}
      set_secrets: /secrets/app.env=app-secrets:latest
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}

  api:
    needs: [build, migrate]
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    # ... rolls the service, only reached if migrate exited 0
```

**Run the migrate Job on every release; don't skip it when `migrations/` is unchanged.**
A `git diff` gate only looks at the commit range. A fresh environment, or one that
missed a release, still has migrations to apply, and the diff never sees them. The
Job is also where the ledger check below runs. Skipping it would save only the Job's
cold start.

Recommended for a migrate Job:

- **`max_retries: 0`.** The default is 1. A migration that failed usually fails
  again, and with some runners the retry also finds the migration lock still held.
- **Check the ledger against the image after migrating.** The entrypoint compares the
  migrations recorded as applied with the migrations compiled into the same image,
  as sets (not highest against highest). It fails when one is missing: either the DB
  is behind, or there is a gap below the highest applied version that the runner will
  never fill. It only warns when the DB holds versions the image does not know. That
  happens when an older release goes out again through this same pipeline (the
  previous tag re-run), and that deploy should still go through.
- **Keep secrets out of `env_vars`.** Values passed there are stored in plain text on
  the Job and printed by `dry_run`. Pass secrets through `set_secrets` (Secret Manager).
- **Keep every migration usable by the previous image** (expand now, contract later).
  [`rollback-service`](rollback-service.md) never runs this Job.

## Example — converge a Scheduler-triggered Job without running it

```yaml
  nightly-reconcile:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/run-db-job.yml@v8.10.0
    with:
      gcp_project: <consumer-B-project-id>
      job: nightly-reconcile
      image: ${{ needs.build.outputs.image }}
      args: reconcile
      execute: false          # Cloud Scheduler triggers it, not this workflow
      task_timeout: 1800s
      job_flags: |
        --parallelism=1
        --tasks=1
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}
```

## Dry run

`dry_run: true` prints the exact `gcloud` commands without executing them, honouring
the repo convention that every mutating workflow has a safe plan mode. Nothing is
created, updated or run, and `execution` comes back empty.

## Concurrency

Keyed on `run-db-job-<gcp_project>-<gcp_region>-<job>` with `cancel-in-progress: false`.
Two releases racing the same migration Job serialize rather than interleave — Cloud Run
would otherwise happily start a second execution while the first is mid-migration.

## Test cases for v8.2.0

In `tests/run_deploy_split_tests.py`, shared with [deploy-cloud-run](deploy-cloud-run.md#test-cases-for-v820):

1. `github_environment` is an optional string with default `''`, and the job's `environment:` is the shared
   expression, character for character.
2. Left empty, nothing else in the file differs from v8.1.0: same permissions, concurrency key and commands.
3. A digest reference in another project's registry reaches `--image` unchanged, on create and on update.

## Testing note

The logic here is inline `bash` (as it must be — `actions/checkout` inside a reusable
workflow checks out the **caller's** repo, so a `scripts/*.sh` shipped from here would
not exist at runtime). It is covered by `actionlint`'s shellcheck pass in CI. The
fixture harness in `tests/` reaches embedded Python only, so it does not apply; see
`TODO.md` for the open item on executing `run:` bodies against a stubbed env.
