#!/usr/bin/env python3
"""The workflow contract block: parse, check, and project it.

Plan: plans/2026-12-11-workflow-contract.md, section 1 (the block), section 2 (what the catalog
gains), build-readiness C5, C6 and C7. This is PR-4 (I1b): everything that needs no login step. The
two placement rules that need one ("a `mode: requires` step after its login", "a `mode: inputs` step
before it") are R1c/I1c and are deliberately absent: no login matcher lives here.

Every rule is a pure function. The tables are keyword arguments whose defaults are the module
constants below; the tests pass their own. No CLI flag and no file may replace a table.
"""
from __future__ import annotations

import json
import re

import yaml

# PROBE_TYPES: type -> {"resource": "projects/*/secrets/*", "probe_url": "<template over {resource}>",
#                       "status": "trial|measured|no-probe", "evidence": "<note>"}
# Empty in PR-4: no workflow adopts a block yet, so no row is needed (rows arrive with their adopters).
PROBE_TYPES: dict[str, dict] = {}
# Workflows that are a rollback or restore path (section 1, "Recovery rule").
RECOVERY_WORKFLOWS: tuple[str, ...] = ("rollback-service",)
# The two workflows whose guards exist today (section 1, "Guard rule").
GUARD_GRANDFATHERED: tuple[str, ...] = ("cleanup-gar-images", "retire-gar-packages")
# The three outputs `actions/preconditions/action.yml` declares (section 3). gen_catalog reads them
# from that file once it exists and falls back to this tuple.
HELPER_OUTPUTS: tuple[str, ...] = ("result", "http", "results")

TRACE_DEPTH = 2
KINDS = ("gcp-iam", "gcp-api", "gcp-resource", "cloudflare-token", "r2-keys", "npm-token",
         "github-app", "github-token", "k8s-rbac", "custom")
EFFECT_KINDS = ("creates", "updates", "deletes", "destroys", "revokes", "disables", "overwrites",
                "shifts-traffic", "repo-write", "data-egress")
DESTRUCTIVE = ("deletes", "destroys", "revokes", "disables", "overwrites", "shifts-traffic")
TOP_KEYS = ("requires", "inputs", "effects", "github_token", "github_token_reason")
ENTRY_KEYS = ("id", "kind", "identity", "type", "permission", "resource", "check", "on_missing", "when",
              "when_state", "why_not_runtime", "verdict_step", "guards_destructive")
ENTRY_REQUIRED = ("id", "kind", "identity", "permission", "resource", "check", "on_missing")
EFFECT_KEYS = ("kind", "type", "identity", "target", "halfway", "when", "unguarded_reason")
RULE_KEYS = ("non_empty", "one_of", "pattern")
MODES = ("inputs", "requires", "one")

_FENCE_START = re.compile(r"^# --- contract")
_FENCE_END = re.compile(r"^# --- end contract ---\s*$")
_STRAY = re.compile(r"^#\s*(requires|effects)\s*:")
_BRACE = re.compile(r"\{([^{}]*)\}")
_WF_REF = re.compile(r"^(?:\./|Just-Git-Dev/reusable-workflows/)\.github/workflows/([A-Za-z0-9._-]+\.yml)(?:@.*)?$")
_HELPER_REF = re.compile(r"^(?:\./|Just-Git-Dev/reusable-workflows/)actions/preconditions(?:@.*)?$")
_INPUT_EXPR = re.compile(r"^\$\{\{\s*inputs\.([A-Za-z0-9_-]+)\s*\}\}$")


class ContractError(Exception):
    """A contract failure that must stop the generator (exit 1, nothing written)."""


