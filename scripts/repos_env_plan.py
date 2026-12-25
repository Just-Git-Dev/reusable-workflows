#!/usr/bin/env python3
"""F9 planner: the GitHub environments a service repo needs, with their deployment branch/tag rule
(docs/repos-environments.md, docs/repos-register.md §3, §7.1, §8). Pure: no network, no clock.

    python3 scripts/repos_env_plan.py --feature environments --register repos.yaml --state state.json
                                      [--report-only]

Prints the §8 action list to stdout (exit 0), or nothing to stdout and one `error: <repo>: <reason>`
line per error to stderr (exit 1). The NEVER list is enforced by vocabulary: the write verbs are
`create-environment`, `add-branch-policy` and `remove-branch-policy`; there is no verb that deletes
an environment or writes a secret, variable, reviewer or wait timer. An environment the register
does not list gets `unmanaged-environment` and nothing else, in both modes.

State: {"repos": {"<repo>": {"exists": bool, "environments": {"<env>":
        {"custom_branch_policies": bool, "policies": [{"name": str, "type": "branch"|"tag"}]}}}}}
A policy is the pair (name, type). With custom policies off, live policies carry no meaning, so all
listed patterns are planned as additions (the apply step switches the policies on first).

`--report-only` plans every repo as `report`, marks a difference that lets in an unlisted ref with
`widened`, prints an `::error::` line to stderr (exit still 0) for a live rule that breaks
`main_only`, and compares each repo's `writers` with the state's `"writers": [{"writer": str,
"kind": "person"|"team", "permission": str}]`, the people and teams that can push.
"""

import argparse
import json
import re
import sys

import repos_plan

FEATURE = "environments"
MODES = ("report", "enforce")
ENV_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")   # fullmatch: `$` accepts a trailing newline


def act(repo, verb, details):
    return {"feature": FEATURE, "repo": repo, "action": verb, "details": details}


def patterns(env, key):
    return env.get(key) if isinstance(env.get(key), list) else []


def validate_repo(repo, errors, reg=None):
    """Return [(env_name, [(pattern, type), ...])] for a repo with `environments:`, or None."""
    who = repo["name"]
    envs = repo.get("environments")
    if envs is None:
        return None
    if not isinstance(envs, list):
        errors.append(repos_plan.err(who, "environments must be a list"))
        return None
    out, seen, ok = [], {}, True
    for i, e in enumerate(envs):
        if not isinstance(e, dict):
            errors.append(repos_plan.err(who, "environments[%d] must be a mapping" % i))
            ok = False
            continue
        name = e.get("name")
        if not isinstance(name, str) or not ENV_RE.fullmatch(name):
            errors.append(repos_plan.err(who, "environments[%d].name is required and must match "
                                              "^[A-Za-z0-9][A-Za-z0-9._-]*$ (max 100)" % i))
            ok = False
            continue
        first = seen.get(name.lower())
        seen.setdefault(name.lower(), name)
        if first is not None:       # GitHub's Environment names are not case sensitive: two entries are one rule
            errors.append(repos_plan.err(who, "environment %s is listed twice%s" % (
                name, "" if first == name else ": GitHub does not tell it from %s (letter case is ignored)" % first)))
            ok = False
        pats = []
        for key, typ in (("branches", "branch"), ("tags", "tag")):
            vals = e.get(key)
            if vals is None:
                continue
            if not isinstance(vals, list) or any(
                    not isinstance(v, str) or not v.strip() or not v.isprintable() for v in vals):
                errors.append(repos_plan.err(who, "environment %s: %s must be a list of non-empty "
                                                  "printable patterns" % (name, key)))
                ok = False
                continue
            pats.extend((v, typ) for v in vals)
        if ok and not pats:
            errors.append(repos_plan.err(who, "environment %s needs at least one of branches or tags"
                                         % name))
            ok = False
        pats = list(dict.fromkeys(pats))
        if "main_only" in e and not isinstance(e["main_only"], bool):
            errors.append(repos_plan.err(who, "environment %s: main_only must be true or false" % name))
            ok = False
        elif e.get("main_only") is True:
            import repos_derive     # here, not at top: repos_derive imports this module
            default = repos_derive.default_branch(reg, repo)
            for pattern, kind in repos_derive.main_only_breaks(reg, repo, pats):
                errors.append(repos_plan.err(who, "environment %s: main_only allows only the default branch %s: "
                                                  "remove the %s rule %s" % (name, default, kind, pattern)))
                ok = False
        out.append((name, pats))
    return out if ok else None


