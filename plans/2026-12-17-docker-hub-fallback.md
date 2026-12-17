# Plan: a Docker Hub outage must not fail the image builds of the three published deploy workflows

Repo: `reusable-workflows` (public), `main` @ `95fc34f`, v8.2.0. Rewritten 2026-12-17 after review, around a
simpler design. Approved by the owner 2026-12-17.
Naming: public repo, so the two affected callers are "consumer A" and "consumer B".
Evidence labels: **VERIFIED** = read in source at the version in use, or in a real run log; **INFERRED** = reasoning
or a source comment, not checked; **BRIEF** = stated by the dispatcher, not checked by me.
Sources at the versions in use are in `.scratch/docker-hub-retry/review-src/` (cited below as `review-src/...`).

---

## 0. Decision summary (one screen)

**What happened.** On 2026-12-16 Docker Hub refused pulls on and off for about an hour. Consumer B's deploy
failed at 21:07Z inside `docker/setup-buildx-action`, on its pull of the builder image, in 0.4 seconds:
"authentication required - incorrect username or password". The same deploy passed at 21:20Z with no change;
GitHub's incident stayed open until 21:48Z. So the outage was intermittent, and the failure was a fast refusal,
not a timeout. `mirror.gcr.io`, Google's public cache of Docker Hub, has the builder image.

**The design: a second `setup-buildx` step that runs only when the first one failed.**

1. The existing `setup-buildx` step gets an `id` and `continue-on-error: ${{ inputs.docker_hub_fallback }}`.
2. A second `setup-buildx` step, same pinned SHA, runs with `if: steps.buildx.outcome == 'failure'`. It takes the
   builder image from the mirror (`driver-opts: image=mirror.gcr.io/moby/buildkit:buildx-stable-1`) and tells
   BuildKit to ask the mirror first for `docker.io` images (a two-line config).
3. A third step, same `if:`, prints one warning and one summary line saying the mirror was used.
4. The build step is not touched: one build, one push, one digest.

**What a fallback run means.** The builder image, the `# syntax=` frontend and every `docker.io` `FROM` come
from Google's copy. A `FROM` pinned by digest is the same image either way. A `FROM` by tag gets whatever the
mirror holds for that tag; Google says the cache is "kept in sync" and gives no number for the lag.

**What stays uncovered. This change does not fix these:**
- **Docker Hub pulls in a consumer's own CI steps.** That was one of the two failures (consumer A: `golang` and
  `golangci-lint` pulled by its own job). Nothing in the three deploy workflows runs there.
- **Service images** in `ci-go` / `ci-node` (`postgres`, `mysql`, `redis`): the runner pulls them before any step.
- **Setup passes, then Docker Hub refuses the build's pulls.** The outage came and went, so the first
  `setup-buildx` can succeed while Docker Hub still refuses the next request. The `FROM` pulls then fail as
  today, with no mirror: the mirror config is only on the second step.
- A push to Docker Hub (`deploy-cluster-keyed` with `registry_type: dockerhub`), and private Docker Hub images.
- A fallback run can also go wrong in a new way: a setup failure that has nothing to do with Docker Hub now costs
  one more attempt (the job fails only if the second setup fails too), and a build may use an older tag than Docker Hub has.

**Scope.** `deploy-cloud-run`, `deploy-gke-service`, `deploy-cluster-keyed`. This repo's own `ci.yml` pulls
become one TODO line. **v8.3.0 (minor):** one new optional input on three workflows.

**Release order, decided by the owner 2026-12-17:** unit A does not wait for unit B. If unit B's staging proof has
passed when unit A is ready, both ship in v8.3.0; if not, unit A ships alone as v8.3.0 and unit B follows as
v8.4.0 (minor). Unit B merges only after its proof, so `main` can always be released.

**Unit B, its own PR (section 8).** `deploy-cloudflare-pages` and
`deploy-cloudflare-worker` get the optional `github_environment` input (string, default `''`) that
`deploy-cloud-run` has since v8.2.0, so their one job can run in a GitHub Environment of the calling repo and a
token kept there reaches it. Empty changes nothing. Consumer A needs only that stored token (BRIEF); the input
cannot give an OIDC login, since both workflows grant only `contents: read`. No design question: it repeats a
decision already made. One sequencing point: unit B's merge waits for a real staging deploy through both
workflows in consumer A's repository (a worker dry run does not check the token).

### Decided by the owner, 2026-12-17: on by default

**The new input `docker_hub_fallback` (boolean) defaults to `true`; a caller switches it off with `false`.**

The concrete trade: **during a Docker Hub outage, a deploy either uses Google's copy of the builder image and of
any `FROM` tag that is not pinned by digest, or it fails.**

- **Chosen: on by default (`true`).**
  - The owner's goal is that an outage does not fail these builds; an opt-in protects only callers who read the
    release note, and consumer B's failure would repeat for everyone else.
  - It changes nothing on a run where Docker Hub answers.
  - The exposure is narrow: only runs that would otherwise have failed, announced by a warning, and exact for
    every `FROM` pinned by digest.
  - The cost: neither builder image is checked by buildx today, because that check is opt-in
    (`BUILDX_DEFAULT_POLICY`, unset here; corrected 2026-12-17 after review: this line first said the Docker Hub
    one is checked). If buildx turns the check on, a failed check would also start the fallback and boot the
    unchecked mirror copy. A tag can also lag. A caller who cannot accept that sets `false`.
  - What that image is trusted with: the builder container runs privileged on the runner and handles the
    build's secrets and the registry login.
- **Rejected: opt-in (`false`).** No behaviour change on repin at all. A deploy during an outage fails as on 2026-12-16
  unless the caller turned the input on beforehand.
