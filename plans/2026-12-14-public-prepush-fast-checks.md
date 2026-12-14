# Step 6 — public repos: pre-push keeps only fast publish checks; suites run in GitHub CI

> **Repo copy, approved by the owner 2026-12-14 (Rev 6).** It leaves out three parts of the
> working plan that concern no file in this repo: §4.7 (a machine tripwire, wave WT), the
> answer to that side item in §5, and §9 (a hand-off note to other repos). References to them
> below are left as they are.
>
> **Build amendment (owner, 2026-12-14):** `gitleaks.toml` is not vendored. §4.5's
> `scripts/gitleaks.toml` is replaced by a download at install time (pinned by sha256 in
> `secret_scan_pins.json`), edited in memory per scan; see `DECISIONS.md` 2026-12-14 ruling (4).

Scope: `reusable-workflows/` (RW) and `infra-provisioning-template/` (template). Design only.
Controlling documents, in order: (1) owner rule 2026-12-14 (`~/.claude/DECISIONS.md:219-231`,
`~/.claude/CLAUDE.md` §Local Runtime); (2) each repo's `DECISIONS.md`; (3) the code. Where (1)
and the code disagree the code is wrong; each such place is in §2.

Legend: **[V]** = read in source or from a live read-only query this session (path:line or the
query given). **[U]** = not verified; §11 lists what depends on it.

## Rev 6 changes (critic R4: REVISE; 3 [U] settled by experiment)

All nine items applied; none rejected. The three [U] of Rev 5 (the hook's first argument for an
unnamed remote; the log option that shows a merge-only secret; whether a redacted report still
carries the matched text) were settled by the critic's experiments on git 2.54 and gitleaks 8.30.1
darwin_arm64: workspace `.scratch/step6/critic4/scripts/exp_a.sh`, `exp_b.sh` and `exp_c.sh`.
Basis of the [V] marks that cite those scripts: the critic's reported results. For Rev 6 the three
scripts were read and they do run the cases cited; they were NOT re-run (plan mode, read-only).
Two parts of the fixes were not exercised by those scripts and are [U] (§11 items 19-20): the
`gitleaks stdin` subcommand, and a config with the global path allowlist removed. Rev 6 was
written in a subagent's copy of the main plan file, because plan mode allowed that agent no other
path; the dispatcher copies it over the main file.

| # | Verdict | Basis | Change |
|---|---|---|---|
| 1 | Holds (HIGH) | gitleaks 8.30.1 loads `<repo>/.gitleaksignore` whatever `-i` says, and honours `gitleaks:allow` comments unless `--ignore-gitleaks-allow` is passed [V `exp_c.sh:21-29`] | §4.5 Waivers: the wrapper fails if `<repo>/.gitleaksignore` exists, and passes `--ignore-gitleaks-allow`; this replaces "refuses an inline allow-comment"; red test 11 |
| 2 | Holds (HIGH) | A merge-only AKIA key: 0 findings with no option, a plain range or `--diff-merges=cc`; 1 finding with `--diff-merges=first-parent`. `--first-parent` walks only the merge [V `exp_b.sh:20-25`, `exp_c.sh:15`] | §4.5 range paragraph and WS step 0: `--log-opts='--diff-merges=first-parent <range>'`, never `--first-parent`; findings deduped by content fingerprint |
| 3 | Holds (MED) | Rev 5's red test 9 pushed from a fresh clone, but the canonical skill has no hook to push through; it also never tried the same content under another path | Red test 9 rewritten |
| 4 | Holds (MED) | §4.5 said the path is passed "to `make prepush` as `PUSH_RANGES_FILE`" while §4.3 asserts the hook ran exactly `make prepush` | An exported environment variable; the fake make asserts both; the hook deletes the file on exit (§4.3, §4.5, W2 row C) |
| 5 | Holds (MED) | A key in a commit message gives 0 findings [V `exp_c.sh:18-20`] | The wrapper also pipes `git log --format=%B <range>` into `gitleaks stdin`; red test 12 |
| 6 | Holds (MED) | Keys in `node_modules/` and `package-lock.json` are missed by the default config [V `exp_c.sh:31-33`]; §4.5 said both "nothing switched off" and "no path allowlist" | `gitleaks.toml` = the default config with its global path allowlist removed; red test 13 |
| 7 | Accepted (LOW) | This plan's own text | The red-test count is 13 in §6 item 9 and §7.1; §10 names the main plan path; §11 item 5 points at the §4.6 probe; §11 items 17 and 18 and the three [U] marks in §4.5 and §7.1 WS step 0 are [V] |
| 8 | Accepted (LOW) | The §10 trap described the Q3 order the owner did not choose. That `release.yml` runs from `main` is the critic's statement plus Rev 3 row 2; not re-read for Rev 6 | §10 trap replaced; the network trap gains the first-run gitleaks download |
| 9 | Holds (LOW) | With `--redact`, `Secret` and `Match` are both "REDACTED" [V `exp_b.sh:28-34`]; `Match` includes surrounding text. A push to a path or `file://` URL gives `$1`=`$2`=the URL; a named push gives `$1`=`origin` [V `exp_a.sh`] | The fingerprint hashes `Secret`, not `Match`; the wrapper reads an unredacted JSON report and never prints it; the `$1` check is an exact line match against `git remote` output |

Other results from the same runs, used below: the PEM rule id is `private-key`
[V `exp_c.sh:34-36`]; one scan took 0.28 s [V `exp_c.sh:37`].

## Rev 5 changes (critic R3 on Rev 4: REVISE, 6 findings)

All six hold; none rejected. Findings 1, 3 and 4 are about this plan's own text, so the check was
re-reading that text. Finding 2 rests on git behaviour I did not test this round: **[U]** that
git passes the URL as the hook's first argument for an unnamed remote (from git's hook
documentation, from memory); the new hook tests prove or disprove it. No tool was run for Rev 5.

| # | Verdict | Basis | Change |
|---|---|---|---|
| 1 | Holds | Rev 4 §4.5 said a waiver "whose commit no longer exists fails as stale" and built the fingerprint from the commit; a squash merge changes every commit id | Fingerprint is content-based; a waiver that matches nothing never fails; red test 9 |
| 2 | Holds, git behaviour [U] | RW's own hook tests already push to a bare path, not a named remote [V `tests/run_pre_push_hook_tests.py:65-72`], so the unnamed-remote case is the test harness's normal case | Remote name used only when `git remote` lists it; four hook tests added |
| 3 | Holds | A range such as `<sha> --not --remotes` contains spaces; Rev 4 named no separator | Ranges go in a file, one per line; merge-commit case added to WS step 0 and as red test 10 |
| 4 | Holds | Rev 4 §7: builder B's row said "items 0-7", C's row had no range tests, F's had no item 8, H owned only ci.yml comments | §7 rows rewritten; every scanner file has one named owner |
| 5 | Accepted | — | §4.6 steps 4 and 5 |
| 6 | Accepted | — | §4.3 and §8 renumbered; checklist items 4, 6, 8; §1 item 3; §4.3 template line; §8 item 5 recounted (21 jobs, 22 contexts) |

## Rev 4 changes (owner answered all six questions, 2026-12-14)

Started from the main plan file (copied over this one). Answers: Q1 A, Q2 B, Q3 yes (i), Q4 B,
Q5 yes, Q6 retire, side item yes. §5 is now the record of the questions; the design is in §4.

| Change | Where |
|---|---|
| Unchosen options and "if Q…" branches removed from the design and waves | §1, §4.1, §4.3, §7, §8 |
| **New: local secret scanner** (prior art, choice, pins, install, range, waivers, budget, output, red tests) | §4.5; wave WS |
| **New: live probe** of GitHub non-provider patterns on a throwaway public repo, with the owner's commands | §4.6; wave WP |
| **New: tripwire side item** as its own small wave | §4.7; wave WT |
| Wave order rewritten | §7.1 |
| Not yet critic-checked: everything in §4.5-§4.7 | — |

## Rev 3 changes (critic re-check of Rev 2: REVISE, 6 findings)

All six were checked against source and all six hold; none rejected.

| # | Verdict | What I checked | Change |
|---|---|---|---|
| 1 | Holds | `git show origin/release/v3:.github/workflows/ci.yml` at c6284f6: 14 jobs, no image-identity and no preflight-suite job; it does run v1 alias, repos-as-code planner fixtures, alertgen and local gate matches CI [V; clone not shallow] | Q2-A and Q2-B: the release-branch list gets only those 4 extra names; §3.3 states v3's job set |
| 2 | Holds | `release.yml:48-51,74` accepts and checks out `release/v<N>`; v3's ci.yml has no aggregator job [V job list above] | Q3 states the cost and the two orders; no fallback that skips the check |
| 3 | Holds | `release.yml:31` "Dispatch this straight after the stamp PR merges" [V]; `main`'s slowest CI job took 269 s in run 49254881332 [V]; the release job has `timeout-minutes: 10` [V `:67`] | Q3 and W3b: wait with a deadline, then refuse; the job timeout must exceed the deadline |
| 4 | Holds | `~/.claude/skills/public-name-guard/SKILL.md:36-40,63-65` says the hook runs `make ci` and `LOCAL_CHECKS` is "run by `make ci`" [V] | §4.4 follow-up (c), flagged as a skill-rule change the owner confirms |
| 5 | Accepted | — | Q4 carries the placeholder for the coordinator to fill |
| 6 | Holds | `git show origin/release/v3:.githooks/pre-push`: runs `make ci` (`:41`) and advertises `--no-verify` (`:3,:41`) [V] | §10 trap |

