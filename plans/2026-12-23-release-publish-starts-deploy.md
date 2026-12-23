# release-publish starts the deploy on main (N10)

Date: 2026-12-23. Status: PLAN, revision 7 (three critic rounds, the consumers' facts of today and the
doc reviews of revisions 4, 5 and 6 worked in, section 12). **Approved by the owner on 2026-12-23
(section 9); both trials of section 8 step 0 passed the same day; in build.** Repo: reusable-workflows (public). Written against v8.5.0
(`.github/workflows/release-publish.yml:75`). v8.6.0 is out and not in this branch. Between the two
tags the release-flow files, `deploy-cloud-run.yml`, `promote-image.yml` and `rollback-service.yml`
differ in version stamps only, so their line numbers hold for both (VERIFIED for the three workflows
by `git diff --stat v8.5.0 v8.6.0`, equal lines in and out; for the release-flow files by the critic
and the doc review, not repeated by me). Only `DECISIONS.md` moves, by 9 lines: `:316` becomes
`:325`, `:328-331` become `:337-340`, `:846` becomes `:855`. The two entries cited are those of
2026-12-17, "github_environment on the two Cloudflare deploy workflows", and of 2026-12-12,
"release-publish: Deploy wait is one shared deadline bounded by the job timeout (F-058)".
Line numbers into the service-accounts plan are those of this worktree from commit 47361f1 on.
**Rebase before the build.**

**Controlling document.** The owner's answer N10 in `plans/2026-12-22-service-accounts.md` section 15b
(line 1774) decides WHAT: a production Environment allows `main` only, and a release by tag starts
the deploy from `main` with the tag as an input. Where the release-flow pages say something else
("Three writes, no more", `docs/release-flow.md:299`; "A re-run never publishes", `:309`; and the
advice at `:889-890` not to adopt the flow where deploys are not started by `release: published`),
N10 wins and those pages are changed first (unit U1).

**How to read the marks.** VERIFIED = read in this repo, with `path:line`. DOC = GitHub's documentation,
fetched 2026-12-23, with the URL. REPORTED = said by a consumer's session, not checked by us.
INFERRED = my reasoning, not observed. Nothing here was run live: no workflow was started.
The REPORTED facts came in two rounds from each of the two consumers. Both rounds are saved, in a
private file of the coordinating session ("the saved answers"). It is not part of this public repo,
so a reader here cannot open it; each consumer's session reads the facts that carry its own
preconditions again before it moves (section 8).

**Naming.** This repo is public. No consumer, service repo or cloud project is named. "A service repo"
is one deployable repo of a consumer; "the root repo" is the consumer's repo that calls the release flow.
Two consumers release by tag and answered N10. "The pilot's consumer" is the one whose service repos
asked for this order; one of its service repos is the pilot. "The second consumer" is the other. The
service-accounts plan names consumers by letter, but its text does not say which letter either of
these two is, so no letter is used here; the owner gets the mapping in a private message.
"The coordinating session" is the devops session that runs this work and reports to the owner.

## 1. Summary (one screen, for a reader who was not in the discussion)

**The problem.** A project releases from its root repo. For each service the release workflow makes
the GitHub Release public, and that publish starts the service's deploy, as a run "on the tag". By
your decision N10 a production Environment will accept runs from `main` only. Such a deploy would then
be refused, after the Release is already public.

**The change.** For a service that has moved, the release workflow starts the deploy itself, on
`main`, and gives it the tag and the commit. It follows exactly the run it started, retries a failed
deploy as today, and says "live" only when that run has proven which commit is running.

**Example.** Release v1.4.0 of service A, commit 3f2a. Today: publish, then wait for "the deploy that
the publish started on tag v1.4.0". After: publish; start `deploy.yml` on `main` with tag v1.4.0 and
commit 3f2a; follow that one run. Inside it, three checks from this repo: before any sign-in, v1.4.0
must be commit 3f2a and on `main`; before the deploy, the image must have been built from 3f2a; after
it, the running revision must be that image.

**For a project.** Nothing changes until it moves a service. To move one: its deploy workflow takes
the tag and the commit as inputs and calls the three checks; one entry in the root repo's release
config changes its form; its images get one more label. The person who releases meets one new state,
"published, deploy not started", with a fixed text and two ways to finish it.

**Not protected against:** a writer of a service repo who changes its deploy workflow on `main` on
purpose (the checks catch mistakes; narrowing the accounts and reviewers do the rest); a deploy
started by hand during or after a release; sites, downloads and GKE services, which cannot move yet.