- This settles the input's default, `catalog.json`, the first line of the release note.

---

## 1. Controlling documents, and what already exists

- `AGENTS.md` (read whole): `catalog.json` is the input contract (`:6-9`); default and behaviour changes are not
  automatically safe on repin (`:137-138`); do not add an input for what a shell command does (`:123-125`).
- `DECISIONS.md`, entries read:
  - 2026-11-13 "third-party image mirror and probe parked" (`:1424-1428`; `TODO.md:352`). **Not superseded.** It
    parks our own copy of images (GAR or GHCR) for the case of an image *vanishing* upstream. This plan uses
    Google's public cache only while Docker Hub is *refusing*. The new entry names it and says it stays parked.
    This is my reading, stated in the entry, not asked as a question.
  - `build_cache` gates `cache-from`/`cache-to` (`:988`): not a substitute, the builder image is pulled before
    any cache is read.
  - "Why only reads retry" (`:1496`): consistent, nothing here retries a write.
  - Archive `:4536`: `setup-buildx` is "called bare (no `with:`)". **Refined:** the first step stays bare; a
    second, conditional step carries two `with:` keys.
  - 2026-12-14 non-gating rule (`:455-479`) and its test (`tests/run_ci_make_tests.py:48-54,150-175`): a non-gating
    job needs a gating twin running the same make targets and may carry no `continue-on-error` or `if`. So the
    live job of section 5 gates from the start.
- F-060 (`~/.claude/learnings/project-findings.md:77-97`): the evidence. Its "retry, then mirror by digest" is not
  taken as is: the retry is dropped (below), "by digest" survives as the advice to callers.
- **Brief vs sources:** that the owner approved the goal on 2026-12-17 is BRIEF; F-060 line 92 records only "asked".

| Existing thing | Verdict |
|---|---|
| The toolkit's own pull retry inside `setup-buildx` (5 tries, 1 s doubling, transient errors only: `review-src/tk-docker.ts:227-259`) | **Reuse, by doing nothing.** A network blip is already retried. The 2026-12-16 text is not "transient" in that list, so it fails at once, which is when the second step takes over. |
| 2026-11-13 parked own-mirror ruling | Left parked, named. |
| `actions/image-key` base check (digest-pinned `FROM`, `DECISIONS.md:300-345`) | Reuse as the pointer in the docs. Not wired in. |
| `tests/run_step_tests.py` harness, `buildx-live` CI job shape | Reuse (sections 4 and 5). |

---

## 2. Does the design work? Evidence from source at the versions in use

