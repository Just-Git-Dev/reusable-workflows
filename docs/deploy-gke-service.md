# deploy-gke-service

Build a container, push it to Artifact Registry (gha-cached), and roll a GKE
workload onto it — via `kubectl set image` or `helm upgrade`. **This is the
Just-Git-Dev replacement for `zopsmart/workflows` stage/prod-deploy on GKE.**

Two fixes over the external system:

- **Keyless WIF** (`wif_provider` + `service_account`), no stored SA JSON key.
  (Callers still on an SA-JSON key can bridge via
  [`deploy-cluster-keyed`](deploy-cluster-keyed.md) until the deployer SA is
  federated.)
- **SHA-pinned and versioned here**, instead of floating on an external
  `zopsmart/workflows@main` that mints cluster creds.

## What stays in the caller

- **Monorepo change-detection** — keep it in `on.paths` (e.g. `backend/worker/**`).
  This workflow deploys one service; the caller decides *when* to run it.
- **Pre-deploy tests / preflight gates** — separate caller jobs gating via `needs:`.

## Inputs (no secrets — WIF is keyless)

| Name | Default | Notes |
|---|---|---|
| `gcp_region` | (req) | Artifact Registry host region |
| `gar_project` | `cluster_project` | project owning the GAR repo |
| `gar_repo` / `image_name` | (req) | `image_name` may contain slashes (e.g. `staging/api`) |
| `image_tag` | `''` | empty ⇒ commit SHA. Names starting with `k<digits>-`, `proven-` or `noworkload-` are reserved and refused. |
| `wif_provider` / `service_account` | (req) | keyless WIF |
| `cluster_project` / `cluster_name` / `cluster_location` | (req) | GKE target |
| `namespace` | (req) | k8s namespace |
| `svc_name` | (req) | workload **and** container name (`kubectl set image svc=image`) |
| `workload_type` | `deployment` | `deployment` \| `cron` |
| `deploy_method` | `kubectl` | `kubectl` \| `helm` |
| `context` / `dockerfile` / `platforms` / `build_args` | `.` / `Dockerfile` / `linux/amd64` / `''` | build |
| `provenance` / `sbom` | `mode=min` / `false` | `docker/build-push-action` values — reproduce buildx's own default, stated here so they survive an action bump |
| `helm_chart` / `helm_release` / `helm_values_path` / `helm_extra_args` | — / `svc_name` / — / — | helm only |
| `app_version` | `''` | kubectl/deployment: `set env APP_VERSION=…` after the roll |
| `dry_run` | `false` | build only, no push, `--dry-run` on kubectl/helm |
| `rollout_timeout_seconds` | `300` | longest wait for the new pods to come up, in seconds. `0` = do not wait: the run is green with a warning, and nothing is ever put back. A healthy service that needs longer than this must raise it. See [What a green run means](#what-a-green-run-means) |
| `undo_on_failure` | `true` | **kubectl only.** When the rollout is proven failed, put the earlier image and `APP_VERSION` back. `false` = go red and leave the workload as it is. No effect on helm |
| `build_cache` | `false` | restore/save the BuildKit `type=gha` layer cache (scoped by `cache_scope`). Off by default — see [Build cache](#build-cache) |
| `docker_hub_fallback` | `true` | **added in v8.3.0.** If Buildx cannot be set up from Docker Hub, set it up from `mirror.gcr.io` instead, with a warning. `false` = fail as before. See [When Docker Hub is failing](#when-docker-hub-is-failing) |

## Google credentials file

The Google credentials file is moved out of the workspace before the image is built, so a Dockerfile cannot copy it into an image. The login step writes it into the workspace, which is the build context; the step "Move the Google credentials file out of the workspace" moves it to the runner's temp directory right after login and points the later `gcloud` steps at the new path. It does nothing when the login wrote no file.

## Build cache

A GitHub Actions cache entry written by any run on the default branch (for example a dispatched rehearsal, or any other workflow that runs on the default branch or the release ref and writes the same cache key or scope, such as a test job or one triggered by `pull_request_target`, `issue_comment` or `workflow_run`) is restored by the next real deploy. That deploy holds deploy credentials (`id-token: write`) and ships what it builds, so a poisoned entry ends up in production (cache poisoning). The default is therefore off; the cost is slower builds. With it on, the buildx step uses `cache-from`/`cache-to` `type=gha` scoped by `cache_scope`; with it off, neither is passed and `cache_scope` has no effect. Set `build_cache: true` to restore it, only if you accept that risk, and after checking every workflow that writes to that cache key or scope on the ref the deploy reads.

Example: `with: { build_cache: true, cache_scope: api }` for a service whose cache is only written by trusted runs.

## When Docker Hub is failing

**What the workflow does.** It sets up Buildx from Docker Hub, as before. If that step fails, it sets Buildx up a second time from `mirror.gcr.io`, Google's public copy of Docker Hub. The second step takes the builder image from the mirror and tells BuildKit to ask the mirror first for `docker.io` images. A third step prints a warning. The build step is not touched: one build, one push, one digest.

The second step runs only when the first one failed. On a run where Docker Hub answers, nothing changes.

Example of the warning line in a fallback run:

```
::warning::Buildx was set up from mirror.gcr.io because the first Buildx setup failed (see its error above; usually Docker Hub refusing pulls). docker.io base images come from the mirror for this run; a tag may be older than Docker Hub's.
```

The same text goes to the job summary. The first setup step's red error annotation stays on the run even though the job is green; that annotation is the first step's own error, the one the warning points to.

**What a fallback run means.** The builder image, the `# syntax=` frontend and every `docker.io` `FROM` come from Google's copy.

- A `FROM` pinned by digest is the same image either way.
- A `FROM` by tag gets whatever the mirror holds for that tag. Google says the cache is kept in sync and gives no number for how far it can lag, so the image may be older than the one on Docker Hub.
- Neither builder image is checked today: the check Buildx can make on the builder image is opt-in (`BUILDX_DEFAULT_POLICY`, unset here), so the Docker Hub one is not checked either. If Buildx turns that check on, a failed check would also start the fallback, and the job would boot the unchecked mirror copy. That image runs privileged on the runner and handles the build's secrets and the registry login. If you cannot accept that, turn the fallback off.

**Turn it off.** Pass `docker_hub_fallback: false`. The first setup step then fails the job as it did before the input existed. The default is `true`.

**What is not covered.** This does not fix every Docker Hub outage. These cases still fail:

- Docker Hub pulls in your own CI steps. Nothing in this workflow runs there.
- Service images in `ci-go` and `ci-node` (`postgres`, `mysql`, `redis`). The runner pulls them before any step.
- Setup passes, then Docker Hub refuses the build's own pulls. An outage can come and go within one job. The `FROM` pulls then fail as before, with no mirror: the mirror config is only on the second step.
- A push to Docker Hub, and private Docker Hub images. This workflow has no Docker Hub login, so a private Docker Hub `FROM` fails here with or without the fallback; in a fallback run its name also reaches Google, because BuildKit asks the mirror first.
- A setup failure that has nothing to do with Docker Hub now costs one more attempt. If the second setup works, the job goes on and the warning names the first setup's failure; if it fails too, the job fails.

## Example — kubectl (single-service GKE deploy)

```yaml
name: Deploy api
on:
  push:
    branches: [development]

permissions:
  contents: read
  id-token: write

jobs:
  deploy:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-gke-service.yml@v8.10.0
    with:
      gcp_region: asia-south1
      gar_project: zs-products
      gar_repo: zop-dev
      image_name: customs-staging/api
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GKE_DEPLOYER_SA }}
      cluster_project: zs-products
      cluster_name: internal-products
      cluster_location: asia-south1
      namespace: customs-staging
      svc_name: api
      build_args: |
        JAR_FILE=build/libs/app.jar
```

## Example — monorepo service (path-filtered in the caller)

```yaml
on:
  push:
    branches: [main, development]
    paths:
      - "backend/worker/**"
      - ".github/workflows/deploy-worker.yaml"

jobs:
  deploy:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-gke-service.yml@v8.10.0
    with:
      gcp_region: asia-southeast1
      gar_repo: backend
      image_name: worker
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GKE_DEPLOYER_SA }}
      cluster_project: consumer D
      cluster_name: geo-engine
      cluster_location: asia-southeast1
      namespace: staging
      svc_name: worker
      context: backend/worker
```

## Migration note

The external `zopsmart/workflows` system also does a few things this workflow
does not. Verified against its live callers (`zopsmart/*`, `quizzing-pro/*`),
here is where each lands in the JGD model:

| zopsmart capability | JGD home |
|---|---|
| Stage→prod **retag/promote** (no rebuild) | [`promote-image`](promote-image.md) |
| **Multi-registry** (ecr/acr/ghcr/…) + **multi-cloud** key-based deploy | [`deploy-cluster-keyed`](deploy-cluster-keyed.md) |
| Language auto-detect | dropped — use explicit `ci-go`/`ci-node` |
| Env-file → **ConfigMap** (change-routed, applied with `kubectl apply --force` — *not* a semantic diff) + config-only updates | Secret-Manager bundles (`sync-bundle-key`); see the GKE config note below |

Confirm each service's config source before cutting over, and migrate to WIF
(grant the deployer SA on the cluster) as part of the same PR.

**GKE config on Secret-Manager bundles.** Unlike Cloud Run (`--set-secrets`),
GKE has no native secret-mount, so a bundle needs a mechanism in-cluster
(External Secrets Operator, or an initContainer that pulls the secret). Plan
that per service; it does not need a new reusable.

## Live-commit stamping

The kubectl path stamps the built commit onto the workload as an annotation
`jgd.dev/commit=<sha>`. Read it as **the last commit a run proved live**: it is written
only after the rollout is confirmed (see below), and no guard reads it. The
[forward-only](release-process.md) check reads GitHub Deployments only. Set
`environment` (e.g. `staging`) to also record a **GitHub Deployment** on that commit
(best-effort; needs `deployments: write`, opt out with `record_github_deployment: false`).
That record is also written only after the rollout is confirmed. Helm-managed workloads
get the Deployment record but not the annotation (bake a `jgd.dev/commit` label into the
chart if you need it on the resource). Callers that set no `environment` are unaffected.

## What a green run means

Green means the new version is live and was seen healthy,
except in the cases below that say otherwise. The cluster accepting the change is not
enough. Full detail: [`roll-k8s-workload`](roll-k8s-workload.md).

- **kubectl, Deployment:** the workflow changes the image (and `APP_VERSION`), waits
  up to `rollout_timeout_seconds` for the rollout to finish, then checks that the
  workload still holds this run's image. Only then does it write the annotation and
  the GitHub Deployment record.
- **helm:** `helm upgrade` runs with `--wait`. Green means Helm reported every
  resource ready and this run's release revision is the live one.
- **kubectl, CronJob:** the image is updated. No pod starts until the next scheduled
  run, so there is nothing to wait for. The run is green and the summary says so.
- **`rollout_timeout_seconds: 0`**, or `--wait=false` / `--wait=hookOnly` in
  `helm_extra_args`: no wait. Green with a warning, "rollout not verified".
- **A Deployment with zero replicas:** green with a warning. No pod started, so the
  image is unproven.
- **`dry_run`:** nothing changes.

**Readiness probes.** A rollout is finished when Kubernetes calls the new pods ready.
Without a readiness probe, a pod is ready as soon as its container starts. A
container that starts and then crashes can still pass. Add a readiness probe so
"ready" means "working".

**A slow service.** The default wait is 300 seconds. A healthy service that needs
longer is treated as failed (and, on kubectl, put back). Raise
`rollout_timeout_seconds` to cover its real start-up time. The wait also stops early
if the job's `timeout_minutes` is nearly used up; raise `timeout_minutes` then.

## What a red run leaves behind

A failed rollout makes the run red. A red run never writes the annotation or the
GitHub Deployment record, so both still name the last commit a run proved live.

| What happened | Workload afterwards |
|---|---|
| **kubectl Deployment:** the new pods did not come up, and `undo_on_failure` is `true` | The earlier image and `APP_VERSION` are put back and healthy. The run stays red |
| **kubectl:** the undo was not applied, or the old values are back but not seen healthy in time | This run's image (not applied) or the earlier values (health unknown). The message says which, and how to fix it by hand |
| **kubectl:** nothing is put back because `undo_on_failure` is `false`, the workload was already failing before the run, the wait was cut short by `timeout_minutes`, or another change reached the Deployment during the run | As the run left it. The message names the reason and prints a by-hand command, except when the workload was already failing: then there is no working version to go back to |
| **kubectl:** another deploy landed while this one waited | The other run's image, untouched by this run |
| **helm:** any failure | Not rolled back. The log prints the exact `helm rollback <release> <revision> --namespace <ns> --wait` command and does not run it |
| The wait could not confirm the result (for example a missing permission) | This run's image |
| The Deployment is paused, unreadable, or the Helm release is busy | Unchanged. The run stops before any change |
| The job is cancelled during the wait | This run's image. Nothing is put back |

Things to know:

- The undo restores image *references*. If a mutable tag was re-pushed since, the
  earlier tag may now point at new content. Digests, or one tag per commit, make the
  undo exact.
- The undo puts back the image and `APP_VERSION` only, in one step, and only if the
  workload still holds what this run set. It never touches someone else's change.
- A by-hand `kubectl set image` restores the image but not `APP_VERSION`.
- Under a `Recreate` strategy the old pods stop first, so the service is down until
  the undo's pods are ready.
- After an undo, the earlier commit is what runs and what the records name. Forward-only
  allows a re-run of the failed commit and of the earlier one.

## Cluster permissions

The deployer needs these rights in the namespace. There is no permission pre-check:
a missing right shows up after the change, as a red run that could not confirm the
result.

| For | Rights |
|---|---|
| Changing the workload, the annotation, the undo | `get`, `patch` on deployments (and cronjobs) |
| Waiting on a Deployment (new) | `list`, `watch` on deployments |
| Failure output (new; a refusal only shortens the output) | `list` on replicasets, pods and events |
| helm `--wait` (new) | read access to every kind the chart creates, **including ReplicaSets** |

A helm deployer that works today can go red until it may read ReplicaSets. The
alternative is `--wait=false` in `helm_extra_args`, which turns the wait off.
Google's predefined `roles/container.developer` holds all of these.

Set `enforce_forward_only: true` (with `environment`) to **reject an out-of-order
deploy** — a commit older than what's already live. The guard runs *before the
build*, reads the live commit from the env's latest successful GitHub Deployment, and
blocks only when the candidate is `behind` (`ahead`/`identical`/`diverged` pass, so a
stage lineage switch is allowed); it fails closed on a compare-API error. If GitHub cannot be asked, the guard
refuses; only a successfully read, empty history counts as a first deploy. Same guard
as [`promote-image`](promote-image.md#forward-only-opt-in).

## Concurrency

Keyed on `<cluster>-<namespace>-<svc>` with `cancel-in-progress: false`.
