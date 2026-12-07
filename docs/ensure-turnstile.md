# ensure-turnstile

> **Spec — not yet released.** Design of record (2026-12-04) for `ensure-turnstile.yml`, which
> does not exist yet. Generalised from one consumer's app-local workflow (consumer A); the builder
> writes red tests from "Test cases", then the workflow.

Create (once) the Cloudflare Turnstile widget of one environment, then hand its two halves to
the repos that need them, **inside GitHub Environment `<env>` only**:

- the widget **secret** → secret `<secret_name>` in Environment `<env>` of `<secret_repo>` (the
  backend that verifies tokens);
- the public **site key** → variable `<sitekey_variable>` in Environment `<env>` of
  `<sitekey_repo>` (the frontend that renders the widget).

Step 7 of [env-up](env-up.md); also callable alone. Every value comes from inputs: the workflow
knows no app, domain, repo or widget name.

## What it does

| State found | `dry_run: false` | `dry_run: true` |
|---|---|---|
| no widget named `<widget_name>` | **create** it (`mode`, `domains`), write the secret and the site key | `would create`, nothing written |
| widget exists, `rotate_secret: false`, `<secret_name>` present in Environment `<env>` | secret left alone; site key written **only if** the live variable differs or is missing | `would write site key` or `unchanged` (read with the dry run's read-only token, see "Secrets") |
| widget exists, `rotate_secret: false`, `<secret_name>` **absent** in Environment `<env>` | refuse, exit 1: "Cloudflare returns a widget secret only at create and rotate: re-run with `rotate_secret: true`" | same refusal |
| widget exists, `rotate_secret: true` | **rotate** (`invalidate_immediately: false`, old secret valid 2 h), write the new secret, site key as above | `would rotate` |
| more than one widget named `<widget_name>` | refuse, exit 1: "delete the duplicates in the Cloudflare dashboard" | same |
| widget's domains do not include every `<domains>` entry | `::warning::`, never edited | same |

**On an environment that is already up, a run writes nothing** (no Cloudflare `POST`, no
`gh secret set`, no `gh variable set`), and the summary says `unchanged`.

API (as the consumer's workflow uses it; that file records it was checked against Cloudflare's
published OpenAPI schema on 2026-10-18; not re-checked here):
`GET /accounts/{id}/challenges/widgets` (paginated, no secret in the answer),
`POST /accounts/{id}/challenges/widgets` (answer carries `secret`),
`POST /accounts/{id}/challenges/widgets/{sitekey}/rotate_secret`.

## Design decisions

**T1. Environment-scoped writes only, for every `env`.** The workflow never writes a repo-level
secret or variable, and treats no environment name as special (`prod` included). Consumer A's
app-local version writes prod's site key as a **repo-level** variable; a consumer that needs that
keeps its app-local prod path or moves the read into its prod Environment. That is a deliberate
change from the app-local version.

**T2. "Environment-only names" are enforced, not assumed.** A job in Environment `<env>` that lacks
a name reads the **repo-level** value of the same name, silently. That is how a stage build could
pick up prod's site key, which is why the consumer's stage key has a stage-only name. The
generalised rule: before any write, the workflow refuses (exit 1) when `<secret_name>` exists as a
**repo-level** secret on `<secret_repo>`, or `<sitekey_variable>` exists as a **repo-level** variable
on `<sitekey_repo>`: "a repo-level `<name>` exists; a job in `<env>` that lacks it would read that
value: choose a name used only in Environments". An **organization-level** secret or variable of
the same name that is visible to that repo is the same silent fallback (precedence is Environment,
then repository, then organization; GitHub's documented order, not re-fetched here), so it is
refused the same way: read with `GET /repos/{o}/{r}/actions/organization-secrets` and
`GET /repos/{o}/{r}/actions/organization-variables` (the org-level names that repo can see). The
caller picks the name; the workflow only proves no fallback exists. No naming convention is
introduced.

This departs from the plan of record's test wording, "writes only to Environment `stage`, under
the stage-only secret names": the guarantee those names were for (a stage job can never read
prod's value) is proved here directly, by the no-fallback check, so one name such as
`TURNSTILE_SECRET` may be used in every Environment.

**T3. It never creates an Environment.** F9 ([repos-environments](repos-environments.md)) is the
one writer of Environments. A missing Environment `<env>` on either repo is a refusal naming F9.
The App token still carries `environments: write`: that permission is what writes a secret or
variable **inside** an existing Environment. This repo's own
[distribute-env-secrets](distribute-env-secrets.md) writes Environment secrets with a token minted
with exactly `permission-environments: write` (plus read-only `actions` and `metadata`;
`distribute-env-secrets.yml`, "Mint App token"), and its doc states the token "needs
`Environments: write`". The workflow never calls the create-environment endpoint, which is the
T3 guarantee; a test asserts that (case 7).

**T4. Compare before write.** The app-local version rewrites the site key on every run. This one
reads it first (`gh variable get <name> --env <env> --repo <o>/<sitekey_repo>`) and writes only on a
difference, so an idempotent run is also a zero-write run.

**T5. Secret handling, unchanged from the app-local version.** The widget secret is masked the
moment it is parsed, travels by `env` and stdin (never argv), is never written to the summary or
to a file that outlives the step, and the Cloudflare bearer reaches `curl` as a config on stdin.
A failed write right after a create names the recovery: re-run with `rotate_secret: true`.

## Inputs

| Input | Required | Default | Meaning |
|---|---|---|---|
| `env` | yes | | the GitHub Environment written to, on both repos |
| `widget_name` | yes | | the widget's unique name in the Cloudflare account |
| `domains` | yes | | space-separated hostnames the widget serves |
| `widget_mode` | no | `managed` | Turnstile widget mode on create |
| `secret_repo` | yes | | repo (in the caller's org) whose Environment gets the secret |
| `secret_name` | no | `TURNSTILE_SECRET` | its secret name (T2 applies) |
| `sitekey_repo` | yes | | repo whose Environment gets the site key |
| `sitekey_variable` | yes | | its variable name (T2 applies; no default, the caller chooses) |
| `cloudflare_account_id` | yes | | Cloudflare account id (not secret) |
| `rotate_secret` | no | `false` | rotate an existing widget's secret and rewrite it |
| `dry_run` | no | `true` | list and print the plan, running every read and preflight (T2, T3, T4) with a **read-only** App token; nothing is written. [env-up](env-up.md) always passes `dry_run: false` |
| `client_id` | no | `''` | automation App client id (App mode) |
| `environment` | no | `repo-admin` | the caller environment holding the App key; the write refuses unless on `main` |

## Secrets

| Secret | Required | Meaning |
|---|---|---|
| `cf_turnstile_token` | yes | a Cloudflare token with Turnstile Sites Write only, minted by the access side into the root repo; read at run time, never cached |
| `app_key` | with `client_id` | the App's private key, passed by name |
| `github-token` | instead of the App | a token instead of the App; exactly one credential mode, as F9 |

One App token is minted per run, with `owner: <caller's org>` and
`repositories: <secret_repo>,<sitekey_repo>`, and nothing else beyond these permissions:

| Run | Permissions | Used for |
|---|---|---|
| `dry_run: false` | `environments: write`, `actions: read`, `secrets: read`, `actions-variables: read` | Environment secret and variable writes (T3); the Environment-exists check (T3); repo- and org-level name listing (T2); reading the live site key (T4) |
| `dry_run: true` | `environments: read`, `actions: read`, `secrets: read`, `actions-variables: read` | the same reads, so the dry-run column of "What it does" is real; no write is possible |

Which permission serves which call (GitHub's `server-to-server-permissions.json`, read 2026-12-07):

| Call | Permission |
|---|---|
| `GET repos/{o}/{r}/environments/<env>` (T3 preflight) | **Actions: read** only; `environments` does not serve it |
| repo- and org-level secret listings (T2) | Secrets: read |
| repo- and org-level variable listings (T2) | Variables: read (token key `actions_variables`) |
| Environment secret list, public key, variable get (T4) | Environments: read |
| Environment secret and variable writes | Environments: write |

`actions-variables` is not a declared input of `create-github-app-token`, so the runner warns
"Unexpected input(s)". The action still forwards it: it turns every `INPUT_PERMISSION-*` variable
into a token permission (`lib/get-permissions-from-inputs.js`), so the warning is expected.

The dry run mints a read token for the same reason F9's `report` mode does
([repos-register.md §9](repos-register.md#f9-environments-credential)): `GITHUB_TOKEN` reaches only
the calling repo, and the preflights read two other repos.

**App prerequisite (INFERRED, the builder confirms).** The token can carry only permissions the
installed App holds. The org's automation App holds `Environments: write` by ruling Q2
([distribute-env-secrets](distribute-env-secrets.md#credential)). Whether it also holds
`Actions: read`, `Secrets: read` and `Variables: read` is not recorded in this repo; the per-call
table above is read from GitHub's permission data. If the App lacks one, the mint step fails before any read or write; adding
it is an owner-side App settings change (UI only), as for Q1/Q2.

## After a secret write

A new or rotated secret is in Environment `<env>`, not yet in the backend's `<d>-env` bundle. The
summary says so and names the next step: run the backend's `sync-bundle-key` caller for `<env>`
(as `<d>-deployer`) within the 2 h overlap window after a rotation.

## Test cases

Step-body tests (`tests/run_*.py` style, in `make step-bodies`): extract the preflight and the
ensure step bodies from `ensure-turnstile.yml`, run them with stub `curl` (answers Cloudflare from a
per-test table, logs method and URL, never the body) and stub `gh` (logs argv and stdin length,
answers environment, list and get calls). Each case is first seen failing.

1. `env: stage`, no widget → one Cloudflare `POST .../challenges/widgets`; then exactly
   `gh secret set <secret_name> --env stage --repo <o>/<secret_repo>` and
   `gh variable set <sitekey_variable> --env stage --repo <o>/<sitekey_repo>`; **no** `gh secret set`
   or `gh variable set` without `--env stage` anywhere in the log.
2. `env: stage`, widget exists, secret name present, live site key equal → zero Cloudflare `POST`,
   zero `gh ... set`; summary `unchanged` (idempotence).
3. Widget exists, site key differs → only `gh variable set ... --env stage`; no secret write.
4. Widget exists, secret name absent in Environment `stage`, `rotate_secret: false` → exit 1 naming
   `rotate_secret: true`; no write.
5. `rotate_secret: true` → one `POST .../rotate_secret` with `invalidate_immediately: false`, one
   `gh secret set ... --env stage`.
6. A repo-level secret `<secret_name>` exists on `<secret_repo>` → exit 1 (T2) before any Cloudflare
   call; same for a repo-level `<sitekey_variable>` on `<sitekey_repo>`; same again for an
   org-level secret or variable of that name visible to the repo.
7. Environment `stage` missing on either repo → exit 1 naming F9; no Cloudflare `POST`; no `gh`
   call to the create-environment endpoint (`-X PUT .../environments/<name>`) in any case.
8. Two widgets with `<widget_name>` → exit 1 "delete the duplicates"; no write.
9. `dry_run: true` → the preflights (T2, T3) and the site-key read run and can refuse exactly as
   in cases 4, 6 and 7; no Cloudflare `POST`, no `gh ... set`; summary `would ...`. Structural: the
   dry-run mint requests only `read` permissions and the write mint runs only when `dry_run` is
   false.
10. The secret value (a marker string in the stub's create answer) never appears in stdout, stderr,
    the summary file or any `gh`/`curl` argv; it reaches `gh secret set` on stdin only.
11. Pagination: 50 widgets on page 1 and the match on page 2 → found, no create.
12. Cloudflare answers HTTP 200 with `success: false` → exit 1 with the error list, not the body.
13. Structural: the file names no repo, domain, widget or org literal; the App token requests
    exactly the permissions of the table in "Secrets" (no `administration`, no `secrets: write`).