Versions: `setup-buildx-action` `f87e5991` (v4.4.1) with `@docker/actions-toolkit` 0.100.0
(`review-src/sbx-yarn.lock:440-442`); runner buildx v0.39.1 (`review-src/Ubuntu2404.md:75`, `Ubuntu2604.md:72`,
and consumer B's log `review-src/ok.log:475`); BuildKit v0.35.2 (`ok.log:551`); containerd v2.4.2
(`review-src/bk-go.mod:24`).

**The pulls, and which step covers them.**

| Pull | Who pulls | Covered in a fallback run by |
|---|---|---|
| Builder image `moby/buildkit:buildx-stable-1` | the runner's Docker daemon: `docker pull` by the action (`review-src/sbx-main.ts:134-149`), again by buildx at boot (`review-src/bx-driver.go:101-106`) | `driver-opts: image=...`: the action pulls exactly the `image=` value (`sbx-main.ts:137`, `:303-309`) |
| `# syntax=` frontend, `docker.io` `FROM` images, the SBOM scanner image when `sbom` is on | BuildKit, in the builder container | the BuildKit config: mirrors are tried first, the upstream last (`review-src/bk-resolver.go:135-163`); the resolver moves to the next host on an error, a 404 or any status above 399 (`review-src/ct-resolver.go:299-383`) |
| `FROM` on other registries | BuildKit | not affected, the config names only `docker.io` |
| Service images | the runner, before any step (`ci-go.yml:312-339`, `ci-node.yml:394-416`) | nothing a step can do |

A mirror host is pull-only; only the upstream can be pushed to (`bk-resolver.go:181` vs `:155`). BuildKit has no
"Docker Hub first, mirror second" order.

**Q-a. Does a first `setup-buildx` that failed at its pull leave state that breaks the second?** No. VERIFIED:
- **Builder.** The name is a fresh `builder-<uuid>` per call (`review-src/sbx-context.ts:33,49-50`). The pull
  (`sbx-main.ts:134-149`) comes before `buildx create` (`:153-171`), so a failed pull leaves no builder. In
  consumer B's real failed run the post step printed "builder-4d27... does not exist" (`review-src/fail.log:539-540`).
  The second step creates its own builder and selects it (`use` defaults to `true`, `sbx-context.ts:71-72`).
- **Docker context.** A temporary context is created only when the default context carries TLS data, and is
  never switched to (`sbx-main.ts:86-126`). In the real failed run only "Inspecting default docker context" ran
  (`fail.log:477`); no context was created.
- **Certificates directory.** Created with `recursive: true` (`sbx-main.ts:79`), so the second call is a no-op.

**Q-b. Does the first step's post-job cleanup misbehave?** No. VERIFIED in `sbx-main.ts:246-299` and in the real
run: it removes the builder only if `builder.exists(name)` (`:264-281`), removes a temp context only if it made
one (`:283-293`), and removes the certificates directory only if it still exists (`:295-299`). Posts run at job
end, after the build, the second step's first. `fail.log:538-542` shows the first step's post alone: "does not
exist", "Cleaning up certificates", no warning. Two posts in one job have not been observed, only read.

**Q-c. Do later steps read the first step's outputs?** No. VERIFIED: the step has no `id` today
(`deploy-cloud-run.yml:635`, `deploy-gke-service.yml:371`, `deploy-cluster-keyed.yml:361`), so nothing can refer
to it. `build-push-action` uses the selected builder, not an output. The outputs later steps do read are the
build's: `id: build` (`deploy-cloud-run.yml:639`) and `steps.reuse.outputs.digest || steps.build.outputs.digest`
(`:671`); GKE and keyed read `steps.ref.outputs.image` (`deploy-gke-service.yml:420`, `deploy-cluster-keyed.yml:472`).
A guard test keeps it that way (G2).

**Q-d. Does a setup failure that is not an outage still fail the job clearly?** Yes, after one mirror attempt.
The second step has no `continue-on-error`, so the job fails there with that step's own error, and the first
step's error stays in the log as an annotation. Cost: one more setup attempt; a pull that hangs adds its own
timeouts and the toolkit's retries, twice over. With the input `false` the first step fails the job as today and the second never runs
(an `if:` with no status function also requires that nothing failed). Both are GitHub's step rules: INFERRED
from the documented `outcome` / `continue-on-error` behaviour, proven only by the live job.

**The mirror today** (`.scratch/docker-hub-retry/probe.out`, 20 refs, HEAD requests from a laptop): 17 of 17 real
tags had the same digest on `mirror.gcr.io` as on Docker Hub, including `moby/buildkit:buildx-stable-1` and
`docker/dockerfile:1`; an invented tag and an invented repository answered 404. One instant, not a guarantee.
Google's page (`.scratch/docker-hub-retry/gdoc.html`): "kept in sync with Docker Hub", no interval; "no guarantee
that a particular image will remain cached"; deleted images "may remain available ... for up to several days".

**Logins.** The config names only `registry."docker.io"`, so GAR, GHCR, ECR and ACR logins are untouched. A
private Docker Hub image is not on the mirror, so BuildKit goes on to Docker Hub; with no Docker Hub login (the
cloud-run and gke workflows have none) that fails with or without the fallback, and with a login (keyed,
`registry_type: dockerhub`) it may succeed. Credentials are looked up per host (`review-src/bk-authprovider.go:39-40,304`), so a Docker Hub login is
not offered to the mirror: read in source by the second review, not re-read by me.

---

## 3. The change (the contract the tests pin)

```yaml
# input, in each of the three workflows
docker_hub_fallback:
  type: boolean
  default: true        # owner, 2026-12-17

# steps; the first keeps whatever `if:` it has today
- uses: docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069 # v4.4.1
  id: buildx
  continue-on-error: ${{ inputs.docker_hub_fallback }}

- name: Set up Buildx from mirror.gcr.io (first setup failed)
  id: buildx_mirror
  if: ${{ steps.buildx.outcome == 'failure' }}
  uses: docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069 # v4.4.1
  with:
    driver-opts: image=mirror.gcr.io/moby/buildkit:buildx-stable-1
    buildkitd-config-inline: |
      [registry."docker.io"]
        mirrors = ["mirror.gcr.io"]

- name: Warn that the Docker Hub mirror was used
  if: ${{ steps.buildx.outcome == 'failure' }}
  shell: bash
  run: |   # one ::warning:: and one $GITHUB_STEP_SUMMARY line, both naming mirror.gcr.io and the tag-lag caveat
```

- In `deploy-cloud-run` the first step keeps `if: inputs.image == '' && steps.reuse.outputs.reuse != 'true'`
  (`:636`). When it is skipped its outcome is `skipped`, so the other two are skipped too.
- The warning step sits after the mirror step, so it runs only when the mirror step succeeded.
- Semver: additive optional input, **minor, v8.3.0**; `catalog.json` regenerated. Consumers do nothing; to opt out
  they pass `docker_hub_fallback: false`. No new output, no new action, so no own-ref stamping question.

**Rejected.**

| Option | Why |
|---|---|
| The earlier probe + composite action | A probe imitates the pull; the real step's own failure is the better signal. It also needed a new public action, a script, and an answer to how a not-yet-released action is pinned. |
| A retry of ours | The toolkit already retries transient errors. The real failure was a refusal that would have been refused again seconds later. |
| Mirror always on | Every normal build would resolve tags through the mirror first; the lag has no stated bound. |
| Retrying or duplicating the build step | Two pushes and two stamps, and a compile error repeated. |
| Daemon `registry-mirrors` | Needs root on a caller's runner and does not reach BuildKit's pulls. |
| Changing service-image defaults to the mirror | A default change for every caller, mirror-only. Docs note instead. |

---

## 4. Tests

Public repo: suites run only in GitHub CI. "Red" means a red CI run on the branch, its id recorded, before the
workflows are edited.

**Harness.** A new runner `tests/run_docker_hub_fallback_tests.py`, one line added to the `step-bodies` target
(`Makefile:216-237`, already a CI job). Static checks load the YAML the way `tests/run_deploy_env_tests.py:560-572`
does; the one executed body uses `extract_step` and `bash -eo pipefail` (`tests/run_step_tests.py:63`, `:1004`).
Every check prints how many workflows it examined (3).

| Id | Name | Asserts | Red today because |
|---|---|---|---|
| T1 | the input is declared | `docker_hub_fallback` in each of the 3 workflows: boolean, not required, default `true` | the input does not exist |
| T2 | the first setup may fail softly, only when asked | exactly one `setup-buildx` step without `with:`; it has `id: buildx` and `continue-on-error` equal to `${{ inputs.docker_hub_fallback }}`; its `if:` is what it is at v8.2.0 | the step has no `id` and no `continue-on-error` |
| T3 | the mirror setup follows and is conditional | the next step uses the same `setup-buildx` SHA, has `if:` on `steps.buildx.outcome == 'failure'`, no `continue-on-error`, `driver-opts` exactly `image=mirror.gcr.io/moby/buildkit:buildx-stable-1` | there is one `setup-buildx` step per workflow, not two |
| T4 | the config is valid and narrow | T3's `buildkitd-config-inline` parses with `tomllib` to exactly `{"registry": {"docker.io": {"mirrors": ["mirror.gcr.io"]}}}` | same step is absent (reported as its own line, not as T3's) |
| T5 | the warning step says what happened | a `run:` step directly after, same `if:`, `shell: bash`; run under the harness it exits 0, prints one `::warning` line naming `mirror.gcr.io`, appends one line to `GITHUB_STEP_SUMMARY` | `extract_step` finds no such step |
| T6 | the three workflows agree | only three things are compared across the 3 files: the two steps' `uses`, the mirror step's `with:`, and the mirror step's `if:` | nothing to compare: fails with "0 of 3 found" |
| T7 | `catalog.json` lists the input | `make catalog` | red once T1's input exists and the file is not regenerated (red in wave 2's first push, not in wave 1: say so) |

