# Plan: deploys stop reading the secret bundle for key names (RW v7.1.0)

Approved by the owner 2026-12-10 ("build now; keep the ruling; no IAM change"). Outcome:
DECISIONS 2026-12-10 "Deploys take bundle key names from the committed secret-keys.txt".

## Decision summary
- **Problem:** `deploy-cloud-run.yml` and `cloud-run-update.yml` step "Read bundle key names" ran
  `gcloud secrets versions access` on the bundle as the DEPLOY identity, only to list key names
  for the config manifest. Consumer C's stage deploy (run 48581453947, RW v6.9.1) failed
  PERMISSION_DENIED there; its bundle policies grant accessor only to the run SA (+ deployer/rotator),
  per the owner's 2026-12-08 ruling "a deploy workflow never reads a secret, not even to list its
  key names".
- **Fix:** the step reads key NAMES from the caller's committed `deploy/secret-keys.txt` (new input
  `secret_keys_file`, same name and default as `sync-bundle-key.yml`). No gcloud. Parsing =
  `scripts/deploy_env_lint.py` (strip; skip blank and `#` lines).
- **Non-breaking → v7.1.0** (an added input with a default; the manifest stays informational).
  Release only on the owner's explicit go.

## Settled edge cases (spec text)
1. **File missing:** the manifest lists no bundle keys and the step prints a `::notice::` naming
   the path. It never fails the deploy, because the names are informational.
2. **Rotator-written keys** are not in `secret-keys.txt`, so the manifest's bundle rows are "the
   keys the sync writes", not every key. This is documented, not fixed: listing every key would
   need the value read the ruling forbids.
3. **Path safety:** `secret_keys_file` must be relative and contain no `..`; otherwise the step
   fails closed with an error. A symlink is also refused (added in build).
4. **cloud-run-update** checks out the caller when `env_file != '' || env_secret != ''`.
5. "Pin env bundle" uses `gcloud secrets versions list` (metadata, not the value): unchanged.
6. (Added in build) A line that is not a bare key name (e.g. a pasted `KEY=value`) is skipped
   with a warning and never printed.

## Checklist
- [x] Docs: `docs/deploy-cloud-run.md` (input row + § Manifest), `docs/cloud-run-update.md`,
      `docs/runtime-config.md` item 3.
- [x] Red tests (`bundle_key_cases` in `tests/run_deploy_env_tests.py`, run for both workflows):
      failed on main (5 + 6 FAIL, reproducing PERMISSION_DENIED), pass after.
- [x] Code: input `secret_keys_file` + new step body in both workflows; widened checkout `if`.
- [x] `/usr/bin/grep -n "versions access"` on both workflows → 0 hits.
- [x] `make ci` green (31/31; catalog.json regenerated for the new input).
- [x] DECISIONS entry with RCA; TODO item closed.
- [x] PR #237 → CI green (21/21) → squash merge (3416da4).
- [x] Owner go (2026-12-10) → stamp #238 → `release.yml` run 48598480797; tag `v7.1.0` → ec8b54f.
- [x] Live proof: consumer C's two stage deploys on v7.1.0 are green (runs 48600546992, 7/7 jobs,
      and 48602605949, 4/4 jobs; the first called `deploy-cloud-run.yml@ec8b54f`). The red on
      v6.9.1 was 48581453947.
