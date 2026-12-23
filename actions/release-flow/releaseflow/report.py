"""Markdown summary of a release run, for $GITHUB_STEP_SUMMARY and the PR comment."""

from __future__ import annotations

# Texts of publish.py that name a way to finish this same release: the status that says no
# deploy was started, an unconfirmed start, and a publish that got no answer. Release mode prints
# none of them.
_FINISHABLE = ("published-not-started", "deploy start not confirmed: ",
               "the publish got no answer (")


def render(stage, result, detail="", drafts=None, statuses=None):
    ok = result == "success"
    lines = [f"## Release run: {'succeeded' if ok else 'FAILED'}", ""]
    lines.append(f"- Stage: **{stage}**")
    if detail:
        lines.append(f"- Detail: {detail}")
    if drafts:
        lines += ["", "### Draft releases that exist", ""]
        lines += [f"- `{repo}` ({'release id ' + str(rid) if isinstance(rid, int) else rid})"
                  for repo, rid in drafts.items()]
    if statuses:
        lines += ["", "### Repos", "", "| repo | status |", "|---|---|"]
        lines += [f"| {repo} | {st} |" for repo, st in statuses.items()]
        live = [r for r, s in statuses.items() if s == "published+live"]
        lines += ["", f"Live: {', '.join(live) if live else 'none'}"]
    if not ok and any(mark in detail for mark in _FINISHABLE):
        lines += ["", "Follow the way out in the detail above; only services that are still drafts "
                  "need a new release PR (docs/release-flow.md \"Dispatch mode\")."]
    elif not ok:
        lines += ["", "The versions in this run are burned: nothing was deleted. Fix the cause "
                  "and open a NEW release PR with bumped versions (docs/release-flow.md "
                  "\"After a failure\")."]
    return "\n".join(lines) + "\n"
