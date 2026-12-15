# Workflow contract: each workflow is a function

(RW below means this repository, reusable-workflows.) A reusable workflow behaves like a function. Its inputs are the arguments. What it needs from the
login you hand it (a Google Cloud permission on a named resource, a valid token, a non-empty input)
is its precondition. What it changes is its effect. Today most of that is free text in a header
comment, which no tool can read. The contract makes it a fixed shape that CI reads, that the catalog
publishes, and that a run can check before it changes anything.

This is separate from the input contract the repository already has (`inputs`, `secrets` and
`outputs`, unchanged). The new `contract` key in `catalog.json` holds needs and effects.

This page describes the design as it is decided. **Nothing here has shipped yet.** The table below
says, part by part, what is released. A part that says `planned` is not in any tag, and a caller
must not rely on it.

## Status

| Part | Status |
|---|---|
| The contract block in a workflow header, and the `contract` key in `catalog.json` | planned |
| The `permissions_source` key in `catalog.json` | planned |
| The helper action `actions/preconditions` | on main, not yet released |
| The override inputs `precondition_check` and `precondition_check_reason` | planned |
| The drift gate (`make contract-drift`) | planned |
| The release gate (`release.yml` runs the catalog and drift checks before it tags) | planned |
| The PR-time rule in the fleet checker | planned |
| zizmor's `excessive-permissions` audit switched on for reusable workflows | planned |
| Error answers from the permission probe in the two Artifact Registry workflows read as missing, never as granted | planned |

A row has one of three states: `planned`, `on main, not yet released`, or `released in vX.Y.Z`. The
pull request that ships a part changes its row to `on main, not yet released`, and the release commit
that cuts the tag replaces that with `released in vX.Y.Z`, so no row ever names a tag that does not
exist.

The row for the PR-time rule will read "in `scripts/workflow_preflight.py` from RW vX.Y.Z", using the
same three states. A consumer gets the rule by copying the checker from that path at that tag.

The `permissions_source` key has its own row because it can ship before or after the rest: until it
does, the catalog has no such key.

### Terms used on this page

- **Fleet checker**: the `workflow-preflight` checker (`make preflight` here), which a consumer runs in
  its own CI against its own workflow files. A rule "at PR time" means this checker.
- **Blind login**: a login that a consumer lists as never allowed to read secret values.
- **`calls`**: the checker's step that works out which release a `uses:` pin of a reusable workflow
  points at, so it can read that release's `catalog.json`.
- **CANNOT-VERIFY**: the checker could not tell. It is neither a pass nor a failure. Treat it as
  unknown, never as fine.

## 1. The contract block

Each workflow gets one fenced comment block in its leading comment run, below `name:`. It is real
YAML behind a `# `. It replaces the free-text `# Required IAM` comments (13 workflows have one
today). GitHub's workflow file format has no slot for extra keys (GitHub rejects unknown keys in a workflow file, and so does actionlint), which is
why the block is a comment that `scripts/gen_catalog.py` reads.

The shape below is an illustration. Names are confirmed against `catalog.json` when each workflow is
converted.

```
# --- contract: read by scripts/gen_catalog.py, checked in CI ---
# requires:
#   - id: bundle-read
#     kind: gcp-iam
#     type: secret                         # a row of PROBE_TYPES
#     identity: service_account            # the INPUT that carries the login
#     permission: secretmanager.versions.access
#     resource: projects/{gcp_project}/secrets/{bundle_secret}   # {x} = input x
#     check: runtime                       # runtime | declared
#     on_missing: fail                     # fail | degrade | report
#   - id: unlock-repo                      # locked repository: needed to delete tagged images
#     kind: gcp-iam
#     type: gar-repository
#     identity: service_account
#     permission: artifactregistry.repositories.update
#     resource: projects/{gcp_project}/locations/{gcp_region}/repositories/{gar_repo}
#     when: {dry_run: false}
#     when_state: the repository has immutable tags
#     check: runtime
#     on_missing: report                   # the helper decides nothing; step `perm` does
#     verdict_step: perm
#     guards_destructive: true
#   - id: enforce-lock                     # unlocked repository under policy enforce: nice to have
#     ...same kind, identity, type, permission, resource and check...
#     when: {dry_run: false}
#     when_state: the repository has no immutable tags and step `policy` resolved the policy to enforce
#     on_missing: report                   # step `perm` decides: full sweep
#     verdict_step: perm
# inputs:
#   service_account: {non_empty: true}
#   immutable_tags_policy: {one_of: [enforce, preserve, unlock]}
# effects:
#   - kind: deletes
#     type: gar-repository                 # what kind of resource is changed
#     identity: service_account            # whose credential performs it
#     target: "container images in {gar_repo}"
#     halfway: possible
#     when: {dry_run: false}
#   - {kind: data-egress, target: "workflow artifact holding a database dump"}
# github_token: explicit                   # or: inherits-caller, with reason:
# --- end contract ---
```

### Entries

- `kind` is one of `gcp-iam`, `gcp-api`, `gcp-resource`, `cloudflare-token`, `r2-keys`, `npm-token`,
  `github-app`, `github-token`, `k8s-rbac`, `custom`.
