# GKE deploys wait for the new pods, go red when they fail, and put the old version back

> Approved by the owner 2026-12-15, including units X1, X2 and X3. Two parts: the approved page,
> then the full design (revision 4). **Where they differ, the page wins**, in particular its
> "Corrections from the final review". "§" means a section of the full design. The design's two
> review appendices are left out; its mentions of Appendix A and B refer to them.

# Part 1: the approved page

## Context

Four shared workflows in `reusable-workflows` change a Kubernetes workload and finish without waiting:
`deploy-gke-service`, `promote-image`, `deploy-cluster-keyed`, `rollback-service`. A deploy whose new pods
crash is green, is recorded as a successful deployment, and the guard against old-over-new deploys then
trusts that record. Found while planning further shared deploy pieces, which need a truthful "it is healthy".

## What changes

1. One new shared action, `actions/roll-k8s-workload`, replaces the 8 copied deploy steps. It changes the
   image, waits, checks the workload still has this run's image, and only then reports success.
2. **kubectl deploys:** if the new pods do not come up, the run is red and the old version is put back.
3. **Helm deploys:** wait, go red, print the exact rollback command. Automatic Helm undo is a TODO item.
4. Two optional inputs per workflow: `rollout_timeout_seconds` (default 300; 0 = do not wait) and
   `undo_on_failure` (default true; kubectl only).

Owner decisions, 2026-12-15:
- A failed rollout goes red and the workflow puts the old version back, by default.
- The automatic undo covers kubectl only in this release.
- `rollback-service` undoes like any other deploy.

Rule added for safety, told to the owner: nothing is put back if the workload was already failing before
the run. The undo also never fires when the wait was cut short, when someone else deployed meanwhile, or
when the result cannot be read (§4.11).

Accepted cost: a healthy service that needs longer than the wait (300 s by default) is undone. Such a
service must raise `rollout_timeout_seconds`.

## Two existing bugs, separate units; the owner may drop either (§13)

- **X1. Login file in the build folder** (`deploy-gke-service`, `deploy-cloud-run`). Google login writes
  `gha-creds-*.json` before the build, so `COPY . .` can put it in an image. For this login type it holds
  no Google key, but it does hold the job's GitHub token-request credential. Fix: move it out of the
  folder right after login.
- **X2. Old-over-new guard can be skipped** (`deploy-gke-service`, `promote-image`). A GitHub API error is
  treated as "no earlier deploy" and the deploy goes through. Fix: copy the checks `deploy-cloud-run`
  already has. A genuine first deploy still passes.

## One small addition (owner, 2026-12-15)

- **X3. Reserved tag names.** `image_tag` (`deploy-gke-service`) and `target_tag` (`promote-image`) refuse
  values starting with `k<digits>-`, `proven-` or `noworkload-`, which a later design will use. Refusing
  a name that worked before belongs in a major, so it goes here. Own red test; built after X2, same files.
  **Ruling (owner, 2026-12-15, after the first two were built):** `image_tag` of `deploy-cluster-keyed` and of
  `deploy-cloud-run` refuses the same names, in this same release. This replaces the two-workflow scope in Part 3 section 8.

## Order of work (waves; no two units in a wave share a file; §7 has the file list)

0. Copy the approved plan to `reusable-workflows/plans/2026-12-15-gke-rollout-wait.md` (no consumer names).
   Worktree on its own branch.
1. **Docs** (builder): new action page, the four workflow pages, `release-process.md`,
   `workflow-contract.md:713`.
2. **Red tests** (builder): new action runner and coverage runner, shown failing against today's files.
3. **Code** (builder): the action; then the four workflows; then the live test on a throwaway `kind`
   cluster in CI, required for merge. Then X1, X2 and X3 in turn, each with its own red test first.
4. **Records**: RCA and `DECISIONS.md`, catalog, release notes, `TODO.md` items (Helm undo;
   `cleanup-gar-images` may delete an image production on Kubernetes still runs).
5. **Critic** on the finished diff, then one pull request.

Suites run in GitHub CI, not on the laptop (public repo).

## Corrections from the final review, to apply while building

- "Healthy before the run" means: last rollout finished, no missed deadline, `Available` is true. One
  unavailable pod or a scale-up in progress must not block the undo.
- The check after an undo reuses the main wait loop, so one API blip is not reported as unsettled.
- Never pass a remaining time of 0 to `--timeout` (0 waits forever); cap the short sleeps too.
- Do not print a by-hand restore command where the message says there is no working version. Elsewhere, say
  that it does not restore `APP_VERSION`.
- Re-read the Helm revision before each retry on a busy release.
- The printed Helm command includes the caller's kube context, never a token. If no new revision was
  created, say that nothing was changed.
- Docs state that without a readiness probe, a container that starts and then crashes can still pass.
- Extra tests: undo with `APP_VERSION` unset and unchanged; an API blip during the post-undo check.
- X1 runs after the live-test unit as well as after the workflow unit (both edit `Makefile`).

## Verification

- Each new test is shown red on today's files for the right reason, then green.
- The CI `kind` job proves on a real API server: a crash-looping image goes red and the old version is
  back; another deploy landing in between is left alone; a Helm failure goes red with the right command.
- All existing CI checks stay green under the `all green` gate.

Not proven until then: everything that needs a cluster, including the server refusing the undo after
someone else's change. X1's login chain needs one real run with Google login.

## Stops for the owner

- Merge, and release v8.0.0: each only on the owner's explicit word. It is a major release by the existing
  ruling. The merge is the release pull request (§7).
- Nothing reaches a project until it moves to v8. Each project's own session does that.

# Part 2: the full design (revision 4)

## Plan: Kubernetes deploys wait for the rollout, fail when it does not succeed, and (kubectl) put the old version back

Status: revision 4, 2026-12-15. It applies three owner decisions of 2026-12-15 (section 11) and
the review of revision 3 (Appendix B). Written against `main` at `974675b`, latest tag `v7.2.0`.
Plan only: nothing in the repository was changed. Section 12 maps every finding.

Evidence labels: **VERIFIED** = read in this repository, read today in the public source of
Kubernetes `v1.33.0` ("K"), Helm `v4.0.0` / `v3.19.0`, or `google-github-actions/auth` at the
pinned commit `7c6bc77`, or run on this machine today. "Run here" always means kubectl `v1.37.1`
or Helm `v4.3.1` with `KUBECONFIG=/dev/null`, using `--help` or `--local` only: **no cluster was
contacted**. **INFERRED** = documented or read behaviour that was not executed. Every INFERRED
item is repeated in section 10.

### 0. Decision summary (one screen)

- **The bug.** All four workflows that roll a Kubernetes workload (`deploy-gke-service`,
  `promote-image`, `deploy-cluster-keyed`, `rollback-service`) return as soon as the API server
  accepts the change. 8 step bodies in 4 files; none waits. A crash-looping deploy is green, is
  recorded as a `success` Deployment, and forward-only then trusts that record.
- **The fix: one shared action, `actions/roll-k8s-workload`.** It changes the image and
  `APP_VERSION`, waits, checks that the workload still holds this run's image, and only then
  writes the annotation. Anything else exits non-zero, so the success marker is skipped.
- **Undo (owner, 2026-12-15): on the kubectl path, a run whose new pods do not come up goes red
  and puts the old version back, by default.** `rollback-service` behaves the same. The run stays
  red after a successful undo and the marker is never posted.
- **Helm in this release: wait, go red, skip the marker, print the exact recovery command.** No
  automatic Helm undo; it is a `TODO.md` item.
- **The undo fires only on proof** (4.11): the workload was healthy before the run; the full
  wait the caller asked for has passed, or Kubernetes itself reports a new missed deadline; the
  workload still holds exactly what this run set; and the Deployment reports the rollout
  incomplete. If the workload was already failing when the run began, nothing is put back, and
  the message says why.
- **How:** one request that tests "still exactly what this run set" and restores the image and
  `APP_VERSION` in the same step, so it cannot undo somebody else's change. No new permission.
- **Two optional inputs per workflow:** `rollout_timeout_seconds` (default `300`, `0` = do not
  wait) and `undo_on_failure` (default `true`; kubectl only).
- **No permission pre-check.** Failure output prints only allow-listed Kubernetes text.
- **Release: a MAJOR (v8.0.0),** cut only on the owner's explicit word. Docs first, then red
  tests, then code. One CI job on a throwaway `kind` cluster is part of the work, not optional.
- **Two existing bugs ride along as separate units the owner may drop** (section 13): the Google
  credentials file sits in the Docker build context; the forward-only guard lets a deploy through
  when GitHub's API fails.
- **No owner question is open** (section 11).

### 1. Controlling documents

| Document | Role | Where it disagrees with the code |
|---|---|---|
| `docs/deploy-gke-service.md`, `docs/promote-image.md`, `docs/deploy-cluster-keyed.md`, `docs/rollback-service.md` | The spec for each workflow (`AGENTS.md:9`) | Silent on whether a run waits and on what a red run leaves behind. `docs/deploy-gke-service.md:130-132`, `docs/promote-image.md:226-228` and `docs/rollback-service.md:126-129` present the workload annotation as something forward-only reads; the guard reads only GitHub Deployments (`deploy-gke-service.yml:271-281`). |
| `docs/release-process.md:88-106` | Defines "live commit" and forward-only | "Latest successful GitHub Deployment" is the definition, but nothing makes "successful" mean the workload came up. |
| `docs/release-process.md:111-116`; 2026-07-15 decision "release-process model documented; transient rollback fenced out-of-band" | A rollback of a live release stays outside the promote flow | Binds the undo: it must not become a backward move of the live commit (2.9, 4.10). |
| `README.md:198-202`, `docs/workflow-contract.md:598-604` | The semver rule | None. It makes this a major (section 6). |
| `docs/workflow-contract.md:679-680` | "a rollback is never stopped by a permission check" | Binds this design: no permission pre-check (4.6). |
| `docs/workflow-contract.md:219-222`, `:713` | "the Helm rollback applies several resources without `--atomic` and can stop halfway today. That is unchanged"; ":713 no decision found; unchanged" | :219-222 **stays true** (no Helm undo in this release). :713 gets the owner's decision (unit B2). |
| `README.md:247-274`; `DECISIONS.md` 2026-12-12 "Own inner calls and checkouts are SHA-stamped at release" | How a shared action is referenced and released | Constrains the order of work (section 7). |

The workflow docs are controlling. They are silent (waiting, undo) and wrong (the annotation), so
this is a **spec bug**: the spec is corrected before any test or code.

### 2. What the source says

#### 2.1 The gap, path by path

Search scope: 50 workflow YAMLs under `.github/workflows` and 11 action directories under
`actions/`. 6 workflow files mention `kubectl` or `helm`; 0 action files do. (VERIFIED)

| File | kubectl path | Helm path | Waits? |
|---|---|---|---|
| `deploy-gke-service.yml` | step "Roll workload (kubectl)" :355; `set image` :374, `annotate` :377, `set env` :380 | "Roll workload (helm)" :383; `helm upgrade --install` :399-404 | No, both |
| `promote-image.yml` | step "Roll GKE (kubectl)" :538; `set image` :556, `annotate` :559, `set env` :562 | "Roll GKE (helm)" :565; :580-585 | No, both |
| `deploy-cluster-keyed.yml` | "Roll workload (kubectl)" :433; `set image` :450, `set env` :452 (no annotate, no marker) | "Roll workload (helm)" :455; :470-475 | No, both |
| `rollback-service.yml` | "Roll GKE (kubectl)" :401; `set image` :419, `annotate` :422, `set env` :425 | "Roll GKE (helm)" :428; :443-448 | No, both |
| `manage-config-secrets.yml` | `kubectl apply` of a ConfigMap :343-350 and a Secret :393-398 | none | Not a workload; restarts nothing |
| `repos-deploy-scope.yml` | comments only :8, :210 | none | Not applicable |

The step names differ between files; the tests need a name map (5.1). A Helm caller can pass
`--wait`, `--timeout` or a rollback flag today through `helm_extra_args`
(`deploy-gke-service.yml:149-153`, appended at :404). `rollout status`, `rollout undo`,
`--atomic` and `revisionHistoryLimit` appear nowhere in the workflows or actions. (VERIFIED)

#### 2.2 The Cloud Run paths, as the comparison

`gcloud run services update` (`promote-image.yml:612-621`, `rollback-service.yml:558`,
`deploy-cloud-run.yml:721`) and `gcloud run deploy` (`deploy-cloud-run.yml:724`) run without
`--async` or `--no-traffic` (0 hits in 50 workflows and 11 actions; VERIFIED). gcloud then
blocks until the revision is ready and fails when it cannot start, while the previous revision
keeps serving all traffic (INFERRED). So on Cloud Run a failed deploy already leaves the old
version serving. After this plan the kubectl path ends in the same place.

#### 2.3 What the docs promise about waiting

Nothing. The three GKE-only pages contain no statement about rollout, readiness or health; the
only "wait" wording in `docs/promote-image.md:46-75` is `source_wait_seconds`. None names the
cluster permissions a deployer needs. (VERIFIED)

#### 2.4 The Deployment marker and the forward-only guard

Today, after a rollout that crash-loops (VERIFIED from code, not from a run):

1. The roll step exits 0 (`deploy-gke-service.yml:367-381`).
2. The marker step runs (its `if:` at :407 names no status function) and posts a Deployment on
   the new commit with `state=success` (:421-428; same at `promote-image.yml:638-645`,
   `rollback-service.yml:589-596`).
3. The annotation already says the new commit (:377) while the old pods serve.
4. The guard takes the newest Deployment whose latest status is `success` as the baseline
   (`deploy-gke-service.yml:271-281`, `promote-image.yml:337-347`) and refuses a redeploy of
   the last good commit as `behind` (:293-295).

After the fix: the action exits non-zero, the marker step is skipped (GitHub adds an implicit
`success()`; INFERRED), nothing is recorded, the annotation is not moved, the baseline stays on
the last commit that rolled out, and on the kubectl path the workload is back on that commit's
image. The annotation has 3 writers and 0 readers across `.github`, `actions`, `scripts` and
`tests` (VERIFIED).

#### 2.5 `set image`, `set env`, `rollout status`, and a second deploy in between

