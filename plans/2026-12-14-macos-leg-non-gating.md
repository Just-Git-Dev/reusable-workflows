# Plan: the macOS preflight-suite leg stops gating merges and releases (stays visible)

Repo: `reusable-workflows` (public). Date: 2026-12-14. Status: Rev 2, the critic's REVISE findings
(7) applied (§13); the revised text has not been re-read by a critic. No source was edited to
write this plan.

Claim marks: **[V]** = verified this session in source or by a live read-only query, with
`path:line` or the command; **[U]** = not verified here (GitHub platform behaviour stated from
memory, or a fact a later step must prove). Paths are relative to the repo root unless absolute.

Controlling documents, in order: (1) the owner decision of 2026-12-14, option B: the owner
replied "ok" to the recommended option B, as recorded by the coordinator (this session did not
see the owner's own message); (2) `DECISIONS.md` entries of 2026-12-14; (3) the code. Where the closed plan
`plans/2026-12-14-public-prepush-fast-checks.md` says "every CI job blocks a merge" (`:133`), the
new owner decision supersedes it in part; the closed plan is a record and is not edited.

---

## 1. Decision summary (one screen)

1. **Mechanism: split the macOS matrix leg into its own job, `preflight-suite-macos`, that
   `all-green` does not `needs:`.** The Linux job keeps the id `preflight-suite` and stays in
   `all-green.needs`, so the `needs:` list in `ci.yml` does not change at all.
2. **The check names on a PR do not change:** `preflight test suite (ubuntu-latest)` and
   `preflight test suite (macos-latest)`, each a single-entry matrix with the same `name:` template.
   The macOS check keeps its true conclusion (red on failure, cancelled when starved).
3. **`all green` no longer waits for macOS.** It starts when its 20 needed jobs finish. Today it
   waited 15 min and then 27 min for the macOS leg (§2 evidence).
4. **`continue-on-error` is rejected**, and so is "needs-green ignores the macOS result": both keep
   `all green` waiting on a starved runner, which is the actual failure (§3).
5. **The "needs every job" test becomes "needs every job except a named, reasoned allowlist"**
   (`NON_GATING` in `tests/run_ci_make_tests.py`), with a second test that proves the check fails
   when any other job is left out. Each allowlisted job must have a gating twin that runs the same
   make target, so the allowlist can drop a platform, never a check.
6. **No settings change:** `main` protection and ruleset 29399737 already require exactly
   `["all green"]` (read back live, §2). **No release:** CI-only, no `workflow_call` contract
   change. **No backport:** `release/v3`'s `ci.yml` has no macOS leg.
7. **Order of work:** docs + `DECISIONS.md` → red tests (confirmed failing) → `ci.yml` +
   parity entry → PR verification with two negative controls.
8. **Three open questions for the owner** (§9): how the "every failed run gets a verdict" rule
   applies to a starved macOS run; whether one more deliberately-red draft PR is allowed; whether
   the fleet `ship` CLI should learn to wait on required checks only.

---

## 2. Evidence: what the code and GitHub do today

| # | Fact | Mark |
|---|---|---|
| E1 | `preflight-suite` is one job with a two-entry matrix (`ubuntu-latest`, `macos-latest`), `fail-fast: false`, name template `preflight test suite (${{ matrix.os }})`, 45 min timeout, `contents: read`. | [V] `.github/workflows/ci.yml:547-568` |
| E2 | Its steps: SHA-pinned checkout, SHA-pinned setup-python 3.12, `install pinned shellcheck and actionlint` (explicit `shell: bash`), `make preflight-suite`. The per-OS differences live only in the matrix (`sc_asset`, `sc_sha256`, `al_asset`, `al_sha256`). | [V] `ci.yml:569-611` |
| E3 | `all-green` has `if: always()`, needs 20 job ids including `preflight-suite`, and runs `make needs-green` fed `toJSON(needs)`. | [V] `ci.yml:644-662` |
| E4 | `ci.yml` has 21 job ids today; 20 are needed by the 21st. | [V] counted from `ci.yml` job headers (`:36 … :644`) and `:650-654` |
| E5 | `make needs-green` runs `scripts/check_needs_green.py`, which fails on any needed job whose result is not `success`, and on empty or missing input. It knows only the jobs in `needs`. | [V] `Makefile:335-336`, `scripts/check_needs_green.py:12-36` |
| E6 | The gate test asserts `set(all-green.needs) == every other job id`. | [V] `tests/run_ci_make_tests.py:289-298` |
| E7 | Every `ci.yml` job needs a parity entry; a job running a CI-only target needs a `ci-only` waiver whose reason names `make <target>`. | [V] `tests/run_ci_make_tests.py:179-186`, `:196-214` |
| E8 | The parity config rejects unknown keys, so an allowlist cannot be added to `.workflow-preflight.json` without changing the vendored checker. | [V] `scripts/workflow_preflight.py:141`, `:186` |
| E9 | `ci.yml` sets `defaults: run: shell: bash` at the top; a test requires it. | [V] `ci.yml:27-29`, `tests/run_ci_make_tests.py:435-440` |
| E10 | Run 49316358070 attempt 1: macOS job 151747325145 started 15:02:10Z, completed 15:17:10Z, conclusion `cancelled`, 0 steps; the Linux leg succeeded at 15:05:08Z; `all green` started 15:17:12Z and failed. | [V] `gh run view 49316358070 --attempt 1 --json jobs` |
| E11 | Same run, latest attempt: macOS ran 15:28:00Z to 15:32:29Z (about 4.5 min), success; `all green` started 15:32:31Z. So `all green` waits for the macOS leg. | [V] `gh run view 49316358070 --json jobs` |
| E12 | Run 49309471181: the same starvation, recorded with the verdict "No change: a cancelled job fails `all green`, so a real PR hit by it needs a re-run". | [V] `DECISIONS.md:226` (the entry; the run itself was not re-queried) |
| E13 | `main` branch protection requires exactly `["all green"]` (strict). Ruleset 29399737, active, on `refs/heads/release/v*`, requires exactly `["all green"]`. | [V] `gh api repos/<repo>/branches/main/protection/required_status_checks`, `gh api repos/<repo>/rulesets/29399737`, both read 2026-12-14 |
| E14 | `release.yml` runs `make release-green` before tagging; the checker looks only at the newest check-run named `all green` on the commit and waits at most 900 s. | [V] `.github/workflows/release.yml:144-152`, `scripts/check_release_green.py:22-23`, `:41-62` |
| E15 | How a starved macOS leg blocks a release: the cancelled leg makes `all green` conclude `failure` (E10), and `release-green` refuses at once on a completed, non-success `all green` (`:56-59`), until the leg is re-run and a newer `all green` succeeds (`:52`). The 900 s is counted from the release job's own start (`:42`, `:63-65`), not from the CI run's, so it only matters when a release is started while `all green` is still waiting on the queued leg; that case is refused too, at the deadline. | [V] `scripts/check_release_green.py:40-67` + E10 |
| E16 | `origin/release/v3:.github/workflows/ci.yml` has `all-green` (`:369`) and no `preflight-suite` job and no `macos` string. | [V] `git show origin/release/v3:.github/workflows/ci.yml` on the local remote-tracking ref; **[U]** that the ref is current (only `main` was compared with the remote: equal, `f66097f`) |
| E17 | No open PR and no `TODO.md` item covers this. | [V] `gh pr list --state open` (empty), grep of `TODO.md` (no hit) |
| E18 | The repo is `PUBLIC`. | [V] `gh repo view --json visibility` |

---

## 3. Mechanism: options and the choice

### Chosen: A — a separate job that `all-green` does not need

- `preflight-suite` keeps its id, keeps only the `ubuntu-latest` matrix entry, stays in
  `all-green.needs`.
- New job `preflight-suite-macos`: the same `name:` template, `runs-on: ${{ matrix.os }}`,
  `timeout-minutes`, `permissions` and `steps`, with a single-entry matrix holding today's macOS
  values (`ci.yml:564-568`). It has no `if:`, no `continue-on-error`, and nothing `needs:` it.
- `all-green.needs` is untouched (`ci.yml:649-654`), so the diff to the gate itself is zero lines;
  only the comment above it changes.

Why this meets the owner decision:

- **Still runs on every PR and push:** the job has no `if:` and sits in the same workflow with
  the same triggers (`ci.yml:12-21`).
- **Still shows red:** it is an ordinary job, so its check-run carries its real conclusion.
  **[U]** until §8 V3 shows it on a PR.
- **`all green` does not depend on it or wait for it:** a job waits only for the jobs in its
  `needs:`. **[U]** as a platform statement; E10 and E11 show the reverse case (it waits when the
  job is needed), and §8 V3 proves this case live.
- **Ordering:** `all green` completes as soon as the 20 needed jobs complete. If the macOS job
  finishes later and red, the workflow run's overall conclusion turns to failure and the PR shows
  one red non-required check, but the `all green` check-run stays `success`. A merge or a release
  may already have happened by then. That is exactly what option B accepts; it is stated here so
  nobody is surprised by a red CI run on `main` beside a merged PR.
- **Branch protection and the ruleset need no change:** both require the context `all green`
  only (E13), and that name does not change.
- **Release gate needs no change:** it reads only the `all green` check-run (E14).

### Sharing the steps between the two jobs (design choice for the critic, not the owner)

The two jobs carry the same four steps. **The plan is: duplicate the steps and pin them equal
with a test** (§5 T3). **Allowed alternative, W3's choice:** YAML anchors (`steps: &x` in the
Linux job, `steps: *x` in the macOS job), which make the two jobs identical by construction. W3
may take it only if `make prepush` passes with the anchors and with no linter or preflight config
relaxed to get there (that run covers actionlint, zizmor and the vendored preflight), and the PR's
CI run then parses the workflow. The critic reports that actionlint 1.7.12 and PyYAML handle
anchors and that zizmor 1.31.1 is unknown; none of the three, nor GitHub's own handling, was
checked in this session **[U]**. At the first failure W3 falls back to the duplicated steps and
does not debug the tools. T3 stays in both cases: PyYAML expands an alias, so T3 passes at no
cost with anchors and is the guard without them. W3 reports which form it shipped. Rejected: a
local composite action holding the
steps, because the gate tests read the `run:` steps of `ci.yml` only
(`tests/run_ci_make_tests.py:47-52`), so steps moved into an action would escape the
"every step is `make <target>`" rule.

