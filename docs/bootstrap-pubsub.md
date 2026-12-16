# bootstrap-pubsub

> **Added in v8.2.0.** This page is the specification the workflow is built from, test-first from
> [Test cases](#test-cases). No release before v8.2.0 has it.

Creates the Pub/Sub topics and subscriptions an app needs, and says who may publish and who may
pull, from one committed file: the **manifest**. The app repo owns the manifest. The same file
serves every environment.

It **never deletes** anything, **never publishes** a message, and **never makes a project-level
grant**. A second run on an unchanged manifest writes nothing.

```yaml
uses: Just-Git-Dev/reusable-workflows/.github/workflows/bootstrap-pubsub.yml@v8.1.0   # first exists in v8.2.0; the release stamps this pin
```

## The manifest

Default path: `deploy/pubsub.yaml` in the calling repo. YAML, UTF-8, one document.

A full example. `api-run` and `worker-run` are the app's runtime accounts, `pubsub-push` is the
account that signs pushes, `worker` is a Cloud Run service.

```yaml
version: 1

topics:
  - name: orders.poke
    publishers: [api-run]
    message_retention: 1h
  - name: orders.poke.dead
    message_retention: 7d
  - name: order.created
    publishers: [worker-run]
  - name: order.cancelled
    publishers: [worker-run]

subscriptions:
  - name: worker-orders-poke
    topic: orders.poke
    push:
      service: worker
      path: /pubsub/poke
      signer: pubsub-push
      audience: service_url
    ordering: true
    ack_deadline_seconds: 60
    message_retention: 1h
    retry:
      min_backoff: 10s
      max_backoff: 600s
    dead_letter:
      topic: orders.poke.dead
      max_delivery_attempts: 5

  - name: orders-poke-dead-review
    topic: orders.poke.dead
    pull:
      subscribers: [worker-run]
    message_retention: 7d
```

### Top level

| Key | Required | Type | Meaning |
|---|---|---|---|
| `version` | yes | integer | exactly `1` |
| `topics` | yes | list, at least one | the topics |
| `subscriptions` | no | list | the subscriptions; absent or empty = none |

### `topics[]`

| Key | Required | Default | Meaning |
|---|---|---|---|
| `name` | yes | | topic id, without a project |
| `publishers` | no | `[]` | account **names** that may publish to this topic |
| `message_retention` | no | not set | how long the topic itself keeps messages, `10m` to `31d`. Not set = the subscriptions decide |

### `subscriptions[]`

| Key | Required | Default | Meaning |
|---|---|---|---|
| `name` | yes | | subscription id, without a project |
| `topic` | yes | | a `name` from `topics` |
| `push` | one of `push`, `pull` | | Pub/Sub calls a service, see below |
| `pull` | one of `push`, `pull` | | an app, or a person, fetches the messages |
| `ordering` | no | `false` | deliver messages with the same ordering key in order. **Fixed at creation** |
| `ack_deadline_seconds` | no | `10` | whole number, 10 to 600. For a push it is also the request timeout |
| `message_retention` | no | `7d` | how long an unacknowledged message is kept, `10m` to `31d` |
| `retry` | no | none | wait between deliveries. No `retry` = Pub/Sub retries at once |
| `dead_letter` | no | none | where a message goes after too many failed deliveries |

**`push`**

| Key | Required | Default | Meaning |
|---|---|---|---|
| `service` | yes | | a short name, looked up in the `service_urls` input |
| `path` | yes | | starts with `/`; appended to that service's URL to form the push endpoint |
| `signer` | yes | | account **name** Pub/Sub signs the push as. An unsigned push is not supported |
| `audience` | no | `service_url` | `service_url` = the service's URL with no path. `endpoint` = the full push endpoint, URL plus path. No other value |

**`pull`**: one optional key, `subscribers` (list of account **names** that may pull; default `[]`).
`pull: {}` is valid: a subscription that only holds messages for a person to look at.

**`retry`**: `min_backoff` (default `10s`) and `max_backoff` (default `600s`), each `0s` to `600s`,
`min_backoff` not greater than `max_backoff`.

**`dead_letter`**: `topic` (required, a `name` from `topics`, not the subscription's own topic) and
`max_delivery_attempts` (default `5`, whole number 5 to 100).

A duration is a whole number and one unit: `s`, `m`, `h` or `d` (`90s`, `1h`, `7d`). Two spellings
of one length (`60m`, `1h`) are equal.

**Every subscription never expires.** Google's default removes a subscription that sits idle for 31
days; the workflow always sets "never", so the manifest has no key for it.

### What the manifest may not hold

No project id, project number, URL, email address or secret. That is what lets one file serve every
environment. The environment's facts arrive as inputs:

| Fact | Comes from |
|---|---|
| project id | input `gcp_project`. An account name `api-run` becomes `api-run@<gcp_project>.iam.gserviceaccount.com` |
| push address | input `service_urls`, a JSON object: `{"worker": "https://worker-abc.example.run.app"}` |
| Google's Pub/Sub agent | derived: `service-<project number>@gcp-sa-pubsub.iam.gserviceaccount.com`; the number is read from the project, never passed in |

The caller gets the URL from whatever created the service, for example the `service_url` output of
[deploy-cloud-run](deploy-cloud-run.md), or an environment variable. This workflow does not look the
URL up, so its account needs no Cloud Run permission. It cannot tell whether the URL belongs to
`gcp_project`; the summary prints it so a reader can.

### Validation

The whole file is checked before any login. Every problem is printed, not only the first. Any
problem stops the run with exit 1, and nothing has been called. Each line starts
`::error::<manifest_path>: ` and names the item, e.g. `subscriptions[0] (worker-orders-poke)`.

| Rule | Message after the item |
|---|---|
| the file exists and is one YAML mapping | `not found in the checkout` / `is not a YAML mapping` |
| `version` is `1` | `version must be 1` |
| only the keys listed above, at every level | `unknown key '<key>'` |
| a required key is present and has the right type | `<key> is required` / `<key> must be a <type>` |
| a YAML key is not repeated in one mapping | `duplicate key '<key>'` |
| topic and subscription ids match `^[A-Za-z][A-Za-z0-9._~%+-]{2,254}$` and do not start with `goog` | `'<value>' is not a valid id` |
| ids are unique within their list | `duplicate name` |
| account names match `^[a-z][a-z0-9-]{4,28}[a-z0-9]$` | `'<value>' is not an account name: write the part before the @, with no project` |
| an account appears once in a list | `duplicate account '<value>'` |
| exactly one of `push` and `pull` | `needs exactly one of push or pull` |
| `topic` and `dead_letter.topic` are declared in `topics` | `topic '<value>' is not declared in topics` |
| `dead_letter.topic` differs from `topic` | `a subscription cannot dead-letter to its own topic` |
| numbers and durations are in range | `<key> must be between <low> and <high>` |
| `push.path` matches `^/[A-Za-z0-9._~/-]*$` | `'<value>' is not a path` |
| `push.service` has a URL in `service_urls` | `service '<value>' has no URL in the service_urls input` |

A dead-letter topic that no subscription reads is allowed, with a `::warning::`:
`topic <name> receives dead letters but no subscription keeps them`.

`service_urls` itself: a JSON object; each key matches `^[a-z][a-z0-9-]*$`; each value is `https://`
and a host, with no path, query or trailing slash. A key no subscription uses is ignored with a
`::notice::`.

## What it may grant

This list is closed. There is no key for a role, so the manifest cannot ask for another one.

| Role | On | To |
|---|---|---|
| `roles/pubsub.publisher` | a topic in `topics` | the accounts in that topic's `publishers` |
| `roles/pubsub.publisher` | a topic named by a `dead_letter.topic` | Google's Pub/Sub agent of `gcp_project` |
| `roles/pubsub.subscriber` | a `pull` subscription | the accounts in its `pull.subscribers` |
| `roles/pubsub.subscriber` | a subscription with a `dead_letter` | Google's Pub/Sub agent of `gcp_project` |

The two agent grants are what dead-lettering needs: without them Pub/Sub cannot move the message to
the dead-letter topic (Google states this in the help text of `gcloud pubsub subscriptions create`).

The code refuses to build a grant outside this table, before any write: `refusing to grant <role> to
<member>: not in the closed list`. No user, group, `allUsers`, or account of another project can ever
be granted.

**Not granted here.** The `signer` also needs `roles/run.invoker` on the service it calls. That is the
job of whoever owns the service's access, for example the register's `invokers` in
[repos-deploy-scope](repos-deploy-scope.md) (added in v8.2.0).

## What it never does

- **Never deletes** a topic, a subscription, a message or a grant. Something removed from the manifest
  stays live. A publisher or subscriber that is live on a declared topic or subscription but not in
  the manifest is reported with a `::warning::` and left alone; remove it by hand.
- **Never looks for undeclared topics or subscriptions.** Its account cannot list them.
- **Never recreates.** See [fixed settings](#settings-fixed-at-creation).
- **Never publishes**, pulls or acknowledges a message.
- **Never grants at project level**, and never touches a service account, a Cloud Run service or an API.

## What a run does

1. Validate the inputs. Check out only the manifest, at `checkout_ref`. Validate the manifest.
2. Log in. Read the project number if any subscription has a `dead_letter`.
3. **Check its own permissions**, before any write (`testIamPermissions`, read-only): the
   [role's list](#required-iam) on the project, and `iam.serviceAccounts.actAs` on every `signer`.
   A missing one stops the run: `<service_account> lacks <permissions> on <resource>. Nothing was
   written.` An answer that cannot be read also stops it: `could not check <resource> (HTTP <code>).
   Nothing was written.`
4. Read every declared topic, subscription and access policy. Build the plan. "Not found" means
   "create it"; any other failed read stops the run.
5. Refuse what cannot be converged (next section). Nothing has been written yet.
6. Print the plan. A dry run ends here.
7. Write, in this order: create or update topics; publisher grants, the agent's grant on dead-letter
   topics included; create or update subscriptions; subscriber grants.
8. **Read everything back** and build the plan again. It must be empty. If not, the run fails:
   `read-back differs from the manifest: <items>`.

A grant adds one member and keeps every other line of the policy. A grant that fails because an
account "does not exist" is tried 6 times, 20 seconds apart, because a new account can take minutes to
be known everywhere and Google creates its Pub/Sub agent lazily. Then the run fails: `<member> is
still unknown after 2 minutes. A new account can need longer: re-run.` Every other error fails at once.

If a write fails half way, earlier writes stay. Re-run: the run picks up where it stopped.

### Updates to something that exists

Every key of the manifest is converged, and a key left out means its default. So removing
`dead_letter` or `retry` switches that setting off, and removing a topic's `message_retention` clears
it. The dry run shows each such change as `would update`.

### Settings fixed at creation

A subscription's `topic`, its `ordering`, and whether it is `push` or `pull` are never changed on a
live subscription. `gcloud pubsub subscriptions update` has no flag for the first two, and turning a
push into a pull silently stops delivery. If the live value differs, the run fails before any write:

`subscription <name>: <setting> is <live> and the manifest says <wanted>. This cannot be changed in
place. Add a subscription under a new name, then delete the old one by hand.`

It also refuses a live subscription that uses a feature the manifest cannot describe (a message
filter, message transforms, unwrapped push, export to BigQuery, Bigtable or Cloud Storage, exactly-once
delivery, or a detached subscription), and an access policy with a conditional line on a declared topic
or subscription. Message: `<resource> uses <feature>, which this workflow does not manage`.

## Inputs

| Input | Required | Default | Notes |
|---|---|---|---|
| `gcp_project` | yes | | project id of this environment |
| `wif_provider` / `service_account` | yes | | the login; see [Required IAM](#required-iam) |
| `manifest_path` | no | `deploy/pubsub.yaml` | path in the calling repo. Relative, no `..` |
| `checkout_ref` | no | `''` | git ref or commit the manifest is read from. Empty = the ref that started the run. Pass the commit being deployed when a run is dispatched for a chosen commit |
| `service_urls` | no | `'{}'` | JSON object, service name to URL |
| `environment` | no | `''` | GitHub environment of the calling repo the job runs in. Empty = none. Needed when the account may be used only from an environment: a job that calls a reusable workflow cannot declare one itself |
| `dry_run` | no | `true` | `true` = check, read, print the plan, write nothing. A deploy passes `false` |

No secrets.

`environment` must already exist, with its branch rule
([repos-environments](repos-environments.md)): GitHub creates a missing one without any rule.

## Outputs

| Output | Value |
|---|---|
| `changed` | `true` if the run wrote anything, else `false` (always `false` on a dry run) |
| `pending` | on a dry run, the number of creates, updates and grants a real run would make; `0` on a real run |

## Dry-run output

Same reads, same checks, same refusals as a real run. One line per item, sorted as in the manifest,
in the log and in the step summary:

```text
plan for my-project-staging from deploy/pubsub.yaml (dry run)
would create topic orders.poke (message_retention 1h)
unchanged topic orders.poke.dead
unchanged topic order.created
unchanged topic order.cancelled
would grant roles/pubsub.publisher on topic orders.poke to api-run
would grant roles/pubsub.publisher on topic orders.poke.dead to Google's Pub/Sub agent
unchanged grant roles/pubsub.publisher on topic order.created to worker-run
unchanged grant roles/pubsub.publisher on topic order.cancelled to worker-run
would create subscription worker-orders-poke (push https://worker-abc.example.run.app/pubsub/poke as pubsub-push, audience https://worker-abc.example.run.app)
would update subscription orders-poke-dead-review (message_retention 1d -> 7d)
would grant roles/pubsub.subscriber on subscription worker-orders-poke to Google's Pub/Sub agent
unchanged grant roles/pubsub.subscriber on subscription orders-poke-dead-review to worker-run
examined 4 topics, 2 subscriptions, 6 grants: 2 to create, 1 to update, 3 to grant, 0 not in the manifest
```

A real run prints `created`, `updated`, `granted` instead of `would ...`, then `read back: 4 topics, 2
subscriptions, 6 grants match the manifest`.

## Required IAM

**On the project**, for `service_account`. These 12 permissions, and no others, are the custom role
`pubsubProvisioner`:

```text
pubsub.topics.create
pubsub.topics.get
pubsub.topics.update
pubsub.topics.attachSubscription
pubsub.topics.getIamPolicy
pubsub.topics.setIamPolicy
pubsub.subscriptions.create
pubsub.subscriptions.get
pubsub.subscriptions.update
pubsub.subscriptions.getIamPolicy
pubsub.subscriptions.setIamPolicy
resourcemanager.projects.get
```

`resourcemanager.projects.get` is there to read the project number. Absent on purpose: every
`delete`, `pubsub.topics.publish`, `pubsub.subscriptions.consume`, both `list` permissions, and
`resourcemanager.projects.setIamPolicy`.

**On each `signer` account:** `roles/iam.serviceAccountUser` (it holds `iam.serviceAccounts.actAs`),
because whoever sets up a signed push must be allowed to act as the signing account.

**APIs on in the project:** Pub/Sub, IAM, Cloud Resource Manager.

**What limits it, said plainly.** `setIamPolicy` on a topic lets its holder grant *any* role on *any*
topic of the project, to anyone. Google has no narrower permission. The closed list above is kept by
this workflow's code, not by Google, so let only the deploy's protected environment use this account.

### Not confirmed from a file

The permission names and that they can go in a custom role were read from Google's permission list on
2026-12-16. The field limits come from `gcloud`'s own help and API description (version 580.0.0). These
points are from general knowledge and are proved by the first real run:

- that the 12 permissions are enough for these calls, the dead-letter setting included;
- that Google's Pub/Sub agent may sign as the `signer` with the project role Google gives it, so no
  extra "token creator" grant is needed. If pushes arrive without a token, this is the cause;
- which `audience` Cloud Run accepts. The service's own URL is the documented choice, hence the
  default. An app that checks the token itself must expect the same value.

## Example caller

```yaml
name: Pub/Sub
on:
  workflow_dispatch:
    inputs:
      dry_run:
        type: boolean
        default: true

permissions:
  contents: read

jobs:
  pubsub:
    permissions:
      contents: read
      id-token: write
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/bootstrap-pubsub.yml@v8.1.0
    with:
      gcp_project: my-project-staging
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: pubsub-provisioner@my-project-staging.iam.gserviceaccount.com
      environment: stage
      service_urls: '{"worker": "${{ vars.WORKER_URL }}"}'
      dry_run: ${{ inputs.dry_run }}
```

`vars` here is read in the calling job, so `WORKER_URL` is a repo or organisation variable, never the
environment's. In a deploy, run this job before the services that publish, and take the URL from a job
output.

## Keeping the manifest and the code in step

The app repo should hold a test that compares its own list of topic names with `topics[].name` and
fails on a difference, so a new event cannot ship without its topic. This workflow cannot see the
app's code.

## Concurrency

`bootstrap-pubsub-<gcp_project>`, without `cancel-in-progress`. Two runs at once would race on the
access policies.

## How it is built

The logic sits inline in `bootstrap-pubsub.yml`: a called workflow cannot see this repo's scripts at
run time (the same reason as in [cleanup-gar-images](cleanup-gar-images.md#tests)). The manifest is
parsed with the runner's own Python and PyYAML, as `deploy-cloud-run.yml` does, using a loader that
refuses a repeated key. Reads and writes use `gcloud`; only the permission checks use `curl`.

## Test cases

The tests extract that code and run it against a fake `gcloud` and `curl` that record every call.

1. Empty project: every topic, subscription and grant is created, in the order of step 7.
2. Some topics exist: only the missing ones are created.
3. Second run on the result: no write call, `changed` is `false`.
4. Dry run from empty: no write call; `pending` equals the number of `would` lines.
5. Each validation rule, one case each, exits 1 with its message and **no cloud call**; a file with
   three mistakes prints three lines.
6. A manifest with a `role:` or `members:` key is refused as an unknown key.
7. A plan item with another role, or a member not derived from the manifest, is refused before any write.
8. A live publisher that is not in the manifest is reported and kept; no policy write removes it.
9. No scenario ever calls a delete, a publish, a pull or a project-level policy write.
10. A missing project permission, and a missing act-as on the signer, each stop the run before any write.
    A permission answer of 403 or 500 stops it with "could not check".
11. A read that fails with anything but "not found" stops the run; it is never taken as "create it".
12. A live `ordering`, `topic` or push/pull that differs, and each unsupported feature, is refused
    before any write.
13. Removing `dead_letter`, `retry` or a topic's `message_retention` clears the live setting.
14. "does not exist" on a grant is retried 6 times and then named; another error is not retried.
15. Read-back differing from the manifest fails the run.
16. The same manifest with another `gcp_project` and `service_urls` changes only accounts, agent and
    endpoints.