## Rev 2 changes (critic review: REVISE, 8 findings)

Each finding was checked against source before it was accepted. Seven hold in full; one holds in
substance with part of its evidence wrong.

| # | Verdict | What I checked | Change |
|---|---|---|---|
| 1 | Holds | Ruleset 29399737 on `refs/heads/release/v*` requires the same 10 contexts, strict [V `gh api …/rulesets/29399737`]. `release.yml` (166 lines) has no check-run, status or run query; its steps are validate, refuse re-cut, sweep gate, stamp tests, ancestor read-back, tag, publish [V `:78-164`]. Also found: one live branch `release/v3` [V `git ls-remote --heads`, control query returned `main`] | Q2 is now mechanism-only and covers the ruleset; new Q3 asks about `release.yml`; new trap on `release/v3` |
| 2 | Holds | Every ci.yml run step must be `make <target>` [V `tests/run_ci_make_tests.py:65-78`] | No local aggregate runs CI-only targets any more (see 4); new §4.3 item 7, written red first |
| 3 | Holds | `secret_scanning_non_provider_patterns=disabled` on both repos [V `gh api repos/<r> -q .security_and_analysis`] | Q4 gains the cheaper first option; the old [U] is settled: a private key in `.env` is not caught today |
| 4 | Holds in substance; two of three citations do not say what the finding says | `CLAUDE.md:79` does say "run it before pushing" [V], as do RW `README.md:372,408`. `AGENTS.md:124` says a bad tag "fails `make ci`" and `zizmor.yml:1` says `make ci` calls `make zizmor` — both describe, neither tells anyone to run it before pushing [V both lines read]. The core point stands: Rev 1 put `preflight-suite` into `make ci`, reversing RW `DECISIONS.md:226` | Picked "rename so stale instructions fail loudly": `make ci` becomes a stub that exits non-zero and says what replaced it (§4.1, Q6). `DECISIONS.md:226` is now reused whole, nothing superseded |
| 5 | Holds | `ci_only()` matches one line [V `:57-61`]; `make_var()` returns `\S+`, the first word [V RW `:46-49`, template `:40-43`], and RW `:105` already calls `make_var(text,"LOCAL_CHECKS").split()`, which would drop a second entry. The suggested command works here: `make -s --eval 'print-%: ; @echo $($*)' print-CI_ONLY_CHECKS` printed `preflight-suite`, rc 0, GNU Make 4.4.1 [V] | §4.3 item 0 and 1 rewritten; literal-line checks dropped |
| 6 | Holds | `self_callee.verifier` is `make version-sweep` [V `.workflow-preflight.json:20`]; `run_verifier` executes it [V `scripts/workflow_preflight.py:709-717`]. Rev 1 said so in §3.1 and §10 but §4.1 listed the target as leaving the hook | §3.1, §4.1 corrected; §4.3 item 4 covers the verifier and its prerequisites |
| 7 | Accepted | — | W0 full local `make ci` run dropped; optional, only if the owner asks |
| 8 | Holds | The global 2026-12-14 entry's scope paragraph names another org's repos [V `~/.claude/DECISIONS.md:227`]; PR titles and bodies are not scanned by `names` [V RW `README.md:392`]; `Makefile:18` still says "Order = CI's order" [V] | §7 W4/W5 and §10 |

---

## 1. Decision summary (one screen)

1. **Today both hooks run everything.** `.githooks/pre-push` runs `make ci` in both repos
   [V RW hook `:41`, template hook `:40`]; `make ci` is every CI check plus `names`
   [V RW `Makefile:19-26,49-54`; template `Makefile:15-18,30-34`].
2. **Split, each target typed once** (same shape in both repos):
   - `PREPUSH_CHECKS` — fast publish checks; the hook AND ci.yml run them.
   - `LOCAL_CHECKS` — laptop-only (`names`, `secrets`); the hook runs them.
   - `CI_ONLY_CHECKS` — suites and runner-only targets; ci.yml runs them; on the laptop one
     target at a time, on demand.
   - `CHECKS := $(PREPUSH_CHECKS) $(CI_ONLY_CHECKS)` — derived; what ci.yml must call. No
     aggregate target runs it.
   - `make prepush` = `PREPUSH_CHECKS + LOCAL_CHECKS` — **the hook calls this**.
   - `make ci` — **retired to a stub** that exits non-zero and prints what replaced it.
3. **RW prepush set (lint, security audit, SHA pins; then the laptop-only names and secret scans):** `tools actionlint canary shellcheck preflight zizmor pinned`
   + `names`: about 21 s of CI-runner step time, against about 270 s today (§3).
   `version-sweep` still runs inside `preflight` as its configured verifier.
   **Template prepush set:** `tools actionlint canary shellcheck composite pinned` + `names`;
   `venv tests` go CI-only: about 10 s against about 115 s.
4. **Gate tests keep it honest** (§4.3): ci.yml calls every target; the hook's set equals the
   targets of the jobs declared laptop-run; nothing the hook can reach runs a test file.
5. **`--no-verify` text removed** from both hooks, both `make hooks` echoes, both READMEs.
6. **Reuse:** today's `CI_ONLY_CHECKS` + `ci-only` waiver + gate test (RW `DECISIONS.md:226`)
   are extended, not replaced.
7. **Every RW CI job blocks a merge** through one "all green" aggregator job, the single
   required check on `main`. The release-branch ruleset gets four extra names now and switches
   to "all green" after the job is backported to `release/v3`.
8. **Release refuses to tag** unless "all green" is green on that exact commit, waiting up to a
   deadline first; switched on only after the `release/v3` backport.
9. **Secret scan, two layers.** Local: pinned gitleaks 8.30.1 behind a thin fleet wrapper, run
   by the hook over only the commits being pushed (§4.5; a new skill). Server: GitHub
   non-provider patterns, switched on by the owner after a live probe (§4.6).
10. Order (§7.1): critic → tripwire side item → live probe → scanner skill → RW → `release/v3`
    backport and release check → template → hand-off note. No release of RW itself is needed:
    no `workflow_call` contract changes.
11. All six owner questions are answered (§5). No new owner question.

---

## 2. Context — where the code and the rule disagree

| # | Finding | Evidence |
|---|---|---|
| C1 | RW hook runs `make ci`: 31 targets incl. every suite | [V] hook `:38-41`; `Makefile:19-26` (30 CHECKS + `names`, my count; `README.md:373` says "31 of 31") |
| C2 | Template hook runs `make ci`, incl. `tests` (19 test files) | [V] hook `:38-40`; `Makefile:15,58-77` |
| C3 | `git push --no-verify` advertised in six places | [V] RW hook `:3,:41`; RW `Makefile:57`; RW `README.md:406`. Template hook `:3,:40`; `Makefile:38`; `README.md:545` |
| C4 | RW `Makefile:1-3` says "`make ci` runs exactly the checks ci.yml runs"; untrue since `preflight-suite` | [V] `Makefile:1-3` vs `:27-31` |
| C5 | Contributors are told to run `make ci` before pushing | [V] RW `README.md:372,408`; template `README.md:512`; workspace `CLAUDE.md:79` |
| C6 | `"local_gate": "make ci"`; the skill defines the key as "the command the pre-push runs" | [V] `.workflow-preflight.json:6`; `~/.claude/skills/workflow-preflight/SKILL.md:748` |
| C7 | Hook tests cannot tell `make ci` from `make prepush`: the fake `make` ignores its arguments | [V] RW `tests/run_pre_push_hook_tests.py:46-55`; template `tests/test_pre_push_hook.py:46-56` |
| C8 | No local secret scanner; GitHub secret scanning and push protection on, non-provider patterns off, both repos | [V] no scanner named in either Makefile, hook or ci.yml, none installed; `gh api` as in Rev 2 row 3 |
| C9 | Template has no `.workflow-preflight.json` | [V] `ls` |
| C10 | RW required contexts: 10 of 20, on `main` and on ruleset 29399737 | [V] §3.3 |
| C11 | `release.yml` tags `inputs.branch` (`main` or `release/v<N>`) with no CI read-back; job permission is `contents: write` only | [V] `release.yml:49-51,62-64,74,83-89,146-164` |
| C12 | `Makefile:18` "Order = CI's order" is stale once the lists split | [V] `Makefile:18` |

Kept unchanged: the hook's "tree clean, every pushed ref is HEAD" refusals, the git-env scrub,
"no env var replaces the gate" [V RW hook `:13-36`]; `names` laptop-only (RW
`DECISIONS.md:992-1004`).

### Earlier decisions touched (entries read, not titles)

