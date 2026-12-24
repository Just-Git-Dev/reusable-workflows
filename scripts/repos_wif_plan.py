#!/usr/bin/env python3
"""F5 planner: link repos to deploy identities (repo-level WIF). Pure: no network, no clock.

    python3 scripts/repos_wif_plan.py --feature wif-link --register repos.yaml --state state.json

Prints the docs/repos-register.md §8 action list to stdout (exit 0), or nothing to stdout and one
`error: <repo|sa|register>: <reason>` line per error to stderr (exit 1). The NEVER list is enforced
here by vocabulary: the only write verbs this planner can emit are `add-wif-binding` and
`remove-wif-binding`, always with `roles/iam.workloadIdentityUser`; there is no verb for a key or a
project-level grant. A removal is planned for two things only: a test sign-in account `<d>-tester` the
register derives (section 13), of its own replaced or retired subject line of this pool; and, with
`--prune`, a paired deployer (section 14), of the other sign-in lines of its own repo once the wanted one
is live.
"""

import argparse
import json
import os
import re
import sys

import yaml

import repos_derive
import repos_plan
import repos_protected

ROLE = "roles/iam.workloadIdentityUser"
FEATURE = "wif-link"
SA_RE = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")   # fullmatch: `$` accepts a trailing newline
NAME_RE = re.compile(r"^(?!-)(?!\.{1,2}$)[A-Za-z0-9._-]{1,100}$")   # never `-`-led, never . or ..
ORG_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def act(repo, action, details):
    return {"feature": FEATURE, "repo": repo, "action": action, "details": details}


def validate(reg, errors):
    """Validate only the keys F5 reads. Returns the usable repo list."""
    if not isinstance(reg, dict):
        errors.append(("register", "register is not a mapping"))
        return []
    if reg.get("version") != 1 or isinstance(reg.get("version"), bool):
        errors.append(("register", "version must be 1"))
    if not isinstance(reg.get("org"), str) or not ORG_RE.match(reg["org"]):
        errors.append(("register", "org must be a GitHub login"))
    repos = reg.get("repos")
    if not isinstance(repos, list):
        errors.append(("register", "repos must be a list"))
        return []
    defaults = reg.get("defaults") if isinstance(reg.get("defaults"), dict) else {}
    out, seen = [], set()
    for r in repos:
        name = r.get("name") if isinstance(r, dict) else None
        if not isinstance(name, str) or not NAME_RE.match(name):
            errors.append(("register", "repo entry without a valid name"))
            continue
        if name in seen:
            errors.append((name, "duplicate repo name"))
        seen.add(name)
        mode = r.get("mode", defaults.get("mode", "report"))
        if mode not in ("report", "enforce"):
            errors.append((name, "mode must be report or enforce"))
        sas = (r.get("gcp") or {}).get("service_accounts") if isinstance(r.get("gcp"), dict) else None
        if sas is None:
            continue
        if not isinstance(sas, list) or not all(isinstance(s, str) and SA_RE.fullmatch(s) for s in sas):
            errors.append((name, "gcp.service_accounts must be a list of valid service account names"))
            continue
        deployables = {d.get("cloud_run") for d in (r.get("deploys") or []) if isinstance(d, dict)
                       and isinstance(d.get("cloud_run"), str)}
        for s in dict.fromkeys(sas):
            if not repos_protected.is_project_sa(s):
                errors.append((name, "%s is not a project SA: ask JGD (wif_repos). F5 links only "
                                     "`<deployable>-deployer` accounts (docs/repos-register.md section 5, "
                                     "item 9)" % s))
            elif s[:-len("-deployer")] not in deployables:
                errors.append((name, "%s is not a deployer of a deployable of %s: F5 links only "
                                     "`<d>-deployer` for a `cloud_run: <d>` in this repo's own deploys"
                                     % (s, name)))
        out.append((name, mode, list(dict.fromkeys(sas))))
    return out


