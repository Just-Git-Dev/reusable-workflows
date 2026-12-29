# Platform handbook — using these reusable workflows

How to run an app repo on the GCP (Cloud Run + GKE) + Postgres + Cloudflare platform these
workflows serve: the **access** your repo is granted, the **ops workflows** you call, and how
they connect end-to-end. Start here, then follow the links into each workflow's `docs/<name>.md`.

> **Audience:** maintainers wiring up CI, deploys, secret rotation, backups, alerts, and
> cross-repo access for an app repo.

> **Coming from v3?** v4.0.0 (released) flipped the pinning and `strict_values`
> defaults (v5.0.0 then made `sync-bundle-key` merge-only) and added env-file deploys; see [runtime-config](runtime-config.md) and
> [MIGRATION-v4](MIGRATION-v4.md). The new workflows in the catalog shipped in the same v4.0.0 release
> (owner ruling 2026-10-21; no v3.10.0).

---

## 1. Two kinds of thing you use

| | What | Where it comes from |
|---|---|---|
| **Access / identity** | Keyless GCP auth (WIF), Cloudflare deploy tokens, cross-repo read keys | Your org's **access-provisioning repo** (private, config-driven) — see [§4](#4-access-youre-granted-prerequisites) |
| **Ops bodies** | CI, build/deploy, promote, rotate, backup, cleanup, alerts | **This repo** — `workflow_call` bodies you invoke with `uses:` ([§5](#5-workflow-catalog)) |
| **Your resources** | APIs, secrets, pub/sub, alert *policies*, the services themselves | **Your app repo**, operated with the access above |

**The split:** access is granted centrally; you own your resources; these workflows are the
shared *ops bodies* you run against them. Nothing here bakes in a project value — every
project-specific input is a `workflow_call` input, and every secret is passed at call time.

**Secret values have one source: your app repo's GitHub Actions secrets.** Every key in a
Secret Manager secret, including each line of an env blob (`DATABASE_URL`, `REDIS_URL`, …), is
written by a workflow (`sync-bundle-key` / `manage-config-secrets`) from a GitHub secret, or is generated inside a rotate-* workflow (generated keys are allowed, owner 2026-10-20). No one
writes Secret Manager by hand: no console edits, no `gcloud secrets versions add`. A key with no
GitHub secret behind it is a defect, because the next person to rotate it can't know where its
value came from. To change a value, update the GitHub secret, then run the sync.

```mermaid
flowchart TB
  access["ACCESS (granted centrally):<br/>WIF identity · CF token · cross-repo read key"]
  app["YOUR APP REPO<br/>owns resources + triggers"]
  ops["THESE REUSABLE WORKFLOWS<br/>CI · deploy · promote · rotate · backup · alerts"]
  access == "credentials/identity" ==> app
  app == "uses:" ==> ops
  ops == "acts on GCP/GKE/CF as the granted identity" ==> app
```

---

## 2. End-to-end lifecycle

```mermaid
flowchart LR
  A["Access onboarded<br/>(§4)"] --> B["CI on PR<br/>ci-go / ci-node"]
  B --> C["Build once → STAGE<br/>deploy-cloud-run / deploy-gke-service"]
  C --> D["Promote by retag → PROD<br/>promote-image"]
  D --> E["Operate: rotate · backup · cleanup · alerts"]
  D -. incident .-> F["Fast rollback<br/>rollback-service"]
  F -. permanent fix .-> C
```

1. **Access onboarded** — a WIF foothold + a releaser SA with the roles your deploys need (§4).
2. **CI** — `ci-go` / `ci-node` on every PR (a repo with no PRs: in its tag gate; see "When CI runs" below).
3. **Build once → stage** — `deploy-cloud-run` / `deploy-gke-service` builds `image:<sha>`, rolls stage.
4. **Promote → prod** — `promote-image` **retags** the stage-proven digest to `:vX.Y.Z` and rolls. No rebuild — prod runs the identical bytes stage tested.
5. **Operate** — rotate secrets/keys, back up Postgres, sweep old images, apply alerts.
6. **Rollback** — `rollback-service` is the out-of-band incident bridge; the permanent fix is `git revert` → new linear tag through the promote path.

**When CI runs.** Tests and image builds do not run on every push to `main`. In a repo that works
through pull requests, hygiene, static and unit checks run on the pull request (and on
`workflow_dispatch`); in a repo that pushes straight to `main`, they run in the gate a version
tag starts. Cutting a tag `vX.Y.Z` builds the image once, as `image:<sha>` (`deploy-cloud-run`
with `build_only`), and tests that exact image. Publishing the release promotes the same image by
digest with `promote-image`, with no rebuild. A schedule is kept for work no event starts: backups,
`cleanup-gar-images` sweeps.

Full release model (trunk-based, build-once, promote-by-retag, forward-only, rollback fenced
out-of-band): **[release-process.md](release-process.md)**.

### A new environment

Adding an environment (a `stage` GCP project next to prod, say) is one ordered runbook, held by
your org's access-provisioning repo: its `docs/SETUP.md`, "Stand up a staging project (a copy of
prod)" (private). In short: the owner creates the project, links billing and sets the budget; the
access side's Provision run creates the service accounts, their roles and the WIF pool (and, once
that repo's *project baseline* engine work ships, also the project's APIs and KMS keys; designed,
not yet released); the access side's DNS zone file adds the records; then your root repo calls
**[`env-up`](env-up.md) `env=<name>`**. `env-up` checks every
prerequisite first and stops at the first missing one, naming the fix; then it runs F9
environments → F6 service accounts → F5 WIF link → F7 deploy scope → F8 secrets → domain mappings →
Turnstile, each safe to re-run. Why that order: [repos-register.md, "Environment bring-up
order"](repos-register.md#environment-bring-up-order). The owner's hand steps (the sign-in client,
which has no secret: its public client id goes into Environment `<env>` as a variable; then the
third-party secret values) and the first deploy come after it.