| Decision | Says | This plan |
|---|---|---|
| RW archive 2026-10-19 "Local gate is CI" (`DECISIONS-ARCHIVE.md:813`); template 2026-10-19 (`DECISIONS.md:519`) | one make target per check; ci.yml calls the same targets; the hook runs `make ci`. Reason: four PR runs went red for checks retyped by hand locally | **Reuse** one-target-per-check and "ci.yml calls the targets". **Supersede** "the hook runs `make ci`" and the `make ci` aggregate itself. The original reason cannot recur: the hook still runs the same targets, never a retyped command. Authority: owner rule 2026-12-14 |
| RW 2026-12-14 addendum (`DECISIONS.md:226`) | `CI_ONLY_CHECKS`; `ci-only` waiver; test: each CI-only target is called by ci.yml, absent from `make ci`, waived with a reason naming its `make` target | **Reuse whole.** The clause reads "absent from what the hook runs" once the aggregate is `prepush`; `preflight-suite` joins no laptop aggregate |
| RW 2026-11-23 names check (`DECISIONS.md:992`) | `names` in `LOCAL_CHECKS`, laptop-only | **Reuse** |
| RW 2026-12-13 release-branch ruleset (`DECISIONS.md:274-286`) | ruleset 29399737 "mirrors `main`'s branch protection" | **Reuse**; Q2 keeps the mirror, with the `release/v3` caveat |
| `development/SKILL.md:70`, `workflow-preflight/SKILL.md:58` | no `--no-verify`, no bypass | **Reuse**; C3 brought into line. [U] the original 2026-10-14 entry the TODO cites was not found |

Fleet pieces reused, nothing parallel built: `CI_ONLY_CHECKS` and its test; the `ci-only` waiver
kind (`scripts/workflow_preflight.py:62`); the vendored `public-name-guard` checker. Neither repo
has a `.ship.json`, so `ship` adds no gate here [V `ls -a`; `~/.claude/bin/ship:27-29`].

---

## 3. Today's pre-push content, cost and class

Cost = the make step's duration in the latest green `main` CI run on an ubuntu runner
[V RW run 49254881332, template run 48718414686, `gh run view --json jobs`]. **Laptop times are
[U] by choice** (Rev 2 row 7). **P** = fast publish check. **S** = suite or drift check.

### 3.1 RW (`make ci` = 30 CHECKS + `names`)

| Target | What it runs | CI s | Class | ci.yml job |
|---|---|---|---|---|
| `tools` | pinned linter versions | 0 | P | lint |
| `actionlint` | workflow lint | 3 | P | lint |
| `canary` | proves shellcheck runs inside actionlint | 0 | P | lint |
| `shellcheck` | `actions/**/*.sh` | 1 | P | lint |
| `preflight` | workflow-preflight lint, parity, refs, caches. Network: anonymous `git ls-remote`. **Runs `make version-sweep` as its verifier**, which needs `.venv` | 9 | P | lint |
| `zizmor` | workflow security audit + its checker's self-test | 1 | P | lint |
| `pinned` | SHA pins + checker self-test | 3 | P | pinned-actions |
| `names` | consumer-name scan, laptop-only | [U] | P | none (by decision) |
| `version-sweep` | stamp check. **Stays reachable from the hook through `preflight`**; also its own CI job | 3 | S, verifier | version-sweep |
| `venv` | builds `.venv` (prerequisite of `pinned` and `version-sweep`) | 3 | plumbing | catalog |
| `catalog` | gen-catalog tests + `--check` | 59 | S | catalog |
| `docs-coverage`, `doc-anchors` | docs static checks | 3, 0 | S (Q1) | docs-coverage |
| `stamp-tests` | stamp tests | 7 | S | version-sweep |
| `v1-frozen`, `v1-selftest` | v1 tag not moved (needs the tag locally) | 4, 0 | S (Q1) | v1-alias-frozen |
| `doc-examples` | actionlint over doc snippets | 4 | S (Q1) | doc-examples |
| `plan-fixtures`, `secret-plan-fixtures`, `repos-plan-fixtures`, `concurrency-groups` | fixture suites | 3, 5, 39, 3 | S | one job each |
| `step-bodies`, `release-gate`, `refresh-api-spec`, `release-flow`, `image-identity`, `compile-actions` | step-body suites | 87, 2, 3, 6, 3, 0 | S | step-bodies |
| `tools-promtool`, `alertgen`, `alert-catalog` | promtool pin, alertgen suite, catalog check | 0, 15, 0 | S | alertgen |
| `ci-gate-tests` | the gate's own tests | 4 | S | ci-gate |
| (`preflight-suite`) | already CI-only | 160 / 257 macOS | S | preflight-suite |

P total about **21 s** + `names` (the 9 s `preflight` step is as CI ran it; [U] whether that
figure includes a verifier run). All of `make ci` today about **270 s** + `names` (my sum).
Recipes: [V] `Makefile:70-262`. Job map: [V] parsed from `ci.yml` (19 jobs, 20 contexts).

### 3.2 Template (`make ci` = 8 CHECKS + `names`)

| Target | What it runs | CI s | Class | ci.yml job |
|---|---|---|---|---|
| `tools`, `actionlint`, `canary` | as RW | 0, 0, 0 | P | shellcheck |
| `shellcheck` | `bootstrap/*.sh` | 1 | P | shellcheck |
| `composite` | shellcheck of `action.yml` run bodies (needs `.venv`) | 5 | P | shellcheck |
| `pinned` | SHA pins (needs `.venv`) | 4 | P | pinned |
| `names` | laptop-only | [U] | P | none |
| `venv` | builds `.venv` | 5 | plumbing | test |
| `tests` | 19 files: engine suites, anchors, gate tests, hook tests, hash-lock test | 100 | S | test |

[V] `Makefile:15-18,58-77,89-113`; `ci.yml:20-103`. `composite` and `pinned` have `venv` as a
prerequisite [V `Makefile:106,112`], so a fresh clone's first `make prepush` builds `.venv` once.

### 3.3 Required checks today

- **RW `main`** [V `gh api …/branches/main/protection`]: `enforce_admins=true`, `strict=true`,
  PR required, **10 required contexts** (actionlint + shellcheck; third-party actions are
  SHA-pinned; catalog.json is current; version stamps and doc pins agree; doc examples are valid
  workflows; cleanup-gar-images delete-plan fixtures; step bodies; cleanup-secret-versions
  sweep-plan fixtures; bundle writers share one lock; every workflow is documented).
  **Not required:** v1 alias frozen; repos-as-code planner fixtures; alertgen; local gate
  matches CI; 4 image-identity; preflight test suite ×2.
- **RW ruleset 29399737, `refs/heads/release/v*`** [V]: the same 10 contexts, strict; rules
  `deletion`, `non_fast_forward`, `pull_request`, `required_status_checks`. One live branch:
  `release/v3` at c6284f6 [V]. **Its ci.yml has 14 jobs**: the ten required ones plus v1 alias
  frozen, repos-as-code planner fixtures, alertgen and local gate matches CI. It has **no**
  image-identity job and **no** preflight-suite job [V `git show origin/release/v3:…/ci.yml`].
  A context required there that v3 never runs would never report.
- **Template `main`** [V]: `enforce_admins=true`, `strict=true`, 3 required contexts = all 3
  jobs. No rulesets [V `gh api …/rulesets` → `[]`]. No gap.
- [U] why RW's list stopped at ten. "All ten required checks green" appears at
  `DECISIONS-ARCHIVE.md:2690`; inference only: never extended as jobs were added.

---

## 4. Design

### 4.1 Makefile shape

```make
# Fast publish checks: the pre-push hook AND ci.yml run them (owner rule 2026-12-14).
# Order here is the hook's run order.
PREPUSH_CHECKS := tools actionlint canary shellcheck preflight zizmor pinned
# Laptop-only, run by the hook after PREPUSH_CHECKS. secrets scans only the pushed commits (§4.5).
LOCAL_CHECKS   := names secrets
# ci.yml runs these; the laptop runs one on demand (make <target>), never as a set.
# version-sweep is also reached from the hook, as preflight's configured verifier.
CI_ONLY_CHECKS := venv catalog docs-coverage doc-anchors version-sweep stamp-tests v1-frozen \
  v1-selftest doc-examples plan-fixtures secret-plan-fixtures repos-plan-fixtures \
  concurrency-groups step-bodies release-gate refresh-api-spec release-flow image-identity \
  compile-actions tools-promtool alertgen alert-catalog ci-gate-tests preflight-suite \
  needs-green secrets-selftest
# Everything ci.yml must call. Derived; no aggregate target runs it.
CHECKS         := $(PREPUSH_CHECKS) $(CI_ONLY_CHECKS)

prepush:  # the hook. "prepush: OK, N of N checks ran and passed, Ts"
ci:       # stub: exit 2, "make ci is retired: the hook runs `make prepush`; the suites run in
          # GitHub CI on the pull request; to reproduce one CI job run `make <target>`"
```

Template: `PREPUSH_CHECKS := tools actionlint canary shellcheck composite pinned`,
`LOCAL_CHECKS := names secrets`, `CI_ONLY_CHECKS := venv tests`, same derivation, same stub.
The template has no aggregator (its 3 jobs are all required already); its vendored scanner tests
join the existing `tests` target. `Makefile:18` (RW) and `:14`
(template) "Order = CI's order" comments are replaced as above (C12).

