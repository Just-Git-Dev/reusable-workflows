# Plan: consumer R security findings F-052..F-055 (devops wave, 2026-12-10)

## Decision summary (one screen)
| # | Finding | Fix | Lands in | Proof |
|---|---|---|---|---|
| 0 | (prereq) | Turn on CodeQL default setup on public RW (owner: yes) | GitHub setting | `gh api …/code-scanning/default-setup` = configured; first analysis lists alerts |
| 1 | F-052 CodeQL clear-text logging/storage in vendored `workflow_preflight.py` | Restructure the 2 code sites (no suppression); test fixtures likewise | canonical skill → vendored into RW | The RW alerts **close** after the next analysis (owner: proven only by the alert closing) |
| 2 | F-054 build cache restored in a publish/deploy job | New preflight subcommand `caches` (modelled on `runners`) + apply to RW's own workflows | canonical skill + RW | red/green unit tests; `make ci` on RW |
| 3 | F-055 secret scanning + push protection | New register setting `secret_scanning` in repos-as-code (on by default for **public** live repos, off for private unless opted in) | RW `repos_plan.py`, schema, `repos-settings.yml`, docs | fixture tests red → green |
| 4 | F-053 `secrets_json: toJSON(secrets)` | Doc paragraph only (why; how a caller dismisses the alert) | RW `docs/sync-bundle-key-action.md` | doc-review agent |

Owner rulings (2026-12-10, full sentences in `.scratch/next-wave.md` §Owner answers): code scanning ON for RW; publish/deploy job = `id-token: write` OR `packages: write` OR (`contents: write` AND a tag/release step) OR a docker push / gcloud deploy step; secret scanning default on for public, off for private; no paid GHAS.

**Q-A answered (owner 2026-12-10):** RW's own deploy workflows turn the build cache off by default in deploy jobs, and a new optional input `build_cache: true` lets a caller who accepts the risk turn it back on. This ships as a minor release.

## Context
consumer R ran CodeQL/zizmor and reported 4 findings that are devops-owned (fleet findings register, F-052..F-055). Owner: "address them as needed, proper code hygiene." Live facts checked this session:
- RW code scanning default setup = `not-configured` (gh api, verified).
- Flagged sites verified by reading: `workflow_preflight.py:872` prints `secrets-named: <count>`; `:1403` writes fetched public workflow text to a cache file. Test-file sites (~1530, ~1695, ~1799) are from the verdict note, **not re-verified**.
- RW workflows restoring a build cache (grep, `.scratch/cache-hits.txt`): `deploy-cloud-run.yml:456` (buildx `type=gha`, workflow-level `id-token: write`), `deploy-cluster-keyed.yml:341`, `deploy-gke-service.yml:328` (buildx gha), `deploy-cloudflare-pages.yml:220/235` (setup-node cache + actions/cache; zizmor `cache-poisoning` already ignored for it in `zizmor.yml:67`), `deploy-cloudflare-worker.yml:261` (setup-node, no `cache:` — whether setup-node at that pin auto-caches is **unverified**). `ci-go.yml`/`ci-node.yml` cache in test jobs only; the badge job (contents: write) is separate — to confirm in the rule's own run.
- zizmor already has a `cache-poisoning` audit; it keys on release-like *triggers*, which a `workflow_call` body does not have, so it misses RW's bodies. The new rule keys on job *permissions/steps* (owner's definition) — overlap is acknowledged, not duplicated logic.
- repos-as-code register refuses `visibility: public`, but a register entry with no `visibility` can point at a live public repo; the planner reads live `visibility` from `GET /repos` (`repos-settings.yml:163`).
- RW clone is on `next-up/2026-12-08` with 2 unpushed commits (`7d0fd50`, `f3b205b`); new branches start from `origin/main`; those 2 commits ship as their own small PR first.

## Q-A (owner) — RW's own deploy workflows that restore a cache
Example: `deploy-cloud-run` builds the image with the buildx GitHub cache, in the same job that holds `id-token: write` and deploys. If a dispatched rehearsal on main wrote a bad cache entry, the next real deploy would build from it.
- **A (recommended):** cache OFF by default in deploy jobs, plus an opt-in input `build_cache: true` for a caller that accepts the risk. Minor release (v6.9.0). Cost: slower image builds for callers until they opt in.
- **B:** keep caches on; waive each in `.workflow-preflight.json` with a written reason. No caller change; risk stays.

## Steps (Design → Doc → Test red → Implement → verify)

### Wave 0 — inline, me
0.1 Ship the 2 unpushed RW next-up commits (PR from `next-up/2026-12-08`).
0.2 Enable CodeQL default setup on RW: `gh api -X PATCH repos/Just-Git-Dev/reusable-workflows/code-scanning/default-setup -f state=configured` (owner-approved). Wait for the first analysis (background). Save the alert list to `.scratch/codeql/rw-baseline.json`: this is F-052's **red** (expect py/clear-text-* on `scripts/workflow_preflight.py`; also expect new `actions/*` alerts → triage list, each fixed or dismissed with a reason, recorded in RW DECISIONS).

