# release-publish starts the deploy on main (N10)

Date: 2026-12-23. Status: PLAN, revision 2 (the critic's 16 findings worked in, section 12), not built.
Repo: reusable-workflows (public). Written against v8.5.0 (`.github/workflows/release-publish.yml:75`).

**Controlling document.** The owner's answer N10 in `plans/2026-12-22-service-accounts.md` section 15b
(line 1773) decides WHAT: a production Environment allows `main` only, and a release by tag starts
the deploy from `main` with the tag as an input. Where the release-flow pages say something else
("Three writes, no more", `docs/release-flow.md:299`; "A re-run never publishes", `:309`; "do not adopt
when deploys are not triggered by `release: published`", `:889`), N10 wins and those pages are changed
first (unit U1).

**How to read the marks.** VERIFIED = read in this repo, with `path:line`. DOC = GitHub's documentation,
fetched 2026-12-23, with the URL. REPORTED = said by a consumer's session, not checked by us.
INFERRED = my reasoning, not observed. Nothing here was run live: no workflow was started.

**Naming.** This repo is public. No consumer, service repo or cloud project is named. "A service repo"
is one deployable repo of a consumer; "the root repo" is the consumer's repo that calls the release flow.

## 1. Decision summary (one screen)

1. **Opt-in, per service, in the config file** (settled; a design choice, not a question). A service
   moves by writing its `deploy_workflow` as an object:
   `{"file": "deploy.yml", "start": "dispatch", "commit": {"path": "data.commit"}}`. The string form of
   today keeps today's behaviour, byte for byte. A version of this repo from before the change REFUSES
   the object form before any write, so an old pin can no longer publish and then wait for nothing.
2. **One new write, bound to the slot.** After the publish, release-publish sends
   `POST .../actions/workflows/{file}/dispatches` with exactly
   `{"ref": "<base_branch>", "inputs": {"tag": "vX.Y.Z", "commit": "<manifest sha>"}, "return_run_details": true}`.
   The client is built for one repo, one file and one branch and refuses any other. The allowlist grows
   from three calls to four (supersedes the 2026-10-13 "3-call write allowlist", section 3.10).
   **N10 says "the tag as an input"; this plan sends a second input, the commit. The owner is told so.**
3. **No race.** The run id comes from GitHub's answer to the dispatch; that one run is read by id.
   Matching by title or time is the shortcut and is rejected.
4. **"Published, but no deploy started" is a state with a name and a way out.** New status
   `published-not-started` with a fixed text. Re-running the FAILED jobs of the root run finishes it:
   the re-run never sends the publish, looks for a deploy run first, and starts one only if none exists.
   This narrows "a re-run never publishes" for dispatch mode only (section 3.6).
5. **The verdict proves the commit from the running service, not from the caller's workflow.** The
   service (or site) reports its commit at a URL; `published+live` needs that value to equal the
   manifest's sha. The run's own `head_sha` can no longer do this (it is the head of `main`).
6. **A second deploy is looked for in three places**, and the plan says what each can and cannot see
   (section 3.5).
7. **The caller's deploy workflow** takes `tag` and `commit`, sets `run-name: Deploy <tag>`, runs the
   shared action `actions/release-source` before any sign-in, and deploys the image of that commit. Its
   release gate lives in its own workflow file (section 4).
8. **Semver: minor** (section 6). 15 work units, 68 red tests, 3 guard tests (section 7).
9. **Rollout:** a probe that cannot touch `main`'s CI, release here, the pilot the owner settled (one
   service repo of the consumer whose service repos asked for this order), one real release as proof,
   then the rest (section 8). Two owner questions are left (section 9).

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

**What breaks after N10.** A run started by the release event has the tag as its ref (DOC:
https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows , event
`release`: "Tag ref of release"). An Environment that allows only `main` refuses its jobs (N10,
`plans/2026-12-22-service-accounts.md:1793`; GitHub's refusal itself is INFERRED, not observed here).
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
 "deploy_workflow": {"file": "deploy.yml", "start": "dispatch", "commit": {"path": "data.commit"}},
 "image": "service-a/app", "health_url": "https://example.test/health"}
```

| form of `deploy_workflow` | meaning |
|---|---|
| a string, `"deploy.yml"` | today: the publish starts the deploy, release-publish waits for the run of the release event |
| an object with `"start": "release"` | the same as the string |
| an object with `"start": "dispatch"` | release-publish starts `file` on `base_branch` with the inputs `tag` and `commit` |

Keys of the object: `file` (required), `start` (required, `release` or `dispatch`), `commit` (required
with `dispatch`): `{"path": <dotted path>}` and, for a `pages` service, `"url"`. For an `image` service
the commit is read from the health response, so `url` is left out (or equals `health_url`). Any other
key is refused. Config errors C1 to C4 are in section 3.9.

Why this shape and not a new key beside `deploy_workflow`: an older version of this repo ignores an
unknown key (fact 15), publishes, and waits about 45 minutes for a run that never comes. It refuses a
`deploy_workflow` that is not a string, with "missing or non-string 'deploy_workflow'", in every stage
and in each publish slot before the token is minted (facts 3 and 15). So a pin that was rolled back, or
a mixed set of pins, stops with nothing written.

Limits, stated: `download` services cannot use `dispatch` in this release (C4): they have nothing that
can report a commit. The input names are fixed, `tag` and `commit`. The branch is the config's
`base_branch`, which must be the repo's default branch (P8) and must not look like a version (C2).

### 3.2 The sequence for a service in dispatch mode

| step | what | where | on failure |
|---|---|---|---|
| A | static checks of the workflow files and of the repo (section 3.5, P1 to P9) | plan stage, new command `release-flow deploy-start`, read token | plan fails, nothing written |
| B | draft and tag checks, as today | publish, before the PATCH | `not published` |
| C | no run of the deploy workflow on the tag ref (P4); the workflow is active (P9); the dispatch body passes the client's own check without being sent | publish, before the PATCH | `not published` |
| D | `PATCH {"draft": false}`, once. If it gets no answer, the release is read to learn what happened | publish | section 3.7 |
| E | the re-read and the tag check, now with the polling tolerance of fact 9 | publish | section 3.7 |
| F | the dispatch (section 3.3), sent once | publish | `published-not-started` or `published-deploy-failed` |
| G | read the run by its id until it is completed; check what it is (section 3.4) | publish | `published-deploy-failed` |
| H | failed jobs are re-run as today, on that run id | publish | as today |
| I | no other deploy run was started since the publish (layer 3) | publish | `published-deploy-failed`; unreadable: a warning |
| J | health as today, and the commit the service reports equals the manifest's sha | publish | `published-deploy-failed` |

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
and `commit` (40 hex), `return_run_details` not the boolean true. The same check can be asked without
sending (`check_dispatch`), and step C does that before the PATCH. A refused call never reaches the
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
   `deploy_run_name` with the tag (checked at the end: whether a queued run already shows its final
   title is not known to me, INFERRED). Anything else is refusal D3.
4. A 404 on the read by id counts as one more empty poll, under the limit of five in a row (a run
   just created may not be readable at once: INFERRED, not observed). Every other 4xx stops as today.

No list is read to find the run, so a lookalike started by a person at the same moment cannot be taken
for ours (test T15).

**The commit.** What each piece proves, and who is trusted for it:

| piece | proves | trusted |
|---|---|---|
| the `commit` input, sent by release-publish in the same call that returned the run id | the run was started for the manifest's commit | GitHub |
| `actions/release-source` refuses unless the tag resolves to that commit (S6) | a tag moved after our last check, or a hand start with a wrong pair, stops before any sign-in | the action, pinned from this repo |
| plan-stage check P6: the workflow on the base branch uses that action, and every job that may sign in needs its job | the workflow is wired to the check | a static reading of YAML; it cannot prove that the build USES the output |
| **the commit the running service reports** equals the manifest's sha (step J, refusal D6) | what is deployed | the service itself; not the workflow |

The last row is the verdict. For an `image` service the value is read at `commit.path` from the SAME
health response that proves "UP", so no time is added. For a `pages` service it is one unauthenticated
GET of `commit.url` (a small JSON file the site serves), with the tries of the health check; that fits
inside the proof time the budget already holds for assets (VERIFIED `actions/release-flow/releaseflow/publish.py:53-61`), so the
55-minute bound does not move. The value must be the 40-character sha, or its first 12 or more
characters.

Not proven, and the pages say so (unit U1): a build that bakes a false commit into the service on
purpose. That is a writer of the service repo changing reviewed code on `main`; no check of
release-publish can see it.

### 3.5 Where a second deploy is looked for, and what is not seen

The danger: release-publish publishes AND dispatches, and something else also deploys on the publish.

| layer | when | reads | catches | does NOT catch |
|---|---|---|---|---|
| 1a, P1 | plan | the deploy workflow file at the TAGGED commit (a file at a fixed commit cannot change, so this still holds at publish time) | `on:` names `release` or `workflow_run`, in any form | |
| 1b, P7 | plan | every file in `.github/workflows` at the tagged commit (one listing, then each file) | a file that starts on `release`, on `workflow_run`, or on a push that can fire for a tag, AND calls the deploy workflow with `uses:` | a file that deploys by its own script, or starts the deploy workflow through the API |
| 2, P4 | plan, and publish before the PATCH | `GET .../workflows/{file}/runs?head_sha=<sha>`, any run whose `head_branch` is the tag | a deploy workflow that starts on the tag PUSH: that run exists since the tag was pushed. Needs no YAML | a run listed under another workflow file |
| 3, D4 | publish, after the deploy | runs of the deploy workflow created since the publish, other than ours, with event `release`, `workflow_run` or `workflow_dispatch`, or on the tag ref | anything layer 1 misread; a person's start during the release | a run listed under another file; a push to a branch is ignored on purpose (fact 12: not a deploy) |

- A run of the release event or of a tag push is on the tag ref, so once `v*` has left the
  Environment's rule (N10 step 4) GitHub refuses it whatever these layers saw. A `workflow_run` run is
  on the default branch (DOC, events page: "Last commit on default branch") and stays admitted; that
  is why P1 and P7 name it.
- A file that cannot be read or parsed fails closed (P5), as the CI check does
  (VERIFIED `actions/release-flow/releaseflow/ci.py:83-90`).
- Layer 3 failing to READ is a warning on a live result (D5), not a failure: it guards against a
  misreading by layer 1 only, and this repo already lost a release to one failed read
  (VERIFIED `docs/release-flow.md:280` and the lines after it).
- The root run cannot dispatch twice: the dispatch is sent once (fact 9), and a re-run looks for a
  run first (section 3.6).

### 3.6 Re-runs, and finishing a release that was published but not started

**What is superseded.** "A re-run never publishes (`GITHUB_RUN_ATTEMPT` must be 1)"
(`docs/release-flow.md:309`, `actions/release-flow/releaseflow/release_flow.py:593-595`, kept on 2026-10-13 as "the re-run
refusal", `DECISIONS-ARCHIVE.md:1264`). Its reason: the publish is the start, so a second attempt has
nothing safe to do. In dispatch mode the publish and the start are two calls, and a gap between them
needs a way out. The rule becomes: **a re-run never sends the publish. For a service in dispatch mode
it may start the deploy of a Release that is already public and has no deploy run.** Release mode is
unchanged (guard G3).

**How.** The operator uses "Re-run failed jobs" on the root run. Not "Re-run all jobs": the plan stage
refuses a second attempt (fact 4), and then nothing runs. The slot's job runs again with a fresh token
and reaches the publish command with attempt 2. For a service in dispatch mode the command then:

| step | check | if not |
|---|---|---|
| R1 | exactly one Release for the tag, and it is public | still a draft: today's refusal, word for word, exit 2 |
| R2 | the tag is annotated and still resolves to the manifest's sha | `published-postcheck-failed`, text N2 |
| R3 | no run of the deploy workflow on the tag ref (P4); the workflow is active (P9) | `published-deploy-failed` with that text |
| R4 | list the `workflow_dispatch` runs of the deploy workflow on the base branch created since the Release's `published_at` | |
| R4a | none: send the dispatch once and go on at step G of section 3.2 | |
| R4b | exactly one, titled for this tag, or the only one and not yet completed: take it, send nothing, go on at step G | |
| R4c | more than one, or one for another title: refusal R1 of section 3.9, nothing sent | |

No PATCH is ever sent on a re-run (test T40 asserts it). Taking an existing run in R4b is safe because
the verdict does not rest on which run it was: step J still requires the service to report the
manifest's commit. A dispatch whose answer was lost in attempt 1 (D2) is found here, not doubled.
INFERRED, not observed: that a run created a minute earlier is always in the list. If it were not,
the worst case is two runs for the same tag and commit, one behind the other in the caller's
concurrency group.

**Limit, stated.** The re-run finishes ONE service. Later services of the same release are still
drafts, and their slots refuse as today. They go into a new release PR, as after any failed release
(VERIFIED `docs/release-flow.md:303-304`). Letting a re-run publish drafts would reverse the rule for
every caller; it is not part of this plan.

**Other re-runs.**

| which | what happens | basis |
|---|---|---|
| release-publish re-runs the failed jobs of the deploy | same call as today, on the dispatched run's id | VERIFIED `actions/release-flow/releaseflow/publish.py:172-181`, `actions/release-flow/releaseflow/gh.py:167` |
| ref and commit of that re-run | the same as the first attempt, so still `main` | DOC https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs : "the same GITHUB_SHA (commit SHA) and GITHUB_REF (git ref) of the original event" |
| inputs of that re-run | the same `tag` and `commit` | INFERRED from the same page; not observed |
| a person re-runs an OLD deploy run to roll back | for "live", the newest start wins, so the old version is read as live (VERIFIED `actions/release-flow/releaseflow/resolve.py:91-95`). Whether the old run CAN be re-run is another matter: only for 30 days (DOC, same page), and a run from before the move is on the tag ref, which the Environment refuses once `v*` has left the rule. See section 4.4 | |

### 3.7 States after the publish, and partial failure across services

The chain is unchanged: the first slot that does not succeed stops every later slot (fact 1). States
of ONE service in dispatch mode:

| what happened | status | text | way out |
|---|---|---|---|
| refused before the PATCH (P4, P9, or the client's own check) | `not published` | the refusal | fix the cause, new release PR |
| the PATCH got no answer; the release reads as public | none: the code goes on as if the PATCH had answered | | |
| the PATCH got no answer; the release still reads as a draft | `not published` | N3 | if it turns public later, re-run the failed jobs |
| the PATCH got no answer; the release cannot be read | `published-postcheck-failed` | N4 | re-run the failed jobs: R1 reads the release and finishes or refuses |
| published; the re-read fails five times in a row | `published-not-started` | N1 | re-run the failed jobs |
| published; the tag or the release disagrees on the re-read | `published-postcheck-failed` | N2 | none by re-run (R2 refuses); investigate |
| published; the dispatch answered 4xx | `published-not-started` | N1 with D1 | fix the cause, then re-run the failed jobs |
| published; the dispatch outcome is unknown | `published-deploy-failed` | D2 | re-run the failed jobs: R4 finds the run or starts one |
| published; the job was cancelled or the runner died before the dispatch | no result for the slot; the Release is public | (the report says the slot has no result) | re-run the failed jobs |
| published; the run is not what was asked | `published-deploy-failed` | D3 | investigate the service's workflow |
| deployed; another deploy run was found | `published-deploy-failed` | D4 | remove the other start; check what it did |
| deployed and healthy; the service reports another commit | `published-deploy-failed` | D6 | the workflow built the wrong commit: fix it; the next plan reads this version as live, so say so in the incident note |

`published-not-started` is a new, fifth status. It appears only for a service in dispatch mode.

### 3.8 Permissions, per repo

| who | on which repo | needs | new? |
|---|---|---|---|
| the slot's token, App mode | the slot's one service repo | contents write (publish), actions write (dispatch, re-run; it also covers the reads of runs and of the workflow's state) | no (fact 2) |
| the App's installation | every service repo | "Actions: read and write" granted to the App | INFERRED no: the mint asks for it today; not read from the App's settings |
| the token of token mode | every repo in `allowed` | "contents read/write, actions read/write and checks read" | no (VERIFIED `docs/release-flow.md:661`) |
| the plan stage's read token | the service repos | contents read (workflow files, the directory listing), actions read (runs, the workflow's state); the repo's default branch is repository metadata | no (VERIFIED `.github/workflows/release-plan.yml:456-458`) |
| the commit proof | the service's own URL | nothing: an unauthenticated GET, like the health check | no |
| `source` job of the service's deploy workflow | its own repo | `contents: read`, no Environment, no `id-token` | new job, caller side |
| every job that signs in | its own repo | the Environment whose rule allows `main`, `id-token: write` | N10 step 2, caller side |

A proof through GitHub's Deployments list was considered and dropped: it would need a permission the
token does not have today, which makes the release a major, and it would be the workflow's own claim.

### 3.9 Refusals and status texts

Final wording for the tests; `<...>` parts are filled in. Each has a negative control (the test named)
and the happy path as its positive control. GitHub's own error text is never copied into a message.

| id | where | exact text | status or exit | test |
|---|---|---|---|---|
| C1 | config | `service <repo>: deploy_workflow must be a file name or {file, start, commit}, got <value>`; `... start must be release\|dispatch, got <value>` | exit 2 | T10 |
| C2 | config | `service <repo>: start dispatch needs a base_branch that is not shaped like a version, got <branch>` | exit 2 | T11 |
| C3 | config | `service <repo>: start dispatch needs commit.path`; for pages `... needs commit.url`; for image `... commit.url must be the health_url or absent` | exit 2 | T12 |
| C4 | config | `service <repo>: a download service cannot use start dispatch (nothing reports its commit)` | exit 2 | T13 |
| W1 | write client | `POST <path>: dispatch body must be exactly {ref: <branch>, inputs: {tag: vX.Y.Z, commit: <40 hex>}, return_run_details: true}` | `Refused`, nothing sent | T3, T7 |
| W2 | write client | `POST <path>: HTTP <2xx> without a workflow_run_id` | error | T6 |
| W3 | write client | `POST <path>: this client may dispatch only <file> on <branch> in <owner>/<repo>` | `Refused`, nothing sent | T5 |
| P1 | plan | `<repo>: <file> at <sha8> (tag <tag>) still starts on <release\|workflow_run>; publishing would start a second deploy` | exit 1 | T47 |
| P2 | plan | `<repo>: <file> on <branch> has no workflow_dispatch input '<tag\|commit>'` | exit 1 | T48 |
| P3 | plan | `<repo>: <file> on <branch> does not build run-name from inputs.tag (the title must be "<deploy_run_name>")` | exit 1 | T49 |
| P4 | plan, publish, re-run | `<repo>: run <id> of <file> already ran on the tag ref <tag> (event <event>); a repo in dispatch mode must not start its deploy from a tag` | exit 1; `not published` | T50, T24, T45 |
| P5 | plan | `<repo>: cannot read <path> at <ref> (HTTP <n>)` or `... is not valid YAML` | exit 1 | T51 |
| P6 | plan | `<repo>: <file> on <branch> does not run actions/release-source with inputs.tag and inputs.commit`; `... job <job> can sign in (id-token: write) but does not need job <source job>` | exit 1 | T52 |
| P7 | plan | `<repo>: <other file> at <sha8> starts on <event> and calls <file>; publishing would start a second deploy` | exit 1 | T53 |
| P8 | plan | `<repo>: base_branch <branch> is not the repo's default branch <default>; GitHub starts a workflow by hand only when its file is on the default branch` | exit 1 | T54 |
| P9 | plan, publish, re-run | `<repo>: <file> is <state>, not active` | exit 1; `not published` | T55, T25 |
| N1 | publish | `the Release <tag> is public and no deploy was started: <reason>. To finish, re-run the FAILED jobs of this run (not all jobs): the re-run sends no publish and starts <file> on <branch> only if no deploy run for <tag> exists.` | `published-not-started` | T16, T34 |
| N2 | publish, re-run | `<what disagreed>. No deploy was started, and a re-run will not start one while this holds.` | `published-postcheck-failed` | T38, T44 |
| N3 | publish | `the publish got no answer (<error>) and the Release <tag> still reads as a draft. If it turns public later, re-run the FAILED jobs of this run.` | `not published` | T36 |
| N4 | publish | `the publish got no answer (<error>) and the Release could not be read (HTTP <n>): it is not known whether <tag> is public. No deploy was started. Re-run the FAILED jobs of this run: it reads the Release and finishes or refuses.` | `published-postcheck-failed` | T37 |
| D1 | publish | the reason inside N1: `POST <path>: HTTP <4xx>. <hint>`; hints: 403 "the token lacks Actions write on <repo>", 404 "<file> is not on <branch>, or the token cannot see <repo>", 422 "<file> on <branch> does not accept workflow_dispatch with the inputs 'tag' and 'commit'" | `published-not-started` | T16 |
| D2 | publish | `deploy start not confirmed: <reason>. A deploy run may have started. Nothing was re-sent. To finish, re-run the FAILED jobs of this run: it takes the run if there is one and starts one if there is none.` | `published-deploy-failed` | T17, T18 |
| D3 | publish | `run <id> is not the deploy of <tag> from <branch>: event=<e>, branch=<b>, title=<t>` | `published-deploy-failed` | T19, T20 |
| D4 | publish | `second deploy: run <id2> of <file> (event <event>, on <ref>) was started beside run <id> since <tag> was published` | `published-deploy-failed` | T27 |
| D5 | publish | `warning: the check for a second deploy run could not be read (<last error>)`, as the detail of a live result and as a workflow warning | `published+live` | T28 |
| D6 | publish | `the service reports commit <value> at <url>; release <tag> is commit <sha>`; or `... reports no commit at <path>` | `published-deploy-failed` | T30, T31 |
| R1 | re-run | `<n> runs of <file> were started on <branch> since <tag> was published (<ids>); none was started now. Check them; start the deploy by hand only if none is for <tag>.` | `published-deploy-failed` | T42 |
| S1 | action | `tag '<x>' is not vX.Y.Z`; `commit '<x>' is not a 40-character sha` | exit 1 | T61 |
| S2 | action | `this run is on '<ref>'; a release deploy starts from refs/heads/<branch>` | exit 1 | T62 |
| S3 | action | `tag <tag> does not exist` | exit 1 | T63 |
| S4 | action | `tag <tag> is not an annotated tag` | exit 1 | T64 |
| S5 | action | `commit <sha> of tag <tag> is not on <branch>` | exit 1 | T65 |
| S6 | action | `tag <tag> is commit <sha>, not the commit <input> this run was started for` | exit 1 | T66 |

### 3.10 What exists already, and what this plan does with it

| existing thing | where | this plan |
|---|---|---|
| The write allowlist of exactly three calls, the dispatch endpoint listed as refused | `actions/release-flow/releaseflow/gh.py:32-36`; `actions/release-flow/releaseflow/test_gh.py:21`, `:44`; `docs/release-flow.md:299-302`; "Behaviour kept identical: the 3-call write allowlist", entry at `DECISIONS-ARCHIVE.md:1218` (line 1264); `plans/2026-10-13-release-flow.md:39` | **SUPERSEDE**, to four. Its reason: the code "CANNOT do anything else" than the flow needs; in 2026-10 the flow needed no dispatch because the publish was the trigger. N10 removes that trigger for production. Still true: no tag, no ref, no delete; each call bound to an exact body; the new one bound to one repo, file and branch. The request of `test_gh.py:44` stays refused. |
| A re-run never publishes | `docs/release-flow.md:309`; `actions/release-flow/releaseflow/release_flow.py:593-595` | **NARROW** for dispatch mode (section 3.6); unchanged for release mode. |
| "Root never dispatches a Deploy dry run" (H9) | `plans/2026-10-13-release-flow.md:78` (the ruling's own text was not found in this repo) | **KEEP.** The call can carry `tag` and `commit` and nothing else. |
| One shared deploy deadline (F-058) | `DECISIONS.md:846`; `actions/release-flow/releaseflow/publish.py:60-61` | **REUSE**, constants unchanged (guard G2). |
| Reads retry, writes never | `docs/release-flow.md:280` | **REUSE** for the dispatch; **EXTEND** the read tolerance to the reads after the PATCH, in dispatch mode. |
| The write job parses no YAML | `docs/release-flow.md:249`; `.github/workflows/release-plan.yml:122` | **REUSE**: every YAML check lives in the plan stage. |
| The YAML loader and the read of a workflow file at a sha | `actions/release-flow/releaseflow/ci.py:70-90` | **REUSE** (the loader gets a public name; unit U12 owns that edit). |
| The annotated-tag check and "sha is on the base branch" | `actions/release-flow/releaseflow/publish.py:101-109`; `actions/release-flow/releaseflow/validate.py:107-114` | **REUSE** unchanged. They do not replace the caller's check: a person can start the deploy workflow without the flow. |
| "Live" from titled runs, dispatch included | `actions/release-flow/releaseflow/resolve.py:63-90` | **REUSE** unchanged. It makes `run-name` a hard requirement of a moved repo. |
| The health check | `actions/release-flow/releaseflow/publish.py:194-205` | **EXTEND**: the same response also yields the commit. |
| The release pattern of deploy-cloud-run (image of a commit under `sha-...`, the release tag added to that digest, a release tag never moved), its prebuilt-image input, and `rollback-service` | `docs/deploy-cloud-run.md:396-450`; fact 16 | **REUSE** for "the image of THAT commit" and for the rollback (section 4.4). |
| The snippet `git merge-base --is-ancestor "$COMMIT" origin/main` for a `commit` input | `docs/deploy-cloud-run.md:424` | **KEEP** for a stage build from a commit. For a release by tag the shared action takes over (section 4.3). |
| "What the Environment rule gates: the ref that STARTED the run, not the code deployed"; "a group keeps one pending run" | `DECISIONS.md:316` (lines 329-330) | **REUSE** as the stated reasons for the on-main check and for the concurrency note in 4.1. |

## 4. What a caller's deploy workflow must offer

### 4.1 The contract

1. `on: workflow_dispatch` with the inputs `tag` and `commit` (both required, strings). No `release`
   trigger, no `workflow_run` trigger, no trigger that fires on a tag push. A push trigger for other
   purposes names its `branches`. No other workflow file starts on the release or the tag and calls
   this one.
2. **The release gate lives in its own workflow file**, started by the tag push as today. The plan
   stage needs a successful `release-gate` check run on the TAGGED commit (fact 13), and a run of the
   deploy workflow on the tag ref is refused (P4). A repo whose gate is a job inside the deploy
   workflow splits it out first. What the gate may sign in with after N10 step 3 is question Q5.
3. `run-name: Deploy ${{ inputs.tag }}`, the config's `deploy_run_name`
   (VERIFIED the rule: `actions/release-flow/releaseflow/config.py:126-129`).
4. A first job, `source`, with `contents: read` only, in no Environment and with no `id-token`. It
   runs `actions/release-source`, which refuses unless: the inputs have the right shape; the run's own
   ref is the base branch; the tag exists and is annotated; it resolves to the `commit` input; that
   commit is on the base branch. Outputs: `commit` and `image_tag` (`sha-` plus the first 12).
5. Every job that signs in `needs: source`, names the Environment, and uses the commit from the
   output, never `github.sha` or `github.ref_name`: on this run those are the head of `main` and
   "main" (section 5).
6. The image is the image of that commit: built from `checkout_ref: <commit>` under `image_tag`, or
   reused or promoted if it exists, and the release tag is added to that digest. **Nothing else writes
   the `vX.Y.Z` image tag onto another digest**: if a gate on the tag push labels an image `vX.Y.Z`
   and that is not the digest of `sha-<12>`, the deploy refuses after the Release is public (fact 16).
7. **The service reports its commit**: the health response of an image service, or a small JSON file
   of a site, carries the 40-character sha of the commit it was built from (section 3.4).
8. A `concurrency` group for the deploy, without cancel. Know its limit: a group keeps ONE pending
   run, and a third start cancels the second (VERIFIED `DECISIONS.md:329`, from GitHub's documentation).
   If a hand deploy is running and a person starts another while a release waits, the release's run
   is cancelled; release-publish re-runs a cancelled run (fact 7), which then cancels the person's.
   **Do not start a deploy by hand while a release runs.**

```yaml
name: Deploy
run-name: Deploy ${{ inputs.tag }}
on:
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
permissions:
  contents: read
concurrency:
  group: deploy-production
  cancel-in-progress: false
jobs:
  source:                       # no Environment, no id-token: this job cannot sign in
    runs-on: ubuntu-latest
    outputs:
      commit: ${{ steps.s.outputs.commit }}
      image_tag: ${{ steps.s.outputs.image_tag }}
    steps:
      - id: s
        uses: Just-Git-Dev/reusable-workflows/actions/release-source@vX.Y.Z
        with:
          tag: ${{ inputs.tag }}
          commit: ${{ inputs.commit }}
  build:
    needs: source
    permissions: {contents: read, id-token: write, deployments: write}
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/deploy-cloud-run.yml@vX.Y.Z
    with:
      build_only: true
      reuse_existing_image: true
      github_environment: production
      checkout_ref: ${{ needs.source.outputs.commit }}
      image_tag: ${{ needs.source.outputs.image_tag }}
      release_tag: ${{ inputs.tag }}
      require_semver: false
      # project, registry, account: as in docs/deploy-cloud-run.md
  # deploy: needs build, same Environment, deploys the digest that build reports
```

The example is built from inputs that exist (VERIFIED `.github/workflows/deploy-cloud-run.yml:63-77`,
`:427`, and the pattern at `docs/deploy-cloud-run.md:396-450`). It was not run.

### 4.2 What the check does not do

- **It does not replace the narrowing of the account.** The check sits in the workflow file on `main`.
  It does nothing against a workflow on another branch that signs in as the release account directly,
  which works for as long as the account carries a whole-repo sign-in line (REPORTED by both consumers;
  VERIFIED in the access configs by the service-accounts plan, `plans/2026-12-22-service-accounts.md:1773-1780`).
  Only steps 2 to 4 of N10 close that.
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
- It has six refusals. Each needs a negative control. A snippet in a page cannot be tested here.
- The plan-stage check P6 can recognise a call of the action. It cannot recognise a snippet.
- This repo already has the pieces: `check-release-gate` resolves a tag to its commit through the API
  and fails closed (VERIFIED `docs/check-release-gate.md:7`, `:63`). The new action reads the tag
  ref, the tag object, the head of the base branch, and the compare of THAT head's sha against the
  commit. Reading the branch as `refs/heads/<branch>` first means a tag that happens to be named like
  the branch cannot change the answer. It uses the job's `GITHUB_TOKEN` with `contents: read` and
  clones nothing.

The snippet would be the shortcut. It is named here as such and not taken.

Rules for the action: inputs reach the script only through `env:`, never inside `run:`; no
third-party action; `shell: bash` on every step; no secret; no output other than the two named.

### 4.4 Rolling back

- **To a version released after the move:** start the deploy workflow on `main` with that tag and its
  commit. The image under `sha-<12>` exists and is reused; the release tag is already on it.
- **To a version released BEFORE the move:** the form above does not work. Its image carries the
  `vX.Y.Z` tag and no `sha-...` tag, so the build would make a new digest and the release tag would
  be refused (fact 16); an old lightweight tag fails S4; and re-running the old run is refused by the
  Environment once `v*` has left the rule, and impossible after 30 days. Use `rollback-service`, or the
  prebuilt-image input of the deploy workflow, with the existing image by digest, started on `main`
  (fact 16). **Each service repo tests this once before `v*` leaves its Environment's rule.**

## 5. Other workflows here that test for a tag ref, or assume one

Searched: `refs/tags`, `ref_type`, `GITHUB_REF`, `GITHUB_REF_NAME`, `github.ref`, `github.ref_name`,
`github.event.release`, `head_branch`, `event=release`, `release: published` in `.github/workflows`,
`actions` and `scripts` (tests left out): 50 lines in 27 files examined. Pages were searched for the
first four and the last: 12 lines.

| where | what it does | effect on a run started on `main` with a tag input |
|---|---|---|
| `.github/workflows/deploy-cloud-run.yml:322`, `:398` | the image tag falls back to the ref name when `image_tag` is empty | the tag would be "main"; with `require_semver` (default true, `:73-77`) the run is refused. The caller MUST pass `image_tag` |
| `.github/workflows/deploy-cloud-run.yml:427` | checks out `checkout_ref`, else the image tag | the caller MUST pass `checkout_ref` = the commit, or the head of `main` is built. Refusal D6 catches the mistake at the end |
| `.github/workflows/deploy-cloud-run.yml:590-603` | never moves a release tag | section 4.1 item 6 and section 4.4 |
| `.github/workflows/promote-image.yml:321` | the target tag falls back to `GITHUB_REF_NAME` | the caller MUST pass `target_tag` |
| `.github/workflows/deploy-cloudflare-worker.yml:224-229` | the ref falls back to the ref name; `require_semver_ref` refuses a non-version | the caller MUST pass `ref` = the tag |
| `.github/workflows/deploy-cloudflare-worker.yml:239` and the 2026-12-17 decision (`DECISIONS.md:316`) | `watch_paths` compares with the previous version tag | unchanged by the trigger; its known gap stays; not this plan |
| `.github/workflows/deploy-cloudflare-pages.yml:111`, `:221` | has a `ref` input and checks it out | works; the caller passes the commit |
| `actions/release-flow/releaseflow/publish.py:135`, `:140-143` | waits for a release-event run on the tag ref | THIS change |
| `actions/release-flow/releaseflow/resolve.py:80-85` | an untitled run counts as its ref if the ref is a version; an untitled dispatch on a branch fails the next plan | a moved repo without `run-name` breaks the NEXT release at plan. P3 catches it earlier |
| `.github/workflows/release-plan.yml:598`, `:625`; `docs/check-release-gate.md:7`, `:19` | the service's `release-gate` check run is looked up on the tagged COMMIT | not changed. It is why the gate must stay its own tag-started workflow (section 4.1 item 2), and why question Q5 exists |
| `.github/workflows/ci.yml:191` | this repo's own release check on its own tags | none |
| eleven "runs only on refs/heads/main" guards (`.github/workflows/repos-create.yml:65-73` was read; the other ten carry the same `REF: ${{ github.ref }}` line and are INFERRED to do the same) and `actions/env-up/doctor-github.sh:12-13` | refuse any ref but `main` | none: they already assume `main` |
| the remaining hits: `scripts/workflow_preflight.py`, `scripts/stamp_version.py`, `scripts/hookaudit.py`, `scripts/laptop_status.sh`, the tag listing in `validate.py` and `guard.py`, the concurrency groups and badge branch of `ci-go.yml` and `ci-node.yml` | resolve pins, list tags or name a group | none |
| pages: `docs/PLATFORM.md:249`, `docs/deploy-cloudflare-pages.md:163`, `:172`, `docs/deploy-cloud-run.md:268`, `:444`, `docs/publish-r2-artifact.md:169`, `docs/promote-image.md:189`, `docs/TESTING-STANDARD.md:519` | caller examples that test `startsWith(github.ref, 'refs/tags/v')` or pass `github.ref_name` as the version | a caller that copies them onto a main-started run deploys "main" or skips the job. U2 adds the tag-input form beside each; the tag-push form stays valid for repos that have not moved |

## 6. Semver class

**Minor.** By the repo's rule a major is "a new required input, a removed input, a changed default, or
a behaviour change on a destructive path", or a newly needed permission (VERIFIED `README.md:202-206`,
`docs/workflow-contract.md:601-603`). The critic checked the same lines and agrees.

- No workflow input is added, removed or changed. The object form of `deploy_workflow` is optional;
  the string form means what it meant.
- No permission is newly needed (section 3.8). The Deployments proof was dropped for this reason.
- The destructive path, the publish, changes only for a service that opted in. So do the fifth status
  and the re-run that finishes a release.
- New things with no effect on a caller that does not use them: one CLI command and one plan-stage step
  that reads nothing unless a service is in dispatch mode (T58), one action.

## 7. Work units

Order: documents, then the test double, then red tests, then the build. No two units of one wave own
the same file. Every brief says: never run `git checkout`, `restore`, `stash`, `reset` or `clean`; no
consumer name in any file; return STATUS, FILES, the test names with red or green, and what was not
verified. Tests run in this repo's CI (public repo), not on the laptop; a red test is confirmed red by
its CI job on the branch before the build wave starts.

### Wave 1: documents (`builder` per unit; then a fresh agent reviews them against this plan)

| unit | files owned | content |
|---|---|---|
| U1 | `docs/release-flow.md`, `docs/release-publish.md`, `docs/release-plan.md` | the object form of `deploy_workflow`; stage 4 in both modes; "Four writes, no more"; the narrowed re-run rule and "Re-run FAILED jobs"; the five statuses; sections 3.7 and 3.9 as tables; what the commit proof proves and what it does not; section 3.5's "does not catch" column; "Where not to adopt" reworded; "bump all four pins, then change the key" |
| U2 | `docs/release-source.md` (new), `docs/deploy-cloud-run.md`, `docs/deploy-cloudflare-pages.md`, `docs/deploy-cloudflare-worker.md`, `docs/promote-image.md`, `docs/publish-r2-artifact.md`, `docs/rollback-service.md`, `docs/PLATFORM.md` | the action's page with section 4 (contract, limits, concurrency, rollback); beside each tag-ref example of section 5 the tag-input form |
| U3 | `DECISIONS.md`, `README.md`, `TODO.md` | the decision entry (supersedes the 3-call allowlist, narrows the re-run rule, names N10, the second input, the rejected shortcuts); the action in the README list; TODO lines: release mode still says "not published" when a PATCH answer is lost; `download` services in dispatch mode; a re-run that could publish the later drafts |

### Wave 2a: the test double, alone

| unit | file owned | content |
|---|---|---|
| U4 | `actions/release-flow/releaseflow/fake_github.py` | new routes only: the dispatch, a run by id, the run list with `head_sha`, `event` and `created`, a workflow's state, a repo's default branch, a directory listing. Today's routes do not change. Lands first so that no test of wave 2b is red for the wrong reason |

### Wave 2b: red tests (each must fail for the stated reason before wave 3)

**U5, `actions/release-flow/releaseflow/test_gh.py`**

| test | expected result |
|---|---|
| T1 `test_allowlist_is_exactly_these_four` (replaces "three") | `gh.ALLOWED_CALLS` equals today's three strings plus the pinned text of section 3.3 |
| T2 `test_dispatch_allowed_only_exactly` | a client built for (owner, core, deploy.yml, main) sends exactly one POST with the body of section 3.3 and returns the run id |
| T3 `test_dispatch_body_variants_are_refused` | W1, nothing sent: ref `v1.0.0`; ref `refs/heads/main`; empty ref; inputs `{}`; only `tag`; a third input; tag `main`; commit of 39 characters; no `return_run_details`; `return_run_details: false`; an extra top-level key |
| T4 `test_dispatch_path_and_method_variants_are_not_in_the_allowlist` | "not in the allowlist", nothing sent: a numeric workflow id; a query string; a slash in the file part; method PUT |
| T5 `test_dispatch_is_bound_to_the_clients_target` | W3 for another repo, another file and another branch; a client built without a target refuses every dispatch |
| T6 `test_dispatch_without_run_id_raises` | a 204, and a 200 without an integer `workflow_run_id`, each raise W2 |
| T7 `test_check_dispatch_sends_nothing` | the dry check returns the same refusals as T3 and T5 and the fake saw no request |

**U6, `actions/release-flow/releaseflow/test_config_options.py`**

| test | expected result |
|---|---|
| T8 `test_string_form_means_release` | a string gives file = the string, start = `release`, no commit proof |
| T9 `test_object_form_dispatch_is_accepted` | file, start and commit are kept; another service of the same file stays in release mode; `{"file", "start": "release"}` equals the string |
| T10 `test_object_form_refusals` | C1 for: an unknown key; start `tag`; no `file`; a list |
| T11 `test_dispatch_with_a_version_shaped_base_branch_is_refused` | C2 |
| T12 `test_dispatch_needs_a_commit_proof` | C3 for: no `commit`; pages without `commit.url`; image with a `commit.url` that is not the `health_url` |
| T13 `test_download_cannot_dispatch` | C4 |

**U7, `actions/release-flow/releaseflow/test_publish.py`** (dispatch mode unless said otherwise)

| test | expected result |
|---|---|
| T14 `test_dispatch_happy_image` | `published+live`; writes are exactly the PATCH and one dispatch; the health response carried the manifest's sha |
| T15 `test_dispatch_reads_its_own_run_not_a_lookalike` | a second run with the same title, branch and event exists and is finished; ours is still running; the result follows ours, and the lookalike's id is never requested by id |
| T16 `test_dispatch_4xx_is_published_not_started` | for 403, 404, 422: status `published-not-started`, text N1 with D1 and the hint of that code; one POST |
| T17 `test_dispatch_5xx_or_network_error_is_unconfirmed_and_never_resent` | D2; exactly one dispatch in the writes |
| T18 `test_dispatch_2xx_without_run_id_is_unconfirmed` | D2 naming the missing id |
| T19 `test_dispatched_run_with_wrong_event_or_branch_stops` | D3 with the values found |
| T20 `test_dispatched_run_with_wrong_title_stops_at_completion` | a successful run titled `Deploy main` gives D3 |
| T21 `test_dispatch_failed_run_is_rerun_then_live` | one dispatch, one `rerun-failed-jobs` on the dispatched id, live |
| T22 `test_dispatch_three_attempts_then_failed_with_count` | one dispatch, two re-runs, today's "after 3 attempts (retries exhausted)" |
| T23 `test_dispatch_deadline_is_shared_across_attempts` | a re-run after a long first wait gets only the rest |
| T24 `test_refused_before_the_patch_when_a_run_exists_on_the_tag_ref` | `not published`, P4, no write |
| T25 `test_refused_before_the_patch_when_the_workflow_is_not_active` | `not published`, P9, no write |
| T26 `test_refused_before_the_patch_when_the_client_would_refuse_the_dispatch` | `not published` with the client's text, no write |
| T27 `test_second_deploy_run_is_detected` | D4 for each: a release-event run on the tag; a `workflow_run` run on main; a second dispatch run. A push run on main in the same window does NOT trigger it |
| T28 `test_second_run_check_unreadable_is_a_warning` | five 5xx on that read: still `published+live`, detail D5 |
| T29 `test_run_not_readable_right_after_the_start` | two 404 then the run: live. Five 404 in a row: `published-deploy-failed` naming HTTP 404 |
| T30 `test_service_reporting_another_commit_is_not_live` | run green, health UP, commit field holds the head of main: `published-deploy-failed`, D6 with both values |
| T31 `test_commit_field_missing_or_malformed_is_not_live` | D6 "reports no commit"; an 11-character prefix is refused, a 12-character prefix of the right sha passes |
| T32 `test_pages_commit_proof_by_url` | a pages service is live only when the JSON at `commit.url` holds the sha; D6 otherwise |
| T33 `test_one_502_on_the_reread_after_the_patch_is_tolerated` | live; one PATCH |
| T34 `test_reread_failing_five_times_is_published_not_started` | status `published-not-started`, text N1 exactly, no dispatch |
| T35 `test_patch_without_answer_and_release_public_goes_on` | live; exactly one PATCH and one dispatch |
| T36 `test_patch_without_answer_and_release_still_draft` | `not published`, text N3, no dispatch |
| T37 `test_patch_without_answer_and_release_unreadable` | `published-postcheck-failed`, text N4, no dispatch |
| T38 `test_tag_moved_after_the_patch_starts_nothing` | `published-postcheck-failed`, text N2, no dispatch |
| T39 `test_client_refusal_during_dispatch_is_a_status_not_a_traceback` | a `Refused` raised by the client ends as `published-not-started` with its text |
| T40 `test_rerun_public_release_without_a_run_starts_one` | attempt 2: one dispatch, NO PATCH in the writes, live |
| T41 `test_rerun_takes_the_one_existing_run` | attempt 2, one dispatch run for the tag since `published_at`: no write at all; live only if the commit proof holds |
| T42 `test_rerun_with_several_runs_refuses` | R1 text with the ids, nothing sent; also for one finished run with another title |
| T43 `test_rerun_of_a_draft_is_refused_as_today` | today's text, exit 2, no write |
| T44 `test_rerun_with_a_moved_tag_starts_nothing` | N2, nothing sent |
| T45 `test_rerun_with_a_run_on_the_tag_ref_starts_nothing` | P4, nothing sent |
| G1 `test_release_mode_sends_what_it_sent_before` (guard) | for a string `deploy_workflow` the fake's full request log equals a list pinned from today's code |
| G2 `test_time_budget_is_unchanged` (guard) | `DEPLOY_TIMEOUT_S == 2695` and `WORST_CASE_S == 3000` |
| G3 `test_release_mode_rerun_is_refused_as_today` (guard) | attempt 2 in release mode: today's text, exit 2, no request |

**U8, `actions/release-flow/releaseflow/test_deploy_start.py` (new) and the command's cases in `actions/release-flow/releaseflow/test_flow_commands.py`**

| test | expected result |
|---|---|
| T46 `test_all_good_passes_and_counts` | exit 0 and `deploy-start: examined 2 service(s) in dispatch mode, 0 failure(s)` |
| T47 `test_release_or_workflow_run_trigger_at_the_tagged_commit_is_refused` | P1 for `on: release`, the list form, the mapping form, and `workflow_run` |
| T48 `test_missing_dispatch_inputs_on_base_are_refused` | P2 for: no `workflow_dispatch`; no inputs; `tag` without `commit`; `commit` without `tag` |
| T49 `test_run_name_not_from_the_input_is_refused` | P3 for no `run-name` and for `run-name: Deploy` |
| T50 `test_existing_run_on_the_tag_ref_is_refused` | P4 with the run id and its event |
| T51 `test_unreadable_or_invalid_file_fails_closed` | P5 for HTTP 404 and for invalid YAML |
| T52 `test_workflow_not_wired_to_release_source_is_refused` | P6 for: no use of the action; the action without `inputs.commit`; a job with `id-token: write` (job level, and inherited from the workflow level) that does not need the source job |
| T53 `test_another_file_that_calls_the_deploy_workflow_is_refused` | P7 for a second file with `on: release`, with `workflow_run`, and with a push that names `tags`, each calling the deploy file by `uses:`; a file that calls it from `workflow_dispatch` only passes |
| T54 `test_base_branch_is_not_the_default_branch` | P8 |
| T55 `test_workflow_not_active` | P9 for `disabled_manually` |
| T56 `test_failures_are_collected` | two bad services give two FAIL lines, exit 1, the count says 2 |
| T57 `test_command_builds_no_writer_and_needs_only_the_read_token` | runs with the read token alone; with a write token set the fake still sees no write |
| T58 `test_no_service_in_dispatch_mode_reads_nothing` | exit 0, `examined 0 service(s)`, the fake saw no request at all |
| T59 `test_publish_on_a_second_attempt_routes_by_mode` | attempt 2: a dispatch-mode service reaches the resume path; a release-mode service gets today's refusal |

**U9, `tests/run_release_source_tests.py` (new), with its `Makefile` target and its step in `.github/workflows/ci.yml`** (in this unit, so the tests are seen red in CI before the action exists), against a fake API in the style of `tests/run_check_release_gate_tests.py`

| test | expected result |
|---|---|
| T60 `happy_path` | exit 0; outputs `commit=<40 hex>` and `image_tag=sha-<first 12>`; also when the commit IS the head of the branch |
| T61 `input_shape` | S1 for tag `main`, `v1.2`, `1.2.3`, `v1.2.3 x`, a value with `$(...)`, an empty value; and for a commit of 39 characters or with an upper-case letter; the fake API saw no request |
| T62 `run_ref` | S2 for `refs/tags/v1.0.0`, `refs/heads/feature`, and `refs/tags/main` |
| T63 `tag_missing` | S3 on a 404 for the tag ref; any other API error fails with the status, never passes |
| T64 `tag_lightweight` | S4 when the ref's object is a commit |
| T65 `commit_not_on_branch` | S5 for compare status `ahead` and `diverged`; the compare is asked with the branch head's sha, read from `refs/heads/<branch>` |
| T66 `tag_is_another_commit` | S6 when the tag resolves to a commit other than the input, though that commit is on the branch |
| T67 `action_shape` | every `run:` has `shell: bash`; no `${{ inputs.` inside a `run:`; no third-party `uses:`; exactly the outputs `commit` and `image_tag` |

**U10, `tests/release_flow_workflows/test_workflow_shape.py`**

| test | expected result |
|---|---|
| T68 `test_plan_runs_deploy_start_with_the_read_token_after_pyyaml` | in the plan stage's resolve job a step runs `release-flow deploy-start` after the PyYAML step; its env holds the read token and no write token; the six publish slots still mint exactly `contents: write` and `actions: write` |

68 red tests (T1 to T68), 3 guards (G1 to G3).

### Wave 3 and 4: the build

| unit | wave | files owned | depends on | makes green |
|---|---|---|---|---|
| U11 | 3a | `actions/release-flow/releaseflow/gh.py` | U5 | T1 to T7 |
| U12 | 3a | `actions/release-flow/releaseflow/config.py`, `actions/release-flow/releaseflow/ci.py` (public name for the loader only), `actions/release-flow/releaseflow/deploystart.py` (new), `actions/release-flow/releaseflow/release_flow.py` (the `deploy-start` command and its help text) | U6, U8 | T8 to T13, T46 to T58 |
| U13 | 3a | `actions/release-source/action.yml`, `actions/release-source/resolve.sh` (new) | U9 | T60 to T67 |
| U14 | 3b, after U11 and U12 | `actions/release-flow/releaseflow/publish.py`, and `actions/release-flow/releaseflow/release_flow.py` after U12 has finished with it (the routing of a second attempt, the client built with its target) | U7, U8 | T14 to T45, T59, G1 to G3 |
| U15 | 4 | `.github/workflows/release-plan.yml` (the step), `.github/workflows/release-publish.yml` (comments only: the header at lines 18-20 and the six "retry: ONLY rerun-failed-jobs" comments now name the dispatch), `catalog.json` (regenerated if it changes) | U12, U14 | T68, and the whole suite |

Agents: `builder` for every unit; the `critic` reviews the diff of U11, U14 and U15 (the write surface)
before the release. The version stamp and the tree hash of `actions/release-flow` are written by the
release process, not by a unit.

## 8. Rollout, and the way back

0. **Probe, decided by the dispatcher, not an owner question.** One dispatch of this repo's CI workflow
   on a branch that is NOT `main`: the branch of this work, at a moment it has no CI run in progress.
   The CI's concurrency group is per ref and cancels the run in progress on the same ref
   (VERIFIED `.github/workflows/ci.yml:31-33`), so a dispatch on `main` could cancel a CI run of `main`;
   on the work branch it can only meet that branch's own run. The workflow takes no dispatch input
   (VERIFIED `.github/workflows/ci.yml:21-22`). Expected: HTTP 200 and a `workflow_run_id`. Full, then
   short (run inside the repo):
   `gh api -X POST -H 'X-GitHub-Api-Version: 2022-11-28' repos/Just-Git-Dev/reusable-workflows/actions/workflows/ci.yml/dispatches -f ref=<work branch> -F return_run_details=true`
   `gh api -X POST repos/{owner}/{repo}/actions/workflows/ci.yml/dispatches -f ref=<work branch> -F return_run_details=true`
   A 204 stops the plan: section 3.4 has no basis. Limit: this uses a person's token; the first call
   with an App installation token is the pilot's.
1. **Release here.** Waves 1 to 4, critic, merge, the owner says "release". A minor.
2. **The pilot (settled by the owner on 2026-12-23 with the answer to N10): one service repo, the api
   service, of the consumer whose service repos asked for this order.** Its release gate is already a
   workflow of its own (REPORTED). Done by that consumer's session.

   **What the pilot needs before it can start** (each REPORTED item is checked by that session first):
   - this repo's release, and all four release-flow pins of its root repo on it, the config still in
     the string form; one rehearsal green (proves nothing regressed);
   - the service's health response carries the commit it was built from (section 4.1 item 7). Not
     known today. Without it the config is refused (C3);
   - nothing but the deploy workflow puts the `vX.Y.Z` tag on an image, or it lands on the same digest
     as `sha-<12>` (it reported that "image labelling must move");
   - its deploy today promotes the head of `main` when started from `main`, and has gates that test
     for `refs/tags/` (both REPORTED): both read the action's output and the inputs after the change;
   - the side jobs of its deploy workflow that sign in (REPORTED: they name no Environment today) get
     `needs: source` now; their Environment is N10 step 2;
   - `base_branch` is the repo's default branch; the deploy workflow is active; no other workflow file
     starts on the release or the tag and calls it; the Environment's rule allows `main` AND `v*`;
   - the rollback to a version from before the move is tested once (section 4.4).

   Then, each step safe to repeat:
   a. The service repo's deploy workflow on `main` takes the form of section 4 and drops the release
      trigger, in ONE commit, call it X.
   b. In the root repo, a PR of its own (not a release PR) writes the object form for that service. It
      merges after the last release that lists a tag before X and before the first that lists a tag
      at or after X.
   c. One rehearsal with a real manifest: "examined 1 service(s) in dispatch mode, 0 failure(s)".
   d. **The proof: one real release.** Read back from GitHub and from the service, not from the green
      tick: the slot reports `published+live`; the deploy run has event `workflow_dispatch`, branch
      `main`, title `Deploy <tag>`; the service reports the manifest's commit; the run list of the
      deploy workflow holds no run on the tag ref and no second run since the publish.
   e. Refusals shown live, none of which publishes anything or creates a tag: a rehearsal whose
      manifest lists a tag from before X gives P1; a hand start of the deploy workflow on `main` with
      an existing release tag and the commit of ANOTHER release gives S6 before any sign-in; a hand
      start with tag `main` gives S1. S5 (a tag on unmerged code) is proven in the action's tests and,
      if wanted, in a scratch repo of this organisation, never by a version tag on unmerged code in a
      production repo: that tag would start the tag-triggered gate with the release account and would
      then block the next release as "not the newest version tag"
      (VERIFIED `actions/release-flow/releaseflow/validate.py:118-120`).
3. **The rest.** That consumer's other service repos one by one, then the second consumer. **The second
   consumer has one more step first:** its release gate is a job inside the deploy workflow, started
   by the tag push, in two service repos (REPORTED). It moves the gate into its own workflow file
   before step a; otherwise P4 refuses every release, or the plan stage finds no gate check on the
   tagged commit. Steps 2 to 4 of N10 belong to the service-accounts plan and follow one green release
   per repo; step 3 waits for the answer to Q5.
4. **The way back, per service.** (1) If `v*` has left the Environment's rule, put it back. (2) The
   service repo restores the release trigger on `main`, commit Y. (3) The root repo writes the string
   form again before the next release that lists a tag at or after Y. Tags between X and Y can only be
   released in dispatch mode (P1 refuses them otherwise, at plan, with nothing written).
5. **The way back for this repo.** Release mode is untouched (G1, G3), so a fault in dispatch mode is
   fixed by a patch release. Going back to an OLDER pin while a service is in the object form is
   refused by the old version itself, in every stage, before any write (section 3.1): the operator is
   told to put the string form back first.

## 9. Open questions for the owner

Settled, and no longer asked: where a project says a service has moved (the config, section 3.1); the
pilot (section 8, step 2); the probe (the dispatcher's call, step 0). **Told, not asked:** the dispatch
carries two inputs, the tag and the commit, where N10 says "the tag as an input"; and a moved service
must report its commit.

**Q2. A service repo already dropped its release trigger, but the root repo still has the string form.
Should the plan stage say so?**
Today that release is published, waits 45 minutes for a run that never comes, and its version is
burned. Refusing it is out: a new refusal for callers who changed nothing is a major by this repo's
rule.
- B. Warn. The plan stage also reads the deploy workflow of services in release mode and prints a
  warning in the run summary. It never fails on it, and a read error says "could not check".
- C. Do nothing. A repo that has not moved causes no new request at all.
Recommendation: **B**. The cost is one more read per service at plan and a warning that someone must
read; the gain is a chance to stop before a production version is burned.
Blocks: one test and one branch in U12. Nothing else.

**Q5. After the release account is narrowed (N10 step 3), what may a release gate sign in with?**
Both consumers reported that their gate starts on the tag push and signs in to the cloud; one has it
inside the deploy workflow, the other as its own workflow. The plan stage needs the gate's check run
on the TAGGED commit (fact 13). After step 3 a run on a tag ref cannot sign in as the release account,
and a run started on `main` reports on the head of `main`, not on the tagged commit.
Example: tag `v1.4.0` sits three commits behind the head of `main`. A gate started on `main` puts its
check on the head; the plan stage looks at the tagged commit and finds none.
- A. The gate runs on every push to `main`, inside the Environment, so its check exists on a commit
  before that commit is tagged. Needs every tagged commit to have been the head of a push.
- B. The gate keeps the tag push and gets its own narrow account that can push an image but cannot
  deploy or read a production secret. An exception to "no sign-in from tags" that must be named.
- C. This repo's gate check learns to accept a gate run started on `main` for a tag. New work here,
  its own plan.
Recommendation: **A where the gate only builds and tests, and ask both consumers what their gate needs
the cloud for before choosing.** It needs no exception and no new code here. C is the fallback if a
consumer tags commits that were never the head of a push.
Blocks: N10 step 3 for every repo whose gate signs in. It does NOT block this release or the pilot:
until step 3 the gate signs in as today.

## 10. Not verified

- That GitHub returns the run id live (section 3.3), and that it does so for an App installation
  token. DOC only.
- That a main-only Environment refuses a run on a tag ref. From N10 and GitHub's model.
- That a run just created can answer 404 for a moment; whether a queued run already shows its final
  title; that a run created a minute earlier is always in the list (sections 3.4, 3.6). INFERRED.
- That `rerun-failed-jobs` keeps the inputs of a dispatched run; that "Re-run failed jobs" on the root
  run reuses the outputs of the jobs that succeeded and can still download the manifest artifact
  (section 3.6). INFERRED from GitHub's model; the first is half stated on the page.
- That the App's installation holds "Actions: read and write" (section 3.8). INFERRED from the mint.
- Everything marked REPORTED: what the consumers' workflows do today, where their gates live, whether
  their services can report a commit, how many repos are affected.
- H9's own text; only its mention in the 2026-10-13 plan was found.
- That `workflow_run` runs are on the default branch: the events page lists "Last commit on default
  branch" for that event; I read the table row, not a live run.
- Ten of the eleven "main only" guards of section 5 were not read; they carry the same line as the
  one that was.
- No test suite was run and nothing was built. The critic's run of today's loader on the object form
  was not repeated by me; the code that refuses it was read (fact 15).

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

No finding was refused. Two were taken further than proposed (H1: the re-run; H2: the proof from the
service), on the coordinator's instruction. One proposed fix was not taken as written: for H1 the
critic proposed wording only; a text alone leaves a public Release that nothing can finish.
