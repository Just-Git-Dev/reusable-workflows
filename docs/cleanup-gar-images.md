# cleanup-gar-images

Sweeps a Google Artifact Registry Docker repo on a **release-relative** policy:
what survives is decided by your release history, not by the calendar.

> **v2.0.0 is a breaking change.** `sha_tag_pattern`, `sha_retention_releases`,
> `untagged_max_age_days` and `tagged_max_age_days` are **gone**. See
> [Migrating from v1](#migrating-from-v1) — and read
> [DECISIONS.md](../DECISIONS.md) for why the age model was retired.

## The model

Per image name, every artifact is one of two things:

- **RELEASE** — carries a tag matching `release_tag_pattern` (default `vX.Y.Z`)
- **BUILD** — everything else: commit-sha tags, `:latest`-only images, other tag
  schemes, and untagged manifests including buildx index children

There is no third category, so there is no artifact the policy cannot see. That
is the fix for v1's worst trait: its window only recognised images whose tag
matched `sha_tag_pattern`, so on a repo that tags no commit shas the window
protected *nothing* and age silently made every decision.

An artifact is **kept** if any of these holds:

1. its digest is live on a Cloud Run Service or Job, in `gcp_project` or (since v8.2.0) in a project
   listed in [`live_image_projects`](#images-that-run-in-another-project-live_image_projects). Live means
   [every container, and every revision that gets traffic](#what-runs-is-protected-every-container-every-revision-with-traffic)
2. it carries a tag in `keep_tags` or matching `keep_tag_prefixes`
3. it is among the most-recent `keep_semver_count` **releases**
4. it is a **build newer than the boundary** — the `build_retention_releases`-th
   most recent release. That is your pending builds plus a rollback window, and
   it is what protects the `:<sha>` promotion source under build-once
5. it is an untagged **child of a release being kept** (see below)

Everything else is deleted once it is more than `grace_period_days` **older than
the oldest image kept by rules 3–4**.

If **zero** live digests resolve, the workflow aborts rather than treating the
whole repo as garbage. It also deletes nothing when it
[cannot read everything that runs](#what-runs-must-be-readable).

### What runs must be readable

> **Changed in v8.2.0, for every caller.** Two changes in what a run does reach a caller who sets nothing new.
> First: before it, a failed listing or describe was skipped without a word, and the run stopped only
> when *no* image resolved at all. So an image that only an unread service or job was running could be deleted.
> Second: [more images are protected](#what-runs-is-protected-every-container-every-revision-with-traffic).
> The sweep now keeps what v8.1.0 kept, plus the images that only a further container or an older revision runs.
> It never deletes an image that v8.1.0 kept.

Before it plans anything, the sweep reads every Cloud Run service and job, and the revisions the services
name. **If any part of that cannot be read, the run deletes nothing and fails**, on a dry run too. It reads all
it can first, then prints one line per problem, each followed by Google's own error:

`::error::could not read running images in <project>/<region>: <what> (as <service_account>). Nothing was deleted.`

| `<what>` | When |
|---|---|
| `the list of services` / `the list of jobs` / `the list of revisions` | the call failed, any page of it failed, or the answer is not a service, job or revision list |
| `the revisions named by the services` | a `traffic` field, or a `revisionName` or `latestReadyRevisionName` in it, has the wrong type |
| `service <name>` / `job <name>` | a container of its current template has no image |
| `service <name>, image <ref>` / `job <name>, image <ref>` | the image is in this repository and its tag does not resolve to a digest, or the digest is not `sha256:` plus 64 lower-case hex digits, or the image text has a control character, a space, or a capital letter in the host (a reference with no slash has no host) |
| `revision <name> of service <svc>` | the revision is named by the service and is not in the list of revisions, even after a second read of both. Or a container of it has neither an image nor a digest |
| `revision <name> of service <svc>, image <ref>` | as the line above for images: a tag that does not resolve, or an odd digest or image text |

This reading comes before any unlock and any delete.

**When everything is readable, the plan can only keep more.** With `live_image_projects` empty, a caller whose
services have one container each and whose traffic is on the newest revision gets the delete plan v8.1.0 makes.
The summary is the same too, when `live_image_projects` is empty.

What a healthy caller gets:

| `gcp_project` has | Result |
|---|---|
| services and no jobs, or jobs and no services | the sweep runs, as before. A listing that *succeeds* and is empty is not a problem |
| no services and no jobs, or none that run an image from this repository | the run fails with `No live digests resolved for <repo>. Aborting for safety.`, exactly as before |
| the Cloud Run API switched off | the run fails, now with the message above. It already failed before v8.2.0: both listings failed, so no image resolved |
| an account that may list services but not jobs, or the reverse | **newly red.** It used to be green and blind to the other half. Give the account `roles/run.viewer`, which [this page always asked for](#required-iam) |
| a custom role without `run.revisions.list` | **newly red**, as soon as a service names a revision. `roles/run.viewer` has the permission (read live 2026-12-17) |
| a call that fails once | **newly red** for that run. Nothing is lost: the next run deletes what this one did not |

**How the lists are read.** `gcloud run services list` and `gcloud run jobs list` make one request and drop the
"there is more" token, so a long list could be cut short unseen. The sweep therefore calls the same regional
Cloud Run v1 API itself, with the account's own access token, and repeats the call with `continue=<token>`
until an answer has no `metadata.continue`. These all count as "could not read": a non-200 answer (even
one whose body looks like a list), a curl that exits non-zero, an empty body, an answer that is not a JSON
object, an answer whose `kind` is not the one asked for (`ServiceList` for services, `JobList` for jobs),
an answer that has an `error` field, `items` that is not a list of objects, a `metadata` that is not an
object or a `metadata.continue` that is not text, a token seen twice, an `unreachable` that is not a list or
is not empty, or an `unreachable` that cannot be read.
The images are taken from the list entries themselves, so there is no call per service. The revisions are one
more list, read the same way, once per project and region (`serving.knative.dev/v1/namespaces/<project>/revisions`,
kind `RevisionList`). It is not read when the project has no service, or when no service names a revision.
Every container received must come out as one row: if the count of rows is not the count of containers
(an entry with no container counts as one), the run fails, so one odd entry cannot make the entries after it
vanish.

Google's own error text is printed between `::stop-commands::` and its matching resume line, with a random
token, so a text that starts with `::` cannot act as a workflow command.

Confirmed live on 2026-12-17: for an **empty** list, the services answer has `kind` `ServiceList` and the jobs
answer has `kind` `JobList` (not `JobsList`), each with HTTP 200, an `apiVersion`, a `metadata.selfLink` and no
`items` key. Also read live that day, on a private project with 3 services, 1 job and 32 revisions:
a services answer with entries, and `metadata.continue` followed to a second page for services; a
`RevisionList` with HTTP 200 whose `metadata` has `continue` and `selfLink` when there is a further page (asked
with `limit=2`), all 32 on one page without a limit, and no `unreachable`.

Not read live, and so resting on Google's API reference and on test stubs only: the paging of **jobs**, the last
page of a list, and a filled `unreachable`. A field that differs from what the sweep reads does not always
stop the run. Some differences do: a wrong `kind`, an `error`, a field of the wrong type. Others cannot be seen.
For example a next-page token under another name looks like the last page, so the entries after it would not
be read and their images could be deleted. Watch the first runs of a new caller.

### What runs is protected: every container, every revision with traffic

> **Changed in v8.2.0, owner's decision 2026-12-17.** The sweep protects the image of **every container** of a
> service or job, and of **every revision of a service that gets traffic**, not only the first container of the
> newest version. Reason: after a rollback, traffic stays on an older revision, and its image must not be deleted.

The rule, for each project and region read:

1. **Template.** Every container of a service's current template, and of a job's current template, is recorded.
   Before, only the first one was.
2. **Revisions.** For each service, the revisions named in `status.traffic` **and** in `spec.traffic` are
   protected, whatever their percent. An entry at 0 percent with a tag is still reachable at its tag address.
   An entry with no `revisionName` (`latestRevision`) means `status.latestReadyRevisionName`. That revision is
   protected whenever it is set, because it can differ from the template while a new revision fails to start.
3. **One list.** Revisions are read with one paged list per project and region, strict like the other two
   lists. There is no call per service. If no service exists, or none names a revision, the list is not read.
4. **A named revision that is not in the list is a problem**: nothing is deleted. First the sweep allows for a
   deploy between the two reads: it reads the services and the revisions once more. Only if a named revision is
   still missing does the run fail.
5. **The images of a revision are the union of everything that can name them**, and one source never replaces
   another: every digest in `status.containerStatuses[]`, `status.imageDigest`, and the spec reference of each
   container. A digest may be `path@sha256:...` or a bare `sha256:...`; a bare one counts for this repository.
   A spec reference that is a digest is always recorded; one that is a tag is resolved and recorded as well.
   If a tag does not resolve it is a problem only when a status digest **of this repository** is known for
   that container (a status entry of the same name, or any status digest when the revision has one container);
   with one, the tag may be long gone and the run goes on. A status digest of another repository, or one under
   another path, does not excuse it. Whether a reference is in this repository is judged per
   reference, so one reference of another repository never hides ours. A status digest in a form that is
   not known stops the run. An `imageDigest` of `""` or `null` counts as absent. A `containerStatuses` that is
   present and is not a list stops the run. A bare `sha256:` digest is protected, but when the container it
   belongs to names an image of another repository it does not count towards `No live digests resolved`.
6. **Problems and skips.** A container with no image is a problem, unless it has a status digest of its own.
   An image of another repository is skipped. The same digest seen twice is fine. `No live digests resolved`
   keeps its meaning: it looks at the digests of `gcp_project` as before.
7. **Protecting more is the only change.** An image deleted before and kept now is wanted. An image kept before
   and deleted now would be a bug: the tests check that the live set is a superset of v8.1.0's, and that for
   single-container services with traffic on the newest revision the delete plan is identical.

**Not seen, and so not protected:** Cloud Run worker pools; regions you do not name; revisions that have no
traffic and no tag; an execution of a job that is still running from an older template. Also not seen: a deploy
or a rollback that happens between the read and the delete. The sweep decides from what it read at the start
(v8.1.0 has the same gap), so a revision that gets traffic only after the read is not protected by this run.

**Read live on 2026-12-17** (a private project: 3 services, 32 revisions, one `limit=2` page): `spec.traffic[]` of
a service has only `latestRevision` and `percent`, with no `revisionName`; `status.traffic[]` has
`latestRevision`, `percent` and `revisionName`; `initContainers` are absent from the template. Every revision had
`spec.containers[].image` as `path@sha256:...`, a `status.imageDigest` and `status.containerStatuses[]` with
`name` and `imageDigest`, both `path@sha256:...`, and the digest equalled the spec's in all 32. The 3 revisions
named in `status.traffic` were in the list.

**Not seen live, and so resting on Google's API reference and on stubs only:** a service with more than one
container, a revision whose spec holds a tag, traffic on an older revision or split between revisions, a tagged
traffic target, the second page of revisions, and Google's default page size.

**Access:** the account needs `run.revisions.list`, as well as the permissions for services and jobs.
`roles/run.viewer` has it. See [Required IAM](#required-iam).

### The fail-safe: no releases means nothing is deleted

Fewer than `build_retention_releases` releases for an image ⇒ no boundary ⇒
**every build is kept, at any age**. A repo that has never released, or one whose
`release_tag_pattern` is wrong, is left completely alone.

That is deliberate, and it is the direction a destructive workflow should fail
in. The cost is that a *misconfigured* repo looks exactly like a healthy
pre-release one, so the run **warns** when an image has no release-tagged
artifacts at all. Silence is the thing to be afraid of: `<consumer-A-project-id>` ran green at
`deleted=0` for six consecutive days while its registry grew to 580 MB.

### Making an inert sweep fail

A warning on a green run is easy to miss: another consumer had one image tagged
`0.1.x` (no `v`), the default `release_tag_pattern` never matched it, and every daily
run finished green at `deleted=0` for weeks with 2.68 GB kept. Set `fail_on_inert: true`
and the run goes **red** when any image has **zero** release-tagged images.

- An image with *some* releases, but fewer than `build_retention_releases`, is still only
  a warning: that is the normal state of a young service.
- The run fails **at the end**, after deletions and the immutable-tag end-state step, so
  healthy images are still cleaned and the repository is never left unlocked.
- **Dry runs fail too**, so a scheduled preview surfaces an inert image as well.
- The error names the image and the pattern. Fix it by correcting the tag format, setting
  `release_tag_pattern` to match, or listing the image in `allow_inert_images` (e.g. a
  service that has legitimately published no release yet).
- The plan JSON records `inert` and `inert_allowed` either way, and the step summary has an
  "Inert images" section. Deletion behaviour is unchanged.

```yaml
    with:
      fail_on_inert: true
      allow_inert_images: 'pre-release-svc'
```

### The cutoff is anchored to your artifacts, not to `now`

`grace_period_days` is measured back from the oldest image the release policy
retained — not from the current time. At the default `0` the cutoff *is* that
image, so anything older goes on the next sweep.

This is what makes a plan reproducible. Under v1's `age >= 15d` rule, two dry
runs 2m27s apart legitimately produced different plans, because two untagged
digests crossed the 15-day line in between — and the difference was read as a
behaviour change in the workflow. Nothing here depends on the wall clock, so two
sweeps minutes apart agree.

**Deliberately excluded from the anchor:** live digests and `keep_tags`
protections. They still keep their own digest, but they do not move the cutoff —
otherwise one service pinned to a year-old image, or an ancient `buildcache` tag,
would drag the cutoff back with it and quietly disable the sweep for the whole
repo.

### Age comes from `createTime`

Not `updateTime`. GAR bumps `updateTime` whenever a tag is **moved off** a
digest, so an image reads as "days since the last tag churn" rather than its real
age. A digest pushed 2026-06-30 still reported 28d on 2026-08-11 because
`latest` had moved off it two weeks after the push.

v2 uses one clock everywhere — ranking releases, placing the boundary, measuring
the cutoff. v1 used three different notions of time in adjacent blocks, so its
keep-set and its window could disagree about which release was second-most-recent.
`createTime` first, falling back to `uploadTime` then `updateTime` for the rare
record that omits it.

### Multi-arch indexes: children of kept releases are kept

A `docker buildx` push is an **index**, not an image. The tag names a manifest
list whose children — `linux/amd64`, plus the `unknown/unknown` attestation
manifest — are untagged manifests in their own right, and therefore *builds*.

GAR refuses to delete a child while its parent index exists (`referenced by
parent manifests`). So a child of a release we are keeping is **kept**, not
queued: attempting it every run is guaranteed waste, and it is what made these
plans ~95% impossible candidates fleet-wide. A child whose parent is being
deleted in the same run **is** queued — phase 1 removes tagged indexes first and
`--delete-tags` cascades.

Anything still blocked at execution time is reported under `blocked_by_parent`
with the parent holding it. If a run plans deletions and removes none, it emits a
warning rather than passing quietly.

## Inputs

| Input | Required | Default | Notes |
|---|---|---|---|
| `gcp_project` | yes | — | |
| `gar_repo` | yes | — | Artifact Registry repository name |
| `wif_provider` / `service_account` | yes | — | |
| `gcp_region` | no | `asia-southeast1` | region of both the GAR repo and Cloud Run |
| `keep_semver_count` | no | `5` | most-recent `vX.Y.Z` digests kept per image |
| `release_tag_pattern` | no | `^v\d+\.\d+\.\d+$` | regex (Python `re.match`); an artifact carrying a matching tag is a RELEASE, everything else is a BUILD |
| `build_retention_releases` | no | `2` | keep builds newer than the Nth-most-recent release. Must be ≥1 and ≤ `keep_semver_count` |
| `grace_period_days` | no | `0` | reprieve for artifacts outside the keep-set, measured back from the oldest release-policy-retained image |
| `keep_tags` | no | `latest` | exact tags never deleted. **`buildcache` was removed from this default in v2.4.0** — see [`buildcache` and registry build caches](#buildcache-and-registry-build-caches) |
| `keep_tag_prefixes` | no | `hotfix-,rc-,debug-` | tag prefixes never deleted |
| `cleanup_latest_tag` | no | `true` | delete a **stranded** `:latest` tag. Removes the tag reference only, never a digest, and only where `:latest` cannot be live. See [Stranded `:latest`](#stranded-latest) |
| `immutable_tags_policy` | no | `enforce` | state the repository is left in after an applied sweep: `enforce` \| `preserve` \| `unlock`; see [Immutable tags](#immutable-tags) |
| `relock_immutable_tags` | no | `true` | **deprecated** — `false` still means "leave it unlocked" and folds into `immutable_tags_policy: unlock` |
| `dry_run` | no | `true` | `true` prints the plan and deletes nothing |
| `fail_on_inert` | no | `false` | `true` ends the run **red** if any image has zero release-tagged images. Fails last, dry runs included; see [Making an inert sweep fail](#making-an-inert-sweep-fail) |
| `allow_inert_images` | no | `''` | comma-separated image names (last path segment of the package) exempt from `fail_on_inert`; they keep the warning only |
| `live_image_projects` | no | `''` | **added in v8.2.0.** JSON list of up to 3 more projects to read running images from, each with its own login. Empty = `gcp_project` only. See [Images that run in another project](#images-that-run-in-another-project-live_image_projects) |
| `environment` | no | `''` | the calling repo's GitHub environment the job runs in. Empty = no environment (existing callers unchanged); see [Running in an environment](#running-in-an-environment) |

The repo path is derived as `<gcp_region>-docker.pkg.dev/<gcp_project>/<gar_repo>`.

### Running in an environment

A consumer that binds its GCP Workload Identity Federation to a main-only GitHub environment passes
`environment: <name>`. A caller job that `uses:` this workflow cannot declare `environment:` itself,
so the called job does: it is applied as the job-level `environment:` of the job that authenticates
to GCP, and is no environment at all when the input is empty. With an environment the OIDC subject
becomes `repo:<owner>/<repo>:environment:<name>` (not `...:ref:refs/heads/<branch>`), so the
consumer's WIF binding (`principalSet` / attribute condition) must match that subject. The
environment must exist in the calling repo, and its deployment-branch policy applies to the run.


## Images that run in another project: `live_image_projects`

> **Added in v8.2.0.** Before it, the sweep looks for running images in `gcp_project` only.

One registry can feed several projects, for example production's registry that staging also runs images
from. The sweep must then know what staging runs, or it deletes an image staging needs at its next start.

`live_image_projects` is a JSON list, **at most 3 entries**, each with its own login:

```yaml
      live_image_projects: |
        [{"project": "my-project-staging",
          "region": "asia-southeast1",
          "wif_provider": "${{ vars.STAGE_GCP_WIF_PROVIDER }}",
          "service_account": "cleaner@my-project-staging.iam.gserviceaccount.com"}]
```

| Key | Required | Default |
|---|---|---|
| `project`, `wif_provider`, `service_account` | yes | |
| `region` | no | `gcp_region` |
| `allow_empty` | no | `false`. `true` = this project may have no service and no job yet |

Checked before any login. Every problem is printed, then the run stops. Each line starts
`::error::live_image_projects: `.

| Problem | Message after that |
|---|---|
| not a JSON list | `not a JSON list` |
| more than 3 entries | `<n> entries, at most 3` |
| an entry is not an object | `entry <i> is not an object` |
| an unknown key | `entry <i>: unknown key '<key>'` |
| a key written twice in one entry | `entry <i>: repeated key '<key>'` (JSON would keep the last value and drop the first without a word) |
| a required key is missing or empty, or a value is not text | `entry <i>: <key> must be a non-empty string` |
| `allow_empty` is not `true` or `false` | `entry <i>: allow_empty must be true or false` |
| the same `project` and `region` twice | `entry <i>: <project>/<region> is listed twice` |
| `gcp_project` in `gcp_region` | `entry <i>: <project>/<region> is already read as gcp_project` |

`<i>` counts from 1. To read a project in two regions, give it two entries.

**Empty (`''` or `[]`, the default) = `gcp_project` only:** no extra login, the same delete plan and the same
summary as v8.1.0. What *is* new for every caller is
[the stop on anything unreadable](#what-runs-must-be-readable).

### What changes when it is set

- **The images each listed project runs are kept**, by the same rule as for `gcp_project`: see
  [What runs is protected](#what-runs-is-protected-every-container-every-revision-with-traffic). Images from
  elsewhere are skipped, as today.
- **The rule for [anything unreadable](#what-runs-must-be-readable) covers each listed project** in the same
  way, with the same messages. A login that fails shows the Google login action's own error and stops the job
  there, before the plan; our message is not printed for it.
- The existing stop, "no live digests resolved", still looks at `gcp_project` alone. A listed project's
  images cannot hide that production's came back empty.
- **A listed project with 0 services and 0 jobs fails the run**, because a wrong `region` is expected to look
  just like that: `::error::<project>/<region> was read and has 0 services and 0 jobs. Check the region. If
  nothing is deployed there yet, set "allow_empty": true on its entry. Nothing was deleted.`
- With `"allow_empty": true` that becomes `::warning::<project>/<region> has 0 services and 0 jobs
  (allow_empty).` and the sweep goes on. **Remove the key once the project has a service.** Until then the
  run says so: `::notice::<project>/<region> is no longer empty: remove allow_empty.` `allow_empty` never
  excuses a failed read: a project with the Cloud Run API off still fails. Leave such a project out of the
  list, or switch the API on.
- The step summary gains a section that names **every** project read:

```text
### Projects read for running images

- `my-project-production` (asia-southeast1): 5 service(s), 2 job(s), 6 image(s) from this repository
- `my-project-staging` (asia-southeast1): 3 service(s), 1 job(s), 3 image(s) from this repository
```

**Access.** Each entry's account needs `run.services.list`, `run.jobs.list` and `run.revisions.list` on its own
project (`roles/run.viewer` has them), and nothing on the registry: a tag is turned into a digest with the main
login, which can already read the repository.

### Why a list with a fixed ceiling

A step that `uses:` an action cannot be repeated in a loop, so the number of logins has to be written in
the workflow file. Three ways were weighed:

| Way | Verdict |
|---|---|
| a JSON list, with three login steps in the file, each skipped when its entry is absent | **chosen**: one input, the same pinned Google login action as everywhere else, and more slots can be added later without changing the input |
| numbered inputs (`extra_project_1`, `extra_sa_1`, ...) | four inputs per project, and each further slot changes the contract |
| one job per project (a matrix), or our own token exchange in a script | digests would have to travel between jobs, where a lost hand-over looks like "nothing runs there"; or login code of our own |

The main login passes `project_id: gcp_project`, and the collecting step sets `GCP_PROJECT` in its own
`env:`. Without that, the login action sets `GCP_PROJECT` to the project of the service account's e-mail, which
overwrites the job's value after the login. A caller whose account lives in another project would then have the
sweep read that other project as "production" and delete images that production runs.

How: a first step validates the list and sets plain outputs per slot. Slot *n*'s login runs only if its
output is set, after the main login, with `export_environment_variables: false`, so the main login stays the
default for every other step. For that project the collecting step gets its access token from `gcloud auth
print-access-token` with `CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE` set to that slot's credentials file, for
that command only. If the slot is in use and the file is missing or empty, it fails; it never falls back to
the main login. A last `always()` step deletes those files.

All logins happen in one job, so they share one GitHub environment: **each account must accept a login from
the same repository and `environment`.**

### Limits, the same for every project read

Every container of the current template is seen, and every revision that a service's traffic names (see
[What runs is protected](#what-runs-is-protected-every-container-every-revision-with-traffic)). Not seen: a
revision with no traffic and no tag, and an execution of a job that started from an older template. Cloud Run
worker pools are not read at all, and neither is anything that runs outside Cloud Run. Only the regions you
name are read: other regions of `gcp_project` are not, unless you list them.

**A moved tag is followed only for revisions that get traffic.** For those, the digest Google reports is kept
as well as the digest the spec's tag points at now, so a service deployed as `api:stage` is protected at the
digest it was started with, even if `stage` has moved since. (This rests on the shape of Google's answer, which
was seen live only for single-container revisions with a `path@sha256:` digest.) The *current template* of a service or job is still read as written: a tag in it is turned into the
digest the tag points at *now*, which can differ from the digest a running instance was started with, if the
service has not been deployed since. For a service, that revision is named by the traffic and covered by its
digest; for a job there is no such second source. Deploy a job by digest, or do not move a tag that it uses.

## Keeping the production image when versions are staged first

Some teams tag a version, deploy it to staging, and ship it later or never. Then a version tag means
"built and staged", **not** "running in production".

The sweep cannot tell the difference. Every image with a version tag is a RELEASE, so `keep_semver_count` and
`build_retention_releases` count **staged** versions. Stage five versions without shipping, and the version
production ran before its current one can fall out of the window. Production's *current* image is safe, because
it is running. Its **rollback** image is not.

Protect it with two marker tags that production's deploy moves:

| Tag | Points at |
|---|---|
| `prod-current` | the image production runs now |
| `prod-previous` | the image it ran just before |

```yaml
      keep_tags: latest,prod-current,prod-previous
      immutable_tags_policy: preserve
```

Why this works, in terms of [the model](#the-model):

- A tag in `keep_tags` keeps its image, whatever its age or version. The manifests inside a multi-platform
  image stay too, since the registry refuses to delete a child of an image that is kept.
- When a marker moves, the image it left has no marker and goes back to the normal rules.
- A marker does not move the delete cutoff, so one old rollback image does not switch off the sweep.

Four things to get right:

1. **`keep_tags` replaces the default, it does not add to it.** Keep `latest` in the list if any image still
   has that tag.
2. **The markers must be able to move, so the repository must not be immutable.** The default
   `immutable_tags_policy: enforce` locks the repository on the first real sweep, and the next marker move
   then fails. Use `preserve`, on a repository that is not locked.
3. **Order, after production's deploy succeeded:** first `prod-previous` to the image it ran before, then
   `prod-current` to the new one. The first time, read the image from the running service. **Move the markers
   only when the image digest changes.** A deploy that changes only the configuration runs the same image: moving
   `prod-previous` to it would take the marker off the real rollback image, and it could be swept.
4. **Every image name needs its own markers.** Tags belong to one image name.

The sweep does not warn when a marker is missing; check the first one by hand. And it does not protect a
version that was staged but never shipped: once enough newer versions exist and nothing runs it, it is
deleted. Shipping it later must fail before anything changes, and the answer is a new version.

## Immutable tags

If the Artifact Registry repository has **immutable tags** enabled, tagged images
**cannot be deleted at all** — per `gcloud artifacts repositories update --help`:
*"Tags cannot be deleted or moved to a different image digest, and tagged images
cannot be deleted."* Untagged versions can still be deleted, so without handling this
a sweep half-succeeds: untagged versions gone, every aged-out tagged image failing.

Since **v2.1.0 the sweep is also what turns immutability ON**. An applied run ends with
the repository locked whether or not it started that way — the sweep is the one job that
already holds `artifactregistry.repositories.update` and already knows how to work around
the lock, so making it the enforcement point means no repository quietly stays unprotected
just because nobody enabled the setting when it was created.

This workflow handles it automatically, in this order:

1. **Resolve the policy.** `immutable_tags_policy` (default `enforce`), with a deprecated
   `relock_immutable_tags: false` folded in as `unlock`. An unrecognised value fails the run.
2. **Detect.** `describe` the repository, recording whether it *started* locked.
3. **Pre-flight the permission**, *before deleting anything*. It POSTs to
   `:testIamPermissions` for `artifactregistry.repositories.update` (there is no
   `gcloud artifacts repositories test-iam-permissions` subcommand). The verdict is
   **asymmetric**, because the two cases risk different things:
   - Repository **started locked** ⇒ missing permission **degrades the sweep** rather
     than failing it (since v2.1.1). Tagged images cannot be deleted while the repository
     is immutable, but untagged manifests can — so the run deletes those, skips every
     tagged candidate, and warns that retention is not being enforced. Losing the grant
     must not take the whole sweep down with it, and untagged buildx children are exactly
     the growth this job exists to stop.
   - Repository **started unlocked**, under `enforce` ⇒ missing permission **warns and
     the sweep proceeds**. Enforcement is a gain that cannot be made; no protection is
     lost, so failing here would turn a missing nice-to-have into a red pipeline.
4. **Unlock** (only if it started locked), emitting a `::warning::` that protection is off
   for the duration.
5. **Sweep.**
6. **Ensure the end-state — always.** The step runs under `if: always()`, so it fires even
   when the deletion step fails or the job is cancelled mid-sweep. It **verifies by reading
   the setting back** rather than trusting the exit code, and **fails the job** if the
   repository is still unlocked, printing the exact `gcloud` command to fix it. A repo left
   unlocked by a failed sweep is a silent loss of the guarantee.

**`dry_run: true` never toggles anything.** The plan is printed and the repository is
left exactly as found.

### Choosing a policy

| Value | Started locked | Started unlocked |
|---|---|---|
| `enforce` (default) | relocked | **locked** |
| `preserve` | relocked | left unlocked, untouched |
| `unlock` | left unlocked (loud warning) | left unlocked |

> **`enforce` will break a build that pushes a moving tag.** An immutable repository
> rejects any push that moves an existing tag to a new digest — `:latest`, a BuildKit
> `buildcache` tag, a rolling `:stage`. If images in this repository are tagged that way,
> either retire the moving tag first or set `immutable_tags_policy: preserve`. This is the
> single most likely way the default bites, and it bites the *build*, not the sweep.

`preserve` is the pre-v2.1.0 behaviour: restore what was there, never add protection.

`unlock` leaves the repository unlocked after the sweep. The only legitimate uses are a
maintenance window or debugging a failed sweep. The run warns loudly and prints the command
to re-enable protection.

> **Leaving it unlocked means any actor can move a tag to a different digest** — which is
> precisely what immutable tags exist to prevent, and what makes a `:v1.2.3` tag a
> trustworthy deploy target. Do not set this in a scheduled sweep.

### What the service account needs

`artifactregistry.repositories.update`, i.e. `roles/artifactregistry.admin` on the
repository — **not** `roles/artifactregistry.repoAdmin`, which manages *artifacts* rather
than the repository and does not carry `artifactregistry.repositories.update`. Under the
default `enforce` this is needed on **every** repository, not only ones that already have
immutability enabled.

**The permission being absent never fails the run.** On an unlocked repository the sweep
warns and proceeds normally; on a locked one it degrades to untagged-only and says so. The
cost of losing the grant is protection and retention, never a red pipeline. IAM therefore remains the real
gate on whether this workflow can change a repository's settings: a repository that must
never be touched simply does not grant the permission, and no caller-side input can
override that.

## Migrating from v1

`v2.0.0` removes four inputs. A caller passing any of them fails at startup with
GitHub's "unexpected input" error — deliberately, rather than accepting and
ignoring them, because a caller who believes they still have a 15-day grace
period and does not is worse off than one whose run refuses to start.

| v1 input | v2 |
|---|---|
| `sha_tag_pattern` | **gone.** Classification is "carries a release tag" vs not, so build tags need no pattern of their own |
| `sha_retention_releases: 1` | `build_retention_releases: 2` — same boundary, counted as "how many releases of builds do I keep" rather than an offset |
| `untagged_max_age_days: 15` | `grace_period_days` — one knob for both, and relative to your releases rather than to `now` |
| `tagged_max_age_days: 30` | as above |

**What changes on the ground.** v2 deletes *more* than v1 on an actively-released
repo — v1's real behaviour was "delete things older than 15/30 days", and a repo
whose tags churn faster than that deleted nothing at all. Under v2, everything
outside the release window goes at the default `grace_period_days: 0`.

**So dry-run both pins before repinning**, per [AGENTS.md](../AGENTS.md) §5, and
read the diff. Expect a larger first sweep that drains a backlog v1 had been
silently retaining, then a small steady state.

**Set `grace_period_days: 1` (or more) on a repo doing build-once/promote**, so a
digest that is mid-promotion when the sweep runs is not removed underneath it.

## Outputs

`candidates`, `deleted`, `skipped`.

## Required IAM

On `service_account`: **`roles/artifactregistry.admin`** (on the target repo) and
`roles/run.viewer` (to list live Services, Jobs and Revisions; since v8.2.0 a run without it fails). A custom
role needs `run.services.list`, `run.jobs.list` and `run.revisions.list`. Each account in `live_image_projects` needs only
the Cloud Run reads, on its own project.

`repoAdmin` is not enough — it is *"access to manage artifacts in repositories"*, so it
carries `repositories.deleteArtifacts` but not `repositories.update`, and
`immutable_tags_policy` silently cannot take effect. See
[What the service account needs](#what-the-service-account-needs) for what happens when the
permission is absent (short version: the run never fails because of it).

## `buildcache` and registry build caches

If you use a BuildKit **registry** cache (`cache-to:
type=registry,ref=...:buildcache`), that cache is an ordinary tagged image in
the same repo. Without protection it would be classified as a BUILD, fall outside the
release window as soon as two releases passed, and be deleted — making the next build a
cold rebuild. So if you run one, add it: `keep_tags: latest,buildcache`.

### Why it is not in the default (changed in v2.4.0)

It used to be, and that was incoherent with the *other* default. A registry cache is a
**moving** tag — every build overwrites `:buildcache` — and the default
`immutable_tags_policy` is `enforce`. Immutable tags let you **create** a tag but never
**move** one, so on an enforcing repository the first `cache-to` push succeeds and every
later one fails: the cache freezes at its first push and silently stops helping. Nothing
errors loudly; builds just quietly stop getting cache hits.

So the old default protected a tag that, under the default policy, could not usefully
exist. Keeping it cost nothing at runtime — shielding a tag that isn't there is harmless —
but the two defaults told a new caller opposite stories about whether moving tags were
part of the model.

**A registry cache and `immutable_tags_policy: enforce` are mutually exclusive.** Choosing
the cache means choosing `preserve` or `unlock`. Making `buildcache` opt-in puts that
decision where it belongs — with the caller who actually runs one. If you set it under
`enforce`, the workflow now warns at run time rather than leaving you to find it here.

## Stranded `:latest`

A moving `:latest` left behind in a repository that has since been **locked** is
permanent otherwise. It pins its digest alive, `keep_tags` shields it from the
sweep, and an immutable repository refuses to move or remove it. Nothing
converges: every future sweep keeps it, forever.

`cleanup_latest_tag` (**default `true`**) removes it.

**It deletes the tag reference, never a digest.** That distinction is the whole
point. Dropping `latest` from `keep_tags` instead would let the sweep delete the
*digest* — and under build-once/promote a released digest carries both a `:<sha>`
tag and `vX.Y.Z`, so that would take a release with it. `gcloud artifacts docker
tags delete` removes only the pointer.

### Why defaulting to true is safe

It only acts where `:latest` **cannot be a live tag**:

| policy | repo state | `:latest` cleaned? |
|---|---|---|
| `enforce` (default) | either | **yes** — a moving tag is unpushable, so any `:latest` is stranded by definition |
| `preserve` | already locked | **yes** — it stays locked, so the tag can never move again |
| `preserve` | unlocked | no — the build may still be pushing `:latest`; this is the case `preserve` exists for |
| `unlock` | either | no — the repository is deliberately left writable |

So keeping `latest` in `keep_tags` and `cleanup_latest_tag: true` are not in
conflict, despite reading that way: **`keep_tags` protects the digest during the
sweep; `cleanup_latest_tag` removes the stranded pointer after it.** Set it to
`false` to opt out entirely.

### It is a convergence rule, not a one-shot

It deletes `:latest`, then finds nothing, forever — idempotent, and green either
way. That is why it runs on the schedule like the rest of the sweep rather than
being restricted to a manual dispatch: a stranded tag clears itself on the next
scheduled run with no human action.

Two more behaviours worth knowing:

- **It runs after the sweep, inside the unlock window.** The plan is computed
  before any tag is touched, so a reviewed dry-run digest set still matches the
  applied run. The consequence is intended: once the tag is gone its digest is
  untagged, and it is reclaimed by the **next** sweep, not this one.
- **`dry_run: true` is the read path.** It reports which packages carry `:latest`
  and which digests it points at, and deletes nothing. This is the only way to
  see a keep-set digest at all — the plan JSON enumerates `to_delete` and
  `blocked_by_parent`, never the kept.

Matching is **exact**: a repository carrying `latest-rc` but no `latest` has
nothing to clean. (Deliberately not `--filter=tag:latest` — gcloud's `:` is a
has/contains operator, not equality.)

Unlike the sweep, it **fails rather than degrades**. If the repository is locked
and the service account cannot unlock it, the sweep skips tagged images and stays
green — the right trade for a retention policy. It is the wrong trade for a
cleanup the caller asked for, where exiting green having removed nothing is the
failure mode. So that case exits 1 and names the missing permission.

## Always dry-run first

`dry_run: true` prints the full plan to the step summary. Read it before you let
a first real sweep run against a repo — the keep-set is the only thing standing
between the sweep and an image you still need.

## Example caller

Real deletions weekly, with a dry-run preview on the 1st of the month.

```yaml
name: Cleanup GAR images
on:
  workflow_dispatch:
    inputs:
      dry_run:
        type: boolean
        default: true
  schedule:
    - cron: '0 4 * * 0'

permissions:
  contents: read
  id-token: write

jobs:
  resolve:
    runs-on: ubuntu-latest
    outputs:
      dry: ${{ steps.d.outputs.dry }}
    steps:
      - id: d
        env:
          EVENT: ${{ github.event_name }}
          REQUESTED: ${{ inputs.dry_run }}
        run: |
          if [ "$EVENT" = "workflow_dispatch" ]; then D="$REQUESTED"
          elif [ "$(date -u +%d)" -eq 1 ]; then D=true
          else D=false
          fi
          echo "dry=$D" >> "$GITHUB_OUTPUT"

  cleanup:
    needs: resolve
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/cleanup-gar-images.yml@v8.10.0
    with:
      gcp_project: my-gcp-project
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_CLEANER_SA }}
      gar_repo: backend
      dry_run: ${{ needs.resolve.outputs.dry == 'true' }}
      # v3.6.0+: end the run red when an image has no release-tagged images.
      fail_on_inert: true
      # allow_inert_images: 'pre-release-svc,another-svc'
```

## Tests

The delete-plan algorithm lives inline in a `python3 <<'PY'` heredoc, which
`actionlint`'s shellcheck does not descend into. It must stay inline: every
`actions/checkout` in a reusable workflow checks out the *caller's* repo, so a
`scripts/*.py` shipped here would not exist at runtime.

`tests/run_plan_tests.py` therefore **extracts that heredoc from the workflow
file and executes it** against synthetic registries, via the `PLAN_FIXTURE`
environment seam (unset in every real run). There is no second copy of the
algorithm to drift.

```bash
python3 tests/run_plan_tests.py     # also runs in CI on every PR
```

Fixtures live in `tests/fixtures/*.json` and declare image ages relative to now.
Beyond each fixture's expected delete-set, the runner re-runs every fixture twice
more — once with a longer `build_retention_releases`, once with a large
`grace_period_days` — and asserts neither plan deletes anything the default does
not. Both are monotonicity claims the policy makes, checked structurally on every
fixture rather than case by case.

### Test cases for v8.2.0

In a new file, `tests/run_cleanup_live_projects_tests.py`. It extracts the collecting step and runs it against
a fake `gcloud` and `curl` that record every call. Every failing case also asserts that no unlock and no
delete step could run: the collecting step exits non-zero and sets no output.

For every caller, with `live_image_projects` empty:

1. Everything readable: the digests collected are the ones v8.1.0's step collects from the same registry and
   services, so the delete plan is identical. Compare with a saved v8.1.0 result, not with a hand-written list.
2. The list of services fails while jobs read fine, and the reverse: exit 1, the message names the list and
   the account.
3. Both lists fail, as with the API off: exit 1, two messages, and Google's error is shown.
4. A list on two pages: an image that only page 2 holds is kept.
5. Page 2 fails, the same token comes back twice, or `unreachable` is not empty: exit 1.
6. A service entry with no image: exit 1 naming the service. Same for a job.
7. A tag of this repository that does not resolve: exit 1 naming the service and the image.
8. An image from another repository: skipped, as before.
9. Services and no jobs: passes. No services and no jobs: exit 1 with `No live digests resolved`.
10. Three problems at once: three lines.

With `live_image_projects` set:

11. Each row of the validation table: exit 1 with its message, before any login.
12. An image that only the listed project runs is kept.
13. The listed project has 0 services and 0 jobs: exit 1 naming the project and region. With `allow_empty: true`:
    a warning, and the plan is made. With `allow_empty: true` and one service: a notice.
14. The listed project's lists fail: exit 1, also with `allow_empty: true`.
15. `gcp_project` has no live image and the listed one has: still `No live digests resolved`.
16. Each project is read with its own slot's credentials file, and tags are resolved with the main login. A
    slot in use with no credentials file: exit 1, and no call with the main login.
17. Structure: an unused slot's login is skipped, and the clean-up step is `always()`.

Added after review:

18. The main login passes `project_id` from `gcp_project`, and the collecting step sets `GCP_PROJECT` itself.
19. A 200 answer that is the wrong list (a services list for jobs, the other way round, a `Status` body, a body
    with `error`), `items` that is not a list, a `metadata` that is not an object: exit 1 for each. A non-200
    answer with a list-shaped body: exit 1. A curl that exits non-zero after writing a 200, or a 200 with an
    empty body: exit 1.
20. An entry with an odd `name` or `spec` does not hide the entries after it: its image is still kept, or the
    run fails.
21. Three listed projects: every slot is read with its own file, account, region and `allow_empty`; the
    validation step's outputs for all three are compared in full.
22. The continue token is sent URL-encoded; jobs are asked at the jobs API path and services at the services
    path; a registry answer with no digest fails the run; page 1's images are kept as well as page 2's.
23. Google's error text is printed between stop-commands and resume lines.

Added with the protection of every container and every revision (also in `tests/run_cleanup_live_projects_tests.py`):

24. A service or job with two containers: both images are kept. A container with no image: exit 1 naming the
    service or job.
25. Traffic on an older revision, a split, a 0 percent entry with a tag in `spec.traffic`, a `latestRevision`
    entry, and a `latestReadyRevisionName` that is in no traffic entry: each of those revisions' images is kept.
26. One revisions call per project and region, not one per service; none when no service exists or none names a
    revision; a second page is read; a listed project's revisions are read with its own token.
27. A named revision missing from the list: both lists are read once more, and the run goes on if it is there now;
    if it is still missing, exit 1 naming it.
28. The revisions list fails, is the wrong kind, or a `revisionName` is not text: exit 1.
29. A revision's images are the union: every status digest (by name, `status.imageDigest`, a status entry not in
    the spec, a bare `sha256:`), and every spec reference, whether it is a digest or a tag. One named container
    with only `status.imageDigest` and a moved tag keeps both; two named containers with only `imageDigest` keep
    it and each spec reference; spec = index and status = child keeps both. A tag that does not resolve is a
    problem only without a status digest of the container's own. A status digest of another repository, or under
    another path, is skipped without hiding our spec reference. A status digest in an unknown form, a short one,
    or not text: exit 1. No image and no status digest: exit 1. `redis:7-Alpine` and `Library/redis:7` have no
    host, so a capital letter in them is no problem.
    A foreign status digest does not excuse an unreadable spec tag of ours. `containerStatuses` that is an
    object or text: exit 1; absent or `null`: fine. `imageDigest` of `""` is absent. Two named containers, one
    with a dead tag and its own status digest, the other with a live tag and none: the second is resolved, the
    first goes on. A bare digest of a container whose spec names another repository is kept, and does not
    count for `No live digests resolved`.
30. For 60 random worlds the live set is a superset of the one the collecting step of the v8.1.0 release
    makes (that step, taken from the tag, is run beside it on the same stubs), and for single-container services
    with traffic on the newest revision the sets and the delete plans are equal.
31. A key written twice in an entry of `live_image_projects`: exit 1 naming the key.
32. Jobs on two pages: the image only page 2 holds is kept.
33. A digest that is not `sha256:` plus 64 lower-case hex digits, an image with a control character or a space,
    or a capital letter in the host: exit 1. An `unreachable` that is not a list, or that jq cannot read: exit 1.

## Concurrency

Deletions run with `xargs -P 8`. The workflow holds a concurrency group keyed on
`<gcp_project>-<gar_repo>` so a manual dispatch cannot race the scheduled sweep
and act on a delete-set computed before the other run started.
