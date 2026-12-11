#!/usr/bin/env python3
"""The workflow contract block: parse, check, and project it (SKELETON).

Plan: plans/2026-12-11-workflow-contract.md, section 1 (the block), section 2 (what the catalog
gains), build-readiness C5 and C6. This file is the R1b skeleton: the tables are empty and every
function returns nothing, so the R1b tests in tests/run_gen_catalog_tests.py fail on their
assertions. I1b fills it in.

Every rule is a pure function. The tables are keyword arguments whose defaults are the module
constants below; the tests pass their own. No CLI flag and no file may replace a table.
"""
from __future__ import annotations

# PROBE_TYPES: type -> {"resource": "projects/*/secrets/*", "probe_url": "<template over {resource}>",
#                       "status": "trial|measured|no-probe", "evidence": "<note>"}
PROBE_TYPES: dict[str, dict] = {}
# Workflows that are a rollback or restore path (section 1, "Recovery rule").
RECOVERY_WORKFLOWS: tuple[str, ...] = ()
# The two workflows whose guards exist today (section 1, "Guard rule").
GUARD_GRANDFATHERED: tuple[str, ...] = ("cleanup-gar-images", "retire-gar-packages")
# The outputs `actions/preconditions/action.yml` declares (section 3); I1b reads them from there.
HELPER_OUTPUTS: tuple[str, ...] = ()


class ContractError(Exception):
    """A contract failure that must stop the generator (exit 1, nothing written)."""


def parse_contract(text, name, load=None, *, waived_sites=None, probe_types=PROBE_TYPES):
    """Section 2's `contract` value for one workflow text: None when there is no block, else
    {requires, inputs, effects, github_token, complete, waived_sites}. Each `requires` entry gains
    `probe_status` (from the type table) and, when traced through a nested `uses:`, `via`."""
    return None


def workflow_errors(text, name, *, probe_types=PROBE_TYPES, recovery_workflows=RECOVERY_WORKFLOWS,
                    guard_grandfathered=GUARD_GRANDFATHERED, helper_outputs=HELPER_OUTPUTS):
    """Every fail-loud finding for one workflow (block shape, keys, `{x}`, guard and recovery
    rules, placement that needs no login step). A list of strings; empty means clean."""
    return []


def contracts_path_check(files):
    """`files` maps a repo-relative path to its text. {"sites": [(path, job)], "errors": [str]}:
    every helper step passing `contracts_path`, and an error for each outside ci.yml's
    `preconditions-selftest` job."""
    return {"sites": [], "errors": []}


def contract_checks(contracts, checker):
    """{"drift_rules", "passed_digest"} for the catalog top level. Raises ContractError when any
    contract is non-null and the checker is absent, returns no digest, or raises."""
    return None


def contracts_json(contracts, *, probe_types=PROBE_TYPES):
    """The run-time subset written to actions/preconditions/contracts.json (build-readiness C7)."""
    return None