# --- extraction ---------------------------------------------------------------------------------
def extract_block(text: str):
    """(block_dict | None, errors): the one fenced comment block of a file. A comment line starting
    `# requires:` / `# effects:` / `# --- contract` outside a well-formed fence is an error."""
    errors, blocks, cur = [], [], None
    for n, line in enumerate(text.splitlines(), 1):
        if cur is not None:
            if _FENCE_END.match(line):
                blocks.append(cur)
                cur = None
            elif _FENCE_START.match(line):
                errors.append(f"line {n}: a contract fence opens inside another")
            elif line.startswith("#"):
                cur["lines"].append(line[2:] if line.startswith("# ") else line[1:])
            else:
                errors.append(f"line {n}: a non-comment line inside the contract fence opened at line {cur['at']}")
            continue
        if _FENCE_START.match(line) and not _FENCE_END.match(line):
            cur = {"at": n, "lines": []}
        elif _FENCE_END.match(line):
            errors.append(f"line {n}: `# --- end contract ---` with no opening fence")
        else:
            m = _STRAY.match(line)
            if m:
                errors.append(f"line {n}: `# {m.group(1)}:` outside a well-formed contract fence")
    if cur is not None:
        errors.append(f"the contract fence opened at line {cur['at']} is never closed")
    if len(blocks) > 1:
        errors.append("a second contract block (exactly one per file)")
    if errors or not blocks:
        return None, errors
    try:
        body = yaml.safe_load("\n".join(blocks[0]["lines"]))
    except yaml.YAMLError as e:
        return None, [f"the contract block is not valid YAML: {e}"]
    if not isinstance(body, dict):
        return None, ["the contract block is not a mapping"]
    errs = _scalar_errors(body)
    return (None, errs) if errs else (body, [])


# Fields read as one value (looked up, compared, used as a dict key): a list or a map there would be a
# TypeError downstream, so it is a finding here, once, at parse time.
_ENTRY_SCALARS = ("id", "kind", "identity", "type", "permission", "resource", "check", "on_missing",
                  "when_state", "why_not_runtime", "verdict_step")
_EFFECT_SCALARS = ("kind", "type", "identity", "target", "halfway", "unguarded_reason")


def _scalar_errors(body):
    errs = []

    def scan(where, item, fields):
        if isinstance(item, dict):
            errs.extend(f"{where}: `{k}` must be a single value, not a list or a map"
                        for k in fields if isinstance(item.get(k), (list, dict)))

    scan("the contract block", body, ("github_token", "github_token_reason"))
    for key, fields in (("requires", _ENTRY_SCALARS), ("effects", _EFFECT_SCALARS)):
        items = body.get(key)
        for i, item in enumerate(items if isinstance(items, list) else []):
            scan(f"{key}[{i}]", item, fields)
    return errs


def _doc(text):
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError:
        return {}
    return d if isinstance(d, dict) else {}


def _call(doc):
    triggers = doc.get("on", doc.get(True)) or {}
    return (triggers.get("workflow_call") or {}) if isinstance(triggers, dict) else {}


def _input_specs(doc):
    if "runs" in doc:  # a composite action
        return doc.get("inputs") or {}
    return _call(doc).get("inputs") or {}


def _helper_steps(doc):
    """[(job, index, step)] for every step that uses actions/preconditions."""
    out = []
    jobs = (doc.get("jobs") or {}) if "runs" not in doc else {"(composite steps)": {"steps": (doc.get("runs") or {}).get("steps")}}
    for jname, job in jobs.items():
        for i, step in enumerate((job or {}).get("steps") or []):
            if isinstance(step, dict) and _HELPER_REF.match(str(step.get("uses") or "")):
                out.append((jname, i, step))
    return out


def _step_text(step):
    return " ".join(json.dumps(step.get(k), default=str) for k in ("if", "env", "with", "run") if k in step)


# --- validation ---------------------------------------------------------------------------------
def _is_literal(v):
    return isinstance(v, (bool, int, float, str))


def _type_ok(spec_type, v):
    if spec_type == "boolean":
        return isinstance(v, bool)
    if spec_type == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, str)


