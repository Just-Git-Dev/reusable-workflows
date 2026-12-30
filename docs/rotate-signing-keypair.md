# rotate-signing-keypair

Rotates an **RS256 asymmetric signing keypair** (JWT-shaped by default) held in a
Secret Manager **bundle** mounted into Cloud Run. Generates a fresh keypair and a
`kid`, upserts the private key / public key / key id into the bundle, adds a new SM
version N+1, rolls the named Cloud Run service(s) onto the **numbered version**
(`<bundle>:N+1`, never `:latest`) with the `jgd_env_version` and `jgd_run` labels, and disables
superseded versions per the keep-set. Since v4.0.0 this is the same pinned roll and keep-set as
[`sync-bundle-key`](sync-bundle-key.md#version-retention--the-keep-set) (the roll and keep-set step
bodies are tested to be identical), so a key rotation no longer un-pins the services.

## Keys it writes survive `sync-bundle-key`

This workflow writes three keys into the bundle (`private_key_name`, `public_key_name`,
`key_id_name`; defaults `JWT_PRIVATE_KEY_BASE64`, `JWT_PUBLIC_KEY_BASE64`, `JWT_KEY_ID`). Since v5.0.0
`sync-bundle-key` is merge-only: it keeps every key it was not given and drops one only when it
is named in `remove_keys`, so these names need not be listed anywhere. See
[Merge and explicit removal](sync-bundle-key.md#merge-and-explicit-removal).

## No grace window — and when NOT to use this

Unlike [`rotate-external-secret`](rotate-external-secret.md), there is
**no dual-slot overlap**. Asymmetric JWTs carry a `kid`, and short-lived tokens
churn onto the new key naturally once the signer rolls, so the old key is disabled
as soon as the Cloud Run roll succeeds.

**Do not use this if your verifier caches a single public key with no `kid`
selection**, or if tokens are long-lived — you'd reject everything signed with the
old key the moment it's disabled. That case needs the two-slot grace pattern
instead.

## Why it's standalone (not a `sync-bundle-key` caller)

The keypair is **generated inside the workflow**. A reusable workflow's outputs are
not treated as secrets, so generating the key in one workflow and passing the
private key to `sync-bundle-key` in another would print it in logs. Generation and
consumption must share one workflow — hence the ~40 lines of SM-write/roll logic
that overlap `sync-bundle-key`.

## Safety contract

- **Roll-forward rollback.** If the run fails *before the Cloud Run roll succeeds*,
  the new SM version is reverted by adding a fresh version with the prior content
  (never by disabling `latest`, which would strand the `:latest` mount). If the
  failure lands *after* the signer moved over, SM is left alone.
- **`bootstrap: true`** tolerates a missing bundle / missing services and skips the
  old-version disable, so first-run setup doesn't block. Run scheduled rotations
  with `bootstrap: false`.

## Two logins: `run_service_account`

> **Added in v8.2.0.**

The same split as in the sync, with the same rules, check and messages:
[Two logins](sync-bundle-key.md#two-logins-run_service_account). When set, `run_service_account` makes
**every** Cloud Run call and `service_account` makes only Secret Manager calls. Empty = today's
behaviour, exactly.

Only what is particular to this workflow:

- Every step that calls Cloud Run gets both `RUN_SERVICE_ACCOUNT` and `RUN_CREDENTIALS_FILE`, and fails with the
  sync's message when the account is set and the file is missing.
- The second login and the check come right after the first login, **before** a key is generated.
- The first login passes `project_id: ${{ inputs.gcp_project }}`. Without it the auth action takes the project
  from the account's e-mail and exports it as `GCP_PROJECT`, which beats the job's own value for every later
  step: the key would be rotated in the account's project, not the caller's. The second login exports nothing.
- "Every Cloud Run call" includes the reads in the step that rolls the secret back after a failed roll.
  That step's secret calls stay with `service_account`.
- With `bootstrap: true`, a service that does not exist yet is skipped by the check with a
  `::warning::`, as the roll does. Every other gap still stops the run.
- The roll and keep-set bodies stay identical to the sync's (a test compares them), so both files gain the
  same `run_gcloud` function.

## Running in an environment: `environment`

> **Added in v8.2.0.**

The GitHub environment of the calling repo the job runs in. A job that calls a reusable workflow cannot
declare `environment:` itself, so without this input an account that may be used only from an
environment could never log in here. Empty (the default) = no environment, as today.

The job declares `environment: ${{ inputs.environment != '' && inputs.environment || null }}`. With an
environment GitHub adds one deployment per run, named after it; keep that name apart from the label
`deploy-cloud-run` uses ([why](deploy-cloud-run.md#three-kinds-of-deployment-record-kept-apart)).

The environment must already exist with its branch rule
([repos-environments](repos-environments.md)): GitHub creates a missing one with no rule at all. This
workflow does not check that, the same as [cleanup-gar-images](cleanup-gar-images.md#running-in-an-environment).

## Serialisation — one lock across all three bundle writers

`sync-bundle-key` and `rotate-signing-keypair`
each read the latest version of the same `app-secrets` bundle, patch one or two
keys, and add a new version. They therefore declare an **identical**
`concurrency.group`:

```yaml
group: bundle-write-${{ inputs.gcp_project }}-${{ inputs.bundle_secret }}
```

so any two of them queue rather than interleave. Before v2.3.1 the three used
three different prefixes: two concurrent runs both read version N and the second
write silently dropped the first one's keys. `cancel-in-progress` is `false` — a
writer cancelled mid-run may already have added a version.

The group is keyed on the **blob**, never on `bundle_key`: two runs patching
different keys still collide on the whole-blob read-modify-write.

**Caveat.** GitHub scopes a concurrency group to the repository that declares it,
which for a called workflow is the **caller's** repo. Two different caller repos
writing the same bundle are not serialised by this; give one repo ownership of a
bundle if that is a real risk.

## Inputs / secrets

| Name | Kind | Default | Notes |
|---|---|---|---|
| `gcp_project` | input (req) | — | holds the bundle secret + Cloud Run services |
| `wif_provider` / `service_account` | input (req) | — | |
| `run_service_account` | input | `''` | **added in v8.2.0.** A second account for every Cloud Run call. Empty = one account, as today. See [Two logins](#two-logins-run_service_account) |
| `environment` | input | `''` | **added in v8.2.0.** GitHub environment the job runs in. Empty = none. See [Running in an environment](#running-in-an-environment-environment) |
| `gcp_region` | input | `asia-southeast1` | region of the services |
| `bundle_secret` | input | `app-secrets` | dotenv bundle secret |
| `mount_path` | input (req) | — | container path the bundle mounts at; must match the service's existing mount, e.g. `/secrets/app.env` (no default since v3.0.0) |
| `services_csv` | input (req) | — | comma-separated Cloud Run service names |
| `rsa_bits` | input | `2048` | RSA key size |
| `private_key_name` | input | `JWT_PRIVATE_KEY_BASE64` | bundle key for the base64 private PEM |
| `public_key_name` | input | `JWT_PUBLIC_KEY_BASE64` | bundle key for the base64 public PEM |
| `key_id_name` | input | `JWT_KEY_ID` | bundle key for the `kid` |
| `title` | input | `JWT signing keys` | label for the run summary |
| `bootstrap` | input | `false` | tolerate missing secret/services; skip disable |
| `dry_run` | input | `false` | print the plan; generate/write/roll nothing |
| `keep_enabled_count` | input | `'1'` | a floor under the keep-set: at least this many newest ENABLED versions stay; minimum `1`. See [Version retention](sync-bundle-key.md#version-retention--the-keep-set) |
| `pin_versions` | input | **`true`** | roll with `<bundle>:<N+1>` and the `jgd_env_version`/`jgd_run` labels instead of `:latest` |

No `secrets:` — the keypair is generated in-workflow.

## Outputs

`old_version`, `new_version`, `key_id`.

The `kid` is the first 16 hex chars of `SHA-256` over the public PEM — stable for a
given key, so a JWKS builder can key on it.

## Required IAM

With `run_service_account` set (added in v8.2.0), `service_account` needs only the Secret Manager roles
below, and `run_service_account` needs the Cloud Run side, as listed in
[the check before any write](sync-bundle-key.md#the-check-before-any-write). The one-account form:

On `service_account`: `roles/secretmanager.secretVersionManager` and
`roles/secretmanager.secretAccessor` on `bundle_secret`, plus
`roles/run.developer` on the target services. The keep/undo scan lists across the whole project,
so it also needs PROJECT-level `run.services.list`, `run.services.get`, `run.jobs.list`, `run.jobs.get`,
`run.revisions.list` and `run.revisions.get` (for example project-level `roles/run.viewer` in
addition to the service-level `roles/run.developer`). A caller bound only on its own services gets
a 403 and the keep step fails, disabling nothing.

## Example caller

```yaml
name: Rotate JWT signing keys
on:
  workflow_dispatch: {}
  schedule:
    - cron: '0 3 2 1 *'   # annual — JWT keys rotate less often than CDN secrets

permissions:
  contents: read
  id-token: write

concurrency:
  # Redundant since v2.3.1 — the reusable declares its own group, evaluated in
  # THIS repo's scope, which already serialises every bundle writer here. Kept
  # only if you also want to serialise steps outside the `uses:` job.
  group: secrets-rotation
  cancel-in-progress: false

jobs:
  rotate:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/rotate-signing-keypair.yml@v8.10.0
    with:
      gcp_project: my-gcp-project
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_ROTATOR_SA }}
      services_csv: myapp-api,myapp-cron
      mount_path: /secrets/app.env
      title: JWT signing keys
```

## Notes

- RSA/RS256 only in this version. An EC/EdDSA variant would change only the
  `openssl genpkey` line; open an issue if you need it.
- The key values are base64-encoded PEMs, so `+`/`/`/`=` survive the dotenv bundle;
  the upsert uses `awk`, not `sed`, for the same reason.
- The private key is masked in logs and the local copies are removed in an
  `always()` step.

## Test cases for v8.2.0

In `tests/run_two_logins_tests.py`, shared with [sync-bundle-key](sync-bundle-key.md#test-cases-for-v820):

1. `run_service_account` empty: the recorded calls are the same as v8.1.0's, and the new steps are skipped.
2. Set: every `gcloud run` call uses the second file, those of the step that undoes the secret after a failed
   roll included; every `gcloud secrets` call uses none.
3. Set with no credentials file: exit 1, and no key was generated.
4. A failed check: exit 1, and no key was generated and no version added.
5. `bootstrap: true` and a service that does not exist: a warning, and the run goes on. Another gap on the same
   run still stops it. `bootstrap: false`: `not found`, exit 1.
6. The roll and keep-set bodies are identical to the sync's, `run_gcloud` included.
6b. The first login passes `project_id` as `gcp_project` (an account of another project cannot move `GCP_PROJECT`).
6a. The check body is identical to the sync's too, so it has the same rules for an answer that cannot be read
    (`curl` failing, HTTP 200 with an empty body or a body that is not an object, a project read without a
    `projectNumber`), for `gcr.io` images, and for an empty `services_csv`. The undo step's condition is the
    text `failure() && inputs.dry_run == false && steps.new_version.outputs.new_version != '' &&
    steps.cur.outputs.current_version != '' && steps.roll.outcome != 'success'` (the test reads it from the
    file and compares it whole, so an inverted test cannot pass).
7. The job's `environment:` is the expression in
   [Running in an environment](#running-in-an-environment-environment), character for character. Empty: the job
   has no environment, as today. Set: the job runs in it.