- `set image` and `set env` each change the pod template: two rollouts when `app_version` is
  set, and two steps of the Deployment's `generation`. `annotate` starts none.
- **`kubectl set env` changes every container and every init container** (`--containers`
  defaults to `'*'`; a `--local` run here set `APP_VERSION` on one init container and two
  containers; VERIFIED). An undo must put all of them back.
- `kubectl set image -o json` prints the changed object and **prints nothing when nothing
  changed** (run here with `--local`; `set_image.go:275-298`, VERIFIED).
- **`kubectl rollout status` can fail early without the rollout having failed** (review
  finding 1, VERIFIED):
  - it does one plain read before its retrying watch and returns that read's error at once
    (K `cmd/rollout/rollout_status.go:161-175`), so a single API blip is exit 1;
  - it fails at once when the Deployment carries `ProgressDeadlineExceeded`
    (K `polymorphichelpers/rollout_status.go:75-79`), and the controller does not clear an old
    one when it reuses an existing ReplicaSet: it writes a new condition only when there is none
    (K `deployment/sync.go:165-175`).
  So an early exit proves nothing, and the action must keep waiting.
- It decides from four fields of the Deployment's own status
  (K `polymorphichelpers/rollout_status.go:75-87`): observed generation, updated replicas, old
  replicas left, available replicas. The action reads the same four by `get`.
- "if a new rollout starts in-between, then 'rollout status' will continue watching the latest
  revision" (`--help`, run here). So one wait covers both of this run's rollouts, **and it can
  certify another run's rollout**: the concurrency groups differ per workflow
  (`deploy-gke-service.yml:212`, `deploy-cluster-keyed.yml:223`, `rollback-service.yml:242`;
  `promote-image.yml:255` shares the rollback's key only when its `environment` is set;
  VERIFIED). Section 4.3 step 6 closes this.
- **`kubectl rollout undo` is the wrong tool** (K `polymorphichelpers/rollback.go`, VERIFIED):
  without a revision it goes back one step, which after two template changes is still the bad
  image; with a revision it copies the *whole* old pod template, so it would also revert
  somebody else's change to another field; it lists ReplicaSets (:214), a permission the change
  does not otherwise need; and it refuses a paused Deployment (:127). It does send a JSON patch
  (:209), which is the mechanism this plan uses directly.

#### 2.6 CronJobs

`kubectl set image cronjob/<name>` changes the job template (`set image --help` lists cronjob;
VERIFIED). Nothing rolls; the next scheduled run uses the image. The correct check is a
read-back of the image **of the container named `svc_name`**, plus a notice that the image is
first exercised at the next run. No wait, no time budget and **no undo**: no pod is started by
the run, so there is never proof that "the new pods did not come up".

#### 2.7 How step bodies are tested here

- `tests/run_step_tests.py:63-72` `extract_step` and `:1004-1030` `_run_body` run a step's
  `run:` text with `bash --noprofile --norc -eo pipefail -c <body>` in a temporary directory,
  with stub executables on `PATH`. The same file fakes time (header lines 13-14). (VERIFIED)
- **Trap (VERIFIED):** under `bash -c` there is no script file, so a script that finds its
  neighbour with `BASH_SOURCE` (as `actions/env-up/lib.sh:9` does) looks in the temporary
  directory. The action's scripts must be run **by path**.
- **Trap (VERIFIED):** `tests/action_steps.py:76-84` `job_steps` returns *only the action's
  steps* as soon as any step of a job `uses:` an own action. Once `promote-image.yml` calls the
  new action, `tests/run_step_tests.py:2962` and :2996 stop finding their steps, and
  `tests/run_step_env_wiring_tests.py` (:27) would silently read the action's steps.
- Runners are registered in the `step-bodies` make target (`Makefile:211-226`, CI at
  `ci.yml:344`); `tests/run_ci_make_tests.py` allows no CI step that is not a make target.
- `tests/run_deploy_env_tests.py:49` already tests the forward-only guard of
  `deploy-cloud-run.yml` (used by unit X2).
- No test executes any of the 8 roll bodies today, and nothing uses a `kind` cluster (0 hits in
  `.github`, `actions`, `tests`, `Makefile`). (VERIFIED)

#### 2.8 Consumers

Kept in a local note that is never committed. Without names: 243 workflow directories
searched on this machine; 4 call sites in 3 repositories; 2 use the Cloud Run target; the 2
that reach a Kubernetes roll pin a v1.x tag, one of them with `app_version` and both workload
types. The provisioning topology grants no `roles/container.*` role in any of its 6 project
configs (positive control: 80 role lines, 3 `roles/run.*`).

#### 2.9 Why nothing is undone today, and what earlier decisions say about going backward

- **No decision ever said "do not undo".** `plans/2026-12-11-workflow-contract.md:1343-1344`:
  adding `--atomic` "is its own decision; not made here". The owner has now decided: kubectl
  yes, Helm not in this release.
- **2026-07-15 "transient rollback fenced out-of-band"** (`DECISIONS-ARCHIVE.md:4770`,
  `docs/release-process.md:111-116`): a fast rollback of a *live* release is a backward move of
  the live commit and stays outside the forward-only promote flow, in `rollback-service`.
- **2026-07-15 "`rollback-service` built; no pin"** (`DECISIONS-ARCHIVE.md:4730`): no freeze is
  needed because "nothing autonomously undoes a rollback".