def _check_when(where, when, specs, errs):
    if when is None:
        return
    if not isinstance(when, dict):
        errs.append(f"{where}: `when` must be a map of input name to a literal or a list of literals")
        return
    for k, v in when.items():
        if k not in specs:
            errs.append(f"{where}: `when` names `{k}`, which is no input")
            continue
        vals = v if isinstance(v, list) else [v]
        stype = (specs[k] or {}).get("type", "string")
        if not vals or not all(_is_literal(x) for x in vals):
            errs.append(f"{where}: `when.{k}` must be a literal or a list of literals")
        elif not all(_type_ok(stype, x) for x in vals):
            errs.append(f"{where}: `when.{k}` has a literal whose JSON type is not the input's declared type `{stype}`")


def _check_braces(where, field, value, specs, errs):
    for name in _BRACE.findall(str(value)):
        if name not in specs:
            errs.append(f"{where}: `{{{name}}}` in `{field}` names no input")


def _path_fits(row_res, res):
    a, b = str(row_res).split("/"), str(res).split("/")
    if len(a) != len(b):
        return False
    return all((seg == "*" and bool(ent)) or seg == ent for seg, ent in zip(a, b))


def _block_errors(block, name, doc, probe_types, recovery_workflows, guard_grandfathered):
    errs = []
    specs = _input_specs(doc)
    secrets = _call(doc).get("secrets") or {}
    default_check = (specs.get("precondition_check") or {}).get("default")
    for k in block:
        if k not in TOP_KEYS:
            errs.append(f"unknown top-level key `{k}` in the contract block")
    if "requires" not in block or not isinstance(block.get("requires"), list):
        errs.append("the contract block needs `requires:` as a list (`[]` when it needs nothing)")
    gt = block.get("github_token")
    if gt not in ("explicit", "inherits-caller"):
        errs.append("`github_token` must be `explicit` or `inherits-caller`")
    elif gt == "inherits-caller" and not block.get("github_token_reason"):
        errs.append("`github_token: inherits-caller` needs `github_token_reason`")
    rules = block.get("inputs") or {}
    if not isinstance(rules, dict):
        errs.append("`inputs:` must be a map")
        rules = {}
    for iname, rule in rules.items():
        if iname not in specs:
            errs.append(f"inputs.{iname}: names no input")
        if not isinstance(rule, dict) or not rule:
            errs.append(f"inputs.{iname}: needs a map of rules")
            continue
        for rk, rv in rule.items():
            if rk not in RULE_KEYS:
                errs.append(f"inputs.{iname}: unknown rule `{rk}`")
            elif rk == "non_empty" and not isinstance(rv, bool):
                errs.append(f"inputs.{iname}.non_empty must be a boolean")
            elif rk == "one_of" and not (isinstance(rv, list) and rv):
                errs.append(f"inputs.{iname}.one_of must be a non-empty list")
            elif rk == "pattern" and not isinstance(rv, str):
                errs.append(f"inputs.{iname}.pattern must be a string")
    entries = [e for e in (block.get("requires") or []) if isinstance(e, dict)]
    if len(entries) != len(block.get("requires") or []):
        errs.append("every `requires` item must be a map")
    seen = set()
    for e in entries:
        eid = e.get("id")
        w = f"requires `{eid}`"
        if eid in seen:
            errs.append(f"{w}: duplicate id")
        seen.add(eid)
        for k in e:
            if k not in ENTRY_KEYS:
                errs.append(f"{w}: unknown key `{k}`")
        for k in ENTRY_REQUIRED:
            if k not in e:
                errs.append(f"{w}: missing `{k}`" + (" (no reader may default it)" if k in ("on_missing", "check") else ""))
        if e.get("kind") is not None and e["kind"] not in KINDS:
            errs.append(f"{w}: kind `{e['kind']}` is not one of {', '.join(KINDS)}")
        if e.get("check") is not None and e["check"] not in ("runtime", "declared"):
            errs.append(f"{w}: check must be `runtime` or `declared`")
        if e.get("on_missing") is not None and e["on_missing"] not in ("fail", "degrade", "report"):
            errs.append(f"{w}: on_missing must be `fail`, `degrade` or `report`")
        if e.get("identity") is not None and e["identity"] not in specs:
            errs.append(f"{w}: identity `{e['identity']}` is not an input")
        _check_braces(w, "resource", e.get("resource", ""), specs, errs)
        _check_when(w, e.get("when"), specs, errs)
        t = e.get("type")
        if e.get("check") == "declared" and not e.get("why_not_runtime"):
            errs.append(f"{w}: check: declared needs `why_not_runtime`")
        if e.get("check") == "runtime" and t is None:
            errs.append(f"{w}: a runtime entry needs `type` (a PROBE_TYPES row)")
        if t is not None:
            if t not in probe_types:
                errs.append(f"{w}: type `{t}` is no PROBE_TYPES row")
            elif e.get("resource") is not None and not _path_fits(probe_types[t]["resource"], e["resource"]):
                errs.append(f"{w}: resource `{e['resource']}` does not fit the `{t}` row `{probe_types[t]['resource']}`")
        if e.get("on_missing") == "report":
            if not e.get("verdict_step"):
                errs.append(f"{w}: a `report` entry needs `verdict_step`")
            if t is not None and t in probe_types and probe_types[t]["status"] != "measured":
                errs.append(f"{w}: a `report` entry is allowed only on a measured type, `{t}` is {probe_types[t]['status']}")
    # effects and the guard rule
    guards = [e for e in entries if e.get("guards_destructive")]
    in_recovery = name in recovery_workflows
    for e in guards:
        w = f"requires `{e.get('id')}`"
        row = probe_types.get(e.get("type"))
        if e.get("check") != "runtime":
            errs.append(f"{w}: a guard must be a runtime entry")
        if row is None or row["status"] != "measured":
            errs.append(f"{w}: a guard needs a measured type, `{e.get('type')}` is {row['status'] if row else 'no row'}")
        if default_check != "strict" and name not in guard_grandfathered:
            errs.append(f"{w}: a guard is allowed only in a workflow whose precondition_check default is strict (this one is `{default_check}`)")
        if in_recovery:
            errs.append(f"{w}: a guard is not allowed in a recovery workflow")
    effects = block.get("effects") or []
    if not isinstance(effects, list):
        errs.append("`effects:` must be a list")
        effects = []
    for i, f in enumerate(effects):
        if not isinstance(f, dict):
            errs.append(f"effects[{i}]: must be a map")
            continue
        w = f"effects[{i}] ({f.get('kind')})"
        for k in f:
            if k not in EFFECT_KEYS:
                errs.append(f"{w}: unknown key `{k}`")
        if f.get("kind") not in EFFECT_KINDS:
            errs.append(f"{w}: kind must be one of {', '.join(EFFECT_KINDS)}")
        _check_braces(w, "target", f.get("target", ""), specs, errs)
        _check_when(w, f.get("when"), specs, errs)
        if f.get("kind") not in DESTRUCTIVE:
            continue
        t, ident, half = f.get("type"), f.get("identity"), f.get("halfway")
        if t is None:
            errs.append(f"{w}: a destructive effect needs `type`")
        elif t not in probe_types:
            errs.append(f"{w}: type `{t}` is no PROBE_TYPES row")
        if ident is None:
            errs.append(f"{w}: a destructive effect needs `identity`")
        elif ident not in specs and ident not in secrets:
            errs.append(f"{w}: identity `{ident}` is neither an input nor a secret")
        if half not in ("possible", "no"):
            errs.append(f"{w}: a destructive effect needs `halfway: possible|no`")
        reason = f.get("unguarded_reason")
        status = probe_types.get(t, {}).get("status")
        if reason is not None:
            m = re.fullmatch(r"(pending-measurement|no-probe):(.+)", str(reason))
            if str(reason) == "recovery-path":
                if not in_recovery:
                    errs.append(f"{w}: unguarded_reason `recovery-path` is allowed only in a RECOVERY_WORKFLOWS workflow")
            elif not m:
                errs.append(f"{w}: unguarded_reason `{reason}` is not one of pending-measurement:T, no-probe:T, recovery-path")
            elif m.group(2) != t:
                errs.append(f"{w}: unguarded_reason `{reason}` names a type other than the effect's `{t}`")
            elif m.group(1) == "pending-measurement":
                if status == "no-probe" or (status == "measured" and default_check != "warn"):
                    errs.append(f"{w}: pending-measurement:{t} is not accepted while `{t}` is {status} and precondition_check defaults to `{default_check}`")
            elif status != "no-probe":
                errs.append(f"{w}: no-probe:{t} is accepted only while `{t}` is no-probe (it is {status})")
        if half == "possible":
            ok = any(g.get("identity") == ident and g.get("type") == t and status == "measured" for g in guards)
            if reason is None and not ok:
                errs.append(f"{w}: halfway: possible on type `{t}` by `{ident}` needs a measured guard entry or an unguarded_reason")
            elif reason is not None and ok:
                errs.append(f"{w}: a guard AND an unguarded_reason (exactly one is allowed)")
    return errs


