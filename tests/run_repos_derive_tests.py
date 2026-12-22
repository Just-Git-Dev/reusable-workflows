#!/usr/bin/env python3
"""Self-test for scripts/repos_derive.py (docs/repos-register.md section 13): the accounts the register
derives from `test_signin`. Usage:  python3 tests/run_repos_derive_tests.py
"""

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures-repos"
sys.path.insert(0, str(ROOT / "scripts"))

CASES = []


def case(fn):
    CASES.append(fn)
    return fn


def derive(reg):
    import repos_derive
    return repos_derive.derive(reg)


def valid():
    import yaml
    return yaml.safe_load((FIX / "testsignin-valid.yaml").read_text())


def description(d):
    return f"Test sign-in account of {d} (standard kind test_signin; derived by the register, do not edit)"


@case
def one_record_per_test_signin_in_register_order():
    assert derive(valid()) == [
        {"name": "api-tester", "service": "api", "declared_in": "api", "sign_in_repo": "project",
         "environment": "e2e", "retired": False, "mode": "enforce", "description": description("api")},
        {"name": "ledger-tester", "service": "ledger", "declared_in": "ledger", "sign_in_repo": "ledger",
         "environment": "stage.e2e_1-x", "retired": True, "mode": "report", "description": description("ledger")}]


@case
def mode_is_the_holding_repo_then_defaults_then_report():
    r = valid()
    del r["defaults"]["mode"]
    assert [t["mode"] for t in derive(r)] == ["report", "report"]
    r["repos"][0]["mode"] = "enforce"
    assert [t["mode"] for t in derive(r)] == ["enforce", "report"]
    # the sign-in repo gives no mode, even when it is in the register
    r = valid()
    r["repos"].append({"name": "project", "mode": "report"})
    assert derive(r)[0]["mode"] == "enforce"


@case
def nothing_without_the_mode_or_without_the_key():
    r = valid()
    del r["defaults"]["accounts"]
    assert derive(r) == []
    r = valid()
    for repo in r["repos"]:
        for dep in repo["deploys"]:
            dep.pop("test_signin", None)
    assert derive(r) == []


@case
def two_regions_with_one_key_give_exactly_one_record():
    r = valid()
    r["repos"][0]["deploys"].append({"cloud_run": "api", "region": "us-central1", "env_secret": True})
    assert [t["name"] for t in derive(r)] == ["api-tester", "ledger-tester"]


@case
def derive_does_not_change_the_register():
    r = valid()
    before = copy.deepcopy(r)
    derive(r)
    assert r == before


@case
def the_description_fits_the_marker():
    got = derive(valid())
    assert got
    for t in got:
        assert len(("[project-owned] " + t["description"]).encode()) <= 256


def main():
    failed = []
    for fn in CASES:
        try:
            fn()
        except AssertionError as e:
            failed.append((fn.__name__, str(e)[:300]))
        except Exception as e:
            failed.append((fn.__name__, f"{type(e).__name__}: {str(e)[:300]}"))
    for name, why in failed:
        print(f"FAIL {name}: {why}")
    print(f"repos_derive: examined {len(CASES)} cases: {len(CASES) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed or not CASES else 0


if __name__ == "__main__":
    sys.exit(main())
