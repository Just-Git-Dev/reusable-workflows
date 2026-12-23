# release-publish starts the deploy on main (N10)

Date: 2026-12-23. Status: PLAN, not built. Repo: reusable-workflows (public). Written against v8.5.0
(`.github/workflows/release-publish.yml:75`).

**Controlling document.** The owner's answer N10 in `plans/2026-12-22-service-accounts.md` section 15b
(line 1773) decides WHAT: a production Environment allows `main` only, and a release by tag starts
the deploy from `main` with the tag as an input. Where the release-flow pages say something else
("Three writes, no more", `docs/release-flow.md:299`; "do not adopt when deploys are not triggered by
`release: published`", `docs/release-flow.md:889`), N10 wins and those pages are changed first (unit U1).

**How to read the marks.** VERIFIED = read in this repo today, with `path:line`. DOC = GitHub's
documentation, fetched 2026-12-23, with the URL. REPORTED = said by a consumer's session, not checked by
us. INFERRED = my reasoning, not observed. Nothing here was run live: no workflow was started.

**Naming.** This repo is public. No consumer, service repo or cloud project is named. "A service repo"
is one deployable repo of a consumer; "the root repo" is the consumer's repo that calls the release flow.

## 1. Decision summary (one screen)

1. **Opt-in, per service, in the config file.** A service entry in `releases/services.json` gains
   `"deploy_start": "dispatch"`. Absent, or `"release"`, is today's behaviour, byte for byte. No new
   workflow input. Reason: the deploy wiring of a service already lives only in that file
   (VERIFIED `actions/release-flow/releaseflow/config.py:3`), it is read from the root repo's base branch and a release PR cannot
   change it (VERIFIED `docs/release-flow.md:382`). Open question Q1 keeps the other form on the table.
2. **One new write, bound exactly.** After the publish and its re-read, release-publish sends
   `POST repos/{o}/{r}/actions/workflows/{deploy_workflow}/dispatches` with the body exactly
   `{"ref": "<base_branch>", "inputs": {"tag": "vX.Y.Z"}, "return_run_details": true}`. The write allowlist
   grows from three calls to four. This supersedes the "3-call write allowlist" kept on 2026-10-13
   (section 3.10). The token needs nothing new: `actions: write` is already minted for the re-run.
3. **No race, by construction.** The run is not searched for. GitHub's answer to the dispatch carries
   the run id (DOC, section 3.3), and release-publish reads that one run by id. If no id comes back,
   it refuses and never falls back to matching by title or time. That fallback is the shortcut, and it
   is rejected.
4. **A double start is refused three times.** At plan time, from the workflow file of the tagged
   commit (it must not start on the release event). Before the publish, from the run list (no run of
   the deploy workflow may exist on the tag ref). After the deploy, from the run list again.
5. **Verdict, retry and time budget do not change.** Same four statuses, same two re-runs of failed
   jobs, same shared deadline of about 45 minutes, same health or asset proof.
6. **The caller's `deploy.yml`** offers `workflow_dispatch` with one input, `tag`; sets
   `run-name: Deploy <tag>`; resolves the tag to its commit and checks that the commit is on `main`
   before any sign-in; deploys the image of that commit. The check ships as a shared action,
   `actions/release-source`, not as a snippet (section 4.3).
7. **Semver: minor** (section 6). 14 work units, 38 red tests, 3 guard tests (section 7).
8. **Rollout:** one live probe of the dispatch answer on this repo, release here, one pilot service
   repo of one consumer, one real release as proof, then the rest (section 8).
9. **Five open questions** for the owner (section 9). None blocks writing the documents and red tests.

## 2. How it works today

| # | Fact | Evidence |
|---|---|---|
| 1 | One job per service, `publish-1` to `publish-6`. A slot runs only if the verdict is ok, it is not a rehearsal, its repo is listed, and the slot before it succeeded or was skipped. | VERIFIED `.github/workflows/release-publish.yml:187`, `:304` |
| 2 | Each slot mints its own token for its one repo with `contents: write` and `actions: write`. The comment says the second is for the re-run only. The same two lines stand in all six slots. | VERIFIED `.github/workflows/release-publish.yml:281-282`, `:398-399`, `:515-516`, `:632-633`, `:749-750`, `:866-867`; pinned by `tests/release_flow_workflows/test_workflow_shape.py:386` and `test_workflow_tokens.py:135` |
| 3 | The slot runs `release-flow publish` once. A re-run of the root run is refused: `GITHUB_RUN_ATTEMPT` must be 1. | VERIFIED `.github/workflows/release-publish.yml:295`, `actions/release-flow/releaseflow/release_flow.py:593` |
| 4 | Before the only write that cannot be undone, the code re-checks: exactly one draft for the tag, and the tag is an annotated tag whose commit is the manifest's sha. Then `PATCH {"draft": false}`, then the same checks again. | VERIFIED `actions/release-flow/releaseflow/publish.py:238-239`, `:243`, `:247-251`, `:101-109` |
| 5 | The publish is the trigger. The code then looks for THE run in the list of the deploy workflow: event `release`, `head_branch` equal to the tag, `head_sha` equal to the manifest's sha, title exactly `deploy_run_name` with the tag. Two matches stop the publish. | VERIFIED `actions/release-flow/releaseflow/publish.py:135`, `:140-146` |
| 6 | A failed, cancelled or timed-out run gets `rerun-failed-jobs`, at most twice, never with under 10 minutes of budget left. All waits share one deadline, 2695 s. | VERIFIED `actions/release-flow/releaseflow/publish.py:35-36`, `:51`, `:60`, `:159-181`; decision `DECISIONS.md:846` |
| 7 | All writes go through one client that refuses everything outside three calls: create a draft, publish, re-run failed jobs. A test pins the three, and another test lists the dispatch endpoint among the refused calls. | VERIFIED `actions/release-flow/releaseflow/gh.py:3-9`, `:32-36`, `:129`; `actions/release-flow/releaseflow/test_gh.py:21`, `:44` |
| 8 | Reads while polling tolerate up to five 5xx or network errors in a row; a 4xx stops at once; a write is never sent twice. | VERIFIED `actions/release-flow/releaseflow/publish.py:83-98`; `docs/release-flow.md:280` |
| 9 | "Live" for the NEXT release is read from successful runs of the deploy workflow, events `release`, `push` and `workflow_dispatch`. A title `Deploy vX.Y.Z` decides first. A dispatched run with no version in its title fails the next plan. | VERIFIED `actions/release-flow/releaseflow/resolve.py:63-85` |
| 10 | The plan stage already proves that every listed sha is on the base branch (compare status `behind` or `identical`). | VERIFIED `actions/release-flow/releaseflow/validate.py:107-114` |
| 11 | The plan stage reads workflow files at a sha and parses them with PyYAML, in a job with a read-only token. The write jobs install nothing and parse no YAML, on purpose. | VERIFIED `actions/release-flow/releaseflow/ci.py:70-90`; `.github/workflows/release-plan.yml:456-458`, `:470-471`, `:122`; `docs/release-flow.md:249` |
| 12 | The config loader ignores keys it does not know on a service. | VERIFIED `actions/release-flow/releaseflow/config.py:166-233` (only named keys are read; no check on the key set of a service) |
| 13 | The pages tell a project not to adopt the flow unless its deploys start on `release: published`. | VERIFIED `docs/release-flow.md:889`, `:427` |

**What breaks after N10.** A run started by the release event has the tag as its ref (DOC:
https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows , event
`release`: "Tag ref of release"). An Environment that allows only `main` refuses its jobs (N10, VERIFIED
`plans/2026-12-22-service-accounts.md:1793` for the statement; GitHub's refusal itself is INFERRED, not
observed here). The run fails or never appears as a success, and fact 5 turns it into
`published-deploy-failed` after the Release is already public.

**Two findings from reconciling the documents with the code.**

- Section 15b says the token "already asks for `actions: write`". True (fact 2). But the code cannot
  use it for a dispatch: the allowlist refuses it and a test says so (fact 7). So this change is a
  change of the write surface, not only of the wait.
- Fact 5 proves the commit through `head_sha`. A run dispatched on `main` has the head of `main` as
  its `head_sha`, not the tagged commit. So that proof moves: release-publish proves the tag's commit
  before and after the publish (fact 4), and the caller's workflow must resolve the same tag (section 4).

## 3. The design

### 3.1 The opt-in

Per service, in `releases/services.json`:

```json
{"repo": "service-a", "kind": "image", "order": 1, "deploy_workflow": "deploy.yml",
 "deploy_start": "dispatch", "image": "service-a/app", "health_url": "https://example.test/health"}
```

| value | meaning |
|---|---|
| absent or `"release"` | today: the publish starts the deploy, release-publish waits for the run of the release event |
| `"dispatch"` | release-publish starts `deploy_workflow` on `base_branch` with the input `tag` |
| anything else | config error C1 (section 3.9) |

The input's name is fixed: `tag`. The branch is the config's `base_branch` (default `main`), the same
branch every listed sha was proven to be on (fact 10). The Environment of the service repo must allow
that branch. Services of one release may differ: each slot acts on its own service's value.

Why not a workflow input: it would repeat a per-service fact in a second place, in six jobs of a file
whose every edit is a security change (VERIFIED `.github/workflows/release-publish.yml:9`), and the
config file is already protected against a release PR (fact in the summary, item 1).

### 3.2 The sequence for a service in dispatch mode

| step | what | where | on failure |
|---|---|---|---|
| A | static check of the deploy workflow file (section 3.5, layer 1) | plan stage, new command `release-flow deploy-start`, read token | plan fails, nothing written |
| B | draft and tag checks, as today | publish, before the PATCH | `not published` |
| C | no run of the deploy workflow exists on the tag ref (layer 2) | publish, before the PATCH | `not published` |
| D | `PATCH {"draft": false}` and the re-read, as today | publish | as today |
| E | the dispatch (section 3.3), sent once | publish | `published-deploy-failed` |
| F | read the run by its id until it is completed; check what it is (section 3.4) | publish | `published-deploy-failed` |
| G | failed jobs are re-run as today, on that run id | publish | as today |
| H | no run was started by the release event (layer 3) | publish | `published-deploy-failed` |
| I | health or assets, as today | publish | as today |

The publish stays before the dispatch. The other order would deploy first and could leave a deployed
version whose Release is still a draft, and "not published" would stop meaning "nothing happened"
(VERIFIED meaning of the statuses: `actions/release-flow/releaseflow/publish.py:11-15`).

### 3.3 The exact call

```
POST https://api.github.com/repos/{owner}/{repo}/actions/workflows/{deploy_workflow}/dispatches
Accept: application/vnd.github+json        X-GitHub-Api-Version: 2022-11-28
{"ref": "main", "inputs": {"tag": "v1.4.0"}, "return_run_details": true}

200 OK
{"workflow_run_id": 123, "run_url": "https://api.github.com/repos/.../actions/runs/123", "html_url": "..."}
```

- DOC: https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event . The page
  lists the body parameter `return_run_details` ("Whether the response should include the workflow run
  ID and URLs"), status 200 "Response including the workflow run ID and URLs when return_run_details
  parameter is true" and status 204 "Empty response when return_run_details parameter is false".
- DOC: the OpenAPI description of API version 2022-11-28, the version this client sends
  (VERIFIED `actions/release-flow/releaseflow/gh.py:57`), contains `return_run_details` (3 matches in
  https://raw.githubusercontent.com/github/rest-api-description/main/descriptions/api.github.com/api.github.com.2022-11-28.json ).
- NOT VERIFIED live: nobody here has sent this call and seen the id come back. Rollout step 0 does.
- The token: "Actions" repository permission, write (DOC, same page). A GitHub App installation token
  is accepted (DOC, same page).
- `ref` may be a branch or a tag (DOC, same page). The client refuses a `ref` shaped like a version,
  so the old tag path cannot come back through this call.

The client's fourth allowed call, as the pinned text:

```
POST repos/{o}/{r}/actions/workflows/{file}/dispatches  body == {"ref": <branch>, "inputs": {"tag": <vX.Y.Z>}, "return_run_details": true}
```

The check refuses: a path whose workflow part is not a plain file name ending in `.yml` or `.yaml`
(no numeric id, no query, no slash); a body with any other key or a missing key; a `ref` that is not
a branch name by the config's own rule (VERIFIED the rule: `actions/release-flow/releaseflow/config.py:122-125`) or that looks
like `vX.Y.Z` or starts with `refs/`; `inputs` that is not exactly one key `tag` with a `vX.Y.Z` value;
`return_run_details` that is not the boolean true. A refused call never reaches the network, as for
the three calls of today (VERIFIED `actions/release-flow/releaseflow/gh.py:3-9`).

### 3.4 Which run it is

1. The id comes from the answer to the dispatch. A 2xx answer without an integer `workflow_run_id`
   (a 204, or a body without it) is refusal D2: the deploy may have started, nothing is sent again.
2. The run is read with `GET repos/{o}/{r}/actions/runs/{id}` (DOC:
   https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run ), every 15 s, inside the
   shared deadline of today.
3. On the first read that succeeds, the run must have `event == "workflow_dispatch"` and
   `head_branch == base_branch`. When it is completed, its `display_title` must be exactly
   `deploy_run_name` with the tag. The title is checked at the end, because whether GitHub shows the
   final `run-name` on a queued run is not known to me (INFERRED). Anything else is refusal D3.
4. `head_sha` is NOT checked: it is the head of `main` (section 2, second finding).
5. A 404 on the read by id counts as one more empty poll, under the same limit of five in a row.
   Reason: a run that was just created may not be readable at once (INFERRED, not observed; the limit
   makes a real 404 stop after about 75 s). Only this read gets that; every other 4xx stops as today.

No list is read to find the run, so a second run with the same title, started by a person at the same
moment, cannot be taken for ours. A test proves it with such a decoy (T9).

### 3.5 How a double start is prevented

The danger: the service's deploy workflow still starts on the release event, release-publish publishes
AND dispatches, and two runs deploy. Until `v*` has left the Environment's rule (step 4 of N10), the
second run would really deploy.

- **Layer 1, plan stage, static.** For each listed service in dispatch mode, `release-flow deploy-start`
  reads two files with the read token and the YAML loader the plan stage already has (fact 11):
  - the deploy workflow **at the tagged commit**: its `on:` must not name `release`, in any of the
    three forms (string, list, mapping). The release event runs the workflow of the tagged commit
    (DOC, events page, event `release`: "Last commit in the tagged release"), and a file at a fixed
    commit cannot change, so this reading still holds at publish time. Refusal P1.
  - the deploy workflow **at the head of the base branch**: `on.workflow_dispatch.inputs.tag` must
    exist (refusal P2) and the top-level `run-name` must be a string that contains `inputs.tag`
    (refusal P3). This file can change before the publish; the dispatch then answers 4xx (refusal D1).
  A file that cannot be read or parsed fails closed (refusal P5), as the CI check does
  (VERIFIED `actions/release-flow/releaseflow/ci.py:83-90`).
- **Layer 2, before the publish, from runs.** `GET .../actions/workflows/{file}/runs?head_sha=<sha>`
  (DOC: https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow ,
  parameter `head_sha`); any run whose `head_branch` is the tag is refusal P4. This catches a deploy
  workflow that starts on the tag PUSH: that run exists since the tag was pushed. It needs no YAML, so
  it runs in the write job, and it also runs at plan stage for an early answer.
- **Layer 3, after the deploy.** The same read once more; a run on the tag ref with event `release` or
  `push` is refusal D4 ("double start"). It can only fire if layer 1 was wrong, so it fails loudly. The
  read shares the deploy deadline, with the usual tolerance for 5xx; if it cannot be read, that is
  refusal D5, not a silent pass.
- **The root run cannot start a deploy twice.** A re-run never reaches the publish step (fact 3), and
  the dispatch is inside it. The dispatch is sent once and never retried (fact 8).
- **Not covered here:** two people starting the same deploy by hand. The caller's workflow sets a
  `concurrency` group for that (section 4.1).

### 3.6 Re-runs

| which re-run | what happens | basis |
|---|---|---|
| the root release run is re-run | refused before any write, as today | VERIFIED `actions/release-flow/releaseflow/release_flow.py:593` |
| release-publish re-runs the failed jobs of the deploy | same call as today, on the dispatched run's id; then the wait needs `run_attempt` above the old one, as today | VERIFIED `actions/release-flow/releaseflow/publish.py:172-181`, `actions/release-flow/releaseflow/gh.py:167` |
| ref and commit of that re-run | the same as the first attempt, so still `main` and admitted by the Environment | DOC https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs : "the same GITHUB_SHA (commit SHA) and GITHUB_REF (git ref) of the original event" |
| inputs of that re-run | the same `tag` | INFERRED from the same page; not observed |
| a person re-runs an old deploy run (a rollback) | the title still says the old version, and "live" is ordered by the start of the newest attempt, so the old version is live | VERIFIED `actions/release-flow/releaseflow/resolve.py:91-95` |

### 3.7 Partial failure across several services

Nothing new in the chain: the first slot that does not succeed stops every later slot (fact 1), nothing
is rolled back, a version that was published is burned (VERIFIED `docs/release-flow.md:303-304`).
New states of ONE service in dispatch mode, and what the operator does:

| state | status | detail says | by hand |
|---|---|---|---|
| refused before the PATCH (P4) | `not published` | which run exists on the tag ref | fix the service repo, new release PR |
| published, dispatch answered 4xx (D1) | `published-deploy-failed` | "deploy not started", the status code and what it usually means | fix the cause, then start the deploy workflow on `main` with the tag; the next release reads "live" from that run |
| published, dispatch outcome unknown (D2) | `published-deploy-failed` | "a deploy run may have started ... nothing was re-sent" | look for a run titled `Deploy <tag>` before starting one |
| published, run is not what was asked (D3) | `published-deploy-failed` | event, branch and title that were found | investigate the service's workflow |
| published, deployed, a second run found (D4) | `published-deploy-failed` | "double start", both run ids | remove the old trigger; check what the second run did |

Mixed releases work: service 1 in release mode and service 2 in dispatch mode each take their own path.

### 3.8 Permissions, per repo

| who | on which repo | needs | new? |
|---|---|---|---|
| the slot's token, App mode | the one service repo of the slot | contents write (publish), actions write (dispatch, re-run) | no (fact 2) |
| the App's installation | every service repo | the "Actions: read and write" permission granted to the App | INFERRED no: the mint asks for it today; not read from the App's settings |
| the token of token mode | every repo in `allowed` | "contents read/write, actions read/write and checks read" | no (VERIFIED `docs/release-flow.md:661`) |
| the plan stage's read token | the service repos | contents read (the workflow file), actions read (the run list) | no (VERIFIED `.github/workflows/release-plan.yml:456-457`) |
| the caller's `GITHUB_TOKEN` in the root repo | root repo | unchanged | no |
| `source` job of the service's deploy workflow | its own repo | `contents: read`, no Environment, no `id-token` | new job, caller side |
| every job that signs in | its own repo | the Environment whose rule allows `main`, `id-token: write` | N10 step 2, caller side |

So the change needs no permission a caller has not already granted. That is the basis of "minor".

### 3.9 Refusal messages

Texts are final wording for the tests; `<...>` parts are filled in. Each has a negative control (the
test named) and the happy path as its positive control.

| id | where | exact text | status or exit | test |
|---|---|---|---|---|
| C1 | config | `service <repo>: deploy_start must be release\|dispatch, got <value>` | config error, exit 2 | T7 |
| W1 | write client | `POST <path>: dispatch must be exactly {ref: <branch>, inputs: {tag: vX.Y.Z}, return_run_details: true}` (nothing sent) | `Refused` | T3 |
| W2 | write client | `POST <path>: HTTP <2xx> without a workflow_run_id` | error | T4 |
| P1 | plan | `<repo>: <file> at <sha8> (tag <tag>) still starts on the release event; publishing would start a second deploy` | exit 1 | T23 |
| P2 | plan | `<repo>: <file> on <branch> has no workflow_dispatch input 'tag'` | exit 1 | T24 |
| P3 | plan | `<repo>: <file> on <branch> does not build run-name from inputs.tag (the title must be "<deploy_run_name>")` | exit 1 | T25 |
| P4 | plan and publish | `<repo>: run <id> of <file> already ran on the tag ref <tag> (event <event>); a repo in dispatch mode must not start its deploy from a tag` | exit 1; `not published` | T26, T18 |
| P5 | plan | `<repo>: cannot read <file> at <ref> (HTTP <n>)` or `... is not valid YAML` | exit 1 | T27 |
| D1 | publish | `deploy not started: POST <path>: HTTP <4xx>. <hint>` with the hints: 403 "the token lacks Actions write on <repo>", 404 "<file> is not on <branch>, or the token cannot see <repo>", 422 "<file> on <branch> does not accept workflow_dispatch with the input 'tag'" | `published-deploy-failed` | T10 |
| D2 | publish | `deploy start not confirmed: <reason>. A deploy run may have started: look for "<title>" in <repo>'s Actions before starting one by hand. Nothing was re-sent.` | `published-deploy-failed` | T11, T12 |
| D3 | publish | `run <id> is not the deploy of <tag> from <branch>: event=<e>, branch=<b>, title=<t>` | `published-deploy-failed` | T13, T14 |
| D4 | publish | `double start: run <id2> of <file> ran on the tag ref <tag> (event <event>) beside run <id>` | `published-deploy-failed` | T19 |
| D5 | publish | `could not rule out a second deploy run for <tag>: <last error>` | `published-deploy-failed` | T20 |
| S1 | action | `tag '<x>' is not vX.Y.Z` | exit 1 | T32 |
| S2 | action | `this run is on '<ref>'; a release deploy starts from refs/heads/<branch>` | exit 1 | T33 |
| S3 | action | `tag <tag> does not exist` | exit 1 | T34 |
| S4 | action | `tag <tag> is not an annotated tag` | exit 1 | T35 |
| S5 | action | `commit <sha> of tag <tag> is not on <branch>` | exit 1 | T36 |

GitHub's own error text is never copied into a message: it would reach the run summary and the PR
comment unread. The status code and our hint are enough.

### 3.10 What exists already, and what this plan does with it

| existing thing | where | this plan |
|---|---|---|
| The write allowlist of exactly three calls, with the dispatch endpoint listed as refused | `actions/release-flow/releaseflow/gh.py:32-36`; `actions/release-flow/releaseflow/test_gh.py:21`, `:44`; `docs/release-flow.md:299-302`; decision "Behaviour kept identical: the 3-call write allowlist", `DECISIONS-ARCHIVE.md:1218` (line 1264); `plans/2026-10-13-release-flow.md:39` | **SUPERSEDE**, to four calls. Its reason was that the code "CANNOT do anything else" than the flow needs; in 2026-10 the flow needed no dispatch because the publish was the trigger. N10 removes that trigger for production. What stays true: no tag, no ref, no delete, and each call is bound to an exact body. The request of `test_gh.py:44` (a body with only `ref`) stays refused. |
| "Root never dispatches a Deploy dry run" (H9) | `plans/2026-10-13-release-flow.md:78` (the ruling's own text was not found in this repo) | **KEEP.** The new call can carry one input, `tag`, and nothing else, so no dry-run flag can be sent. |
| A re-run never publishes | `actions/release-flow/releaseflow/release_flow.py:593` | **REUSE**; it is what stops a second dispatch. |
| One shared deploy deadline (F-058) | `DECISIONS.md:846`; `actions/release-flow/releaseflow/publish.py:60-61` | **REUSE**, constants unchanged (guard test G2). |
| Reads retry, writes never | `docs/release-flow.md:280` | **REUSE** for the dispatch. |
| The write job parses no YAML | `docs/release-flow.md:249`; `.github/workflows/release-plan.yml:122` | **REUSE**: layer 1 lives in the plan stage. |
| The YAML loader and the read of a workflow file at a sha | `actions/release-flow/releaseflow/ci.py:70-90` | **REUSE** (the loader gets a public name; unit U11 owns that edit). |
| The annotated-tag check and "sha is on the base branch" | `actions/release-flow/releaseflow/publish.py:101-109`; `actions/release-flow/releaseflow/validate.py:107-114` | **REUSE** unchanged. They do not replace the caller's check: a person can start the deploy workflow without the flow. |
| "Live" from titled runs, dispatch included | `actions/release-flow/releaseflow/resolve.py:63-85` | **REUSE** unchanged. It makes `run-name` a hard requirement of a moved repo. |
| The release pattern of deploy-cloud-run: build the image of a commit under `sha-...`, add the release tag to that digest, never move a release tag | `docs/deploy-cloud-run.md:396-450`; `.github/workflows/deploy-cloud-run.yml:603` | **REUSE** for "the image of THAT commit". |
| The snippet `git merge-base --is-ancestor "$COMMIT" origin/main` for a `commit` input | `docs/deploy-cloud-run.md:424` | **KEEP** for the commit input. For a TAG input the shared action takes over (section 4.3). |
| "What the Environment rule gates: the ref that STARTED the run, not the code deployed" | `DECISIONS.md:316` (line 330) | **REUSE** as the stated reason for the on-main check. |

## 4. What a caller's deploy workflow must offer

### 4.1 The contract

1. `on: workflow_dispatch` with the input `tag` (required, a string). No `release` trigger and no
   trigger that fires on a tag push. A push trigger for other purposes names its `branches`.
2. `run-name: Deploy ${{ inputs.tag }}`, the config's `deploy_run_name` (VERIFIED the rule:
   `actions/release-flow/releaseflow/config.py:126-129`).
3. A first job, `source`, with `contents: read` only, in no Environment and with no `id-token`. It
   runs `actions/release-source`, which refuses unless: the input is `vX.Y.Z`; the run's own ref is the
   base branch; the tag exists and is an annotated tag; its commit is on the base branch. Outputs:
   `commit` (40 hex) and `image_tag` (`sha-` plus the first 12).
4. Every job that signs in `needs: source`, names the Environment, and uses the commit from the
   output, never `github.sha` or `github.ref_name`: on this run those are the head of `main` and
   "main" (section 5).
5. The image is the image of that commit: built from `checkout_ref: <commit>` under `image_tag`, or
   reused if it exists, and the release tag is added to that digest (`release_tag: <tag>`).
6. A `concurrency` group for the deploy, without cancel, so two starts do not interleave.

```yaml
name: Deploy
run-name: Deploy ${{ inputs.tag }}
on:
  workflow_dispatch:
    inputs:
      tag:
        description: 'Release tag vX.Y.Z; its commit must be on main'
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

### 4.2 The check does not replace the narrowing of the account

The check sits in the workflow file on `main`. It protects the path "someone starts the deploy on
`main` and names a tag of unmerged code". It does nothing against a workflow on another branch that
signs in as the release account directly, which works for as long as the account carries a whole-repo
sign-in line (REPORTED by both consumers; VERIFIED in the access configs by the service-accounts plan,
`plans/2026-12-22-service-accounts.md:1773-1780`). Only steps 2 to 4 of N10 close that: every sign-in
job in the Environment, the account narrowed to the Environment, then `v*` out of the rule.

### 4.3 Shared action, not a documented snippet

**Decision: a shared composite action, `actions/release-source`.** Reasons:

- It is a security control that at least four service repos of two consumers need in the same form
  (REPORTED: each consumer named two service repos whose tag jobs sign in to the cloud). A copied
  snippet drifts, and a wrong copy fails open.
- It has five refusals. Each needs a negative control. A snippet in a page cannot be tested here; an
  action can (T31 to T37).
- The fleet's workflow checker can later require "a workflow with a `tag` dispatch input calls this
  action before any job with `id-token`". A text snippet cannot be recognised reliably.
- This repo already has the pieces: `check-release-gate` resolves a tag to its commit through the API
  and fails closed (VERIFIED `docs/check-release-gate.md:7` and its section "Fails closed", line 63). The new
  action reads the same three things the flow reads: the tag ref, the tag object, and the compare of
  base branch against the commit (fact 4, fact 10). It uses the job's `GITHUB_TOKEN` with
  `contents: read` and clones nothing.

The snippet would be the shortcut. It is named here as such and not taken.

Rules for the action: inputs reach the script only through `env:`, never inside `run:`; no
third-party action; `shell: bash` on every step; no secret; no output other than the two named.

## 5. Other workflows here that test for a tag ref, or assume one

Searched: `refs/tags`, `ref_type`, `GITHUB_REF`, `GITHUB_REF_NAME`, `github.ref`, `github.ref_name`,
`github.event.release`, `head_branch`, `event=release`, `release: published` in `.github/workflows`,
`actions` and `scripts` (tests left out): 50 lines in 27 files examined. Pages were searched for the
first four and the last: 12 lines.

| where | what it does | effect on a run started on `main` with a tag input |
|---|---|---|
| `.github/workflows/deploy-cloud-run.yml:322`, `:398` | the image tag falls back to the ref name when `image_tag` is empty | the tag would be "main"; with `require_semver` (default true, `:73-77`) the run is refused. The caller MUST pass `image_tag` |
| `.github/workflows/deploy-cloud-run.yml:427` | checks out `checkout_ref`, else the image tag | the caller MUST pass `checkout_ref` = the commit, or the head of `main` is built |
| `.github/workflows/promote-image.yml:321` | the target tag falls back to `GITHUB_REF_NAME` | the caller MUST pass `target_tag` |
| `.github/workflows/deploy-cloudflare-worker.yml:224-229` | the ref falls back to the ref name; `require_semver_ref` refuses a non-version | the caller MUST pass `ref` = the tag |
| `.github/workflows/deploy-cloudflare-worker.yml:239` and the 2026-12-17 decision (`DECISIONS.md:316`) | `watch_paths` compares with the previous version tag | unchanged by the trigger, but its known gap (a refused deploy is skipped by the next tag) stays; not this plan |
| `.github/workflows/deploy-cloudflare-pages.yml:111`, `:221` | has a `ref` input and checks it out | works; the caller passes the tag |
| `actions/release-flow/releaseflow/publish.py:135`, `:140-143` | waits for a release-event run on the tag ref | THIS change |
| `actions/release-flow/releaseflow/resolve.py:80-85` | an untitled run counts as its ref if the ref is a version; an untitled dispatch on a branch fails the next plan | a moved repo without `run-name` breaks the NEXT release at plan. Layer 1 (P3) catches it earlier |
| `docs/check-release-gate.md:7`, `:19` | the service's `release-gate` check run is looked up on the tagged COMMIT | not changed here. See open question Q5: a gate that today runs on the tag push and signs in to the cloud cannot keep doing so after N10 (REPORTED by both consumers) |
| `.github/workflows/ci.yml:191` | this repo's own release check on its own tags | none: this repo's own release, not a consumer's deploy |
| eleven "runs only on refs/heads/main" guards (`.github/workflows/repos-create.yml:65-73` was read; the other ten carry the same `REF: ${{ github.ref }}` line and are INFERRED to do the same) and `actions/env-up/doctor-github.sh:12-13` | refuse any ref but `main` | none: they already assume `main` |
| the remaining hits: `scripts/workflow_preflight.py`, `scripts/stamp_version.py`, `scripts/hookaudit.py`, `scripts/laptop_status.sh`, the tag listing in `validate.py` and `guard.py`, the concurrency groups and badge branch of `ci-go.yml` and `ci-node.yml` | resolve pins, list tags or name a group | none: they do not depend on the ref of a deploy run |
| pages: `docs/PLATFORM.md:249`, `docs/deploy-cloudflare-pages.md:163`, `:172`, `docs/deploy-cloud-run.md:268`, `:444`, `docs/publish-r2-artifact.md:169`, `docs/promote-image.md:189`, `docs/TESTING-STANDARD.md:519` | caller examples that test `startsWith(github.ref, 'refs/tags/v')` or pass `github.ref_name` as the version | a caller that copies them onto a main-started run deploys "main" or skips the job. U1 adds the tag-input form beside each; the tag-push form stays valid for repos that have not moved |

## 6. Semver class

**Minor.** By the repo's rule a major is "a new required input, a removed input, a changed default, or
a behaviour change on a destructive path", or a newly needed permission (VERIFIED `README.md:202-206`,
`docs/workflow-contract.md:601-603`).

- No workflow input is added, removed or changed. The new config key is optional and its default is
  today's behaviour.
- No permission is newly needed (section 3.8).
- The destructive path, the publish, changes only for a service that opted in.
- New things with no effect on a caller that does not use them: one CLI command and one plan-stage step
  that reads nothing unless a service is in dispatch mode (guard test G3), one action.

It would become a major if open question Q2 were answered "refuse" in this release.

## 7. Work units

Order: documents, then red tests, then the build. No two units of one wave own the same file. Every
brief says: never run `git checkout`, `restore`, `stash`, `reset` or `clean`; no consumer name in any
file; return STATUS, FILES, the test names with red or green, and what was not verified. Tests run in
this repo's CI (public repo), not on the laptop; a red test is confirmed red by its CI job on the
branch before the build wave starts.

### Wave 1: documents (one agent per unit, `builder`; then a fresh agent reviews them against this plan)

| unit | files owned | content |
|---|---|---|
| U1 | `docs/release-flow.md`, `docs/release-publish.md`, `docs/release-plan.md` | the key `deploy_start` in the table of per-service keys; stage 4 in both modes; "Four writes, no more" with the exact fourth; the refusal table of section 3.9; "Where not to adopt" reworded; the order "bump all four pins, then set the key"; the way back |
| U2 | `docs/release-source.md` (new), `docs/deploy-cloud-run.md`, `docs/deploy-cloudflare-pages.md`, `docs/deploy-cloudflare-worker.md`, `docs/promote-image.md`, `docs/publish-r2-artifact.md`, `docs/PLATFORM.md` | the action's page with section 4; beside each tag-ref example of section 5 the tag-input form, and the sentence of section 4.2 |
| U3 | `DECISIONS.md`, `README.md`, `TODO.md` | the decision entry (supersedes the 3-call allowlist, names N10 and the rejected shortcut); the action in the README list; TODO lines for Q5 and for the worker's `watch_paths` gap if absent |

### Wave 2: red tests (each must fail for the stated reason before wave 3)

**U4, `actions/release-flow/releaseflow/test_gh.py`**

| test | expected result |
|---|---|
| T1 `test_allowlist_is_exactly_these_four` (replaces "three") | `gh.ALLOWED_CALLS` equals the three strings of today plus the pinned text of section 3.3 |
| T2 `test_dispatch_allowed_only_exactly` | `dispatch_deploy(owner, "core", "deploy.yml", "main", "v1.0.0")` sends exactly one `POST .../actions/workflows/deploy.yml/dispatches` with the body of section 3.3 and returns the fake's run id |
| T3 `test_dispatch_variants_are_refused` | each raises `Refused` with W1 and the fake saw no write: ref `v1.0.0`; ref `refs/heads/main`; empty ref; inputs `{}`; inputs with a second key; tag `main`; no `return_run_details`; `return_run_details: false`; an extra top-level key; a numeric workflow id; a query string; a path with a slash in the file part; method PUT |
| T4 `test_dispatch_without_run_id_raises` | a 204, and a 200 whose body has no integer `workflow_run_id`, each raise W2 |

**U5, `actions/release-flow/releaseflow/test_config_options.py`**

| test | expected result |
|---|---|
| T5 `test_deploy_start_defaults_to_release` | a service without the key has `deploy_start == "release"` |
| T6 `test_deploy_start_dispatch_is_accepted` | `"dispatch"` is kept; another service of the same file stays `"release"` |
| T7 `test_deploy_start_other_values_are_refused` | `"tag"`, `""`, `true` and `null` each raise C1 with the value shown |

**U6, `actions/release-flow/releaseflow/test_publish.py` and `actions/release-flow/releaseflow/fake_github.py`** (the fake learns the dispatch route, the run-by-id route and the `head_sha` list; its routes of today do not change)

| test | expected result |
|---|---|
| T8 `test_dispatch_happy_image` | status `published+live`; writes are exactly the PATCH and one dispatch with the body of section 3.3 |
| T9 `test_dispatch_reads_its_own_run_not_a_lookalike` | a second run with the same title, branch and event exists; the result is live and the lookalike's id is never requested |
| T10 `test_dispatch_4xx_is_not_started` | for 403, 404 and 422: `published-deploy-failed`, detail is D1 with the hint of that code; one POST |
| T11 `test_dispatch_5xx_or_network_error_is_unconfirmed_and_never_resent` | for 502 and a network error: detail is D2; exactly one dispatch in the fake's writes |
| T12 `test_dispatch_2xx_without_run_id_is_unconfirmed` | detail is D2 naming the missing id |
| T13 `test_dispatched_run_with_wrong_event_or_branch_stops` | detail is D3 with the values found |
| T14 `test_dispatched_run_with_wrong_title_stops_at_completion` | a successful run titled `Deploy main` gives D3, not live |
| T15 `test_dispatch_failed_run_is_rerun_then_live` | one dispatch, one `rerun-failed-jobs` on the dispatched id, live |
| T16 `test_dispatch_three_attempts_then_failed_with_count` | one dispatch, two re-runs, the detail of today "after 3 attempts (retries exhausted)" |
| T17 `test_dispatch_deadline_is_shared_across_attempts` | a re-run after a long first wait gets only the rest; the timeout text of today |
| T18 `test_dispatch_refuses_before_the_patch_when_a_run_exists_on_the_tag_ref` | `not published`, detail P4 with the run id, the fake saw no write |
| T19 `test_double_start_is_detected_after_the_deploy` | the dispatched run succeeded and a release-event run on the tag exists: `published-deploy-failed`, detail D4 with both ids |
| T20 `test_double_start_check_that_cannot_be_read_fails` | five 5xx in a row on that read give D5, not live |
| T21 `test_run_not_readable_right_after_the_start` | two 404 then the run: live. Five 404 in a row: `published-deploy-failed` naming HTTP 404 |
| G1 `test_release_mode_sends_what_it_sent_before` (guard, green before and after) | for a service without the key the fake's full request log equals a list pinned from the code of today; it holds no dispatch and no `head_sha` read |
| G2 `test_time_budget_is_unchanged` (guard) | `DEPLOY_TIMEOUT_S == 2695` and `WORST_CASE_S == 3000` |

**U7, `actions/release-flow/releaseflow/test_deploy_start.py` (new) and the command's cases in `actions/release-flow/releaseflow/test_flow_commands.py`**

| test | expected result |
|---|---|
| T22 `test_all_good_passes_and_counts` | exit 0 and the line `deploy-start: examined 2 service(s) in dispatch mode, 0 failure(s)` |
| T23 `test_release_trigger_at_the_tagged_commit_is_refused` | P1 for `on: release`, `on: [release, workflow_dispatch]` and the mapping form |
| T24 `test_missing_dispatch_input_tag_on_base_is_refused` | P2 for: no `workflow_dispatch`; no inputs; an input named `version` |
| T25 `test_run_name_not_from_the_input_is_refused` | P3 for no `run-name` and for `run-name: Deploy` |
| T26 `test_existing_run_on_the_tag_ref_is_refused` | P4 with the run id and its event |
| T27 `test_unreadable_or_invalid_file_fails_closed` | P5 for HTTP 404 and for invalid YAML |
| T28 `test_failures_are_collected` | two bad services give two FAIL lines, exit 1, and the count says 2 |
| T29 `test_command_builds_no_writer_and_needs_only_the_read_token` | the command runs with the read token alone; with a write token set, the fake still sees no write |
| T30 `test_no_service_in_dispatch_mode` | exit 0, `examined 0 service(s)`, and the fake saw no request at all (this is guard G3 for unmoved repos, red only because the command does not exist yet) |

**U8, `tests/run_release_source_tests.py` (new)**, against a fake API, in the style of `tests/run_check_release_gate_tests.py`

| test | expected result |
|---|---|
| T31 `happy_path` | exit 0; outputs `commit=<40 hex>` and `image_tag=sha-<first 12>`; also passes when the commit IS the head of the branch (compare `identical`) |
| T32 `tag_shape` | S1 for `main`, `v1.2`, `1.2.3`, `v1.2.3 x`, a value with `$(...)` and an empty value; the fake API saw no request |
| T33 `run_ref` | S2 for `refs/tags/v1.0.0` and `refs/heads/feature` |
| T34 `tag_missing` | S3 on a 404 for the tag ref; any other API error fails with the status, never passes |
| T35 `tag_lightweight` | S4 when the ref's object is a commit |
| T36 `commit_not_on_branch` | S5 for compare status `ahead` and `diverged` |
| T37 `action_shape` | `action.yml`: every `run:` has `shell: bash`; no `${{ inputs.` inside a `run:`; no third-party `uses:`; exactly the outputs `commit` and `image_tag` |

**U9, `tests/release_flow_workflows/test_workflow_shape.py`**

| test | expected result |
|---|---|
| T38 `test_plan_runs_deploy_start_with_the_read_token_after_pyyaml` | in the plan stage's resolve job a step runs `release-flow deploy-start` after the PyYAML step, its env holds the read token and no write token; the six publish slots still mint exactly `contents: write` and `actions: write` |

38 red tests (T1 to T38), 3 guards (G1, G2, and T30's second half as G3).

### Wave 3: the build (green), then wave 4: closing

| unit | wave | files owned | depends on | makes green |
|---|---|---|---|---|
| U10 | 3a | `actions/release-flow/releaseflow/gh.py` | U4 | T1 to T4 |
| U11 | 3a | `actions/release-flow/releaseflow/config.py`, `actions/release-flow/releaseflow/ci.py` (public name for the loader only), `actions/release-flow/releaseflow/deploystart.py` (new), `actions/release-flow/releaseflow/release_flow.py` (the command and its help text) | U5, U7 | T5 to T7, T22 to T30 |
| U12 | 3a | `actions/release-source/action.yml`, `actions/release-source/resolve.sh` (new), `Makefile` and `.github/workflows/ci.yml` (the job that runs U8's file) | U8 | T31 to T37 |
| U13 | 3b, after U10 and U11 | `actions/release-flow/releaseflow/publish.py` | U6 | T8 to T21, G1, G2 |
| U14 | 4 | `.github/workflows/release-plan.yml` (the step), `.github/workflows/release-publish.yml` (comments only: the header at lines 18-20 and the six "retry: ONLY rerun-failed-jobs" comments now name the dispatch too), `catalog.json` (regenerated) | U11, U13 | T38, and the whole suite |

Agents: `builder` for every unit; a `critic` validates this plan before wave 1 and reviews the diff of
U10, U13 and U14 (the write surface) before the release. The version stamp and the tree hash of
`actions/release-flow` are written by the release process, not by a unit.

## 8. Rollout, and the way back

0. **Live probe, before the build is released** (open question Q4). One dispatch of this repo's own CI
   workflow, which offers `workflow_dispatch` (VERIFIED `.github/workflows/ci.yml` is one of four such
   files here). Expected: HTTP 200 and a `workflow_run_id`. Full, then short (run inside the repo):
   `gh api -X POST -H 'X-GitHub-Api-Version: 2022-11-28' repos/Just-Git-Dev/reusable-workflows/actions/workflows/ci.yml/dispatches -f ref=main -F return_run_details=true`
   `gh api -X POST repos/{owner}/{repo}/actions/workflows/ci.yml/dispatches -f ref=main -F return_run_details=true`
   The workflow declares no dispatch input (VERIFIED `.github/workflows/ci.yml:21-22`), so the call needs none.
   If the answer is 204, stop: section 3.4 has no basis, and this plan comes back for a new design.
1. **Release here.** Waves 1 to 4, critic, merge, the owner says "release". A minor.
2. **Pilot: one service repo of one consumer** (which one: Q3). Done by that consumer's session, in
   this order, each step safe to repeat:
   a. The root repo moves all four release-flow pins to the new version, no key yet. One rehearsal is
      green. This proves nothing regressed for a repo that has not moved.
   b. The service repo's deploy workflow on `main` takes the form of section 4 and drops the release
      trigger, in ONE commit, call it X. The Environment's rule still allows `main` and `v*`.
   c. In the root repo, a PR of its own (not a release PR) sets `"deploy_start": "dispatch"` for that
      service. It merges after the last release that lists a tag before X and before the first release
      that lists a tag at or after X.
   d. One rehearsal with a real manifest: the plan stage prints "examined 1 service(s) in dispatch
      mode, 0 failure(s)".
   e. **The proof: one real release.** Evidence, read back from GitHub, not from the green tick: the
      slot reports `published+live`; the deploy run has event `workflow_dispatch`, branch `main`,
      title `Deploy <tag>`; its `source` job printed the tag's commit; the deployed image digest is the
      one that carries the release tag; the run list of the deploy workflow holds no run on the tag ref.
   f. Two refusals shown live, both without publishing anything: a rehearsal whose manifest lists a tag
      from before X gives P1; a hand start of the deploy workflow with a tag whose commit is not on
      `main` gives S5 before any sign-in.
3. **The rest.** The consumer's other service repos one by one (b to e), then the second consumer the
   same way. Steps 2 to 4 of N10 (Environment on every sign-in job, the account narrowed, `v*` out
   of the rule) belong to the service-accounts plan and follow one green release per repo.
4. **The way back, per service.** In this order: (1) if `v*` has left the Environment's rule, put it
   back; (2) the service repo restores the release trigger on `main`, commit Y; (3) the root repo sets
   the key back to `release` before the next release that lists a tag at or after Y. Tags between X
   and Y can only be released in dispatch mode (P1 refuses them otherwise, at plan, with nothing written).
5. **The way back for this repo.** Release mode is untouched (G1), so a fault in dispatch mode is fixed
   by a patch release without risk to repos that have not moved. Going back to an OLDER pin is safe
   only after every service is back in release mode: an older version ignores the key (section 2,
   fact 12), publishes, and then waits for a run that never comes.

## 9. Open questions for the owner

**Q1. Where does a project say "this service has moved"?**
Example: a project with three services moves one of them first.
- A. In `releases/services.json`, on that service: `"deploy_start": "dispatch"`. (This plan.)
- B. As an input of release-publish in the root repo's workflow, for example `dispatch-deploy: 'service-a'`.
- C. Both: the key says it, and a workflow input must also list the repo, like `allowed` does.
Recommendation: **A**. One place per service fact, protected from a release PR already. C is worth it
only if you want the config file unable to start a workflow on its own; it costs six more job edits.
Blocks: U1, U5, U11 wording. The tests of U4, U6, U8 do not depend on it.

**Q2. Should the plan stage also catch the opposite mistake?**
Example: a service repo already dropped the release trigger, but the root repo still has no key. Today
that release is published and then times out after 45 minutes, and the version is burned.
- A. Refuse at plan: "<file> at <sha> does not start on the release event; set deploy_start".
- B. Warn only in this release; make it a refusal at the next major.
- C. Do nothing: a repo that has not moved is not touched at all.
Recommendation: **B**. A is the safer behaviour but it is a new refusal for callers who changed
nothing, which the versioning rule counts as a major; and a read error must then never refuse.
Blocks: one test and one branch in U11; the semver class.

**Q3. Which consumer runs the pilot?**
- A. The consumer whose root repo already runs release-publish for real releases (REPORTED by it).
- B. The consumer whose root release workflow is still planned (REPORTED by it).
Recommendation: **A**: only there is "one real release by the new path" a like-for-like proof against
releases that ran the old path. B would prove the new path and a first adoption at the same time.
Blocks: rollout step 2 only.

**Q4. May the live probe of step 0 be run?**
It starts one CI run of this repo, nothing else. It turns "GitHub's page says the run id comes back"
into "we saw it".
- A. Yes, before the release (you run it, or allow the session to).
- B. No; rely on the page, and let the pilot be the first live call.
Recommendation: **A**. With B, a wrong assumption shows up after a production Release is public.
Blocks: nothing in waves 1 to 3; it gates the release.

**Q5. The service's release gate also runs on the tag. Is its move part of this work?**
Example (REPORTED by both consumers): the service's `release-gate` workflow starts on the tag push and
signs in to the cloud. After N10 it cannot use an Environment that allows only `main`. The root repo
looks for that gate's check run on the tagged commit (VERIFIED `docs/check-release-gate.md:7`); a
run started on `main` reports on the head of `main`, not on the tagged commit.
- A. Its own plan, after this one. The pilot is not held up: the gate keeps working until the account
  is narrowed (step 3 of N10).
- B. Fold it into this plan.
Recommendation: **A**, and ask both consumers first what their gate needs the cloud for. It is a
different workflow with a different contract, and it blocks N10's step 3, not this release.
Blocks: nothing here; it blocks step 3 of N10 for a repo whose gate signs in.

## 10. Not verified

- That GitHub returns the run id live (section 3.3). DOC only. Step 0.
- That a main-only Environment refuses a run on a tag ref. Taken from N10 and GitHub's model; not
  observed here.
- That a run just created can answer 404 for a moment, and whether a queued run already shows its
  final title (section 3.4, points 3 and 5). Precautions, INFERRED.
- That `rerun-failed-jobs` keeps the inputs of a dispatched run (section 3.6). The page states ref and
  commit only.
- That the App's installation holds "Actions: read and write" (section 3.8). INFERRED from the mint.
- Everything marked REPORTED: what the consumers' workflows do today, and how many repos are affected.
- H9's own text; only its mention in the 2026-10-13 plan was found.
- That a test already pins "a titled dispatch on main is live". Dispatch runs on `main` appear in
  `actions/release-flow/releaseflow/test_resolve_states.py:86-119`; the exact case was not read. If absent, U7 adds it as a guard.
- Ten of the eleven "main only" guards of section 5 were not read; they carry the same line as the
  one that was.

## 11. The nine things this plan had to hold

- [x] 1. Decision summary on one screen: section 1.
- [x] 2. Today, with evidence: section 2.
- [x] 3. Design: opt-in 3.1, call 3.3, run identity 3.4, double start 3.5, re-runs 3.6, partial
      failure 3.7, permissions 3.8, refusals 3.9.
- [x] 4. The caller's workflow, shared action or snippet, and the limit of the check: section 4.
- [x] 5. Other workflows that assume a tag ref: section 5.
- [x] 6. Semver class: section 6.
- [x] 7. Units by file, documents, red tests with expected results, build, a negative control per
      refusal: sections 7 and 3.9.
- [x] 8. Rollout and the way back: section 8.
- [x] 9. Open questions: section 9.
