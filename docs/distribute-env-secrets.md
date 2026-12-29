# distribute-env-secrets

Copy a secret that the project repo holds into the **environment** of one or more service repos,
or, when a row asks for it, as a **repository secret**. Environment secrets are the default.
Runs in the project repo (`<org>/project`) only. It never creates a repo or an environment, never
prints a value, and fails loudly on an empty source or a missing target.

```yaml
uses: Just-Git-Dev/reusable-workflows/.github/workflows/distribute-env-secrets.yml@v8.8.2
```

## When to use it, and when not

Use it only for a secret that **several repos need the same value of** (for example a storage key
pair read by two services). The project repo holds the one source copy and this workflow copies it
out.

Do **not** use it for a secret only one service uses. That service's repo owns it: it is set by
hand in that repo's environment, and listed in that repo's `deploy/secret-keys.txt`. Copying such a
secret through the project repo only adds one more stale copy and one more hop where a value can
arrive empty. The mapping lists what is copied, not every secret.

The flow is top-down: the project repo writes into service repos; a service repo never writes up.
A rotation updates the source in the project repo first, then runs this workflow, then the service
repo's bundle sync picks the new value up.

## Repository secrets

A repository secret is asked for per row with `scope: repository`; nothing else turns it on. A
public or archived target is refused.

Acceptable only when all hold; the workflow checks only the last, the consumer's review the rest:

- the credential is narrow: it reads one shared library and nothing else (for an App key: Contents read + Metadata read, installed only on the library repos), and writes nothing;
- everyone with write access to the target repo may hold it: a repository secret has no branch rule and no reviewer gate;
- no job relies on the name being absent outside an Environment (the silent-fallback case);
- the target repo is private.

Not acceptable: deploy credentials, cloud keys, tokens that write, database passwords, anything environment-specific. Those stay Environment secrets, the default.

## When the targets already hold a hand-set secret

The first real run replaces every one of them, and GitHub cannot read an old value back. The workflow enforces none of the steps below: `only_repo` makes a pilot possible, it does not require one.

1. Before any write, prove the source key itself: in a job that names the source Environment, mint a token with it and read the shared library. Red here means the source is wrong; nothing has been overwritten yet.
2. Confirm every target uses the same App client id for this key. A target that mints with another App would break under this key.
3. Dry run over all targets. Expect `would overwrite ..., last updated <date>` for each; a `would create` means that repo's hand-set secret has another name: stop and look. A green dry run does not prove the writer App can write (it holds a read-only token).
4. Real run with `only_repo: <pilot>`, then run that repo's CI job that uses the key. Green there is the only proof of the value.
5. If the pilot is red: stop. Generate a new private key on the App that repo uses and set it there by hand, from a file on stdin (`gh secret set <name> -R <org>/<repo> < key.pem`). The old value cannot be recovered.
6. Real run without `only_repo`. Delete the App's old private key only after every target has had a green run. An App may hold up to 25 private keys at once (GitHub docs), so old and new work side by side meanwhile.

The source Environment's branch policy must allow `main`: the job names the Environment and runs from `refs/heads/main` only.

## What it does not do

- It never deletes. A row removed from the mapping leaves the secret in the repo and nothing reports
  it (`gh secret list -R <org>/<repo>`, `gh secret delete <name> -R <org>/<repo>`); the pull request
  that removes a row names who deletes.
- It does not look for an Environment secret of the same name
  (`gh secret list --env <env> -R <org>/<repo>`).
- No Dependabot, Codespaces or organisation secrets.
- A repo outside the App's installation fails the token mint for the whole run, and the error does
  not name it.
- Above about 80 repository targets a run may stop part-way on GitHub's secondary rate limit; a
  re-run completes it.
- `gh` trims trailing line ends, so a stored key has no final newline.
- A name written here as a repository secret makes [ensure-turnstile](ensure-turnstile.md) refuse
  that name in that repo.

## The mapping file

`mapping_file` (default `.github/distribute-env-secrets.yaml`), committed in the project repo:

