# Plan: next-up 2026-12-07 — three items (bind retry, new-project audit, App-key recipients)

**Mode:** plan, approved into plan mode by the owner 2026-12-07 ("all 3"). Build only on an explicit "go".
**Round:** approved 2026-12-07, lapses 2026-12-14. Queue files: `infra-provisioning` + `reusable-workflows`
`plans/next-up-2026-12-07.md` (local branch `next-up/2026-12-07`).
**Full drafts (reviewed twice by fresh critics, every finding checked in code):**
- A: `infra-provisioning/.scratch/next-up/could-not-check-plan-draft.md`
- B: `infra-provisioning/.scratch/next-up/bind-races-sa-creation-plan-draft.md`
- C: `reusable-workflows/.scratch/next-up/app-key-recipients-plan-draft.md`
First post-approval action: copy this plan + the three drafts into `infra-provisioning/plans/` and
`reusable-workflows/plans/` (`.scratch` is gitignored and not durable).

## Decision summary (one screen)
| | What | Repo(s) | Ships as |
|---|---|---|---|
| A | A new project's dry-run no longer fails the SA audit: the audit `describe`s each declared SA itself and fails only if one is live yet it saw nothing. Same in normal, `--prune`, `--only sa_audit` runs. | engine (`infra-provisioning-template`) | engine v1.15.0 |
| B | Retry a bind that names an SA created earlier in the same run when GCP says it "does not exist"; 7 attempts, ~90 s; anything else fails at once. 5 bind sites. | engine | engine v1.15.0 (same release) |
| C | `catalog.json` gains a generated `key_recipients` list; workflow-preflight follows a caller's App key into each called shared workflow (nested calls too, any pin) and fails on a wrong destination, name, or environment. | `reusable-workflows` + canonical preflight (claude-config `skills/workflow-preflight/`) | rw v6.8.0 |
| — | `infra-provisioning`: bump engine pin, tick 2 TODOs, correcting DECISIONS entry, runbook note. | `infra-provisioning` | PR |

## Owner rulings (all answered 2026-12-07; no open questions)
- A-Q1 **ANSWERED (owner 2026-12-07):** The general "could not check" state is not built. `TODO.md:"could not check"` is closed as "premise not shown", with a correcting DECISIONS entry, and is reopened only if an incident shows the engine turning an unreadable read into ✓.
- A-Q2 ANSWERED: The bootstrap shell's swallowed errors (`2>/dev/null || true`) get a new `infra-provisioning` TODO line for an audit; they are not part of this work.
- B-Q1 ANSWERED: The bind retry applies only to SAs created earlier in the same run; a bind naming an SA that already existed fails at once.
- B-Q2 ANSWERED: The retry makes up to 7 attempts, waiting 2, 4, 8, 16, 30 and 30 s between them (about 90 s), then fails saying it waited 90 s.
- B-Q3 ANSWERED: Project-level binds retry on `Service account` + `does not exist`; binds made ON an SA also retry on `NOT_FOUND`, in both cases only for SAs created this run.
- B-Q4 ANSWERED: The `describe` that resource_roles and principals run before binding gets the same retry for SAs created this run.
- B-Q5 ANSWERED: A possible lag on a WIF pool created in the same run is out of scope and gets a TODO line.
- C-Q1 ANSWERED: `rotate-external-secret` may not receive an App key with no environment; the preflight check fails a call whose resolved environment is empty.
- C-Q2 ANSWERED: The preflight check fails a same-org `secrets: inherit` to any shared workflow that takes an App key; callers must pass the key by name.
- C-Q3 ANSWERED: Projects delete only their "which shared workflow may receive our key" map and keep their own-job key rules, per-call non-key secrets and local-workflow rules.
- C-Q4 ANSWERED: Releases are engine v1.15.0 and reusable-workflows v6.8.0, each tagged only on an explicit owner ask.

