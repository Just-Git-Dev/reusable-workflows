# release-source

A **composite action** that is the first job of a deploy workflow which is started on the base branch
with a release tag as an input. It answers one question before any job can sign in to a cloud: **is
this run a release of this commit, or a build of the base branch?** It refuses everything else.

It only reads, through the GitHub API with the job's `GITHUB_TOKEN`, and clones nothing.

```yaml
- uses: Just-Git-Dev/reusable-workflows/actions/release-source@v8.10.0   # since v8.7.0
  with:
    tag: ${{ inputs.tag }}
    commit: ${{ inputs.commit }}
```

## Why this exists

A release can publish first and then start the deploy on the base branch
(`"deploy_workflow": {"file": "deploy.yml", "start": "dispatch"}`, see [release-flow](release-flow.md)).
Such a run is on the base branch, not on the tag, so its own ref and `github.sha` say nothing about the
release. A person can also start the same workflow by hand. The deploy file therefore has to check the
tag and the commit itself, before it signs in.

It is a shared action and not a snippet to copy, because a copied security check drifts and a wrong
copy fails open. The release plan can also recognise a call of the action; it cannot recognise a snippet.

## Two modes

The output `mode` says which one the run is in.

| Run | `mode` | What it does |
|---|---|---|
| `workflow_dispatch` | `release` | Refuses unless: the inputs have the right shape; the run's own ref is the base branch; the tag exists and is annotated; it resolves to the `commit` input; that commit is on the base branch. |
| `push` whose ref is the base branch | `build` | There is no tag and no input. The commit is the pushed commit (`GITHUB_SHA`). No API call is made. |
| any other event, or a push on another ref | refused | |

## Inputs

| Input | Meaning |
|---|---|
| `tag` | The release tag, `vX.Y.Z`. Empty on a push. |
| `commit` | The 40-character lowercase commit the tag must resolve to. Empty on a push. |

Inputs reach the script through `env:` and are never interpolated into it.

## Outputs

| Output | Meaning |
|---|---|
| `commit` | The commit to check out, build and deploy. Use this, never `github.sha` or `github.ref_name`. |
| `image_tag` | `sha-` plus the first 12 characters of the commit. |
| `mode` | `release` or `build`. |

## Refusals

| When | Message |
|---|---|
| bad tag input (dispatch) | `tag '<x>' is not vX.Y.Z` |
| bad commit input (dispatch) | `commit '<x>' is not a 40-character sha` |
| the run is not on the base branch | `this run is on '<ref>'; a release deploy starts from refs/heads/<branch>` |
| no such tag | `tag <tag> does not exist` |
| lightweight tag | `tag <tag> is not an annotated tag` |
| commit not on the base branch | `commit <sha> of tag <tag> is not on <branch>` |
| the tag is another commit | `tag <tag> is commit <sha>, not the commit <input> this run was started for` |
| another event | `this run was started by '<event>'; a release deploy is started by workflow_dispatch, a build by a push to <branch>` |

`<branch>` is the repo's default branch (`github.event.repository.default_branch`). There is no input
for it, and the release plan demands that `base_branch` is that branch. The branch check passes only
when GitHub's comparison says the commit is on the branch. Any other or empty result is the "is not on"
refusal, and a read that fails stops the run with its HTTP status.

## What the deploy workflow must offer

1. `on: workflow_dispatch` with the inputs `tag` and `commit`, both required strings. No `release`
   trigger, no `workflow_run` trigger, no trigger that fires on a tag push, and no other workflow file
   that starts on the release, the tag or another workflow and calls this one, directly or through other
   workflow files. A further input is
   allowed only when it is optional: the release sends `tag` and `commit` and nothing else.
   The file may also build on a push to the base branch: `on: push` whose `branches` name that branch
   only, with no `tags`.
2. The release gate lives in **its own workflow file**, started by the tag push. The plan needs a
   successful `release-gate` check run on the tagged commit, and a run of the deploy workflow on the tag
   ref is refused.