**Why retire `make ci` rather than keep it (finding 4).** The two choices were: keep `make ci`
and leave runner-only targets out of it, or rename so stale instructions fail loudly. Keeping it
means every stale "run `make ci` before pushing" (README, the workspace `CLAUDE.md`, habit, any
skill text not found here) silently runs about 270 s of suites on the laptop — the load the
owner rule exists to remove — and nothing reports it. A stub turns each stale instruction into a
one-line correction at the moment it is followed. It also removes the last way a CI-only target
(`preflight-suite`, the Q2 aggregator) could be pulled into a laptop run, so `DECISIONS.md:226`
needs no supersede. Cost: three RW tests phrased "runs under a target of `make ci`" read
`CHECKS` [V `tests/run_ci_make_tests.py:257-260`], which still exists, so they only need
re-wording; descriptive mentions (`AGENTS.md:124`, `zizmor.yml:1`, ci.yml comments `:7,:64,
:132,:534-540`) change to "CI" or "`make prepush`".

### 4.2 Hook

RW `.githooks/pre-push:38-41`, template `:38-40`: run `make prepush`; on failure say the gate
failed, "fix it and push again; reproduce with `make <target>`", and "the suites run in CI on
the pull request". No bypass text; header comment rewritten. Nothing above line 38 changes.

### 4.3 Gate tests

RW `tests/run_ci_make_tests.py`:

0. **Lists come from make, not from regexes on the text.** A helper runs
   `make -s --eval 'print-%: ; @echo $($*)' print-<NAME>` in the repo root, asserts rc 0 and a
   non-empty result, and returns the words. It replaces `checks()`, `ci_only()` and the
   `make_var(...).split()` call at `:105`. `make_var()` stays for the scalar version pins only.
   If `make` lacks `--eval` the helper fails naming the make version (works on the laptop's
   4.4.1 [V]; the `ci-gate` job is ubuntu-latest [V]; [U] the minimum version).
1. The three lists are pairwise disjoint; `len(CHECKS) == len(PREPUSH_CHECKS) +
   len(CI_ONLY_CHECKS)` and `set(CHECKS)` is their union; each list non-empty; the test prints
   the three counts. No check on how the `CHECKS :=` line is spelled.
2. ci.yml calls every target of `CHECKS` and nothing else (existing tests, same intent).
3. **The hook's set is exactly the fast checks, with no second hand-typed list:**
   `set(PREPUSH_CHECKS)` == the union of make targets of the ci.yml jobs whose
   `.workflow-preflight.json` entry is `local`; every other job is waived `ci-only` with a
   reason naming its `make` target(s); no job mixes the two kinds.
4. **Nothing the hook can reach runs a suite.** For every target in `PREPUSH_CHECKS` and
   `LOCAL_CHECKS`, **and the target named by `self_callee.verifier`**, and each one's
   prerequisites transitively: no recipe invokes a file under `tests/` or `scripts/test_*`,
   except a named set of checker self-tests (`tests/run_pinned_actions_tests.py`,
   `tests/run_zizmor_excessive_permissions_tests.py`, `scripts/test_check_names.py`), each in
   its checker's own recipe. And: the verifier target is the only `CI_ONLY_CHECKS` member in
   that reachable set. The test prints how many targets it walked.
5. The `prepush` recipe iterates `$(PREPUSH_CHECKS) $(LOCAL_CHECKS)`; running `make ci` exits
   non-zero and its message names `make prepush`.
6. `.workflow-preflight.json` `local_gate` == `make prepush`.
7. **Aggregator, red first:**
   (a) the aggregator job's `needs` equals every other job id in ci.yml, and it has
   `if: always()`; (b) its one run step is `make needs-green`, fed `toJSON(needs)` through `env`;
   (c) `needs-green` is in `CI_ONLY_CHECKS`, in neither hook list, and has a `ci-only` parity
   entry; (d) the checker behind it, run directly: no data → fails; `{}` → fails ("examined 0");
   any result other than `success` (`failure`, `cancelled`, `skipped`) → fails naming the job;
   all `success` → passes and prints the count.
8. **Scanner wiring, red first:** `secrets` is in `LOCAL_CHECKS` and in no other list; its
   recipe runs the vendored `scripts/check_secrets.py` and no test file; the gitleaks version
   and sha256 in ci.yml's "install pinned gitleaks" step equal the vendored pins file;
   `secrets-selftest` is in `CI_ONLY_CHECKS` with a `ci-only` parity entry (RW), or the vendored
   test file is in the `tests` recipe (template).

RW `tests/run_pre_push_hook_tests.py`: the fake `make` records its arguments and its
environment; the hook ran exactly `make prepush` (args == [`prepush`]) and `PUSH_RANGES_FILE`
is set in that environment (§4.5: the ranges file travels as an exported variable, never as a
make argument); neither the hook file nor its failure output contains `no-verify`; the
existing 9 tests still pass.

Template `tests/test_ci_make_targets.py` and `tests/test_pre_push_hook.py`: items 0, 1, 2, 4, 5, 8
and the hook assertions. No parity config there (C9), so item 3 is structural: a job is a suite
job when one of its targets runs a file under `tests/`; `PREPUSH_CHECKS` must equal the targets
of the other jobs. The template's `make_var` (`:40-43`) is replaced
by the item-0 helper for lists in the same way.

### 4.4 Parity config (RW) — design choice for the critic, not the owner

`ci.yml:lint` and `ci.yml:pinned-actions` stay `local`; the other 12 `local` entries become
`"waiver": "ci-only"` naming their on-demand target(s); `local_gate` becomes `make prepush`.
Reason: the skill defines `local` as "the laptop runs it by default" (`SKILL.md:177`), and
`ci-only` is how today's precedent declared the same case (`DECISIONS.md:226`). Expected parity
line after the edit: 21 in-scope jobs (19 today + the aggregator + the scanner self-test job),
2 mapped, 19 waived.

Effects inside the vendored tool: a waived job skips `DIVERGED` [V `workflow_preflight.py:
1167-1170`], already covered by item 2; a job counts as a test job for the trigger policy only
when it has a `local` entry [V `:2729-2730`], and ci.yml keeps two. **[U]** whether any trigger
finding changes: the builder runs `make preflight` straight after the edit.