- `when` is a map from an input name to a literal or a list of literals. Every key must match. There
  is no expression language. An entry needed in two situations is written twice.
- `when_state` is plain words for a condition the run discovers. It is checked by a helper call under
  the workflow's own `if:`. A value the workflow works out from several inputs belongs here, never in
  `when`.
- `check: runtime` means the helper asks Google at run time. `check: declared` means the need is
  written down and printed, not probed, and needs a `why_not_runtime:` line. A `gcp-iam` entry is
  `runtime` only if its resource type has a probe on the resource itself. A probe on the whole
  project serves only project-wide needs.
- `on_missing: report` means the helper decides nothing for that entry. It sets the outputs and exits
  0 for every answer, a network failure included, and the workflow's own step named in
  `verdict_step:` decides. It is allowed only on a `measured` type and only with a `verdict_step`.
  It exists for workflows that already have designed outcomes.
- Every `requires` entry with `check: runtime` names its row with `type:`. The `resource` path is
  checked against that row: the segments must be equal in number, a literal in the row needs the same
  literal in the entry, and a `*` in the row accepts any non-empty segment (a literal, a whole `{x}`
  or a part such as `{x}-key`). A mismatch, or a `type` that is no row, fails the build and names the
  entry. The path is a check on the named row, not the source of the type, because two rows can share
  one path (the project and an alert policy are both asked on `projects/*`).
- Keys with no default: `on_missing` and `check` on every `requires` entry, `type` on every
  `requires` entry with `check: runtime`, and `halfway` on every destructive effect. A missing one
  fails the build.

### Input rules

The `inputs:` map holds three kinds of rule and no more: `non_empty: true`, `one_of: [...]`, and
`pattern: "<ERE>"` (matched against the whole value with bash `[[ $v =~ ^(...)$ ]]`).

How the helper treats a rule:

- `non_empty` on an identity or credential input: a stop under `warn` and under `strict`. Such a run
  cannot work today either. The rule is never added to a login input automatically: five workflows
  (`promote-image`, `manage-config-secrets`, `bootstrap-cf-service`, `rollback-service`, and
  `validate-alerts`, which needs it only with `gcp_project`) declare `service_account` as
  `required: false` (and `env-up` takes `domain_mapper_service_account` as optional), so the rule is
  written only where an empty value cannot work today.
- Every other rule: a violation is a warning under `warn` and the run continues. Under `strict` it is
  a stop.
- A rule the workflow already enforced before it was adopted keeps its own step and its own message.
  Under `warn` the helper prints its warning, then the workflow's own step stops the run with the
  text it has today. Under `strict` the helper stops first, before the login.

So no rule is advisory under `strict`, and nothing a contract author writes can turn a stop into a
notice.

### Resource types: trial or measured

Whether a probe is trusted is a property of the resource type, not of an entry. One table,
`PROBE_TYPES` in `scripts/contract_block.py`, holds each type, its URL template, its status and an
evidence note. Its statuses:

- `trial`: the probe runs and prints one notice line. It never warns and never stops a run.
- `measured`: the probe's answer is trusted, so a missing permission can warn or stop.
- `no-probe`: nothing can be asked about that type today (a Cloudflare token's own rights, objects in
  an R2 bucket, a Helm release). The row says why.

Two entries on one type can never disagree. The catalog shows the table as `probe_types`.

A type moves from `trial` to `measured` only with recorded evidence, all with identifying values
replaced (section 10): (1) a run where the trial line says `http=200` with the permission granted and
the real step then succeeded; (2) a run where it says `http=200` without the permission and the real
step then failed with permission denied; (3) before any entry on the type goes `strict`, one case of
a grant under an IAM condition, with its answer. Until (1) and (2) exist the type stays `trial`.
The Artifact Registry row is the one exception. It starts as `measured` because both GAR workflows
already act on that probe today, and its evidence note says so.

### Effects and the guard rule

`effects.kind` is one of `creates`, `updates`, `deletes`, `destroys`, `revokes`, `disables`,
`overwrites`, `shifts-traffic`, `repo-write`, `data-egress`. The destructive kinds are `deletes`,
`destroys`, `revokes`, `disables`, `overwrites` and `shifts-traffic`. Every destructive effect states
three things: `type:` (a `PROBE_TYPES` row), `identity:` (the input or secret name whose credential
performs it) and `halfway: possible|no`. `possible` means several separate calls, so a failure
partway leaves some done (a loop of deletes; add a new secret version and then disable the old ones;
a `helm upgrade` without `--atomic`). `no` means one call that either happens or does not, and needs
no guard.

Every `halfway: possible` effect of type T performed by identity I needs exactly one of:

- (a) a `guards_destructive: true` entry with `identity: I` and `type: T`, with T `measured`; or
- (b) an `unguarded_reason:` in one of three fixed forms. Free text is rejected.
  - `pending-measurement:T`. T must equal the effect's type. Accepted while T is `trial`, and while T
    is `measured` as long as this workflow's `precondition_check` default is still `warn`. It fails
    once T is `measured` and this workflow's default is `strict`. So a guard is switched on by the
    change that makes its own workflow `strict`, and measuring a type never forces a change on a
    workflow in another group.
  - `no-probe:T`. Accepted only while T's row says `no-probe`. If a probe is found later, the row
    becomes `trial` and every `no-probe:T` fails the build until it is rewritten to
    `pending-measurement:T`. That is a change of text only.
  - `recovery-path`. Accepted only in a workflow on the recovery list (below).

