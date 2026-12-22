#!/usr/bin/env python3
"""Read-only facts the env-up doctor needs from the register(s) (docs/env-up.md D3, checks A5a, A5b, B3-B6, V1-V4).

  register_facts.py services <register>
      one line per `deploys` entry with a `cloud_run` name: "<name> <region> <env_secret 1|0> <image_repository 1|0>"
  register_facts.py a5 <env-register> <deploy-register> <env> <turnstile_secret_repo> <turnstile_sitekey_repo>
      prints "<A5a|A5b> <reason>" for the first reason the registers would not make the chain write,
      exit 1; silent, exit 0, when they would. A5a (F9, Turnstile) judges the environment register,
      A5b (F5-F8) the deploy register; with one register both arguments name the same file (D3).

Three read-only commands for the mode `accounts: project-owned` (docs/env-up.md D10); `services` and `a5` are unchanged:
  register_facts.py accounts <register>
      prints `project-owned` when defaults.accounts is exactly that string, else nothing
  register_facts.py act-as <register>
      one "<d> <account>" line per also_deployed_by name of a cloud_run entry
  register_facts.py outside-accounts <register>
      the sorted unique names in also_deployed_by and invokers that do not end in -run or -deployer
      (the shared accounts the access side declares)

Two more for the test sign-in accounts (`test_signin`, docs/env-up.md "The sign-in Environment check"):
  register_facts.py test-signin <deploy-register> <environment-register>
      one "<d> <repo> <environment> <live|retired> <listed 1|0> <mode> <match-all>" line per entry with `test_signin`;
      `listed`, `mode` and `match-all` are the environment register's; `mode` is `-` when it does not hold <repo>,
      `match-all` is `<branch|tag>:<name>`, the first rule of only `*`, `?` and `/` listed for the Environment, else `-`
  register_facts.py org <register>
      prints the register's `org`

Mode resolution is the planner's: a repo's `mode`, else `defaults.mode`, else `report`
(scripts/repos_plan.py mode_of; F6 reads `defaults.mode`, an SA entry may carry its own).
"""

import os
import re
import sys

import yaml


def load(path):
    with open(path) as f:
        return yaml.safe_load(f) or {}


def lists_env(repo, env):
    for e in repo.get("environments") or []:
        if (e.get("name") if isinstance(e, dict) else e) == env:
            return True
    return False


def match_all_rule(repo, env):
    """`<branch|tag>:<name>` of the first listed rule made only of `*`, `?` and `/`: it names no branch or tag."""
    for e in repo.get("environments") or []:
        if isinstance(e, dict) and e.get("name") == env:
            for kind, key in (("branch", "branches"), ("tag", "tags")):
                for name in _names(e, key):
                    if re.fullmatch(r"[*?/]+", name):
                        return kind + ":" + name
    return None


def mode_of(reg, entry):
    return entry.get("mode") or (reg.get("defaults") or {}).get("mode") or "report"


def services(reg):
    for repo in reg.get("repos") or []:
        for d in repo.get("deploys") or []:
            if isinstance(d, dict) and d.get("cloud_run"):
                yield (d["cloud_run"], d.get("region") or "", d.get("env_secret") is True,
                       bool(d.get("image_repository")))


def accounts_mode(reg):
    """True when `defaults.accounts` is exactly the string `project-owned` (the planner's rule; never raises)."""
    defaults = reg.get("defaults") if isinstance(reg, dict) else None
    value = defaults.get("accounts") if isinstance(defaults, dict) else None
    return isinstance(value, str) and value == "project-owned"


def _deploys(reg):
    for repo in (reg.get("repos") or []) if isinstance(reg, dict) else []:
        for d in repo.get("deploys") or []:
            if isinstance(d, dict) and d.get("cloud_run"):
                yield d


def _names(d, key):
    value = d.get(key)
    return [n for n in value if isinstance(n, str)] if isinstance(value, list) else []


def act_as(reg):
    for d in _deploys(reg):
        for name in _names(d, "also_deployed_by"):
            yield d["cloud_run"], name


def outside_accounts(reg):
    names = set()
    for d in _deploys(reg):
        names.update(_names(d, "also_deployed_by") + _names(d, "invokers"))
    return sorted(n for n in names if not n.endswith(("-run", "-deployer")))


