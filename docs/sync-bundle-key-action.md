# sync-bundle-key (composite action)

The same operation as the [`sync-bundle-key`](sync-bundle-key.md) reusable workflow, as a
**composite action** that runs as a step of the **caller's own job**. Use it when the secrets
live in a GitHub **environment** (`environment:` on the job) and the caller is in a different
organisation than this repo: environment secrets cannot cross an org boundary into a reusable
workflow (proven in PR #151), but they do reach a step of the job that declares the environment.

```yaml
- uses: Just-Git-Dev/reusable-workflows/actions/sync-bundle-key@v8.10.0
```

The action is the single source of truth. The reusable workflow is a thin wrapper that calls it
with the same inputs, secret and outputs, so the behaviour (S0 guard, `mode`, `strict_values`,
pinned roll, keep-set) is documented once, in [sync-bundle-key.md](sync-bundle-key.md). This page
covers only what is different when you call the action yourself.

## What the caller's job must declare

A composite action cannot declare `environment:`, `permissions:`, `concurrency:` or
`timeout-minutes:`. The calling job does, and the action cannot check any of it.

| Job key | Value | Why |
|---|---|---|
| `environment` | the environment holding the secrets | its secrets are what `secrets_json` carries |
| `permissions` | `contents: read`, `id-token: write`, `actions: read` | `id-token` for the WIF login; `actions: read` for the branch-policy guard (S0), which reads the environment |
| `concurrency` | `group: bundle-write-<gcp_project>-<bundle_secret>`, `cancel-in-progress: false` | one lock across every writer of the same bundle blob (see below) |
| `timeout-minutes` | `10` | the wrapper's value; the action sets none |

**Concurrency is the one that bites.** `sync-bundle-key` and
`rotate-signing-keypair` each read the latest bundle version, patch a key or two and add a
new version. Two at once both read version N and the second write silently drops the first one's
keys. The group string must match the one the workflows use
(`tests/run_concurrency_tests.py` pins it). No GitHub context exposes the running job's
concurrency group, so the action cannot detect a missing one: **every direct call prints a
`::warning::` naming the exact block**. Treat that warning as the reminder, not as a sign something
failed. The reusable workflow wrapper declares the group itself and sets the input
`concurrency_declared: 'true'`, which turns the message into a `::notice::`; direct callers leave
it unset.
GitHub scopes the group to the caller's repo, so two caller repos writing one bundle are still
not serialised.

## Caller job template

```yaml
name: Sync secrets
on:
  workflow_dispatch:
    inputs:
      dry_run:
        type: boolean
        default: true     # run the dry run first: it prints the +added ~updated -removed diff

jobs:
  sync:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    environment: stage                  # the secrets below live in THIS environment
    permissions:
      contents: read
      id-token: write                   # WIF
      actions: read                     # step S0 reads the environment's branch policy
    concurrency:
      group: bundle-write-my-gcp-project-app-secrets   # bundle-write-<gcp_project>-<bundle_secret>
      cancel-in-progress: false
    steps:
      - uses: Just-Git-Dev/reusable-workflows/actions/sync-bundle-key@v8.10.0
        with:
          secrets_json: ${{ toJSON(secrets) }}
          gcp_project: my-gcp-project
          wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
          service_account: ${{ vars.GCP_ROTATOR_SA }}
          services_csv: myapp-api,myapp-cron
          mount_path: /secrets/app.env
          environment: stage            # same name as above; only the S0 guard reads it
          payload_source: environment   # keys named in deploy/secret-keys.txt, read from the environment
          # Added in v8.2.0, both optional:
          # run_service_account: releaser@my-gcp-project.iam.gserviceaccount.com   # makes every Cloud Run call
          # secret_name_prefix: STAGE_   # DB_PASSWORD in the list is read from the secret STAGE_DB_PASSWORD
          dry_run: ${{ inputs.dry_run }}
```

`deploy/secret-keys.txt` in the same repo lists, by name, the keys to read from the environment.
The sync is merge-only: those keys are added or updated and every other key already in the bundle
is kept; a key leaves only when named in `remove_keys`
([Merge and explicit removal](sync-bundle-key.md#merge-and-explicit-removal)). With
`payload_source: caller` (the default) the action reads one secret named `payload_json` out of
`secrets_json` instead, and does not read `secret_keys_file` at all.

## Inputs, secrets and outputs

Every input of the [workflow](sync-bundle-key.md#inputs--secrets) has the same name, meaning and default
here, with two differences:

- **Values are strings.** `dry_run: 'true'`, not a boolean, as for any composite action. The
  workflow wrapper passes `${{ inputs.x }}`, which GitHub stringifies.
- **`secrets_json` (required)** replaces the `payload_json` secret: set it to
  `${{ toJSON(secrets) }}` in the job that declares `environment:`. The action reads only
  `payload_json` (caller source) or the keys listed in `secret_keys_file` (environment source)
  out of it; nothing else leaves its step. With the caller source the caller must define a
  secret named `payload_json`; that name is matched case-insensitively (`PAYLOAD_JSON` works).
  The keys listed in `secret_keys_file` (environment source) are matched exactly, because they
  become the payload's key names.
- **"Environment source" means the job's MERGED secrets, not the environment's alone.** In a job
  that declares `environment:`, GitHub's `secrets` context holds the org, repo AND environment
  secrets together, with the environment winning a name clash. `toJSON(secrets)` cannot tell them
  apart. So a key listed in `secret_keys_file` but missing from the environment is read silently
  from a repo- or org-level secret of the same name. A consumer's live run proved this
  (2026-10-21): a key held only at repo level was upserted from the `prod` environment job. The
  action cannot guard against it, because a `GITHUB_TOKEN` cannot list an environment's secret
  names. **Caller hygiene is therefore required:** define every listed key in the environment,
  and delete any repo- or org-level secret that shares a name with a listed key, or a stale copy
  will ship the day the environment copy is removed.
- **`secret_name_prefix` (added in v8.2.0) makes that silent read impossible for an unprefixed name.**
  With `STAGE_`, the listed key `DB_PASSWORD` is read from the secret `STAGE_DB_PASSWORD` only; a missing
  one fails by name even when `DB_PASSWORD` exists at repo level. Rules and messages:
  [Prefixed secret names](sync-bundle-key.md#prefixed-secret-names-secret_name_prefix). A repo- or
  org-level secret that carries the prefix itself is still read, so the hygiene rule above still holds.
- **The first login names the project (v8.2.0).** It passes `project_id: <gcp_project>`. Without it the login
  action writes `GCP_PROJECT` into the job's environment from the account's own project, and every later step
  of the caller's job would act on that project, not on `gcp_project`. `tests/run_login_project_tests.py`
  checks every composite action for this.
- **`run_service_account` (added in v8.2.0)** is a second account, logged in by the action itself with the
  same `wif_provider`, that makes every Cloud Run call. The caller adds no login step. See
  [Two logins](sync-bundle-key.md#two-logins-run_service_account). Both accounts must accept a login from
  the calling job's environment. While the action runs, a second `gha-creds-*.json` file sits in the
  workspace; the action deletes it in its last step, on failure too.
- **Trial the two new inputs on the action by its commit SHA, not through the wrapper workflow.** The wrapper
  pins the action of the last release until the next release moves the pin; the wrapper therefore stops a run
  that sets either input while it still carries the older stamp. See
  [Trying the new inputs before the release](sync-bundle-key.md#trying-the-new-inputs-before-the-release).
- **A key that only a rotator writes needs no listing.** `secret_keys_file` only names the keys to
  read from the job's secrets, and the sync keeps every bundle key it was not given, so a
  rotator-owned key stays. See
  [Merge and explicit removal](sync-bundle-key.md#merge-and-explicit-removal).
- **`remove_keys`** (CSV) is the only way a key leaves the bundle; there is no `mode` and no
  `confirm_removed` (both removed in v5.0.0).
- **Booleans are exactly `'true'` or `'false'`.** `dry_run`, `strict_values`,
  `require_branch_policy`, `pin_versions` and `concurrency_declared` are checked by the first
  step, which refuses anything else (`yes`, `1`, `True`). GitHub's `if:` compares
  case-insensitively and bash does not, so a loose value would be read two ways and could turn a
  dry run into a live write.
- **The key list is checked out into `.rw-sync-bundle-key/`** under the workspace (sparse, only
  `secret_keys_file`, and only with the environment source), never into the workspace root: `actions/checkout` cleans its target, and a
  root checkout would wipe the caller's own checkout and build. Do not use that directory name.
  The checkout path must be inside `$GITHUB_WORKSPACE`, so `runner.temp` cannot be used.
- **`environment`** is only the name for the S0 guard. The action cannot read its own job's
  `environment:`, so the caller repeats it. Leave it empty to skip S0.

Outputs are the workflow's: `old_version`, `new_version`, `services_rolled`.

## How secrets are handled

`secrets_json` carries registered secrets, so their values stay masked in the log. The action also
runs `::add-mask::` on every value it derives from the JSON. Each script receives its inputs
through `env:`, never through `${{ }}` in a `run:` body (zizmor enforces it), and every script is
under `make shellcheck`.

**Why the whole `secrets` context, and the scanner alert it raises.** `secrets_json:
${{ toJSON(secrets) }}` hands the action every secret the job can see, not only the ones it
needs. That is deliberate: the action picks `payload_json`, or the key names listed in
`secret_keys_file`, out of the JSON at run time, and a key name read from a file cannot be
written as a static `secrets.NAME` in YAML. The values stay masked and only the selected keys
leave the action's step. Scanners still flag the line: zizmor reports it as
`overprovisioned-secrets`, and a consumer running its own scanner may see an equivalent alert.
The workflow form carries the same line, with an inline reason and
`# zizmor: ignore[overprovisioned-secrets]` (`.github/workflows/sync-bundle-key.yml`, the
"Sync keys into the bundle" step). A caller that copies the job template above dismisses the
alert the same way: keep the line, add that inline ignore comment with a one-line reason, or
list the file and line under `rules.overprovisioned-secrets.ignore` in its `zizmor.yml`. If
another scanner flags it, dismiss it there as "used by design" with the same reason.

## Layout (for the next action that copies this pattern)

```text
actions/sync-bundle-key/
  action.yml            inputs, outputs, one step per script; every run is '"$GITHUB_ACTION_PATH/x.sh"'
  warn-concurrency.sh   always warns which concurrency block the caller job needs
  read-caller-payload.sh / build-env-payload.sh   read payload_json / the listed keys out of secrets_json
  validate-payload.sh, compute-bundle.sh, roll-services.sh, disable-superseded.sh, ...
```

Tests reach the scripts through `tests/action_steps.py` (`extract_action_step`), so the step-body
runners exercise the shipped script text.

## Pinning

Pin the action to an exact `vX.Y.Z` tag, as for the workflows (`@main` is not allowed). A
`./actions/...` reference would resolve to the caller's own repository, so always use the full
`Just-Git-Dev/reusable-workflows/actions/sync-bundle-key@vX.Y.Z` form.

## Trade-off

Calling the action puts the whole job in your workflow: you own its `permissions:`,
`concurrency:` and `timeout-minutes:`. The reusable workflow declares them for you, so prefer it
whenever the caller is in the same organisation or the secrets are repo- or org-level.