Follow-ups, not done here: (a) `workflow-preflight`'s trigger policy and `hookaudit` assume the
laptop hook is the gate; for a public repo CI now is. A rule inside a skill, so owner
confirmation first. RW's hook carries no `laptop_status.sh` line [V hook; `scripts/
laptop_status.sh:5`], so nothing breaks today. (b) RW's vendored `scripts/workflow_preflight.py`
differs from the canonical copy [V `diff -q`]; candidate `TODO.md` line, not investigated.
(c) `~/.claude/skills/public-name-guard/SKILL.md:36-40,63-65` states that each repo's hook runs
`make ci` and that `LOCAL_CHECKS` is "run by `make ci` after CHECKS" [V]. After this change the
hook runs `make prepush` and `names` runs after `PREPUSH_CHECKS`. That text is a rule inside a
skill: the owner confirms the wording change before anyone edits it; until then the skill and
the two repos disagree, which the RW and template `DECISIONS.md` entries must say.

---

### 4.5 Local secret scanner (Q4-B) — a new fleet piece

**Prior art** (development skill §1.1). Repo facts are from the GitHub API this session [V];
tool behaviour (flags, rule names) is from memory and is **[U] until WS step 0** reads the pinned
binary's `--help` and the red tests run. Rev 6: the behaviours marked [V `exp_…sh`] below were
settled by experiment against the pinned binary (gitleaks 8.30.1 darwin_arm64, git 2.54; the
scripts are named in "Rev 6 changes"); everything not so marked is still from memory.

| Candidate | Covers of our need | Gap | Verdict |
|---|---|---|---|
| **gitleaks** v8.30.1, MIT, Go, one static binary; released 2026-03-21, repo pushed 2026-12-09, not archived [V] | scans the patches of a `git log` range; redacted output; default rules for private keys and cloud keys; allowlists [U] | no "a waiver needs a reason"; no pre-push stdin handling; no pinned install | **adopt, behind a thin wrapper** |
| trufflehog v3.100.1, AGPL-3.0, Go [V] | deep detectors; can verify a hit by calling the provider | verification sends the candidate credential to a third party unless switched off; AGPL; larger and slower to start [U] | not adopted |
| detect-secrets v1.5.0, Apache-2.0, Python; last release 2024-05-06, no release assets [V] | baseline file over working-tree files | scans files, not a commit range, so a secret added and then deleted inside the pushed commits is missed [U]; needs a hash-locked venv; stale | not adopted |
| GitHub secret scanning + push protection | server side, at push | no local CLI; non-provider coverage unproven until §4.6 | kept as the second layer |
| An existing fleet scanner | none: 0 files name any of the three tools across `~/.claude` skills, hooks, bin, docs and the three repos (control: 7 files name shellcheck) [V] | — | nothing to reuse |

We build only the named gaps: the range from the hook, pin and fail-closed, waivers with
reasons, the output.

**The skill is new.** The owner approved the scanner (Q4-B); `~/.claude/skills/public-secret-guard/`
does not exist yet and the name is a proposal. Layout, mirroring `public-name-guard`
[V its `scripts/` and `SKILL.md:78-82`]: `SKILL.md`; `scripts/check_secrets.py` (stdlib only);
`scripts/test_check_secrets.py`; `scripts/secret_scan_pins.json`; `scripts/gitleaks.toml`
(`gitleaks.toml` = the default config with its global path allowlist removed: no rule is
switched off, and no path is skipped — with the default config, keys in `node_modules/` and
`package-lock.json` are missed [V `exp_c.sh:31-33`]; red test 13 holds it; [U] the edited
config itself was not run, §11 item 20); `scripts/vendor.sh` (`<repo>` writes the files,
`--check` compares and prints how many it compared, exit 1 on drift, 2 if one is absent). Repos
never edit the vendored copies; each repo's `make ci`-era drift habit becomes a line in W4/W5:
run `vendor.sh <repo> --check`.

**Pin.** gitleaks 8.30.1. sha256 from the publisher's `gitleaks_8.30.1_checksums.txt`:
- `darwin_arm64` `b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5`
- `linux_x64` `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`
- `darwin_x64` `dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709`

I downloaded the first two tarballs and computed the same values [V `shasum -a 256`]; the third
is the publisher's value only [U]. A version bump is a canonical change: new pins, re-vendor.

**Install.** Laptop: `make tools-gitleaks` (a prerequisite of `secrets`) calls
`check_secrets.py --install`: if `.tools/bin/gitleaks` is absent or not 8.30.1, download the
release tarball for this OS/arch from the publisher's GitHub release, verify the sha256, extract
into the gitignored `.tools/bin` — the same shape as `tools-promtool` [V RW `Makefile`
`tools-promtool:` recipe]. Not brew: it ships the latest. CI: a step named "install pinned
gitleaks" with the version and sha256 in `env` and `shasum -a 256 -c`, the shape of the
`preflight-suite` installer [V RW ci.yml, "install pinned shellcheck and actionlint" step].

**Scans only what the push adds.** The hook already reads one stdin line per pushed ref
[V RW hook `:19`]. In that loop it builds one range per ref: remote sha known locally →
`<remote sha>..<local sha>`; new branch, or remote sha not present locally →
`<local sha> --not --remotes=<name>` when `git remote` lists the hook's first argument as a
remote name (an exact line match against `git remote` output, never a substring grep), and
`<local sha> --not --remotes` (every remote-tracking ref) when it does not — a push to a path
or a `file://` URL gives `$1`=`$2`=the URL, and a named push gives `$1`=`origin`
[V `exp_a.sh`]; a URL names no refs, and the scan would otherwise cover the whole history. A
deleted ref adds no range; a tag is peeled to its commit first, as the hook already does. The
hook writes the ranges to a temporary file, **one range per line** (a range contains spaces, so
a space-separated make variable cannot carry several). The file's path, `PUSH_RANGES_FILE`, is
exported as an environment variable; the fake make asserts args == [prepush] and that
`PUSH_RANGES_FILE` is set; the hook deletes the file on exit (trap). That is
data, never a switch: unset (a hand-run `make secrets`) means the single range
`HEAD --not --remotes`, not "skip"; set but unreadable or empty while refs are being pushed is
a failure. The wrapper runs gitleaks over each range's commits: pass
`--log-opts='--diff-merges=first-parent <range>'`; never `--first-parent`, which also stops
walking side-branch commits; dedupe findings by content fingerprint (`-m` and `--diff-merges`
report one secret twice). [V: a merge-only AKIA key gave 0 findings with no option, a plain
range or `--diff-merges=cc`, and 1 finding with `--diff-merges=first-parent`; `--first-parent`
walked only the merge — `exp_b.sh:20-25`, `exp_c.sh:15`.] It reads a JSON report (unredacted
and never printed, see Waivers) and prints `examined N commits in R range(s)` (N from
`git rev-list --count`). N = 0 is a pass that says so ("nothing new to scan"). Never the whole
history, never the working tree. gitleaks does not read commit messages: a key in a commit
message gives 0 findings [V `exp_c.sh:18-20`]. So the wrapper also pipes
each commit's message into `gitleaks stdin` with the same config, ONE COMMIT AT A TIME
(`for c in $(git rev-list <range>); do git log -1 --format=%B "$c" | gitleaks stdin …; done`),
so every finding is attributed to commit `$c`. Its fingerprint uses the fixed pseudo-path
`:commit-message` (rule + `:commit-message` + hash of the Secret), so a message waiver
survives a reword or squash like a file waiver does (red test 12). [V 2026-12-14: `gitleaks
stdin` exists in 8.30.1, `gitleaks stdin --help`; its exit code and report on clean and dirty
input are settled in WS step 0 (a clean probe returned rc=1 with no output, unexplained).]

**Waivers.** `.secret-scan-waivers.json` in the repo: a list of
`{fingerprint, reason, added}`; the fingerprint is the one the block message prints. **It is
built from content, not from the commit:** rule name, file path, and a short hash of the
report's `Secret` field — not `Match`, because `Match` includes surrounding text and a variable
rename would break the waiver. A squash merge or a rebase changes every commit id, so a commit-based fingerprint would
stop matching the moment the pull request merged, and a fresh clone could never push. A reason
under 20 characters fails (same floor as workflow-preflight waivers, `SKILL.md:175`). A waiver
that matches nothing in a push is normal and never fails; `check_secrets.py --audit-waivers`,
run on demand, lists waivers that match nothing in the tracked files as warnings. No reasonless
escape: gitleaks 8.30.1 loads `<repo>/.gitleaksignore` whatever `-i` says, and honours
`gitleaks:allow` comments [V `exp_c.sh:21-29`]. The wrapper fails if `<repo>/.gitleaksignore`
exists, and passes `--ignore-gitleaks-allow`. The canonical
config has no path allowlist. A waiver is for a false positive only; a real secret is removed
and rotated, never waived (its hash would sit in a public file). With `--redact`, the report's
`Secret` and `Match` are both "REDACTED" [V `exp_b.sh:28-34`], so a redacted report leaves
nothing to hash. The wrapper reads an UNREDACTED json report (from a private temporary file it
deletes) and never prints it; only redacted lines go to the user (file:line, rule, commit,
fingerprint). It follows that the tool's own output is captured, never passed through.

**Budget.** It must stay a fast check: target under 5 s for a 20-commit range, warm, on the
laptop [U until WS measures it; one data point: the scan in `exp_c.sh:37`, a 7-commit range by
my reading of the script, took 0.28 s]; the wrapper prints elapsed time and stops at 60 s as a
failure.

**When it blocks** (the secret itself is never printed):

```
secrets: BLOCKED. 2 finding(s) in 3 commit(s) examined (a1b2c3d..e4f5a6b)
  config/.env:4   rule private-key        commit e4f5a6b   fingerprint private-key:config/.env:9f2c41d07b3a
  deploy.sh:12    rule aws-access-token   commit c0ffee1   fingerprint aws-access-token:deploy.sh:51be0a77c2d4
Nothing has left this machine. Remove it from the commits themselves (amend or rebase: a later
"delete" commit still publishes the earlier one), then push again. If it was ever real, rotate it.
False positive: add the fingerprint with a reason to .secret-scan-waivers.json.
```

**Fails closed.** Tool missing, wrong version, checksum mismatch, timeout, unreadable report, or
any exit the wrapper does not recognise → non-zero with the cause and the fix
(`make tools-gitleaks`). No environment variable disables it.

**Red tests** (`test_check_secrets.py`, canonical and vendored; each builds a throwaway git repo;
every fake secret is assembled at run time from fragments, so no committed file contains one —
otherwise this hook and GitHub would refuse the test file itself):
1. a planted fake PEM private key in the range is caught; the output has file:line and the rule,
   and does not contain the key body;
2. an AWS-shaped access key id (generated at run time; the well-known documentation example may
   be allowlisted by the tool [U]) is caught;
3. a clean range passes and reports N > 0 commits examined;
4. a waived finding with a reason passes; the same waiver with a short or empty reason fails;
5. tool missing → fails closed; a fake `gitleaks` reporting another version → fails closed;
6. a secret added in one commit and deleted in the next, both in the range, is still caught;
7. a secret only in history before the range passes (proves range-only);
8. an empty range passes and says "examined 0 commits";
9. Waive the finding printed for commit A. Squash or rebase locally so the same content is in a
   new commit B inside the range. The wrapper over B's range passes (a fingerprint built from
   the commit would fail). The same content under another path is still BLOCKED. Call the
   wrapper with a ranges file: the skill has no hook to push through.
10. a secret added only in a merge commit is caught, and a secret in a side-branch commit that
    the merge brings in is caught and reported once;
11. a committed `.gitleaksignore` holding the finding's fingerprint is BLOCKED;
12. a secret in a commit message is BLOCKED;
13. a key in `package-lock.json` is caught.

That is 13 red tests, numbered 1-13.

Per repo, in the hook tests (the file's content is asserted, one range per line; the fake `make`
copies the file aside while it runs, because the hook deletes it on exit, and a last assertion
checks the file is gone afterwards):
- an updated branch gives `<remote sha>..<local sha>`;
- a new branch pushed to a named remote gives `--not --remotes=<name>`;
- a push to a URL or a path gives `--not --remotes`, and the range does not cover commits the
  remote-tracking refs already hold;
