# deploy-cluster-keyed

**Key-based, multi-cloud, multi-registry** build → push → roll for Kubernetes
workloads that cannot use keyless WIF. This is the parity path for the parts of
`zopsmart/workflows` the WIF-native deploy workflows deliberately don't cover:
**EKS / AKS / raw-kubeconfig** clusters and **ECR / ACR / GHCR / DockerHub**
registries.

> **Prefer the keyless workflows whenever you can.** This one takes long-lived
> credentials as secrets by design:
>
> | Target | Use |
> |---|---|
> | GCP + GAR + Cloud Run | [`deploy-cloud-run`](deploy-cloud-run.md) |
> | GCP + GAR + GKE | [`deploy-gke-service`](deploy-gke-service.md) |
> | Non-GCP cloud, or a registry/cluster without federation | **this workflow** |
>
> Reach for `deploy-cluster-keyed` only when a stored key is unavoidable, and
> rotate the credentials.

## How it authenticates

- **Registry** (`registry_type`): `gar` \| `gcr` \| `ecr` \| `acr` \| `ghcr` \|
  `dockerhub` \| `custom`. Login is CLI-based (`gcloud`/`aws`/`az`/`docker`, all
  preinstalled on the runner). `ghcr` uses the workflow token — no secret needed.
- **Cluster** (`cluster_type`, empty ⇒ auto-detected from the credential format):
  `gke` \| `eks` \| `aks` \| `kubeconfig`. GKE uses the SHA-pinned Google auth
  actions (they install the `gke-gcloud-auth-plugin`); the rest are CLI.

**Order:** the image is built and pushed **before** cluster auth runs, so the
registry credential and the cluster credential — which may point at different
clouds — never overwrite one another.

## Credential formats (secrets)

| `registry_credentials` / `cluster_credentials` | Format |
|---|---|
| GCP (`gar`/`gcr`/`gke`) | service-account key **JSON** |
| AWS (`ecr`/`eks`) | JSON `{aws_access_key_id, aws_secret_access_key, aws_region?}` |
| Azure (`acr`/`aks`) | JSON `{clientId, clientSecret, tenantId}` |
| DockerHub / custom | JSON `{username, password}` or `"username:password"` |
| kubeconfig | base64-encoded kubeconfig |
| ghcr | — (uses the workflow token; leave `registry_credentials` unset) |

## Inputs (abridged)