3. `run-name: Deploy ${{ inputs.tag }}`, matching the config's `deploy_run_name`. The plan renders the
   title for the release tag, so only the [two title forms](release-flow.md#the-two-title-forms) pass.
4. A first job, `source`, with `contents: read` only, in no Environment and with no `id-token`. It runs
   this action. Its `outputs` pass on the action's `commit` and `mode` (and `image_tag`) where another
   job reads them. Neither the job nor the action's step has `continue-on-error`, and the step has no
   `if`: a refusal must fail the job.
5. Every job that signs in needs `source`, directly or through other jobs, names the GitHub Environment
   and uses the commit from the output. This includes side jobs such as a database backup, checks or
   labels. A job that calls a shared workflow can be put in an Environment only through that workflow's
   own input, so a shared workflow without `github_environment` cannot be used for such a job.
   A job that reads an output of `source` lists `source` in its own `needs`: GitHub fills
   `needs.source` only for direct needs, and reads anything else as empty. A job that can sign in has
   no `always()`, `failure()`, `cancelled()` or `success()` in its `if`, unless the same condition
   also requires `needs.source.outputs.mode == 'release'` or `success()`: otherwise it runs although
   `source` refused. Put the whole condition inside one `${{ }}` or use none: with text outside the
   braces GitHub reads a string, which is always true.
6. **Everything that touches the registry happens in a run on the base branch**, in a job before the
   deploy job: [deploy-cloud-run](deploy-cloud-run.md#a-release-deploy-started-on-the-base-branch) with
   `build_only`, `reuse_existing_image`, `require_existing_image`, `release_tag` and
   `github_environment`. Pass as `image_tag` the tag your build of the base branch uses, with the same
   build inputs. Where the file also builds on push, this job is that build.
   - `require_existing_image: ${{ needs.source.outputs.mode == 'release' }}` makes a release run stop,
     instead of building, when `image_tag` is not in the registry. A wrong tag, or a commit that the base
     branch never built, therefore stops the run **after the publish**, and the retries stop too. Without
     the input a missing image is built, and another tag then builds a second image.
   - **A repo whose release run itself builds the image must leave `require_existing_image` out.**
   - The image must be the image of the commit and carry the label
     `org.opencontainers.image.revision`. The shared workflow writes it; with your own build tool, add it.
   - The version label (`release_tag`) is written **before** the first live check. If that check fails,
     nothing is deployed, but `vX.Y.Z` already sits on that image and a release tag is never moved:
     **that version is spent** and a successor version is needed.
   - What catches a commit that was never built **before** the publish is the service's `ci` list in the
     release config. Name the file that builds the base branch there (this deploy file, or the other file):
     the plan then requires a green push run of it at the released commit. Where the push trigger has a
     path filter, a green run of an earlier commit is accepted instead, and this commit has no image.
7. [release-live-check](release-live-check.md) is called **twice**: once without a service, which the
   deploy job needs, and once with the service, as the last job. The plan checks that the second call
   needs the first; it cannot tell which job deploys, so "the deploy job needs the first call" is yours
   to keep.
8. A `concurrency` group for the deploy, without cancel. See [Concurrency](#concurrency).
9. If you use `enforce_forward_only`, offer a way to turn it off for one run, and pass `environment`.
   The guard refuses a commit older than the live one, and a rollback is exactly that. Add a third,
   optional input such as `rollback` (boolean, default false) and pass
   `enforce_forward_only: ${{ !inputs.rollback }}`. The release never sends it, so a release always runs
   with the guard on. The guard also needs `environment`, the label of the deployment records, and that
   label must **differ from the `github_environment` name** in any letter case. Both refusals would come
   in the deploy job, after the Release is public.
10. In a file that also builds on push, **only two jobs may run on a push: `source` and the build.**
    Every other job carries `if: needs.source.outputs.mode == 'release'`: the deploy, both live checks
    and every side job. Without it such a job runs on every push, on unreleased code. The plan refuses
    a file that misses the condition; "the build" is a call of `deploy-cloud-run` with
    `build_only: true`. A project that builds on push with its own tooling does that in another file.
    The plan also refuses a push trigger that could fire for a tag: every one without `branches`
    (`on: push`, an empty `push:`, `paths` only) and every one with `tags`.
    **A trap:** if the deploy job needs a side job that its own condition skips, the deploy and the last
    live check are skipped too and the run ends green. A release catches that, because the
    `live-commit` job is missing. A start by hand does not: read the run's jobs, not its tick. Where the
    Environment has required reviewers, every push build waits for an approval too.

## Example deploy workflow

The push trigger is optional. A repo that builds in another file leaves it out, and `source` then only
runs in release mode. That other file must build the base branch under the same `image_tag` and be named
in the service's `ci` list (item 6), or every release stops after the publish. A repo whose release run
itself builds the image also leaves out `require_existing_image`. This example has not been run.

```yaml
name: Deploy
run-name: ${{ inputs.tag && format('Deploy {0}', inputs.tag) || 'Build main' }}
on:
  push:                         # optional: this file also builds each commit of main (build mode)
    branches: [main]
  workflow_dispatch:
    inputs:
      tag:
        description: 'Release tag vX.Y.Z'
        required: true
        type: string
      commit:
        description: 'The 40-character commit the tag must resolve to; it must be on main'
        required: true
        type: string
      # with the forward-only guard, also: rollback (boolean, default false), item 9
permissions:
  contents: read
concurrency:                    # a push run never shares the release's group
  group: ${{ inputs.tag && 'deploy-production' || format('build-{0}', github.sha) }}
  cancel-in-progress: false
jobs:
  source:                       # no Environment, no id-token: this job cannot sign in
    runs-on: ubuntu-latest
    outputs:
      commit: ${{ steps.s.outputs.commit }}
      image_tag: ${{ steps.s.outputs.image_tag }}
      mode: ${{ steps.s.outputs.mode }}
    steps:
      - id: s
        uses: Just-Git-Dev/reusable-workflows/actions/release-source@v8.10.0   # since v8.7.0
        with:
          tag: ${{ inputs.tag }}
          commit: ${{ inputs.commit }}
  image:                        # push: the build of main. release: reuse it, add the version label
    needs: source
    permissions: {contents: read, id-token: write, deployments: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    with:
      build_only: true
      reuse_existing_image: true
      require_existing_image: ${{ needs.source.outputs.mode == 'release' }}   # a release never builds; since v8.7.0
      github_environment: production
      checkout_ref: ${{ needs.source.outputs.commit }}
      image_tag: ${{ needs.source.outputs.image_tag }}   # the tag your build of main uses
      release_tag: ${{ inputs.tag }}                     # empty on a push: no version label
      require_semver: false
      also_tag_latest: false    # the default is true, and reuse_existing_image then stops the run
      gcp_project: <service project>                     # these six as in deploy-cloud-run.md
      gcp_region: <region>
      gar_repo: <repo>
      image_name: <name>
      service_account: <release account>
      wif_provider: <workload identity provider>
  image-check:                  # the image only: its label is the commit. Nothing deploys before it
    needs: [source, image]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/release-live-check.yml@v8.10.0   # since v8.7.0
    with:
      commit: ${{ needs.source.outputs.commit }}
      image_digest: ${{ needs.image.outputs.image_digest }}
      github_environment: production
      image_path: <region>-docker.pkg.dev/<registry-project>/<repo>/<name>   # plain inputs, never
      service_account: <release account>                                     # an output of
      wif_provider: <workload identity provider>                             # another job
  deploy:                       # the same shared workflow, given the digest: it builds nothing
    needs: [source, image, image-check]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write, deployments: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@v8.10.0
    with:
      image: <region>-docker.pkg.dev/<registry-project>/<repo>/<name>@${{ needs.image.outputs.image_digest }}
      github_environment: production
      service: service-a
      checkout_ref: ${{ needs.source.outputs.commit }}   # stamped on the service as its commit
      image_tag: ${{ needs.source.outputs.image_tag }}   # writes no tag here; the run needs a name
      require_semver: false
      also_tag_latest: false
      gar_repo: <repo>                                   # required, though not used with image
      image_name: <name>                                 # required, though not used with image
      gcp_project: <service project>
      gcp_region: <region>
      service_account: <release account>
      wif_provider: <workload identity provider>
      # with the forward-only guard (item 9), also:
      #   environment: service-a-production          # a label, NOT the Environment's name
      #   enforce_forward_only: ${{ !inputs.rollback }}
  live:                         # the last job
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

`also_tag_latest: false` is not optional in the `image` job: the default is true and, with
`reuse_existing_image`, the run stops with `reuse_existing_image needs also_tag_latest: false`.

## Concurrency

A group keeps **one** pending run, and a third start cancels the second. The release re-runs a cancelled
run, which then cancels the other. So **do not start a deploy by hand while a release runs.** A file that
also builds on push gives its push runs another group, as the example does: in one shared group, a push
that arrives while one release deploys and the next waits would cancel the waiting release.

Where the Environment has required reviewers, each live check is one more approval, and the wait counts
against the 45 minutes the release waits for the deploy.

## Rolling back

A rollback job signs in as the release account, so it starts on the base branch and names the
Environment. [rollback-service](rollback-service.md) can name the Environment from the
first release after v8.9.0 (not released yet); before that it cannot, and an old run on a
tag ref cannot be re-run under an Environment that allows only the base branch.

- **To a version released after the move to this form:** start the deploy workflow on the base branch
  with that tag and its commit, with the forward-only guard off. While the registry still has the image
  under the tag your build uses, it is reused and the live check passes.
  Once the clean-up has removed the image (by default it keeps the newest 5 releases), the start stops
  at the image job if it passes `require_existing_image`; without that input it builds the old commit
  again and puts the old version tag on the new, untested image.
- **To a version released before the move:** the form above does not work. That image has no revision
  label, so the first live check fails. Use a small workflow of your own, started by hand on the base
  branch, whose one job calls `deploy-cloud-run` with `image` = the old image by digest,
  `github_environment`, `checkout_ref` = the old version's commit and the forward-only guard off. It
  calls no live check and is not a release, so the next plan still reads the newer version as live.
- **Test that second route once, with its job in the Environment, before the release account is narrowed
  to the Environment.** A dry run (`dry_run: true`) is enough to prove the sign-in and the read of the
  old image; it does not prove that the old version starts.

See [deploy-cloud-run](deploy-cloud-run.md#a-release-deploy-started-on-the-base-branch) for what each
input does in these runs.

## What it does not do

- **It does not replace narrowing the release account.** The check sits in the workflow file on the base
  branch. It does nothing against a workflow on another branch that signs in as the release account
  directly.
- **A writer of the repo can still start the deploy with any old annotated tag and its commit**, and so
  put an old version live. Required reviewers on the Environment are the control, where the GitHub plan
  offers them.
- It is the service repo's own file that calls it. A change on the base branch can remove the call.

## Verification

`tests/run_release_source_tests.py` runs the shipped script against a fake API, with a case for every
refusal above.