**Existing suites to amend on purpose** (written in wave 1, so each is red there for its own reason):
- `tests/run_deploy_split_tests.py:55` `NEW_INPUTS` gains `docker_hub_fallback`. `case_off` (`:306-315`) then fails
  with "the new ones are exactly ..." until the input exists.
- Same function, `:316-319`: the per-input default check expects `''` or `False`; it needs the `True` case for this input.
- Same function, from `:345` ("steps: same, in the same order; new ones only where named"): the baseline holds 22
  steps of v8.1.0. The two new steps must be named there, and the changed first step compared knowingly. **Read
  `case_off` to its end before editing; do not re-baseline the JSON at `:280`.**
- `case_off` covers `deploy-cloud-run` and `run-db-job` only; GKE and keyed are covered by T1-T6.
- `tests/run_deploy_env_tests.py:570-572` reads `bx[0]`, the first `setup-buildx` step: stays green, no edit.

**Guards** (green today, must stay green; printed as guards):
- G1 one build: each workflow has exactly one `docker/build-push-action` step, no `continue-on-error` on it;
  `deploy-cloud-run` keeps `id: build` and the `DIGEST` expression of `:671`.
- G2 no step reads `steps.buildx.outputs` or `steps.buildx_mirror.outputs` in the 3 files.
- G3 `tests/run_creds_out_of_context_tests.py` and `run_deploy_split_tests.py:528` (step order around the build).

---

## 5. Live proof in CI: Docker Hub refusing, fast (gates merges from the start)

**Spike first, on the branch, before anything else in this wave:**
- a throwaway run, **repeated several times** (one pass is not a pattern), that shows a public pull is refused in
  under a few seconds once the runner's Docker config holds a made-up Docker Hub login, and records which
  refusal came back each time (the login text or a 429);