def _placement_errors(block, name, doc, helper_outputs):
    errs = []
    helpers = _helper_steps(doc)
    entries = [e for e in (block.get("requires") or []) if isinstance(e, dict)]
    by_id = {e.get("id"): e for e in entries}
    rules = block.get("inputs") or {}
    one_steps = {}  # entry id -> (job, index, step)
    for jname, i, step in helpers:
        w = step.get("with") or {}
        mode = str(w.get("mode", ""))
        if str(w.get("workflow", "")) != name:
            errs.append(f"job `{jname}`: helper step `workflow: {w.get('workflow')}` must equal this file's stem `{name}`")
        if mode not in MODES:
            errs.append(f"job `{jname}`: helper step has no valid `mode:` (inputs, requires, one)")
        elif mode == "inputs" and not rules:
            errs.append(f"job `{jname}`: a `mode: inputs` step in a contract whose inputs: map is empty")
        elif mode == "one":
            eid = w.get("id")
            if eid not in by_id:
                errs.append(f"job `{jname}`: `mode: one` step names id `{eid}`, which the contract does not have")
            else:
                one_steps.setdefault(eid, (jname, i, step))
        elif mode == "requires":
            ident = w.get("identity")
            sel = [e for e in entries if e.get("identity") == ident and e.get("check") == "runtime"
                   and not e.get("when_state") and e.get("on_missing") != "report"]
            if not sel:
                errs.append(f"job `{jname}`: `mode: requires` step for identity `{ident}` selects zero entries")
    for e in entries:
        if (e.get("when_state") or e.get("on_missing") == "report") and e.get("id") not in one_steps:
            errs.append(f"requires `{e.get('id')}`: a when_state or report entry needs its own `mode: one` step")
    for e in entries:
        v = e.get("verdict_step")
        if e.get("on_missing") != "report" or not v or e.get("id") not in one_steps:
            continue
        jname, i, step = one_steps[e["id"]]
        sid = step.get("id")
        steps = (doc.get("jobs") or {}).get(jname, {}).get("steps") or []
        idx = next((k for k, s in enumerate(steps) if isinstance(s, dict) and s.get("id") == v), None)
        if idx is None or idx <= i:
            errs.append(f"requires `{e['id']}`: verdict step `{v}` must exist in job `{jname}` after the `mode: one` step")
        elif not sid or not re.search(r"steps\." + re.escape(str(sid)) + r"\.outputs\.result(?![A-Za-z0-9_-])", _step_text(steps[idx])):
            errs.append(f"requires `{e['id']}`: verdict step `{v}` must read `steps.{sid}.outputs.result`")
    for jname, job in (doc.get("jobs") or {}).items():
        ids = {s.get("id") for _, _, s in helpers if s.get("id")}
        mine = {s.get("id") for j, _, s in helpers if j == jname and s.get("id")}
        if not mine:
            continue
        for sid, out in re.findall(r"steps\.([A-Za-z0-9_-]+)\.outputs\.([A-Za-z0-9_-]+)", json.dumps(job, default=str)):
            if sid in ids and sid in mine and out not in helper_outputs:
                errs.append(f"job `{jname}`: reads `steps.{sid}.outputs.{out}`, which actions/preconditions does not declare")
    return errs


