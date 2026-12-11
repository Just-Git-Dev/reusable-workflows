#!/usr/bin/env python3
"""Generate catalog.json — the machine-readable input contract for every reusable workflow.

Why this exists: a consuming repo's coding agent should not have to parse ~7,500 lines
of workflow YAML to learn that `deploy-cloudflare-pages` takes `output_dir`. Prose docs
answer that too, but prose drifts — as of 2026-08-11 the docs' own example pins had
spread across twelve different release tags. This file is GENERATED from the shipped
YAML and verified in CI (`--check`), so it cannot drift by construction.

Contracts only. Judgement — which workflow to use, what to watch out for — lives in
AGENTS.md, which is hand-written and links here.

    python3 scripts/gen_catalog.py            # write catalog.json
    python3 scripts/gen_catalog.py --check    # fail if catalog.json is stale

`key_recipients` is the one list of shared workflows that take a GitHub App private key, found by
tracing the secret into create-github-app-token's `private-key:` (see trace_app_key_secrets).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

# The tests load this file by path, so its own folder is not on sys.path yet (build-readiness C6).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import contract_block  # noqa: E402

try:  # absent means no checker; any OTHER import failure is a broken checker and must stop the run
    import check_contract_drift  # type: ignore  # noqa: E402
except ModuleNotFoundError as _e:
    if _e.name != "check_contract_drift":
        raise SystemExit(f"::error::scripts/check_contract_drift.py exists but cannot be imported: {_e}")
    check_contract_drift = None

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
CATALOG = ROOT / "catalog.json"
ACTIONS = ROOT / "actions"


def _clean(text: str | None) -> str:
    """Collapse YAML folded/multiline descriptions to one line."""
    if not text:
        return ""
    return " ".join(str(text).split())


# --- key_recipients: which shared workflows may receive a GitHub App private key ----------------
# The trace below is PURE (workflow text + a `load(relpath) -> text | None` callback, no file or
# network access of its own) and self-contained (stdlib + yaml), so the fleet preflight can carry
# an identical copy and run it on a workflow fetched at a consumer's pinned ref.
#
# A secret is an App key when its value reaches `actions/create-github-app-token`'s `private-key:`
# input: directly in a step, through a composite action's input (`actions/<name>/action.yml`), or
# through a nested `uses:` of another shared workflow, at most TRACE_DEPTH hops. A key-NAMED secret
# that never reaches that input (an R2 access key) is not listed. A value handed to a SCRIPT through
# `env:` is not followed: only `private-key:` is the signal.
TRACE_DEPTH = 2
_MINT = "actions/create-github-app-token@"
_SELF = "Just-Git-Dev/reusable-workflows/"
_WF_REF = re.compile(r"^(?:\./|" + re.escape(_SELF) + r")\.github/workflows/([A-Za-z0-9._-]+\.yml)(?:@.*)?$")
_ACT_REF = re.compile(r"^(?:\./|" + re.escape(_SELF) + r")actions/([A-Za-z0-9._-]+)(?:@.*)?$")


def _uses_expr(expr: str, ctx: str, name: str) -> bool:
    """True when the `${{ }}` text reads `<ctx>.<name>` (ctx is `secrets` or `inputs`)."""
    return re.search(r"\b" + ctx + r"\.(?:" + re.escape(name) + r")(?![A-Za-z0-9_-])", str(expr or "")) is not None


def _flows_to_mint(doc: dict, ctx: str, name: str, load, depth: int, unresolved: list) -> str | None:
    """How `<ctx>.<name>` of this workflow (`secrets`) or composite action (`inputs`) reaches a mint:
    "direct", "action:<n>", "workflow:<file>", or None. Unloadable callees are appended to unresolved."""
    jobs = (doc.get("jobs") or {}).values() if ctx == "secrets" else [{"steps": (doc.get("runs") or {}).get("steps")}]
    for job in jobs:
        uses = str(job.get("uses") or "")
        m = _WF_REF.match(uses)
        if m and depth > 0:
            for k, v in (job.get("secrets") or {}).items() if isinstance(job.get("secrets"), dict) else []:
                if not _uses_expr(v, ctx, name):
                    continue
                text = load(f".github/workflows/{m.group(1)}")
                if text is None:
                    unresolved.append(f"workflow:{m.group(1)}")
                elif _flows_to_mint(yaml.safe_load(text), "secrets", k, load, depth - 1, unresolved):
                    return f"workflow:{m.group(1)}"
        for step in job.get("steps") or []:
            suses, with_ = str(step.get("uses") or ""), step.get("with") or {}
            if suses.startswith(_MINT):
                if _uses_expr(with_.get("private-key"), ctx, name):
                    return "direct"
                continue
            a = _ACT_REF.match(suses)
            if a and depth > 0:
                for k, v in with_.items():
                    if not _uses_expr(v, ctx, name):
                        continue
                    text = load(f"actions/{a.group(1)}/action.yml")
                    if text is None:
                        unresolved.append(f"action:{a.group(1)}")
                    elif _flows_to_mint(yaml.safe_load(text), "inputs", k, load, depth - 1, unresolved):
                        return f"action:{a.group(1)}"
    return None


def trace_app_key_secrets(text: str, load, depth: int = TRACE_DEPTH) -> tuple[dict, list]:
    """(found, unresolved) for one `workflow_call` workflow: found maps each declared secret that
    reaches an App-token mint to how ("direct" | "action:<n>" | "workflow:<file>"); unresolved lists
    callees `load` could not supply (the caller must report these, never treat them as a pass)."""
    doc = yaml.safe_load(text)
    triggers = doc.get("on", doc.get(True)) or {}
    declared = ((triggers.get("workflow_call") or {}).get("secrets") or {})
    found, unresolved = {}, []
    for secret in declared:
        via = _flows_to_mint(doc, "secrets", secret, load, depth, unresolved)
        if via:
            found[secret] = via
    return found, sorted(set(unresolved))


def environment_rule(text: str, load) -> dict:
    """The environment rule of a workflow: the `environment` input's default, and whether it refuses
    any other name. "Refuses" = a shell test `"$VAR" = "<default>"` (or `"${VAR:-...}" = ...`) in a
    `run:` body or a script it calls (`actions/<dir>/<file>.sh`), where VAR is bound from
    `inputs.environment` in a step `env:`."""
    doc = yaml.safe_load(text)
    triggers = doc.get("on", doc.get(True)) or {}
    spec = ((triggers.get("workflow_call") or {}).get("inputs") or {}).get("environment") or {}
    default = str(spec.get("default", ""))
    bodies, vars_ = [], set()
    for job in (doc.get("jobs") or {}).values():
        for step in job.get("steps") or []:
            run = str(step.get("run") or "")
            bodies.append(run)
            for k, v in (step.get("env") or {}).items():
                if _uses_expr(v, "inputs", "environment"):
                    vars_.add(k)
            for sm in re.finditer(r"actions/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\.sh", run):
                body = load(sm.group(0))
                if body is not None:
                    bodies.append(body)
    refuses = False
    if default:
        for var in vars_:
            pat = r'"\$\{?' + re.escape(var) + r'(?::-[^}"]*)?\}?"\s*=\s*"' + re.escape(default) + '"'
            refuses = refuses or any(re.search(pat, b) for b in bodies)
    return {"default": default, "refuses_other_names": refuses}


def key_recipients(workflows: dict[str, str], load) -> dict:
    """name -> {secret, via, environment}. `workflows` maps a workflow name (file stem) to its text.
    Raises when a trace could not be completed or a workflow takes two different App keys."""
    out = {}
    for name, text in sorted(workflows.items()):
        found, unresolved = trace_app_key_secrets(text, load)
        if unresolved:
            raise SystemExit(f"::error::{name}: could not trace the key through {unresolved}")
        if not found:
            continue
        if len(found) != 1:
            raise SystemExit(f"::error::{name}: {len(found)} App-key secrets {sorted(found)}; the catalog records one")
        (secret, via), = found.items()
        out[name] = {"secret": secret, "via": via, "environment": environment_rule(text, load)}
    return out


def _loader(root: Path):
    def load(rel: str) -> str | None:
        p = root / rel
        return p.read_text() if p.is_file() else None
    return load


def contract(path: Path, waived_sites: dict | None = None) -> dict | None:
    text = path.read_text()
    doc = yaml.safe_load(text)
    # `on:` parses as boolean True in YAML 1.1 — accept either spelling.
    triggers = doc.get("on", doc.get(True)) or {}
    if "workflow_call" not in triggers:
        return None  # this repo's own CI, not a reusable
    call = triggers["workflow_call"] or {}

    inputs = {}
    for name, spec in (call.get("inputs") or {}).items():
        spec = spec or {}
        inputs[name] = {
            "type": spec.get("type", "string"),
            "required": bool(spec.get("required", False)),
            "default": spec.get("default"),
            "description": _clean(spec.get("description")),
        }

    secrets = {}
    for name, spec in (call.get("secrets") or {}).items():
        spec = spec or {}
        secrets[name] = {
            "required": bool(spec.get("required", False)),
            "description": _clean(spec.get("description")),
        }

    outputs = {
        name: _clean((spec or {}).get("description"))
        for name, spec in (call.get("outputs") or {}).items()
    }

    # What the called workflow's jobs ask for: the EFFECTIVE grant, the job's own block, else the
    # workflow's top-level block, else `inherits-caller` (the badge jobs avoid forcing
    # `contents: write` on callers that do not want it, DECISIONS.md 2026-08-11).
    # `permissions_source` says which of the three it is. Membership tests, not truthiness:
    # `permissions: {}` is a real grant of nothing.
    jobs = {}
    for job_name, job in (doc.get("jobs") or {}).items():
        if "permissions" in job:
            granted, source = job["permissions"], "job"
        elif "permissions" in doc:
            granted, source = doc["permissions"], "workflow"
        else:
            granted, source = "inherits-caller", "caller"
        jobs[job_name] = {
            "declared_permissions": granted,
            "permissions_source": source,
            "conditional": "if" in job,
        }

    return {
        "workflow": path.name,
        "path": f".github/workflows/{path.name}",
        "name": doc.get("name", path.stem),
        "inputs": inputs,
        "secrets": secrets,
        "outputs": outputs,
        "jobs": jobs,
        # Always present: None = not adopted. Validation (workflow_errors) runs in build().
        "contract": contract_block.parse_contract(text, path.stem, _loader(ROOT), waived_sites=waived_sites),
    }


def action_contract(path: Path) -> dict:
    """A composite action's contract: inputs + outputs. Used as a step, so no jobs."""
    doc = yaml.safe_load(path.read_text())
    inputs = {}
    for name, spec in (doc.get("inputs") or {}).items():
        spec = spec or {}
        inputs[name] = {
            "required": bool(spec.get("required", False)),
            "default": spec.get("default"),
            "description": _clean(spec.get("description")),
        }
    outputs = {
        name: _clean((spec or {}).get("description"))
        for name, spec in (doc.get("outputs") or {}).items()
    }
    rel = path.relative_to(ROOT).parent
    return {
        "action": str(rel),
        "uses": f"Just-Git-Dev/reusable-workflows/{rel}",
        "name": doc.get("name", path.parent.name),
        "runs": (doc.get("runs") or {}).get("using"),
        "inputs": inputs,
        "outputs": outputs,
    }