- **one throwaway run with `continue-on-error: false`** on the first step, to see with our own eyes that the job
  then fails at that step and the mirror step does not run (the input's `false` path).
If the refusal does not hold, stop and report; the leg below rests on it.

Why this block and not a firewall: the real failure was a fast refusal with a login error. A dropped or refused
connection is a different error, one the toolkit retries five times, so it would test another path. A made-up
login makes Docker Hub itself answer "incorrect username or password" at once, for the daemon and for BuildKit
alike, needs no root, and leaves `mirror.gcr.io` untouched. (This machine's own tripwire: a stale Docker login
fails even public pulls. That Docker Hub does the same from a hosted runner is the spike.)

One job, `hub-outage-live`, `ubuntu-latest` (the runner the three workflows use; changed from `ubuntu-24.04` after review), shaped like `buildx-live` (`ci.yml:812-828`), in `all-green`'s needs.
Two legs:

| Leg | Setup | Must |
|---|---|---|
| healthy (control) | nothing | first setup `success`, mirror setup `skipped`, fixture build passes, the builder's image is the default |
| refused | `make hub-refuse` writes the made-up login | first setup `failure`, mirror setup `success`, the builder's image is the mirror ref, the fixture build passes |

- Steps: checkout; `make hub-refuse` (a no-op on the healthy leg); the two `setup-buildx` steps exactly as in
  section 3 with `continue-on-error: true`; `make hub-outage-live` with the two outcomes passed as `env:`.
  `ci.yml` allows only `make <target>` and `install pinned ...` run steps (`tests/run_ci_make_tests.py:184-198`),
  so the warning step is not copied here; T5 covers its body.
- A test added in this wave (red first) widens T6 to `ci.yml`, with the same three comparisons and no more: the
  two steps' `uses`, the mirror step's `with:`, the mirror step's `if:`. The job's literal `continue-on-error: true`
  and its missing warning step are differences on purpose and are not compared.
- Fixture: a Dockerfile with `# syntax=docker/dockerfile:1` and `FROM busybox:<tag>` (a tag on purpose).
- Controls inside `make hub-outage-live`, refused leg; without them a pass proves nothing:
  - C1 `docker pull moby/buildkit:buildx-stable-1` fails in under 10 s with either refusal Docker Hub gave on
    2026-12-16: the login text or a 429 (the refusal is real and fast). Any other error fails the control;
  - C2 a throwaway builder from the mirror image **without** the mirror config: first assert that it **booted**
    (`docker buildx inspect --bootstrap` reports it running), then that the same fixture build fails **with
    Docker Hub's refusal** (login text or 429) in its output. A builder that never started, or a build that fails
    for another reason, fails the control. So the config, not luck, is what let the real build pass. The builder
    is removed afterwards.
- The made-up login is assembled at run time in the script, not stored in the repo (the `secrets` scan would flag
  it), and uses an obviously invented user name.
- New flake surface for `all green`: `mirror.gcr.io` and Docker Hub's refusal behaviour. Accepted with the gate;
  if the spike shows it unstable, that is a finding for the owner, not a reason to make the job non-gating.
- Not covered by a leg, by choice (keeping it small): an outage that is a timeout. Source says the toolkit retries
  it five times and then the same second step runs.

---

## 6. Unit A work order: docs, red tests, code. Waves partitioned by file. One PR; release order in section 0.

### Wave 0 - docs and decision (one `builder`; no workflow or test file)
- `docs/deploy-cloud-run.md`, `docs/deploy-gke-service.md`, `docs/deploy-cluster-keyed.md`: the input row and a
  section "When Docker Hub is failing": what the second step does, an example warning line, what a fallback run
  means for a `FROM` by tag vs by digest, the builder-image note, how to turn it off, and the "not covered" list
  of section 0 in full. The keyed page adds: a push to Docker Hub is not covered.
- `docs/ci-go.md`, `docs/ci-node.md`: one paragraph. Service images are pulled before any step; a caller may set
  `postgres_image: mirror.gcr.io/library/postgres:16` (and the two others) itself, and what that trades.
- `AGENTS.md` section 4: one trap line. Docker Hub pulls in your own CI steps are not covered by these workflows.
- `TODO.md`: one line. "This repo's own `ci.yml` pulls (`ci.yml:420,468,795,803`, and `buildx-live` at `:823`) still
  fail in a Docker Hub outage; they are digest-pinned, so a mirror fallback would be exact."
- `DECISIONS.md`: one entry via `decisions add` (it writes the index line): the why, the owner's answer as a full
  sentence, the rejected options, the 2026-11-13 ruling by name as still parked, the refinement of "called bare",
  the uncovered list, and section 7.
- Return: files touched; any sentence that could not be tied to a line of this plan.
- Shared with unit B (section 8, own branch and worktree, never an agent in this tree): `docs/deploy-cloud-run.md`
  (here only the input row and the new section; `:486-675` is unit B's), `AGENTS.md`, `TODO.md`, `DECISIONS.md`.

### Wave 1 - red tests (one `builder`)
- Files: `tests/run_docker_hub_fallback_tests.py` (new: T1-T6, G1, G2), `Makefile` (one line in `step-bodies`),
  `tests/run_deploy_split_tests.py` (the three amendments of section 4).
- Push, let CI run, record the red run id and, per test, the printed reason. Confirm G1-G3 green.

### Wave 2 - the three workflows (one `builder`)
- Files: `.github/workflows/deploy-cloud-run.yml`, `deploy-gke-service.yml`, `deploy-cluster-keyed.yml` (narrow
  `Edit`s, one pass per file), `catalog.json` (by `python3 scripts/gen_catalog.py`, never by hand).
- Every `run:` declares `shell: bash`; both `setup-buildx` steps carry the same full SHA and version comment.
- Return: CI run id; T1-T7 green; `git diff v8.2.0` of the three files shows only the input, the `id` and
  `continue-on-error`, and the two new steps.

### Wave 3 - live job (one `builder`, after wave 2)
- Spike run first (section 5).
- Files: `tests/live/hub_outage_live.sh`, a fixture Dockerfile under `tests/fixtures/`, `Makefile` (targets
  `hub-refuse`, `hub-outage-live`, in the CI-only list; sequential with wave 1's edit, not parallel),
  `.github/workflows/ci.yml` (the job; `all-green` needs), `tests/run_ci_make_tests.py` and the parity config it
  checks, `tests/run_docker_hub_fallback_tests.py` (T6 widened to `ci.yml`, red first).
- Return: run ids, per-leg outcomes, the C1 and C2 output lines.

### Verification ("done")
- [ ] Wave 1's red run id is recorded; each test is red for the reason in its row.
- [ ] `all green` on the PR, including `hub-outage-live`: both legs, C1 and C2 printed.
- [ ] The build steps have no diff against v8.2.0.
- [ ] After release, a dry-run deploy of a real caller on a normal day: first setup green, the two other steps skipped.
- [ ] `make prepush` clean, including `names` (no consumer named in the diff or the PR text).
- [ ] Docs checked against the YAML by a fresh reviewer; this plan checked by a `critic` agent before the owner
      sees the question (workspace rule 2026-12-11).
- [ ] The owner's answer is in the DECISIONS entry as a full sentence.

### Release note line (v8.3.0, minor; the `github_environment` paragraph goes to v8.4.0 if unit B is not in it)
> **Behaviour change, only when Docker Hub is failing:** in `deploy-cloud-run`, `deploy-gke-service` and
> `deploy-cluster-keyed`, if Buildx cannot be set up from Docker Hub, it is set up from `mirror.gcr.io` instead and
> the build takes its `docker.io` base images from there for that run, with a warning. A `FROM` pinned by digest
> is unaffected; a `FROM` by tag gets the mirror's copy. New input `docker_hub_fallback` (default `true`; `false`
> restores the old behaviour). The fallback starts after any failure of the first Buildx setup, not only a Docker
> Hub refusal: the warning says the first setup failed and points at its error, which stays on the run as a red
> annotation on a green job. Neither builder image is checked by Buildx today (that check is opt-in), so a fallback
> run loses no check. Not covered: Docker Hub pulls in your own CI steps, service images in
> `ci-go` / `ci-node`, a run where Buildx setup passes and Docker Hub then refuses the build's own pulls (an outage
> can come and go within one job), pushes to Docker Hub, and private Docker Hub images (they do not always fail in
> a fallback run, the image's name reaches Google because BuildKit asks the mirror first; `deploy-cloud-run` and
> `deploy-gke-service` have no Docker Hub login, so a private `FROM` fails there with or without the fallback, and
> only `deploy-cluster-keyed` with a Docker Hub login can go on to Docker Hub and succeed).
>
> **New input `github_environment`** on `deploy-cloudflare-pages` and `deploy-cloudflare-worker` (default `''`,
> nothing changes): the job runs in that GitHub Environment of your repository, so a Cloudflare token kept there
> reaches it. Create the Environment and its rule first (GitHub creates a missing one with no rule), and keep the
> token only there, under a name that no repository or organisation secret has: a copy of the same name is used
> when the Environment is mistyped or lacks it. No OIDC login: both workflows grant only `contents: read`.

---

## 7. Not verified (do not repeat as facts)

1. The owner's approval of the goal on 2026-12-17 (BRIEF).
2. The second step end to end on a hosted runner: a builder booted from the mirror image under buildx v0.39.1.
   The refused leg proves or refutes it.
3. GitHub's step rules as used in Q-d (`outcome`, `continue-on-error` from a boolean input, the implicit
   "nothing failed" in an `if:`), and two `setup-buildx` posts in one job. Read, not run; the spike runs them.
