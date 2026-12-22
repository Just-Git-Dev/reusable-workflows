#!/usr/bin/env python3
"""The accounts the register derives instead of listing (docs/repos-register.md section 13). Pure: no
network, no clock, no environment. One kind today: the test sign-in account `<d>-tester`.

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
"""

import repos_plan

DESCRIPTION = "Test sign-in account of {} (standard kind test_signin; derived by the register, do not edit)"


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
