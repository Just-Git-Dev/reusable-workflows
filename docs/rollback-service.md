# rollback-service

Roll a running service **back** onto an **already-built, previously-shipped** image
(by tag or digest) — **no rebuild, no retag**. The out-of-band "stop the bleeding"
bridge from [release-process.md](release-process.md).

It is deliberately **separate from `promote-image`**. The promote flow is
forward-only and immutable-tag driven; a fast rollback is a temporary *backward*
artifact move, so mixing the two would corrupt that invariant. This workflow only
buys time — **the permanent fix is always `git revert` + a new linear tag through
`promote-image`.**

> **This workflow cannot run in a GitHub Environment**, in either mode. It has no `github_environment`
> input. So it is not for a job whose sign-in account accepts an Environment only. To roll back an image
> there, use
> [deploy-cloud-run](deploy-cloud-run.md#a-release-deploy-started-on-the-base-branch) with `image`.

## Two modes

| `mode` | What it does | Secrets |
|---|---|---|
| `image` (default) | Rolls the service onto an already-built image by tag or digest. The new revision keeps the **current** bundle pin. | Runs **old code with the newest secrets**; the summary says so. |
| `to_revision` (Cloud Run only) | Shifts 100% of traffic back to an existing revision (`to_revision: <name>`). Image, env and the pinned bundle version come back together. | Refuses first if that revision's pinned `<deployable>-env:<N>` is no longer ENABLED. |

`to_revision` is the rollback the [pin refusal](runtime-config.md) guards. Before any traffic or
update call it reads the target revision's mounted version of `bundle_secret` and checks that
version's state. If it is not ENABLED the job fails and changes nothing:

```
::error::rollback refused: revision <r> pins <d>-env:<N>, which is DISABLED; only the two newest revisions' pins stay enabled.
```

To roll that far back, re-enable the version by hand
(`gcloud secrets versions enable N --secret <d>-env`) and re-run. `mode=to_revision` with an empty
`bundle_secret` is refused (exit 2, "Nothing was changed"). The check is skipped, with a notice, only
when the target revision mounts no version of the given secret.

"Mounted" follows [deploy-cloud-run § Pinning the bundle](deploy-cloud-run.md#pinning-the-bundle):
only a volume named in a container's `volumeMounts`, or an env `secretKeyRef`, carries the version.
A volume on `bundle_secret` with no mount is ignored with a `::warning::` naming it and the
`--remove-volume` fix, so the check never reads a stale version. If the revision mounts two
different versions, the rollback is refused, naming both, and nothing is changed. A manual `update-traffic` in the Cloud
Console cannot be guarded by any workflow.

## When to use it

- **Incident response.** Prod (or stage) is serving a bad release; get a prior
  prod-proven image live in seconds while you prepare the real fix.
- Roll a service to any image already in Artifact Registry, by `vX.Y.Z` tag or by
  immutable `sha256:` digest (digest is the safest target).

For the forward promotion path, use [`promote-image`](promote-image.md).

**A rollback never runs a migration.** The database stays at the newer schema while
the older image serves. That is safe only if every migration stays usable by the
previous image ("expand now, contract later"). Add a column, or make a change the
previous version tolerates. Drop or rename a column one release later, once no
running version reads the old name. Example: v1.5 adds `phone`, copies the values,
writes both columns and reads `phone`, falling back to `legacy_phone` when it is
empty (rows the old image created during the roll); v1.6 copies again (values the
old image changed during the roll), then stops reading and writing `legacy_phone`;
v1.7 drops it. This covers a rollback of ONE release; a target further back may meet a
schema it cannot use. After a drop that skipped this step, a rollback goes green
and then serves errors. See
[`run-db-job`](run-db-job.md) for the migrate Job that runs before each forward deploy.

## No pin / freeze — by design

This stack is **push-based**: Cloud Run and GKE hold the image they were rolled onto
— no reconciler (Argo/Flux) re-derives "latest tag", so nothing autonomously undoes
a rollback. The only re-clobber risk is a human *manually re-promoting the bad tag*
mid-incident; if that ever needs guarding, quarantine the specific bad artifact in
`promote-image` (see `TODO.md`) rather than freezing all promotion. So this workflow
sets **no pin**, and there is no unpin lifecycle to manage.

## Caller owns the trigger

Like every reusable here, this declares only `workflow_call`. Wire it to a manual
`workflow_dispatch` (the usual choice — a human decides to roll back):

```yaml
name: Rollback prod
on:
  workflow_dispatch:
    inputs:
      rollback_tag:    { description: 'prior vX.Y.Z to roll to', required: false }
      rollback_digest: { description: 'or a sha256: digest',      required: false }
      commit_sha:      { description: 'source commit of that image', required: false }
      reason:          { description: 'incident ref',              required: false }
```

## Inputs

| Name | Default | Notes |
|---|---|---|
| `gcp_region` | (req) | GAR host region + Cloud Run region default |
| `image_registry` | `''` | full GAR host; empty ⇒ `<gcp_region>-docker.pkg.dev` |
| `gar_project` / `gar_repo` / `image_name` | (req) | image path; `image_name` may contain slashes |
| `mode` | `image` | `image` \| `to_revision` (see "Two modes"); `to_revision` needs `deploy_target: cloud-run` |
| `to_revision` | `''` | revision name to shift traffic back to; required for, and only valid with, `mode: to_revision` |
| `bundle_secret` | `''` | `<deployable>-env` secret whose pinned version the pin check reads (`to_revision` only); empty ⇒ no check |
| `rollback_tag` | `''` | `mode: image`: tag to roll back TO — **exactly one** of tag/digest |
| `rollback_digest` | `''` | `mode: image`: `sha256:…` to roll back TO (immutable, safest) — **exactly one** of tag/digest |
| `commit_sha` | `''` | source commit of the rolled-to image; stamped + recorded so forward-only stays accurate. Strongly recommended; empty ⇒ no stamp/record |
| `reason` | `''` | incident ref, shown in summary + Deployment |
| `environment` | `production` | GitHub Deployment environment name |
| `record_github_deployment` | `true` | record a Deployment (+success) as the env's live-commit marker; needs `deployments: write` + a `commit_sha` |
| `deploy_target` | (req) | `gke` \| `cloud-run` — no `none`, a rollback must roll |
| `wif_provider` / `service_account` | `''` | keyless WIF; empty `wif_provider` ⇒ key-based auth |
| `cluster_project` / `cluster_name` / `cluster_location` | — | GKE target |
| `namespace` / `svc_name` | — | GKE workload + container name. Required when `deploy_target` is `gke` (the validate step refuses an empty one before anything is written). Under Helm, `svc_name` may be empty when `helm_release` is set |
| `workload_type` / `deploy_method` | `deployment` / `kubectl` | `deployment`\|`cron`; `kubectl`\|`helm` |
| `helm_chart` / `helm_release` / `helm_values_path` / `helm_extra_args` | — | helm only |
| `app_version` | `''` | kubectl/deployment: `set env APP_VERSION=…` after the roll |
| `run_project` / `run_region` / `run_service` | `gar_project` / `gcp_region` / — | Cloud Run target |
| `rollout_timeout_seconds` | `300` | `deploy_target: gke`: longest wait for the rolled-to pods to come up, in seconds. `0` = do not wait: green with a warning, nothing is ever put back. A healthy service that needs longer than this must raise it. See [What a green run means](#what-a-green-run-means) |
| `undo_on_failure` | `true` | `deploy_target: gke`, **kubectl only.** When the rollout is proven failed, put back the version the rollback was leaving. `false` = go red and leave the workload as it is. No effect on helm |
| `dry_run` | `false` | print the roll commands without executing |

## Auth

Identical to `promote-image`: set `wif_provider` + `service_account` for keyless WIF,
or leave `wif_provider` empty for key-based auth.

| Secret | Format | When required |
|---|---|---|
| `registry_credentials` | GCP SA-key JSON | key-based, `mode: image` only: authenticates `container images describe` (the image-exists check) |
| `cluster_credentials` | GCP SA-key JSON | key-based: authenticates the GKE/Cloud Run roll (may equal `registry_credentials`) |

## Live-commit stamping

On the roll, when `commit_sha` is set, the source commit is stamped onto the service
so forward-only (in `promote-image`) can read back "what is live" after the rollback:

- **Cloud Run** — (`mode: image` only; a traffic shift creates no revision to label) a resource label `jgd_commit=<sha>` (label keys are slash-free).
- **GKE** — (kubectl only) an annotation `jgd.dev/commit=<sha>` on the workload. It
  means **the last commit a run proved live** and is written only after the rollout is
  confirmed. No guard reads it.
- **GitHub Deployment** — a `success` deployment on `<commit_sha>` for `environment`
  (the second, git-native record; disable with `record_github_deployment: false`).
  On GKE it is written only after the rollout is confirmed.

Without `commit_sha` the roll still happens, but nothing is stamped/recorded — so the
next forward-only check has no accurate "live" baseline. Pass it whenever you can.

## Example — roll a Cloud Run prod service back to a prior digest

```yaml
name: Rollback prod
on:
  workflow_dispatch:
    inputs:
      rollback_digest: { required: true }
      commit_sha:      { required: true }
      reason:          { required: false }

permissions:
  contents: read
  id-token: write
  deployments: write

jobs:
  rollback:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/rollback-service.yml@v8.7.0
    with:
      gcp_region: asia-southeast1
      gar_project: <consumer-C-project-id>
      gar_repo: backend
      image_name: gateway
      rollback_digest: ${{ github.event.inputs.rollback_digest }}
      commit_sha: ${{ github.event.inputs.commit_sha }}
      reason: ${{ github.event.inputs.reason }}
      environment: production
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}
      deploy_target: cloud-run
      run_service: gateway
```

## Example — key-based GKE rollback to a prior tag

```yaml
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/rollback-service.yml@v8.7.0
    with:
      gcp_region: ${{ vars.CLUSTER_REGION }}
      image_registry: ${{ vars.IMAGE_REGISTRY }}
      gar_project: ${{ vars.REGISTRY_PROJECT }}
      gar_repo: ${{ vars.REGISTRY_REPO }}
      image_name: api
      rollback_tag: v1.2.1
      commit_sha: ${{ github.event.inputs.commit_sha }}
      deploy_target: gke
      cluster_project: ${{ vars.CLUSTER_PROJECT }}
      cluster_name: ${{ vars.CLUSTER_NAME }}
      cluster_location: ${{ vars.CLUSTER_REGION }}
      namespace: ${{ vars.PROD_NAMESPACE }}
      svc_name: api
      app_version: v1.2.1
    secrets:
      registry_credentials: ${{ secrets.PROD_DEPLOY_KEY }}
      cluster_credentials: ${{ secrets.PROD_DEPLOY_KEY }}
```

## What a green run means

For `deploy_target: gke`, green means the rolled-to version is live and was seen
healthy,
except in the cases below that say otherwise. The cluster accepting the change is not
enough. Full detail: [`roll-k8s-workload`](roll-k8s-workload.md).

- **kubectl, Deployment:** the image is changed (and `APP_VERSION`), the run waits up
  to `rollout_timeout_seconds` for the rollout to finish, then checks the workload
  still holds the rollback target. Only then are the annotation and the GitHub
  Deployment record written.
- **helm:** `helm upgrade` runs with `--wait`. Green means Helm reported every resource
  ready and this run's release revision is the live one.
- **kubectl, CronJob:** the image is updated. No pod starts until the next scheduled
  run, so there is nothing to wait for.
- **`rollout_timeout_seconds: 0`**, or `--wait=false` / `--wait=hookOnly` in
  `helm_extra_args`: no wait. Green with a warning, "rollout not verified".
- **A Deployment with zero replicas:** green with a warning. No pod started.
- **`dry_run`:** nothing changes.

**Readiness probes.** Without a readiness probe, a pod is ready as soon as its
container starts. A container that starts and then crashes can still pass. Add a
readiness probe so "ready" means "working".

**A slow service.** The default wait is 300 seconds. A healthy service that needs
longer is treated as failed (and, on kubectl, put back). Raise
`rollout_timeout_seconds` to cover its real start-up time. The wait also stops early
if the job's `timeout_minutes` is nearly used up; raise `timeout_minutes` then.

## What a red run leaves behind

A rollback is undone like any other deploy. A red run never writes the annotation or
the GitHub Deployment record, so both still name the last commit a run proved live.

| What happened | Workload afterwards |
|---|---|
| **kubectl Deployment:** the rolled-to pods did not come up, the workload was running before, and `undo_on_failure` is `true` | The version the rollback was leaving is put back, at full capacity. The run stays red. It is **not** on the rollback target |
| **kubectl:** the live version was already failing to come up, and the rollback target fails too | Nothing is put back. The workload stays on the rollback target, which did not start |
| **kubectl:** the undo was not applied, or the old values are back but not seen healthy in time | The rollback target (not applied) or the earlier values (health unknown). The message says which |
| **kubectl:** nothing is put back because `undo_on_failure` is `false`, the wait was cut short by `timeout_minutes`, or another change reached the Deployment during the run | As the run left it. The message names the reason and prints a by-hand command |
| **kubectl:** another change landed while this one waited, a second rollback included | That change, untouched by this run |
| **helm:** any failure | Not rolled back. The log prints the exact `helm rollback <release> <revision> --namespace <ns> --wait` command and does not run it |
| The wait could not confirm the result (for example a missing permission) | The rollback target |
| The Deployment is paused, unreadable, or the Helm release is busy | Unchanged. The run stops before any change |
| The job is cancelled during the wait | The rollback target. Nothing is put back |

The two messages specific to a rollback:

- Live version running, target cannot start: "The rollback target `<V1>` did not
  start. The workload was put back to `<V2>`, the version this rollback was meant to
  replace. It is NOT on the rollback target."
- Live version already failing, target fails too: the message says the workload is on
  the rollback target, which did not start, and that the version before it was
  already failing. There is no working version to put back.

Things to know:

- The usual case for a rollback is the second one: the live version is failing to come
  up, so nothing is put back if the target fails too.
- The undo puts back the image and `APP_VERSION` only, in one step, and only if the
  workload still holds what this run set. It never touches someone else's change.
- The undo restores image *references*. If a mutable tag was re-pushed since, the
  earlier tag may now point at new content. A digest target is exact.
- A by-hand `kubectl set image` restores the image but not `APP_VERSION`.
- Under a `Recreate` strategy the old pods stop first, so the service is down until
  the undo's pods are ready.

## Cluster permissions

For `deploy_target: gke` the deployer needs these rights in the namespace. There is no
permission pre-check, and a rollback is never stopped by one: a missing right shows up
after the change, as a red run that could not confirm the result.

| For | Rights |
|---|---|
| Changing the workload, the annotation, the undo | `get`, `patch` on deployments (and cronjobs) |
| Waiting on a Deployment (new) | `list`, `watch` on deployments |
| Failure output (new; a refusal only shortens the output) | `list` on replicasets, pods and events |
| helm `--wait` (new) | read access to every kind the chart creates, **including ReplicaSets** |

A helm deployer that works today can go red until it may read ReplicaSets. The
alternative is `--wait=false` in `helm_extra_args`, which turns the wait off.
Google's predefined `roles/container.developer` holds all of these.

## Dry run

`dry_run: true` prints the exact roll command without executing it and skips the
Deployment record — the roll is a mutation, honouring the repo convention that every
mutating workflow has a safe plan mode.

## Concurrency

Keyed on `deploy-<gar_project>-<image_name>-<environment>` with
`cancel-in-progress: false` — serialized against other rollbacks (and, once it
adopts the same key, normal promotion) for the same target so the last write wins.
