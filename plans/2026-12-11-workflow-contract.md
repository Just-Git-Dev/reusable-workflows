# Plan: the RW workflow contract ("each workflow is a function")

Date: 2026-12-11. Repo: `Just-Git-Dev/reusable-workflows` (RW, public), HEAD `a9dbe61` for revisions
1 to 4; revision 5's checks were run at `8c86075` (not shallow).
Status: PLAN ONLY, **revision 5** (critic rounds 1 to 4 applied; disposition tables at the end).
Nothing built. Owner questions Q1-Q7 are ANSWERED (2026-12-11, a ruling under each question), and
the owner gave the build go on 2026-12-11. This is the public copy: consumers are named A-D, and paths
under `~/.claude/` or `.scratch/` point at the maintainer's private working files.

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
- **Open besides Q1-Q7:** the secret-read plan's owner confirms "ask 4"; a critic check of revision 5.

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
    `workflow_preflight.py:1852-1870` matches docker pushes and gcloud deploys with its own regexes for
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
14. **Line numbers:** `workflow_preflight.py:1042-1051` is the CANONICAL copy; RW's vendored copy is +1.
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
  error (critic round 4, M4). `non_empty` on a login input is never added automatically: 4 workflows
  declare `service_account` as `required: false` (VERIFIED rev 5: promote-image,
  manage-config-secrets, bootstrap-cf-service, rollback-service), so a unit writes that rule only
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
`inherits-caller`) with `source: job|workflow|caller`.

The generator also writes `actions/preconditions/contracts.json` (run-time subset per workflow and
action, with each workflow's `recovery_path`, plus `probe_types`), under the same `--check`, so the
helper reads a file in its own folder.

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
`report` entry) are named in the log and are not part of `N`. In `mode: inputs` the last line is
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
| `rest` (first row: Secret Manager `:access`), `action` (first row: `get-secretmanager-secrets`), client-library read | secret-read build | **I3a adds rows and edits these detectors in place, after that build**: all listed hosts, the variable-held URL, Python HTTP calls, an `ACTION_ROWS` row for `get-gke-credentials`. No second `register`. `docker/build-push-action` is NOT a row here: it is an `image-push` trigger (next row). |
| `image-push` (`docker push`, `buildx --push`, and the `docker/build-push-action` step), `k8s` (`kubectl`, `helm`), `gcp-cli` (`gsutil`, `bq`), `cloudflare-cli` (`wrangler`) | this plan, I3a | registers all four |
| The package-runner rule inside the shared resolver, and its outcome kind `pkg-runner` | this plan, I3a: an in-place edit after that build. No `register` (it is a resolver outcome, not a detector) | builds it; R3a tests it |
| `unknown` (command word not resolvable), `Call.target`, the trigger-to-kind map, `SECRET_READ_SCOPE` | secret-read build (ask 4) | none; R3a tests them from this side |

**Which kinds feed which check (critic F1).** One module, one trigger list, three readers. Each reader
counts and judges only its own kinds:

| Check | Counts and judges | Never sees |
|---|---|---|
| `secret-reads` (its `G`, `UNRESOLVED`, `DEPLOY_READ`, `BLIND_READ`) | `gcloud`, `client-library`, `unknown`; `rest` only when `target` is a host with a secret-read row (today `secretmanager.googleapis.com`); `action` only when `target` is an action with a secret-read row (today `get-secretmanager-secrets`). This set is the module constant `SECRET_READ_SCOPE`, owned by the secret-read build: written out as literals, never computed from `REST_ROWS` or `ACTION_ROWS`, so a row I3a adds cannot widen it (L3). | `k8s`, `image-push`, `gcp-cli`, `cloudflare-cli`, `pkg-runner`, `rest` and `action` on any other target, and every kind registered later |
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
2. **Its `TRIGGERS` holds only what has a row.** Confirmed: in that build `TRIGGERS` holds `gcloud`,
   the client-library pattern, and exactly the one host and the one action that have a row. I3a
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
port removed. That plan's owner still has to confirm ask 4. Until then (a)-(c) and (e)-(g) are this
plan's proposal, and I3a is BLOCKED on (a): the trigger list is not widened in a module whose other
reader counts every kind.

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
15. **Ask 4 is not confirmed by the secret-read plan's owner.** Then I3a stays blocked and the drift
    test covers gcloud and the two secret rows only. Nothing else in this plan waits on it.

## Checklist ("done" = ticked with evidence)

- [x] Critic round 1; dispositions appended. [x] Critic round 2; dispositions appended.
- [x] Critic round 3 on revision 3; dispositions appended. [x] Critic round 4 on revision 4;
      dispositions appended. [ ] Critic check of revision 5 (the round-4 fixes).
- [ ] Owner answered Q1-Q7; each answer in `docs/workflow-contract.md` as a full sentence.
- [ ] Owner confirmed the SKILL.md rule change (D2).
- [x] Secret-read plan accepted the interface (its rev 7); its two conditions accepted here (§6).
- [x] Asks 1-3 taken by its rev 8. [x] Ask 4 written into its rev 9, extended in its rev 10. [ ] Its owner confirms ask 4.
- [x] Its two labelled choices (row `words`, `TRIGGERS` scope) confirmed here (§6).
- [ ] D1, D3 done; doc-review clean.
- [ ] R0 red and pins green; I0 green with RCA (may release alone).
- [ ] I1's GITHUB_TOKEN fix green with RCA (may release alone).
- [ ] R1, R2, R5 red on their named assertions.
- [ ] Secret-read build merged; D2; R3a red; I3a green; V1 vendored; R7 pinned; I3c green.
- [ ] R3 red; I1, I2, I3 green; I4 wired incl. the release gate; `make ci` green with drift summary.
- [ ] `preconditions-selftest` green in CI; RW's `secret-reads` line identical before and after I3a.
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
