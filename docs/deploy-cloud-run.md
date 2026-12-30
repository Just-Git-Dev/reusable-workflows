# deploy-cloud-run

Build a container, push it to Artifact Registry (with `type=gha` layer caching),
and roll a Cloud Run service onto it. WIF auth; the WIF provider and releaser SA
are inputs.

## Two modes

| `deploy_mode` | gcloud call | When |
|---|---|---|
| `update-image` (default) | `gcloud run services update --image` | Strict image flip. Env/secrets/scale/SA/probes are owned by a **separate provision workflow**; this only changes which image is live. Safest. |
| `deploy` | `gcloud run deploy … <deploy_flags>` | Create/configure the service inline. Pass `--set-env-vars=…`, `--ingress=…` via `deploy_flags` (one per line). `--allow-unauthenticated` is read back after the deploy, and an F7 deployer cannot set it: see [Public services](#public-services). |

App-specific pre-deploy gates (unit tests, `pyproject`/`go.mod` version
cross-checks, migration smokes) stay as their own caller jobs and gate this with
`needs:`.

## `build_only` — build-once, promote-to-prod

`build_only: true` builds and pushes the image, then **stops**: no
`gcloud run` call, no GitHub Deployment record, no forward-only guard (there is
no environment lineage to protect). It mirrors `promote-image.yml`'s
`deploy_target: none`, so the two reusables are symmetric halves of one flow.

The problem it solves: with a single tag-triggered `deploy.yml`, the artifact
that ships to production is **built at release time, from source, and has never
run anywhere**. Re-running the release, or re-cutting the tag, produces different
bytes than whatever was reviewed — base-image drift, dependency resolution,
`GOPROXY=direct` fallbacks. Build-once moves the build earlier:

```
push → main        deploy-cloud-run  build_only: true   → pushes image:<commit-sha>
                   caller's own jobs validate THAT image (migrations, smoke)
push → tag vX.Y.Z  promote-image     source_tag: <sha>  → server-side retag to :vX.Y.Z
                                     deploy_target: cloud-run → rolls prod
```

Production then runs bytes that were built and validated *before* the release was
cut. Nothing is rebuilt at release time.

```yaml
on:
  push:
    branches: [main]

jobs:
  build:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    with:
      build_only: true
      image_tag: ${{ github.sha }}   # the promotion source
      require_semver: false          # a commit sha is not vX.Y.Z
      also_tag_latest: false         # :latest should track releases, not main
      gcp_project: my-project
      gar_repo: backend
      image_name: api
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}
```

Two things this depends on, both worth confirming per repo before converting:

- **Config must be runtime-resolved**, not baked at build time (`APP_ENV=prod` as
  a `--set-env-vars`, not a build arg). That is what makes one image legitimately
  serve two environments.
- **GAR retention must not delete `:<sha>` before the release retags it.**
  `cleanup-gar-images` protects these via its
  [sha retention window](cleanup-gar-images.md#the-model),
  on by default. If you sweep GAR some other way, teach it the same rule first —
  otherwise a slow release cycle silently destroys the promotion source.

## Inputs / secrets

| Name | Kind | Default | Notes |
|---|---|---|---|
| `gcp_project` | input (req) | — | project owning GAR + Cloud Run |
| `gcp_region` | input | `asia-southeast1` | GAR + Cloud Run region |
| `wif_provider` | input (req) | — | WIF provider resource name (not a secret) |
| `service_account` | input (req) | — | releaser SA email (not a secret) |
| `gar_repo` | input (req) | — | Artifact Registry repo (e.g. `backend`) |
| `image_name` | input (req) | — | image name in the repo (may differ from service) |
| `service` | input | `''` | Cloud Run service name. **Required unless `build_only: true`** |
| `image_tag` | input | `''` | tag to build/deploy; empty ⇒ triggering ref name. Names starting with `k<digits>-`, `proven-` or `noworkload-` are reserved and refused (not checked when `image` is set, because then no tag is written) |
| `checkout_ref` | input | `''` | git ref to build from; empty ⇒ the resolved image tag. Set it when the image tag isn't a git ref (e.g. app-version `0.1.8` vs git tag `v0.1.8`) |
| `require_semver` | input | `true` | reject a non-`vX.Y.Z` tag |
| `also_tag_latest` | input | `true` | also push `:latest` |
| `context` / `dockerfile` | input | `.` / `Dockerfile` | build context + Dockerfile |
| `docker_target` | input | `''` | multi-stage build stage (`docker build --target`); empty ⇒ last stage. For a Dockerfile with several leaves — e.g. a hermetic self-compiling stage for local work plus a slimmer CI stage |
| `platforms` | input | `linux/amd64` | build platform(s) |
| `build_args` | input | `''` | newline-separated docker build args |
| `provenance` | input | `mode=min` | `docker/build-push-action` `provenance:` value — reproduces buildx's own default (unsigned attestation manifest alongside the image), stated here so it survives an action bump instead of drifting silently |
| `sbom` | input | `false` | `docker/build-push-action` `sbom:` value — reproduces buildx's own default (no SBOM emitted) |
| `deploy_mode` | input | `update-image` | see table above |
| `deploy_flags` | input | `''` | flags for `deploy_mode=deploy`, **one per line** — spaces within a line are preserved (safe for values containing spaces or commas). Prefer this |
| `extra_deploy_flags` | input | `''` | legacy: flags as one space-separated string — word-split, so a space inside any value breaks argv. Prefer `deploy_flags` |
| `image` | input | `''` | deploy a **prebuilt** image instead of building: digest reference only (`…@sha256:<64 hex>`), a tag is refused. See [Deploy a prebuilt image](#deploy-a-prebuilt-image-image-v410) |
| `build_only` | input | `false` | build **and push**, then stop — no Cloud Run mutation, no Deployment record. See below |
| `reuse_existing_image` | input | `false` | **added in v8.2.0.** With `build_only`: if `image_tag` already exists in the registry, use that image and do not build. See [Build once, reuse on a re-run](#build-once-reuse-on-a-re-run) |
| `require_existing_image` | input | `false` | **since v8.7.0.** With `reuse_existing_image`: if `image_tag` is not in the registry, stop instead of building. See [Build once, reuse on a re-run](#build-once-reuse-on-a-re-run) |
| `release_tag` | input | `''` | **added in v8.2.0.** A second tag, `vX.Y.Z`, for the same image. Refused if it already names another one. Needs `reuse_existing_image` |
| `github_environment` | input | `''` | **added in v8.2.0.** The GitHub Environment of the calling repo the job runs in. Empty = none, as today. **Not the same as `environment`**, which is only a label. See [Running in a GitHub Environment](#running-in-a-github-environment) |
| `require_environment_subject` | input | `false` | **added in v8.8.0.** `true` = fail before the Google sign-in unless the token's subject is `repo:<owner>/<repo>:environment:<github_environment>`. The subject is printed either way. See [The sign-in subject is printed, and can be required](#the-sign-in-subject-is-printed-and-can-be-required) |
| `dry_run` | input | `false` | build only — **no push**, no Cloud Run mutation |
| `build_cache` | input | `false` | restore/save the BuildKit `type=gha` layer cache. Off by default — see [Build cache](#build-cache) |
| `docker_hub_fallback` | input | `true` | **added in v8.3.0.** If Buildx cannot be set up from Docker Hub, set it up from `mirror.gcr.io` instead, with a warning. `false` = fail as before. See [When Docker Hub is failing](#when-docker-hub-is-failing) |
| `env_file`, `generated_env`, `env_secret`, `env_mount_path`, `secret_keys_file`, `pin_env`, `manifest_retention_days` | input | see [Runtime config (v4)](#runtime-config-v4) | env file, bundle pin, labels and manifest |

No secrets: WIF is keyless. `id-token: write` is set by the reusable.

## Google credentials file

The Google credentials file is moved out of the workspace before the image is built, so a Dockerfile cannot copy it into an image. The login step writes it into the workspace, which is the build context; the step "Move the Google credentials file out of the workspace" moves it to the runner's temp directory right after login and points the later `gcloud` steps at the new path. It does nothing when the login wrote no file.

## Build cache

A GitHub Actions cache entry written by any run on the default branch (for example a dispatched rehearsal, or any other workflow that runs on the default branch or the release ref and writes the same cache key or scope, such as a test job or one triggered by `pull_request_target`, `issue_comment` or `workflow_run`) is restored by the next real deploy. That deploy holds deploy credentials (`id-token: write`) and ships what it builds, so a poisoned entry ends up in production (cache poisoning). The default is therefore off; the cost is slower builds. With it on, the buildx step uses `cache-from: type=gha` and `cache-to: type=gha,mode=max`; with it off, neither is passed. Set `build_cache: true` to restore it, only if you accept that risk, and after checking every workflow that writes to that cache key or scope on the ref the deploy reads.

Example: `with: { build_cache: true }` on a release workflow whose default-branch cache is only written by trusted runs.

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

## Outputs

`image` — the fully-qualified image reference built (the input digest reference when the `image` input is set). Set for `build_only` runs too — it is the whole point of them.
`service_url` — the Cloud Run URL after the deploy. Empty for `build_only` / `dry_run`.
`image_digest` — **added in v8.2.0.** The image's digest alone, `sha256:<64 hex>`, with no registry path.

| The run | `image_digest` |
|---|---|
| built an image (with or without `build_only`) | the digest that was pushed |
| found the image already there (`reuse_existing_image`) | the digest in the registry, on a dry run too |
| was given `image` | that image's digest, as read back from Artifact Registry, on a dry run too |
| `dry_run` and would have built | **empty**: nothing was pushed, so no digest can be deployed |

It is bare on purpose. GitHub drops a job output that contains a masked value, and a full reference holds
the project id, which some repos keep as a secret. To deploy it, put the path in front:

```yaml
      image: asia-southeast1-docker.pkg.dev/my-project-registry/backend/api@${{ needs.build.outputs.image_digest }}
```

An empty digest makes that reference invalid, and `image` refuses it. The `image` output is unchanged: a
*tag* reference after a build, so do not deploy from it when the exact bytes matter.

For the builder: one expression on the job output, no new step, so no existing run can newly fail:
`${{ steps.reuse.outputs.digest || steps.verify.outputs.digest || (!inputs.dry_run && steps.build.outputs.digest) || '' }}`.

## Example — strict image flip (config owned by a provision workflow)

```yaml
name: Deploy
on:
  push:
    tags: ['v*.*.*']
  workflow_dispatch:
    inputs:
      tag: { description: 'Existing tag to re-deploy', required: true }

permissions:
  contents: read
  id-token: write

jobs:
  deploy:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    with:
      gcp_project: <consumer-C-project-id>
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}
      gar_repo: backend
      image_name: gateway      # image path differs from the service name
      service: gateway-prod
      image_tag: ${{ github.event.inputs.tag }}   # empty on tag-push ⇒ ref name
```

## Example — full deploy with inline config

Use `deploy_flags` (one flag per line). Spaces within a line are preserved, so a
value with a space or comma is safe:

```yaml
    with:
      gcp_project: <consumer-B-project-id>
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}
      gar_repo: backend
      image_name: image-service
      service: <service>-image-service
      deploy_mode: deploy
      deploy_flags: |
        --allow-unauthenticated
        --ingress=all
        --set-env-vars=JWT_ISSUER=<issuer>,JWT_AUDIENCE=<service>-api
        --set-env-vars=^@^CORS_ORIGINS=https://a.example, https://b.example
```

> The old `extra_deploy_flags` (single space-separated string) still works but
> word-splits — a space inside any value breaks argv. Migrate to `deploy_flags`.

## Public services

**A service whose deployer F7 manages is made public by F7, not by this workflow** (v5.1.0).
`--allow-unauthenticated`
asks gcloud to give `allUsers` the role `roles/run.invoker` on the service, which needs
`run.services.setIamPolicy`. A deployer made by F7 holds only `roles/run.developer` on its service:
it can read who may call the service, never change it. Without the check below, gcloud printed
a warning, exited 0, the job went green, and the service answered 403 to every request.

- **To make a service public:** add `public: true` to its `deploys` entry in the org's `project`
  repo `repos.yaml` and run `repos-deploy-scope` (F7) there
  ([repos-register.md](repos-register.md#6-features-f1-f9-each-works-alone)). The grant and any
  domain mapping both run from the `project` repo; the service repo only deploys code.
- **Read-back:** when `deploy_mode: deploy` and `deploy_flags` (or `extra_deploy_flags`) carries
  `--allow-unauthenticated`, the step **Check public access** reads the service's IAM policy after
  the deploy and fails unless `allUsers` holds exactly `roles/run.invoker` (another role that also
  lets anyone call the service does not count). It reads the real policy and never looks at
  gcloud's wording; a policy it cannot read is a failure too, so a deployer with a custom role must
  hold `run.services.getIamPolicy`. When the flag appears more than once, the last of
  `--allow-unauthenticated` / `--no-allow-unauthenticated` decides (`extra_deploy_flags` counts
  after `deploy_flags`). It is the job's **last** step: the new revision is already serving, so
  the Deployment marker, the manifest and `service_url` are recorded before it can fail. Skipped
  on `dry_run` and `build_only`, and in `update-image` mode (which ignores deploy flags).
- **Fix for that failure:** the `public: true` step above, then re-run the deploy. Keeping
  `--allow-unauthenticated` in `deploy_flags` afterwards is harmless and keeps the check on;
  dropping it turns the check off.

## Example — decoupled image tag (app version ≠ git tag)

When the image should carry an app version (`0.1.8`) that differs from the pushed
git tag (`v0.1.8`), set `checkout_ref` so the build checks out the git ref while
the image is tagged independently:

```yaml
    with:
      gcp_project: <consumer-B-project-id>
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_RELEASER_SA }}
      gar_repo: backend
      image_name: image-service
      service: <service>-image-service
      image_tag: '0.1.8'                    # image gets :0.1.8
      checkout_ref: ${{ github.ref_name }}  # but build this git ref (e.g. v0.1.8)
      require_semver: false                 # 0.1.8 is not vX.Y.Z
```

In a run started on the base branch with a `tag` input, `github.ref_name` is the branch, not the tag. Pass
the commit the tag resolved to instead:

```yaml
      checkout_ref: ${{ needs.source.outputs.commit }}   # from actions/release-source
```

## Deploy a prebuilt image (`image`, v4.1.0)

`image: <region>-docker.pkg.dev/<project>/<repo>/<name>@sha256:<64 hex>` deploys an image that
something else already built and pushed (for example the one a caller's gate just tested), and keeps
the **full** deploy path: checkout, env render, bundle pin, `jgd_commit` / env labels, the Deployment
record, the config manifest and the summary all run as for a built image. Only the build is skipped.
Default `''` is the build-and-push flow above, unchanged. The reference needs all three path
segments (`<project>/<repo>/<name>`, the name may contain more `/`); `name:tag@sha256:...` is
refused, since only a bare digest is a reference that cannot move.

**Digest only.** A tag reference (`…:v1.2.3`) is refused with an error naming `image`. A tag can be
moved between the moment a gate tests an image and the moment this deploy runs; a digest cannot, so
the bytes deployed are provably the bytes tested.

What the run does when `image` is set:

- `Resolve tag + image ref` validates the digest shape, then outputs `image` = the input. The tag
  (`image_tag` or the triggering ref) is still resolved: it drives the checkout, the Deployment
  record and `require_semver`.
- `Configure docker`, `setup-buildx` and `Build & push image` are skipped.
- `Verify prebuilt image` runs `gcloud artifacts docker images describe` on the reference and fails
  the run if that digest is not in Artifact Registry (the releaser SA already reads GAR). The digest
  it reports goes into the config manifest's `image_digest`.
- `image` + `build_only: true` is refused (nothing to build, nothing to stop after).
- Build-only inputs are ignored (nothing is built or pushed). A `::notice::` lists which of
  `also_tag_latest`, `docker_target` and `build_args` were set; `context`, `dockerfile` and
  `platforms` have defaults, so they are ignored silently.

**The checkout is not compared with the image.** The workflow does not check that the image's OCI
revision label equals the checked-out commit (images from other build systems may carry no label).
The caller passes the same tag as `image_tag` and as the one the image was built from, so the commit
stamped on the service is the commit the image came from.

### `deploy-cloud-run` vs `promote-image` — which to use

| | `deploy-cloud-run` with `image` | `promote-image` |
|---|---|---|
| Deploys a digest | yes (digest only) | yes |
| Env file render, bundle pin | yes | no |
| `jgd_commit` / env labels, forward-only guard | yes | no |
| Config manifest artifact | yes | no |
| Retags the image | no | yes (server-side) |
| Pick it when | the service has runtime config (v4) or you need the manifest / live-commit marker | you only need to retag and flip the image |

## Build once, reuse on a re-run

> **Added in v8.2.0.** Both inputs are off by default, and a run without them is today's run, exactly.

Building one commit twice gives two digests. So a re-run that builds again ships bytes nobody tested, and
moves the tag away from the ones that were. With `build_only: true`:

- `reuse_existing_image: true`: if `image_tag` is in the registry, that image is used and nothing is built.
- `release_tag: v1.4.0`: the same image also gets this tag, if the tag is free or already on it.

The run reads both tags after login and before any build:

| `image_tag` | `release_tag` | Result |
|---|---|---|
| absent | not given, or absent | build, push `image_tag`, then add `release_tag` |
| absent | exists | **refused**: `release_tag` names an image that was not built as `image_tag` |
| exists | not given | reuse; nothing is written |
| exists | absent | reuse, then add `release_tag` (a run that failed half way ends here when re-run) |
| exists | exists, same digest | reuse; nothing is written |
| exists | exists, another digest | **refused** |

**`require_existing_image: true`** (default false) changes one thing: where `image_tag` is absent and
`release_tag` is not given or absent, the run **stops** instead of building. Without the input a missing
image is built, not refused. The message:

`image_tag <tag> is not in the registry and require_existing_image is set. Nothing was built and nothing was written. If a push run of this commit exists and is less than 30 days old, re-run it. Otherwise put a new commit on <branch>, for example a revert, let it build there, and release that.`

`<branch>` in this message is the repo's default branch (`github.event.repository.default_branch`).

A workflow that builds on push passes it like this, so a push run builds and a release run never does:

```yaml
      require_existing_image: ${{ needs.source.outputs.mode == 'release' }}
```

- `::error::release_tag <tag> already exists on <digest>, not on <image_tag> (<digest or "absent">). A released tag is never moved. Nothing was written.`
- Only a "not found" answer means absent, by the same match as
  [`promote-image`](promote-image.md#re-running-a-release-skip_existing_tag). Any other failed read stops
  the run: `::error::could not read tag <tag> (not a "not found" answer). Nothing was written.` A read that
  succeeds with an empty digest is a failed read too, never "absent".
- Google's tool answers "Image not found" for every HTTP 404 of the tag read, a missing repository included. So
  the run first reads the repository itself, once, before the two tag reads. If that fails the run stops:
  `::error::could not read the Artifact Registry repository <gar_repo> in <region> (check gar_repo). Nothing was written.`
  This is true on a dry run too. Without it, a mistyped `gar_repo` would read as "both tags absent", and a real run
  would build in full before the push failed.
- After a build, `image_tag` has been pushed. A failure in the add step then says
  `The release tag was not written.`, not "Nothing was written."
- `release_tag` is added with `gcloud artifacts docker tags add` on the **digest**, then read back. If it is
  not on that digest the run fails.
- That command moves an existing tag by deleting it and making it again, which needs
  `artifactregistry.tags.delete`. `roles/artifactregistry.writer` does not hold it, so an account with only
  that role cannot move the tag even if it appeared a second ago. Do not swap in `gcloud container images
  add-tag`, which is meant to overwrite.
- **The guarantee that a released tag never moves needs an account without `artifactregistry.tags.delete`.** Two
  runs for one `release_tag` with two different `image_tag`s have different concurrency keys, so both can read the
  tag as absent. The second add then fails with the writer role. With `roles/artifactregistry.repoAdmin`, `editor`
  or `admin` the tag can move in the seconds between the read and the add, and both runs end green. Keep the
  releasing account on the writer role.

Refused before login, with `::error::` and the text shown:

| Setting | Text |
|---|---|
| `reuse_existing_image` without `build_only` | `reuse_existing_image needs build_only: true` |
| ... with an empty `image_tag` | `reuse_existing_image needs image_tag: a branch name as the tag would reuse an old image for new code` |
| ... with `also_tag_latest: true` (the default) | `reuse_existing_image needs also_tag_latest: false: a reused image may be older than :latest` |
| `require_existing_image` without `reuse_existing_image` | `require_existing_image needs reuse_existing_image: true` |
| `release_tag` without `reuse_existing_image` | `release_tag needs reuse_existing_image: true` |
| `release_tag` not `vX.Y.Z` | `release_tag '<tag>' is not vX.Y.Z` |
| `release_tag` equal to `image_tag` | `release_tag and image_tag are the same` |

`require_semver` looks at `image_tag` only, so a `sha-` tag needs `require_semver: false`.

**Put the commit in `image_tag`.** The run cannot tell which commit, build arguments or Dockerfile an existing
image came from. It trusts the name.

**Dry run:** both tags are read, the same refusals apply, and the run says what it would do.

**Why inputs here, and not a step in the caller.** The check must sit between the login and the build, and a
job that calls a workflow cannot add steps to it. A separate caller job would need its own login, and the tags
could change between the two jobs. `promote-image` already adds a tag safely, but as another job after the
build, so it cannot stop the rebuild.

## Build in one project, deploy in another

> **The inputs used here are added in v8.2.0.** Deploying by digest from another project's registry is not new.

One registry, in the production project, feeds both environments. Staging builds into it and runs the image;
production later runs the same bytes. Two calls do it: `build_only` into the registry's project, then
`image` into the target project.

```yaml
name: Stage
on:
  push:
    tags: ['v*.*.*']
  workflow_dispatch:
    inputs:
      commit:
        description: 'Full SHA of a commit on main'
        required: true

permissions:
  contents: read

jobs:
  source:
    runs-on: ubuntu-latest
    outputs:
      commit: ${{ steps.s.outputs.commit }}
      image_tag: ${{ steps.s.outputs.image_tag }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - id: s
        shell: bash
        env:
          ASKED: ${{ inputs.commit }}
        run: |
          COMMIT="${ASKED:-$(git rev-parse HEAD)}"
          [[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || { echo "::error::not a full commit SHA"; exit 1; }
          git merge-base --is-ancestor "$COMMIT" origin/main || { echo "::error::not on main"; exit 1; }
          echo "commit=$COMMIT" >> "$GITHUB_OUTPUT"
          echo "image_tag=sha-${COMMIT:0:12}" >> "$GITHUB_OUTPUT"

  build:
    needs: source
    permissions:
      contents: read
      id-token: write
      deployments: write     # the called job asks for it on every run, so the caller must allow it
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    with:
      build_only: true
      reuse_existing_image: true
      github_environment: stage
      gcp_project: my-project-registry          # where the image goes
      gar_repo: backend
      image_name: api
      checkout_ref: ${{ needs.source.outputs.commit }}
      image_tag: ${{ needs.source.outputs.image_tag }}
      release_tag: ${{ github.ref_type == 'tag' && github.ref_name || '' }}   # a hand dispatch adds none
      require_semver: false
      also_tag_latest: false
      wif_provider: ${{ vars.STAGE_GCP_WIF_PROVIDER }}
      service_account: ${{ vars.STAGE_GCP_RELEASER_SA }}

  deploy:
    needs: [source, build]
    permissions:
      contents: read
      id-token: write
      deployments: write
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    with:
      image: asia-southeast1-docker.pkg.dev/my-project-registry/backend/api@${{ needs.build.outputs.image_digest }}
      github_environment: stage
      gcp_project: my-project-staging           # where the service runs
      service: api
      gar_repo: backend                         # required, not used with `image`
      image_name: api
      checkout_ref: ${{ needs.source.outputs.commit }}
      image_tag: ${{ needs.source.outputs.image_tag }}
      require_semver: false
      also_tag_latest: false
      environment: api-staging                  # the record's label, not the Environment
      enforce_forward_only: true
      wif_provider: ${{ vars.STAGE_GCP_WIF_PROVIDER }}
      service_account: ${{ vars.STAGE_GCP_RELEASER_SA }}

  record:
    needs: [source, build, deploy]              # and the caller's own health check
    runs-on: ubuntu-latest
    permissions:
      deployments: write
    steps:
      - shell: bash
        env:
          GH_TOKEN: ${{ github.token }}
          COMMIT: ${{ needs.source.outputs.commit }}
          DIGEST: ${{ needs.build.outputs.image_digest }}
        run: |
          ID="$(jq -n --arg ref "$COMMIT" --arg digest "$DIGEST" \
                 '{ref: $ref, environment: "stage", auto_merge: false, required_contexts: [],
                   payload: {image_digest: $digest}}' \
               | gh api "repos/$GITHUB_REPOSITORY/deployments" --input - --jq .id)"
          gh api "repos/$GITHUB_REPOSITORY/deployments/$ID/statuses" -f state=success -F auto_inactive=false
```

What must be set, and why:

- **In a run started on the base branch with a `tag` input** ([release-source](release-source.md)), `github.ref_type` is `branch`, so the
  `release_tag` line above adds no label. Pass `release_tag: ${{ inputs.tag }}` (empty on a push).
- **`checkout_ref` in both calls.** Without it the run checks out `image_tag`, and `sha-...` is not a git ref.
  The deploy call needs it too: the commit it checks out is the one it stamps as live.
- **`require_semver: false` in both.** It is checked even with `image`, and a hand dispatch has no version.
- **`also_tag_latest: false`.** Required in the build call. In the deploy call it only avoids a notice.
- **Access.** The account needs `roles/artifactregistry.writer` on that one registry repository, and
  `roles/run.developer` in the target project. The target project's Cloud Run service agent needs
  `roles/artifactregistry.reader` on the same repository, or the new revision cannot fetch its image.

How the two calls behave:

| | Build call | Deploy call |
|---|---|---|
| Queue ([Concurrency](#concurrency)) | per image and tag, so two runs of one commit never build at once, and other images never wait | `my-project-staging` + `api`, the same queue as any other deploy of that service |
| Forward-only | never runs with `build_only` | runs. Its record is this repo's, and its fallback label is read from the service in `my-project-staging`: both are the target's |
| Deployment record | none | one, on the commit, under `api-staging` |

Builds can finish out of order. The newer version then deploys first, and forward-only refuses the older one.
A re-run of the live version passes.

**Production** repeats the deploy call with its own project, account and label, and with the digest from the
staging record. Checking first that the version tag and the `sha-` tag still name that digest is the caller's
job: this workflow deploys the digest it is given and compares it with no tag.

## A release deploy started on the base branch

For a repo whose release publishes first and then starts the deploy
([release-source](release-source.md) has the whole workflow and its rules). The deploy workflow does both
the registry work and the rollback in one place. `promote-image` and `rollback-service` can run in a
GitHub Environment too, from the first release after v8.9.0 (not released yet); see their pages.

| The job must | What this workflow does |
|---|---|
| run in the caller's Environment | the input `github_environment`; its one job names it |
| give [release-live-check](release-live-check.md) a digest | the output `image_digest`: of the reused image, the prebuilt image or the build |
| not build when the commit's image exists | with `build_only` and `reuse_existing_image`, an existing `image_tag` skips the registry login, Buildx and the build |
| handle a missing image | it is built from `checkout_ref` and pushed under `image_tag`, and the run does **not** stop, unless `require_existing_image` is set. A read that fails for another reason than "not found" stops it, with nothing written |
| put the version label on it | `release_tag` is added to the digest and read back. A release tag on another digest is refused before any build |
| meet the input rules | `build_only: true`, an `image_tag`, `also_tag_latest: false` (the default is true) and a `release_tag` of the form `vX.Y.Z` that differs from `image_tag` |
| roll back onto an existing image | the input `image`, a digest only. The digest is read from the registry first; a missing one fails the run before the service is touched |
| keep the service's other settings | the default `update-image` changes the image and labels only, if no env-file or secret input is passed: old code with the newest settings |
| stamp the commit on the service | the label `jgd_commit` is the commit checked out, so a rollback passes `checkout_ref` = the old version's commit |
| not be refused by the forward-only guard | off by default. When on, an older commit is refused, so turn it off for a rollback. It also needs `environment`, a label that differs from `github_environment` in any letter case |
| have a tag name when `image` is given | no tag is written, but the run still needs an `image_tag`, or `require_semver: false` |

- **A rollback can be refused over `latest`.** With no `env_secret` passed, the run stops when the live
  service mounts its `-env` secret at `latest`. Pass `env_secret` and `env_mount_path`, or
  `pin_env: false`. The step also runs on a dry run, so a dry-run test of the rollback shows it.
- **A release whose image the clean-up has removed** (by default it keeps the newest 5 releases) has
  neither tag any more. With `require_existing_image` the run stops. Without it, the old commit is built
  again and the old version tag goes on the new, untested digest, and nothing refuses that.
- A switch of traffic to an existing revision is `rollback-service`'s second mode; it runs in an Environment
  from the first release after v8.9.0 (not released yet).

## Running in a GitHub Environment

> **Added in v8.2.0.** The input is `github_environment`, here and in [run-db-job](run-db-job.md).

Use it when the deploy account accepts a login only from one GitHub Environment. A job that `uses:` a
workflow cannot declare `environment:` itself, so the called job does. It is always an Environment of **the
repository that calls**, never of this one.

| Input | What it is |
|---|---|
| `github_environment` | the real Environment the job runs in. Decides who the login token says it is, and which protection rules apply |
| `environment` | a label: the name on this workflow's Deployment record, and what forward-only reads. It puts the job in no Environment |

**Empty (the default) = today's behaviour, exactly.** No Environment, the same login token
(`repo:<owner>/<repo>:ref:refs/...`), and no deployment made by GitHub. The job gets `null`, not an empty
name, because GitHub does not document what an empty name does. A scheduled `cleanup-gar-images` run that
leaves the same kind of input empty logs in and leaves no deployment (read on 2026-12-16).

**When it is set:**

- The token's subject becomes `repo:<owner>/<repo>:environment:<name>`, so the Google side must trust that one.
- The Environment's rules apply. Its branch and tag rule is compared with the ref that **started** the run, so
  a release by tag needs a tag rule such as `v*`; a rule for `main` alone refuses it.
- The Environment must already exist with its rule ([repos-environments](repos-environments.md)): GitHub
  creates a missing one with no rule at all.

### GitHub's own deployment is switched off

A job in an Environment normally makes GitHub write a deployment of its own, named after the Environment, on
the commit that *started* the run. That is not always the commit being deployed, and a build or a database job
would leave one too. So the Environment is declared with GitHub's `deployment: false`, and the only record is
the one this workflow writes:

```yaml
environment: ${{ inputs.github_environment != '' && fromJSON(format('{{"name":{0},"deployment":false}}', toJSON(inputs.github_environment))) || null }}
```

Reviewers, wait timers and branch rules still apply. An Environment with a *custom protection rule app* does
not work with it: GitHub fails the job.

**Proven.** GitHub documents `deployment: false` written out in the file. It does not show the whole value
coming from one expression, as above. The [proof run](#the-proof-run) settled it: with the form above, the job
ran in the named Environment, and no deployment record was written. The fallback,
`${{ inputs.github_environment != '' && inputs.github_environment || null }}` (the form of the other workflows
here), was not needed. The next two rules stay in case a later change brings it back.

### Three kinds of deployment record, kept apart

1. **This workflow's**, under the label `environment`. Forward-only takes the newest successful one as "live".
2. **GitHub's own**, under an Environment's name, from any *other* job of yours that runs in it.
3. **Your own**, if you write one, for example with the digest in `payload`.

**Give `environment` a name that no Environment has**, such as `api-staging`, and one per service. Otherwise
forward-only reads kind 2 as live: a job in `stage` that ran first in the same run would make an old commit
look like the live one, and the guard would let it through. With `enforce_forward_only: true` the run is
refused before login when the two are equal, ignoring case: `::error::environment and github_environment are
both '<name>'. Forward-only would read GitHub's own deployments as live. Use another label for environment.`
This is checked only when `github_environment` is not empty and `build_only` is false, so a caller that does
not set the new input never sees it. It cannot see the names your other jobs use.

**Find your own record by its `payload`, never by "newest" or by state.** A new `success` status can mark
older ones under the same name `inactive` (GitHub does that unless `auto_inactive` is `false`). So accept a
record when its `payload` holds the digest and *any* of its statuses was `success`.

### Secrets and variables of the Environment

**`deploy-cloud-run` and `run-db-job` take no secret**, so nothing has to reach them. The rest of this section
is for the workflows here that do, such as [ensure-firebase-auth](ensure-firebase-auth.md) and the two
Cloudflare deploys, [deploy-cloudflare-pages](deploy-cloudflare-pages.md#running-in-a-github-environment) and
[deploy-cloudflare-worker](deploy-cloudflare-worker.md#running-in-a-github-environment), which take
`github_environment` and a stored token.

| How the caller gives it | Does an Environment-only value arrive? |
|---|---|
| `my_secret: ${{ secrets.MY_SECRET }}`, and the called job runs in that Environment | **Yes.** GitHub documents it ("You can pass a secret by name even if it only exists in the environment."), and the [proof run](#the-proof-run) saw it twice. An earlier consumer's key arrived this way too, but an organisation-level copy could not be ruled out there ([env-up](env-up.md#open-points-for-the-builder)) |
| not passed by name | **No.** The called job sees an empty value and GitHub shows no error. Both failed runs of 2026-10-21 were this case: nothing was passed ([sync-bundle-key](sync-bundle-key.md#payload_source-environment-is-unproven)) |
| `secrets: inherit`, caller in another organisation | not available |
| a variable, `${{ vars.X }}` under `with:` | **No.** It is read in the calling job, which is in no Environment, so it gives the repository's or organisation's variable, or nothing |

**Do not keep the value as a repository or organisation secret of the same name.** The caller's line is the
same either way, but a secret of that name outside the Environment can be used in its place, and then the job
runs with no reviewer and no branch rule (GitHub's precedence rule says the Environment's value wins only when
it exists; this was not run). A missing or mistyped Environment is created by GitHub with no rule and no
secret, so it is exactly when that fallback would be taken. Keep the value only in the Environment, under a
name that nothing else has, and create the Environment first, with its rule.

### The sign-in subject is printed, and can be required

> **Added in v8.8.0**.

Google compares one claim of the job's token, `sub`, with the sign-in line on the deploy account.
When that line names one Environment ([repos-register.md §14](repos-register.md#14-one-sign-in-environment-for-a-deployer-environment-main_only)),
a token with any other subject is refused. The workflow file only shows that the job names the
Environment. It does not show what Google sees. So the job prints it.

**The line.** A step before the Google sign-in of the `deploy` job prints exactly one line, in every
run, with or without `github_environment`:

`sign-in subject: <sub>`

For example `sign-in subject: repo:Example-Org/payments-api:environment:stage`, or, with no
Environment, `sign-in subject: repo:Example-Org/payments-api:ref:refs/heads/main`.

- **Only the claim is read.** The step asks GitHub for an ID token the way
  [the proof run](#the-proof-run) does, decodes its payload and prints `sub`. The token, its
  signature and its other claims are never printed. It is asked with an audience of its own
  (`subject-check`), which the Google provider does not accept.
- **A read that fails** is a warning, `::warning::the sign-in subject could not be read: <text>`, and
  the run goes on, unless the input below is set.
- The job already has `id-token: write`; nothing new is granted.

**The input `require_environment_subject`** (boolean, default `false`). With `true` the job fails
before the sign-in unless `sub` is exactly `repo:<owner>/<repo>:environment:<github_environment>`,
where `<owner>/<repo>` is the calling repository:

| Case | Result |
|---|---|
| the subject has that form | the line is printed, the run goes on |
| another subject, for example one that holds owner and repository ids | `::error::the sign-in subject is <sub>, not repo:<owner>/<repo>:environment:<env>: Google would refuse this sign-in once the whole-repo line is removed. Leave this service without the environment key (repos-register.md section 14)` |
| the subject cannot be read | `::error::the sign-in subject could not be read: <text>` |
| `github_environment` is empty | `::error::require_environment_subject needs github_environment: without an Environment the subject cannot name one` |

When the subject cannot be read and `github_environment` is empty too, the read is reported. `<text>`
is one of two fixed reasons, never the tool's own output, which could quote the token:
`the token request failed (curl exit <n>)` or `GitHub's answer holds no readable sub claim`.

Default `false` = the line is printed and nothing else changes.

**How it is used.** Before a project lets F5 remove a deployer's whole-repo sign-in line, one green
deploy per service repo must print a subject equal to the line F5 wrote
([the steps](repos-register.md#149-how-a-project-moves), steps 2 and 4). Whether every repository's
token has this form is **not verified**: GitHub says repositories created after 2026-07-15 use a
subject that holds ids. A repository that prints another form must not get the key; a project with such a repository sets
the key per entry and not in `defaults.environment`, which no value opts out of.

**Only this workflow prints and checks it.** A rollback, a promotion or a config update that signs
in as the same account must run in the Environment too. `cloud-run-update` cannot. `rollback-service` and
`promote-image` can, from the first release after v8.9.0 (not released yet), but neither prints nor checks the
subject. The project finds every such workflow before the prune (step 2).

**A project with its own deploy workflow** pastes this step before its sign-in. In this pasted
form a read that fails ends the job, where the shared workflow only warns: that is what a project
wants while it proves the subject.

```yaml
      - name: Print the sign-in subject
        shell: bash
        run: |
          curl -fsS -H "Authorization: bearer $ACTIONS_ID_TOKEN_REQUEST_TOKEN" "$ACTIONS_ID_TOKEN_REQUEST_URL&audience=subject-check" \
            | jq -r '.value | split(".")[1] | gsub("-"; "+") | gsub("_"; "/") | . + ("=" * ((4 - length % 4) % 4)) | @base64d | fromjson | "sign-in subject: " + .sub'
```

The two tests are `subject_line_printed_claim_only` and
`require_environment_subject_fails_on_another_form`, in the step tests of this workflow.

### The proof run

**Done.** The proof passed on 2026-12-17 (a first run on 2026-12-16 settled the plan question), and the result
is recorded below and in `DECISIONS.md`. What follows is the method, kept so that it can be repeated for another workflow. It was the
smallest test that settled both open points, with no cloud login. Put this file on a branch of this repository;
it is not released:

```yaml
name: Probe environment
on:
  workflow_call:
    inputs:
      github_environment: { type: string, default: '' }
    secrets:
      probe: { required: false }
permissions:
  contents: read
jobs:
  probe:
    runs-on: ubuntu-latest
    environment: ${{ inputs.github_environment != '' && fromJSON(format('{{"name":{0},"deployment":false}}', toJSON(inputs.github_environment))) || null }}
    permissions:
      id-token: write
      deployments: read
    steps:
      - shell: bash
        env:
          GH_TOKEN: ${{ github.token }}
          PROBE: ${{ secrets.probe }}
        run: |
          echo "secret length: ${#PROBE}"
          curl -fsS -H "Authorization: bearer $ACTIONS_ID_TOKEN_REQUEST_TOKEN" "$ACTIONS_ID_TOKEN_REQUEST_URL&audience=probe" \
            | jq -r '.value | split(".")[1] | gsub("-"; "+") | gsub("_"; "/") | . + ("=" * ((4 - length % 4) % 4)) | @base64d | fromjson | .sub'
          gh api "repos/$GITHUB_REPOSITORY/deployments?environment=probe-env&per_page=100" --jq 'length'
          gh api "repos/$GITHUB_REPOSITORY/deployments?sha=$GITHUB_SHA&per_page=100" --jq 'length'
```

The two counts are deployments under that name, and deployments of this commit under any name. Both are
filtered, so a repository that already has 100 or more deployments cannot hide a new one.

For the third call add a second file on the same branch. It is a copy with one change, the form that GitHub's
documentation shows:

```yaml
    environment:
      name: ${{ inputs.github_environment }}
      deployment: false
```

It is a separate file so that, if GitHub refuses it, the first two calls still run.

`ensure-firebase-auth` (and the fallback form of `deploy-cloud-run` and `run-db-job`) does not use that
object form. It uses the plain form that other workflows here use. So a third file holds the first file with
that one line changed, and it is called too:

```yaml
    environment: ${{ inputs.github_environment != '' && inputs.github_environment || null }}
```

**The plan matters.** GitHub's documentation says that on the Free plan, Environment secrets and branch rules for
an Environment exist only in *public* repositories. A run on 2026-12-16 in a private repository of an
organisation on GitHub Free read an Environment secret and was refused by its branch rule, so the plan alone
does not tell. Run the probe in a repository where both work, and write the plan down with the result. On a
repository without them, a secret that is missing would read as "a secret passed by name does not arrive",
which is the wrong conclusion.

**The control comes first.** A job in the same repository, in Environment `probe-env` and with no `uses:`, prints
the length of `PROBE_ENV_ONLY`. It uses GitHub's documented static form (`name: probe-env`, `deployment: false`),
so it writes no deployment and the counts of the later calls stay clean. If it does not print 20, the set-up is
wrong (the plan, a mistyped secret name, the branch rule) and no other call counts: fix it and start again.

In a repository of another organisation, make an Environment `probe-env` limited to one branch, with one
secret `PROBE_ENV_ONLY` of 20 characters. No other secret may have that name, which is what rules out an
organisation copy. Call the files by commit SHA, passing `probe: ${{ secrets.PROBE_ENV_ONLY }}` each time, from
a job that grants `contents: read`, `id-token: write` and `deployments: read`. Make each call in a run of its
own, started by a new commit on that branch, so that one call's deployment is not counted for another:

| Call | File | `github_environment` | Must print |
|---|---|---|---|
| control | a direct job, no `uses:` | (`environment: probe-env` itself) | **length 20**. Anything else: stop, nothing below counts |
| 1 | first | `''` | length 0, a subject with `:ref:`, both counts 0 |
| 2 | first | `probe-env` | **length 20**, a subject ending `:environment:probe-env`, both counts 0 |
| 3 | second, GitHub's documented form | `''` | nothing is required. Record what GitHub does: the run is refused (with its message), or the subject, the length and both counts; and whether an Environment appeared under the repository's settings |
| 4 | third, the plain form | `probe-env` | **length 20**, a subject ending `:environment:probe-env`, the count under `probe-env` **1** (this form lets GitHub write its own deployment), and 1 for the commit |

Before call 4, read both counts again for the commits of calls 0 to 3, since GitHub could add the record late:
0 again for calls 0, 1 and 2. The first count is for the whole repository, not for one commit, so call 4 is the
only call that may raise it, and it must come last. After call 4, read the count for its own commit once more:
1 again. Delete the Environment and the branch, and record the run links, the GitHub plan the run used and
the result of call 3 in `DECISIONS.md`.

**GitHub plan the proof ran on:** GitHub Free, in a private repository of another organisation (reported by the
caller; its run links stay private).

**Result, 2026-12-17: passed.** With an Environment name, the called job read that Environment's secret and its
login subject named the Environment. With an empty name, GitHub accepted the job, ran it without an
Environment, gave it no secret and created none. With `deployment: false`, the secret was readable and no
deployment record was written; without it, one was. So the planned form was kept and no fallback was needed.
**Not covered:** a `v*` tag rule on an Environment, and a real cloud login.

#### What each result means

| Result | What it stops |
|---|---|
| The control does not print 20 | everything: no other call counts. Fix the set-up (plan, secret name, branch rule) and run it again |
| The control, calls 1, 2 and 4 print what they must | nothing: `deploy-cloud-run`, `run-db-job` and `ensure-firebase-auth` may be merged |
| Call 1 is refused, or prints another subject or a count above 0 | `deploy-cloud-run` and `run-db-job`. Every caller that sets nothing would be affected, so they are not merged, in either form, until the cause is known |
| Call 2 is refused, or a count is above 0 | nothing for good: `deploy-cloud-run` and `run-db-job` take the fallback form [named above](#githubs-own-deployment-is-switched-off), with this page and the tests changed to match. Calls 1 and 2 are then repeated with that form; in call 2 a count of 1 is right |
| Call 2 runs, but its subject does not end `:environment:probe-env` | `deploy-cloud-run` and `run-db-job`: the input does not do its one job |
| Call 2 prints length 0 (the control printed 20) | `deploy-cloud-run` and `run-db-job`: the object form hides the secret, so they take the fallback form. This says nothing about `ensure-firebase-auth`: it uses the plain form, which call 4 settles |
| Call 4 prints length 0 (the control printed 20) | only `ensure-firebase-auth`, and only until its page names the repository secret as *the* way to pass the value. Its code does not change. The fallback form of the other two has the same limit |
| Call 4 prints another subject, or a count other than 1 | `ensure-firebase-auth` and the fallback form: the plain form does not do what this page says |
| Call 3, whatever it prints | nothing. The form chosen here stays: the object with `!= '' && ... \|\| null`. The result is kept for a later release |

No other workflow waits for the proof run. [bootstrap-pubsub](bootstrap-pubsub.md),
[rotate-signing-keypair](rotate-signing-keypair.md) and `ensure-firebase-auth` use the plain form that other
workflows here already use, and the first two read no Environment secret.

## The revision label on built images

**Since v8.7.0.** Every image this workflow builds carries the label
`org.opencontainers.image.revision`, set to the commit the run checked out. No input, permission or
output changes. Two effects are visible: new images carry the label, and it wins over a `LABEL` of the
same name in your Dockerfile. [release-live-check](release-live-check.md) reads it. An image that
`reuse_existing_image` reuses, or one given by `image`, is not relabelled.

## Live-commit stamping

Every deploy stamps the built commit onto the service as a Cloud Run resource label
`jgd_commit=<sha>`, so the [forward-only](release-process.md) check can read back
"what is live" for this environment. Additionally, set `environment` (e.g.
`staging`) to also record a **GitHub Deployment** on that commit — the git-native
half of the record (best-effort; needs `deployments: write`, opt out with
`record_github_deployment: false`). Existing callers that set no `environment` are
unaffected — only the label is added.

Set `enforce_forward_only: true` (with `environment`) to **reject an out-of-order
deploy** — a commit older than what's already live in this environment. The guard
runs *before the build* (so a blocked deploy wastes no build), reads the live commit
from the env's latest successful GitHub Deployment, and blocks only when the
candidate is `behind` (`ahead`/`identical`/`diverged` pass, so a stage lineage switch
is allowed). It fails closed on a compare-API error. Same guard as
[`promote-image`](promote-image.md#forward-only-opt-in).

## Runtime config (v4)

From v4 the deploy carries the service's non-secret configuration and keeps the bundle secret
pinned. Four things are involved: a committed env file (plain config), the bundle secret
`<d>-env` (secret values, mounted as a file), the revision labels, and a manifest. See
[runtime-config](runtime-config.md) for the model and [MIGRATION-v4](MIGRATION-v4.md) for what a
v3 caller must change.

| Input | Default | Notes |
|---|---|---|
| `env_file` | `''` | path, in the checkout, of the YAML env file (e.g. `deploy/env.stage.yaml`). Empty = v3 behaviour, no env file |
| `generated_env` | `''` | newline `KEY=VALUE` pairs the workflow produces (e.g. `APP_VERSION`), merged into the file |
| `env_secret` | `''` | the bundle secret name, `<d>-env` |
| `env_mount_path` | — | path where the service mounts the bundle |
| `secret_keys_file` | `deploy/secret-keys.txt` | committed list of the bundle's key NAMES (one per line, `#` comments), the same file [sync-bundle-key](sync-bundle-key.md) uses. Feeds only the manifest's bundle rows; see [Manifest](#manifest). Must be a relative path without `..` |
| `pin_env` | `true` | see [Pinning the bundle](#pinning-the-bundle) |
| `manifest_retention_days` | `400` | retention of the `config-manifest.json` artifact |

### Render

A pure step merges `env_file` and `generated_env` into `$RUNNER_TEMP/env.rendered.yaml`. It
**refuses**: a key present in both inputs, and any secret-looking entry as defined by
[deploy-env-lint rule 7](deploy-env-lint.md#what-it-refuses) (secrets belong in the bundle, never
in the plain file). The step checks out `scripts/env_secret_rule.py` from this repository at the
workflow's own version and runs it, so the deploy and the PR-time lint cannot disagree; the
refusal names keys only, never values. `jgd_env_sha` is the first 8
hex characters of the sha256 of the rendered file.

### Deploy step

The deploy keeps the existing `gcloud run` step and passes the rendered file with
`--env-vars-file=<rendered>`. Both `deploy_mode`s accept it. There is no converter and the deploy
does not move to another action (owner ruling: the env file is deployed with `--env-vars-file`).
The file is the complete set of plain environment variables for the new revision; a variable not
in the file is not set by this deploy.

### Pinning the bundle

The bundle is mounted at a **version number**, not `latest`, so a revision always starts with the
secret version it was deployed with. The pin step reads the service's currently mounted
`env_secret` version:

- `latest` (a v3 service): resolve the newest ENABLED version number `N` and pass
  `--update-secrets=<mount>=<env_secret>:<N>`;
- a number: **keep it**. A deploy never moves the pin; only the bundle writers
  ([sync-bundle-key](sync-bundle-key.md) and the two rotators) do.

**Which version counts as "currently mounted" (v6.5.1).** The current pin is read from a volume on
`env_secret` that is MOUNTED (its name appears in a container's `volumeMounts`), or from an env
`secretKeyRef` on `env_secret`. A volume on the bundle secret with no mount is ignored: the run
prints a `::warning::` naming that volume and the fix
(`gcloud run services update <svc> --region=<r> --remove-volume=<name>`), and never deletes it.
Such a volume is left behind by `--remove-secrets=<path>`, which drops the mount but keeps the
volume; its version is stale after a rotation, and re-pinning it would silently undo the rotation.
Two mounted pins that disagree (two volumes, or a volume and an env ref) are an error naming every
version: the deploy refuses rather than guess. With no mounted pin at all, the deploy resolves the
newest ENABLED version, as for a new service. The same rule, with the same jq, runs in
[cloud-run-update](cloud-run-update.md) and [rollback-service](rollback-service.md); one fixture
table (`tests/fixtures/bundle_pin_cases.yaml`) drives all three.

The same pin step runs when `env_secret` is empty and then only refuses: the deploy fails when the
live template mounts a `*-env` secret at `:latest` (as a volume item or an env `secretKeyRef`), or
when `deploy_flags` / `extra_deploy_flags` mount one at `:latest` in a `--set/--update/--add-secrets`
list, unless `pin_env: false`. Only the secret ref of a secrets flag counts; `-env:latest` inside
some other flag's value does not. A service that does not exist yet passes; any other `describe`
error refuses.

**Ruling (owner, 2026-10-21): `pin_env: false` ships.** `pin_env` defaults to `true`; setting it
to `false` is an opt-out for a service with no `*-env` bundle yet, and every run that uses it
prints a warning in its summary. It exists so a caller can adopt v4 service by service.

### Labels

Each revision gets `jgd_commit` (already stamped today, see below), `jgd_env_version` (the pinned
`N`), `jgd_env_sha` (the rendered file's hash) and `jgd_run` (the workflow run). From a revision
you can therefore read back the commit, the bundle version and the env file it started with.

### Manifest

The deploy writes `config-manifest.json`: the commit, the image digest, the revision, the
`env_secret` version `N`, and the keys with their source (file, generated or bundle) and, for
non-secret keys, their value. **The deploy never reads the bundle**, not even for its key names: the
bundle rows are the names in the caller's committed `secret_keys_file`, so the deploy identity
needs no accessor role on the bundle secret. Keys only the rotator writes are not in that file and
so not in the manifest. A missing file is not an error: the manifest has no bundle rows and the run
prints a notice naming the path; a line that is not a bare key name is skipped with a warning and
never printed. It is shown as a table in the run summary and uploaded as an
artifact for `manifest_retention_days`. Secret values never appear. The repository's own maximum
artifact retention must be at least that many days, or the upload is capped by it; raising it is a
repository setting.

The artifact is named `config-manifest-deploy-<gcp_project>-<gcp_region>-<service>`; the file inside
is still `config-manifest.json`. Artifact names are unique within one workflow run, so the name
carries the target: one run that deploys two services, or the same service in two projects, or runs
this workflow and [cloud-run-update](cloud-run-update.md) for one service (that one is named
`config-manifest-update-...`), keeps every manifest. The same service in two regions has two names,
but the workflow's concurrency key is project plus service and leaves the region out, so parallel
calls for it share one queue: one runs, one waits, and when a third call arrives GitHub cancels the
one that was waiting. Call such deploys in sequence (`needs:`) if every region must run. The upload
sets `overwrite: true`, so
the same target twice in one run, or "Re-run failed jobs", replaces the artifact: **the last upload
wins**. A script that downloads the artifact by name needs the new name (before v8.3.0 it was
`config-manifest`). A legacy domain-scoped project id with a colon (`example.com:project`) is
refused in an artifact name, so for such a project the upload step fails after the service is
already live.

### Forward-only fallback

The [forward-only](#live-commit-stamping) guard reads "what is live" from the environment's latest
successful GitHub Deployment. When the environment has **no** successful Deployment (for example
after renaming `production` to `prod`, a new environment name), v3 allowed any deploy. v4 instead
reads the service's `jgd_commit` label as the baseline and compares against it. If neither exists
(the first deploy ever) the deploy is allowed, with a notice. A failed `describe` of the service
(403, a transient error) is not "no label": the guard fails closed and refuses; only a successful
describe with no label, or a service that does not exist yet, means "no baseline".

### Why the deploy job has no `environment:`

By default the deploy job declares no job-level `environment:`. It needs no environment secrets
(WIF is keyless; the bundle is pinned in Secret Manager), and an environment restricted to
`main` rejects a tag-triggered job (GitHub compares the rule with the ref that started the run).
Since v8.2.0 a caller whose account may log in only from an Environment can name one with
[`github_environment`](#running-in-a-github-environment). The `environment` **input** keeps its
meaning: the name of the GitHub Deployment record and the forward-only lineage.

## Concurrency

Always `cancel-in-progress: false` — a deploy is never cancelled mid-flight by a newer run. The key starts
with `gcp_project`, then:

| Run | Rest of the key |
|---|---|
| a deploy | `service` |
| `build_only` | `build-` and the commit that **started** the run, whatever `checkout_ref` and `image_name` are. So two images built by one run wait for each other, and a third can be cancelled: GitHub keeps one run waiting per queue |
| `build_only` with `reuse_existing_image` (added in v8.2.0) | `image-<gar_repo>/<image_name>:<image_tag>`. Different images never wait; the same image is never built twice at once. The key has no region, so the same names in two regions wait for each other. A third run on the same image and tag cancels the one that is waiting (GitHub keeps one waiting run per key): a hand dispatch can cancel a waiting run that was to add `release_tag`, and the tag is then not added until that run is started again |

## Test cases for v8.2.0

In a new file, `tests/run_deploy_split_tests.py`, against a fake `gcloud`, `gh` and `docker` that record every
call. "As today" means compared with the v8.1.0 workflow file.

1. None of the new inputs: the job's Environment is `null`; the concurrency key, the step conditions and every
   `gcloud` call are as today, for a deploy, a `build_only` run and a run with `image`.
2. `github_environment` set: the job's `environment:` is the expression above, character for character. Same
   check for `run-db-job.yml`.
3. `enforce_forward_only` with `environment: Stage` and `github_environment: stage`: refused before login.
   Without `enforce_forward_only`, or with another label: passes. Both empty with `build_only: true`: passes,
   as today. Both empty without `build_only`: today's message (`enforce_forward_only requires 'environment'`),
   not the new one.
4. Each row of the refusal table for `reuse_existing_image` and `release_tag`: exit 1, its text, no login.
5. Each row of the two-tag table: built or not, which tags were written, exit code.
6. Reading a tag fails with a permission error or a 500: exit 1, no build, no tag written.
7. `release_tag` reads back on another digest: exit 1.
8. No path runs `gcloud container images add-tag`, and none adds a tag to a *tag* reference.
9. Dry run: each row of the two-tag table gives the same refusal or a "would" line, and nothing is written.
10. `image_digest`: each row of its table, the dry run whose build step still reports a digest included.
11. The concurrency key for two images of one commit with `reuse_existing_image`: different. For the same image
    and tag started by two different commits: the same.
12. The worked example passes `actionlint`, and its two calls use only inputs that exist.
13. A released tag is never moved, each guard on its own: the read-back finds the tag on another digest (exit 1,
    no add); the add step cannot read the tag (a 500, not "not found"): exit 1, no add; a read that succeeds
    with an empty digest: exit 1, no build, `image_tag` not moved; `release_tag` `v1.2.3-rc1` and `v1.2.3.4`:
    refused before login.
14. A missing or unreadable repository: exit 1 before the tag reads, no build, no write, on a dry run too.
15. After a build, a failure in the add step says `The release tag was not written.`
16. A run-db-job and a deploy that read through `gh` or `gcloud` and get no answer, or an empty one, stop: no
    failed read is an empty result.

An existing check must change with this: `tests/run_deploy_env_tests.py`, "environment" not in the deploy job.
It becomes: the deploy job's Environment is exactly the expression above.

## Dry run

`dry_run: true` builds the image (validating the Dockerfile) but does **not**
push it or touch Cloud Run; the deploy step prints the exact `gcloud` command it
would run. Use it to preview before applying, per the repo convention that every
mutating workflow has a safe plan mode.
