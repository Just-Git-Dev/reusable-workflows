# bootstrap-pubsub

> **Added in v8.2.0.** This page is the specification the workflow is built from, test-first from
> [Test cases](#test-cases). No release before v8.2.0 has it.

Creates the Pub/Sub topics and subscriptions an app needs, and says who may publish and who may
pull, from one committed file: the **manifest**. The app repo owns the manifest. The same file
serves every environment whose accounts have the same names (`api-run` in each project). An environment
whose accounts are named differently needs its own file: point `manifest_path` at it.

It **never deletes** anything, **never publishes** a message, and **never makes a project-level
grant**. A second run on an unchanged manifest writes nothing. Where a subscription has a `dead_letter`,
it also gives its own account `roles/pubsub.publisher` on that dead-letter topic, because Google requires
that of whoever sets one.

```yaml
uses: Just-Git-Dev/reusable-workflows/.github/workflows/bootstrap-pubsub.yml@v8.10.0   # first exists in v8.2.0; the release stamps this pin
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

**The service must exist before this workflow runs**, because its URL is an input. A placeholder revision
is enough: the URL stays the same when the real image is deployed. The caller reads the URL in a small job
of its own and passes it on ([example](#example-caller)). This workflow does not look the URL up, so its
account needs no Cloud Run permission. It cannot tell whether the URL belongs to `gcp_project`; the summary
prints it so a reader can.

### Validation

The whole file is checked before any login. Every problem is printed, not only the first. Any
problem stops the run with exit 1, and nothing has been called. Each line starts
`::error::<manifest_path>: ` and names the item, e.g. `subscriptions[0] (worker-orders-poke)`.

| Rule | Message after the item |
|---|---|
| the file exists and is one YAML mapping | `not found in the checkout` / `is not a YAML mapping` |
| the file is valid YAML: no list or mapping as a key, no impossible date, no very deep nesting, no whole number with a leading zero (`0100` is octal 64 in YAML 1.1, so it is refused) | `is not valid YAML: <reason>` |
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
| numbers and durations are in range; `true` and `false` are not numbers | `<key> must be between <low> and <high>` / `<key> must be a whole number` |
| `push.path` matches `^/[A-Za-z0-9._~/-]*$` | `'<value>' is not a path` |
| `push.service` has a URL in `service_urls` | `service '<value>' has no URL in the service_urls input` |

A dead-letter topic that no subscription reads is allowed, with a `::warning::`:
`topic <name> receives dead letters but no subscription keeps them`.

`service_urls` itself: a JSON object; each key matches `^[a-z][a-z0-9-]*$`; each value is `https://`
and a host, with no path, query or trailing slash. A key no subscription uses is ignored with a
`::notice::`.

The inputs are checked in the same pass, each message starting `::error::`:

| Input | Message |
|---|---|
| `service_urls` is not a JSON object, or repeats a key | `service_urls must be a JSON object of service name to URL` |
| a bad key or URL in it | `service_urls: '<key>' is not a service name` / `service_urls.<key>: '<value>' must be https:// and a host, nothing after it` |
| `manifest_path` is empty, absolute, or has `..` | `manifest_path '<value>' must be a relative path without ..` |
| `gcp_project` does not match `^[a-z][a-z0-9-]{4,28}[a-z0-9]$` | `gcp_project '<value>' is not a project id` |

## What it may grant

This list is closed. There is no key for a role, so the manifest cannot ask for another one.

| Role | On | To |
|---|---|---|
| `roles/pubsub.publisher` | a topic in `topics` | the accounts in that topic's `publishers` |
| `roles/pubsub.publisher` | a topic named by a `dead_letter.topic` | Google's Pub/Sub agent of `gcp_project` |
| `roles/pubsub.publisher` | a topic named by a `dead_letter.topic` | this workflow's own account: the `service_account` the run is logged in as, as given |
| `roles/pubsub.subscriber` | a `pull` subscription | the accounts in its `pull.subscribers` |
| `roles/pubsub.subscriber` | a subscription with a `dead_letter` | Google's Pub/Sub agent of `gcp_project` |

The two agent grants are what dead-lettering needs: without them Pub/Sub cannot move the message to
the dead-letter topic (Google states this in the help text of `gcloud pubsub subscriptions create`).
Google also requires that whoever sets a dead-letter topic may publish to it (its pages "Dead-letter topics"
and "Access control", read 2026-12-19). The `gcloud` help text does not say this. So the workflow's own account
gets the publisher role on each dead-letter topic, written with the other publisher grants, before the
subscriptions. It stays after the run.

The grant is planned even when the account can already publish through another role (on the project, for example):
the workflow reads only the topic's own policy. So the run still has to add it. An organisation policy that blocks
accounts from other organisations will make the run stop at this grant when `service_account` is such an account.

The code refuses to build a grant outside this table, before any write: `refusing to grant <role> to
<member>: not in the closed list`. No user, group, `allUsers`, or account of another project can ever
be granted, with one exception: the account `service_account` itself, as given (it may live in another
project), as publisher on a dead-letter topic. An own account that the manifest does not declare by name can be
granted only that.

**Not granted here.** The `signer` also needs `roles/run.invoker` on the service it calls. That is the
job of whoever owns the service's access, for example the register's `invokers` in
[repos-deploy-scope](repos-deploy-scope.md) (added in v8.2.0).

## What it never does

- **Never deletes** a topic, a subscription, a message or a grant. Something removed from the manifest
  stays live. A publisher or subscriber that is live on a declared topic or subscription but not in
  the manifest is reported with a `::warning::` and left alone; remove it by hand. Both roles are looked
  at on both kinds: a subscriber on a topic is reported too (that role lets its holder attach a
  subscription and so read every message), and so is a publisher on a subscription. After a `dead_letter` is
  removed, the grants to Google's agent and to this workflow's own account stay and are reported; remove
  them by hand. One report must **not** be followed unasked: see
  [two accounts on one project](#two-accounts-on-one-project).
- **Never looks for undeclared topics or subscriptions.** Its account cannot list them.
- **Never recreates.** See [fixed settings](#settings-fixed-at-creation).
- **Never publishes**, pulls or acknowledges a message.
- **Never grants at project level**, and never touches a service account, a Cloud Run service or an API.

### Two accounts on one project

Each account that runs this workflow gets its own publisher grant on the dead-letter topics, and a run knows only its
own. Say `deploy-a@...` ran it first, and `deploy-b@...` now runs it on the same project (another repository, or
a replaced provisioner). B's plan, dry run or real, reports A's grant:

```text
::warning::topic orders.poke.dead: serviceAccount:deploy-a@<project>.iam.gserviceaccount.com holds roles/pubsub.publisher but is not in the manifest. It is left as it is. It may be another account that runs this workflow: if that account still runs it, keep the grant. Otherwise remove it by hand.
```

It is counted under `not in the manifest`. A's runs report B's grant the same way. **Keep A's grant while A still
runs the workflow**: without it Google refuses A's next create or dead-letter change there, and A has to add it
again. Remove it by hand only once A no longer runs the workflow, for example after it was replaced.

## What a run does

1. Validate the inputs. Check out only the manifest, at `checkout_ref`. Validate the manifest.
2. Log in.
3. **Check its own permissions**, before any other call (`testIamPermissions`, read-only): the
   [role's list](#required-iam) on the project, and `iam.serviceAccounts.actAs` on every `signer`.
   A missing one stops the run: `<service_account> lacks <permissions> on <resource>. Nothing was
   written.` An answer that cannot be read also stops it: `could not check <resource> (HTTP <code>).
   Nothing was written.`
4. Read the project number if any subscription has a `dead_letter`, then every declared topic,
   subscription and access policy. Build the plan. "Not found" means "create it": `gcloud` exits 1 for
   every error, so this is only an exit code other than 0 **and** `NOT_FOUND` on its error output. Any
   other failed read stops the run: `could not read <resource>. Nothing was written.`, then Google's error.
   Only `NOT_FOUND:` straight after the `ERROR: (gcloud...)` prefix counts; the word inside a topic name does not.
   Once a write has been made, a failed read says `Earlier writes stay; re-run to pick up where it stopped.`
   instead of `Nothing was written.` A grant counts as a write from its own policy read on, so a grant
   whose read fails, as the very first write, still says `Nothing was written.`
   `bindings` must be absent or a list of lines that each have a `role` and a list of `members`. Anything
   else (null, an object, text, a line without members) stops the run with an `::error::` line and no write.
   Access policies are read over REST with `options.requestedPolicyVersion=3`, because `gcloud pubsub`
   does not ask for version 3 and a conditional line could then come back without its condition.
   **A read that did not complete is a failed read, never an empty policy.** A `curl` that exits with an
   error, an answer with no body, and a policy with no `etag` all stop the run
   (`could not read the access policy of <kind> <name> (HTTP <code>).`; code `0` means no answer arrived).
   Without the `etag`, Google lets a write overwrite the whole policy, so the workflow never sends one.
   A new topic does carry one: on 2026-12-17 a topic made for this check, with no grant on it, answered
   `{"etag": "ACAB"}`. A new subscription was not read.
   Names in these addresses are percent-encoded, so a `%` in an id reaches the topic it names.
5. Refuse what cannot be converged (next section). Nothing has been written yet.
6. Print the plan. A dry run ends here. A real run prints the same change lines too, with `will` in place of
   `would` (`will update subscription worker-orders-poke (signer old-push -> pubsub-push)`), so the old value
   is in the log before it is replaced. A query string on a live push address or audience is shown as `?...`:
   an old subscription may hold a secret token there.
7. Write, in this order: create or update topics; publisher grants, per topic: the declared publishers, then
   this workflow's own account (dead-letter topics only), then Google's agent (dead-letter topics only); create
   or update subscriptions; subscriber grants.
8. **Read everything back** and build the plan again. It must be empty. If not, the run fails:
   `read-back differs from the manifest: <items>`.

A grant adds one member and keeps every other line of the policy. A grant whose error output contains
`does not exist` **and the whole address of the member being added** (not as the end of a longer address: `worker1@...` is not found in `my-worker1@...`) is tried 22 times, 20 seconds apart (7 minutes of waiting), because a new account can take
minutes to be known everywhere. It is the same wait as in the
[register chain](repos-register.md#125-waiting-for-a-new-account-or-grant-propagation), for the same delay at
Google. It goes on at once when Google accepts. Once a minute, after tries 1, 4, 7, 10, 13, 16 and 19, it
prints `waiting for <member>: the member is not known yet (try <n> of 22, next in 20 s)`. Every other error
fails at once, with Google's text. That includes `does not exist` about another member (an old line of the
same policy): waiting cannot fix that, so the run does not wait and does not blame the new member.
After the last try the run fails, and the message ends with Google's last text:

- an app account: `<member> is still unknown after 22 tries, 20 s apart (7 minutes). A new account can need
  longer: re-run.`
- Google's Pub/Sub agent: `Google's Pub/Sub agent <member> does not exist in <project>. Re-running may not
  create it. An owner runs: gcloud beta services identity create --service=pubsub.googleapis.com
  --project=<project>. Then re-run.` This workflow's account may not run that itself.

**A dead-letter subscription is tried again.** A create or update of a subscription that sets a dead-letter topic,
and is refused with Google's sentence "does not have pubsub.topics.publish permission on the requested dead letter
topic", is sent again, 20 seconds apart, at most 7 tries in the whole run (6 sleeps, 2 minutes, one budget for every
subscription). Most often the new publisher grant has not applied yet. Only that sentence is waited on, matched by
its two fragments `pubsub.topics.publish` and `dead letter topic`; every other refusal fails at once with Google's
own text, and a refused write changes nothing at Google, so sending it again is safe. The first refusal of the run
prints the first line of Google's text, once. Each refusal prints `waiting for Google to apply the publisher grant
on dead-letter topic <topic>: subscription <name> was refused (try <n> of 7, next in 20 s)`. At the 7th refusal the
run fails: `could not <create|update> subscription <name>: Google still refuses its dead-letter topic <topic> after
7 tries in total in this run, 20 s apart (2 minutes). Most often the new publisher grant on that topic has not applied yet: re-run. If the
re-run ends the same way, the cause is something else: read Google's text. Earlier writes stay.`, then Google's text,
and `changed` is `true` if anything was written. The 7 tries are the total of the run: a second subscription
can be refused fewer than 7 times and still end it. This wait is 7 tries, not the 22 above: it is for a grant on an
account that already exists, and 7 more minutes do not fit the token (below).

If Google refuses the own grant itself, the run stops before any subscription write. When the answer is HTTP 403
(also when the account is listed under `publishers` too), the message ends with:
`This is the workflow's own grant: without it Google refuses the dead-letter topic. An owner can run: gcloud pubsub
topics add-iam-policy-binding <topic> --project=<project> --member=serviceAccount:<account> --role=roles/pubsub.publisher.
Then re-run.` Any other answer (409, 401, 5xx, none) does not add this: re-run.

If `service_account` is not an account address (empty, or anything else), no own grant is planned and nothing is
retried. When the manifest has a `dead_letter`, one line is printed and nothing is stopped: `::notice::service_account
'<value>' is not a service account address, so this run gives itself no roles/pubsub.publisher on dead-letter topics.
Google must already let it publish there.` If Google then refuses the write, the run fails with its message.

The job's `timeout-minutes` is 65. A run past that is cut off by GitHub with no message from this workflow. Writes
made before the cut stay and `changed` is lost with it; re-run, and it carries on where it stopped. A caller cannot
change the limit: a reusable workflow's job takes its `timeout-minutes` from this file, and there is no input for it.
Accounts made together become known together, so a run normally waits once. The worst case counted from the code is
six different new accounts, each one a full wait, with 25 topics and 25 subscriptions that all dead-letter:

| Part | Seconds |
|---|---|
| 6 waits of 21 sleeps of 20 s | 2,520 |
| 153 `gcloud` calls at 3 s | 459 |
| 427 REST calls (policy reads and writes, the 126 extra tries) at 1 s | 427 |
| The dead-letter wait: 6 sleeps of 20 s and 6 refused writes at 3 s | 138 |
| The step | 3,544 (59 min 4 s) |
| Set-up steps (checkout, login, `gcloud`) | 180 |

That is 3,724 s, 62 min 4 s, of 65 minutes. The same manifest without the dead-letter wait is 3,586 s, which does not
leave one more sleep inside 60 minutes, so the limit is 65. The sum holds only while the token lives, one hour by
default. A run that outlives it fails with HTTP 401 after earlier writes; re-run. (These are counts by hand; the test
measures the calls of that manifest, and the figures above follow it.)


If a write fails half way, earlier writes stay. Re-run: the run picks up where it stopped.

### Updates to something that exists

Every key of the manifest is converged, and a key left out means its default. So removing
`dead_letter` or `retry` switches that setting off, and removing a topic's `message_retention` clears
it. The dry run shows each such change as `would update`, with the old and the new value.

**An update of `push`, `retry` or `dead_letter` always passes every flag of that group**, also the ones that
do not change. `gcloud` replaces the whole group: an update that names only the endpoint would erase the
signer and the audience, and the pushes would go out unsigned.

### Changing who signs a push

A live push subscription whose signer, audience or endpoint differs from the manifest is **converged, not
refused**. Google changes these in place, on the same subscription, so waiting messages stay, and the manifest
is meant to be the truth. Refusing would leave only a hand edit, or a second subscription that delivers everything
twice for a while.

The danger is the receiving service. If it does not accept the new signer yet, every push fails from that
moment. Messages are retried, and after `max_delivery_attempts` they go to the dead-letter topic. This
workflow has no Cloud Run permission, so it cannot check. **The order is the caller's job:**

1. The service accepts **both** signers: `roles/run.invoker` for the new one
   ([repos-deploy-scope](repos-deploy-scope.md)) and, if the app checks the token itself, the new account
   and audience in its own list. Wait a few minutes, since a new grant takes time to be known.
2. Dry-run this workflow and read the change.
3. Run it. Watch that pushes arrive.
4. Take the old signer's access away.

A dry run and a real run both print the old and the new value, and a warning, before anything is written
(a real run says `will update` where the dry run says `would update`; the old push address is printed without
its query string, as `?...`):

```text
would update subscription worker-orders-poke (signer old-push@my-other-project.iam.gserviceaccount.com -> pubsub-push)
::warning::subscription worker-orders-poke: the signer changes. The service 'worker' must already accept pubsub-push, or pushes fail from now on.
```

The old signer is shown by name when it is an account of `gcp_project`, and as a full address when it is not.
A live push with **no** signer shows `signer none ->
pubsub-push` and follows the same order. A changed audience or endpoint prints the same way, with its own
name in the warning.

### Settings fixed at creation

A subscription's `topic`, its `ordering`, and whether it is `push` or `pull` are never changed on a
live subscription. `gcloud pubsub subscriptions update` has no flag for the first two, and turning a
push into a pull silently stops delivery. If the live value differs, the run fails before any write:

`subscription <name>: <setting> is <live> and the manifest says <wanted>. This cannot be changed in
place. Add a subscription under a new name, then delete the old one by hand.`

A topic is compared by its full name, `projects/<gcp_project>/topics/<id>`, for the subscription's `topic` and
for its dead-letter topic. A topic of another project with the same id is a different topic. When the live one
is in another project, the message shows its full path. A live push with no `audience` of its own is read as
having the push endpoint as its audience, which is Google's definition of the default.

It also refuses a live subscription that uses a feature the manifest cannot describe (a message
filter, message transforms, unwrapped push (even when `noWrapper` is an empty object, which is the default
shape of unwrapped), export to BigQuery, Bigtable or Cloud Storage, exactly-once
delivery, or a detached subscription), a topic with a schema, its own encryption key or an ingestion source,
and an access policy with a conditional line, or with a role name containing `_withcond_`, on a declared
topic or subscription. Message: `<resource> uses <feature>, which this workflow does not manage`.

**Left as it is, and not reported:** labels, "keep acknowledged messages" on a subscription, a topic's message
transforms and message storage policy, a subscription's Pub/Sub export setting, and any role on a topic or
subscription other than publisher and subscriber.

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
([repos-environments](repos-environments.md)): GitHub creates a missing one without any rule. The job declares
`environment: ${{ inputs.environment != '' && inputs.environment || null }}`. With an environment GitHub adds
one deployment per run, named after it; keep that name apart from the label `deploy-cloud-run` uses
([why](deploy-cloud-run.md#three-kinds-of-deployment-record-kept-apart)).

## Outputs

| Output | Value |
|---|---|
| `changed` | `true` if the run wrote anything, else `false` (always `false` on a dry run). A run that wrote and then failed also says `true`; a failed run that wrote nothing sets no value. A write that Google applied but whose answer was lost leaves it empty, so an empty value does not prove nothing was written; re-run to see |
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
would grant roles/pubsub.publisher on topic orders.poke.dead to this workflow's own account
would grant roles/pubsub.publisher on topic orders.poke.dead to Google's Pub/Sub agent
unchanged grant roles/pubsub.publisher on topic order.created to worker-run
unchanged grant roles/pubsub.publisher on topic order.cancelled to worker-run
would create subscription worker-orders-poke (push https://worker-abc.example.run.app/pubsub/poke as pubsub-push, audience https://worker-abc.example.run.app)
would update subscription orders-poke-dead-review (message_retention 1d -> 7d)
would grant roles/pubsub.subscriber on subscription worker-orders-poke to Google's Pub/Sub agent
unchanged grant roles/pubsub.subscriber on subscription orders-poke-dead-review to worker-run
examined 4 topics, 2 subscriptions, 7 grants: 2 to create, 1 to update, 4 to grant, 0 not in the manifest
```

A real run prints `created`, `updated`, `granted` instead of `would ...`, then `read back: 4 topics, 2
subscriptions, 7 grants match the manifest`. A later run prints the own-account line as `unchanged grant ... to this
workflow's own account`.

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
`resourcemanager.projects.setIamPolicy`. The role stays at 12 permissions: publish is not added to it. The
workflow gives its own account publisher on dead-letter topics only, through `pubsub.topics.setIamPolicy`. A caller
that listed its provisioner under `publishers` of the dead-letter topic as a workaround may keep or remove that entry.

**On each `signer` account:** `roles/iam.serviceAccountUser` (it holds `iam.serviceAccounts.actAs`),
because whoever sets up a signed push must be allowed to act as the signing account.

**APIs on in the project:** Pub/Sub, IAM, Cloud Resource Manager.

**What limits it, said plainly.** `setIamPolicy` on a topic lets its holder grant *any* role on *any*
topic of the project, to anyone. Google has no narrower permission. The closed list above is kept by
this workflow's code, not by Google, so let only the deploy's protected environment use this account.
The same holder can also point a push subscription at any https address, and so read the messages.

### Not confirmed from a file

The permission names and that they can go in a custom role were read from Google's permission list on
2026-12-16. The field limits come from `gcloud`'s own help and API description (version 580.0.0). These
points are from general knowledge and are proved by the first real run:

- what a real run showed, and what Google's pages say: whoever sets a dead-letter topic must hold
  `pubsub.topics.publish` on it, and a first real run on the 12 permissions was refused with `Principal initiating
  the request does not have pubsub.topics.publish permission on the requested dead letter topic`. That is why the
  workflow gives its own account publisher there. Still open:
  - **the update path was not seen.** Its wording is assumed to carry the same two fragments. If it does not, an
    update is not retried and the run stops with Google's text; the re-run succeeds, because the grant is in place;
  - whether an update that keeps the topic and changes only `max_delivery_attempts` needs publish. The workflow may
    retry it; the test's fake gcloud refuses it, the strict reading;
  - how long a new topic grant takes to apply. Two minutes is from general knowledge, nothing was measured. One
    consumer that had declared the grant by hand created its dead-letter subscription in the same run with no
    wait (2026-12-19). If it takes longer, the run fails after 7 tries with its message; re-run;
  - the life of the token: one hour by default, not inspected in a real run;
- that Google's Pub/Sub agent may sign as the `signer` with the project role Google gives it, so no
  extra "token creator" grant is needed. If pushes arrive without a token, this is the cause;
- which `audience` Cloud Run accepts. The service's own URL is the documented choice, hence the
  default. An app that checks the token itself must expect the same value;
- the words `NOT_FOUND` and `does not exist` in `gcloud`'s errors. If they differ, the run stops; it never
  creates or grants by mistake;
- that `gcloud beta services identity create` makes the Pub/Sub agent. The command is in this `gcloud`
  version; its effect was not run.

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
  url:
    runs-on: ubuntu-latest
    environment: stage
    permissions:
      id-token: write
    outputs:
      worker: ${{ steps.read.outputs.worker }}
    steps:
      - uses: google-github-actions/auth@9f7340860df7cdfaba9f643d21e26ff0024a5e77 # v3.1.0
        with:
          workload_identity_provider: ${{ vars.GCP_WIF_PROVIDER }}
          service_account: ${{ vars.GCP_RELEASER_SA }}     # an account that may read the service
      - id: read
        shell: bash
        run: |
          URL="$(gcloud run services describe worker --project=my-project-staging \
                   --region=asia-southeast1 --format='value(status.url)')"
          [ -n "$URL" ] || { echo "::error::service worker has no URL yet"; exit 1; }
          echo "worker=$URL" >> "$GITHUB_OUTPUT"

  pubsub:
    needs: url
    permissions:
      contents: read
      id-token: write
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/bootstrap-pubsub.yml@v8.10.0
    with:
      gcp_project: my-project-staging
      wif_provider: ${{ vars.GCP_WIF_PROVIDER }}
      service_account: pubsub-provisioner@my-project-staging.iam.gserviceaccount.com
      environment: stage
      service_urls: '{"worker": "${{ needs.url.outputs.worker }}"}'
      dry_run: ${{ inputs.dry_run }}
```

`vars` in the `pubsub` job is read in a calling job, which is in no environment, so `GCP_WIF_PROVIDER` must be a
repository or organisation variable
([why](deploy-cloud-run.md#secrets-and-variables-of-the-environment)).

**In a deploy**, run both jobs *before* the real images go out, so a service never publishes to a topic that
does not exist. That works even when the push target is also a publisher, as long as its service already
exists. On the very first deploy, create a placeholder service first. Do not take the URL from that same
deploy's `service_url` output: the topics would then come after the service that needs them.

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
refuses a repeated key. Reads and writes use `gcloud`. The permission checks and the reads of access policies
use `curl`.

## Test cases

In a new file, `tests/run_bootstrap_pubsub_tests.py`. The tests extract that code and run it against a fake
`gcloud` and `curl` that record every call.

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
14. "does not exist" on a grant: 22 tries, 7 progress lines, then the member is named; accepted on try 5: two
    progress lines and the run goes on; another error is not retried. The tests set
    `PUBSUB_RETRY_SLEEP_SECONDS=0` in the environment, which changes only the sleep: the messages still say
    20 s and 7 minutes. The job's `timeout-minutes` is 65: six different new accounts, 25 topics and 25
    subscriptions that all dead-letter fit (see the table under the wait).
15. Read-back differing from the manifest fails the run.
16. The same manifest with another `gcp_project` and `service_urls` changes only accounts, agent and
    endpoints.
17. **A live push with another signer.** Dry run: no write call, one `would update` line with the old and the new
    signer, the warning, and `pending` counts it. Real run: one update that passes endpoint, signer **and**
    audience, then a read-back that matches. The same for another audience, another endpoint, a signer from
    another project (full address shown), and no signer at all (`none`).
18. A changed endpoint, `retry` or `dead_letter`: the update passes every flag of that group.
19. No permission to read the project: the run stops in step 3 with its message, and the project number was
    never asked for.
20. A failed read whose text says `NOT_FOUND` means "create"; the same exit code with `PERMISSION_DENIED`, or
    with no text, stops the run.
21. A policy with a condition, and one with a `_withcond_` role, are refused. The policy read asks for version 3.
22. Google's agent unknown after 22 tries: the message with the `services identity create` command, not "re-run"
    alone.
23. Each bad input in the input table: its message, no cloud call. `ack_deadline_seconds: true` is refused.
24. A topic with a schema, an encryption key or ingestion is refused; a live label is kept and not mentioned.
25. **A policy read that did not complete** (curl fails, 200 with no body, no `etag`): the run stops, nothing is
    written, and the other members of the policy are untouched. Tried at the plan read and at the read just before a
    grant. A write sent without an `etag` is never made.
26. Unwrapped push with an empty `noWrapper` is refused. A topic of another project, live as the subscription's
    topic or its dead-letter topic, is not "unchanged". A `%` in an id is encoded in the address.
27. A subscriber on a topic and a publisher on a subscription are reported. A grant on a policy that holds only
    other roles keeps them.
28. A failed read after a write does not say "Nothing was written." A real run prints the old value, with a
    live query string cut off, before the write.
29. `does not exist` about another member fails at once with Google's text. A 409 fails at once and a re-run
    converges. The wait uses 20 s in real runs, with no override set.
30. The token is never in a `curl` argument, and its file is gone after a run, failed or not. A condition that
    appears between the plan read and the grant stops the grant. The read-back refuses what the first read refuses.
31. A topic id with a trailing newline, a list used as a key, an impossible date and a number with a leading zero
    are refused with a message, not a traceback.
32. A new topic's policy answers `{"etag": "ACAB"}` and the grant sends it. A second writer between try 1 and try 2
    of a refused grant: the second try gets 409, fails, and the other writer's lines stay. The address of the
    member is matched whole. The job limit holds the worst case. `Earlier writes stay` only after a write.
    `changed` is `true` after a run that wrote and failed. A `bindings` of a wrong shape is an `::error::`, with
    no write.
33. Empty project with a `dead_letter`: the run converges under Google's rule. The own account is publisher of the
    dead-letter topic and of no other resource, its grant comes before the subscription, and the read-back says 7 grants.
34. A second run writes nothing and does not warn about the own account: `unchanged grant ... to this workflow's own account`.
35. A subscription refused three times, then accepted: 4 calls, Google's first line once, 3 waiting lines.
36. One budget of 7 tries for the whole run: refused for good, 7 calls and the final message; with two dead-letter
    subscriptions the second is stopped by the budget the first used, and the message says the 7 are the run's total.
37. An update that sets a dead letter gets the grant and the wait (the update wording is assumed).
38. Google refuses the own grant: the run stops and no subscription is written. A 403 adds the hand fix, also when
    the account is listed under `publishers`; 409, 401, 500, no answer, and a topic that takes no dead letters do not.
39. The job limit and the token hold the worst case (the sum above).
40. The page, the workflow header and the code name the same grants and the same 12 permissions, publish not among them.
41. A `service_account` that is not an account address: the notice, no own grant, no stop.
42. A provisioner of another project is granted as given.
43. The own account is refused anywhere but as publisher on a dead-letter topic, before any write.
44. A provisioner already listed under `publishers` is one grant, not two.
45. Nothing else is retried: another error text, a subscription with no dead letter, an address that is not an account.
46. Another account's publisher grant on a dead-letter topic is reported with the hint that it may be another run's;
    on any other topic the warning is unchanged.
