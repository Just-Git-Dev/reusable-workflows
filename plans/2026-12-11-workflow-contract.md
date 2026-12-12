# Plan: the RW workflow contract ("each workflow is a function")

Date: 2026-12-11. Repo: `Just-Git-Dev/reusable-workflows` (RW, public), HEAD `a9dbe61` for revisions
1 to 4; revision 5's checks were run at `8c86075` (not shallow).
Status: **revision 12** (revisions 11 and 12 = the two critic rounds on revision 10's text, dispositions at
the end; revision 12 adds C7.2, the `default_check` key;
critic rounds 1 to 4 applied; revision 6 = the build-readiness decisions,
revision 7 = the critic round on them; revision 8 = the secret-read plan's owner ruling BR-Q1 (a); revision 9 =
the owner rulings from the PR-3 doc-review; revision 10 = C7.1, how `contracts.json` carries a caller's and a
callee's entries, with its tests and the PR-5 build brief; disposition tables and the change notes at the end).
Built and merged on `main` at `ead5b64` (VERIFIED from `git log`, 2026-12-12): PR-1 (R0 + I0), PR-2 (R1a +
I1a), PR-3 (D1, D3), PR-4 (R1b + I1b). Next: PR-5 (R2 + I2, R5 written held), per "PR-5 build brief" at the
end. Two critic rounds returned REVISE (text only); revision 12 applies the second and awaits the critic's
confirmation.

Owner's model (2026-12-11): each RW workflow is a function. Its inputs at the top are the contract a
reviewer reads. The workflow checks that the identity it was handed can do what the workflow needs,
and an optional override input carries any exception. The caller just passes the right inputs.

Evidence labels: **VERIFIED** = read in source or run locally while writing this plan.
**SCAN** = taken from `.scratch/rw-model-vs-projects.md` (a scan of the three projects; project repos
were NOT opened for this plan). **CRITIC** = from a critic review (`.scratch/critic-rw-contract-model.md`,
`critic-rw-contract-plan.md`, `-r2.md`, `-r3.md`, `-r4.md`), not re-checked here. Where revision 4 or
5 re-ran a critic's check itself, the item says "VERIFIED (rev 4)" or "VERIFIED (rev 5)".
**INFERRED** / **UNVERIFIED** as written; all UNVERIFIED items are collected in "Not verified".

Public-repo rule: anything this plan puts INTO RW says "consumer A-D" and uses placeholder ids. No
project name, service-account email, GCP project id or number, provider path, secret name or run URL
ever goes into an RW file, fixture or DECISIONS entry (design §10).

Other plans cite this one **by heading, not by line number** (the lines move with every revision).

## Decision summary (one screen)

- **What each workflow declares:** the things it NEEDS (never "exactly these, nothing more"), as a
  structured **contract block** in the header comment of the workflow file, replacing the 13
  free-text `# Required IAM` headers. The generator copies it into the existing `catalog.json`. (Q1)
- **"Needs" is wider than GCP IAM.** One entry = one precondition: a GCP permission on a named resource,
  an enabled API, a valid token, a GitHub token grant, a non-empty input. 26 of the 48 reusable
  workflows log in to GCP; the other 22 use Cloudflare, R2, npm or GitHub App credentials, or none.
  Each entry says honestly whether it is **checked at run time** or **declared only**.
- **"Must NOT hold X" is not checked by the workflow.** A run-time probe cannot prove absence. It stays a
  property of the login, in each repo's blind-login list (secret-read plan, owner Q1 = (c)).
- **Run-time check:** one shared helper (`actions/preconditions`) built from the env-up doctor's probe,
  which asserts HTTP 200 before trusting an answer. **The target is a probe on the specific resource.**
  Whether each resource type supports it is not measured yet (U1), so a type starts as a silent
  "trial" probe; with no resource-level probe the entry is declared-only. No project-wide fallback.
  It returns three fixed, declared outputs (`result`, `http`, `results` as JSON).
- **Stop-before-destroy guards:** a check that guards a step which could stop halfway (a loop of
  deletes) can never be turned into a warning by the caller. With no clean answer the run stops, or
  does the smaller job the workflow already designed; a network failure of the check stops the step.
  Only the registry probe is proven, so **outside the two GAR workflows the guard starts switched
  off, with a fixed written reason, and each workflow's guard is switched on in the major release
  that makes THAT workflow `strict`**, never through another group's release. **A rollback is never
  stopped by a permission check** (a written rule; its two honest limits are in Q4). (Q4)
- **Override:** one optional input, `strict|warn`, plus a reason. Ships as `warn` (minor), goes `strict`
  later in major releases, group by group. (Q2, Q5)
- **Drift test in RW CI:** every permission-consuming call (gcloud, Google REST URLs, image pushes,
  listed actions, kubectl/helm) is mapped to the permissions it uses; CI fails if the declared list
  misses one or a call cannot be read. It uses ONE shared classifier module with the secret-read
  check, and **each check counts only the kinds of call it owns**, so teaching the drift test about
  helm, kubectl or Cloudflare can never change a secret-read result ("ask 4", that plan's rev 9-10).
  **No contract ships unless the drift test ran and passed on it**; the catalog records that.
- **PR-time check in the projects** (secret-read plan Q3 phase 2): the fleet checker reads the called
  workflow's list from `catalog.json` at the pinned tag. Blind login + a callee that needs to read a
  secret = finding. No list, or a list with no drift pass recorded = CANNOT-VERIFY, never a pass.
- **Two bugs found, each shippable alone with an RCA:** (I1) `catalog.json` reports 39 jobs as
  `inherits-caller` although their workflow sets top-level `permissions:`, and `AGENTS.md:104-110` tells
  consumers to grant from that field; (I0) the two GAR probes would read an error answer that
  happens to contain the permission's name as "granted", on a destructive path.
- **Order:** docs, red tests, core (catalog, helper, classifier detectors, drift test), then 48
  workflows in 9 groups: the 2 with probes first, then the 3 secret readers, destructive, deploy,
  ops, env-up, token-based, credential-free last.
- **Devops touches no project repo.** Each project session adopts on its own; hand-off briefs below.
- **Open besides Q1-Q7:** a critic check of revision 5. ("Ask 4" was confirmed by the secret-read plan's owner on 2026-12-11, ruling (A).)

## Controlling documents, and where they disagree

Controlling, in this order: (1) the owner's model above; (2) RW `README.md:194-196` (semver tracks the
input contract; "a behaviour change on a destructive path is a major bump"); (3) RW DECISIONS
2026-12-08 "only the deployed service reads a secret" (`DECISIONS.md:397-409`); (4) the secret-read
plan, rev 10, with its owner answers and, in its section "Rule specification", the paragraph "Where
the rules are built" (`~/.claude/plans/2026-12-11-releaser-secret-read-check.md`, cited by heading);
(5) RW DECISIONS-ARCHIVE 2026-08-11 badge decision (`:3904-3925`) and "IAM is the real gate"
(`:3762-3766`); (6) the workflow-preflight SKILL (`SKILL.md:155-175`, `:449-453`).

Contradictions (each a finding, none smoothed over):

1. **"50 workflows" is 48 reusable workflows plus RW's own `ci.yml` and `release.yml`.** VERIFIED:
   `catalog.json` holds 48 workflows and 8 actions. The contract applies to the 48; composite actions
   are covered as callees, and directly for the 3 that projects call as steps (SCAN).
2. **The catalog's GitHub-token field is wrong for 39 jobs.** VERIFIED: `scripts/gen_catalog.py:203`
   reads only the job's own `permissions:`; `contract()` (`:166-215`) never reads the workflow-level
   key. `neon-backup.yml:108-110` sets `contents: read` and `id-token: write`; the catalog says
   `inherits-caller`. 41 of 72 jobs read `inherits-caller`; only `ci-go:badges` and `ci-node:badges`
   truly inherit. `AGENTS.md:104-110` tells consumers to grant from that field.
3. **"A newly required permission is a major release" is not written anywhere.** VERIFIED:
   `README.md:194-196` lists four triggers and this is not one. (Q3)
4. **The override is named `iam_check` in the brief, yet the same brief generalises beyond IAM.** (Q2)
5. **"Strict later per workflow as a major bump" (brief) vs "one batched major" (model critic).** (Q5)
6. **"The list lives in the catalog, no new file format" needs a hand-written source.** VERIFIED with
   actionlint 1.7.12: an unknown top-level key and an unknown key under an input are both rejected.
   So the source is a comment block, a second file, or the check step itself. (Q1)
7. **What today's two probes do on a bad answer, precisely** (VERIFIED by reading
   `retire-gar-packages.yml:245-262` and `cleanup-gar-images.yml:788-829`; the `bash -eo pipefail`
   default is CRITIC, `:227-229` / `:83-85`): (a) an HTTP error whose body lacks the permission name
   has no grep match, so retire stops and cleanup takes its "missing" branch; (b) an HTTP error whose
   body CONTAINS the name reads as granted (a bug, never observed, U10); (c) a curl transport failure
   fails the step, the job is red, nothing is deleted, **whatever the repository's lock state**: the
   `res=$(curl -sS ...)` line (`cleanup-gar-images.yml:789-793`) runs before any branch, under the
   `shell: bash` default (`:228-229`, VERIFIED rev 4). Rev 4 keeps (a) and (c) and fixes (b).
8. **`cleanup-gar-images` has three outcomes from one probe, and four later steps read them.**
   VERIFIED: granted; missing on a locked repo = degrade with message A, `degraded=true` (`:808-817`);
   missing on an unlocked repo under `enforce` = full sweep with message B (`:819-829`). Readers of
   `steps.perm.outputs.*`: `:834`, `:844`, `:983`, `:1085`; in retire `:271`, `:322`. A single generic
   "degrade" row would run the wrong branch for the third case. (§1, §3)
9. **Destructive steps exist well beyond the registry.** VERIFIED: `rotate-signing-keypair.yml:418`,
   `:570` (`secrets versions disable`), `cleanup-secret-versions.yml:640` (`versions destroy`),
   `cleanup-cloud-run-revisions.yml:203` (`revisions delete`). Their resource types have no proven
   probe (U1), so a fail-closed guard cannot be switched on for them yet without risking that a
   sweep never runs. (§1 guard rules, Q4)
10. **The secret-read plan accepted this plan's classifier interface with two conditions** (its rev 7)
    and builds some detectors itself; its rev 8 took this plan's three asks. But its `G` counted EVERY
    unclassified Call, so this plan's wider trigger list would have changed its results (critic F1).
    Its rev 9 takes a fourth ask that closes this, extended in its rev 10. (§6)
11. **A second reader of step text already exists.** VERIFIED: `is_publish_job` in the canonical
    `workflow_preflight.py` (cited by name since revision 7) matches docker pushes and gcloud deploys with its own regexes for
    the `caches` rule. "One reader" is the end state (unit I3c), not today's fact.
12. **Raw word matching misfires.** VERIFIED: `rotate-signing-keypair.yml:490` and
    `actions/sync-bundle-key/disable-superseded.sh:68` hold `cloud.googleapis.com/location` as a LABEL KEY;
    `verify-metrics-arrival.yml:184` keeps a Google URL in a variable. And six workflows run `kubectl` or
    `helm` (deploy-cluster-keyed, deploy-gke-service, manage-config-secrets, promote-image,
    repos-deploy-scope, rollback-service), which rev 2's trigger list did not contain. (§6)
13. **The release gate does not run the test suite.** `release.yml`'s header (`:10-26`) says the gate is
    `stamp_version.py --check --expect` run before the tag is created (comment read here; the steps
    were read by the critic, `:14-31`). Whether `main` requires CI is not visible from the repo. So
    "it is in `make ci`" does not prove a released tag passed the drift test. (§2)
14. **Line numbers:** `workflow_preflight.py:1042-1051` (`def fetch_callee_text`) was the CANONICAL copy's
    range on 2026-12-10; RW's vendored copy is +1. Revision 7: the canonical lines have moved since (the
    rw-pin-marker change), so the function is cited by name.
15. **A called workflow cannot reach its own repo's files with `./`,** and a composite action sees
    neither the called workflow's name nor its inputs. VERIFIED delivery patterns: a composite action
    pinned at the stamped tag (`sync-bundle-key.yml:217`), or a checkout of RW at `WORKFLOW_VERSION`
    (`env-up.yml:169-170`, `:276`).
16. **The 2026-12-08 ruling keeps read access on the deploy identity** (`DECISIONS.md:409`). RW can never
    say "this login must be blind". Recorded so nobody adds a FORBIDDEN list later.
17. **RW's own headers prescribe grants on single resources** (`rotate-signing-keypair.yml:20-23`: three
    roles, "on bundle_secret" and "on the target services"). A project-wide probe would report all
    three missing for a correct login. Hence no project-level fallback.
18. **A composite action's outputs are fixed when it is written.** VERIFIED (rev 4): the 6 RW composite
    actions that return anything declare each output under `outputs:` with a `value:` mapping
    (`actions/sync-bundle-key/action.yml:133-136`, `actions/ci-verdict/action.yml:37-40`;
    `actions/check-release-gate/action.yml:31-36` returns a JSON array in ONE output). That an
    undeclared output never reaches the caller is GitHub's documented behaviour, not run here (U19).
    Rev 3's `result_<id>` outputs, named at run time, could not have worked. (§3)
19. **Four helm deploys never have `helm` in command position.** VERIFIED (rev 4): `set -- helm upgrade
    --install ...`, optional `set -- "$@" --flag` appends, then `"$@" $EXTRA`, at
    `rollback-service.yml:441-446`, `promote-image.yml:578-583`, `deploy-gke-service.yml:397-402` and
    `deploy-cluster-keyed.yml:468-473`. None passes `--atomic` (0 hits in the four files), so each can
    stop with some resources applied. Likewise `deploy-cloudflare-worker.yml:301-307` runs wrangler as
    `npx --yes "$pkg" "${args[@]}"`: the word `wrangler` is not in command position either. VERIFIED
    (rev 5): `pkg` has TWO assignments, `pkg="wrangler"` (`:301`) and, when the version input is set,
    `pkg="wrangler@${WRANGLER_VERSION}"` (`:302`). The second is not a literal word; only its part
    before the version `@` is. It is RW's only `npx`/`dlx` call outside test fixtures (grep of
    `.github/workflows`, `actions`, `scripts`). (§6)
20. **RW makes no REST call to the Secret Manager host.** VERIFIED (rev 4, grep of `.github/workflows`
    and `actions`): 10 literal `https://<x>.googleapis.com` URLs on four hosts (monitoring 4, run 3,
    artifactregistry 2, cloudresourcemanager 1), none on `secretmanager.googleapis.com`. With a wider
    trigger list all 10 are `rest` Calls for which the secret-read build has no row. (§6)
21. **One critic example did not hold up.** Critic round 3 cites rotate-cloudflare-token as "mints, then
    revokes". Its header says a human mints the token in the dashboard (`:3-4`, a comment), and the
    only API call a grep finds is `tokens/verify` (`:78`); the file was not read whole. The other
    example stands: publish-r2-artifact uploads with `put-object` in loops (`:192`, `:394`). (§1)

## Facts the design rests on

VERIFIED in source (beyond the lines cited above):
- `gen_catalog.py` extracts inputs, secrets, outputs and per-job fields (`:174-215`), has `--check`
  (`:272-283`, `Makefile:122-124`), and traces a secret through nested `uses:` and composite actions
  for `key_recipients` (`:41-156`; decision `DECISIONS.md:425-433`).
- The robust probe: `actions/env-up/lib.sh:50-63`; used at `actions/env-up/doctor-gcp.sh:63` (B4) and
  `:117` (B8). Both ask about the PROJECT, which is right there: those needs are project-wide.
- The GAR test stub returns a body only (`tests/run_step_tests.py:521-538`).
- Credential kinds across the 48 (grep; re-counted by the critic): 26 use `google-github-actions/auth`;
  identity input names differ (`wif_provider` 20, `workload_identity_provider` 6); 4 log in more than
  once; `sync-bundle-key` logs in inside its action (`action.yml:202`); 5 use `get-gke-credentials`;
  23 take `dry_run`. Image pushes are `docker/build-push-action` steps (CRITIC), not `docker push`.
  17 lines contain `googleapis.com` (CRITIC, `.scratch/r2-googleapis.txt`).
- Four secret-value read sites: `rotate-signing-keypair.yml:226`, `:342`; `neon-backup.yml:183`;
  `actions/sync-bundle-key/read-current-bundle.sh:32`.
- `fetch_callee_text` fetches any path at a commit (canonical `:1042-1051`); `calls` caches and reports
  CANNOT-VERIFY offline (`SKILL.md:155-165`).
- env-up doctor B1-B11 (`docs/env-up.md:319-331`) mixes credential, login, API, permission, resource,
  ownership and DNS checks.
- A new `actions/<name>/action.yml` needs `docs/<name>.md` and a README link
  (`scripts/check_docs_coverage.py:45-50`).
- `make names` reads its deny-list from outside the repo (`scripts/check_names.py:9-16`).
- Only `gen_catalog.py`, `catalog.json` and `AGENTS.md` contain `inherits-caller` (RW + `~/.claude/skills`).
- `vendor.sh:14` lists five files to vendor; `command_calls.py` is not among them (it does not exist yet).
- `~/.claude` is its own git repo; its remote is private (CRITIC).
- **Release history (was U16).** 83 release tags plus the frozen `v1` alias (84 tags, VERIFIED rev 4),
  6 of the form `vN.0.0`. 8 commits added a role or permission line to an existing workflow's
  `# Required IAM` header. They first shipped in **7 releases**, all minor or patch (v1.1.0 carries
  two; v2.1.1, v2.1.2, v2.4.1, v3.8.0, v4.1.0, v5.1.1); that list is rev 3's count, not re-derived.
  **This is a floor, not a ceiling.** Only 13 workflows have such a header, and 14 of the 26 that log
  in to GCP have none (VERIFIED rev 4, grep), so a permission added to any of those 14 left no trace
  this count can see. In the other direction, commit bodies were not read, so some of the 8 may only
  have written down a need that already existed. What is known: at least 7 of 83 releases, about 1
  in 12, would have been a major under Q3 (a). The true number is higher and is NOT measured;
  measuring it means diffing each release for added credentialed calls (follow-up).

SCAN (not re-checked): 93 RW calls in the three projects; one consumer B rotator login serves 8 RW
workflows; consumer A pins 6 different RW refs and consumer B 9; no project has its own pre-check.

### Not verified (each is a measurement task in the rollout, never assumed)

- U1. Which resource types answer `testIamPermissions` over REST (secrets, Cloud Run services, jobs and
  revisions, service accounts, Pub/Sub, Tasks queues, KMS). Only project and registry forms are in RW.
- U2. Whether a grant under an IAM condition shows up when the probe names the exact resource.
- U3. How long a new grant takes to show up. U4. Whether deny policies, VPC-SC or org policies are
  reflected (a pass means "the allow side is there", never "the run will succeed").
- U5. The 100-permissions-per-call cap. U6. The project probe answering without `projects.get`
  (`docs/env-up.md:521`, INFERRED).
- U7. Whether a Cloudflare token can list its own scopes (`tokens/verify` gives validity only; the
  measurement also tries `GET /user/tokens/{id}`, CRITIC).
- U8. Whether GitHub validates a called workflow's WORKFLOW-level `permissions:` at startup.
- U9. Whether files outside an action's folder are on disk beside it. The design avoids needing it.
- U10. Whether an error body can contain the permission name. Not observed.
- U11. The command-to-permission rows come from Google's documentation; only Q6 can check them.
- U12. `kubectl auth can-i` with key-based credentials; whether `kubectl`/`helm` on GKE consume
  `container.*` IAM in these workflows (CRITIC says they do); App-token, `npm` and R2 scope probes.
- U13. Whether an earlier decision created the `# Required IAM` headers (not found in the index).
- U15. The global 2026-11-12 "runners report-only" decision was read by title only.
- U17. Whether `main` is protected by required CI (not visible from the repo).
- U18. Whether Google error bodies carry the project NUMBER and request ids (CRITIC inference). §10
  assumes they do.
- U19. That an output a composite action does not declare never reaches its caller: GitHub's documented
  behaviour, not run here. The design is right either way, and unit I4's CI self-test job proves the
  declared path on every PR.
- U20. How many calls of the new kinds (helm, kubectl, wrangler, non-secret REST) the project repos
  hold. Not readable from here. With ask 4 none of them can reach a secret-read verdict.
- U21. Why the four helm deploys omit `--atomic`: no decision found (grep of both RW logs, 0 hits).
  Not changed by this plan (follow-up).

## Design

### 1. The contract block (hand-written source, in each workflow's header)

Exactly one fenced comment block per file, inside the leading comment run (where the `# Required IAM`
header sits today, below `name:`). Real YAML behind `# `. Shape (illustrative; names are confirmed
against `catalog.json` when each workflow is converted):

```
# --- contract: read by scripts/gen_catalog.py, checked in CI ---
# requires:
#   - id: bundle-read
#     kind: gcp-iam
#     identity: service_account            # the INPUT that carries the login
#     permission: secretmanager.versions.access
#     resource: projects/{gcp_project}/secrets/{bundle_secret}   # {x} = input x
#     check: runtime                       # runtime | declared
#     on_missing: fail                     # fail | degrade | report
#   - id: unlock-repo                      # locked repository: needed to delete tagged images
#     kind: gcp-iam
#     identity: service_account
#     permission: artifactregistry.repositories.update
#     resource: projects/{gcp_project}/locations/{gcp_region}/repositories/{gar_repo}
#     when: {dry_run: false}
#     when_state: the repository has immutable tags
#     check: runtime
#     on_missing: report                   # the helper decides nothing; step `perm` does (message A)
#     verdict_step: perm
#     guards_destructive: true
#   - id: enforce-lock                     # unlocked repository under policy enforce: nice to have
#     ...same permission and resource...
#     when: {dry_run: false}
#     when_state: the repository has no immutable tags and step `policy` resolved the policy to enforce
#     on_missing: report                   # step `perm` decides: full sweep, message B
#     verdict_step: perm
# inputs:
#   service_account: {non_empty: true}
#   immutable_tags_policy: {one_of: [enforce, preserve, unlock]}   # what the workflow enforces today
# effects:
#   - kind: deletes
#     type: gar-repository                 # a row of PROBE_TYPES: what kind of resource is changed
#     identity: service_account            # whose credential performs it
#     target: "container images in {gar_repo}"
#     halfway: possible
#     when: {dry_run: false}
#   - {kind: data-egress, target: "workflow artifact holding a database dump"}
# github_token: explicit                   # or: inherits-caller, with reason:
# --- end contract ---
```

Rules:
- `kind`: `gcp-iam`, `gcp-api`, `gcp-resource`, `cloudflare-token`, `r2-keys`, `npm-token`,
  `github-app`, `github-token`, `k8s-rbac`, `custom`.
- `when`: a map of input name to a literal or a list of literals, all must match. No expression
  language; an entry needed in two situations is written twice (as the two GAR entries above).
- `when_state`: plain words for a condition the run discovers. Checked by an explicit helper call
  under the workflow's own `if:`. Statically it counts as "may be needed". **A value the workflow
  works out from several inputs belongs here, never in `when`** (critic round 4, M5). In the
  example, the policy in force is step `policy`'s output, not the input: `relock_immutable_tags:
  false` turns any policy into `unlock` (`cleanup-gar-images.yml:723-724`), and step `perm` is gated
  on `steps.policy.outputs.policy` (`:778-781`). So `pre_enforce` runs under
  `steps.immutable.outputs.immutable != 'true' && steps.policy.outputs.policy == 'enforce'`, and the
  entry's `when` holds `dry_run` only. A `when` on the input `immutable_tags_policy` would be true
  for a caller passing `enforce` with `relock_immutable_tags: false`, where no probe runs today.
  The input rule lists all three values the policy step accepts (`:714-719`): `unlock` is valid.
- `on_missing: report` means **the helper decides nothing for that entry**: it sets the outputs and
  exits 0 for every answer, a network failure included, and the workflow's own step named in
  `verdict_step:` decides. Allowed only on a `measured` type and only with a `verdict_step`, and it
  is always checked by its own `mode: one` step, never by a `mode: requires` step (§2). It exists
  for workflows that already have designed outcomes (contradiction 8).
- `check: declared` needs `why_not_runtime:`. **A `gcp-iam` entry is `runtime` only if its resource type
  has a resource-level probe; otherwise `declared`.** A project probe serves only project-wide needs.
- **Trial or measured is a property of the resource TYPE, not of an entry.** One table,
  `PROBE_TYPES` in `scripts/contract_block.py` (type, URL template, `trial|measured|no-probe`,
  evidence note), is the only place it is set. Two entries on one type can never disagree. The
  catalog shows it. `no-probe` = nothing can be asked about that type today (a Cloudflare token's
  own rights, U7; objects in an R2 bucket; a Helm release, U12); the row says why.
- `effects.kind`: `creates`, `updates`, `deletes`, `destroys`, `revokes`, `disables`, `overwrites`,
  `shifts-traffic`, `repo-write`, `data-egress`. Destructive kinds: `deletes`, `destroys`, `revokes`,
  `disables`, `overwrites`, `shifts-traffic`. Every destructive effect states three things. `type:` a
  row of `PROBE_TYPES` (what kind of resource is changed). `identity:` the input or `secrets:` name
  whose credential performs it. `halfway: possible|no`: `possible` = several separate calls, so a
  failure partway leaves some done (a loop of deletes; add a new version, then disable the old ones;
  a `helm upgrade` without `--atomic`); `no` = one call that either happens or does not.
- **Guard rule (generator).** Every `halfway: possible` effect of type T performed by identity I needs
  exactly one of: (a) a `guards_destructive: true` entry with `identity: I` whose `resource` is of
  type T, with T `measured`; or (b) `unguarded_reason:` in one of three FIXED forms. Free text is
  rejected for every effect, GCP or not.
  - `pending-measurement:T`. T must equal the effect's `type`. Accepted while T is `trial`, and while
    T is `measured` as long as THIS workflow's `precondition_check` default is still `warn`. It fails
    once T is `measured` AND this workflow's default is `strict`. So a guard is switched on by the
    change that makes its own workflow `strict`, and measuring a type never forces a change on a
    workflow in another group (critic F3). Example: the secret type is proven by group 1's runs;
    cleanup-secret-versions (group 2, still `warn`) keeps `pending-measurement:secret` and builds.
  - `no-probe:T`. Accepted only while T's row says `no-probe`. If a probe is found later, the row
    becomes `trial`, every `no-probe:T` fails the build and is rewritten to `pending-measurement:T`:
    a change of text only, no behaviour change.
  - `recovery-path`. Accepted only in a workflow listed in `RECOVERY_WORKFLOWS` (next rule).
  A `guards_destructive` entry on a `trial` or `no-probe` type is an error (a fail-closed check on an
  unproven probe could stop every run). So is one in a workflow whose default is `warn`, except the
  two GAR workflows, whose guards exist today (a fixed list of two). `halfway: no` needs no guard.
- **Recovery rule (generator and helper; critic F7).** `RECOVERY_WORKFLOWS` in
  `scripts/contract_block.py` starts as `rollback-service` alone. Each Phase D unit answers "is this
  a rollback or restore path?", and adding a name is an owner decision. In such a workflow: no
  `guards_destructive` entry is allowed; every permission entry is advisory under `warn` AND under
  `strict` (a missing or unreadable answer is a warning and the run continues); its `halfway:
  possible` effects carry `unguarded_reason: recovery-path`. Input rules still apply where the
  contract writes one. **The rule binds the HELPER only; the workflow's own refusals stay as they
  are** (critic round 4, L6): rollback-service exits 2 on an empty `bundle_secret` with
  `mode=to_revision` (`rollback-service.yml:481-484`, VERIFIED rev 5), an owner-ruled refusal
  (ARCHIVE `:406-410`, 2026-10-21, item 2). The catalog shows `recovery_path: true`.
- **Ships guarded from day one:** cleanup-gar-images, retire-gar-packages. The registry row enters
  `PROBE_TYPES` as `measured` **by grandfathering, and its evidence note says so**: both workflows act
  on this probe today (`cleanup-gar-images.yml:789-829`, `retire-gar-packages.yml:245-262`) and the R0
  pins hold that behaviour still. §5's evidence (1) and (2) for it is collected from group 0's runs
  and added to the row; adoption does not wait for it. **Ships with `pending-measurement`:**
  rotate-signing-keypair and sync-bundle-key (disable versions), cleanup-secret-versions (destroy),
  cleanup-cloud-run-revisions (delete). **Ships with `no-probe`:** any workflow whose unit finds a
  `halfway: possible` effect on a type nothing can be asked about, for example a loop of R2
  `put-object` calls or a helm deploy. **Ships with `recovery-path`:** rollback-service.
- **The generator fails, loudly, on:** a malformed block; an unknown key; a `{x}` naming no input; an
  `identity` that is not an input; a second block; a comment line starting `# requires:`, `# effects:` or
  `# --- contract` outside a well-formed fence; a workflow that uses `actions/preconditions` with no block;
  a destructive effect with no `type`, a `type` that is no `PROBE_TYPES` row, or an `identity` that is
  neither an input nor a `secrets:` name; an `unguarded_reason` outside the three fixed forms; a
  `report` entry with no `verdict_step` or with no `mode: one` step of its own (§2); an expression
  that reads a helper-step output which the action's `action.yml` does not declare; a helper step
  that passes `contracts_path` anywhere but `ci.yml`'s `preconditions-selftest` job, looked for in
  every file under `.github/workflows/` and every `actions/*/action.yml` (§3; critic round 4, L2).
