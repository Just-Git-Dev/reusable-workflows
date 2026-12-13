# SHA-stamp this repo's own inner calls and checkouts at release

Date: 2026-12-12. Rev 9 (rev 4 after critic reviews R1 to R3; rev 5 added the section 0 amendment;
rev 6 applied the five text findings of the critic's review of rev 5: Q9's traced fact, rule 4a's
abort before any write, the invariant that makes 4a safe and its guard case 24, update-by-merge
only, and PR #242; rev 7 applied the six text findings of its review of rev 6: the release note
states both GAR cases, package retirement is traced, the count of own refs, stale Q9 wording, and
cases 22 and 24 made concrete; rev 8 applies its review of rev 7: **one design addition**, R3(a)
gains "the target exists at S" (1.1, 5.1a, case 25, unit B1b), and two text fixes, the GAR
locked-repo case stays red with default inputs and rule 4a also holds back the `source` line;
rev 9 applies the six text findings of its review of rev 8, no design round: unit B1b gets its
doc step (README "What the gate checks", section 4 item 9) and names its dependence on B1, the
clause sits after the R2 checks (case 25(iii)), its tag-anchor message names the next release
(5.1a, cases 25(i) and 25(iv)), the GAR `:latest` step fails on the degraded run itself, and
5.1a's `--check` result is measured).
Branch: `plan/sha-stamp-inner-pins` (from
`origin/main` `ead5b64`, merged up to `7d522cc`; never pushed, VERIFIED by `git ls-remote`). Status:
Q1 to Q8 answered 2026-12-12 (Q1-A, Q2 yes, Q3-X, Q4 include, Q5 applied, Q6 yes, Q7 yes, Q8 yes);
waves 1 to 4 built; the build stopped on the gap in section 0; **Q9 (the first release's number)
is answered: v7.2.0, a minor** (section 2, owner 2026-12-12).

**Q5 is answered and applied (owner, 2026-12-12):** branch ruleset 29360578 "no branches named like
a release tag" blocks creating `refs/heads/v[0-9]*`, with no bypass. Read back as active, target
branch, rule `creation`; a probe push of `refs/heads/v0.0.0-probe` was refused with GH013.

Evidence labels: **VERIFIED** = read in source or read back from the API for this plan, with
`path:line`; **INFERRED** = follows from verified facts; **[unverified]** = not checked.

Controlling documents, in order:

1. Owner ruling 2026-12-12, "Release tags are immutable (ruleset + immutable releases) and own inner
   calls will be SHA-stamped" (on branch `todo/release-wait`, not yet on `main`). It fixes the form
   `@<full 40-char sha>  # vX.Y.Z`, written at release time.
2. `DECISIONS.md` 2026-12-10, "Own actions and workflows are pinned by exact tag only". This plan
   supersedes one part of it (1.7); its RCA stays true and shapes the design.
3. The code: `scripts/stamp_version.py`, `scripts/check_pinned_actions.py`,
   `scripts/workflow_preflight.py` (vendored), `.github/workflows/release.yml`, `ci.yml`.

Where the brief, rev 1 or a comment disagrees with the code, the code wins; differences are in 1.2.

---

## 0. Rev 5 amendment (2026-12-12): the migration gap and the first release's number

Section 0 wins over sections 5, 7 and 8 where they differ; those sections are edited to match.
Everything marked VERIFIED here was run or read for rev 5; outputs are in the workspace scratch
folder `.scratch/sha-stamp/` (`rev5-ci/`, `rev5-dryrun.log`, `rev5-contract-*.txt`), not in the repo.

**0.1 What happened.** Waves 1 to 4 are built (`80a9710` to `3ca5f58`), and one stamp run is
committed as `e06c6ee` "release: stamp v7.1.0 (round 1)". It wrote 22 refs at the v7.1.0 commit and
left `env-up.yml`'s 7 nested calls **pending**; a second run says "stamped 0, kept 22, pending 7"
(VERIFIED, reproduced). No further round can change that.

**0.2 Root cause: the writer is stricter than the checker, against 5.1 step 3.** With tag `vN`
present the anchor is the tag's commit T (`scripts/stamp_version.py:448-449`). `--check` accepts
every ref at T (`:474-491`; the diff of T against T is empty). The writer also demands that the
callee's **working-tree** text equals its text at the anchor, both to keep a ref (`:571-572`) and
to write one (`:575-576`). Wave 4 edited all 7 callees, so under a tag anchor that never becomes
true. This is not special to the migration: after any release, the first edit to a callee makes
the stamp call a correct ref pending, and the Q3 path "a new call to an existing target: run
`stamp_version.py <current version>`" stops working. Step 4 of 5.1 said "changed" without saying
against what; that is the spec bug, fixed in 5.1.

**0.3 Resolution: fix the writer; the build PR stays an ordinary squash PR; the release follows as
its own PR.** Under a tag anchor the stamp writes T for every ref that is not already valid, in one
round, with no working-tree comparison (5.1 step 4a). Rev 4's sequence then holds as approved.

Rejected: "this branch becomes the release PR, stamped with the next version". Reasons:

- It leaves the writer bug on `main` for the next person who re-stamps a released version.
- Q3-X does not make this PR a release. Q3-X covers a new inner call, or a callee's *inputs*
  changing with its caller. Wave 4 changed no input, secret, output or token grant: 0 of 48
  published workflows differ between `origin/main` and `HEAD` (VERIFIED by script, with a positive
  control: v7.0.0 to v7.1.0 reports the two `secret_keys_file` inputs). A callee edited after the
  tag while its caller still names T is the normal state between releases (section 6, case 7).
- The owner's standing approvals name a squash for the build PR and a merge commit for the release
  PR. A merge commit of this branch would put its 16 commits on `main` one by one, 9 of them plan
  edits and one titled "release: stamp v7.1.0", and would review the tool and its first live run
  together. Whether the approvals stretch to that is not this plan's to decide, and it need not be.

**0.4 Proof, in a throwaway clone** (`rev5_dryrun.sh`; nothing in this repo was changed).

- *Migration state*, the 7 lines written as `@ec8b54f745389d65bcd412a1269232f197c2a7a3  # v7.1.0`:
  `--check`, the pin checker, zizmor, the env-up, turnstile, sync and rotate tests, `catalog`, the
  638 release-flow tests, and **today's** vendored preflight `lint` and `calls` all pass. The
  unmodified stamp still reports "kept 22, pending 7" on that tree: the bug, isolated.
- *Release state*, the unmodified stamp run for v7.2.0 on top: round 1 "stamped 22, kept 0,
  pending 7", round 2 "stamped 7, kept 22, pending 0", round 3 writes nothing;
  `--check --expect v7.2.0` passes; no file outside the stamp's rewrite list changes, so
  `catalog.json` is untouched (rev 4 had this as INFERRED). Today's preflight then fails: `lint`
  with 11 `TAG_SHA_MISMATCH` ("v7.2.0 does not exist"), `calls` with 14 findings. That is the wave
  3b precondition, now measured.

**0.5 Red at `e06c6ee` today.** All 31 `make ci` targets run one by one: 27 pass, 4 fail.

| Target | Failure | Turns green with |
|---|---|---|
| `zizmor` | 7 `unpinned-uses`, `env-up.yml:281,297,312,329,345,364,378` | B2 (section 7, wave 4b) |
| `pinned` | the same 7 lines, tag form | B2 |
| `step-bodies` | `tests/run_env_up_tests.py:576`, case 16 | B2 |
| `stamp-tests` | `tests/run_stamp_tests.py:170` "wrapper pin collected by scan" | B3; **no stamp fixes it** |

The fourth is a stale guard, not listed in section 6: it expects a tag-form pin in
`sync-bundle-key.yml`, and a stamped wrapper has none (`PIN_RE` matches `@vX.Y.Z` only,
`stamp_version.py:47-51`). It stays red in the release state too (VERIFIED in the clone).

**0.6 `e06c6ee` is kept, not reverted.** Its 22 refs are true (`make version-sweep` passes at
`HEAD`), the fixed stamp keeps them and writes only the missing 7, a revert would only restore the
placeholders of `3ca5f58` (also red), and the squash removes the commit and its title from `main`.

**0.7 The first stamped release is v7.2.0, a minor (the owner's answer to Q9, 2026-12-12).**
Rule: `README.md:198-202`. Evidence per commit, `v7.1.0..origin/main` (12 commits, not 13) plus
this branch. The script compared inputs (required, default, type), secrets, outputs and the token
grant a caller must allow, for 48 of 48 published workflows: **0 differ** from v7.1.0 to `main`,
and 0 from `main` to `HEAD`.

| Commit | Caller-visible change | Level |
|---|---|---|
| `ec834b9`, `a9dbe61`, `7214af4`, `b66bef6`, `b3a2548` | docs, TODO, plans only | none |
| `ef2b773` | docs; 2 lines in `scripts/check_docs_coverage.py` (own gate) | none |
| `b8b8039` | re-vendored `scripts/workflow_preflight.py` (own gate) | none |
| `060fb26` | grants moved from workflow level to the job in 23 workflows; the union a caller must allow is unchanged (e.g. `env-up.yml:132-135` at v7.1.0 already held `actions: read` and `id-token: write`; `sync-bundle-key.yml:175-178` likewise); `catalog.json` gains `permissions_source` and the value of `declared_permissions` changes for 39 jobs (`scripts/gen_catalog.py:212-224`) | minor (new key); the value change goes in the release note |
| `ccc9171` | GAR probe: only a 200 listing the permission is a grant (at HEAD: `cleanup-gar-images.yml:791-807`, `retire-gar-packages.yml:248-264`); messages unchanged | minor (owner, Q9); the behaviour change is stated in the release note (section 8, item 6) |
| `ead5b64` | `catalog.json` keys `contract`, `probe_types`, `contract_checks` (`catalog.json:543,637`); `actions/preconditions/contracts.json`; no adopter | minor |
| `8b3c53e` | release-publish waits for Deploy on one shared deadline, about 45 min (`actions/release-flow/releaseflow/publish.py:49-61`) | patch |
| `7d522cc` | new action `actions/preconditions`, called by no workflow (0 `uses:` lines); env-up's probe is the shared one, capped at 30 s (`actions/preconditions/lib.sh:18`, `actions/env-up/lib.sh:12,58`) | minor |
| this branch | own inner calls and checkouts by SHA; README "What a pin covers" (`README.md:208`); `release.yml` `branch` input (`:48`, our own workflow, not published) | minor |

No row is a new required input, a removed input, a changed default or a new permission. The only
candidate for a major is `ccc9171` under "a behaviour change on a destructive path": the owner
ruled it a minor (Q9).

**0.8 Corrections to rev 4.**

- "The version the release gate computes" (Q6, 8.3, 8.6): nothing computes a version.
  `release.yml` takes `version` as an input (`:44`) and its gate only checks that the tree is
  stamped with it (`:111-114`). The number is chosen by section 0.7 and confirmed in Q9 (v7.2.0).
- "A normal squash PR: this change is not a release" (wave 5) and "`main` carries SHA pins at the
  v7.1.0 commit" (8.2) hold again, through wave 4b.
- Wave 3b must precede the release's **stamp**, not just its push: it changes
  `scripts/workflow_preflight.py`, which is runtime under R3(b), so it must be in S0's history.

---

## 1. Decision summary (one screen)

**1.1 The rules that make a pin true.** For an own inner call
`uses: Just-Git-Dev/reusable-workflows/<P>@<S>  # vN` in file F of release vN:

- (R1) `vN` equals F's own `WORKFLOW_VERSION`.
- (R2) `S` is an ancestor of the commit that gets tagged, so it stays reachable while the tag exists.
- (R3) The tree at S is the release's tree: (a) P exists at S (a workflow file, or an action
  directory) and is byte-identical to P at the release commit; a P absent at S is never a true
  pin, even when it is absent at the release commit too (rev 8: an absent path never shows in a
  diff, so byte equality alone would pass it; measured, section 6 case 25),
  and (b) every other path is identical too, except the files the stamp itself rewrites (published
  workflows, `docs/*.md`, `README.md`, `AGENTS.md`) and a short non-runtime list kept with a reason
  per entry (decision log, TODO, plans, tests), the same pattern as `COVERAGE_EXEMPT`
  (`scripts/stamp_version.py:201-210`).

R3(b) is why no "does the action read outside its folder" heuristic is needed: wherever the code at
S reads, it reads the release's bytes.

**1.2 Three things rev 1 or the brief had wrong.**

- *"Commit 2 points all inner refs at commit 1" fails.* `env-up.yml:377` calls `ensure-turnstile.yml`,
  whose line 187 calls `actions/ensure-turnstile` (VERIFIED). Two levels need two layers (1.3).
- *The repo's own required gate rejects the stamp's output.* Vendored preflight collects every
  own-repo SHA pin with a `# vX.Y.Z` comment (`scripts/workflow_preflight.py:604-620`), asks the
  remote for that tag, and reports `TAG_SHA_MISMATCH` when the tag's commit differs
  (`:662-669`, `:1718-1725`). S can never be the tag's own commit, and a comment in another form
  gets `NO_TAG_COMMENT` instead (`:616-617`). So a fleet-tool change is needed under every option (Q2).
- *The inner calls are not the only tag-resolved code.* 30 steps in 18 workflows check this repo out
  at `ref: ${{ env.WORKFLOW_VERSION }}` (VERIFIED count; rev 1 said 15 in 9 from a truncated
  listing). Only 4 of the 18 verify the tree (`RELEASE_FLOW_TREE`); the other 16 steps do not
  (9 in the `repos-*.yml`, 3 in `env-up.yml`, 4 in the cloud-run and deploy files). `actions/checkout` picks a
  **branch before a tag** for a bare ref (`src/ref-helper.ts:53-58` on its `main`, VERIFIED). So a
  SHA-pinned workflow still runs scripts chosen by a tag name. Unit B covers this (Q4).

**1.3 The layered stamp.** One round per run; a ref is written in the first round in which the code
it points at is unchanged against `HEAD`.

- **Round 1** (commit C1): `WORKFLOW_VERSION`, doc pins, `RELEASE_FLOW_TREE`, the 4 calls to
  composite actions, and (Unit B) `WORKFLOW_SOURCE_SHA`. All point at **S0 = `HEAD` when round 1
  runs**: the last commit before the stamp.
- **Round 2** (commit C2): `env-up.yml`'s 7 calls to reusable workflows, which became final in C1.
  They point at **C1**. Refs already valid for vN are kept, never re-pointed.
- The tag goes on a commit whose history holds S0, C1 and C2.

**1.4 Two units, one release.** Unit A: the 11 `uses:` lines. Unit B: the 30 checkouts read
`ref: ${{ env.WORKFLOW_SOURCE_SHA }}`, stamped in round 1 and held to R2 and R3(b). If the owner
defers Unit B (Q4), section 3 states what is then not covered.

**1.5 The one ritual choice (Q1).** The repo allows squash merges only (VERIFIED by API), and a
squash destroys C1. Recommended: one release PR holding the commits, merged with a merge commit.

**1.6 Who checks what.**

| Check | Where | Asserts |
|---|---|---|
| `check_pinned_actions.py` | text only, laptop + CI | own ref is `@<40 hex>` + `# vX.Y.Z`, comment = the file's `WORKFLOW_VERSION`; tag form fails |
| `stamp_version.py --check` | laptop + CI, full history | R1, R2, R3 against tag `vN` when it exists, else `HEAD`; own checkouts use `WORKFLOW_SOURCE_SHA` |
| `stamp_version.py --check --expect vN` | `release.yml`, before the tag | R1 to R3 against `HEAD`, nothing pending, no tag form left |
| read-back after the tag push | `release.yml` | each distinct S is behind the pushed tag on GitHub |
| preflight `lint` / `calls` | laptop + CI | for own pins, defers the tag-equals-SHA rule to the repo's check (Q2) |

A shallow clone fails as CANNOT-VERIFY, never passes.

**1.7 Decided here; supersede, reuse, drop.**

- Docs keep the tag form `@vX.Y.Z` (80 pins in 39 files, VERIFIED): a doc cannot know the SHA of
  the release it is part of. One README paragraph shows a caller how to SHA-pin.
- The comment means "byte-identical to vN", not "this SHA is tag vN". Refined by R3(a)'s
  existence clause: byte-identical **and present** at that SHA (rev 9; unit B1b's entry says
  so against `DECISIONS.md:206`).
- Migration needs no release: for a version whose tag exists, S = the tag's commit
  (`v7.1.0` = `ec8b54f745389d65bcd412a1269232f197c2a7a3`, VERIFIED), same code as today.
- Dependabot ignores own refs (`dependency-name: "Just-Git-Dev/reusable-workflows/*"`; it names
  them by full path, VERIFIED in commit `5f4336b`). The guard is the checker, not the ignore (8.4).
- *Supersede (part of)* DECISIONS 2026-12-10 "the checker refuses own SHA pins": its reasons (the
  stamp could not sweep a SHA; Dependabot maintained it) no longer hold. Its tie between the gate
  ref and `WORKFLOW_VERSION` is kept, through the comment plus R3.
- *Supersede* the reasoning at `scripts/check_pinned_actions.py:17-22` (rulings 2026-10-21, R15
  2026-12-05): a new action exists at S0 because S0 is the commit just before the stamp.
- *Reverse, named:* `ci.yml:175-178` promises "an unrelated PR is never failed by a release
  happening". Between the release PR's merge and the tag that stops being true for PRs that change
  released code (Q6b).
- *Reuse:* the `--expect` gate (`release.yml:84-85`), the `git rev-parse <rev>:<path>` comparison
  and `GIT_*` scrub (`stamp_version.py:154-161`), the coverage check (`:196-199`), preflight's
  next-version self-callee rule (`workflow_preflight.py:1501-1527`). *Drop:* rev 1's closure rule.

---

## 2. Open questions for the owner

Final list, eight questions. Q5 is urgent and stands on its own. Q1 to Q4 and Q6 gate the build;
Q7 and Q8 gate only their own small part.

**Q1. How do the release commits reach `main`?** Example: releasing v7.1.1 makes C1 and C2, and
`env-up.yml` in C2 names C1's SHA.

- **A (recommended). One PR, merged with "Create a merge commit".** One merge approval. Every commit
  CI sees is consistent, so no "half-stamped" exception in the checks. One-time: the owner switches
  merge commits on. That setting applies to every PR; no setting was found that limits it to
  release PRs [unverified], so an ordinary PR could be merged that way by mistake, which is untidy
  but not unsafe. Honest costs: required checks are strict (`strict: true`, VERIFIED), so the PR
  must be current with `main`. Update it **by merge only** (a rebase rewrites C1); if the update
  brought in runtime code, run `make release-stamp` again (two more commits). So: stamp last, merge
  promptly. A squash by habit loses C1; the gate fails closed and one follow-up PR repairs it.
- **B. Two squash PRs per release.** No settings change. Two approvals and two CI waits every
  release; `main` is half-stamped in between, so both checkers need an exception; and a PR that
  adds a new action cannot stamp its own caller, because the action is not on `main` yet (5.7).
- **C. `release.yml` builds the commits and tags them off `main`.** Rejected: the tagged tree is
  never reviewed in a PR, and the tag commit is on no branch.

Blocks waves 3 to 5. Owner command if A (full form; there is no shorter one):
`gh api -X PATCH repos/Just-Git-Dev/reusable-workflows -F allow_merge_commit=true`

**Answer (owner, 2026-12-12): A.** Each release lands as one PR merged with "Create a merge commit",
updated from `main` by merge only, stamped last and merged promptly. Merge commits were switched on
the same day and read back as `allow_merge_commit: true`, `allow_squash_merge: true`,
`allow_rebase_merge: false`. Ordinary PRs stay squash by convention.

**Q2. Two changes to the fleet's shared workflow checker. It is a rule inside a skill, so it needs
your word.** Needed under every Q1 option. Three terms first:

- *workflow-preflight* is the checker every repo runs before a push and in CI. This repo carries a
  copy; the original lives with the skill, and changes are made there and copied back.
- The *local gate* is the one command a repo runs before pushing. Here it is `make ci`.
- *`self_callee`* is the setting where a repo tells the checker "calls to this repo name are calls
  back into me". The *verifier* is the repo's own command that checks those calls; here
  `make version-sweep`, which is already part of `make ci`.

The two changes:

- (a) *Calls back into the same repo are checked by that repo's own command, not by "the tag points
  at this SHA".* Example: after v7.1.1, `release-plan.yml` holds
  `check-release-gate@<S0>  # v7.1.1`. Today the checker looks up tag v7.1.1, sees it points at a
  later commit, and fails a required check on every PR. Proposal: a repo may name its verifier;
  the checker then skips its tag rule for those pins only, prints how many it skipped and which
  command covers them, and refuses if that command is not part of the local gate. It accepts this
  only from the repo the pins point into, checked against the clone's own address, so a caller
  cannot copy the setting and switch the check off for its pins of this repo (the setting is a
  free string today, `workflow_preflight.py:136-141`). Callers' pins keep today's rule.
- (b) *A call back into the same repo at a commit that exists only on the laptop is read from the
  laptop.* Example: before the release branch is pushed, `env-up.yml` names C1, which GitHub has
  never seen; the checker asks GitHub for it (`:1378-1387`), gets nothing, and the pre-push hook
  refuses the push. Proposal: read the file from the local clone when the commit is there. A
  commit found neither locally nor on GitHub still fails.

Recommendation: yes to both, (a) only with the own-repo condition. Alternative: none found inside
the ruled form (1.2).

**Answer (owner, 2026-12-12): yes to both.** (a) A repo may name its own verifier for pins back
into itself; the checker skips the tag rule for those pins only, prints how many it skipped and
which command covers them, refuses if that command is not in the local gate, and accepts the
setting only from the repo the pins point into. (b) A pin back into the same repo at a commit that
exists only in the local clone is read from the clone; a commit found neither locally nor on
GitHub still fails.

**Amendment (owner, 2026-12-13, fleet spec `2026-12-13-preflight-run-verifier.md` 0a Q1 yes, Q2 A):**
in (a), "refuses if that command is not in the local gate" became "runs that command and refuses
unless it exits 0 and prints `own-pins-examined: N` with N equal to lint's count of deferred own
pins". Whether the verifier is part of the local gate is no longer checked. The rest of (a) and
all of (b) stand.

**Q3. What does a PR write when it adds a new inner call?** Example: a PR adds `actions/foo` and a
wrapper workflow that calls it. Tag form fails the checker; a SHA with `# v7.1.0` fails R3 because
`actions/foo` does not exist at v7.1.0.

*Premise corrected in rev 8 (critic-rev7 F1; the answer X stands).* As first written and built,
that last sentence was false when the SHA is the tag's own commit T. The check compared P at S
with P at the release commit by diff, and a path absent at both ends never shows in a diff, so
`actions/foo@<T>  # v7.1.0` passed `--check`, `--check --expect` and the stamp ("kept"), and
preflight sees a comment that matches the tag's commit. Measured on today's code with the test
helpers (workspace scratch, `.scratch/sha-stamp/r7probe/runs/probe.out`: every run exits 0). It
is the line a PR gets by copying a sibling call and changing the target's name, since after the
migration every own ref on `main` names T. R3(a)'s existence clause (1.1, 5.1a) makes the
sentence true, and case 25 holds it; until unit B1b is built, CI does not enforce Q3-X for that
one form.

- **X (recommended). That PR is the release PR.** Feature commit(s) first, then
  `make release-stamp VERSION=<next>`; round 1 pins the new call to the feature commit, where the
  action exists. No new ref state. This is how v6.6.0 landed (`36a302a` added the action, its
  wrapper and env-up's call together, VERIFIED), and it is what preflight's next-version rule
  already assumes. Needs Q1-A.
- **Y. A placeholder ref** (`@0000...0  # unreleased`) allowed between releases and refused at the
  gate. Lets the feature land without a release; costs a third preflight change and a ref on `main`
  that cannot run.

A new call to a target that already exists at the current tag needs neither: run
`stamp_version.py <current version>` and it writes the tag's commit.

The same answer covers a PR that changes a callee's inputs together with its caller. Example:
`repos-secrets.yml` gains a required input and `env-up.yml` passes it. Preflight reads the callee
at the old S and fails, exactly as it does today with the tag, so that PR is also the release PR.

**Answer (owner, 2026-12-12): X.** A PR that adds a new inner call, or that changes a callee's
inputs together with its caller, is the release PR: its feature commits come first, then
`make release-stamp VERSION=<next>`, and round 1 pins the new call to the feature commit. No
placeholder ref is allowed on `main`.

**Q4. Unit B, the 30 checkouts: in this release or later?** Example: a caller pins `env-up.yml` by
SHA. Six of its seven nested workflows, and env-up itself, then fetch their scripts at the *tag
name* (`env-up.yml:168,220,414`; one checkout in each `repos-*.yml` and in
`cloud-run-domain-mapping.yml`, VERIFIED counts). Without Unit B the caller's SHA pin fixes the YAML
but not the scripts that YAML runs.

- **Include (recommended).** Same stamp, same round, one more env line; the first stamped release
  then means what a reader thinks it means.
- **Defer.** Smaller first release. The docs and release notes must then say plainly that tag-name
  checkouts in 14 workflows are protected by repository settings only (section 3).
- **Use the run's own identity token instead of a stamp.** `service-alerts.yml` already does this:
  it reads the exact commit of the running workflow file from the OIDC token and checks out that
  commit (`service-alerts.yml:12-14,180-181`, VERIFIED). No stamp and no assumption about what the
  scripts read. Not recommended: 10 of the 18 workflows do not ask for `id-token: write` today
  (VERIFIED by grep), so every caller of those would have to grant a new permission, and a new
  permission is a major release by this repo's own rule (`README.md:200-201`).

**Answer (owner, 2026-12-12): include.** Unit B ships in the first stamped release: the same stamp
and round write `WORKFLOW_SOURCE_SHA` for all 30 own checkouts, so a caller's SHA pin fixes both
the YAML and the scripts it checks out.

**Q5. Add a branch ruleset that blocks creating branches named like a release tag. Recommended
now, before anything else in this plan.** **Answer (owner, 2026-12-12): yes. The ruleset is applied
as id 29360578 and proven by a refused probe push.** Example: someone with write access pushes a branch called
`v7.1.0`. What is known:

- *Checkouts:* `actions/checkout` resolves a bare ref to a branch first, then a tag
  (`src/ref-helper.ts:53-58`, VERIFIED on its `main`; the pinned release is assumed the same,
  [unverified]). A writer who creates a branch `v7.1.0` changes what 16 checkout steps in 14
  workflows run, for callers on every release, today. The tag ruleset does not stop it. The 4
  release-flow workflows fail closed on their tree check.
- *Nested workflow calls (7):* GitHub documents that the tag wins (research note 2026-12-12; the
  page was not re-fetched here).
- *Action calls (4):* tag wins per community reports only; not confirmed.

This protects old and new releases alike until Unit B ships, and old releases for good.

Pattern: `refs/heads/v[0-9]*`, a branch whose name starts with `v` and a digit. It covers `v7.1.0`
and the old `v1` alias, and leaves `release/v3` and ordinary branches such as `validate-x` alone.
Cost: a working branch may not start with `v` plus a digit (use `fix/v7-...`). No such branch
exists today (VERIFIED: `git ls-remote origin 'refs/heads/v*'` lists none). If the ruleset engine
rejects the `[0-9]` class [unverified], fall back to `refs/heads/v*`, which blocks every branch
starting with `v`. Bypass list: none, the same as the tag ruleset, so admins are bound too. The
payload mirrors the existing tag ruleset as read back from the API; the rule type `creation` is
[unverified] until the read-back below.

Create it (full form, then short; both do the same):

```bash
gh api -X POST repos/Just-Git-Dev/reusable-workflows/rulesets --input - <<'JSON'
{"name":"no branches named like a release tag","target":"branch","enforcement":"active",
 "bypass_actors":[],
 "conditions":{"ref_name":{"include":["refs/heads/v[0-9]*"],"exclude":[]}},
 "rules":[{"type":"creation"}]}
JSON
```

```bash
gh api -X POST repos/Just-Git-Dev/reusable-workflows/rulesets -f name='no branches named like a release tag' -f target=branch -f enforcement=active -f 'conditions[ref_name][include][]=refs/heads/v[0-9]*' -f 'conditions[ref_name][exclude][]' -f 'rules[][type]=creation'
```

Read it back (expect one line: active, that pattern, `["creation"]`, bypass `[]`):

```bash
gh api repos/Just-Git-Dev/reusable-workflows/rulesets --jq '.[] | select(.target=="branch") | .id' | xargs -I{} gh api repos/Just-Git-Dev/reusable-workflows/rulesets/{} --jq '[.enforcement, .conditions.ref_name.include, [.rules[].type], .bypass_actors] | @json'
```

Then prove it bites. This push must be refused; if it is accepted, the rule is wrong and the second
line removes the probe (a branch, unlike a tag, can be deleted):

```bash
git push origin origin/main:refs/heads/v0.0.0-probe
git push origin :refs/heads/v0.0.0-probe
```

Do not confirm with `git ls-remote --heads origin 'v*'`: that pattern matches the end of a ref
name, so it lists `refs/heads/release/v3` and looks like a hit.

**Q6. Release cadence: when is the tag cut, and what happens in between?** Two parts.

- *(a) The first one.* Converting `main` changes no tag. Example: a caller on v7.1.0 keeps
  tag-name inner calls and checkouts until a tag cut after this work exists. Recommendation: cut
  **v7.1.1** straight after the build lands as the first live run; it carries the 12 commits since v7.1.0 and the release gate numbers it (likely a minor).
- *(b) Every release: the tag is cut in the same sitting as the merge, and until it is, CI holds
  PRs that change released code.* Example: v7.1.1 is stamped on `main` but not yet tagged, and a
  PR edits `scripts/repos_plan.py`. With no tag, R3 compares against `HEAD`, so that PR's required
  check fails until the tag is cut (or the PR carries a new stamp). PRs that touch only docs, tests
  or plans pass. This reverses the promise in `ci.yml:175-178` for that window. Cutting the tag
  does not re-run a held PR's checks: afterwards press "Update branch" or re-run the check on each
  held PR, and it turns green. Recommendation: yes. Alternative: in the window, compare each ref
  against the commit that wrote it instead of `HEAD`; unrelated PRs never fail, drift is found
  only at the gate, and the check needs a history search per ref.

**Answer (owner, 2026-12-12): yes to both, (a) amended the same day.** (a) The first stamped
release is cut straight after the build lands, as the first live run. `main` already holds 12
unreleased commits since v7.1.0 (the Deploy-wait fix, the unadopted preconditions helper and
more), so "nothing else in it" cannot hold; the owner chose one release that carries everything,
numbered by the release gate (likely a minor, e.g. v7.2.0), over cutting an unstamped release
first. The owner also pre-approved (/away, 2026-12-12): squash-merge the build PR on critic SHIP
and all checks green, and run the release steps (merge the release PR with a merge commit, then
dispatch `release.yml`). (b) Every release is tagged in the same sitting as
its merge; until the tag exists, CI holds PRs that change released code (docs, tests and plans
pass), and each held PR is updated or re-run after the tag is cut.

**Q7. Should the release workflow be able to cut a backport?** Example: a caller still on the v3
line needs one fix without the v6 input changes, so v3.8.3 is cut from the `release/v3` branch.
Today `release.yml` can only tag `main` (`release.yml:60`, on `release/v3` too), so v3.8.2 was cut
by hand (INFERRED from its release author and the run list) and skipped the gate; with immutable
tags a bad hand-cut tag can never be corrected. Recommendation: yes, add a `branch` input, default
`main`, accepting only `main` or `release/v<N>`.

Stated default, not a question: the `release/v3` line stays on tag-form inner calls, protected by
the tag ruleset and Q5. The mechanism is ported there only if a v3.8.3 is actually needed. Say so
if you want it ported now.

**Answer (owner, 2026-12-12): yes.** `release.yml` gains a `branch` input, default `main`, that
accepts only `main` or `release/v<N>`, so a backport goes through the release gate. The stated
default stands: `release/v3` keeps tag-form inner calls until a v3.8.3 is actually needed.

**Q8. Tighten this repo's zizmor policy for own refs from "any ref" to "hash"** (`zizmor.yml:13-16`,
fleet ruling 2). Example: someone hand-types `check-release-gate@v7.1.1` into a workflow; today
zizmor accepts it and only the pin checker objects, afterwards both do. Supersedes that ruling for
this repo's own files only, and the comment in `zizmor.yml` that cites the ruling is rewritten to
say so. Recommendation: yes.

**Answer (owner, 2026-12-12): yes.** This repo's `zizmor.yml` policy for its own refs becomes
"hash", superseding fleet ruling 2 for this repo's own files only; the comment that cites the
ruling is rewritten to say so.

**Answer (owner, 2026-12-12): release it as a minor, v7.2.0.** This was asked knowing that the GAR
probe fix ccc9171 changes a destructive path: for a locked image repo, v7.1.0's cleanup failed and
deleted nothing, while v7.2.0 deletes untagged manifests in the documented degraded mode and passes
with warnings (critic-rev5 finding 1). The owner accepts this as a minor; the release notes must
state it plainly.

*Premise corrected, 2026-12-12 (rev 8, critic-rev7 F2; for the owner's information, Q9 is not
asked again).* "Passes with warnings" holds only when `cleanup_latest_tag` is false or
`immutable_tags_policy` is `unlock`. With the default inputs the v7.2.0 run deletes the untagged
manifests and then still fails, at "Clean up stranded :latest tag". "More is deleted than under
v7.1.0", the part that bears on the version number, is unchanged.

**Q9 (rev 5, answered above). Is the first stamped release v7.2.0?** This is the owner's by an earlier
ruling, not a new doubt: the workflow-contract plan left the release type of the GAR probe fix
(`ccc9171`) to the owner "at release time", with patch recommended
(`plans/2026-12-11-workflow-contract.md:1166`, `:1716`, `:2131`; `DECISIONS.md` 2026-12-11 "GAR
permission probe" says the same).

Two cases change, both traced in `cleanup-gar-images.yml` (VERIFIED by reading both versions, for
rev 6 and rev 7, critic-rev5 finding 1 and critic-rev6 F2; read, not run). In both, `dry_run` is
false and the permission check answers 403 with the permission named in its error text. v7.1.0
greps the answer's text for the permission name (`:794` at v7.1.0) and records `can_update=true`;
the fix (`ccc9171`) takes only a 200 that lists the permission as a grant (`:801-806` at HEAD) and
records `can_update=false`.

*Case 1, the image repo is locked (`immutable=true`): more is deleted; the run turns green only
without the `:latest` cleanup or under policy `unlock`.*

- **v7.1.0: red, nothing deleted.** "Unlock immutable tags" runs `gcloud ... update`, gets the 403
  and fails (`:831-838` at v7.1.0, `:840-847` at HEAD; neither version has a
  `continue-on-error`). "Execute deletions" has `if: inputs.dry_run == false` with no status
  function (`:840-842` at v7.1.0, `:849-851` at HEAD), which GitHub reads as "and every earlier
  step succeeded", so it is skipped.
- **With the fix: untagged manifests deleted; still red with the default inputs, green with
  warnings otherwise.** The run takes the degraded branch (`:817-827` at HEAD): it deletes
  UNTAGGED manifests and skips every tagged image. Then "Clean up stranded :latest tag" runs
  (`:988-990` at HEAD; its input `cleanup_latest_tag` defaults to true, `:121-141`). Under policy
  `enforce` (the default, `:147-158`), or `preserve` on a locked repo (`:1004`), the step
  refuses to run in degraded mode: it exits 1 at `:1016-1025` at HEAD, before it lists any
  package (`:1030`), so the run is red whether or not a `:latest` exists (rev 9, critic-rev8
  F5; "`:latest` cannot be removed" is the step's own error text, `:1018-1022`, not a test it
  makes). The run passes
  with warnings only when `cleanup_latest_tag` is false or `immutable_tags_policy` is `unlock`.
  At v7.1.0 the same step (`:979-981` at v7.1.0) was skipped by its bare `if:` after the failed
  unlock (critic-rev7 F2, re-read for rev 8).

*Case 2, the repo is unlocked (`immutable=false`) and `immutable_tags_policy` is `enforce`: the
same images are deleted, and red turns green.*

- **v7.1.0: red after a full sweep.** There is nothing to unlock, so "Unlock immutable tags" is
  skipped and "Execute deletions" runs in full. "Ensure immutable-tag end-state" then passes its
  permission gate (`:1104-1106` at v7.1.0), tries to lock with `update --immutable-tags || true`
  (`:1109-1110`), reads the state back as not locked, prints "FAILED TO LOCK" and exits 1
  (`:1127-1131`).
- **With the fix: green with warnings.** The probe warns that the repo will be left unlocked
  (`:829-838` at HEAD), the sweep runs the same, and the end-state step stops at its permission
  gate with a notice and exit 0 (`:1113-1116` at HEAD).

So for case 1's callers **more is deleted than under v7.1.0**. With the default inputs their run
stays red (it now fails later, after the untagged sweep) and it turns green only with
`cleanup_latest_tag: false` or policy `unlock`. For case 2's callers the same images are deleted
and only the colour changes, which does not bear on the version number. Case 1 is the documented
degraded mode, and the same path a refusal whose text does not name the permission already took
under v7.1.0. The owner's answer above was given on case 1's premise as rev 7 stated it; the note
under the answer records the correction.

`retire-gar-packages.yml`, traced for rev 7 in the locked case (its probe runs only on a locked
repo, `:245-246` at HEAD, and it has no degraded mode): deletion is **equal**, nothing in either
version, and both runs are red. v7.1.0 records `can_update=true` (`:251-252` at v7.1.0), "Unlock
immutable tags" fails on the 403 (`:268-275`) and "Execute retirement" is skipped (`:277-279`,
the same bare `if:`). The fix records `can_update=false` and exits 1 in the probe step itself
(`:266-275` at HEAD), so neither later step runs. Only the failing step and its message change.

- **Yes, v7.2.0 (recommended, and the owner's answer).** The fix makes a refused check behave as
  the docs already say a refusal behaves, at the price stated above: untagged manifests go where
  v7.1.0 failed and deleted nothing, and the release note says so in words (section 8, item 6).
  Everything else in the release is additive (section 0.7), and it matches the "likely a minor,
  e.g. v7.2.0" in the Q6 answer.
- **No, v8.0.0.** Read the README rule literally: any behaviour change on a destructive path is
  a major. Cost: every caller's Dependabot PR shows a major bump for a release that needs no change
  from them.

Answered; it no longer holds any step of section 8.3. Had the answer been v8.0.0, the release
branch would have been re-stamped with `make release-stamp VERSION=v8.0.0` (two more commits).

---

## 3. Threat model

| # | Threat | Today | After Unit A | After Unit A + B |
|---|---|---|---|---|
| T1 | `vN` tag moved or deleted | tag ruleset 29344566 (active, VERIFIED) | inner calls fixed; checkouts still follow the tag | fixed in code |
| T2 | A branch named `vN` | **open for 16 checkout steps** (branch wins); nested workflow calls safe (documented); action calls likely safe | same 16 steps open | fixed in code; Q5 for old releases |
| T3 | An admin switches the ruleset off | nothing | inner calls hold; checkouts do not | holds |
| T4 | A hand-edited or hostile S | n/a | R2 + R3 at the gate and on PRs | same |
| T5 | Dependabot re-points S | n/a | checker fails a comment that differs from the stamp | same |

Limits, stated plainly:

- **Immutable releases are not retroactive.** v3.8.2 reads `immutable: false` (VERIFIED); v7.1.0
  and v7.0.0 read the same (reported by the coordinating session, not re-read here).
- **Releases up to v7.1.0 keep tag-form inner calls and tag-name checkouts for good.** Callers on
  them are protected by settings (tag ruleset, Q5) only. The fix for a caller is to move up.
- **Not covered by this plan:** third-party actions (already SHA-pinned), a compromise of `main`
  itself, and `release/v3` (Q7 default).

---

## 4. Documentation phase (before any test or code)

1. `README.md` "Cutting a release" (`:207-240`): `make release-stamp`, why several commits, merge by
   merge commit, update by merge only, cut the tag straight after, what the gate checks, what to do
   on drift, and that a PR adding a new inner call carries the stamp (Q3).
2. `README.md` Versioning: "What a pin covers", per the outcome of Q4, including what older
   releases do not cover; how a caller SHA-pins.
3. `docs/release-flow.md:327-334`: the checkout is by stamped SHA; the tree check stays.
4. `docs/env-up.md:84-93`, `:466-468`: nested refs are SHA + comment; assertion 16 reworded.
5. `docs/repos-register-check.md:34` and any other page saying "checks this repo out at its own
   release tag" (`docs/MIGRATION-v4.md` to check): now the stamped commit.
6. `AGENTS.md`: never hand-edit an own ref or `WORKFLOW_SOURCE_SHA`; Dependabot ignores them.
7. `ci.yml:175-178` comment and the `release.yml` header: the window rule (Q6b). These are comments
   in CI files, edited by the wave-3 owner of those files.
8. `DECISIONS.md` via `decisions add`: one entry naming what is superseded (1.7), the answers to
   Q1 to Q8 as full sentences, the rejected alternatives (5.8). The 2026-12-12 ruling entry is on
   `todo/release-wait`: merge that first or cite it by title. `TODO.md`: Q7 default; Unit B if deferred.
9. (rev 9, critic-rev8 F1; done by unit B1b, ahead of case 25.) `README.md` "What the gate
   checks" (`:268-272`), item (3) (`:270-272`): beside "the tree at the SHA is the release's
   tree", add "and the called workflow or action exists at that SHA". As it stands the
   sentence is satisfied by a target that is absent at both ends. The same refinement goes
   into the decision log: B1b's entry names the sentence at `DECISIONS.md:206` ("the comment
   now means byte-identical to vN") and says what it adds, byte-identical and present.
10. A fresh agent reviews the docs against the sources (`doc-review`) before the owner sees
    them.

---

## 5. Design detail

**5.1 Stamp** (`scripts/stamp_version.py <vN>`, one round per run, makes no commit).

1. Today's sweep: `WORKFLOW_VERSION`, `RELEASE_FLOW_TREE`, doc pins (docs only, tag form).
2. Parse every own `uses:` ref in the published workflows, in tag or SHA form, and every
   `WORKFLOW_SOURCE_SHA`. Build the graph file -> target; a cycle is an error.
3. Anchor: tag `vN` if it exists (then S = the tag's commit: migration, re-stamp of a released
   version, a new call to an existing target). Otherwise `HEAD`.
4. Targets first. A ref is **valid** when it is in SHA form, its comment is vN, and R2 and R3 hold
   against the anchor. Valid includes R3(a)'s existence clause (rev 8), so `@<T>  # vN` naming a
   target added after T is invalid and falls under 4a's refusal, in SHA form as in tag form.
   The two anchors differ in what else is asked (rev 5, section 0.2):
   - (4a) **Anchor is tag `vN`, commit T.** The working tree is not consulted: a `vN` ref promises
     the callee as released, not as edited since. Valid: kept. Invalid and the target exists at T:
     written as `@<T>  # vN`. One round, never pending. Invalid and the target does **not** exist
     at T (an action or workflow added after the tag): the run is **refused as a whole**. It
     collects every such ref first, then aborts before writing any file (no workflow, no doc
     pin, not even the refs it could have written) and before printing any per-item line
     that reports a change (today's `source`, `pinned`, `wrote` and `bumped` lines,
     `stamp_version.py:558,584,590,600`; step 2 prints its `source` line ahead of step 3 today,
     so the refusal check has to come before that too), and exits 1. The message names
     **every** new target, not only the first, and names Q3-X: "new since vN; it ships with
     the next release: `make release-stamp VERSION=<next>`". That sentence comes from one
     module-level helper, so that 5.1a's `--check` message reuses the same words (rev 9);
     `<next>` is printed as written, like `<vN>` in the report's header line (`:673`), because
     the script cannot know the next release's number. This is the cycle check's pattern
     (`stamp_version.py:527`, which stops the run ahead of the first write at `:589`), and it is
     what keeps `make release-stamp` clean: the target leaves on a non-zero exit before its
     `git add -A` (`Makefile:147-148`), so a partial write would stay behind as a dirty tree for
     the next run. Another round could not help, so it must not ask for one.
     *Why 4a is safe without the working-tree comparison:* every ref it writes carries `# vN` for
     a vN that is **already tagged**, and no later release can keep such a ref. The next stamp
     sets each file's `WORKFLOW_VERSION` to vN+1, so a `# vN` ref is no longer valid and is
     rewritten; one left behind by hand fails R1 under `--check` (`stamp_version.py:635`); and
     the release gate is always anchored on `HEAD`, never on an old tag, because `release.yml`
     refuses an existing tag (`:97-104`) before the gate runs (`:111-114`) and the anchor falls
     back to `HEAD` when the tag is absent (`stamp_version.py:448-449`). Held by case 24.
   - (4b) **Anchor is `HEAD`** (no tag yet). A ref to a workflow is valid only if that workflow's
     text at S also equals its final text in this round. Valid: kept. Invalid with a target whose
     final text equals `HEAD`'s: written as `@<HEAD>  # vN`. Otherwise left, counted **pending**.
5. Print stamped, kept, pending. Pending > 0 prints the next step.

`make release-stamp VERSION=vN` runs rounds with a commit between (`release: stamp vN (round k)`),
stops at zero pending, gives up after 5, then runs `--check --expect vN`.

**5.1a The existence clause of R3(a) (rev 8; placement and message made exact in rev 9).** It
lives in `Gate._problem` (`stamp_version.py:469-491`), **after the R2 checks and before the
diff**: after the anchor resolves (`:470-471`), the SHA is a commit (`:472-473`) and the
ancestry test (`:474-478`), and ahead of the `git diff` at `:479`. When `target` is set and
`exists_at(root, sha, target)` (`:409-410`) is false, it returns one of two messages, chosen
by whether the target exists at the anchor:

- *`HEAD` anchor, or a tag anchor whose commit T has the target* (S is older than the commit
  that added it): `<target> does not exist at <sha> (R3a)` followed by `hint()` (`:456-460`),
  as the other R3 messages are. Under a tag that hint is the remedy: a re-stamp of vN writes
  `@<T>  # vN` (rule 4a).
- *Tag anchor, and the target is absent at T too* (the line of Q3's premise note, a call to
  something added after the tag): exactly
  ``<target> does not exist at <sha> (R3a); new since <vN>; it ships with the next release: `make release-stamp VERSION=<next>` ``
  with `<vN>` the version and `<next>` printed as written. The part after "(R3a); " is rule
  4a's sentence, from the helper unit B1 adds (5.1, 4a), and `hint()` is not appended. Under a
  tag `hint()` says "the pin must match that tree" (`:458`), which is no remedy here: no pin
  at T can name a target added after T, and the contributor would reach the next-release
  advice only by running the stamp into 4a's refusal (critic-rev8 F4; the wording before this
  change is measured in `.scratch/sha-stamp/r8probe/runs/probe-patched.out`, run A1).

The split on "exists at T" is rev 9's own; the critic's F4 said "under a tag anchor". A target
that is in vN but missing at an older S is not new since vN, so 4a's sentence would be false
for it (case 25(iv) holds this half, 25(i) the other).

*Why the order is stated.* With the clause ahead of the R2 checks every existing test still
passes (critic, `r8probe` variant `early`), but an unknown SHA on a ref with a target is then
reported as "does not exist at `<sha>` (R3a)" instead of "not a commit in this repository's
history (R2)". Case 25(iii) holds the order for the "is a commit" check.

`check()` and the sweep's keep test both go through `Gate.problem`, so `--check`,
`--check --expect` and the stamp enforce the clause together; until now only the writer asked
(`:575`), and only before writing. A path-less pin (`WORKFLOW_SOURCE_SHA`, `target` is None) is
not affected. The existing case at `tests/run_stamp_tests.py:781-789` asserts
`make release-stamp` in the `--check` output (`:787`) and must stay green. Its fixture is
untagged (`:759-764`, `:503-514`), so it reaches the unchanged `HEAD`-anchor `hint()`
(`stamp_version.py:459-460`), which names the command; so do the report's header line
(`:673`) and the tag-anchor sentence above. Two things this does **not** change:

- *The 4a invariant.* A ref it now refuses carried `# vN` in any case, and the vN+1 sweep,
  anchored on `HEAD` where the target exists, rewrites it.
- *v7.2.0 and the migration.* All 11 live targets exist at v7.1.0 (11 of 11 by
  `git cat-file -e v7.1.0:<target>`, rev 8), so unit B2's expected report and the release rounds
  are as measured in section 0.4. For `--check` this is now **measured** (rev 9; the critic's
  run in a clone of this branch at `bfd21a6` with the clause after the R2 checks,
  `.scratch/sha-stamp/r8probe/runs/clone-check-patched.out`): exit 0, "examined 11 inner refs,
  30 checkouts"; and `--check --expect v7.1.0` is byte-identical to the unpatched run (`cmp`
  of `clone-checkexp-*.out`, repeated for rev 9), the 7 tag-form `env-up.yml` refs that B2
  writes. The exit code is the critic's report; the saved output, read for rev 9, ends on the
  success line. The stamp rounds stay INFERRED from the count of 11: not re-run with the
  clause.

**5.2 Check.** `--check`: R1; S resolves; R2; R3 against tag `vN` if present, else `HEAD`,
including that P exists at S; every
checkout of this repo uses `ref: ${{ env.WORKFLOW_SOURCE_SHA }}`. Prints "examined K inner refs, M
checkouts" and fails on zero. The checkout detector is the literal
`repository: Just-Git-Dev/reusable-workflows` (30 of 30 today). `service-alerts.yml` is outside it
on purpose: its checkout takes the repo and commit from the run's identity token
(`service-alerts.yml:180-181`), which is already an exact commit. Shallow clone or missing object: CANNOT-VERIFY, exit 1, naming
`git fetch --unshallow --tags`. With no tag, a failure caused by a PR's own change says so: "vN is
stamped but not tagged; this PR changes <path>; cut the release or re-stamp in this PR". `--expect`
also requires nothing pending and no tag form.

**5.3 Unit B.** Each workflow that checks this repo out gets
`WORKFLOW_SOURCE_SHA: <S>  # vN` beside `WORKFLOW_VERSION`, stamped in round 1 (S0), and its
checkout steps read it. The code it fetches is the tree at S0, which differs from the release only
in files the stamp wrote. That is only safe while nothing run from the checkout reads this repo's
own workflow or doc files, so it is held by a **guard test** (section 6, case 19), not by a one-off
look: the test fails when a script on a checkout path refers to any file the stamp rewrites
(the test takes that list from the stamp itself, `stamp_version.py:174-187`, so `README.md` and
`AGENTS.md` are covered as well as `docs/` and the workflows), unless the line is on a short list
with a reason. Evidence today: no such reference in
`scripts/repos_*.py`, `deploy_env_lint.py`, `env_secret_rule.py` (grep, 0 hits); the release-flow
CLI mentions `.github/workflows` in 5 files, which the critic read as the caller's files
(`guard.py:18`, `ci.py:86`; not re-read for this plan), so those lines start on the list.
`RELEASE_FLOW_TREE` stays as a second check.

**5.4 `check_pinned_actions.py`** (text). Own ref passes only as `@<40 lowercase hex>` + `# vX.Y.Z`
equal to the file's `WORKFLOW_VERSION`. Fails: tag form, branch, short SHA, no comment, another
version, an own ref in a file with no stamp. It cannot know whether S is real; the message points
at `make version-sweep`.

**5.5 CI, release, config.** `ci.yml` `version-sweep` job checks out with `fetch-depth: 0` (shallow
today, `ci.yml:171-173`). `release.yml`: `branch` input (Q7); `version` and `branch` reach `run:`
through `env` (today `version` is spliced in, `release.yml:66,74,85,99`); gate command unchanged;
a read-back step after the push (`compare/<S>...<tag>`, prints how many S it examined).
`.github/dependabot.yml`: the `ignore`. `zizmor.yml`: per Q8.

**5.6 Fleet-tool unit (Q2), requirements only; the design belongs to the tool's owner.**
Acceptance: (1) in a repo with `self_callee` and a named verifier, an own SHA pin whose comment tag
points elsewhere, or does not exist yet, passes `lint` and `calls`, and the output states how many
pins were deferred; (2) the same pin in a repo without that config still fails; (3) a pin into
another repo is unchanged; (4) an own callee at a local-only SHA is read locally; (5) a `self_callee.repo` that is not the
clone's own repo (origin URL, or `GITHUB_REPOSITORY`) is a config error, so a caller cannot claim
the deferral for its pins of this repo; (6) a named verifier that is missing from the local gate
fails; (7) an own SHA found neither locally nor on GitHub fails.

*Amendment (owner, 2026-12-13), item (6):* a named verifier that exits non-zero, times out, cannot
be started or reports a different pin count fails `lint` and `calls` (`VERIFIER_FAILED`); whether
it is part of the local gate is not checked.

Order matters in this repo: today's loader rejects unknown config keys
(`workflow_preflight.py:43-45`, `:136-141`), so the new key may be added to
`.workflow-preflight.json` only in the same change that re-vendors the script (wave 3b).

**5.7 Delta if Q1-B.** `--check` without `--expect` tolerates pending refs while tag `vN` is
absent; the text checker accepts an older comment; the stamp may only write an S that is already on
`origin/<base>`, so a call to an action added in the same PR waits for a second PR.

**5.8 Rejected.** Pin to the previous release (the 2026-12-10 failure by construction). Two commits
with all refs at commit 1 (1.2). Keeping S when content is unchanged (SHAs drift apart and stop
being explainable). S = last commit that touched P (not checkable by a reader). An extra tag or
custom ref for C1. Local `./` refs (`docs/env-up.md:84-87`). A comment form preflight does not
parse (it then reports a missing comment). Verifying a tree hash after a tag checkout at all 30
sites (fails closed, but a moved name breaks every caller, and it needs a step per site).
Checking out at the OIDC `job_workflow_sha`, as `service-alerts.yml` does: exact and stamp-free,
but 10 of the 18 workflows would newly need `id-token: write` from every caller (Q4).

---

## 6. Test phase (red before any implementation)

Stamp tests build a throwaway git repo: action `a`, `leaf.yml` calling `actions/a` and checking the
repo out, `top.yml` calling `leaf.yml`. Every git call scrubs `GIT_*` and turns `tag.annotate` off.
**Red** = fails today; cases marked *(missing function)* fail first on a missing name, which is
stated in the evidence. **Guard** = passes today and must keep passing.

`tests/run_stamp_tests.py` (the file exists, 371 lines; these cases are added to it):

1. `test_inner_ref_parses_both_forms` (red, missing function).
2. `test_round1_stamps_action_refs_to_head`: `leaf.yml` names the starting commit with `# vN`;
   `top.yml` untouched; pending is 1 (red, missing function).
3. `test_round2_points_workflow_refs_at_round1_commit`: `top.yml` names C1; `leaf.yml` is
   byte-identical to its C1 content (red, missing function).
4. `test_third_run_changes_nothing` (red, missing function).
5. `test_check_fails_when_runtime_code_drifted`: change `actions/a`, or any script, after stamping,
   no tag: fails, naming the path (red).
6. `test_check_ignores_drift_in_the_non_runtime_list` (guard: today's `--check` does not look at
   SHA refs at all, `stamp_version.py:47-51`, so it passes before and after).
7. `test_check_compares_against_the_tag_when_it_exists`: tag vN, then change `actions/a`: passes
   (guard, same reason); an S with other content fails (red).
8. `test_check_fails_when_sha_is_not_an_ancestor`, `test_check_fails_on_unknown_sha` (red).
9. `test_shallow_clone_is_cannot_verify` (red).
10. `test_expect_fails_on_pending_or_tag_form` (red).
11. `test_restamp_of_released_version_uses_the_tag_commit` (red, missing function).
12. `test_cycle_is_an_error` (red, missing function).
13. `test_new_inner_call_is_pinned_to_the_feature_commit`: a commit adds action `b` and a wrapper;
    the rounds pin the wrapper to that commit; `--check` passes (red, missing function).
14. `test_new_inner_call_without_a_stamp_fails_with_the_reason`: the same feature commit alone
    fails, and the message names `make release-stamp` (red).
15. `test_window_message_names_the_changed_path` (red).
16. `test_source_sha_is_stamped_in_round1` and `test_tag_checkout_of_own_repo_fails_check` (red).
17. `test_doc_pins_stay_tag_form` (guard).
18. `test_repo_is_internally_consistent`: 11 inner refs and 30 checkouts examined (red until
    wave 4, not wave 3).
19. `test_checkout_scripts_do_not_read_stamped_files` (guard). For each of the 30 detected
    checkouts it reads that step's own `path:` (the names follow no single scheme: `.repos-src`,
    `.release-flow-src`, `.rw-env-secret-rule` and others), collects the files the workflow runs
    from under it, whole directories and sibling imports included, and requires at least one file
    for every checkout. It prints "examined 30 checkouts, F files". It fails when a collected file
    refers to anything in the stamp's own rewrite list (`doc_files()` plus the published workflows,
    `stamp_version.py:174-187`: `docs/*.md`, `README.md`, `AGENTS.md`, `.github/workflows/*.yml`)
    outside the reasoned list. Proven able to fail with a fixture script that does.