**A new environment is born in the end state (ruling 24).** Each service's runtime config lives in
one Secret Manager secret, `<d>-env` (a "bundle"). On a new environment those bundles are written
only by the **per-service deployer path**: F6 creates the service's own deployer account
`<d>-deployer`, F5 lets only that service's repo act as it, and F8 creates `<d>-env` with a policy
that lets exactly that deployer add versions (and the runtime account `<d>-run` read them). Your
app's secret sync for the new environment then runs **as `<d>-deployer`**
([sync-bundle-key](sync-bundle-key.md)), never as a shared, project-wide rotator account such as
`github-rotator`. A shared rotator could write every service's bundle; a deployer can write only its
own. Prod may still carry rotator grants from before this rule; they are frozen pending migration,
and a new environment never copies them.

---

## 3. "I want to…" → use this

| I want to… | Use |
|---|---|
| Authenticate my CI to GCP without a stored key | WIF onboarding ([§4](#4-access-youre-granted-prerequisites)) |
| Read **another private repo's** code in my CI (>1 library) | Cross-repo reader-key ([§4](#4-access-youre-granted-prerequisites)) |
| Run Go / Node CI | [`ci-go`](ci-go.md) / [`ci-node`](ci-node.md) |
| Ship an image to Cloud Run / GKE | [`deploy-cloud-run`](deploy-cloud-run.md) / [`deploy-gke-service`](deploy-gke-service.md) |
| Run schema migrations (or any one-shot task) before a service goes live | [`run-db-job`](run-db-job.md) |
| Promote a stage image to prod without rebuilding | [`promote-image`](promote-image.md) |
| Get a bad release off prod **fast** | [`rollback-service`](rollback-service.md) |
| Change a service's config / secret **values** | [`manage-config-secrets`](manage-config-secrets.md) (GKE) / [`sync-bundle-key`](sync-bundle-key.md) (Cloud Run) |
| Rotate JWT keys / a Worker HMAC / check a CF token | [`rotate-signing-keypair`](rotate-signing-keypair.md) / [`rotate-external-secret`](rotate-external-secret.md) / [`rotate-cloudflare-token`](rotate-cloudflare-token.md) |
| Deploy a static site to Cloudflare Pages | [`deploy-cloudflare-pages`](deploy-cloudflare-pages.md) |
| Back up Postgres | [`neon-backup`](neon-backup.md) |
| Reclaim Artifact Registry storage | [`cleanup-gar-images`](cleanup-gar-images.md) |
| Provision Cloud Monitoring alert policies | [`bootstrap-alerts`](bootstrap-alerts.md) |
| Be told when a scheduled workflow fails or stops | [`watch-scheduled`](watch-scheduled.md) (not released yet) |
| Deploy to EKS/AKS or a non-GAR registry (stored creds) | [`deploy-cluster-keyed`](deploy-cluster-keyed.md) |
| List every repo my project owns, and create / configure / link them from one file | Repos as code — the `repos.yaml` register ([`repos-register`](repos-register.md), §5) |

---

## 4. Access you're granted (prerequisites)

These workflows *use* access minted by your org's central, config-driven access-provisioning
repo (private). You don't create it in your app repo — you reference it. Three patterns:

- **Keyless GCP (WIF) — the default.** Your project is onboarded (a service account + the IAM
  roles your deploys need + repo federation). Deploy workflows then pass `wif_provider` +
  `service_account` (resource identifiers, **not** secrets) and set
  `permissions: { id-token: write }`. No stored GCP keys — this is what makes every `deploy-*`
  / `rotate-*` / `neon-backup` call keyless.
- **Cloudflare deploy tokens.** A per-repo CF Pages token is minted centrally and written to
  your repo's `CLOUDFLARE_API_TOKEN` secret — consumed by [`deploy-cloudflare-pages`](deploy-cloudflare-pages.md).
- **Cross-repo private read (GitHub App reader-key).** When your CI must read **more than one
  private** framework/library repo, you don't use a PAT (user-bound) or deploy keys (one repo
  each). A shared org-owned **reader GitHub App** (`contents:read`, installed on the provider
  repos) has its key distributed into your repo's `LIB_READER_APP_KEY` secret +
  `LIB_READER_APP_CLIENT_ID` variable (the App's **Client ID**, see below); your build mints its own short-lived token:

  ```yaml
  - uses: actions/create-github-app-token@<sha>
    id: reader
    with:
      client-id: ${{ vars.LIB_READER_APP_CLIENT_ID }}
      private-key: ${{ secrets.LIB_READER_APP_KEY }}
      owner: <provider-org>
      repositories: lib-a,lib-b        # only what THIS build imports
  - run: |
      git config --global \
        url."https://x-access-token:${{ steps.reader.outputs.token }}@github.com/".insteadOf \
        "https://github.com/"
      go build ./...                   # with GOPRIVATE=github.com/<org>/*
  ```

  **Where to find an App's Client ID (v6.0.0).** The App-token action and our workflows take the
  App's **Client ID** (`client-id` / `client_id`), not the numeric App ID. Open the App's settings
  page (org Settings, Developer settings, GitHub Apps, the App) and copy **Client ID** from the
  "About" block at the top. It is alphanumeric, public, and safe to store as a repository or
  environment **variable** (e.g. `RELEASE_APP_CLIENT_ID`); only the private key is a secret.
  Workflows that mint a token (`distribute-env-secrets`, `rotate-external-secret`, `repos-*`,
  `release-*`) accept either the App (`client-id` + its key) or a single `github-token` secret,
  and refuse both or neither; in token mode the token's scope is the caller's responsibility.

---

## 5. Workflow catalog

Call with `uses: <org>/reusable-workflows/.github/workflows/<name>@vX.Y.Z`. Each links to its
full input/secret contract. Grant `id-token: write` for any WIF workflow. Cross-org callers
**cannot** use `secrets: inherit` — pass each secret explicitly.

### CI
- **[`ci-go`](ci-go.md)** — Go: build · vet · test · golangci-lint + caching; optional coverage gate + postgres/mysql/redis service containers. *Auth: none* (optional `go_private_token` for private modules — must **not** be named `github_token`). With `enable_services=true`, tests run in the `go-db` job.
- **[`ci-node`](ci-node.md)** — Node/React: install · lint · test · build + caching; commands overridable (npm/yarn/pnpm). *Auth: none.* `enable_corepack` for pnpm.

### Build & deploy
- **[`deploy-cloud-run`](deploy-cloud-run.md)** — build → push (GAR) → roll **Cloud Run**. Modes: `update-image` (image flip, safest default) or `deploy` (full). Keys: `gcp_project`, `wif_provider`, `service_account`, `gar_repo`, `image_name`, `service`. *Auth: WIF.* `update-image` flips only the image — env/scale/SA owned elsewhere.
- **[`deploy-gke-service`](deploy-gke-service.md)** — build → push → roll a **GKE** workload (kubectl/helm). Keys: `gar_repo`, `image_name`, `wif_provider`, `service_account`, `cluster_*`, `namespace`, `svc_name`. *Auth: WIF.* Config/secret **values** are managed separately (`manage-config-secrets`).
- **[`promote-image`](promote-image.md)** — server-side **retag** (`:<sha>`→`:vX.Y.Z`, no rebuild) then optionally roll. Keys: `gcp_region`, `gar_project`, `gar_repo`, `image_name`, `source_tag`, `deploy_target`. *Auth: WIF preferred; key-based fallback.* The forward-only prod path — **not** for rollbacks.
- **[`rollback-service`](rollback-service.md)** — roll a service **back** onto a prior image (tag/digest, no rebuild). Keys: `deploy_target` + exactly one of `rollback_tag`/`rollback_digest`. *Auth: WIF preferred.* Outside the promote flow; pass `commit_sha` so forward-only stays accurate.
- **[`release-source`](release-source.md)** (composite action) — first job of a deploy started on the base branch with a `tag` and `commit` input: refuses anything that is not that release, or a build of the base branch. *Auth: the job's `GITHUB_TOKEN`, read only.*
- **[`release-live-check`](release-live-check.md)** — prove that the image being deployed, and the one the **Cloud Run** service runs, is the image of the release commit. Called twice. *Auth: WIF, reads only.*
- **[`deploy-cluster-keyed`](deploy-cluster-keyed.md)** — **key-based**, multi-cloud (GKE/EKS/AKS/kubeconfig) + multi-registry (GAR/ECR/ACR/GHCR/…). *Auth: stored `cluster_credentials` (+ optional `registry_credentials`).* Use **only** when keyless isn't possible; rotate those keys.
- **[`deploy-cloudflare-pages`](deploy-cloudflare-pages.md)** — build a static site → Cloudflare Pages. Keys: `project_name`, `account_id`. *Secret: `cloudflare_api_token`* (§4). Skips bot-authored pushes.

### Secrets & rotation
- **[`manage-config-secrets`](manage-config-secrets.md)** — write a **GKE** service's config (dotenv → ConfigMap, `keyvalue`/`react-env-js`) and/or secrets (`k8s` / `gsm`). *Secret: `payload_json`* (masked `toJSON()`); *Auth: WIF or stored `cluster_credentials`.* Values only — no deploy, no pod wiring.
- **[`sync-bundle-key`](sync-bundle-key.md)** — upsert key(s) into a Secret Manager **bundle** → roll Cloud Run → disable old version. *Secret: `payload_json` {DEST_KEY:value}.* **Ordering contract:** old version disabled only after **every** service rolls.
- **[`rotate-signing-keypair`](rotate-signing-keypair.md)** — fresh RS256 JWT keypair into a bundle → roll → disable old. *Auth: WIF.* **No grace window** — don't use if verifiers cache one key with no `kid`.
- **[`rotate-external-secret`](rotate-external-secret.md)** — rotate a secret shared with an external system (a CF Worker secret) from the project repo with two alternating Worker slots and a grace period; no GCP identity. Replaces `rotate-worker-signing-secret` (removed in v6.0.0).
- **[`rotate-cloudflare-token`](rotate-cloudflare-token.md)** — **verify/nag only** (does not mint): checks the CF token is active, prints a runbook. *Secret: `cloudflare_api_token`.* Rotation is manual by design.

### Backup · cleanup · alerts
- **[`neon-backup`](neon-backup.md)** — `pg_dump` a Postgres DB → private artifact + sha256 manifest. Keys: `db_host`, `db_user`, `db_name`. *Auth: WIF; DB password read from a Secret Manager bundle.* `pg_major` ≥ server major; provider PITR is still the stronger DR story.
- **[`cleanup-gar-images`](cleanup-gar-images.md)** — **release-relative** GAR sweep (not age-based since v2.0.0), protecting live Cloud Run Service **and** Job digests + recent semver + `keep_tags`. *Auth: WIF, and it needs `roles/artifactregistry.admin` — `repoAdmin` manages artifacts, not repository settings.* **`dry_run` defaults true** — run the plan first; aborts if zero live digests resolve. ⚠️ **Since v2.1.0 an applied sweep also LOCKS the repository** (`immutable_tags_policy: enforce`, the default), and an immutable repo rejects any push that *moves* a tag — retire `:latest`/`buildcache`-style moving tags first, or set `immutable_tags_policy: preserve`. That failure lands in your *build*, not in the sweep.
- **[`bootstrap-alerts`](bootstrap-alerts.md)** — apply a Monitoring channel + alert policies from **your** repo's `infra/alerts/`. *Auth: WIF.* Idempotent by `displayName`; `force_update` is destructive.
- **[`watch-scheduled`](watch-scheduled.md)** — one issue per scheduled workflow of the calling repo that failed or did not start; the caller schedules it. *Auth: the job token of the calling repo, four permissions.* First release after v8.9.0, not released yet.

### Repos as code
- **[`repos-register`](repos-register.md)** — the `repos.yaml` register in your root repo (every repo you own, its settings, variables, GCP links and deploy scope) and seven independent features over it: check, create, settings, variables, WIF link, service accounts, deploy scope. *Auth: GitHub-side features use your release App's second key in a `main`-only `repo-admin` environment; GCP-side features use your project's `repo-admin` SA via WIF.* Every repo starts `mode: report`; never deletes, archives, makes public, or renames without `rename_from`.
- **[`repos-environments`](repos-environments.md)** — *v4.0.0.* F9: declare GitHub environments (and branch rules) per repo in `repos.yaml`; never deletes one.
- **[`distribute-env-secrets`](distribute-env-secrets.md)** — *v4.0.0.* Copy a project-repo secret into the environment of service repos (or, for a row with `scope: repository`, into a repository secret); runs in the project repo only.
- **[`deploy-env-lint`](deploy-env-lint.md)** — *v4.0.0.* Lint `deploy/env.<stage>.yaml` and `deploy/secret-keys.txt`; no cloud, no credential.

---

## 6. Worked example — a full app repo

Two workflows in *your* repo wire the whole pipeline. **Replace `vX.Y.Z` below with an exact
release tag** — check [Releases](https://github.com/Just-Git-Dev/reusable-workflows/releases) for
the current one. The placeholder is deliberate: a real version baked into this example goes stale
silently, and §7 is emphatic that you must pin an exact tag and must not use the frozen `v1` line.

```yaml
# .github/workflows/ci.yml
name: CI
on: [push, pull_request]
permissions: { contents: read }
jobs:
  ci:
    uses: <org>/reusable-workflows/.github/workflows/ci-go.yml@vX.Y.Z
    with: { go_version_file: go.mod, coverage_threshold: 50 }
```

```yaml
# .github/workflows/release.yml
name: Release
on:
  push:
    branches: [development]        # stage
    tags: ['v*.*.*']              # prod
permissions: { contents: read, id-token: write }   # id-token: write ⇒ keyless WIF
jobs:
  stage:
    if: github.ref == 'refs/heads/development'
    uses: <org>/reusable-workflows/.github/workflows/deploy-cloud-run.yml@vX.Y.Z
    with:
      gcp_project: my-project
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}     # from access onboarding (§4)
      service_account: ${{ vars.GCP_RELEASER_SA }}
      gar_repo: backend
      image_name: api
      service: api-stage
  prod:
    if: startsWith(github.ref, 'refs/tags/v')
    uses: <org>/reusable-workflows/.github/workflows/promote-image.yml@vX.Y.Z
    with:
      gcp_region: asia-southeast1
      gar_project: my-project
      gar_repo: backend
      image_name: api
      source_tag: ${{ github.sha }}
      deploy_target: cloud-run
```

The `prod` job above runs on a tag push. A production job started on the base branch with a tag input
instead uses `if: github.event_name == 'workflow_dispatch'`, `inputs.tag` for the version and the
commit from [release-source](release-source.md), never `github.ref_name` or `github.sha`. There
`promote-image` cannot be used where the account accepts a GitHub Environment only.

Plus scheduled ops (each is `workflow_call`, so **you** own the `schedule`): `neon-backup`
nightly, `cleanup-gar-images` weekly (`dry_run` first), `bootstrap-alerts` on push to
`infra/alerts/`, `rotate-*` on their cadence.

---

## 7. Versioning & pinning (non-negotiable)

- **Pin an exact `vX.Y.Z` tag.** Releases are immutable — a fix here can't change your prod ops behind your back. **Never `@main`.**
- **`v1` is a frozen legacy alias** — don't pin new callers to it; it lacks later workflows.
- **Semver tracks the input contract** — a new required input / removed input / changed default / behaviour change on a destructive path is a **major** bump. So is a release in which any workflow starts needing a permission it did not need before; this applies now, to every workflow. Read the [DECISIONS.md](../DECISIONS.md) entry before upgrading.
- **What a workflow needs from its login** is being moved from free-text header comments to a checked contract; see [workflow-contract](workflow-contract.md) for which contract parts are planned and which have shipped.

---

## 8. Security conventions

- **Keyless by default** (WIF); stored keys are confined to `deploy-cluster-keyed` and the documented Cloudflare/GitHub distributor credentials.
- **App, not PAT** for cross-repo access and secret distribution — org-owned GitHub Apps (offboarding-safe, fine-grained), not user PATs.
- **Third-party actions SHA-pinned** (version in a trailing comment) — these mint cloud creds and dump databases; a moved tag is a supply-chain event. CI enforces it.
- **Every `run:` is `shell: bash`** (to get `-eo pipefail`).
- **Destructive workflows take `dry_run`** and default it safe — plan, read, apply.
- **No secrets committed** — callers pass every secret at call time.

See the [README](../README.md) for the full conventions and the per-workflow `docs/<name>.md`
pages for exact input/secret contracts.