### Rejected: B — `continue-on-error` on the macOS matrix leg

1. **It does not remove the wait.** `all-green` would still need the job id `preflight-suite`,
   which covers both legs, so a starved macOS leg would still hold `all green` for 15 minutes or
   more (E10, E11) [V], and a release started in that window would still be refused at its
   deadline (E15). This alone rejects it; the next point is not needed for the rejection.
2. **It hides the red.** GitHub's documentation describes job-level `continue-on-error` as
   "prevents a workflow run from failing when a job fails", and the commonly reported behaviour is
   that the job's check shows as passed on the PR. **[U]**: stated from memory, not fetched or
   tested this session. If true it violates "keep showing red". A test in §5 forbids
   `continue-on-error` on a non-gating job either way.

### Rejected: C — keep the matrix, teach `needs-green` to ignore macOS

`needs.<job>.result` is one value per job id, so the checker cannot tell which leg failed **[U]**
(platform semantics, from memory); and `all green` would still wait (E11) [V]. It would need the
split anyway.

### Rejected: D — move the macOS leg to its own workflow file

It would keep the `CI` run's overall conclusion green, and the existing "needs every job in
ci.yml" test would pass unchanged. But that is the weakness: a job could then leave the gate by
moving to another file with no test noticing, so a new "no other workflow runs checks" test and a
second set of make-target, pin and parity tests would be needed (the gate tests read `ci.yml`
only, `tests/run_ci_make_tests.py:30`, `:47-52`). Triggers and the concurrency group would be
typed twice. More surface for the same result. See Q1 for the one thing it would buy.

