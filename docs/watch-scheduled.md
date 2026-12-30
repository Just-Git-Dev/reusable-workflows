# watch-scheduled

One workflow that a repo schedules to watch its own scheduled workflows. It opens one issue for each scheduled workflow that failed, was cancelled, timed out, is stuck, is switched off or did not start. It comments while the problem lasts and closes the issue when a later scheduled run is green.

## Needs the first release after v8.9.0 (not released yet)

No released tag holds this workflow. Callers pin a release tag, so it cannot be called before the next release. Nothing has run against GitHub yet.

## Caller example

```yaml
name: Watch scheduled workflows
on:
  schedule:
    - cron: '17 5,17 * * *'
  workflow_dispatch:
permissions: {}
jobs:
  watch:
    permissions:
      actions: read
      contents: read
      issues: write
      pull-requests: read
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/watch-scheduled.yml@v8.10.0
```

The tag in the example is the current one and does not hold the workflow yet: pin the first release after it. Twice a day is an example, not a rule.

## One caller per repository

Give a repository one caller of this workflow. Two callers with different `exclude` lists close each other's issues.

## Permissions

The caller grants all four on the calling job. If one is missing the run ends as `startup_failure` with no log (`AGENTS.md`, "Traps that cost real debugging time").

| Permission | Needed for |
|---|---|
| `actions: read` | the list of workflows with their state, and their runs |
| `contents: read` | the directory `.github/workflows` on the default branch, each file in it, and the newest commit of a file |
| `issues: write` | open, comment on and close the watch's issues |
| `pull-requests: read` | the pull request of a commit, to learn when a new workflow file landed on the default branch |

## Inputs

All are optional. There are no outputs and no secrets.

| Input | Type | Default | Meaning |
|---|---|---|---|
| `exclude` | string | `''` | File names in `.github/workflows` that are never watched (`nightly.yml`), separated by commas or newlines. For a workflow switched off on purpose. A name that matches no file warns |
| `grace_minutes` | number | `120` | How late a scheduled start may be before it counts as missed. 0 to 1440 |
| `assignees` | string | `''` | GitHub logins, separated by commas or newlines, assigned to a NEW issue so that GitHub notifies them |
| `dry_run` | boolean | `false` | Read everything, write nothing, print what would be written |

## What counts as a problem

The watched files are those on the default branch that have a `schedule`, plus those that are not valid YAML, without the `exclude` list and without the caller of the watch. For each the first row that matches wins.

| Verdict | When |
|---|---|
| `disabled` | GitHub does not list the workflow, or its state is not `active` |
| `unreadable` | the file is not valid YAML, or one of its schedules cannot be read |
| `failed` | the newest finished scheduled run ended as `failure`, `cancelled`, `timed_out`, `startup_failure`, `action_required` or `stale` |
| `stuck` | the oldest unfinished scheduled run that is newer than the newest finished one started 24 hours ago or more |
| `missed` | the latest time the schedule was due, `grace_minutes` ago or earlier, has no run at or after it. For a file with no run yet, the time counts only when it is after the file landed |
| `green` | the newest finished scheduled run ended as `success` |
| `no-verdict` | anything else |

Only a run that began at or after the problem closes an issue: a re-run of the failed run, the stuck run finishing, or a later scheduled run. Hand-started runs are not read, so they neither open nor close an issue.

Problems alone do not make the watch red. It is red when it could not do its job: a bad input, a read or a write that failed, a call that took more than 60 seconds or a run of more than 8 minutes, or no workflow to watch.

## The issue

The title is `Scheduled workflow <file> needs attention`. The issue is found by a marker in the first line of its body, never by its title, and only when `github-actions[bot]` wrote it. A comment is added when the kind of problem or the run changes, or when the last report is at least 23 hours old. It closes when a scheduled run is green, or when the file is no longer watched. Of two issues for one file the lower number stays. An issue closed by hand while the problem lasts comes back as a new issue.

A watch run that fails opens, or comments on, the issue `The scheduled-workflow watch failed`. The next green watch run closes it.

## Schedules it understands