```yaml
distribute:
  - {source: R2_ACCESS_KEY_ID,     repo: api, environment: prod, name: R2_ACCESS_KEY_ID}
  - {source: R2_SECRET_ACCESS_KEY, repo: api, environment: prod, name: R2_SECRET_ACCESS_KEY}
  - {source: LIB_READER_KEY, repo: service-a, scope: repository, name: LIB_READER_KEY}
```

There are two row forms, and one file may hold both.

- An **Environment row** has exactly `source`, `repo`, `environment`, `name`. `environment` is that
  repo's environment. The triple `repo` / `environment` / `name` must be unique in the file.
- A **repository row** has exactly `source`, `repo`, `scope`, `name`, with `scope: repository`. A row
  never has both `scope` and `environment`. `name` holds letters, digits and underscore only, and
  must not start with a digit or with `GITHUB_`. `repo` is a bare repository name in this
  organisation. The pair `repo` / `name` must be unique among repository rows, ignoring case.

`source` is the name of a secret in the project repo, `repo` a service repo of the same org and
`name` the secret name to write there. A duplicate refuses the whole run. The same repo and name may
appear in both kinds; the run warns about it, because jobs that name the environment read the
Environment secret, not the repository one. The file holds names only, never values.

## Inputs / secrets

| Name | Kind | Default | Notes |
|---|---|---|---|
| `mapping_file` | input | `.github/distribute-env-secrets.yaml` | see above |
| `environment` | input | `repo-admin` | the project repo's environment the job runs in (holds the App key); `main` only |
| `client_id` | input | `''` | the Client ID (not the numeric App ID) of the GitHub App that writes the secrets; App mode |
| `dry_run` | input | `true` | print what would be written; write nothing |
| `only` | input | `''` | optional: distribute only this `source` |
| `only_repo` | input | `''` | optional: distribute only to this repo; when `only` is also set, both must match |
| `app_key` | secret | — | the App private key, passed by name; App mode (with `client_id`) |
| `github-token` | secret | — | token mode: a caller token used instead of the App; never together with the App |
| `sources_json` | secret (req) | — | the source secrets as a JSON object; the caller passes `${{ toJSON(secrets) }}` |
| `source_value` | secret | — | the value of the one selected source, passed by name; then `sources_json` must be `{}` |

### Where the source lives

`sources_json: ${{ toJSON(secrets) }}` is written in a job that cannot name an Environment. GitHub
documents that a secret held only in an Environment reaches the called job when it is passed by
name, and says nothing about `toJSON(secrets)`. So a source held at repository or organisation level
goes through `sources_json` as before. A source held only in the job's Environment is passed as
`source_value: ${{ secrets.<NAME> }}` with `sources_json: '{}'`, one source per run (select it with
`only` when the mapping holds several). A source that does not arrive fails the run with `empty or
absent source value(s)` and nothing is written. This limit also applies to today's callers of
`sources_json`.

One case does not fail: if the Environment lacks the source but a repository or organisation secret
has the same name, that copy is used without an error. Keep no second copy under that name.

## What it does

1. Validates the mapping (keys, types, names, uniqueness).
2. Refuses the run if the job is not in the configured environment or `github.ref` is not
   `refs/heads/main`.
3. Refuses an **empty** source value (same rule as `strict_values` in
   [sync-bundle-key](sync-bundle-key.md)); for a repository row a whitespace-only value is refused too.
4. In App mode, mints one App installation token per kind of row, each narrowed to that kind's target
   repos: for Environment rows with `environments: write`, `actions: read` and `metadata: read`; for
   repository rows with `secrets: write` (`secrets: read` in a dry run) and `metadata: read`.
5. For each Environment target, `GET` the environment. A `404` fails the run: `missing environment
   <repo>/<env>; run repos-environments first`. This workflow **never creates** an environment;
   [repos-environments](repos-environments.md) does, with its branch rule, before any secret is
   distributed into it.
6. For each repository target, checks that the repo can be read and is neither public nor archived,
   and reads the secret's `updated_at`. Every refused target is listed and nothing is written. The
   plan says `create` or `overwrite` (with the old date) for each.
7. Writes with `gh secret set <name> --env <env> --repo <org>/<repo>`, or for a repository row
   `gh secret set <name> --app actions --repo <org>/<repo>`; the value goes on stdin, never in argv.
   Writing the same value again is idempotent.