---

## 4. Earlier decisions touched (entries read, not titles)

| Entry | What it says | This plan |
|---|---|---|
| 2026-12-14 "Public pre-push keeps only fast publish checks; … all-green aggregator …" (`DECISIONS.md:251-261`) | "A new `all-green` job needs every other job"; "the aggregator closes that for every job, present and future" (`:253`, `:255`). Reason: required checks covered 10 of 20 contexts, so a red suite outside them could merge. | **Supersede in part.** The reason still holds for every check: the preflight suite keeps gating on Linux. What ends is "every job": one job that re-runs an already-gating target on a second platform may be exempt, by name and with a reason. A macOS-only regression can now merge, visibly red; the owner accepted that (option B). |
| 2026-12-14 "Public pre-push plan closed …", verdict paragraph (`DECISIONS.md:226`) | "No change: a cancelled job fails `all green`, so a real PR hit by it needs a re-run." | **Supersede.** It recurred within the hour (E10) and blocked a PR; a starved leg can also block a release (E15). |
| 2026-12-14 "preflight-suite CI: pin Python 3.12 …", addendum (`DECISIONS.md:283`) | The suite runs in CI on ubuntu-latest and macos-latest as one job. | **Reuse.** Both platforms keep running, with the same pins and steps; only the job boundary moves. |
| 2026-12-14 "release.yml refuses to tag a commit whose `all green` check is not green" (`DECISIONS.md:228-249`) | Release waits for `all green` on the exact commit. | **Reuse unchanged.** |
| 2026-12-13 release-branch ruleset (`DECISIONS.md:329-343`) | Ruleset 29399737 mirrors `main`. | **Reuse unchanged** (E13). |

