# release-live-check

A reusable workflow that a deploy run calls to prove that **the image it deploys, and the image the
service runs, is the image of the release commit**. It runs signed in, in the caller's GitHub
Environment, and only reads.

[release-publish](release-publish.md) requires its result: after the deploy run it started has ended
green, it looks for a successful job `live-commit <commit>` in that run. Without it the release is not
reported as live.

For **Cloud Run only**. It does not work for GKE, static sites or downloads.

## The two calls

Call it twice in the same deploy workflow, in the same Environment. The whole workflow is in
[release-source](release-source.md#example-deploy-workflow).

| Call | Job name (set by this workflow) | Checks | When it fails |
|---|---|---|---|
| before the deploy, with **no** `service`; the deploy job needs it | `image-commit <commit>` | the image's label only | nothing was deployed |
| the last job, **with** `service` | `live-commit <commit>` | the label again, then what the service runs | the run is red; the release retries as for any failed deploy |

One call at the end would find a wrong image only after production had changed. Two examples: a caller
forgets `checkout_ref`, so the head of the base branch is built; or the image was built before the label
existed. The first call stops both before the deploy. The version is still spent, because the version tag
is already on that image and a release tag is never moved.

```yaml
  live:
    needs: [source, image, deploy]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/release-live-check.yml@v8.10.0   # since v8.7.0
    with:
      commit: ${{ needs.source.outputs.commit }}
      image_digest: ${{ needs.image.outputs.image_digest }}
      service: service-a
      github_environment: production
      image_path: <region>-docker.pkg.dev/<registry-project>/<repo>/<name>
      gcp_project: <service project>
      gcp_region: <region>
      service_account: <release account>
      wif_provider: <workload identity provider>
```

## What you pass

| Input | Notes |
|---|---|
| `commit` | the release commit, from the `release-source` job |
| `image_digest` | the bare `sha256:<64 hex>` output of the build job. Anything else, an empty value too, fails before any registry read |
| `image_path` | `<region>-docker.pkg.dev/<project>/<repo>/<name>`, with no tag and no digest |
| `service` | the Cloud Run service. Leave it empty for the image-only call |
| `gcp_project` | the project of the service; for the call with `service` |
| `gcp_region` | the region of the service; for the call with `service` |
| `service_account` | the account the job signs in as |
| `wif_provider` | the workload identity provider for that sign-in |
| `github_environment` | the Environment of the calling repo the job runs in, named the same way as in [deploy-cloud-run](deploy-cloud-run.md#running-in-a-github-environment) |

Pass `image_path`, the project, the region and the account as plain inputs of the caller, never as an
output of another job: GitHub drops a job output that holds a masked value, and a full image reference
holds the project id.

## What it reads

The job signs in before the first read. It reads the image's manifest and config through the
registry's HTTP API.

1. **The label.** A build from the shared workflow pushes an image **index**, not a plain image: the
   digest names a list with a `linux/amd64` child and an attestation child, and an index has no labels.
   The check reads the manifest at the digest; for an index it takes the `linux/amd64` child, prints that
   child's digest and reads `org.opencontainers.image.revision` from that child's config. A plain image is
   read directly. The index must hold **exactly one** `linux/amd64` child: none fails, and so do two or
   more, because the one that was read need not be the one that runs.
2. **What the service serves**, from `status.traffic`: exactly one entry may carry traffic, at 100
   percent. An entry at 0 percent, such as a tagged target kept on an older revision, is not counted. That
   revision's image digest must equal `image_digest`. The latest ready revision is **not** used: after a
   rollback that pins traffic, the newest revision is ready and serves nothing.
3. Every read must answer. A read that fails is a failure, never a pass.

## Refusals

| When | Message |
|---|---|
| the serving revision runs another image | `the revision <rev> that serves <service> runs <digest>; the image of commit <sha> is <digest2>` |
| traffic is split | `<service> does not serve all traffic from one revision` |
| `image_path` is not an Artifact Registry path, or `service` is given without `gcp_project` and `gcp_region` | `could not read <what> (<why>): not proven, so not live` |
| `image_digest` has the wrong shape (before any registry read) | `could not read the image (image_digest '<x>' is not sha256:<64 hex>): not proven, so not live` |
| the image index has no `linux/amd64` image, or more than one | `could not read the image (<why>): not proven, so not live` |
| the label names another commit | `image <ref> carries revision '<value>', not commit <sha>` |
| no label | `image <ref> carries no org.opencontainers.image.revision label` |
| a read failed | `could not read <what> (<error>): not proven, so not live` |

## Conditions of use

- The service sends **all traffic to one revision**. A deploy that sends no traffic, or part of it, to the
  new revision cannot use this check.
- The image carries the revision label. **An image built before the label existed cannot be released in
  dispatch mode.**
- Cloud Run. A GKE service keeps the string form of `deploy_workflow`; nothing refuses it early, so the
  check would fail only after its deploy.
- Where the Environment has required reviewers, **each call is one more approval**.

## The revision label

[deploy-cloud-run](deploy-cloud-run.md#the-revision-label-on-built-images) writes
`org.opencontainers.image.revision` on the images it builds, with the commit it really checked out. A
build with your own tooling adds the label itself.

## Permissions

The calling job grants `contents: read` and `id-token: write`, and the workflow's job holds no other
permission. In Google Cloud the sign-in account only reads: the Cloud Run service and its serving
revision, and the image's manifest and config in Artifact Registry.

The account needs these three permissions, and no more:

| Read | Call | Permission | Granted on | Reference page |
|---|---|---|---|---|
| the service's traffic (call with `service`) | `gcloud run services describe` | `run.services.get` | the service | [namespaces.services.get](https://docs.cloud.google.com/run/docs/reference/rest/v1/namespaces.services/get) |
| the serving revision (call with `service`) | `gcloud run revisions describe` | `run.revisions.get` | the service's project | [namespaces.revisions.get](https://docs.cloud.google.com/run/docs/reference/rest/v1/namespaces.revisions/get) |
| the image's manifest and config (both calls) | `GET /v2/.../manifests/...` and `/blobs/...` | `artifactregistry.repositories.downloadArtifacts` | the Artifact Registry repository | [Artifact Registry roles and permissions](https://docs.cloud.google.com/iam/docs/roles-permissions/artifactregistry) |

The registry reads are calls of the Docker registry protocol, which has no reference page per method:
`downloadArtifacts` is taken from the roles page, where `roles/artifactregistry.reader` holds it. The
predefined role `roles/run.viewer` holds the two Cloud Run permissions. The access token itself needs
no permission beyond the sign-in: the workload identity binding that lets the repo act as the account.
This set has not been tried against a real project.

## What it proves, and what it does not

At the moment it ran, the service sent all traffic to the digest of an image labelled with this commit.

- It trusts whoever built the image to have labelled it truthfully.
- It trusts the service repo's workflow to call it. A writer of that repo can leave it out, or add a job
  with the same name. It turns an accident into a red release; it does not stop intent.
- It is one moment in time. A later deploy by hand changes what is live.

## Verification

`tests/run_release_live_check_tests.py` runs the workflow's script against a stubbed `gcloud` and a fake
registry, with a case for each refusal above. Two local servers on `127.0.0.1`, read with the real
`urllib`, check that the access token reaches the registry and is not sent on to the address a blob read
is redirected to. No test needs a network.