**Order.** (1) Two trials on a side branch of this repo. (2) Build and release here: a minor version,
16 work units (one agent's task each), 73 tests written first. (3) One service of the project that
asked for this order: in ONE move its deploy workflow takes the new form and every job that signs in
names the Environment (N10 steps 1 and 2); then a rehearsal (a release run that publishes nothing)
and one real release as the proof. (4) Its other service and the second project. (5) Only after one
good release per repo: the accounts are narrowed, then tags leave the Environment's rule.

**From you.** The build was approved on 2026-12-23, with Q7 answered "stop" (16 units and 73 tests in
all, section 9). The approval covers the units, the
two trials, a new kind of write (the release token starts a deploy workflow in a service repo, under
a permission it already asks for) and one new shared workflow that signs in, read only, as the
service's release account. Section 9: six things you are told and three questions. With the go-ahead:
when an OLD release's image is gone, build it again or stop (Q7; "stop" adds 2 units). For later: what
a release gate, a repo's own tests on the tag, may sign in with (Q5); a commit at the health URL (Q6).

## 2. How it works today

| # | Fact | Evidence |
|---|---|---|
| 1 | One job per service, `publish-1` to `publish-6`. A slot runs only if the verdict is ok, it is not a rehearsal, its repo is listed, and the slot before it succeeded or was skipped. | VERIFIED `.github/workflows/release-publish.yml:187`, `:304` |
| 2 | Each slot mints its own token for its one repo with `contents: write` and `actions: write` (the second for the re-run only, says the comment). The same pair stands in all six slots. | VERIFIED `.github/workflows/release-publish.yml:281-282`, `:398-399`, `:515-516`, `:632-633`, `:749-750`, `:866-867`; pinned by `tests/release_flow_workflows/test_workflow_shape.py:386` and `test_workflow_tokens.py:135` |
| 3 | Each slot loads the config before it mints the token, and again in the publish command. | VERIFIED `.github/workflows/release-publish.yml:268` (slot 1) to `:853` (slot 6), `:295` |
| 4 | A re-run of the root run is refused at the publish command: `GITHUB_RUN_ATTEMPT` must be 1. The plan stage refuses a re-run attempt as well. | VERIFIED `actions/release-flow/releaseflow/release_flow.py:593-595`; `.github/workflows/release-plan.yml:186`; `docs/release-flow.md:218`, `:309` |
| 5 | Before the publish the code re-checks: exactly one draft for the tag, the tag is an annotated tag whose commit is the manifest's sha. Then `PATCH {"draft": false}`, sent once. Then ONE re-read and one tag check, single try each; any error there gives `published-postcheck-failed` with "The deploy may already be live". | VERIFIED `actions/release-flow/releaseflow/publish.py:238-239`, `:243-245`, `:246-255`, `:101-109` |
| 6 | The publish is the trigger. The code looks for THE run in the list of the deploy workflow: event `release`, `head_branch` the tag, `head_sha` the manifest's sha, title exactly `deploy_run_name` with the tag. Two matches stop the publish. | VERIFIED `actions/release-flow/releaseflow/publish.py:135`, `:140-146` |
| 7 | A failed, cancelled or timed-out run gets `rerun-failed-jobs`, at most twice, never with under 10 minutes left. All waits share one deadline, 2695 s. | VERIFIED `actions/release-flow/releaseflow/publish.py:35-36`, `:51`, `:60`, `:159-181`; decision `DECISIONS.md:846` |
| 8 | All writes go through one client that refuses everything outside three calls. A test pins the three; another lists the dispatch endpoint among the refused calls. A call that matches no entry is refused as "not in the allowlist". | VERIFIED `actions/release-flow/releaseflow/gh.py:3-9`, `:32-36`, `:129-143`; `actions/release-flow/releaseflow/test_gh.py:21`, `:44` |
| 9 | Reads while polling tolerate five 5xx or network errors in a row; a 4xx stops at once; a write is never sent twice. | VERIFIED `actions/release-flow/releaseflow/publish.py:83-98`; `docs/release-flow.md:280` |
| 10 | `publish_repo` turns its own stops and GitHub errors into a status. A refusal of the write client is not caught there. | VERIFIED `actions/release-flow/releaseflow/publish.py:262-263` |
| 11 | The proof of "live" for an image service compares one fixed value from the config (default `data.status == UP`). It names no version and no commit. | VERIFIED `actions/release-flow/releaseflow/publish.py:194-205` |
| 12 | "Live" for the NEXT release is read from successful runs of the deploy workflow, events `release`, `push` and `workflow_dispatch`; a title `Deploy vX.Y.Z` decides first; a push to a branch is not a deploy; a dispatched run with no version in its title fails the next plan. | VERIFIED `actions/release-flow/releaseflow/resolve.py:63-90` |
| 13 | The plan stage proves every listed sha is on the base branch, and requires a successful `release-gate` check run on the TAGGED commit of every listed service. | VERIFIED `actions/release-flow/releaseflow/validate.py:107-114`; `.github/workflows/release-plan.yml:6`, `:598`, `:625`; `docs/check-release-gate.md:7` |
| 14 | The plan stage reads workflow files at a sha and parses them with PyYAML, in a job with a read-only token. The write jobs install nothing and parse no YAML, on purpose. | VERIFIED `actions/release-flow/releaseflow/ci.py:70-90`; `.github/workflows/release-plan.yml:456-458`, `:470-471`, `:122`; `docs/release-flow.md:249` |
| 15 | The config loader ignores unknown keys on a service, but refuses a `deploy_workflow` that is not a non-empty string, and a `health` object with any key beyond `path` and `expect`. | VERIFIED `actions/release-flow/releaseflow/config.py:104-108`, `:166-233`, `:187`, `:146-148`; the refusal text was RUN by the critic on today's code |
| 16 | The shared deploy workflow refuses to put a release tag on an image when that tag already sits on another digest ("A released tag is never moved"); it can deploy a prebuilt image by digest; a separate workflow rolls a service back onto an image that already exists. | VERIFIED `.github/workflows/deploy-cloud-run.yml:590-603`, `:222-229`; `docs/rollback-service.md:3-5` |
| 17 | The staged manifest, which every publish slot downloads, is kept for 7 days. A second release run is refused in the plan stage only. | VERIFIED `.github/workflows/release-plan.yml:344-351`, `:277` |
| 18 | The promote workflow stamps the commit on the running service as a label and can skip a retag when the tag already sits on the same digest. The deploy workflow knows the commit it checked out. Its build writes no revision label on the image. | VERIFIED `.github/workflows/promote-image.yml:633`, `:71-74`; `.github/workflows/deploy-cloud-run.yml:434`; 0 matches for `opencontainers` in `deploy-cloud-run.yml` |
| 19 | Of the three shared workflows that build, retag or roll an image for Cloud Run, only the deploy workflow can run in the caller's GitHub Environment: it has the input `github_environment` and its one job names it. The promote and the rollback workflow have neither; their `environment` input is only the label of a Deployment record. Only the deploy workflow has a digest output; the other two return a full image reference. | VERIFIED at v8.6.0: `.github/workflows/deploy-cloud-run.yml:238-244`, `:308`, `:273-277`; `.github/workflows/promote-image.yml:194-201`, `:252-255`, `:274-284`; `.github/workflows/rollback-service.yml:101-105`, `:242-244`, `:261-271`; a count of job-level `environment:` lines gives 1, 0 and 0 |

**What breaks after N10.** A run started by the release event has the tag as its ref (DOC:
https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows , event
`release`: "Tag ref of release"). An Environment that allows only `main` refuses its jobs (N10,
`plans/2026-12-22-service-accounts.md:1794`; GitHub's refusal itself is INFERRED, not observed here).
Fact 6 then turns that into `published-deploy-failed` after the Release is already public.

**Three findings from reconciling the documents with the code.**

- Section 15b says the token "already asks for `actions: write`". True (fact 2). But the client cannot
  use it for a dispatch (fact 8). This is a change of the write surface, not only of the wait.
- Today the publish IS the start. In dispatch mode they are two calls, so "published, nothing started"
  becomes a possible state. Fact 5's text ("may already be live") would then say the opposite of the
  truth, and fact 4 would leave no way to finish. Section 3.6 and 3.7.
- Fact 6 proves the commit through `head_sha`. A run dispatched on `main` has the head of `main` as
  `head_sha`, and a checkout without an explicit ref builds that head. So the proof must come from
  somewhere else. Section 3.4.

## 3. The design

### 3.1 The opt-in

Per service, in `releases/services.json`:

```json
{"repo": "service-a", "kind": "image", "order": 1,
 "deploy_workflow": {"file": "deploy.yml", "start": "dispatch"},
 "image": "service-a/app", "health_url": "https://example.test/health"}
```

| form of `deploy_workflow` | meaning |
|---|---|
| a string, `"deploy.yml"` | today: the publish starts the deploy, release-publish waits for the run of the release event |
| an object, `{"file": ..., "start": "dispatch"}` | release-publish starts `file` on `base_branch` with the inputs `tag` and `commit` |

Keys of the object: `file` and `start` (both required; `start` has one value, `dispatch`; release mode
is written as the string and has no second spelling), and optionally `commit`: `{"path": <dotted path>}`
for an image service whose health response reports its commit (section 3.4). Any other key or value is
refused (C1).

Why this shape: an older version of this repo ignores an unknown key (fact 15), would publish, and
would wait about 45 minutes for a run that never comes. It refuses a `deploy_workflow` that is not a
string, in every stage and in each publish slot before the token is minted (facts 3 and 15; RUN by
the critic on the loader of every release from v3.3.0 to v8.6.0, 51 in all, each with the string form
as the positive control). So with an old pin anywhere, **nothing is published**. In one mix, new plan
and drafts stages with an old publish stage, the drafts exist by then and those versions are spent.

Limits, stated: only `image` services can use `dispatch` in this release. `pages` and `download`
services are refused (C4): the live check of section 3.4 exists for Cloud Run only. An image service
that runs on GKE cannot move either. Nothing refuses it early: the config cannot tell it from a Cloud
Run service, and the live check would fail (L3) only after its deploy. The pages say so, and its
project keeps the string form. So a site, a download or a GKE service whose deploy uses a production
Environment cannot follow N10 with this release; the owner is told (section 9). The input names are fixed. The branch is the config's `base_branch`, which must be
the repo's default branch (P8).

### 3.2 The sequence for a service in dispatch mode

| step | what | where | on failure |
|---|---|---|---|
| A | static checks of the workflow files and of the repo (section 3.5, P1 to P9) | plan stage, new command `release-flow deploy-start`, read token | plan fails, nothing written |
| B | draft and tag checks, as today; no run of the deploy workflow on the tag ref (P4) | publish, before the PATCH | `not published` |
| C | `PATCH {"draft": false}`, once. If it gets no answer, the release is read to learn what happened | publish | section 3.7 |
| D | the re-read and the tag check, now with the polling tolerance of fact 9 | publish | section 3.7 |
| E | the dispatch (section 3.3), sent once | publish | `published-not-started` or `published-deploy-failed` |
| F | read the run by its id until it is completed; check what it is (section 3.4) | publish | `published-deploy-failed` |
| G | failed jobs are re-run as today, on that run id | publish | as today |
| H | the run holds a successful job `live-commit <manifest sha>` (section 3.4); the jobs list is read with the five-try tolerance of the other reads, every page | publish | `published-deploy-failed` |
| I | health as today; where the config names `commit.path`, the same response must carry the commit | publish | `published-deploy-failed` |

The publish stays before the dispatch. The other order could leave a deployed version whose Release
is still a draft, and "not published" would stop meaning "nothing happened"
(VERIFIED meaning of the statuses: `actions/release-flow/releaseflow/publish.py:11-15`).

### 3.3 The exact call

```
POST https://api.github.com/repos/{owner}/{repo}/actions/workflows/{file}/dispatches
Accept: application/vnd.github+json        X-GitHub-Api-Version: 2022-11-28
{"ref": "main", "inputs": {"tag": "v1.4.0", "commit": "<40 hex>"}, "return_run_details": true}

200 OK
{"workflow_run_id": 123, "run_url": "https://api.github.com/repos/.../actions/runs/123", "html_url": "..."}
```

- DOC: https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event . The page
  lists the body parameter `return_run_details`, status 200 "Response including the workflow run ID and
  URLs when return_run_details parameter is true" and status 204 "Empty response when
  return_run_details parameter is false".
- DOC: the OpenAPI description of API version 2022-11-28, the version this client sends
  (VERIFIED `actions/release-flow/releaseflow/gh.py:57`), contains `return_run_details` (3 matches in
  https://raw.githubusercontent.com/github/rest-api-description/main/descriptions/api.github.com/api.github.com.2022-11-28.json ).
  The critic found the same in both saved copies.
- NOT VERIFIED live. Rollout step 0 does it, with a person's token; the first call with an App
  installation token is the pilot's (the page lists installation tokens as accepted, DOC).
- The token needs the "Actions" repository permission, write (DOC, same page).

The fourth allowed call, as the pinned text:

```
POST repos/{o}/{r}/actions/workflows/{file}/dispatches  body == {"ref": <branch>, "inputs": {"tag": <vX.Y.Z>, "commit": <40 hex>}, "return_run_details": true}  for the slot's own repo, file and branch only
```

**Bound to the slot.** The write client is built with one target: owner, repo, file, branch, taken from
the config for the slot's repo. A dispatch for any other repo, file or branch is refused (W3). A client
built without a target, as in the drafts stage, refuses every dispatch. So a bug cannot start another
workflow that happens to take a tag.

**Which refusal a bad call gets.** A path that does not have the dispatch form (a numeric workflow id,
a query string, a slash in the file part), or another method, matches no entry and gets today's "not
in the allowlist" (fact 8). A path that matches with a wrong body gets W1: any key missing or extra, a
`ref` that looks like `vX.Y.Z` or starts with `refs/`, `inputs` other than exactly `tag` (a version)
and `commit` (40 hex), `return_run_details` not the boolean true. A refusal by the client during the
dispatch becomes a status, not a traceback (fact 10, test T31). A refused call never reaches the
network (VERIFIED for today's three: `actions/release-flow/releaseflow/gh.py:3-9`).

### 3.4 Which run it is, and which commit it deployed

**The run.**

1. The id comes from the answer to the dispatch. A 2xx answer without an integer `workflow_run_id` is
   refusal D2: the deploy may have started, nothing is sent again.
2. The run is read with `GET repos/{o}/{r}/actions/runs/{id}` (DOC:
   https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run ), every 15 s, inside the
   shared deadline of today.
3. On the first read that succeeds, the run must have `event == "workflow_dispatch"` and
   `head_branch == base_branch`. When it is completed, its `display_title` must be exactly
   `deploy_run_name` with the tag. Anything else is refusal D3.
4. A 404 on the read by id counts as one more empty poll, under the limit of five in a row (INFERRED
   precaution). Every other 4xx stops as today.

**The commit. The facts.** Neither consumer's services report the commit they run at any URL: health
returns name and status only; one service has a version page in code that returns the release tag and
is not live (REPORTED today by both). They prove what is live by comparing the image digest of the
live revision with the registry, which needs a sign-in. release-publish has no cloud sign-in and gets
none. So the proof is made where the sign-in is, in the deploy run, by code of THIS repo, and
release-publish checks that it was made.

**The live check: a new shared workflow, `release-live-check.yml`**, called TWICE by the caller's
deploy workflow, in the same Environment, signed in, sending reads only. Inputs: `commit`; the image
as its registry path plus its DIGEST; optionally the service; the sign-in account and the Environment.

| call | job name, set by this repo's file | what it checks | when it fails |
|---|---|---|---|
| before the deploy, with no service; the deploy job needs it | `image-commit <commit>` | the image only: read 1 below | nothing was deployed |
| the last job, with the service | `live-commit <commit>` | read 1 again, then read 2 | the run is red; release-publish retries as today |

Why twice: with the last call alone, a wrong image is found after production has changed. Two cases:
a caller forgets `checkout_ref`, unreleased code goes live, and only then the run turns red; or the
tagged commit's image was built before the label existed, the right image goes live, L2 fails, every
retry fails, and no re-run can ever prove that version, because a redeploy uses the existing image.
With the first call neither reaches production. Nothing is deployed, but the version is spent: the
image job has already put `vX.Y.Z` on that image, and a release tag is never moved (fact 16). The
way on is a successor version.

**The exact reads.** Named here because the tests use a stub, and two of these are easy to get wrong.

1. **The label, from the index's child (L2).** What this repo's build pushes is an INDEX, not an
   image: the tag names a manifest list with a `linux/amd64` child and an attestation child (VERIFIED
   `.github/workflows/cleanup-gar-images.yml:819-821`). An index has no labels. The check reads the
   manifest at the input digest; for an index it takes the `linux/amd64` child and reads
   `org.opencontainers.image.revision` from that child's config; a plain image is read directly. No
   label, or another value: L2. An index without that child: L3. A label inherited from a base image
   can only be a mismatch, never a pass.
2. **The serving revision, from `status.traffic` (L1).** Among the entries of the service's
   `status.traffic` exactly one may carry traffic, and it carries 100 percent (an entry has
   `revisionName` and `percent`: VERIFIED as this repo's note of a live read,
   `docs/cleanup-gar-images.md:159-164`). An entry with 0 percent, such as a tagged target kept on an
   older revision, is not counted (INFERRED from Google's API reference: this repo's note says a
   tagged target was never seen live, `docs/cleanup-gar-images.md:166-168`; T60 holds the case).
   That one revision's image digest
   must equal the input digest. NOT `status.latestReadyRevisionName`, which the deploy workflow reads
   for its own record (VERIFIED `.github/workflows/deploy-cloud-run.yml:1054`): after a rollback
   that pins traffic, the newest revision is ready and serves nothing, and that read would pass with
   the old commit live. A caller that sends no traffic, or a part, to the new revision cannot use this
   check; the page says so.
3. **The input, by digest.** `image_digest` is the bare `sha256:...` of the build job's output of that
   name (VERIFIED `.github/workflows/deploy-cloud-run.yml:273`); the registry path comes as plain
   inputs of the caller. Not the full reference: GitHub drops a job output that holds a masked value,
   and the full reference holds the project id (VERIFIED `docs/deploy-cloud-run.md:161-162`). An
   empty digest is L3.
4. Every read answered; a read that fails is a failure, never a pass (L3).

The digest compare has a record here: in 32 live revisions the status digest equalled the deployed
one (the same note). The first run against a real service is the pilot's read-only trial (section 8),
not a release.

The deploy workflow of this repo starts writing that label at build time, from the commit it really
checked out (fact 18: it knows that commit and writes no such label today). That is what catches the
plain accident: a caller that forgets `checkout_ref` builds the head of `main`, the label says so,
and the first call fails, before anything is deployed. A consumer that builds with its own tooling adds the label itself (one flag).

**What release-publish does (step H).** After the run it started has ended green, it reads that run's
jobs (`GET .../actions/runs/{id}/jobs?per_page=100`, every page; DOC:
https://docs.github.com/en/rest/actions/workflow-jobs ; the token's actions permission covers it). Each
page is read with the tolerance the other polling reads have, five transient failures in a row
(VERIFIED `actions/release-flow/releaseflow/publish.py:34`, `:83`), inside the shared deadline:
one HTTP 502 here must not turn a proven release into `published-deploy-failed`. It requires a job
whose name ends with `live-commit <manifest sha>` and whose conclusion is success. Missing, failed,
skipped, named for another commit, or only the `image-commit` job: refusal D6. One thing is not
known: when the deploy run needed a re-run, the list is by default "the most recent execution" (DOC:
the `filter` parameter of that call in GitHub's REST description), and a live job that was green in
attempt 1 and not re-run may be missing from it. Probe 0b read it (2026-12-23, run 51301387942): the
default list of attempt 2 still holds the jobs that were not run again, with their conclusion and
their first start time. So the read uses the default list, WITHOUT `filter=all`. The plan stage checks the same wiring in the file beforehand (P6); this
read closes the gap between the plan stage and the run.

| piece | proves | who is trusted |
|---|---|---|
| the `commit` input, sent in the call that returned the run id | the run was started for the manifest's commit | GitHub |
| `actions/release-source` (S6) | the tag still resolves to that commit when the run starts | this repo's action |
| the job `live-commit <sha>` in that run, green | at that moment the service ran, on all traffic, the digest of an image labelled with that commit | this repo's workflow, signed in |
| the label on the image | the image was built from that commit | whoever built it: this repo's build, or the consumer's own |

**What it does not prove.** The deploy workflow is the service repo's file. A writer who changes it on
`main` can leave the check out and add a job with the same name, or label an image falsely. The check
turns an accident into a red release; it does not stop intent. It is also one moment in time: a later
deploy by hand changes what is live (section 4.2). And the job name as the jobs list shows it for a
called workflow is "caller job / inner job", observed in probe 0b: `caller / live-commit <sha>`.

**The option where a service reports its commit.** With `"commit": {"path": "data.commit"}` in the
config, step I also needs the health response to carry the commit. Success is "UP" AND the right
commit in the SAME response; anything else is one more try, within today's six tries; refusal D7 only
after the last. So an old revision that still answers for a moment does not fail a good release. One
right answer does not prove that all traffic moved; the live check does that. This is the only proof
that does not pass through the service repo's workflow. Whether services should offer it is the
owner's question Q6.

### 3.5 Where a second deploy is looked for, and what is not seen

The danger: release-publish publishes AND dispatches, and something else also deploys on the publish.
A trigger is read in the copy of the file that GitHub would use for it: the release event and a tag
push run the file of the TAGGED commit; `workflow_run` runs the file of the DEFAULT branch (DOC, events
page: "Last commit on default branch").

| check | when | reads | catches |
|---|---|---|---|
| P1 | plan | the deploy workflow file: at the tagged commit for `release`; on the base branch for `workflow_run` | the deploy workflow would start by itself on the publish, or after another workflow |
| P7 | plan | every other file in `.github/workflows`: at the tagged commit for `release` and a push that can fire for a tag; on the base branch for `workflow_run` | such a file calls the deploy workflow with `uses:` |
| P4 | plan, and publish before the PATCH | `GET .../workflows/{file}/runs?head_sha=<sha>`, any run whose `head_branch` is the tag | a deploy workflow that already ran on the tag PUSH. Needs no YAML |

**Not seen by any of them:** a workflow that deploys by its own script or starts the deploy workflow
through the API; a person who starts a deploy by hand during the release (section 4.1 item 8); a
`workflow_run` deploy that ran before the publish under a file that has since changed. Once `v*` has
left the Environment's rule (N10 step 4), GitHub refuses every job IN THAT ENVIRONMENT of a run on a
tag ref. A job outside the Environment still runs on a tag, as the release gate of section 4.1 item 2
does on purpose. What stops such a job from signing in as the release account is the account itself,
from N10 step 3 on (`plans/2026-12-22-service-accounts.md:1788-1792`).

**Cut: the look after the deploy** (revision 2's layer 3, refusals D4 and D5). With P1 and P7 reading
the right copies it could only fire on a misreading by P1, half of it was already a warning, and its
reads could run past the shared deadline. A file that cannot be read or parsed fails closed (P5), as
the CI check does (VERIFIED `actions/release-flow/releaseflow/ci.py:83-90`). The root run cannot dispatch twice: the dispatch is
sent once, and a re-run looks for a run first (section 3.6).

**The opposite mistake, a warning (design choice of the coordinating session; the owner is told).** A service
repo has dropped its release trigger but the root config still has the string form: today that is
published, waits 45 minutes for a run that never comes, and the version is burned. The pilot opens
exactly this window between its steps a and b. For every listed service in RELEASE mode the plan
stage now reads the deploy workflow at the tagged commit, the same kind of read it already makes for
the CI check, and prints warning Q2W if it does not start on the release event. It never fails on
this, and a read that fails prints "could not check". Refusing instead would be a new refusal for
callers who changed nothing, a major by this repo's rule.

### 3.6 Re-runs, and finishing a release that was published but not started

**What is superseded.** "A re-run never publishes (`GITHUB_RUN_ATTEMPT` must be 1)"
(`docs/release-flow.md:309`, `actions/release-flow/releaseflow/release_flow.py:593-595`, kept on 2026-10-13 as "the re-run
refusal", `DECISIONS-ARCHIVE.md:1264`). Its reason: the publish is the start, so a second attempt has
nothing safe to do. In dispatch mode they are two calls, and a gap between them needs a way out. The
rule becomes: **a re-run never sends the publish. For a service in dispatch mode it may start the
deploy of a Release that is already public and has no deploy run.** Release mode is unchanged (G3).

**Two ways out, both named in the status text.**

1. "Re-run failed jobs" on the root run. Not "Re-run all jobs": the plan stage refuses a second attempt
   (fact 4). Jobs that are not re-run keep their outputs (DOC:
   https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs ). **It
   works for 7 days**: the slot downloads the staged manifest, which is kept that long (fact 17). That
   the download works on a second attempt, and that "failed jobs" includes a job cancelled by its own
   time limit, were both observed in probe 0b (2026-12-23).
2. Start the deploy workflow on the base branch by hand, with the tag and the commit. Works at any
   time, gives the right title, runs the same checks. The text says: not if a newer version has been
   released since.

**What the re-run does** for a service in dispatch mode (attempt 2 or later):

| step | check | if not |
|---|---|---|
| A1 | exactly one Release for the tag, and it is public | still a draft: today's refusal, word for word, exit 2 |
| A2 | the tag is annotated and still resolves to the manifest's sha | `published-postcheck-failed`, text N2 |
| A3 | no HIGHER version of this service has a public Release | refusal RR2, nothing sent |
| A4 | list the `workflow_dispatch` runs of the deploy workflow on the base branch created since the Release's `published_at` | |
| A4a | none: send the dispatch once and go on at step F of section 3.2 | |
| A4b | exactly one, and it is either not yet completed or titled for this tag: take it, send nothing, go on at step F | |
| A4c | more than one, or exactly one that is completed under another title: refusal RR1, nothing sent | |

Why A3: the guard against two release runs sits in the plan stage (fact 17), which a re-run of failed
jobs does not run again. Without A3, a v1.4.0 left as `published-not-started` could be re-run after
v1.5.0 went live and replace it, reported as live.

No PATCH is ever sent on a re-run (test T32). Taking an existing run in A4b is safe because the verdict
does not rest on which run it was: step H still needs the `live-commit` job for the manifest's commit
in it, and step F its title. A dispatch whose answer was lost in attempt 1 (D2) is found here, not
doubled. INFERRED: that a run created a minute earlier is always in the list. If it were not, the
worst case is two runs for the same tag and commit, one behind the other in the caller's concurrency
group.

**Limit, stated.** The re-run finishes ONE service. Later services of the same release are still
drafts. "Re-run failed jobs" runs their slots too, because each depends on the slot before it
(VERIFIED the dependency, `.github/workflows/release-publish.yml:303-304`; that GitHub re-runs the
jobs that depend on a re-run job is DOC per the doc review, the re-run page, not fetched again by
me). Each of them refuses as today, exit 2. So the root run stays RED although the finished service
is live, and the report job, which always runs (`:888-889`), writes a second comment on the release
PR. The later services go into a new release PR, as after any failed release
(VERIFIED `docs/release-flow.md:303-304`).

**Other re-runs.**

| which | what happens | basis |
|---|---|---|
| release-publish re-runs the failed jobs of the deploy | same call as today, on the dispatched run's id | VERIFIED `actions/release-flow/releaseflow/publish.py:172-181`, `actions/release-flow/releaseflow/gh.py:167` |
| ref and commit of that re-run | the same as the first attempt, so still `main` | DOC, the re-run page: "the same GITHUB_SHA (commit SHA) and GITHUB_REF (git ref) of the original event" |
| inputs of that re-run | the same `tag` and `commit` | INFERRED from the same page; not observed |
| a person re-runs an OLD deploy run to roll back | for "live", the newest start wins (VERIFIED `actions/release-flow/releaseflow/resolve.py:91-95`). Whether the old run CAN be re-run is another matter: only for 30 days (DOC, same page), and a run from before the move is on the tag ref. See section 4.4 | |

### 3.7 States after the publish, and partial failure across services

The chain is unchanged: the first slot that does not succeed stops every later slot (fact 1). States
of ONE service in dispatch mode:

| what happened | status | text | way out |
|---|---|---|---|
| refused before the PATCH (P4) | `not published` | the refusal | fix the cause, new release PR |
| the PATCH got no answer; the release reads as public | none: the code goes on as if the PATCH had answered | | |
| the PATCH got no answer; the release reads as a draft, or cannot be read | `published-postcheck-failed` | N3 | re-run the failed jobs: A1 reads the release and finishes or refuses |
| published; the re-read fails five times in a row | `published-not-started` | N1 | either way out of section 3.6 |
| published; the tag or the release disagrees on the re-read | `published-postcheck-failed` | N2 | none; investigate |
| published; the dispatch answered 4xx, or the client refused it | `published-not-started` | N1 with D1 | fix the cause, then either way out |
| published; the dispatch outcome is unknown | `published-deploy-failed` | D2 | re-run the failed jobs: A4 finds the run or starts one |
| published; the job was cancelled or the runner died before the dispatch | no result for the slot; the Release is public | (the report says the slot has no result) | either way out |
| published; the run is not what was asked | `published-deploy-failed` | D3 | investigate the service's workflow |
| the run is green but holds no successful `live-commit` job for this commit | `published-deploy-failed` | D6 | the workflow is not wired to the live check, or deployed something else: fix it; the next plan reads this version as live, so say so in the incident note |

`published-not-started` is a new, fifth status. It appears only for a service in dispatch mode.

### 3.8 Permissions, per repo

| who | on which repo | needs | new? |
|---|---|---|---|
| the slot's token, App mode | the slot's one service repo | contents write (publish), actions write (dispatch, re-run; it also covers the reads of runs and of the workflow's state) | no (fact 2) |
| the App's installation | every service repo | "Actions: read and write" granted to the App | INFERRED no: the mint asks for it today; not read from the App's settings |
| the token of token mode | every repo in `allowed` | "contents read/write, actions read/write and checks read" | no (VERIFIED `docs/release-flow.md:661`) |
| the plan stage's read token | the service repos | contents read (workflow files, the directory listing), actions read (runs, the workflow's state); the repo's default branch is repository metadata | no (VERIFIED `.github/workflows/release-plan.yml:456-458`) |
| the live check, in the caller's deploy run | the service's cloud project and registry | read the service and the image: what the release account that deploys already holds (INFERRED; the builder lists the exact permissions in the workflow's page) | no new account |
| the optional commit at the health URL | the service's own URL | nothing: an unauthenticated GET | no |
| `source` job of the service's deploy workflow | its own repo | `contents: read`, no Environment, no `id-token` | new job, caller side |
| every job that signs in | its own repo | the Environment whose rule allows `main`, `id-token: write` | N10 step 2, caller side |

A proof through GitHub's Deployments list was considered and dropped: it would need a permission the
token does not have today, which makes the release a major, and it would be the workflow's own claim.

### 3.9 Refusals and status texts

Final wording for the tests; `<...>` parts are filled in. Each has a negative control (the test named)
and the happy path as its positive control. GitHub's own error text is never copied into a message.
The ids have holes on purpose: C2, C3, D4, D5 and N4 were cut or merged in revision 3 (section 12,
"Cuts"), and the others kept their ids so that the earlier reviews stay readable.

| id | where | exact text | status or exit | test |
|---|---|---|---|---|
| C1 | config | `service <repo>: deploy_workflow must be a file name or {file, start: dispatch[, commit: {path}]}, got <value>` | exit 2 | T9 |
| C4 | config | `service <repo>: only an image service can use start dispatch in this release, not <kind>` | exit 2 | T10 |
| W1 | write client | `POST <path>: dispatch body must be exactly {ref: <branch>, inputs: {tag: vX.Y.Z, commit: <40 hex>}, return_run_details: true}` | `Refused`, nothing sent | T3 |
| W2 | write client | `POST <path>: HTTP <2xx> without a workflow_run_id` | error | T6 |
| W3 | write client | `POST <path>: this client may dispatch only <file> on <branch> in <owner>/<repo>` | `Refused`, nothing sent | T5 |
| P1 | plan | `<repo>: <file> at <sha8\|branch> still starts on <release\|workflow_run>; publishing would start a second deploy` | exit 1 | T39, T40 |
| P2 | plan | `<repo>: <file> on <branch> has no workflow_dispatch input '<tag\|commit>'`; `... requires the workflow_dispatch input '<name>'; release-publish sends only tag and commit` | exit 1 | T41 |
| P3 | plan | `<repo>: <file> on <branch> does not build run-name from inputs.tag (the title must be "<deploy_run_name>")` | exit 1 | T42 |
| P4 | plan, publish | `<repo>: run <id> of <file> already ran on the tag ref <tag> (event <event>); a repo in dispatch mode must not start its deploy from a tag` | exit 1; `not published` | T43, T22 |
| P5 | plan | `<repo>: cannot read <path> at <ref> (HTTP <n>)` or `... is not valid YAML` | exit 1 | T44 |
| P6 | plan | `<repo>: <file> on <branch> does not run actions/release-source with inputs.tag and inputs.commit`; `... job <job> can sign in but does not need job <source job>, directly or through other jobs` (a job can sign in with `id-token: write` at its own level, inherited from the workflow, or through `write-all`); `... release-live-check.yml must be called twice with inputs.commit: once without a service, and once with a service by a job that needs the first call, directly or through other jobs`; `... has a push trigger, and job <job> would run on a push: every job except <source job> and a call of deploy-cloud-run.yml with build_only: true needs if: needs.<source job>.outputs.mode == 'release'`; `... has a push trigger that can fire for a tag` | exit 1 | T45, T69, T70 |
| P7 | plan | `<repo>: <other file> at <sha8\|branch> starts on <event> and calls <file>; publishing would start a second deploy` | exit 1 | T46, T40 |
| P8 | plan | `<repo>: base_branch <branch> is not the repo's default branch <default>; GitHub starts a workflow by hand only when its file is on the default branch` | exit 1 | T47 |
| P9 | plan | `<repo>: <file> is <state>, not active` | exit 1 | T48 |
| Q2W | plan, a warning | `<repo>: <file> at <sha8> does not start on the release event, but the config still has the string form: the publish would wait about 45 minutes for a run that never comes. Write the object form first.` | exit 0 | T50 |
| N1 | publish | `the Release <tag> is public and no deploy was started: <reason>. To finish, within 7 days re-run the FAILED jobs of this run (not all jobs): the re-run sends no publish and starts <file> on <branch> only if no deploy run for <tag> exists. Or, at any time, start <file> on <branch> by hand with tag <tag> and commit <sha>, unless a newer version has been released since. If later services of this release are still drafts, the re-run ends red for them: they go into a new release PR.` | `published-not-started` | T14, T27 |
| N2 | publish, re-run | `<what disagreed>. No deploy was started, and a re-run will not start one while this holds.` | `published-postcheck-failed` | T30, T36 |
| N3 | publish | `the publish got no answer (<error>) and the Release does not read as public (<draft\|HTTP n>): it is not known whether <tag> is public. No deploy was started. Re-run the FAILED jobs of this run: it reads the Release and finishes or refuses.` | `published-postcheck-failed` | T29 |
| D1 | publish | the reason inside N1: `POST <path>: HTTP <4xx>. <hint>`; hints: 403 "the token lacks Actions write on <repo>", 404 "<file> is not on <branch>, or the token cannot see <repo>", 422 "<file> on <branch> does not accept workflow_dispatch with the inputs 'tag' and 'commit', or is disabled" | `published-not-started` | T14 |
| D2 | publish | `deploy start not confirmed: <reason>. A deploy run may have started. Nothing was re-sent. To finish, re-run the FAILED jobs of this run within 7 days: it takes the run if there is one and starts one if there is none. Later, look for a run titled "<title>" before starting one by hand.` | `published-deploy-failed` | T15, T16 |
| D3 | publish | `run <id> is not the deploy of <tag> from <branch>: event=<e>, branch=<b>, title=<t>` | `published-deploy-failed` | T17, T18 |
| D6 | publish | `run <id> ended green but holds no successful job 'live-commit <sha>' (found: <names or none>): the deploy run did not prove that the live revision runs the image of this commit` | `published-deploy-failed` | T24 |
| D7 | publish, only with `commit.path` | `the service reports commit <value> at <url> after <n> tries; release <tag> is commit <sha>` | `published-deploy-failed` | T25 |
| RR1 | re-run | `<n> run(s) of <file> were started on <branch> since <tag> was published (<ids>); none was started now. Check them; start the deploy by hand only if none is for <tag>.` | `published-deploy-failed` | T34 |
| RR2 | re-run | `release <higher> of <repo> is public and newer than <tag>; starting <tag> now would put an older version live. Nothing was started.` | `published-deploy-failed` | T37 |
| S1 | action, on a `workflow_dispatch` run | `tag '<x>' is not vX.Y.Z`; `commit '<x>' is not a 40-character sha` | exit 1 | T53 |
| S2 | action | `this run is on '<ref>'; a release deploy starts from refs/heads/<branch>` | exit 1 | T54 |
| S3 | action | `tag <tag> does not exist` | exit 1 | T55 |
| S4 | action | `tag <tag> is not an annotated tag` | exit 1 | T56 |
| S5 | action | `commit <sha> of tag <tag> is not on <branch>` | exit 1 | T57 |
| S6 | action | `tag <tag> is commit <sha>, not the commit <input> this run was started for` | exit 1 | T58 |
| S7 | action | `this run was started by '<event>'; a release deploy is started by workflow_dispatch, a build by a push to <branch>` | exit 1 | T68 |
| L1 | live check, last call | `the revision <rev> that serves <service> runs <digest>; the image of commit <sha> is <digest2>`; `... <service> does not serve all traffic from one revision` | job fails | T61 |
| L2 | live check, both calls | `image <ref> carries revision '<value>', not commit <sha>`; `... carries no org.opencontainers.image.revision label` | job fails | T62 |
| L3 | live check, both calls | `could not read <what> (<error>): not proven, so not live` | job fails | T63 |

### 3.10 What exists already, and what this plan does with it

| existing thing | where | this plan |
|---|---|---|
| The write allowlist of exactly three calls, the dispatch endpoint listed as refused | `actions/release-flow/releaseflow/gh.py:32-36`; `actions/release-flow/releaseflow/test_gh.py:21`, `:44`; `docs/release-flow.md:299-302`; "Behaviour kept identical: the 3-call write allowlist", entry at `DECISIONS-ARCHIVE.md:1218` (line 1264); `plans/2026-10-13-release-flow.md:39` | **SUPERSEDE**, to four. Its reason: the code "CANNOT do anything else" than the flow needs; in 2026-10 the flow needed no dispatch because the publish was the trigger. N10 removes that trigger for production. Still true: no tag, no ref, no delete; each call bound to an exact body; the new one bound to one repo, file and branch. The request of `test_gh.py:44` stays refused. |
| A re-run never publishes | `docs/release-flow.md:309`; `actions/release-flow/releaseflow/release_flow.py:593-595` | **NARROW** for dispatch mode (section 3.6); unchanged for release mode. |
| "Root never dispatches a Deploy dry run" (H9) | `plans/2026-10-13-release-flow.md:78` (the ruling's own text was not found in this repo) | **KEEP.** The call can carry `tag` and `commit` and nothing else. |
| One shared deploy deadline (F-058) | `DECISIONS.md:846`; `actions/release-flow/releaseflow/publish.py:60-61` | **REUSE**, constants unchanged (guard G2). |
| Reads retry, writes never | `docs/release-flow.md:280` | **REUSE** for the dispatch; **EXTEND** the read tolerance to the reads after the PATCH, in dispatch mode. |
| The write job parses no YAML | `docs/release-flow.md:249`; `.github/workflows/release-plan.yml:122` | **REUSE**: every YAML check lives in the plan stage. |
| The YAML loader and the read of a workflow file at a sha | `actions/release-flow/releaseflow/ci.py:70-90` | **REUSE** (the loader gets a public name; unit U10 owns that edit). |
| The annotated-tag check and "sha is on the base branch" | `actions/release-flow/releaseflow/publish.py:101-109`; `actions/release-flow/releaseflow/validate.py:107-114` | **REUSE** unchanged. They do not replace the caller's check: a person can start the deploy workflow without the flow. |
| "Live" from titled runs, dispatch included | `actions/release-flow/releaseflow/resolve.py:63-90` | **REUSE** unchanged. It makes `run-name` a hard requirement of a moved repo. |
| The health check | `actions/release-flow/releaseflow/publish.py:194-205` | **EXTEND**, only where the config names `commit.path`: the same response also yields the commit. |
| The promote workflow stamps the commit on the service and skips a retag on the same digest; the deploy workflow knows the commit it checked out; both already read digests from the registry; the deploy workflow reads the latest ready revision; its reuse of an existing image does not compare the label | fact 18; `.github/workflows/promote-image.yml:513-535`; `.github/workflows/deploy-cloud-run.yml:1054`; `docs/deploy-cloud-run.md:300-301` | **REUSE** the digest reads in the new live check, NOT the latest-ready read (section 3.4, read 2); **EXTEND** the build with the revision label. The label is compared by the first call of the live check, not inside the build. |
| The release pattern of deploy-cloud-run (image of a commit under `sha-...`, the release tag added to that digest, a release tag never moved) and its prebuilt-image input | `docs/deploy-cloud-run.md:428-471`; facts 16 and 19 | **REUSE** for "the image of THAT commit", for the version label and for the rollback (sections 4.4 and 4.5). |
| `promote-image` and `rollback-service` | fact 19 | **NOT USED** by a moved repo for a job that signs in as the release account: neither can run in an Environment, and promote has no digest output. Both stay valid for repos that have not moved. Giving them `github_environment` is a TODO line (U3), not part of this release: the deploy workflow does both jobs today (section 4.5). |
| The snippet `git merge-base --is-ancestor "$COMMIT" origin/main` for a `commit` input | `docs/deploy-cloud-run.md:424` | **KEEP** for a stage build from a commit. For a release by tag the shared action takes over (section 4.3). |
| "What the Environment rule gates: the ref that STARTED the run, not the code deployed"; "a group keeps one pending run" | `DECISIONS.md:316` (lines 329-330) | **REUSE** as the stated reasons for the on-main check and for the concurrency note in 4.1. |

## 4. What a caller's deploy workflow must offer

### 4.1 The contract

1. `on: workflow_dispatch` with the inputs `tag` and `commit` (both required, strings). No `release`
   trigger, no `workflow_run` trigger, no trigger that fires on a tag push. No other workflow file
   starts on the release, the tag or another workflow and calls this one. A further input is allowed
   only when it is optional: release-publish sends `tag` and `commit` and nothing else, and a third
   required input would fail the start after the Release is public (P2).
   **The file may also build on a push to the base branch** (`on: push` whose `branches` name that
   branch only, no `tags`; P6 refuses one that could fire for a tag). This is the pilot's normal case: a push to `main` builds the commit's
   image there (REPORTED, saved answers), and this repo's code already knows such a file: a push run
   of the deploy workflow on a branch "is not a deploy" (VERIFIED
   `actions/release-flow/releaseflow/resolve.py:71-72`, `:86`). Items 4, 5, 8 and 10 say how such a
   run meets the contract.
2. **The release gate lives in its own workflow file**, started by the tag push as today. The plan
   stage needs a successful `release-gate` check run on the TAGGED commit (fact 13), and a run of the
   deploy workflow on the tag ref is refused (P4). What the gate may sign in with once the account
   is narrowed is question Q5.
3. `run-name: Deploy ${{ inputs.tag }}`, the config's `deploy_run_name`
   (VERIFIED the rule: `actions/release-flow/releaseflow/config.py:126-129`).
4. A first job, `source`, with `contents: read` only, in no Environment and with no `id-token`. It
   runs `actions/release-source`, which works in one of two modes and reports it in the output `mode`:
   - **`release`, on a `workflow_dispatch` run.** It refuses unless: the inputs have the right shape;
     the run's own ref is the base branch; the tag exists and is annotated; it resolves to the
     `commit` input; that commit is on the base branch.
   - **`build`, on a `push` run whose ref is the base branch.** There is no tag and no input: the
     commit is the pushed commit (`GITHUB_SHA`), and no API call is made.
   - Any other event, and a push on any other ref, is refused (S7, S2). So no job reaches a sign-in
     except through one of the two.

   Outputs: `commit`, `image_tag` (`sha-` plus the first 12) and `mode`.
5. Every job that signs in needs `source`, directly or through other jobs, names the Environment, and
   uses the commit from the output, never `github.sha` or `github.ref_name` (section 5). That
   includes side jobs: a database backup before the migrations, checks, labels (REPORTED by both
   consumers: such jobs exist in their deploy workflows). Naming the Environment is N10 step 2, and
   it is in place before the repo's first release in dispatch mode (section 8). A job that calls a
   shared workflow can be put in an Environment only by that workflow's own input: the calling job
   is in none (VERIFIED as this repo's note, `DECISIONS.md:328`). So a shared workflow without
   `github_environment` cannot be used for such a job (fact 19). The build on `main`, where the file has one, is such a job too.
6. **Everything that touches the registry happens in a run on `main`**, in a job BEFORE the deploy job.
   That job is the shared deploy workflow with `build_only`, `reuse_existing_image`, `release_tag`
   and `github_environment`: the `image` job of the example below, proven from the code in
   section 4.5. It reads whether the commit's image is in the registry. If it is, nothing is built
   and the version label goes on that digest. If it is not, the image is BUILT from the commit in
   this run and then labelled; the run does not stop (whether it should is question Q7).
   - Where the file also builds on push (item 1), the same job IS that build: in build mode it gets
     no `release_tag` and builds the pushed commit once, and the release run later finds that image.
   - The caller passes as `image_tag` the tag its `main` build uses, and the same build inputs. The
     action's `image_tag` output is one scheme (`sha-<12>`); the pilot's build uses the plain commit
     (REPORTED), so it passes the `commit` output. With another tag than the build's, the job
     builds a second image instead of reusing the first.
   - A job of the SAME run that comes after it, such as an end-to-end job, can pull the image by its
     version tag. A test outside this run cannot count on that tag before the Release is public:
     the label is written by this run, which starts after the publish (section 8 step 3).
   - The version label is written BEFORE the first live check. If that check fails (a wrong image),
     nothing is deployed, but `vX.Y.Z` already sits on that image for good: the version is spent.
   - **A commit that `main` never built is found BEFORE the publish, by a check that exists.** Where
     the file builds on every push, the service's `ci` list in the release config names the deploy
     file itself. The plan stage then requires a green PUSH run of that file at the released commit.
     A commit with no such run, for example one that was not the head of its push, is refused as
     "missing (no push run at this commit)", and a run still going as "not finished yet", with
     nothing published (VERIFIED `actions/release-flow/releaseflow/ci.py:118-122`, `:127-128`,
     `:138-148`; any workflow file may be listed, `actions/release-flow/releaseflow/config.py:202-211`).
     No new code. Limit: where the push trigger has a path filter, a green run of an earlier commit
     is accepted instead (`ci.py:149` on, per the doc review), and this commit then has no image.
     The pilot's trigger has none (REPORTED).
   - "A redeploy by hand builds nothing" holds only while the registry still has the image. The
     clean-up keeps the newest 5 releases by default (VERIFIED `docs/cleanup-gar-images.md:30`,
     `:265`). For an older version both tags are gone: the job builds the old commit again and puts
     the old version tag on the NEW digest. Nothing refuses that, and the live check passes
     (VERIFIED `.github/workflows/deploy-cloud-run.yml:617-622`). Question Q7.

   The image must be the image of the commit and carry the revision label. Nothing may put the
   `vX.Y.Z` tag on another digest while that tag exists (fact 16). The promote workflow is NOT the
   label step: it cannot run in an Environment and returns no digest (fact 19). How the image gets
   from the gate to this run (rebuilt, or handed over) is part of Q5.
7. **`release-live-check.yml` is called twice** with the commit and the image's digest (section 3.4):
   once without a service, and the deploy job needs that call; once with the service, as the last
   job. The plan stage checks that the second call needs the first (P6); it cannot tell which job
   deploys, so "the deploy job needs the first call" is the caller's part and is looked at in the
   pilot. Where the Environment has required reviewers, each call is one more approval, and the wait
   counts against the 45 minutes (GitHub's model, not tried here).
8. A `concurrency` group for the deploy, without cancel. Know its limit: a group keeps ONE pending
   run, and a third start cancels the second (VERIFIED `DECISIONS.md:329`, from GitHub's documentation).
   release-publish re-runs a cancelled run (fact 7), which then cancels the other.
   **Do not start a deploy by hand while a release runs.** A file that also builds on push gives its
   push runs ANOTHER group, as the example does: in one shared group, a push that arrives while one
   release deploys and the next waits would cancel the waiting release.
9. **A caller that turns on `enforce_forward_only` offers a way to turn it off for one run, and
   passes `environment`.** The guard refuses a commit that is behind the live one (VERIFIED
   `.github/workflows/deploy-cloud-run.yml:525-530`), and a rollback is exactly that (section 4.4).
   Such a caller adds a third, OPTIONAL input, for example `rollback` (boolean, default false), and
   passes `enforce_forward_only: ${{ !inputs.rollback }}` to its deploy job. release-publish never
   sends it, so a release always runs with the guard on. The guard also needs the input
   `environment`, the label of this workflow's own deployment records. Without it the deploy job is
   refused (VERIFIED `:474-477`); with the SAME name as `github_environment`, in any letter case, it
   is refused too (VERIFIED `:369-375`). Both refusals come in the deploy job, after the Release is
   public, and neither a rehearsal nor a rollback test with the guard off shows them. So
   `environment` is a label that differs from the Environment's name, as on the pattern page
   (`docs/deploy-cloud-run.md:468`). Not run here.
10. **In a file that also builds on push, only two jobs may run on a push: `source` and the build.**
    Every other job carries `if: needs.source.outputs.mode == 'release'`: the deploy, both calls of
    the live check, and every side job, such as a database backup, a migration or a job that opens
    public access. Without it such a job runs on EVERY push to `main`, because `source` succeeds in
    build mode, and production is touched by unreleased code. Today the release event keeps these
    jobs apart. The rule fails closed: the plan stage refuses a file with a push trigger in which
    any job other than the source job and the build job lacks that condition (P6). "The build job"
    is a job that calls the shared deploy workflow with `build_only: true`, which cannot change a
    service (VERIFIED `.github/workflows/deploy-cloud-run.yml:10-11`). A project that builds on
    push with its own tooling does that in another file. The same check refuses a push trigger
    that could fire for a tag (no `branches`, or `tags`): `source` stops such a run (S2), but the
    run exists on the tag ref, P4 then refuses the release, and that version is spent.
    **A trap in the caller's own conditions:** if the deploy job needs a side job that a condition
    of its own skips, the deploy and the last live check are skipped too and the run ends GREEN.
    In a release, release-publish catches it, because the `live-commit` job is missing (D6). In a
    start by hand nobody does: read the run's jobs, not its tick.
    The build on `main` signs in as the release account like any other job: it needs `source` and
    names the Environment (item 5). Where the Environment has required reviewers, every push then
    waits for an approval; whether such a project builds in another file instead is between it and
    the service-accounts plan, and is not decided here.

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
      # a caller with the forward-only guard adds: rollback (boolean, default false), item 9
permissions:
  contents: read
concurrency:                    # a push run never shares the release's group (item 8)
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
        uses: Just-Git-Dev/reusable-workflows/actions/release-source@vX.Y.Z
        with:
          tag: ${{ inputs.tag }}
          commit: ${{ inputs.commit }}
  image:                        # push: the build of main. release: reuse it, add the version label
    needs: source
    permissions: {contents: read, id-token: write, deployments: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@vX.Y.Z
    with:
      build_only: true
      reuse_existing_image: true
      github_environment: production
      checkout_ref: ${{ needs.source.outputs.commit }}
      image_tag: ${{ needs.source.outputs.image_tag }}   # the tag your main build uses (the pilot: outputs.commit)
      release_tag: ${{ inputs.tag }}                     # empty on a push: no version label
      require_semver: false
      also_tag_latest: false    # the default is true, and reuse_existing_image then stops the run
      # project, registry, account: as in docs/deploy-cloud-run.md
  image-check:                  # the image only: its label is the commit. Nothing deploys before it
    needs: [source, image]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/release-live-check.yml@vX.Y.Z
    with:
      commit: ${{ needs.source.outputs.commit }}
      image_digest: ${{ needs.image.outputs.image_digest }}
      github_environment: production
      # registry path, account: plain inputs, never an output of another job
  deploy:                       # the same shared workflow, given the digest: it builds nothing
    needs: [source, image, image-check]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write, deployments: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@vX.Y.Z
    with:
      image: <region>-docker.pkg.dev/<registry-project>/<repo>/<name>@${{ needs.image.outputs.image_digest }}
      github_environment: production
      service: service-a
      checkout_ref: ${{ needs.source.outputs.commit }}   # stamped on the service as its commit
      image_tag: ${{ needs.source.outputs.image_tag }}   # writes no tag here; the run needs a name
      require_semver: false
      also_tag_latest: false
      # gar_repo and image_name (required, though not used with image), project, region, account
      # with the forward-only guard (item 9), also:
      #   environment: service-a-production          # a label, NOT the Environment's name
      #   enforce_forward_only: ${{ !inputs.rollback }}
  live:                         # the last job
    needs: [source, image, deploy]
    if: needs.source.outputs.mode == 'release'
    permissions: {contents: read, id-token: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/release-live-check.yml@vX.Y.Z
    with:
      commit: ${{ needs.source.outputs.commit }}
      image_digest: ${{ needs.image.outputs.image_digest }}
      service: service-a
      github_environment: production
      # registry path, project, region, account
```

The example is built from inputs that exist (VERIFIED `.github/workflows/deploy-cloud-run.yml:54-82`,
`:222-258`, `:273`, `:427`, and the pattern at `docs/deploy-cloud-run.md:428-471`), except the new
workflow and the new action. `also_tag_latest: false` is not optional: the default is true and, with
`reuse_existing_image`, the run stops with "reuse_existing_image needs also_tag_latest: false"
(VERIFIED `.github/workflows/deploy-cloud-run.yml:78-82`, `:350-353`; the pattern page has the line,
`docs/deploy-cloud-run.md:446`). The push trigger is optional: a repo that builds
in another file leaves it out, and `source` then only ever runs in release mode. The example was not
run.

### 4.2 What the check does not do

- **It does not replace the narrowing of the account.** The check sits in the workflow file on `main`.
  It does nothing against a workflow on another branch that signs in as the release account directly,
  which works for as long as the account carries a whole-repo sign-in line (REPORTED by both consumers;
  VERIFIED in the access configs by the service-accounts plan, `plans/2026-12-22-service-accounts.md:1774-1781`).
  N10 step 3 closes that for a branch and step 4 for a tag; step 2 is what must be true before both.
- **After every step of N10, a writer of the service repo can still start the deploy on `main` with
  any OLD annotated tag and its commit**, and so put an old version live, outside the root repo's
  gates and order. The control is required reviewers on the Environment, where the plan offers them
  (GitHub documents them for public repositories on Free, Pro and Team; VERIFIED as this repo's own
  note, `DECISIONS.md:331`). Where it does not, the next release notices: "live" is read from the
  runs (fact 12).

### 4.3 Shared action, not a documented snippet

**Decision: a shared composite action, `actions/release-source`.** Reasons:

- It is a security control that at least four service repos of two consumers need in the same form
  (REPORTED: each consumer named two service repos whose tag jobs sign in to the cloud). A copied
  snippet drifts, and a wrong copy fails open.
- It has seven refusals. Each needs a negative control. A snippet in a page cannot be tested here.
- The plan-stage check P6 can recognise a call of the action. It cannot recognise a snippet.
- This repo already has the pieces: `check-release-gate` resolves a tag to its commit through the API
  and fails closed (VERIFIED `docs/check-release-gate.md:7`, `:63`). The new action reads the tag
  ref, the tag object, the head of the base branch, and the compare of THAT head's sha against the
  commit. Reading the branch as `refs/heads/<branch>` first means a tag that happens to be named like
  the branch cannot change the answer. It uses the job's `GITHUB_TOKEN` with `contents: read` and
  clones nothing.

The snippet would be the shortcut. It is named here as such and not taken.

Rules for the action: inputs reach the script only through `env:`, never inside `run:`; no
third-party action; `shell: bash` on every step; no secret; no output other than the three named.

### 4.4 Rolling back

A rollback job signs in as the release account, so it starts on `main` and names the Environment
(4.1 item 5). That rules out two things revision 4 named: the shared `rollback-service` workflow,
which cannot run in an Environment (fact 19), and a re-run of an old run.

- **To a version released after the move:** start the deploy workflow on `main` with that tag and its
  commit. While the registry still has the image under the tag the `main` build uses, it is reused;
  the release tag is already on it; the live check passes because that image carries its label.
  **Once the clean-up has removed the image** (by default it keeps the newest 5 releases, 4.1
  item 6), the same start builds the old commit again and gives the old version a new, untested
  image: question Q7. **A caller that uses `enforce_forward_only` turns it off for this run**
  (4.1 item 9). Otherwise the deploy job refuses with "candidate ... is BEHIND live" (VERIFIED
  `.github/workflows/deploy-cloud-run.yml:528-530`; the pattern page turns the guard on,
  `docs/deploy-cloud-run.md:469`), and the operator learns it during an incident.
- **To a version released BEFORE the move:** the form above does not work as long as the old image
  exists, for one reason that holds in every repo: it carries no revision label, so the first live
  check fails (L2). (Once the clean-up has removed it, the start builds it again, with a label, and
  passes: question Q7.) Other
  reasons depend on the repo. Where the release image never got the `main` build's tag (a gate that
  built the version image itself), the image job would build a new digest and the release tag
  would be refused (fact 16). Where the release image IS the `main` build's image with the version
  tag added, as the pilot's is (REPORTED), nothing is rebuilt or refused, and L2 alone stops it. An
  old lightweight tag fails S4. And the old run cannot be re-run, because it is on the tag ref
  (refused by the account after N10 step 3 and by the Environment after step 4) and too old after
  30 days.
  The route: **a small workflow of the service repo, started by hand on `main`, whose one job calls
  the shared deploy workflow with `image` = the old image by digest, `github_environment`,
  `checkout_ref` = the old version's commit, and the forward-only guard off** (section 4.5). It
  calls no live check and is not a release. The next plan still reads the newer version as live,
  because "live" is read from the runs of the deploy workflow only (fact 12; INFERRED for this case).
- **The test, once per service repo, before its account is narrowed (N10 step 3): that workflow runs
  with its job IN the Environment.** Revision 4 asked for a test before `v*` leaves the rule and did
  not say where the job runs; a job outside the Environment passes then and is refused later. The
  test may be a dry run (`dry_run: true`): the job signs in inside the Environment, reads the old
  image by digest, prints the command and changes nothing (VERIFIED
  `.github/workflows/deploy-cloud-run.yml:539-551`, `:993-997`). That proves the route survives
  steps 3 and 4. It does not prove that the old version starts; only a real rollback does, on a
  stage service where there is one.

### 4.5 The image job and the rollback use the deploy workflow: what the code does

Revision 4 named the promote workflow for the pilot's version label and `rollback-service` for an old
version. Neither can run in a GitHub Environment (fact 19), so both would be refused as soon as the
account accepts the Environment only (N10 step 3): the next production release would stop at its
label job, and the rollback with it. The shared deploy workflow does both jobs as released. Read at
v8.6.0 (the same lines at v8.5.0); nothing was run. Lines are of
`.github/workflows/deploy-cloud-run.yml` unless a file is named.

| what the job must do | what the deploy workflow does | evidence |
|---|---|---|
| run in the caller's Environment | the input `github_environment`; its one job names it | `:238-244`, `:308` |
| give the live check a digest | the output `image_digest`: the digest of the reused image, of the prebuilt image, or of the build | `:273-277`, `:313`, `:635`, `:551` |
| not build when the commit's image exists | with `build_only` and `reuse_existing_image`: when `image_tag` is in the registry, the registry login, Buildx and the build are skipped | `:608-609`, `:639`, `:644`, `:669` |
| the commit's image is missing | it is built from `checkout_ref` and pushed under `image_tag`; the run does NOT stop. A read that fails for another reason than "not found" stops it, with nothing written. An old release whose image the clean-up has removed is the same case: both tags are absent, the commit is built again and the old version tag goes on the new digest (question Q7) | `:617-628`, `:587-593`, `:669-680` |
| put the version label on it | `release_tag` is added to the DIGEST and read back. A release tag that sits on another digest is refused before any build | `:610-620`, `:690-727` |
| what it insists on | `build_only: true`, an `image_tag`, `also_tag_latest: false` (the default is true), and a `release_tag` of the form `vX.Y.Z` that differs from `image_tag` | `:343-365`, `:78-82` |
| roll back onto an existing image | the input `image`, a digest reference only. The digest is read from the registry first; a missing one fails the run before the service is touched | `:222-229`, `:381-385`, `:539-551` |
| keep the service's other settings | the default mode `update-image` runs `gcloud run services update --image` with labels and nothing else, as long as the caller passes no env-file or secret input. It is the command of `rollback-service`'s image mode, with the same meaning: old code with the newest settings. One refusal on the way: with no `env_secret` passed, the run stops when the live service mounts its `-env` secret at `latest`; the caller then passes `env_secret` and `env_mount_path`, or `pin_env: false`. That step runs on a dry run too, so the rollback test of section 4.4 shows it | `:4-6`, `:127-131`, `:964-971`, `:797-799`, `:831-846`; `.github/workflows/rollback-service.yml:561-567`; `docs/rollback-service.md:17` |
| stamp the commit on the service | the label `jgd_commit` is the commit that was checked out, so a rollback passes `checkout_ref` = the old version's commit | `:427-434`, `:953`, `:960` |
| the forward-only guard | off by default, and the step is skipped when off. When on, an older commit is refused, and the run needs `environment`, a label that differs from `github_environment` in any letter case (4.1 item 9) | `:175-186`, `:464`, `:528-530`, `:369-375`, `:474-477` |
| the tag name when `image` is given | no tag is written, but the run still wants an `image_tag` or `require_semver: false`: on `main` the fallback would be the ref name | `:398-407` |

**Not offered in an Environment today, and so not used here:** `rollback-service`'s second mode, which
moves traffic back to an existing revision together with its settings (`docs/rollback-service.md:18`),
and the promote workflow's roll onto GKE. Both are TODO lines (U3). **Not offered at all today:** a
switch that stops the image job when the commit's image is missing. Whether it is built is the
owner's question Q7; if yes, units U15 and U16 build it (section 7). Apart from that no unit is added
for this section: the two jobs the pilot needs work with what is released.

## 5. Other workflows here that test for a tag ref, or assume one

Searched: `refs/tags`, `ref_type`, `GITHUB_REF`, `GITHUB_REF_NAME`, `github.ref`, `github.ref_name`,
`github.event.release`, `head_branch`, `event=release`, `release: published` in `.github/workflows`,
`actions` and `scripts` (tests left out): 50 lines in 27 files examined. The pages (`docs/*.md`) were
searched with the same terms: 18 lines examined. 10 of them assume a tag ref or the release event and
are the last three rows; the other 8 test for or describe a branch ref and are not affected.

| where | what it does | effect on a run started on `main` with a tag input |
|---|---|---|
| `.github/workflows/deploy-cloud-run.yml:322`, `:398` | the image tag falls back to the ref name when `image_tag` is empty | the tag would be "main"; with `require_semver` (default true, `:73-77`) the run is refused. The caller MUST pass `image_tag`, and with `reuse_existing_image` also `also_tag_latest: false` (the default is true and the run is refused, `:78-82`, `:350-353`) |
| `.github/workflows/deploy-cloud-run.yml:427` | checks out `checkout_ref`, else the image tag | the caller MUST pass `checkout_ref` = the commit, or the head of `main` is built. The first call of the live check (L2) then stops the run BEFORE anything is deployed (section 3.4) |
| `.github/workflows/deploy-cloud-run.yml:590-603` | never moves a release tag | section 4.1 item 6 and section 4.4 |
| `.github/workflows/promote-image.yml:321` | the target tag falls back to `GITHUB_REF_NAME` | a caller on `main` would have to pass `target_tag`. But a moved repo does not use this workflow for a job that signs in as the release account: it cannot run in an Environment (fact 19) |
| `.github/workflows/deploy-cloudflare-worker.yml:224-229` | the ref falls back to the ref name; `require_semver_ref` refuses a non-version | the caller MUST pass `ref` = the tag |
| `.github/workflows/deploy-cloudflare-worker.yml:239` and the 2026-12-17 decision (`DECISIONS.md:316`) | `watch_paths` compares with the previous version tag | unchanged by the trigger; its known gap stays; not this plan |
| `.github/workflows/deploy-cloudflare-pages.yml:111`, `:221` | has a `ref` input and checks it out | works; the caller passes the commit |
| `actions/release-flow/releaseflow/publish.py:135`, `:140-143` | waits for a release-event run on the tag ref | THIS change |
| `actions/release-flow/releaseflow/resolve.py:80-85` | an untitled run counts as its ref if the ref is a version; an untitled dispatch on a branch fails the next plan | a moved repo without `run-name` breaks the NEXT release at plan. P3 catches it earlier |
| `.github/workflows/release-plan.yml:598`, `:625`; `docs/check-release-gate.md:7`, `:19` | the service's `release-gate` check run is looked up on the tagged COMMIT | not changed. It is why the gate must stay its own tag-started workflow (section 4.1 item 2), and why question Q5 exists |
| `.github/workflows/ci.yml:191` | this repo's own release check on its own tags | none |
| eleven "runs only on refs/heads/main" guards (`.github/workflows/repos-create.yml:65-73` was read; the other ten carry the same `REF: ${{ github.ref }}` line and are INFERRED to do the same) and `actions/env-up/doctor-github.sh:12-13` | refuse any ref but `main` | none: they already assume `main` |
| the remaining hits: `scripts/workflow_preflight.py`, `scripts/stamp_version.py`, `scripts/hookaudit.py`, `scripts/laptop_status.sh`, the tag listing in `validate.py` and `guard.py`, the concurrency groups and badge branch of `ci-go.yml` and `ci-node.yml` | resolve pins, list tags or name a group | none |
| pages: `docs/PLATFORM.md:249`, `docs/deploy-cloudflare-pages.md:163`, `:172`, `docs/deploy-cloud-run.md:268`, `:444`, `docs/publish-r2-artifact.md:169`, `docs/promote-image.md:189` | caller examples that test `startsWith(github.ref, 'refs/tags/v')` or pass `github.ref_name` as the version | a caller that copies them onto a main-started run deploys "main" or skips the job. U2 adds the tag-input form beside each; the tag-push form stays valid for repos that have not moved |
| `docs/TESTING-STANDARD.md:519` | not a caller example: it tells a project to prove once that a Release made by the App starts the service's `release: published` workflow | the opposite of what a moved service must do. U2 owns the file and adds one sentence: for a service in dispatch mode, prove instead that the App's token can start the deploy workflow on `main` (the pilot's first start does it) |
| `docs/release-flow.md:427`, `:889-890` | the config table calls `deploy_workflow` the file "that deploys on `release: published`"; the list of who should not adopt the flow names projects whose deploys are not started by the release | U1 rewrites both for the two forms |

## 6. Semver class

**Minor.** By the repo's rule a major is "a new required input, a removed input, a changed default, or
a behaviour change on a destructive path", or a newly needed permission (VERIFIED `README.md:202-206`,
`docs/workflow-contract.md:601-603`). The critic checked the same lines twice and agrees.

- No workflow input is added, removed or changed. The object form of `deploy_workflow` is optional.
  If the owner chooses "stop" in Q7, the deploy workflow gets one optional input, default off: still
  a minor.
- No permission is newly needed (section 3.8).
- The destructive path, the publish, changes only for a service that opted in. So do the fifth status
  and the re-run that finishes a release.
- **For a caller that changed nothing there is one new thing:** at plan stage, one read of the deploy
  workflow file per listed service, with the token that already reads workflow files there, ending in
  at most a warning (section 3.5). It cannot fail a run. The earlier claim "an unmoved repo causes no
  new request" is withdrawn.
- The build of the deploy workflow adds one label to the images it builds. It goes into the image
  config; no input, permission or output changes. Two visible effects go into the release notes: new
  images carry the label, and it wins over a LABEL of the same name in a consumer's own Dockerfile
  (Docker's rule, not tried here).
- New and unused unless called: one CLI command, one action, one workflow.

## 7. Work units

Order: documents, then the test double, then red tests, then the build. No two units of one wave own
the same file. Every brief says: never run `git checkout`, `restore`, `stash`, `reset` or `clean`; no
consumer name in any file; return STATUS, FILES, the test names with red or green, and what was not
verified. Tests run in this repo's CI (public repo), not on the laptop; a red test is confirmed red by
its CI job on the branch before the build wave starts. The branch is rebased onto v8.6.0 first.

### Wave 1: documents (`builder` per unit; then a fresh agent reviews them against this plan)

| unit | files owned | content |
|---|---|---|
| U1 | `docs/release-flow.md`, `docs/release-publish.md`, `docs/release-plan.md` | the object form; stage 4 in both modes; "Four writes, no more"; the narrowed re-run rule, the 7 days, the start by hand; the five statuses; sections 3.7 and 3.9 as tables; what the live check proves and what it does not; "not seen" of section 3.5; the warning Q2W; "bump all four pins, then change the key"; the config table at `docs/release-flow.md:427` and the "do not adopt" line at `:889-890` for the two forms; that a finishing re-run leaves the root run red while later services are drafts |
| U2 | `docs/release-source.md` and `docs/release-live-check.md` (new), `docs/deploy-cloud-run.md`, `docs/deploy-cloudflare-pages.md`, `docs/deploy-cloudflare-worker.md`, `docs/promote-image.md`, `docs/publish-r2-artifact.md`, `docs/rollback-service.md`, `docs/PLATFORM.md`, `docs/TESTING-STANDARD.md` | the two pages with section 4 (the ten items of the contract, limits, concurrency, rollback); the image job and the rollback through the deploy workflow with the table of section 4.5, `also_tag_latest: false`, "a missing image is built, not refused", and the optional third input that turns the forward-only guard off for a rollback; in `docs/promote-image.md` and `docs/rollback-service.md` one note each: the workflow cannot run in a GitHub Environment, so it is not for a job whose account accepts an Environment only; for the live check: its two calls, the exact reads of section 3.4, the permissions it needs, "all traffic on one revision" as a condition of use (an entry with 0 percent does not count), not for GKE, one more approval per call where the Environment has reviewers, and that an image built before the label existed cannot be released in dispatch mode; the revision label and its two visible effects; beside each tag-ref example of section 5 the tag-input form; the one sentence for `docs/TESTING-STANDARD.md:519` (section 5); for a deploy file that also builds on push: the two modes of `release-source`, the `if` on the release-only jobs, the concurrency group of its own (4.1 items 1, 4, 8, 10); for the forward-only guard: `environment` as a label that differs from the Environment's name; the `latest` refusal on a rollback; "the version is spent" when the first live check fails; what happens to a release whose image the clean-up has removed; and, only if the owner chooses "stop" in Q7, the input `require_existing_image` with its row and example line; the `ci` entry that names a deploy file which builds on push; the rule that only the source job and the build job run on a push |
| U3 | `DECISIONS.md`, `README.md`, `TODO.md` | the decision entry (supersedes the 3-call allowlist, narrows the re-run rule, names N10, the second input, the warning, the cuts, the rejected shortcuts); the action and the workflow in the README list; the label's two visible effects, for the release notes; TODO lines: release mode still says "not published" when a PATCH answer is lost; `pages` and `download` services in dispatch mode; the live check for GKE; a re-run that could publish the later drafts; `github_environment` for `promote-image` and `rollback-service`, with a digest output for promote; a rollback to an existing revision inside an Environment; a switch that stops the image job when the commit's image is missing (dropped from the list if the owner chooses "stop" in Q7: U15 and U16 then build it) |

### Wave 2a: the test double, alone

| unit | file owned | content |
|---|---|---|
| U4 | `actions/release-flow/releaseflow/fake_github.py` | new routes only: the dispatch, a run by id, a run's jobs in pages, the run list with `head_sha`, `event` and `created`, a workflow's state, a repo's default branch, a directory listing. Today's routes do not change |

### Wave 2b: red tests (each must fail for the stated reason before wave 3)

**U5 (one agent, three files): `actions/release-flow/releaseflow/test_gh.py`, `actions/release-flow/releaseflow/test_config_options.py`, `tests/release_flow_workflows/test_workflow_shape.py`**

| test | expected result |
|---|---|
| T1 `test_allowlist_is_exactly_these_four` (replaces "three") | `gh.ALLOWED_CALLS` equals today's three strings plus the pinned text of section 3.3 |
| T2 `test_dispatch_allowed_only_exactly` | a client built for (owner, core, deploy.yml, main) sends exactly one POST with the body of section 3.3 and returns the run id |
| T3 `test_dispatch_body_variants_are_refused` | W1, nothing sent: ref `v1.0.0`; ref `refs/heads/main`; empty ref; inputs `{}`; only `tag`; a third input; tag `main`; commit of 39 characters; no `return_run_details`; `return_run_details: false`; an extra top-level key |
| T4 `test_dispatch_path_and_method_variants_are_not_in_the_allowlist` | "not in the allowlist", nothing sent: a numeric workflow id; a query string; a slash in the file part; method PUT |
| T5 `test_dispatch_is_bound_to_the_clients_target` | W3 for another repo, another file and another branch; a client built without a target refuses every dispatch |
| T6 `test_dispatch_without_run_id_raises` | a 204, and a 200 without an integer `workflow_run_id`, each raise W2 |
| T7 `test_string_form_means_release` | a string gives file = the string and release mode |
| T8 `test_object_form_dispatch_is_accepted` | file and start are kept, with and without `commit.path`; another service of the same file stays in release mode |
| T9 `test_object_form_refusals` | C1 for: an unknown key; `start` other than `dispatch`, `release` included; no `file`; a list; `commit` with a key other than `path` |
| T10 `test_only_image_services_can_dispatch` | C4 for `pages` and for `download` |
| T11 `test_plan_runs_deploy_start_with_the_read_token_after_pyyaml` | in the plan stage's resolve job a step runs `release-flow deploy-start` after the PyYAML step; its env holds the read token and no write token; the six publish slots still mint exactly `contents: write` and `actions: write` |

**U6, `actions/release-flow/releaseflow/test_publish.py`** (dispatch mode unless said otherwise)

| test | expected result |
|---|---|
| T12 `test_dispatch_happy_image` | `published+live`; writes are exactly the PATCH and one dispatch; the run's jobs held a successful `deploy / live-commit <sha>` |
| T13 `test_dispatch_reads_its_own_run_not_a_lookalike` | a second run with the same title, branch and event exists and is finished; ours is still running; the result follows ours, and the lookalike's id is never requested by id |
| T14 `test_dispatch_4xx_is_published_not_started` | for 403, 404, 422: status `published-not-started`, text N1 with D1 and the hint of that code, both ways out in it; one POST |
| T15 `test_dispatch_5xx_or_network_error_is_unconfirmed_and_never_resent` | D2; exactly one dispatch in the writes |
| T16 `test_dispatch_2xx_without_run_id_is_unconfirmed` | D2 naming the missing id |
| T17 `test_dispatched_run_with_wrong_event_or_branch_stops` | D3 with the values found |
| T18 `test_dispatched_run_with_wrong_title_stops_at_completion` | a successful run titled `Deploy main` gives D3 |
| T19 `test_dispatch_failed_run_is_rerun_then_live` | one dispatch, one `rerun-failed-jobs` on the dispatched id, live |
| T20 `test_dispatch_three_attempts_then_failed_with_count` | one dispatch, two re-runs, today's "after 3 attempts (retries exhausted)" |
| T21 `test_dispatch_deadline_is_shared_across_attempts` | a re-run after a long first wait gets only the rest |
| T22 `test_refused_before_the_patch_when_a_run_exists_on_the_tag_ref` | `not published`, P4, no write |
| T23 `test_run_not_readable_right_after_the_start` | two 404 then the run: live. Five 404 in a row: `published-deploy-failed` naming HTTP 404 |
| T24 `test_green_run_without_the_live_commit_job_is_not_live` | D6 for each: no such job; the job failed; the job was skipped; a successful `live-commit` job for ANOTHER sha; only `image-commit <sha>` green |
| T25 `test_optional_commit_at_the_health_url` | with `commit.path`: old commit on the first try and the right one on the second is live; UP with the wrong commit on all six tries is D7; the right commit with a status other than UP is not a pass |
| T26 `test_one_502_on_the_reread_after_the_patch_is_tolerated` | live; one PATCH |
| T27 `test_reread_failing_five_times_is_published_not_started` | status `published-not-started`, text N1 exactly, no dispatch |
| T28 `test_patch_without_answer_and_release_public_goes_on` | live; exactly one PATCH and one dispatch |
| T29 `test_patch_without_answer_and_release_not_readable_as_public` | for "still a draft" and for "cannot be read": `published-postcheck-failed`, text N3, no dispatch |
| T30 `test_tag_moved_after_the_patch_starts_nothing` | `published-postcheck-failed`, text N2, no dispatch |
| T31 `test_client_refusal_during_dispatch_is_a_status_not_a_traceback` | a `Refused` raised by the client ends as `published-not-started` with its text |
| T32 `test_rerun_public_release_without_a_run_starts_one` | attempt 2: one dispatch, NO PATCH in the writes, live |
| T33 `test_rerun_takes_the_one_existing_run` | attempt 2, one dispatch run since `published_at` that is still running, or finished under this tag's title: no write at all; live only with the `live-commit` job in it |
| T34 `test_rerun_with_several_runs_refuses` | RR1 with the ids, nothing sent; also for exactly one finished run under another title |
| T35 `test_rerun_of_a_draft_is_refused_as_today` | today's text, exit 2, no write |
| T36 `test_rerun_with_a_moved_tag_starts_nothing` | N2, nothing sent |
| T37 `test_rerun_is_refused_when_a_higher_version_is_public` | RR2, nothing sent; a higher version that is still a draft does not refuse |
| T65 `test_jobs_list_is_read_with_tolerance_and_every_page` | one HTTP 502 on the jobs list, then the list: live. The `live-commit` job on the second page of 100 is found. Five 502 in a row: `published-deploy-failed` naming HTTP 502 |
| G1 `test_release_mode_sends_what_it_sent_before` (guard) | for a string `deploy_workflow` the fake's full request log of the publish equals a list pinned from today's code |
| G2 `test_time_budget_is_unchanged` (guard) | `DEPLOY_TIMEOUT_S == 2695` and `WORST_CASE_S == 3000` |
| G3 `test_release_mode_rerun_is_refused_as_today` (guard) | attempt 2 in release mode: today's text, exit 2, no request |

**U7, `actions/release-flow/releaseflow/test_deploy_start.py` (new) and the command's cases in `actions/release-flow/releaseflow/test_flow_commands.py`**

| test | expected result |
|---|---|
| T38 `test_all_good_passes_and_counts` | exit 0 and `deploy-start: examined 2 service(s) in dispatch mode, 0 failure(s)` |
| T39 `test_release_trigger_at_the_tagged_commit_is_refused` | P1 for `on: release`, the list form and the mapping form; a `release` trigger that exists only on the base branch passes |
| T40 `test_workflow_run_is_read_on_the_base_branch` | P1 when the deploy file on the base branch has `workflow_run`; P7 when another file on the base branch has it and calls the deploy file; `workflow_run` that exists only at the tagged commit passes |
| T41 `test_missing_dispatch_inputs_on_base_are_refused` | P2 for: no `workflow_dispatch`; no inputs; `tag` without `commit`; `commit` without `tag`; a third input that is required. A third input that is optional passes |
| T42 `test_run_name_not_from_the_input_is_refused` | P3 for no `run-name` and for `run-name: Deploy`. A `run-name` that uses `inputs.tag` inside a condition, as a file that also builds on push needs, passes |
| T43 `test_existing_run_on_the_tag_ref_is_refused` | P4 with the run id and its event |
| T44 `test_unreadable_or_invalid_file_fails_closed` | P5 for HTTP 404 and for invalid YAML |
| T45 `test_workflow_not_wired_is_refused` | P6 for: no use of the action; the action without `inputs.commit`; a job that can sign in (job level; inherited from the workflow level; `write-all`) with no path to the source job; no call of the live check; one call only; two calls where the one with a service does not need the one without. A job that needs the source job only THROUGH another job passes |
| T46 `test_another_file_that_calls_the_deploy_workflow_is_refused` | P7 for a second file at the tagged commit with `on: release`, and with a push that names `tags`, each calling the deploy file by `uses:`; a file that calls it from `workflow_dispatch` only passes |
| T47 `test_base_branch_is_not_the_default_branch` | P8 |
| T48 `test_workflow_not_active` | P9 for `disabled_manually` |
| T49 `test_command_builds_no_writer_and_needs_only_the_read_token` | runs with the read token alone; with a write token set the fake still sees no write |
| T50 `test_release_mode_gets_a_warning_and_never_a_failure` | no service in dispatch mode: exit 0 and `examined 0 service(s) in dispatch mode`; the fake saw exactly one read per listed service, its deploy file at the tagged commit; a file without a release trigger prints Q2W; a read that fails prints "could not check"; the exit code stays 0 in all three |
| T51 `test_publish_on_a_second_attempt_routes_by_mode` | attempt 2: a dispatch-mode service reaches the finishing path; a release-mode service gets today's refusal |
| T69 `test_deploy_file_that_also_builds_on_push` | the deploy file on the base branch has `push` with `branches: [main]`; every job except the source job and the build job (a call of the shared deploy workflow with `build_only: true`) carries the `if` on the source job's `mode`: exit 0. P6 for: a call of the live check without the `if`; a build job that can sign in and has no path to the source job; a push trigger with no `branches`; a push trigger with `tags`. A file with no push trigger needs no `if` |
| T70 `test_side_job_that_would_run_on_a_push_is_refused` | in a file with a push trigger, a MIGRATION job that needs the source job, can sign in and has no `if`: P6, naming that job. The same for a job that cannot sign in, and for a second build job made of its own steps. With `if: needs.source.outputs.mode == 'release'` on it, alone or as one side of an `&&`: exit 0. With the condition as one side of an `\|\|`: P6 |

**U8 (one agent): `tests/run_release_source_tests.py` and `tests/run_release_live_check_tests.py` (new), the one count in `tests/run_stamp_tests.py`, with the new `Makefile` targets and their steps in `.github/workflows/ci.yml`** (in this unit, so the tests are seen red in CI before the code exists), against a fake API and a stubbed `gcloud`, in the style of `tests/run_check_release_gate_tests.py`

| test | expected result |
|---|---|
| T52 `source_happy_path` | exit 0; outputs `commit=<40 hex>` and `image_tag=sha-<first 12>`; and `mode=release`; also when the commit IS the head of the branch |
| T53 `source_input_shape` | on a `workflow_dispatch` run: S1 for tag `main`, `v1.2`, `1.2.3`, `v1.2.3 x`, a value with `$(...)`, an empty value; and for a commit of 39 characters or with an upper-case letter; the fake API saw no request |
| T54 `source_run_ref` | S2 for `refs/tags/v1.0.0`, `refs/heads/feature`, and `refs/tags/main` |
| T55 `source_tag_missing` | S3 on a 404 for the tag ref; any other API error fails with the status, never passes |
| T56 `source_tag_lightweight` | S4 when the ref's object is a commit |
| T57 `source_commit_not_on_branch` | S5 for compare status `ahead` and `diverged`; the compare is asked with the branch head's sha, read from `refs/heads/<branch>` |
| T58 `source_tag_is_another_commit` | S6 when the tag resolves to a commit other than the input, though that commit is on the branch |
| T59 `source_action_shape` | every `run:` has `shell: bash`; no `${{ inputs.` inside a `run:`; no third-party `uses:`; exactly the outputs `commit`, `image_tag` and `mode` |
| T60 `live_happy_path_and_shape` | the label is the commit and the one revision at 100 percent in `status.traffic` runs that digest: exit 0, for a plain image AND for an index whose `linux/amd64` child carries the label (the index itself has none). The workflow's one job is named `live-commit <commit>` with a service and `image-commit <commit>` without; the image input is a digest; every third-party action is pinned by sha; inputs reach the script through `env:`. A tagged target at 0 percent on an older revision, beside the one revision at 100 percent, still passes |
| T61 `live_another_digest_or_split_traffic` | L1 for a serving revision on another digest; for traffic split over two revisions; and for "the newest revision is ready and runs the right digest, all traffic is on an older one" |
| T62 `live_label_missing_or_another_commit` | L2 for both |
| T63 `live_read_errors_fail_closed` | L3 when the registry or the service cannot be read; nothing but reads was sent to the stub |
| T64 `build_writes_the_revision_label` | the build step of `deploy-cloud-run.yml` passes `org.opencontainers.image.revision` from the output of the step that reads the checked-out commit, not from `github.sha` |
| T66 `live_image_only_call` | with no service: the label is the commit: exit 0, and the stub saw no read of any service. No label, or another commit: L2. An index without a `linux/amd64` child, or an empty digest: L3 |
| T67 the pinned count in `tests/run_stamp_tests.py:225` goes from 50 to 51 (one more than the count found after the rebase), with its comment | red until `release-live-check.yml` exists and is stamped |
| T68 `source_push_run_is_build_mode` | event `push`, ref `refs/heads/main`, no inputs: exit 0; outputs `commit` = the pushed commit, `image_tag=sha-<first 12>` and `mode=build`; the fake API saw no request. A `push` on `refs/tags/v1.0.0` or on another branch: S2. Event `release`, `schedule`, `workflow_run` or `pull_request`: S7 |

70 red tests (T1 to T70; T65 to T67 came with the last look, T68 and T69 with the doc review of
revision 5, T70 with that of revision 6, and each sits with its unit), 3 guards (G1 to G3). Recounted
for revision 7: one test was added, a side job that would run on a push (T70 in U7); T69 changed; the
units were still 14. The owner then chose "stop" in Q7, so 2 more units (U15, U16) and 3 more tests
(T71 to T73) are in scope, listed after the build table: 16 units, 73 red tests, 3 guards.

### Wave 3 and 4: the build

| unit | wave | files owned | depends on | makes green |
|---|---|---|---|---|
| U9 | 3a | `actions/release-flow/releaseflow/gh.py` | U5 | T1 to T6 |
| U10 | 3a | `actions/release-flow/releaseflow/config.py`, `actions/release-flow/releaseflow/ci.py` (public name for the loader only), `actions/release-flow/releaseflow/deploystart.py` (new), `actions/release-flow/releaseflow/release_flow.py` (the `deploy-start` command and its help text) | U5, U7 | T7 to T10, T38 to T50, T69, T70 |
| U11 | 3a | `actions/release-source/action.yml`, `actions/release-source/resolve.sh` (new) | U8 | T52 to T59, T68 |
| U12 | 3a | `.github/workflows/release-live-check.yml` (new, stamped like every shared workflow), `.github/workflows/deploy-cloud-run.yml` (the label on the build, nothing else) | U8 | T60 to T64, T66, T67 |
| U13 | 3b, after U9 and U10 | `actions/release-flow/releaseflow/publish.py`, and `actions/release-flow/releaseflow/release_flow.py` after U10 has finished with it (the routing of a second attempt, the client built with its target) | U6, U7 | T12 to T37, T51, T65, G1 to G3 |
| U14 | 4 | `.github/workflows/release-plan.yml` (the step), `.github/workflows/release-publish.yml` (comments only: the header at lines 18-20 and the six "retry: ONLY rerun-failed-jobs" comments now name the dispatch), `catalog.json` (regenerated) | U10, U12, U13, U16 | T11, and the whole suite |

Agents: `builder` for every unit; the `critic` reviews the diff of U9, U12, U13, U14 and U16 (the write
surface and the new sign-in) before the release. The version stamp and the tree hash of
`actions/release-flow` are written by the release process, not by a unit.

### Q7 answered "stop": two more units and three tests

What a stop needs in `.github/workflows/deploy-cloud-run.yml`, read at v8.6.0 and not built: one
input next to `reuse_existing_image` (`:245-251`); one line among the input checks, "needs
reuse_existing_image" (beside `:343-365`, in the first step, before any sign-in); and in the step
"Read existing tags" one branch after the two reads (`:595-601`): the image tag is absent and the
switch is on, so stop before anything is built or written. Nothing else changes: the build steps
already run only when that step reports "not reused" (`:639`, `:644`, `:669`), and a stopped step
ends the job. The list of this workflow's newer inputs and their defaults is pinned by a test
(`tests/run_deploy_split_tests.py:55`, `:322`).

| unit | wave | files owned | content |
|---|---|---|---|
| U15 | 2b | `tests/run_deploy_split_tests.py` | T71 to T73, red |
| U16 | 3b, after U12, which owns the same workflow file in 3a | `.github/workflows/deploy-cloud-run.yml`: the input `require_existing_image` (boolean, default false), its check, the stop | makes T71 to T73 green. The input's row and example line in `docs/deploy-cloud-run.md` are U2's; `catalog.json` is U14's |

| test | expected result |
|---|---|
| T71 `require_existing_image_stops_when_the_image_is_missing` | with `build_only`, `reuse_existing_image` and the switch: `image_tag` absent, with `release_tag` absent or not given: exit 1 with the text below; the stub registry saw reads only; the step sets no `reuse` output |
| T72 `require_existing_image_changes_nothing_else` | the switch on and `image_tag` present: reuse and release tag exactly as today. The switch off, the default: a missing image is built, as today. The pinned input list holds the new input with default false. A read that fails for another reason than "not found" stops with today's text |
| T73 `require_existing_image_needs_reuse_existing_image` | the switch without `reuse_existing_image`: refused among the input checks with "require_existing_image needs reuse_existing_image: true", before any sign-in |

The text of the stop: `image_tag <tag> is not in the registry and require_existing_image is set. Nothing
was built and nothing was written. If a push run of
this commit exists and is less than 30 days old, re-run it. Otherwise put a new commit on <branch>,
for example a revert, let it build there, and release that.` A caller whose file builds on push passes
`require_existing_image: ${{ needs.source.outputs.mode == 'release' }}`: a push run builds, a release
run never does.

## 8. Rollout, and the way back

0. **Two probes, chosen by the coordinating session; they start with the owner's go-ahead, on a branch that is NOT `main`** (the branch of this work,
   at a moment it has no CI run in progress). The CI's concurrency group is per ref and cancels the
   run in progress on the same ref (VERIFIED `.github/workflows/ci.yml:31-33`), so nothing here can
   cancel a CI run of `main`.
   a. **The run id.** One dispatch of this repo's CI workflow on that branch; it takes no input
      (VERIFIED `.github/workflows/ci.yml:21-22`). Expected: HTTP 200 and a `workflow_run_id`. Full, then
      short (run inside the repo):
      `gh api -X POST -H 'X-GitHub-Api-Version: 2022-11-28' repos/Just-Git-Dev/reusable-workflows/actions/workflows/ci.yml/dispatches -f ref=<work branch> -F return_run_details=true`
      `gh api -X POST repos/{owner}/{repo}/actions/workflows/ci.yml/dispatches -f ref=<work branch> -F return_run_details=true`
      A 204 stops the plan: section 3.4 has no basis. Limit: a person's token; the first call with an
      App installation token is the pilot's.
   b. **The re-run and the job name.** A throwaway workflow on that branch, started by a push to it (a
      new file cannot be started by hand before it is on the default branch) and removed before the
      merge: job 1 uploads a file; job 2 fails; job 3 sleeps past its own `timeout-minutes: 1`, which GitHub is expected to report as `cancelled` (the job's conclusion is read first; if it says anything else, the run is cancelled by hand while job 3 sleeps, after job 2 has failed); job 4 calls a small called
      workflow whose job is named from an input. Then "Re-run failed jobs". Expected: jobs 2 and 3
      run again, job 2 can download the file on attempt 2, and the jobs list of the run names job 4's
      inner job "<caller> / <name with the input>". The jobs list is then read once more, on
      attempt 2: does it still hold job 1, green in attempt 1 and not run again? Each expectation
      that fails comes back to this plan before the build: the first two carry section 3.6, the
      third carries step H, and the fourth decides whether step H reads with `filter=all`.
1. **Rebase onto v8.6.0, then release here.** It starts with the owner's go-ahead (section 9). Waves 1 to 4, critic, merge, the owner says "release".
2. **The pilot (settled by the owner on 2026-12-23 with the answer to N10): one service repo, the api
   service, of the consumer whose service repos asked for this order.** Done by that consumer's
   session.

   **What the pilot needs before it can start** (REPORTED items are checked by that session first):
   - this repo's release, and all four release-flow pins of its root repo on it, the config still in
     the string form; one rehearsal green (proves nothing regressed);
   - the image that `main` builds for a commit carries the revision label (a pin bump if this repo's
     workflow builds it, one flag otherwise). No public URL is needed. That change lands at or before
     commit X of step a: every tag that can be released in dispatch mode is at or after X (P1), so
     its image has the label. An image without it stops at the first call of the live check, before
     the deploy, and that version needs a successor;
   - its release gate, a workflow of its own (REPORTED), signs in today only to put the version label
     on the image (REPORTED). That moves into the deploy run: the `image` job of section 4.1, which is
     the shared deploy workflow with `build_only`, `reuse_existing_image`, `release_tag` and
     `github_environment`, before the deploy. It is NOT the promote workflow, which cannot run in the
     Environment (section 4.5). This repo's `main` build tags the image with the plain commit
     (REPORTED, saved answers), so the job passes the action's `commit` output as `image_tag`, not
     its `image_tag` output, and the same build inputs. That session confirms both first, because
     with another tag the job builds a second image instead of reusing the first. The gate's early
     "does the image exist" failure has no equivalent as the workflow is today: a missing image is
     built in the deploy run (question Q7). The gate then needs no sign-in, so Q5 does not hold this
     service back;
   - **its build on `main` is part of the move, in the same file.** The deploy file has three triggers
     today: a push to `main`, the release, and a start by hand with the inputs `target_tag` and
     `dry_run`. Its build job runs on every push with no path filter, calls the shared deploy
     workflow with `build_only: true` as the release account in no Environment, and tags the image
     with the full commit (all REPORTED, saved answers, the block of pilot facts). After the move:
     the push trigger stays; the release trigger goes (commit X); `target_tag` becomes `tag`, with
     `commit` beside it; `dry_run` may stay as an optional input, which release-publish never
     sends. The build job becomes the `image` job, in build mode on a push. EVERY other job carries
     the release condition, its public-access job included (section 4.1 item 10), and push runs
     get a concurrency group of their own (item 8);
   - **the pin of the shared deploy workflow moves from v8.0.1 to this plan's release, as a step of
     the move.** v8.0.1 has no `github_environment`, no `reuse_existing_image`, no `release_tag` and
     no `image_digest` output (VERIFIED: all four are added lines in `git diff v8.0.1 v8.6.0` of
     `.github/workflows/deploy-cloud-run.yml`). What else the bump brings to a caller, read in that
     diff and its four changes, nothing run: no input was removed or made required. Since v8.3.0 a
     fallback to a mirror is ON by default when Docker Hub refuses the Buildx setup
     (`docker_hub_fallback`, `:259-265`), and the config-manifest artifact is named after its
     target, which matters only to a caller that downloads it by the old name; a build-only job
     makes none. Since v8.4.2 the status text of the deployment record is cut to 140 characters.
     With `reuse_existing_image` a build-only run queues by image and tag, no longer by commit
     (`:288`). From this plan's release on, built images carry the revision label. The proof is the
     first push to `main` after the bump: green, and the image has the label. Its stage workflow
     calls the same shared workflow and can stay on its own pin;
   - **the root repo's `ci` list for this service names the deploy file** (section 4.1 item 6), so a
     commit that `main` never built is refused before the publish;
   - its deploy job is the shared deploy workflow with `image` = the digest that the `image` job
     reports and with `github_environment`, or a job of its own that names the Environment. Not the
     promote workflow (REPORTED: today it promotes);
   - its deploy today promotes the head of `main` when started from `main`, and has gates that test
     for `refs/tags/` (both REPORTED): both read the action's output and the inputs after the change;
   - **N10 step 2 is done for this repo before step d.** The side jobs of its deploy workflow that
     sign in (REPORTED: they name no Environment today) get a path to `source` AND name the
     Environment, as every other job that signs in does. The green release of step d is the evidence
     on which the account is narrowed (step 3), so it must have run with every sign-in inside the
     Environment (`plans/2026-12-22-service-accounts.md:1788-1792`, and row 4b at `:1228`: "every job
     that uses the account runs in the Environment ... and one green release per repo is reported.
     Only then the line is swapped");
   - the deploy workflow calls the live check twice, and its deploy job needs the first call
     (section 4.1 item 7); the release account can read the service and the image; the service sends
     all traffic to one revision;
   - **the live check has run once, read only, before the first release in dispatch mode:** a small
     workflow started by hand on `main` of the service repo calls it with the commit and the digest
     of what a service runs now, where that image has the label (the stage service after the next
     push to `main` if there is one, else production after one more release in the old form).
     Expected: green, and the log names the `linux/amd64` child, the revision from `status.traffic`
     and the digest. L3 comes back to this plan;
   - `base_branch` is the default branch; the deploy workflow is active; no other workflow file starts
     on the release, the tag or another workflow and calls it; the Environment's rule allows `main`
     AND `v*`;
   - the rollback to a version from before the move is tested once, with its job in the Environment
     (section 4.4).

   Then, each step safe to repeat:
   a. The service repo's deploy workflow on `main` takes the form of section 4 and drops the release
      trigger, in ONE commit, call it X. From here to step b a release of a tag at or after X in the
      string form would be published and never deployed; the plan stage prints warning Q2W for it.
   b. In the root repo, a PR of its own (not a release PR) writes the object form for that service. It
      merges after the last release that lists a tag before X and before the first that lists a tag
      at or after X.
   c. One rehearsal with a real manifest: "examined 1 service(s) in dispatch mode, 0 failure(s)".
   d. **The proof: one real release.** Read back from GitHub, not from the green tick: the slot
      reports `published+live`; the deploy run has event `workflow_dispatch`, branch `main`, title
      `Deploy <tag>`; its job `image-commit <sha>` ended before the deploy job started; its job `live-commit <sha>` is
      green and its log names the digest; that digest is
      the one the registry holds under the release tag; no run of the deploy workflow is on the tag ref;
      and in EVERY workflow file of the repo at that commit, no job that signs in as the release
      account is outside the Environment: the deploy file, the build on `main` if it sits in another
      file, the gate, and any other. The report lists the files that were read and the jobs that
      sign in. This is what the service-accounts plan asks for before step 3 ("every job that uses
      the account", row 4b at `plans/2026-12-22-service-accounts.md:1228`): a job in a file that was
      not read passes this release and is refused once the account is narrowed.
   e. Refusals shown live, none of which publishes anything or creates a tag: a hand start of the
      deploy workflow on `main` with an existing release tag and the commit of ANOTHER release gives
      S6 before any sign-in; a hand start with tag `main` gives S1. **P1 is not shown live.** After
      step d a manifest that lists a tag from before X stops earlier, in the Validate step ("not
      greater than the highest release" or "not the newest version tag"), which runs before the step
      this plan adds (VERIFIED `.github/workflows/release-plan.yml:460-466` before `:470`;
      `actions/release-flow/releaseflow/validate.py:100-102`, `:120-121`). Showing it before step d
      would need an unreleased tag from before X and would spend that version. P1 rests on T39 and
      T40. S5 (a tag on unmerged code) is proven in the action's tests,
      never by a version tag on unmerged code in a production repo: that tag would start the
      tag-triggered gate with the release account and then block the next release as "not the newest
      version tag" (VERIFIED `actions/release-flow/releaseflow/validate.py:118-120`).
3. **The rest.** That consumer's other service, whose gate signs in to pull and test the exact image
   that `main` built (REPORTED), waits for Q5 (b). Then the second consumer. Its preconditions, each
   read by its session first:
   - in both of its service repos the release gate is a job inside the deploy workflow, started by
     the tag push (REPORTED). It moves the gate into its own workflow file first; otherwise P4
     refuses every release, or the plan stage finds no gate check on the tagged commit;
   - its ROOT repo has an end-to-end workflow that pulls both services' images by version tag
     (REPORTED, saved answers). After the move the version tag is on the image only once the deploy
     run has started, which is after the Release is public; and with a gate that no longer signs
     in, no image of the commit exists before that run at all. So that session says when the root
     test runs. If it runs before the publish, the image is made earlier, by a build on push to
     `main` as the pilot's consumer has, and the test pulls it by the commit's tag;
   - one of its two services has no public health page that answers (REPORTED: a 404, and its
     session says to build no check on it). The release flow requires a `health_url` for an image
     service in either mode (VERIFIED `docs/release-flow.md:430`). That service gets a working,
     unauthenticated health URL before it is listed.

   Each repo does N10 step 2 before its first release in dispatch mode, as the pilot does. Steps 3
   and 4 of N10 belong to the service-accounts plan and follow one green release per repo made that
   way. Where a gate signs in, step 3 or step 4 also waits for the answer to Q5; section 9 says
   which of the two.
4. **The way back, per service.** (1) If `v*` has left the Environment's rule, put it back. (2) The
   service repo restores the release trigger on `main`, commit Y. (3) The root repo writes the string
   form again before the next release that lists a tag at or after Y. Tags between X and Y can only be
   released in dispatch mode (P1 refuses them otherwise, at plan, with nothing published).
5. **The way back for this repo.** Release mode is untouched (G1, G3), so a fault in dispatch mode is
   fixed by a patch release. Going back to an OLDER pin while a service is in the object form is
   refused by the old version itself before anything is published (section 3.1): the operator is told
   to put the string form back first.

## 9. What the owner is told, and what he is asked

**ANSWERED by the owner, 2026-12-23: the build is approved ("go ahead"), and Q7 is answered B, stop.**
So the build is 16 units and 73 tests: U15, U16 and T71 to T73 are in scope, and every place that says
"only if the owner chooses stop" now applies. Q5 and Q6 stay open and are not needed for the pilot.
Releasing this repo afterwards still needs the owner's separate word.

The go-ahead covers:
the 16 units and 73 tests of section 7; the two trials of section 8 step 0, which start one CI run and
one throwaway workflow on a side branch of this repo; a new kind of write for the release token,
which starts a deploy workflow in a service repo under the "Actions: write" permission it already
asks for (section 3.8); and one new shared workflow that signs in to the cloud, read only, as the
service's own release account inside its Environment (the live check). No new account and no new
permission. One question is best answered together with the go-ahead, Q7: the answer "stop" adds
2 units and 3 tests. Without an answer the build goes ahead without them, and they can follow as a
release of their own. Q5 and Q6 are for later. Releasing this repo afterwards is a second, separate
"release" from the owner (section 8 step 1).

**Words used in this section.**

- **N10** is the owner's decision of 2026-12-23 in the service-accounts plan
  (`plans/2026-12-22-service-accounts.md:1774-1792`): a production Environment allows `main` only. For
  each service repo it is four steps, in this order:
  1. The deploy workflow runs from `main` and takes the tag as an input.
  2. Every job that signs in as the release account names the Environment, side jobs included.
  3. The account is narrowed: it accepts sign-ins from that Environment only, no longer from the
     whole repo. This follows one green release per repo made by the new path.
  4. Only then `v*` leaves the Environment's rule.
- **The release gate** is a service repo's own test workflow, started by the tag push. The release
  flow refuses a service whose tagged commit has no green gate (section 2, fact 13).
- **The live check** is a new shared workflow of this repo that a service's deploy run calls twice.
  It signs in, sends reads only, and proves that the image was built from the release's commit and
  that the running revision serves that image (section 3.4).
- **The coordinating session** is the devops session that runs this work and reports to the owner.
- **The pilot's consumer** and **the second consumer** are the two projects that release by tag. No
  letter of the service-accounts plan is used for them: see "Naming" at the top.
- **The saved answers** are what the two projects' sessions reported on 2026-12-23, in two rounds,
  kept in a private file of the coordinating session. Nothing in them was checked by us.

**Told, not asked** (design choices of this plan and of the coordinating session):

1. A project says "this service has moved" in the config file, in the object form (section 3.1).
2. The start of the deploy carries two inputs, the tag and the commit. N10 says "the tag as an input".
3. A release in the old form whose service repo has already dropped its release trigger gets a
   warning at plan stage, not a refusal (section 3.5).
4. A site, a download, and an image service that runs on GKE cannot move with this release
   (section 3.1). If one of them deploys through a production Environment, it cannot follow N10 until
   that is built.
5. A release that was published but whose deploy did not start can be finished by re-running the
   failed jobs for 7 days, or by hand at any time. Later services of that release need a new release
   PR, and until then the release run stays red although the finished service is live (section 3.6).
6. The shared promote and rollback workflows cannot run in a GitHub Environment. A moved repo
   therefore cannot use them for a job that signs in as the release account. The plan uses the
   shared deploy workflow for the version label and for the rollback instead; it can do both today
   (section 4.5). Adding the Environment to the other two is a small change of its own, on the TODO
   list.

Settled before: the pilot (section 8, step 2). The two trials of step 0 were chosen by the
coordinating session; they start with the go-ahead.

**Q5. Once the release account is narrowed, what may a release gate sign in with?**
**Q5 is not needed for the go-ahead and not for the pilot.** It is needed before the release account
of one other repo is narrowed, as said next.

**When the answer is needed, per repo.** A gate job OUTSIDE the Environment can no longer sign in from
N10 step 3: the account then accepts the Environment only. A gate job INSIDE the Environment keeps
working on a tag until step 4, because `v*` stays in the rule until then
(`plans/2026-12-22-service-accounts.md:1788-1792`). In the pilot's consumer no gate job names an
Environment (REPORTED, saved answers). So for its other service, the one of part (b), the answer is
needed before that repo's N10 step 3. For the second consumer the saved answers do not say whether
its gate jobs name an Environment; its session reads that, and part (a) is needed before its step 3
at the earliest and its step 4 at the latest.

The facts, REPORTED on 2026-12-23 by both consumers from their files on `main` (saved answers, second
round); checked by nobody here:

| | what the gate, started by the tag push, signs in for |
|---|---|
| the pilot's consumer, pilot service | one job, only to put the version label on the image. The gate takes about 3 minutes |
| the pilot's consumer, other service | one job PULLS the exact image that `main` built and saves it as a file; the test job runs on that file and has no sign-in. Another job puts the version label on the tested image. The gate takes about 17 minutes: the pull 25 seconds, the suite on that image 15 min 49 s, unit tests 9 min 49 s, the label 28 seconds. A private repo, so billed minutes |
| the second consumer, first service | reads whether the version image exists and, if not, builds and pushes it. No tests in that job; the tests are other jobs with no sign-in. Outside the gate two more jobs of the deploy file sign in: a database backup before the migrations, and the deploy |
| the second consumer, second service | tests first, with no sign-in; then build, a check of the image, push. Besides the gate only the deploy signs in. A run by hand only reads whether the image exists |

Two more facts from the same answers: the second consumer's ROOT repo has an end-to-end workflow that
pulls both services' images by version tag, and its organisation's Actions budget is at its limit, so
added minutes matter there.

**The base, for every repo: the gate on the tag push builds and tests with NO cloud sign-in; a run on
`main` does everything that touches the registry** (the read whether the image exists, the push, the
version label), in a job before the deploy (section 4.1 item 6). N10 step 1 already asks for the
image to be made on that run. This needs no answer. One consequence is new: the version tag is on
the image only after the Release is public, so a test OUTSIDE the deploy run that pulls by version
tag, such as that root workflow, has to pull by the commit's tag or run after the deploy
(section 8 step 3). Two things are left to choose:

*(a) How does the image get from the gate to the run on `main`?* (two of the four repos: only the
second consumer's gates build an image. The pilot consumer's images are built on `main`; its pilot
service needs the version label only, and its other service is part (b).)
- A1. The run on `main` builds it again: 2 minutes and 2 min 32 s per release for the two services
  (REPORTED; the first figure is from an older layout of that repo), in an organisation whose
  Actions budget is at its limit. What ships is a second build of the same commit, not the bytes
  that were tested.
- A2. The gate hands its image over as a workflow artifact and the run on `main` pushes exactly that.
  Ships what was tested. The run on `main` must find the gate's run for the tagged commit and
  download from it; this repo has a piece that proves two jobs handled the same image
  (VERIFIED `actions/image-identity/action.yml:1-8`), but nothing that fetches across runs yet.
- Recommendation: **A2** where it is built, **A1 until then**. "Tested is what ships" is the stronger
  rule, and the second consumer pointed out that a rebuild is another image than the one checked.
  A1 is safe to start with because the live check and the label still prove which commit runs; its
  price is those 2 to 3 minutes per release.
- **What the owner decides:** A2 as the target and A1 until then, yes or no.

*(b) The one service whose gate must pull the image that `main` built* (the pilot consumer's other
service).

**This choice touches an earlier answer of the owner.** Answer 5 of the service-accounts plan says: no
account signs in from every branch, read-only ones included; a dry run that needs a cloud identity
runs on `main` (`plans/2026-12-22-service-accounts.md:1755`). A sign-in from tag pushes is as open as
one from every branch: every writer who can push a tag gets in, from any commit (`:674-678`,
`:1736-1738`).

What the choice is about is small: ONE job of 25 seconds. Only the pull needs the sign-in; the suite
runs on the saved file.

- B1. A read-only registry account for the pull job, allowed from tag pushes. No minutes, one
  account, no change to the gate. **An exception to answer 5, granted by name or not at all.** N10's
  own rule does not cover it (the account can neither deploy, nor push, nor read a production
  secret), but answer 5 does. What a writer of that repo gains: pulling the project's images from
  any commit by pushing a tag.
- B2. Run that suite on `main` before the tag, in an Environment that allows `main` only. This follows
  from answer 5. The release flow can already require it: a service's `ci` entry makes the green
  push run of a named workflow at the released commit a condition of the plan stage (VERIFIED as
  this repo's page, `docs/release-flow.md:428`). **Its real cost:** the pull and the suite, about 16
  to 17 billed minutes, move from once per release to EVERY push to `main` that starts them, in a
  private repo. And a release has to wait for that run: the plan stage takes the newest push run at
  the released commit and fails while it is "not finished yet" (VERIFIED
  `actions/release-flow/releaseflow/ci.py:119`, `:127-128`). It adds no sign-in that is not there
  already: the build on `main` signs in on every push today.
- B3. The gate runs on `main`, inside the Environment, once per release, and tests the exact image.
  No exception to answer 5, no second build, no cost per push. It does not work today: the shared
  gate check asks for check runs on the TAGGED commit, made by GitHub Actions (VERIFIED
  `actions/check-release-gate/check.sh:127-137`), and a run started on `main` reports on the head of
  `main`. So two things are new: something that starts the gate on `main` for a tag, and a way to
  record its result on the tagged commit that the check accepts. New work in this repo and in the
  release procedure, a plan of its own.
- B4. The build on `main` hands its image over, and the gate needs no cloud sign-in. One more job in
  the run that builds on `main` saves the pushed image as a workflow artifact; the gate on the tag
  push downloads it with GitHub's own token and tests it. To really test what ships, it needs two
  parts that revision 6 left out. (1) The gate takes the file only from a run of the named deploy
  file with event `push`, branch `main`, that commit, and success. (2) The registry digest is
  recorded with the file and handed on, and the run on `main` refuses to put the version label on
  any other digest. Without (2) this is WEAKER than today, where the label goes onto the tested
  digest: a build that is run again can move the commit's tag, and the live check still passes.
  What exists: `image-identity` records and verifies an image file between two jobs of ONE run and
  writes the registry digest down, but its verify step does not compare it (VERIFIED the output,
  `docs/image-identity.md:106`; the verify steps as the doc review read them); GitHub can download
  an artifact of another run (DOC). What does not exist: the two parts, and the step that saves
  the image (the shared deploy workflow uploads only its config manifest, VERIFIED
  `.github/workflows/deploy-cloud-run.yml:1082-1088`).
  **Its cost is per PUSH:** one more job on every push to `main`, which a private repo pays as at
  least one whole minute (GitHub's billing rule as generally known, not fetched), plus the
  artifact's storage per push. B5 costs 3 to 4 minutes per RELEASE. So with more than about 4
  pushes per release B4 is the dearer one; how many pushes that repo has per release is not known
  here.
  **A late tag:** the artifact lives only as long as the repo keeps artifacts, and a short time is
  what keeps the storage cheap. A tag pushed later, or on a commit that was not the head of its
  push, finds no file: the gate fails and the release is refused at the plan stage (`no
  release-gate run` or a failed one, `docs/check-release-gate.md:96-102`). Running the build again
  helps for 30 days; after that the commit cannot be released, though its image may still be in
  the registry. The way on is a new commit on `main`, or B5 as the gate's fallback.
- B5. The gate builds the image itself, with no sign-in, and tests that build. An estimated 3 to 4
  minutes more per release (REPORTED as an estimate). No exception and no new work here. But it
  tests another build than the one that ships, which this gate was written to avoid; whether two
  builds of one commit give the same digest was not checked (REPORTED).

**Weighed again, on cost.** Minutes: B1 none; B3 none beyond today; B5 an estimated 3 to 4 per
release; B4 one or more for EVERY push in between, plus storage; B2 about 16 for every push, plus a
wait before each release. New work: B1 and B5 none; B4 two parts and a saving step; B3 the most, here
and in the release procedure. Against answer 5: only B1. What is tested: B1, B2, B3 and (with its two
parts) B4 test the image that ships; B5 tests a second build of the same commit. Revision 6
recommended B4 on the claim that it "costs seconds"; that claim did not hold.

- Recommendation: **B5.** It is the cheapest option that needs neither an exception nor new work:
  3 to 4 minutes per release, and that repo's N10 step 3 waits for nothing. Its weakness is plain:
  the gate tests a rebuild, not the bytes that ship; the live check and the label still prove which
  commit runs. If the owner wants the exact image tested, the lasting answer is **B3**, as a plan of
  its own: it costs nothing per push or per release, where B4 costs on every push and needs new
  parts as well. B1 gives the exact image at once, but only as a named exception to answer 5.
- **What the owner decides:** B5, yes or no. If no: B3 as a plan of its own, and for the time until
  it exists B1 (a named exception) or B5.

**Q6. Should a production service report the commit it runs at its health URL?**
Today none does (REPORTED, saved answers). The release then rests on the live check, which is code of
this repo but called by the service repo's workflow. A commit in the health response is the only proof
that does not pass through that workflow, and release-publish can read it once this is built (the
optional `commit.path` of section 3.1).
Example: the health answer becomes `{"status": "UP", "commit": "3f2a..."}`.
- A. No. The deploy run's check is the proof.
- B. Yes, as a small feature per service, added when each service is next touched. It makes the commit
  hash of what runs in production public.
Recommendation: **B, later; not for the pilot.** Nothing waits for it.

**Q7. When the image of an OLD release is no longer in the registry, does the deploy run build it again, or stop?**
Best answered with the go-ahead: "stop" adds units U15 and U16 and tests T71 to T73 (section 7).

This question is about old versions. For a NEW release the plan has an earlier answer that needs no
switch: the service's `ci` list names the deploy file, so a commit that `main` never built is refused
at the plan stage, before anything is published (section 4.1 item 6).

Example. v1.2.0 was released in March. The registry clean-up keeps the images of the newest 5
releases by default (VERIFIED `docs/cleanup-gar-images.md:30`, `:265`) and has since removed the image
of v1.2.0, with both of its tags. During an incident someone starts the deploy on `main` with the tag
v1.2.0, with the forward-only guard off, as any rollback needs. As the shared workflow is today, it
finds neither tag, builds the March commit again on today's base images, puts the tag v1.2.0 on the
new image, and the live check passes, because that image IS of the right commit (VERIFIED
`.github/workflows/deploy-cloud-run.yml:617-622`). Production then runs "v1.2.0" from a build nobody
tested. The second consumer has the rule "a run by hand redeploys an existing image and never
builds one" (REPORTED, saved answers); this breaks it.

- A. Build it again. This is what the workflow does today; no work. The pages state the limit: a
  version older than the clean-up's window is rebuilt, not restored.
- B. Stop. The deploy workflow gets one optional switch, off by default, so this release stays a
  minor and nobody else is affected. With it the image job stops when the commit's image is
  missing: nothing is built, nothing is written. A project whose images are built on push to
  `main` sets it for every release run, so only a push run ever builds.
  **The way out is slower than A, and only one always works:** a new commit on `main`, in an
  incident a revert, which the push run builds, and a new version of THAT commit. This is this
  repo's stated rule for a lasting rollback (VERIFIED `docs/rollback-service.md:10-11`,
  `docs/release-process.md:156-159`), and the code supports it: a push run is in build mode, where
  the switch is off and a missing image is built (section 7; `deploy-cloud-run.yml:617-628`). A new
  version of the SAME old commit does NOT work: it has the same image tag, which is still missing.
  Running the old push run again works only while that run exists and is under 30 days old (DOC,
  GitHub's re-run page), so not for a version from March. So with "stop", going back further than
  the kept releases takes a revert and a release, not minutes. The newest 5 releases, the usual
  targets of a rollback, are not affected, and a project that wants a longer way back raises the
  clean-up's count (`keep_semver_count`, `docs/cleanup-gar-images.md:265`).
  Limit: a project whose RELEASE run itself builds the image (the second consumer under A1) cannot
  set the switch for that run. It can set it for a start by hand, through an optional input that
  release-publish never sends and a person must remember. For that project the rule "a run by hand
  never builds" stays a habit, not a control.
- Recommendation: **B, stop**, weighed again with the true way out. "Stop" costs speed in one rare
  case, a rollback further back than the kept releases. It prevents an old version name on a new,
  untested build in the middle of an incident, which nobody would notice. The cost here is 2 units
  and 3 tests, and the default changes nothing.

## 10. Not verified

- That GitHub returns the run id live (section 3.3), and for an App installation token. DOC only;
  probe 0a covers a person's token.
- That a main-only Environment refuses a run on a tag ref. From N10 and GitHub's model.
- That a run just created can answer 404 for a moment; whether a queued run already shows its final
  title; that a run created a minute earlier is always in the list. INFERRED.
- That `rerun-failed-jobs` keeps the inputs of a dispatched run. Half stated on the page.
- That the App's installation holds "Actions: read and write"; that the release account can read the
  service and the image for the live check. INFERRED.
- Google, live: the reads of the live check are named from this repo's files and notes (section 3.4)
  and were not run; how a service shows its traffic while a rollout moves; that the deploy command
  returns only when the new revision serves (INFERRED by the critic from gcloud's usual behaviour).
  The pilot's read-only trial is the first real run.
- That every call into an Environment with reviewers asks for its own approval. GitHub's model.
- Everything marked REPORTED: what the consumers' workflows and gates do, that no service reports its
  commit, the 2 to 3 minutes of a second build, the minutes of the gates and builds, the tag the pilot's build uses, and where its
  build on `main` sits. Both rounds are saved; none was checked by us.
- H9's own text; that `workflow_run` runs are on the default branch beyond the events page's table.
- The critic's runs (the loaders of 51 releases; v8.5.0 against v8.6.0) were not repeated by me.
- Ten of the eleven "main only" guards of section 5 were not read.
- Section 4.5 was read in the code and not run: the reuse of an image with a release tag from a run on
  `main`, the build when the image is missing, and a dry-run rollback inside an Environment. That a
  job which calls a shared workflow cannot name an Environment itself is this repo's note
  (`DECISIONS.md:328`), not tried.
- How Google lists a tagged traffic target that carries no traffic (section 3.4, read 2).
- That "Re-run failed jobs" also runs the later slots (section 3.6): from the doc review; the page
  was not fetched again. That a job past its `timeout-minutes` is reported as `cancelled` (probe 0b
  reads it).
- For a deploy file that also builds on push: the build mode of `release-source`, the `if` on the
  release-only jobs and the push runs' own concurrency group are design, not run.
- Q5, the costs: that GitHub bills a private repo per job, rounded up to a whole minute, and bills
  artifact storage above an allowance, is general knowledge and was not fetched; how many pushes
  per release that repo has is not known. That `image-identity`'s verify step does not compare the
  registry digest is the doc review's reading; I read the output's description only.
- The bump from v8.0.1 (section 8) was read as the diff of ONE workflow file between two tags; the
  pilot's other calls of shared workflows were not looked at.
- The walk to an earlier green run under a path filter (`ci.py:149` on) is the doc review's reading.
- That a job skipped by its `if` skips the jobs that need it and leaves the run green; that a
  conditional `run-name` and a group that differs per event behave as the example assumes. Not run.
- Q5 option B4: that GitHub can download an artifact of another run is DOC (the README of
  `actions/download-artifact`, fetched 2026-12-23). How long that repo keeps artifacts and how big
  the image is were not read, and carrying `image-identity`'s two values across runs is not built.
- That two builds of one commit give the same digest (Q5, A1 and B5): REPORTED as not checked.
- What each consumer's registry clean-up is set to; 5 releases is the shared workflow's default.
- Which letter of the service-accounts plan each of the two consumers is.
- The code of `check-release-gate` for Q5, option B3: only its page was read.
- No test suite was run and nothing was built.

## 11. The nine things this plan had to hold

- [x] 1. Decision summary on one screen: section 1.
- [x] 2. Today, with evidence: section 2.
- [x] 3. Design: opt-in 3.1, call 3.3, run identity and commit 3.4, second deploy 3.5, re-runs 3.6,
      states and partial failure 3.7, permissions 3.8, refusals 3.9.
- [x] 4. The caller's workflow, shared action or snippet, the limits of the check, rollback: section 4.
- [x] 5. Other workflows that assume a tag ref: section 5.
- [x] 6. Semver class: section 6.
- [x] 7. Units by file, documents, red tests with expected results, build, a negative control per
      refusal: sections 7 and 3.9.
- [x] 8. Rollout and the way back: section 8.
- [x] 9. Open questions: section 9.

## 12. The critic's findings (REVISE: 3 HIGH, 7 MED, 6 LOW), each checked in the code first

The first table keeps the test numbers and ids of revision 2 (see the note under it). Section 7, the
later tables and the doc-review table at the end are current.

| finding | verdict | checked at | where it is fixed |
|---|---|---|---|
| H1 published, no deploy started, and the text says the opposite | confirmed | `actions/release-flow/releaseflow/publish.py:243-255`, `actions/release-flow/releaseflow/release_flow.py:593` | new status and texts N1 to N4 (3.7, 3.9); tolerant reads after the PATCH (3.2 step E); finishing by re-running the failed jobs (3.6); tests T33 to T45, T59 |
| H2 "live" no longer proves the commit | confirmed | `actions/release-flow/releaseflow/publish.py:142`, `:194-205` | second input `commit` and S6; P6; the verdict reads the commit from the running service, D6 (3.4); tests T30 to T32, T52, T66. Goes further than the proposed fix: the proposed parts still trusted the workflow |
| H3 a gate inside the deploy workflow cannot release in dispatch mode | confirmed for the code (`.github/workflows/release-plan.yml:598`, `:625`); where each consumer's gate lives is REPORTED | | precondition 4.1 item 2; rollout step 3; Q5 rewritten. The gate's sign-in after N10 step 3 is left to the owner (Q5), not decided here |
| M1 the pin trap fails open | confirmed | `actions/release-flow/releaseflow/config.py:104-108`, `.github/workflows/release-publish.yml:268` to `:853` | the object form of `deploy_workflow` (3.1); way back 8.5 |
| M2 "refused three times" is one check of one file | confirmed | plan revision 1, section 3.5 | P1 also refuses `workflow_run`; P7 reads every workflow file at the tagged commit; layer 3 widened; the table in 3.5 has a "does not catch" column; tests T27, T47, T53 |
| M3 our own image rule can refuse the rollback and the first release | confirmed | `.github/workflows/deploy-cloud-run.yml:590-603`; `docs/rollback-service.md:3-5` | 4.1 item 6, section 4.4, pilot preconditions; the "VERIFIED" on the rollback row is narrowed to what was read (3.6) |
| M4 the action's tests are never seen red | confirmed | `Makefile:253-260`, `.github/workflows/ci.yml:377-390` | the Makefile target and the CI step moved into U9 |
| M5 step 2f puts a version tag on unmerged code | confirmed | `actions/release-flow/releaseflow/validate.py:118-120` | step 2e uses only refusals that need no new tag |
| M6 the concurrency note was half the rule | confirmed | `DECISIONS.md:329`, `actions/release-flow/releaseflow/publish.py:36` | 4.1 item 8; U2 |
| M7 conditions that make the dispatch fail are checked after the publish | confirmed | `actions/release-flow/releaseflow/publish.py:262-263`, `actions/release-flow/releaseflow/config.py:122-125` | P8, P9, C2; the client's dry check before the PATCH; `Refused` becomes a status; tests T11, T25, T26, T39, T54, T55 |
| L1 the fourth call is bound in shape only | confirmed | | the client is built for one repo, file and branch, W3, T5 |
| L2 wrong refusal text expected for path variants | confirmed | `actions/release-flow/releaseflow/gh.py:143` | T3 and T4 split |
| L3 tests red for the wrong reason until the fake lands | confirmed | | wave 2a, unit U4 |
| L4 the probe can cancel a CI run on main | confirmed (`.github/workflows/ci.yml:31-33`); the token half is partly: it cannot be fixed without a consumer's App, and is stated as a limit | | step 0 dispatches on the work branch |
| L5 an unreadable second-run check fails a healthy release | confirmed | | D5 is a warning on a live result; D4 stays a failure; T28 |
| L6 4.2 did not say what a writer can still do | confirmed | `DECISIONS.md:331` | 4.2, second point |
| question: a tag named like the branch | taken | | the action reads `refs/heads/<branch>` first (4.3, T65); a dispatch that landed on such a tag is refused by S2 (T62) and by the Environment |

The last column of this first table is the record of revision 2: its test numbers and some of its
fixes (the commit URL as the main proof, layer 3, the dry check, C2, C3) were renumbered, cut or
replaced in revision 3. Section 7 and the second table below are current.

No finding was refused. Two were taken further than proposed (H1: the re-run; H2: the proof from the
service), on the coordinator's instruction. One proposed fix was not taken as written: for H1 the
critic proposed wording only; a text alone leaves a public Release that nothing can finish.

### Second look (4 MED, 6 LOW, no HIGH) and the facts of the same day

| finding | verdict | checked at | where it is fixed |
|---|---|---|---|
| N-1 the way out is unproven and ends after 7 days | confirmed | `.github/workflows/release-plan.yml:344-351`; the re-run page (outputs are kept: DOC) | N1 and D2 name the start by hand; the 7 days are stated (3.6, 3.9); probe 0b |
| N-2 a finishing re-run can put an older version live | confirmed | `.github/workflows/release-plan.yml:277` | step A3, refusal RR2, T37 |
| N-3 the commit check and an old revision that still answers | confirmed | `actions/release-flow/releaseflow/publish.py:194-205` | 3.4, the optional URL proof: UP and the commit in the same response, six tries, T25. The main proof no longer uses a URL |
| N-4 `workflow_run` was read in the wrong copy | confirmed | the events page | 3.5: each trigger is read in the copy GitHub uses; T39, T40, T46 |
| L-1 "nothing written" | confirmed | | "nothing published", and the one mix that spends versions (3.1, 8.5) |
| L-2 P6 and indirect needs, `write-all` | confirmed | the plan's own example | P6 text, T45 |
| L-3 A4b against A4c; "R1" used twice | confirmed | | the rows are rewritten; steps are A1 to A4, refusals RR1 and RR2 |
| L-4 the reads of layer 3 could pass the deadline | moot | | layer 3 is cut |
| L-5 the owner should know that a download cannot move | confirmed | | section 9, told item 4, now for sites too |
| L-6 v8.6.0 is out | confirmed: both tags exist here; the critic's comparison was not repeated | | header; rollout step 1 |
| fact: no service reports its commit (both consumers) | taken | REPORTED | the proof is the deploy run's own live check, required by release-publish in exactly that run (3.4, D6, T24, T60 to T64); the URL is an option and question Q6 |
| fact: what each gate signs in for (both consumers) | taken | REPORTED | 4.1 items 5 and 6; pilot preconditions; Q5 rewritten with options that fit all four repos |

**Cuts.** Taken, all the critic named: the look after the deploy (D4, D5, two tests); sites in
dispatch mode (with the commit URL for them); the second spelling `"start": "release"`; the dry check
before the PATCH; the workflow-state check at publish time and on a re-run; the version-shaped branch
rule; the tag-ref check on a re-run; the "failures are collected" test; N3 and N4 as one text; three
test files under one agent. **Kept:** the finishing re-run and a proof of the commit, because each
closes a HIGH; the proof changed shape with today's facts and costs one new workflow, one unit and
five tests. Kept as well: the `start` key with its one value, so that a later mode does not need a new
shape that old pins would again have to refuse.

No finding of the second look was refused.

### Last look (no HIGH, 3 MED, 5 LOW, one wrong number) on revision 3

| finding | verdict | checked at | where it is fixed |
|---|---|---|---|
| R-1 the image is checked only after it is live | confirmed | `docs/deploy-cloud-run.md:300-301` (the label is not compared when an image is reused) | the live check is called twice; the first call, image only, comes before the deploy (3.4, 4.1 item 7, P6, T24, T45, T66); the label lands at or before commit X (section 8) |
| R-2 one failed read of the jobs list fails a good release | confirmed | revision 3 said "once"; `actions/release-flow/releaseflow/publish.py:83` | five tries, 100 per page, every page (3.2 step H, 3.4, T65; U4 serves pages) |
| R-3 two reads of the live check are easy to get wrong, and its first real run would be a release | confirmed | `.github/workflows/cleanup-gar-images.yml:819`; `.github/workflows/deploy-cloud-run.yml:1054`; `docs/deploy-cloud-run.md:161`; `docs/cleanup-gar-images.md:159` | "The exact reads" in 3.4; T60 and T61 extended; the example passes the digest; the pilot's read-only trial (section 8) |
| L-a the jobs list on a second attempt | confirmed as not known | the `filter` parameter, GitHub's REST description | probe 0b reads it; the fallback is named in 3.4 |
| L-b the count of shared workflows is pinned at 50 | confirmed | `tests/run_stamp_tests.py:225` | U8 owns the line; T67; U12 makes it green |
| L-c a GKE service cannot move either | confirmed | | 3.1; section 9, told item 4; the summary |
| L-d reviewers: one more approval per call | taken as GitHub's model, not tried | | 4.1 item 7; U2 |
| L-e stale pointer to U12 | confirmed | the unit table | 3.10 names U10 |
| Q5 "three of the four repos" | confirmed wrong | the table in Q5 | "two of the four repos" |

No finding of the last look was refused. 14 units, 67 red tests, 3 guards. One limit was found while
working R-1 in and is stated, not solved: the plan stage cannot tell which job deploys, so it checks
that the second call of the live check needs the first, not that the deploy job does (4.1 item 7).

### Doc review of revision 4 (1 blocker, 12 major, 8 nit), each checked at its source

Outcome: FIX = changed as proposed; ESCALATE = the owner decides. No finding was contested and no
nit was declined. "Accounts plan" = `plans/2026-12-22-service-accounts.md`; `dcr` =
`.github/workflows/deploy-cloud-run.yml`.

| finding | checked where | outcome |
|---|---|---|
| blocker: the promote workflow and `rollback-service` cannot run in an Environment; promote has no digest | `.github/workflows/promote-image.yml:194-201`, `:252-255`, `:274-284`; `.github/workflows/rollback-service.yml:101-105`, `:261-271`; the eleven rows of section 4.5 | FIX. Both jobs go through the deploy workflow, which does them as released: fact 19, 3.10, 4.1 items 5 and 6, 4.4, 4.5, sections 5 and 8, U2, U3. No new unit. One difference found and stated: a missing image is built, not refused |
| major: the order of N10 was changed without saying so | accounts plan `:1788-1792`, `:1228` | FIX. Step 2 is a precondition of the pilot's step d; steps 3 and 4 follow: section 1, 4.1 item 5, 4.2, section 8 steps 2 and 3 |
| major: the `image` job of the example fails as written | `dcr:78-82`, `:350-353`; `docs/deploy-cloud-run.md:446` | FIX. `also_tag_latest: false` in the example, in the note under it and in the first row of section 5 |
| major: the live proof of P1 cannot happen at step 2e | `.github/workflows/release-plan.yml:460-466` before `:470`; `actions/release-flow/releaseflow/validate.py:100-102`, `:120-121` | FIX. Dropped from step 2e with the reason; P1 rests on T39 and T40 |
| major: Q5 gave the wrong deadline | accounts plan `:1788-1792` | FIX. Outside the Environment: step 3; inside it: step 4 (Q5, 4.1 item 2, section 8 step 3) |
| major (owner): B1 left out answer 5 | accounts plan `:1755`, `:674-678`, `:1736-1738`; `docs/release-flow.md:428` | FIX and ESCALATE. B1 is named as an exception to answer 5. The recommendation changes to B2, which is what answer 5 says; the owner chooses |
| major (owner): nobody says who starts the build | header, sections 1 and 9 of revision 4 | FIX. One line in the header, in section 1 and at the top of section 9, with what the go-ahead covers |
| major: section 9 cannot be read alone | accounts plan `:1783-1792` | FIX. The four steps, the gate, the live check and the coordinating session are defined at its top; "fact 13" is said in words |
| major: "consumer 1" and "consumer 2" are never mapped | accounts plan `:24`, `:425-426`, `:1943` | FIX in part, and ESCALATE. They are now "the pilot's consumer" and "the second consumer", defined once. The letters are NOT used: the accounts plan's text defines only one letter and does not tie it to either. Settled by the coordinating session after revision 5: the role names stay |
| major: section 5 still said D6 catches a forgotten `checkout_ref` at the end | own section 3.4 | FIX. "The first call of the live check (L2) stops the run before anything is deployed" |
| major: a rollback after the move and `enforce_forward_only` | `dcr:525-530`, `:464`; `docs/deploy-cloud-run.md:469` | FIX. 4.1 item 9 (an optional third input), 4.4, U2. Added beyond the proposal: P2 and T41 refuse a third input that is required, because it would fail the start after the publish |
| major: "GitHub refuses every run on a tag ref" is too wide | accounts plan `:1777-1792`; 4.1 item 2 | FIX. "Every job in that Environment"; a job outside it is stopped by the account, from step 3 |
| major: `docs/TESTING-STANDARD.md:519` had no owner | `docs/TESTING-STANDARD.md:517-519` | FIX. U2 owns the file and adds one sentence; a row of its own in section 5 |
| nit: the summary narrowed after removing the tag rule | accounts plan `:1790-1792` | FIX (section 1) |
| nit: REPORTED facts that are not in the saved answers | the saved answers, 21 lines, read whole: none of the three facts is there | FIX in the text of revision 5. Both rounds have been saved since, and revision 6 removed the marks |
| nit: after a finishing re-run the root run stays red | `.github/workflows/release-publish.yml:303-304`, `:888-889` | FIX. One sentence in 3.6, one in the text N1, told item 5 |
| nit: step 0b did not say how one job is cancelled | the step's text | FIX. A job time limit, and its reported conclusion is read first |
| nit: `DECISIONS.md` line numbers move with v8.6.0 | the entry headings at both tags | FIX. The header gives both numberings and the two entry titles |
| nit: the search terms for the pages; `docs/release-flow.md:427` missing | my own search of `docs/*.md` with all ten terms: 18 lines, 10 of them on a tag ref or the release event | FIX. Section 5 says so; `:427` and `:889-890` have a row and belong to U1 |
| nit: must "exactly one revision" count a tagged target without traffic? | `docs/cleanup-gar-images.md:166-168` | FIX. "Exactly one entry with traffic"; the case is in T60; how Google lists such a target is in section 10 |
| nit: holes in the ids; old test numbers in this section; a paraphrase in quote marks | `docs/release-flow.md:889-890` | FIX. One line above the table of 3.9, one at the top of this section; the quote marks are gone |

Counts after revision 5, recounted in section 7: 14 units (U1 to U14), 67 red tests (T1 to T67),
3 guards (G1 to G3). Nothing was added or removed; T41 and T60 each hold one more case, U2 owns one
more file, and the contract of section 4.1 has nine items.

### Doc review of revision 5 (no blocker, 8 major, 10 nit, 2 owner questions), each checked at its source

"Saved answers" = the private file of the coordinating session; `dcr` = `.github/workflows/deploy-cloud-run.yml`.
No finding was contested and no nit was declined.

| finding | checked where | outcome |
|---|---|---|
| major: a deploy file that also builds on push cannot meet the contract | `actions/release-flow/releaseflow/resolve.py:71-72`, `:86`; saved answers (the pilot's builds on `main`, a shared build job with no Environment); own P6, S1, T53 | FIX, by the coordinating session's ruling: such a file is allowed. `release-source` gets a build mode and the output `mode` (4.1 items 1, 4, 10; S1, new S7; T52, T53, T59, new T68); P6 checks the `if` on the live-check calls (new T69); push runs get their own concurrency group (item 8, the example); the build is on the pilot's list |
| major: the real cost of B2 is missing | saved answers (17 min gate, 15 min 49 s suite, 25 s pull, private repo); `actions/release-flow/releaseflow/ci.py:119`, `:127-128` | FIX and ESCALATE. Cost stated, the sign-in sentence corrected, the gate's own build listed as B5, a handover from the build on `main` added as B4 (`actions/image-identity/action.yml:1-37`; the download-artifact README). Recommendation now B4, with B5 or B1 for the meantime; the owner decides |
| major: a redeploy of an old version rebuilds once the clean-up has removed its image | `dcr:617-622`; `docs/cleanup-gar-images.md:30`, `:265`; saved answers | FIX and ESCALATE: 4.1 item 6, 4.4, 4.5, and question Q7 with an example. A stop is read in the code and planned as U15, U16 and three tests (T71 to T73 since revision 7), only if the owner chooses it |
| major: item 9 leads to a refusal at the first release | `dcr:369-375`, `:474-477`; `docs/deploy-cloud-run.md:468` | FIX: item 9, the 4.5 row, two comment lines in the example |
| major: the end-to-end test that pulls is the ROOT repo's | saved answers | FIX: 4.1 item 6, the base of Q5, and a precondition in section 8 step 3 |
| major: "not saved" and the Q5 deadline are stale | saved answers, second rounds | FIX: every "not saved" mark is gone (top, section 9, section 10); the deadline for the pilot consumer's other service is its step 3 |
| major: the rollback text assumes `sha-<12>` tags | saved answers (the plain commit as the tag; the label job retags the tested digest); `dcr:608-616` | FIX: 4.4 names L2 as the reason that holds everywhere; 4.1 item 6 and section 8 say the pilot passes the `commit` output as `image_tag` |
| major: the proof for N10 step 3 reads only the deploy file | accounts plan, row 4b `:1228` | FIX: section 8 step 2d reads every workflow file that uses the account and lists them |
| nit: Q5 table row for the second consumer; "asked for it" | saved answers | FIX: two rows; "pointed out" |
| nit: A1 and the Actions budget | saved answers | FIX |
| nit: a service without a working health page | saved answers; `docs/release-flow.md:430` | FIX: a precondition in section 8 step 3 |
| nit: fact 19, "the three shared workflows" | the doc review's search (two GKE workflows), not repeated | FIX: "for Cloud Run" |
| nit: the `latest` refusal is missing in 4.5 | `dcr:797-799`, `:831-846` | FIX |
| nit: the version label is written before the first live check | `dcr:690-727` | FIX: "the version is spent" in 3.4 and 4.1 item 6 |
| nit: the example's deploy comment | `dcr:41-48` | FIX |
| nit: line numbers into the accounts plan are off by one | `git diff 8c11445 HEAD` of that file: one line added at `:9` | FIX: all re-pointed, and the header says from which commit they hold |
| nit: section 1, words without a meaning | own text | FIX: work unit, rehearsal, release gate; step 1 and step 2 as one move |
| nit: "what answer 5 says in so many words" | accounts plan `:1755` | FIX: "this follows from answer 5" |

Counts after revision 6, recounted in section 7: 14 units (U1 to U14), 69 red tests (T1 to T69),
3 guards (G1 to G3); the contract of section 4.1 has ten items; six things are told and three
questions asked. Only if the owner chooses "stop" in Q7: 16 units and 72 tests.

### Doc review of revision 6 (no blocker, 7 major, 8 nit), each checked at its source

The last round. `dcr` = `.github/workflows/deploy-cloud-run.yml`. No finding was contested and no nit declined.

| finding | checked where | outcome |
|---|---|---|
| major: the way out of "stop" is a dead end | `docs/rollback-service.md:10-11`, `docs/release-process.md:156-159` (a revert is a NEW commit); `dcr:595-628`; the re-run page (30 days) | FIX and ESCALATE. The way out is a new commit on `main` and a version of it; the same commit again does not work; a re-run only while a run exists. The stop's text and its test changed. Q7 weighed again, still "stop", with what it costs said |
| major: a commit `main` never built is found only after the publish | `actions/release-flow/releaseflow/ci.py:118-122`, `:127-128`, `:138-148`; `config.py:202-211`; saved answers, pilot facts | FIX. The `ci` list names the deploy file: 4.1 item 6, the pilot's list, U2. Q7 is now about old versions |
| major: a side job runs on every push | own items 5 and 10; saved answers | FIX, failing closed. Only the source job and the build job run on a push; P6 refuses any other job without the condition; new T70 with a migration job; T69 widened. A skipped side job that skips the deploy: item 10 |
| major: B4 does not prove "tests what ships" | `docs/image-identity.md:106`; `dcr:608-622`; saved answers | FIX. The two parts it needs are named; without the digest compare it is weaker than today |
| major: B4 "costs seconds" | `dcr:1082-1088`; saved answers | FIX. Cost per push against B5's cost per release; the billing rule marked as not fetched |
| major: B4 and a late tag | `docs/check-release-gate.md:96-102`; the re-run page | FIX. The consequence and the way on |
| major: B3 never weighed | `actions/check-release-gate/check.sh:127-137` | FIX and ESCALATE. The code fact is stated; one weighing of all five on cost; recommendation B5, B3 as the lasting answer if the exact image must be tested |
| nit: pilot facts now answered; the pin; the two inputs | saved answers, pilot facts; `git diff v8.0.1 v8.6.0` of `dcr` and its four changes | FIX. REPORTED instead of INFERRED; the bump is a step of the pilot with what it brings; `target_tag` becomes `tag`, `dry_run` may stay |
| nit: 4.3 says two outputs | own item 4, T59 | FIX: three |
| nit: the switch is a habit for the second consumer | own 4.1 item 1 | FIX: said in Q7 |
| nit: 4.4, "holds in every repo" | `dcr:617-622` | FIX: "as long as the old image exists" |
| nit: Q7 example and the forward-only guard | `dcr:528-530` | FIX |
| nit: a push trigger that can fire for a tag | own P4, S2 | FIX: P6 refuses it; a case of T69 |
| nit: U14 does not depend on U16 | own table | FIX |
| nit: Q5 (a) has no decision line | own text | FIX |

Counts after revision 7, recounted in section 7: 14 units (U1 to U14), 70 red tests (T1 to T70),
3 guards (G1 to G3), seven refusals of the action (S1 to S7), ten contract items, six things told,
three questions. Only if the owner chooses "stop" in Q7: 16 units and 73 tests (T71 to T73).
Section 1 has 40 lines.

### Build decisions (2026-12-23, coordinating session): gaps the authors and the two reviews of waves 1 to 2b found

These fill in what the sections above left open. Where a text above is shorter, this one counts.

| id | decided |
|---|---|
| B1 | `release-flow deploy-start <manifest> --config C --allowed A`, with `RELEASE_FLOW_READ_TOKEN`, like its sibling commands |
| B2 | the write client is `gh.Writer(transport, target=(owner, repo, file, branch))`; `dispatch(owner, repo, file, branch, tag, commit)` returns the run id; without a target every dispatch is `Refused`. An all-digit file part is not in the allowlist |
| B3 | `Service.deploy_workflow` stays the file name; new fields `start` (`dispatch` or `release`) and `commit_path` (None or the dotted path) |
| B4 | inputs of `release-live-check.yml`: `commit`, `image_digest`, `image_path` (`<region>-docker.pkg.dev/<project>/<repo>/<name>`), `service` (empty for the image-only call), `gcp_project`, `gcp_region`, `service_account`, `wif_provider`, `github_environment`. The job names its Environment with the same expression as `deploy-cloud-run.yml`, holds `id-token: write` and `contents: read` only, and signs in before the first read. It reads the manifest and the config through the registry's HTTP API |
| B5 | "`<branch>`" in the action (S2, S5, S7) and in the stop text of `require_existing_image` is the repo's default branch, `github.event.repository.default_branch`. P8 already demands that `base_branch` is that branch. No new input |
| B6 | the texts that began with "...", in full. P2: `<repo>: <file> on <branch> requires the workflow_dispatch input '<name>'; release-publish sends only tag and commit`. P5: `<repo>: <path> at <ref> is not valid YAML`. P6: `<repo>: <file> on <branch>: job <job> can sign in but does not need job <source job>, directly or through other jobs`; `<repo>: <file> on <branch>: release-live-check.yml must be called twice with inputs.commit: once without a service, and once with a service by a job that needs the first call, directly or through other jobs`; `<repo>: <file> on <branch> has a push trigger, and job <job> would run on a push: every job except <source job> and a call of deploy-cloud-run.yml with build_only: true needs if: needs.<source job>.outputs.mode == 'release'`; `<repo>: <file> on <branch> has a push trigger that can fire for a tag`. L1: `<service> does not serve all traffic from one revision`. L2: `image <ref> carries no org.opencontainers.image.revision label` |
| B7 | `<ref>` in P5 is the branch name, or the first 8 characters of the commit. `<repo>` in every text is the short name. D3 values are unquoted. Lists of names or ids are joined with ", " |
| B8 | P6 reads `needs.<source job>.outputs.mode` (the text above left out `needs.`). RR1 begins `<n> run(s) of <file> were started` |
| B9 | D1 for any 4xx without a hint (401, 429, ...) ends after the code: `POST <path>: HTTP 429`. It is `published-not-started` with N1 like the others, never a traceback |
| B10 | the PATCH, in dispatch mode: no answer at all AND an HTTP 5xx both count as "got no answer" (section 3.7, N3); an HTTP 4xx stays `not published` with today's text, and nothing is dispatched |
| B11 | an `image_digest` that is not `sha256:` and 64 hex characters fails before any registry read, with L3: `could not read the image (image_digest '<x>' is not sha256:<64 hex>): not proven, so not live` |
| B12 | the branch check of the action passes only for the compare results that mean "on the branch"; any other or empty result is S5, and a failed read stops the run with its HTTP status |
| B13 | a push trigger that can fire for a tag is every one without `branches`: `on: push`, `push:` empty, `paths` only, or `tags` (P6 for the deploy file, P7 for another file) |
| B14 | a workflow file is parsed so that a bare `on:` is the trigger key (YAML 1.1 reads it as true) |
| B15 | the pages say "since v8.7.0". U12 completes `docs/release-live-check.md` and `docs/release-source.md` with the input names, the example lines and the exact cloud permissions |
| B16 | `deploystart.py` names workflow files in its texts, so unit U10 also owns its allowlist lines in `tests/run_stamp_tests.py` (and nothing else in that file) |
| B17 | P6 accepts as the commit of a live-check call `${{ inputs.commit }}` or `${{ needs.<source job>.outputs.commit }}`, and nothing else |
| B18 | a directory listing that fails is P5 with the directory as the path: `<repo>: cannot read .github/workflows at <ref> (HTTP <n>)` |
| B19 | every pattern that guards a write matches the whole string (`fullmatch`), so a trailing newline is refused |
| B20 | the release report: when a service's detail carries a way to finish (`published-not-started`, D2, N3), the "versions are burned, open a new release PR" paragraph is replaced by: follow the way out in the detail; only services that are still drafts need a new release PR. Release mode keeps its text byte for byte |
| B21 | a second attempt reads the list of releases with the same five-try tolerance as the other reads after a publish. A read that still fails (network error or 5xx) is D2-style, `published-deploy-failed`: a run may have started, nothing was sent, re-run the failed jobs. N2 stays for a real disagreement and for a 4xx |
| B22 | GitHub fills `needs.<job>` only for a job's DIRECT dependencies. So P6 also refuses: `<repo>: <file> on <branch>: job <job> reads needs.<source job>.outputs but does not list <source job> in its own needs`; and `<repo>: <file> on <branch>: job <source job> does not pass on the output <name> of actions/release-source, which job <job> reads`. "Directly or through other jobs" stays true only for a job that reads none of those outputs |
| B23 | P3 renders the title and compares it with `deploy_run_name` for the release tag. Two forms are accepted: text around `${{ inputs.tag }}`, and `${{ inputs.tag && format('<text {0}>', inputs.tag) || <anything> }}`. Any other form, or another title, is P3. The page lists the two forms |
| B24 | P6 also refuses a job that can sign in whose `if` holds `always()`, `failure()` or `cancelled()` without also requiring `needs.<source job>.outputs.mode == 'release'`: `<repo>: <file> on <branch>: job <job> can sign in and would run even when <source job> refused`; and `continue-on-error` or an `if` on the source job's release-source step, or `continue-on-error` on that job: `<repo>: <file> on <branch>: job <source job> can end green although actions/release-source refused` |
| B25 | P7 follows local `uses:` calls through any number of files |
| B26 | in the object form the file name must match `[A-Za-z0-9_.-]+`, end in .yml or .yaml and not be all digits (C1) |
| B27 | a connection cut in the middle of an answer is a network error (status 0) like any other. This also turns a traceback of release mode into a tolerated read |
| B29 | (after the check of the fixes) `success()` counts as a status function in B24, and a condition that requires `success()` is fine; a condition with text outside one `${{ }}` demands nothing, because GitHub reads it as a string, which is true; P6 also refuses `<repo>: <file> on <branch>: job <source job> declares no output <name>, which job <job> reads`. Not followed: a same-repo call with an explicit ref (B25), listed on the page |
| B28 | the live check demands exactly one linux/amd64 child in an index (else L3) and prints its digest |

### The two trials of section 8 step 0, run on 2026-12-23 on the build branch: both passed

| trial | expected | seen |
|---|---|---|
| 0a, one dispatch of this repo's CI (a person's token) | HTTP 200 with `workflow_run_id` | HTTP 200, `{"workflow_run_id":51301401561,"run_url":...,"html_url":...}`. GitHub also sends `Deprecation` and `Sunset: 2028-03-10` headers for API version 2022-11-28 |
| 0b, run 51301387942, attempt 1 | a job past its `timeout-minutes` is `cancelled`; the called job is listed as "caller / name" | `cancelled`; `caller / live-commit <sha>` |
| 0b, "Re-run failed jobs", attempt 2 | the failed AND the cancelled job run again; the artifact of attempt 1 can be downloaded | both ran again and passed; the download worked |
| 0b, the jobs list on attempt 2 | open: does it hold the jobs that were not run again? | yes, all 4 jobs, the two others with their old start time. No `filter=all` is needed |

Still not covered: the same start with an App installation token (the pilot's first call).
Counts for the build: 16 units (U1 to U16), 73 red tests (T1 to T73), 3 guards (G1 to G3).
