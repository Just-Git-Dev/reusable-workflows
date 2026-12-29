#!/usr/bin/env python3
"""F7 planner: per-deployable deploy scope (docs/repos-register.md §6, §7, §8).

Pure: reads a register (YAML) and a live-state JSON, prints the action list. No network, no
subprocess. The action vocabulary has no verb to delete, archive, create a key or grant a
project-level role, so the NEVER list cannot be violated from here.

In the mode `defaults.accounts: project-owned` (docs/repos-register.md §12, docs/repos-deploy-scope.md) F7 is also the
writer of who may act as `<d>-run` and who may call the service, and reports every other line instead of `needs-jgd`.
There it also handles a `cloud_run_job` entry: who may attach the starter `<job>-invoker`, and the one executor role the
starter holds on the Job. It never creates the Job (`job-missing` until the project's deploy has), and it writes nothing
for a Job that runs as another account than `<runs_as>-run`.

Usage: repos_deploy_plan.py --feature deploy-scope --register repos.yaml --state state.json
                            --repo-admin-sa-email <email> [--report-only] [--owned]
"""

import argparse
import json
import sys

import yaml

import repos_plan
import repos_protected

FEATURE = "deploy-scope"
RUN_DEV = "roles/run.developer"
SA_USER = "roles/iam.serviceAccountUser"
GAR_WRITER = "roles/artifactregistry.writer"
RUN_INVOKER = "roles/run.invoker"
ALL_USERS = "allUsers"
MIN_SA_LEN = 6
MAX_SA_LEN = 30
RUN_JOBS_EXECUTOR = "roles/run.jobsExecutor"
RUN_JOBS_EXECUTOR_OVERRIDES = "roles/run.jobsExecutorWithOverrides"
PASS_THROUGH = ("unsupported", "needs-jgd", "drift", "unregistered-binding", "job-missing")


def act(repo, action, details):
    return {"feature": FEATURE, "repo": repo, "action": action, "details": details}


def held(policy_entries, role, member):
    for e in policy_entries or []:
        if e.get("role") == role and member in (e.get("members") or []):
            return True
    return False


def sa_member(name, project):
    return "serviceAccount:%s@%s.iam.gserviceaccount.com" % (name, project)


def entries_of(repo):
    """The cloud_run entries of a repo, in register order."""
    return [d for d in repo.get("deploys") or [] if isinstance(d, dict) and isinstance(d.get("cloud_run"), str)]


def jobs_of(repo):
    """The cloud_run_job entries of a repo, in register order."""
    return [d for d in repo.get("deploys") or [] if isinstance(d, dict) and isinstance(d.get("cloud_run_job"), str)]


def executor_role(starter):
    return RUN_JOBS_EXECUTOR_OVERRIDES if starter.get("overrides") is True else RUN_JOBS_EXECUTOR


def check_accounts(reg, state):
    """The checks before any plan in the mode: error lines, none when all is well. A register account (`<d>-run`,
    `<d>-deployer`) must exist and carry the marker; any other name is only a member, so it must exist and nothing more.
    After the services: each starter `<job>-invoker` likewise, its `attached_by` members, and that a live Job runs as
    its `runs_as` account."""
    live, project, errors = state.get("service_accounts") or {}, state.get("project_id"), []
    registered = {"%s-%s" % (d["cloud_run"], k) for r in reg.get("repos") or [] if isinstance(r, dict)
                  for d in entries_of(r) for k in ("run", "deployer")}

    def need(repo, acct, key, dep):
        a = live.get(acct) or {}
        if acct in registered:
            if not a.get("exists"):
                return "error: %s: service account %s does not exist: run F6 (repos-service-accounts) first" % (repo, acct)
            if not repos_protected.is_marked(a.get("description")):
                return ("error: %s: %s is not marked [project-owned]: F7 writes no policy for an account that F6 "
                        "did not create" % (repo, acct))
        elif not a.get("exists"):
            return ("error: %s: %s does not exist in %s: the access-provisioning side declares it (%s of %s)"
                    % (repo, acct, project, key, dep))
        return None

    seen = set()
    for repo in reg.get("repos") or []:
        if not isinstance(repo, dict):
            continue
        for d in entries_of(repo):
            dep = d["cloud_run"]
            wanted = [("%s-run" % dep, None), ("%s-deployer" % dep, None)]
            wanted += [(n, k) for k in repos_plan.ACCOUNT_KEYS for n in d.get(k) or []]
            for acct, key in wanted:
                if (repo["name"], acct) in seen:
                    continue
                seen.add((repo["name"], acct))
                msg = need(repo["name"], acct, key, dep)
                if msg:
                    errors.append(msg)
    jobs = state.get("cloud_run_jobs") or {}
    for repo in reg.get("repos") or []:
        if not isinstance(repo, dict):
            continue
        name = repo.get("name")
        for d in jobs_of(repo):
            job, starter = d["cloud_run_job"], d.get("starter")
            if starter is not None:
                invoker = "%s-invoker" % job
                a = live.get(invoker) or {}
                if not a.get("exists"):
                    errors.append("error: %s: service account %s does not exist: run F6 (repos-service-accounts) first"
                                  % (name, invoker))
                elif not repos_protected.is_marked(a.get("description")):
                    errors.append("error: %s: %s is not marked [project-owned]: F7 writes no policy for an account "
                                  "that F6 did not create" % (name, invoker))
                for acct in starter.get("attached_by") or []:
                    if acct in registered or (name, acct) in seen:
                        continue
                    seen.add((name, acct))
                    if not (live.get(acct) or {}).get("exists"):
                        errors.append("error: %s: %s does not exist in %s: the access-provisioning side declares it "
                                      "(starter.attached_by of %s)" % (name, acct, project, job))
            wanted = "%s-run@%s.iam.gserviceaccount.com" % (d.get("runs_as"), project)
            if job in jobs and jobs[job].get("service_account") != wanted:
                errors.append("error: %s: Cloud Run job %s runs as %s, the register says %s-run: F7 writes no line "
                              "for a Job that runs as another account"
                              % (name, job, jobs[job].get("service_account"), d.get("runs_as")))
    return errors