Existing pieces reused, not rebuilt: `scripts/check_needs_green.py` (unchanged), the
`ALLOWED_SELFTESTS` pattern for a named allowlist in the gate tests
(`tests/run_ci_make_tests.py:38-43`), the self-test pattern for a checker
(`tests/run_ci_make_tests.py:498`), the `ci-only` parity waiver (E7), the draft-PR negative
control (`DECISIONS.md:213`), and `decisions add` for the log entry.

---

## 5. Test design (red first)

All in `tests/run_ci_make_tests.py`. Nothing else asserts on the job list: `grep` for
`all green|all-green|needs-green` over the repo finds 14 files, and the only test files are this
one and `tests/release_flow_workflows/test_release_green.py`, which checks the release step and
needs no change [V] (file list saved in `.scratch/macos-nongating/files-allgreen.txt`).

### The allowlist

A module constant beside `ALLOWED_SELFTESTS`:

```python
# Jobs `all-green` deliberately does not need. An entry may drop a PLATFORM, never a CHECK:
# its twin is a gating job that runs the same make targets.
NON_GATING = {
    "preflight-suite-macos": {
        "twin": "preflight-suite",
        "reason": "<owner decision 2026-12-14, option B: hosted macOS runners were not assigned "
                  "twice in one hour and blocked a merge; the same suite gates on ubuntu-latest>",
    },
}
```

It lives in the test file because the parity config rejects unknown keys (E8). Adding an entry is
then a visible diff to the gate's own tests.

### A pure helper, so the rule itself can be tested

`aggregator_problems(jobs, non_gating, aggregator=AGGREGATOR) -> list[str]`, over a parsed
`jobs` dict. It returns one line per problem, each naming the job:

1. an allowlist key that is not a job id (stale entry), or is the aggregator itself;
2. `aggregator.needs` differs from `all job ids − aggregator − allowlist keys` (reports
   `missing` = a job neither needed nor allowlisted, and `extra` = an allowlisted or unknown id
   in `needs`), or holds a duplicate;
3. a reason shorter than 20 characters or without a `YYYY-MM-DD` date;
4. a twin that is missing, is itself allowlisted, is not in `aggregator.needs`, or does not run
   every make target the non-gating job runs (via `job_make_targets`,
   `tests/run_ci_make_tests.py:107-109`); a non-gating job that runs no make target;
5. `continue-on-error` or `if:` on a non-gating job, or `continue-on-error` or `if:` on any of
   its steps (red must stay red, and it must run on every event). The step-level `if:` matters
   because T3 cannot see it: a step `if: runner.os != 'macOS'` on the suite step would sit in
   both copies, keep the two jobs equal, and turn the macOS job into a green no-op;
6. any job outside the allowlist that lists a non-gating job in its own `needs:` (the aggregator
   would then wait for it through that job). A direct check is enough: a chain through a second
   non-gating job is already caught at its first link.

### Tests

