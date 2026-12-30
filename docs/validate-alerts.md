# validate-alerts

PR-time preflight for the alert-policy files that [`bootstrap-alerts`](bootstrap-alerts.md)
applies.

It exists because of an RCA: five latent bugs in one policy set were found only by running
the apply loop against the live project — each an `INVALID_ARGUMENT` that a human fixed and
re-ran, one at a time. This moves that discovery to the PR.

[`service-alerts.yml`](service-alerts.md) (an app-facing wrapper around a spec-driven policy
generator, "alertgen") renders policy files and hands them to this workflow via
`policies_artifact` rather than a checked-in `alerts_dir` — everything below applies
unchanged once the files land on disk, whichever way they got there.

## Why not `--validate-only`

**The Monitoring API has no such mode.** `projects.alertPolicies.create` in the v3 discovery
document accepts exactly one parameter (`name`); there is no `validateOnly` query param, and
`gcloud alpha monitoring policies create` exposes no `--validate` flag. The only server-side
check available is to actually create the policy. So this validates in two cheaper layers
instead.

### Layer 1 — offline lint (no credentials)

Structural rules encoding the exact constraints that produced the RCA's `INVALID_ARGUMENT`s:

- a log-based policy must declare a notification rate limit;
- `autoClose` has a `30m`..`168h` domain;
- `displayName` must be greppable;
- the channel placeholder must be present, or the apply writes a literal string into the
  policy.

### Layer 2 — query execution (needs GCP auth)

Every policy's query is run against the API that will later evaluate it. Short of creating the
policy for real, this is the only way to catch a semantically invalid query — the RCA's
headline bug was a `ratio numerator:/denominator:` form that is not MQL at all.

| Condition kind | Endpoint |
|---|---|
| `conditionMonitoringQueryLanguage` | `projects.timeSeries.query` (MQL) |
| `conditionPrometheusQueryLanguage` | `v1/projects/<p>/location/global/prometheus/api/v1/query` (PromQL) |

Both run, and a policy set may mix them. Two rules the layer holds to in either language:

- **A 2xx is not consent.** The Prometheus-compatible endpoint can answer `200` with an
  `{"status":"error"}` envelope; reading only the status code would pass a rejected query.
- **"Could not check" is never "checked and fine".** A `401`/`403` fails the job outright and
  writes no `*_checked` count, rather than reporting zero validated queries as success.

PromQL was **lint-only until 2026-09-01** — `conditionPrometheusQueryLanguage` was accepted by
the structural lint and then never executed, so a PromQL policy earned a green tick from a
check that had not checked it. Metrics ingested through Managed Prometheus/OTel land as
`prometheus.googleapis.com/<name>/<kind>` and are queried in PromQL, so that is the path
application-level policies take. See DECISIONS.md 2026-09-01.

**Omit `gcp_project` to run layer 1 alone**, with no credentials. That is the useful default
for a fork PR.

## Actionability — an alert nobody can act on is a defect

An alert a responder cannot act on is worse than no alert: it trains the whole channel to be
ignored, and then the actionable one is missed too. Three rules enforce the objective half of
that (added 2026-09-07):

| Rule | Why |
|---|---|
| `documentation.content` must be present | Otherwise the page is a title and nothing else — no impact, no first check, no runbook |
| …and at least **80 characters** | Under that it cannot carry triage steps. The shortest documentation shipped by any consumer today is 104 chars, so the bar has headroom |
| …and must not merely restate `displayName` | A restatement adds nothing the responder did not already have |
| `alertStrategy.autoClose` must be set | An incident that never clears stays open forever and masks the next occurrence |

**What this deliberately does NOT check.** Whether a *condition* deserves to page at all is a
human review call and stays one — a linter cannot know that a 401 on an unauthenticated route
is the expected behaviour rather than an incident. That judgement produced the deletion of
`auth_bearerless_reject` on consumer C, and no rule here would have caught it. Two review
questions worth asking that this gate cannot:

- **Would the responder do something different at 03:00 because this fired?** If the answer is
  "look at it in the morning", it is a dashboard, not an alert.
- **Can the condition fire for an expected, healthy state?** An alert counting *all* 401s on
  `/auth/*` fires on correct rejections. Scope the filter to the failure, not the surface.

Raising the 80-char floor means clearing the fleet's backlog first — a gate nobody can merge
past is a gate someone disables.

## Inputs

| Input | Required | Default | Notes |
|---|---|---|---|
| `alerts_dir` | no | `infra/alerts` | directory in the caller repo |
| `channel_file` | no | `email-channel.yaml` | relative to `alerts_dir` |
| `policy_glob` | no | `policy-*.yaml` | relative to `alerts_dir` |
| `gcp_project` | no | `''` | set to enable layer 2; empty = offline lint only |
| `wif_provider` | no | `''` | required when `gcp_project` is set |
| `service_account` | no | `''` | required when `gcp_project` is set |
| `policies_artifact` | no | `''` | name of an Actions artifact holding rendered policy files + the channel file; when set it replaces `alerts_dir` as the source, downloaded to `.alertgen-policies` (a download failure fails the job) |
| `environment` | no | `''` | the calling repo's GitHub environment the job runs in. Empty = no environment (existing callers unchanged); see [Running in an environment](#running-in-an-environment) |

### Running in an environment

A consumer that binds its GCP Workload Identity Federation to a main-only GitHub environment passes
`environment: <name>`. A caller job that `uses:` this workflow cannot declare `environment:` itself,
so the called job does: it is applied as the job-level `environment:` of the `validate` job, which
authenticates to GCP, and is no environment at all when the input is empty (existing callers
unchanged). With an environment the OIDC subject becomes `repo:<owner>/<repo>:environment:<name>`
(not `...:ref:refs/heads/<branch>`), so the consumer's WIF binding (`principalSet` / attribute
condition) must match that subject. The environment must exist in the calling repo, and its
deployment-branch policy applies to the run. Create the environment and its branch rule **before** a
job names it: GitHub creates a missing environment on first use, with no rule, so it would then accept
every branch.

**Secrets and variables of the environment.** This workflow declares no secret, so none has to reach it.
A variable written as `${{ vars.X }}` under `with:` is read in the calling job, which is in no
environment, so it gives the repository's or organisation's variable, or nothing (see the table in
[deploy-cloud-run](deploy-cloud-run.md#secrets-and-variables-of-the-environment)). An environment-only
value for `wif_provider`, `service_account` or `gcp_project` does not arrive.

**Offline lint runs.** The environment belongs to the job, not to the sign-in: with `environment` set
and `gcp_project` empty, the job still enters the environment and its branch rule still applies,
although nothing signs in to Google. A run from a pull request cannot enter an environment that allows
only `main`, so for the offline lint on a pull request pass no `environment`. The query execution
(layer 2) signs in, so it cannot use a main-only environment from a pull request.


## Outputs

`policies_checked` (files that passed the offline lint), `mql_checked` and `promql_checked`
(queries actually executed in each language — `0` when layer 2 is skipped).

The two `*_checked` counts are worth asserting on in a caller: they are how you tell "layer 2
passed" from "layer 2 never ran". A policy set that is entirely PromQL has `mql_checked: 0`
and vice versa, so assert the one that matches your policies.

## Required IAM

Layer 2 only. On `service_account`: `monitoring.timeSeries.list` —
`roles/monitoring.viewer` is enough, and covers both the MQL and the Prometheus-compatible
read path.

## Example caller

```yaml
name: Validate alert policies
on:
  pull_request:
    paths: ['infra/alerts/**']

permissions:
  contents: read
  id-token: write

jobs:
  validate:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/validate-alerts.yml@v8.10.0
    with:
      # Omit the three GCP inputs to run the offline lint only.
      gcp_project: my-gcp-project
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: ${{ vars.GCP_INFRA_SA }}
```