Rev 5 cases (wave 4b, unit B1; each fixture stamps and tags vN first, then edits `leaf.yml` in a
later commit, which is the state the build hit):

20. `test_tag_anchor_writes_the_tag_commit_when_the_callee_drifted`: `top.yml`'s ref is put back
    in tag form; one stamp run writes T with `# vN`, reports pending 0, and `--check` passes
    (red today: pending 1; the live tree shows "pending 7").
21. `test_tag_anchor_keeps_a_valid_ref_when_the_callee_drifted`: the ref already names T; the run
    reports it kept, pending 0, and writes no file (red today: reported pending).
22. `test_tag_anchor_new_target_fails_and_names_the_next_release`: one commit after the tag adds
    two actions, `b` and `c`, and a new caller `wrap.yml` (`WRAP_PATH`, the shape of
    `_feature_commit`, `tests/run_stamp_tests.py:759-764`) that calls both in **tag form**
    (`@vN`; the test must write that text itself: `wrap_text`, `:404`, which `_feature_commit`
    uses, writes a SHA, and that form is case 25's subject, not this one's). The same commit
    puts `top.yml`'s ref back in tag form, a ref the run could have written, so that a partial
    write would show. One stamp run for vN. Asserted: it exits 1; the output names
    `make release-stamp VERSION=`; it names both `actions/b` and `actions/c` (every new target,
    not the first); no output line says `pinned` or `wrote`; and `r.dirty()`
    (`git status --porcelain`, `:466-467`) is empty (rule 4a: the run aborts before writing any
    file). Red today: exit 0 with the refs reported pending, and `make release-stamp` would then
    loop five rounds (rev 5 measured pending 1 for a one-call fixture; this fixture's count is
    not measured).