4. That a made-up Docker Hub login makes public pulls fail fast from a hosted runner (the spike).
5. That `mirror.gcr.io` is reachable from hosted runners, and how it behaved during the outage beyond the two
   tags F-060 checked. My probes ran from a laptop.
6. How far a mirror tag can lag: not observed, not bounded by Google.
7. `case_off` beyond line 345 of `tests/run_deploy_split_tests.py` was not read.
8. Unit B's own list is in section 8.

---

## 8. Unit B: `github_environment` on the two Cloudflare deploy workflows

Its own PR, branch and worktree, independent of unit A; released in v8.3.0 if proven by then, else in
v8.4.0 (minor, additive). **Its merge waits for the staging proof below.** `gh-*.md` and `wr-deploy-index.ts` are copies under
`review-src/`, read on 2026-12-17: documentation and source, no run of mine.

**Who asked, and the limit.** Consumer A's session reports (BRIEF: it read its own files; its staging callers are
not written yet, so for them this is its design): its Pages and Worker staging calls need only a stored
Cloudflare token kept in an Environment, under a name of its own; no step logs in to a cloud; the account id
comes from a repository variable. The input covers exactly that. **It cannot give an OIDC login:** both workflows
grant only `contents: read` (VERIFIED: the one `permissions` block of each, pages `:182-183`, worker `:178-179`),
so the job can ask for no identity token in any Environment. The docs say so for other callers.

**The gap.** A job that `uses:` a shared workflow cannot declare `environment:` itself (`AGENTS.md:115-117`), and
neither called job has one (VERIFIED: pages `:195`, worker `:193`), so a token kept in an Environment never
reaches the job (the consumer's report, BRIEF, consistent with the YAML).

**The change: copy v8.2.0's shape, character for character.**
- Input, from `deploy-cloud-run.yml:238-244`: `github_environment`, string, not required, default `''`. The
  description drops the cloud-run sentence about `environment` (neither Cloudflare workflow has that input).
- Job line, from `deploy-cloud-run.yml:298-301` (the same line is at `run-db-job.yml:153`), with its comment:
  `environment: ${{ inputs.github_environment != '' && fromJSON(format('{{"name":{0},"deployment":false}}', toJSON(inputs.github_environment))) || null }}`

**Points settled.**

| Point | Answer |
|---|---|
| Which jobs, when a workflow has several | Rule: every job that reads a secret. Both workflows have exactly one job, `deploy`, and it reads them (pages `:256,273,293`; worker `:292-293`). VERIFIED, 2 workflows examined, 1 job each. Test B3 enforces the rule, so a job added later is caught. |
| Empty (the default) | The expression gives `null`: no Environment, as today. `null`, not `''`, for the reason in the cloud-run comment (`:298-300`). |
| The name, beside `wrangler_environment` (worker `:85-86`) | Keep `github_environment`. The reason is **not** "one name across the catalog": 24 workflows feed their job's `environment:` from an input called `environment`, and only `deploy-cloud-run` and `run-db-job` use `github_environment` (VERIFIED: 33 job-level `environment:` lines in 26 workflows read). The real reasons: it is the name used by the two workflows whose expression is copied, and on the worker a bare `environment` beside `wrangler_environment` would be taken for the wrangler one. `wrangler_environment` picks a section of `wrangler.toml` (`--env`); `github_environment` picks where the job runs. Equal values are normal and **not** refused: cloud-run's refusal exists because forward-only reads deployment records (`docs/deploy-cloud-run.md:539-545`), and the worker has no such reader. The docs page gets a two-row table telling them apart. Pages has no clash. |
| A missing or mistyped Environment, or one without the secret | GitHub creates a missing Environment with no rule and no secret (VERIFIED in GitHub's docs, `gh-manage-environments.md:72`). What follows depends on the secret's name. **If no repository or organisation secret has that name**, the token is empty and the deploy fails at Cloudflare's login: safe. **If one has, it is used instead, and the deploy goes green with no reviewer and no branch rule** (INFERRED from the precedence rule, `gh-reuse-workflows.md:58`: the Environment's value wins when it exists; no run). Nothing in the job can check: the Environment exists by the time a step runs. Docs rule: keep the token only in the Environment, under a name used nowhere else, and create the Environment first with its rule (`repos-environments`). |
| GitHub's own deployment record | Switched off by `deployment: false`, as in v8.2.0. The cost: an Environment with a custom protection-rule app does not work with it (VERIFIED in docs, "not compatible", `gh-workflow-syntax.md:1738`; that GitHub *fails the job* is our own page's wording, `docs/deploy-cloud-run.md:523-524`, not observed). |
| Reviewers and wait timers | They apply before any step. On the worker that means an approval is asked even when `watch_paths` would then skip the deploy. The job-level `if:` (bots, pages `:199`, worker `:197`) is evaluated first, so a skipped job asks nobody. Docs say both. |
| The secret is `required: true` (pages `:166-168`, worker `:160-162`) | The caller passes it by name and an Environment-only value arrives (VERIFIED in docs, `gh-reuse-workflows.md:56`; seen in two proofs with a `required: false` probe, `DECISIONS.md:255-265`). `required: true` checks only that the caller passes it, not that it has a value (`:61`), so an empty one fails at Cloudflare's login, not at the call. The staging proof is the first run with `required: true`. |
| Variables of the Environment | They still do not arrive: `vars.X` under `with:` is read in the calling job, which is in no Environment (`docs/deploy-cloud-run.md:561`). So `docs/deploy-cloudflare-pages.md:346-349` is **true and stays**, and pages' required input `account_id` (yml `:21-24`, docs `:16`) keeps coming from a repository or organisation variable. The worker's account id is a secret (`:163-169`) and can live in the Environment. |
| Concurrency (both groups are workflow-level; unchanged) | Worker (`:181-185`, no cancel): a run waiting for approval holds the group, the next run waits behind it, and a third cancels the second, since a group keeps one pending run (VERIFIED in docs, `gh-workflow-syntax.md:939-945`; that a run waiting for approval counts as running is INFERRED). Pages (`:185-187`, cancel): a newer run cancels the waiting one (INFERRED). One docs sentence per page; no code change. |
| `watch_paths` on the worker, once a deploy can be refused | `:257-264` compares with the highest other `vX.Y.Z` tag, not with the last tag that was deployed (VERIFIED, and simulated: `sim-watch-paths.out`). v1.2.4 changes the worker and its deploy is rejected, expires or is refused by the branch rule; v1.2.5 does not touch the worker, skips green, and the change never ships. True today for any failed deploy; Environment rules make it routine. **A re-run of v1.2.4 deploys only while it is the newest tag:** once v1.2.5 exists it is compared with v1.2.5 and skips too. So the docs give two ways out: re-run the refused tag before the next one is pushed, or leave `watch_paths` empty on a caller whose Environment has rules; after a newer tag, only a run with `watch_paths` empty ships the change. The code fix is a TODO line, not this unit: it would supersede the comparison decided at `DECISIONS-ARCHIVE.md:2592-2598`, which copied the callers' own gate and did not weigh a failed deploy. |

