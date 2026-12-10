# repos-settings

Feature **F3** of [repos as code](repos-register.md): compare each registered repo's description,
visibility, default branch and `settings` with live. Reusable workflow `repos-settings.yml`; the
decision is `scripts/repos_plan.py --feature settings`.

## What it does

| Plan entry | Meaning | Applied by |
|---|---|---|
| `update-repo{field, from, to}` | one differing field (enforce) | `PATCH repos/<org>/<repo>` with `{field: to}` (for `secret_scanning`, the nested `security_and_analysis` body) |
| `drift{would: update-repo, ...}` | the same, in report mode | nothing |
| `in-sync` | nothing differs | nothing |
| `skip` | the repo does not exist | nothing |
| `unsupported{key: secret_scanning, reason}` | cannot-verify: the live repo did not return `security_and_analysis` or one of its `status` fields | nothing |

Not yet observed live: that the report token receives `security_and_analysis`, and that GitHub refuses the PATCH on a private repo without the licence. The first live run proves both; until then treat them as expected, not confirmed.

**`settings.secret_scanning`** (boolean) drives secret scanning and push protection together; absent,
it is wanted `true` on a live public repo and ignored (no opinion) on a private or internal one; an explicit value in the register is compared on any visibility. An explicit `true` on a
private repo needs a paid GitHub Advanced Security / Secret Protection licence, and the apply then
fails loudly. When the live repo does not return `security_and_analysis`, or either of its two `status` fields, the plan holds
`unsupported{key: secret_scanning, reason: "cannot-verify: ..."}`, never drift or an update. The apply
PATCHes `{security_and_analysis: {secret_scanning: {status}, secret_scanning_push_protection: {status}}}`
with the same `administration:write` token as the other fields. See [repos-register.md](repos-register.md).

Only keys the register states are compared (the one exception is `secret_scanning`, which is wanted `true` on a live public repo when the register omits it, see above): `description`, `visibility`, `default_branch` (a repo's
own value, else `defaults`) and the boolean `settings` keys of the contract (a repo's `settings`
merged over `defaults.settings`; other keys are ignored). **Visibility is never written**, in
either direction: a difference is reported as `drift{would: update-repo, field: visibility}` in
both modes (a human changes it in GitHub; making a public repo private cannot be undone), and
`public` in the register is refused as a validation error. A `default_branch` that does not exist in the repo
is reported by the API error, never created. Repos not in the register get no action.

## Modes and tokens

Mode per repo is the repo's `mode`, else `defaults.mode`, else `report`. A **read** token
(`administration:read` + `metadata:read`, still read-only: the merge-setting fields may need the
former) is always minted; a **write** token (`administration:write`, `metadata:read`)
only when the plan holds a write action.

**Write token scope.** A step computes the plan's write targets (the repos with `update-repo` actions,
comma separated) and the write token is minted with `repositories:` set to exactly that list, so it
cannot touch any other repo. With no write targets no write token is minted and nothing is applied
(an empty `repositories:` would grant every repo). See [repos-register.md](repos-register.md) section 9.

## Inputs

| Input | Required | Default | Meaning |
|---|---|---|---|
| `register` | no | `repos.yaml` | Plain relative path of the register |
| `client-id` | no | | The GitHub App's Client ID (not secret; not the numeric App ID), e.g. `vars.RELEASE_APP_CLIENT_ID` |
| `environment` | no | `repo-admin` | Must be `repo-admin`; holds the secret |

Secrets: `REPO_ADMIN_APP_KEY` (optional) and `github-token` (optional). The job refuses to start unless the
environment is `repo-admin` and the ref is `refs/heads/main`. The job summary lists every repo
examined with the count; enforce stops at the first failed write.
See [section 9 of the contract](repos-register.md#9-the-repo-admin-environment).

Credentials: pass the App (`client-id` plus the secret `REPO_ADMIN_APP_KEY`, by name) OR the
secret `github-token`, never both. All three are optional; the guard step refuses a call that
gets neither, both, or half the App, before any token is minted. It prints one of:

- `pass the App or github-token, not both`
- `no credentials: pass the App (client-id and its private key) or github-token`
- `App incomplete: missing client-id`
- `App incomplete: missing private key`

In token mode the one caller token is present in `report` runs too (App mode mints a read-only
token there), and this workflow never mints or revokes it: its scope and lifetime are the caller's
responsibility.

## Caller

```yaml
jobs:
  settings:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-settings.yml@vX.Y.Z
    with:
      register: repos.yaml
      client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
    secrets:
      REPO_ADMIN_APP_KEY: ${{ secrets.RELEASE_APP_KEY }}
```

Token mode (no App): drop `client-id` and the key, pass one token instead.

```yaml
jobs:
  settings:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-settings.yml@vX.Y.Z
    with:
      register: repos.yaml
    secrets:
      github-token: ${{ secrets.REPO_ADMIN_TOKEN }}
```