def _helper_outputs() -> tuple:
    """The outputs actions/preconditions declares, from its action.yml once that exists."""
    p = ACTIONS / "preconditions" / "action.yml"
    if p.is_file():
        return tuple((yaml.safe_load(p.read_text()) or {}).get("outputs") or {})
    return contract_block.HELPER_OUTPUTS


def build_all() -> tuple[dict, dict]:
    """(catalog, contracts.json content). Fails loudly (SystemExit, nothing written) on any contract finding."""
    paths = sorted(WORKFLOWS.glob("*.yml"))
    waived = check_contract_drift.waived_sites() if check_contract_drift else {}
    entries, errors = {}, []
    for path in paths:
        try:
            c = contract(path, waived)
        except contract_block.ContractError as e:  # a malformed block: an ::error:: line, not a traceback
            errors.append(str(e))
            continue
        if c:
            entries[path.stem] = c
    actions = {p.parent.name: action_contract(p) for p in sorted(ACTIONS.glob("*/action.yml"))}
    texts = {p.stem: p.read_text() for p in paths if p.stem in entries}
    for stem, text in sorted(texts.items()):
        errors += [f"{stem}: {e}" for e in contract_block.workflow_errors(text, stem, helper_outputs=_helper_outputs())]
    files = {f".github/workflows/{p.name}": p.read_text() for p in paths}
    files.update({str(p.relative_to(ROOT)): p.read_text() for p in sorted(ACTIONS.glob("*/action.yml"))})
    errors += contract_block.contracts_path_check(files)["errors"]
    for rel, text in files.items():
        if rel.startswith("actions/") and contract_block.extract_block(text)[0] is not None:
            errors.append(f"{rel}: a contract block in a composite action is not supported yet")
    if errors:
        raise SystemExit("\n".join(f"::error::{e}" for e in errors))
    contracts = {s: e["contract"] for s, e in entries.items()}
    try:
        checks = contract_block.contract_checks(contracts, check_contract_drift)
    except contract_block.ContractError as e:
        raise SystemExit(f"::error::{e}")
    catalog = {
        "actions": actions,
        "key_recipients": key_recipients(texts, _loader(ROOT)),
        "$comment": (
            "GENERATED by scripts/gen_catalog.py from the shipped workflow YAML — "
            "do not hand-edit; CI verifies it. Contracts only: see AGENTS.md for "
            "which workflow to use and the gotchas. Resolve the version to pin at "
            "read time (gh release view --json tagName); it is deliberately absent here "
            "so this file cannot go stale between releases."
        ),
        "workflows": entries,
        "probe_types": contract_block.PROBE_TYPES,
        "contract_checks": checks,
    }
    return catalog, contract_block.contracts_json({"workflows": contracts, "actions": {}})