- `rollback-service` checks that its target image exists before it rolls ("Verify rollback image
  exists", `rollback-service.yml:370`). `promote-image` retags before it rolls (:449, :538), so
  a promote whose rollout fails has already created the release tag; unchanged here (section 9).

What follows: an undo must not look like a rollback of a live release (it never is one: the
failed commit never became live), and it must never undo a `rollback-service` run that
succeeded. Section 4.10 states both as rules.

### 3. RCA

- **Symptom.** A deploy, promote or rollback to Kubernetes is green while the new pods crash,
  cannot pull the image or never become ready. The environment's GitHub Deployment shows
  success on a commit that is not serving, and forward-only then refuses the last good commit.
- **Root cause.** The roll steps treat "the API server accepted the new template" as "the
  workload is running it". No step asks the cluster for the result
  (`deploy-gke-service.yml:367-381`, :399-404, and the same lines in three sibling files).
- **Why it was not caught.** (1) No test executes a roll body, and linters cannot see a missing
  command. (2) The body was pasted into four files. (3) The docs never said what a green run
  means. (4) Cloud Run waits by default, which made the paths look equivalent. (5) Few callers
  reach a Kubernetes roll.
- **Fix.** One shared action that changes the workload, waits, confirms the workload still
  holds the requested image, prints safe diagnostics on failure, puts the old version back on
  the kubectl path when the failure is proven, and exits non-zero; the annotation and the marker
  are written only after a confirmed rollout.
- **Prevention.** Behaviour tests with stubbed kubectl and helm; one CI job on a throwaway
  cluster; a CI check that confines cluster-changing commands to named functions of the two roll
  scripts; a "What a green run means / what a red run leaves behind" section on each doc page.

### 4. Design

#### 4.1 One shared action: `actions/roll-k8s-workload`

Reuse of the existing pattern: a composite action with scripts beside `action.yml`, called by a
remote ref that the release stamp rewrites (`sync-bundle-key.yml:214-220`). The action does no
build, push or login: it uses whatever cluster credentials the job already holds.

| File | Does |
|---|---|
| `action.yml` | Inputs and outputs (4.2, 4.9). Three steps: "Validate rollout inputs", "Roll workload (kubectl)", "Roll workload (helm)". Each step is one line, `exec bash "$GITHUB_ACTION_PATH/<script>"`, so the script itself is the process the runner signals on a cancel (4.11). No step has `continue-on-error`. |
| `validate.sh` | `workload_type`, `deploy_method`, `helm_chart` present under helm, `rollout_timeout_seconds` a whole number >= 0, `undo_on_failure` a boolean. In `mode: validate` it also outputs `started_at`. |
| `roll-kubectl.sh` | Section 4.3, as named functions: `read_before`, `change_workload`, `wait_rollout`, `decide`, `undo_change`, `stamp_commit`, and a `main` that calls them in that order. |
| `roll-helm.sh` | Section 4.4: `upgrade_release`, `decide`, `main`. It changes the cluster with `helm upgrade` only. |
| `lib.sh` | The time budget (4.5), the safe diagnostics (4.7), the messages, and `finish`, which writes the outputs and the step-summary block before every exit. It contains no command that changes a cluster. |

Each workflow calls the action twice: once with `mode: validate` among its first steps (before
any build, push or retag), and once with `mode: roll` where the roll steps are today. "Set up
Helm" stays in the workflows.

#### 4.2 Inputs

Workflow inputs, identical in all four workflows:

| Input | Type, default | Meaning |
|---|---|---|
| `rollout_timeout_seconds` | number, `300` | Longest wait for the rollout. `0` = do not wait: today's behaviour, a warning, "rollout not verified", and nothing is ever undone. Same convention as `source_wait_seconds` (`promote-image.yml:413`). |
| `undo_on_failure` | boolean, `true` | kubectl path only: when the rollout is proven failed, put back what this run changed (4.11). `false` = fail only. It has no effect on Helm, and the docs say so. |

Action inputs: `mode`, `deploy_method`, `workload_type`, `namespace`, `svc_name`, `image`,
`commit` (empty = no annotation; keeps `deploy-cluster-keyed` as today), `app_version`,
`helm_release`, `helm_chart`, `helm_values_path`, `helm_extra_args`, `dry_run`,
`rollout_timeout_seconds`, `undo_on_failure`, `job_timeout_minutes`, `started_at`.

Why 300: Helm's own default `--timeout` is `5m0s` (run here), and it fits inside every default
job timeout (15, 15, 20, 25 minutes: `promote-image.yml:223`, `rollback-service.yml:212`,
`deploy-gke-service.yml:163`, `deploy-cluster-keyed.yml:187`).

#### 4.3 kubectl path, in order

The **before picture** is the Deployment as read in step 1. **This run's image** is the image
string as stored in the object that this run's own change command returned, not the string the
caller typed (a webhook may rewrite a tag to a digest). The **undo list** is the set of fields
whose stored value differs between the before picture and that returned object, limited to what
this run changes: the image of the container named `svc_name`, and the `APP_VERSION` entry of
each container and init container.

1. **Read the Deployment** (`get -o json`, up to 3 tries). Skipped for a CronJob, under
   `dry_run`, and when `rollout_timeout_seconds` is `0` (that run is today's behaviour, and
   nothing below applies to it). Kept: `generation`, `spec.paused`, `spec.replicas`, the fields
   above, and **whether the Deployment was healthy**: rollout complete by the four fields of 2.5
   and no `ProgressDeadlineExceeded`. Two stops, both before any change:
   - It cannot be read after 3 tries: state `refused`, exit 1, "the workload could not be read;
     nothing was changed". `kubectl set image` reads the same object before it patches
     (INFERRED), so nothing that works today is stopped. A Deployment that does not exist fails
     at once, as today: state `failed`, "nothing was changed".
   - `spec.paused` is true: state `paused`, exit 1, nothing changed. A paused Deployment rolls
     nothing, so the change could never be checked.
2. `kubectl set image ... -o json`. The printed object is kept (nothing printed = no change).
3. `kubectl set env APP_VERSION=... -o json` when `app_version` is set and the kind is
   deployment.
   - **If either command exits non-zero, the run reads the Deployment again before saying
     anything**, because the server may have applied the change before the error. It reports
     what the workload now holds, state `failed`, exit 1, and does **not** undo: without the
     returned object it cannot prove which change is its own.
   - Each returned object's `generation` is compared with the picture before it. Exactly one
     higher: only this run changed the Deployment. Anything else: somebody else changed it in
     the same moment; the run goes on, but an undo is ruled out (4.11 rule 3).
4. Branches that do not wait. Each falls through to the single annotate in step 9:
   `dry_run` (state `dry-run`); CronJob (read-back by container name, state `cron-updated`; a
   different image means another change replaced it: `superseded`, exit 1);
   `rollout_timeout_seconds: 0` (warning, state `not-waited`).
   Before the wait starts the run prints one notice: "If this run is cancelled while waiting,
   nothing is put back. To put it back by hand: `kubectl -n <ns> set image deployment/<svc>
   <svc>=<earlier image>`."
5. **Wait, and keep waiting.** `kubectl rollout status deployment/<svc> --timeout=<left>s`.
   Exit 0 ends the wait. On any other exit before the time is up, the run reads the Deployment:
   a **new** `ProgressDeadlineExceeded` (none was in the before picture, and the controller has
   seen this run's generation) ends the wait as a failure Kubernetes itself reported; otherwise
   it sleeps 5 s and runs `rollout status` again with the time that is left. One API blip or an
   old condition therefore never ends the wait.
6. **Read the Deployment again** (3 tries) and decide. The first row that matches wins:

   | # | What the read shows | State | Undo? |
   |---|---|---|---|
   | a | The read failed | `unverified`, exit 1 | No |
   | b | The container's image is not this run's image | `superseded`, exit 1: "another change replaced this run's image: this run set `<X>`, the workload now has `<Y>`. This run's commit is not live. Nothing was written and nothing was undone." | No |
   | c | The wait passed | `rolled-out`, or `unchanged` / `no-replicas` (4.8) | No |
   | d | The wait did not pass, but the Deployment's own status shows the rollout complete | `unverified`, exit 1: "the wait could not confirm the rollout, but the Deployment reports it complete. The usual cause is an identity that may not `list`/`watch` deployments. Nothing was undone." | No |
   | e | The wait did not pass, the status is incomplete, and every rule of 4.11 holds | diagnostics first (4.7), then step 7 | **Yes** |
   | f | The wait did not pass, the status is incomplete, some rule of 4.11 does not hold | `failed`, exit 1, diagnostics, and **the one sentence that says which rule stopped the undo** | No |

   Row d does not depend on the word "forbidden": `rollout status` retries a refused list or
   watch inside its informer and most likely reports only a timeout (INFERRED). The read by name
   needs only `get`.
7. **Undo: one request** (4.11). Accepted: step 8. Rejected because a tested field changed:
   `superseded`, nothing undone. Rejected otherwise, after one retry from a fresh read:
   `undo-failed`.
8. **Settle check:** `kubectl rollout status` with the time that is left (at least 10 s), then a
   read. Earlier image and rollout complete: `undone`. Earlier image, not complete or unreadable:
   `undo-unsettled`. A third image: `superseded`. All exit 1.
9. **Success paths only:** best-effort read of the digest the ready pods report (4.9), then the
   **one** `kubectl annotate jgd.dev/commit=<sha>` in the script (with `--dry-run=client` under
   `dry_run`), when `commit` is set. No other place annotates.

Residual: another change can land between steps 6 and 9 on the success path. One API call wide;
recorded in `TODO.md`.

#### 4.4 Helm path: wait, fail, say how to recover

Nothing is rolled back automatically (owner decision D1). The path is:

1. **Does Helm wait?** The action adds `--wait` unless `helm_extra_args` already holds a
   `--wait` flag. Bare `--wait`, `--wait=true`, `--wait=watcher`, `--wait=legacy` wait.
   **`--wait=false` and `--wait=hookOnly` turn waiting off** (Helm 4 accepts `--wait=false` as a
   deprecated spelling of `hookOnly` and rejects unknown values; run here). The run is then
   treated like `rollout_timeout_seconds: 0`: warning naming the flag, state `not-waited`,
   `verified=false`.
2. **Read the newest revision number `L`:** `helm history <release> --namespace <ns>
   <connection flags> --max 20 -o json`, 3 tries. **Every Helm read carries `--namespace` and
   the caller's connection flags** taken from `helm_extra_args`: `--kubeconfig`,
   `--kube-context`, `--kube-apiserver`, `--kube-token`, `--kube-as-user`, `--kube-as-group`,
   `--kube-ca-file`, `--kube-tls-server-name`, `--kube-insecure-skip-tls-verify` (the names are
   from `helm history --help`, run here), in both the `--flag value` and `--flag=value` forms.
   **Only an answer that says "release: not found" means a first install** (`L` = 0). Any other
   failed read means `L` is unknown: the run warns and goes on, and is never reported as a first
   install.
3. `timeout -s INT -k 20 <budget> helm upgrade --install <release> <chart> --namespace <ns>
   --set image=<image> [--values ...] [--wait] <helm_extra_args> --timeout <t>s` (4.5).
   - The action's `--timeout` comes last, so it wins. A `--timeout` in `helm_extra_args`
     produces a warning that it is ignored and names `rollout_timeout_seconds`.
   - Under `dry_run`: `--dry-run`, no `--wait`, no outer limit. With `0`: today's command.
   - **A busy release.** Helm refuses an upgrade while another operation holds the release
     ("another operation (install/upgrade/rollback) is in progress", `action.go:72`;
     `upgrade.go:239-241` v4.0.0, `:219-220` v3.19.0; VERIFIED). The new wait makes that state
     last minutes instead of seconds, so without a retry a rollback started while a bad deploy
     is still waiting would fail at once. On that answer the action waits 10 s and tries again
     while at least 30 s of budget remain; then state `refused`: "another Helm operation on
     `<release>` is still in progress. Nothing was changed. If no run is active, a killed run
     left it; `helm history` shows it." This retry is kept without an undo because the operator
     who needs it most is the one rolling back a bad deploy.
4. **Exit 0 and Helm waited: confirm it is this run's revision.** Read the history again. The
   newest revision is `L+1` and `deployed`: state `rolled-out`, `verified=true`, meaning "Helm
   reported every resource ready, and this run's revision is the live one". A newer revision:
   `superseded`, exit 1. The read failed or `L` is unknown: `unverified`, exit 1. Helm does not
   tell the action which workload it rolled, so there is no image check and no digest here.
5. **Any other exit: red, and the recovery command.** State `failed`; or `unverified` when
   revision `L+1` exists and Helm's error says "forbidden" (4.6: Helm applied the release but
   was not allowed to check it; the workload may be healthy while Helm's history shows the
   revision as failed). The run prints the status word and the revision
   (`helm status -o json`, reduced to those two; never the plain `helm status`, whose NOTES
   section is where charts print generated passwords), and then:
   - "NOT rolled back. To go back: `helm rollback <release> <R> --namespace <ns> --wait`",
     where `R` is **the newest revision whose status is `deployed`; only if there is none, the
     newest `superseded`**. A `superseded` revision can be one that had failed and was later
     replaced, so it is the second choice, and the message says which kind `R` is.
   - "That command is not run for you. It can itself stop halfway and leave the release
     `pending-rollback`; if it does, run it again."
   - No such revision (a first install, or nothing ever succeeded): "there is no earlier
     release to go back to. Fix the chart or the image and re-run; the next run upgrades over
     the failed release" (`upgrade.go:258` v4.0.0, `:231-232` v3.19.0; VERIFIED).
   - The history could not be read: the two commands in general form (`helm history ...`, then
     `helm rollback ... <revision>`).
   A caller's own `--atomic` or `--rollback-on-failure` in `helm_extra_args` keeps working as
   today; the run is still red and prints what the history shows.

#### 4.5 Timeouts and the time budget

A job that hits `timeout_minutes` is cancelled without a verdict; a Helm upgrade killed mid-wait
can leave the release `pending-upgrade`. So the wait must end before the job does.

- The `mode: validate` call records `started_at`. At roll time:
  `budget = job_timeout_minutes * 60 - (now - started_at) - 60`, and
  `wait = min(rollout_timeout_seconds, budget)`. No time is set aside for the undo: the undo is
  one request, and its settle check uses whatever is left, at least 10 s.
- A shortened wait prints a warning with both numbers. **A wait that the budget cut short never
  leads to an undo** (4.11 rule 5): running out of the job's time is not proof that the pods
  failed. Example: `source_wait_seconds: 900` in a 20-minute job (`docs/promote-image.md:65-66`)
  can leave about 140 s for a 300 s wait. A healthy rollout that needs 200 s then ends red with
  state `failed` and "the wait was cut from 300 s to 140 s by `timeout_minutes: 20`; nothing was
  put back; raise `timeout_minutes`". The workload keeps rolling out and becomes healthy.
- Example, defaults: a 15-minute job reaches the roll after 3 minutes. Budget 660 s, wait 300 s
  (not shortened), 360 s left for an undo and its check.
- kubectl with almost no budget: the wait is at least 10 s, with a warning. A kubectl roll, and
  so a kubectl rollback, is never refused for lack of time.
- **Helm is bounded from outside as well.** Helm's `--timeout` is "time to wait for any
  individual Kubernetes operation (like Jobs for hooks)" (`helm upgrade --help`, run here): a
  4-minute hook plus a 5-minute wait is 9 minutes under `--timeout 5m`. So the whole command
  runs under `timeout -s INT -k 20 <budget>`. Helm handles the interrupt
  (`pkg/cmd/upgrade.go:243`, `pkg/action/upgrade.go:435-440`, v4.0.0; `cmd/helm/upgrade.go:234`,
  v3.19.0; VERIFIED that the handler exists) and marks the release failed instead of leaving it
  pending (INFERRED). Where the runner has no `timeout` command, the action warns and runs Helm
  with its own `--timeout` only.
- **Helm with less than 30 s of budget: stop before `helm upgrade`,** state `refused`, "raise
  `timeout_minutes`". Not under `dry_run`, with `rollout_timeout_seconds: 0`, or when the caller
  turned waiting off: those runs do not wait. So: no *kubectl* caller goes red merely for a
  short `timeout_minutes`; a *Helm* caller that waits needs at least 30 s left.
- `promote-image`: `source_wait_seconds` keeps its own rule (`promote-image.yml:308-312`). The
  doc example (`docs/promote-image.md:65-66`) is raised to `timeout_minutes: 30` so both waits
  fit in full.

#### 4.6 Cluster permissions

There is **no permission pre-check**. A `can-i` answer is unreliable for a Role limited by
`resourceNames`, would refuse deployers that work, and could stop a rollback, which
`docs/workflow-contract.md:679-680` forbids. A missing permission shows up after the change, as
state `unverified`.

| Purpose | Verbs | New? |
|---|---|---|
| `set image`, `set env`, `annotate`, the reads by name | `get`, `patch` on deployments / cronjobs | No |
| The undo (one `kubectl patch`) | `patch`, `get` on deployments | **No** |
| `rollout status` | `list`, `watch` on deployments (INFERRED) | **Yes** |
| Diagnostics and digest, best-effort | `list` on replicasets, pods, events | Yes, but a refusal only shortens the output |
| **Helm's `--wait`** | Read access to every kind the chart creates, **and to ReplicaSets**: Helm 3 looks up the new ReplicaSet of each Deployment (`pkg/kube/ready.go:118`, v3.19.0) and does not retry a 403 (`wait.go:93-109`); VERIFIED | **Yes.** A Helm deployer that works today can go red with state `unverified` until it may read ReplicaSets, or until the caller passes `--wait=hookOnly`. Revision 3 was wrong to say Helm needs nothing new. |
| Helm: `helm history` | The release records `helm upgrade` already reads | No (INFERRED) |

The two "Yes" rows are why this is a major. Google's predefined `roles/container.developer`
holds all of them (`container.deployments.get/list/update`, `container.replicaSets.list`,
`container.pods.list`, `container.events.list` among its 386 permissions; VERIFIED with
`gcloud iam roles describe`). Each doc page gains a "Cluster permissions" section.

#### 4.7 What a failure prints, and what it never prints

Goal: someone without cluster access can tell a pull failure from a crash, an out-of-memory
kill, a failed probe or an unschedulable pod. There is no container-log option.

**One rule for every piece of Kubernetes text.** Text reaches the log from three places, and
each can carry application or secret text: an event message; a container's *waiting* message
(on a failed postStart hook the kubelet puts the hook's command and output there:
K `lifecycle/handlers.go:79`, `kuberuntime_container.go:327-332`, `kubelet_pods.go:2343-2344`);
and a condition message (a refused pod creation is copied into the `ReplicaFailure` condition:
K `replica_set_utils.go:131`, `deployment_util.go:160`). All VERIFIED.

`lib.sh` has **one function, `safe_message <source> <reason> <message>`, and one list.** The
reason is always printed. The message is printed, cut to 300 characters, only when the reason is
on the list; otherwise the line says "message withheld; read it in the cluster".

| Source | Reasons whose message is printed |
|---|---|
| Events | `FailedScheduling`, `Pulling`, `Pulled`, `ErrImagePull`, `ImagePullBackOff`, `BackOff`, `Killing`, `OOMKilling`, `FailedMount`, `ScalingReplicaSet`, `ProgressDeadlineExceeded`; and **`Failed` only when the message starts with "Failed to pull image"** |
| Container waiting | `ContainerCreating`, `PodInitializing`, `ErrImagePull`, `ImagePullBackOff`, `ErrImageNeverPull`, `InvalidImageName`, `CrashLoopBackOff`, `CreateContainerConfigError` |
| Conditions | `MinimumReplicasAvailable`, `MinimumReplicasUnavailable`, `NewReplicaSetAvailable`, `NewReplicaSetCreated`, `FoundNewReplicaSet`, `ReplicaSetUpdated`, `ProgressDeadlineExceeded`, `DeploymentPaused`, `DeploymentResumed` |

Why `Failed` is narrowed (review finding 8, VERIFIED): the kubelet uses the one event reason
`Failed` for a container that could not be created or started
(K `kubelet/events/event.go:23-24`), with the runtime's own error text as the message
(K `kuberuntime_container.go:277`, `:292`). That is the same text revision 3 withheld under
`CreateContainerError` and `RunContainerError`.

Withheld on purpose: `Unhealthy`, `FailedPostStartHook`, `FailedPreStopHook`,
`PostStartHookError`, `FailedCreate`, `CreateContainerError`, `RunContainerError`, every other
`Failed`, and every reason not listed.

Printed, with that rule applied: the `rollout status` or Helm error line; Deployment conditions
and ReplicaSet counts; per pod selected by the Deployment's `matchLabels` (Helm:
`app.kubernetes.io/instance`) its name, phase, and per container ready, restart count, waiting
reason, terminated reason and exit code, last terminated reason and exit code; the last 30
events of those objects; and one closing `::error::` (4.11): workload, namespace, seconds waited,
state, what the workload holds now, and how to recover.

Never printed: `kubectl describe pod`, the pod spec, the container termination message, the
plain `helm status`.

#### 4.8 Results: what each run leaves behind

| Situation | Run | State, `verified` | Workload afterwards | Annotation and marker |
|---|---|---|---|---|
| Healthy rollout | Green | `rolled-out`, `true` | This run's image | Written |
| **kubectl: rollout proven failed, undo worked** | **Red** | `undone`, `false` | **The earlier image and `APP_VERSION`, healthy** | Not written; both still name the earlier commit, which is what runs |
| kubectl: old values put back, not seen healthy in time | Red | `undo-unsettled`, `false` | The earlier values; health unknown | Not written |
| kubectl: the undo was not applied | Red | `undo-failed`, `false` | This run's image, not healthy | Not written |
| Rollout failed and nothing was put back: any Helm failure; `undo_on_failure: false`; **the workload was already failing before the run**; the wait was cut short; any other rule of 4.11 | Red | `failed`, `false` | As this run left it. The message says why nothing was put back and how to recover. | Not written |
| Another deploy overtook this one | Red | `superseded`, `false` | The other run's image; untouched by this run | Not written |
| The wait could not confirm it (4.3 row d, 4.4 step 5), or a read-back failed | Red | `unverified`, `false` | This run's image | Not written |
| Deployment is paused (and the run waits) | Red, before any change | `paused`, `false` | Unchanged | Not written |
| Unreadable workload; Helm release busy; Helm without time | Red, before any change | `refused`, `false` | Unchanged | Not written |
| `spec.replicas` is 0 | Green with a warning "no pod was started; this image is unproven" | `no-replicas`, `false` | This run's image | Written |
| Same image string as before, including a re-used mutable tag | Green if what runs is healthy. Notice: "the image reference did not change; no rollout was started". | `unchanged`, `true` if healthy | Unchanged | Written |
| CronJob | Green | `cron-updated`, `false` | The new image, first used at the next scheduled run | Written |
| `rollout_timeout_seconds: 0` (a paused Deployment included), or the caller's `--wait=false` / `--wait=hookOnly` | Green, warning | `not-waited`, `false` | This run's image, unchecked | Written |
| `dry_run` | Green | `dry-run`, `false` | Unchanged | Not written |
| Job cancelled or killed during the wait | Cancelled | (no outputs promised) | This run's image. Nothing is undone; the by-hand command was printed before the wait | Not written |