### Wave 1 — 2 builder agents in parallel (disjoint files; briefs forbid checkout/restore/stash/reset/clean)
**W1-A, canonical preflight (files: `~/.claude/skills/workflow-preflight/SKILL.md`, `scripts/workflow_preflight.py`, `scripts/test_workflow_preflight.py`, fixtures)**
1. Doc: SKILL.md section for the `caches` subcommand. Codes: `PUBLISH_CACHE` (setup-go/node/python `cache:` on or defaulted on, `actions/cache` restore, buildx `cache-from: type=gha`), `UNRESOLVED` (cache value is an expression), `WAIVER_INVALID`. Config `{"caches": {"enforce": bool, "waivers": [{job, code, reason}]}}`, the same shape as `runners`. The publish predicate is the owner's definition, with job permissions falling back to workflow-level permissions.
2. Red tests first, then implement by reusing `steps_of`, `job_strings`, `is_deploy_job`, `check_runners_waiver`-style validation, `finish(... what="jobs")`. Run the suite, which must show the new tests failing before code.
3. F-052: rewrite `:872` so it does not log a value taken from a secret-named source (e.g. print the examined-ref count under an accurate non-credential name, or drop the line if no test or consumer reads it; check callers first) and `:1403` (the cache stores public workflow text: make the data flow plainly non-secret, e.g. a dedicated `write_public_cache()` that takes text only from `fetch_callee_text`). Rename the test fixtures likewise. The `SECRET_VALUE` canary stays, because it is intentional, and its reason goes in a comment. Existing tests stay green.
4. Return: diff summary, test counts before/after, `examined N` line from a self-run.

**W1-B, RW F-055 (files: `scripts/repos_plan.py`, `schemas/repos.v1.json`, `.github/workflows/repos-settings.yml`, `docs/repos-register.md`, `docs/repos-settings.md`, `tests/run_repos_plan_tests.py`, `tests/fixtures-repos/*`)**
1. Verify first, from GitHub docs: that `GET /repos` returns `security_and_analysis` with an `administration:read` App token, the PATCH body shape, and the App permission the write needs. Report BLOCKED if a permission beyond `administration:write` is needed.
2. Doc: register key `settings.secret_scanning: true|false` (one key drives both secret scanning and push protection). Absent: want = on when the live repo is public, no opinion when it is private. An explicit `true` on a private repo needs the paid licence, and the apply fails loudly without it (documented). If the live state lacks `security_and_analysis`, the result is `cannot-verify`, never drift.
3. Red fixtures: public+absent → update; private+absent → in-sync; private+true → update; live field missing → cannot-verify; report mode → drift.
4. Implement: planner plus the jq state extraction plus the apply body (nested `security_and_analysis` object through the existing `{field: to}` PATCH).
5. Run `make repos-plan-fixtures` and `make ci`.

### Wave 2 — inline/1 builder (after W1 + Q-A)
5. `vendor.sh` → RW `scripts/workflow_preflight.py`; wire `preflight: … caches` in RW Makefile; RW `.workflow-preflight.json` `caches.enforce: true`.
6. RW deploy workflows per Q-A (A: `build_cache` input default false gating `cache-from/to`/`cache:`; B: waivers). Docs per workflow (`docs/<workflow>.md`) updated first.
7. F-053 paragraph in `docs/sync-bundle-key-action.md` (cite `sync-bundle-key.yml:219-221` zizmor ignore).
8. RW `DECISIONS.md` entry (F-052..F-055 + CodeQL triage); CHANGELOG; canonical skill change committed in claude-config with its own note.
9. doc-review agent on the changed docs before presenting.

### Verification
- Canonical: `python3 -m pytest ~/.claude/skills/workflow-preflight/scripts/test_workflow_preflight.py` green; new tests seen red first.
- RW: `make ci` green (heavy, background); PR CI green.
- F-052: after merge, the next CodeQL analysis on RW main shows the baseline py/clear-text alerts **closed** (`gh api repos/Just-Git-Dev/reusable-workflows/code-scanning/alerts?state=fixed`). If they are not closed: say "unverified" and iterate.
- F-055: fixture tests; live proof = the next repos-settings run in a consumer shows the planned update for a public repo (RW itself, if registered somewhere; else stated as owed).
- Release v6.9.0: **only on the owner's explicit ask.** After it: hand-offs to consumer R (re-vendor preflight, adopt `caches`, re-vendor dismissals) via its session.

## Checklist
- [ ] 0.1 next-up commits shipped
- [ ] 0.2 CodeQL on RW + baseline saved
- [ ] F-052 code fixed + alerts closed
- [ ] F-054 `caches` rule (doc, red, green) + RW adoption
- [ ] F-055 register setting (doc, red, green)
- [ ] F-053 doc paragraph
- [ ] DECISIONS/CHANGELOG + doc-review