def plan_repo(repo, mode, wanted, live, report_only=False):
    name = repo["name"]
    out = []

    def write(verb, details, widened=False):
        # widened: the live Environment lets in a ref the register does not list (report_only only)
        out.append(act(name, verb, details) if mode == "enforce"
                   else act(name, "drift", dict(would=verb, **details,
                                                **({"widened": True} if report_only and widened else {}))))

    envs = live.get("environments") or {}
    for env, pats in wanted:
        cur = envs.get(env)
        is_open = False     # a rule that exists but names nothing: its first add is the widened entry
        if cur is None:
            write("create-environment", {"environment": env}, widened=True)
            have = set()
        else:
            on = cur.get("custom_branch_policies") is True
            have = {(p.get("name"), p.get("type")) for p in cur.get("policies") or []} if on else set()
            is_open = not on
        extra = [h for h in sorted(have, key=lambda h: (str(h[0]), str(h[1]))) if h not in pats]
        add = [p for p in pats if p not in have]
        for pname, typ in extra:
            write("remove-branch-policy", {"environment": env, "name": pname, "type": typ}, widened=True)
        for i, (pname, typ) in enumerate(add):
            write("add-branch-policy", {"environment": env, "name": pname, "type": typ},
                  widened=is_open and i == 0)
        if cur is not None and not (extra or add):
            out.append(act(name, "in-sync", {}))
    listed = {env for env, _ in wanted}
    for env in sorted(set(envs) - listed):
        out.append(act(name, "unmanaged-environment", {"environment": env}))
    return out


def main_only_live_lines(reg, repo, live):
    """One `::error::` line per live pattern of a `main_only` Environment that the key does not allow."""
    import repos_derive     # here, not at top: repos_derive imports this module
    envs, out = live.get("environments") or {}, []
    for e in repo["environments"]:
        cur = envs.get(e["name"])
        if e.get("main_only") is not True or cur is None or cur.get("custom_branch_policies") is not True:
            continue
        rule = sorted((str(p.get("name")), str(p.get("type"))) for p in cur.get("policies") or [])
        out.extend("::error::%s: Environment %s is main_only, but its live rule holds the %s rule %s"
                   % (repo["name"], e["name"], kind, pattern)
                   for pattern, kind in repos_derive.main_only_breaks(reg, repo, rule))
    return out


def plan_writers(repo, live):
    """The differences between the register's `writers` and who can push, logins and teams compared
    without regard to case."""
    name = repo["name"]
    have = {(w["kind"], w["writer"].lower()): w for w in live}
    want = {("team" if "/" in w else "person", w.lower()): w for w in repo["writers"]}
    out = [act(name, "unlisted-writer", {k: have[key][k] for k in ("writer", "kind", "permission")})
           for key in sorted(have) if key not in want]
    out.extend(act(name, "listed-writer-missing", {"writer": writer, "kind": key[0]})
               for key, writer in want.items() if key not in have)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--feature", required=True)
    ap.add_argument("--register", required=True)
    ap.add_argument("--state", required=True)
    ap.add_argument("--report-only", action="store_true")
    args = ap.parse_args(argv)
    if args.feature != FEATURE:
        print("error: register: unknown feature %r" % args.feature, file=sys.stderr)
        return 2
    try:
        reg = repos_plan.load_register(args.register)
        repos_plan.validate_core(reg)
        with open(args.state) as f:
            state = json.load(f)
    except repos_plan.PlanError as e:
        print("\n".join(e.errors), file=sys.stderr)
        return 1
    default_mode = (reg.get("defaults") or {}).get("mode") or "report"
    errors, todo = [], []
    if default_mode not in MODES:
        errors.append(repos_plan.err("register", "defaults.mode must be report or enforce"))
    live_repos = state.get("repos") or {}
    for repo in reg["repos"]:
        wanted = validate_repo(repo, errors, reg=reg)
        compare = args.report_only and "writers" in repo
        if compare:
            broken, bad = repos_plan._bad_writers(repo["writers"], reg.get("org"))
            if broken:
                errors.append(repos_plan.err(repo["name"], "writers holds %s: want a list of unique GitHub logins "
                                                           "and <org>/<team-slug> teams" % json.dumps(bad)))
                continue
        if wanted is None and not compare:
            continue
        mode = repo.get("mode", default_mode)
        if mode not in MODES:
            errors.append(repos_plan.err(repo["name"], "mode must be report or enforce"))
            continue
        live = live_repos.get(repo["name"])
        if not isinstance(live, dict) or live.get("exists") is not True:
            errors.append(repos_plan.err(repo["name"], "repo does not exist (F9 never creates a "
                                                       "repo: run repos-create first)"))
            continue
        if compare and not isinstance(live.get("writers"), list):
            errors.append(repos_plan.err(repo["name"], "the writers were not read: nothing was compared, "
                                                       "and this is not a pass"))
            continue
        todo.append((repo, "report" if args.report_only else mode, wanted, live))
    if errors:
        for line in dict.fromkeys(errors):
            print(line, file=sys.stderr)
        return 1
    out = []
    for repo, mode, wanted, live in todo:
        if wanted is not None:
            out.extend(plan_repo(repo, mode, wanted, live, args.report_only))
            if args.report_only:
                for line in main_only_live_lines(reg, repo, live):
                    print(line, file=sys.stderr)
        if args.report_only and "writers" in repo:
            out.extend(plan_writers(repo, live["writers"]))
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
