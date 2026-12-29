#!/usr/bin/env python3
"""What the register derives instead of listing (docs/repos-register.md sections 13 and 14). Pure: no
network, no clock, no environment. Two derived accounts: the test sign-in account `<d>-tester` and the starter
`<job>-invoker` of a Cloud Run job.

    derive(reg) -> list of dicts, one per `test_signin` entry, in register order:

        "name"          "<d>-tester" (the short account name)
        "service"       <d>, the entry's cloud_run
        "declared_in"   the register repo whose `deploys` holds the key
        "sign_in_repo"  test_signin.repo, a repository of `org` (it need not be in the register)
        "environment"   test_signin.environment
        "retired"       True when the entry says `retire: true`
        "mode"          "report" or "enforce": that of `declared_in`, never of the sign-in repo
        "description"   the fixed description, without the marker (F6 puts the marker in front)

The list is empty outside `accounts: project-owned`. Call it on a register that
`repos_plan.validate_core` and `repos_plan.validate_accounts_mode` accept; it judges nothing itself.

    derive_starters(reg) -> list of dicts, one per `cloud_run_job` entry that has `starter`, in register order:
        "name" (`<job>-invoker`), "job", "region", "runs_as", "declared_in", "overrides" (bool), "attached_by",
        "mode" (that of `declared_in`), "description" (without the marker). Empty outside the mode, as `derive`.

Section 14, not gated on the mode:

    derive_deployers(reg) -> one dict per cloud_run service, in register order: "name" (`<d>-deployer`),
        "service", "repo", "environment" (the resolved value or None), "linked" (the repo lists the deployer in
        gcp.service_accounts), "mode". Call it on an accepted register, as `derive`.
    environment_fact(env_reg, org, repo, env) -> one of eight names (section 14.4); "ok" is the only good one.
    main_only_breaks(reg, repo, rule) -> the pairs of `rule` that `main_only: true` does not allow.
"""

import re

import repos_env_plan
import repos_plan

DESCRIPTION = "Test sign-in account of {} (standard kind test_signin; derived by the register, do not edit)"
STARTER_DESCRIPTION = "Starter account of Cloud Run job {} (standard kind starter; derived by the register, do not edit)"


def derive_starters(reg):
    if not repos_plan.accounts_mode(reg):
        return []
    repos = {r["name"]: r for r in reg["repos"] if isinstance(r, dict) and isinstance(r.get("name"), str)}
    out = []
    for who, _i, dep in repos_plan._deploy_entries(reg):
        job, starter = dep.get("cloud_run_job"), dep.get("starter")
        if not isinstance(job, str) or not isinstance(starter, dict):
            continue
        out.append({"name": f"{job}-invoker", "job": job, "region": dep.get("region"), "runs_as": dep.get("runs_as"),
                    "declared_in": who, "overrides": starter.get("overrides") is True,
                    "attached_by": list(starter.get("attached_by") or []),
                    "mode": repos_plan.mode_of(reg, repos[who]), "description": STARTER_DESCRIPTION.format(job)})
    return out


def derive(reg):
    if not repos_plan.accounts_mode(reg):
        return []
    repos = {r["name"]: r for r in reg["repos"] if isinstance(r, dict) and isinstance(r.get("name"), str)}
    out = []
    for who, _i, dep in repos_plan._deploy_entries(reg):
        d, ts = dep.get("cloud_run"), dep.get("test_signin")
        if not isinstance(d, str) or not isinstance(ts, dict):
            continue
        out.append({"name": f"{d}-tester", "service": d, "declared_in": who, "sign_in_repo": ts.get("repo"),
                    "environment": ts.get("environment"), "retired": ts.get("retire") is True,
                    "mode": repos_plan.mode_of(reg, repos[who]), "description": DESCRIPTION.format(d)})
    return out


def derive_deployers(reg):
    repos = {r["name"]: r for r in reg["repos"] if isinstance(r, dict) and isinstance(r.get("name"), str)}
    out = []
    for d, (who, environment) in repos_plan.service_environments(reg).items():
        name = f"{d}-deployer"
        listed = (repos[who].get("gcp") or {}).get("service_accounts") or []
        out.append({"name": name, "service": d, "repo": who, "environment": environment,
                    "linked": name in listed, "mode": repos_plan.mode_of(reg, repos[who])})
    return out


def default_branch(reg, repo):
    """The name of `repo`'s default branch, from the register alone; `reg` None is one without `defaults`."""
    return repos_plan.effective(reg or {}, repo, "default_branch") or "main"


def main_only_breaks(reg, repo, rule):
    """The `(pattern, type)` pairs of `rule` that `main_only` does not allow, in the rule's order: everything but
    the default branch, as a branch. `reg` holds the Environment's entry, `repo` is that repo's entry; `reg`
    None is a register without `defaults`. The text is compared, not what a pattern matches."""
    default = default_branch(reg, repo)
    return [(pattern, kind) for pattern, kind in rule if (pattern, kind) != (default, "branch")]


def _own_rule(entry):
    """The pairs of an Environment's entry as written, branches then tags; what is not a list of strings is
    left to `validate_repo`."""
    return [(v, kind) for key, kind in (("branches", "branch"), ("tags", "tag"))
            if isinstance(entry.get(key), list) for v in entry[key] if isinstance(v, str)]


def environment_fact(env_reg, org, repo, env):
    """Is `env` of `org`/`repo` listed, with a rule, in the register F9 reads (`env_reg`)? The first row of
    section 14.4 that applies: other-org, repo-absent, not-listed, report, tag-rule, no-rule, match-all, ok."""
    if env_reg.get("org") != org:
        return "other-org"
    entry = next((r for r in env_reg.get("repos") or [] if isinstance(r, dict) and r.get("name") == repo), None)
    if entry is None:
        return "repo-absent"
    envs = entry.get("environments")
    envs = envs if isinstance(envs, list) else []
    wanted = [e for e in envs if (e.get("name") if isinstance(e, dict) else e) == env]
    if not wanted:
        return "not-listed"
    if repos_plan.mode_of(env_reg, entry) != "enforce":
        return "report"
    rules = [(e, _own_rule(e)) for e in wanted if isinstance(e, dict)]
    # judged from the entry itself, never from validate_repo's return: F9 refuses such a rule and returns nothing
    if any(e.get("main_only") is True and main_only_breaks(env_reg, entry, rule) for e, rule in rules):
        return "tag-rule"
    others = [e for e in envs if isinstance(e, dict)]
    if any("main_only" in e and not isinstance(e["main_only"], bool) for e in others) \
            or any(e.get("main_only") is True and main_only_breaks(env_reg, entry, _own_rule(e)) for e in others) \
            or repos_env_plan.validate_repo(entry, [], reg=env_reg) is None:
        return "no-rule"
    if any(re.fullmatch(r"[*?/]+", pattern) for _e, rule in rules for pattern, _kind in rule):
        return "match-all"
    return "ok"