| # | Test | Red today because |
|---|---|---|
| T1 | **Replace** `test_aggregator_job_needs_every_other_job_and_runs_make_needs_green` (`:289`) with `test_aggregator_needs_every_job_but_the_named_non_gating_ones_and_runs_make_needs_green`: `aggregator_problems(ci_jobs(), NON_GATING) == []`, prints `examined N jobs: G needed, K non-gating, 1 aggregator`, and keeps the `if: always()`, two-step, pinned-checkout, `make needs-green`, `NEEDS_JSON` assertions exactly as they are (`:299-313`). | `NON_GATING` names `preflight-suite-macos`, which is not a job yet (rule 1). |
| T2 | **New** `test_aggregator_check_catches_a_job_left_out_and_a_bad_allowlist_entry`: feeds the helper small made-up `jobs` dicts, at least one per rule above (rule 5 gets four: job-level `continue-on-error`, job-level `if:`, step-level `continue-on-error`, step-level `if:`), and asserts each returns a problem naming the job; a clean made-up case returns `[]`; then takes the real `ci_jobs()`, adds a made-up job `zz-new-job`, and asserts the helper reports it missing; then removes one real id from a copy of the real `needs` and asserts it is reported. Prints how many mutations it ran. | **Not red in the red run**: W2 writes the helper together with the tests and T2 uses made-up data, so it passes. It is proven by mutation instead (below). This is the test the brief asks for: it fails if any other job can be left out unnoticed. |
| T3 | **New** `test_macos_preflight_job_is_the_linux_job_on_another_runner`: both jobs exist; their `name`, `runs-on`, `timeout-minutes`, `permissions` and `steps` are equal; each has a one-entry `strategy.matrix.include`; the `os` values are `ubuntu-latest` and `macos-latest`; `runs-on` is `${{ matrix.os }}`. | The macOS job is missing and `preflight-suite` has two matrix entries (`ci.yml:557-568`). |

Covered by tests that already exist and need no change, once the job exists: its parity entry
(`:196-198`) and a `ci-only` waiver naming `make preflight-suite` (`:179-186`); installers before
make steps (`:416-432`); tool pins (`:403-413`).

The module docstring line "The `all-green` aggregator job … pinned here too" (`:11`) gains one
sentence naming `NON_GATING`.

**Confirming red.** After writing the helper and T1 to T3, and before touching `ci.yml`, run the
one target on demand (allowed: `Makefile:23-24`):
`make ci-gate-tests > .scratch/red.log 2>&1; echo "rc=$?"`.
Expected: rc non-zero; exactly T1 and T3 fail; T2 passes; T1's message names
`preflight-suite-macos`; the summary line reads `ci make targets: N-2 of N passed`. A failure
anywhere else, or a failure for another reason (a typo, an import error), is not a confirmed red.

**Proving T2 by mutation.** T2 is green in that run, so its worth is shown separately: with
`Edit`, make `aggregator_problems` return `[]` at once, run the same command into
`.scratch/t2-mutant.log`, and confirm T2 now fails, naming the first made-up case it expected a
problem for (T1 turns green under this stub, which is the point: a hollow helper passes T1 and
only T2 catches it). Then undo the stub with `Edit` (never `git checkout` or `restore`), re-run,
and confirm the result is again exactly T1 and T3 red. Report all three runs.

---

## 6. Documentation changes (written before the tests)

| File | Lines today | Change |
|---|---|---|
| `README.md` | `:373-374` "one required "all green" job fails unless every other CI job passed" | Say: fails unless every job it needs passed; it needs every job except the ones named in `NON_GATING` in `tests/run_ci_make_tests.py`, today only the macOS run of the preflight suite, which still runs and still shows red but does not block a merge or a release; why (hosted macOS runner availability), and that a red macOS check is still to be fixed. |
| `README.md` | `:392-398` "CI runs them as the `preflight-suite` job on ubuntu-latest and macos-latest" | Two jobs: `preflight-suite` (ubuntu-latest, gating) and `preflight-suite-macos` (macos-latest, not gating); both have a `ci-only` waiver. |
| `DECISIONS.md` | new entry via `decisions add` | Title: "The macOS preflight-suite job no longer gates merges or releases; it still runs and shows red". What / Why (E10, E11, E12, and E15 in its exact wording: a cancelled macOS leg makes `all green` conclude failure, so the release gate refuses at once until a re-run; not "the 900 s deadline is missed") / mechanism and the three rejected options (§3) / supersedes-in-part (the two entries in §4, by title) / the allowlist rule "a platform, never a check" / no settings change, no release, no backport / the answer to Q1 once given. |
| `plans/2026-12-14-macos-leg-non-gating.md` | new | This plan, copied into the repo as the first action after approval, with §10 (fleet tooling outside this repo) left out. `.scratch/` must not hold the only copy. |
| `AGENTS.md` | none | No line describes `all green` or the job list [V] (grep: no hit). No change. |
| `docs/*.md` | none | No hit for `all green`, `all-green`, `macos` or `preflight-suite` [V]. No change. |

