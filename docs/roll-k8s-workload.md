# roll-k8s-workload

A **composite action** that changes the image of a Kubernetes workload, waits for the rollout, checks
that the workload still holds this run's image, and only then says the deploy worked. On the kubectl
path, if the new pods do not come up, it puts the earlier version back. On the Helm path, it goes red
and prints the exact command to go back.

The four workflows that roll a workload call it twice: [`deploy-gke-service`](deploy-gke-service.md),
[`promote-image`](promote-image.md), [`deploy-cluster-keyed`](deploy-cluster-keyed.md) and
[`rollback-service`](rollback-service.md). It does no build, no push and no login. It uses the cluster
credentials the job already holds.

```yaml
- uses: Just-Git-Dev/reusable-workflows/actions/roll-k8s-workload@<tag>
  id: validate                # the roll step reads started_at from it
  with:
    mode: validate            # early in the job, before any build, push or retag
    deploy_method: kubectl
    workload_type: deployment
    namespace: prod
    svc_name: api
    rollout_timeout_seconds: "300"
    undo_on_failure: "true"
    job_timeout_minutes: "15"
# ... build, push, login ...
- uses: Just-Git-Dev/reusable-workflows/actions/roll-k8s-workload@<tag>
  with:
    mode: roll
    deploy_method: kubectl
    workload_type: deployment
    namespace: prod
    svc_name: api
    image: europe-docker.pkg.dev/proj/repo/api:abc123
    commit: abc123
    rollout_timeout_seconds: "300"
    undo_on_failure: "true"
    job_timeout_minutes: "15"
    started_at: ${{ steps.validate.outputs.started_at }}
```

## What a green run means

A green run means one of these, and the output `state` says which:

- `rolled-out`, `verified=true`. The wait passed, the workload still holds this run's image, and at
  least one replica is wanted. (Helm: Helm reported every resource ready, and this run's revision is
  the newest and `deployed`.)
- `unchanged`, `verified=true` when what runs is healthy. The image reference did not change, so no
  rollout was started.
- `no-replicas`, `cron-updated`, `not-waited`, `dry-run`. Green, but `verified=false`: nothing was
  proven. A later step that needs "it is healthy" gates on `verified`, never on the job being green.

## What a red run leaves behind

