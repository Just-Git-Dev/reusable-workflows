# promote-image

Retag an **already-built** image from one tag to another **without rebuilding**,
then roll the target service onto it. Keyless WIF, with a key-based fallback for
callers not yet federated.

This is the Just-Git-Dev equivalent of `zopsmart/workflows` **prod-deploy**: a
stage pipeline builds and pushes `image:<sha>`; this workflow retags that exact
image `:<sha>` → `:<release>` in Artifact Registry and rolls prod. The retag is
server-side (`gcloud container images add-tag` — no pull/push of layers), so it
is fast and, crucially, **prod runs the identical bytes stage tested** — no
rebuild that could drift.

## When to use it

- **Stage → prod promotion.** Stage deploys `:<sha>`; on a release tag, promote
  that `:<sha>` to `:vX.Y.Z` and roll prod. No second build.
- **Re-point a service** at an image that already exists in GAR.

For the build-and-deploy step itself, use `deploy-cloud-run` / `deploy-gke-service`.

> **It can run in a GitHub Environment** (input `github_environment`; needs the first release after v8.9.0, not released yet).
> See [Running in a GitHub Environment](#running-in-a-github-environment).

## Inputs

| Name | Default | Notes |
|---|---|---|
| `gcp_region` | (req) | GAR host region (used to derive the host when `image_registry` is empty) + Cloud Run region default |
| `image_registry` | `''` | full GAR host (e.g. `us-central1-docker.pkg.dev`); empty ⇒ `<gcp_region>-docker.pkg.dev`. Set to match the exact host stage pushed to |
| `gar_project` / `gar_repo` / `image_name` | (req) | image path; `image_name` may contain slashes |
| `source_tag` | (req) | existing tag to promote FROM (usually the stage commit SHA) |
| `target_tag` | `''` | tag to promote TO; empty ⇒ the triggering ref name (e.g. the pushed git tag). Names starting with `k<digits>-`, `proven-` or `noworkload-` are reserved and refused. |
| `require_semver` | `true` | reject a `target_tag` that is not `vX.Y.Z` |
| `also_tag_latest` | `false` | also move `:latest` onto the promoted image |
| `skip_existing_tag` | `false` | make a re-run safe: skip the retag when `:target_tag` already sits on the source digest, fail when it sits on another — see "Re-running a release" below |
| `wif_provider` / `service_account` | `''` | keyless WIF; empty `wif_provider` ⇒ **key-based** auth via the credential secrets below |
| `deploy_target` | `none` | `none` \| `gke` \| `cloud-run` — what to roll after retagging |
| `cluster_project` / `cluster_name` / `cluster_location` | — | GKE target (`deploy_target=gke`) |
| `namespace` / `svc_name` | — | GKE workload + container name. Required when `deploy_target` is `gke` (the validate step refuses an empty one before anything is written). Under Helm, `svc_name` may be empty when `helm_release` is set |
| `workload_type` / `deploy_method` | `deployment` / `kubectl` | `deployment`\|`cron`; `kubectl`\|`helm` |
| `helm_chart` / `helm_release` / `helm_values_path` / `helm_extra_args` | — | helm only |
| `app_version` | `''` | kubectl/deployment: `set env APP_VERSION=…` after the roll |
| `run_project` / `run_region` / `run_service` | `gar_project` / `gcp_region` / — | Cloud Run target (`deploy_target=cloud-run`) |
| `commit_sha` | `''` | source commit of the promoted image; stamped as the live commit. Empty ⇒ `github.sha` (the released commit on a tag-triggered promote) |
| `environment` | `''` | when set, also record a GitHub Deployment marking this env's live commit |
| `github_environment` | `''` | the calling repo's GitHub Environment the job runs in; empty = none. Not `environment`, which is a label. See [Running in a GitHub Environment](#running-in-a-github-environment). Needs the first release after v8.9.0 (not released yet) |
| `record_github_deployment` | `true` | record the Deployment (needs `environment` + `deployments: write`) |
| `enforce_forward_only` | `false` | reject an out-of-order (older) release — see below. Requires `environment` |
| `source_wait_seconds` | `0` | wait up to N seconds for `:source_tag` to appear in GAR before failing — see "Racing the build" below. Must be `< timeout_minutes * 60` |
| `timeout_minutes` | `15` | job timeout; must exceed `source_wait_seconds`, and should leave room for `rollout_timeout_seconds` after it |
| `rollout_timeout_seconds` | `300` | `deploy_target=gke`: longest wait for the new pods to come up, in seconds. `0` = do not wait: green with a warning, nothing is ever put back. A healthy service that needs longer than this must raise it. See [What a green run means](#what-a-green-run-means) |
| `undo_on_failure` | `true` | `deploy_target=gke`, **kubectl only.** When the rollout is proven failed, put the earlier image and `APP_VERSION` back. `false` = go red and leave the workload as it is. No effect on helm |
| `dry_run` | `false` | print the retag + roll commands without executing |

## Outputs

| Name | Value |
|---|---|
| `image` | the promoted image reference, `…:<target_tag>` |
| `image_digest` | `sha256:<64 hex>` of what the promoted tag points at after the retag; on a dry run, of the source. Needs the first release after v8.9.0, not released yet |

`image_digest` is empty, with a warning, when the registry could not be read within 60 seconds. The run stays
green, so a job that needs the digest must refuse an empty value ([release-live-check](release-live-check.md)
does). Every caller gets this one extra registry read between the retag and the roll, whether or not it uses the
output.

## Racing the build (CI → CD handoff)

The run that builds `:<sha>` and the run that promotes it are **separate workflow
runs** — different triggers, no `needs:` edge between them. Cut a release tag in
the same breath as the merge to `main` and the promote can reach the registry
first, failing with `source image not found` even though the build is healthy and
seconds from finishing.

`source_wait_seconds` closes that window: the promote polls
`gcloud container images describe` on `:source_tag` — 10s, 20s, then every 30s —
until the image appears or the budget is spent.

```yaml
    with:
      source_tag: ${{ github.sha }}
      source_wait_seconds: 900     # build takes ~6min; give it 15
      timeout_minutes: 30          # must exceed the wait, else the job is cancelled
```

- **`0` (default) keeps the old behaviour** — one probe, immediate failure.
- Size it at your build's p99 **plus** queue time, and keep `timeout_minutes`
  above it; the workflow rejects a wait its own timeout can't accommodate.
- It waits on the **artifact**, not on a workflow run, so it is agnostic to which
  workflow, trigger, or repo pushed the image.
- A build that *fails* still costs the full budget before the release errors —
  the timeout message points at the build run for this SHA. If that wait is too
  expensive for you, gate the tag on the build instead (`workflow_run`).
- Skipped under `dry_run`: a plan answers "is it there now?", it doesn't block.
- **One job, two waits.** The rollout wait (`rollout_timeout_seconds`, GKE only) starts
  after the retag, inside the same `timeout_minutes`. Example: `source_wait_seconds: 900`
  plus the default 300 s rollout wait needs more than 20 minutes, which is why the
  example above uses 30. If the job's time runs short, a kubectl rollout wait is
  shortened (the run warns, and nothing is put back because of it). A helm roll that
  waits needs at least 30 s left, or it stops before `helm upgrade`.

## Auth — WIF (preferred) or key-based

Set `wif_provider` + `service_account` for keyless WIF (no secrets needed;
`id-token: write` is set by the reusable). **Leave `wif_provider` empty** to use
a stored GCP SA-key JSON instead — the interim path for a caller not yet
federated (this is what quizzing-pro prod uses):

| Secret | Format | When required |
|---|---|---|
| `registry_credentials` | GCP SA-key JSON | key-based: authenticates the server-side `add-tag` retag |
| `cluster_credentials` | GCP SA-key JSON | key-based **and** `deploy_target != none`: authenticates the GKE/Cloud Run roll (may equal `registry_credentials`) |

The retag authenticates with `registry_credentials`; the roll re-auths with
`cluster_credentials`, so the two may point at different projects. On the WIF
path both secrets are ignored.

## Example — promote stage `:sha` to a release tag and roll GKE prod

```yaml
name: Promote to prod
on:
  push:
    tags: ['v*.*.*']

permissions:
  contents: read
  id-token: write

jobs:
  promote:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/promote-image.yml@v8.10.0
    with:
      gcp_region: asia-south1
      gar_project: zs-products
      gar_repo: zop-dev
      image_name: customs/api
      source_tag: ${{ github.sha }}   # the stage build tagged with this SHA
      # target_tag omitted ⇒ the pushed tag (vX.Y.Z)
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GKE_DEPLOYER_SA }}
      deploy_target: gke
      cluster_project: zs-products
      cluster_name: internal-products
      cluster_location: asia-south1
      namespace: customs
      svc_name: api
```

## Example — promote and flip a Cloud Run service

```yaml
    with:
      gcp_region: asia-southeast1
      gar_project: <consumer-C-project-id>
      gar_repo: backend
      image_name: gateway
      source_tag: ${{ github.event.inputs.stage_sha }}
      target_tag: ${{ github.event.inputs.release }}
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}
      deploy_target: cloud-run
      run_service: gateway
```

## Example — key-based GKE promote (not yet federated)

Prod retags `image:<sha>` → `image:<tag>` and rolls GKE using a stored deploy
key. Mirrors `zopsmart/workflows` prod-deploy 1:1 for a caller without WIF:

```yaml
name: Promote to prod
on:
  push:
    tags: ['v*']

permissions:
  contents: read

jobs:
  promote:
    strategy:
      matrix:
        include:
          - { svc: api,             type: deployment }
          - { svc: payment-enquiry, type: cron }
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/promote-image.yml@v8.10.0
    with:
      gcp_region: ${{ vars.CLUSTER_REGION }}
      image_registry: ${{ vars.IMAGE_REGISTRY }}   # exact host stage pushed to
      gar_project: ${{ vars.REGISTRY_PROJECT }}
      gar_repo: ${{ vars.REGISTRY_REPO }}
      image_name: ${{ matrix.svc }}
      source_tag: ${{ github.sha }}       # the stage build tagged with this SHA
      # target_tag omitted ⇒ the pushed tag (vX.Y.Z)
      # wif_provider omitted ⇒ key-based auth
      deploy_target: gke
      cluster_project: ${{ vars.CLUSTER_PROJECT }}
      cluster_name: ${{ vars.CLUSTER_NAME }}
      cluster_location: ${{ vars.CLUSTER_REGION }}
      namespace: ${{ vars.PROD_NAMESPACE }}
      svc_name: ${{ matrix.svc }}
      workload_type: ${{ matrix.type }}
      app_version: ${{ github.ref_name }}
    secrets:
      registry_credentials: ${{ secrets.PROD_DEPLOY_KEY }}
      cluster_credentials: ${{ secrets.PROD_DEPLOY_KEY }}
```

**Started on the base branch with a tag input**, `github.sha` and `github.ref_name` are the branch head
and the branch name. Check the inputs with [release-source](release-source.md) in a first job named
`source`, give this job `needs: source`, and pass the values of the release instead:

```yaml
      source_tag: ${{ needs.source.outputs.commit }}
      target_tag: ${{ inputs.tag }}     # without it the branch name is used
      app_version: ${{ inputs.tag }}
```

## Dry run

`dry_run: true` prints the exact `gcloud container images add-tag` and roll
commands without executing them — the retag is a mutation, so it honours the
repo convention that every mutating workflow has a safe plan mode.

## Re-running a release (`skip_existing_tag`)

A release run that retagged and then failed at the roll cannot simply be re-run
by default: the retag fires again, and on a repository with **immutable tags** a
second `add-tag` for an existing tag has been reported to fail with
`FAILED_PRECONDITION` — even onto the same digest.
Set `skip_existing_tag: true` to make the retag step idempotent. Before any
`add-tag` it reads the source digest and describes `:<target_tag>`:

| `:target_tag` today | Result |
|---|---|
| absent | retag as usual |
| present, **same digest** as the source | retag skipped with a `::notice::` naming the digest; the run **continues** to the roll and the deployment record |
| present, **different digest** | **fails**, naming both digests — the tag already means another image, and the re-run must not deploy something else under its name |
| describe fails for any reason other than "not found" (auth, API) | **fails** — an error is never read as "tag absent" |

The check runs *before* `add-tag`, so it does not depend on what the registry
answers for a same-digest re-add.

`:latest` (with `also_tag_latest: true`) is **exempt**: it is meant to move, so it
is always re-pointed at the source, even when `:target_tag` was skipped. Example:
`v1.2` is re-run, `:v1.2` already sits on digest A → skipped, and `:latest` is
still pointed at A.

With `dry_run: true` the step still reads both digests and prints the decision
(`would skip …` or the `add-tag` it would run) without writing anything.

Forward-only is unaffected: a release equal to live passes, and a run that failed
at the roll never recorded its Deployment anyway.

## Live-commit stamping

When a roll succeeds, the promoted commit (`commit_sha`, else `github.sha`) is
stamped onto the target — Cloud Run label `jgd_commit=<sha>` / GKE annotation
`jgd.dev/commit=<sha>` — and, when `environment` is set, recorded as a GitHub
Deployment. On GKE the stamp and the record are written only after the rollout is
confirmed. The GKE annotation means **the last commit a run proved live**; no guard
reads it. The [forward-only](release-process.md) baseline is the GitHub Deployment, so
prod's live commit advances only with a promote that came up healthy. The GKE
annotation is kubectl only (helm gets the Deployment record, not the annotation).
Skipped for `deploy_target: none` (nothing is rolled).

## What a green run means

For `deploy_target: gke`, green means the promoted version is live and was seen
healthy,
except in the cases below that say otherwise. The cluster accepting the change is not
enough. Full detail: [`roll-k8s-workload`](roll-k8s-workload.md).

- **kubectl, Deployment:** the image is changed (and `APP_VERSION`), the run waits up
  to `rollout_timeout_seconds` for the rollout to finish, then checks the workload
  still holds this run's image. Only then are the annotation and the GitHub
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
`rollout_timeout_seconds` to cover its real start-up time, and keep `timeout_minutes`
large enough to hold it (see "Racing the build").

## What a red run leaves behind

The retag has already happened and stays. A failed rollout makes the run red, and a
red run never writes the annotation or the GitHub Deployment record, so both still
name the last commit a run proved live.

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
- After an undo, the earlier commit is what runs and what the records name, so
  forward-only lets you re-run the failed release and the earlier one.

## Cluster permissions

For `deploy_target: gke` the deployer needs these rights in the namespace. There is no
permission pre-check: a missing right shows up after the change, as a red run that
could not confirm the result.

| For | Rights |
|---|---|
| Changing the workload, the annotation, the undo | `get`, `patch` on deployments (and cronjobs) |
| Waiting on a Deployment (new) | `list`, `watch` on deployments |
| Failure output (new; a refusal only shortens the output) | `list` on replicasets, pods and events |
| helm `--wait` (new) | read access to every kind the chart creates, **including ReplicaSets** |

A helm deployer that works today can go red until it may read ReplicaSets. The
alternative is `--wait=false` in `helm_extra_args`, which turns the wait off.
Google's predefined `roles/container.developer` holds all of these.

## Forward-only (opt-in)

Set `enforce_forward_only: true` (with `environment`) to **reject an out-of-order
release** — a tag cut from a commit older than what's already live. The guard, run
before any retag/roll:

1. reads the live commit = the sha of the latest **successful GitHub Deployment**
   for `environment` (recorded by prior promotes/deploys — so those must run with
   `environment` set too, to build the baseline);
2. compares `live...candidate` via the GitHub compare API;
3. **blocks only when the candidate is `behind`** (an ancestor of live). `ahead`,
   `identical`, and `diverged` pass — "block iff behind" gives strict latest-only on
   linear `main` while permitting a stage lineage switch.

No baseline yet (first release) ⇒ allowed. It **fails closed**: a compare API error
or unknown commit blocks the promote rather than waving it through — re-run, or set
`enforce_forward_only: false` to override. If GitHub cannot be asked, the guard
refuses; only a successfully read, empty history counts as a first deploy. The guard reads via `github.token`
(`contents: read` + `deployments: read`, both already granted); it needs no cloud
auth.

## Running in a GitHub Environment

> **Not released yet**: needs the first release after v8.9.0.

| Input | What it is |
|---|---|
| `github_environment` | **Where the job runs**: a GitHub Environment of the calling repo, with its rules and secrets |
| `environment` | **A label** on the GitHub Deployment record this workflow writes. It puts the job nowhere |

- **Empty (the default) = as before.** The job is in no Environment, and Google sees the subject
  `repo:<owner>/<repo>:ref:refs/...`.
- **Set = the subject is `repo:<owner>/<repo>:environment:<name>`.** The Google side must already trust it for the
  account that signs in; if it does not, the sign-in step fails before anything is changed. This workflow neither
  prints nor checks the subject. Whether every repository's token has this form is **not verified**: GitHub says
  repositories created after 2026-07-15 use a subject that holds ids. [deploy-cloud-run prints the
  subject](deploy-cloud-run.md#the-sign-in-subject-is-printed-and-can-be-required): check the line it prints for
  your repository.
- **Rules apply before any step**, and are compared with the ref that *started* the run. A promote started by a `v*` tag needs a tag rule.
- **The Environment must already exist with its rule** ([repos-environments](repos-environments.md)): GitHub
  creates a missing one with no rule at all.
- **Required reviewers and wait timers** exist on private repositories only with a paid plan that offers them:
  GitHub's documentation says that on GitHub Free, Pro and Team they are only available for public repositories.
- **Secrets (key-based callers).** `registry_credentials` and `cluster_credentials` may be kept in the
  Environment and passed by name, with no secret of the same name on the repository or organisation. This has not
  been run for this workflow. With an empty `wif_provider` no token is requested, so the Environment gives its
  rules and secrets only.
- **Variables of the Environment do not arrive**: `vars.X` under `with:` is read in the calling job, which is in
  no Environment.
- **GitHub's own deployment record is switched off** (`deployment: false`), so an Environment with a *custom
  protection rule app* does not work: GitHub fails the job.
- **With `enforce_forward_only`, `environment` and `github_environment` must differ**, ignoring case. Equal
  names are refused before login: `::error::environment and github_environment are both '<name>'. Forward-only
  would read GitHub's own deployments as live. Use another label for environment.`

The full rules are in [deploy-cloud-run](deploy-cloud-run.md#running-in-a-github-environment).

## Concurrency

Keyed on `<gar_project>-<image_name>-<environment>` when `environment` is set — the
**same scheme as [`rollback-service`](rollback-service.md)**, so a promote and a
rollback for one environment are mutually exclusive. Falls back to the legacy
`<gar_project>-<image_name>-<target_tag>` key when `environment` is empty (unchanged
for existing callers). `cancel-in-progress: false`.

The key has no service in it and no `github_environment`. One image rolled onto several services under one label
waits in one queue, and GitHub keeps one waiting run per key: a third run cancels the second. A run that waits for an Environment approval holds the key (inferred from GitHub's rules, not observed), so a
rollback of the same image and label waits behind it: reject the waiting promote first.
