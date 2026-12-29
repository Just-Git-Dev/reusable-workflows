# repos-deploy-scope

Feature **F7** of [repos as code](repos-register.md): each repo can deploy only its own Cloud Run
service (or GKE workload), and no other service in the project. Reusable workflow
`repos-deploy-scope.yml`; the decisions live in `scripts/repos_deploy_plan.py`, the workflow only
fetches live state and applies the plan. The register, the live-state JSON and the action list are
defined in [repos-register.md](repos-register.md) (sections 6, 7 and 8).

## What it does, per `deploys:` entry

| Entry | Action |
|---|---|
| `cloud_run`, service missing | `gcloud run deploy <service> --image=<placeholder_image> --service-account=<runtime SA> --region <region> --no-allow-unauthenticated`, once |
| `cloud_run` | `roles/run.developer` ON that service for `<service>-deployer` (`gcloud run services add-iam-policy-binding`) |
| `cloud_run` with `public: true` | `allUsers` → `roles/run.invoker` ON that service, so anyone may call it (`gcloud run services add-iam-policy-binding`); the only non-service-account member the apply step accepts, and only on a service the register itself marks `public: true` |
| `cloud_run` without `public: true`, service already public | a `drift` (`would: "remove-public-invoker"`) and a warning, in every mode; F7 never removes the grant, a person does |
| `cloud_run` with `image_repository` | `roles/artifactregistry.writer` ON that repository (`gcloud artifacts repositories add-iam-policy-binding`) |