Comments (changed in the implementation wave, with the code they describe):
`ci.yml:541-546` (job comment), `ci.yml:641-643` ("fails unless every other job above
succeeded"), `Makefile:278-279` ("CI-only (ci.yml job preflight-suite, ubuntu and macos)", stale
once there are two jobs [V]), `Makefile:334` ("fails unless every other job succeeded"). The
`scripts/check_release_green.py:4` docstring already says "every required CI job"; no change.
The public repo names no consumer: none of this text needs one.

---

## 7. Waves

One agent per wave, in order; no two waves own the same file. Every brief carries: *never run
`git checkout` / `restore` / `stash` / `reset` / `clean`; never commit, push or run a workflow;
name no consumer project.* The dispatcher commits a checkpoint between waves and opens the PR.

| Wave | Agent | Files owned | Brief | Return |
|---|---|---|---|---|
| W0 | dispatcher | `plans/2026-12-14-macos-leg-non-gating.md` | Copy the approved plan into the repo (without §10). Branch off `main`. | path |
| W1 docs | `builder` | `README.md`, `DECISIONS.md` | §6 rows 1 to 3. `decisions add --title … --body-file …`. Confirm prose edits with `git diff`. | files, the entry's title |
| W2 red | `builder` | `tests/run_ci_make_tests.py` | §5: `NON_GATING`, the helper, T1 (replace), T2, T3, docstring. Then the three runs of §5: the red run (T1 and T3 fail, T2 passes), the T2 mutation run (helper stubbed to `[]`, T2 fails), the run after the stub is undone. Must not edit `ci.yml`. | per run: the FAIL lines, the summary line, rc |
| W3 green | `builder` | `.github/workflows/ci.yml`, `.workflow-preflight.json`, `Makefile` (comments at `:278-279` and `:334` only) | Split the job (§3), steps duplicated, or shared by a YAML anchor only under §3's condition; copy the two SHA-pinned `uses:` lines and the installer step verbatim; keep the explicit `shell: bash` on the installer (`ci.yml:586`); leave `all-green.needs` untouched; add the parity entry `ci.yml:preflight-suite-macos` (`ci-only`, reason of 20+ characters naming `make preflight-suite` and saying the job does not gate); update the four comments (§6). Then `make ci-gate-tests` and `make prepush`, output to `.scratch/`, real exit codes. Must not edit the tests. | both summary lines and exit codes; which step-sharing form shipped |
| W4 verify | dispatcher | none | §8. | checklist evidence |

The red tests and the green change land in one PR; CI is judged on the PR head, so the red state
never needs to be green in CI.

---

## 8. Verification (done = ticked with evidence)

- [x] **V1, red confirmed** (W2): exactly T1 and T3 fail for the stated reasons and T2 passes;
  with the helper stubbed to return `[]`, T2 fails; with the stub undone, T1 and T3 are red again.
- [x] **V2, green locally** (W3): `make ci-gate-tests` passes with the count printed, T1 prints
  `examined 22 jobs: 20 needed, 1 non-gating, 1 aggregator`; `make prepush`
  prints `prepush: OK, 9 of 9 checks ran and passed` (this covers actionlint, zizmor, the pin
  check and the preflight parity check over the new job and its entry).
- [x] **V3, the real PR**: the checks list shows `preflight test suite (macos-latest)` and
  `preflight test suite (ubuntu-latest)` as separate checks; the `all green` log reads
  `all green: 20 of 20 jobs succeeded` and does not list `preflight-suite-macos`;
  `gh pr checks <n> --required` lists only `all green`. Compare `startedAt` of `all green` with
  `completedAt` of the macOS job from `gh run view <id> --json jobs`. On a quiet day macOS
  (about 4.5 min) may finish before the slowest Linux job, so this comparison can be
  inconclusive; V4 is the proof that does not depend on timing.
- [x] **V4, control: macOS red does not block** (needs Q2 = yes). Draft PR off the feature
  branch, one commit that changes only the macOS `sc_sha256` to a wrong value. The installer step
  fails its checksum on macOS only. Expected: `preflight test suite (macos-latest)` = failure
  (red, visible); `all green` = success; `gh pr view --json mergeStateStatus` is not `BLOCKED`
  (expected `UNSTABLE`: mergeable, a non-required check is red **[U]**).