## Waves (dispatcher; partitioned by file — A and B both edit `engine/providers/gcp.py`, so they are serial)
Every brief: commit a `wip/` checkpoint first; never run git checkout/restore/stash/reset/clean; return ≤15 lines; BLOCKED instead of guessing.

**Wave 1 (parallel)**
- W1a builder — engine, branch `fix/sa-audit-new-project` (A). Owns `engine/providers/gcp.py` (audit region ~1600-1760), `tests/test_sa_orphans.py`, engine `DECISIONS.md`. Doc → red tests (new project passes in normal/`--prune`/`--only sa_audit`; one live SA + empty list still exits; live SA + empty policy read still exits) confirmed red → implement → `make ci`.
- W1b builder — rw, branch `feat/key-recipients-catalog` (C half 1). Owns `scripts/gen_catalog.py`, `catalog.json`, `tests/run_auth_mode_tests.py`, a new gen_catalog test runner wired into BOTH `Makefile` ci and `ci.yml`, `AGENTS.md`, rw `DECISIONS.md`. Trace follows a secret into `create-github-app-token` `private-key:`, through composite actions and nested `uses:` (depth 2). Red: direct / composite / nested listed; `r2_secret_access_key` not; `--check` stale fails; auth-mode tests read the generated list (now cover ensure-turnstile, env-up).

**Wave 2 (parallel, after W1)**
- W2a builder — engine, branch `fix/bind-retry` from W1a's branch (B). Owns `gcp.py` bind sites (:337, :379/:393, :453/:469, :802/:818, :966, describe :795/:954), `tests/test_engine.py`, engine README "Apply behaviour: retries", engine `DECISIONS.md`. `_CREATED` set (cleared at top of `ensure_service_accounts`, filled only when `not core.DRY`); retry inside the closure given to `core.do`; give-up re-raises `CalledProcessError` with "waited 90 s for <sa>" in stderr; `P._sleep` seam; fixture clears the set. Red tests a-f per draft B.
- W2b builder — canonical preflight (claude-config `skills/workflow-preflight/scripts/`) (C half 2). Owns `workflow_preflight.py` (the `calls` mode ~1176-1310), `test_workflow_preflight.py` + fixtures, SKILL.md. Config `app_keys` + allowed environments; reuses the pinned-callee fetch (:1218-1243), follows nested `uses:` (depth 2), resolved environment = caller `with.environment` or callee default; inherit check placed before the early `continue` (:1264-1274); fetch failure = "could not check". Then `vendor.sh` into rw.

**Wave 3 (owner-gated, top session)**
- critic over each PR diff vs this plan; PRs opened on owner ask; merge on owner ask.
- Engine tag v1.15.0 and rw tag v6.8.0 on explicit owner ask only.
- `infra-provisioning` PR: `provision.yml:214` pin → v1.15.0 SHA; tick `TODO.md:"sa_audit's empty-list guard"` and `TODO.md:"bind races SA creation"`; close `TODO.md:"could not check"` per A-Q1; new TODO lines (A-Q2, B-Q5); replace "re-run once" in TODO and `docs/sa-rename-runbook.md:5-7`; correcting DECISIONS entry (08-30 fleet entry's "confident zero-drift" prediction vs `core.read`).
- Hand-offs (project sessions do their own edits): re-vendor preflight, add `app_keys`, delete only the C-Q3 part of their guards.

## Verification
- Each builder: red run captured before code; green `make ci` (engine), `make ci` (IP, imports real engine), rw `actionlint` + SHA-pin + `gen_catalog.py --check` + `make ci`, preflight self-tests. State test counts.
- Live: next new-project dry-run (automahn-staging, on hold) green with no waiver (A); next apply that creates an SA green and the SA holds every role, read back with `get-iam-policy` (B); a consumer's preflight run with the check on, green, plus one seeded wrong-destination fixture red (C). Until then each is "shipped, not proven live".
- Queue files ticked with evidence (PR, run id) per item.

## Out of scope
General "could not check" state (unless A-Q1 says build), bootstrap shell audit, WIF-pool lag, `dispatch-check` running `calls`, local reusable workflows.
