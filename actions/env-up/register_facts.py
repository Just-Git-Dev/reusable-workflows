#!/usr/bin/env python3
"""Read-only facts the env-up doctor needs from the register(s) (docs/env-up.md D3, checks A5a, A5b, B3-B6, V1-V4).

  register_facts.py services <register>
      one line per `deploys` entry with a `cloud_run` name: "<name> <region> <env_secret 1|0> <image_repository 1|0>"
  register_facts.py a5 <env-register> <deploy-register> <env> <turnstile_secret_repo> <turnstile_sitekey_repo>
      prints "<A5a|A5b> <reason>" for the first reason the registers would not make the chain write,
      exit 1; silent, exit 0, when they would. A5a (F9, Turnstile) judges the environment register,
      A5b (F5-F8) the deploy register; with one register both arguments name the same file (D3).

Mode resolution is the planner's: a repo's `mode`, else `defaults.mode`, else `report`
(scripts/repos_plan.py mode_of; F6 reads `defaults.mode`, an SA entry may carry its own).
"""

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


def mode_of(reg, entry):
    return entry.get("mode") or (reg.get("defaults") or {}).get("mode") or "report"


def services(reg):
    for repo in reg.get("repos") or []:
        for d in repo.get("deploys") or []:
            if isinstance(d, dict) and d.get("cloud_run"):
                yield (d["cloud_run"], d.get("region") or "", d.get("env_secret") is True,
                       bool(d.get("image_repository")))


def a5a(reg, env, ts_secret_repo, ts_sitekey_repo):
    """The environment register makes F9 (and Turnstile's Environment writes) write."""
    repos = reg.get("repos") or []
    listing = [r for r in repos if lists_env(r, env)]
    if not listing:
        return "no repo in the register lists `%s` under `environments`: add `%s` to `environments` of the repos that need it" % (env, env)
    for r in listing:
        if mode_of(reg, r) != "enforce":
            return "%s lists `%s` but is in `report`: read a report run of F5-F9, then switch it to `enforce` by a register PR (repos-register.md section 4)" % (r.get("name"), env)
    for what, name in (("turnstile_secret_repo", ts_secret_repo), ("turnstile_sitekey_repo", ts_sitekey_repo)):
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


def a5(env_reg, deploy_reg, env, ts_secret_repo, ts_sitekey_repo):
    """("A5a"|"A5b", reason) for the first failure, A5a judged first; None when both pass."""
    problem = a5a(env_reg, env, ts_secret_repo, ts_sitekey_repo)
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
    if len(argv) == 7 and argv[1] == "a5":
        found = a5(load(argv[2]), load(argv[3]), argv[4], argv[5], argv[6])
        if found:
            print("%s %s" % found)
            return 1
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