def owned_state(reg, state, admin_email):
    """owned.json, the second check before writing: what the apply step may write, from the register and the live
    state, never from the plan."""
    project = state.get("project_id")
    live = state.get("service_accounts") or {}
    act_as, invokers, jobs, has_job = {}, {}, {}, False
    for repo in reg.get("repos") or []:
        for d in jobs_of(repo):
            has_job = True
            job, starter = d["cloud_run_job"], d.get("starter")
            if starter is None:
                continue
            invoker = job + "-invoker"
            act_as[invoker] = {"marked": repos_protected.is_marked((live.get(invoker) or {}).get("description")),
                               "members": [sa_member(n, project) for n in starter["attached_by"]]}
            jobs[job] = {"role": executor_role(starter), "member": sa_member(invoker, project), "region": d["region"]}
        for d in entries_of(repo):
            dep = d["cloud_run"]
            members = ["serviceAccount:%s" % admin_email, sa_member(dep + "-deployer", project)]
            members += [sa_member(n, project) for n in d.get("also_deployed_by") or []]
            act_as[dep + "-run"] = {"marked": repos_protected.is_marked((live.get(dep + "-run") or {}).get("description")),
                                    "members": members}
            if d.get("invokers"):
                invokers[dep] = [sa_member(n, project) for n in d["invokers"]]
    out = {"act_as": act_as, "invokers": invokers}
    if has_job:                 # without a Job entry the file is byte for byte what it was
        out["jobs"] = jobs
    return out