**Docs first.**
- `docs/deploy-cloudflare-pages.md`: the input row, and a section "Running in a GitHub Environment" linking to
  the cloud-run one. Four rules: empty = today; the branch or tag rule is compared with the ref that started the
  run; create the Environment first, with its rule, and "Keep the token only in the Environment, under a name
  that no repository or organisation secret has." (B4 pins it), with the reason; a custom protection-rule app
  fails the job. Then: no OIDC login here; the concurrency sentence (`:384-387`). `:346-349` stays and gains: an
  Environment's *secrets* can reach the job. The `account_id` row (`:16`): an Environment variable does not.
- `docs/deploy-cloudflare-worker.md`: the same, plus the `wrangler_environment` table, the approval-before-skip
  note, the `watch_paths` warning and its two ways out (also at `:68-91`), its concurrency sentence (`:142-147`).
- `docs/deploy-cloud-run.md`, stale since the proof passed (`DECISIONS.md:255-265`): `:526-531` "To prove before
  the release" becomes the result; `:553` "take no secret" names the two Cloudflare workflows as ones that do;
  the `:558` row becomes a plain "Yes" without "The proof run settles it"; `:563-564`, which recommends a
  repository secret of the same name, becomes the warning against one; `:566-675` is headed as done and its
  blanks (`:656-657`) are filled from the decision entry.
- `AGENTS.md:115-119`: the variables sentence stays (true); one clause: an Environment's *secrets* reach the four
  workflows that take `github_environment` (the others call their input `environment`).
- `DECISIONS.md`, one entry via `decisions add`: every row of the table, the proof's result, what is not done.
- `TODO.md`, two lines: the list of other workflows below; and the worker's tag comparison (`:257`: after a
  failed or refused deploy the next tag that leaves `watch_paths` alone skips green, and so does a re-run of the
  failed tag; fix: compare with the last ref whose deploy succeeded, superseding `DECISIONS-ARCHIVE.md:2592`;
  with it, that a run waiting for approval holds the concurrency group, GitHub's `queue: max` not evaluated).

**Red tests.** A new function in `tests/run_step_tests.py`, beside `environment_input_cases` (`:1206`); the file
loads both workflows (`:42`, `:47`), has no expression evaluator, and unit A does not touch it. B2 imports
`ENV_EXPR` (a string constant, `:50-51`) and `ev` (`:90`) from `run_deploy_split_tests.py`, which has a `__main__`
guard (`:862`); that the import has no side effect is INFERRED: if it has, the tests move there and that file is
shared with unit A.

