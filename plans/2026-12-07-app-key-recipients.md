# Plan draft: which shared workflows may receive an App private key — one generated list + a preflight check

**Status:** APPROVED by the owner in plan mode 2026-12-07; the open questions below are ANSWERED (rulings C-Q1..C-Q4 in `plans/2026-12-07-next-up-three-items.md`). BUILT on branch feat/key-recipients-catalog.
**Anchor:** `reusable-workflows/TODO.md:"key-recipient guards"` (owner, 2026-10-21). Size M.
**Review:** checked by a critic against the code; its 15 findings are folded in (`.scratch/doc-review-app-key-recipients.md`).
**Public repo:** before any of this is committed here, strip consumer identifiers (only "consumer A" is used below).

## Decision summary (one screen)
- **Problem.** 11 shared workflows take a GitHub App private key as a secret. Each consumer keeps a
  hand-written test of "which shared workflows may receive our key, under which secret name, in which
  environment". Consumer A's needed hand edits to adopt `repos-environments` and `env-up`. This repo
  also keeps its own hand list, `tests/run_auth_mode_tests.py:44-55` (8 workflows + one wrapper; it
  already misses `ensure-turnstile` and `env-up`).
- **The 11 workflows** (key secret): `distribute-env-secrets, ensure-turnstile, env-up, repos-environments,
  rotate-external-secret` (`app_key`); `release-drafts, release-plan, release-publish` (`RELEASE_APP_KEY`);
  `repos-create, repos-settings, repos-variables` (`REPO_ADMIN_APP_KEY`). Each also declares `github-token`.
- **Half 1, this repo.** `scripts/gen_catalog.py` adds a generated `key_recipients` section to
  `catalog.json`: per workflow, the key secret and the environment rule (below). It is found by tracing
  where the secret's value goes — into `create-github-app-token`'s `private-key:`, through a composite
  action (rotate-external-secret: `actions/rotate-external-secret/action.yml:162`) and through nested
  calls (env-up passes it on at env-up.yml:288, :373). `run_auth_mode_tests.py` then reads this list
  instead of its own.
- **Half 2, fleet preflight.** The `calls` mode already fetches each called shared workflow at its pinned
  SHA (`workflow_preflight.py:1218-1243`). The new check runs the SAME trace on that fetched text, so it
  works for any pin, old ones included, and needs no catalog fetch. Where the key is handed on to another
  `uses:` (rotate-external-secret → its composite action, rotate-external-secret.yml:133; env-up →
  repos-environments and ensure-turnstile, env-up.yml:288, :373), the check fetches that file too, at its own
  pinned ref, up to 2 levels deep; a fetch that fails is reported "could not check", never a pass. It fails when the caller passes one
  of its keys (named in its `.workflow-preflight.json`, e.g. `"app_keys": ["RELEASE_APP_KEY"]`) to a
  workflow whose trace finds no key input for it, or under the wrong secret name, or with an environment
  not on the caller's allowed list.
- **Environment rule — checked on the CALLED workflow, never on the caller's job** (a job that calls a
  shared workflow cannot declare `environment:`). 10 of 11 default to a name (`repo-admin` or `release`);
  five refuse any other (repos-create/settings/variables, repos-environments, env-up). The check takes
  the caller's `with: environment:` or, if absent, the workflow's default, and compares it with the
  caller's allowed list.

## Open questions (answer before building)
1. **May `rotate-external-secret` run with no environment?** It defaults to empty = no environment
   (rotate-external-secret.yml:94-97), so its key job can run unprotected by environment rules.
   Example: a caller that omits `environment` hands the key to a job with no branch restriction.
   **Recommend:** no — the check fails a call whose resolved environment is empty; the caller passes one.
2. **`secrets: inherit`.** A caller that passes ALL its secrets this way hands over the key with no name
   to check. Only a caller in the same GitHub org can do this (across orgs, inherit passes nothing —
   workflow_preflight.py:1264-1274). **Recommend:** the check fails a same-org `secrets: inherit` to a
   workflow whose trace finds a key input (placed before that branch's early `continue`).
3. **What consumers delete.** Only the "which shared workflow may receive the key" part of their guards.
   They KEEP: rules on their own jobs (key only in `create-github-app-token`, no build in a key job), the
   exact non-key secrets per call (env-up's `cf_turnstile_token`), and rules for local reusable workflows
   (the `calls` mode skips those). **Recommend yes** — say so in the hand-off.
4. **Release.** Additive catalog section + a new preflight check → reusable-workflows v6.8.0 (latest is v6.7.1).

## Steps (Design → Doc → Test → Implement)
1. **Doc.** `AGENTS.md` (the hand-written guide here): the `key_recipients` section. The workflow-preflight
   skill's SKILL.md: the new check and the `app_keys` / allowed-environments config. DECISIONS entry here
   (the WHY: one generated list replaces per-consumer and in-repo hand lists).
2. **Red tests.**
   - gen_catalog has no tests today: add a runner, wired into BOTH the Makefile `ci` target and `ci.yml`
     (`tests/run_ci_make_tests.py` requires them to match). Cases: a direct `private-key:` input is listed;
     a key reaching it through a composite action is listed; a key passed on to a nested call is listed;
     `r2_secret_access_key` (a key-named secret that is not an App key) is not; `--check` fails when a
     workflow gains a key input and catalog.json was not regenerated.
   - `run_auth_mode_tests.py` reads the generated list → it now also covers ensure-turnstile and env-up.
   - Preflight (canonical script's `test_workflow_preflight.py`): a key to a listed workflow, right name,
     allowed environment → pass; to a workflow with no key input → fail; wrong secret name → fail;
     resolved environment not allowed, or empty → fail; `secrets: inherit` to a key workflow → fail;
     callee text unreadable → "could not check", never a pass.
   - Confirm each red before code.
3. **Implement.** The trace as one function used by both `gen_catalog.py` and the preflight check (the
   preflight copy lives in the canonical script under the claude-config repo's
   `skills/workflow-preflight/scripts/`, then `vendor.sh` into this repo).
4. **Gates.** `actionlint`, the SHA-pin check, `gen_catalog.py --check`, preflight self-tests, `make ci`.
5. **Release** v6.8.0 on owner ask only.
6. **Adoption, in each project's own session** (devops does not edit project repos): re-vendor preflight,
   add `app_keys` and the allowed environments, enable the check, delete only the part named in Q3.

## Not in scope
- `dispatch-check` running `calls` (the skill notes it does not yet); local reusable workflows.