23. `test_workflow_action_pins_are_swept_and_checked` (`tests/run_stamp_tests.py:159-171`,
    unit B3) is rewritten, not deleted: the 2026-10-21 RCA it guards ("a wrapper's pin of its
    action moves with the release and is checked") is now carried by the inner-ref scan, so it
    asserts that `parse_inner_ref` finds a SHA-form ref whose comment is the file's stamp in
    `sync-bundle-key.yml` and `rotate-external-secret.yml`, and that `--check` counts them.
    Case 11 (`test_restamp_of_released_version_uses_the_tag_commit`) stays as the guard for an
    unedited callee.
24. `test_tag_anchor_write_does_not_survive_the_next_release` (rev 6, unit B1; the invariant in
    rule 4a): after case 20's write of T with `# vN` is committed, the next version is stamped
    with `outs = rounds(r, ver=<vN+1>)` (`tests/run_stamp_tests.py:517-526`), where vN+1 is a
    patch bump of `VN` so that a prefix match would be caught. `rounds` stops on a clean tree,
    not on the report, so the test asserts the end state itself: every round exits 0 and
    `pending_of(outs[-1][1]) == 0` (`:475-477`). Then, over the `uses:` and
    `WORKFLOW_SOURCE_SHA` lines of every published workflow: none names T, and none matches
    `rf"#\s*{re.escape(VN)}\b"` (the whole version, so `# v1.0.1` is not caught when `VN` is
    `v1.0.0`). The round-1 report (`outs[0][1]`) says kept 0, and `--check --expect <vN+1>`
    exits 0. Its first half is case 20, so it is
    red today for case 20's reason; its second half is a guard, already true of the unmodified
    stamp in the clone (section 0.4: "stamped 22, kept 0" in round 1) but held by no test until
    now.
25. `test_sha_ref_to_a_target_absent_at_its_sha_is_not_a_pin` (rev 8, unit B1b; R3(a)'s
    existence clause, 5.1a). Four fixtures: (i) and (ii) from rev 8, (iii) and (iv) added in
    rev 9.
    - (i) Tag anchor. `r, c0, c1, c2 = stamped_repo()` (`tests/run_stamp_tests.py:503-514`), tag
      `VN` at c2 = T. One commit adds `actions/b/action.yml` and `WRAP_PATH` = `wrap_text(T)`,
      that is `actions/b@<T>  # vN`, a target absent at T. Asserted: `--check` exits 1 and its
      output names `actions/b` and "does not exist"; that output also contains "ships with the
      next release" and `make release-stamp VERSION=`, and does not contain "must match that
      tree" (rev 9, 5.1a's tag-anchor message; the `make release-stamp VERSION=` assertion is
      vacuous, the header line carries it, and "ships with the next release" is the real one);
      `--check --expect VN` exits 1; the stamp
      for `VN` exits 1 with case 22's refusal (it names `actions/b` and
      `make release-stamp VERSION=`, and prints no `pinned` or `wrote` line); afterwards
      `r.dirty()` is empty and `r.read(WRAP_PATH)` still equals `wrap_text(T)`. The stamp
      assertion needs units B1 **and** B1b: with the clause alone the stamp exits 0 with
      "stamped 0, kept 3, pending 1" (rev 9, measured by the critic,
      `.scratch/sha-stamp/r8probe/runs/probe-patched.out`, run A3).
    - (ii) `HEAD` anchor, no tag. `stamped_repo()`, then one commit writes `WRAP_PATH` =
      `wrap_text(c1).replace("actions/b@", "actions/zz@")`; `zz` exists in no commit. Asserted:
      `--check` exits 1 and its output names `actions/zz` and "does not exist". The stamp is not
      asserted here: under a `HEAD` anchor such a ref is reported pending and
      `make release-stamp` gives up after 5 rounds, which this plan leaves as it is.
    - Red today, measured (workspace scratch, `.scratch/sha-stamp/r7probe/runs/probe.out`): in
      fixtures (i) and (ii) `--check` exits 0, the stamp exits 0 with "stamped 0, kept 4, pending 0",
      and the tree stays clean. It stays red after unit B1 alone (INFERRED: 4a's "valid" still
      goes through the unchanged `Gate.problem`).
    - (iii) Placement guard (rev 9, critic-rev8 F2): an unknown SHA keeps its R2 label. The
      fixture of `test_check_fails_on_unknown_sha` (`tests/run_stamp_tests.py:669-678`):
      `stamped_repo(base_repo(), c0="d" * 40)`, so `leaf.yml` carries
      `actions/a@ddd…  # vN`, a ref **with** a target (`:379`), and a path-less
      `WORKFLOW_SOURCE_SHA` (`:373`). Asserted: `--check` exits non-zero; the output contains
      "not a commit in this repository's history (R2)"; and it does **not** contain "does not
      exist". The negative is the assertion that pins the order: the path-less line reports R2
      wherever the clause sits, so the positive alone also passes with the clause ahead of the
      R2 checks. A guard, not a red case: green today and green with the clause after the R2
      checks, red only with it ahead of them. Measured for rev 9 on the critic's three copies
      of the script (`.scratch/sha-stamp/r9probe/probe.out`): unpatched and after-R2 print two
      R2 lines and no "does not exist"; before-R2 prints "actions/a does not exist at ddd…
      (R3a)" for the `uses:` line. It holds the "is a commit" check only; that the clause also
      follows the ancestry test (`stamp_version.py:474-478`) is specified in 5.1a and held by
      25(v).
    - (v) Placement guard, ancestry half (adopted from critic-rev9 §C). `r = base_repo()`;
      `side = r.git("commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", "side")` (a
      commit on the empty tree: it resolves, is not an ancestor of HEAD, and has no `actions/a`);
      `stamped_repo(r, c0=side)`. Asserted: `--check` exits non-zero; its output contains "is not
      an ancestor of"; it does not contain "does not exist". A guard: green today and with the
      clause after `:474-478`, red with the clause anywhere before the ancestry test (measured,
      `.scratch/sha-stamp/r9critic/probe5.out`).
    - (iv) Tag anchor, target present at T but absent at the pinned S (rev 9; the other half
      of 5.1a's message rule). `stamped_repo()`, then one commit adds `actions/b/action.yml`
      and `WRAP_PATH` = `wrap_text(c2)`, and `VN` is tagged on that commit, T. Asserted:
      `--check` exits 1; its output contains "actions/b does not exist"; and it does **not**
      contain "ships with the next release" (the target is in vN, so the remedy is a re-stamp
      of vN, which `hint()` and the report's header line name). Red today on the second
      assertion only: the diff already fails this ref, with "actions/b at <c2> differs from
      tag vN" (measured for rev 9, `.scratch/sha-stamp/r9probe/probe4.out`; the same run with
      the critic's clause prints "actions/b does not exist at <c2> (R3a); tag vN is at <T> and
      the pin must match that tree", and today's stamp for vN writes `actions/b@<T>`). The
      stamp is not asserted here.

`tests/run_pinned_actions_tests.py` (fixture gains a `WORKFLOW_VERSION` line). Red: own SHA with
matching comment passes; own exact tag fails; own ref in a file with no stamp fails; a comment
newer than the stamp fails (the Dependabot guard); `.github/dependabot.yml` carries the ignore.
Guards: third-party cases; branch, partial tag, look-alike org.

Shape tests, all on the **raw line** (a YAML parser drops the comment), all red:
`tests/release_flow_workflows/test_workflow_shape.py:41-55` (own refs are SHA + comment = stamp),
`:222-231` (gate ref is `check-release-gate@<40 hex>` with comment = `release-plan.yml`'s stamp),
and its checkout assertions (ref is `WORKFLOW_SOURCE_SHA`); `tests/run_env_up_tests.py:566-577`;
`tests/run_rotate_external_tests.py:36`; `tests/run_sync_v4_tests.py:601`;
`tests/run_ensure_turnstile_tests.py` (exact line [unverified]);
`tests/release_flow_workflows/test_push_credentials.py` (`branch` input, both inputs through
`env`); the ci-gate tests (`fetch-depth: 0`).

Fleet-tool tests: the seven acceptance cases in 5.6, in the canonical repo.

---

## 7. Implementation phase (dispatcher waves, assuming Q1-A, Q3-X, Q4-include)

Every brief carries: never run `git checkout`, `restore`, `stash`, `reset` or `clean`; never commit
or push; never write a caller's name; large files by `grep -n` then offset reads. Return contract:
`STATUS / SUMMARY (<=15 lines) / FILES / RULINGS / TRAPS / QUESTIONS / EVIDENCE`. A `wip/`
checkpoint commit precedes each wave.

**Wave 0 (no agent in this repo).** Owner answers Q1 to Q8; runs the Q1 command; creates the Q5
ruleset (commands, read-back and probe are in Q5). The fleet-tool unit (5.6)
goes to the session that owns the canonical preflight; wave 3b re-vendors it here once it lands.

**Wave 1, docs.**

| Agent | Type | Owns |
|---|---|---|
| D1 | builder (docs) | `README.md`, `AGENTS.md` |
| D2 | builder (docs) | `docs/env-up.md`, `docs/release-flow.md`, `docs/repos-register-check.md`, `docs/MIGRATION-v4.md`, `docs/PLATFORM.md` |
| D3 | builder (docs) | `DECISIONS.md`, `TODO.md` |

Then one read-only `doc-review` agent.

**Wave 2, red tests.**

| Agent | Type | Owns |
|---|---|---|
| TS1 | builder (tests) | `tests/run_stamp_tests.py` (extend) |
| TS2 | builder (tests) | `tests/run_pinned_actions_tests.py` |
| TS3 | builder (tests) | the shape and wrapper test files listed in section 6, the ci-gate test file |

Gate: each red case fails for its stated reason; output kept in `.scratch/`; guards still pass.

**Wave 3, green.**

| Agent | Type | Owns |
|---|---|---|
| G1 | builder | `scripts/stamp_version.py` |
| G2 | builder | `scripts/check_pinned_actions.py`, `.github/dependabot.yml`, `zizmor.yml` (policy and its comment), `scripts/pin_gate_behaviour.sh` (only if its fixtures break) |
| G3 | builder | `.github/workflows/release.yml`, `.github/workflows/ci.yml`, `Makefile` |

Gate: the stamp and pin tests are green except case 18 and the shape tests, which wait for wave 4.

**Wave 3b, re-vendor (1 agent, only after the fleet-tool unit has landed in the canonical repo).**

| Agent | Type | Owns |
|---|---|---|
| V1 | builder | `scripts/workflow_preflight.py` (re-vendored with the skill's vendor script, never hand-edited), `.workflow-preflight.json` (the new `self_callee` key) |

Both files change together; the key without the new script makes `make preflight` fail outright.
The key's shape, as the fleet-tool unit reports it [unverified, not read for this plan]:
`{"self_callee": {"repo": "Just-Git-Dev/reusable-workflows", "version_file": "...", "verifier":
"make version-sweep"}}`. Wave 3b may ride the build PR or follow as its own squash PR. **It must be
on `main` before the release branch is cut** (rev 5; rev 4 said "before the first stamped
release"): it changes `scripts/workflow_preflight.py`, which is not on the non-runtime list
(`stamp_version.py:340-347`), so under R3(b) it has to be in S0's history, and the pre-push gate
needs it for the stamped commits (section 0.4). Waves 3, 4 and 4b do not need it: at migration S
is the tag's own commit, and today's preflight passes on that tree (VERIFIED, section 0.4).
Acceptance for V1, both in the clone of `rev5_dryrun.sh`: `lint` and `calls` pass in the migration
state and in the release state, and the release-state output says how many own pins it deferred.

*Amendment (owner, 2026-12-13), wave 3b acceptance:* the release-state output also states that the
verifier examined the same number ("N of N"); the clone of `rev5_dryrun.sh` must give the verifier
what it needs (full history and tags, the venv); and one more check is added: with the verifier
made to fail in that clone, `lint` and `calls` fail. Wave 3b's files also include
`.github/workflows/ci.yml` (the `lint` checkout gains `fetch-depth: 0`), `scripts/stamp_version.py`
(prints `own-pins-examined: N` on its pass path only) with `tests/run_stamp_tests.py`, and
`tests/run_ci_make_tests.py`.

**Wave 4, convert the workflows (3 agents, then one stamp run).** Hand edit, mechanical: add the
`WORKFLOW_SOURCE_SHA` key and switch each checkout's `ref:`. Guard test 19 must be green first.

| Agent | Owns (under `.github/workflows/`) |
|---|---|
| W1 | `release-drafts.yml`, `release-plan.yml`, `release-pr-check.yml`, `release-publish.yml` |
| W2 | the nine `repos-*.yml` |
| W3 | `env-up.yml`, `cloud-run-domain-mapping.yml`, `cloud-run-update.yml`, `deploy-cloud-run.yml`, `deploy-env-lint.yml` |

Then one agent runs `python3 scripts/stamp_version.py v7.1.0` (it writes the 11 refs and every
`WORKFLOW_SOURCE_SHA` to the v7.1.0 commit; no hand edit), then `make ci` with real exit codes.
`catalog.json` does not change (VERIFIED in the clone, section 0.4).

*State, rev 5:* done as `3ca5f58` and `e06c6ee`, except that the stamp wrote 22 of the 29 values
and left 7 pending (section 0). Wave 4b finishes it.

**Wave 4b (rev 5; B1b added in rev 8, its doc step and its dependence on B1 stated in rev 9),
close the gap. Five units in order, one agent each, a commit after each.**

| Unit | Type | Owns | Does |
|---|---|---|---|
| B0 | builder (docs) | `DECISIONS.md` (via `decisions add`), and any doc line that states the pending rule | Before the tests: the RCA entry for section 0.2 (symptom, root cause, why not caught: no fixture edited a callee after the tag, and section 6 never ran the stamp on the real tree before wave 4; fix; prevention: cases 20 to 22 and 24). Whether `docs/` or `AGENTS.md` restate step 4 is [unverified]: grep first, change only a line that is now wrong. |
| B1 | builder | `tests/run_stamp_tests.py` (cases 20 to 22 and 24), then `scripts/stamp_version.py` (`sweep` only, the two conditions at `:571-576`, plus one module-level helper, signature `(version) -> str`, that returns the refusal's "new since vN; it ships with the next release" sentence, rev 9) | Red first: the four cases fail for the stated reason (case 24 on its first half), output kept in scratch. Then rule 4a of 5.1, the abort before any write included. `check()` and `Gate` are not touched by this unit. |
| B1b | builder | In this order: `README.md` "What the gate checks" (`:268-272`, item (3) at `:270-272`); `tests/run_stamp_tests.py` (case 25); `scripts/stamp_version.py` (`Gate._problem` only, `:469-491`); one `DECISIONS.md` entry via `decisions add` | **Runs after B1 and depends on it (rev 9).** Case 25(i)'s stamp assertion is rule 4a's refusal, which is B1's: with the clause alone that stamp exits 0 with "pending 1" (measured, `.scratch/sha-stamp/r8probe/runs/probe-patched.out`, run A3), so if that one assertion is still red after the clause, the missing piece is B1, not this unit. **Doc first (rev 9, section 4 item 9):** README item (3) gains "the called workflow or action exists at that SHA". **Red next:** fixtures (i), (ii) and (iv) of case 25 fail for the stated reasons, output kept in scratch; (iii) and (v) are guards and are green before and after. **Then the clause of 5.1a:** one early return after the R2 checks (`:470-478`) and before the diff (`:479`), with 5.1a's two messages (B1's helper for the tag-anchor sentence, `hint()` otherwise). `check()` and `sweep` are not edited, both already call `Gate.problem`. The existing new-call case (`:781-789`) stays green. The entry carries the RCA: symptom, a ref to a target missing at its SHA passes `--check`, `--expect` and the stamp; root cause, R3(a) was specified and built as a diff, and absent equals absent; why not caught, no fixture pinned a target at a commit where it is absent while the diff was empty; fix; prevention, case 25. The entry also says that it **refines** the sentence at `DECISIONS.md:206` (entry of 2026-12-12, "Own inner calls and checkouts are SHA-stamped at release"), "the comment now means byte-identical to vN": byte-identical and present at that SHA. Before B2, so the migration stamp runs on the final checker. |
| B2 | builder (no hand edit) | `.github/workflows/env-up.yml`, through the stamp only | `python3 scripts/stamp_version.py v7.1.0`. Expected report: "stamped 7, kept 22, pending 0"; the diff is 7 lines in one file. Any other number is a stop, not a retry. |
| B3 | builder (tests) | `tests/run_stamp_tests.py` (case 23) | Rewrites the stale guard (section 0.5). |

Gate after B3: `make ci` passes all 31 targets, run so that every target reports its own exit
code. B1, B1b and B3 share the test file, and B1 and B1b the script, so no two of them run at
the same time. The squash makes the order of
these commits irrelevant to `main`; CI sees only the PR head.

**Wave 5.** One read-only `critic` on this plan (rev 9) and the result: R1 to R3 for all 11
lines and 30
checkouts by its own `git rev-parse` (every S must be `ec8b54f745389d65bcd412a1269232f197c2a7a3`);
rule 4a against cases 20 to 22 and 24; R3(a)'s existence clause against case 25, its placement
against 25(iii) and 25(v) and its two messages against 25(i) and 25(iv); `README.md` "What the gate
checks" states the clause; red evidence
exists; no caller name in the diff or PR text. Then
a normal squash PR: this change is not a release. The owner pre-approved the squash on critic SHIP
and all checks green (Q6 answer).

---

## 8. Release and rollout

1. Q5 ruleset first, on its own, today; confirmed by the read-back and the refused probe push in
   Q5, not by `git ls-remote --heads origin 'v*'`. Then this plan may be pushed.
2. Build PR (rev 5: after wave 4b and the wave 5 critic). First push of this branch; the pre-push
   hook runs `make ci` on the pushed commit and refuses a dirty tree (`.githooks/pre-push:33-41`).
   Squash-merge on critic SHIP and all checks green (pre-approved, Q6 answer). `main` then carries
   29 SHA values at the v7.1.0 commit. No tag moved, no release, no window: tag v7.1.0 exists, so
   `--check` on every other PR compares against the tag as before. Read back on `main`:
   `python3 scripts/stamp_version.py --check` prints "examined 11 inner refs, 30 checkouts".
3. First stamped release, **v7.2.0** (section 0.7; Q9 answered). Run from a
   worktree of the release branch, never from the workspace root.
   0. Preconditions, each read back, not assumed: the build PR is on `main`; **wave 3b is on
      `main`** (`git show origin/main:.workflow-preflight.json` holds `"verifier"`); the fleet-tool
      unit passed its own review [unverified here]; no open PR is about to merge runtime code.
      Dependabot PR #242 (a `setup-node` bump, open today) is **not** such a PR. Its three files,
      `ci-node.yml`, `deploy-cloudflare-pages.yml` and `deploy-cloudflare-worker.yml`, are
      published workflows, so they are on the stamp's rewrite list, and none is the target of an
      own inner ref (VERIFIED for rev 6 and recounted for rev 7: the PR's file list, and the 11
      live own `uses:` lines, which name 11 distinct targets, 7 workflows and 4 actions; the 7
      commented usage examples in workflow headers are not refs). Merging it at any point therefore breaks neither R3(a) nor R3(b) and
      needs no re-stamp. A preference only: merge it before step 1 or after step 7, because in
      between it costs one more update of the release PR (step 5).
   1. `git fetch origin --tags`, then
      `git worktree add ../.worktrees/rw-stamp-v7.2.0 -b stamp/v7.2.0 origin/main`. The branch name
      must not look like a tag (ruleset 29360578) nor like a backport line (`release/v<N>`).
   2. Write the release's `DECISIONS.md` entry **before** stamping (`decisions add`): what v7.2.0
      carries (the table in 0.7), the Q9 answer, and the caller note of step 6 below. Commit it.
      That commit is S0. Nothing but the stamp's own commits may follow it.
   3. `git status --short` prints nothing (the target runs `git add -A`, `Makefile:148`, so a stray
      file would ride into a release commit). Then `make release-stamp VERSION=v7.2.0`. Expected,
      as measured in the clone: round 1 "stamped 22, kept 0, pending 7", round 2 "stamped 7, kept
      22, pending 0", then "version sweep is consistent at v7.2.0". Two commits, C1 and C2. Any
      other numbers: stop.
   4. Push (the pre-push hook runs `make ci`, now with the re-vendored preflight). Confirm with
      `git ls-remote origin refs/heads/stamp/v7.2.0` equal to `git rev-parse HEAD`. Open the PR
      against `main`, title "release: v7.2.0".
   5. CI green on the PR head (`prstate <N>`), then a read-only `critic`: 22 values name S0, 7
      name C1, S0 is C1's parent and C1 is C2's, and `git diff --name-only S0 HEAD` lists only
      published workflows, `docs/*.md`, `README.md`, `AGENTS.md`.
      If `main` moved: required checks are strict (`required_status_checks.strict` is `true`,
      read back from the branch protection API for rev 6), so **every** move of `main` forces
      this PR to update before it can merge. **Update with a merge only:** `git merge origin/main`
      in the worktree, or the merge option of GitHub's "Update branch" button. Never that
      button's "with rebase" option and never a local rebase: either one rewrites C1, and the 7
      refs that name C1 then point at a commit outside the branch. If the merge brought runtime
      code, run step 3 again (two more commits) and repeat steps 4 and 5.
   6. Merge with a merge commit, never squash (pre-approved, Q6 answer; number per Q9):
      `gh pr merge <N> -R Just-Git-Dev/reusable-workflows --merge`
      `gh pr merge <N> --merge`
      Read back: `git fetch origin && git log -1 --format=%P origin/main` shows two parents, and
      `git merge-base --is-ancestor <C1> origin/main` exits 0.
   7. At once, in the same sitting (Q6b; full, then short):
      `gh workflow run release.yml -R Just-Git-Dev/reusable-workflows -f version=v7.2.0 -f branch=main`
      `gh workflow run release.yml -f version=v7.2.0`
      Wait for it in the background. The pre-approval is the owner's word in this plan; the
      permission prompt for `gh pr merge` and `gh workflow run` is still the owner's to answer.
   8. After the tag: step 5 of this section (read-back), then update or re-run every PR that was
      held (#242 too, if it was left to wait), and send the caller note (step 6 of this section).
4. Dependabot. "It opened no PR" proves nothing: after a sweep `main` already names the newest
   version, so there is nothing to bump whether the ignore works or not. The control is the
   checker (a re-pointed ref fails a required check, tested in section 6). Live confirmation:
   read the next Dependabot update-job log for the ignore decision on own refs; if the log does not
   show ignore decisions, record CANNOT-VERIFY rather than "works".
5. Read back from the destination: at the tag, 11 own `uses:` lines with a SHA and `# v7.2.0`;
   30 checkouts on `WORKFLOW_SOURCE_SHA`; every distinct S (two: S0 and C1) behind the tag on
   GitHub; the release reads `immutable: true`; CI on the tag push is green.
6. What callers are told (the release note and the `DECISIONS.md` entry; no caller is named).
   - **Nothing to change.** No input, secret, output or required permission differs from v7.1.0
     in any of the 48 workflows (compared by script, section 0.7). Grants are now written per job;
     a caller that grants what it granted for v7.1.0 is still right.
   - Run logs show a commit SHA where they showed `@v7.1.0`, for inner actions, nested workflows
     and the checkout of this repo. A pin may be the tag or its SHA with the tag as a comment
     (README, "What a pin covers").
   - `catalog.json`: `declared_permissions` now holds the effective grant, where it said
     `inherits-caller` for 39 jobs, and `permissions_source` is new. This must be said in words
     (`DECISIONS.md` 2026-12-11, catalog entry). New keys `contract`, `probe_types`,
     `contract_checks`, all empty.
   - **Behaviour change in the GAR image cleanup, stated in these words (the owner's condition on
     Q9; the traces are in Q9).** The two GAR workflows no longer read a refused permission check
     as granted when the refusal's own text names the permission. For the image cleanup run with
     `dry_run: false`, that changes two runs:
     - *Locked repo (immutable tags on).* v7.1.0 failed at "Unlock immutable tags" and deleted
       nothing. v7.2.0 deletes **untagged manifests** in the documented degraded mode and keeps
       every tagged image. With the default `cleanup_latest_tag: true` the run then still
       fails, at "Clean up stranded :latest tag", which refuses to run in degraded mode,
       whether or not a `:latest` exists.
       It passes with warnings only when `cleanup_latest_tag` is false or
       `immutable_tags_policy` is `unlock`. Either way this is the one case where more is
       deleted than before.
     - *Unlocked repo with `immutable_tags_policy: enforce`.* v7.1.0 swept, then failed with
       "FAILED TO LOCK". v7.2.0 deletes the same images, warns that the repo is left unlocked,
       and passes.
     - Package retirement is unchanged in effect: on a locked repo it still fails and deletes
       nothing; only the step that fails and its message differ.
     - The cure in every case is the one the warning names: grant
       `artifactregistry.repositories.update`.
   - Other fixes: release-publish waits for a slow Deploy, about 45 min in all; env-up's doctor
     gives up on a hung permission probe after 30 s.
   - New action `actions/preconditions`: no workflow calls it yet, nothing to adopt.
   Each caller's own session takes the bump, confirms one run on the new tag, and checks that its
   Actions allow-list does not depend on a tag pattern ([unverified] for every caller). This
   session sends the note; it does not edit or run anything in a caller's repo.
7. Backports per Q7. If ported later: cherry-pick scripts, tests and `release.yml`; rounds on a
   branch from `release/v<N>`; merge commit; dispatch with `-f branch=release/v<N>`.

---

## 9. Risks

1. **Runtime code merged between stamping and tagging.** Before the release PR merges: update by
   merge and re-stamp. After it merges: Q6b holds such PRs; the gate would refuse the tag anyway.
2. **Squash by habit, or a rebase of the release branch.** C1 is lost; checks fail closed; re-run
   the rounds. The likeliest way in is GitHub's "Update branch" button: required checks are
   strict, so every move of `main` asks for an update, and the button also offers "with rebase".
   Update with a merge only, never "with rebase" (section 8, step 3.5).
3. **An immutable tag cannot be fixed.** Everything is caught before the tag: the gate, and the
   same comparison on the release PR (no tag yet, so PR mode compares against `HEAD`).
4. **The window freeze (Q6b) outlasts minutes** if `release.yml` fails for another reason; PRs that
   change released code wait. After the tag, each held PR needs its check run again (update the
   branch, or re-run) before it shows green.
5. **Fleet-tool change not approved or late (Q2).** Nothing after wave 4 can ship; wave 4 itself
   passes, because S equals the tag's commit there. Adding the config key before the re-vendor
   breaks `make preflight`; wave 3b keeps the two together.
6. **Unit B assumption false** (code run from the checkout reads a stamped file): guard test 19
   fails, now and for any script added later; that workflow then keeps a tree check instead.
7. **Shallow or tag-less clones** give false answers; handled as CANNOT-VERIFY; CI fetches full.
8. **Tools that read `# vX.Y.Z` as "this SHA is that tag":** preflight (Q2), Dependabot (ignored
   and guarded), zizmor's online audits [unverified]; zizmor runs offline here (`zizmor.yml:2`).
9. **Graph growth.** A third level means a third round; the fixpoint handles it, capped at 5.
10. **A caller's own tooling follows our inner refs** [unverified]; callers' sessions check (8.6).
11. **The first stamped release is the first live run.** It carries the 12 unreleased commits
    since v7.1.0 (Q6a amended) as v7.2.0 (section 0.7, Q9). The rounds, the gate command and the
    old preflight's refusal were rehearsed in a clone (section 0.4); `release.yml`'s new `branch`
    input, tag push and read-back step have never run [unverified until step 7]. If the gate
    step fails, no tag exists and the fix is a PR; if a later step fails, the tag exists and is
    immutable, so the repair is a new patch release, never a moved tag.
12. **A writer rule nobody exercises between releases (rev 5).** Rule 4a only runs when someone
    re-stamps a released version. Cases 20 to 22 and 24 hold it, and case 25(i) holds its
    refusal for a ref in SHA form (rev 9); the migration (unit B2) is its one live use so far.