def workflow_errors(text, name, *, probe_types=PROBE_TYPES, recovery_workflows=RECOVERY_WORKFLOWS,
                    guard_grandfathered=GUARD_GRANDFATHERED, helper_outputs=HELPER_OUTPUTS):
    """Every fail-loud finding for one workflow (block shape, keys, `{x}`, guard and recovery
    rules, placement that needs no login step). A list of strings; empty means clean."""
    block, errs = extract_block(text)
    doc = _doc(text)
    if errs:
        return errs
    if block is None:
        return ["a helper step (actions/preconditions) in a workflow with no contract block"] if _helper_steps(doc) else []
    errs = _block_errors(block, name, doc, probe_types, recovery_workflows, guard_grandfathered)
    if not errs:
        errs = _placement_errors(block, name, doc, helper_outputs)
    return errs


# --- parse --------------------------------------------------------------------------------------
def _map_expr(v):
    m = _INPUT_EXPR.match(str(v).strip()) if isinstance(v, str) else None
    return m.group(1) if m else None


def _nested(doc, load, depth, probe_types):
    """[(entries, complete)] traced through each job-level `uses:` of another shared workflow."""
    out = []
    for job in (doc.get("jobs") or {}).values():
        m = _WF_REF.match(str((job or {}).get("uses") or ""))
        if not m:
            continue
        rel = f".github/workflows/{m.group(1)}"
        text = load(rel) if (load and depth > 0) else None
        sub = parse_contract(text, m.group(1)[:-4], load, probe_types=probe_types, _depth=depth - 1) if text else None
        if sub is None:
            out.append(([], False))
            continue
        w = job.get("with") or {}
        ok, got = sub["complete"], []
        for r in sub["requires"]:
            r = dict(r)
            ident = _map_expr(w.get(r.get("identity")))
            if ident is None:
                ok = False
                continue
            r["identity"] = ident

            def sub_res(mo):
                nonlocal ok
                k = _map_expr(w.get(mo.group(1)))
                if k is None:
                    ok = False
                    return mo.group(0)
                return "{" + k + "}"
            r["resource"] = _BRACE.sub(sub_res, str(r.get("resource", "")))
            if r.get("when"):
                nw = {}
                for k, v in r["when"].items():
                    nk = _map_expr(w.get(k))
                    if nk is None:
                        ok = False
                    else:
                        nw[nk] = v
                r["when"] = nw
            r["via"] = f"workflow:{m.group(1)}"
            got.append(r)
        out.append((got, ok))
    return out