def environments_register(path):
    """(the register F9 reads, None) or (None, why). A bad file is an error, never "the repo is absent"."""
    if not os.path.isfile(path):
        return None, "the file does not exist"
    try:
        with open(path) as f:
            env_reg = yaml.safe_load(f)
    except (yaml.YAMLError, ValueError):
        return None, "not valid YAML"
    return (env_reg, None) if isinstance(env_reg, dict) else (None, "not a mapping")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--feature", required=True)
    ap.add_argument("--register", required=True)
    ap.add_argument("--state", required=True)
    ap.add_argument("--report-only", action="store_true",
                    help="plan every entry as `report`, whatever the register says (never a write verb)")
    ap.add_argument("--owned", action="store_true",
                    help="print the second check before writing (owned.json) instead of the plan: `{}` without "
                         "the mode accounts: project-owned, else the links the register asks for")
    ap.add_argument("--prune", action="store_true",
                    help="allow the removal of a paired deployer's other sign-in lines of its own repo (section 14)")
    ap.add_argument("--environments-register",
                    help="the register F9 reads, for the check of a deployer's Environment (default: --register)")
    args = ap.parse_args(argv)
    if args.feature != FEATURE:
        print("error: register: unknown feature %r" % args.feature, file=sys.stderr)
        return 2

    with open(args.register) as f:
        reg = yaml.safe_load(f)
    with open(args.state) as f:
        state = json.load(f)

    # the shared register shape, incl. "a deployable belongs to exactly one repo": F5 links a repo to
    # `<d>-deployer`, so two repos naming `d` would let one of them link the other's identity
    try:
        repos_plan.validate_core(reg)
    except repos_plan.PlanError as e:
        print("\n".join(e.errors), file=sys.stderr)
        return 1
    # the shared rules of `accounts: project-owned` (docs/repos-register.md section 12.2)
    try:
        repos_plan.validate_accounts_mode(reg)
    except repos_plan.PlanError as e:
        print("\n".join(e.errors), file=sys.stderr)
        return 1
    on = repos_plan.accounts_mode(reg)
    errors = []
    env_reg = reg
    if args.environments_register:
        env_reg, why = environments_register(args.environments_register)
        if why:
            errors.append(("register", "environments_register_path %s: %s" % (args.environments_register, why)))
    repos = validate(reg, errors)
    number, pool = state.get("project_number"), state.get("pool")
    if not number or not pool:
        errors.append(("register", "state needs project_number and pool"))
    live = state.get("service_accounts") or {}
    # in the mode every `<d>-deployer` of every cloud_run is examined, linked by a repo or not: the access
    # side no longer audits these accounts
    own = {r["name"]: [d["cloud_run"] + "-deployer" for d in r.get("deploys") or []
                       if isinstance(d, dict) and isinstance(d.get("cloud_run"), str)]
           for r in reg["repos"] if isinstance(r, dict) and isinstance(r.get("name"), str)}
    examined = [s for _n, _m, sas in repos for s in sas]
    if on:
        examined += [s for ds in own.values() for s in ds]
    for s in dict.fromkeys(examined):
        if not (live.get(s) or {}).get("exists"):
            errors.append((s, "service account does not exist (F5 never creates one; use F6)"))
        elif on and not repos_protected.is_marked((live.get(s) or {}).get("description")):
            errors.append((s, "not marked [project-owned]: F5 links only accounts that F6 created"))
    # the test sign-in accounts `<d>-tester` (empty outside the mode). A retired one may already be deleted.
    testers = repos_derive.derive(reg)
    for t in testers:
        s = t["name"]
        if not (live.get(s) or {}).get("exists"):
            if not t["retired"]:
                errors.append((s, "service account does not exist (F5 never creates one; use F6)"))
        elif not repos_protected.is_marked(live[s].get("description")):
            errors.append((s, "not marked [project-owned]: F5 links only accounts that F6 created"))
    if errors:
        for who, why in dict.fromkeys(errors):
            print("error: %s: %s" % (who, why), file=sys.stderr)
        return 1

    org = reg["org"]

    def member(repo):
        return ("principalSet://iam.googleapis.com/projects/%s/locations/global/"
                "workloadIdentityPools/%s/attribute.repository/%s/%s" % (number, pool, org, repo))

    prefix = ("principal://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/%s/"
              "subject/repo:" % (number, pool))

    def subject(t):
        return "%s%s/%s:environment:%s" % (prefix, org, t["sign_in_repo"], t["environment"])

    def lines(s):
        return [(b.get("role"), m) for b in (live.get(s, {}).get("policy") or {}).get("bindings") or []
                for m in b.get("members") or []]

    # the deployers with one Environment (section 14): a listed deployer whose service has the key, and a listed
    # one without it that still holds a subject line of its own repo (the way back). Built from the registers and
    # the live state only; it is also owned.json's `deployers`.
    deployers, environments = {}, {}
    for row in repos_derive.derive_deployers(reg):
        s, name, env = row["name"], row["repo"], row["environment"]
        if not row["linked"]:
            continue
        have = [m for role, m in lines(s) if role == ROLE]
        own_prefix = "%s%s/%s:" % (prefix, org, name)
        if env is None and not any(m.startswith(own_prefix) for m in have):
            continue
        sub = None if env is None else "%senvironment:%s" % (own_prefix, env)
        fact = None if env is None else repos_derive.environment_fact(env_reg, org, name, env)
        wanted = member(name) if env is None else sub if fact == "ok" else None
        environments[s] = env
        deployers[s] = {"repo": name, "subject": sub, "whole_repo": member(name), "own_prefix": own_prefix,
                        "fact": fact, "wanted": wanted, "wanted_live": wanted in have,
                        "marked": repos_protected.is_marked(live[s].get("description")) if on else None}
    conditional = [s for s in deployers if live[s].get("conditional")]
    for s in conditional:
        print("error: %s: the policy carries an IAM condition; repos-wif-link cannot manage conditional "
              "bindings, nothing was changed" % s, file=sys.stderr)
    if conditional:
        return 1

    # every register-listed link per SA: these are the "listed" bindings
    listed = {}
    for name, _mode, sas in repos:
        for s in sas:
            listed.setdefault(s, set()).add(member(name))

    if args.owned:
        # the second check before writing, from the register and the live state, never from the plan
        links = {}
        for name, _mode, sas in repos:
            for s in sas:
                e = links.setdefault(s, {"marked": repos_protected.is_marked(live[s].get("description")),
                                         "members": []})
                e["members"].append(member(name))
        for s, d in deployers.items():
            links[s]["members"] = [d["wanted"]] if d["wanted"] else []
        for t in testers:
            if (live.get(t["name"]) or {}).get("exists"):
                links[t["name"]] = {"marked": repos_protected.is_marked(live[t["name"]].get("description")),
                                    "tester": True, "retired": t["retired"],
                                    "members": [] if t["retired"] else [subject(t)]}
        out = {"links": links} if on else {}
        if deployers:
            out["deployers"] = deployers
        print(json.dumps(out))
        return 0

    # marked `-tester` accounts that no entry derives (the key was removed): every line is reported, none removed
    derived = {t["name"] for t in testers}
    orphans = {}
    for s in sorted(live) if on else []:
        a = live[s] or {}
        if s.endswith("-tester") and s not in derived and a.get("exists") \
                and repos_protected.is_marked(a.get("description")):
            deployer = s[:-len("-tester")] + "-deployer"
            orphans.setdefault(next((n for n, ds in own.items() if deployer in ds), None), []).append(s)

    def unregistered(repo, s, role, m):
        return act(repo, "unregistered-binding", {"service_account": s, "role": role, "member": m})

    def tester_actions(t):
        s = t["name"]
        if not (live.get(s) or {}).get("exists"):
            return []                                           # retired and already deleted
        mode = "report" if args.report_only else t["mode"]
        want = None if t["retired"] else subject(t)

        def change(verb, m):
            d = {"service_account": s, "role": ROLE, "member": m}
            if mode == "enforce":
                return act(t["declared_in"], verb, d)
            return act(t["declared_in"], "drift", dict(would=verb, **d))

        have = lines(s)
        mine = [change("add-wif-binding", want)] if want and (ROLE, want) not in have else []
        for role, m in have:                                    # after the add: the new line first, then the old
            if role == ROLE and m == want:
                continue
            if role == ROLE and m.startswith(prefix):
                mine.append(change("remove-wif-binding", m))
            else:
                mine.append(unregistered(t["declared_in"], s, role, m))
        return mine

    def deployer_actions(s, mode):
        d = deployers[s]
        name, wanted = d["repo"], d["wanted"]

        def change(verb, m, write):
            details = {"service_account": s, "role": ROLE, "member": m}
            if write:
                return act(name, verb, details)
            return act(name, "drift", dict(would=verb, **details))

        mine, extra = [], []
        if wanted is None:                                      # not `ok`: nothing is added, nothing removed
            mine.append(act(name, "environment-not-listed",
                            {"service_account": s, "environment": environments[s], "fact": d["fact"]}))
        elif not d["wanted_live"]:
            mine.append(change("add-wif-binding", wanted, mode == "enforce"))
        for role, m in lines(s):
            if role == ROLE and m == wanted:
                continue
            if role == ROLE and (m == d["whole_repo"] or m.startswith(d["own_prefix"])):
                # a removal waits for a run that read the wanted line live: an add and a removal never share one
                if wanted is not None:
                    mine.append(change("remove-wif-binding", m,
                                       args.prune and d["wanted_live"] and mode == "enforce"))
            else:
                extra.append(unregistered(name, s, role, m))
        return mine + extra

    by_name = {name: (mode, sas) for name, mode, sas in repos}
    out, reported = [], set()
    for name in (own if on else [n for n, _m, _s in repos]):
        mode, sas = by_name.get(name, ("report", []))
        if args.report_only:
            mode = "report"
        mine = []
        for s in sas:
            if s in deployers:
                mine.extend(deployer_actions(s, mode))
                reported.add(s)
                continue
            bindings = (live[s].get("policy") or {}).get("bindings") or []
            have = {m for b in bindings if b.get("role") == ROLE for m in b.get("members") or []}
            if member(name) not in have:
                d = {"service_account": s, "role": ROLE, "member": member(name)}
                if mode == "enforce":
                    mine.append(act(name, "add-wif-binding", d))
                else:
                    mine.append(act(name, "drift", dict(would="add-wif-binding", **d)))
            if s in reported:
                continue
            reported.add(s)
            for b in bindings:
                for m in b.get("members") or []:
                    if b.get("role") == ROLE and m in listed[s]:
                        continue
                    mine.append(act(name, "unregistered-binding",
                                    {"service_account": s, "role": b.get("role"), "member": m}))
        for s in (own[name] if on else []):
            # a deployer that no repo links: every line on it is extra (`repo` is the repo that deploys it)
            if s in listed or s in reported:
                continue
            reported.add(s)
            for b in (live[s].get("policy") or {}).get("bindings") or []:
                for m in b.get("members") or []:
                    mine.append(act(name, "unregistered-binding",
                                    {"service_account": s, "role": b.get("role"), "member": m}))
        holds = [t for t in testers if t["declared_in"] == name]
        for t in holds:
            mine.extend(tester_actions(t))
        for s in orphans.get(name, []):
            mine.extend(unregistered(name, s, role, m) for role, m in lines(s))
        if mine or name in by_name or holds:
            out.extend(mine or [act(name, "in-sync", {})])
    for s in orphans.get(None, []):
        out.extend(unregistered(None, s, role, m) for role, m in lines(s))
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
