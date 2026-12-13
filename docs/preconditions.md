# `actions/preconditions`: the run-time helper

> Status: on main, no workflow uses it yet. Part of the workflow contract, see
> [workflow-contract.md](workflow-contract.md) for the design, the contract block and the catalog keys.

A composite action that a workflow runs in its own job, after a login, to ask "can the identity I
just logged in as do what this workflow needs?" before the workflow writes anything. It reads what
the workflow needs from `actions/preconditions/contracts.json` (generated from each workflow's
contract block, never edited by hand) and asks Google's `testIamPermissions` once per entry.

## Using it

```yaml
- id: pre
  uses: Just-Git-Dev/reusable-workflows/actions/preconditions@vX.Y.Z   # in this repo: written by make release-stamp as @<sha>  # vX.Y.Z
  with:
    workflow: my-workflow                  # the file stem of THIS workflow
    mode: requires                         # inputs | requires | one
    inputs: ${{ toJSON(inputs) }}
    identity: service_account              # the input that carries the login (requires)
    id: bundle-read                        # one entry (mode: one)
    check: ${{ inputs.precondition_check }}
    reason: ${{ inputs.precondition_check_reason }}
```

| Input | Meaning |
|---|---|
| `workflow` | The file stem of the workflow that runs the step. An unknown stem is an error. |
| `mode` | `inputs` (before any login), `requires` (after a login, every plain entry of one identity), `one` (a single entry named by `id`). |
| `inputs` | `${{ toJSON(inputs) }}` of the workflow. |
| `identity` | `mode: requires` only: the name of the input that carries the login. |
| `id` | `mode: one` only: the entry's id. |
| `check` | The caller's `precondition_check`, `warn` or `strict`. Empty means "the workflow's own default" (`default_check` in `contracts.json`). |
| `reason` | The caller's `precondition_check_reason`. |
| `contracts_path` | Optional. Only RW's own CI sets it, to run the action against a fixture. |