A `guards_destructive` entry on a `trial` or `no-probe` type is an error, because a stop-on-no-answer
check on an unproven probe could stop every run. So is one in a workflow whose default is `warn`,
except the two GAR workflows, whose guards exist today.

Where each workflow stands: `cleanup-gar-images` and `retire-gar-packages` ship guarded.
`rotate-signing-keypair` and `sync-bundle-key` (disable versions), `cleanup-secret-versions`
(destroy) and `cleanup-cloud-run-revisions` (delete) ship with `pending-measurement`. A workflow
whose conversion finds a `halfway: possible` effect on a type nothing can be asked about (a loop of R2
uploads, a Helm deploy) ships with `no-probe`. `rollback-service` ships with `recovery-path`.

### The recovery list

`RECOVERY_WORKFLOWS` starts with `rollback-service` alone. Adding a name is a maintainer decision. In
such a workflow no `guards_destructive` entry is allowed, every permission entry is advisory under
`warn` and under `strict` (a missing or unreadable answer is a warning and the run continues), and
its `halfway: possible` effects carry `unguarded_reason: recovery-path`. Input rules still apply
where the contract writes one. The catalog shows `recovery_path: true`.

This binds the helper only. The workflow's own refusals stay as they are: `rollback-service` still
exits 2 on an empty `bundle_secret` with `mode=to_revision`. A permission check does not make a
rollback safe: the Cloud Run rollback is one call, but the Helm rollback applies several resources
without `--atomic` and can stop halfway today. That is unchanged. A rollback with a truly missing
permission still fails at the real command, as it does now.

### What the generator rejects

The generator fails the build, loudly, on:

- a malformed block, an unknown key, a `{x}` naming no input, an `identity` that is not an input, or
  a second block;
- a comment line starting `# requires:`, `# effects:` or `# --- contract` outside a well-formed fence;
- a workflow that uses `actions/preconditions` with no block;
- a destructive effect with no `type`, a `type` that is no `PROBE_TYPES` row, or an `identity` that is
  neither an input nor a `secrets:` name; an `unguarded_reason` outside the three fixed forms;