- [x] **V5, negative control: Linux red still blocks** (same draft PR, second commit): restore
  the macOS value and change only the ubuntu `sc_sha256`. Expected:
  `preflight test suite (ubuntu-latest)` = failure; `all green` = failure;
  `mergeStateStatus` = `BLOCKED`. Then close the draft PR unmerged and delete its branch, as was
  done for the earlier control (`DECISIONS.md:213`).
- [x] **V6, settings read back unchanged** after the merge: the two `gh api` reads of E13 still
  return exactly `["all green"]`. *Read 2026-12-15: both do.*
- [x] **V7, main after the merge**: the push run on `main` shows 22 jobs (20 needed, the macOS
  job, `all green`), `all green` success; `make release-green REPO=… SHA=<merge sha>` exits 0 without waiting for macOS (read
  only; no release is cut). *Run 49337198024 on `6ebd7ca`: 22 of 22 jobs succeeded; `all green`
  ended 16:40:32Z, before the macOS job started at 16:47:40Z. `release-green` exits 0 (run
  2026-12-15, after macOS had ended, so the "without waiting" half rests on those two times).*
- [x] **V8, record**: PR numbers, run ids and the V4/V5 results are added to the `DECISIONS.md`
  entry.

**Is a release needed? No.** The change touches `ci.yml`, one test file, the parity config, two
Makefile comments, `README.md`, `DECISIONS.md` and a plan. No `workflow_call` file and no input
changes, and semver here tracks the input contract. **Backport? No** (E16); a future release line
is cut from `main` and inherits the split.

---

## 9. Open questions for the owner

**Q1. A starved macOS run leaves a red CI run behind. How should the "every failed run gets a
verdict" rule treat it?**
After this change a merge is no longer blocked, but when GitHub assigns no macOS runner the whole
`CI` run still ends red or cancelled, on PRs and on `main`. The standing rule (2026-12-09) says
every failed or cancelled run gets an RCA or a one-line verdict in `DECISIONS.md`, and that a red
is never a resting state. Example: three starved runs in a day would mean three verdict lines
that all say "GitHub had no macOS runner".
- (a) **One standing verdict**, written into the new `DECISIONS.md` entry: a macOS job that ended
  `cancelled` with 0 steps and the "not acquired by Runner" annotation is GitHub capacity; no
  per-run line, re-running it is optional. Any macOS failure that ran at least one step is a real
  failure and gets the normal RCA and a prompt fix, even though it does not block. The reason it
  stays urgent: this job is the only macOS CI of the vendored workflow-preflight (the only
  `macos` runner in this repo's workflows [V]), and that tool runs in the laptop pre-push hook
  (`make preflight` is in `PREPUSH_CHECKS`, `Makefile:20`, `:300-304` [V]; that it runs in every
  fleet laptop's hook is the critic's statement, **[U]** here), so a real macOS red means
  "laptop hooks may be broken".
- (b) A one-line verdict for every such run, as the rule reads today.
- (c) Move the macOS job into its own workflow file so the `CI` run itself stays green (option D
  in §3: more test surface, and its own run is still red in the run list).
- **Recommendation: (a).** It keeps a real macOS failure loud and stops the same sentence being
  written again and again. Blocks: only the wording of the `DECISIONS.md` entry in W1.
- **ANSWERED 2026-12-14: (a).** The new `DECISIONS.md` entry carries one standing verdict: a
  macOS job that ends `cancelled` with 0 steps and the "not acquired by Runner" annotation is
  GitHub runner capacity, needs no per-run verdict line, and may be re-run or left. Any macOS
  failure in which at least one step ran is a real failure and gets the normal RCA and a prompt
  fix, because this job is the only macOS CI of the tool that runs in the laptop pre-push hook.

**Q2. May one more deliberately-red draft PR be pushed to this public repo for V4 and V5?**
The earlier answer allowed such a control PR "once" for the pre-push change
(`plans/2026-12-14-public-prepush-fast-checks.md:644`). This would be a second one: two commits
with a wrong checksum, closed unmerged, branch deleted.
- (a) Yes: it is the only proof of GitHub's side (macOS red, merge allowed; Linux red, merge
  blocked).
- (b) No: rely on the structural tests and V3. Weaker: V3 cannot show "did not wait" on a day
  when macOS is fast, and nothing shows live that a Linux failure still blocks.