The action's own folder holds `lib.sh` (the shared probe, `probe_permissions <token> <url>
<permission...>`) and `check.sh`.

## Outputs

Exactly three, declared in `action.yml`.

| Output | In `mode: one` | In `mode: requires` and `mode: inputs` |
|---|---|---|
| `result` | `granted`, `missing`, `bad-answer`, `no-transport`, or `skipped` when the entry's `when` is false; empty for an entry with `check: declared` (nothing is probed) | empty |
| `http` | the HTTP status; empty for `no-transport` and `skipped` | empty |
| `results` | one line of JSON: `{"mode", "entries": {"<id>": {"result", "http", "status"}}, "examined", "missing", "cannot_verify"}`, `status` one of `checked`, `trial`, `declared`, `skipped` | the same |

In `mode: inputs`, `entries` is keyed by input name, `result` is `ok` or `violated`, and `examined` is
the number of inputs whose rules were evaluated.

## What it decides

The effective setting is `check` when it is not empty, else the workflow's `default_check`. A
`check` that is not empty, `warn` or `strict` is an error, and so is a workflow whose
`default_check` is `null`. A step that sets `warn` where the default is `strict` must give a reason.

Answers: `granted` is HTTP 200 with the permission in the returned list; `missing` is HTTP 200
without it; `bad-answer` is any other status, or a 200 that is not the expected JSON (the body's
text is never searched for the name); `no-transport` is curl itself failing.

| Entry | Answer | `warn` | `strict` |
|---|---|---|---|
| plain, `fail` | missing | warning, continue | stop |
| plain | bad-answer, no-transport | CANNOT-VERIFY warning, continue | same |
| guard, `fail` | missing, bad-answer, no-transport | stop, "nothing was changed" | stop |
| guard, `degrade` | missing, bad-answer | degrade, warning | same |
| guard, `degrade` | no-transport | stop | stop |
| non-guard `degrade` | missing, bad-answer | degrade, warning | same |
| non-guard `degrade` | no-transport | CANNOT-VERIFY warning, treated as missing | same |
| `report`, guard or not | any | one notice line, exit 0; the entry's verdict step decides | same |
| any entry in a recovery workflow | missing, bad-answer, no-transport | warning, continue | same: the helper never stops |
| any entry on a `trial` type | any | one notice line, never a warning or a stop | same |
| any | HTTP 404 | "the resource does not exist", then as bad-answer | same |
| input rule `non_empty` on an identity input | empty | stop | stop |
| any other input rule | violated | warning, continue | stop |

An "identity input" is an input that some entry of the workflow names as its `identity`. Credential
inputs (such as a workload identity provider) are not recognised: the contract has no marker for them,
so an empty one only warns under `warn` and the login that needs it fails on its own.

Under `strict` a `missing` answer is asked again up to 3 times, 20 seconds apart, because a new
grant can take a few minutes to show. That is at most 4 probe calls of up to 30 seconds each plus
60 seconds of waiting, about 3 minutes before a stop. Only a `granted` answer replaces the
`missing`: a re-ask that fails to answer (a network error or an unreadable reply) keeps it.

## Messages

Every text the helper prints. `<x>` is filled at run time. A warning starts `::warning::`, a stop
`::error::`, a notice `::notice::`. The tests assert these texts verbatim.

| Case | Text |
|---|---|
| Unknown workflow | `::error::preconditions: unknown workflow '<workflow>' (not in contracts.json)` |
| Unknown schema | `::error::preconditions: contracts.json schema '<schema>' is not supported (this helper reads schema 1)` |
| No default | `::error::preconditions: workflow '<workflow>' has no default_check in contracts.json` |
| Bad check value | `::error::preconditions: check must be empty, warn or strict (got '<value>')` |
| Warn without reason | `::error::preconditions: precondition_check is warn but the default of '<workflow>' is strict: precondition_check_reason must say why` |
| Zero entries | `::error::preconditions: the step selects zero entries to check (workflow '<workflow>', mode <mode>, identity '<identity>')` |
| Unknown id | `::error::preconditions: workflow '<workflow>' has no entry with id '<id>'` |
| Repeated id | `::error::preconditions: workflow '<workflow>' lists the id '<id>' more than once` |
| `when` input absent | `::error::preconditions: entry '<id>' of '<workflow>' has a when on input '<input>', which the caller's inputs do not hold` |
| `when` type differs | `::error::preconditions: entry '<id>' of '<workflow>': input '<input>' is <type> where the when literal is <literal type>` |
| Unknown mode | `::error::preconditions: unknown mode '<mode>' (inputs, requires or one)` |
| Missing setting | `::error::preconditions: <NAME> is required in mode <mode>` |
| Bad inputs | `::error::preconditions: PC_INPUTS is not a JSON object` |
| Unreadable file | `::error::preconditions: cannot read <path> as JSON` |
| No token | `::error::preconditions: gcloud holds no access token (is the login step before this one?)` |
| No probe type | `::error::preconditions: entry '<id>' of '<workflow>' has no type listed in probe_types` |
| Resource input absent | `::error::preconditions: entry '<id>' of '<workflow>': the resource names input '<input>', which the caller's inputs do not hold` |
| Missing, stop | `::error::precondition <id>: <permission> is not granted on <resource>; nothing was changed` |
| Unverified, stop | `::error::precondition <id>: could not verify <permission> on <resource> (<answer>, http=<status or ->); nothing was changed` |
| Missing, warning | `::warning::precondition <id>: <permission> is not granted on <resource>` |
| Cannot verify | `::warning::precondition <id>: CANNOT-VERIFY <permission> on <resource> (<answer>, http=<status or ->)` |
| Degraded | `::warning::precondition <id>: degraded: <permission> is not granted on <resource>; the workflow goes on in its degraded form` |
| Degraded, unverified | `::warning::precondition <id>: CANNOT-VERIFY <permission> on <resource> (<answer>, http=<status or ->); treated as missing, degraded: the workflow goes on in its degraded form` |
| 404 | `::warning::precondition <id>: the resource does not exist (http=404): <resource>` |
| Input rule violated | `::warning::input <input>: <what>` (a stop: `::error::input <input>: <what>`); `<what>` is `must not be empty`, `'<value>' is not one of <list>` or `'<value>' does not match <pattern>` |
| Trial | `::notice::precondition-trial: id=<id> type=<type> http=<status or -> asked=<n> granted=<permission names or ->` |
| Report | `::notice::precondition <id>: result=<result> http=<status or ->` |
| Declared | `::notice::precondition <id>: declared, not probed (<permission> on <resource>)` |
| Skipped | `::notice::precondition <id>: skipped, its when is false` |
| Left to `mode: one` | `::notice::precondition: left to a mode: one step: <ids>` |
| Summary, `requires` and `one` | `preconditions: examined N entries (C checked, T trial, D declared only, S skipped by when), W left to a mode: one step, M missing, V cannot-verify, mode=<warn\|strict\|recovery>` |
| Summary, `inputs` | `preconditions: examined N inputs with rules (K violated), mode=<warn\|strict\|recovery>` |

Reading the table: `mode=recovery` is printed for a workflow whose `recovery_path` is true.
`M` and `V` do not count `report` entries (the helper decides nothing for them) or `trial` entries.

## Which entries a step selects

`mode: requires` reads `workflows.<stem>.requires` and no other list, and selects every entry whose
`identity` is exactly the step's, whose `when_state` is false and whose `on_missing` is not `report`.
That set is `N`. Inside it: an entry with `check: declared` is printed and not probed (`D`); an
entry whose `when` is false is skipped (`S`); an entry on a `trial` type is probed and reported by
the notice line only (`T`); every other entry is probed (`C`). `W` counts the entries of the same
identity that have `when_state` true or `on_missing: report`; they are named in the log and left to
their `mode: one` steps. An entry of another identity is counted nowhere in that step. If the
selected set holds no entry with `check: runtime`, the step is the zero-entries error.

`mode: one` looks its `id` up among the workflow's own entries only. A callee's id is the unknown-id
error. A workflow that lists one id twice is an error in `mode: requires` and in `mode: one`,
before any probe, whichever id the step asked for.

A `when` literal is compared by type-strict JSON equality; a list means any one of its elements; an
input that is absent, or of another JSON type, is an error and never a silent skip.

## Where it is checked

`tests/run_preconditions_tests.py` runs `check.sh` with stubbed `curl`, `gcloud` and `sleep`,
against the fixtures in `tests/fixtures/preconditions/`, and reads the outputs through `action.yml`.
It runs under `make step-bodies`.