- a `report` entry with no `verdict_step`, or with no `mode: one` step of its own;
- an expression that reads a helper-step output the action's `action.yml` does not declare;
- a helper step that passes `contracts_path` anywhere but the `preconditions-selftest` job of `ci.yml`
  (that input exists only so the repository's own CI can run the helper against a fixture);
- a `when` literal whose JSON type is not the input's declared `type:`.

**No block and no helper step means "not adopted", never "needs nothing".** A workflow that needs
nothing says so with `requires: []`.

### Placement is checked

The helper steps are placed by hand, so the generator checks the placement. An entry is one thing a
helper step evaluates: one `requires` entry in `mode: requires` and `mode: one`, or one input name
with all its rules in `mode: inputs`.

- For every identity with a `runtime` entry that has no `when_state` and is not a `report` entry,
  there must be a `mode: requires` step with that identity after its login step in the same job.
- Every `when_state` entry and every `report` entry has its own `mode: one` step naming its id.
- Only if the contract's `inputs:` map is not empty, there must be a `mode: inputs` step before the
  login in every job that has one. With an empty map such a step is an error.
- Every helper step's `workflow:` equals the file it sits in.
- No step may select zero entries, in any mode. A `mode: requires` step for an identity whose runtime
  entries are all `when_state` or `report` entries is an error.
- For a `report` entry checked by the `mode: one` step with id S, the step named in `verdict_step`
  must come after S in the same job and must hold `steps.S.outputs.result` as a whole token in its
  `if:`, `env:`, `with:` or `run:`. The character after `result` must not be a letter, a digit, `_`
  or `-`, so `steps.S.outputs.results` does not satisfy it. A verdict step that serves two entries
  (`perm` in `cleanup-gar-images`) must reference both steps. The generator can check that the verdict
  step exists and reads the right output. It cannot check its logic.

The two rules that need a login step ("a `mode: requires` step after its login step" and "a
`mode: inputs` step before the login") are built after the rest. Until they are, the guarantee that the build fails on a need with no check
step after its login (section 11) is only partly in force; the status row for the contract block
flips for the part that has shipped.

Where a `mode: inputs` step goes in a job that has no login is not settled yet. It is settled before
the credential-free workflows are converted.

## 2. What the catalog gains

For every workflow, `catalog.json` always has the key `contract`. It is `null` when the workflow is
not adopted. Otherwise it is `{requires, inputs, effects, github_token, complete, default_check}`
(plus `recovery_path` and the other keys the generator documents), and "needs nothing" is
`requires: []`. `default_check` is the `default:` of the workflow's `precondition_check` input, `warn`
or `strict`, and `null` when the workflow declares no such input or its default is any other value.

**A catalog from an older tag has no `contract` key. A reader must treat an absent key as `null`,
which means CANNOT-VERIFY, and must never default it to "needs nothing".**

`requires` is traced through nested `uses:`, the way `key_recipients` is: `env-up`'s list includes
its callees' needs, each with `via:` and the identity mapped back through the `with:` line. A nested
callee that is not adopted makes `complete: false`. Composite actions carry a block in `action.yml`.

The traced list is for readers of the catalog, and only there. A traced entry is one the generator
copied from a callee into its caller's list and marked with `via`; an own entry is one written in the
workflow's own block. Traced entries are never merged and never dropped: two callees, or one callee
called from two jobs, can give two entries with one `id` and one `via` (`via` names only the direct
callee), so a reader matches a traced entry by its content (`identity`, `permission`, `resource`,
`when`), never by `id` or by `via` plus `id`. `contracts.json` does not carry traced entries (see
below).

At the top level the catalog gains `probe_types` and `contract_checks: {drift_rules: <version>,
passed_digest: <sha256>}`. With no adopted workflow, `passed_digest` is `null` (and `drift_rules` may
be `null`), which is not an error; that is the state until the first workflows are converted. The digest proves the drift test ran and passed on exactly these
contracts. The generator calls the drift checker as a library, and writes the digest it returns. With
no checker, or any finding, it refuses to write a non-null `contract`. The check in CI re-runs the
drift test against the workflow code and the permission rows as they are now, so a code change under
an unchanged contract is still re-checked.

### `permissions_source`

Today `jobs.<job>.declared_permissions` reports `inherits-caller` for a job with no `permissions:`
block of its own, even when its workflow sets one at the top level (39 jobs are reported wrongly).
Callers use the field to decide what to grant, so this is a bug.

When the fix ships:

- `declared_permissions` keeps its name and holds the effective grant: the job's own block, else the
  workflow-level block, else the string `inherits-caller`.
- A new sibling key `permissions_source` holds `job`, `workflow` or `caller` and says where that grant
  comes from.

The key set only grows by one key. **The value of `declared_permissions` changes for every job with
no block of its own**: it becomes the workflow-level grant. Anything that reads that field should be
read again when this ships. Readers in consumer repositories have not been checked. Until the fix is
released the catalog has no `permissions_source` key.

### `contracts.json`

The generator also writes `actions/preconditions/contracts.json`, a run-time subset of the contracts,
so the helper reads a file in its own folder. It is written like `catalog.json` (sorted keys, two-space
indent, a final newline) and checked by the same `--check`.

```json
{"schema": 1,
 "probe_types": {"<type>": {"probe_url": "<template over {resource}>", "status": "trial|measured|no-probe"}},
 "workflows": {"<file stem>": {
   "recovery_path": false,
   "default_check": "<warn or strict; null when the workflow declares neither>",
   "inputs": {"<input>": {"non_empty": true, "one_of": ["a", "b"], "pattern": "<ERE>"}},
   "requires": [{"id": "<id>", "kind": "gcp-iam", "identity": "<input>", "permission": "<name>",
                 "resource": "<template over {input}>", "type": "<probe type or null>",
                 "when": {"<input>": "<literal or list>"}, "when_state": false,
                 "check": "runtime|declared", "on_missing": "fail|degrade|report",
                 "guards_destructive": false}]}},
 "actions": {"<action name>": {"recovery_path": false, "inputs": {}, "requires": []}}}
```

An input rule holds only the keys it uses. `when_state` is a boolean here; its words stay in
`catalog.json`, as do `verdict_step`, `effects`, `evidence` and every note. `type` is `null` for a
`declared` entry that has none. A `schema` value the helper does not know is the helper's error.

**`contracts.json` lists each workflow's own entries only.** `workflows.<stem>.requires` is the
workflow's own entries, in the order of its block. The generator leaves out every entry the catalog
marks with `via`. A caller with no own entry has `requires: []`. The file has no `via`, no `callees`
and no `complete` key, and `schema` stays 1.

**Each need is checked once, by the workflow that declares it, in the job that logs in as that
identity.** A callee's helper steps sit in the callee's own jobs and pass the callee's file stem and
the callee's own `toJSON(inputs)`, so `{x}` and `when` are read with the callee's input names and
nothing is mapped at run time. A caller's job that calls a callee is a `uses:` job with no steps, so
it holds no helper step. A caller's helper steps sit in its other jobs and concern its own entries
only. A caller may guard its own destructive step with an own entry of its own id. Within one
workflow's list the ids are unique; the helper fails a list that repeats one, and never takes the
first or the last.

**`default_check` and the effective setting.** The helper is told each workflow's own default. The
setting a step runs under is the `precondition_check` value the caller passed when it is not empty,
else `default_check`. A value other than empty, `warn` or `strict` is the helper's error, and so is a
workflow whose `default_check` is `null`. A caller that sets `warn` where `default_check` is `strict`
must give a reason; with a `warn` default, `warn` needs none.

### How `when` is compared

1. The comparison is type-strict JSON equality between the literal and the caller's value (jq's
   `==`). The boolean `false` never equals the string `"false"`.
2. A list means any one of its elements. Every key of the map must match.
3. An entry with no `when` has no `when` key in `contracts.json` (never `{}`, never null) and is always
   selected.
4. Nothing is skipped by accident. If an input named in `when` is absent from the caller's inputs, or
   its JSON type differs from the literal's, that is the helper's error: a non-zero exit that names
   the input and both types, never `skipped`.

A composite action's inputs have no type and arrive as strings, so every `when` literal in an
action's contract is a string. Example: `when: {dry_run: false}` with the caller's `"dry_run": false`
selects the entry. With `"dry_run": "false"` the step fails loudly, where a string comparison would
have skipped the guard and let the destructive run go on.

Not verified: that `toJSON(inputs)` gives a JSON boolean for a `type: boolean` input of a called
workflow. Rule 4 turns a wrong guess into a failed step on the first run, never a silent skip.

## 3. The run-time helper: `actions/preconditions`

A composite action, referenced at a stamped commit SHA with the workflow's version as a comment (`@<sha>  # vX.Y.Z`) (the pattern
`sync-bundle-key.yml` already uses). One shared probe function asks Google about the specific
resource (`testIamPermissions` on that resource) and trusts an answer only on HTTP 200. Each helper step passes what a composite action
cannot see: the workflow's file stem, its inputs as JSON, the mode, the identity, the entry id, and
the override values.