| Id | Asserts | Red today because |
|---|---|---|
| B1 | both workflows: `github_environment` is a string, not required, default `''` | the input is absent |
| B2 | both: `jobs.deploy.environment` equals the literal `ENV_EXPR`, never a value read from another workflow's YAML (two absent keys would compare equal); evaluated, `''` gives `null` and `stage` gives `{"name": "stage", "deployment": false}` | the job has no `environment` key |
| B3 | both: the jobs whose text matches `secrets.` or `secrets[` are collected; **fails unless exactly one is found per workflow** (a pattern that matches nothing cannot pass, a second such job forces a decision); that job carries the line; prints jobs examined and matched | `deploy` reads secrets and has no line |
| B4 | both doc pages, whitespace joined: name `` `github_environment` ``; hold the "Keep the token only in the Environment, under a name that no repository or organisation secret has." sentence; say a missing Environment is created without a rule; say no OIDC login is possible. The worker page names `wrangler_environment` in the same section | the pages do not mention it |
| B5 | `make catalog` | red once the input exists and `catalog.json` is not regenerated (second push, say so) |
| guard | both `concurrency.group` strings equal today's literals (pages `:186`, worker `:184`); `cancel-in-progress` is `true` on pages and `false` on the worker; each top-level `permissions` is exactly `contents: read` and no job has its own; no step compares the two environment inputs | green today, stays green |

**Files and order** (one `builder` per step, in this order; all in the one PR):
1. Docs: the two pages, `docs/deploy-cloud-run.md`, `AGENTS.md`, `DECISIONS.md`, `TODO.md`.
2. Red: `tests/run_step_tests.py`. Push, record the red run id and each test's reason.
3. Green: `.github/workflows/deploy-cloudflare-pages.yml`, `deploy-cloudflare-worker.yml`, `catalog.json` (by
   `scripts/gen_catalog.py`).
4. Done when: `all green`; `git diff v8.2.0` of the two workflows shows only the input and the job line; and the
   staging proof below has passed.

**Files shared with unit A:** `docs/deploy-cloud-run.md`, `AGENTS.md`, `DECISIONS.md`, `TODO.md`, `catalog.json`.
Never two agents in one file: each unit has its own branch and worktree, one `builder` at a time. The hunks do
not overlap (cloud-run page: unit A adds the input row and its section, unit B edits `:526-531` and `:551-675`).
The PR that merges second rebases and regenerates the catalog.

**The staging proof (gates unit B's merge, not unit A).** A worker dry run proves nothing: wrangler 4.42.0 skips its login
check under `--dry-run` (VERIFIED in source, `wr-deploy-index.ts:315`, `args.dryRun ? undefined : await
requireAuth(config)`; the caller's lockfile picks the version, worker `:90-97`, so others are INFERRED) and is
green with an empty token. Required, in consumer A's repository and by its own session, not from here:
- a **real staging deploy through each of the two workflows**, called at the PR's head commit SHA (an unstamped
  commit was called by SHA before, `DECISIONS.md:260-261`), `github_environment` set, the token passed by name;
- **no repository or organisation secret of that name** (`gh secret list` at both levels, names only; the owner
  looks if the organisation's list cannot be read), so only the Environment can have supplied it;
- on the worker `dry_run: false` and `watch_paths` empty, since a skipped deploy is green without reading the
  token (`:289`). Pass: `skipped` is not `true` and wrangler deployed; on pages `deployment_url` is set.

The result goes into `DECISIONS.md` without names. Consumer A's staging callers are not written yet (BRIEF), so
unit B's PR stays open until they have run; unit A does not wait (owner, 2026-12-17, section 0).

**Other shared workflows that take a secret and have no job-level `environment:`** (information, not scope; 50
examined, 13 found, the two above included): `bootstrap-cf-dns`, `bootstrap-r2-bucket`, `ci-go`, `ci-node`,
`deploy-cluster-keyed`, `deploy-gke-service`, `manage-config-secrets`, `promote-image`, `publish-r2-artifact` (2
jobs), `rollback-service`, `rotate-cloudflare-token`. In `deploy-gke-service`, `promote-image` and
`rollback-service` an `environment` input is on no job; that it is only a label there is INFERRED.

**Not verified, unit B.** The three earlier points are answered by GitHub's documentation (read, not run): a
secret passed by name arrives from the Environment, `required: true` checks only that it is passed, a missing
Environment is created with no rule. Still open:
1. The fall-back to a same-name repository or organisation secret (INFERRED). The docs rule holds either way.
2. An Environment-only value into a `required: true` secret: documented, never run. The staging proof runs it.
3. That a run waiting for approval holds its concurrency group; that pages' `wrangler-action` fails on an empty
   token; that GitHub "fails the job" for a custom protection-rule app (its docs say "not compatible").
4. Consumer A's two reports (BRIEF), and the critic's review beyond the lines cited here.

---

## 9. Corrections found by the readiness check, 2026-12-17 (these win over the sections above)

- A branch push starts no CI (ci.yml:12-21): open the PR for the red run; let it finish before the next push (a push cancels it).
- B4 is green in the red run (docs go first): it is a guard.
- B3 job-line comment: keep the null-not-'' reason; DROP cloud-run's "the only record is this workflow's own" (false for the Cloudflare workflows).
- A2: input goes last in each inputs block (after release_tag / enforce_forward_only / dry_run), `required: false` + description; the warning body reads only GITHUB_* or its own variables; first push WITHOUT catalog.json (T7 red), second with it.
- B3: input goes last (after smoke_interval_seconds / timeout_minutes); job line between runs-on and timeout-minutes; no version number in the description; first push without catalog.json.
- A3: one .workflow-preflight.json entry `ci.yml:hub-outage-live`, waiver ci-only, reason names both make targets; both targets in CI_ONLY_CHECKS; tests/run_ci_make_tests.py needs no edit; matrix of two legs, fail-fast false, leg via env; busybox:latest; script mode 755, run with bash; hub-refuse must refuse unless GITHUB_ACTIONS=true.