- a force push whose remote sha is not present locally falls back to the new-branch form;
- a tag push is peeled to its commit;
- a deletion and a branch in one push give exactly one range.

**Where the tests run.** Canonical copy: in `~/.claude` (private, so local). Vendored copy: RW
runs it in CI as `make secrets-selftest` (a new ubuntu job with the pinned installer); the
template adds the file to its `tests` target and the installer step to its `test` job.

### 4.6 Live probe of GitHub's non-provider patterns (before RW and the template are switched)

Why: the researcher's answer is a paraphrase of the docs, and whether a free public repo can
enable the setting is unverified (§5 Q4). The probe settles "blocks at push", "alerts
afterwards" or "cannot be enabled". Wave WP. The short forms call
`.scratch/step6/probe.sh <step>`, which WP writes and which contains exactly the full commands;
`.scratch/step6/probe-enable.json` holds
`{"security_and_analysis":{"secret_scanning":{"status":"enabled"},"secret_scanning_push_protection":{"status":"enabled"},"secret_scanning_non_provider_patterns":{"status":"enabled"}}}`.

1. **Owner — create the throwaway repo.**
   Full: `! gh repo create Just-Git-Dev/zz-secret-scan-probe --public --add-readme --description "throwaway probe, delete after"`
   Short: `! .scratch/step6/probe.sh create`
2. Session — clone into `.scratch/step6/probe/`; generate two throwaway keys with
   `openssl genrsa` (never used for anything); push key 1 on a branch with the setting still
   off. Expected: accepted. This is the control: the push path works, and a key is not refused
   without the setting.
3. **Owner — enable.**
   Full: `! gh api -X PATCH repos/Just-Git-Dev/zz-secret-scan-probe --input .scratch/step6/probe-enable.json`
   Short: `! .scratch/step6/probe.sh enable`
   Session reads back `gh api repos/Just-Git-Dev/zz-secret-scan-probe -q .security_and_analysis`.
   A refused PATCH is itself the answer: the setting is not available to these repos.
4. Session — push key 2 on a second branch and read the result: push refused naming a secret =
   **blocks**; push accepted, then an entry under
   `gh api repos/Just-Git-Dev/zz-secret-scan-probe/secret-scanning/alerts` = **alerts only**;
   neither after 15 minutes = **not detected**. That wait runs in the background with a deadline
   (`waitfor`, or a `run_in_background` until-loop on the alerts query), never a foreground sleep.
5. **Owner — delete.**
   Full: `! gh repo delete Just-Git-Dev/zz-secret-scan-probe --yes`
   Short: `! .scratch/step6/probe.sh delete` ([U] may need `gh auth refresh -s delete_repo` first)
   Session, straight after: `rm -rf .scratch/step6/probe/` (the clone and both generated keys),
   then read back — the directory is gone, `gh repo view Just-Git-Dev/zz-secret-scan-probe`
   answers "not found", and no key file is left anywhere under `.scratch/step6/`.
6. **Owner — only if step 4 was "blocks" or "alerts only": switch the two real repos.**
   Full: `! gh api -X PATCH repos/Just-Git-Dev/reusable-workflows --input .scratch/step6/nonprovider-enable.json`
   and the same with `infra-provisioning-template` (that JSON sets only
   `secret_scanning_non_provider_patterns`).
   Short: `! .scratch/step6/probe.sh enable-real`
   Session reads both back (§8 item 7). The result goes into the global decision log and the
   hand-off note.

The local scanner is built whatever the probe says (Q4-B); the probe only decides step 6.

## 5. Owner questions — all answered 2026-12-14 (kept as the record; the design is §4)

**Q1. Which checks stay in the RW hook?**
Example: you rename a workflow and forget its doc page. A: the push goes through and the pull
request shows "every workflow is documented" red about a minute later. B: the push is refused.
A = workflow and shell lint, security audit, SHA pins, names (about 21 s). B = A plus the docs
and v1-alias checks (about 32 s; needs the `v1` tag fetched). **Recommend A.**
**ANSWERED 2026-12-14: A.** The RW pre-push hook runs only workflow and shell lint (actionlint + shellcheck with its canary), the zizmor security audit, the SHA-pin check and the names scan; the docs, catalog, v1-alias checks and every suite run only in GitHub CI.

**Q2. How do we make every CI job block a merge in RW?** (That CI must block is already your
rule; this is only how.)
Example: "repos-as-code planner fixtures" goes red; it is not among the ten required checks, so
the pull request can merge today, on `main` and on `release/v3` alike.
A = add the missing names by hand: all ten on `main`, but only four on the release-branch list
(v1 alias, repos-as-code planner fixtures, alertgen, local gate matches CI). `release/v3` runs
14 jobs and has no image-identity or preflight-suite job, and a name it never runs would block
its pull requests forever. Drifts again with the next new job.
B = one "all green" job that waits for every other job, required as a single check on `main`;
new jobs are covered automatically. The release-branch list gets the same four names as in A,
and switches to "all green" only after that job is backported to `release/v3`.
**Recommend B.** Either way you run the settings change; I hand you the command.
**ANSWERED 2026-12-14: B.** RW gets one "all green" aggregator job that needs every other job and fails on any missing or non-success result; it becomes the single required check on `main` (owner runs the protection change). The `release/v*` ruleset 29399737 gets the four extra names `release/v3` runs, and switches to "all green" only after that job is backported to `release/v3`.

**Q3. Should the release workflow refuse to tag a commit whose CI is not green?**
Example: you dispatch Release for v7.3.0 straight after the stamp pull request merges, as the
ritual says; `main`'s CI for that commit is still running (about 4-5 minutes) or red; today it
tags anyway. **Recommend yes**: wait for the "all green" result on that exact commit up to a
deadline, then refuse if it is missing, still running or red. Needs Q2 = B.
The cost you accept with yes: the same check applies to backport releases, and `release/v3`
has no "all green" job, so every v3 release is refused until that job is backported there.
(i) backport it to `release/v3` first, then switch the check on — **recommended**; or
(ii) switch it on now and accept that v3 releases are blocked until the backport.
There is no third way: the check is never skipped where the job is missing.
**ANSWERED 2026-12-14: yes, (i).** Release waits (up to a deadline, chosen in the build and above the job timeout raised to fit) for the "all green" result on the exact commit it tags and refuses if it is missing, running or red. The "all green" job is backported to `release/v3` first; only then is the release check switched on, so v3 releases are never blocked.

