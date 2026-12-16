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

## In the mode `accounts: project-owned`

> Added in v8.2.0. Without the key everything above holds, unchanged: no service-account policy is
> written, `needs-jgd` is reported, nothing is retried. Keys, rules and plan shapes:
> [repos-register.md §12](repos-register.md#12-the-opt-in-mode-accounts-project-owned).

F7 is the only writer of two more things: who may act as `<d>-run`, and which accounts may call the
service. It never emits `needs-jgd` and never waits for an access-side change.

**Checks before any plan** (exit `1`, no plan, nothing written, in both modes):

| Found live | Error (`error: <repo>: ` then this text) |
|---|---|
| `<d>-run` or `<d>-deployer` without the marker. This is also how an account the access side declares is recognised: it never carries the marker | `<account> is not marked [project-owned]: F7 writes no policy for an account that F6 did not create` |
| an account in `also_deployed_by` or `invokers` that is not `<d>-run` or `<d>-deployer` of the register, and does not exist | `<account> does not exist in <project>: the access-provisioning side declares it (<key> of <d>)` |
| `<d>-run`'s policy carries an IAM condition | `<d>-run's policy carries an IAM condition: F7 cannot manage conditional lines` |

A missing `<d>-run` or `<d>-deployer` stops the fetch step, after the retries below ("has F6 created
it?"). A missing outside account goes through the same retries, then gives the error in the table. An
outside account is only a member here: F7 never writes its policy, so it needs no marker.

**What F7 writes, per `cloud_run` entry, in this order:**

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

Only missing lines are planned. In `report` each becomes a `drift`.

**`invokers` can never open a service to everyone.** The register check refuses `allUsers` and
`allAuthenticatedUsers` there. The apply step checks again: a `roles/run.invoker` line must be either
`allUsers` on a `public: true` service, or a service account that the register lists in that service's
`invokers`.

**Second check before writing.** As `public.json` does for `allUsers`, the Plan step writes
`owned.json` from the register and the live state, never from the planner's output: for each
`<d>-run`, the members that may act as it, whether it is marked, and each service's `invokers`. The
apply step refuses the whole plan if an `iam.serviceAccount` line or a caller line is not in it. With
the key absent the file holds nothing, so such a line is refused, as today.

**Extra members are reported, never removed.** Every other line on `<d>-run`'s policy, and every other
line on the service's policy, is an `unregistered-binding` (account first, then service, in policy
order) and a run warning: `<resource> has a line the register does not list: <role> <member>`. A
public service without `public: true` keeps its own report (`remove-public-invoker`) and is not listed
twice. The exit code stays `0`. Taking a name out of `also_deployed_by` or `invokers` therefore does
not take the right away: F7 reports it until a person removes the line. Registries are shared, so
their extra lines are not reported.

**It waits for new accounts and new grants.** Three refusals are tried 6 times, 20 seconds apart,
then the job fails with a message that names propagation: account not found, member not known yet,
and, only when a new service is created, `repo-admin` may not act as `<d>-run` yet. The exact texts
are in [§12.5](repos-register.md#125-waiting-for-a-new-account-or-grant-propagation). Everything else
fails at once.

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
| `environment` | no | `repo-admin` | GitHub environment holding the approval gate |

## GKE is deferred

No project uses GKE, and creating in-cluster roles needs Kubernetes rights nothing here holds, so
this workflow never runs `kubectl`. A `deploys` entry with `gke` is reported as
`unsupported` (key `gke`) in the plan and a job warning, in both modes, and nothing is applied for
it. It is built, with its own tests, the day a project moves to GKE.

## What it reads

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
`gcloud iam service-accounts describe` on `<d>-run`, `<d>-deployer` and every account in
`also_deployed_by` and `invokers`, for "does it exist" and the marker. The permissions are in
[§12.6](repos-register.md#126-permissions-each-step-needs).

## Validation before planning

The planner validates the register against `schemas/repos.v1.json` (the same check as F1) before it
plans: a service name, region, repository or SA name of the wrong shape, or any such value
starting with `-` (for example `--ingress=all`), is an error and nothing is planned or applied. The
Apply step then re-checks the whole plan again before its first write (allowed verbs, the three
role/resource pairs, a `serviceAccount:` member, name and region shapes).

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
