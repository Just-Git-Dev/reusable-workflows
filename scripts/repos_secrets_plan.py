#!/usr/bin/env python3
"""F8 planner: one Secret Manager secret per service, with one writer for its policy (owner ruling 24;
docs/repos-secrets.md, docs/repos-register.md §6, §7, §8).

Pure: reads a register (YAML) and a live-state JSON, prints the action list. No network, no
subprocess. The write vocabulary is `create-secret`, `add-secret-binding` and
`remove-secret-binding`: there is no verb to delete a secret or to add, read, disable or destroy a
version, so the NEVER list cannot be violated from here.

For every `cloud_run: <d>` deploys entry with `env_secret: true` the secret is `<d>-env` (derived,
never chosen) and its whole policy is exactly:
    <d>-run       -> roles/secretmanager.secretAccessor
    <d>-deployer  -> secretAccessor, secretVersionManager, viewer   (the sync role set)
and, in the mode `accounts: project-owned`, for a live `test_signin` of <d>:
    <d>-tester    -> roles/secretmanager.secretAccessor
The line of a retired one is removed in `enforce` without prune (docs/repos-secrets.md "Test sign-in accounts").

In the mode `accounts: project-owned` (docs/repos-secrets.md "In the mode") a missing `<d>-run` is an error (run F6
first), not `needs-jgd`; every extra policy line is `drift` as before. `--report-only` plans every entry as
`report`, whatever the register says, so prune is ignored and no write verb is planned.

Usage: repos_secrets_plan.py --feature secrets --register repos.yaml --state state.json [--prune] [--report-only]
       repos_secrets_plan.py --feature secrets --register repos.yaml --testers   (register only; for the apply step)
"""

import argparse
import json
import sys

import yaml

import repos_derive
import repos_plan
import repos_protected

FEATURE = "secrets"
ACCESSOR = "roles/secretmanager.secretAccessor"
VERSION_MANAGER = "roles/secretmanager.secretVersionManager"
VIEWER = "roles/secretmanager.viewer"
RUN_ROLES = (ACCESSOR,)
DEPLOYER_ROLES = (ACCESSOR, VERSION_MANAGER, VIEWER)
MIN_SA_LEN = 6
MAX_SA_LEN = 30


def act(repo, action, details):
    return {"feature": FEATURE, "repo": repo, "action": action, "details": details}


def live_lines(secret_state):
    """The (role, member) pairs of a live policy, in policy order, without duplicates."""
    seen, out = set(), []
    for e in (secret_state or {}).get("iam") or []:
        for mem in e.get("members") or []:
            if (e.get("role"), mem) not in seen:
                seen.add((e.get("role"), mem))
                out.append((e.get("role"), mem))
    return out


def deployables(repo):
    """The Cloud Run deployables of `repo` that opted in to a secret."""
    return [d["cloud_run"] for d in repo.get("deploys") or []
            if "cloud_run" in d and d.get("env_secret") is True]


def check_repo(repo, state, errors, owned=False, testers=()):
    """Accumulate errors; a missing deployer or a name that cannot be an SA id refuses the run."""
    name = repo["name"]
    accounts = state.get("service_accounts") or {}
    for d in deployables(repo):
        deployer, runtime = "%s-deployer" % d, "%s-run" % d
        bad_id = next(((k, i) for k, i in (("deployer", deployer), ("runtime", runtime))
                       if not MIN_SA_LEN <= len(i) <= MAX_SA_LEN), None)
        if bad_id:
            errors.append("error: %s: %s SA name '%s' is %d chars, must be %d-%d"
                          % (name, bad_id[0], bad_id[1], len(bad_id[1]), MIN_SA_LEN, MAX_SA_LEN))
        elif deployer not in accounts:
            errors.append("error: %s: service account %s does not exist: run F6 "
                          "(repos-service-accounts) first" % (name, deployer))
        elif owned and runtime not in accounts:
            # the project makes <d>-run in the mode: asking the access side (needs-jgd) would be wrong advice
            errors.append("error: %s: service account %s does not exist: run F6 "
                          "(repos-service-accounts) first" % (name, runtime))
        elif owned:
            # F8 is a workflow of its own, so it checks the marker as F5 and F7 do (docs/repos-secrets.md, item 4)
            for acct in (deployer, runtime):
                if not repos_protected.is_marked((accounts.get(acct) or {}).get("description")):
                    errors.append("error: %s: %s is not marked [project-owned]: F8 writes no policy for an account "
                                  "that F6 did not create" % (name, acct))
    for t in testers:
        if t["declared_in"] != name:
            continue
        if t["name"] not in accounts:
            if not t["retired"]:        # a retired tester that is already deleted is a normal end state
                errors.append("error: %s: service account %s does not exist: run F6 "
                              "(repos-service-accounts) first" % (name, t["name"]))
        elif not repos_protected.is_marked((accounts.get(t["name"]) or {}).get("description")):
            errors.append("error: %s: %s is not marked [project-owned]: F8 writes no policy for an account "
                          "that F6 did not create" % (name, t["name"]))