Modes:

- `inputs`: before any login. Evaluates the contract's input rules.
- `requires`: after a login, once per identity.
- `one`: a single entry named by `id`. This is how a `when_state` or `report` entry is checked, under
  the workflow's own `if:`.

### Outputs

Three fixed outputs, declared in `action.yml`. (GitHub documents that a composite action
returns only the outputs it declares, so no output name is built at run time; that has not been run
here.)

| Output | In `mode: one` | In `mode: requires` and `mode: inputs` |
|---|---|---|
| `result` | `granted`, `missing`, `bad-answer`, `no-transport`, or `skipped` when the entry's `when` is false | empty |
| `http` | the HTTP status; empty for `no-transport` and `skipped` | empty |
| `results` | one line of JSON, always set: `{"mode", "entries": {"<id>": {"result", "http", "status"}}, "examined", "missing", "cannot_verify"}`, with `status` one of `checked`, `trial`, `declared`, `skipped` | the same |

A workflow's own step reads one entry as `steps.<step id>.outputs.result` after a `mode: one` step,
or as `fromJSON(steps.<step id>.outputs.results).entries['bundle-read'].result` after a
`mode: requires` step. In `mode: inputs`, `entries` is keyed by input name, `result` is `ok` or
`violated`, and `examined` counts the inputs whose rules were evaluated. `examined` is at least 1 in
every mode, and 0 is the helper's error.

### Answers

- **granted**: HTTP 200 and the permission is in the returned list.
- **missing**: HTTP 200 without it.
- **bad-answer**: any other HTTP status, or a 200 that is not the expected JSON. The text of the body
  is never searched for the permission's name.
- **no-transport**: curl itself failed, so there is no HTTP status.

### What the helper does with each answer

| Entry | Answer | `warn` | `strict` |
|---|---|---|---|
| plain, `fail` | missing | warning, continue | stop before any write |
| plain | bad-answer or no-transport | CANNOT-VERIFY warning, continue | same (the real step fails on its own if the grant is absent) |
| guard, `fail` | missing or bad-answer | stop, "nothing was changed" | stop |
| guard, `degrade` | missing or bad-answer | degrade, mandatory warning | same |
| guard, `fail` or `degrade` | no-transport | stop (the step fails) | stop |
| non-guard `degrade` | missing, bad-answer | degrade with warning | same |
| non-guard `degrade` | no-transport | CANNOT-VERIFY warning; treated as missing | same |
| `report`, guard or not | any of the four | the helper decides nothing: it sets `result` and `http`, prints one notice line and exits 0. The entry's `verdict_step` decides, and must fail on `no-transport` and on any value it does not know | same |
| any permission entry in a recovery workflow | missing, bad-answer, no-transport | warning, continue | same as `warn`: the helper never stops |
| any entry on a `trial` type | any | one notice line; never a warning, never a stop | same |
| any | HTTP 404 on the resource | "the resource does not exist" (never "permission missing"), then as bad-answer | same |
| input rule `non_empty` on an identity or credential input | empty | stop | stop |
| input rule `one_of` or `pattern`, newly added to an existing workflow | violated | warning, continue | stop |
| input rule the workflow already enforced before adoption | violated | the workflow's own step stops, with its unchanged message | stop |

The two Artifact Registry workflows keep their behaviour in every case but one. Before the
probe fix (last row of the status table), an error answer that happened to contain the permission's
name was read as "granted"; after it, such an answer is treated like any other error answer. In both workflows the step `perm` stays the workflow's own
verdict step, with its own output names and messages. For `cleanup-gar-images`: `no-transport` stops
the step with nothing deleted, whether or not the repository is locked, as now. `missing` or
`bad-answer` reduces the run to its smaller job on a locked repository, and warns and sweeps on an
unlocked one under `enforce`. `retire-gar-packages` stops with its present error text on `missing`
and `bad-answer`, and exits non-zero on `no-transport`.

### Retry under `strict`

The re-ask applies under `strict` only. A guard that stops under `warn` gets no re-ask. Under
`strict`, a `missing` answer is asked again before a stop, because a grant made a few minutes
ago may not show yet: three re-asks, 20 seconds apart, so at most 4 probe calls and 60 seconds
before a stop. The two numbers are constants in the helper, not inputs. They are an engineering
default, not a measurement (how long a new grant takes to show up has not been measured), and
measuring it may change them in a patch release.

