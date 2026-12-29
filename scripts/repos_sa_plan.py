#!/usr/bin/env python3
"""F6 planner: the project's own service accounts. Pure: no network, no clock.

    python3 scripts/repos_sa_plan.py --feature service-accounts --register repos.yaml --state state.json

Prints the docs/repos-register.md §8 action list to stdout (exit 0), or nothing to stdout and one
`error: <sa|register>: <reason>` line per error to stderr (exit 1). The NEVER list is enforced by
vocabulary: the only write verbs are `create-service-account` and `update-service-account`; there is
no verb for deleting an SA, creating a key, or granting any role. A live SA the register does not
list gets no action.

In that mode the test sign-in accounts of `repos_derive.derive` are planned too (section 13). A retired
one gets no write verb, only `retired-account` while it exists. So are the starter accounts of
`repos_derive.derive_starters` (`<job>-invoker`), which have no retired state.
"""

import argparse
import json
import re
import sys

import yaml

import repos_derive
import repos_plan
import repos_protected

FEATURE = "service-accounts"
SA_RE = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")   # fullmatch: `$` accepts a trailing newline
ORG_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def act(action, details):
    return {"feature": FEATURE, "repo": None, "action": action, "details": details}


def validate(reg, errors, deployables=None, testers=()):
    """`deployables` is given only in the mode `accounts: project-owned`: the name rule is then
    `repos_protected.is_project_owned_name` (`testers`: the services with `test_signin`); without it,
    today's `is_project_sa`."""
    if not isinstance(reg, dict):
        errors.append(("register", "register is not a mapping"))
        return []
    if reg.get("version") != 1 or isinstance(reg.get("version"), bool):
        errors.append(("register", "version must be 1"))
    if not isinstance(reg.get("org"), str) or not ORG_RE.match(reg["org"]):
        errors.append(("register", "org must be a GitHub login"))
    sas = reg.get("service_accounts")
    if sas is None:
        return []
    if not isinstance(sas, list):
        errors.append(("register", "service_accounts must be a list"))
        return []
    defaults = reg.get("defaults") if isinstance(reg.get("defaults"), dict) else {}
    out = []
    for e in sas:
        name = e.get("name") if isinstance(e, dict) else None
        who = name if isinstance(name, str) and name and name.isprintable() else "service_accounts"
        if not isinstance(e, dict):
            errors.append((who, "entry must be a mapping"))
            continue
        ok = True
        if not isinstance(name, str) or not SA_RE.fullmatch(name):
            errors.append((who, "name must be 6-30 chars, ^[a-z][a-z0-9-]*$, no trailing hyphen"))
            ok = False
        if ok and deployables is not None and not repos_protected.is_project_owned_name(name, deployables, testers):
            errors.append((who, "%s is not the runtime or deploy account of a cloud_run in the register" % name))
            ok = False
        if ok and deployables is None and not repos_protected.is_project_sa(name):
            errors.append((who, "%s is not a project SA: ask JGD. F6 creates and updates only "
                                "`<deployable>-deployer` accounts, never adopts another "
                                "(docs/repos-register.md section 5, item 9)" % name))
            ok = False
        desc = e.get("description")
        if not isinstance(desc, str) or not desc.strip():
            errors.append((who, "description is required (what it is for, who owns it)"))
            ok = False
        elif len(desc) > 256:
            errors.append((who, "description is longer than 256 chars"))
            ok = False
        dn = e.get("display_name")
        if dn is not None and (not isinstance(dn, str) or len(dn) > 100):
            errors.append((who, "display_name must be a string of at most 100 chars"))
            ok = False
        mode = e.get("mode", defaults.get("mode", "report"))
        if mode not in ("report", "enforce"):
            errors.append((who, "mode must be report or enforce"))
            ok = False
        if ok:
            out.append((name, desc, dn, mode))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--feature", required=True)
    ap.add_argument("--register", required=True)
    ap.add_argument("--state", required=True)
    ap.add_argument("--report-only", action="store_true",
                    help="plan every entry as `report`, whatever the register says (never a write verb)")
    args = ap.parse_args(argv)
    if args.feature != FEATURE:
        print("error: register: unknown feature %r" % args.feature, file=sys.stderr)
        return 2

    with open(args.register) as f:
        reg = yaml.safe_load(f)
    with open(args.state) as f:
        state = json.load(f)

    # the shared register shape, incl. "a deployable belongs to exactly one repo" (F6 names `<d>-deployer`)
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
    deployables = {dep["cloud_run"] for r in reg["repos"] if isinstance(r.get("deploys"), list)
                   for dep in r["deploys"] if isinstance(dep, dict) and isinstance(dep.get("cloud_run"), str)}
    derived = repos_derive.derive(reg)   # [] outside the mode
    starters = repos_derive.derive_starters(reg)   # [] outside the mode
    errors = []
    entries = validate(reg, errors, deployables if on else None, {t["service"] for t in derived})
    for name, *_ in ([] if on else entries):
        if name[:-len("-deployer")] not in deployables:
            errors.append((name, "%s is not the deployer of a deployable in the register: F6 creates "
                                 "only `<d>-deployer` for a `cloud_run: <d>` in a repo's deploys "
                                 "(docs/repos-register.md section 5, item 9)" % name))
    if errors:
        for who, why in dict.fromkeys(errors):
            print("error: %s: %s" % (who, why), file=sys.stderr)
        return 1

    live = {s.get("name"): s for s in state.get("service_accounts") or []}
    if not on:
        # outside the mode the wanted description has no marker: planning it would undo a hand-over
        for name, *_ in entries:
            if name in live and repos_protected.is_marked(live[name].get("description")):
                errors.append((name, "the live account is marked [project-owned] but the register does not set "
                                     "defaults.accounts: project-owned: F6 does not remove the marker. Set the key, "
                                     "or have the access-provisioning side withdraw the hand-over"))
        if errors:
            for who, why in dict.fromkeys(errors):
                print("error: %s: %s" % (who, why), file=sys.stderr)
            return 1
    if on:
        # F6 never adopts an account: a registered name held by an unmarked one refuses the whole run
        for name in [e[0] for e in entries] + [t["name"] for t in derived + starters]:   # a retired tester too
            if name in live and not repos_protected.is_marked(live[name].get("description")):
                errors.append((name, "an account of this name already exists and is not marked [project-owned]: "
                                     "F6 never adopts an account. Rename the service in the register, have the "
                                     "account's owner delete it first, or put the marker back if F6 made it"))
        if errors:
            for who, why in dict.fromkeys(errors):
                print("error: %s: %s" % (who, why), file=sys.stderr)
            return 1
    marker = repos_protected.PROJECT_OWNED_MARKER if on else ""
    # a live tester or a starter is planned like a listed entry: no display_name, the mode of the repo that declares it
    entries += [(t["name"], t["description"], None, t["mode"]) for t in derived + starters]
    retired = {t["name"] for t in derived if t["retired"]}
    out = []
    for name, desc, dn, mode in entries:
        if name in retired:
            out.append(act("retired-account", {"service_account": name, "description": live[name]["description"]})
                       if name in live else act("in-sync", {}))
            continue
        # in the mode a YAML block text ends in "\n", which the apply step cannot carry (`$(jq -r ...)` drops it):
        # compare and write without it, or the same update would be planned on every run. Off stays v8.1.0.
        desc = marker + (desc.rstrip("\n") if on else desc)
        if args.report_only:
            mode = "report"
        if name not in live:
            d = {"name": name, "display_name": dn if dn is not None else name, "description": desc}
            out.append(act("create-service-account", d) if mode == "enforce"
                       else act("drift", dict(would="create-service-account", **d)))
            continue
        cur = live[name]
        mine = []
        for field, want in (("description", desc), ("display_name", dn)):
            have = cur.get(field)
            if want is None or have == want or (on and field == "description" and isinstance(have, str)
                                                and have.rstrip("\n") == want):
                continue
            d = {"name": name, "field": field, "from": cur.get(field) or "", "to": want}
            mine.append(act("update-service-account", d) if mode == "enforce"
                        else act("drift", dict(would="update-service-account", **d)))
        out.extend(mine or [act("in-sync", {})])
    if on:
        # a marked account the register does not list: reported in both modes, never changed
        registered = {e["name"] for e in reg.get("service_accounts") or [] if isinstance(e, dict)}
        registered |= {t["name"] for t in derived + starters}
        for name in sorted(n for n, s in live.items() if isinstance(n, str) and n not in registered
                           and repos_protected.is_marked(s.get("description"))):
            out.append(act("unregistered-account", {"service_account": name, "description": live[name]["description"]}))
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
