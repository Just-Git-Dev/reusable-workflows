# env-up v6.7.0: an optional second register for F5-F8

## Decision summary (one screen)
- **Owner ruling (2026-12-07, "Second input"):** `env-up` gets an optional input `deploy_register_path`.
  - F9 and every environment check read `register_path`.
  - F6, F5, F7, F8 and every deploy/service-account check read `deploy_register_path`, falling back to `register_path` when it is empty.
  - A caller with one register changes nothing: same inputs, same behaviour. That makes this a minor release, v6.7.0.
- **Why:** consumer A keeps two registers on purpose:
  - one lists GitHub Environments (F9) only;
  - the other lists the stage deploy wiring (F5-F8) only.
  Each file's guard forbids the other's content, and v6.6.0's doctor check A5 refuses either file alone. That blocks their stage bring-up.
- **Not changed:** F5-F9 themselves (they already take a register path each), the job order, credentials, and Turnstile and domain mappings.
- **Settled with the consumer, docs only:** the App credential. Their F9 v4.0.0 caller (last run 2026-10-21) mints from a `uses:` job with `app_id: vars.RELEASE_APP_ID` and `app_key: secrets.RELEASE_APP_KEY`, and the key is visible only in Environment `repo-admin`. This partly answers env-up.md's open point. An App ID passed as `client_id` stays INFERRED until the first env-up run.
- Public-repo rule: no consumer name in the diff, PR text or release notes. Grep before push.

## Context: what read the register before this change (verified in source)
- `.github/workflows/env-up.yml` passed `inputs.register_path` to all of these:
  - `doctor-github` (env `REGISTER`): runs A4 (F1 validity check) and A5 (`register_facts.py a5`).
  - `doctor-gcp`: runs B3/B5/B6 through `register_facts.py services`, which reads `deploys`.
  - `f9-environments` (`register:`).
  - `f6`, `f5`, `f7`, `f8` (`register_path:`).
  - `verdict`: `services`.
- `actions/env-up/register_facts.py` `a5()` mixed two kinds of check:
  - **Environment checks:** some repo lists `env`; every repo listing it is `enforce`; both Turnstile repos list `env`.
  - **Deploy checks:** every repo with `deploys` is `enforce`; F6's mode resolves to `enforce`.

## Plan (doc → test RED → code → gate → release)
1. **Docs** (`docs/env-up.md`, `DECISIONS.md`):
   - [x] Amend D3: one register by default; optionally a second one for F5-F8.
   - [x] Inputs table: add a `deploy_register_path` row and narrow the `register_path` row.
   - [x] A4: validate both files when they differ.
   - [x] A5: split into A5a (environment checks, on `register_path`) and A5b (deploy and F6 checks, on the deploy register).
   - [x] B3/B5/B6 and the verdict read the deploy register (notation + verdict intro).
   - [x] Caller example: a commented two-register line.
   - [x] Open points: the App-credential finding (consumer-anonymous).
   - [x] DECISIONS entry: the owner ruling, and why not a third merged file or lifting the consumer's guards.
2. **Tests (RED first)** in `tests/run_env_up_tests.py`: `run()` gains `deploy_reg` (writes `repos.deploy.yaml`, sets `DEPLOY_REGISTER`). New cases (spec cases 5a and 20):
   - [x] Split registers pass.
   - [x] Each file alone fails (A5b for the environment file, A5a for the deploy file): the case is not vacuous.
   - [x] A5a fails on the environment register (repo in `report`; Turnstile repo missing `stage`) with the deploy register fine.
   - [x] A5b fails on the deploy register (a `deploys` repo in `report`; F6 in `report`).
   - [x] A4 names the missing or invalid deploy file.
   - [x] `doctor-gcp` (B5) and `verdict` (V4) take services from the deploy register.
   - [x] Empty `DEPLOY_REGISTER` = one register.
   - [x] Structure case 20.
3. **Code:** [x] `env-up.yml`, `doctor-github.sh`, `register_facts.py`, `doctor-gcp.sh`, `verdict.sh`.
4. **Gate:** `make ci`; consumer-name grep over the diff and PR text; PR; CI green.
5. **Release v6.7.0:** the stamp moves env-up's nested `@v6.6.0` pins and `WORKFLOW_VERSION`. The tag and release need the owner's explicit ask; "merge" alone never implies a release.
6. **Hand-off:** send consumer A the tag (SHA + `# v6.7.0`) and the caller lines:
   - `register_path: repos.yaml`
   - `deploy_register_path: deploy/repos.stage.yaml`
   - `client_id: ${{ vars.RELEASE_APP_ID }}`
   - `app_key: ${{ secrets.RELEASE_APP_KEY }}`
   The consumer runs it in its own session. We verify read-only from its run log: the doctor passes A5a and A5b, and the App token mints.

## Deviations found while building
- The plan listed `CHANGELOG.md`: this repo has none (release notes live on the GitHub release). Not created.
- With one register, A5a and A5b both run on the same file, so `doctor-github` reports 6 passed checks, not 5. Existing A5 cases were retagged A5a/A5b by the check that actually fires (the "deploys repo in report (inherited)" case fires A5a, because that repo also lists `stage` and A5a is judged first, as before).
- RED was first run with the host `python3`, which lacks `jsonschema`, so A4 failed on every case for an environment reason. The real RED ran with `.venv/bin/python` (what `make ci` uses): 23 of 126 failed, each for the intended reason. GREEN: 126 of 126.

## Verification
- RED 23/126 before the code; GREEN 126/126 after; full `make ci` result in the PR.
- Live: the consumer's first stage env-up run passes the doctor. Whether the App ID works as `client_id` is answered there.
