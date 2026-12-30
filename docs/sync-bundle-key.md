# sync-bundle-key

Writes one or more keys into a Secret Manager **bundle** secret (a dotenv blob
of `KEY=value` lines, mounted into Cloud Run as a file), adds a new secret
version N+1, rolls the named Cloud Run service(s) onto that **numbered version**
(`<bundle>:N+1`, never `:latest`), and disables superseded versions per the
[keep-set](#version-retention--the-keep-set).

> **v4.0.0 changes the defaults of this workflow** (pinning on, `mode: replace`,
> `strict_values: true`; `mode` was removed again in v5.0.0, see [Merge and explicit removal](#merge-and-explicit-removal)). See [MIGRATION-v4.md](MIGRATION-v4.md) for what a v3.x caller must
> do first, and [runtime-config.md](runtime-config.md) for where this bundle sits among the
> four config homes. Sections below describe v4 and later; where v3 differed it says so, and the merge-only change of
> v5.0.0 is in [Merge and explicit removal](#merge-and-explicit-removal).

The payload is a single JSON secret whose **keys are the destination bundle
keys**. That absorbs both the number of keys and any naming drift between apps,
so one workflow covers every rotation without branching. Build it with
`toJSON()` so the values stay masked in logs.

## Step order (v4)

1. **S0 environment guard** (only when `environment` is set): `GET
   /repos/{repo}/environments/{env}` with `github.token` and refuse unless the environment has a
   deployment branch policy. A job that names a missing environment makes GitHub create it with
   **no** branch policy, so without this guard the first run would silently create an unprotected
   environment. Failing here leaves an empty environment, which
   [`repos-environments`](repos-environments.md) converges on its next run. Needs `actions: read`.
2. Validate the payload (strict by default, see [Value safety](#value-safety)). Since v8.2.0, when
   `run_service_account` is set: [check that account](#the-check-before-any-write) here, before any write.
3. Read the current bundle, then compute the new bundle as a [merge with explicit removal](#merge-and-explicit-removal).
4. `ping_datastores` gate (opt-in), then add version N+1.
5. **Roll, pinned:** for each service,
   `services update --update-secrets=<mount>=<bundle>:<N+1> --update-labels=jgd_env_version=<N+1>,jgd_run=<run id>`.
6. **Disable per the keep-set**; never destroy.
7. Summary: key NAMES and their source, bundle `:N+1`, the `+added ~updated -removed` diff, revisions rolled.

## Two logins: `run_service_account`

> **Added in v8.2.0.**

By default one account does everything: it writes the secret **and** rolls the services. Set
`run_service_account` and the work is split. Same project, same `wif_provider`, two accounts:

| Call | Account |
|---|---|
| `gcloud secrets ...` (describe, list, read, add, disable) | `service_account` |
| **every** `gcloud run ...`: list, describe and `services update`, the [keep-set](#version-retention--the-keep-set) scan included | `run_service_account` |

So `service_account` (a deployer) needs no Cloud Run permission at all, and no project-wide role.

**Empty (the default) = today's behaviour, exactly:** one login, no extra step, no extra call.

How it works, in order:

1. `service_account` logs in, as today.
2. `run_service_account` logs in with a second step of the same Google auth action, with
   `export_environment_variables: false`. That keeps the first login as the job's default and only
   returns the path of a second credentials file.
3. Every script gets that path as `RUN_CREDENTIALS_FILE` **and the input itself as `RUN_SERVICE_ACCOUNT`**,
   and makes its Cloud Run calls through one function, `run_gcloud`. With `RUN_SERVICE_ACCOUNT` empty it is
   plain `gcloud`. With it set, it sets `CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE` to the file for that one
   command. Both values are needed: an empty path alone looks the same as "not set". If the account is set and
   the file is missing or empty, the step fails and never falls back to the other account:
   `::error::run_service_account is set but its credentials file is missing. Refusing to use service_account
   for a Cloud Run call.`
4. The [permission check](#the-check-before-any-write) runs.
5. The last step (`always()`) deletes the second credentials file. The auth action's own clean-up
   removes only the file it exported, so this one must be removed by us.

Both accounts must accept a login from this job: one job has one GitHub environment, so both logins
carry the same identity.

### The check before any write

Only with `run_service_account`, on a dry run too, and before a secret version is added. Run as
`run_service_account`, read-only:

| Checked | Permission | Where |
|---|---|---|
| the keep-set scan | `run.services.list`, `run.services.get`, `run.jobs.list`, `run.jobs.get`, `run.revisions.list`, `run.revisions.get` | the project |
| the roll | `run.services.update` | each service in `services_csv` |
| acting as the service's own account | `iam.serviceAccounts.actAs` | that account, read from the live service |
| reading the service's image again | `artifactregistry.repositories.downloadArtifacts` | the registry repository of each container's image, **in whatever project it is** |

The last two are there because a roll creates a new revision, and Cloud Run then checks the account
that asked for it. Google's public samples under `us-docker.pkg.dev/cloudrun/` are not checked. Images
outside Artifact Registry are not checked either, and neither are `gcr.io` hosts (`gcr.io`, `us.gcr.io`,
`eu.gcr.io`, `asia.gcr.io`): they can be Artifact Registry repositories, but the check does not map them.
Each such image is named in a `::notice::`, so the gap is visible and not silent:
`::notice::image <image> of service <name> is not checked: not an Artifact Registry host the check reads.`
If the account cannot read that image, the roll fails after the secret was written.

The check asks Google's `testIamPermissions`, and prints every gap before it stops. Nothing has been
written:

- `::error::run_service_account <account> lacks <permissions> on <resource>. Nothing was written.`
- `::error::could not check run_service_account <account> on <resource> (HTTP <code>). Nothing was written.`
- `::error::service <name> not found in <project>/<region>. Nothing was written.`

An answer that cannot be read is a failed read, never "nothing missing". Each of these gives the second line
above (`could not check`; the code reads `HTTP 000` when `curl` failed, and `HTTP 200, answer not readable`
for the two 200 cases), and the run stops with nothing written:

- `curl` itself fails (no connection, timeout): the code shown is `000`.
- HTTP 200 with an empty body, or with a body that is not a JSON object.
- The project read answers 200 without a `projectNumber`, for a service that names no account of its own.

Each call has a 30 second limit and is retried twice on a transient answer (408, 429, 5xx), so one hiccup
does not stop the run, and a hang cannot last to the job limit.

`services_csv` with no service name in it (for example `" , "`) stops the check:
`::error::services_csv holds no service name. Nothing was written.` With `bootstrap: true` (key pair only) it
is a `::warning::`, as the roll treats it.

Needs these APIs on in the project: Cloud Run, IAM, Cloud Resource Manager, Artifact Registry.

## Prefixed secret names: `secret_name_prefix`

> **Added in v8.2.0.** No earlier release has a prefix of any kind.

For a repo that holds two environments' secrets under different names. With
`secret_name_prefix: STAGE_`, the key list still holds the **bundle** names, and each is read from the
prefixed secret:

| `deploy/secret-keys.txt` | Secret read | Written in the bundle as |
|---|---|---|
| `DB_PASSWORD` | `STAGE_DB_PASSWORD` | `DB_PASSWORD` |

**Why.** A job that asks for a secret its environment does not hold silently gets the repository's or
organisation's secret of the same name
([what "environment source" means](sync-bundle-key-action.md#inputs-secrets-and-outputs)). So a
staging run with a missing `DB_PASSWORD` could ship production's. With the prefix it fails instead.

- The unprefixed secret is **never read**, not even to say that it exists.
- A missing prefixed secret stops the run by name, with nothing written:
  `::error::No secret for listed key(s): DB_PASSWORD (looked for STAGE_DB_PASSWORD).
  secret_name_prefix is set, so an unprefixed secret is never used. Refusing to build a partial
  payload.` Several missing keys are listed together, in the order of the key list:
  `DB_PASSWORD (looked for STAGE_DB_PASSWORD), REDIS_URL (looked for STAGE_REDIS_URL)`.
- Later checks (empty value, placeholder, too short) name the bundle key.
- The value must match `^[A-Z][A-Z0-9_]*_$` and must not start with `GITHUB_`:
  `::error::secret_name_prefix must be upper-case letters, digits and underscores, and end in an
  underscore (got '<value>').` GitHub stores secret names in upper case.
- It needs `payload_source: environment`. With `caller` the caller already names each secret itself, so
  the run is refused: `::error::secret_name_prefix needs payload_source: environment.`
- `remove_keys` always takes bundle names, without the prefix.
- Prefixes can overlap between runs: prefix `STAGE_` with the key `EU_DB`, and prefix `STAGE_EU_` with the key
  `DB`, both read the secret `STAGE_EU_DB`. Within one run two keys cannot collide. Keep the prefixes and
  key names of one repository from overlapping this way.
- It does not stop a repository- or organisation-level `STAGE_DB_PASSWORD` from being read. Keep the
  prefixed names in the environment only.

**Empty (the default) = today's behaviour, exactly.**

## Ordering contract

Superseded secret versions are disabled **only after every service has rolled
successfully**. If any roll fails, the job fails with the old version still
enabled, so no running service is left pointing at a disabled secret version.
Re-run after fixing the cause; the disable happens on the next green run.

## Merge and explicit removal

The sync is **merge-only** (v5.0.0). The new bundle is the current bundle overlaid with the
payload: every payload key is added or updated, and every other key already in the bundle is kept
byte-for-byte. A key leaves the bundle only when you name it in `remove_keys`. There is no `mode`
input and no `confirm_removed` input.

`remove_keys` (CSV, default empty) is the only way a key is removed. Names are trimmed (a newline also separates names), empty
entries are ignored, names are case-sensitive and each must match `^[A-Za-z_][A-Za-z0-9_]*$`.
Naming a key is the explicit confirmation, so no second input repeats it.

- A name that is also in the payload (or, with `payload_source: environment`, also listed in
  `secret_keys_file`) is **refused** as a contradiction: the same run cannot both write and remove
  a key. Nothing is written.
- A name that is not in the current bundle logs a `::warning::` naming it and is otherwise a no-op.
- An invalid name is refused and nothing is written.

The dry run prints `+added ~updated -removed` by **name only**, never a value, plus a count of
the kept keys that are unchanged. Because every revision pins its own bundle version, a wrong
removal is undone by rolling back to a revision that pins the earlier version.

`secret_keys_file` (default `deploy/secret-keys.txt`) has one job here, and only with
`payload_source: environment`: it names the keys to **read** from the job's environment secrets.
A listed key the job's secrets do not hold is still refused (the sync will not build a partial
payload). It does not describe the bundle's desired state and need not list keys that
[`rotate-signing-keypair`](rotate-signing-keypair.md) write: those stay in the bundle
because the sync never drops what it was not told to. With `payload_source: caller` the file is
not read by the sync.

An identical payload (every value equal to the current one, no removals) still adds a new
bundle version and rolls, exactly as before; the sync has no skip-if-unchanged step.

### Migrating from v4

- Drop `mode:` and `confirm_removed:` from every caller. The wrapper workflow no longer declares
  them, so a workflow caller that still passes one fails the call contract. The composite action
  keeps both as tombstone inputs that refuse any non-empty value, because a composite action only
  warns on an unknown `with:` key and the run would otherwise go green with the key not removed.
- A key you used to remove by deleting it from `secret_keys_file` must now be named in
  `remove_keys` (for example `remove_keys: OLD_API_KEY`). Deleting it from the file alone no longer
  removes it from the bundle.
- A caller on `mode: merge` only needs to drop that line: the behaviour is the same.
- A caller on the v4 default `replace` that never removed a key needs no `remove_keys`; the
  bundle simply stops being trimmed to the list.

## Version retention — the keep-set

The disable step never destroys; see [cleanup-secret-versions](cleanup-secret-versions.md) for
that. In v4 the versions kept ENABLED are the union of:

- the new version N+1;
- the version pinned by each of the **two newest revisions before the one just rolled**, per
  service (read only from volumes that a `volumeMount` actually uses; an orphan declared volume is
  ignored);
- the version pinned by **every revision that still takes traffic** (`status.traffic` percent > 0,
  or a 0% entry that carries a `tag`, which is served at its tag URL), however old, read **by
  name** (not out of a newest-50 revision list): after `rollback-service` `to_revision`, traffic stays pinned to the old revision
  until `gcloud run services update-traffic <svc> --to-latest`, so that revision's pin is live;
- the pin of every **Cloud Run Job** that mounts the bundle;
- all of the above are scanned across **every Service and Job in the project, in every region**
  that mounts the bundle secret, not only the ones in `services_csv` (which is scanned as well, in
  `gcp_region`). A pin is a secret volume item a `volumeMount` uses **or** an env var
  `valueFrom.secretKeyRef{name,key}`, the same two places `rollback-service` and
  `cleanup-secret-versions` read;
- the `keep_enabled_count` newest ENABLED versions, which is now a **floor**.

Everything else is disabled. Two revisions are kept so the previous revision stays a valid
rollback target: [`rollback-service`](rollback-service.md) refuses a target whose pinned version
is disabled.

### `keep_enabled_count`

With the floor semantics, `keep_enabled_count` still means "keep at least this many of the newest
ENABLED versions":

| Value | Effect |
|---|---|
| `1` (default) | only the version this run wrote stays ENABLED |
| `2` | the previous version stays ENABLED as a rollback target needing no re-enable |
| `0` | **rejected** — it would disable every version and leave `latest` unresolvable |

The newest version is never in the disable set. In v4 the services mount a numbered version, so
disabling a version that some retained revision pins would make that revision unstartable; the
keep-set above is what prevents it.

**Behaviour note for v3 callers.** At the default of `1` this was identical
to the previous single-version disable *whenever the secret carries no
pre-existing ENABLED tail* — which is the steady state these workflows
themselves maintain. If a tail does exist (a hand-added version, or one written
by `manage-config-secrets`), the first run now disables all of it and emits a
`::warning::` naming the count. That is reversible with `gcloud secrets versions
enable`; per [AGENTS.md §5](../AGENTS.md) dry-run both pins and compare before
upgrading if the secret has been written outside these workflows.

## Value safety

The payload is validated before any cloud call. Every refusal names the **key only**,
never the value.

Always on (these corrupted the bundle in v3.7.0):

- A key containing a newline, carriage return or NUL, or a value with an interior one, is refused (trailing newlines of a value are stripped, as in v3.7.0): a bundle
  line is `KEY=value` on one line.
- Values are written with their backslashes intact, on replace as well as append.
- A key is matched against the existing bundle as a literal string, never as a regex
  (`A.B` does not touch `AxB`).
- Appending to a bundle whose last line has no trailing newline adds one first, so the
  last existing line is not merged with the new key.

On by default since v4.0.0 (**`strict_values: true`**; it was `false` in v3.x, set `false`
explicitly to keep the v3 leniency while you fix the payload):

- Keys must match `^[A-Za-z_][A-Za-z0-9_]*$`.
- An empty or whitespace-only value, and a value that is wholly a placeholder (`-`,
  `changeme`, `change-me`, `placeholder`, `todo`, `tbd`, `dummy`, `example`, `xxx...`,
  `<...>`, `${...}`; case-insensitive, trimmed), is refused even with
  `min_value_length: 0`. A real value that merely contains one of these passes.

Secret values come only from GitHub secrets (see [PLATFORM.md](PLATFORM.md)); these
guards make this workflow safe to be the only path into the bundle.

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

**All three writers pin (v4).** The two rotators also roll onto `<bundle>:N+1` with the same
labels and apply the same keep-set. If only the sync pinned, the next key rotation would put every
service back on `:latest` and silently un-pin it. A test asserts the roll and keep-set step bodies
of the three workflows are identical.

## Deployer auth — per-service secrets (repos-secrets)

When the project runs [`repos-secrets`](repos-secrets.md) (F8), a service's blob is `<service>-env`
and its IAM policy has one writer, F8. The service repo's caller authenticates as **that
service's own deployer**: pass `service_account: <service>-deployer@<project>.iam.gserviceaccount.com`
(the repo's WIF link comes from F5) and `bundle_secret: <service>-env`. F8 grants that deployer the
secret-level roles the sync needs (permissions granted: read, add, disable, destroy and `describe`; the sync itself
only reads, adds, disables and describes), so nothing in this
workflow writes IAM and one repo owns each blob, which also removes the two-callers caveat above.
Values still come only from the owning repo's workflow, never by hand.

## Inputs / secrets

| Name | Kind | Default | Notes |
|---|---|---|---|
| `gcp_project` | input (req) | — | |
| `wif_provider` / `service_account` | input (req) | — | |
| `run_service_account` | input | `''` | **added in v8.2.0.** A second account for every Cloud Run call; `service_account` then only touches Secret Manager. Empty = one account, as today. See [Two logins](#two-logins-run_service_account) |
| `gcp_region` | input | `asia-southeast1` | region of the Cloud Run services |
| `bundle_secret` | input | `app-secrets` | |
| `mount_path` | input (req) | — | container path the bundle mounts at; must match the service's existing mount, e.g. `/secrets/app.env` (no default since v3.0.0) |
| `services_csv` | input (req) | — | comma-separated Cloud Run service names |
| `title` | input | `secrets` | label for the run summary |
| `dry_run` | input | `false` | validate + print the plan; write nothing |
| `min_value_length` | input | `8` | refuse the run if any payload value is shorter than this; `0` disables |
| `strict_values` | input | **`true`** (was `false`) | refuse non-env-name keys, empty/whitespace-only values and placeholders (even at `min_value_length: 0`) |
| `keep_enabled_count` | input | `'1'` | a **floor** under the [keep-set](#version-retention--the-keep-set): at least this many newest ENABLED versions stay; minimum `1` |
| `environment` | input | `''` | GitHub environment the job runs in (`environment: ${{ inputs.environment }}`). Empty = no environment, as in v3. When set, step S0 refuses an environment without a deployment branch policy |
| `payload_source` | input | `caller` | `caller` = the `payload_json` secret below. `environment` = read the keys named in `secret_keys_file` from the job's environment secrets. Does not work cross-org through this workflow; use the [action](sync-bundle-key-action.md) |
| `remove_keys` | input | `''` | CSV of key names to remove from the bundle; the only way a key leaves it. See [Merge and explicit removal](#merge-and-explicit-removal) |
| `secret_keys_file` | input | `deploy/secret-keys.txt` | committed key-name list in the caller's checkout; with `payload_source: environment` only, the names of keys to read from the job's secrets |
| `secret_name_prefix` | input | `''` | **added in v8.2.0.** Read each listed key from the secret `<prefix><KEY>`; an unprefixed secret is never read. Needs `payload_source: environment`. See [Prefixed secret names](#prefixed-secret-names-secret_name_prefix) |
| `pin_versions` | input | **`true`** | roll with `<bundle>:<N+1>` and the `jgd_env_version`/`jgd_run` labels instead of `:latest` |
| `require_branch_policy` | input | `true` | step S0; only meaningful with `environment` |
| `ping_datastores` / `datastore_env_file` / `ping_timeout_seconds` | input | `''` / `''` / `10` | opt-in datastore reachability gate before the new version is added. May ship in v4.0 or v4.1; either way it is not a breaking input |
| `payload_json` | **secret** (req unless `payload_source: environment`) | — | `{"DEST_KEY": "value", ...}` |

### `payload_source: environment` is UNPROVEN

> **`payload_source: caller` cannot read ENVIRONMENT secrets.** `payload_json` is evaluated in
> the CALLER job, and a job that calls a reusable workflow cannot declare `environment:` (GitHub:
> "The job that calls the reusable workflow can't use the `environment` keyword"). So
> `${{ secrets.X }}` there is the REPO or ORG secret `X`, or empty. Passing `environment: prod`
> as an input does not change that. If a repo-level copy of `X` also exists, the bundle silently
> gets that copy, which may be stale. Use `caller` only with repo- or org-level secrets.

**`payload_source: environment` through this reusable WORKFLOW does NOT work from a caller in
another organisation** (proven by two cross-org dry runs on 2026-10-21, PR #151). The callee job
did run in the caller's environment (step S0 passed), but refused with "No environment secret
for listed key(s): ...", both for a key held in the environment and for a key held only at repo
level. It fails closed and writes nothing. Why: GitHub gives a callee job the environment's value
only for a secret the caller PASSES ("The caller workflow must still pass the secret"; one not
passed "resolves to an empty string"), and `secrets: inherit` works within one organisation only.

**Use the composite action instead.** [`actions/sync-bundle-key`](sync-bundle-key-action.md)
runs as a step of the CALLER's own job, which declares `environment:`, so the environment's
secrets reach it as `secrets_json: ${{ toJSON(secrets) }}` with no organisation boundary in the
way. This workflow is now a thin wrapper that calls that same action, with the same inputs,
secret and outputs; the logic lives once, in the action's scripts. A cross-org caller needing
environment-level secrets copies the job template in
[sync-bundle-key-action.md](sync-bundle-key-action.md), including its `concurrency:` block.
The action was proven cross-org on 2026-10-21: an environment-only key reached it from a
consumer's `prod` environment job. Note what that run also showed: the job's `secrets` context
MERGES org, repo and environment secrets, so a listed key that is missing from the environment
is read silently from a repo- or org-level copy. Keep every listed key in the environment, and
delete same-named repo/org copies (sync-bundle-key-action.md, "Inputs").

The `actions: read` permission is required in the caller (step S0 reads the environment).

## Outputs

`old_version`, `new_version`, `services_rolled`.

## Required IAM

**With `run_service_account` set (added in v8.2.0)** the needs split in two. `service_account`: only the
two Secret Manager roles and `secretmanager.secrets.get` below. `run_service_account`: the Cloud Run
permissions below, plus `iam.serviceAccounts.actAs` on each service's own account and read access to
the registry repository its image is in ([the full list](#the-check-before-any-write)). The rest of this
section is the one-account form.

On `service_account`: `roles/secretmanager.secretVersionManager` and
`roles/secretmanager.secretAccessor` on `bundle_secret`, plus
`roles/run.developer` on the target services. The run also calls
`gcloud secrets describe`, which needs `secretmanager.secrets.get` on `bundle_secret`;
the two roles above are not documented to carry it, so grant a role that does (for
example `roles/secretmanager.viewer`; verify with `gcloud iam roles describe`).
The v4 keep-set also lists the project's services and jobs, each service's traffic and its revisions
(`gcloud run services list|describe`, `run revisions list`, `run jobs list|describe`).
`roles/run.developer` on the services does not cover the project-wide listings: the service
account also needs PROJECT-level `run.services.list`, `run.services.get`, `run.jobs.list`, `run.jobs.get`,
`run.revisions.list` and `run.revisions.get` (`services describe` runs on every service the
all-region listing returns, and `roles/run.developer` covers only the caller's own). A caller bound only on its own services gets
a 403 and the keep step fails, disabling nothing.

Where a deployer gets them: on the platform's per-service deployer path (a `<d>-deployer` created
by [repos-service-accounts](repos-service-accounts.md) and named in a `deployed_by` line of the
org's access-provisioning config), that repo's engine grants every SA named in a `deployed_by` line
a project-level, read-only custom role holding **exactly** those six permissions (owner ruling
2026-12-04, amended 2026-12-05 to add `run.services.get`; designed, not yet released there). Nothing in this repo grants it. Any other caller
grants the six itself, for example with project-level `roles/run.viewer` (a superset that includes
them) in addition to the service-level `roles/run.developer`. The keep-set is not narrowed to
the caller's own services instead: it is the safety net for an unlisted job that mounts the same
bundle. A listing failure, or an all-region listing that
reports a region "did not respond" (results "may be incomplete"), also stops the step before
anything is disabled.
The rotators' "roll back the new SM version on failure" step refuses to disable N+1 while any
live revision still pins it (a partial roll): it leaves N+1 ENABLED and fails the job. "Live" here
means a revision with traffic or a tag, the latest ready and latest created revisions, and the
service template itself, so a new revision that is ready but not yet taking traffic counts.

## Example caller

```yaml
name: Sync DB + Redis passwords
on:
  workflow_dispatch:
    inputs:
      dry_run:
        type: boolean
        default: true     # run the dry run first: it prints the +added ~updated -removed diff

permissions:
  contents: read
  id-token: write
  actions: read           # v4: step S0 reads the environment

jobs:
  sync:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/sync-bundle-key.yml@v8.10.0
    with:
      gcp_project: my-gcp-project
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_ROTATOR_SA }}
      services_csv: myapp-api,myapp-cron
      mount_path: /secrets/app.env
      environment: stage
      title: DB + Redis passwords
      dry_run: ${{ inputs.dry_run }}
    secrets:
      # Evaluated in THIS caller job: these are REPO/ORG secrets, never the `stage` environment's
      # (see "payload_source: environment is UNPROVEN" above).
      payload_json: |
        {"DB_PASSWORD": ${{ toJSON(secrets.DB_PASSWORD) }},
         "REDIS_PASSWORD": ${{ toJSON(secrets.REDIS_PASSWORD) }}}
```

`deploy/secret-keys.txt` in the same repo is not read with this (caller) source; it only matters with `payload_source: environment`, where it lists the keys to read:

```text
DB_PASSWORD
REDIS_PASSWORD
```

The same workflow rotates object-storage credentials — only the payload keys
change, and they are chosen entirely by the caller:

```yaml
    with:
      services_csv: myapp-api
      title: Object storage credentials
    secrets:
      payload_json: |
        {"FILE_STORAGE_ACCESS_KEY": ${{ toJSON(secrets.S3_ACCESS_KEY_ID) }},
         "FILE_STORAGE_SECRET_KEY": ${{ toJSON(secrets.S3_SECRET_ACCESS_KEY) }}}
```

## Trying the new inputs before the release

`run_service_account` and `secret_name_prefix` exist only in the action of the release that adds them. The
wrapper workflow calls the action by a pinned commit, and the pin moves only at release. So a branch or a
commit of the wrapper still calls the older action, which does not know these inputs and would ignore them
with only a warning: the single login would make every Cloud Run call, no check would run, and a secret
could be read from the unprefixed name.

To stop that, the wrapper has a first step that runs when either input is set and the workflow's own version
stamp is still `v8.1.0` (the release that does not have them):

`::error::run_service_account or secret_name_prefix is set, but this copy of the workflow still calls the action of v8.1.0, which does not have it. Use a release tag, or call the composite action by its commit. Nothing was done.`

It runs before any login. With both inputs empty the step is skipped. Release note: never trial these inputs
through the wrapper before the tag; call the composite action by its commit SHA.

## Notes

- Payload values must be JSON strings. Numbers and booleans are rejected up
  front rather than silently stringified into the bundle.
- Values are base64-encoded on the way through the shell, so shell metacharacters
  and backslashes survive intact (newlines are refused; see Value safety).
- The local copy of the bundle is removed in an `always()` step.

## Test cases for v8.2.0

In a new file, `tests/run_two_logins_tests.py`, shared with
[rotate-signing-keypair](rotate-signing-keypair.md#test-cases-for-v820). It runs the action's scripts against a
fake `gcloud` and `curl` that record, for every call, the command and the credentials file in force.

Two logins:

1. `run_service_account` empty: the recorded calls are the same as with v8.1.0's scripts, in the same order, and
   the second login, the check and the clean-up step are all skipped.
2. Set: every `gcloud run` call, the keep-set scan included, uses the second file; every `gcloud secrets` call
   uses none. Search all scripts of the action for a bare `gcloud run`: zero, and print how many files were read.
3. Set, and the credentials path is empty, or the file is missing: exit 1 with the message above, and no
   `gcloud run` call was made with the first login.
4. Each row of the check's table lacking its permission: exit 1 with its message, and no version was added.
5. Two gaps at once: two lines. An HTTP 403 or 500 from the check: `could not check`. A service that does not
   exist: `not found`.
6. An image in another project's registry: the check asks about *that* repository. An image outside Artifact
   Registry, and a sample under `us-docker.pkg.dev/cloudrun/`: not asked about.
7. A dry run performs the check too.
8. The second credentials file is gone after success, after a failed check and after a failed roll.
9. The wrapper workflow passes both new inputs on, and its other inputs are unchanged.
9a. The wrapper, with either new input set and the stamp `v8.1.0`: its first step fails with the message above,
    before any login. With the stamp at another version, or both inputs empty: the step does not stop the run.
9b. An answer that cannot be read stops the run with `could not check` and nothing written: `curl` exiting
    non-zero, HTTP 200 with an empty body, with a body that is not an object, and a project read without a
    `projectNumber`. `services_csv: " , "` stops with its message.
9c. Every `gcr.io` host image gets a notice and no registry call. A `cloudrun` project outside `us-docker` is
    still checked. Every container of a service is checked, one repository once per project, location and
    name. The actAs check runs for every service. A bearer token is never on `curl`'s command line.

Prefix:

10. Empty: the payload built is the same as v8.1.0's, from the same secrets.
11. `STAGE_` with the prefixed secret present: the bundle gets the unprefixed name.
12. The prefixed secret is missing and the unprefixed one exists: exit 1; the unprefixed *value* appears nowhere,
    and the message does not say that such a secret exists.
13. Two missing keys: both listed, in the order of the key list.
14. `stage_`, `STAGE` and `GITHUB_`: refused with the message. With `payload_source: caller`: refused.
15. `remove_keys: DB_PASSWORD` with a prefix set: removes `DB_PASSWORD`.
