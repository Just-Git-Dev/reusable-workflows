# Plan — bundle pin reads the MOUNTED volume (v6.5.1)

Approved 2026-12-03. Why: DECISIONS.md 2026-12-03 "Bundle pin reads only the MOUNTED volume".

## Context

A consumer (consumer A, 2026-12-03) reported that its deploys pass `--remove-secrets=<path>`. That
removes the MOUNT but leaves the VOLUME, so a revision carries two volumes on the bundle secret, one
of them unmounted. Verified in code on v6.5.0:
- `deploy-cloud-run.yml` "Pin env bundle" and `cloud-run-update.yml` took `.[0]` over every volume
  on `env_secret`, mounted or not, and keep a numeric pin unchanged.
- `rollback-service.yml` "Guard revision bundle pin" took `first` the same way, so it could check
  the state of the wrong version.
- `rotate-signing-keypair.yml` already does it right: its `pins($s)` jq joins
  `containers[].volumeMounts[].name` → `volumes[].name`.
- `cleanup-secret-versions` counts every volume, orphans included: keeps MORE versions enabled,
  the safe direction. **No change.**

Inferred, not reproduced: after a rotation moves only the mounted volume to vN+1, a stale orphan
listed first still says vN, and the next deploy re-pins vN — a silent revert.

## Owner rulings

- **Q1 → copies + shared table.** The mounted-join jq is copied into the three workflows, and one
  fixture table (`tests/fixtures/bundle_pin_cases.yaml`) runs through all three suites. No
  `scripts/` checkout: the pin step runs even without `env_file`.
- **Q2 → fail, naming both.** Two MOUNTED pins that differ refuse with an error naming both.
- **Q3 → warn only.** An unmounted bundle volume is ignored for the pin; a `::warning::` names it
  and the `--remove-volume` fix. The run never deletes it.

## Checklist

1. [x] Spec: `docs/deploy-cloud-run.md` § Pinning the bundle (the rule); `docs/cloud-run-update.md`
   and `docs/rollback-service.md` point to it.
2. [x] Fixture table: a one mounted · b orphan before mounted (warn) · c only orphan · d two mounted
   disagree (error) · e env ref only · f mounted latest · g two mounted agree · h volume vs env ref
   disagree (error).
3. [x] Wired into `run_deploy_env_tests.py`, `run_cloud_run_update_env_tests.py`,
   `run_rollback_pin_tests.py` (`tests/bundle_pin_table.py` builds the spec).
4. [x] Red: 6 failures in each suite (deploy 126, update 78, rollback 41 cases); case b pinned `1`.
5. [x] Implementation in the three workflows; green 126/78/41; actionlint clean.
6. [x] TODO item removed; DECISIONS entry with RCA.
7. [ ] `make ci` green; PR CI green; merged (owner).
8. [ ] Release v6.5.1 (patch, no input change) — only on explicit owner ask.
9. [ ] Consumers told to pin v6.5.1.