- **Recommendation: (a).** Blocks: V4 and V5 only; W0 to W3 can proceed.
- **ANSWERED 2026-12-14: (a).** One more draft PR, never merged, may be pushed to this repo for
  V4 and V5: one commit that breaks only the macOS job (the PR must stay mergeable) and one that
  breaks only the Linux job (the PR must be blocked); it is then closed unmerged and its branch
  deleted.

**Q3. Should the fleet `ship` CLI wait on required checks only?** (Tracked outside this repo.)
- (a) Leave it: when `ship` reports red and the only non-success is the macOS check, confirm with
  `gh pr checks <n> --required`.
- (b) A separate fleet change so `ship` judges required checks and lists the others as
  information.
- **ANSWERED 2026-12-14: (b) as its own item, (a) until then.** `ship` gets a separate fleet
  change so it judges required checks and lists the others as information; until it ships, a
  `ship` red whose only non-success is the macOS check is confirmed with
  `gh pr checks <n> --required`.
- **Recommendation: (b), as its own item, not part of this plan;** (a) until then. Blocks nothing
  here.

---

## 11. Traps for the build

- **A matrix job id has one result.** `needs.preflight-suite.result` covers every leg, so nothing
  short of a separate job id lets the aggregator skip one platform **[U]** (platform semantics).
- **`continue-on-error` must never be added to the macOS job** "to make the run green": it would
  hide the red the owner asked to keep. T1 fails if it appears; T2 proves the helper would catch it.
- **The workflow run's conclusion is not the gate.** After this change a red `CI` run can sit
  beside a mergeable PR. Read the `all green` check, never the run's colour. Do not use
  `gh pr checks --required` for this: until `all green` exists (it is created only after the jobs
  it needs finish) it answers "no required checks reported", the same as an unprotected repo.
- **`all-green.needs` must not gain the new job** through habit ("add every new job to the
  list"). T1 reports it as `extra`.
- **T3 is the only drift guard between the two copies.**
  `test_pinned_tool_versions_match_the_makefile` (`tests/run_ci_make_tests.py:403-413`) uses
  `re.search`, which is satisfied by the first matching pin in the file, so a second copy with
  another version would pass it [V]. A hand edit to one copy is what T3 exists to catch.
  Dependabot is not the risk here: `.github/dependabot.yml` groups every action under
  `patterns: ['*']` [V], and it rewrites every occurrence of a pin **[U]** (platform behaviour).
- **A PyYAML detail:** the bare key `on` parses as `True` (`tests/run_ci_make_tests.py:322`);
  not touched here, but any new test that reads triggers must handle it.
- **Do not confirm the red with a piped command:** redirect and print `rc=$?`.

## 12. Unverified claims this plan depends on

1. A job outside `needs:` does not delay `all green`, and its check-run shows its true conclusion
   on the PR (settled by V3 and V4).
2. `mergeStateStatus` reads `UNSTABLE`, not `BLOCKED`, when only a non-required check is red
   (settled by V4; the pass condition is "not `BLOCKED`").
3. A single-entry matrix renders the name `preflight test suite (macos-latest)` (settled by V3).
4. The vendored preflight `parity` step accepts the new job with a `ci-only` entry and has no
   hard-coded job count (settled by V2).
5. The behaviour of `continue-on-error` on the PR checks list (not settled; the rejection of
   option B does not rest on it).
6. `origin/release/v3` as seen locally is current (settle with
   `git ls-remote origin refs/heads/release/v3` against the local ref before closing).
7. The owner's option-B decision (an "ok" to the recommended B, 2026-12-14) reached this session
   through the coordinator's record only.
8. Whether the pinned zizmor, actionlint and the vendored preflight, and GitHub itself, accept
   YAML anchors (only matters if W3 takes the anchor form; settled by `make prepush` and the PR's
   CI run, with the duplicated steps as the fallback).

## 13. Revision log

Rev 2, 2026-12-14, critic verdict REVISE (7 findings, all applied): (1) the red set is T1 + T3,
T2 is proven by stubbing the helper; (2) rule 5 also rejects a step-level `if:`, with a T2 case;
(3) E15 states the real release block (`all green` concludes failure, refused at once); (4) the
stale `Makefile:278-279` comment joins W3; (5) the Dependabot trap is replaced by "T3 is the only
drift guard"; (6) YAML anchors are an allowed W3 alternative under a stated condition, duplicated
steps + T3 remain the plan; (7) Q1 says why a real macOS red is urgent.