| Group | Inputs |
|---|---|
| registry | `registry_type` (req), `image_registry`, `registry_project`, `registry_repo`, `registry_region`, `image_name` (⇒ `svc_name`), `image_tag` (⇒ SHA; names starting with `k<digits>-`, `proven-` or `noworkload-` are reserved and refused) |
| cluster | `cluster_type` (auto), `cluster_name`, `cluster_region`, `cluster_project`, `azure_resource_group` |
| deploy | `namespace` (req), `svc_name` (req), `workload_type` (`deployment`\|`cron`), `deploy_method` (`kubectl`\|`helm`), `helm_*`, `app_version` |
| rollout | `rollout_timeout_seconds` (number, `300`): longest wait for the new pods to come up. `0` = do not wait: green with a warning, nothing is ever put back. A healthy service that needs longer must raise it. `undo_on_failure` (boolean, `true`): **kubectl only**; when the rollout is proven failed, put the earlier image and `APP_VERSION` back. `false` = go red and leave the workload as it is. No effect on helm. See [What a green run means](#what-a-green-run-means) |
| build | `context`, `dockerfile`, `platforms`, `build_args`, `provenance` (`mode=min`), `sbom` (`false`), `cache_scope`, `dry_run`; secret `build_secrets` (newline `id=value` → build-push `secrets:`, e.g. `gh_pat=<PAT>` for private modules via `RUN --mount=type=secret,id=gh_pat`). `provenance`/`sbom` reproduce buildx's own default and are stated here so they survive an action bump |
| build cache | `build_cache` (`false`): restore/save the BuildKit `type=gha` layer cache, scoped by `cache_scope`. Off by default — see [Build cache](#build-cache) |
| docker hub | `docker_hub_fallback` (`true`, v8.3.0): if Buildx cannot be set up from Docker Hub, set it up from `mirror.gcr.io` instead, with a warning; `false` = fail as before. See [When Docker Hub is failing](#when-docker-hub-is-failing) |

## Build cache

A GitHub Actions cache entry written by any run on the default branch (for example a dispatched rehearsal, or any other workflow that runs on the default branch or the release ref and writes the same cache key or scope, such as a test job or one triggered by `pull_request_target`, `issue_comment` or `workflow_run`) is restored by the next real deploy. That deploy is the job that ships what it builds, with `packages: write` to push the image, so a poisoned entry ends up in production (cache poisoning). The default is therefore off; the cost is slower builds. With it on, the buildx step uses `cache-from`/`cache-to` `type=gha` scoped by `cache_scope`; with it off, neither is passed and `cache_scope` has no effect. Set `build_cache: true` to restore it, only if you accept that risk, and after checking every workflow that writes to that cache key or scope on the ref the deploy reads.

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
- A push to Docker Hub (`registry_type: dockerhub`) is not covered; only pulls are. Private Docker Hub images are not covered either, and with a Docker Hub login (`registry_type: dockerhub`, or `custom` pointed at docker.io) they do not always fail in a fallback run: BuildKit asks the mirror first and then Docker Hub with that login, so the image's name reaches Google. Without such a login a private Docker Hub `FROM` fails with or without the fallback, and its name also reaches Google in a fallback run.
- In a real deploy (the login is skipped when `dry_run` is true) with `registry_type: dockerhub` the workflow logs in to Docker Hub before the Buildx setup, so a Docker Hub refusal probably stops the job at that login, before the fallback (inferred, not tested).
- A setup failure that has nothing to do with Docker Hub now costs one more attempt. If the second setup works, the job goes on and the warning names the first setup's failure; if it fails too, the job fails.

## Example — ECR + EKS (kubectl)

```yaml
name: Deploy api (EKS)
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  deploy:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cluster-keyed.yml@v8.10.0
    with:
      registry_type: ecr
      image_registry: 1234567890.dkr.ecr.us-east-1.amazonaws.com
      image_name: api
      cluster_type: eks
      cluster_name: prod
      cluster_region: us-east-1
      namespace: default
      svc_name: api
    secrets:
      registry_credentials: ${{ secrets.AWS_ECR_JSON }}
      cluster_credentials:  ${{ secrets.AWS_EKS_JSON }}
```

## Example — GHCR + kubeconfig (helm), token-auth registry

```yaml
    with:
      registry_type: ghcr
      registry_project: my-org
      image_name: worker
      cluster_type: kubeconfig
      namespace: apps
      svc_name: worker
      deploy_method: helm
      helm_chart: ./charts/worker
    secrets:
      cluster_credentials: ${{ secrets.KUBECONFIG_B64 }}
      # registry_credentials unset — ghcr uses the workflow token
```

## Example — the zopsmart-style GAR + GKE deploy, key-based

If a caller is still on an SA-JSON key (not yet migrated to WIF), this reproduces
the old `zopsmart/workflows` GAR+GKE deploy 1:1 as an interim step:

```yaml
    with:
      registry_type: gar
      image_registry: us-central1-docker.pkg.dev
      registry_project: zopsmart-products
      registry_repo: training-upskilling
      image_name: training-ui
      cluster_type: gke
      cluster_project: zopsmart-products
      cluster_name: internal-products
      cluster_region: us-central1
      namespace: training
      svc_name: training-ui
    secrets:
      registry_credentials: ${{ secrets.PROD_DEPLOY_KEY }}
      cluster_credentials:  ${{ secrets.PROD_DEPLOY_KEY }}
```

Then migrate to `deploy-gke-service` (keyless WIF) when the deployer SA is
federated — that is the destination, this is the bridge.

## Dry run

`dry_run: true` builds the image (validating the Dockerfile) but does not push,
skips registry login, and passes `--dry-run` to kubectl/helm.

## What a green run means

Green means the new version is live and was seen healthy,
except in the cases below that say otherwise. The cluster accepting the change is not
enough. Full detail: [`roll-k8s-workload`](roll-k8s-workload.md).
This workflow writes no `jgd.dev/commit` annotation and records no GitHub Deployment,
so a green or red run changes neither.

- **kubectl, Deployment:** the image is changed (and `APP_VERSION`), the run waits up
  to `rollout_timeout_seconds` for the rollout to finish, then checks the workload
  still holds this run's image.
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

The image has already been pushed and stays in the registry.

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

## Cluster permissions

The credential in `cluster_credentials` needs these rights in the namespace. There is
no permission pre-check: a missing right shows up after the change, as a red run that
could not confirm the result.

| For | Rights |
|---|---|
| Changing the workload, the undo | `get`, `patch` on deployments (and cronjobs) |
| Waiting on a Deployment (new) | `list`, `watch` on deployments |
| Failure output (new; a refusal only shortens the output) | `list` on replicasets, pods and events |
| helm `--wait` (new) | read access to every kind the chart creates, **including ReplicaSets** |

A helm deployer that works today can go red until it may read ReplicaSets. The
alternative is `--wait=false` in `helm_extra_args`, which turns the wait off. On
GKE, Google's predefined `roles/container.developer` holds all of these.

## Concurrency

Keyed on `<cluster>-<namespace>-<svc>` with `cancel-in-progress: false`.