Under RollingUpdate the old pods keep serving while the new ones fail, so an undo usually costs
nothing. Under `Recreate` the old pods are stopped first: the service is down from the moment
the new pods fail until the undo's pods are ready. The undo shortens that outage; it cannot
prevent it.

#### 4.9 Outputs of the action

Written by `finish` before every exit, including the failing ones. Another plan in this
workspace depends on `verified`, `state` and `image`; those three keep their names and meanings.

| Output | Value |
|---|---|
| `state` | From revision 2: `rolled-out`, `unchanged`, `no-replicas`, `cron-updated`, `not-waited`, `dry-run`, `superseded`, `failed`, `paused`, `unverified`. **NEW:** `undone`, `undo-unsettled`, `undo-failed` (kubectl only), `refused`. **Narrowed:** `failed` = the roll failed and this run put nothing back; `paused` = decided before any change; `unverified` also covers a failed read-back and "the wait failed but the workload reports complete". |
| `verified` | `true` only when this run's image is live and healthy: the wait passed, the workload still held this run's image (Helm: this run's revision is the newest and `deployed`), and at least one replica is wanted. `false` in every new state. The one value a later step should gate on. |
| `image` | The image reference read back from the workload at the last read of the run (kubectl path). Whenever `verified` is `true` this is this run's image, as before. After an undo it is the image that was put back. |
| `previous_image` | **NEW.** The image the container held before this run changed it. |
| `image_digest` | The `sha256:` digest that the ready pods report for that container, when they all report the same one; empty otherwise, after an undo, and on the Helm path. |
| `revision` | The Deployment's revision number at the last read. |
| `waited_seconds` | How long the wait took. |

There is no separate "undone" output; `state` says it.

#### 4.10 Existing mechanisms: reuse, supersede or drop

| Existing thing | Decision |
|---|---|
| Composite action + stamped remote ref (2026-10-21, 2026-12-12 entries) | **Reuse.** |
| `source_wait_seconds`: naming, `0` = off (2026-07-28 entry) | **Reuse** the convention. Its hard rule against `timeout_minutes` is **not** copied; a run-time budget replaces it (4.5). |
| `run-db-job.yml:232-264`: status on failure, no log lines | **Reuse** the approach. |
| 2026-07-15 "live-commit stamping": annotate during the roll; marker "best-effort ... the roll already happened" | **Supersede in part**: both are written only after the rollout is confirmed. |
| 2026-07-15 "transient rollback fenced out-of-band"; `docs/release-process.md:111-116` | **Keep, and state why the undo does not break it.** That rule is about moving a *live* release backward. An undone run never became live: no marker, no annotation, no baseline change. `docs/release-process.md` gains one paragraph saying this. |
| 2026-07-15 "`rollback-service` built; no pin": "nothing autonomously undoes a rollback" | **Keep, as a rule the undo must obey.** An undo restores only what its own run changed, and only if those fields still hold that run's values. A rollback that lands during a failing deploy is never touched: the deploy ends `superseded`. |
| "Helm deploys omit `--atomic`" (`docs/workflow-contract.md:713`) | **Decided by the owner, 2026-12-15: no automatic Helm undo in this release.** A failed Helm run prints the recovery command. :713 records the decision; :219-222 stays true. Helm undo is a `TODO.md` item with the notes of section 9. |
| `kubectl rollout undo` | **Not used** (2.5). |
| The fail-closed forward-only guard of `deploy-cloud-run.yml:381-398` | **Reuse** in unit X2 (section 13). |
| `docs/workflow-contract.md:679-680` | **Reuse**: no pre-check. |
| Vendored `scripts/workflow_preflight.py`, `scripts/command_calls.py` | **Not edited.** |
| `tests/action_steps.py:76-84` `job_steps` | **Change** (wave 2): expand an own-action step in place. |

#### 4.11 Undo on the kubectl path

**The rule, as decided by the owner on 2026-12-15:** on the kubectl path, when the new pods do
not come up, the run goes red and the workflow puts the old version back, by default. If the
workload was already failing to come up when the run began, nothing is put back, and the message
says why. `rollback-service` follows the same rule. The run stays red after a successful undo,
and the success marker is never posted.

**The trigger: every one of these must hold.** If one does not, the run is red with state
`failed` (or the state of 4.3 rows a, b, d) and one sentence naming the rule.

| # | Rule | If not: the sentence |
|---|---|---|
| 1 | kubectl path, a Deployment, `undo_on_failure` true, not `dry_run`, `rollout_timeout_seconds` above 0 | (CronJob, Helm, wait off: nothing to say; `false`: "NOT put back: `undo_on_failure` is false") |
| 2 | **The workload was healthy before this run changed it:** the first read showed the rollout complete and no missed deadline | "The workload was already not healthy before this run began (`<n>` of `<m>` ready), so there is no working version to put back. Nothing was put back." This also covers a run that starts while another workflow's bad deploy is still rolling out. |
| 3 | **Only this run changed the Deployment:** both change commands succeeded, and each returned object's `generation` was exactly one above the picture before it | "Another change reached the Deployment at the same time as this run's, so this run cannot tell its own change apart. Nothing was put back." |
| 4 | **The earlier version can be named:** the image reference changed, or it is pinned by digest (`@sha256:`) | "The image reference did not change (a re-used tag); putting back a reference cannot put back the earlier content. Nothing was put back." |
| 5 | **The failure is proven, not assumed:** either the full `rollout_timeout_seconds` the caller asked for has passed, not shortened by the job's time, or the Deployment carries a `ProgressDeadlineExceeded` that was not there before the run and that the controller set after seeing this run's change. An early exit of `rollout status` is never enough; the action keeps waiting (4.3 step 5). | "The wait was cut from `<R>` s to `<W>` s by `timeout_minutes`; that is not proof of failure. Nothing was put back." |
| 6 | **A fresh read agrees:** the workload still holds this run's image, and its own status shows the rollout incomplete | (rows b and d of 4.3) |
| 7 | **The server agrees:** the tests inside the undo request pass | `superseded`: "another change replaced this run's values just before the undo; nothing was undone." |

**What is restored.** The undo list of 4.3: the image of the container named `svc_name`, and the
`APP_VERSION` entry of every container and init container, each put back to the value in the
before picture (or removed, where it did not exist). The annotation needs no restore: a failing
run never wrote it. Nothing else is touched. Everything is restored in **one** request, so the
undo is one rollout.

**The request.** `kubectl patch deployment/<svc> --type=json -p <patch>`. For each entry it
holds a `test` (the container at this position still has this name, and the field still holds
exactly what this run set) and then the `replace`, `add` or `remove` that restores it:

```json
[{"op":"test","path":"/spec/template/spec/containers/0/name","value":"api"},
 {"op":"test","path":"/spec/template/spec/containers/0/image","value":"<this run's image, as stored>"},
 {"op":"replace","path":"/spec/template/spec/containers/0/image","value":"<the earlier image>"},
 {"op":"test","path":"/spec/template/spec/containers/0/env/2","value":{"name":"APP_VERSION","value":"<new>"}},
 {"op":"replace","path":"/spec/template/spec/containers/0/env/2","value":{"name":"APP_VERSION","value":"<old>"}}]
```

A JSON patch is applied whole or not at all, and a failed `test` rejects it: the API server
answers 422 (K `apiserver/.../handlers/patch.go:403-414`, VERIFIED in source), and kubectl's
client-side path does the same (run here with `--local`: a wrong `test` value gives `error:
testing value ... failed: test failed`, exit 1, object untouched). **So the check and the undo
are one step, and there is no window between them.** The server-side half is proven only by the
`kind` job (5.2), which is why that job is required.

**Edge cases.**

- **`revisionHistoryLimit: 0`.** No effect: the undo uses the before picture, not ReplicaSet
  history. When the old ReplicaSet still exists the controller reuses it, because the restored
  template is identical (K `deployment/sync.go:142`, `:243`; `deployment_util.go:619-629`), so
  under RollingUpdate the old pods that never stopped are kept (INFERRED).
- **`Recreate`.** Same code; the outage is described in 4.8.
- **A mutable tag that did change** (from tag A to tag B): the undo puts back tag A. If A was
  re-pushed since, the content behind it is the new content. The docs say that the undo restores
  references and that only digests or one tag per commit make it exact.
- **A cancelled or killed job is not undone.** A cancel is a person saying stop. The runner
  signals only the step's own process (INFERRED), so a handler inside a child script would not
  run; the step therefore `exec`s the script, there is no handler, and the by-hand command is
  printed *before* the wait starts (4.3 step 4). The time budget is what keeps a job timeout
  from landing mid-wait.

**`rollback-service`.** Same rules. Its usual case is exactly rule 2: an operator rolls back
because the live version is failing to come up, and then nothing is put back if the rollback
target fails too; the message says the workload is on the rollback target, which did not start,
and that the version before it was already failing. When the live version was running (healthy
pods, wrong behaviour) and the rollback target cannot start, the workload is put back to the
version the operator was leaving, at full capacity, and the message says: "The rollback target
`<V1>` did not start. The workload was put back to `<V2>`, the version this rollback was meant
to replace. It is NOT on the rollback target."

**The closing `::error::` per state.** Always exit 1. Messages print image references, never an
environment value.

- `undone`: "Rollout of `<X>` to `<ns>/<svc>` failed after `<N>` s. The workload was put back to
  `<Y>` and is healthy again. This run is red; no Deployment record and no annotation were
  written, so the environment still shows the earlier commit as live. Fix the image and re-run."
- `undo-unsettled`: "... The earlier values (`<Y>`) were put back, but the workload was not seen
  healthy within `<M>` s. Check it in the cluster."
- `undo-failed`: "... **and the undo was not applied** (`<reason>`). The workload still has
  `<X>`, which is not healthy. To put it back by hand: `kubectl -n <ns> set image
  deployment/<svc> <svc>=<Y>`, or run `rollback-service`."
- `failed`: the rule's sentence from the table, then the same by-hand command.

**Marker and annotation after an undo.** Neither was written by the failing run, so both still
name the earlier commit, and the earlier commit is what runs. Forward-only allows a re-run of
the failed commit (it is ahead of the baseline) and of the earlier one ("candidate equals
live"). The docs define the annotation as "the last commit a run proved live".

### 5. Tests first (red), concretely

**5.0 Harness fix, before anything else.** `job_steps` returns the job's own steps with each
own-action `uses:` step replaced in place by that action's steps. Proof required from the
builder: every runner in `step-bodies` prints the same "examined" counts before and after, and a
new check asserts that a job which mixes own steps with an own action yields both.

**5.1 Red by behaviour, not by a missing file.** New runner
`tests/run_roll_k8s_workload_tests.py`. The same cases run against **today's inline bodies** and,
after wave 3, against the action.

- **A name map and an environment map per workflow.** The step is "Roll workload (kubectl)" /
  "Roll workload (helm)" in `deploy-gke-service.yml` and `deploy-cluster-keyed.yml`, and "Roll
  GKE (kubectl)" / "Roll GKE (helm)" in `promote-image.yml` and `rollback-service.yml`. Today's
  bodies read `SVC`, `IMAGE`, `NS`, `WORKLOAD_TYPE`, `APP_VERSION`, `COMMIT`, `DRY_RUN`
  (`deploy-gke-service.yml:357-381`); the action's scripts read the names `action.yml` gives
  them. One table maps a case's values to both.
- **Two ways to run.** An inline body runs through `bash -c`. The action's scripts run **by
  path**, because under `bash -c` they cannot find `lib.sh` (2.7).

Stubs: `kubectl` and `helm` append their arguments to a calls file and answer from files named
in the environment. `get` and `rollout status` answer from a numbered sequence, so a case can
make the workload or the wait change between calls. `set image -o json` prints a chosen object
or nothing. A `timeout` stub records its arguments and runs the rest (this laptop has no
`timeout`; CI does). The clock is the fake one of 2.7.

The red evidence to paste into the PR: case 2 against today's `deploy-gke-service.yml` body
returns **rc 0, with `annotate` in the calls file and no `rollout status`**.

Cases, each citing the doc sentence it enforces:

1. Healthy: `get`, `set image`, `set env`, `rollout status ... --timeout=300s`, `get`, one
   `annotate`; rc 0; `state=rolled-out`, `verified=true`.
2. The wait fails for the full time with `undo_on_failure=false`: rc non-zero; no `annotate`; no
   `patch`; `state=failed`; "NOT put back: `undo_on_failure` is false".
3. Overtaken: the read after the wait returns another image, with the wait passing and failing:
   rc non-zero, no `annotate`, no `patch`, `state=superseded`, both images named.
4. The wait fails but the read shows the rollout complete: `state=unverified`, both verbs named,
   no `patch`. Same state when that read fails three times.
5. Replicas 0; unchanged; paused with a wait: no `set image` call, `state=paused`; **paused
   with `rollout_timeout_seconds=0`: not refused, no first `get`, `state=not-waited`**;
   unreadable first `get`: no `set image`, `state=refused`.
6. CronJob: no `rollout status`, no `patch`; read-back by container name; another image gives
   `superseded`.
7. `dry_run`, and `rollout_timeout_seconds=0`: no wait, no `patch`; one `annotate` each.
8. Budget: the examples of 4.5 give exactly those numbers; kubectl with no budget left still
   waits 10 s; Helm with under 30 s stops before `helm upgrade` with `state=refused`, but not
   under `dry_run` or with `0` (`job_timeout_minutes=1` in both).
9. Helm, flags: the action's `--timeout` last; a caller `--timeout 15m` produces the warning;
   the command runs under `timeout -s INT -k 20 <budget>`; no plain `helm status` call; **no
   `helm rollback` call in any case of this file**.
   9b. `helm_extra_args` with `--wait=hookOnly` and `--wait=false`, helm rc 0:
   `state=not-waited`, `verified=false`, a warning, no second `--wait`. `--wait=legacy` waits.
   9c. `helm upgrade` answers "another operation ... is in progress" twice, then works: three
   `helm upgrade` calls 10 s apart. It never works: `state=refused`, the message names the other
   operation.
   9d. A 6-minute job, 20 s used, a hook slower than the budget: `timeout` gets 280 and
   `--timeout` is `280s`; `timeout` returns 124: `state=failed`, the recovery command printed.
   9e. Every `helm history` and `helm status` call carries `--namespace` and the caller's
   `--kube-context` / `--kubeconfig`, given as `--flag value` and as `--flag=value`.
   9f. First read answers "release: not found": first install. First read fails with any other
   text: not reported as a first install; after rc 0 the state is `unverified`.
   9g. rc 0, the history afterwards shows `L+1` `deployed`: `rolled-out`, `verified=true`. A
   newer revision: `superseded`.
   9h. rc 1 with "forbidden" and revision `L+1` present: `state=unverified`, the message names
   read access to ReplicaSets.
   9i. The recovery command: with revisions 5 `deployed` and 6 `failed` it names 5; with 4
   `superseded`, 5 `superseded`, 6 `failed` it names 5 and says "superseded"; with no earlier
   revision it says there is none; the `pending-rollback` sentence is present.
10. Diagnostics: the marker string `S3CRET` placed in (a) an `Unhealthy`, a
    `FailedPostStartHook` and a `FailedCreate` event message, **and a `Failed` event whose
    message starts "Error:"**, (b) a waiting message with reason `PostStartHookError`, (c) a
    `ReplicaFailure` condition message with reason `FailedCreate`, never reaches the output. A
    `FailedScheduling` event, **a `Failed` event starting "Failed to pull image"**, a
    `CrashLoopBackOff` waiting message and a `ProgressDeadlineExceeded` condition do.
11. Outputs: every state of 4.9 is written on its exit path; `image_digest` set when two ready
    pods agree; `previous_image` set; no output named `undone`.
12. Wiring, per workflow (4 files): a `mode: validate` call before the first build, push or
    retag step; a `mode: roll` call for both methods; the marker step after it; no
    `continue-on-error`; the marker's `if:` contains none of `always()`, `failure()`,
    `cancelled()`; both new inputs exist with defaults `300` and `true` and reach the action;
    each action step is a single `exec bash ...` line.
13. The runner prints how many cases and workflows it examined and fails on zero.
14. **The undo and its trigger rules (kubectl).**
    a. Everything holds: calls are `get`, `set image`, `set env`, `rollout status` (failing for
       the full time), `get`, the diagnostics, **one** `patch --type=json`, `rollout status`,
       `get`. The patch tests each container name, the image as stored and each `APP_VERSION`
       entry (two containers and an init container), and restores the before values; an entry
       that did not exist before is removed. `state=undone`; `image` is the earlier image; no
       `annotate`; the diagnostics precede the `patch`.
    b. The image as stored differs from the image as typed: the healthy case is `rolled-out`,
       and the failing case tests the stored form.
    c. `patch` rejected and the next `get` shows another image: `superseded`, one `patch` call.
    d. `patch` rejected and the next `get` still shows this run's image: one retry, then
       `undo-failed` with the by-hand command.
    e. The settle check fails: `undo-unsettled`.
    f. **Rule 2:** the first `get` shows an incomplete rollout, or a `ProgressDeadlineExceeded`:
       no `patch`; `state=failed`; "already not healthy before this run began".
    g. **Rule 5, an API blip:** the first `rollout status` exits 1 at once, the second exits 0:
       two `rollout status` calls, `state=rolled-out`, no `patch`.
    h. **Rule 5, a new deadline:** `rollout status` exits 1 early and the read shows a
       `ProgressDeadlineExceeded` that the first `get` did not have: the wait ends early and the
       undo runs.
    i. **Rule 5, a shortened wait:** the budget cuts 300 s to 140 s and the rollout is not
       complete: no `patch`; `state=failed`; both numbers in the message.
    j. **Rule 3:** the object `set image` returns has a generation two above the first `get`: no
       `patch`. `set env` exits 1: the run reads the Deployment before reporting, no `patch`.
    k. **Rule 4:** same tag, new `APP_VERSION`: no `patch`, the re-used-tag sentence. Same
       digest reference, new `APP_VERSION`: the undo runs.
    l. The by-hand notice is printed before the first `rollout status` call.
    m. `rollback-service` mapping: the two messages of 4.11.

**5.2 One live check on a throwaway cluster: required.** It is the only place where the
server's rejection of a failed `test` is seen, and the undo rests on it. One CI job creates a
`kind` cluster inside the GitHub runner (no cloud account, no credentials, nothing shared) and
runs the action's two scripts against real objects. It is a make target (`k8s-live`), so
`tests/run_ci_make_tests.py` stays satisfied, and it joins the "all green" gate. Cases:

- a healthy image: `rolled-out`;
- an image whose command is `false`: `undone`, the earlier image and `APP_VERSION` back on every
  container, the old pods never restarted;
- **a change between the read and the undo, made repeatable by a kubectl wrapper:** a small
  script named `kubectl`, first on `PATH`, that, when it is asked to `patch`, first changes the
  image with the real kubectl and then passes the call through. Expected: the server rejects the
  patch, the workload keeps the other image, `superseded`;
- a second change made during the wait: `superseded`, nothing undone;
- the trigger rules on a real controller: a Deployment already failing before the run (no undo);
  a Deployment that still carries an old `ProgressDeadlineExceeded` while healthy pods roll (no
  early failure); a wrapper that fails the first `rollout status` once (the wait resumes);
- a service account without `list`/`watch`: `unverified` when healthy, `undone` when broken;
- `Recreate`; `revisionHistoryLimit: 0`;
- Helm 3 and Helm 4 with a tiny chart: a failed upgrade is red, nothing is rolled back, and the
  printed command names the right revision and works when typed; a busy release is waited for;
  a service account that cannot read ReplicaSets gives `unverified` on Helm 3.

The builder runs only the stub runners by path to see red and later green; the full suite and
the live job run in GitHub CI (public repository).

### 6. Release type: major, settled

Owner ruling, already recorded: "A release in which any workflow starts needing a permission it
did not need before, or a precondition it now fails without ... is a **major** release"
(`docs/workflow-contract.md:602-604`; `README.md:201-202`; `DECISIONS.md:570` ruling (1) and
`:627` "Q3 (A)"). This change adds needed permissions (4.6) and preconditions a run now fails
without. It is therefore **v8.0.0**.

The release notes open with what a caller sees after repinning:

- runs take up to `rollout_timeout_seconds` longer;
- a run that was green over a broken rollout is red;
- **kubectl:** when the workload was healthy before and the full wait has passed, the workload
  is put back to the earlier image and `APP_VERSION` (`undo_on_failure: false` turns that off).
  A healthy rollout slower than the wait is red and undone until `rollout_timeout_seconds` is
  raised. A workload that was already failing, a wait cut short by `timeout_minutes`, and a
  re-used tag are red and not undone;
- **Helm:** a failed upgrade is red, is **not** rolled back, and prints the command to do so; a
  `--timeout` in `helm_extra_args` is ignored; `--wait=false` or `--wait=hookOnly` there means
  "not verified"; a Helm run with less than 30 s left is refused before the upgrade; a release
  busy with another operation is waited for; **Helm's wait needs read access to ReplicaSets**;
- a paused Deployment is red and is not changed (unless the wait is `0`);
- an identity without `list`/`watch` on deployments gets `unverified`;
- a rollback started while a promote for the same environment is waiting queues behind it, as
  before, and that queue is now up to one wait longer;
- the annotation is written after the rollout;
- if unit X2 ships: with `enforce_forward_only`, a GitHub API error while reading deployments
  is red instead of "no baseline, allowed". A job without `deployments: read` now sees that.

Also settled: no log-lines input; no backport to the v1 line (`README.md:196-197`); no release
without the owner's explicit word.

### 7. Order of work, by file

Preconditions (dispatcher): a critic pass on this revision; copy the approved plan to
`plans/2026-12-15-gke-rollout-wait.md`; a worktree on its own branch; agree with the other plan
which one edits `deploy-gke-service.yml` and `promote-image.yml` first. No two units in a wave
touch the same file.

| Wave | Unit | Files | Done when |
|---|---|---|---|
| 1 Docs | A | New `docs/roll-k8s-workload.md`; `README.md` action row (`scripts/check_docs_coverage.py:43-50`) | Inputs, outputs, order, the 4.8 table, permissions, failure output, the seven trigger rules with their sentences, the Helm recovery command. |
| 1 Docs | B | `docs/deploy-gke-service.md` (incl. :130-136), `docs/promote-image.md` (incl. :65-66, :226-228), `docs/deploy-cluster-keyed.md`, `docs/rollback-service.md` (incl. :126-129), `docs/release-process.md` | Each has "What a green run means", "What a red run leaves behind" and "Cluster permissions"; both inputs are in the tables, with "kubectl only" on `undo_on_failure`; the annotation is "the last commit a run proved live", read by no guard; `release-process.md` gains the paragraph of 4.10. |
| 1 Docs | B2 | `docs/workflow-contract.md` :713 only | The line records the owner's decision (no automatic Helm undo in v8.0.0). :219-222 is left as it is: it stays true. |
| 2 Tests | C | `tests/action_steps.py` (`job_steps`), plus its check | 5.0 proof: counts unchanged. |
| 2 Tests | D (after C) | New `tests/run_roll_k8s_workload_tests.py`, new `tests/run_k8s_wait_coverage_tests.py`, `Makefile` (`step-bodies`) | Red as in 5.1, with the rc 0 evidence saved. |
| 3 Code | E | New `actions/roll-k8s-workload/` (5 files) | Cases 1-11 and 14 green against the action; shellcheck clean. |
| 3 Code | E2 (after E), **required** | New `tests/live/roll_k8s_live.sh`, the kubectl wrapper and a tiny chart beside it; `Makefile` (target `k8s-live`); `.github/workflows/ci.yml` (one job, in the "all green" gate) | The live job of 5.2 is green on the pull request, on Helm 3 and Helm 4. |
| 3 Code | F (after E) | The four workflow YAMLs: the two inputs, the `validate` call, the `roll` call replacing both roll steps, the comment at `deploy-gke-service.yml:375` | Cases 12-13 and the coverage runner green; existing runners still green. |
| 3x, droppable | X1 (after F) | Section 13: two doc lines, a new test, one step in `deploy-gke-service.yml` and `deploy-cloud-run.yml`, `Makefile` | Its red test is red on today's files and green after. |
| 3x, droppable | X2 (after X1) | Section 13: two doc lines, `tests/run_deploy_env_tests.py`, the guard step in `deploy-gke-service.yml` and `promote-image.yml` | Its red test is red on today's files and green after. |
| 4 Records | G | `catalog.json` via `python3 scripts/gen_catalog.py` (`AGENTS.md:170`); `DECISIONS.md` entries: this fix with its RCA and the three owner decisions, and one each for X1 and X2 if built; release-notes text; `TODO.md` items (section 9), `TODO.md:274` closed if X1 is built | `make catalog`, `make docs-coverage` green in CI. |
| 5 Release | H | `make release-stamp VERSION=v8.0.0`; "Create a merge commit" (`README.md:255-266`) | **Only on the owner's explicit word.** |

Refs before the stamp: the new `uses:` lines are written in the repository's SHA form, never a
tag form (`DECISIONS.md:449`). A PR that adds a new inner call is the release PR
(`README.md:264-266`); it stays unmerged until the owner asks for the release. Adoption in
calling repositories is handed to each owning session after the release.

### 8. Prevention check

`tests/run_k8s_wait_coverage_tests.py`, in `step-bodies`.

- Reads every `run:` body in `.github/workflows/*.yml` and `actions/*/action.yml`, and every
  `actions/**/*.sh`, with backslash-continued lines joined.
- **Commands are found by position, not by text.** A `kubectl <verb>` or `helm <verb>` counts
  only where a command can start (line start, or after `;`, `&&`, `||`, `|`, `$(`, `then`,
  `do`, `!`), with a leading `timeout ...` or `exec` skipped. Words inside a quoted string, an
  `echo`, a `printf` or a here-document are message text. So the printed recovery commands
  ("`kubectl ... set image ...`", "`helm rollback ...`") are not commands. If the shell lexer in
  the vendored `scripts/command_calls.py` returns command words per body, the test imports it;
  if not, the test carries a small splitter. (Only that file's header was read.)
- Read-only verbs are an explicit allow-list (`get`, `describe`, `logs`, `events`, `auth`,
  `version`, `config`, `rollout status`, `rollout history`, `helm status`, `helm history`,
  `helm version`, and anything with `--dry-run=client`). **Anything else is a change.**
- **Each changing command is allowed in one named function, exactly once:**

  | File | Function | Command |
  |---|---|---|
  | `roll-kubectl.sh` | `change_workload` | `kubectl set image`, `kubectl set env` |
  | `roll-kubectl.sh` | `undo_change` | `kubectl patch` |
  | `roll-kubectl.sh` | `stamp_commit` | `kubectl annotate` |
  | `roll-helm.sh` | `upgrade_release` | `helm upgrade` |

  **`helm rollback`, `helm uninstall` and `kubectl rollout undo` are allowed nowhere as
  commands.** `lib.sh`, `validate.sh` and every other file hold no changing command.
- **Order is checked on `main`, by function call:** `change_workload` before `wait_rollout`;
  `undo_change` and `stamp_commit` after `decide`; each called from exactly one place. The
  dry-run, CronJob and not-waited branches reach the same single `stamp_commit` call.
- `upgrade_release` contains the token `--wait`; that it is added only when the caller has no
  wait flag is asserted by case 9b. Neither script contains a `trap`.
- Elsewhere a change needs a waiver in the test: file, step name, reason from a closed set
  (first member `not-a-workload`, for `manage-config-secrets.yml:343-350` and :393-398). A
  waiver that matches nothing fails.
- No step that calls the action, and no step inside it, may carry `continue-on-error`.
- Self-checks: a synthetic body with `kubectl set image` is flagged; `timeout -s INT 5 helm
  upgrade x y` is flagged as `helm upgrade`; `echo "run: helm rollback x 3"` is not flagged.
- Prints "examined W workflows, A action files, B bodies; K commands, C changing, V waived" and
  fails when a count is zero.

### 9. Findings outside this fix (for `TODO.md`, not built here)

- **Automatic undo on the Helm path** (deferred by the owner, 2026-12-15). Notes for whoever
  builds it: use an explicit `helm rollback <release> <revision>`, not `--atomic` (deprecated
  in Helm 4, and it uninstalls a failed first install, `install.go:550-557`) and not
  `--rollback-on-failure` (absent in Helm 3); pick the newest `deployed` revision, because a
  `superseded` one may have failed; a rollback can leave `pending-rollback`; `helm rollback`
  does not check for another operation in progress (no such check in `pkg/action/rollback.go`
  at v4.0.0 or v3.19.0), so it has no equivalent of the kubectl test-and-set; a first install
  has nothing to go back to.
- Two rollouts per deploy when `app_version` is set.
- `azure/setup-helm` pins no Helm version in four workflows.
- The concurrency groups of the four workflows differ for the same workload (2.5). The image
  check detects an overtaken run and the undo cannot run over it; one key per workload would
  serialise them.
- A failed rollout records nothing on the GitHub environment (a `failure` status would show it).
- The Kubernetes guards have no fallback to the annotation, unlike Cloud Run
  (`deploy-cloud-run.yml:360-418`).
- The one-call window between the image check and the annotate (4.3).
- `promote-image` retags before it rolls (:449, :538): a promote whose rollout fails leaves the
  release tag on an image that is not live.
- Summary steps interpolate `${{ inputs.svc_name }}` and `${{ inputs.namespace }}` in `run:`
  (`deploy-gke-service.yml:438-441`, `deploy-cluster-keyed.yml:486-489`).
- The guard reads only the newest 30 deployments (`per_page=30`); an environment with more than
  30 newer non-successful records would lose its baseline.

### 10. Not verified

1. Nothing was run against a cluster or in CI. Unit E2 (5.2) is where items 2, 4 and 11-14 get
   checked.
2. `kubectl rollout status`: that it needs `list` and `watch`; that a refusal of those shows
   only as a timeout; that it passes at once with 0 replicas and waits out a paused Deployment.
3. GitHub: the implicit `success()` on the marker's `if:`; that outputs written before a
   failing exit of a composite action reach later steps; **that the runner signals only the
   step's own process on a cancel, and what a script does in the seconds before the kill** (the
   reviewer's statement, not checked here; the design avoids relying on a handler either way).
4. Helm: that the last `--timeout` wins; that an interrupt leaves the release `failed` and not
   `pending-upgrade`; that `helm history` on a missing release answers "release: not found";
   which major `azure/setup-helm` installs; what Helm 4's default wait reads (only Helm 3's
   ReplicaSet lookup was read); that a 403 during Helm's wait puts "forbidden" in its error.
5. Which reasons can carry application or secret text. The lists of 4.7 are the safe side of an
   inference.
6. That pods report a usable digest in `imageID` on every runtime.
7. That gcloud's Cloud Run commands block and fail on a bad revision.
8. The pin and zizmor checks on a branch with a new inner call before the stamp (read, not run).
9. **The owner's decisions reached this plan through the coordinating session**, which states
   the owner gave D1, D2 and D3 to it directly on 2026-12-15. This plan did not hear them from
   the owner.
10. Consumers: only repositories cloned on this machine, to depth 6.
11. That the API server rejects a JSON patch whole when a `test` fails (read in source; run on
    kubectl's client-side path only).
12. That the controller reuses the old ReplicaSet when the restored template is identical, and
    that removing an added `APP_VERSION` entry gives a template identical to the earlier one.
13. That `set image` and `set env` each raise `generation` by exactly one and read the object
    before patching; that `set env -o json` prints nothing when nothing changed.
14. That the controller writes a new `ProgressDeadlineExceeded` only after it has seen the
    generation it applies to, so that rule 5's second branch cannot fire on another change.
15. That `kind` is present on GitHub-hosted Ubuntu runners.
16. The arithmetic in the review's example (about 210 s of budget, a 140 s wait) was not
    recomputed; the rule does not depend on it.
17. X1: no real workload-identity run was made. That `setup-gcloud`, `gcloud auth
    configure-docker` and `get-gke-credentials` take the file's path only from the three
    environment variables; that a later write to `$GITHUB_ENV` replaces the value the auth
    action exported; that the auth action's after-step copes with the moved file; that GitHub
    ends the request token with the job; the source lines after
    `workload_identity_federation.ts:197`.
18. X2: `docs/promote-image.md:246` and `docs/deploy-gke-service.md:141-142` ("fails closed")
    are cited from the other plan, not re-read here.
19. The other plan was read in four short ranges (its lines 84-92, 104-112, 292-302, 690-700).
    It also proposes a state `absent` for a missing Deployment; 4.3 step 1 is where it attaches.

### 11. The owner's decisions

All three were given on 2026-12-15 (see section 10 item 9 for how they reached this plan).

- **D1.** Automatic undo is on by default for the kubectl path only in this release. A failed
  Helm deploy still waits, goes red, skips the success marker, and prints the exact recovery
  command. Helm undo is a `TODO.md` item.
- **D2.** `rollback-service` undoes like every other deploy.
- **D3.** If the workload was already failing to come up when the run began, nothing is put
  back, and the message says why. This holds for every workflow.

Earlier, also settled: the wait is on by default; the release is a major; no release without
the owner's word.

**No question is open.** Two things the owner has been told and may drop at approval: units X1
and X2 (section 13). Choices built as stated unless the owner says otherwise: a cancelled job is
not undone; callers can turn the undo off; a paused Deployment is refused before any change
when the run waits; the default wait stays 300 s.

### 12. What changed, per finding

#### Revision 4: owner decisions D1-D3 and the review of revision 3 (Appendix B)

| # | Finding | Checked in source? | Outcome |
|---|---|---|---|
| D1 | No Helm undo in this release | n/a | Helm rollback, its revision choice, its states, its time reserve and tests removed; 4.4 rewritten; section 9 item. |
| D2 | `rollback-service` undoes too | `rollback-service.yml:370` checks the image first: yes | The question, option C and the "image was deleted" example are gone (4.11). |
| D3 | Nothing put back when already failing | n/a | Rule 2 of 4.11; test 14f. |
| 1a | One API blip ends `rollout status` | Yes: K `cmd/rollout/rollout_status.go:161-175` | **Adopted:** the action keeps waiting after an early exit (4.3 step 5); test 14g. |
| 1b | An old `ProgressDeadlineExceeded` fails it at once | Yes: K `polymorphichelpers/rollout_status.go:75-79`, `deployment/sync.go:165-175` | **Adopted:** only a *new* deadline condition ends the wait; rules 2 and 5; test 14h. |
| 1c | A shortened wait undoes a healthy rollout | Yes: `docs/promote-image.md:65-66` | **Adopted:** a wait cut by the budget is red with no undo (4.5, rule 5); test 14i. The time reserve is gone with it. |
| 2 | The undo can restore a version that was already down | n/a | Adopted as D3. |
| 3 | Helm revision choice | n/a | **Adopted for the printed command:** newest `deployed`, `superseded` only if none (4.4); test 9i. |
| 4 | `pending-rollback` | n/a | **Adopted:** stated beside the printed command. |
| 5 | Helm 3's wait reads ReplicaSets; a 403 is not retried | Yes: `ready.go:118`, `wait.go:93-109`, v3.19.0 | **Adopted:** `unverified`; 4.6 corrected; release note; test 9h. |
| 6 | Confirm this run's revision; is the busy loop still worth it | n/a | **Adopted:** `verified=true` only when `L+1` is the newest and `deployed`. The loop is **kept, reduced** to a retry on Helm's own "in progress" answer: without it a rollback during a waiting deploy fails at once, which is the case the review of revision 2 raised. |
| 7 | Helm reads lack `--namespace` and connection flags; "first install" | Yes (revision 3 text) | **Adopted** (4.4 step 2); tests 9e, 9f. |
| 8 | Event reason `Failed` leaks | Yes: K `kubelet/events/event.go:23-24`, `kuberuntime_container.go:277`, `:292` | **Adopted:** `Failed` printed for image pulls only; test 10. |
| n1 | A change between the first read and `set image` | n/a | **Adopted, adjusted:** the rule is "one generation step per change command" (rule 3), because this run makes up to two changes, not "the first read's plus one". |
| n2 | A change command may error after the server applied it | n/a | **Adopted:** re-read before reporting; and no undo in that run (rule 3). |
| n3 | A re-used tag with a new `APP_VERSION` | n/a | **Adopted** (rule 4), with one exception: a reference pinned by digest is exact, so it is undone. |
| n4 | The cancel handler | Not checked (section 10 item 3) | **Adopted:** notice before the wait, `exec`, no handler. |
| n5 | Paused with a wait of `0` | n/a | **Adopted:** the first read is skipped entirely when the wait is `0`. |
| n6 | Keep the `kind` job, make it mandatory, wrapper, trigger cases | n/a | **Adopted** (5.2, unit E2). |
| n7 | Drop the `undone` output | n/a | **Adopted.** |
| n8 | Unit B2 must also correct `docs/workflow-contract.md:224-225` | Yes | **Rejected as cited:** at `974675b` lines 224-225 are the heading "What the generator rejects" and a blank line. The sentence meant is :219-222, and with D1 it stays true, so B2 now edits :713 only. |

#### Revision 3: the review of revision 2 (Appendix A)

B1 one allow-list for events, waiting messages and conditions: adopted. B2 caller's wait flag:
`not-waited`; "the action's `--wait` last" rejected (it would override `--wait=legacy`). B3 busy
release: adopted. B4 outer `timeout`: adopted. N1 stored image form: adopted. N2: `unverified`
adopted; "step 1 best-effort" rejected (it is the before picture). N3-N7: adopted.

#### Revision 2: the first review (`critic.md`)

Major release; image read-back and `superseded`; no `can-i` pre-check; `job_steps` fix; run-time
budget; allow-listed diagnostics; red by behaviour; scope cut. All accepted.

### 13. Two existing bugs, as separate units the owner may drop

Neither is part of the rollout fix. Each has its own RCA, doc line, red test and fix, and each
can be removed from the order of work without touching anything else.

#### X1. The Google credentials file is inside the Docker build context

**Facts (VERIFIED).** `deploy-gke-service.yml:304-308` and `deploy-cloud-run.yml:351-355` run
`google-github-actions/auth` (pinned `7c6bc77`, v3.0.0) before the image build
(`deploy-gke-service.yml:328-331`, `deploy-cloud-run.yml:463`), whose `context:` is a path in
the workspace. The action writes `gha-creds-<random>.json` into `$GITHUB_WORKSPACE` on purpose
(`src/main.ts:150-187`), exports its path in `GOOGLE_GHA_CREDS_PATH`,
`GOOGLE_APPLICATION_CREDENTIALS` and `CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE` (:197-204), and
deletes it in its after-step (`src/post.ts:39-46`). `deploy-cluster-keyed` authenticates after
its build and is not affected. `TODO.md:274` holds the Cloud Run half, parked.

**What the file holds for workload identity** (`src/client/workload_identity_federation.ts:185-197`):
no Google key. It is an `external_account` description: the provider's audience, Google's token
address, and **the address and bearer token with which this job asks GitHub for its identity
token**. Whoever reads the file while the job is still running can ask GitHub for a token as
this job and so act as the deploying service account; after the job the token is dead
(INFERRED) and what remains is a description of the trust setup. A Dockerfile with `COPY . .`
and no ignore entry puts that file in a pushed image layer.

**RCA.** *Symptom:* a credentials file in an image layer. *Root cause:* a third-party action
writes into the workspace by default, the build context is the workspace, and the login comes
before the build. *Why not caught:* the file is created by a default nobody set; no test looks
at what is in the workspace at build time; the Cloud Run copy was found and parked, the GKE copy
was not noticed. *Fix:* below. *Prevention:* the wiring test below runs over every workflow.

**Fix: one step right after the auth step, in both workflows.** It moves the file to
`$RUNNER_TEMP` and writes the new path for the same three variables to `$GITHUB_ENV`; it does
nothing when `GOOGLE_GHA_CREDS_PATH` is unset. It sits before `setup-gcloud`, so `setup-gcloud`,
`gcloud auth configure-docker`, `get-gke-credentials` and every later `gcloud` step read the
new path. The reason the action gives for using the workspace is Docker-container actions
(`src/main.ts:150-157`); the steps after the login in these two jobs are `run:` steps and
actions that run on the runner itself (INFERRED). The build step and the caller's
`.dockerignore` are not touched.

Not chosen: `create_credentials_file: false` (gcloud and the Docker login need the file); adding
the name to `.dockerignore` during the run (it would change a file the caller reviews, and the
other plan hashes that file); asking callers to list it (the parked state of `TODO.md:274`);
logging in after the build (the push needs the login).

**The other plan.** Under its own new input it builds from a clean copy of the tracked files, so
neither this file nor `.git` is in that context; with that input off, its build still uses the
workspace. X1 covers every caller, and touches a different step. The two do not conflict and
both can ship; they share `deploy-gke-service.yml`, so the dispatcher orders the edits.

**Doc line** (`docs/deploy-gke-service.md`, `docs/deploy-cloud-run.md`): "The Google credentials
file is moved out of the workspace before the image is built, so a Dockerfile cannot copy it
into an image."

**Red test.** New `tests/run_creds_out_of_context_tests.py`, in `step-bodies`. (1) Wiring, over
all workflows: in every job where the auth action is followed by an image build
(`docker/build-push-action`, or `docker build` / `docker buildx build` in a `run:` body), the
move step stands between them. It prints "examined W workflows, J jobs with the auth action, B
with a later build" and fails on zero. Red today, naming the two workflows; if it names a third,
that one is fixed too. (2) Behaviour: the step body run with a fake file in a fake workspace
leaves no `gha-creds-*.json` there, a file in the temp directory, and three lines in the
environment file; with the variable unset it exits 0 and changes nothing.

**After the release:** one `dry_run` deploy in a calling repository, by its owning session, is
the only real check of the login chain (section 10 item 17).

#### X2. The forward-only guard lets a deploy through when GitHub's API fails

**Facts (VERIFIED).** `deploy-gke-service.yml:273-281` and `promote-image.yml:339-347` are the
same code. The list of deployments is read inside a `for` with `2>/dev/null`, so a failed call
is an empty list, and the guard prints "no prior successful deployment ... allowing (no
baseline)" and exits 0 (:282-285). The status read ends in `|| echo ''` (:276): an error there
skips the real baseline. The commit read ends in `|| echo ''` (:278): an error there empties the
baseline, which is again "allowed". Only the compare call fails closed (:298-301), and its
comment says a guard must. **`deploy-cloud-run.yml:381-398` already has the right form** for
all three reads, with the comment "An API ERROR is not 'no deployment'".

**RCA.** *Symptom:* with `enforce_forward_only` on, a rate limit, a GitHub outage or a job token
without `deployments: read` makes the guard say "no baseline" and an out-of-order deploy passes.
*Root cause:* the three reads discard their errors. *Why not caught:* the fix was made in one of
three copies; the tests cover only that copy (`tests/run_deploy_env_tests.py:49`, :376). *Fix:*
below. *Prevention:* the test below runs the error cases against all three copies and asserts
that their three read blocks are the same text.

**Fix.** Copy the three reads of `deploy-cloud-run.yml:381-398` into the two files, with their
messages. A read that fails is red: "could not list Deployments ... Refusing; re-run, or set
`enforce_forward_only:false` to override." **A genuine first deploy still passes:** a list that
was read successfully and is empty, or holds no successful deployment, is "no baseline,
allowed", exactly as today.

**Doc line** (`docs/deploy-gke-service.md`, `docs/promote-image.md`): "If GitHub cannot be
asked, the guard refuses; only a successfully read, empty history counts as a first deploy."

**Red test.** `tests/run_deploy_env_tests.py`, extended to the guard step of the two files, with
a `gh` stub: the list call fails: rc 1 (today rc 0 with "allowing (no baseline)": the red
evidence); the status read fails: rc 1; the commit read fails: rc 1; the list succeeds and is
empty: rc 0; the list holds no success: rc 0; a success behind the candidate: unchanged.

**Which plan owns it.** The other plan lists the same fix for the same two workflows, for the
list call only, and says the Cloud Run copy is still to do, which is no longer so
(`deploy-cloud-run.yml:381-398`). It also adds a mode input on the same step. **X2 here owns the
fail-closed fix** (all three reads, the existing Cloud Run text); the other plan keeps its mode
input and builds on X2's lines. If the owner drops X2 here, the fix goes back to the other plan,
widened to the status and commit reads. Either way the dispatcher tells that plan's author; this
plan did not edit it.

# Part 3: build notes (settled 2026-12-15, before any code)

A read-only review asked whether units D, E, E2, F, X1, X2 and X3 could be built without a design
choice. These are its answers. **All of them are accepted, the [PROPOSED] ones included, and they win
over Part 2.** Part 1 still wins over everything.

Two rulings on top:
- **Healthy before the run** is exactly the test of "Unit E" item 3. Confirmed in the Kubernetes
  v1.33.0 source: `progress.go` `syncRolloutStatus` leaves the `NewReplicaSetAvailable` reason in
  place while `replicas == updatedReplicas`, so a scale-up or a lost pod does not change it.
- **The version stamp is not the release.** It runs on the branch as the last commits, because no
  hand-written ref passes CI. The merge and the v8.0.0 tag still wait for the owner's explicit word.

Source tags: [P1] and [P2 x] are the parts of this file; [DOC:n] is a line of
`docs/roll-k8s-workload.md` as it was at review time (since corrected); [REPO] existing code;
[RAN] executed during the review; [PROPOSED] technical choice, now accepted.

### 0. Fix before any builder starts

1. **DOC:71 and DOC:82 name the wrong value.** They say `workload_type` is `deployment` or `cronjob`. All four
   workflows accept `deployment | cron` (`deploy-gke-service.yml:369-370` maps `cron` to kind `cronjob`;
   `docs/deploy-gke-service.md:34`, `docs/promote-image.md:38`, `docs/rollback-service.md:107`). Built from DOC,
   `validate` refuses every caller that passes `cron`. Change DOC to `cron`.
2. **No input tells the action it runs for `rollback-service`.** P2 4.11 and test 14m need two rollback-only messages.
   P2 4.2 and DOC:67-80 list no input for it, and a called workflow cannot discover itself (`stamp_version.py:12-16`).
   [PROPOSED] action input `operation`: `deploy` (default) or `rollback`; only `rollback-service.yml` passes it;
   `validate.sh` refuses other values. Add to DOC.
3. **The settle check cannot reuse the wait loop as written** (DOC:172, P1). The loop ends early on a
   `ProgressDeadlineExceeded` that is "not in the before picture" (DOC:154). When the undo was triggered by that
   condition, it can still be on the Deployment just after the patch: the controller rewrites it only on progress
   (K v1.33.0 `progress.go` `syncRolloutStatus`, `deployment_util.go:774-802`, read). The settle loop then stops at once
   and a good undo is reported `undo-unsettled`. Rule: `wait_rollout` takes an argument; in the settle call a deadline
   condition NEVER ends the wait early, only exit 0 or the time does. Add a case: 14h, then `rollout status` fails once
   with the old condition still present, then passes: `undone`.
4. **The Helm re-read is in the wrong order in DOC:205** ("reads the newest revision again, waits 10 s and tries
   again"). An operation that ends inside those 10 s moves the revision, so this run becomes `L+2` and a good deploy is
   reported `superseded`. P1 says "before each retry": order is sleep, read `L`, upgrade.
5. **P2 section 8 contradicts P1.** "each called from exactly one place" cannot hold for `wait_rollout`, which P1 makes
   the settle check call too. Rule: `change_workload`, `undo_change`, `stamp_commit` exactly one call site each;
   `wait_rollout` exactly two, one after `change_workload` and one after `undo_change`.
6. **The stamp is needed for a green PR, and for a push.** See section 1.

### 1. The ref of the new action [RAN]

Tried in a throwaway clone: the new action committed, then one `uses:` line in `deploy-gke-service.yml`.

| Ref written | `stamp_version.py --check` | zizmor `unpinned-uses` |
|---|---|---|
| `@v7.2.0` | pass | **fail** |
| `@v8.0.0` | **fail** (expected v7.2.0) | **fail** |
| `@<sha of E's commit>  # v7.2.0` | **fail** R2: not an ancestor of tag v7.2.0 | pass |
| `@<sha of E's commit>  # v8.0.0` | **fail** R1: comment is not WORKFLOW_VERSION | pass |
| `@b27cf60... (released)  # v7.2.0` | **fail** R3a: action does not exist there | pass |
| `@<sha of E>  # v7.2.0`, then `make release-stamp VERSION=v8.0.0` | **pass** | **pass**; `make preflight` also passes |

So **no hand-written ref is green.** Cause: while `WORKFLOW_VERSION` is v7.2.0 the pins are judged against tag v7.2.0
(`stamp_version.py` `Gate.__init__`); once stamped v8.0.0 (no tag yet) they are judged against HEAD.

**What unit F writes:** `uses:` `Just-Git-Dev/reusable-workflows/actions/roll-k8s-workload@<40-hex of the commit that added the action>  # v7.2.0`
(two spaces before `#`, as `sync-bundle-key.yml:220`). Not a tag form (`DECISIONS.md:449`).

**Then, on the same branch, after the last feature commit:** `make release-stamp VERSION=v8.0.0`. It makes 2 commits,
rewrites the new refs to the last feature commit and sets every stamp and doc pin. This is the documented order
(`README.md:264-266`: feature commits first, then the stamp). It is not a release: the tag is. P2 section 7 unit H puts the
command behind the owner's word; P1 "Stops for the owner" names only the merge and the release, and P1 wins.

Until the stamp: CI jobs `lint` (preflight's verifier, seen red [RAN]), `version-sweep` and `step-bodies` (`run_env_up_tests.py:587-589`
runs the same check) are red, and the pre-push hook refuses the push (`PREPUSH_CHECKS` holds `preflight`).
"Existing runners still green" (unit F) therefore means: green except those, until the stamp.

**After the stamp, any later change to `actions/`, `Makefile`, `ci.yml` or `catalog.json` makes it drift again** (R3a/R3b [RAN]);
changes under `tests/`, `docs/`, `plans/`, `DECISIONS.md`, `TODO.md` do not. So:
- Order: D, E, **E2 pushed and green on kind before F exists** (no inner call yet, so no stamp is needed), F, X1, X2, X3, G, critic, stamp last.
- A fix after the stamp: commit it, run the same command again. Never rebase or amend (`README.md:260-262`).

### 2. Unit D: red tests

**Files (exact).** New `tests/run_roll_k8s_workload_tests.py`, new `tests/run_k8s_wait_coverage_tests.py`, `Makefile`
(`step-bodies`). **Missing from the plan's list:** the `Makefile` line for unit C's `tests/run_action_steps_tests.py`;
D owns `Makefile`, so D adds all three lines. `ci.yml` needs no edit.

**Choices settled.**
1. Env names of the scripts (D is written before E, so D fixes them). Keep today's: `IMAGE SVC NS WORKLOAD_TYPE
   APP_VERSION COMMIT DRY_RUN` and `RELEASE CHART VALUES EXTRA` [REPO `deploy-gke-service.yml:357-394`]. New ones
   [PROPOSED]: `MODE DEPLOY_METHOD OPERATION ROLLOUT_TIMEOUT_SECONDS UNDO_ON_FAILURE JOB_TIMEOUT_MINUTES STARTED_AT`.
2. Which body a case runs: the action's script when `actions/roll-k8s-workload/action.yml` exists, else the inline body
   [P2 5.1]. Cases 12-13 always read the workflows.
3. Do not use `held.py`: everything lands in one PR and its markers are for later units [REPO `tests/held.py:1-20`].
4. Clock: stubs for `date +%s` and `sleep N` only [P2 2.7]. `rollout status` in "fails for the full time" must advance the
   clock by its `--timeout`. The scripts may not use `$SECONDS` or `$EPOCHSECONDS`.
5. Never write the literal `uses:` `Just-Git-Dev/reusable-workflows/actions/...@` in a test: `LOOSE_PIN_RE` fails the
   pin-coverage check. Build it from parts, as `tests/run_action_steps_tests.py` does.
6. Lexer: the vendored one works. `command_calls._Lexer(text).run().items`, then `assemble(items, label)` gives `.words`
   and the enclosing function in `.func` [RAN]. Three traps the test must handle:
   - **Today's four Helm bodies are `set -- helm upgrade ...` then `"$@"`.** They come back as kind `set` with the words in
     `.value`, not as a command. Read both, or the scan misses all 4 Helm sites and is not red on them.
   - An unquoted here-document's text comes back as commands. Remove here-document bodies before lexing.
   - A leading `timeout` or `exec` is not removed for you.
7. Expected on today's tree [RAN]: 50 workflows, 9 `action.yml`, 493 bodies (scripts included). Not waived, so red: 11 kubectl changes and 4
   `helm upgrade`, in the 4 workflows. Waivers: `manage-config-secrets.yml` steps "Apply ConfigMap" and "Materialize
   secrets" (`kubectl apply` only; their `kubectl create ... --dry-run=client` is read-only).

**How P1 changes the cases.**
- 14e: the settle check is the loop: `rollout status` fails until the time is used up, then `undo-unsettled`.
- New 14n: one API blip during the settle check, then a pass: `undone`, two `rollout status` calls after the patch.
- New 14o: undo with `APP_VERSION` unset (patch holds only the image). New 14p: `APP_VERSION` set but equal to the old
  value (`set env` prints nothing): no env entry in the patch, and rule 3 still holds.
- 14f: "healthy before" is the rule in unit E item 3. Add two cases where the undo DOES run: one unavailable pod with
  `Available` true; a scale-up in progress.
- 14d, 2, 14g-k: the by-hand command carries "That command does not restore `APP_VERSION`." 14f: no by-hand command at all.
- 14l: healthy before: notice with the command; not healthy before: notice without it [DOC:146-150].
- 9c: calls are `history`, then (`upgrade`, sleep 10, `history`) twice, then `upgrade`, `history`.
- 9i: add: a failure with no revision `L+1` says nothing was changed and prints no rollback command; a caller's
  `--kube-context c --kube-token t` prints `--kube-context c` and never `t`.
- New: no `--timeout` is ever `0s`, and no sleep is longer than the time left.

**Cannot work as written.** The red evidence "case 2 against `deploy-gke-service.yml` gives rc 0" fails on the laptop for the
wrong reason: the body has `set -euo pipefail` and an empty `DR=()`, and macOS `/bin/bash` 3.2 stops with `DR[@]: unbound variable`
[RAN]. Take the evidence under bash 5 (the CI job, or `docker run --rm -v "$PWD":/w -w /w` with a bash 5 image that has python3, PyYAML and jq).
The runner should print `bash --version` and refuse a bash older than 4.4.

### 3. Unit E: the action

**Files (exact).** `actions/roll-k8s-workload/{action.yml,validate.sh,roll-kubectl.sh,roll-helm.sh,lib.sh}`. No others:
`docs-coverage` is met by unit A's page and README row; `catalog.json` is unit G's.

**Choices settled.**
1. `action.yml`: step names as P2 4.1; ids `validate`, `kubectl`, `helm` [PROPOSED]. `validate.sh` runs in both modes.
   Kubectl `if: inputs.mode == 'roll' && inputs.deploy_method == 'kubectl'`; Helm likewise. Outputs:
   `${{ steps.kubectl.outputs.<x> || steps.helm.outputs.<x> }}`; `started_at` from `steps.validate`. Every input reaches a
   script through `env:`, never `${{ }}` in `run:` (zizmor template-injection).
   `RELEASE: ${{ inputs.helm_release != '' && inputs.helm_release || inputs.svc_name }}`, as the four workflows do today.
   Each `run:` is exactly `exec bash "$GITHUB_ACTION_PATH/<script>"`. Do not extend `SCRIPT_REF` in `tests/action_steps.py` to match it:
   the env-wiring test would then read the script and flag every variable that `lib.sh` sets.
2. Required inputs: only `mode`. Defaults: `workload_type: deployment`, `deploy_method: kubectl`,
   `rollout_timeout_seconds: '300'`, `undo_on_failure: 'true'`, `dry_run: 'false'`, the rest `''` [P2 4.2 and the workflows' own defaults].
   In `mode: roll`, kubectl: `namespace`, `svc_name`, `image` must not be empty [PROPOSED].
3. **Healthy before** [P1, DOC:116]. All of: `status.observedGeneration >= metadata.generation`; the `Available` condition is `True`;
   the `Progressing` condition's reason is `NewReplicaSetAvailable`. When there is no `Progressing` condition (the controller
   removes it if `progressDeadlineSeconds` is absent or 2147483647, K `deployment_util.go:910-912`):
   `status.replicas == status.updatedReplicas` instead. That reason stays through a scale-up or a lost pod
   (K `progress.go`, `isCompleteDeployment`). Do NOT use the four fields here, and do not use `Available` alone: with
   `maxUnavailable: 100%` it is true while no pod works.
4. "The status shows the rollout complete" (rows d, e, f and the settle read) stays the four fields [P2 2.5]: `observedGeneration >= generation`,
   `updatedReplicas == spec.replicas`, `replicas == updatedReplicas`, `availableReplicas == updatedReplicas`; absent = 0.
5. Rule 2 message: `<n>` = `status.readyReplicas` (absent = 0), `<m>` = `spec.replicas` [PROPOSED].
6. `workload_type` is checked only when `deploy_method` is `kubectl`: today's check is in the kubectl body only
   (`deploy-gke-service.yml:368-372`), so a Helm caller with another value works today and no release note says otherwise.
7. Several rules fail at once: print the sentence of the lowest-numbered one [PROPOSED]. Print no by-hand command whenever
   the workload was not healthy before the run, whatever the sentence [P1, extended to match the notice of DOC:149].
8. Rule 4 (re-used tag): DOC:319 would print a by-hand command that sets the image to the value it already has. Print none
   [PROPOSED; the rule's own sentence says it cannot help].
9. Undo: `Y` and the values come from the before picture; indexes and tested values from the LAST object a change command
   returned. One `test` of the container name per container, then its entries. An env entry is restored whole (it may hold
   `valueFrom`). After a rejected patch, "a tested field changed" compares every tested field, not only the image.
10. Generation check: compare each returned object with the previous known generation; nothing printed = no step expected.
11. Wait loop: `left = deadline - now`; `left < 1` ends the wait; `--timeout=${left}s`; sleep `min(5, left)`. The Helm
    busy sleep is `min(10, budget - 30)`. GNU `timeout 0` also means no limit: never pass it.
12. Helm flags are read from the word-split `EXTRA`, and `$EXTRA` stays unquoted at the call as today (SC2086 disable).
    Printed command: `--kube-context` only; no other connection flag (a kubeconfig path on the runner means nothing to the reader).
13. `helm upgrade` must appear once, in `upgrade_release`, with and without the outer limit:
    `${LIMIT[@]+"${LIMIT[@]}"} helm upgrade --install ...`, `LIMIT=()` or `(timeout -s INT -k 20 "$budget")`. The coverage
    test skips that leading word. Use the same `${A[@]+...}` form for every array that may be empty.
14. Source `lib.sh` the way `actions/preconditions/check.sh:8-10` does, with `# shellcheck source=/dev/null`.
15. Texts no document gives. [PROPOSED], tests assert the quoted fragment:
    - `paused`: "`<ns>/<svc>` is **paused**, so the change could never roll out. **Nothing was changed.** Resume it (`kubectl -n <ns> rollout resume deployment/<svc>`) and re-run."
    - `not-waited`: "**rollout not verified**: `rollout_timeout_seconds` is 0." / "**rollout not verified**: `<flag>` in `helm_extra_args` turns waiting off."
    - cut wait, kubectl: "the wait was cut from `<R>` s to `<W>` s by `timeout_minutes: <T>`" [DOC:362]
    - Helm `superseded`: "a newer revision `<N>` of `<release>` replaced this run's revision `<L+1>`. This run's commit is not live. Nothing was undone."
    - Helm `unverified`, history unreadable: "`helm upgrade` succeeded but the release history could not be read, so this run cannot confirm its revision is live."
    - Helm `unverified`, forbidden: "Helm applied revision `<L+1>` but was **not allowed to check it**: it needs read access to every kind in the chart, including **ReplicaSets**."
    - Helm, no new revision: "Helm created no new revision. **Nothing was changed.**"
    - change command failed: "`<command>` failed. The workload now has `<image>`. Nothing was put back, because this run cannot prove which change is its own."
    - rollback, rule 2: "The workload is on the rollback target `<V1>`, which did not start. The version before it (`<V2>`) was already failing, so there is no working version to put back. Nothing was put back."
    - step summary: a "### Rollout" heading and a bullet each for `state`, `verified`, `image`, `previous_image`, `waited_seconds`.

Put the accepted items 2, 5-8 and 15 into DOC too: it is the spec, and tests cite it.

### 4. Unit E2: the live job

**Files.** Plan: `tests/live/roll_k8s_live.sh`, the wrapper (`tests/live/bin/kubectl` [PROPOSED]), a chart (`tests/live/chart/`),
`Makefile`, `.github/workflows/ci.yml`. **Missing: `.workflow-preflight.json`.** Without an entry `ci.yml:k8s-live` with
`"waiver": "ci-only"` and a reason of 20+ characters containing `make k8s-live`, both `make ci-gate-tests`
(`run_ci_make_tests.py`, the `ci_only` and parity tests) and preflight `parity` fail.

**Choices settled.**
1. `Makefile`: target `k8s-live`, added to `CI_ONLY_CHECKS` (that also makes it `.PHONY` and part of `CHECKS`). Never in `PREPUSH_CHECKS`.
2. `ci.yml`: job id `k8s-live`, added to `all-green.needs`; not in `NON_GATING`. Checkout with `persist-credentials: false`. Steps: installers
   named `install pinned <tool>`, all before the one `run: make k8s-live`; any other `run:` step fails `targets_called()`.
3. Pins, each with its sha256, in the installer steps (kind, kubectl, Helm 3, Helm 4, and the kind node image by digest).
   [PROPOSED] kind 0.33.0 and kubectl 1.37.3 (what the ubuntu-24.04 runner image lists), Helm 3.22.1 and 4.3.1. The builder reads the checksums from each
   project's release page. This settles plan section 10 item 15: installing a pin does not rely on the runner.
4. One job, both Helm versions in turn. `timeout-minutes: 30`; cases use a 30-60 s `rollout_timeout_seconds` [PROPOSED].
5. The job calls the scripts by path with the env names of unit D. It does not `uses:` the action, so it needs no stamp.

**Cannot work as written.** Case 2 uses "an image whose command is `false`" and expects `undone`. Without a readiness probe a
container that starts and then crashes can pass the wait (P1, DOC:445), so the case can end `rolled-out` at random. The test
Deployment needs a readiness probe that the healthy image passes and the broken one cannot. [PROPOSED] two local images built
from one digest-pinned busybox (`touch /ready && sleep infinity`; `false`), probe `exec: test -f /ready`, loaded with `kind load docker-image`.

### 5. Unit F: the four workflows

**Files (exact).** `deploy-gke-service.yml`, `promote-image.yml`, `deploy-cluster-keyed.yml`, `rollback-service.yml`. No test file
changes. `catalog.json` goes stale here; unit G regenerates it, before the stamp.

**Choices settled.**
1. Inputs: after `app_version`, types and defaults as P2 4.2. Descriptions: the first sentence of each workflow page's row, which unit B wrote.
2. Validate step: the first step of the job, `id: validate` [DOC:37], name "Check rollout inputs" [PROPOSED]. Do not reuse the
   action's inner name "Validate rollout inputs": `job_steps` lists both kinds in one list.
   **In `promote-image` and `rollback-service` it has `if: ${{ inputs.deploy_target == 'gke' }}`**, otherwise a Cloud Run
   caller is checked for Kubernetes inputs it does not use.
3. Roll step: `id: roll`, in the place of the two roll steps, after "Set up Helm". Name "Roll workload" (`deploy-gke-service`,
   `deploy-cluster-keyed`) or "Roll GKE" (the other two). `if:` is the `deploy_target == 'gke'` half of today's condition, or none.
4. `commit:` keeps each file's expression of today: `steps.commit.outputs.sha`; `inputs.commit_sha != '' && inputs.commit_sha || github.sha`
   (promote); `inputs.commit_sha` (rollback); not passed in `deploy-cluster-keyed`.
5. `job_timeout_minutes: ${{ inputs.timeout_minutes }}`, `started_at: ${{ steps.validate.outputs.started_at }}`; rollback also `operation: rollback`.
6. No new workflow outputs: P2 4.9 defines outputs of the action only.
7. The comment at `deploy-gke-service.yml:375` goes away with the step it is in; so do its copies in the other two.
8. A wrong `deploy_method` is green today with no roll at all, and posts the marker. It becomes red. Intended (P2 4.1); add it to the release notes.
9. The `uses:` ref: section 1.

### 6. Unit X1: the login file

**Files.** `deploy-gke-service.yml`, `deploy-cloud-run.yml`, new `tests/run_creds_out_of_context_tests.py`, `Makefile` (one `step-bodies` line),
`docs/deploy-gke-service.md`, `docs/deploy-cloud-run.md`. Complete. `TODO.md:274` is unit G's. Runs after F and after E2 [P1].

**Scope confirmed [RAN]:** of 50 workflows, exactly these two log in before an image build. `deploy-cluster-keyed` logs in after.

**Choices settled.** Step name "Move the Google credentials file out of the workspace" [PROPOSED], directly after "Authenticate to GCP via WIF".

```yaml
        env:
          CREDS_FILE: ${{ env.GOOGLE_GHA_CREDS_PATH }}
        run: |
          [ -n "$CREDS_FILE" ] || exit 0
          DEST="${RUNNER_TEMP}/$(basename "$CREDS_FILE")"
          mv "$CREDS_FILE" "$DEST"
          {
            echo "GOOGLE_GHA_CREDS_PATH=$DEST"
            echo "GOOGLE_APPLICATION_CREDENTIALS=$DEST"
            echo "CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE=$DEST"
          } >> "$GITHUB_ENV"
```

**Why the `env:` line matters:** reading `$GOOGLE_GHA_CREDS_PATH` directly in the body fails `tests/run_step_env_wiring_tests.py`, which covers
`deploy-cloud-run.yml` (line 27) and accepts only wired or `GITHUB_`/`RUNNER_` names. So the behaviour test sets `CREDS_FILE`, and
the wiring test asserts its value is `${{ env.GOOGLE_GHA_CREDS_PATH }}`. The auth action's after-step deletes whatever
`GOOGLE_GHA_CREDS_PATH` names at that time (`src/post.ts`, read), so it follows the new path if the runner passes it on (not verified; plan section 10 item 17).

### 7. Unit X2: the guard

**Files (exact).** `deploy-gke-service.yml`, `promote-image.yml`, `tests/run_deploy_env_tests.py`, `docs/deploy-gke-service.md`, `docs/promote-image.md`.

**Choices settled.**
1. Replace `BASE=""` through the loop's `done` (`deploy-gke-service.yml:273-281`, `promote-image.yml:339-347`) with
   `deploy-cloud-run.yml:380-400`, comment and messages unchanged. Variable names and indent already match. Nothing after `done`
   is copied: the label fallback is Cloud Run only.
2. "The same text" test: the text from the line `BASE=""` to the first line that is exactly `done`, equal in all three.
3. `extract_step(step_name)` reads only `deploy-cloud-run`, job `deploy`. Add `workflow=DEPLOY, job="deploy"` as defaults; `promote-image`'s job is `promote`.
4. New function `forward_error_cases`, called from `main()` beside `forward_cases`, over all three workflows.
5. Doc line: the plan's text, next to the "fails closed" sentence (`docs/deploy-gke-service.md:222`, `docs/promote-image.md:333`).

### 8. Unit X3: reserved tag names

P1 only: **no row in P2 section 7, no section 13 entry, no release note, no `DECISIONS.md` mention.** Unit G must add the last two.

**Files.** "Same files" as X2 [P1]: `deploy-gke-service.yml`, `promote-image.yml`, `tests/run_deploy_env_tests.py`, and the rows
`docs/deploy-gke-service.md:29` and `docs/promote-image.md:30`.

**Where validation is today.** `image_tag`: none; step "Resolve image ref" (`id: ref`) only does `TAG="${IN_TAG:-$GITHUB_SHA}"`.
`target_tag`: step "Resolve + validate tags" (`id: ref`): empty check, then `require_semver`.

**Regex:** `^(k[0-9]+-|proven-|noworkload-)`, case-sensitive. `k8s-x` and `kiosk-1` pass; `k8-x` does not.

**Code.** `deploy-gke-service`, after the `TAG=` line; `promote-image`, after the `require_semver` check, on the resolved `$TARGET`
(so a pushed git tag name is covered too):

```bash
if [[ "$TAG" =~ ^(k[0-9]+-|proven-|noworkload-) ]]; then
  echo "::error::image_tag '$TAG' starts with a reserved prefix (k<digits>-, proven- or noworkload-). Choose another tag." >&2
  exit 1
fi
```

For promote: `target_tag '$TARGET'`. Message [PROPOSED], in the style of the step's other errors.

**Red test trap.** Run the promote cases with `REQUIRE_SEMVER=false`. With the default `true` the semver check already refuses
these names, so the test would be green on today's file. Cases per file: the three prefixes refused; `k8s-x`, `v1.2.3` and a 40-hex SHA
pass; empty input passes.

Doc text: "Names starting with `k<digits>-`, `proven-` or `noworkload-` are reserved and refused."

**Scope.** `rollback-service`: rightly out. It writes no tag; `rollback_tag` names an existing image, and refusing one could block a
rollback. `promote-image`'s `source_tag` is out for the same reason. `deploy-cluster-keyed`: out, because P1 names two workflows. For
information, not a reopening: `image_tag` of `deploy-cluster-keyed` and of `deploy-cloud-run` also write a caller's tag, so
a reserved name can still be created through them.

### 9. Not checked

Nothing was run on a cluster. The message wording of the concurrent `docs/` edits was read at one point in time. The reference checks ran
against a dummy action, not the real one. `helm history` behaviour on a missing release is still the plan's own open item.