### What the helper prints

- A trial notice, with fixed text so that projects can report it:
  `precondition-trial: id=<id> type=<type> http=<status> asked=<n> granted=<permission names or ->`.
  It contains no resource name and no identity.
- A last line, always, in `mode: requires` and `mode: one`: `preconditions: examined N entries (C
  checked, T trial, D declared only, S skipped by when), W left to a mode: one step, M missing, V
  cannot-verify, mode=<warn|strict|recovery>`. The `W` entries (every `when_state` and every `report`
  entry) are named in the log and are not part of `N`.
- In `mode: inputs` the last line is `preconditions: examined N inputs with rules (K violated),
  mode=<warn|strict|recovery>`.
- A warning starts `::warning::`, a stop `::error::`, a notice `::notice::`.

`declared` entries are printed, not probed.

## 4. The override

Every adopted workflow gets two optional inputs with the same names whether or not the workflow
touches Google Cloud:

- `precondition_check`: `strict` or `warn`.
- `precondition_check_reason`.

A caller that sets `warn` where the default is `strict` must give a reason. The helper fails on an
empty one, and the fleet checker reports the call. In a recovery workflow the default stays `warn`
for good, and a caller's `strict` applies to its input rules only. A guard that protects a step that
could stop halfway can never be turned into a warning by the caller; `warn` does not apply to it.

The inputs ship with the default `warn`. Each later change of a workflow's default to `strict` is a
major release (section 9).

## 5. What can be checked, and when