**When is a service missing?** Only when `gcloud run services describe` fails with the text
`Cannot find service`. An answer with exit `0` and nothing in it, a non-object answer, or any other
error (a proxy's `404: Not Found`, a permission error) is a failed read: the run stops and nothing is
deployed. The apply step describes the service again right before EVERY try of the placeholder deploy (in the
mode a try that Google refuses with the act-as text is tried again, up to 22 times) and stops, with
nothing deployed, if the service exists by then (another run, or another account, may have created it
since the fetch or since the last try). Only the act-as refusal is tried again, and Google checks that
permission before it creates anything, so a refused try is not expected to leave a service behind (not
proven live). If one ever did, the next look finds it and the run stops with `service <name> exists now`,
the same message as for a service another run made; a re-run then treats it as existing. This holds in
both modes, for every caller. Before v8.2.0 an empty
answer or the words "not found" in any error counted as "no such service", and the placeholder
could replace a live service's image.

**No service-account policy is written here** (one writer per service-account policy). The runtime
SA is derived as `<service>-run` (`runtime_service_account` is optional; when present it must equal
it, else the run is refused) and belongs to the access-provisioning side. The workflow only reads
its policy and reports a `needs-jgd` warning for each line that side must still declare:
`deployed_by: <service>-deployer` (the deployer's `roles/iam.serviceAccountUser` on it) and, while
the service is still to be created, `act_as: repo-admin`. A NEW service therefore waits: until
that `act_as` is live the planner plans only the `needs-jgd` report for it, and creates the service
on a later run. The apply step's allow-list has no
`iam.serviceAccount` write, so a plan that carried one is refused before anything runs.

Order per deployable: the service, then the other bindings, then the `needs-jgd` reports. The
workflow never grants a project-level role, never deletes anything and never creates a
service-account key.

## Cloud Run Jobs

> Added in v8.9.0 (not released yet). Only in the mode `accounts: project-owned`. Nothing here has
> been run against a real project. Keys, rules and plan shapes:
> [repos-register.md §15](repos-register.md#15-cloud-run-jobs-cloud_run_job).

A `cloud_run_job: <job>` entry makes F7 say who may start that Job. Example: `nightly-sweep-invoker`
may start the Job `nightly-sweep`, and `shared-releaser` may attach `nightly-sweep-invoker` to a
Scheduler job. The project's own deploy creates the Job. F7 never creates it.

**What it reads**, for each entry: `gcloud run jobs describe <job>` and
`gcloud run jobs get-iam-policy <job>`, both with the register's region. It never lists the Jobs.
With `starter`, it also reads the policy of `<job>-invoker`, and it looks up every `attached_by`
account in the account list. The job summary counts the Jobs read.

A Job is missing only when the describe fails with `Cannot find job [`.

**What F7 writes**, only when the entry has `starter`:

1. `roles/iam.serviceAccountUser` **on `<job>-invoker`**, one line for each `attached_by` account.
   These go with the other act-as lines, first.
2. On the Job, one role for `<job>-invoker`: `roles/run.jobsExecutor`, or
   `roles/run.jobsExecutorWithOverrides` with `overrides: true`
   (`gcloud run jobs add-iam-policy-binding`).

Nothing else, and never a removal. `repo-admin` gets no line on the starter. An entry without
`starter` writes nothing.

**When the Job does not exist yet**, the plan holds a `job-missing` entry with the reason
`the Job does not exist yet: the project's own deploy creates it; run repos-deploy-scope again afterwards`.
The apply step writes nothing for it and prints
`::notice::Cloud Run job <job> does not exist yet; its starter line is written by the next run after the first deploy`.
It is not a finding, in a `report_only` run too. The job summary counts the missing Jobs, and the
Report step warns once for each, naming the Job and the region:
`::warning::<repo>: Cloud Run job <job> was not found in <region>; no line is written on it until a run finds it`.
The run stays green.

**Extra lines are reported, never removed.** Every line on the Job other than the wanted one, and every
line on the starter other than `roles/iam.serviceAccountUser` for an `attached_by` account, is an
`unregistered-binding`. A `report_only` run fails on it. An entry without `starter` reports every line
on its Job.

**Refusals** (exit `1`, nothing written, in both modes):

| Found | Error |
|---|---|
| `<job>-invoker` is missing | `error: <repo>: service account <job>-invoker does not exist: run F6 (repos-service-accounts) first` |
| `<job>-invoker` has no marker | `error: <repo>: <job>-invoker is not marked [project-owned]: F7 writes no policy for an account that F6 did not create` |
| an outside account in `attached_by` does not exist | `error: <repo>: <name> does not exist in <project>: the access-provisioning side declares it (starter.attached_by of <job>)` |
| the live Job runs as another account than `<runs_as>-run`, with or without `starter` | `error: <repo>: Cloud Run job <job> runs as <account>, the register says <runs_as>-run: F7 writes no line for a Job that runs as another account` |
| the describe fails in another way | `error: register: gcloud run jobs describe <job> failed: <first 300 chars of stderr>` |
| the describe answer names no account | `error: register: gcloud run jobs describe <job> gave no readable answer; nothing was changed` |
| the Job's policy carries an IAM condition | `error: <job>: the policy carries an IAM condition; repos-deploy-scope cannot manage conditional bindings, nothing was changed` |

A policy answer for the Job is read by the same rules as a service's: without an `etag` it is a failed
read. A condition on the starter's policy stops the run as it does on `<d>-run`.

The project's `repo-admin` role must hold `run.jobs.get`, `run.jobs.getIamPolicy` and
`run.jobs.setIamPolicy`. Without them the fetch step fails with gcloud's denial.

## In the mode `accounts: project-owned`

> Added in v8.2.0. Without the key everything above holds: no service-account policy is written,
> `needs-jgd` is reported, nothing is retried, no new warning. Only the job limit is 60 minutes instead
> of 30 for every caller: an upper bound for a hung job, so no run gets slower. Keys, rules and plan shapes:
> [repos-register.md §12](repos-register.md#12-the-opt-in-mode-accounts-project-owned).

F7 is the only writer of two more things: who may act as `<d>-run`, and which accounts may call the
service. Added in v8.9.0 (not released yet): it also writes the lines of a
[Cloud Run Job's starter](#cloud-run-jobs). It never emits `needs-jgd` and never waits for an access-side change.

**Checks before any plan** (exit `1`, no plan, nothing written, in both modes):

| Found live | Error (`error: <repo>: ` then this text) |
|---|---|
| `<d>-run` or `<d>-deployer` without the marker. This is also how an account the access side declares is recognised: it never carries the marker | `<account> is not marked [project-owned]: F7 writes no policy for an account that F6 did not create` |
| an account in `also_deployed_by` or `invokers` that is not `<d>-run` or `<d>-deployer` of the register, and does not exist | `<account> does not exist in <project>: the access-provisioning side declares it (<key> of <d>)` |
| `<d>-run` or `<d>-deployer` is missing | `service account <account> does not exist: run F6 (repos-service-accounts) first` |

A policy answer without an `etag` (`{}`) or an empty answer, for a `<d>-run` account or a service, is a failed read:
exit `1`, nothing written ([repos-register.md §12.4](repos-register.md#124-live-state-and-plan-shapes-in-the-mode)).
`{"etag":"ACAB"}` is "no lines".

The planner gives these errors. In a normal run a missing account is met earlier: the fetch step waits
for it as described below and stops with the propagation message. So the two "does not exist" errors
are seen in `report_only` runs, which do not wait. An outside account is only a member here: F7 never
writes its policy, so it needs no marker.

The fetch step itself refuses a policy with an IAM condition on `<d>-run` or on the service, because
the live state cannot show a condition to the planner. A condition on a registry's policy is only a
warning. Texts:
[§12.4](repos-register.md#124-live-state-and-plan-shapes-in-the-mode).

**What F7 writes, per `cloud_run` entry, in this order.** Step 1 runs for all services first, then
steps 2 to 5 service by service:

1. `roles/iam.serviceAccountUser` **on `<d>-run`**, one line each for `repo-admin` (the workflow's
   `service_account`), `<d>-deployer`, then each `also_deployed_by` name in register order.
   `repo-admin` keeps its line after the service exists.
2. The service, if missing: `create-service`, as above. It is planned in the same run, because step 1
   gives the right it needs.
3. `roles/run.developer` on the service for `<d>-deployer`. An `also_deployed_by` account does not get
   it: it must already hold the right to deploy.
4. `allUsers` as `roles/run.invoker` when the entry says `public: true`, as above; or
   `roles/run.invoker` for each `invokers` account, in register order. An entry never has both.
5. `roles/artifactregistry.writer` for `<d>-deployer`, only when the entry has `image_repository`.
   Without it F7 reads and writes no registry.

Only missing lines are planned. In `report` each becomes a `drift`. A repo gets `in-sync` only when the
plan holds nothing else for it: an act-as line from step 1 or an extra member reported below counts as an
entry.

**`invokers` can never open a service to everyone.** The register check refuses `allUsers` and
`allAuthenticatedUsers` there. The apply step checks again: a `roles/run.invoker` line must be either
`allUsers` on a `public: true` service, or a service account that the register lists in that service's
`invokers`.

**Second check before writing.** As `public.json` does for `allUsers`, the Plan step writes
`owned.json` from the register and the live state, never from the planner's output:

```json
{"act_as": {"ledger-worker-run": {"marked": true, "members": [
     "serviceAccount:repo-admin@example-proj.iam.gserviceaccount.com",
     "serviceAccount:ledger-worker-deployer@example-proj.iam.gserviceaccount.com",
     "serviceAccount:shared-releaser@example-proj.iam.gserviceaccount.com"]}},
 "invokers": {"ledger-worker": ["serviceAccount:payments-api-run@example-proj.iam.gserviceaccount.com"]}}
```

Without the key it writes `{}`. The apply step checks the whole plan before the first write. An
`iam.serviceAccount` line must have the role `roles/iam.serviceAccountUser`, a resource
`<d>-run@<project>...` whose `<d>-run` is in `act_as` and marked, and a member from its list. A
`roles/run.invoker` line for a service account must have its member in that service's `invokers`. Else
nothing is applied:
`::error::refusing <n> act-as, caller or Job line(s) that the register does not ask for, or on an account without the marker; nothing applied`.
No file, `{}`, or a missing key means such a line is never allowed. All of today's checks stay.

Added in v8.9.0 (not released yet): `owned.json` also holds the starter under `act_as`, and
`jobs.<job>` with the one `role`, `member` and `region`. A `run.job` line must have exactly those.
The role must be `roles/run.jobsExecutor` or `roles/run.jobsExecutorWithOverrides`, for a
`serviceAccount:` member.

`marked` repeats the planner's own marker check: the planner stops on an unmarked account before it
writes `owned.json`, so `marked` is never `false` in a file the Plan step wrote. It is kept as a guard
against a later edit of the plan or the file. It is not a second, independent look at the live state.

**Extra members are reported, never removed.** Every other line on `<d>-run`'s policy, and every other
line on the service's policy, is an `unregistered-binding` (after that repo's own actions; account first,
then service, in policy order) and a run warning: `<resource> has a line the register does not list: <role> <member>`. A
public service without `public: true` keeps its own report (`remove-public-invoker`) and is not listed
twice. The exit code stays `0` in a normal run; a weekly
[`report_only`](repos-register.md#128-report_only-and-the-weekly-run) run fails on it. Taking a name out of `also_deployed_by` or `invokers` therefore does
not take the right away: F7 reports it until a person removes the line. Registries are shared, so
their extra lines are not reported. The same holds for a Job and its starter
([Cloud Run Jobs](#cloud-run-jobs)).

**It waits for new accounts and new grants.** Three refusals are tried 22 times, 20 seconds apart (7
minutes), then the job fails with a message that names propagation: account not found, member not
known yet, and, only when a new service is created, `repo-admin` may not act as `<d>-run` yet. The
last one is expected on a first run, because Google typically takes 2 minutes to honour the line from
step 1. The exact texts are in
[§12.5](repos-register.md#125-waiting-for-a-new-account-or-grant-propagation). Everything else fails
at once. The job's `timeout-minutes` is 60 (30 before v8.2.0), with or without the mode.

A second run on a finished project finds nothing missing and writes nothing. A run that failed halfway
is run again: it plans only what is still missing.

## Modes

The mode is the repo's `mode`, else `defaults.mode`, else `report`. In `report` the planner emits
only `drift`, `unsupported`, `in-sync` and the `needs-jgd` reports, so the Apply step has nothing to do and the job summary
lists every repo examined (with the count). In `enforce` the write actions run in plan order and
the first failure stops the job.

## Inputs

| Input | Required | Default | Meaning |
|---|---|---|---|
| `workload_identity_provider` | yes | | WIF provider used to authenticate |
| `service_account` | yes | | the repo-admin SA email |
| `project_id` | yes | | GCP project of the services, runtime SAs and GAR repositories |
| `register_path` | no | `repos.yaml` | register file in the caller repo |
| `placeholder_image` | no | `us-docker.pkg.dev/cloudrun/container/hello` | image of the first, placeholder revision |
| `report_only` | no | `false` | added in v8.2.0: boolean; `true` reports only and fails on a finding ([§12.8](repos-register.md#128-report_only-and-the-weekly-run)) |
| `environment` | no | `repo-admin` | GitHub environment holding the approval gate |

## GKE is deferred

No project uses GKE, and creating in-cluster roles needs Kubernetes rights nothing here holds, so
this workflow never runs `kubectl`. A `deploys` entry with `gke` is reported as
`unsupported` (key `gke`) in the plan and a job warning, in both modes, and nothing is applied for
it. It is built, with its own tests, the day a project moves to GKE.

## What it reads

Added in v8.9.0 (not released yet): for a `cloud_run_job` entry, also `gcloud run jobs describe` and
`gcloud run jobs get-iam-policy`, and the starter's account policy ([Cloud Run Jobs](#cloud-run-jobs)).

Only these read calls, all resource-level: `gcloud run services describe` and `get-iam-policy`
(the region is the register's `region`, never a lookup, so no `run.services.list` is needed),
`gcloud iam service-accounts get-iam-policy` on each runtime SA, and
`gcloud artifacts repositories get-iam-policy`. No project-level IAM is read, so there is no
`legacy-grant` report: it could only ever list the new per-service deployers, which hold no
project-level write role. Their one project-level role is read-only: the access-provisioning
engine grants every SA named in a `deployed_by` line a custom role with exactly `run.services.list`,
`run.services.get`, `run.jobs.list`, `run.jobs.get`, `run.revisions.list` and `run.revisions.get`, for
[sync-bundle-key](sync-bundle-key.md#required-iam)'s keep-set (owner ruling 2026-12-04; designed,
not yet released there). F7 neither grants nor reads it.

In the mode `accounts: project-owned` (added in v8.2.0) it also reads
`gcloud iam service-accounts list` once, to learn whether `<d>-run`, `<d>-deployer` and every account
in `also_deployed_by` and `invokers` exist, and to see the marker. The permissions are in
[§12.6](repos-register.md#126-permissions-each-step-needs).

## Validation before planning

The planner validates the register against `schemas/repos.v1.json` (the same check as F1) before it
plans: a service name, region, repository or SA name of the wrong shape, or any such value
starting with `-` (for example `--ingress=all`), is an error and nothing is planned or applied. The
Apply step then re-checks the whole plan again before its first write (allowed verbs, the three
role/resource pairs (added in v8.9.0, not released yet: and the two `run.job` roles), a `serviceAccount:` member, name and region shapes).

## Caller example

```yaml
jobs:
  deploy-scope:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/repos-deploy-scope.yml@vX.Y.Z
    with:
      workload_identity_provider: projects/123/locations/global/workloadIdentityPools/p/providers/github
      service_account: repo-admin@example-proj.iam.gserviceaccount.com
      project_id: example-proj
```