Every red run ends with one `::error::` line that names the workload, the namespace, the seconds
waited, the state, what the workload holds now, and how to recover. The table is in
[Results](#results).

## Inputs

The two workflow inputs are the same in all four workflows. The action takes them and the rest.

| Workflow input | Type, default | Meaning |
|---|---|---|
| `rollout_timeout_seconds` | number, `300` | Longest wait for the rollout. `0` means do not wait: a warning, state `not-waited`, and nothing is ever undone. Same convention as `source_wait_seconds` in `promote-image`. |
| `undo_on_failure` | boolean, `true` | **kubectl only.** When the rollout is proven failed, put back what this run changed. `false` means fail only. It has no effect on Helm. |

Action inputs:

| Input | Notes |
|---|---|
| `mode` | **Required.** `validate` or `roll`. `validate` checks the inputs and outputs `started_at`. `roll` does the work. |
| `operation` | `deploy` (default) or `rollback`. Only the `rollback-service` workflow passes `rollback`; it selects the rollback wording of the messages. Any other value is refused. |
| `deploy_method` | `kubectl` (default) or `helm`. |
| `workload_type` | `deployment` (default) or `cron` (kubectl only; `cron` means the Kubernetes kind CronJob). Not checked on the Helm path. |
| `namespace`, `svc_name` | The workload and, on the kubectl path, the name of the container to change. |
| `image` | The image reference to roll. |
| `commit` | The commit the annotation names. Empty means no annotation. |
| `app_version` | When set on a Deployment, `APP_VERSION` is set to it. |
| `helm_release`, `helm_chart`, `helm_values_path`, `helm_extra_args` | Helm path only. `helm_chart` is required under Helm. |
| `dry_run` | `false` by default. When true, changes nothing. State `dry-run`. It must be exactly `true` or `false`; `True` or `1` is refused by `mode: validate`, so a typo never starts a real change. |
| `rollout_timeout_seconds`, `undo_on_failure` | As in the table above (defaults `300` and `true`). |
| `job_timeout_minutes` | The calling job's `timeout-minutes`. Used for the time budget. |
| `started_at` | The value `mode: validate` output. Used for the time budget. |

Only `mode` is required; every other input has the default shown above, or is empty. Under `mode:
roll` on the kubectl path, `namespace`, `svc_name` and `image` must not be empty. `namespace` (both
methods) and `svc_name` (kubectl) must not be empty in `mode: validate` either, so a caller that
retags or writes a target tag before the roll fails before it writes anything. `promote-image` and
`rollback-service` therefore need `namespace` whenever `deploy_target` is `gke`, and `svc_name` too,
unless the method is Helm and `helm_release` is set.

Under Helm, pass `helm_release`, `helm_extra_args` and `dry_run` to `mode: validate` as well. It then
refuses everything in `helm_extra_args` that `mode: roll` would refuse (listed in step 1 of the Helm
path below), and an empty release name (`helm_release` and `svc_name` both empty). The four workflows
pass all three. `mode: roll` makes the same checks again.

`mode: validate` fails the step when `operation` or `deploy_method` is not one of the values above,
when `workload_type` is not one of its values on the kubectl path, when `helm_chart` is missing under
Helm, when `namespace` (or, on kubectl, `svc_name`; on Helm, the release name) is empty, when
`helm_extra_args` holds a flag the Helm path refuses, when `rollout_timeout_seconds` is not a
whole number of 0 or more, when `undo_on_failure` is not a boolean, or when `dry_run` is not exactly
`true` or `false`. It changes nothing.

The caller must run `validate` before any build, push or retag, so a bad input fails before anything
is written.

## Outputs

Written before every exit, including the failing ones.

| Output | Value |
|---|---|
| `state` | One of: `rolled-out`, `unchanged`, `no-replicas`, `cron-updated`, `not-waited`, `dry-run`, `superseded`, `failed`, `paused`, `unverified`, `undone`, `undo-unsettled`, `undo-failed` (kubectl only), `refused`. |
| `verified` | `true` only when this run's image is live and healthy: the wait passed, the workload still held this run's image (Helm: this run's revision is the newest and `deployed`), and at least one replica is wanted. `false` in every other state. **The one value a later step should gate on.** |
| `image` | The image reference read back from the workload at the last read of the run (kubectl path). When `verified` is `true` this is this run's image. After an undo it is the image that was put back. Empty when the undo request failed and the workload could not be read after it. |
| `previous_image` | The image the container held before this run changed it. |
| `image_digest` | The `sha256:` digest the ready pods report for that container, when they all report the same one. Empty otherwise, after an undo, and on the Helm path. |
| `revision` | The Deployment's revision number at the last read. |
| `waited_seconds` | How long the wait took. |
| `started_at` | Output of `mode: validate` only. |

There is no separate "undone" output. `state` says it.

## What happens, in order: kubectl path

Some words first.

- The **before picture** is the Deployment as read in step 1.
- **This run's image** is the image string as stored in the object that this run's own change command
  returned. It is not the string the caller typed: a webhook may rewrite a tag to a digest.
- The **undo list** is the set of fields whose stored value differs between the before picture and
  that returned object, limited to what this run changes: the image of the container named
  `svc_name`, and the `APP_VERSION` entry of each container and init container.
- **Healthy before the run** means all of these hold in the first read: `status.observedGeneration`
  is at least `metadata.generation`; the `Available` condition is `True`; and the `Progressing`
  condition's reason is `NewReplicaSetAvailable`. When the Deployment has no `Progressing` condition
  (Kubernetes removes it when `progressDeadlineSeconds` is absent or 2147483647), then
  `status.replicas` equals `status.updatedReplicas` instead. That reason stays in place through a
  scale-up or a lost pod, so one unavailable pod, or a scale-up in progress, does not make a workload
  unhealthy. `Available` alone is not enough: with `maxUnavailable: 100%` it is true while no pod works.
- **The status shows the rollout complete** is a separate test, used in rows d, e and f below and in
  the settle check. All four hold: `observedGeneration` is at least `generation`, `updatedReplicas`
  equals `spec.replicas`, `replicas` equals `updatedReplicas`, and `availableReplicas` equals
  `updatedReplicas`. An absent field counts as 0.

Steps:

1. **Read the Deployment** (`get -o json`, up to 3 tries). Skipped for a CronJob, under `dry_run`, and
   when `rollout_timeout_seconds` is `0`: those runs never wait and never undo. Kept: `generation`,
   `spec.paused`, `spec.replicas`, the fields of the undo list, and whether the Deployment was healthy
   before the run. Two stops, both before any change:
   - It cannot be read after 3 tries: state `refused`, exit 1, "the workload could not be read;
     nothing was changed". A Deployment that does not exist fails at once: state `failed`, "nothing
     was changed".
   - `spec.paused` is true: state `paused`, exit 1, nothing changed: "`<ns>/<svc>` is **paused**, so
     the change could never roll out. **Nothing was changed.** Resume it (`kubectl -n <ns> rollout
     resume deployment/<svc>`) and re-run." A paused Deployment rolls nothing, so the change could
     never be checked.
2. `kubectl set image ... -o json`. The printed object is kept. Nothing printed means no change.
3. `kubectl set env APP_VERSION=... -o json`, when `app_version` is set and the kind is a Deployment.
   - If either command exits non-zero, the run reads the Deployment again before saying anything,
     because the server may have applied the change before the error. It reports what the workload
     now holds, state `failed`, exit 1, and does **not** undo: "`<command>` failed. The workload now
     has `<image>`. Nothing was put back, because this run cannot prove which change is its own."
     Without the returned object it cannot prove which change is its own.
   - Before that closing line, one line `<command>: <last line of kubectl's stderr>` is printed (cleaned,
     at most 300 characters), for example `kubectl set image: error: unable to find container named
     "api"`. It is skipped when stderr is empty. The same line is printed when `kubectl annotate` or
     `kubectl patch` fails and when the Deployment cannot be read (`kubectl get deployment: ...`).
   - Each returned object's `generation` is compared with the picture before it. Exactly one higher
     means only this run changed the Deployment. Anything else means someone else changed it in the
     same moment. The run goes on, but an undo is ruled out (rule 3 below).
4. **Branches that do not wait.** Each goes straight to the annotate in step 9.
   - `dry_run`: state `dry-run`.
   - CronJob: the action reads the container back by name. State `cron-updated`. A different image
     means another change replaced it: state `superseded`, exit 1.
   - `rollout_timeout_seconds: 0`: a warning, state `not-waited`: "**rollout not verified**:
     `rollout_timeout_seconds` is 0."

   Before the wait starts, the run prints one notice. If the workload was healthy before the run (and
   the earlier image is not the same reference as this run's, see rule 4):
   "If this run is cancelled while waiting, nothing is put back. To put it back by hand: `kubectl -n
   <ns> set image deployment/<svc> <svc>=<earlier image>`. That command does not restore
   `APP_VERSION`." If it was not healthy, the notice says only that nothing is put back on a cancel,
   and prints no command, because there is no working version to go back to.
5. **Wait, and keep waiting.** `kubectl rollout status deployment/<svc> --timeout=<t>s`, where `t` is
   the smaller of the time left and 30, and never below 1 (0 would wait forever). The whole wait is
   still `rollout_timeout_seconds` (or what the job's time allows): it is the sum of the calls and the
   sleeps. The short calls matter for an identity that may not `list`/`watch`: one long call would
   see the Deployment only at its end.
   - Exit 0 ends the wait.
   - On any other exit before the time is up, the run reads the Deployment. If it holds this run's
     image and the four-field test says the rollout is complete, the run remembers it **was seen
     complete during the wait**. A **new**
     `ProgressDeadlineExceeded` (none in the before picture, and the controller has seen this run's
     generation) ends the wait as a failure Kubernetes itself reported. This early end applies to
     the wait after the change only, never to the settle check (step 8).
   - Otherwise it sleeps 5 s and runs `rollout status` again with the time that is left. One API
     blip, or an old condition, never ends the wait.
   - **The last seconds are never slept away.** With 5 s or less left it sleeps only until 2 s are
     left and asks again; a call that fails at once is then repeated each second until the time is up.
     So a rollout that becomes healthy in the last seconds of the wait is green. The settle check
     (step 8) does the same.
6. **Read the Deployment again** (3 tries) and decide. The first row that matches wins:

   | # | What the read shows | State | Undo? |
   |---|---|---|---|
   | a | The read failed | `unverified`, exit 1 | No |
   | b | The container's image is not this run's image | `superseded`, exit 1: "another change replaced this run's image: this run set `<X>`, the workload now has `<Y>`. This run's commit is not live. Nothing was written and nothing was undone." | No |
   | c | The wait passed | `rolled-out`, or `unchanged` / `no-replicas` (see [Results](#results)) | No |
   | d | The wait did not pass, but the Deployment's own status shows the rollout complete (the four-field test), or it was seen complete during the wait and the image is still this run's | `unverified`, exit 1: "the wait could not confirm the rollout, but the Deployment reports it complete. The usual cause is an identity that may not `list`/`watch` deployments. Nothing was undone." When it was seen complete during the wait, the sentence ends with "It was seen complete during the wait." A healthy rollout that later loses one pod is therefore never undone. | No |
   | e | The wait did not pass, the status is incomplete, and every rule below holds | Diagnostics first, then step 7 | **Yes** |
   | f | The wait did not pass, the status is incomplete, and some rule below does not hold | `failed`, exit 1, diagnostics, and the sentence of the lowest-numbered rule that does not hold (when several fail, only that one is printed) | No |

7. **Undo: one request** (see below). Accepted: step 8. A request that fails but already took effect
   (the client got an error, the server applied the patch) is recognised: after a failed patch and a
   successful read, if the Deployment already holds the earlier values (the image of the container
   named `svc_name` is the earlier image, and every `APP_VERSION` entry the patch touches is as in
   the before picture), the undo counts as applied and the run goes on to step 8. Otherwise: rejected
   because a tested field changed: `superseded`, nothing undone. Rejected otherwise, after one retry
   from a fresh read: `undo-failed`. The messages name the exit status of the patch itself and print
   the last line of its stderr, not the status of the read after it.
8. **Settle check.** The same wait loop as step 5, for at most
   `rollout_timeout_seconds` and never longer than the time the job has left (at least 10 s), then a
   read. So one API blip is not reported as unsettled. In this loop a missed-deadline condition
   (`ProgressDeadlineExceeded`) **never ends the wait early**: only a pass of `rollout status` or the
   end of the time does. The reason: the condition that triggered the undo can still be on the
   Deployment just after the patch, because the controller rewrites it only when the rollout
   progresses. Example: `rollout status` fails once with the old condition still present, then
   passes: `undone`. Earlier image and rollout complete: `undone`.
   Earlier image, not complete or unreadable: `undo-unsettled`. A third image: `superseded`. All exit 1.
9. **Success paths only.** A best-effort read of the digest the ready pods report (`image_digest`),
   then the **one** `kubectl annotate jgd.dev/commit=<sha>`, when `commit` is set (with
   `--dry-run=client` under `dry_run`). No other place annotates.

One gap remains: another change can land between steps 6 and 9 on the success path. It is one API
call wide.

## What happens, in order: Helm path

Nothing is rolled back automatically. The run waits, goes red, and prints how to recover.

1. **Does Helm wait?** `helm_extra_args` is split exactly as a command line is split: on any run of
   spaces, tabs and newlines, with no `*` expansion, so a flag on the second line counts. The action
   adds `--wait` unless `helm_extra_args` already holds a `--wait`
   flag. Bare `--wait`, `--wait=true`, `--wait=watcher` and `--wait=legacy` wait. `--wait=false` and
   `--wait=hookOnly` turn waiting off (`hookOnly` needs Helm 4.1.0 or later, `watcher` and `legacy`
   need Helm 4; an older Helm refuses the flag and the run is red, nothing changed): the run is then treated like `rollout_timeout_seconds: 0`, with a
   warning that names the flag, state `not-waited`, `verified=false`: "**rollout not verified**:
   `<flag>` in `helm_extra_args` turns waiting off."
   Except under `dry_run` or with `rollout_timeout_seconds: 0`, the action **refuses**, before any change
   (state `refused`, "Nothing was changed"), a `--wait=<value>` that is none of those five, and any
   `--namespace`, `--namespace=...`, `-n` or `-n...` in `helm_extra_args`: the `namespace` input sets the
   namespace, and the history would be read from another namespace than the release.
   Under `dry_run` it refuses any `--dry-run=<value>` in `helm_extra_args` other than `client`,
   `server` and `true`. Helm takes the last `--dry-run` it is given, so `--dry-run=none` there would
   turn the dry run into a real upgrade.
   `mode: validate` makes the same refusals, so a caller that retags first is stopped before it writes.
2. **Read the newest revision number `L`:** `helm history <release> --namespace <ns> <connection
   flags> --max 20 -o json`, 3 tries. Every Helm read carries `--namespace` and the caller's
   connection flags taken from `helm_extra_args`: `--kubeconfig`, `--kube-context`,
   `--kube-apiserver`, `--kube-token`, `--kube-as-user`, `--kube-as-group`, `--kube-ca-file`,
   `--kube-tls-server-name`, `--kube-insecure-skip-tls-verify`, in both the `--flag value` and
   `--flag=value` forms. **Only an answer that says "release: not found" means a first install**
   (`L` = 0). Any other failed read means `L` is unknown: the run warns and goes on, and is never
   reported as a first install.
3. `timeout -s INT -k 20 <budget> helm upgrade --install <release> <chart> --namespace <ns> --set
   image=<image> [--values ...] [--wait] <helm_extra_args> --timeout <t>s`.
   - The action's `--timeout` comes last, so it wins. A `--timeout` in `helm_extra_args` produces a
     warning that it is ignored and names `rollout_timeout_seconds`.
   - Under `dry_run`: `--dry-run`, no `--wait`, no outer limit. With `0`: today's command. Helm's
     stdout (the rendered manifest) is printed in the log between `::stop-commands::<random token>`
     and `::<token>::`, so a manifest line cannot act as a workflow command. **A chart's Secret
     objects appear in a dry-run log**, as they did before this action existed. A real run never
     prints Helm's stdout. A failed dry run is state `failed`, "helm upgrade --dry-run failed.
     Nothing was changed.", with Helm's last error line, no diagnostics and no recovery command.
   - **At least 30 s of budget** are checked immediately before every `helm upgrade` that waits,
     after the history read and after the busy sleep. Below 30 s: state `refused`, with the busy
     sentence below when the release was busy, otherwise "less than 30 s of the job's time is left
     for helm upgrade; raise timeout_minutes. Nothing was changed." The budget part of `timeout` and
     `--timeout` is therefore never below 30 (and never 0, which GNU `timeout` reads as no limit).
   - **A busy release.** Helm refuses an upgrade while another operation holds the release
     ("another operation (install/upgrade/rollback) is in progress"). When the action waits, on that
     answer it
     waits 10 s, reads the newest revision again, and tries again, in that order, while at least 30 s
     of budget remain (the sleep is never longer than the budget less 30 s). When the budget is unknown
     (a direct caller that passes no `started_at` or no `job_timeout_minutes`), it retries for at most
     `rollout_timeout_seconds` instead. When the action does not
     wait (`rollout_timeout_seconds: 0`, `--wait=false`), or under `dry_run`, the answer ends the run at
     once with the same `refused` sentence. The read comes after the
     sleep so that an operation that ends inside those 10 s does not move the revision under this run
     and make a good deploy look `superseded`. Then state `refused`: "another Helm operation on `<release>` is still in progress.
     Nothing was changed. If no run is active, a killed run left it; `helm history` shows it." The
     retry exists so that a rollback started while a bad deploy is still waiting does not fail at once.
4. **Exit 0 and Helm waited: confirm it is this run's revision.** The action reads the history again.
   - The newest revision is `L+1` and `deployed`: state `rolled-out`, `verified=true`. It means Helm
     reported every resource ready, and this run's revision is the live one.
   - A newer revision: `superseded`, exit 1: "a newer revision `<N>` of `<release>` replaced this
     run's revision `<L+1>`. This run's commit is not live. Nothing was undone."
   - The read failed, or `L` is unknown: `unverified`, exit 1: "`helm upgrade` succeeded but the
     release history could not be read, so this run cannot confirm its revision is live."

   Helm does not tell the action which workload it rolled, so there is no image check and no digest.
5. **Any other exit: red, and the recovery command.** State `failed`. State `unverified` instead when
   revision `L+1` is **seen in the history read after the failure** and Helm's error is a **refused
   read**: it says "forbidden", every refused verb in it is `get`, `list` or `watch`, and it does not
   say "could not get information about the resource", "pre-upgrade hooks failed" or "pre-install hooks
   failed". Helm applied the release but was not
   allowed to check it, so the workload may be healthy while Helm's history shows the revision as
   failed: "Helm applied revision `<L+1>` but was **not allowed to check it**: it needs read access
   to every kind in the chart, including **ReplicaSets**." The number is never printed from an
   unknown `L`. A refused write ("cannot create resource ...") is state `failed`: Helm did not apply
   the whole release. So is "could not get information about the resource": Helm reads each object
   just before it applies it, and that read was refused. So are the two hook errors: those hooks run
   before Helm applies anything.

   What the run may say about new revisions depends on what it could read after the failure:
   - The history was read after the failure, `L` is known, and its newest revision is not above `L`:
     "Helm created no new revision. **Nothing was changed.**" No rollback command.
   - The read says "release: not found" and `L` was 0 (a first install): state `failed`, "the first
     install of `<release>` failed and no release remains. There is no earlier release to go back
     to."
   - Every other case is **unknown** (the read failed, `L` is unknown, or "release: not found" with
     `L` above 0): state `failed`, the recovery text is printed, and the closing sentence is
     "helm upgrade of `<release>` failed, and this run could not tell whether Helm created a new
     revision. See the recovery command above; nothing was rolled back."
   - The error "another operation (install/upgrade/rollback) is in progress" is state `refused`
     whether or not the action waits (see step 3).
   - When `helm_extra_args` holds `--atomic` or `--rollback-on-failure`, bare or with any value Helm
     reads as true (`1`, `t`, `T`, `true`, `TRUE`, `True`), Helm may have rolled back by itself. The
     last such flag counts, so a later `--atomic=false` turns it off. Then the recovery text and the
     closing sentence, in state `failed` and in state `unverified`, never say "NOT rolled back" or
     "nothing was rolled back". They say:
     "helm_extra_args asks Helm to roll back by itself; check helm history `<release>` --namespace
     `<ns>` to see what is live."

   The run prints the status word and the revision (`helm status -o json`, reduced to those two),
   and then:
   - "NOT rolled back. To go back: `helm rollback <release> <R> --namespace <ns> --wait`", plus the
     caller's kube context, for example `--kube-context <ctx>`. Never a token. `R` is the newest
     revision whose status is `deployed`; only if there is none, the newest `superseded`. A
     `superseded` revision can be one that had failed and was later replaced, so it is the second
     choice, and the message says which kind `R` is.
   - "That command is not run for you. It can itself stop halfway and leave the release
     `pending-rollback`; if it does, run it again."
   - No such revision (a first install, or nothing ever succeeded): "there is no earlier release to
     go back to. Fix the chart or the image and re-run; the next run upgrades over the failed release."
   - The history could not be read: the two commands in general form (`helm history ...`, then
     `helm rollback ... <revision>`).

   The printed command carries `--kube-context` only; no other connection flag is printed, because a
   path on the runner means nothing to the reader.

   A caller's own `--atomic` or `--rollback-on-failure` in `helm_extra_args` keeps working. The run is
   still red and prints what the history shows.

### Helm recovery command

```
helm rollback <release> <R> --namespace <ns> [--kube-context <ctx>] --wait
```

It is printed, never run. The action does not roll Helm back for the caller.

## When the kubectl undo happens

On the kubectl path, when the new pods do not come up, the run goes red and puts the old version back,
by default. The run stays red after a successful undo, and the success marker is never posted.

**Every one of these seven rules must hold.** If one does not, the run is red with state `failed`
(or the state of step 6 rows a, b, d) and one sentence naming the rule. When several rules fail at
once, only the sentence of the lowest-numbered one is printed.

| # | Rule | If not: the sentence |
|---|---|---|
| 1 | kubectl path, a Deployment, `undo_on_failure` true, not `dry_run`, `rollout_timeout_seconds` above 0 | CronJob, Helm, wait off: nothing to say. `undo_on_failure: false`: "NOT put back: `undo_on_failure` is false" |
| 2 | **The workload was healthy before this run changed it:** the first read passed the "healthy before the run" test above | "The workload was already not healthy before this run began (`<n>` of `<m>` ready), so there is no working version to put back. Nothing was put back." Here `<n>` is `status.readyReplicas` (absent counts as 0) and `<m>` is `spec.replicas`. This also covers a run that starts while another workflow's bad deploy is still rolling out. |
| 3 | **Only this run changed the Deployment:** both change commands succeeded, and each returned object's `generation` was exactly one above the picture before it | "Another change reached the Deployment at the same time as this run's, so this run cannot tell its own change apart. Nothing was put back." |
| 4 | **The earlier version can be named:** the image reference changed, or it is pinned by digest (`@sha256:`) | "The image reference did not change (a re-used tag); putting back a reference cannot put back the earlier content. Nothing was put back." No by-hand command is printed, because it would set the image to the value it already has. |
| 5 | **The failure is proven, not assumed:** either the full `rollout_timeout_seconds` the caller asked for has passed, not shortened by the job's time, or the Deployment carries a `ProgressDeadlineExceeded` that was not there before the run and that the controller set after seeing this run's change. An early exit of `rollout status` is never enough; the action keeps waiting. | "The wait was cut from `<R>` s to `<W>` s by `timeout_minutes: <T>`; that is not proof of failure. Nothing was put back." |
| 6 | **A fresh read agrees:** the workload still holds this run's image, and its own status shows the rollout incomplete | Step 6 rows b and d |
| 7 | **The server agrees:** the tests inside the undo request pass | State `superseded`: "another change replaced this run's values just before the undo; nothing was undone." |

### What is restored

The undo list: the image of the container named `svc_name`, and the `APP_VERSION` entry of every
container and init container, each put back to the value in the before picture (or removed, where it
did not exist). The annotation needs no restore: a failing run never wrote it. Nothing else is touched.
Everything is restored in **one** request, so the undo is one rollout.

### The request

`kubectl patch deployment/<svc> --type=json -p <patch>`. For each entry the patch holds a `test` (the
container at this position still has this name, and the field still holds exactly what this run set)
and then the `replace`, `add` or `remove` that restores it. The image of the container named
`svc_name` is always tested, even when this run did not change it, so an undo never edits a workload
that someone else has rolled to another image:

```json
[{"op":"test","path":"/spec/template/spec/containers/0/name","value":"api"},
 {"op":"test","path":"/spec/template/spec/containers/0/image","value":"<this run's image, as stored>"},
 {"op":"replace","path":"/spec/template/spec/containers/0/image","value":"<the earlier image>"},
 {"op":"test","path":"/spec/template/spec/containers/0/env/2","value":{"name":"APP_VERSION","value":"<new>"}},
 {"op":"replace","path":"/spec/template/spec/containers/0/env/2","value":{"name":"APP_VERSION","value":"<old>"}}]
```

A JSON patch is applied whole or not at all. A failed `test` rejects it, and the API server answers
422. So the check and the undo are one step, with no window between them.

### Edge cases

- **`revisionHistoryLimit: 0`.** No effect. The undo uses the before picture, not ReplicaSet history.
- **`Recreate` strategy.** The old pods stop first, so the service is down from the moment the new pods
  fail until the undo's pods are ready. Under RollingUpdate the old pods keep serving while the new
  ones fail, so an undo usually costs nothing. The undo shortens an outage. It cannot prevent one.
- **An undo restores references, not content.** A tag that was moved or re-pushed since the earlier
  deploy points at new content. Only digests (`@sha256:`), or one tag per commit, make the undo exact.
- **A cancelled or killed job is not undone.** A cancel is a person saying stop. When the workload was healthy
  before the run, the by-hand command is printed before the wait starts (step 4); otherwise only the
  notice is.
- **`rollback-service`** follows the same rules. Its usual case is rule 2: an operator rolls back
  because the live version is failing to come up. If the rollback target fails too, nothing is put
  back, and the message (printed when `operation` is `rollback`) is: "The workload is on the rollback
  target `<V1>`, which did not start. The version before it (`<V2>`) was already failing, so there is
  no working version to put back. Nothing was put back." When the live version was running (healthy pods, wrong
  behaviour) and the rollback target cannot start, the workload is put back to the version the operator
  was leaving, at full capacity, and the message says: "The rollback target `<V1>` did not start. The
  workload was put back to `<V2>`, the version this rollback was meant to replace. It is NOT on the
  rollback target."

### The closing message per state

Always exit 1. Messages print image references, never an environment value.

- `undone`: "Rollout of `<X>` to `<ns>/<svc>` failed after `<N>` s. The workload was put back to `<Y>`
  and is healthy again. This run is red; no Deployment record and no annotation were written, so the
  environment still shows the earlier commit as live. Fix the image and re-run."
- `undo-unsettled`: "... The earlier values (`<Y>`) were put back, but the workload was not seen
  healthy within `<M>` s. Check it in the cluster."
- `undo-failed`: "... and the undo was not applied (`<reason>`). The workload still has `<X>`, which is
  not healthy. To put it back by hand: `kubectl -n <ns> set image deployment/<svc> <svc>=<Y>`, or run
  `rollback-service`. That command does not restore `APP_VERSION`."
  When the undo request failed **and** the workload could not be read after it, nobody knows whether
  the server applied it, and the message says so: "... and it is **unknown whether the undo was
  applied** (kubectl patch exited `<N>` and the workload could not be read). The workload has `<X>` or
  `<Y>`. Check it in the cluster." The same by-hand command follows.
- `failed`: the sentence of the lowest-numbered rule that does not hold, from the table, then the
  same by-hand command with the same `APP_VERSION` sentence. **No by-hand command is printed
  whenever the workload was not healthy before the run (whatever the sentence), and none for rule 4
  (a re-used tag).**
- `superseded`, `unverified`, `paused`, `refused`: the sentence given at the step above. Each says
  what was and was not changed.

## Results

What each run leaves behind.

| Situation | Run | State, `verified` | Workload afterwards | Annotation and marker |
|---|---|---|---|---|
| Healthy rollout | Green | `rolled-out`, `true` | This run's image | Written |
| **kubectl: rollout proven failed, undo worked** | **Red** | `undone`, `false` | **The earlier image and `APP_VERSION`, healthy** | Not written; both still name the earlier commit, which is what runs |
| kubectl: old values put back, not seen healthy in time | Red | `undo-unsettled`, `false` | The earlier values; health unknown | Not written |
| kubectl: the undo was not applied | Red | `undo-failed`, `false` | This run's image, not healthy. Unknown when the undo request failed and the workload could not be read after it; the message says which. | Not written |
| Rollout failed and nothing was put back: any Helm failure; `undo_on_failure: false`; the workload was already failing before the run; the wait was cut short; any other rule above | Red | `failed`, `false` | As this run left it. The message says why nothing was put back and how to recover. | Not written |
| Another deploy overtook this one | Red | `superseded`, `false` | The other run's image; untouched by this run | Not written |
| The wait could not confirm it (kubectl row d, Helm step 5), or a read-back failed | Red | `unverified`, `false` | This run's image | Not written |
| Deployment is paused (and the run waits) | Red, before any change | `paused`, `false` | Unchanged | Not written |
| Unreadable workload; Helm release busy; Helm without time | Red, before any change | `refused`, `false` | Unchanged | Not written |
| `spec.replicas` is 0 | Green with a warning "no pod was started; this image is unproven" | `no-replicas`, `false` | This run's image | Written |
| Same image string as before, including a re-used mutable tag | Green if what runs is healthy. Notice: "the image reference did not change; no rollout was started". | `unchanged`, `true` if healthy | Unchanged | Written |
| CronJob | Green | `cron-updated`, `false` | The new image, first used at the next scheduled run | Written |
| `rollout_timeout_seconds: 0` (a paused Deployment included), or the caller's `--wait=false` / `--wait=hookOnly` | Green, warning | `not-waited`, `false` | This run's image, unchecked | Written |
| `dry_run` | Green | `dry-run`, `false` | Unchanged | Not written |
| Job cancelled or killed during the wait | Cancelled | (no outputs promised) | This run's image. Nothing is undone; the by-hand command was printed before the wait when the workload was healthy before the run. | Not written |

The annotation `jgd.dev/commit` means "the last commit a run proved live". A failing run never writes
it, and an undone run never did, so after an undo both the annotation and the deployment marker still
name the earlier commit, and the earlier commit is what runs. A re-run of the failed commit and of the
earlier one both pass the forward-only guard.

## Timeouts and the time budget

A job that hits its `timeout-minutes` is cancelled without a verdict, and a Helm upgrade killed
mid-wait can leave the release `pending-upgrade`. So the wait must end before the job does.

- `mode: validate` records `started_at`. At roll time:
  `budget = job_timeout_minutes * 60 - (now - started_at) - 60`, and
  `wait = min(rollout_timeout_seconds, budget)`. No time is set aside for the undo: the undo is one
  request, and its settle check uses at most `rollout_timeout_seconds` of what is left, at least 10 s.
- A shortened wait prints a warning with both numbers: "the wait was cut from `<R>` s to `<W>` s by
  `timeout_minutes: <T>`". **A wait that the budget cut short never leads
  to an undo** (rule 5): running out of the job's time is not proof that the pods failed. Example:
  `source_wait_seconds: 900` in a 20-minute `promote-image` job can leave about 140 s for a 300 s
  wait. A healthy rollout that needs 200 s then ends red with state `failed` and "the wait was cut
  from 300 s to 140 s by `timeout_minutes: 20`; nothing was put back; raise `timeout_minutes`". The
  workload keeps rolling out and becomes healthy.
- Example, defaults: a 15-minute job reaches the roll after 3 minutes. Budget 660 s, wait 300 s (not
  shortened), 360 s left for an undo and its check.
- **kubectl with almost no budget:** the wait is at least 10 s, with a warning. A kubectl roll, and so
  a kubectl rollback, is never refused for lack of time.
- **Helm is bounded from outside as well.** Helm's `--timeout` is the time to wait for any individual
  Kubernetes operation, so a 4-minute hook plus a 5-minute wait is 9 minutes under `--timeout 5m`.
  The whole command runs under `timeout -s INT -k 20 <budget>`. Helm handles the interrupt and marks
  the release failed instead of leaving it pending. Where the runner has no `timeout` command, the
  action warns and runs Helm with its own `--timeout` only.
- **Helm with less than 30 s of budget:** stop before `helm upgrade`, state `refused`, "raise
  `timeout_minutes`". The check is made again immediately before each `helm upgrade`, after the
  history read and the busy sleep. Not under `dry_run`, with `rollout_timeout_seconds: 0`, or when the caller turned
  waiting off: those runs do not wait. So no kubectl caller goes red merely for a short
  `timeout_minutes`, but a Helm caller that waits needs at least 30 s left.
- Why 300 s: Helm's own default `--timeout` is `5m0s`, and 300 s fits inside every default job timeout
  of the four workflows.

A healthy service that needs longer than the wait is undone on the kubectl path. Such a service must
raise `rollout_timeout_seconds`.

## Cluster permissions

There is **no permission pre-check**. A `can-i` answer is unreliable for a Role limited by
`resourceNames`, would refuse deployers that work, and could stop a rollback. A missing permission
shows up after the change, as state `unverified`.

| Purpose | Verbs |
|---|---|
| `set image`, `set env`, `annotate`, the reads by name | `get`, `patch` on deployments / cronjobs |
| The undo (one `kubectl patch`) | `patch`, `get` on deployments |
| `rollout status` | `list`, `watch` on deployments |
| Diagnostics and the digest, best-effort | `list` on replicasets, pods, events. A refusal only shortens the output. |
| Helm's `--wait` | Read access to every kind the chart creates, **and to ReplicaSets**: Helm looks up the new ReplicaSet of each Deployment and does not retry a 403. |
| `helm history` | The release records `helm upgrade` already reads |

A Helm deployer that lacks read access to ReplicaSets goes red with state `unverified`. It needs that
access, or the caller can pass `--wait=false`.

Google's predefined `roles/container.developer` holds all of these.

## What a failure prints, and what it never prints

The goal: someone without cluster access can tell a pull failure from a crash, an out-of-memory kill,
a failed probe or an unschedulable pod. There is no container-log option.

**One rule for every piece of Kubernetes text.** Text reaches the log from three places, and each can
carry application or secret text: an event message, a container's waiting message, and a condition
message. One function, `safe_message <source> <reason> <message>`, and one list handle all three. The
reason is always printed. The message is printed, cut to 300 characters, only when the reason is on the
list. Otherwise the line says "message withheld; read it in the cluster".

| Source | Reasons whose message is printed |
|---|---|
| Events | `FailedScheduling`, `Pulling`, `Pulled`, `ErrImagePull`, `ImagePullBackOff`, `BackOff`, `Killing`, `OOMKilling`, `FailedMount`, `ScalingReplicaSet`, `ProgressDeadlineExceeded`; and `Failed` only when the message starts with "Failed to pull image" |
| Container waiting | `ContainerCreating`, `PodInitializing`, `ErrImagePull`, `ImagePullBackOff`, `ErrImageNeverPull`, `InvalidImageName`, `CrashLoopBackOff`, `CreateContainerConfigError` |
| Conditions | `MinimumReplicasAvailable`, `MinimumReplicasUnavailable`, `NewReplicaSetAvailable`, `NewReplicaSetCreated`, `FoundNewReplicaSet`, `ReplicaSetUpdated`, `ProgressDeadlineExceeded`, `DeploymentPaused`, `DeploymentResumed` |

`Failed` is narrowed because the kubelet uses that one reason for a container that could not be created
or started, with the runtime's own error text as the message.

Withheld on purpose: `Unhealthy`, `FailedPostStartHook`, `FailedPreStopHook`, `PostStartHookError`,
`FailedCreate`, `CreateContainerError`, `RunContainerError`, every other `Failed`, and every reason not
listed.

**Printed**, with that rule applied:

- the `rollout status` or Helm error line;
- the last line of kubectl's stderr when a change command or the read of the Deployment fails;
- under `dry_run` on the Helm path only: Helm's stdout, between `::stop-commands::<token>` and
  `::<token>::` (see Helm step 3);
- the Deployment's conditions and ReplicaSet counts;
- per pod selected by the Deployment's `matchLabels` (Helm: `app.kubernetes.io/instance`): its name,
  phase, and per container ready, restart count, waiting reason, terminated reason and exit code, last
  terminated reason and exit code;
- the last 30 events of those objects;
- one closing `::error::`: workload, namespace, seconds waited, state, what the workload holds now, and
  how to recover;
- a step summary: a "### Rollout" heading and a bullet each for `state`, `verified`, `image`,
  `previous_image` and `waited_seconds`.

**Never printed:** `kubectl describe pod`, the pod spec, the container termination message, the plain
`helm status` (its NOTES section is where charts print generated passwords), an environment value, and
a Helm connection token. A real Helm run does not print Helm's stdout either (only a dry run does,
and then a chart's Secret objects are in the log).

## Caveats

- **Without a readiness probe, a container that starts and then crashes can still pass.** The wait
  proves that Kubernetes reports the pods ready. A pod with no readiness probe is ready as soon as its
  container starts. Add a readiness probe to every workload that rolls through this action.
- **An undo restores references.** It puts back the earlier image reference and `APP_VERSION`. If a
  mutable tag was moved or re-pushed since, the content behind it is new content. Only digests, or one
  tag per commit, make the undo exact.
- **The Helm path never undoes.** `undo_on_failure` has no effect there. The run prints the command to
  go back and does not run it.
- **A cancelled or killed job is not undone.**