Five fields (minute, hour, day of month, month, day of week) with `*`, numbers, lists, ranges, `*/n`, `a-b/n` and `a/n` (from `a` to the field's maximum), and the names `JAN` to `DEC` and `SUN` to `SAT` in any case. Weekdays are 0 to 6. When neither day field starts with a star, a time matches if either matches; otherwise both must match (so a star with a step counts as a star, as in Vixie cron; GitHub does not document this case). `@daily` and the like are reported as unreadable.

A `timezone` on a schedule entry is honoured; without one the schedule is in UTC. A time that a spring clock change skips is due at the first minute after the gap. A time that occurs twice in autumn is due at its first occurrence.

## Starting it without a delay

A caller that wants a notice at once can give its watch caller a `workflow_run` trigger beside the schedule; the watch reads nothing about the event that started it. `workflow_run` needs a fixed list of workflow names, so keep the schedule: it is what covers a workflow nobody added to that list, and a run that never started.

## Adopting it

1. Start the caller by hand with `dry_run: true`.
2. Read the summary: one `verdict:` line per scheduled workflow.
3. Exclude what is switched off on purpose, then remove `dry_run` and let the schedule run.

## What it costs

One job per watch run, of under a minute for a small repo. On a private repo each run is billed as at least one minute. Each caller chooses its own cron; point 7 below says what a rare watch misses.

## What it cannot see

1. **The watch itself never starts.** A watch that is switched off (by hand, or by GitHub after 60 days without activity in a public repository), whose caller file is broken or deleted, or that cannot start because Actions is down or the account's spending limit is reached, reports nothing, and nothing inside the repo notices. Only an observer outside the repo's Actions could, and this workflow is not one.
2. **The watch fails and cannot write.** A second step reports a failing watch. It does not cover a GitHub API outage, issues switched off in the repo, or a caller that did not grant the four permissions; then the only signal is the red run.
3. **A notice nobody receives.** An issue reaches a person only if somebody watches the repo's issues or is named in `assignees`.
4. **Green but doing nothing.** The watch reads conclusions, not effects: a job that is green and only previews stays green here.
5. **Jobs outside GitHub Actions.** A Cloud Scheduler job or a Cloud Run Job is invisible to it; such work needs its own notice on the cloud side.
6. **Delay.** A problem is reported at the next watch run, and a missed start only after `grace_minutes`.
7. **What happens between two watch runs.** A job that fails at 06:00 and is green again at 12:00 is never reported by a watch that runs at 17:00; the same for one missed start that the next start covers. Run the watch at least as often as your most frequent scheduled job if every failure matters.
8. **A run that waits less than 24 hours** (no runner, or an Environment approval) is not reported until then. A workflow that fires more often than every 15 minutes can have more than 100 waiting runs in 24 hours, and is then not reported as stuck.
9. **A schedule that is removed, or a file that is deleted,** leaves the watched set without a notice; an open issue is closed as "no longer watched".
10. **False "missed" notices.** After a workflow is switched on again, after a schedule is moved to an earlier time, and when GitHub delays or drops a start under load, the watch reports "missed" until the next scheduled run is green. A new workflow whose merge time cannot be read ("merge time unread" in the summary) can get one too. An issue for a workflow that was switched on again, or whose schedule was repaired, stays open until its next scheduled run is green.
11. **"cancelled" includes replaced.** A scheduled run cancelled because a newer run of the same concurrency group replaced it is reported as failed, although the repo is healthy.
12. **Hand-started runs are not read.** A failed dispatch opens nothing, and a green dispatch closes nothing: an issue closes on a green scheduled run, or on a green re-run of the failed run. A workflow whose scheduled runs are only ever skipped gets no verdict.
13. **The repeated hour in autumn** of a schedule with a `timezone`: the watch expects the first of the two times.
14. **One caller per repository.** Two watch callers with different `exclude` lists close each other's issues. An issue closed by hand while the problem lasts is opened again as a new issue at the next watch run. Anyone who can write as `github-actions[bot]` in the repo (any workflow of the repo with `issues: write`) can write a report line.

## Needs and effects

- **Needs:** the four permissions above on the job token of the calling repo.
- **Effects:** opens, comments on and closes issues in the calling repo. Nothing else, and nothing outside that repo.

## Test cases

`tests/run_watch_scheduled_tests.py` runs the two shipped steps against a fake `gh`.

| Id | Case |
|---|---|
| W1 | inputs, permissions, concurrency, two bash steps and no `uses:` |
| W2 | each bad conclusion opens one issue; `success` is green; `skipped` and `neutral` give no verdict |
| W3 | a run going on after a failed one still reads `failed` |
| W4 | hand-started runs are not read |
| W5 | switched-off and unlisted workflows, each with its own text |
| W6 | listed workflows with no file on the branch are ignored |
| W7 | `.yaml` files count; directories are not read |
| W8 | missed starts, with and without an earlier run, and the grace time |
| W9 | a new file: merge time, the fallback to the commit date, another base branch |
| W10 | a later change of the file does not reset a missed start |
| W11 | cron forms |
| W12 | timezones and both clock changes |
| W13 | unreadable files and schedules; none of the file's text is copied unsafely |
| W14 | stuck runs, five queued daily runs included |
| W15 | one issue per file, and the 23 hours |
| W16 | a green run older than the problem closes nothing |
| W17 | a newer green run closes |
| W18 | each failed read ends the run with nothing written |
| W19 | a failed write makes the run red and the others are still written |
| W20 | assignees, refused and dropped |
| W21 | only the bot's issues and report lines count |
| W22 | duplicates |
| W23 | the caller of the watch |
| W24 | which files are watched, and nothing to watch |
| W25 | an excluded file's issue is closed |
| W26 | only the calling repo; names and branches are encoded |
| W27 | `dry_run` |
| W28 | bad input |
| W29 | pagination |
| W30 | reporting a failed watch |
| W31 | this page |
| S2 | a call that hangs ends the run red |