8. After each repository write, reads the secret back (up to 5 reads, 3 s apart) until `updated_at`
   has moved. This proves that the name exists and was updated. It does not prove the value: GitHub
   never returns one.
9. Summarises names and targets, never values, and reports how many targets it examined. Zero
   targets fails the run. With repository rows the summary ends by saying what the read-back checked
   and that Environment secrets of the same name were not checked.

A dry run of repository rows holds a read-only token (`secrets: read`), so a green dry run does not
prove that the App can write.

`dry_run` is `true` by default: a first run prints the plan and writes nothing. Set it to `false`
to write.

## Credential modes (v6)

Pass **one** of two credentials; the first step of the job refuses anything else, before any token is
minted. Each message is printed as an `::error::` line, checked in this order:

| You pass | Result |
|---|---|
| any App field **and** `github-token` | `pass the App or github-token, not both` |
| nothing | `no credentials: pass the App (client-id and its private key) or github-token` |
| `app_key` without `client_id` | `App incomplete: missing client-id` |
| `client_id` without `app_key` | `App incomplete: missing private key` |
| `client_id` + `app_key` | **App mode**: a short-lived installation token narrowed as described here |
| `github-token` only | **Token mode**: that secret is used as given |

`client_id` is the App's **Client ID** (alphanumeric, shown on the App's settings page), **not** the
numeric App ID. In token mode nothing is minted, narrowed or revoked by this workflow: the token's
scope is the caller's responsibility, and App mode stays the least-privilege option.

## Credential

In App mode the token needs `Environments: write` on the target repos, not `Administration`.

**Ruling Q2 (owner, 2026-10-21):** the token comes from the org's automation App (`<org>-automation`, formerly the release App), which gains
`Environments: write` for this workflow (the same App also holds `Administration: write` for
[repos-environments](repos-environments.md)). The access-provisioning distributor App is not
used: it runs from a different repo and is not available to a project-repo job. Dry runs need no
write permission.

Ruling Q2 covers Environment rows. Repository rows need the App's repository permissions
`Secrets: read and write` and `Metadata: read`, nothing else. One run uses one App, so two Apps mean
two mapping files and two caller jobs.

## Copy-paste

```yaml
name: distribute
on:
  workflow_dispatch:
    inputs:
      dry_run: { type: boolean, default: true }

permissions:
  contents: read

jobs:
  distribute:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/distribute-env-secrets.yml@v8.8.2
    with:
      client_id: ${{ vars.RELEASE_APP_CLIENT_ID }}
      dry_run: ${{ inputs.dry_run }}
    secrets:
      app_key: ${{ secrets.RELEASE_APP_KEY }}
      sources_json: ${{ toJSON(secrets) }}
```

A second caller, for repository rows whose source is held only in an Environment. `only_repo` and
`source_value` need the first release after v8.8.2 (not released yet): the tag in this snippet has
neither. Its mapping file, `.github/distribute-repository-secrets.yaml`, holds repository rows with
one source:

```yaml
distribute:
  - {source: LIB_READER_KEY, repo: service-a, scope: repository, name: LIB_READER_KEY}
  - {source: LIB_READER_KEY, repo: service-b, scope: repository, name: LIB_READER_KEY}
```

```yaml
name: distribute-repository-secrets
on:
  workflow_dispatch:
    inputs:
      dry_run: { type: boolean, default: true }
      only_repo: { type: string, default: '' }

permissions:
  contents: read

jobs:
  distribute:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/distribute-env-secrets.yml@v8.8.2
    with:
      mapping_file: .github/distribute-repository-secrets.yaml
      environment: secrets-writer
      client_id: ${{ vars.SECRETS_WRITER_APP_CLIENT_ID }}
      dry_run: ${{ inputs.dry_run }}
      only_repo: ${{ inputs.only_repo }}
    secrets:
      app_key: ${{ secrets.SECRETS_WRITER_APP_KEY }}
      source_value: ${{ secrets.LIB_READER_KEY }}
      sources_json: '{}'
```

The called workflow's job names the Environment (the caller's job cannot). The writer App's key and
the source both live in that Environment, and both are passed by name.