def build() -> dict:
    return build_all()[0]


def _render(obj: dict) -> str:
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def main() -> int:
    global ROOT, WORKFLOWS, CATALOG, ACTIONS
    if "--root" in sys.argv:  # a copy of the tree: the tests regenerate there, never in the repo
        ROOT = Path(sys.argv[sys.argv.index("--root") + 1]).resolve()
        WORKFLOWS, CATALOG, ACTIONS = ROOT / ".github" / "workflows", ROOT / "catalog.json", ROOT / "actions"
    cat, cj = build_all()
    fresh, fresh_cj = _render(cat), _render(cj)
    cj_path = ACTIONS / "preconditions" / "contracts.json"
    if "--check" in sys.argv:
        if not CATALOG.exists():
            print("::error::catalog.json is missing — run scripts/gen_catalog.py")
            return 1
        if CATALOG.read_text() != fresh:
            print(
                "::error::catalog.json is stale — a workflow's input contract changed "
                "without regenerating it. Run: python3 scripts/gen_catalog.py"
            )
            return 1
        if not cj_path.exists() or cj_path.read_text() != fresh_cj:
            print(
                "::error::actions/preconditions/contracts.json is missing or stale — "
                "run: python3 scripts/gen_catalog.py"
            )
            return 1
        print(f"catalog.json is current ({len(cat['workflows'])} workflows, {len(cat['actions'])} actions)")
        return 0
    CATALOG.write_text(fresh)
    cj_path.parent.mkdir(parents=True, exist_ok=True)
    cj_path.write_text(fresh_cj)
    print(f"wrote {CATALOG.relative_to(ROOT)} and {cj_path.relative_to(ROOT)} ({len(cat['workflows'])} workflows, {len(cat['actions'])} actions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