def plan_repo(repo, mode, state, errors, admin_email, on=False, front=None):
    """Returns (front, rest): in the mode `front` holds this repo's act-as lines, which main() puts before every
    repo's other actions; `rest` is the repo's own actions, its unregistered-binding entries last."""
    name = repo["name"]
    project = state.get("project_id")
    front = front if front is not None else []
    extras = []  # the mode's unregistered-binding entries, after the repo's own actions
    writes = []  # (verb, details) in apply order; needs-jgd/unsupported/drift pass through in any mode
    for d in repo.get("deploys") or []:
        if "gke" in d:
            # ruling 19: GKE is deferred; no kubectl path exists, so the entry is only reported
            writes.append(("unsupported", {
                "key": "gke",
                "reason": "GKE deploy scope is not supported yet: F7 acts on cloud_run entries only"}))
            continue
        if "cloud_run" not in d:
            continue
        deployable = d["cloud_run"]
        if not deployable:
            errors.append("error: %s: deploys entry without a deployable name" % name)
            continue
        deployer = "%s-deployer" % deployable
        runtime = "%s-run" % deployable
        # both derived account ids must be valid GCP ids (6-30 chars): a one-char deployable gives
        # `a-run` (5), which the access-provisioning side could never declare
        bad_id = next(((k, i) for k, i in (("deployer", deployer), ("runtime", runtime))
                       if not MIN_SA_LEN <= len(i) <= MAX_SA_LEN), None)
        if bad_id:
            errors.append("error: %s: %s SA name '%s' is %d chars, must be %d-%d"
                          % (name, bad_id[0], bad_id[1], len(bad_id[1]), MIN_SA_LEN, MAX_SA_LEN))
            continue
        member = sa_member(deployer, project)

        def bind(rtype, res, role, iam, region=None, mem=member):
            if not held(iam, role, mem):
                det = {"resource_type": rtype, "resource": res, "role": role, "member": mem}
                if region:
                    det["region"] = region      # from the register: no live lookup is ever needed
                writes.append(("add-resource-binding", det))

        region = d.get("region")
        if not region:
            errors.append("error: %s: cloud_run '%s' needs region" % (name, deployable))
            continue
        # ruling 21: the runtime SA is DERIVED (`<d>-run`), never chosen, so a repo cannot point its
        # service at another identity. The key is optional; when present it must equal the derived name.
        given = d.get("runtime_service_account")
        if given is not None and given != runtime:
            errors.append("error: %s: runtime_service_account '%s' must be '%s' (derived from the "
                          "deployable; omit the key)" % (name, given, runtime))
            continue
        services = state.get("cloud_run_services") or {}
        svc = services.get(deployable)
        # F7 never removes a grant (owner Q1, 2026-10-23): a public service whose entry is not
        # `public: true` is reported in every mode, and a person removes the grant
        if svc is not None and d.get("public") is not True and held(svc.get("iam"), RUN_INVOKER, ALL_USERS):
            writes.append(("drift", {
                "would": "remove-public-invoker", "resource_type": "run.service",
                "resource": deployable, "region": region, "role": RUN_INVOKER, "member": ALL_USERS,
                "reason": "the service is public but its register entry has no `public: true`; "
                          "F7 never removes a grant: remove allUsers roles/run.invoker by hand "
                          "or add `public: true`"}))
        sa = (state.get("service_accounts") or {}).get(runtime) or {}
        runtime_email = "%s@%s.iam.gserviceaccount.com" % (runtime, project)
        admin_member = "serviceAccount:%s" % admin_email
        if on:
            # F7 is the one writer of who may act as <d>-run: repo-admin, the deployer, each also_deployed_by.
            # These lines come first, so they age while the first service is created.
            act_as = [admin_member, member] + [sa_member(n, project) for n in d.get("also_deployed_by") or []]
            for mem in act_as:
                if not held(sa.get("iam"), SA_USER, mem):
                    front.append(("add-resource-binding", {"resource_type": "iam.serviceAccount",
                                                           "resource": runtime_email, "role": SA_USER, "member": mem}))
        # `gcloud run deploy --service-account=<d>-run` needs repo-admin's act_as on that account. Without
        # the mode F7 cannot grant it (ruling 21): while a NEW service's act_as line is not live (or the
        # account is absent) nothing is created or bound for the deployable: only needs-jgd is
        # planned, so no run ever reaches a doomed deploy and half-applies a register.
        ready = on or svc is not None or held(sa.get("iam"), SA_USER, admin_member)
        if ready:
            if svc is None:
                writes.append(("create-service", {
                    "service": deployable, "region": region,
                    "runtime_service_account": runtime, "image": "placeholder"}))
            bind("run.service", deployable, RUN_DEV, (svc or {}).get("iam"), region)
            # `public: true`: F7 is the one writer of who may CALL a service; the deployer's
            # run.developer cannot set a service policy, so `--allow-unauthenticated` on deploy is inert
            if d.get("public") is True:
                bind("run.service", deployable, RUN_INVOKER, (svc or {}).get("iam"), region, ALL_USERS)
            elif on:
                for inv in d.get("invokers") or []:
                    bind("run.service", deployable, RUN_INVOKER, (svc or {}).get("iam"), region, sa_member(inv, project))
            gar = d.get("image_repository")
            if gar:
                bind("artifactregistry.repository", gar, GAR_WRITER,
                     ((state.get("gar_repositories") or {}).get(gar) or {}).get("iam"))
        if on:
            # never needs-jgd: every other line on <d>-run and on the service is reported, never removed
            known = {(SA_USER, m) for m in act_as}
            for e in sa.get("iam") or []:
                for mem in e.get("members") or []:
                    if (e.get("role"), mem) not in known:
                        extras.append(("unregistered-binding", {
                            "resource_type": "iam.serviceAccount", "resource": runtime_email,
                            "role": e.get("role"), "member": mem}))
            if svc is not None:
                known = {(RUN_DEV, member)} | {(RUN_INVOKER, sa_member(n, project)) for n in d.get("invokers") or []}
                if d.get("public") is True:
                    known.add((RUN_INVOKER, ALL_USERS))
                for e in svc.get("iam") or []:
                    for mem in e.get("members") or []:
                        # allUsers on a service that is not `public: true` has its own report above
                        if (e.get("role"), mem) in known or (e.get("role"), mem) == (RUN_INVOKER, ALL_USERS):
                            continue
                        extras.append(("unregistered-binding", {
                            "resource_type": "run.service", "resource": deployable, "region": region,
                            "role": e.get("role"), "member": mem}))
            continue
        # F7 writes NO service-account policy without the mode (ruling 21: one writer, the access-provisioning
        # side). It only READS the runtime SA's policy and reports each line that is not live yet.
        lines = []
        if svc is None:
            lines.append(("act_as: repo-admin", admin_member))
        lines.append(("deployed_by: %s" % deployer, member))
        for need, mem in lines:
            if not held(sa.get("iam"), SA_USER, mem):
                writes.append(("needs-jgd", {
                    "resource_type": "iam.serviceAccount", "resource": runtime_email,
                    "role": SA_USER, "member": mem, "needs": need}))

    for d in jobs_of(repo) if on else []:
        job, region, starter = d["cloud_run_job"], d["region"], d.get("starter")
        live_job = (state.get("cloud_run_jobs") or {}).get(job)
        wanted = None               # the one (role, member) the Job should hold; none without `starter`
        if starter is not None:
            invoker = "%s@%s.iam.gserviceaccount.com" % (job + "-invoker", project)
            wanted = (executor_role(starter), "serviceAccount:" + invoker)
            policy = ((state.get("service_accounts") or {}).get(job + "-invoker") or {}).get("iam") or []
            attached = [sa_member(n, project) for n in starter["attached_by"]]
            for mem in attached:
                if not held(policy, SA_USER, mem):
                    front.append(("add-resource-binding", {"resource_type": "iam.serviceAccount",
                                                           "resource": invoker, "role": SA_USER, "member": mem}))
            for e in policy:
                for mem in e.get("members") or []:
                    if e.get("role") != SA_USER or mem not in attached:
                        extras.append(("unregistered-binding", {
                            "resource_type": "iam.serviceAccount", "resource": invoker,
                            "role": e.get("role"), "member": mem}))
        if live_job is None:
            writes.append(("job-missing", {
                "job": job, "region": region,
                "reason": "the Job does not exist yet: the project's own deploy creates it; run "
                          "repos-deploy-scope again afterwards"}))
            continue
        iam = live_job.get("iam")
        if wanted and not held(iam, *wanted):
            writes.append(("add-resource-binding", {"resource_type": "run.job", "resource": job, "region": region,
                                                    "role": wanted[0], "member": wanted[1]}))
        for e in iam or []:
            for mem in e.get("members") or []:
                if (e.get("role"), mem) != wanted:
                    extras.append(("unregistered-binding", {
                        "resource_type": "run.job", "resource": job, "region": region,
                        "role": e.get("role"), "member": mem}))

    def emit(items):
        res = []
        for verb, details in items:
            if verb in PASS_THROUGH or mode == "enforce":
                res.append(act(name, verb, details))
            else:
                res.append(act(name, "drift", dict(would=verb, **details)))
        return res

    return emit(front), emit(writes + extras)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--feature", required=True)
    ap.add_argument("--register", required=True)
    ap.add_argument("--state", required=True)
    ap.add_argument("--repo-admin-sa-email", required=True)
    ap.add_argument("--report-only", action="store_true",
                    help="plan every entry as `report`, whatever the register says (never a write verb)")
    ap.add_argument("--owned", action="store_true",
                    help="print the second check before writing (owned.json) instead of the plan: `{}` without "
                         "the mode accounts: project-owned")
    args = ap.parse_args(argv)
    if args.feature != FEATURE:
        print("error: register: unknown feature %r" % args.feature, file=sys.stderr)
        return 2
    with open(args.register) as f:
        reg = yaml.safe_load(f)
    # F1-style validation first: a name that is not a valid service/region/SA/repo name (or that
    # starts with '-') must never reach a command line, so nothing is planned for a bad register.
    try:
        repos_plan.validate_core(reg)
        repos_plan.validate_register_feature(reg)
        repos_plan.validate_accounts_mode(reg)
    except repos_plan.PlanError as e:
        print("\n".join(e.errors), file=sys.stderr)
        return 1
    with open(args.state) as f:
        state = json.load(f)
    on = repos_plan.accounts_mode(reg)
    if on:
        errs = check_accounts(reg, state)
        if errs:
            print("\n".join(errs), file=sys.stderr)
            return 1
    if args.owned:
        print(json.dumps(owned_state(reg, state, args.repo_admin_sa_email) if on else {}))
        return 0
    default_mode = ((reg.get("defaults") or {}).get("mode")) or "report"
    errors, fronts, rests = [], [], []
    for repo in reg.get("repos") or []:
        mode = "report" if args.report_only else (repo.get("mode") or default_mode)
        front, rest = plan_repo(repo, mode, state, errors, args.repo_admin_sa_email, on=on)
        fronts.extend(front)
        rests.append((repo["name"], bool(front), rest))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    actions = list(fronts)
    for name, had_front, rest in rests:
        # a repo is in sync only when nothing at all is planned for it, an act-as line included
        actions.extend(rest or ([] if had_front else [act(name, "in-sync", {})]))
    print(json.dumps(actions, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