| Precondition | PR time (fleet checker) | Run time | Otherwise |
|---|---|---|---|
| input not empty or an allowed value | not built; a planned follow-up (checking a caller's literal values) | yes, always | |
| GCP permission on one resource | only "blind login handed to a secret reader" | only by a probe on that resource; `trial` until the type is measured | `declared` where no resource probe exists |
| GCP permission that is project-wide | no | yes, the project probe | |
| "must NOT hold X" | blind list only | no, by design | the login owner's list |
| deny policy, VPC-SC, org policy | no | no | not covered |
| API enabled, resource exists | no | yes (`env-up`'s doctor today) | |
| second identity (env-up) | no | yes, one call per login | |
| Cloudflare token | no | valid or not; scopes unknown | scopes declared |
| R2 keys, npm token | no | at most "accepted" | rights declared |
| GitHub App key | which workflows receive it | "the mint worked" | app permissions declared |
| GITHUB_TOKEN grant | not built; a planned follow-up (catalog against the caller's `permissions:`) | job-level grant: GitHub, at startup; workflow-level grant: not verified | |
| Kubernetes rights | no | maybe | declared until measured |
| side effects, data egress | catalog diff review | no | declared; partly cross-checked by the drift test |

"Must NOT hold X" is not checked by the workflow. A run-time probe cannot prove absence, so that
stays a property of the login, in each repository's blind-login list.

A granted answer means the allow side is there. It never means the run will succeed: deny policies,
VPC Service Controls and organisation policies are not reflected.

**What a type becoming `measured` changes, per workflow.** On `warn`, its silent trial notices become
warnings. On `strict`, its plain entries can now stop a run. It never switches a guard on: that waits
for the workflow's own `strict` release, so one group's measurement cannot change another group's
destructive path.

## 6. The drift test

`scripts/check_contract_drift.py` (`make contract-drift`) keeps the written contract and the workflow's
code in step. For each adopted workflow it lists every permission-consuming call, maps each call to
the permissions it uses through a table (`scripts/gcloud_permissions.py`, rows by kind and command
words, each with an `effect:` and a source note), and compares the result with `requires`.

The calls come from one shared command classifier, used by both this test and the fleet checker's
secret-read check. Each check counts only the kinds of call it owns, so teaching the drift test about
Helm, kubectl or Cloudflare commands never changes a secret-read result. The kinds are `gcloud`,
`client-library`, `rest`, `action`, `image-push`, `k8s`, `gcp-cli`, `cloudflare-cli`, plus two that
come from how a command is read, not from a trigger: `unknown` and `pkg-runner`. The classifier is a
list of triggers; a credentialed tool that is not on the list is invisible, which is why each
workflow's conversion asks whether the file runs one.

Findings:

- `UNMAPPED`: a call with no row in the permission table.
- `UNCLASSIFIED`: a call the classifier could not read. Never a pass.
- `UNDECLARED`: a permission the code uses and the contract does not list.
- `STALE`: a listed permission the code no longer uses, unless the entry says `source: manual` with a
  reason.
- `EFFECT_UNDECLARED`: an effect the code has and the contract does not list.

Waivers exist for `UNCLASSIFIED` and `UNMAPPED` only. They live in `.workflow-preflight.json` under
`contract_drift.waivers` as `{site: "<file>:<distinctive text>", code, reason}`. A site is matched by
text, never by line number. A waiver that matches nothing is `WAIVER_STALE` and fails the build. The
catalog lists the `waived_sites` of each workflow, and a reader treats a workflow with a waived site
in a secret-related file as CANNOT-VERIFY.

Summary line: `contract-drift: examined W workflows (A adopted, N not adopted), C calls (M mapped, U
unmapped, G unclassified, X waived), K findings`. Zero workflows exits 2.

**No contract ships unless the drift test ran and passed on it.** That is what `passed_digest` in the
catalog records. The release gate backs it: `release.yml` runs the catalog and drift checks before it
creates the tag. That holds for tags cut by `release.yml`. A tag pushed by hand is outside this
guarantee, because a workflow on a tag push runs after the tag exists.

Not verified: the command-to-permission rows come from Google's documentation. Only a real run under a
login that holds exactly the listed permissions can check them against Google (section 11).

## 7. GITHUB_TOKEN grants

Every job's effective grant is explicit, except jobs whose contract says `github_token:
inherits-caller` with a reason. Today that is exactly `ci-go`'s and `ci-node`'s `badges` jobs, which
inherit the caller's grant on purpose. Narrowing a grant is safe. **Raising** a grant is a major
release, now, for every reusable workflow. Unused write scopes are left to zizmor's `excessive-permissions` audit. That audit is not
active for reusable workflows today: under the default zizmor persona it reports nothing for a
`workflow_call` workflow that sets `permissions: write-all`. Switching it on is planned (see the status
table).

## 8. The PR-time rule in the fleet checker

This rule belongs to the fleet checker's `secret-reads` check, which is planned and is not in the
vendored checker yet. A consumer will turn it on with a `secret_reads` key in `.workflow-preflight.json`,
where `blind_identities` lists patterns that match its blind logins (the expression or email a job
logs in with) and `enforce` says whether a finding blocks. Take the checker copy that has the check
first: an older copy stops with an error on the unknown `secret_reads` key.

For each place a caller passes a login on its blind list into an input of a reusable workflow, the
check resolves the pin the same way `calls` does, fetches `catalog.json` at that commit and reads the
workflow's entry. The question is whether that login would reach a secret read.

- **Finding:** a `gcp-iam` entry with `secretmanager.versions.access` whose `identity` is the input the
  blind login was passed to, and whose `when` matches the caller's literal `with:` values or cannot be
  decided. Whether a finding blocks follows `secret_reads.enforce`.
- **CANNOT-VERIFY, never a pass:** the `contract` key is absent or `null`; `complete` is false; there is
  no `passed_digest`; a waived site sits in a file that reads secrets; or the fetch fails.
- **Verified clean, and counted:** adopted, complete, digest present, no such entry.

The rule is narrow on purpose: only hand-offs of a blind login. An empty blind list makes no fetch.

## 9. Versioning

These sentences describe how releases are numbered. The repository's own versioning rule (README,
"Versioning") is the base; these are the cases the contract adds. The first bullet applies now, to
every reusable workflow, whether or not it has a contract block yet. The cases about `warn`,
`strict`, guards and input rules apply from the release that ships the override inputs.

- A release in which any workflow starts needing a permission it did not need before, or a
  precondition it now fails without, or a raised GITHUB_TOKEN grant, is a **major** release, whether
  the workflow's check is `warn` or `strict`. A caller's run breaks at the point of use either way, so
  the version number says so. The known cost: counting only the changes that left a trace in a
  permission comment in a workflow header, at least 7 of 83 releases (about 1 in 12, as of
  2026-12-11) would have been a major instead of a minor or a patch. That count was not re-derived
  release by release, and some of those changes may only have written down a need that already
  existed. The real number is higher and has not been measured.
- Writing down a permission the code already uses is minor while the workflow's default is `warn`.
  Under `strict` it is major, unless `when` limits it to exactly the path that uses it. A `declared`
  entry, or an entry on a `trial` type, is never a contract change.
- A resource type going from `trial` to `measured` is one change to one table row, released when its
  evidence exists. It is minor if every workflow with an entry on that type is still on `warn`, and
  major if any of them is already `strict`. It never switches a guard on.
- Switching a guard on (replacing `pending-measurement` with `guards_destructive`) is a behaviour
  change on a destructive path, so major. It happens in the release that makes that workflow `strict`:
  not earlier, not on its own, and not because another group measured the type. The generator enforces
  both directions.
- A new input rule (`one_of`, `pattern`) is not a "precondition the workflow now fails without" while
  it only warns, so it is minor under `warn`. Under `strict`, or when its workflow is switched to
  `strict`, it can stop a run and is major. This is the one rule for a new input rule; the first
  bullet does not apply to it separately.
- Adding the override inputs with default `warn` is minor. Changing a default to `strict` is major.

### From `warn` to `strict`

The switch is one major release per group of workflows: seven in all (six groups of Google Cloud
workflows and one group for the token, GitHub App and credential-free workflows together). A group's
major carries only that group's own stop-before-destroy guards.

Before a group's major, every consumer that calls any workflow in the group reports to the maintainers at least one real
run on the `warn` release, says how many runs it looked at, and shows no missing or unverifiable
precondition. A consumer with zero runs upgrades first, or the maintainers waive it by name.

The groups, by workflow name. A group's major changes only the workflows listed in it.

| Group | Workflows |
|---|---|
| 0 | cleanup-gar-images, retire-gar-packages |
| 1 (the secret readers) | neon-backup, rotate-signing-keypair, sync-bundle-key |
| 2 | cleanup-secret-versions, cleanup-cloud-run-revisions |
| 3 | deploy-cloud-run, cloud-run-update, run-db-job, promote-image, rollback-service, deploy-gke-service, deploy-cluster-keyed, manage-config-secrets, cloud-run-domain-mapping |
| 4 | bootstrap-alerts, bootstrap-dashboards, service-alerts, validate-alerts, verify-metrics-arrival, bootstrap-cf-service |
| 5 | repos-service-accounts, repos-wif-link, repos-secrets, repos-deploy-scope, env-up |
| 6 | bootstrap-cf-dns, bootstrap-r2-bucket, deploy-cloudflare-pages, deploy-cloudflare-worker, rotate-cloudflare-token, rotate-external-secret, publish-r2-artifact, ci-node |
| 7 | release-plan, release-drafts, release-publish, repos-create, repos-environments, repos-settings, repos-variables, distribute-env-secrets, ensure-turnstile |
| 8 | ci-go, deploy-env-lint, release-pr-check, repos-register-check |

Groups 6, 7 and 8 share one major, which is why there are seven majors for nine groups.

The cost of one major per group is that versions are one line: a caller that wants a later small fix
must first take every major before it. The way out is the override. `precondition_check: warn` with a
reason takes the new version without the strict stop (guards excepted).

## 10. Nothing that identifies a project enters this repository

A consumer's reply to a probe contains service-account emails, project ids and numbers, provider
paths, secret names, request ids and run URLs. This repository is public, so:

- Fixtures and `DECISIONS.md` hold sanitised text only. Kept verbatim: the HTTP status, the JSON keys,
  permission names, and Google's own constant error codes and reasons. Every other value is replaced
  with a placeholder: `consumer A` to `consumer D`, `proj-a`, project number `000000000001`,
  `sa-a@proj-a.iam.gserviceaccount.com`, `secret-a`, `repo-a`, a provider path built from `pool-a`
  and `provider-a`, and `req-0001` for request and trace ids. No run URL, run id or organisation name.
- Raw replies are kept privately by the maintainers, with the mapping from `consumer A` to a real name only there.
- A fixture lint rejects a 12-digit number or an `@...iam.gserviceaccount.com` address that is not a
  placeholder, in the three fixture folders `tests/fixtures/contract/`, `tests/fixtures/preconditions/`
  and `tests/fixtures/drift/`. It prints how many files it read and fails on zero.

## 11. Decisions that shape the contract

- **Where the list is written.** In a fixed-shape comment block in the workflow's header, next to its
  inputs, replacing the free-text comments. The generator fails the build on a contract-looking
  comment outside a proper block and on a need with no check step after its login.
- **The override name.** One neutral pair on every workflow: `precondition_check` and
  `precondition_check_reason`.
- **A new permission is a major release.** See section 9.
- **A guard that protects a halfway-stopping step cannot be warned away, and a rollback is never
  stopped by a permission check.** Outside the two Artifact Registry workflows the guard starts
  switched off and is switched on in the major that makes that workflow `strict`.
- **One major per group** for the move to `strict`, gated on real runs. See section 9.
- **A real-run pilot.** After the secret-reading group ships, a pilot runs the three secret-reading
  workflows (`neon-backup`, `rotate-signing-keypair`, `sync-bundle-key`) under a login that holds exactly their listed permissions, in a sandbox Google Cloud
  project. It is its own piece of work. It is also the clean source for the two measurements the
  guards wait for: a login that lacks the grant, and a grant under a condition.
- **Cloudflare, R2 and npm needs are declared** and checked only for a valid token. A read probe is
  added to a workflow only after a real failure has been recorded for it. This is revisited if
  Cloudflare turns out to let a token list its own rights.

## 12. Not measured yet

None of the following has been measured, and nothing on this page assumes it:

- which resource types answer a permission probe on the resource itself (only the project and the
  Artifact Registry forms are in use today);
- whether a grant under an IAM condition shows up when the probe names the exact resource;
- how long a new grant takes to show up;
- whether deny policies, VPC Service Controls or organisation policies are reflected (a pass means
  "the allow side is there", never "the run will succeed");
- the 100-permissions-per-call limit, and whether the project probe answers without `projects.get`;
- whether a Cloudflare token can list its own rights;
- whether `kubectl` and `helm` on GKE consume `container.*` permissions in these workflows, and any
  scope probe for App tokens, npm tokens or R2 keys;
- whether a Google error body ever names the permission (the probe fix closes that case either way);
- whether `main` is protected by required CI (the release gate does not rely on it);
- whether Google error bodies carry the project number and request ids (section 10 assumes they do);
- that an output a composite action does not declare never reaches its caller (GitHub's documented
  behaviour, not run here; a planned CI job of this repository will prove the declared path on every
  pull request);
- whether GitHub validates a called workflow's workflow-level `permissions:` at startup;
- how many Helm, kubectl, Cloudflare and non-secret REST calls consumer repositories hold;
- why the four Helm deploys omit `--atomic` (no original reason found). Decided by the owner on 2026-12-15: no automatic Helm undo in v8.0.0. A failed Helm deploy goes red and prints the recovery command; the workflow does not run it.