def test_signin(deploy_reg, env_reg):
    """The pairs, from the planner's derivation. A register without the key is not judged here at all."""
    if not accounts_mode(deploy_reg) or not any("test_signin" in d for d in _deploys(deploy_reg)):
        return
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
    import repos_derive
    import repos_plan

    repos_plan.validate_core(deploy_reg)
    repos_plan.validate_accounts_mode(deploy_reg)
    repos = {r.get("name"): r for r in env_reg.get("repos") or []}
    for t in repos_derive.derive(deploy_reg):
        name, env = t["sign_in_repo"], t["environment"]
        repo = repos.get(name)
        yield (t["service"], name, env, "retired" if t["retired"] else "live",
               int(repo is not None and lists_env(repo, env)), "-" if repo is None else mode_of(env_reg, repo),
               (repo is not None and match_all_rule(repo, env)) or "-")


def a5a(reg, env, verify_repo, widget_repo):
    """The environment register makes F9 (and Turnstile's Environment writes) write."""
    repos = reg.get("repos") or []
    listing = [r for r in repos if lists_env(r, env)]
    if not listing:
        return "no repo in the register lists `%s` under `environments`: add `%s` to `environments` of the repos that need it" % (env, env)
    for r in listing:
        if mode_of(reg, r) != "enforce":
            return "%s lists `%s` but is in `report`: read a report run of F5-F9, then switch it to `enforce` by a register PR (repos-register.md section 4)" % (r.get("name"), env)
    for what, name in (("turnstile_secret_repo", verify_repo), ("turnstile_sitekey_repo", widget_repo)):
        if name:
            r = next((x for x in repos if x.get("name") == name), None)
            if r is None or not lists_env(r, env):
                return "%s `%s` does not list `%s` under `environments`: add `%s` to `environments` of %s" % (what, name, env, env, name)
    return None


def a5b(reg):
    """The deploy register makes F5-F8 write."""
    for r in reg.get("repos") or []:
        if r.get("deploys") and mode_of(reg, r) != "enforce":
            return "%s has a `deploys` entry and is in `report`: read a report run of F5-F9, then switch it to `enforce` by a register PR (repos-register.md section 4)" % r.get("name")
    sas = reg.get("service_accounts") or []
    f6 = [mode_of(reg, s) for s in sas if isinstance(s, dict)] or [mode_of(reg, {})]
    if any(m != "enforce" for m in f6):
        return "F6 (service accounts) resolves to `report`: set `defaults.mode: enforce` (or each service_accounts entry's `mode`) by a register PR (repos-register.md section 4)"
    return None


def a5(env_reg, deploy_reg, env, verify_repo, widget_repo):
    """("A5a"|"A5b", reason) for the first failure, A5a judged first; None when both pass."""
    problem = a5a(env_reg, env, verify_repo, widget_repo)
    if problem:
        return "A5a", problem
    problem = a5b(deploy_reg)
    if problem:
        return "A5b", problem
    return None


def main(argv):
    if len(argv) >= 3 and argv[1] == "services":
        for name, region, es, img in services(load(argv[2])):
            print(name, region, int(es), int(img))
        return 0
    if len(argv) == 3 and argv[1] == "accounts":
        if accounts_mode(load(argv[2])):
            print("project-owned")
        return 0
    if len(argv) == 3 and argv[1] == "act-as":
        for d, name in act_as(load(argv[2])):
            print(d, name)
        return 0
    if len(argv) == 3 and argv[1] == "outside-accounts":
        for name in outside_accounts(load(argv[2])):
            print(name)
        return 0
    if len(argv) == 4 and argv[1] == "test-signin":
        for row in test_signin(load(argv[2]), load(argv[3])):
            print(*row)
        return 0
    if len(argv) == 3 and argv[1] == "org":
        print(load(argv[2]).get("org") or "")
        return 0
    if len(argv) == 7 and argv[1] == "a5":
        hit = a5(load(argv[2]), load(argv[3]), argv[4], argv[5], argv[6])
        if hit:
            print("%s %s" % (hit[0], hit[1]))
            return 1
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