def plan_repo(repo, mode, state, prune, retired=None):
    """`retired` maps each service with a `test_signin` to whether it is retired."""
    retired = retired or {}
    name = repo["name"]
    project = state.get("project_id")
    secrets = state.get("secrets") or {}
    accounts = state.get("service_accounts") or {}
    out = []
    dropped = set()       # retired tester lines already planned: a service listed twice removes its line once

    def write(verb, details):
        out.append(act(name, verb, details) if mode == "enforce"
                   else act(name, "drift", dict(would=verb, **details)))

    for d in deployables(repo):
        secret, runtime, deployer = "%s-env" % d, "%s-run" % d, "%s-deployer" % d
        if runtime not in accounts:
            out.append(act(name, "needs-jgd", {
                "resource_type": "iam.serviceAccount",
                "resource": "%s@%s.iam.gserviceaccount.com" % (runtime, project),
                "needs": "service account %s" % runtime}))
            continue

        def sa(n):
            return "serviceAccount:%s@%s.iam.gserviceaccount.com" % (n, project)

        want = [(r, sa(runtime)) for r in RUN_ROLES] + [(r, sa(deployer)) for r in DEPLOYER_ROLES]
        tester_line = (ACCESSOR, sa("%s-tester" % d))
        if retired.get(d) is False:
            want.append(tester_line)
        exists = secret in secrets
        have = live_lines((secrets.get(secret)))
        add = [w for w in want if w not in have]
        extra = [h for h in have if h not in want]
        if not exists:
            write("create-secret", {"secret": secret,
                                    "labels": {"managed-by": "repos-secrets", "deployable": d}})
        elif add:
            out.append(act(name, "adopt", {"secret": secret}))
        for role, mem in add:
            write("add-secret-binding", {"secret": secret, "role": role, "member": mem})
        for role, mem in extra:
            det = {"secret": secret, "role": role, "member": mem}
            gone = retired.get(d) is True and (role, mem) == tester_line
            if gone:
                if secret in dropped:
                    continue
                dropped.add(secret)
            if mode == "enforce" and (prune or gone):
                out.append(act(name, "remove-secret-binding", det))
            else:
                out.append(act(name, "drift", dict(would="remove-secret-binding", **det)))
        if exists and not (add or extra):
            out.append(act(name, "in-sync", {}))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--feature", required=True)
    ap.add_argument("--register", required=True)
    ap.add_argument("--state")
    ap.add_argument("--prune", action="store_true")
    ap.add_argument("--report-only", action="store_true",
                    help="plan every entry as `report`, whatever the register says (never a write verb)")
    ap.add_argument("--testers", action="store_true",
                    help="print which services have a live or retired test sign-in account; reads the register only")
    args = ap.parse_args(argv)
    if args.state is None and not args.testers:
        ap.error("the following arguments are required: --state")
    if args.feature != FEATURE:
        print("error: register: unknown feature %r" % args.feature, file=sys.stderr)
        return 2
    with open(args.register) as f:
        reg = yaml.safe_load(f)
    # F1-style validation first: a name or `env_secret` of the wrong shape never reaches a command
    # line, so nothing is planned for a bad register.
    try:
        repos_plan.validate_core(reg)
        repos_plan.validate_register_feature(reg)
    except repos_plan.PlanError as e:
        print("\n".join(e.errors), file=sys.stderr)
        return 1
    try:
        repos_plan.validate_accounts_mode(reg)      # the shared rules of the mode (docs/repos-register.md 12.2)
    except repos_plan.PlanError as e:
        print("\n".join(e.errors), file=sys.stderr)
        return 1
    owned = repos_plan.accounts_mode(reg)
    testers = repos_derive.derive(reg)
    if args.testers:
        print(json.dumps({"testers": {t["service"]: "retired" if t["retired"] else "live" for t in testers}}
                         if owned else {}))
        return 0
    with open(args.state) as f:
        state = json.load(f)
    default_mode = ((reg.get("defaults") or {}).get("mode")) or "report"
    errors, actions = [], []
    for repo in reg.get("repos") or []:
        check_repo(repo, state, errors, owned, testers)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    for repo in reg.get("repos") or []:
        mode = "report" if args.report_only else repo.get("mode") or default_mode
        actions.extend(plan_repo(repo, mode, state, args.prune, {t["service"]: t["retired"] for t in testers}))
    print(json.dumps(actions, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