def parse_contract(text, name, load=None, *, waived_sites=None, probe_types=PROBE_TYPES,
                   recovery_workflows=RECOVERY_WORKFLOWS, _depth=TRACE_DEPTH):
    """Section 2's `contract` value for one workflow text: None when there is no block, else
    {requires, inputs, effects, github_token, complete, recovery_path, waived_sites}. Each `requires`
    entry gains `probe_status` (from the type table) and, when traced through a nested `uses:`, `via`."""
    block, errs = extract_block(text)
    if errs:
        raise ContractError(f"{name}: " + "; ".join(errs))
    if block is None:
        return None
    if not isinstance(block.get("requires"), list):
        raise ContractError(f"{name}: the contract block needs `requires:` as a list")
    doc = _doc(text)
    requires = []
    for e in block["requires"]:
        if not isinstance(e, dict):
            raise ContractError(f"{name}: every `requires` item must be a map")
        e = dict(e)
        row = probe_types.get(e.get("type"))
        e["probe_status"] = row["status"] if row else None
        requires.append(e)
    complete = True
    for got, ok in _nested(doc, load, _depth, probe_types):
        complete = complete and ok
        for r in got:
            r = dict(r)
            row = probe_types.get(r.get("type"))
            r["probe_status"] = row["status"] if row else r.get("probe_status")
            requires.append(r)
    effects = list(block.get("effects") or [])
    recovery = name in recovery_workflows
    default_check = ((_input_specs(doc).get("precondition_check") or {}).get("default"))
    out = {
        "default_check": default_check if default_check in ("warn", "strict") else None,
        "requires": requires,
        "inputs": block.get("inputs") or {},
        "effects": effects,
        "github_token": block.get("github_token"),
        "complete": complete,
        "recovery_path": recovery,
        "waived_sites": list((waived_sites or {}).get(name, [])),
    }
    if block.get("github_token_reason"):
        out["github_token_reason"] = block["github_token_reason"]
    return out