- No block and no helper step = "not adopted". Never "needs nothing".

### 2. What the catalog gains (generated, same file, same `--check`)

Per workflow, the key `contract` is **always present**: `null` when not adopted, otherwise
`{requires, inputs, effects, github_token, complete}`; "needs nothing" is `requires: []`. An older
tag's catalog has no `contract` key: **key absent = `null` = CANNOT-VERIFY; no reader may default it**.

`requires` is **traced through nested `uses:`** like `key_recipients`: env-up's list includes its seven
callees' needs, each with `via:` and the identity mapped back through the `with:` line. A nested callee
that is not adopted gives `complete: false` (CANNOT-VERIFY for readers). Composite actions carry a
block in `action.yml`.

Top level: `probe_types` (from `PROBE_TYPES`) and
`contract_checks: {drift_rules: <version>, passed_digest: <sha256>}`. **The digest proves the drift
test RAN and PASSED on exactly these contracts:** the generator calls the drift checker as a library
(`verify(contracts) -> digest`, raising on any finding) and writes the digest it returns. With no
checker, a skeleton checker (returns no digest) or any finding, the generator refuses to write a
non-null `contract`. `--check` recomputes it in CI. The digest is a hash of the contracts only; what
makes it sound is that `--check` does not compare a stored hash: it re-runs `verify()` against the
workflow code and the permission rows as they are now, so a code change under an unchanged contract
is still re-checked. And because CI on `main` cannot be assumed (U17), **`release.yml` runs
`make catalog contract-drift` before it creates the tag** (unit I4). That holds for tags cut by
`release.yml`. Its header (`:16-30`) only advises against a hand-run `git push --tags` and cannot
prevent one, and `ci.yml` on a tag push runs after the tag exists: a hand-pushed tag is outside this
guarantee, and the release doc says so (D1).

**Placement is checked** (the steps are hand-placed). An **entry** is one thing a helper step
evaluates: one `requires` entry in `mode: requires` and `mode: one`; one input NAME of the
contract's `inputs:` map, with all its rules, in `mode: inputs`. The rules:
- for every identity with a `runtime` entry that has NO `when_state` and is not a `report` entry: a
  `mode: requires` step with that identity after its login step in the same job;
- for every `when_state` entry AND every `report` entry: its own `mode: one` step naming its id. A
  `report` entry has one whether or not it has a `when_state` (critic round 4, M3);
- **only if the contract's `inputs:` map is not empty:** a `mode: inputs` step before the login in
  every job that has one. With an empty map no such step is required, and one that is present is an
  error (critic round 4, M4). `non_empty` on a login input is never added automatically: 5 workflows
  declare `service_account` as `required: false` (VERIFIED rev 5: promote-image,
  manage-config-secrets, bootstrap-cf-service, rollback-service; corrected 2026-12-11 by the PR-3
  doc-review, re-verified by the dispatcher: also validate-alerts, which needs it only with
  `gcp_project`), so a unit writes that rule only
  where an empty value cannot work today;
- every helper step's `workflow:` equals the file it sits in.

**No step may select zero entries** (critic F6), in any mode: a `mode: requires` step for an identity
whose runtime entries all carry `when_state` or are `report` entries is an error. So
cleanup-gar-images, whose two runtime entries are both `report` entries on a state the run
discovers, gets one `mode: inputs` step (its contract has input rules), two `mode: one` steps, and
no `mode: requires` step.

**The verdict-step check is an exact match, never a substring** (M3). Take a `report` entry checked
by the `mode: one` step whose step id is S. The step named in its `verdict_step` must come after S
in the same job and must hold, in its `if:`, `env:`, `with:` or `run:`, the reference
`steps.S.outputs.result` as a whole token: the character after `result` is not a letter, a digit,
`_` or `-`. So `steps.S.outputs.results` does not satisfy it, and neither does the `result` of
another step. A verdict step that serves two entries (`perm` in cleanup-gar-images) must reference
both steps. The generator can check that the verdict step exists and reads the right output; it
cannot check its logic, which is what the per-workflow pins are for (R0).

GitHub token fields (bug fix): each job's EFFECTIVE grant (job's own, else workflow-level, else
`inherits-caller`), kept under the present key `declared_permissions`, with a new sibling key
`permissions_source: job|workflow|caller` (build-readiness C5: one new key, and a changed VALUE for
every job with no block of its own).