**Q4. Secret scan.**
Example: a `.env` holding a private signing key is committed. Today nothing stops it: GitHub's
scan for non-provider secrets (private keys, generic tokens) is switched off on both repos.
A = switch it on, one setting per repo, you run it. B = A plus a local scanner in the hook,
built once for all public repos (a new fleet skill, needs your yes). C = neither.
[researcher 2026-12-14, PARTIAL: GitHub's docs (read as a WebFetch paraphrase, not verbatim) say push protection BLOCKS structured secrets not tied to a provider (private keys, DB connection strings, basic/bearer auth headers) once the non-provider setting is enabled; it is off by default. Whether a free public repo can enable it is unverified. Settle by a live test on a throwaway public repo (enable, push a fake PEM key, read the response) before relying on A. API: `PATCH /repos/{owner}/{repo}` with `security_and_analysis.secret_scanning_non_provider_patterns.status=enabled` (repo admin). Sources: docs.github.com/en/code-security/secret-scanning/introduction/about-push-protection, …/supported-secret-scanning-patterns, …/rest/repos/repos#update-a-repository]
**Recommend A now.** Whether B is still needed follows from the pending answer: if A only alerts
after the push, that is too late on a public repo and B is recommended as a follow-up.

**ANSWERED 2026-12-14: B (A + a local scanner now).** Both public repos switch on GitHub's non-provider patterns (after a live test on a throwaway public repo confirms block vs alert; owner runs the setting), AND this plan adds a pinned local secret scanner to both pre-push hooks as a new fleet piece (canonical in `~/.claude/skills/`, vendored, drift-checked, with its own red tests). PLAN GAP: the scanner (tool choice, pinning/checksums, vendoring, wave, tests) is not yet designed — Rev 4 must add it and a critic must check it.

**Q5. May one deliberately failing test be pushed to public RW, once, as a draft pull request?**
Example: a branch whose only change is `assert False` in one fixture test, to watch the hook let
it through and the merge button stay blocked; then closed and deleted. Nothing sensitive in it;
cost is one red run recorded as "by design". **Recommend yes, once, RW only, after Q2**; the
standard proof for both repos stays local with no push (§8.3).

**Q6. Retire `make ci`?**
Example: an old note says "run `make ci` before pushing". Keep it and that note quietly runs
every suite on the laptop for minutes. Retire it and the command stops at once with "use
`make prepush`; the suites run in CI". **Recommend retire**, in both repos.

**Q5 ANSWERED 2026-12-14: yes, once, RW only, after Q2's "all green" job exists.** One draft PR carrying a deliberately failing test is pushed to public RW to show the new hook lets it through and the merge stays blocked; it is then closed, the branch deleted, and RW DECISIONS records the red run as by design. The standard proof for both repos stays local with no push.
**Q6 ANSWERED 2026-12-14: retire, both repos.** `make ci` becomes a stub that exits non-zero and names `make prepush` (CI runs the rest); every doc that says "run `make ci`" is updated.

---

## 6. Checklist (done = ticked with evidence) — closed 2026-12-14

1-6. [x] RW, merged #257 d124694; re-checked 2026-12-14 on main 6f79e39:
   - the gate test is 28/31 green; the 3 held red are another plan's "until I4" markers;
   - `make ci` exits 2 and names `make prepush`;
   - `no-verify` appears 0 times in the hook, the Makefile and the README, and the TODO item is gone;
   - the workspace CLAUDE.md:79 names `make prepush`;
   - main CI 49278885910 was 22/22, `all green` included.
7. [x] RW timing and controls: real pushes printed "prepush: OK, 9 of 9 checks ran and passed" in 15 s and 27 s (132 s once, with the heavy-job queue busy). Positive control: those pushes. Negative control: item 14.
8. [x] Template #50 29942c2. Red first (6 + 9 tests), then green 32/32; vendor 0 drift; a real push printed "prepush: OK, 8 of 8" in 8 s; main CI 49298810121 was 3/3. The `test` job log shows the gitleaks install and the scanner at 23/23.
9. [x] Scanner skill public-secret-guard, 23/23.
10. [x] Scanner vendored into both repos; `secrets` is in LOCAL_CHECKS; real pushes printed "secrets: OK, examined 1 commits". Fails-closed was shown in an earlier session (not re-run).
11. [x] Live probe run 2026-12-14: non-provider patterns cannot be enabled here. The PATCH was accepted but read back `disabled`; a pushed private key was neither blocked nor alerted in 15 minutes. Not switched on for RW or the template. See the DECISIONS entry "Public pre-push plan closed".
12. [x] `main` protection requires exactly `["all green"]` (read back 2026-12-14).
13. [x] "All green" backported to `release/v3` (#258 0449897); CI runs on pushes to `release/v*` (#260 ad64578, #259); v3 push run 49298792071 green and `check_release_green` rc 0 on ad64578; release check on main (#259 6f79e39); ruleset 29399737 requires exactly `["all green"]` (read back 2026-12-14).
14. [x] Draft PR #261: `local gate matches CI` and `all green` failed in run 49309471181, merge state `BLOCKED`; closed unmerged, branch deleted.
15. [x] Tripwires written in the fleet's global notes and machine-forensics skill; both sessions answered 2026-12-14.
16. [x] Hand-off note sent 2026-12-14.

---

## 7. Waves

Every brief: work in a `git worktree` on a new branch under the workspace `.worktrees/`; never
run `git checkout`/`restore`/`stash`/`reset`/`clean`; never commit, push or run a workflow;
never touch `~/.claude/inflight/`; scratch in the workspace `.scratch/step6/`; RW text names no
consumer, template text no consumer and no pseudonym; cite the owner rule by date only and never
quote the global decision entry (§10); return the fleet contract. Suites are not run on the
laptop: an agent runs only the test file it owns.

### 7.1 Wave order (Rev 4; this list decides the order, the table below gives the file ownership)

1. **WC** — `critic` checks Rev 4, §4.5-§4.7 above all.
2. **WT** — tripwire side item (§4.7). Dispatcher. Independent; can run any time after plan mode.
3. **WP** — live probe (§4.6). Owner runs the three admin commands; dispatcher pushes and reads.
4. **WS** — scanner skill, before any hook rewiring. Step 0: confirm the flags the design
   assumes against the pinned binary's `--help`, and check that a secret added only in a merge
   commit is found: plain `git log -p` shows no diff for a merge, so pass
   `--log-opts='--diff-merges=first-parent <range>'`; never `--first-parent`, which also stops
   walking side-branch commits; dedupe findings by content fingerprint (`-m` and
   `--diff-merges` report one secret twice) [V `exp_b.sh:20-25`, `exp_c.sh:15`];
   red test 10 holds it. Step 0 also settles the two Rev 6 [U] (§11 items 19-20): the
   `gitleaks stdin` subcommand, and the config with the global path allowlist removed.
   `builder` S1 owns `scripts/test_check_secrets.py`
   (the 13 red tests, confirmed red). `builder` S2 owns `check_secrets.py`,
   `secret_scan_pins.json`, `gitleaks.toml`, `vendor.sh` (green, timing reported). Dispatcher
   owns the new `SKILL.md` and the global `DECISIONS.md` entry.
5. **W1 → W2 → W3 → W4** — RW: docs, red tests, green (split, stub, aggregator, scanner
   vendored and wired), verify. Then the owner's two settings commands: "all green" required on
   `main`; four names added to ruleset 29399737. Then the one draft-PR negative control.
6. **WB** — backport the "all green" job to `release/v3` by pull request (one `builder`, a
   worktree from `release/v3`, files: its `ci.yml`, `Makefile`, gate test, checker script). Then
   the owner switches the ruleset to "all green". The hook change is NOT part of WB by default
   (§10: v3 keeps the old hook unless the owner asks for that backport too).
7. **W3b** — release check in `release.yml` (waits, then refuses), only after WB.
8. **W5** — template: docs, red, green (split, stub, scanner), verify.
9. **W6** — hand-off note (§9).

**Before W1:** WC, WP and WS are done; the dispatcher copies the
plan into the repo (§10).

| Wave | Agent | Owns (no file shared within a wave) | Does |
|---|---|---|---|
| W1 docs (RW) | `builder` A | `README.md`, `AGENTS.md`, `zizmor.yml` (comment line 1 only) | `README.md:366-408`: the hook runs `make prepush` and why; CI runs the suites and is the merge gate; one target reproduces one job; delete `:406`; reword `:372,:373,:408`. `AGENTS.md:124` → "fails CI and `make prepush`" |
| W2 red (RW) | `builder` B | `tests/run_ci_make_tests.py` | §4.3 items 0-8, the scanner wiring (item 8) included. Runs only this file; returns the failing test names |
| W2 red (RW) | `builder` C | `tests/run_pre_push_hook_tests.py` | fake `make` that records its args and environment; args == [`prepush`] and `PUSH_RANGES_FILE` set; the ranges file is gone after the hook exits; no `no-verify`; the six stdin-to-ranges-file tests of §4.5 (updated branch, new branch to a named remote, push to a URL or path, force push with an unknown remote sha, tag, deletion mixed with a branch). Confirms RED |
| W3 green (RW) | `builder` D | `Makefile`, `.githooks/pre-push`, `.workflow-preflight.json`, `.github/workflows/ci.yml`, the aggregator's checker script, the vendored scanner files (written by `vendor.sh`, never by hand), `.secret-scan-waivers.json` (empty list), `.gitignore` if `.tools/` is not yet listed | §4.1, §4.2, §4.4; ci.yml comments; aggregator job. Then both W2 files GREEN, `make prepush` green, `make preflight` parity line reported |
| W3b (RW; after WB) | `builder` R | `.github/workflows/release.yml`, one new test file, `Makefile` (one new target; D has finished) | Red test first: the tag step is preceded by a `make <target>` step that waits, up to a stated deadline, for the aggregator's result on the commit being tagged, then fails on missing, still running or red; no branch of the code skips the check when the job does not exist (a test feeds it "no such check" and expects failure). The job's `timeout-minutes: 10` (`release.yml:67`) must be raised above the deadline. The job needs one more read permission ([U] which; the zizmor excessive-permissions gate will judge it). Order per Q3: with (i), the aggregator backport PR into `release/v3` merges before this wave's PR |
| W4 verify (RW) | dispatcher | `DECISIONS.md`, `TODO.md`, workspace `CLAUDE.md` | §8; `decisions add`; tick the TODO item; **PR title and body written to `.scratch/step6/pr-rw.md` and grepped by hand against the name list before `gh pr create`, with a known-matching control line and the line count stated** (`names` does not scan PR text); PR; CI green; hand the owner the Q2 commands for `main` and the ruleset; read both back |
| W5 (template; starts after W4 is green) | `builder` E docs: `README.md` (`:508-545`), `AGENTS.md` (`:125`). `builder` F red: `tests/test_ci_make_targets.py` (§4.3 items 0, 1, 2, 4, 5 and 8). `builder` G red: `tests/test_pre_push_hook.py` (hook assertions and the six ranges-file tests). Then `builder` H green, alone in its wave: `Makefile` (lists, stub, `secrets`, `tools-gitleaks`, the vendored test file added to `tests`), `.githooks/pre-push`, `.github/workflows/ci.yml` (comments and the "install pinned gitleaks" step in job `test`), the vendored scanner files (written by `vendor.sh`, never by hand), `.secret-scan-waivers.json` (empty list), `.gitignore` (`.tools/`). Dispatcher: `DECISIONS.md`, §8, **the same by-hand grep of the PR title and body, and here not even a pseudonym** | as listed | |
| WS, WP, WT, WB, W6 | see §7.1 | see §7.1 | scanner skill, live probe, tripwire, v3 backport, hand-off |
| Optional W0 | dispatcher | `.scratch/step6/` | Only if the owner wants a like-for-like laptop "before" figure: one `make ci` per repo under `heavy`, before W3. Default: not run; "before" is the CI per-step sum in §3 |

`DECISIONS.md`, `TODO.md` and the workspace `CLAUDE.md` are dispatcher-owned throughout.

---

## 8. Verification

1. **Timing.** Before: CI per-step sums (§3), stated as CI-runner time. After: `make prepush`
   wall time on the laptop, cold `.venv` and warm, via `runlog`. Expectation [U until measured]:
   under a minute warm.
2. **Tests.** RW: `run_ci_make_tests.py` and `run_pre_push_hook_tests.py`; template:
   `test_ci_make_targets.py` and `test_pre_push_hook.py`. State "N of N", red before green.
3. **Negative control, local, no push (both repos).** In a throwaway worktree commit
   `assert False` into one suite test (RW `tests/run_plan_tests.py`; template
   `tests/test_baseline.py`). `git push` to a local bare remote with the real hook and
   `GIT_CONFIG_GLOBAL=/dev/null` (the harness at `run_pre_push_hook_tests.py:65-72`) → ACCEPTED,
   hook log shows the prepush count. Then that suite's own target → non-zero. With item 2
   ("ci.yml calls that target") this proves "not caught by pre-push, caught by what CI runs".
4. **Positive control.** Same worktree, a workflow with `uses: actions/checkout@v4` → the push
   is REFUSED at `pinned`. Without this, control 3 would also pass on a hook that checks nothing.
5. **CI.** PR checks green with the job count stated (RW: 19 jobs, 20 contexts today; 21 jobs and
   22 contexts with the aggregator and the scanner self-test job, as in §4.4); push confirmed by `git ls-remote`.
6. **CI negative control (once, RW only, after "all green" is required).** Draft PR on RW: suite check red, aggregator red,
   `gh pr view --json mergeStateStatus` = `BLOCKED`; close; delete the branch; one "by design"
   line in `DECISIONS.md`.
7. **Read back from the destination.** `core.hooksPath` = `.githooks`; the hook on the pushed
   commit contains `make prepush` and no `no-verify`; `make ci` exits non-zero; after the owner's
   Q2 commands, `main`'s protection and ruleset 29399737 list the expected contexts; after Q4,
   `secret_scanning_non_provider_patterns` reads `enabled` on both repos.
8. **Scanner (both repos, local, no push to GitHub).** In a throwaway worktree, push to a local
   bare remote: a commit with a run-time-generated fake PEM key → REFUSED at `secrets`, key body
   absent from the output; the same range after the commit is rewritten away → ACCEPTED; with
   `.tools/bin/gitleaks` removed and the network off → REFUSED (fails closed). `secrets` elapsed
   time recorded beside the budget; `vendor.sh <repo> --check` reports no drift and how many
   files it compared.

---

## 10. Traps for the build

- **Public text.** The global 2026-12-14 decision entry names another org's repos in its scope
  paragraph. Nothing written into RW or the template — code comment, `DECISIONS.md` entry,
  commit message, PR title or body, the repo copy of this plan — may quote or paraphrase that
  paragraph; cite "owner rule 2026-12-14" only. `names` scans tracked files and pushed commit
  messages, not PR text [V RW `README.md:392`], hence the by-hand grep in W4/W5. The repo copy
  of this plan drops §9.
- **`release/v3` and required checks.** A required check that a branch's ci.yml never runs never
  reports. On ruleset 29399737 add only names v3 runs (the four in Q2); never the image-identity
  or preflight-suite names, and not the aggregator until `release/v3` carries it.
- **`release/v3` and the release check (Q3).** W3b's PR merges only after WB; release.yml runs
  from main, so an early merge refuses every v3 release.
- **`release/v3` still has the old hook.** Its `.githooks/pre-push` runs the full `make ci` and
  still prints the `--no-verify` text [V `git show origin/release/v3:.githooks/pre-push:3,41`],
  so backport work on that branch runs every suite on the laptop. Either backport this change to
  `release/v3` (it can ride with the aggregator backport) or accept that until the line retires.
  A backport there also needs v3's own gate tests updated; v3's Makefile and tests were not read.
- **Aggregator `if: always()` is load-bearing.** Without it the job is skipped when a needed job
  fails; [U, general GitHub behaviour, not tested here] a skipped required check does not block.
- **A waived job stops being a "test job"** for the trigger policy (`workflow_preflight.py:2729`).
- **The hook still needs the network and `.venv`**: `preflight` does anonymous `git ls-remote`
  and runs `make version-sweep` (120 s cap, `workflow_preflight.py:569`). The hook's first run
  also downloads gitleaks (`make tools-gitleaks`, §4.5), so it needs the network; with no
  network and no `.tools/bin/gitleaks` the push is refused (fails closed), by design.
- **Tag pushes.** ci.yml also runs on `v*.*.*` tags [V parsed `on:`]; tags are created by
  `release.yml` on the runner, so the laptop hook is not in that path [V `release.yml:146-156`].
- **Item-0 helper and old make.** [U] stock macOS `/usr/bin/make` may lack `--eval`; here `make`
  resolves to `~/.local/bin/make`, 4.4.1 [V]. The helper must fail loudly, never return empty.
- **Plan file path.** The plan is
  `~/.claude/plans/crispy-popping-balloon-of-3c3c9a27-b54b-42a4-a75d-853feb2b1ec3.md`. A
  subagent in plan mode can edit only its own copy, so a revision written by one is copied over
  that file by the dispatcher before anything reads it.

## 11. Unverified claims the plan depends on

1. Laptop wall time of `make prepush`; `names` duration.
2. Effect of flipping 12 parity entries on trigger findings (§4.4).
3. Why RW's required list is ten (§3.3).
4. A skipped required check not blocking a merge (§10).
5. Whether enabling non-provider patterns blocks at push time or only alerts (Q4) — the §4.6
   probe settles it.
5a. `release/v3`'s Makefile, gate tests and whether its ci.yml runs on pull requests into it
   were not read; only its ci.yml job list and its hook were. The wait deadline for Q3 is not
   chosen; the 4-5 minute figure is one `main` run (269 s for the slowest job).
6. The exact API form of the Q2 and Q4 settings commands; written when the owner answers, and
   proven by read-back.
7. The read permission `release.yml` needs for Q3, and whether `release/v3`'s ci.yml differs
   from `main`'s beyond lacking the aggregator.
8. Minimum GNU make for `--eval`.
9. The original 2026-10-14 "no bypass" entry.
10. Everything about the two other public repos.

New in Rev 4:

11. gitleaks behaviour assumed by §4.5. Settled in Rev 6 [V, the critic's experiments]: the
    range (`--log-opts`), redaction and report flags; the PEM rule id `private-key`; an inline
    allow-comment is switched off by `--ignore-gitleaks-allow`; commit messages are not scanned.
    Still open: the rule id of the AWS line in the sample output; whether the
    documentation-example AWS key is allowlisted; the candidates' feature gaps in the prior-art
    table (from memory). WS step 0 and the red tests settle these.
12. The `darwin_x64` checksum (publisher's value, not recomputed).
13. The scanner's run time on the laptop (budget 5 s, unmeasured).
14. The request body and eligibility for the non-provider setting, and the scope needed to
    delete the probe repo (§4.6); the probe itself settles the first two.
15. The tripwire's mechanism (§4.7), unvalidated.
16. How this session lands a new skill in `~/.claude` (in place, as earlier fleet pieces appear
    to have been, or by hand-off); not checked.

New in Rev 5:

17. **[V, settled in Rev 6]** git hands the pre-push hook the URL as its first argument when the
    push target is not a named remote: a push to a path or a `file://` URL gives `$1`=`$2`=the
    URL; a named push gives `$1`=`origin` (git 2.54, `exp_a.sh`). The "push to a URL or path"
    hook test keeps holding it.
18. **[V, settled in Rev 6]** `--diff-merges=first-parent` makes the pinned tool see a secret
    added only in a merge commit (0 findings with no option, a plain range or
    `--diff-merges=cc`; `--first-parent` walks only the merge) — `exp_b.sh:20-25`,
    `exp_c.sh:15`. A redacted report does NOT carry the matched text: with `--redact`, `Secret`
    and `Match` are both "REDACTED" (`exp_b.sh:28-34`), so the wrapper reads an unredacted one.

Items 17 and 18 rest on the critic's runs (gitleaks 8.30.1 darwin_arm64, workspace
`.scratch/step6/critic4/scripts/`); the scripts were read for Rev 6 and not re-run, and no
output file is kept beside them.

New in Rev 6:

19. `gitleaks stdin` EXISTS in 8.30.1 [V, `--help`, 2026-12-14]. Still [U]: its exit code and
    report on clean vs dirty input (a clean probe returned rc=1, no output), and that it takes
    `-c <config>`. WS step 0 settles both before red test 12. Attribution and fingerprint are
    DESIGNED (§4.5): one commit per stdin scan, pseudo-path `:commit-message`.
20. That the default config with its global path allowlist removed catches a key in
    `package-lock.json` and `node_modules/` (the scripts show only that the unedited default
    misses them), and that the canonical file must be a full copy of the pinned release's
    config, since a config that extends the default would keep the allowlist (from memory).
    Red test 13 settles it.
