# Plan: release-flow rejects `paths_ignore` in services.json (RW v7.0.0)

## Decision summary (one screen)
- **Owner ruling 2026-12-10:** "Error now". Any `ci[].paths_ignore` in `releases/services.json` is a
  config error. It is caught by `release-flow config-check`, which already runs in
  `release-pr-check.yml` on the BASE config, offline and with no token, so the mistake fails on the
  release PR rather than mid-rehearsal.
- **Why the field can go:** ci-green already reads each workflow's own `on.push.paths-ignore`
  (`releaseflow/ci.py`); the field is optional and its only remaining effect is a way to disagree
  with the file (consumer C's failure today). Verified in source: `config.py:201-212`, `ci.py:138-152`,
  `docs/release-flow.md:243-246, 414`.
- **Breaking for the services.json contract → major: v7.0.0.** No other change rides along. The
  queued "strict_values default-on next major" carry-over is STALE: it has been default-on since
  v4.0.0 (`sync-bundle-key.yml:90`), so there is nothing to bundle.
- **Migration order for a consumer (important edge):** release-pr-check reads the config from the
  BASE commit. So a consumer must drop `paths_ignore` in an EARLIER PR (valid on v6, where it is
  optional), and only then bump its pin to v7. If both happen in one PR, the v7 check rejects the
  base config.
- **Known consumers:** consumer C dropped all 4 today. The other release-flow consumers are not
  checked from here (devops does not read project repos); the release notes and a hand-off
  message tell them.
- **Releasing v7.0.0 needs your explicit go at release time** (global rule: merge never implies
  release).

## Questions
None open. Edge cases settled above (base-config ordering; no bundling).

## Steps (doc → red test → code), one builder unit
Files owned: `actions/release-flow/releaseflow/{config.py,ci.py,test_ci.py,testdata/services.json}`,
any other `releaseflow/test_*.py` that declares `paths_ignore`, `docs/release-flow.md`, `README.md`
(only if it mentions the field), `DECISIONS.md`, `TODO.md`, and the release-notes location used by
the last major (builder finds it; MIGRATION-v4.md is the precedent for a migration doc).

1. **Doc first.** `docs/release-flow.md`: in the ci-green text (:243-246) and the `ci` table row (:414),
   say `paths_ignore` is REMOVED in v7.0.0. A config that still declares it fails `config-check`
   with "drop paths_ignore; the workflow file's on.push.paths-ignore is read". Remove the field
   from the example at :384. Add a short "Upgrading to v7" note that states the two-PR order.
2. **Red test.** In the config tests (`test_ci.py` `test_bad_ci_entry` region, or wherever
   `load_config` errors are tested): a ci entry with `paths_ignore` (any value, including `[]` and
   `["**"]`) raises ConfigError, and the message names `paths_ignore` and says to drop it. Run it
   and confirm it FAILS before the code change.
3. **Code.** `config.py`: a `paths_ignore` key → ConfigError with that message. Only `workflow` is
   allowed, and `ci` becomes a tuple of `(workflow, None)`, or simplify it to the file name if
   the builder finds every reader. `ci.py`: delete the `declared` comparison (:146-153) and the
   docstring sentence (:13); ci-green always reads the file. Delete or rewrite the tests that
   exercised the declared path (`test_declared_paths_ignore_must_equal_the_file` :302;
   `test_run_present_and_nothing_declared_reads_no_file` :88 if it depends on it). Drop the field
   from `testdata/services.json:8` and fix the tests that relied on that fixture.
4. **Gate.** `make ci` green (actionlint, zizmor, pinned, catalog, docs-coverage, release-flow
   unit tests). If the release-flow CLI tree is content-pinned (`RELEASE_FLOW_TREE` in
   release-pr-check.yml), update the pin the way the repo's own procedure does.
5. **Logs.** DECISIONS entry (why: owner ruling plus consumer C's failure; the base-config order
   trap). TODO.md: close the line `TODO.md:"consumer C removes its"` once consumer C's rehearsal is
   green; until then leave it with a pointer to v7.

## After merge (dispatcher, not the builder)
- PR → CI green → squash merge (on the owner's merge OK, as usual).
- **Release v7.0.0 only on an explicit owner go.**
- Hand-off to the other release-flow consumers (consumer C already compliant): "before bumping to v7, drop any
  `paths_ignore` from releases/services.json in its own PR".

## Verification
- The red test fails on main and passes after the change; the full `make ci` is green.
- Positive control: an unchanged services.json fixture WITHOUT `paths_ignore` still loads, and
  ci-green still reads `paths-ignore` from the workflow file (the existing
  `test_paths_ignore_read_from_the_file` stays green).
- `/usr/bin/grep -rn paths_ignore actions/ docs/` afterwards shows only the error path, its tests
  and the v7 note.