The generator also writes `actions/preconditions/contracts.json` (run-time subset per workflow and
action, with each workflow's `recovery_path`, plus `probe_types`), under the same `--check`, so the
helper reads a file in its own folder. That file lists each workflow's OWN `requires` entries only:
the entries traced from a callee, which the catalog shows with `via:`, are not in it, because each
workflow checks its own needs in its own job (build-readiness C7.1, revision 10).

### 3. The run-time helper: `actions/preconditions`

A composite action at the stamped tag (the `sync-bundle-key.yml:217` pattern). `lib.sh` holds the one
probe function in `env-up/lib.sh:50-63`'s form, taking the resource URL; env-up sources it from its
existing checkout. Every step passes what a composite cannot see:
`with: {workflow: <file stem>, inputs: ${{ toJSON(inputs) }}, mode, identity, id,
check: ${{ inputs.precondition_check }}, reason: ${{ inputs.precondition_check_reason }}}`.
Modes: `inputs` (before any login), `requires` (after each login, per identity), `one` (a single
entry named by `id`; this is how a `when_state` entry is checked, under the workflow's own `if:`).

**Result interface: three fixed outputs, declared in `action.yml`** (critic F2). A composite action
can return only the outputs its `action.yml` declares with a `value:` mapping (contradiction 18), so
no output name is ever built at run time.

| Output | In `mode: one` | In `mode: requires` and `mode: inputs` |
|---|---|---|
| `result` | `granted`, `missing`, `bad-answer`, `no-transport`, or `skipped` when the entry's `when` is false | empty |
| `http` | the HTTP status; empty for `no-transport` and `skipped` | empty |
| `results` | one line of JSON, always set: `{"mode", "entries": {"<id>": {"result", "http", "status"}}, "examined", "missing", "cannot_verify"}`, with `status` one of `checked`, `trial`, `declared`, `skipped` | the same |

`action.yml` maps each to the one inner step (`value: ${{ steps.check.outputs.result }}`, and the same
for `http` and `results`). A workflow's own step reads one entry as `steps.<step id>.outputs.result`
after a `mode: one` step, or as `fromJSON(steps.<step id>.outputs.results).entries['bundle-read'].result`
after a `mode: requires` step, and so keeps its designed outcomes and its own output names. One output
carrying JSON has a precedent in RW (`actions/check-release-gate/action.yml:31-36`). One optional
input, `contracts_path` (default: the `contracts.json` beside the action), exists only so RW's own
CI can run the action against a fixture (I4's self-test job). The generator rejects it everywhere
else (§1), so no production workflow can point the helper at a fixture and pass every check.

**What `entries` and `examined` mean in each mode** (critic round 4, M4). In `mode: requires` and
`mode: one`, `entries` is keyed by the `requires` id and `examined` counts permission entries. In
`mode: inputs`, `entries` is keyed by input name, one per input that has rules: `result` is `ok` or
`violated`, `http` is empty, `status` is `checked`, and `examined` is the number of inputs whose
rules were evaluated. The generator never asks for a `mode: inputs` step in a workflow with no input
rules (§2), so `examined` is at least 1 in every mode, and 0 is the helper's error.

Answers: **granted** = HTTP 200 and the permission is in the returned list. **missing** = HTTP 200
without it. **bad-answer** = any other HTTP status, or a 200 that is not the expected JSON (the body's
text is never searched for the name). **no-transport** = curl itself failed; there is no HTTP status.

| Entry | Answer | `warn` | `strict` |
|---|---|---|---|
| plain, `fail` | missing | warning, continue | stop before any write |
| plain | bad-answer or no-transport | CANNOT-VERIFY warning, continue | same (the real step fails on its own if the grant is absent) |
| guard, `fail` | missing or bad-answer | **stop**, "nothing was changed" | stop |
| guard, `degrade` | missing or bad-answer | degrade, mandatory warning | same |
| guard, `fail` or `degrade` | **no-transport** | **stop** (the step fails) | stop |
| non-guard `degrade` | missing, bad-answer | degrade with warning | same |
| non-guard `degrade` | no-transport | CANNOT-VERIFY warning; treated as missing | same |
| **`report`, guard or not** | any of the four | **the helper decides nothing:** it sets `result` and `http`, prints one notice line and exits 0. The entry's `verdict_step` decides, and must fail on `no-transport` and on any value it does not know | same |
| any permission entry in a `RECOVERY_WORKFLOWS` workflow | missing, bad-answer, no-transport | warning, continue | **same as `warn`**: the helper never stops (the workflow's own refusals are untouched, §1) |
| any entry on a `trial` type | any | one notice line; never a warning, never a stop | same |
| any | HTTP 404 on the resource | "the resource does not exist" (never "permission missing"), then as bad-answer | same |
| input rule `non_empty` on an identity or credential input | empty | **stop** (such a run cannot work today either) | stop |
| input rule `one_of` / pattern, newly added to an existing workflow | violated | warning, continue | stop |
| input rule the workflow already enforced before adoption | violated | stop, unchanged message (pin) | stop |

This reproduces today's GAR behaviour in every case except the bug (contradiction 7 b). All three GAR
entries are `report` entries with `verdict_step: perm`, so in both workflows the step `id: perm` stays
the workflow's own verdict step, with its output names and its messages. cleanup-gar-images has two
`mode: one` steps, `pre_unlock` under the locked-repository `if:` and `pre_enforce` under the
unlocked-and-`enforce` `if:`; `perm` reads the `result` of whichever ran (critic F5):
- `no-transport`: `perm` exits non-zero and nothing is deleted, **in both states**, as the curl line at
  `:789-793` does today. Rev 3 let the unlocked + `enforce` case run the full sweep after a network
  failure; that was a behaviour change nobody asked for, and it is gone.
- `missing` or `bad-answer`: `can_update=false`; locked = `degraded=true` and message A; unlocked +
  `enforce` = message B and the full sweep. Exactly as now (an HTTP error has no grep match today).
- `granted`: `can_update=true`.
- any other value: `perm` exits non-zero.

retire-gar-packages has one `mode: one` step; its `perm` stops with its present error text on
`missing` and `bad-answer`, and exits non-zero on `no-transport`. The four cleanup readers (`:834`,
`:844`, `:983`, `:1085`) and retire's two (`:271`, `:322`) are untouched.

The trial notice line, fixed text so projects can report it:
`precondition-trial: id=<id> type=<type> http=<status> asked=<n> granted=<permission names or ->`.
It contains no resource name and no identity. Under `strict`, a missing permission is re-asked a
bounded number of times ("granted recently? it can take a few minutes", U3). `declared` entries are
printed, not probed. Last line, always, in `mode: requires` and `mode: one`: `preconditions: examined
N entries (C checked, T trial, D declared only, S skipped by when), W left to a mode: one step,
M missing, V cannot-verify, mode=<warn|strict|recovery>`. `W` entries (every `when_state` and every
`report` entry of the step's identity; C7.1, rule 4) are named in the log and are not part of `N`. In
`mode: inputs` the last line is
`preconditions: examined N inputs with rules (K violated), mode=<warn|strict|recovery>`. **A step
that selects zero entries is an error, in every mode** (the generator rejects that placement first,
§2). This replaces rev 3's "zero for a workflow that has entries", which the pilot's own shape
would have hit.

### 4. The override

Two optional inputs on every adopted workflow (names per Q2): `precondition_check: strict|warn` and
`precondition_check_reason`. A caller that sets `warn` where the default is `strict` must give a
reason; the helper fails on an empty one and the fleet checker reports the call. In a
`RECOVERY_WORKFLOWS` workflow the default stays `warn` for good, and a caller's `strict` applies to
its input rules only (§1).

### 5. What can be checked when (honest table)

| Precondition | PR time (fleet checker) | Run time | Otherwise |
|---|---|---|---|
| input not empty / allowed value | yes, for literals | yes, always | |
| GCP permission on one resource | only "blind login handed to a secret reader" | only by a probe on that resource; `trial` until the type is measured | `declared` where no resource probe exists |
| GCP permission that is project-wide | no | yes, the project probe | |
| "must NOT hold X" | blind list only | **no, by design** | the login owner's list |
| deny policy, VPC-SC, org policy | no | no (U4) | not covered; documented |
| API enabled, resource exists | no | yes (doctor B3, B5) | |
| second identity (env-up) | no | yes, one call per login | |
| Cloudflare token | no | valid or not; scopes unknown (U7) | scopes declared |
| R2 keys, npm token | no | at most "accepted" (U12) | rights declared |
| GitHub App key | which workflows receive it | "the mint worked" | app permissions declared |
| GITHUB_TOKEN grant | yes: catalog vs caller's `permissions:` | GitHub, at startup | |
| Kubernetes rights | no | maybe (U12) | declared until measured |
| side effects, data egress | catalog diff review | no | declared; partly cross-checked (§6) |

**When a resource type moves from `trial` to `measured`.** Evidence, all sanitised (§10), recorded in
the `PROBE_TYPES` row: (1) a run where the trial line says `http=200` with the permission in `granted`
AND the real step then succeeded; (2) a run where it says `http=200` without the permission AND the
real step then failed with permission denied; (3) before any entry on the type goes `strict`: one case
of a grant under a condition, with its answer (U2). (1) comes from normal project runs. (2) and (3)
need a login known to lack the grant, or a conditional one: the Q6 sandbox is the clean source;
without Q6, a project session's deliberate one-off run. Until (1) and (2) exist the type stays `trial`.
The registry row is the one exception: grandfathered as `measured` (§1).

**What a type becoming `measured` changes, per workflow.** On `warn`, its silent trial notices become
warnings. On `strict`, its plain entries can now stop a run (hence §9's major). It never switches a
guard on: that waits for the workflow's own `strict` flip (§1), so one group's measurement cannot
change another group's destructive path.

### 6. One command classifier, two users; and the drift test

**The module.** `scripts/command_calls.py` in the canonical workflow-preflight skill, vendored into RW.
Interface, as accepted by the secret-read plan (its paragraph "Where the rules are built"), with its
two conditions accepted here and the additions of ask 4 marked:

```
calls(root, workflow_path) -> list of Call
Call: workflow, job, step, file, line, kind, words, identity, classified, why,
      target                                                         # ask 4 (additive)
reach(root, workflow_path) -> followed actions and scripts, references not followed,
                              each login step with its identity      # ACCEPTED (additive)
register(kind, detector)      # ONE registration per kind; a second is an error
TRIGGERS                      # maps each trigger to its ONE kind       # ask 4
SECRET_READ_SCOPE             # the Calls `secret-reads` may count      # ask 4
```

- **Settled details of this interface (2026-12-11, build-readiness):** the import direction, the `Call`
  container and its `step`, `file`, `line` and `words`, the `TRIGGERS` key shape, the detector contract of
  `register()`, the `config=` keyword, what `reach()` returns, and how the secret-read plan's rule 4 text
  search becomes Calls are fixed in "Build-readiness: decisions for builders", block X1-X10, at the end of
  this plan. That block is word for word the same in both plans.
- **Unclassified = one `classified: False` Call per call site** that could not be read, plus a per-step
  fallback: a step with a trigger hit and no Call at all yields one. (Accepted; rev 2 said "one per step".)
- **A trigger is matched in cleaned text, in command position, never as a raw substring.** `gcloud`,
  `gsutil`, `bq`, `kubectl`, `helm`, `wrangler`, `docker push`/`buildx --push` as command words; a URL
  token (`scheme://host/...`) whose host is on the host list (`*.googleapis.com`, `*.pkg.dev`,
  `api.cloudflare.com`); a Python `urlopen`/`requests`/`urllib` call with such a URL; a `uses:` of a
  listed action. So a label key such as `cloud.googleapis.com/location` (no scheme) is not a hit, and
  message text is already removed by the secret-read plan's cleaning rule 1. A URL held in a
  variable (`API="https://monitoring.googleapis.com/..."`) IS a hit: the `rest` detector follows a
  literal assignment to the HTTP call that uses it; if it cannot, that call site is unclassified.
- **Every trigger belongs to exactly one kind** (`TRIGGERS` maps trigger to kind), so a hit always
  yields a Call OF THAT KIND, classified or not. Trigger kinds: `gcloud` (the `gcloud` word only),
  `client-library`, `rest`, `action`, `image-push`, `k8s` (`kubectl`, `helm`), `gcp-cli` (`gsutil`,
  `bq`; RW runs neither today, grep), `cloudflare-cli` (`wrangler`).
- **A listed action is a trigger of its own, with its own kind** (critic round 4, M2).
  `docker/build-push-action` maps to `image-push`, never to `action`, so one step gives exactly ONE
  Call. RW's three image pushes are all this action (VERIFIED rev 5: `deploy-cloud-run.yml:460`,
  `deploy-gke-service.yml:327`, `deploy-cluster-keyed.yml:340`; no `docker push` command line). Its
  `with.push` is read exactly as `is_publish_job` reads it today (canonical `:1866-1869`): set and
  not the literal `false` = a push, words `("buildx", "push")`; otherwise words `("buildx",
  "build")`, which `caches` does not count. `google-github-actions/get-gke-credentials` (5 sites)
  maps to `action`; its target has no secret-read row, so it is outside `SECRET_READ_SCOPE`.
- **Two more kinds are resolver outcomes, not trigger kinds** (no trigger maps to them; critic round
  4, L4): `unknown` = a `"$@"`, array, variable or runner-function call whose command word cannot be
  resolved to a literal (owned by the secret-read build); `pkg-runner` = a package-runner call whose
  package name cannot be resolved (owned by I3a, below).
- **`Call.target` says what was called** (L3): for `rest` the URL's host, lower-cased, port removed;
  for ANY Call that comes from a `uses:` step (kind `action` or `image-push`) the action's
  `owner/repo[/path]`; for `client-library` the service of the matched call, today always
  `secretmanager`; for `pkg-runner` the runner word (`npx`, `pnpm`, `yarn`); the command word
  otherwise; empty for `unknown`.
- **Command position includes a word the shared resolver reaches** (secret-read rule 3): the leading
  word of a `set -- ...` list or an array that a later `"$@"` or `"${a[@]}"` runs. Not resolvable =
  one `unknown` Call, never silence.
- **The package-runner rule** (critic round 4, M1). Owner: I3a, as an in-place edit of the shared
  resolver after the secret-read build, like the REST edits in the owner table; that plan's rule 3
  names I3a as the owner. The package word after `npx`, `pnpm dlx` or `yarn dlx` and their flags is
  in command position, followed through literal assignments when it is a variable. **The version is
  stripped first:** the package name is the text before the first `@` that is not the word's first
  character (`@org/tool@2` keeps `@org/tool`), and only that name has to be literal. RW's own shape
  (contradiction 19), `pkg="wrangler"`, then `pkg="wrangler@${WRANGLER_VERSION}"`, then `npx --yes
  "$pkg" "${args[@]}"`, resolves both assignments to `wrangler` and is ONE classified
  `cloudflare-cli` Call, words `("wrangler", "deploy")`, at the `npx` line. A literal name that is
  no trigger (`npx playwright test`) gives no Call. A name that cannot be resolved (`npx "$TOOL"`,
  `TOOL` from an input) is ONE `classified: False` Call of kind `pkg-runner`, **never `unknown`**.
  `pkg-runner` is outside `SECRET_READ_SCOPE` because the gcloud CLI is not run through an npm
  package runner (INFERRED, a design opinion; no registry was queried). The drift test counts it as
  `UNCLASSIFIED`, so it is never silent. Before I3a, `npx` is a literal command word that is no
  trigger and the site yields no Call (that plan pins this).
- **I3a adds no new way to produce `unknown`.** Every word its rules newly reach lands in a kind
  outside `SECRET_READ_SCOPE`; `unknown` keeps coming only from the forms the secret-read build
  itself resolves.
- **`set -- helm ...; "$@" $EXTRA` (the four sites of contradiction 19) is ONE classified `k8s` Call
  per site:** words `("helm", "upgrade")`, target `helm`, reported at the line of the `"$@"` that
  runs it. The conditional appends (`set -- "$@" --values ...`) and the unquoted `$EXTRA` tail only
  add flags and keep the leading words (the secret-read plan's append rule). Before I3a registers
  `k8s`, `helm` is not a trigger and the site yields no Call (that plan's own test says so). From
  I3a on it is never silent: with the `k8s` detector absent, or unable to read the words, the site is
  one `classified: False` `k8s` Call.
- **Honest limit:** a credentialed tool that is not in `TRIGGERS` is invisible. The list is the
  guarantee, so every workflow unit's checklist asks "does this file run a credentialed tool that is
  not a trigger?", and adding a trigger with no detector makes its calls unclassified, not skipped.

**Who owns which detector (one owner, one registration each):**

| Kind | Registered and owned by | This plan's part |
|---|---|---|
| `gcloud`, shared cleaning, following, identity (rules 1-6 of that plan's "Rule specification") | secret-read build | none |
| `rest` (first row: Secret Manager `:access`), `action` (first rows: `get-secretmanager-secrets` and, since that plan's owner ruling BR-Q1 (a), `deploy-cloudrun`), client-library read | secret-read build | **I3a adds rows and edits these detectors in place, after that build**: all listed hosts, the variable-held URL, Python HTTP calls, an `ACTION_ROWS` row for `get-gke-credentials`. No second `register`. `docker/build-push-action` is NOT a row here: it is an `image-push` trigger (next row). |
| `image-push` (`docker push`, `buildx --push`, and the `docker/build-push-action` step), `k8s` (`kubectl`, `helm`), `gcp-cli` (`gsutil`, `bq`), `cloudflare-cli` (`wrangler`) | this plan, I3a | registers all four |
| The package-runner rule inside the shared resolver, and its outcome kind `pkg-runner` | this plan, I3a: an in-place edit after that build. No `register` (it is a resolver outcome, not a detector) | builds it; R3a tests it |
| `unknown` (command word not resolvable), `Call.target`, the trigger-to-kind map, `SECRET_READ_SCOPE` | secret-read build (ask 4) | none; R3a tests them from this side |

**Which kinds feed which check (critic F1).** One module, one trigger list, three readers. Each reader
counts and judges only its own kinds:

| Check | Counts and judges | Never sees |
|---|---|---|
| `secret-reads` (its `G`, `UNRESOLVED`, `DEPLOY_READ`, `BLIND_READ`) | `gcloud`, `client-library`, `unknown`; `rest` only when `target` is a host with a secret-read row (today `secretmanager.googleapis.com`); `action` only when `target` is an action with a row built by the secret-read build (today two: `get-secretmanager-secrets`, a read, and `deploy-cloudrun`, a deploy, added by that plan's owner ruling BR-Q1 (a)). This set is the module constant `SECRET_READ_SCOPE`, owned by the secret-read build: written out as literals, never computed from `REST_ROWS` or `ACTION_ROWS`, so a row I3a adds cannot widen it (L3). | `k8s`, `image-push`, `gcp-cli`, `cloudflare-cli`, `pkg-runner`, `rest` and `action` on any other target, and every kind registered later |
| contract drift (`make contract-drift`) | every kind | nothing |
| `caches` (after I3c) | `image-push`, and `gcloud` deploy rows | everything else |

So the secret-read check keeps seeing exactly what its own build's trigger list shows it, and
**I3a, which widens `TRIGGERS` AND the resolver, changes no secret-read count and no secret-read
finding**, in RW or in a project repo. That holds only because every new resolver path ends in an
out-of-scope kind. Rev 4 sent an unresolvable `npx` package word to `unknown`, which is in scope;
RW's own wrangler step would then have moved `G` from 2 to 3 (critic round 4, M1). Without the filter: RW's four helm sites and 10 Google REST URLs (contradictions 19,
20) would enter that check's `G`; RW runs it with `enforce: true`, so `make preflight` would go red
on I3a's merge; and in a project repo with a blind list every unreadable `wrangler` or `kubectl` call
would become an `UNRESOLVED`. **Kind alone is not enough for `rest` and `action`** (a call to the
monitoring API and a call to Secret Manager share the kind `rest`), which is why `Call.target` exists.
`unknown` is in the scope of `secret-reads` and of the drift test on purpose: a call whose tool is
not known could be a gcloud read. `caches` does not read it (L4). `gsutil` and `bq` get their own kind because neither can read Secret Manager (INFERRED, a
design opinion: neither tool has a Secret Manager command). The two numbers called `G` are
different: `secret-reads` prints its in-scope count, `contract-drift` counts every kind.

**Confirmed here: the secret-read plan's two labelled choices.**
1. **The `words` of its two built rows.** The REST row carries `("secretmanager", "versions",
   "access")`: confirmed. `gcloud_permissions.py` keys `rest` + that tuple to
   `secretmanager.versions.access`. Its rev 8 did not write the action row's tuple out; confirmed as
   the SAME tuple under kind `action` (same permission, the kind tells them apart), and its rev 9
   now states it. Both are pinned by that plan's module test, so a change breaks there first.
   **A third built row since revision 8** (that plan's owner ruling BR-Q1 (a), its rev 13): the
   `action` row of Google's `deploy-cloudrun`, words `("run", "deploy")`. There is nothing to confirm:
   the tuple is the owner's. `gcloud_permissions.py` gets no row for it in this plan, because RW uses
   that action 0 times (VERIFIED rev 8, grep of RW `.github/` and `actions/`); if RW ever uses it,
   the drift test sees the Call and reports that it has no permission row.
2. **Its `TRIGGERS` holds only what has a row.** Confirmed: in that build `TRIGGERS` holds `gcloud`,
   the client-library pattern, and exactly one host and two actions that have a row (two actions
   since that plan's owner ruling BR-Q1 (a); before it, "the one host and the one action"). I3a
   widens it. Because of the scope filter the widening needs no re-recording of that plan's gates
   (`G` = 2 on RW in its step 5; `G` = 0 for infra-provisioning in its step 6). Instead, I3a's
   real-tree control re-runs `secret-reads` on RW and must get the identical summary line.

**Cross-plan state after the secret-read plan's rev 10.** Asks 1-3 of rev 3 (table-driven `rest` and
`action`; the `vendor.sh` file list; citation by heading) were taken in its rev 8, which also corrected
its old sentence that this plan "registers" `rest` and `action`. **Ask 4, written into its rev 9 by
this revision** (its "Change note: ask 4"): (a) `G` and `UNRESOLVED` count only Calls in
`SECRET_READ_SCOPE`, and the summary label says "in scope"; (b) `Call` gains `target`, and `TRIGGERS`
maps each trigger to one kind; (c) the shared resolver is kind-neutral: it hands a resolved word list
to the detector that owns its leading word, and an unresolvable word is kind `unknown`; (d) its rev 8
sentence asking I3a to re-record its gates is withdrawn. **Added to ask 4 by this plan's rev 5, in
its rev 10** (its "Change note: contract-plan critic round 4"): (e) `SECRET_READ_SCOPE` is a literal
set and names `pkg-runner` as out of scope; (f) its rule 3 names I3a as the owner of the
package-runner rule and pins that `npx "$X"` is no Call in its own build; (g) `Call.target` is
defined for `client-library` and for a `uses:` step of any kind, with the host lower-cased and its
port removed. That plan's owner confirmed ask 4 on 2026-12-11 (ruling (A)), so (a)-(c) and (e)-(g)
are accepted and I3a is no longer blocked on (a). (Before that, I3a was blocked: the trigger list is
not widened in a module whose other reader counts every kind.)

**The known second reader.** `is_publish_job` (canonical `:1852-1870`) reads step text for the `caches`
rule. Unit I3c moves its docker-push and gcloud-deploy matching onto `calls()`, pinned by a test that
`caches` verdicts on RW's tree and on its fixtures do not change. Until I3c lands, "one reader" is
false and the SKILL text says so.

**The drift test: `scripts/check_contract_drift.py` (`make contract-drift`).** For each adopted workflow:
`calls()`, map each Call through `scripts/gcloud_permissions.py` (rows by kind + words; flag rows such
as `--service-account` adding `iam.serviceAccounts.actAs`; `k8s` rows map to `k8s-rbac` entries; each
row has `effect:` and a source note), compare with `requires`.
- Findings: `UNMAPPED`, `UNCLASSIFIED` (never a pass), `UNDECLARED`, `STALE` (unless `source: manual`
  with a reason), `EFFECT_UNDECLARED`. "A deploy job reads a secret" stays the secret-read plan's.
- **Waivers** for `UNCLASSIFIED` and `UNMAPPED` only, in RW's `.workflow-preflight.json` under
  `contract_drift.waivers`, in a NEW shape: `{site: "<file>:<distinctive text>", code, reason}`.
  (`caches` keys its waivers by job, `{job: "<wf>:<job>", code, reason}`,
  `.workflow-preflight.json:10-13`; a job is too coarse here, where one job can hold a readable call
  and an unreadable one.) Matched by text, never by line number. Counted in the summary. A waiver that
  matches nothing is `WAIVER_STALE` and fails. A waived site is excluded from the digest's "passed"
  claim by name: the catalog lists `waived_sites` per workflow, and I6 treats a workflow with a waived
  site in a secret-related file as CANNOT-VERIFY.
- Summary: `contract-drift: examined W workflows (A adopted, N not adopted), C calls (M mapped,
  U unmapped, G unclassified, X waived), K findings`. Zero workflows exits 2. This `G` counts every
  kind; it is a different number from the `G` that `secret-reads` prints.

### 7. GITHUB_TOKEN grants (direction 7, reconciled with 2026-08-11)

**Reuse, not supersede.** `ci-go:badges` and `ci-node:badges` inherit the caller's grant on purpose
(ARCHIVE `:3904-3925`). Generator rule: every job's effective grant is explicit, except jobs whose
contract says `github_token: inherits-caller` with a reason (today exactly those two). Narrowing is
safe; **raising** a grant is a major release. Unused write scopes are left to zizmor (I1 confirms).

### 8. The PR-time rule in the fleet checker (secret-read plan Q3, phase 2)

Inside `secret-reads`, for each hand-off the phase-1 code lists: resolve the pin as `calls` does, fetch
`catalog.json` at that commit, read the workflow entry.
- **Finding** (working name `BLIND_HANDOFF`; the code name is the secret-read plan's): a `gcp-iam` entry
  with `secretmanager.versions.access` whose `identity` is the input the blind login was passed to,
  and whose `when` matches the caller's literal `with:` values or cannot be decided.
- **CANNOT-VERIFY, never a pass:** `contract` key absent; `null`; `complete: false`; no
  `contract_checks.passed_digest`; a waived site in a file that reads secrets; the fetch fails.
- Verified clean, counted: adopted, complete, digest present, no such entry.
- Narrow on purpose: only hand-offs of a blind login. An empty blind list makes no fetch.
- Whether a finding blocks follows `secret_reads.enforce` (secret-read plan Q4).

### 9. Semver text to add (wording for RW, consumer-neutral)

- A newly needed permission or precondition, or a raised GITHUB_TOKEN grant: major. (Q3)
- Writing down a permission the code already uses: minor while the workflow's default is `warn`;
  under `strict`, major unless `when` limits it to exactly the path that uses it. A `declared` entry,
  or an entry on a `trial` type, is never a contract change.
- A resource type going `trial` to `measured` is ONE change to one table row, released when its
  evidence exists: minor if every workflow with an entry on that type is still on `warn`; **major if
  any of them is already `strict`** (a probe that could not stop a run now can). It never switches a
  guard on, in its own group or in another.
- **Switching a guard on** (replacing `pending-measurement` with `guards_destructive`): a behaviour
  change on a destructive path, so major under `README.md:194-196`. It happens in the release that
  makes THAT workflow `strict` (its group's major): not earlier, not on its own, and not because
  another group measured the type. The generator enforces both directions (§1).
- A new input rule (`one_of`, pattern): minor under `warn`, major under `strict`.
- Adding the override inputs with default `warn`: minor. Changing a default to `strict`: major.

### 10. Nothing project-identifying enters RW

A project's reply contains service-account emails, project ids and NUMBERS, provider paths, secret
names, request ids and run URLs (U18 assumes Google's error bodies carry the number).
- **RW fixtures and RW `DECISIONS.md` hold sanitised text only.** Kept verbatim: the HTTP status, the
  JSON KEYS, permission names, and Google's own constant error codes and reasons. **Every other
  VALUE is replaced:** `consumer A-D`, `proj-a`, project number `000000000001`,
  `sa-a@proj-a.iam.gserviceaccount.com`, `secret-a`, `repo-a`,
  `projects/000000000001/locations/global/workloadIdentityPools/pool-a/providers/provider-a`,
  request and trace ids `req-0001`. No run URL, run id or org name.
- **Raw replies stay private** in the devops register (`~/.claude/learnings/`, in the private
  claude-config repo, CRITIC), with the mapping from `consumer A` to the real name only there.
- Done by the unit that writes the fixture, checked by reading the diff; a 12-digit number or an
  `@...iam.gserviceaccount.com` other than the placeholders fails a fixture lint in R2's test file.
  `make names` runs after, as the backstop only.

## Owner questions

**Q1. Where does a person write the list of what a workflow needs?**
Example: `neon-backup` needs to read one secret. Today that is a free-text comment at the top of the
file (13 workflows have one). A tool cannot read free text, so the list needs a fixed shape somewhere.
GitHub's file format has no slot for it: the linter rejects any extra key (checked).
- (a) **A fixed-shape comment block in the workflow's header**, next to the inputs. One file to review;
  replaces the 13 comments. Two costs. It is a comment, so only our generator reads it: a typo in its
  first line would make it invisible, which is why the generator fails on any contract-looking comment
  outside a proper block. And the check steps are still placed by hand, so the generator also fails
  if a listed need has no check step after its login.
- (b) **A second file per workflow.** Real YAML, so any YAML tool catches typos. Cost: two files to
  review, and a workflow can change with nobody opening the other. Same hand-placed-steps cost.
- (c) **Inside the check step itself.** List and check are the same text. Cost: it sits mid-file, and
  needs that cannot be checked at run time (Cloudflare scopes) have no step to live in.
**Recommended: (a).** It matches "the top of the file is the contract", and both costs are closed by
generator checks that fail the build. Premises checked: linter rejection, 13 headers, generator parses
every workflow (all VERIFIED). Blocks: every unit below.
**Ruling (owner, 2026-12-11): (a).** Each workflow's list of what it needs is written as a fixed-shape
contract comment block in the workflow file's header, next to its inputs, and it replaces the 13
free-text `# Required IAM` comments. The generator fails the build on any contract-looking comment
outside a proper block, and on any listed need with no check step after its login.

**Q2. What is the override input called?**
Example: a caller of the Cloudflare Pages deploy wants to accept a token warning. With the brief's name
it would write `iam_check: warn` on a workflow that has nothing to do with IAM. Renaming an input
later is a breaking release for every caller.
- (a) `iam_check` / `iam_check_reason` everywhere. (b) A neutral name everywhere:
  `precondition_check` / `precondition_check_reason`. (c) Two names, by workflow type.
**Recommended: (b).** Half the calls are not GCP (SCAN) and one name keeps the checker's rule simple.
Premise checked: no `iam_check` exists in RW today (VERIFIED). Blocks: helper, docs, every unit.
**Ruling (owner, 2026-12-11): (b).** The override is one pair of inputs with the same neutral name on
every workflow, GCP or not: `precondition_check` (`strict` or `warn`) and `precondition_check_reason`.

**Q3. When a workflow starts needing one more permission, is that a breaking (major) release?**
Example: next month `neon-backup` also needs to read the secret's labels. A caller who upgrades without
granting that fails. The README does not say which kind of release this is.
- (a) **Always major.** A minor upgrade then never asks a caller for a new grant. Cost: **we know a
  floor, not the real number.** Counting only the changes that left a trace in a workflow's permission
  comment, at least 7 of RW's 83 releases (about 1 in 12) would have been a major instead of a minor
  or a patch. The real number is higher: 14 of the 26 workflows that log in to GCP have no such
  comment, so a permission added to one of them is invisible to this count. Nobody has measured it.
- (b) Major only once that workflow's check is `strict`. (c) Minor, with a release note.
**Recommended: (a), knowing the cost is "at least 1 in 12, probably more".** Why still (a): the
caller's run breaks at the point of use whether or not the check is strict, so the version number
should say so. If the owner wants the real number before answering, it is one read-only task on RW's
history (look at each release for newly added cloud calls); say so and it is done first. One related
rule: merely WRITING DOWN a permission the code already uses is minor while the workflow is on `warn`;
once it is `strict` that too is major, unless the entry is limited to the exact case that uses it,
because a new check can stop a run that used to pass. Premises checked: `README.md:194-196`; the 26,
13 and 14 and the tag count (VERIFIED rev 4). The 8 changes in 7 releases are rev 3's count, commit
bodies not read. Blocks: README.
**Ruling (owner, 2026-12-11): (a).** A release in which any workflow starts needing a permission it did
not need before is always a major release, whether that workflow's check is `warn` or `strict`; the
README's semver rule gains this case. The owner accepted the cost (at least 1 release in 12, probably
more) without asking for the history measurement first. The related rule stands: declaring a
permission the code already uses is minor while the workflow is on `warn`, and major once it is `strict`
unless the entry is limited to the exact case that uses it.

**Q4. Which checks can a caller never turn into a warning, where do they start, and what about rollbacks?**
Example 1: `retire-gar-packages` checks one permission and, if it is missing, stops before deleting
anything, because deleting half the packages is worse than deleting none. Example 2: `rollback-service`
has to work at the worst moment, and has no "next scheduled run" to fall back on.
- (a) `warn` applies to every check. A caller could then turn example 1 into a half-finished delete.
- (b) **A check that guards a step which could stop halfway can never be turned into a warning by the
  caller. And a rollback is never stopped by a permission check at all.**
**Recommended: (b).** Four things the owner should know before choosing:
1. **Outside the two registry workflows the guard starts switched off.** We only know that Google
   answers this kind of check for the registry. For secrets and Cloud Run (disable or destroy secret
   versions, delete old revisions) it is unproven, and a stop-on-no-answer guard on an unproven check
   could stop every run. Those workflows ship with the fixed written reason "waiting for measurement".
   **Each workflow's guard is switched on in the major release that makes that workflow strict, and
   only then.** Example: once the secret check is proven by the secret-reader group,
   `cleanup-secret-versions` (a later group) changes nothing until its own group's major; and the
   build refuses to make a workflow strict while its guard is still off.
2. **Rollbacks: "never stopped by a permission check" is a written rule, with two honest limits.** The
   earlier text said a rollback could never be blocked. That was too strong. First limit: without
   this rule, a strict check that wrongly answers "missing" (a grant made a few minutes ago, or one
   with a condition on it) WOULD stop a rollback. So `rollback-service` goes on a short fixed list of
   recovery workflows where every permission check stays a warning, under `warn` and under `strict`;
   adding a name to that list is the owner's decision. Second limit: the check does not make a
   rollback safe. The Cloud Run rollback is one call (it happens or it does not), but the Helm
   rollback applies several resources without `--atomic` and can stop halfway today. That stays as
   it is. A rollback with a truly missing permission still fails at the real command, as today, and
   an empty login input still stops it, as today.
3. **What changes for the two registry workflows: one thing.** Today an error answer that happened to
   contain the permission's name would be read as "granted"; after this it is treated like any other
   error answer. Everything else stays: a missing permission or an error answer stops retire, and
   reduces cleanup to its smaller job (or, where the repository was never locked, warns and sweeps);
   a network failure of the check itself fails the step with nothing deleted, whether the repository
   is locked or not, as now.
4. **Cloudflare and R2 steps that can stop halfway cannot be guarded.** Example: a loop of uploads to
   an R2 bucket. There is nothing to ask beforehand. They carry the fixed reason "no check exists for
   this kind of resource", shown in the catalog, and the build forces a review if a check is found.
Premises checked: the registry steps and their three outcomes, the network-failure line, the disable,
destroy and delete sites, and the four Helm sites with no `--atomic` (all VERIFIED, contradictions
7-9, 19). "Could stop halfway" and "recovery workflow" are this plan's definitions, not existing
rules. Blocks: the helper's tests, groups 0-3.
**Ruling (owner, 2026-12-11, "ok" to the recommendation): (b).** A check that guards a step which could
stop halfway can never be turned into a warning by the caller. With no clean answer, the run stops or
does its designed smaller job. Outside the two registry workflows that guard ships switched off with a
fixed written reason, and it is switched on in the major release that makes that workflow `strict`. A
rollback is never stopped by a permission check: workflows on the recovery list (starting with
`rollback-service` only; additions are the owner's decision) keep every check a warning under `warn`
and `strict`. The plan does not claim the check makes a rollback safe, and the Helm rollback's lack of
`--atomic` stays as it is.

**Q5. How many breaking releases for the switch from `warn` to `strict`, and what must be true first?**
Example: 26 workflows log in to GCP. A release tag covers the whole repository, so "one workflow at a
time" means up to 26 major versions, each a decision for each project.
- (a) One major per workflow (up to 26). (b) **One major per group**: 6 for the GCP groups 0-5, plus
  one for the token, GitHub App and credential-free groups together. 7 in all. (c) One, at the end.
**Recommended: (b), with this gate before each flip:** for every workflow in the group, every project
that calls it reports at least one real run on the `warn` release, with the number of runs looked at,
and none shows a missing or unverifiable precondition. Zero runs does not count; such a project
upgrades first or the owner waives it by name. A group's major carries that group's own
stop-before-destroy guards (Q4) and nothing from another group: proving that a kind of check works
is a separate, smaller release. **Cost of (b) to say plainly:** versions are one line,
so a caller who later wants a small fix must first take every major before it. The escape is the
override: `precondition_check: warn` with a reason takes the new version without the strict stop
(guards excepted). Premise: consumers A and B sit on 6 and 9 different pins (SCAN). Blocks: release
planning only.
**Ruling (owner, 2026-12-11, "ok" to the recommendation): (b).** The switch from `warn` to `strict` is
one major release per group: 6 for GCP groups 0-5 and 1 for the token, GitHub App and credential-free
groups together, 7 in all. Before a group's major, every project calling any workflow in that group
reports at least one real run on the `warn` release, stating how many runs it examined, with none
showing a missing or unverifiable precondition; a project with zero runs upgrades first or the owner
waives it by name. Each group's major carries only that group's own stop-before-destroy guards.

**Q6. Do we also want a real test run under a login that holds exactly the listed permissions?**
Example: `rotate-signing-keypair`'s header lists 3 roles (`:20-23`). The drift test proves its list
matches our own hand-written table of "this command needs that permission". Only a real run, as a
login holding exactly those permissions and nothing else, tests the list against Google itself. It
proves the list for the paths that run actually took (a dry run proves less than a real rotation),
not that the list is complete for every path. The same
sandbox is also the clean way to get the two measurements Q4 waits for (a login that lacks the grant,
and a grant under a condition). It needs from the owner: a sandbox GCP project (billing on) and an
entry for it in the access repo.
- (a) Not now; drift test only. (b) **A pilot on the 3 secret readers after their group ships**, as
  its own plan. (c) All 26 GCP workflows.
**Recommended: (b).** The only check against real permissions, proven small first. Without it, the guards of Q4 wait
on a project session doing a deliberate one-off run. Blocks: nothing before group 1 has shipped.
**Ruling (owner, 2026-12-11): (b).** After the secret-reader group ships, a pilot runs the 3 secret-reading
workflows under a login that holds exactly their listed permissions, in a sandbox GCP project the owner
provides (billing on, with an entry in the access repo). The pilot is its own plan, and it also takes the
two measurements Q4's guards wait for: a login that lacks the grant, and a grant with a condition.

**Q7. For Cloudflare, R2 and npm tokens: is "declared, plus a valid-token check" enough for now?**
Example: the Pages deploy needs a token that may edit Pages. We can ask Cloudflare "is this token
valid" but, as far as we know, not "what may it do". A harmless read (list the Pages projects) would
prove the account and read access, but not edit.
- (a) **Declared only, plus the valid-token check.** (b) A read probe per workflow. (c) Read probes
  only where a real failure has been recorded.
**Recommended: (a) now, (c) as failures appear.** A read that passes while the write fails gives false
comfort. Premise UNVERIFIED (U7): the token group's first unit measures whether Cloudflare can list a
token's own rights, and this question is re-opened if it can. Blocks: the token group only.
**Ruling (owner, 2026-12-11, "ok" to the recommendation): (a) now, (c) as failures appear.** Cloudflare,
R2 and npm needs are declared in the contract and checked only for a valid token; a read probe is added
to a workflow only after a real failure has been recorded for it. If the token group's first unit finds
that Cloudflare can list a token's own rights (U7), this question is re-opened.

## Reuse / supersede / drop (decisions checked)

- **Reuse** `gen_catalog.py`, `catalog.json`, `--check`, the nested trace (`DECISIONS.md:425-433`).
- **Reuse** the env-up probe as the one helper; the doctor's B1-B11 stay env-up's checks.
- **Supersede** the 13 free-text `# Required IAM` headers with the contract block (U13).
- **Supersede the implementation, keep the decisions,** of the two inline GAR probes (ARCHIVE `:3729`,
  `:3204`, `:3762`): outcomes, output names and messages stay; only the bug in contradiction 7 b goes.
- **Reuse** the 2026-08-11 badge decision; the warn-then-enforce rollout of `runners` (U15) and `caches`
  (not its waiver shape, which is per job: §6); workflow-preflight's fetch, cache, CANNOT-VERIFY exits
  and vendoring; `stamp_version.py`; zizmor.
- **Reuse** the one-output-carrying-JSON pattern of `actions/check-release-gate` for the helper's
  `results`, and the practice of running an action for real in RW CI (the `image-identity-*` jobs,
  `ci.yml:366-442`, seen by name only) for the helper's self-test.
- **New, reverses nothing:** `RECOVERY_WORKFLOWS`. The 2026-07-15 `rollback-service` entry (ARCHIVE
  `:4730`, title and opening lines read, body not) calls it the out-of-band rollback bridge and says
  nothing about permission checks. The 2026-10-21 entry "Doc fixes: app key names, rollback
  bundle_secret, sync never destroys" (ARCHIVE `:406-410`, item 2 read) makes rollback-service
  REFUSE an empty `bundle_secret` with `mode=to_revision` (exit 2, nothing changed). Not reversed:
  that is the workflow's own step, and the recovery rule binds the helper only (§1; critic round 4,
  L6). No decision on `--atomic` exists (U21).
- **Reuse** the secret-read plan: blind list, finding codes, rules 1-6 as the shared module, `reach()`,
  hand-off list. This plan supplies the input its phase 2 reads.
- **Enforces, does not reverse:** RW 2026-12-08 ruling; `README.md:194-196` (guards switched on only in
  a major).
- **Fix (bugs, RCA each):** catalog `declared_permissions` (I1); GAR probe false grant (I0).
- **Drop:** a run-time FORBIDDEN list; "exactly these" at run time; infra-provisioning config as the
  checker's source; a new manifest format; any project-level probe for a narrower need; a per-entry
  `probe:` field; any reader of step text outside the shared module (after I3c).
- **Not changed, named:** identity input names; any IAM grant; dry-run defaults.

## Steps (Design, then Doc, then Test red, then Implement)

**Build-readiness (2026-12-11, revision 6).** The zero-decision gate (`devops/.scratch/gate-contract.md`)
found choices left to builders in the units that do not wait for `command_calls.py` (D1, D3, R0, R1, R2, R5,
I0, I1, I2). Each is settled in "Build-readiness: decisions for builders" at the end of this plan: items
C1-C10, and the cross-plan block X1-X10, which is word for word the same in the secret-read plan. Those items
bind builders; the paragraph under each phase table says which cells they replace. No owner question is open
in this plan ("Build-readiness: owner questions").

Two repos, two briefs. **RW units** work in a worktree of RW under `devops/.worktrees/`.
**claude-config units** (marked CC) work in a worktree of `~/.claude`, in files the secret-read build
also edits; they run only AFTER that build has merged, one at a time. Every brief carries: never run
`git checkout`/`restore`/`stash`/`reset`/`clean`; no gcloud; no project repo; the §10 rule; `make names`
must pass; files over 250 lines read by range; the standard return contract. The dispatcher commits
a `wip/` checkpoint before each wave. No release, tag or merge without the owner's explicit word.
**`DECISIONS.md` has one writer per phase:** D1 in Phase A; the integrator I5 afterwards, from the
RULINGS and RCA text each unit returns. **A fix released on its own before Phase C** (I0; I1's
GITHUB_TOKEN commit) has no I5 yet: that unit writes its own RCA entry, in its own PR, as that PR's
only writer of the file.

### Phase A: documentation (RW only; does not wait on the secret-read build)

| Unit | Agent | Files owned | Brief |
|---|---|---|---|
| D1 | builder (docs) | `docs/workflow-contract.md` (new), `docs/preconditions.md` (new), `README.md`, `AGENTS.md`, `docs/PLATFORM.md`, `docs/release-process.md`, `DECISIONS.md` | The spec from Design §1-§10 with the owner's answers as full sentences; the action's page and README row; correct `AGENTS.md:104-110`; the release-process lines that the gate runs `make catalog contract-drift` and that a hand-pushed tag bypasses it; one DECISIONS entry. Search the archive for the origin of the `# Required IAM` headers first. |
| D3 | critic, then doc-review | none | Check D1 against this plan and its cited lines. |

**Build-readiness amendment to this table (binding, 2026-12-11; detail in "Build-readiness: decisions for
builders", C3).** D1's files are: `docs/workflow-contract.md` (new), `README.md`, `docs/PLATFORM.md`,
`DECISIONS.md` and `scripts/check_docs_coverage.py` (one allowlist line; without it `make docs-coverage`
fails on the new page). Three things leave D1: `docs/preconditions.md` and the action's README row go to the
R2 + I2 PR (the same check fails a page with no action); the `AGENTS.md:104-110` correction goes to the I1a
PR, with the field it describes; the `docs/release-process.md` gate lines go to I4, the unit that makes them
true. `docs/workflow-contract.md` opens with a per-part status table (`planned` or `released in vX.Y.Z`), so
public `main` never states a gate that does not exist yet. D1 writes ONE new `DECISIONS.md` entry that links
to the existing rulings entry and restates no ruling.

The SKILL.md text is not in Phase A. The module's interface text is written once, by the secret-read
build. **D2 (CC, late):** owns only two additions to `SKILL.md`, the phase-2 rule (§8) and the added
detector kinds, rows and trigger rules (§6); it runs after that build and before R3a/R6 (docs still
come before their tests). The owner's approval of this plan is the confirmation for that rule change.

### Phase B: red tests

Rule: **each test fails on its own assertion.** Where the thing under test does not exist, the unit
first lands an empty skeleton so the test fails on content. A "red" that is an import error, syntax
error, exit 127 or file-not-found is rejected. **Every "nothing happens" test also asserts something
that does happen** (the other entry IS probed and the summary count shows it), so it cannot pass on a
skeleton. Tests that pass today on purpose are labelled **pin** and are not counted as red.

| Unit | Files owned | Tests |
|---|---|---|
| R0 | `tests/run_step_tests.py` (sole owner in this phase; 4,763 lines, edit by range) | For I0 and group 0. **Red:** the stub returns a status code; a 403 whose body names the permission is NOT granted on both GAR steps; both steps read `.permissions` from JSON. **Pins (green today):** 403 and 5xx without the name: retire stops with nothing deleted, cleanup takes its branch; curl transport failure fails the step in both workflows AND in both cleanup states (locked; unlocked + `enforce`), with nothing deleted; cleanup's three outcomes (granted; locked + missing = message A + `degraded=true`; unlocked + enforce + missing = message B + full sweep), each asserting `can_update` and `degraded` and the text byte for byte; the four cleanup readers and two retire readers behave per outcome; a cleanup run with `immutable_tags_policy: unlock`, and one with `relock_immutable_tags: false` beside `immutable_tags_policy: enforce`, both pass the policy step, resolve to `unlock`, and on an unlocked repository run no probe (step `perm` skipped) (critic round 4, M5). **Red, for group 0:** each probe is a `mode: one` helper step, and step `perm` reads its `outputs.result` and still sets the two outputs; a stubbed `no-transport` makes `perm` exit non-zero in both cleanup states and in retire; a result value `perm` does not know makes it exit non-zero. |
| R1 | `tests/run_gen_catalog_tests.py`, `tests/fixtures/contract/` | block parsed; no block: key `contract` PRESENT and `None`; `requires: []`; unknown key, bad `{x}`, bad `identity`, bad `when`, `declared` without reason, typo'd start line, second block, helper step with no block, helper step naming another file: each fails; missing `mode: requires` after a login, missing `mode: one` for a `when_state` id: each fails; `halfway: possible` with no guard and no reason fails; a destructive effect with no `type` or no `identity` fails; a free-text `unguarded_reason` fails on a GCP effect AND on a token effect; `pending-measurement:X` where X is not the effect's `type` fails; `pending-measurement:T` is accepted while T is `trial`, accepted while T is `measured` and the workflow's default is `warn`, and REJECTED when T is `measured` and the default is `strict`, shown with TWO workflows on one type in one run (the `warn` one passes, the `strict` one fails: exactly 1 failure); `no-probe:T` accepted for a `no-probe` row and rejected once the row is `trial`; a guard in a `warn`-default workflow fails, except in the two listed GAR workflows; `recovery-path` outside `RECOVERY_WORKFLOWS` fails, and a guard inside one fails; a `report` entry with no `verdict_step`, on a `trial` type, with no `mode: one` step of its own (with or without a `when_state`), or whose verdict step never reads `steps.<its mode: one step>.outputs.result`: each fails; a verdict step that reads only `outputs.results`, or the `result` of another step, fails AND the same fixture with the exact reference passes (round 4, M3); a contract with input rules, a login and no `mode: inputs` step fails; a contract with an EMPTY `inputs:` map and a login passes with no `mode: inputs` step and fails with one (M4); `contracts_path` on a helper step outside `ci.yml`'s `preconditions-selftest` job fails (L2); a `mode: requires` step for an identity with only `when_state` entries fails AND the cleanup shape (only `when_state` runtime entries, no `mode: requires` step) passes with its two entries listed; an expression reading an undeclared helper output fails; guard on a `trial` type fails; `halfway: no` needs no guard; a destructive effect with no `halfway` fails; runtime entry on a type absent from `PROBE_TYPES` fails; probe status comes from the type table (two entries, one type, one value); nested entries with `via` and mapped identity; nested not adopted gives `complete: false`; non-null contract with a checker that returns no digest fails; with a passing checker `passed_digest` is present and changes when a contract changes; `waived_sites` listed; workflow-level `permissions:` reported with `source: workflow`; stale `contracts.json` fails `--check`. |
| R2 | `tests/run_preconditions_tests.py` (new), `tests/fixtures/preconditions/`, SKELETON `actions/preconditions/action.yml` + `check.sh` (handed to I2) | every cell of the §3 table: each answer class (`granted`, `missing`, `bad-answer` for 403, 5xx and non-JSON 200, `no-transport`) crossed with plain / guard x `fail` / `degrade` x `warn` / `strict`; a `report` entry exits 0 with `result` set for all four answers under both settings, guard or not; a recovery workflow under `strict` with a missing permission warns, exits 0 AND shows `M` = 1; **outputs are asserted THROUGH `action.yml`, never straight from the GITHUB_OUTPUT file:** the test reads the `outputs:` block, follows each `value: ${{ steps.<id>.outputs.<name> }}` to the inner step that ran `check.sh`, and takes the value that step wrote; the declared names are exactly `result`, `http`, `results`; a name `check.sh` writes that no `value:` maps fails, and a `value:` naming a missing step or name fails; `results` is one line of JSON holding every entry id; `mode: one` sets `result` and `http`, the other modes leave them empty AND set `results`; 403 body naming the permission is `bad-answer`; 404 text; trial type: exact notice line, no warning, counted in `T`; the three input-rule rows; `when` false: skipped AND `S` = 1 while another entry is checked (`C` = 1); `when_state` entry not run by `mode: requires` AND the plain entry beside it is (`C` = 1, `W` = 1); two identities: each call's `C` equals its own entry count; strict retry: exactly the bounded number of probe calls recorded by the stub; template filled from `inputs` JSON; unknown `workflow` is an error; `strict` + `warn` + empty reason fails; summary text; a step that selects zero entries is an error, in `mode: inputs` too; `mode: inputs` on a contract with two inputs that have rules: `examined` = 2, `entries` keyed by the two input names with `result` `ok` or `violated`, and the last line reads `examined 2 inputs with rules` (round 4, M4); a `report` entry is not picked up by `mode: requires` AND counts in `W`; the fixture lint of §10 rejects a 12-digit number and a foreign SA email. |
| R3 | `tests/run_contract_drift_tests.py` (new), `tests/fixtures/drift/`, skeleton `scripts/check_contract_drift.py` | each asserts the summary counts as its positive control: declared and mapped: 0 findings AND `M` = 1; `UNMAPPED`; `UNCLASSIFIED`; `UNDECLARED`; `STALE`; `source: manual`: no `STALE` AND the entry is listed as manual; REST-only permission: no `STALE` AND `M` counts the REST call; call in a followed script and in a composite action; flag row; `k8s` row maps to a `k8s-rbac` entry; `EFFECT_UNDECLARED`; waiver suppresses and `X` = 1; waiver matching nothing: `WAIVER_STALE`; not adopted: `N` = 1, 0 findings; zero workflows exits 2; `verify()` returns a digest only with 0 findings. **Starts only after `command_calls.py` is vendored (V1).** |
| R3a (CC) | canonical `scripts/test_command_calls.py` (new-detector section), fixtures | `rest`: curl to a listed host gives method + URL template; the Secret Manager `:access` row STILL classifies as a read after rows are added (no second registration); a label key `cloud.googleapis.com/location` gives no Call AND the gcloud call beside it does; a URL in a variable followed to its curl is classified; one that cannot be followed is one unclassified Call; Python `urlopen` to `*.pkg.dev` is a Call; an unlisted host gives no Call AND a listed one in the same step does; `image-push` for buildx and the build-push action: a `docker/build-push-action` step with `push` set gives EXACTLY one Call, kind `image-push`, target `docker/build-push-action`, and no `action` Call, and with `push: false` its words are `("buildx", "build")` (round 4, M2); `get-gke-credentials` gives one `action` Call with its `with:`, target `google-github-actions/get-gke-credentials`, outside `SECRET_READ_SCOPE`; `kubectl`/`helm` give `k8s` Calls; two unreadable call sites in one step give TWO unclassified Calls; a trigger with no Call at all gives one; registering `rest` a second time is an error. **Rev 4 (critic F1):** the RW helm shape, `set -- helm upgrade --install r c`, then `[ -n "$V" ] && set -- "$@" --values "$V"`, then `"$@" $EXTRA`: exactly ONE Call, kind `k8s`, classified, words `("helm", "upgrade")`, at the `"$@"` line; the same text with the `k8s` detector unregistered: one `classified: False` `k8s` Call, never zero; `npx --yes "$pkg" deploy` with a literal `pkg=wrangler@4`: a `cloudflare-cli` Call. **Rev 5 (critic round 4, M1):** RW's exact shape, `pkg="wrangler"`, then `if [ -n "$V" ]; then pkg="wrangler@${V}"; fi`, then `args=(deploy)` with two conditional `args+=(...)`, then `npx --yes "$pkg" "${args[@]}"`: exactly ONE Call, kind `cloudflare-cli`, classified, words `("wrangler", "deploy")`, and NO `unknown` Call; `@org/tool@2` resolves to the name `@org/tool`; `npx playwright test` gives no Call; `npx "$TOOL"` with `TOOL` taken from an input: one `classified: False` Call of kind `pkg-runner`, target `npx`, NOT in `SECRET_READ_SCOPE`, and counted as unclassified by the drift view; every `TRIGGERS` entry maps to exactly one kind and none maps to `unknown` or `pkg-runner`; **scope:** one job holding that helm block, a `curl` to a listed host with no row, `wrangler "$CMD"` (a literal `wrangler` word with unreadable words: an unclassified `cloudflare-cli` Call), that `npx "$TOOL"` call and one unreadable `gcloud "${c[@]}"`: `calls()` returns 5 Calls, the drift view counts all 5, and the Calls inside `SECRET_READ_SCOPE` are exactly 1 (the gcloud one); a `curl` to `secretmanager.googleapis.com` that matches no row IS inside that scope; a `REST_ROWS` row added for a monitoring host leaves `SECRET_READ_SCOPE` unchanged, and a `rest` target is lower-cased with its port removed (L3). |
| R5 | `tests/run_ci_make_tests.py` | `make ci`, `ci.yml` AND `release.yml` each run `catalog` and `contract-drift`; the new test files are in `make ci`; `ci.yml` has the job `preconditions-selftest`, which runs `./actions/preconditions` in `mode: inputs` against a fixture contract and has a later step that fails unless `fromJSON(steps.<id>.outputs.results).examined` is at least 1 (the fixture contract has input rules, and `examined` counts them, §3); the same job then runs the action in `mode: one` on a fixture entry whose `when` is false, with no network, and a later step fails unless that step's `outputs.result` is `skipped` and its `outputs.http` is empty (round 4, L1). |
| R6 (CC) | canonical `scripts/test_workflow_preflight.py`, fixtures | each with a count assertion: blind login to an adopted reader: finding; to an adopted non-reader: clean, "verified clean" = 1; no `contract` key, `null`, `complete: false`, no `passed_digest`, waived secret site, offline: each CANNOT-VERIFY; `when` decidable and false: clean AND counted; `when` undecidable: finding; non-blind login beside a blind one: exactly one finding; empty blind list: the fetch stub records 0 calls AND the summary says `blind list empty`. |
| R7 (CC) | same test file, `caches` section | **pin:** `caches` verdicts on RW's tree and fixtures, recorded before I3c. |

**Build-readiness amendments to this table (binding, 2026-12-11; detail in "Build-readiness: decisions for
builders").**
1. A red test merges in the same PR as the change that turns it green. Only two sets are HELD past their own
   PR, by the strict `held` marker, counted and listed on every run: R0's "Red, for group 0" part (until
   group 0) and all of R5 (until I4) (C1), as C9 amends: one R5 assertion lands unheld.
2. R0 also pins the non-JSON 200, and its stub gains `http`, `body` and `transport_fail` (C4).
3. R1 is three parts: R1a (the GITHUB_TOKEN case, with I1a; it reads `permissions_source: workflow`), R1b
   (everything that needs no login step, with I1b; its files gain a SKELETON `scripts/contract_block.py`),
   R1c (the two login-placement rules, after V1) (C5, C6).
4. R2's files gain `docs/preconditions.md`, the `README.md` row, one `Makefile` line under `step-bodies`, and
   the regenerated `catalog.json` and `contracts.json`. The `contracts.json` schema, the retry numbers, the
   input-rule keys, the environment names and the lint scope are fixed in C7 and C8.
5. What R3a asserts about the module (detector contract, `TRIGGERS` keys, `Call` fields) is the cross-plan
   block X1-X10.
6. **R1b gains five cases for C7.1 (revision 10). They land in PR-5, in `tests/run_gen_catalog_tests.py`,
   in the section "contract block: nested trace, digest, contracts.json", with the `contracts_json` change
   that turns the red ones green.** Each name below is the `check()` name, word for word. Every case builds
   its contracts with `parse_contract` on the fixtures `nested-caller.yml` and `nested-callee.yml` (the
   caller's text changed in the test with the file's own `.replace` idiom where a case needs an own entry or
   a second calling job) and then calls `contracts_json`.
   - **N1 (red at `ead5b64`)** `contracts.json: a caller's list holds only its own entries; the callee's
     entry stays in the catalog with via`. The caller has one own entry `own-read` and one calling job.
     Asserts, as the positive control, that the parsed contract's ids are `["own-read", "bundle-read"]` and
     the second carries `via: workflow:nested-callee.yml`; then that the caller's list in `contracts_json`'s
     output has exactly the ids `["own-read"]` and that no entry of any workflow in the output has a `via`
     key.
   - **N2 (red)** `contracts.json: a caller with no own entries has requires [] while its catalog list
     holds the callee's entry`. Asserts the parsed contract's ids are `["bundle-read"]` (so the trace ran)
     and the caller's list in the output is `[]`.
   - **N3 (red)** `contracts.json: one callee called from two jobs adds no entry and no duplicate id to
     the caller`. The caller has one own entry and two jobs that call the same callee. Asserts the parsed
     contract holds `bundle-read` twice (so the catalog's list is NOT merged, rule 5 b of C7.1), the
     caller's list in the output is exactly its own entry, and in every workflow of the output the ids are
     unique.
   - **N4 (pin, green today)** `contracts.json: the callee's own entry is listed under the callee, with
     the callee's input names`. Both workflows are passed to `contracts_json`. Asserts the callee's list
     holds `bundle-read` with `identity: service_account` and `resource:
     projects/{gcp_project}/secrets/BUNDLE` (the callee's names, not the caller's `sa` and `{project}`).
   - **N5 (pin, expected green; the builder confirms and reports a red as a finding)** `contract block: a
     hand-written via on a requires entry is an unknown key`. Asserts `workflow_errors` names the key
     `via`. It is what makes "an entry with `via` is a traced entry" a safe rule for `contracts_json`.
7. **R2 gains seven cases for C7.1 (revision 10), in `tests/run_preconditions_tests.py`.** Fixtures: the
   hand-written `tests/fixtures/preconditions/contracts.json` gains five workflows: `caller` (one own
   entry `own-read`, identity `sa`), `callee` (one entry `bundle-read`, identity `service_account`,
   resource over `{gcp_project}`), `chain` (`requires: []`), `mixed-w` (identity `a` with one plain
   `runtime` entry and one `when_state` entry; identity `b` with one plain `runtime` entry and one `report`
   entry; for P6) and `mixed-declared` (identity `a` with one `declared` entry only; identity `b` with one
   `runtime` and one `declared` entry; for P7). `own-read` and `bundle-read` carry two DIFFERENT permission
   strings, so "this one was asked and that one was not" can be told apart in the stub's record. A second
   file, `tests/fixtures/preconditions/contracts-duplicate-id.json`, holds a workflow `dup` whose list has
   the id `x` twice and a unique id `y`, and a workflow `ok` with one entry. Every case that asserts
   "nothing was asked" also asserts something that was (Phase B rule), so none passes on the skeleton.
   - **P1** `caller: mode requires checks only the caller's own entry (C = 1) and sends no probe for the
     callee's permission`. `PC_WORKFLOW=caller`, `PC_MODE=requires`, `PC_IDENTITY=sa`. Asserts the summary
     reads `examined 1 entries (1 checked`, the keys of `results.entries` are exactly `["own-read"]`, and
     the curl stub recorded exactly one call, whose body names `own-read`'s permission and not
     `bundle-read`'s (two different strings in the fixture, so the second half is not empty).
   - **P2** `callee: mode requires under the callee's stem checks the callee's entry, URL filled from the
     callee's own input names`. `PC_WORKFLOW=callee`, `PC_IDENTITY=service_account`, `PC_INPUTS` holding
     `gcp_project`. Asserts `C` = 1, the keys of `results.entries` are `["bundle-read"]`, and the stub's
     URL holds the `gcp_project` value.
   - **P3** `caller with requires []: a mode requires step is the zero-entries error, with 0 probe calls`.
     `PC_WORKFLOW=chain`. Asserts a non-zero exit, the zero-entries text of the "Messages" table naming
     `chain`, and 0 stub calls; and, as the positive control, that the same call with `PC_WORKFLOW=caller`
     exits 0 with `C` = 1.
   - **P4** `caller: mode one naming a callee's id is the unknown-id error, with 0 probe calls`.
     `PC_WORKFLOW=caller`, `PC_MODE=one`, `PC_ID=bundle-read`. Asserts a non-zero exit, the unknown-id text
     naming the id and the workflow, and 0 stub calls; positive control: `PC_ID=own-read` sets `result` to
     `granted`.
   - **P5** `a duplicate id in one workflow's list is the helper's error before any probe, in mode
     requires and mode one`. `PC_CONTRACTS_PATH` names the duplicate-id fixture, `PC_WORKFLOW=dup`. Asserts,
     in both modes, a non-zero exit, the duplicate-id text naming `dup` and `x`, and 0 stub calls; positive
     control: `PC_WORKFLOW=ok` with the same file exits 0 with `C` = 1. `mode: one` is run twice on
     `dup`, with `PC_ID=x` and with `PC_ID=y`, the id that is NOT repeated: both must fail, because the
     rule is about the list and not about the id the step asked for (C7.1, rule 5 a). A helper that only
     checks the id it was given passes the first and fails the second.
   - **P6** `mode requires: W counts only the named identity's when_state and report entries`.
     `PC_WORKFLOW=mixed-w`. The call for `a` asserts `C` = 1 and `W` = 1 (not 2), and the log names `a`'s
     `when_state` id and not `b`'s `report` id.
   - **P7** `mode requires for an identity whose only selected entries are declared is the zero-entries
     error`. `PC_WORKFLOW=mixed-declared`. The call for `a` asserts a non-zero exit with the zero-entries
     text and 0 stub calls; positive control: the call for `b` exits 0 with `C` = 1 and `D` = 1.
8. **R1b gains one case and R2 gains five for C7.2 (revision 12).** Fixtures: every workflow of the
   hand-written `tests/fixtures/preconditions/contracts.json` carries `default_check`, `warn` unless a case
   names another value; three workflows are added, `default-strict` (`default_check: strict`),
   `default-warn` (`default_check: warn`) and `no-default` (`default_check: null`), each with one plain
   `runtime` entry with `on_missing: fail`. R2's older case "`strict` + `warn` + empty reason fails" is P8.
   - **N6 (red at `ead5b64`)**, in `tests/run_gen_catalog_tests.py`: `contracts.json: each workflow
     carries default_check, read from the precondition_check input's default`. Three workflow texts: one
     whose input has `default: strict`, one with `default: warn`, and `nested-caller.yml`, which declares
     no such input. Asserts `parse_contract`'s result holds `default_check` as `strict`, `warn` and
     `None`, and that `contracts_json`'s output holds the key for all three as `"strict"`, `"warn"` and
     `null`. An older case that compares a whole `contract` dict may need the new key added; that edit
     is in scope and is reported.
   - **P8** `default strict, check warn, empty reason: the step stops before any probe`.
     `PC_WORKFLOW=default-strict`, `PC_CHECK=warn`, `PC_REASON` empty. Asserts a non-zero exit, the
     "Messages" text, and 0 stub calls; positive control: the same call with a reason exits 0 with `C` = 1
     and `mode=warn`.
   - **P9** `default warn, check warn, empty reason: exits 0 and checks`. `PC_WORKFLOW=default-warn`.
     Asserts exit 0, `C` = 1 and `mode=warn`.
   - **P10** `an empty check uses the workflow's default_check`. `PC_CHECK` empty, the stub answers
     `missing`. On `default-strict`: the step stops as `strict` does and the summary reads `mode=strict`.
     On `default-warn`: one warning, exit 0, `M` = 1 and `mode=warn`.
   - **P11** `a check value other than empty, warn or strict is the helper's error`. `PC_CHECK=loud`.
     Asserts a non-zero exit, the text naming the value, and 0 stub calls; positive control: P9's call.
   - **P12** `a workflow with no default_check is the helper's error`. `PC_WORKFLOW=no-default`,
     `PC_CHECK=warn` (so a helper that fails only on an empty effective setting does not pass), in
     `mode: requires`. Asserts a non-zero exit, the text naming the workflow, and 0 stub calls; positive
     control: the same call on `default-warn` exits 0 with `C` = 1.

### Phase C: core implementation (green)

| Unit | Files owned | Brief |
|---|---|---|
| I0 | `.github/workflows/cleanup-gar-images.yml`, `retire-gar-packages.yml` (probe steps only) | **Standalone bug fix, shippable before everything else:** the two probes capture the HTTP status and read `.permissions` as JSON, inline, no contract block. Released alone, the unit writes its own RCA and DECISIONS entry (preamble); otherwise the text goes to I5. All R0 pins stay green. Release type per `README.md:194-196` is the owner's call at release time (recommended patch: only a mistaken "granted" changes). |
| I1 | `scripts/gen_catalog.py`, `scripts/contract_block.py` (new, with `PROBE_TYPES`) | Parser, `contract`, placement and guard rules, nested trace, digest, effective GITHUB_TOKEN grant. **The GITHUB_TOKEN fix is a separate first commit, releasable alone,** with its own RCA entry if it is (preamble), else returned to I5. Confirm the zizmor audit. Does NOT write `catalog.json`. |
| I2 | `actions/preconditions/*`, `actions/env-up/lib.sh` | The helper per §3, with exactly the three declared outputs and the `contracts_path` input; env-up's `testperms` calls the shared function, output unchanged. |
| I3a (CC) | canonical `scripts/command_calls.py` (detector tables; `image-push`, `k8s`, `gcp-cli`, `cloudflare-cli`; trigger rules; the package-runner rule in the shared resolver with its outcome kind `pkg-runner`), `vendor.sh` file list if not already done | Per §6, mutation-checked (`SKILL.md:449-453`). After the secret-read build, and only once that build carries ask 4 (the scope filter): BLOCKED otherwise. **Real-tree control:** record RW's `secret-reads` summary line before the change; after it the line is identical, and `calls()` shows 4 classified `k8s` Calls for the four helm sites, ONE classified `cloudflare-cli` Call at `deploy-cloudflare-worker.yml:307`, 3 `image-push` Calls and 0 `action` Calls for the three build-push steps, and not one `unknown` Call more than before. |
| V1 | RW `scripts/command_calls.py`, `scripts/test_command_calls.py`, `scripts/workflow_preflight.py`, `scripts/test_workflow_preflight.py` (vendored copies) | Runs `vendor.sh` into the RW worktree after each CC change (I3a, I3c, I6) and runs `make preflight`. The only unit that writes these RW files. |
| I3 | `scripts/check_contract_drift.py`, `scripts/gcloud_permissions.py` | Per §6, importing `command_calls`, with `verify()` for the generator. BLOCKED if the module is absent. Rows only for calls that occur in RW, each with its source. |
| I3c (CC) | canonical `workflow_preflight.py` (`is_publish_job` only) | Move its docker-push and gcloud-deploy matching onto `calls()`; R7 stays green. |
| I4 | `Makefile`, `.github/workflows/ci.yml`, `.github/workflows/release.yml`, `.workflow-preflight.json` | Target `contract-drift`; the release gate runs `make catalog contract-drift` before the tag; the `contract_drift.waivers` key; the `jobs` map entry. The `preconditions-selftest` job in `ci.yml`: the action run for real through its `outputs:` mapping, with no credential and no network: once in `mode: inputs`, once in `mode: one` on a `when`-false entry (R5). It is the only place `contracts_path` may appear. |
| I5 | `catalog.json`, `actions/preconditions/contracts.json`, `DECISIONS.md` | Integrator, alone, after every wave: regenerate, run `make ci`, write the wave's DECISIONS entries from returned text, report counts. |
| I6 (CC) | canonical `workflow_preflight.py` (`secret-reads` phase 2) | Per §8, mutation-checked; then V1. After group 1 is released. |

**Build-readiness amendments to this table (binding, 2026-12-11; detail in "Build-readiness: decisions for
builders").**
1. I0: no new message text; a 200 that is not JSON takes the "missing" branch; its files gain `DECISIONS.md`
   (C4).
2. I1 is three parts. I1a, the GITHUB_TOKEN fix: `declared_permissions` keeps its name and holds the
   effective grant, with the new sibling `permissions_source`; it owns the `AGENTS.md:104-110` text, the
   regenerated `catalog.json` and the zizmor check with its three recorded results. I1b: every part that
   needs no login step. I1c: the two login-placement rules, read from `command_calls.reach()`, after V1
   (C5, C6).
3. I2: files and details per C7 and C8.
4. I4 also owns the `docs/release-process.md` gate lines and removes R5's `held` markers.
5. In a PR released on its own, that PR's unit regenerates `catalog.json` as its last step; I5 does it from
   the first multi-unit wave on. The PR order for the units that do not wait for the module is C2.

**Sequencing rule:** no workflow gets a contract block before I3, V1 and I4 are green; the generator
enforces it through the digest. Free to ship earlier: Phase A, I0, I1's GITHUB_TOKEN commit.

### Phase D: rollout across the 48 reusable workflows

One unit per workflow. It **owns** that `.yml`, its `docs/<name>.md`, its action folder, and a test file
that belongs to that workflow alone. It writes the block, adds the helper steps and the two override
inputs, removes the free-text header, and answers three questions in its return: the trigger question
of §6; for each destructive effect its `type`, `identity` and `halfway`, with the line that shows it;
and "is this workflow a rollback or restore path?" (a yes is an owner decision, §1). It does NOT edit shared
files; it **returns hunks** for `tests/run_step_tests.py`, `scripts/gcloud_permissions.py`,
`scripts/contract_block.py` (`PROBE_TYPES` rows), `.workflow-preflight.json` (waivers) and any test file
used by several workflows. **One integrator per wave** applies them; then I5. Each group ships as a
minor with default `warn`, on the owner's word.

| Group | Workflows | Why here; guard state |
|---|---|---|
| 0 pilot (2) | cleanup-gar-images, retire-gar-packages | Already probe, so the helper is proven against pinned behaviour. Guarded from day one (registry type grandfathered as `measured`, §1). cleanup has no `mode: requires` step (§2). |
| 1 secret readers (3) | neon-backup, rotate-signing-keypair, sync-bundle-key | The only workflows the PR-time rule needs. Secret probe starts `trial`: first measurement of U1, U2. The two that disable versions ship `pending-measurement`. |
| 2 other destructive (2) | cleanup-secret-versions, cleanup-cloud-run-revisions | Highest cost of stopping halfway. Both `pending-measurement`. |
| 3 deploy path (9) | deploy-cloud-run, cloud-run-update, run-db-job, promote-image, rollback-service, deploy-gke-service, deploy-cluster-keyed, manage-config-secrets, cloud-run-domain-mapping | Most-called (SCAN); multi-login; needs the `k8s` detector. rollback-service is a recovery workflow: checks advisory, never guarded, never strict-stopped (§1). The four helm deploys are `halfway: possible` (`no-probe`). Lists must show no secret-value read. |
| 4 GCP ops (6) | bootstrap-alerts, bootstrap-dashboards, service-alerts, validate-alerts, verify-metrics-arrival, bootstrap-cf-service | Lower blast radius; first mixed GCP + Cloudflare contract; the variable-held URL case. |
| 5 provisioning (5) | repos-service-accounts, repos-wif-link, repos-secrets, repos-deploy-scope, then env-up | env-up last: traced from the four before it; its doctor already is the check. |
| 6 tokens (8) | bootstrap-cf-dns, bootstrap-r2-bucket, deploy-cloudflare-pages, deploy-cloudflare-worker, rotate-cloudflare-token, rotate-external-secret, publish-r2-artifact, ci-node | Mostly declared-only (Q7); first unit measures U7. Effects that can stop halfway carry `no-probe:<type>`. |
| 7 GitHub App (9) | release-plan, release-drafts, release-publish, repos-create, repos-environments, repos-settings, repos-variables, distribute-env-secrets, ensure-turnstile | `key_recipients` covers the sensitive part. |
| 8 no credential (4) | ci-go, deploy-env-lint, release-pr-check, repos-register-check | Input rules and effects only. After it, `not adopted > 0` fails CI. |

The 9 groups hold 48 unique names, exactly the catalog set (CRITIC). Each group's major (Q5) carries
that group's `strict` flip and the guards of THAT group's workflows, together. A type going `trial`
to `measured` is its own change (§9): it ships when its evidence exists and never moves a guard in
another group. Example: group 1's runs prove the secret type; cleanup-secret-versions (group 2)
keeps `pending-measurement:secret` until group 2's own major.

**Open, noted in rev 5 while fixing M4 (not a critic finding, not settled here):** §2 places the
`mode: inputs` step "before the login". A workflow with input rules and no login step (most of
groups 6 to 8) has no stated place for it. The first such unit proposes the place, as a §2 rule with
its R1 case, before its group is converted.

### Phase E: consumer adoption (project sessions do it; devops does not open their repos)

After each release the devops session sends ONE hand-off per project (consumers A, B and C; one other consumer is
never broadcast to) through `peers <project>`, in plain words:
1. What the release adds; nothing changes unless they upgrade; the new optional inputs.
2. What a precondition warning looks like, the summary line, and the `precondition-trial:` line.
3. What to send back, per upgraded workflow: **how many runs on the new version they looked at** (zero
   if not upgraded); each run's summary line; each `precondition-trial:` line **together with whether
   that job then succeeded or failed with permission denied**; any CANNOT-VERIFY line; pins still
   below the release.
4. For group 1: write the repo's blind-login list first (secret-read plan step 7), then upgrade.
5. The override, and that its reason shows in their diff.
6. Their decision, not ours: when to bump which pin.
Raw replies go to the private register; only a sanitised summary (§10) goes into RW.

### Phase F (only if Q6 = b or c): conformance run

Its own plan after group 1, walking the whole path: what the owner provides (sandbox project,
billing), the access-repo config entry, a role generated from `catalog.json`, the runs (including the
"lacks the grant" and "conditional grant" cases of §5), teardown; every step safe to re-run.

## Test strategy

- **Unit, in RW CI:** R0-R3, R5, all in `make ci`. In the canonical skill: R3a, R6, R7.
- **Pins before change:** the GAR steps' present behaviour (R0) and `caches` verdicts (R7) are recorded
  green before the code under them moves.
- **Mutation checks** on helper, detectors and rule: drop the status check; read an absent key as
  empty; ignore `guards_destructive`; match a trigger as a raw substring; let a trigger yield nothing;
  return a digest despite findings; write an output name `action.yml` does not declare; let
  `mode: requires` pick up a `when_state` entry; let the helper stop on a `report` entry; accept
  `outputs.results` as the verdict step's read; send an unresolvable package-runner word to
  `unknown`; map `docker/build-push-action` to `action`. Each must turn a named test red. (The scope-filter mutation is on the secret-read build's list.)
- **Real-tree control:** after each wave, `make ci` with the drift summary recorded in DECISIONS;
  expected `U` = 0 and `G` = `X` (every unclassified site waived by name). RW's `secret-reads`
  summary line is identical before and after I3a.
- **One real run of the helper in CI:** the `preconditions-selftest` job, because R2 runs `check.sh`
  directly and only a real run passes through GitHub's own `outputs:` mapping.
- **Fixtures from real answers, sanitised** (§10); a type stays `trial` until §5's evidence exists.
- **Every check states how many items it examined**; zero is an error or exit 2.
- **Not tested here:** real IAM (Q6), GitHub's startup validation (U8), deny policies (U4).

## Risks

1. **A wrong table row passes the drift test.** Rows cite sources; Q6; every reported mid-run 403
   becomes a row fix plus an RCA.
2. **A probe says "missing" for a grant that exists** (U2, U3). `trial` never warns; `measured` needs
   both a granted and a not-granted case; `strict` needs the conditional case too.
3. **A probe says "granted" and the run still fails** (U4). Documented as outside the check.
4. **Guards stay off for months** outside the registry because nobody produces the "lacks the grant"
   measurement. Mitigation: Q6 (b); the generator refusing a `strict` flip while a guard is still
   off; the state is visible in the catalog (`pending-measurement`) and listed in every release note.
5. **A guarded sweep stops because Google's check had a bad minute.** Deliberate, and today's behaviour
   for the registry; sweeps retry on schedule. Recovery workflows are never guarded and never
   strict-stopped, by a written rule (§1), not as a side effect of `halfway`.
6. **Major-release fatigue** and "must take every earlier major" (Q5). Mitigation: per-group batching;
   the override with a reason.
7. **The rollout waits on the secret-read build.** By design nothing with a contract ships before it.
   I0, I1's fix and Phase A ship first.
8. **A trigger list can miss a tool.** Stated limit; per-unit question; Q6.
9. **A project identifier leaks into the public repo.** §10, the fixture lint, diff review; `make names`
   as backstop.
10. **Comment-block source rots silently.** Fail-loud rules and placement checks; `not adopted > 0`
    fails after group 8.
11. **Shared files across parallel units.** I5, one integrator per wave, V1 for vendored files,
    sequenced CC units.
12. **A `report` entry's stop-on-failure lives in the workflow's verdict step, not in the helper.** The
    generator checks that the step exists and reads the result, not its logic. Mitigation: R0 pins
    all four answers in both GAR workflows; `report` needs a `verdict_step` and a measured type.
13. **The recovery list becomes a way round guards.** Mitigation: a fixed list in code, one name to
    start, each addition an owner decision recorded in `DECISIONS.md`.
14. **A measured type sits beside a guard that is still off** for as long as that workflow stays on
    `warn`. Visible in the catalog and in every release note; closed by that group's major (Q5).
15. **Ask 4 is not confirmed by the secret-read plan's owner.** CLOSED 2026-12-11: confirmed, ruling (A).
    (Had it not been, I3a would stay blocked and the drift test would cover gcloud and the two secret rows only.)

## Checklist ("done" = ticked with evidence)

- [x] Critic round 1; dispositions appended. [x] Critic round 2; dispositions appended.
- [x] Critic round 3 on revision 3; dispositions appended. [x] Critic round 4 on revision 4;
      dispositions appended. [ ] Critic check of revision 5 (the round-4 fixes).
- [ ] Owner answered Q1-Q7; each answer in `docs/workflow-contract.md` as a full sentence.
- [ ] Owner confirmed the SKILL.md rule change (D2).
- [x] Secret-read plan accepted the interface (its rev 7); its two conditions accepted here (§6).
- [x] Asks 1-3 taken by its rev 8. [x] Ask 4 written into its rev 9, extended in its rev 10. [x] Its owner confirms ask 4 (2026-12-11, ruling (A)).
- [x] Its two labelled choices (row `words`, `TRIGGERS` scope) confirmed here (§6).
- [ ] D1, D3 done; doc-review clean.
- [ ] R0 red and pins green; I0 green with RCA (may release alone).
- [ ] I1's GITHUB_TOKEN fix green with RCA (may release alone).
- [ ] R1, R2, R5 red on their named assertions.
- [ ] Secret-read build merged; D2; R3a red; I3a green; V1 vendored; R7 pinned; I3c green.
- [ ] R3 red; I1, I2, I3 green; I4 wired incl. the release gate; `make ci` green with drift summary.
- [ ] `preconditions-selftest` green in CI; RW's `secret-reads` line identical before and after I3a.
- [ ] Before group 0: the generate-time `default_check` rule (`TODO.md:"every adopted workflow declares"`) landed and PR5-Q2 answered.
- [ ] Group 0 converted; R0 pins still green; released (minor) on the owner's word.
- [ ] Group 1 converted and released; hand-offs sent.
- [ ] R6 red; I6 green, mutation-checked, vendored; first project report shows the hand-off count.
- [ ] Secret type measured (§5 evidence 1 and 2) from sanitised reports. Each workflow's guard is
      switched on in its OWN group's major (group 1's two there; cleanup-secret-versions in group 2's).
- [ ] Groups 2-8 converted, one release each; `not adopted = 0` enforced.
- [ ] Each `strict` flip: every calling project reported N > 0 runs, zero missing or unverifiable.
- [ ] Q6 follow-up plan written (if chosen).

## Follow-ups (captured, not built here)

- Unify the identity input names in some future major, if the owner wants it.
- Decide where a `precondition_check_reason` that is set but empty is caught when a workflow has no
  helper step (PR-3 doc-review nit; the plan does not say).
- Name a channel for consumers' clean-run reports before the first `warn` to `strict` major (PR-3
  doc-review nit; the page says "report to the maintainers" until then).
- PR-time checks of literal `with:` values against `one_of`, and of the caller's `permissions:`.
- `~/.claude/skills/workflow-preflight/scripts/orkflow_preflight.py`: a stray 0-byte file (10 Dec).
  Provenance unknown; not touched. For the devops session's TODO.
- RW `DECISIONS.md:411-413` still lists "deploy workflows read the bundle" as backlog though #237
  removed the read (CRITIC). A stale line to close.
- The four helm deploys run without `--atomic` (contradiction 19, U21). Adding it changes behaviour on
  the deploy path and is its own decision; not made here. For RW's `TODO.md`.
- The real cost of Q3 (a): look at each of the 83 releases for newly added credentialed calls
  (read-only, RW history only). Done first if the owner asks for the number before answering Q3.
- A Secret Manager REST read on a regional endpoint (`secretmanager.<region>.rep.googleapis.com`) is
  outside `SECRET_READ_SCOPE`, and before I3a it is no trigger at all (critic round 4, L3). No
  regression, and RW has no such URL (contradiction 20). Adding the host is the secret-read plan
  owner's call.

## Critic round 1 disposition

| id | sev | Disposition (rev 2; see round 2 for what was only partly fixed) |
|---|---|---|
| H1 | HIGH | FIXED in rev 2, completed in rev 3 (N4, N5): outcome table, guards fail closed. |
| H2 | HIGH | FIXED in rev 2, completed in rev 3 (N2, N3, N7): shared module, drift before contract. |
| H3 | HIGH | FIXED: no project-level fallback; resource probe or `declared`; `trial`. |
| H4 | HIGH | FIXED in rev 2, completed in rev 3 (N9): §10. |
| M1 | MED | FIXED: helper steps pass `workflow` and `inputs`; generator checks the name. |
| M2 | MED | FIXED: placement checks; Q1 names the cost. |
| M3 | MED | FIXED: fail-loud rules; `contract` key always present; absent = CANNOT-VERIFY. |
| M4 | MED | FIXED in rev 2, completed in rev 3 (N5, N6): skeletons, pins, positive assertions. |
| M5 | MED | FIXED in rev 2, reworked in rev 3 (N1): destructive kinds, `halfway`, guard rule. |
| M6 | MED | FIXED in rev 2, completed in rev 3 (N10): owners for every shared file. |
| M7 | MED | FIXED: §9 and Q3 on writing down an already-used permission. |
| M8 | MED | FIXED: Q5 gate needs N > 0 runs; "7" explained. |
| L1-L4 | LOW | FIXED / ACCEPTED: block location; U14 closed; Q6 wording; U7 names the endpoint. |

## Critic round 2 disposition

| id | sev | Disposition | Where |
|---|---|---|---|
| N1 | HIGH | FIXED. Guards apply to `measured` types only; the three non-GAR destructive sites are named and ship `pending-measurement`, which the generator rejects once the type is measured. The rule is narrowed to effects that can stop halfway (`halfway: possible`); one-call actions are not guarded. §9 gains "switching a guard on is major, in the group's strict major". | Summary; contradiction 9; §1; §9; Q4; Phase D; Risk 4 |
| N2 | HIGH | FIXED. `reach()` accepted; unclassified = one Call per call site plus the per-step fallback; one owner and one registration per kind (table in §6), I3a adds rows and never re-registers; R3a asserts the `:access` row still works and that a second registration is an error; citation refreshed (`:197-228`, rules `:249-407`) and other plans asked to cite by heading; `is_publish_job` named as the known second reader, folded in by I3c behind pin R7. | Header; contradictions 10, 11; §6; R3a, R7; I3a, I3c; checklist |
| N3 | HIGH | FIXED. Triggers match cleaned text in command position or as a URL token, so a label key is not a hit; a variable-held URL is followed or is one unclassified Call; `kubectl`, `helm`, `gsutil`, `bq`, `wrangler`, Python HTTP calls and `*.pkg.dev` are triggers; a `k8s` detector is built; waivers by `file:text` with `WAIVER_STALE`, counted, and listed in the catalog; the "never skipped" claim replaced by a stated limit. | Contradiction 12; §6; R3, R3a; Risk 8 |
| N4 | MED | FIXED. Two entries by state, `on_missing: report`, raw `result_<id>` outputs; step `perm` stays the verdict step with both output names; R0 pins the three outcomes, both messages and the six readers. | Contradiction 8; §1 example; §3; R0 |
| N5 | MED | FIXED by removing the change rather than naming it: a transport failure on a guard fails the step, as today; an HTTP error is treated as missing, as today. Answer classes separated (`bad-answer` vs `no-transport`). The 403/5xx and curl-failure GAR cases are relabelled pins; the only red GAR case is the false grant. Q4 corrected. | Contradiction 7; §3; R0; Q4 |
| N6 | MED | FIXED. Phase B rule: every absence test carries a positive assertion (a count or a sibling that is processed); each listed test rewritten that way. | Phase B rule; R2, R3, R3a, R6 |
| N7 | MED | FIXED. `passed_digest` is returned by the checker's `verify()` only with zero findings; a skeleton returns none; `--check` recomputes; `release.yml` runs `make catalog contract-drift` before tagging (I4, R5). | Contradiction 13; §2; §8; R1, R3, R5; I4 |
| N8 | MED | FIXED. Status is per resource TYPE in one table; the trial line's exact content is fixed; `measured` needs a granted and a not-granted case each paired with the real step's outcome, plus a conditional-grant case before `strict`; §9 covers the strict case; Phase E asks for the pairing. | §1; §3; §5; §9; Phase E; Q6 |
| N9 | MED | FIXED. Project numbers, provider paths, request ids added; "keys verbatim, values replaced"; a fixture lint for 12-digit numbers and foreign SA emails. | §10; R2 |
| N10 | MED | FIXED. D2 split and moved late (Phase A no longer waits); interface text has one writer (secret-read build); `DECISIONS.md` owned by D1 then I5; V1 owns the vendored RW files; the `vendor.sh` list is asked of the module's creator, else I3a. | Steps preamble; Phase A; V1; I5; §6 |
| N11 | LOW | FIXED. I0: standalone GAR status-check fix with RCA. | Summary; I0; R0 |
| N12 | LOW | FIXED. Three input-rule rows in the outcome table; §9 line. | §3; §9 |
| N13 | LOW | FIXED. Counted from RW history (proxy): 8 of 83 releases at most. | Facts; Q3 |
| Q4 (2) | - | FIXED. Rollback and other one-call actions are never guarded, so an API blip cannot block them. | §1; Q4; Risk 5 |
| Q5 cost | - | FIXED. "Must take every earlier major" stated, with the override as the escape. | Q5; Risk 6 |

## Critic round 3 disposition

Round-2 rows above that say "FIXED" for N1, N2, N3, N4, N5 and N13 were only partly right; the rows
below complete them. Everything marked VERIFIED (rev 4) was re-run for this revision in RW `a9dbe61`.

| id | sev | Disposition | Where |
|---|---|---|---|
| F1 | HIGH | FIXED, pending the other plan's owner. Each reader of the shared module counts only its own kinds: `secret-reads` sees `SECRET_READ_SCOPE` (gcloud, client-library, unknown, and `rest`/`action` only on a secret host or action), the drift test sees every kind. Kind alone was not enough (monitoring REST and secret REST share `rest`), so `Call` gains `target` and `TRIGGERS` maps each trigger to one kind. `set -- helm ...; "$@" $EXTRA` is one classified `k8s` Call, never silent after I3a, with R3a tests; the `npx "$pkg"` form of wrangler was found on the way and covered. Written into the secret-read plan as ask 4 (its rev 9). Its two labelled choices are confirmed. | Contradictions 10, 19, 20; §6; R3a; I3a; Risk 15; secret-read plan "Change note: ask 4" |
| F2 | HIGH | FIXED. Three fixed outputs declared in `action.yml` (`result`, `http`, `results` as JSON). R2 asserts every output through the `outputs:` mapping; the generator rejects a reference to an undeclared output; a CI self-test job runs the action for real. | Contradiction 18; U19; §1; §3; R2, R5; I2, I4 |
| F3 | MED | FIXED, per workflow. `pending-measurement` stays valid on a measured type while that workflow's default is `warn`, and fails only when that workflow goes `strict`. Measuring a type is its own change and never moves a guard. | §1 guard rule; §5; §9; Q4 point 1; Q5; Phase D; checklist; Risk 14 |
| F4 | MED | FIXED. Destructive effects carry `type` and `identity`; three fixed reason forms (`pending-measurement:T`, `no-probe:T`, `recovery-path`), free text rejected everywhere; `PROBE_TYPES` gains the status `no-probe`. One of the critic's two examples was not confirmed and is not used. | §1; contradiction 21; R1; Q4 point 4 |
| F5 | MED | FIXED. A `report` entry passes every answer through; the helper decides nothing. Step `perm` exits non-zero on `no-transport` in both cleanup states. The R0 pin stays as written and now names both states. `report` needs a `verdict_step` and a measured type. | Contradiction 7; §1; §2; §3; R0; Q4 point 3; Risk 12 |
| F6 | MED | FIXED, first option. A `mode: requires` step is required only for an identity with a runtime entry that has no `when_state`; a step that would select zero entries is an error at generate time; the summary counts `W`. | §2; §3; R1, R2; group 0 |
| F7 | MED | FIXED. An explicit recovery rule: workflows on `RECOVERY_WORKFLOWS` (rollback-service) are never guarded and never strict-stopped by a permission check. Q4 point 2 reworded with the two limits (a false "missing"; Helm without `--atomic`). | §1 recovery rule; §3; §4; Q4 point 2; Risks 5, 13 |
| F8 | MED | FIXED. Stated as a floor: at least 7 of 83 releases, about 1 in 12, the true number higher and not measured. 26 / 13 / 14 re-run. The measurement is offered before the owner answers. | Facts; Q3; follow-ups |
| nit 1 | - | FIXED. The waiver shape is new; `caches` keys by job. | §6; Reuse |
| nit 2 | - | ALREADY FIXED by the secret-read plan's rev 8 (its change note corrects that sentence; read). | §6 cross-plan state |
| nit 3 | - | FIXED. The registry row is grandfathered as `measured`, said in its evidence note. | §1; §5 |
| nit 4 | - | FIXED. The guarantee is scoped to tags cut by `release.yml`; a hand-pushed tag is outside it. | §2; D1 |
| nit 5 | - | FIXED. The summary says a guard stops or does the workflow's designed smaller job. | Decision summary |
| nit 6 | - | FIXED. A real run proves the list for the paths it took. | Q6 |
| nit 7 | - | FIXED. A fix released alone writes its own DECISIONS entry in its own PR. | Steps preamble; I0, I1 |
| nit 8 | - | FIXED. The digest hashes contracts; `--check` re-running `verify()` is what makes it sound. | §2 |

## Critic round 4 disposition

Source: `devops/.scratch/critic-rw-contract-plan-r4.md` (0 HIGH, 5 MEDIUM, 6 LOW), read in full. Every
code fact below marked VERIFIED (rev 5) was re-read in RW `8c86075` for this revision. None rejected.
Owner questions Q1-Q7 are unchanged. The round-3 row F1 said the `npx "$pkg"` form was "covered"; it
was only partly right, and M1 below completes it.

| id | sev | Disposition | Where |
|---|---|---|---|
| M1 | MED | FIXED. (a) The package word's version is stripped before it is resolved, so `wrangler@${V}` resolves to `wrangler`. (b) A package name that still cannot be resolved is the new resolver-outcome kind `pkg-runner`, outside `SECRET_READ_SCOPE` and never `unknown`; the drift test still reports it. Reason labelled INFERRED (gcloud is not run through an npm package runner). (c) RW's exact two-assignment shape is an R3a fixture expecting ONE `cloudflare-cli` Call, and I3a's real-tree control names that Call. (d) Owner named: I3a, an in-place edit of the shared resolver after the secret-read build; that plan's rule 3 now has a "Package runners" bullet saying so. The invariant is restated ("I3a adds no new way to produce `unknown`"). VERIFIED (rev 5): `deploy-cloudflare-worker.yml:301-307`; it is RW's only such call. | Contradiction 19; §6 (trigger bullets, owner table, scope table, invariant, cross-plan state); R3a; I3a; mutation list; secret-read plan rev 10 |
| M2 | MED | FIXED. `docker/build-push-action` is an `image-push` trigger owned by I3a's detector and is no longer an `action` row; its `with.push` is read as `is_publish_job` reads it today. `get-gke-credentials` is an `ACTION_ROWS` row, kind `action`, out of the secret-read scope. R3a asserts exactly one `image-push` Call and no `action` Call. VERIFIED (rev 5): 3 build-push sites, 5 get-gke-credentials sites, canonical `:1866-1869`. | §6 (trigger bullets, owner table); R3a; I3a; mutation list |
| M3 | MED | FIXED. Every `report` entry is checked by its own `mode: one` step, with or without a `when_state`, and is never picked up by `mode: requires`. The verdict-step check is a whole-token match on `steps.<that step>.outputs.result`, so `outputs.results` and another step's `result` both fail. R1 gains the two failing cases with a passing twin; the mutation list gains one. | §1 (`report` rule, fail-loud list); §2; §3 summary line (`W`); R1; R2; test strategy |
| M4 | MED | FIXED, first option of the critic's two. "Entry" is defined per mode; in `mode: inputs`, `examined` counts inputs that have rules and the summary line says so. A `mode: inputs` step is required only when the contract has input rules, and is an error when it has none. The second option (a mandatory `non_empty` on every login input) is NOT taken: 4 workflows declare `service_account` as `required: false` (VERIFIED rev 5), so it would add a stop that does not exist today. One gap seen on the way and left open by name: where the step sits in a workflow with no login. | §2; §3; R1; R2; R5; Phase D (open note) |
| M5 | MED | FIXED. The example's rule is `one_of: [enforce, preserve, unlock]`; `enforce-lock`'s `when` holds `dry_run` only, and the policy in force moved into `when_state`, with `pre_enforce`'s `if:` on `steps.policy.outputs.policy`. A general rule is added: a value worked out from several inputs never goes in `when`. R0 pins `unlock` and `relock_immutable_tags: false`. VERIFIED (rev 5): `cleanup-gar-images.yml:714-727`, `:778-781`. | §1 example and `when_state` rule; R0 |
| L1 | LOW | FIXED. The self-test job also runs `mode: one` on a `when`-false fixture entry, with no network, and asserts `result` is `skipped` and `http` is empty. | R5; I4 |
| L2 | LOW | FIXED. The generator rejects `contracts_path` outside `ci.yml`'s `preconditions-selftest` job. | §1 fail-loud list; §3; R1; I4 |
| L3 | LOW | FIXED, one part recorded as a limit. `SECRET_READ_SCOPE` is a literal set, never computed from the row tables; `Call.target` is defined for `client-library`, for any `uses:` step and for `pkg-runner`; hosts are lower-cased with the port removed; R3a tests it. The regional Secret Manager endpoint stays out of scope (no regression, none in RW): a follow-up for the other plan's owner. | §6; R3a; follow-ups; secret-read plan rev 10 |
| L4 | LOW | FIXED. `unknown` and `pkg-runner` are named resolver outcomes, not trigger kinds; "`unknown` is in every reader's scope" now says `secret-reads` and the drift test, not `caches`. | §6 |
| L5 | LOW | FIXED in the secret-read plan (rev 10): its status line says ask 4 awaits its owner's confirmation; the two "registers only `image-push` and `k8s`" sentences name the four kinds. Its rev 8 change note is history and was left as written. | Secret-read plan: status line; "Where the rules are built"; "Order" |
| L6 | LOW | FIXED. The 2026-10-21 entry is cited (it is in `DECISIONS-ARCHIVE.md:406-410`, not `DECISIONS.md`; item 2 read) with the code line; "never a stop" now reads "the helper never stops", and the recovery rule says it binds the helper only. | §1 recovery rule; §3 table; Reuse |

## Build-readiness: decisions for builders (2026-12-11, revision 6)

Source: the zero-decision gate report `devops/.scratch/gate-contract.md` (units D1, D3, R0, R1, R2, R5, I0,
I1, I2: the ones that do not wait for `command_calls.py`). Every item below is settled by an owner ruling, by
this plan's own text, by an existing pattern in code, or by an engineering consideration, and says which.
RW lines were re-read for revision 6 at RW HEAD unless a line says "gate report, not re-checked".
**Corrected in revision 7 (critic H1):** revision 6 said the canonical checker's lines were re-read too. They
were not: they matched the 2026-12-10 state, and the rw-pin-marker plan has changed that file since. The
checker and its test file are now cited by name (block X, first paragraph). These items bind builders. Where
one disagrees with older text above, this section wins and says so. A critic reviewed revision 6 of this
section; its findings are dispositioned in "Build-readiness critic round disposition" at the end.

<!-- X-BLOCK-START -->
### Cross-plan interface, settled once (this block is identical, word for word, in both plans)

It covers `scripts/command_calls.py` in the canonical workflow-preflight skill: built by the secret-read
plan's steps 3-4, extended in place by the contract plan's unit I3a, imported by `workflow_preflight.py` and
by RW's `scripts/check_contract_drift.py`. No owner ruling is changed. Each item is an engineering decision
and names its source. The canonical checker and its test file are cited by `def`, class or constant name,
never by line: more than one plan edits them, so their lines move. The names were re-read in the tree of
claude-config commit `a0bc43f916e3`, which holds the rw-pin-marker plan's checker change. Line numbers are
kept only for `vendor.sh` and the hook, which that change did not touch.

- **X1. Imports go one way.** `command_calls.py` imports the standard library and PyYAML only, never
  `workflow_preflight`. Reason: the checker runs as a script (`python3 scripts/workflow_preflight.py ...`),
  so its module name is `__main__`; an `import workflow_preflight` from the module would load the file a
  second time, with a second `Fatal` class and a second registry. The names both files need MOVE into
  `command_calls.py` and are imported back, so nothing is copied ("neither plan forks a parser"): `class
  Fatal`, the PyYAML guard (the `try: import yaml` block at the top of the file), `def
  parse_workflow_text` (it raises `Fatal`), `SLUG_RE` with `def repo_slug`, and `GCLOUD_DEPLOY_RE` (the
  pattern unchanged). `workflow_preflight.py` keeps each as a module attribute (`from command_calls
  import ...`), so every existing test that reaches them through the checker passes unchanged. One trap
  for test writers: after the move `own_slug()` (X7) calls `command_calls.repo_slug`, so a test that
  needs a fixed slug there patches `command_calls.repo_slug`. Setting the checker's own attribute, as the
  present test `test_inherit_with_unknown_caller_org_is_cannot_verify` does (`self.m.repo_slug = ...`),
  changes only what the checker's own functions see.
- **X2. The import is at the top of the file, and loud.** `workflow_preflight.py` first puts its own folder
  on the path, once (`p = str(Path(__file__).resolve().parent)`, then `if p not in sys.path:
  sys.path.insert(0, p)`; the test file loads the checker again for every test, so an unguarded insert
  would add one entry per test), then imports `command_calls`. The path lines are needed because the test
  file loads the checker with `importlib.util.spec_from_file_location` (`def load` in
  `test_workflow_preflight.py`), which adds no folder. With the file absent, every subcommand prints
  `error: command_calls.py is missing beside workflow_preflight.py; re-run vendor.sh, or copy
  command_calls.py beside it` to stderr and exits 2. Only that case gets that message: the guard catches
  `ModuleNotFoundError` whose `name` is `command_calls`, and nothing else. Any other import failure (a
  name `command_calls` no longer has, a missing module under it) is raised as it is, with its traceback,
  because "the file is missing" would then be false. Not lazy: after
  X1 every subcommand uses the moved names. Checked: the dispatch guard hook runs the canonical copy
  (`~/.claude/hooks/guard-workflow-preflight.py:34`), which has both files; `vendor.sh` copies its whole
  list (`vendor.sh:14`, `:54-63`). One test pins the message and the exit code (a temp folder holding the
  checker alone, run as a subprocess). Every other importer (`test_command_calls.py`,
  `check_contract_drift.py`) uses the same lines, the guarded path insert and a plain `import
  command_calls`, so one process holds ONE module object and ONE registry. The checker's CLI tests run
  `main()` in-process (`def run_cli` in `test_workflow_preflight.py`), so a change a test makes to the
  module's tables is seen by `secret-reads`.
- **X3. `Call`** is a `typing.NamedTuple` with exactly these fields in this order: `workflow, job, step,
  file, line, kind, words, identity, classified, why, target`.
  - `workflow`: the workflow file's base name (`deploy-cloud-run.yml`), as findings and waivers print it.
    `job`: the job key.
  - `step`: the 0-based index of the step in the JOB's own `steps:` list. A call inside a followed action,
    script or Makefile carries the index of the job step that reached it.
  - `file`: the repo-relative POSIX path of the file that holds the text (the workflow, or the followed
    script, action or Makefile). `line`: 1-based, in that file (X4).
  - `kind`: the kind `TRIGGERS` gives the matched trigger, or the resolver outcome `unknown` (and
    `pkg-runner` after I3a).
  - `words`: a tuple of strings. For a command it starts with the command word and holds the literal words
    from there on, global flags removed, up to but not including the first word that starts with `-` or is
    not a plain literal (it holds `$`, a backtick or a glob character): `gcloud --project "$P" run deploy
    "$SVC" --image x` gives `("gcloud", "run", "deploy")`. Readers match by PREFIX. This is the form the
    contract plan's examples already have (`("helm", "upgrade")`, `("wrangler", "deploy")`). A `rest` or
    `action` Call that matches a row carries the row's `words`; a `client-library` Call carries
    `("secretmanager", "versions", "access")`; an unclassified Call carries what could be read, possibly
    `()`.
  - `classified`, for kind `gcloud`: `False` when the literal words stop at a non-literal word while they
    are still a proper prefix of a read or deploy path (`secrets versions access`; `run deploy`, `run
    services update`, `deploy`, `app deploy`, `functions deploy`), the empty prefix included, because the
    next word could complete it; `True` otherwise. So `gcloud run deploy "$SVC"` is classified and `gcloud
    run "$VERB"` is not. (INFERRED design: it is the secret-read plan's rule 3, "a call's words are not
    literal", made exact.)
  - `identity`: the normalised identity in force (secret-read rule 6), or `None` when it is unknown.
    `why`: one sentence when `classified` is `False` or when the Call comes from the text match of X10;
    else `""`. `target`: as both plans already define it.
- **X4. `Call.line`.** Shell text is cleaned as a list of (line number, text) pairs, never as one re-joined
  string, so each cleaned line keeps the number of its first physical line: a `\`-continued command reports
  the line where it starts, and removed text (comments, `echo` arguments, a heredoc body handed to the
  Python rule) does not shift later lines. For a workflow step the base line comes from PyYAML node marks:
  the module parses the file once more with `yaml.compose()` and reads `start_mark.line` of each step's
  `run` and `uses` value nodes (the checker has no line tracking today, only `yaml.safe_load` in `def
  parse_workflow_text`). A literal block (`run: |`) starts on the line after the indicator; a
  one-line `run:` is its own line; in a folded block (`run: >`), where YAML joins lines, every Call reports
  the line of the `run:` key (a stated limit, written into SKILL.md "Not detected"). A plain or quoted
  `run:` value that runs over several lines is folded by YAML in the same way and has the same limit. A
  `uses:` Call reports
  the line of its `uses:` key. A call in inline Python reports the heredoc's first body line plus the `ast`
  node's `lineno` minus 1; a call in a followed file reports its line in that file. Check values, VERIFIED
  at RW HEAD: `cleanup-secret-versions.yml:298` and `:338` are the first physical lines of the two `gcloud
  "${cmd[@]}"` commands, both `\`-continued, and `:338` comes after a Python heredoc body.
- **X5. `TRIGGERS` is one flat dict. A key is a 2-tuple `(type, pattern)`; the value is the kind, a
  string.** Four types:
  - `("word", "gcloud")`: a command word, compared exactly, in command position (a word the resolver reaches
    included);
  - `("host", "secretmanager.googleapis.com")`: an `fnmatchcase` glob against the URL's host, lower-cased,
    port removed;
  - `("uses", "google-github-actions/get-secretmanager-secrets")`: the `owner/repo[/path]` of a `uses:`
    step, lower-cased, ref removed, compared exactly;
  - `("text", r"access_?secret_?version")`: a regular expression searched case-insensitively in shell text
    and in Python text (the client-library read).
  The secret-read build's `TRIGGERS` holds five entries: these four and `("uses",
  "google-github-actions/deploy-cloudrun")`, kind `action`, for Google's deploy action (the secret-read
  plan's owner ruling BR-Q1 (a), 2026-12-11). So that build has one host and two actions. `ACTION_ROWS`
  holds two rows: `google-github-actions/get-secretmanager-secrets` with words `("secretmanager",
  "versions", "access")`, and `google-github-actions/deploy-cloudrun` with words `("run", "deploy")`.
  `SECRET_READ_SCOPE` names both actions as literals. No test may assert the NUMBER of entries or rows:
  the contract plan's unit I3a adds more of both. "One trigger, one kind" is a property of the table, and the dict gives it:
  one key has one value. Repo content never makes `calls()` raise `RegistryError`; that error belongs to
  `register()` alone (X6). What happens at a call site is fixed by three rules.
  - (1) **A call site is one command in command position.** A command inside `$( ... )` or backticks is
    its own call site (secret-read rule 1: that part really runs). Each `uses:` step and each text match
    of X10 is one too.
  - (2) **The command word wins.** In a command whose command word is a `word` trigger (a word the
    resolver reaches included), a URL or a `text` match among that command's own words is that command's
    argument. It is not a hit, and the command's one Call covers it. So `gcloud scheduler jobs create http
    j --uri=https://<a listed host>/...` is ONE `gcloud` Call. In `curl -H "Authorization: Bearer
    $(gcloud auth print-access-token)" https://<a listed host>/...` the inner `gcloud` command and the
    outer command's `host` hit are two call sites, so two Calls. An HTTP client such as `curl` is for that
    reason never made a `word` trigger: its URL is the hit. In a command with no `word` hit, each URL
    token whose host matches is one `host` hit, and a `text` match inside a URL token that already made a
    Call adds nothing (X10's rule for consumed text).
  - (3) **One token, one Call.** A host that matches several `host` keys of one kind is one hit of that
    kind. If the matching keys name two kinds, a key with no wildcard wins; if that does not settle it,
    the hit is ONE Call of kind `unknown`, `classified: False`, whose `why` names the keys. That is a
    defect of the table: it is reported, and it is never a crash.
  Tests add entries with
  `unittest.mock.patch.dict(command_calls.TRIGGERS, {("word", "helm"): "k8s", ("host",
  "monitoring.googleapis.com"): "rest"})`.
- **X6. `register(kind, detector)` and `DETECTORS`.** `DETECTORS` is a module-level dict from kind to
  detector. `register()` is its only writer outside tests and raises `command_calls.RegistryError` (a
  subclass of `ValueError`) when the kind is already there. There is no `unregister()`. Tests make every
  change inside `unittest.mock.patch.dict(command_calls.DETECTORS)` (and `patch.dict` on `TRIGGERS`,
  `patch.object` on `REST_ROWS` and `ACTION_ROWS`), which puts the old state back on exit, so nothing leaks
  from one test to the next; "the `k8s` detector unregistered" is `del command_calls.DETECTORS["k8s"]`
  inside such a block. (`unittest.mock` is already imported at the top of the test file,
  `test_workflow_preflight.py`.)
  A detector is called once per trigger hit: `detector(site)` returns `(words, classified, why)` or `None`.
  `site` is a `Site` NamedTuple built by the module: `trigger` (the matched `TRIGGERS` key); `words` (the
  resolved word list of the command that holds the hit, starting with its command word; `()` when there is
  none, as for a `uses:` step); `url` (the URL token of a `host` hit, else `None`); `uses` (the
  `owner/repo[/path]` of a `uses` hit, else `None`); `with_` (that step's `with:` mapping, else `{}`);
  `text` (the cleaned text of the call site). The detector returns only what it alone knows; the module
  fills every other `Call` field. A `None`, or a hit whose kind has no detector, is ONE `classified: False`
  Call of that kind whose `why` says so: never silence. The resolver calls the detector once per resolved
  word list, so the union over branch assignments gives one Call per distinct list, all at the line of the
  call.
- **X7. Config into `calls()` and `reach()`.** The positional signatures stay `calls(root, workflow_path)`
  and `reach(root, workflow_path)`. Each takes ONE keyword-only argument, `config=None`: the path of the
  repo's `.workflow-preflight.json`, `None` meaning `<root>/.workflow-preflight.json`. The module reads one
  key from it, `self_callee.repo`, in one function, `own_slug(root, config=None)`: that value when the file
  exists and has it, else `repo_slug(root)`, else `None` (an own-slug `uses:` then counts as not followed).
  It validates nothing; `load_config` in the checker stays the validator. So a two-argument caller (the
  drift test) and `secret-reads` (which passes its `--config` value) get the same answer on the same tree.
- **X8. `reach()`** returns a `Reach` NamedTuple: `followed` (a list of `(kind, path)`, kind `action` or
  `script`, path repo-relative), `not_followed` (a list of `(workflow, job, step, ref, why)`), `logins` (a
  list of `Login`), `impersonated` (a list of `(workflow, job, step, identity)`). `Login` is a NamedTuple
  `workflow, job, step, file, line, identity`, with `step` as in X3 and `identity` normalised by secret-read
  rule 6, or `None` when the login names none (direct WIF, `credentials_json`). A login is a
  `google-github-actions/auth` step, in the job or in a followed action. **`reach()` is the only reader of
  login steps in either plan.** The contract plan's placement rules ("a `mode: requires` step after its
  login step", "a `mode: inputs` step before the login") take each login's `job`, `step` and `identity`
  from it and match a contract `identity: X` to the login identity `inputs.X`; the generator never matches
  an auth action itself (contract plan, "Reuse / supersede / drop": no reader of step text outside the
  shared module). Those placement rules are therefore built after V1 (contract-plan unit I1c).
- **X9. Two module functions say what a Call is, for every reader.** `is_deploy(call)`: kind `gcloud` and
  `GCLOUD_DEPLOY_RE` matches `" ".join(call.words)`, or kind `action` with `words == ("run", "deploy")`,
  which is the row of Google's `deploy-cloudrun` action (the secret-read plan's owner ruling BR-Q1 (a),
  2026-12-11). `is_secret_read(call)`: kind `gcloud` with `words[:4]
  == ("gcloud", "secrets", "versions", "access")`, or kind `rest`, `action` or `client-library` with `words
  == ("secretmanager", "versions", "access")`. `secret-reads`, and `caches` after I3c, call these and never
  match text themselves. The `action` clause of `is_deploy` is for `secret-reads` only: `caches` reads
  kinds `image-push` and `gcloud` and never an `action` Call, so the owner's 2026-12-10 publish/deploy
  definition is unchanged for it.
- **X10. The secret-read plan's rule 4 text search, with no double count.** A deploy reaches readers only
  as a Call. The module first builds Calls from command position and the resolver, and records for each the
  spans of cleaned text it consumed: the command itself and every assignment the resolver used. It then
  runs `GCLOUD_DEPLOY_RE` over the same cleaned shell text. A match inside a consumed span adds nothing. Any
  other match (an assignment no call runs, a deploy behind a prefix word such as `xargs` or `timeout`, a
  literal `bash -c '...'` string) is ONE `gcloud` Call, `classified: True`, `words` = the matched words,
  `why` = `text match (rule 4)`, at the line of the match. So `set -- gcloud run deploy s; "$@"` is one
  Call, at the `"$@"` line; the drift test counts each deploy once; and nothing rule 4 matches as text
  today stops counting.
<!-- X-BLOCK-END -->

### This plan's units

- **C1. Red tests and `make ci` (the gate's cross-cutting blocker).** Facts, VERIFIED: `make ci` runs the
  three files these units edit (`Makefile:122-124` `catalog`, `:179-182` `step-bodies`, `:239-241`
  `ci-gate-tests`); `.githooks/pre-push:41` runs `make ci` and aborts the push when it fails, so a red test
  in one of those files cannot even be pushed. RW has NO expected-failure convention today: 0 hits for
  `expectedFailure`, `xfail`, `skipTest` or `unittest.skip` in `tests/*.py`, `scripts/test_*.py`, `Makefile`
  and `.githooks/` (the same search finds other words there, so it did look). Each harness has its own
  `check()` and summary (`tests/run_step_tests.py:2540`; `tests/run_gen_catalog_tests.py:30-37`, `:243-250`;
  `tests/run_ci_make_tests.py:180-192`). The fleet's convention for a test that cannot pass yet is "skipped
  with a named reason, reported, never silently missing" (canonical `test_workflow_preflight.py`, the
  docstring of `class VendorTests`),
  and the fleet rule for a known red is to make it "skip with a named reason, so it cannot hide a new
  failure" (`~/.claude/CLAUDE.md`, Bug Fixes). Two rules follow.
  1. **Default: a red test merges in the same PR as the change that turns it green.** Red is confirmed
     first, locally, by running that one test file; the unit's return records `N new, N failing, each on its
     own assertion`. The PR is pushed only when green. No marker.
  2. **A red test whose green unit is in a LATER PR is HELD by a strict marker: run every time, counted,
     listed by name.** One new helper, `tests/held.py` (owned by R0, lands in PR-1), used by all three
     harnesses. `check(name, cond, detail="", held=None)` in the two `check()` harnesses, and a decorator
     `@held("<unit>")` in `run_ci_make_tests.py`; the value is the unit that turns the test green (`group-0`,
     `I4`). A held test that FAILS on its assertion prints `  held <name> (red until <unit>)` and is counted
     as held, not failed. A held test that PASSES is a FAILURE (`passes but is held until <unit>: remove the
     marker`), so the unit that turns it green must remove the marker in the same PR. A crash or any error
     other than the assertion is a failure, never "held" (Phase B rule). Each file's summary gains `, H held
     red` and one `HELD: <name> (until <unit>)` line per test; with H = 0 the summary line is byte for byte
     what it is today. R0 adds two self-checks of the helper (a held red is counted as held; a held green is
     a failure). I5 reports the held total after every wave.
     **Expiry is mechanical** (critic L5). `tests/held.py` holds `OPEN_UNITS = ("group-0", "I4")`, and a
     marker that names a unit not in that tuple is a FAILURE. The unit that turns its tests green takes
     its name out of the tuple in the same PR as the markers, so once the tuple is empty no held marker
     can exist. R0 adds a third self-check for it. Accepted limit: a held test is known to be red for the
     right reason only when it is written (the unit's return records it); if a later change makes it red
     for another reason, that shows only when the marker comes off.
  Held in this plan, and nothing else (as C9 amends for R5): R0's "Red, for group 0" part (until `group-0`), and all of R5 (until
  `I4`). R1's checker cases are not held: they use a test double (C6). Two checklist lines are added by this
  item: "held red tests listed in every wave report" and "0 `held` markers left after I4 and group 0".
  Why not a long-lived branch: R0's file has 4,763 lines and every Phase D unit returns hunks for it. Why
  not a test file outside `make ci`: nothing would run or count it; no test today checks that every
  `tests/run_*.py` is wired (the 10 tests of `run_ci_make_tests.py`).
- **C2. PR order for the units that do not wait for the module.** PR-1: R0 + I0. PR-2: R1a + I1a. PR-3: D1,
  then D3. These three are independent and may land in any order. PR-4: R1b + I1b, after PR-2 (same files)
  and PR-3 (docs before tests). PR-5: R2 + I2, with R5 written held, after PR-4. After V1: R1c + I1c. Every
  PR's last step regenerates `catalog.json` (and `actions/preconditions/contracts.json` once the generator
  writes it) with `python3 scripts/gen_catalog.py`, then runs `make ci`. In this window a PR is one chain of
  units and so has one writer of those files; I1's "Does NOT write `catalog.json`" applies from the first
  multi-unit wave on, where I5 is the writer. A PR released alone writes its own `DECISIONS.md` entry
  (preamble). Builders end at a green local `make ci` in the worktree and never commit, push or open a PR.
  Before PR-1's first unit the dispatcher copies this plan again into the RW worktree as
  `plans/2026-12-11-workflow-contract.md`: the copy there is revision 5 and holds none of this section
  (critic L10). That file is public, so the `names` check is run on it before it is committed.
- **C3. D1.** Files: `docs/workflow-contract.md` (new), `README.md` and `docs/PLATFORM.md` (a link and one
  sentence each), `DECISIONS.md`, and `scripts/check_docs_coverage.py`: one line, adding `workflow-contract`
  to the set of standalone pages at `:56-60`. Without it `make docs-coverage` fails with "docs/
  workflow-contract.md has no workflow or action" (`:62-64`).
  - `docs/preconditions.md` and the action's README row leave D1 for PR-5: the same check fails an action
    with no page or README link (`:45-50`) and a page with no action (`:62-64`), so page and `action.yml`
    must land together.
  - The `AGENTS.md:104-110` correction leaves D1 for PR-2: those lines describe a catalog field, and change
    with it (C5).
  - The `docs/release-process.md` gate lines leave D1 for I4, the unit that makes them true.
  - `DECISIONS.md`: the rulings entry exists (`DECISIONS.md:186`, "2026-12-11 — Workflow contract: each
    workflow is a function"). D1 writes ONE new dated entry for the documentation change; it links to that
    entry, restates no ruling and does not edit it.
  - True on public `main`: `docs/workflow-contract.md` opens with a status table, one row per part (the
    contract block and the catalog's `contract` key; the catalog's `permissions_source` key; the helper
    action; the override inputs; the drift gate; the release gate; the PR-time rule), each `planned` or
    `released in vX.Y.Z`. The unit that ships a part flips its row in its own PR to `on main, not yet
    released`, because the version is chosen only at release. The release commit that cuts the tag
    then replaces each `on main, not yet released` with `released in vX.Y.Z` (dispatcher ruling
    2026-12-11, PR-3 critic L2). So no row ever names a tag that does not exist. The `permissions_source`
    row exists because PR-3 may land before PR-2: the page then shows that key as `planned`, never as
    present (critic L7). Content: §1-§10, rulings Q1-Q7, and C5-C8 below (the `permissions_source` key,
    the `contracts.json` schema, the entry's `type:` key, how `when` is compared, the retry numbers).
  - Review moves with the text (critic L6). `docs/preconditions.md` (PR-5) and the
    `docs/release-process.md` lines (I4) left D1 and so left D3. Each gets D3's two steps in its own PR,
    a critic pass and then `doc-review`, before that PR is pushed.
- **C4. R0 and I0 (PR-1).** R0 has two parts: the I0 red tests with every pin (merged green with I0), and
  "Red, for group 0", held until `group-0` (C1). Stub: `run_perm_step(body, *, started="true",
  granted=True)` (`tests/run_step_tests.py:521`) gains three keyword-only arguments, `http=200`, `body=None`
  (a raw response body; when given it replaces what `granted` builds) and `transport_fail=False`; the
  defaults leave every present caller unchanged. R0 also pins the non-JSON 200, red today: with status 200
  and a body that is not JSON, both steps take their "missing" branch (cleanup: `can_update=false`, then
  per state; retire: stops with its present error text) and do not die on a `jq` error. Source: §3,
  "bad-answer = ... a 200 that is not the expected JSON" and "`missing` or `bad-answer`:
  `can_update=false`". I0: capture in `testperms`' form (`actions/env-up/lib.sh:52-62`: `-w
  '\n%{http_code}'`, split, `.permissions // []`); any non-200, and any body `jq` cannot read, goes to the
  "missing" branch; a curl failure still fails the step. No new text: messages A and B and retire's error
  stay byte for byte on 403, 5xx and non-JSON, and no line naming the HTTP status is added (the "resource
  does not exist" wording belongs to the helper, I2). I0's files gain `DECISIONS.md` (its RCA entry, when
  released alone). Release type: asked at release, as the row says.
- **C5. R1 and I1 are three parts each.**
  - **R1a + I1a (PR-2), the GITHUB_TOKEN fix.** The key `jobs.<job>.declared_permissions`
    (`scripts/gen_catalog.py:203`) keeps its name and now holds the EFFECTIVE grant: the job's own block,
    else the workflow-level block, else the string `inherits-caller`. A new sibling key
    `jobs.<job>.permissions_source` holds `job`, `workflow` or `caller`. The key SET only grows (one new
    key), but the VALUE of `declared_permissions` changes for every job with no block of its own: it
    becomes the workflow-level grant, and every reusable workflow in RW has a top-level `permissions:`
    (critic's count, 48 of 48; not re-counted here). That change is the bug fix. Readers of the key found
    in RW, `~/.claude/skills` and `~/.claude/bin`: `AGENTS.md:104` and `:110` only. Readers in consumer
    repos are UNVERIFIED (no project repo is opened from here), so PR-2's `DECISIONS.md` entry and its
    release note say in words that the value changed (critic L8). R1's case reads "workflow-level `permissions:` reported with `permissions_source:
    workflow`". Files: `scripts/gen_catalog.py`, `tests/run_gen_catalog_tests.py`, `AGENTS.md` (`:104-110`
    say that the grant shown is the effective one and that `permissions_source` tells where it comes from;
    written before the test), `catalog.json` (regenerated), `DECISIONS.md` (RCA).
    "Confirm the zizmor audit" is done here and means three recorded results: (1) `zizmor.yml` has no entry
    that ignores or disables `excessive-permissions` (its rule keys today: `unpinned-uses`,
    `template-injection`, `self-repository`, `github-app`, `unpinned-images`, `unsound-ternary`,
    `github-env`, `cache-poisoning`); (2) a positive control in RW's own shape: the `make zizmor` command
    line (`Makefile:258-262`) run on two one-job fixture workflows kept under `.scratch/`, both `on:
    workflow_call` as RW's reusable workflows are, one with `permissions: write-all` at the top level and
    one with it on the job; the result records, for each fixture, whether `excessive-permissions` was
    reported; (3) `make zizmor` on the tree is green. If either fixture of (2) reports nothing, the audit
    is not active for that shape, and the item returns BLOCKED, never "confirmed". A fixture on `on: push`
    would prove the audit for a shape RW does not have (critic M5).
    **Result and owner ruling (2026-12-11).** The audit returned BLOCKED. Under the `make zizmor` command
    line (zizmor 1.31.1, default persona), neither `workflow_call` fixture with `permissions: write-all`
    reports `excessive-permissions` ("No findings ... (2 suppressed)"). With `--persona auditor` both do.
    `zizmor.yml` does not ignore the rule: the default persona's filtering hides it (the dispatcher
    reproduced both runs). **Owner ruling: widen PR-2.** PR-2 makes `excessive-permissions` an active
    check in `make zizmor` for RW's reusable workflows, triages and resolves every finding it then raises
    across the workflows, and keeps the two fixtures as a positive control that runs in `make ci`. Until
    that control is green, PR-2 is not pushed. PR-4 still waits for PR-2.
  - **R1b + I1b (PR-4): everything that needs no login step.** Parser, the `contract` key, guard and
    recovery rules, nested trace, digest, `contracts.json`, and the placement rules that need no login
    (`mode: one` for `when_state` and `report` entries, the verdict step, `workflow:` equals the file, the
    zero-entry rule, `contracts_path`). R1b's files gain a SKELETON `scripts/contract_block.py` (empty
    `PROBE_TYPES`, `RECOVERY_WORKFLOWS` and `GUARD_GRANDFATHERED`, functions that return nothing), so every
    test fails on its assertion and none on an import (Phase B rule).
  - **R1c + I1c (after V1): the two placement rules that need a login step**, "a `mode: requires` step
    after its login step" and "a `mode: inputs` step before the login", with their R1 cases. Logins come
    from `command_calls.reach()` (X8); the generator holds no matcher for the auth action.
- **C6. Seams between R1b and I1b** (two units must agree, so they are fixed here).
  - Tables: `scripts/contract_block.py` holds `PROBE_TYPES`, `RECOVERY_WORKFLOWS` and `GUARD_GRANDFATHERED
    = ("cleanup-gar-images", "retire-gar-packages")` as module-level data. Every rule is a pure function
    that takes the tables as keyword arguments whose defaults are those constants; R1 calls the functions
    with its own tables. This is the harness's present pattern (`tests/run_gen_catalog_tests.py:5-6`,
    `:19-22`: pure functions fed synthetic input, the real generator run only on a copy of the tree). No
    CLI flag and no file under `--root` may replace a table: that would be a production bypass, like
    `contracts_path`.
  - A `PROBE_TYPES` row holds `type`, `resource`, `probe_url` (a template over `{resource}`), `status`
    (`trial`, `measured`, `no-probe`) and `evidence`. The row's `resource` is the path the permission is
    ASKED ON for that type, with every variable segment written `*`. That is the resource itself, or the
    parent that holds its access policy: the service for a Cloud Run revision, the project for an alert
    policy. So two rows may share one path (`project` and `alert-policy` are both `projects/*`), and a
    type cannot be worked out from a path. (Revision 6 did work it out from the path. Critic M2: an
    alert-policy guard then typed as the project row and could never meet the guard rule, so its workflow
    stayed on `pending-measurement` for good.)
    **Every `requires` entry with `check: runtime` therefore names its row, `type: <a PROBE_TYPES type>`,
    as an effect does.** A `declared` entry may carry one. The path is a CHECK against the named row, not
    the source of the type. Split both paths on `/`; the segment counts must be equal; a literal row
    segment (`projects`, `secrets`) needs the identical literal in the entry; a row `*` accepts any
    non-empty entry segment, be it a literal (`BUNDLE`), a whole `{x}` or a part (`{x}-key`). A mismatch,
    or a `type` that is no row, fails the build and names the entry. Example: `type: secret` with
    `resource: projects/{gcp_project}/secrets/BUNDLE` passes against the row `projects/*/secrets/*`;
    with `resource: projects/{gcp_project}` it fails.
    The guard rule's (a) in §1 now reads: a `guards_destructive: true` entry with `identity: I` and
    `type: T`, T `measured`. `contracts.json` carries the entry's `type` (null when a `declared` entry
    has none). In the §1 example `bundle-read` gains `type: secret`, and `unlock-repo` and `enforce-lock`
    gain `type: gar-repository`.
    This settles matching only. Whether asking on a parent is good evidence for a type stays with that
    row's `status` and `evidence` (§5), and §1's sentence "A project probe serves only project-wide
    needs" still decides `runtime` or `declared`. (Engineering; an INFERRED design, as revision 6's rule
    was.)
  - Sibling import: `gen_catalog.py` puts its own folder on `sys.path` before `import contract_block`,
    because the tests load it by file path (`tests/run_gen_catalog_tests.py:19-22`); the same idiom is in
    `tests/run_env_up_tests.py:25`.
  - The checker seam: `gen_catalog.py` tries `import check_contract_drift`; absent means `None`, and only
    absent: the guard catches `ModuleNotFoundError` whose `name` is `check_contract_drift`. Any other
    import failure (a missing `command_calls` under it, a name that was renamed) is raised and fails the
    generator, so a broken checker is never read as "no checker" (critic L1). The rule
    is a pure function `contract_checks(contracts, checker)`, and R1 passes test doubles. The checker's
    interface, which R3 and I3 then build to: `DRIFT_RULES` (an integer, raised whenever a drift rule or the
    meaning of a permission row changes), `verify(contracts) -> str` (the sha256 digest; it raises on any
    finding; a skeleton returns `None`), and `waived_sites() -> dict` (workflow stem to its list of waived
    site strings). Outcomes: with no workflow adopted, `contract_checks` is `{"drift_rules": <DRIFT_RULES
    or null>, "passed_digest": null}`, checker or not, and that is not an error. With any non-null contract
    and no checker, a `None` digest or a raised finding, the generator exits 1, names the workflow and
    writes nothing.
  - Keys with no default: `on_missing` and `check` on every `requires` entry, `type` on every `requires`
    entry with `check: runtime`, and `halfway` on every destructive effect. A missing one fails the build (§2, "no reader may default it"; the fail-loud list
    of §1).
- **C7. `actions/preconditions/contracts.json`** (written by I1b, read by I2, hand-written in R2's
  fixtures). It is written as `catalog.json` is: `json.dumps(..., indent=2, sort_keys=True)` and a final
  newline (`scripts/gen_catalog.py:271`). Shape:
  ```json
  {"schema": 1,
   "probe_types": {"<type>": {"probe_url": "<template over {resource}>", "status": "trial|measured|no-probe"}},
   "workflows": {"<file stem>": {
     "recovery_path": false,
     "default_check": "<warn or strict; JSON null when the workflow declares neither (C7.2)>",
     "inputs": {"<input>": {"non_empty": true, "one_of": ["a", "b"], "pattern": "<ERE>"}},
     "requires": [{"id": "<id>", "kind": "gcp-iam", "identity": "<input>", "permission": "<name>",
                   "resource": "<template over {input}>", "type": "<probe type or null>",
                   "when": {"<input>": "<literal or list>"}, "when_state": false,
                   "check": "runtime|declared", "on_missing": "fail|degrade|report",
                   "guards_destructive": false}]}},
   "actions": {"<action name>": {"recovery_path": false, "inputs": {}, "requires": []}}}
  ```
  An input rule holds only the keys it uses. `when_state` is a boolean here; its words stay in
  `catalog.json`, as do `verdict_step`, `effects`, `evidence` and every note. A `schema` value the helper
  does not know is the helper's error.
  **How `when` is compared** (critic M3; R2's fixtures and I2's `check.sh` follow the same four rules).
  1. Type-strict JSON equality between the literal and the caller's value in `PC_INPUTS` (jq's `==`): the
     boolean `false` never equals the string `"false"`.
  2. A list means any one of its elements. Every key of the map must match (§1).
  3. An entry with no `when` has no `when` key in `contracts.json` (never `{}`, never null) and is always
     selected.
  4. Nothing is skipped by accident. If an input named in `when` is absent from `PC_INPUTS`, or its JSON
     type differs from the literal's, that is the helper's error (a non-zero exit that names the input
     and both types), never `skipped`.
  The generator fails the build when a `when` literal's JSON type is not the input's declared `type:`
  (`boolean`, `number`, `string`; `choice` is a string). A composite action's inputs have no type and
  arrive as strings, so every `when` literal in an action's contract is a string. Example: `when:
  {dry_run: false}` with the caller's `"dry_run": false` selects the entry; with `"dry_run": "false"` the
  step fails loudly, where a string comparison would have skipped the guard and let the destructive run
  go on. INFERRED, not measured: that `toJSON(inputs)` gives a JSON boolean for a `type: boolean` input of
  a called workflow. Rule 4 turns a wrong guess into a failed step on the first run, never a silent skip.
- **C7.1. Nested callee entries: `contracts.json` lists each workflow's OWN entries only** (2026-12-12,
  revision 10; an engineering decision, no owner ruling; it settles `TODO.md:"Settle how `contracts.json`
  carries nested callee entries"`, PR-4 review, critic Q9, on which C7 was silent).
  Words: a **caller** is a shared workflow with at least one job whose job-level `uses:` names another
  shared workflow, and that workflow is its **callee**. An **own entry** is a `requires` entry written in
  a workflow's own contract block. A **traced entry** is one the generator copied from a callee into the
  caller's list and marked with `via` (`scripts/contract_block.py:419-462`).
  **What was true at `ead5b64`** (VERIFIED 2026-12-12 by running `parse_contract` and `contracts_json` on
  the fixtures `nested-caller.yml` and `nested-callee.yml`): `contracts_json` writes every entry of the
  parsed list (`scripts/contract_block.py:561-562`), traced ones included, and `_runtime_entry` (`:546-555`)
  drops `via`. So the caller's list in `contracts.json` held the callee's `bundle-read` with the caller's
  input names (`identity: sa`, `{project}`) and nothing to tell it from an own entry, and a caller with two
  jobs calling one callee held `bundle-read` twice. The real file holds no entry yet (`workflows: {}`), and
  no tag contains `ead5b64`, so no release ever carried a list of this kind. No decision recorded the
  flattening: `DECISIONS.md` has no entry about it (searched for `flatten` and `nested`; the PR-4 entry
  speaks of the file's empty shape only).
  1. **The catalog does not change.** `catalog.json`'s `contract.requires` keeps the traced entries, each
     with `via` and the caller's input names (§2). That list answers a reader's question: "what must the
     identities I pass be able to do, for the whole call?" `complete`, the digest and `parse_contract` are
     untouched.
  2. **`contracts.json` holds own entries only.** `workflows.<stem>.requires` is the workflow's own
     entries, in the order of its block. `contracts_json` leaves out every entry that carries `via`. That
     mark is safe: `via` is not an allowed entry key (`scripts/contract_block.py:38-39`), so a hand-written
     one is an "unknown key" error (`:244-246`) and the generator writes nothing. A caller with no own
     entry has `requires: []`. The file gains no `via`, no `callees` and no `complete` key, and `schema`
     stays 1: the shape of C7 is unchanged, only which entries are listed. (C7.2 adds one key,
     `default_check`, and `schema` still stays 1: the helper is that key's first reader and lands in the
     same PR, and no tag ever carried the file without it.)
     **Trap, for whoever moves this code** (critic round on revision 10): filtering on `via` is safe only
     because of the generator's ORDER. `gen_catalog.build_all` runs `workflow_errors` on every adopted
     workflow and exits before `contracts_json` is called (`scripts/gen_catalog.py:289-297`).
     `parse_contract` on its own KEEPS a hand-written `via` (run by the critic; N5 pins the
     `workflow_errors` half). So a caller of `contracts_json` that skips `workflow_errors` would drop a
     hand-written own entry without a word. Outside the tests, the only caller of `contracts_json` is
     `build_all` (`scripts/gen_catalog.py:319`; the critic's repo-wide search).
  3. **Each need is checked once, by the workflow that declares it, in the job that logs in as that
     identity.** A callee's helper steps sit in the callee's own jobs and pass `workflow: <the callee's
     file stem>` and the callee's own `toJSON(inputs)`, so `{x}` and `when` are read with the callee's
     input names and nothing is mapped at run time. A caller's job that calls a callee is a `uses:` job; it
     has no steps and so can hold no helper step. A caller's helper steps sit in its other jobs and concern
     its own entries only. Caller and callee run the helper from the same tag (a nested call is pinned to
     the caller's own stamped version, `DECISIONS.md`, "2026-12-04 — env-up ... nested-uses chaining"), so
     both read the same `contracts.json`.
  4. **What `mode: requires` selects.** The rule is the same in a caller and in a callee, because the
     helper cannot tell which one it runs in and does not need to. Given `workflow: <stem>` and `identity: I`,
     the helper reads `workflows.<stem>.requires` and no other list, and selects every entry whose `identity` is
     exactly `I`, whose `when_state` is false and whose `on_missing` is not `report`. That set is `N` of
     the summary line. Inside it: an entry with `check: declared` is printed and not probed (`D`); an entry
     whose `when` is false is skipped (`S`); an entry on a `trial` type is probed and reported by the
     notice line only (`T`); every other entry is probed (`C`). `W` counts the entries of `<stem>` with the
     SAME identity `I` that have `when_state` true or `on_missing: report`; they are named in the log and
     left to their `mode: one` steps. An entry of another identity is counted nowhere in that step. If the
     selected set holds no entry with `check: runtime`, the step is the zero-entries error of §3: this is
     the condition the generator rejects (`scripts/contract_block.py:367-370`), so the generator and the
     helper cannot disagree about one step. (Engineering readings, INFERRED from §3's "after each login,
     per identity": `W` per identity, and the zero-entries rule stated on `runtime` entries. §3's
     "`examined` is at least 1" still holds.)
     - **In a caller** the selected entries are the caller's own. A callee's entry is never selected, also
       when the callee's identity is the very input `I` passed down through `with:`.
     - **In a callee** they are the callee's own, never those of a workflow it calls in turn.
     - **`mode: one`** looks its `id` up among `<stem>`'s own entries only. A callee's id is the unknown-id
       error, at generate time first (`:360-362`) and in the helper too.
     - **A caller with `requires: []`** holds no `mode: requires` and no `mode: one` step: the generator
       rejects one, and the helper stops on one. It has `mode: inputs` steps if its contract has input
       rules, and no helper step at all if it has none.
     - **A caller may still guard its OWN destructive step on a permission that a callee also needs**
       (critic round on revision 10, LOW-6). It writes an own entry for it, with an id of its own, and
       that entry is checked in the caller's job like any other own entry. Own-entries-only forbids
       nothing here; it only stops a callee's entry from arriving in the caller's list unasked. The
       drift check reports an entry that the caller's own code does not use as `STALE` unless it carries
       `source: manual` with a reason (§6), so such an entry carries both. **No unit owns that key yet**
       (critic round 2, LOW-C; revision 11 said "it comes with R3 and I3", which was wrong). `source`
       and the key that holds its reason are not allowed entry keys at `ead5b64`
       (`scripts/contract_block.py:38-39`), I3 owns only the drift checker and its permission table, and
       R3 owns tests. So this route fails today with "unknown key `source`". Filed as
       `TODO.md:"No unit adds `source: manual`"`: the brief of R3 and I3 names the unit that adds both
       keys to `ENTRY_KEYS` and gives it `scripts/contract_block.py`. Not PR-5's.
  5. **The dedupe rule: nothing is ever merged, and a repeated id is an error where ids must be unique.**
     - (a) `contracts.json`: ids are unique inside one workflow's list. The generator already fails on a
       repeated id in a block (`scripts/contract_block.py:237-243`), and by rule 2 no callee can add a
       second one. The helper checks it again: when `workflows.<stem>.requires` holds one id twice, the step
       fails before any probe and names the workflow and the id, in `mode: requires` and in `mode: one`, whichever id the step asked for. It never
       takes the first or the last, because `results.entries` is keyed by id and a silent overwrite would
       lose a result.
     - (b) `catalog.json`: traced entries are never merged and never dropped. Two callees, or one callee
       called from two jobs, can give two entries with one `id` and one `via` (VERIFIED: two jobs calling
       one callee give two identical entries; `via` names only the direct callee, `:459`, so entries from
       deeper levels share it too). So neither `id` nor `via` plus `id` is a key in the catalog's list. A
       reader matches a traced entry by its content (`identity`, `permission`, `resource`, `when`), as §8's
       rule does. The units that read the list (I3, I6) and `docs/workflow-contract.md` follow this.
  6. **Why own entries only.**
     - The callee checks its own needs anyway, in its own job. With the flattened list every need of a
       callee is asked twice and warned about twice, in two jobs.
     - A guard would fire in the wrong job. A callee's `guards_destructive` entry probed in the caller's
       job stops the caller, under `warn` too (§3), with "nothing was changed", for a destructive step
       that lives in another job: a stop nobody asked for.
     - A callee's `when_state` and `report` entries would be counted in the caller's `W`, "left to a
       `mode: one` step" that the caller does not have and that the generator never asks it to have.
     - The generator's placement rules read the workflow's own block (`scripts/contract_block.py:346`).
       With the flattened list, one step had two answers: "selects zero entries" at generate time, and the
       callee's entries at run time. Now the file holds exactly what the generator checked.
     - The traced list is partial by design: an entry whose identity, `{x}` or `when` key is not passed
       down as a plain `${{ inputs.x }}` is dropped and the caller is marked `complete: false`
       (`:436-457`). A caller-side probe would cover some of a callee's needs and silently miss others.
     - Two callees may use one id for two different permissions.
  7. **Rejected.**
     - *Keep `via` in `contracts.json` and filter by it in `check.sh`.* The filter would be needed in every
       place the helper reads the list (the `mode: requires` selection, the `mode: one` lookup, `W`, the
       zero-entries rule, the repeated-id check, the summary), and one missed place is a silent extra probe
       or a wrong count. Nothing at run time uses a traced entry, so the file would carry data whose only
       correct use is to be ignored. Repeated ids would stay in the file. And one filter in a pure Python
       function is easier to test than six in bash.
     - *Flatten, and drop repeats by id.* Two callees' entries with one id can differ; dropping one hides
       a need.
     - *A whole-chain check in the caller's first job* (ask about every callee's needs before the first
       callee writes). Not built and not ruled out: it would be a new mode reading a new section of the
       file, never a flattened `requires`, and whether it is wanted is the owner's call (PR5-Q1 in "PR-5:
       owner questions").
  8. **Tests and files.** Generator side: N1-N5 (Phase B amendment 6). Helper side: P1-P7 (Phase B
     amendment 7). The change is one filter in `contracts_json` (`scripts/contract_block.py`), made in
     PR-5 with its red tests first. `docs/workflow-contract.md`'s `contracts.json` section and its
     nested-trace paragraph gain rules 2, 3 and 5 b in plain words, before the tests. The new stop texts
     (unknown id, repeated id) go into the "Messages" table of `docs/preconditions.md` first (C8).
- **C7.2. `default_check`: the helper is told each workflow's own default** (2026-12-12, revision 12;
  critic round 2, MED-NEW; engineering, no owner ruling). The gap: §4 says "a caller that sets `warn` where
  the default is `strict` must give a reason; the helper fails on an empty one", and R2 has that case. But
  the helper gets only `PC_CHECK` and `PC_REASON`, and `PC_CHECK` is `${{ inputs.precondition_check }}`,
  already resolved: it cannot tell the workflow's default from the caller's choice, and nothing in
  `contracts.json` told it. A helper built on that would either stop every plain call of a `warn`-default
  workflow or could not apply §4's rule at all.
  1. **The generator writes the default.** Every workflow entry of `contracts.json` gains
     `"default_check"`: the `default:` of the workflow's `precondition_check` input, the value the
     generator already reads for its own rules (`scripts/contract_block.py:204`). It is `"warn"` or
     `"strict"`, and JSON `null` when the workflow declares no such input or its default is any other
     value. `parse_contract` puts the key in its result (so the catalog's `contract` value shows
     `default_check` too, one source for both files), and `contracts_json` copies it. No workflow is
     adopted, so neither generated file changes today. The `actions` section is empty until the first
     action is adopted (a block in a composite action is refused, `scripts/gen_catalog.py:295-297`); what
     an action entry carries for this key is settled then.
  2. **The helper's rule.** The effective setting is `PC_CHECK` when it is not empty, else the workflow's
     `default_check`. A `PC_CHECK` that is not empty, `warn` or `strict` is the helper's error. A workflow
     entry whose `default_check` is absent or `null` is the helper's error, and the text names the
     workflow. The step stops, before any probe, when the effective setting is `warn`, `default_check`
     is `strict` and `PC_REASON` is empty. With `default_check: warn`, `warn` needs no reason. Everything
     §3 says about `warn` and `strict` reads the effective setting; a recovery workflow is unchanged (§4).
     Each new text goes into the "Messages" table first (C8).
  3. **Why a `null` and not a generator error.** A rule "every adopted workflow declares the override
     input with a default of `warn` or `strict`" belongs at generate time, but it would be a new rule in
     `_block_errors` and would turn R1b's fixtures red (`nested-caller.yml`, for one, declares no such
     input). It
     is filed as `TODO.md:"Generator rule: every adopted workflow declares `precondition_check`"`, to
     land before group 0 with the unit that implements PR5-Q2. Until then the helper's error is the
     stop, on the first run.
  4. **This holds under every answer to PR5-Q2.** An empty `PC_CHECK` means "use the workflow's own
     default". Under today's §4 and under options (a) and (b) the input always has a `default:`, so an
     empty value arrives only when a caller passes `''`, and "use the default" is the plain reading.
     Under (c) it is exactly the intended meaning. Under (c) the generator's SOURCE for the key moves
     from the input's `default:` to a contract key; the helper does not change.
  5. **Tests.** N6 and P8-P12 (Phase B amendment 8).
- **C8. R2 and I2 (PR-5).**
  - **Revisions 10 and 12 add to PR-5's files** (C7.1, C7.2): `scripts/contract_block.py` (`contracts_json`,
    and the one new key in `parse_contract`'s result; nothing else),
    `tests/run_gen_catalog_tests.py` (cases N1-N6 only), `docs/workflow-contract.md` (the `contracts.json`
    section, the nested-trace paragraph, and the helper action's status row), `TODO.md` and `DECISIONS.md`.
    The full list, the order and the gates are in "PR-5 build brief".
  - Files gain: `docs/preconditions.md` and the `README.md` row (written first, with a "Messages" table);
    `catalog.json` and `contracts.json` (regenerated); and ONE `Makefile` line, `$(PY)
    tests/run_preconditions_tests.py`, under the existing target `step-bodies` (`Makefile:179-193`, which
    already runs 14 files of this kind; revision 12 corrected "`:179-182`, three files"). No new target, so `ci.yml`, the parity map and
    `run_ci_make_tests.py` need no change, and the tests run in CI from the day they are green. I4 leaves
    the line where it is.
  - Input-rule keys: `non_empty: true`; `one_of: [...]`; `pattern: "<ERE>"`, matched against the whole value
    with bash `[[ $v =~ ^(...)$ ]]`. Three keys and no more. **Revision 6's fourth key, `enforced_by`, is
    withdrawn** (critic M1). It let a step NAME switch the helper to notice-only for a rule, under
    `strict` too, with nothing proving that the step enforces anything; and "the helper never stops" was
    a change to §3's last table row that no ruling asked for. No marker is needed, because the helper
    treats every input rule one way:
    - `non_empty` on an identity or credential input: a stop under `warn` and under `strict` (§3's row,
      unchanged);
    - every other rule: violated = a warning under `warn`, and the run continues; a stop under `strict`.
    §3's last row ("input rule the workflow already enforced before adoption | violated | stop, unchanged
    message (pin) | stop") then holds with nothing added. Under `warn`, after the helper's warning, the
    workflow's own step still runs, untouched, and stops the run with the message it has today. Under
    `strict` the helper stops first, before the login. So no rule is advisory under `strict`, and nothing
    a contract author writes can turn a stop into a notice.
    Worked example: cleanup-gar-images called with `immutable_tags_policy: bogus`. Under `warn` the
    `mode: inputs` step prints its warning and records `violated`; the job goes on to step `policy`
    (`cleanup-gar-images.yml:710-719`, VERIFIED: no `if:`, and it comes before the unlock and delete
    steps at `:831` and `:840`), which exits 1 with "immutable_tags_policy must be enforce, preserve or
    unlock (got 'bogus')", as it does today. Under `strict` the `mode: inputs` step stops with its own
    text from the "Messages" table.
    What holds the "unchanged message (pin)" half is a step-body test, not the helper. A unit that
    writes an input rule for a check the workflow already makes names, in its return, the test that runs
    that step's real body with a violating value and asserts the exit code and the text. For group 0
    that is a `run_policy_step` case in `tests/run_step_tests.py` (the function exists, VERIFIED; whether
    a bad-value case exists was not checked here, so R0 adds one if it is absent). R2 asserts the
    helper's side: under `warn` a violated rule exits 0 with one warning and `violated` in `results`;
    under `strict` it exits non-zero. The §1 example stays as approved: `immutable_tags_policy: {one_of:
    [...]}` and no further key.
    Reading taken of §3's row, stated so it can be challenged: the row gives the RUN's outcome, and under
    `warn` the stop is the workflow's own, which keeps its message unchanged with no second copy of the
    text to keep in step. The critic read the row as the HELPER stopping under `warn` too. That would be
    an earlier stop (before the login) that needs the message copied into the contract; it is a new
    behaviour, and so a new ask to the owner, not a fix.
  - Strict re-ask: 3 re-asks, 20 seconds apart, under `strict`, for a `missing` answer only: at most 4 probe
    calls and 60 seconds before a stop. Two constants at the top of `check.sh`, no input. Tests put a stub
    `sleep` first on `PATH` that records its arguments (the step tests' pattern, stubbed commands and a fake
    clock, `Makefile:178`) and assert 4 probe calls and three `sleep 20`. The numbers are an engineering
    default (INFERRED: U3, how long a new grant takes to show up, is not measured); measuring U3 may change
    them in a patch.
  - Messages. Fixed by this plan: the trial line, the two summary lines, the phrases "nothing was changed"
    and "the resource does not exist". Every other warning and stop text is written into the "Messages"
    table of `docs/preconditions.md` first; R2 asserts those texts verbatim and I2 prints them. A warning
    starts `::warning::`, a stop `::error::`, a notice `::notice::`.
  - The composite maps each `with:` value to an environment name for `check.sh`: `PC_WORKFLOW`,
    `PC_INPUTS`, `PC_MODE`, `PC_IDENTITY`, `PC_ID`, `PC_CHECK`, `PC_REASON`, `PC_CONTRACTS_PATH`. R2 runs
    `check.sh` with exactly these.
  - The shared probe: `actions/preconditions/lib.sh` holds `probe_permissions <token> <url>
    <permission...>`. It prints the permissions NOT granted, sets `TP_HTTP` (the status; empty when curl
    failed) and `TP_ERR`, and returns 0 on a 200 it could read, 1 on any other status or an unreadable 200
    (`bad-answer`), 2 when curl failed (`no-transport`). `testperms` in `actions/env-up/lib.sh` becomes a
    call of it with the project URL (`:52-62`), its output and its `TP_ERR` texts unchanged
    (`run_env_up_tests.py` pins them).
  - The fixture lint of §10 covers all three new fixture folders, `tests/fixtures/contract/`,
    `tests/fixtures/preconditions/` and `tests/fixtures/drift/`. It prints how many files it read and fails
    on zero.
    **The count is per folder** (critic round on revision 10, LOW-1). The lint holds a fixed list of the
    three folders. `tests/fixtures/contract/` and `tests/fixtures/preconditions/` must exist and hold at
    least one file each; a missing folder or zero files is a failure that names the folder.
    `tests/fixtures/drift/` does not exist until R3 (VERIFIED absent at `ead5b64`), so the list marks it
    `absent until R3`: while it is absent the lint prints `skipped tests/fixtures/drift (absent until R3)`
    and counts it as skipped, never as read; once the folder exists it is held to the same rule as the
    other two, and R3 takes the mark out. No other folder may be skipped.
- **C9. R5** is written in PR-5 and held until `I4` (C1), with the exceptions the marker itself forces: a
  held test that passes is a failure (`tests/held.py`). (1) The assertion that
  `tests/run_preconditions_tests.py` runs under a target of `make ci` lands UNHELD and red, and turns green
  in PR-5 with C8's `Makefile` line (C1, rule 1). (2) The parts of R5 that are green already (`make ci` and
  `ci.yml` run `catalog`) are asserted inside a held test that also has a red part, or as unheld pins.
  Detail: "PR-5 build brief", step 2 c. (Amended in revision 11; revision 6 read "all of it held".)
- **C10. Left open by the plan's own words, outside this gate's window:** where a `mode: inputs` step goes
  in a job with no login (Phase D, "Open, noted in rev 5"). It is settled, with its R1 case, before group 6.
  No unit in C2 depends on it.

## Build-readiness: owner questions

None in this plan: every choice the gate found here is decided by a ruling, the plan, existing code or an
engineering consideration. The secret-read plan has two owner questions (its "Build-readiness: owner
questions"). **BR-Q1** (how the secret check sees Google's `deploy-cloudrun` action) **is answered (a),
owner 2026-12-11**: a second `ACTION_ROWS` row, one `uses` trigger and one more `SECRET_READ_SCOPE` literal.
Applied here in revision 8: §6 "exactly the one host and the one action" now reads "one host and two
actions", §6's two tables name the second action, and X5 and X9 carry the entry. I3a's real-tree control
does not move: RW uses that action 0 times (VERIFIED again in rev 8 by grep of RW `.github/` and `actions/`).
**BR-Q2** (infra-provisioning's blind-login list) does not touch this plan.

## Build-readiness (zero-decision gate) disposition

Gate report: `devops/.scratch/gate-contract.md`, read in full. 43 rows: 38 settled, 4 already decided by earlier
text, 1 left open on purpose (outside the gate's window), 0 owner questions.

| Item | SETTLED (where, source) | OWNER-Q |
|---|---|---|
| Cross-cutting: red tests held past one PR | C1. Fleet skip-with-reason convention; `.githooks/pre-push:41`; no RW convention exists | |
| D1 #1 docs-coverage allowlist; `docs/preconditions.md` timing | C3. `scripts/check_docs_coverage.py:45-64` | |
| D1 #2 DECISIONS entry | C3. `DECISIONS.md:186`; decision-log rule | |
| D1 #3 `AGENTS.md` wording | C3, C5. Moves to PR-2 with the field | |
| D1 #4 text about things not yet released | C3. Status table | |
| D1 #5 content | already decided (§1-§10, Q1-Q7) | |
| R0 #1 held-red split | C1, C4 | |
| R0 #2 stub shape | C4. `tests/run_step_tests.py:521` | |
| R0 #3 non-JSON 200 | C4. §3 | |
| R1 files: skeleton `contract_block.py` | C5. Phase B rule | |
| R1 #1 seam for the tables | C6. `tests/run_gen_catalog_tests.py:5-6`, `:19-22` | |
| R1 #2 checker seam, absent checker | C6. §2 | |
| R1 #3 `waived_sites` | C6. `waived_sites()` on the checker, test double | |
| R1 #4 login-step identification | X8, C5. "Reuse / supersede / drop": no second reader | |
| R2 files: docs page, README row, catalog, Makefile line | C8. `Makefile:179-182` | |
| R2 #1 `contracts.json` schema | C7. `scripts/gen_catalog.py:271` | |
| R2 #2 strict re-ask count and delay | C8. Engineering default until U3 is measured | |
| R2 #3 "already enforced" marker, `pattern` key | C8, as changed in revision 7: no marker (the helper treats every rule one way; §3's last row holds through the workflow's own step, `cleanup-gar-images.yml:710-719`); `pattern` key kept | |
| R2 #4 which messages are fixed | C8. Docs first | |
| R2 #5 fixture lint scope | C8. §10 | |
| R2 #6 how `with:` reaches `check.sh` | C8 | |
| R5 held red | C9, C1 | |
| I0 files: `DECISIONS.md` | C4. Preamble | |
| I0 #1 capture form | already decided (I0 row) | |
| I0 #2 a 200 that is not JSON | C4. §3 | |
| I0 #3 extra line naming the status | C4. No new text; pins are byte for byte | |
| I0 #4 release type | already decided (asked at release) | |
| I1 files: `catalog.json` for the stand-alone fix | C2, C5 | |
| I1 #1 field shape | C5. `scripts/gen_catalog.py:203`; `AGENTS.md:104`, `:110` | |
| I1 #2 `contract: null` everywhere, regeneration | C2 | |
| I1 #3 login-step identification | X8, C5 | |
| I1 #4 keys with no default | C6. §2 | |
| I1 #5 names of the GAR list and the rules version | C6. `GUARD_GRANDFATHERED`, `DRIFT_RULES` | |
| I1 #6 what "confirm the zizmor audit" means | C5. Positive control; `Makefile:258-262`, `zizmor.yml` | |
| I2 files | C8 | |
| I2 #1 `contracts.json` schema | C7 | |
| I2 #2 retry count and delay | C8 | |
| I2 #3 input-rule marker, `pattern` | C8 | |
| I2 #4 shared probe location and signature | C8. `actions/env-up/lib.sh:52-62` | |
| I2 #5 bash or Python | already decided (`check.sh`) | |
| Dependency order | C2 | |
| Cross-plan interface (detector contract, `TRIGGERS` keys, import direction, `Call.line`, config, `reach()`) | X1-X10, identical in both plans | |
| Later window: `mode: inputs` in a job with no login | not settled: C10, the plan's own open point, before group 6 | |

## Build-readiness critic round disposition (2026-12-11, revision 7)

Critic report: `devops/.scratch/critic-build-readiness.md` (H 1, M 5, L 10), read in full. Block X1-X10 got
the same edits, word for word, in both plans and was compared again with `cmp`. No owner ruling is changed,
BR-Q1 and BR-Q2 are untouched, and this round adds no owner question.

| ID | Sev | Disposition | Where |
|---|---|---|---|
| H1 | HIGH | FIXED, mostly in the secret-read plan: its S0 gives steps 3-4 a base commit (`a0bc43f916e3`) and a place after rw-pin-marker W1. Here: every citation into the canonical checker and its test file is by name, and the false "re-read" sentence is corrected. This plan's PR-1 to PR-5 touch RW only and do not wait. | Block X (first paragraph, X1, X2, X4, X6); section preamble; C1; contradictions 11 and 14 |
| M1 | MED | FIXED by engineering; no owner question. `enforced_by` is WITHDRAWN. The helper treats every input rule one way (`non_empty` on an identity: stop; any other rule: warning under `warn`, stop under `strict`), so `strict` always stops and no contract text can make a rule notice-only. §3's last row is unchanged and holds through the workflow's own untouched step, held by a step-body test. Not taken: "prove the named step reads `inputs.<name>`", because a read is not a stop. The reading of §3's row this rests on is written out in C8 so the owner can overrule it. | C8; C7 schema; C3 |
| M2 | MED | FIXED. A `runtime` entry names its `type:`; the row's `resource` is the path the permission is asked on (a parent where the access policy lives there); the path is a check, with literal, whole-`{x}` and partial segments defined. | C6 |
| M3 | MED | FIXED. Four comparison rules; a type mismatch or an absent input is the helper's error, never `skipped`; the generator checks literal types; action inputs are strings. | C7 |
| M4 | MED | FIXED. `calls()` never raises on repo content. "Call site" is defined, the command word wins, and a two-kind host tie is one `unknown` unclassified Call. | X5 |
| M5 | MED | FIXED. Two fixtures, both `on: workflow_call`, top-level and job-level `write-all`; the result is recorded per fixture. | C5 |
| L1 | LOW | FIXED. Both import guards catch only `ModuleNotFoundError` for the one named module. | X2; C6 |
| L2 | LOW | FIXED. The path insert is guarded. | X2 |
| L3 | LOW | FIXED. One sentence: patch `command_calls.repo_slug`. | X1 |
| L4 | LOW | FIXED. Multi-line plain and quoted `run:` values have the folded-block limit. | X4 |
| L5 | LOW | FIXED for expiry (`OPEN_UNITS` in `tests/held.py`; a marker naming a closed unit fails). ACCEPTED limit, stated: red-for-the-right-reason is checked when the test is written, not after. | C1 |
| L6 | LOW | FIXED. The two moved doc changes get D3's critic pass and `doc-review` in their own PRs. | C3 |
| L7 | LOW | FIXED. The status table has a `permissions_source` row. | C3 |
| L8 | LOW | FIXED. Reworded: one new key, a changed value; consumer readers unverified; the entry says so. | C5; §2 |
| L9 | LOW | FIXED. The message no longer says the checker is never copied file by file. | X2 |
| L10 | LOW | FIXED as a build-start step: the dispatcher copies this plan into the RW worktree again before PR-1. The copy itself is not made in this round (it is a file in RW). | C2 |
| Note | - | NO CHANGE. The strict re-ask covers `strict` only, as §3 says; a guard that stops under `warn` gets no re-ask. The 60 seconds stay an INFERRED default until U3 is measured. | C8 |

## Change note: the secret-read plan's owner ruling BR-Q1 (a) (2026-12-11, revision 8)

The owner answered the secret-read plan's BR-Q1 with (a): Google's `deploy-cloudrun` action is a second `ACTION_ROWS` row (words `("run", "deploy")`), with one `uses` trigger and one more literal in `SECRET_READ_SCOPE`, so a job that uses it is a deploy for the secret-read check. This revision writes that into this plan and changes no ruling and no question of its own. **Cross-plan block:** X5 (five `TRIGGERS` entries, the two action rows, "one host and two actions") and X9 (`is_deploy` is also true for kind `action` with `words == ("run", "deploy")`; that clause does not reach `caches`, which never reads an `action` Call) got the same text in both plans, compared with `cmp` on the block between its two markers (rc 0, 178 lines each). **This plan:** status line; §6 table "Who owns which detector" (the `action` rows); §6 table "Which kinds feed which check" (the `secret-reads` row names both actions); §6 "Confirmed here" (a third built row, and "exactly the one host and the one action" is now "one host and two actions"); "Build-readiness: owner questions" (BR-Q1 answered). **No count moves:** RW uses the action 0 times (VERIFIED for this revision: `/usr/bin/grep -rn deploy-cloudrun` over RW `.github/` and `actions/`, 0 lines; control: 55 files in the same two folders hold `uses:`), so I3a's real-tree control still expects the secret-read plan's unchanged summary line, and `gcloud_permissions.py` needs no row for the action. Not edited, because they are history: the round-3 and round-4 disposition tables and the revision 7 disposition's sentence "BR-Q1 and BR-Q2 are untouched", which was true of that round.

## Change note: owner rulings from the PR-3 doc-review (2026-12-11, revision 9)

- **Q3 applies now, to every reusable workflow (owner, 2026-12-11).** A release in which any workflow
  starts needing a permission it did not need before is a major release from today on. It does not
  wait for contract blocks: the new permission is visible in the workflow's diff now. The README's
  Versioning section states this without a start condition. The dispatcher's earlier instruction to
  the docs author ("from the release that ships the contract block") was a narrowing the owner did not
  make, and it is withdrawn.
- **The PR-time checker rule's status row names the RW copy (owner, 2026-12-11).** When the rule
  ships, its row on `docs/workflow-contract.md` reads "in `scripts/workflow_preflight.py` from RW
  vX.Y.Z", following the three states of C3. The page adds one line: a consumer gets the rule by
  copying the checker from that path at that tag.
- **A new input rule that is also a precondition (dispatcher reading of Q3 + Q5, doc-review #7).**
  Q3's reason is that "the caller's run breaks at the point of use". So "a newly needed precondition"
  means one the workflow now FAILS without. A new input rule shipped under `warn` only warns, so it
  is minor. The same rule under `strict`, or switched to `strict`, is major. §9 says this once, so
  that a release author gets one answer.
- Also corrected here: 5 workflows (not 4) declare `service_account` as `required: false` (§1, line ~404).

## Change note: `contracts.json` lists own entries only; PR-5 build brief (2026-12-12, revision 10)

- **C7.1 added** (under C7): `contracts.json` lists each workflow's own `requires` entries only; the catalog
  keeps the traced list with `via`; nothing is merged; a repeated id in one workflow's list is the helper's
  error. §2's last paragraph gains one sentence that says so. No ruling and no owner question of revisions
  1 to 9 changes.
- **Tests added** to Phase B's binding amendments: N1-N5 (item 6, generator side) and P1-P7 (item 7, helper
  side).
- **C8** gains the files C7.1 adds to PR-5.
- **Two sections appended:** "PR-5 build brief" and "PR-5: owner questions".
- **Found while checking PR-5's preconditions, each VERIFIED at `ead5b64`:**
  - R5 is not written yet: `tests/run_ci_make_tests.py` has no test that names `preconditions` and no
    `held("I4")` use (the same search finds the file's `held` self-check at `:183`, so it did look). C9
    already says R5 is written in PR-5; the brief below treats it as work to do.
  - C1 ("all of R5 held until I4") and C9 ("the new test files are in `make ci`" is met by C8's line) cannot
    both hold for one test: a held test that passes is a failure (`tests/held.py`, its second rule). The
    brief resolves it the only way the marker allows (step 2 c).
  - `Makefile`'s `step-bodies` target runs 14 test files (`:179-193`), not the three C8 counted (revision
    10 wrote "five"; corrected in revision 11). C8's instruction stands: one more line under that target.
  - `docs/workflow-contract.md:20-28`: all nine status rows still read `planned`, although PR-1, PR-2 and
    PR-4 are on `main`. C3 says the unit that ships a part flips its row. Filed in `TODO.md`; PR-5 flips
    only its own row.
  - The repo has no `CHANGELOG.md` (VERIFIED: no such file at the root), so PR-5 has none to update.

## PR-5 build brief

One builder, one chain of units (C2), in the worktree the dispatcher names, on a branch cut from `main` at
or after `ead5b64`. Units: R2 (red), the C7.1 generator cases and N6 (red), R5 (written, held), then the C7.1
filter, the C7.2 `default_check` key and I2 (green). Controlling text, in this order when two disagree: this brief, then C7.2, C7.1, C7, C8, C9, C1, Phase B
amendments 4, 6, 7 and 8, then §3 and §2. A point none of them settles is returned as BLOCKED, not chosen.

### Preconditions of PR-5

| # | Precondition (source) | State on 2026-12-12 |
|---|---|---|
| 1 | PR-4 (R1b + I1b) merged (C2) | MET. `ead5b64`, "contract PR-4 ... (#248)", VERIFIED in `git log`. |
| 2 | PR-1 merged: `tests/held.py` exists and `OPEN_UNITS` holds `I4` (C1) | MET. VERIFIED: `OPEN_UNITS = ("group-0", "I4")`. |
| 3 | PR-2 and PR-3 merged (C2: PR-4 waited for both) | MET. `060fb26` (#247), `ef2b773` (#246), VERIFIED in `git log`. |
| 4 | Owner rulings Q1-Q7 and the build go | MET by the `DECISIONS.md` index line "2026-12-11 — Workflow contract: each workflow is a function (owner rulings Q1-Q7, build go)". The entry itself was not re-read here. |
| 5 | How `contracts.json` carries a callee's entries is settled before I2 reads it (`TODO.md`) | MET by C7.1 in this revision. |
| 6 | **Every plan is validated by a critic before it is built** (workspace rule of 2026-12-11) | **OPEN until the critic says SHIP.** Round 1 on revision 10 (2026-12-12): REVISE, text only, with C7.1's design verified. Its findings are applied in revision 11. Round 2 on revision 11: REVISE, text only, one new MED (the helper was never told the workflow's default); applied in revision 12 as C7.2 (dispositions at the end). The builder starts once the critic has confirmed revision 12. |
| 7 | `make ci` green on the branch before the first edit | NOT CHECKED here. It is the builder's step 0; a red baseline is returned as BLOCKED with the failing target. |
| 8 | `docs/preconditions.md` and `action.yml` land together (C3; `scripts/check_docs_coverage.py:45-50`, `:62-64`) | Met by the order below (docs in step 1, the skeleton in step 2). |
| 9 | No workflow gets a contract block before I3, V1 and I4 (sequencing rule) | Holds: PR-5 edits no file under `.github/workflows/`. |
| 10 | The `command_calls.py` module | Not needed: R2, I2 and R5 do not wait for it (build-readiness preamble). |
| 11 | U3 (how long a new grant takes to show) and the JSON type of a boolean input in `toJSON(inputs)` | Unmeasured, and not blockers: C8 fixes the retry numbers as defaults, and C7's rule 4 turns a wrong guess into a failed step. |
| 12 | `TODO.md:"Three contract-block gaps left by PR-4 review 3"` | Open, and not a blocker: they bind "before the first adopter", and PR-5 adopts nothing. Not in PR-5's scope. |

### Files owned

New: `tests/run_preconditions_tests.py`; `tests/fixtures/preconditions/` (with `contracts.json` and
`contracts-duplicate-id.json`); `actions/preconditions/action.yml`, `check.sh`, `lib.sh`;
`docs/preconditions.md`.
Edited: `actions/env-up/lib.sh` (`testperms` only, C8); `scripts/contract_block.py` (`contracts_json`, and
the one key `default_check` in `parse_contract`'s result, C7.2; nothing else);
`tests/run_gen_catalog_tests.py` (N1-N6, and an older whole-dict comparison if the new key breaks it); `tests/run_ci_make_tests.py` (R5 only); `Makefile`
(one line under `step-bodies`); `README.md` (the action's row, linking `docs/preconditions.md`);
`docs/workflow-contract.md` (the `contracts.json` section, the nested-trace paragraph, the helper action's
status row); `catalog.json` and `actions/preconditions/contracts.json` (regenerated, never hand-edited);
`DECISIONS.md`; `TODO.md`.
Not touched, and a need to touch one is a finding to return: anything under `.github/workflows/` (`ci.yml`
and `release.yml` are I4's), `.workflow-preflight.json`, `tests/held.py` (`I4` stays open),
`tests/run_env_up_tests.py` (its pins must stay green as they are), `scripts/gen_catalog.py`, and every
other part of `scripts/contract_block.py`.

### Order

0. **Baseline.** `make ci`, full output to `.scratch/`, exit code read without a pipe. Red = BLOCKED.
1. **Docs first.** `docs/preconditions.md` with its "Messages" table (C8), holding every warning and stop
   text the helper prints, the unknown-id and repeated-id texts of C7.1 and the three texts of C7.2
   included, and C7.2's rule 2 in plain words; the `README.md` row; `docs/workflow-contract.md`: C7.1's
   rules 2, 3 and 5 b in plain words, and the `default_check` key in the `contracts.json` section and in
   the catalog's `contract` value. No consumer is named, and every
   id is a placeholder (§10).
2. **Red, confirmed failing, before any implementation.**
   - a. The skeleton `actions/preconditions/action.yml`, `check.sh` and `lib.sh` (they exist and do
     nothing), the fixtures, and `tests/run_preconditions_tests.py` with every R2 case of the Phase B table
     and P1-P12.
   - b. N1-N6 in `tests/run_gen_catalog_tests.py`.
   - c. R5 in `tests/run_ci_make_tests.py`. What is true today decides each test's marker, because a held
     test that passes fails the run (`tests/held.py`; C9 as amended).
     - Green today, VERIFIED at `ead5b64`: `catalog` is a target of `make ci` (`Makefile:19-23`), and
       `ci.yml` runs `make catalog` (`.github/workflows/ci.yml:141`). Red today: `contract-drift` (no such
       target, and no hit for it in `ci.yml` or `release.yml`), `release.yml` running either target, and
       the `preconditions-selftest` job.
     - **Every test marked `held("I4")` holds at least one part that is red today** (`contract-drift`,
       `release.yml`, or the `preconditions-selftest` job). A part that is green today is either asserted
       inside such a test or written as its own test with no marker, a pin.
     - "The new test files are in `make ci`" is two tests. That `tests/run_preconditions_tests.py` runs
       under a target of `make ci` has NO marker: it is red now and turns green in this PR with the
       `Makefile` line (C1, rule 1). That `tests/run_contract_drift_tests.py` does is marked `held("I4")`:
       the file comes with R3. If the PR of R3 and I3 wires that file into `make ci` before I4, that PR
       takes this marker off, as the held rule already demands of whoever turns a held test green.
     - The return lists every R5 test with its marker and, for a held one, the part that is red.
   - d. Run each of the three test files alone and record, per file: how many cases are new, how many fail,
     and that each fails on its own assertion (an import error, a syntax error, exit 127 or a missing file
     is not red). N4 and N5 are pins and are reported apart; a red N5 is a finding. R5's held cases are
     listed by name.
3. **Green.**
   - a. The filter in `contracts_json` (C7.1, rule 2) and the `default_check` key (C7.2, rule 1): N1-N3
     and N6 green, N4 and N5 still green, and every older
     case of the file unchanged.
   - b. I2 per §3, C7, C7.1, C7.2 (rule 2 holds the effective-setting rule) and C8: `lib.sh` with `probe_permissions`, `check.sh`, `action.yml` with exactly
     the three outputs and the `contracts_path` input; then `testperms` in `actions/env-up/lib.sh` becomes
     a call of the shared function, its output and its `TP_ERR` texts unchanged.
   - c. The `Makefile` line. The un-held R5 test is green; the held ones are still red and listed.
4. **Last.** Regenerate with `python3 scripts/gen_catalog.py` (C2). Expected, and the builder reports the
   diff of each file: `catalog.json` gains the action's entry (INFERRED from the generator's action
   catalogue; not run here); `actions/preconditions/contracts.json` is unchanged, because no workflow is
   adopted. Flip the helper action's row in `docs/workflow-contract.md` to `on main, not yet released`
   (C3). Tick `TODO.md:"Settle how `contracts.json` carries nested callee entries"`. Write the
   `DECISIONS.md` entry (below). Then the gates.

### Gates: all green, each with its real exit code

`make ci` as a whole (it runs every target of `ALL_CHECKS`, `Makefile:19-26`, and prints how many ran).
Inside it, the targets this PR can break, named so a failure is read and not skimmed: `catalog` (the
generator tests and `--check`), `step-bodies` (one target: it gains the new file, and it is also the one
that runs `tests/run_env_up_tests.py`, `Makefile:191`, whose pins hold `testperms`' output),
`ci-gate-tests` (R5 and the held summary), `docs-coverage`, `doc-anchors`, `shellcheck`, `actionlint`,
`compile-actions`, `zizmor`, `pinned` and `names`. `shellcheck` reads every `*.sh` under `actions/` and
prints how many (`Makefile:114-118`); the builder reports that count before and after (two more:
`check.sh` and `lib.sh`). Every `run:` step of the composite declares `shell: bash`.

### Records

- **`DECISIONS.md`:** one dated entry, added with `decisions add` in the repo: the helper lands with no
  adopter; the shared probe and what `testperms` keeps; the `default_check` key and why the helper needs it
  (C7.2); a link to the entry "2026-12-12 — contracts.json
  lists each workflow's own entries only" (it restates none of it); a short RCA for the flattening
  (symptom: a caller's list held its callees' entries, unmarked; cause: `contracts_json` wrote the traced
  list; why it was not caught: R1b's `contracts.json` cases fed `contracts_json` a hand-built dict and
  never a traced contract, `tests/run_gen_catalog_tests.py:766-781`; fix; prevention: N1-N3); and the
  merge ruling below, with its source.
- **Merge ruling (owner, 2026-12-12).** The dispatcher may squash-merge PR-5 once the critic returns SHIP
  and every PR check is green, with no further owner ask. Source, as the dispatcher states it: the owner
  typed the ruling in the dispatcher's session on 2026-12-12. The ruling changes nothing the permission
  system asks for at merge time. **The builder never merges, commits, pushes or opens a PR (C2).**
- **`CHANGELOG.md`:** none exists, so none is written. The builder returns two or three sentences for the
  release note: a new action with no adopter; env-up's permission probe moved to a shared function, its
  output unchanged; no other change for any caller; `catalog.json` gains one action entry.
- **Docs review:** `docs/preconditions.md` gets D3's two steps, a critic pass and then `doc-review`, before
  the PR is pushed (C3). That is the dispatcher's step, after the builder returns.
- **This plan:** the checklist line "R1, R2, R5 red on their named assertions" is ticked by the dispatcher
  from the builder's red evidence.

### Rules for the builder

Never `git checkout`, `restore`, `stash`, `reset` or `clean`. Nothing under `/tmp`; scratch goes in the
worktree's `.scratch/`. No consumer name, service-account email, project id or number in any file (§10; the
fixture lint and `make names` check it). Test output goes to a file and the exit code is read without a
pipe. A file over about 250 lines is read by range.

### Return contract

The builder's standard shape (STATUS, SUMMARY, FILES, RULINGS, TRAPS, QUESTIONS, EVIDENCE), split as
below. Any finding outside the files owned goes to `TODO.md` and is named in the return, never fixed
inline.

**Where the detail goes** (critic round 2, LOW-E). SUMMARY stays within 15 lines: one line per test file
with its counts, the final `make ci` line with its exit code, the blockers if any. Everything else goes
to `.scratch/pr5/build-return.md` in the worktree, named under FILES: the list of every R5 test with its
marker and, for a held one, the part that is red (step 2 c); the pins and their state; the two
regeneration diffs; the `shellcheck` counts; the release-note sentences; the `DECISIONS.md` text.

## Critic round on revision 10 disposition (2026-12-12, revision 11)

Verdict: REVISE, text only. C7.1's design was verified by the critic (N1-N5 run against `ead5b64`: three
red, two green, as claimed) and is unchanged. Each fact the critic cited that this revision now relies on
was re-read here: `Makefile:19-23`, `:114-118`, `:179-193`; `.github/workflows/ci.yml:141`;
`scripts/gen_catalog.py:289-297`; `.github/workflows/env-up.yml:202`, `:279`;
`actions/env-up/doctor-gcp.sh:63`, `:117`; no `tests/fixtures/drift/`.

| # | Severity | Disposition | Where |
|---|---|---|---|
| MED-1 | MED | FIXED. Every held R5 test holds a part that is red today; parts green today (`make ci` and `ci.yml` run `catalog`) sit inside such a test or are unheld pins; the drift test file's half stays held. | Brief, step 2 c |
| MED-2 | MED | FIXED. C9 amended to exempt the `run_preconditions_tests.py`-in-`make ci` assertion; the brief ranks first in its own precedence list. | C9; brief preamble |
| MED-3 | MED | FIXED. PR5-Q2 gains option (c), empty input = the workflow's own default, with the plan text it changes; (c) is recommended; (a)'s failure on a plain call is written out. The question is now needed before group 0. | PR-5: owner questions |
| LOW-1 | LOW | FIXED. The fixture lint counts per folder; the absent drift folder is skipped with a named reason until R3. | C8 |
| LOW-2 | LOW | FIXED. `dup` gains a unique id `y`, and `mode: one` must fail for `y` too; `own-read` and `bundle-read` carry different permission strings. | Phase B amendment 7 (P1, P5) |
| LOW-3 | LOW | FIXED. P6's and P7's fixture workflows are named: `mixed-w`, `mixed-declared`. | Phase B amendment 7 |
| LOW-4 | LOW | FIXED. `step-bodies` runs 14 files; the gates list names it once. | Change note of revision 10; brief, Gates |
| LOW-5 | LOW | FIXED. §3 says `W` is of the step's identity; rule 4 calls the file stem `<stem>`. | §3; C7.1 rules 4 and 5 |
| LOW-6 | LOW | FIXED. A caller may guard its own destructive step with an own entry, which needs `source: manual` under the drift check. | C7.1 rule 4 |
| LOW-7 | LOW | FIXED. The release note says env-up's probe moved to a shared function, output unchanged. | Brief, Records |
| LOW-8 | LOW | NOT APPLIED: the dispatcher asked for LOW-1 to LOW-7. PR5-Q1 stays under "Decisions needed" in `TODO.md`, where it says it blocks nothing. | - |
| Trap | - | RECORDED. Filtering on `via` is safe only because `build_all` runs `workflow_errors` before `contracts_json`. | C7.1 rule 2 |
| Merge ruling | - | The "confirm its source" ask is dropped; the source is recorded as the dispatcher states it. | Brief, Records |

## Critic round 2 disposition (2026-12-12, revision 12)

Verdict: REVISE, text only. Every round-1 finding was found resolved. Re-read here before use:
`scripts/contract_block.py:204` (the generator reads the input's default), `:558-568` and `:465-508`
(neither carries it), `scripts/gen_catalog.py:295-297`.

| # | Severity | Disposition | Where |
|---|---|---|---|
| MED-NEW | MED | FIXED. `contracts.json` gains a per-workflow `default_check`, taken from the `precondition_check` input's `default:` (`null` when there is none); `parse_contract` carries it, so the catalog shows it too. The helper's effective setting is `PC_CHECK` when not empty, else `default_check`; it stops on effective `warn` + default `strict` + empty reason. One red generator case (N6) and five helper cases (P8-P12) with positive controls. PR-5's scope widens to one key in `parse_contract`'s result. | C7 shape; C7.2; C7.1 rule 2; C8; Phase B amendment 8; brief (files, steps 1, 2, 3 a) |
| Q2 timing | - | RECORDED. PR5-Q2 need not be answered before PR-5: the helper's rule is valid under every answer. It is still needed before group 0. | PR-5: owner questions, PR5-Q2; C7.2 rule 4 |
| LOW-A | LOW | FIXED. C1 and Phase B amendment 1 say "as C9 amends". | C1; Phase B amendment 1 |
| LOW-B | LOW | FIXED. C8 reads `Makefile:179-193`, 14 files. | C8 |
| LOW-C | LOW | FIXED by filing. No unit owns adding `source` and its reason key to `ENTRY_KEYS`; C7.1 now says so, and a `TODO.md` item asks the brief of R3 and I3 to name the unit. | C7.1 rule 4; `TODO.md` |
| LOW-D | LOW | FIXED. The `TODO.md` item on forwarding says "before group 0" and lists what option (c) changes. | `TODO.md` |
| LOW-E | LOW | FIXED. The builder's detail, the R5 marker list included, goes to `.scratch/pr5/build-return.md`; SUMMARY stays within 15 lines. | Brief, Return contract |
| Also filed | - | A generate-time rule that every adopted workflow declares `precondition_check` with a default of `warn` or `strict` (today a missing one is the helper's error at run time). | C7.2 rule 3; `TODO.md` |

## PR-5: owner questions

Neither blocks PR-5, which adopts no workflow. Both come from C7.1. PR5-Q1 is needed before the first
workflow that calls another adopted workflow gets a contract block (the env-up group in Phase D). PR5-Q2
is needed EARLIER, before the first workflow gets the two override inputs (group 0), because its option
(c) changes those inputs' default.

**PR5-Q1. Should a workflow that calls other workflows check ALL their permissions at the start?**
Example: a chain workflow calls seven others, one job each. The sixth lacks a permission. Under C7.1 each
workflow checks its own needs in its own job, so the first five run and make their changes, and only then
does the sixth warn or stop.
- (a) Keep it so. Each workflow checks itself. A chain workflow's own up-front checks are not touched
  (VERIFIED for the env-up chain: its `doctor-gcp` job, `.github/workflows/env-up.yml:202`, calls
  `testperms`, `actions/env-up/doctor-gcp.sh:63` and `:117`, and the first callee job waits for it,
  `env-up.yml:279`).
- (b) Add, later, a "whole chain" check in the chain's first job that asks about every callee's needs
  before anything is written. It needs every callee's identity, resource and condition to be passed down
  as plain inputs (entries that are not are dropped from the traced list today), a new section in
  `contracts.json` and a new helper mode.
- **Recommendation: (a) now.** Revisit (b) only if a rollout report shows a chain that stopped halfway for
  a missing permission. Blocks: nothing in PR-5; (b) would be a new unit after group 1.

**PR5-Q2. When a caller turns the check down to `warn` on a chain workflow, does that reach the workflows
the chain calls?**
Example: a consumer calls the chain with `precondition_check: warn` and a reason. The chain's own steps
warn. The workflow it calls has its own `precondition_check` input; if the chain does not pass the value
on, that workflow runs with its own default, which may be `strict`, and stops the run the consumer asked
to let through. The plan has no rule for it (searched for `forward` and for `precondition_check` being
passed on: no hit).
- (a) A chain always passes both inputs on, unchanged, to every adopted workflow it calls; the generator
  fails a chain that does not. **As the inputs are defined today this breaks a plain call** (critic round on
  revision 10, MED-3): the chain cannot tell a `warn` the consumer typed from its own default. Example: the
  chain's default is still `warn`, the workflow it calls has already moved to `strict`, and the consumer
  sets nothing. The chain passes on `warn` with an empty reason, and §4 makes the helper fail on `warn`
  with no reason where the default is `strict`: every plain call of the chain stops. The other way round,
  a chain on `strict` forces `strict` on a called workflow that is still on `warn`.
- (b) Nothing is passed on. Each called workflow keeps its own default, and an exception covers only the
  workflow the consumer called: the consumer's `warn` silently does not reach the rest of the chain.
- (c) Both inputs default to empty, and empty means "use this workflow's own default". The workflow's own
  default (`warn` or `strict`) moves out of the input's `default:` into its contract, and the helper reads
  it from `contracts.json`. A chain passes both inputs on exactly as it got them: empty stays empty, so
  each called workflow uses its own default; a value the consumer typed reaches every one of them, with
  its reason. This changes plan text: §4 (the inputs' default and where the workflow's default lives),
  §9's line "Adding the override inputs with default `warn`: minor. Changing a default to `strict`:
  major" (the major change becomes the contract's default, not an input's), §1's guard rule where it reads
  "this workflow's default", and the generator's source for `default_check` (C7.2: from the input's
  `default:` to a contract key). The helper does not change (C7.2, rule 4). It
  adds one generator rule (a chain passes both inputs on to every adopted workflow it calls) with its R1
  case.
- **Recommendation: (c).** One exception by the consumer covers the whole call, and a consumer who sets
  nothing gets every workflow's own default. (a) is sound only together with (c)'s change of default.
  Blocks: nothing in PR-5. **Ruling on timing (dispatcher, after critic round 2, 2026-12-12): this
  question need not be answered before PR-5.** The helper reads `default_check` and treats an empty
  `check` as "use the default" (C7.2), which is valid under every answer. What (c) still changes lies
  outside the helper and comes before group 0: the inputs' `default:` becomes `''`, the generator's source
  for `default_check` moves, §9's line changes, and the chain rule lands with its R1 case.