# --- contracts_path -----------------------------------------------------------------------------
def contracts_path_check(files):
    """`files` maps a repo-relative path to its text. {"sites": [(path, job)], "errors": [str]}:
    every helper step passing `contracts_path`, and an error for each outside ci.yml's
    `preconditions-selftest` job."""
    sites, errors = [], []
    for path, text in sorted(files.items()):
        for jname, _, step in _helper_steps(_doc(text)):
            if "contracts_path" not in (step.get("with") or {}):
                continue
            sites.append((path, jname))
            if not (path == ".github/workflows/ci.yml" and jname == "preconditions-selftest"):
                errors.append(f"{path}: job `{jname}` passes `contracts_path`; only ci.yml's preconditions-selftest job may")
    return {"sites": sites, "errors": errors}


# --- catalog / contracts.json -------------------------------------------------------------------
def contract_checks(contracts, checker):
    """{"drift_rules", "passed_digest"} for the catalog top level. Raises ContractError when any
    contract is non-null and the checker is absent, returns no digest, or raises."""
    rules = getattr(checker, "DRIFT_RULES", None) if checker is not None else None
    adopted = {n: c for n, c in sorted(contracts.items()) if c is not None}
    if not adopted:
        return {"drift_rules": rules, "passed_digest": None}
    names = ", ".join(adopted)
    if checker is None:
        raise ContractError(f"no contract drift checker, and these workflows carry a contract: {names}")
    try:
        digest = checker.verify(adopted)
    except Exception as e:  # any finding the checker raises stops the generator
        raise ContractError(f"contract drift check failed ({names}): {e}") from e
    if not isinstance(digest, str) or not digest:
        raise ContractError(f"the contract drift checker returned no digest ({names})")
    return {"drift_rules": rules, "passed_digest": digest}


def _runtime_entry(r):
    out = {
        "id": r.get("id"), "kind": r.get("kind"), "identity": r.get("identity"),
        "permission": r.get("permission"), "resource": r.get("resource"), "type": r.get("type"),
        "when_state": bool(r.get("when_state")), "check": r.get("check"), "on_missing": r.get("on_missing"),
        "guards_destructive": bool(r.get("guards_destructive")),
    }
    if r.get("when"):
        out["when"] = r["when"]
    return out


def contracts_json(contracts, *, probe_types=PROBE_TYPES):
    """The run-time subset written to actions/preconditions/contracts.json (build-readiness C7).

    Each workflow lists its OWN entries only: an entry the generator traced from a callee carries `via`
    and is left out (C7.1). `via` is not an allowed entry key, so a hand-written one never reaches here:
    gen_catalog.build_all runs workflow_errors on every adopted workflow before it calls this."""
    def part(group):
        return {n: {"recovery_path": bool(c.get("recovery_path")), "default_check": c.get("default_check"),
                    "inputs": c.get("inputs") or {},
                    "requires": [_runtime_entry(r) for r in c.get("requires") or [] if "via" not in r]}
                for n, c in sorted((contracts.get(group) or {}).items()) if c is not None}
    return {
        "schema": 1,
        "probe_types": {t: {"probe_url": r["probe_url"], "status": r["status"]} for t, r in sorted(probe_types.items())},
        "workflows": part("workflows"),
        "actions": part("actions"),
    }
