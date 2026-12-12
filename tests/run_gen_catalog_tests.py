#!/usr/bin/env python3
"""scripts/gen_catalog.py: the `key_recipients` section (which shared workflows may receive a GitHub
App private key) and the `--check` staleness gate. gen_catalog had no tests before this.

The trace (`trace_app_key_secrets`) is pure: workflow text plus a `load(relpath)` callback. These
cases feed it synthetic text; the last block runs the real generator against a copy of the tree.

Usage:  python3 tests/run_gen_catalog_tests.py     (PyYAML needed)
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import held as held_marker  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCRIPT =ROOT / "scripts" / "gen_catalog.py"

spec = importlib.util.spec_from_file_location("gen_catalog", SCRIPT)
gc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gc)

CASES = 0
FAILURES = []
MINT = "actions/create-github-app-token@" + "a" * 40


HELD = []  # (name, unit) of every held-red case this run; see tests/held.py


def check(name, cond, detail="", held=None):
    global CASES
    CASES += 1
    if held is not None:
        held_marker.record(name, cond, detail, held, FAILURES, HELD)
    elif cond:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name} {detail}"[:500])
        FAILURES.append(name)


def wf(secret, body, env_default="repo-admin"):
    return f"""
name: t
on:
  workflow_call:
    inputs:
      environment: {{type: string, default: '{env_default}'}}
    secrets:
      {secret}: {{required: false}}
      other: {{required: false}}
jobs:
{body}
"""


def direct(secret):
    return f"""  j:
    runs-on: ubuntu-latest
    environment: ${{{{ inputs.environment }}}}
    steps:
      - uses: {MINT}
        with:
          client-id: x
          private-key: ${{{{ secrets.{secret} }}}}
"""


def no_files(_rel):
    return None


def trace(text, files=None):
    files = files or {}
    return gc.trace_app_key_secrets(text, lambda rel: files.get(rel))


def trace_cases():
    print("\ntrace: where does a secret's value go")
    found, unresolved = trace(wf("app_key", direct("app_key")))
    check("direct private-key: listed", list(found) == ["app_key"] and found["app_key"] == "direct", found)
    check("direct: nothing unresolved", unresolved == [], unresolved)

    # key-named but never reaches the mint's private-key input
    body = f"""  j:
    runs-on: ubuntu-latest
    steps:
      - run: echo "$K" >/dev/null
        shell: bash
        env:
          K: ${{{{ secrets.r2_secret_access_key }}}}
      - uses: {MINT}
        with:
          client-id: x
          private-key: ${{{{ secrets.app_key }}}}
"""
    found, _ = trace(wf("r2_secret_access_key", body))
    check("r2_secret_access_key (not an App key) is not listed", "r2_secret_access_key" not in found, found)

    # the action's own mint, reached through a composite action
    action = f"""
name: a
inputs:
  app_key: {{required: false}}
runs:
  using: composite
  steps:
    - uses: {MINT}
      with:
        private-key: ${{{{ inputs.app_key }}}}
"""
    body = """  j:
    runs-on: ubuntu-latest
    steps:
      - uses: Just-Git-Dev/reusable-workflows/actions/thing@v1.0.0
        with:
          app_key: ${{ secrets.app_key }}
"""
    found, _ = trace(wf("app_key", body), {"actions/thing/action.yml": action})
    check("via a composite action: listed", found.get("app_key") == "action:thing", found)

    # a composite action that does NOT mint with that input
    plain = "name: a\ninputs:\n  app_key: {}\nruns:\n  using: composite\n  steps:\n    - run: echo hi\n      shell: bash\n"
    found, _ = trace(wf("app_key", body), {"actions/thing/action.yml": plain})
    check("composite action that never mints: not listed", found == {}, found)

    # nested call to another shared workflow
    callee = wf("app_key", direct("app_key"))
    body = """  j:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/callee.yml@v1.0.0
    secrets:
      app_key: ${{ secrets.app_key }}
"""
    found, _ = trace(wf("app_key", body), {".github/workflows/callee.yml": callee})
    check("passed to a nested call: listed", found.get("app_key") == "workflow:callee.yml", found)

    # nested call whose callee file cannot be loaded is reported, never a pass
    found, unresolved = trace(wf("app_key", body))
    check("unloadable callee: not listed, reported unresolved", found == {} and unresolved, (found, unresolved))

    # depth: A -> B -> C reaches (2 levels); A -> B -> C -> D does not
    def passthrough(nxt):
        return wf("app_key", f"""  j:
    uses: Just-Git-Dev/reusable-workflows/.github/workflows/{nxt}.yml@v1.0.0
    secrets:
      app_key: ${{{{ secrets.app_key }}}}
""")
    files = {
        ".github/workflows/b.yml": passthrough("c"),
        ".github/workflows/c.yml": wf("app_key", direct("app_key")),
    }
    found, _ = trace(passthrough("b"), files)
    check("two nested levels: listed", "app_key" in found, found)
    files = {
        ".github/workflows/b.yml": passthrough("c"),
        ".github/workflows/c.yml": passthrough("d"),
        ".github/workflows/d.yml": wf("app_key", direct("app_key")),
    }
    found, _ = trace(passthrough("b"), files)
    check("three nested levels: beyond depth 2, not listed", found == {}, found)


def env_cases():
    print("\nenvironment rule")
    text = wf("app_key", direct("app_key"), "release")
    check("default read from the environment input", gc.environment_rule(text, no_files)["default"] == "release")
    check("no refusal when nothing compares it", gc.environment_rule(text, no_files)["refuses_other_names"] is False)

    guard = f"""  j:
    runs-on: ubuntu-latest
    environment: ${{{{ inputs.environment }}}}
    steps:
      - name: Refuse
        shell: bash
        env:
          ENVIRONMENT: ${{{{ inputs.environment }}}}
        run: |
          [ "$ENVIRONMENT" = "repo-admin" ] || {{ echo bad; exit 1; }}
      - uses: {MINT}
        with:
          private-key: ${{{{ secrets.app_key }}}}
"""
    rule = gc.environment_rule(wf("app_key", guard), no_files)
    check("inline guard: refuses other names", rule == {"default": "repo-admin", "refuses_other_names": True}, rule)

    script = '[ "${CALLER_ENV:-repo-admin}" = "repo-admin" ] || bad environment x\n'
    body = """  j:
    runs-on: ubuntu-latest
    steps:
      - shell: bash
        env:
          CALLER_ENV: ${{ inputs.environment }}
        run: .repos-src/actions/thing/doctor.sh
"""
    rule = gc.environment_rule(wf("app_key", body), lambda rel: script if rel == "actions/thing/doctor.sh" else None)
    check("guard in a called script: refuses other names", rule["refuses_other_names"] is True, rule)

    rule = gc.environment_rule(wf("app_key", direct("app_key"), ""), no_files)
    check("empty default is kept as empty", rule["default"] == "", rule)


def generator_cases():
    print("\ngenerator: real tree + --check")
    cat = json.loads((ROOT / "catalog.json").read_text())
    kr = cat.get("key_recipients")
    check("catalog.json has key_recipients", isinstance(kr, dict) and len(kr) > 0, list(cat))
    for name in ("ensure-turnstile", "env-up", "repos-environments", "release-plan", "rotate-external-secret"):
        check(f"{name} is a key recipient", name in (kr or {}), sorted(kr or {}))
    check("a non-recipient is absent", "cleanup-gar-images" not in (kr or {}))

    with tempfile.TemporaryDirectory(dir=ROOT / ".scratch" if (ROOT / ".scratch").is_dir() else None) as d:
        tree = Path(d)
        shutil.copytree(ROOT / ".github" / "workflows", tree / ".github" / "workflows")
        shutil.copytree(ROOT / "actions", tree / "actions")
        shutil.copy(ROOT / "catalog.json", tree / "catalog.json")

        def run_check():
            p = subprocess.run([sys.executable, str(SCRIPT), "--check", "--root", str(tree)],
                               capture_output=True, text=True, timeout=120)
            return p.returncode, p.stdout + p.stderr

        rc, out = run_check()
        check("--check passes on the unmodified tree", rc == 0, out)

        # Repoint an existing mint's private-key to ANOTHER secret the workflow already declares: its
        # contract (inputs, secrets, jobs) is unchanged, so only `key_recipients` can make catalog.json stale.
        target = tree / ".github" / "workflows" / "distribute-env-secrets.yml"
        text = target.read_text()
        old, new_ref = "private-key: ${{ secrets.app_key }}", "private-key: ${{ secrets.github-token }}"
        check("fixture: distribute-env-secrets mints with secrets.app_key", text.count(old) == 1, text.count(old))
        target.write_text(text.replace(old, new_ref))
        rc, out = run_check()
        check("--check fails when only the key secret of a workflow changes and catalog.json is not regenerated",
              rc == 1 and "stale" in out, (rc, out))

        p = subprocess.run([sys.executable, str(SCRIPT), "--root", str(tree)], capture_output=True, text=True, timeout=120)
        rc, out = run_check()
        check("regenerating makes --check pass again", p.returncode == 0 and rc == 0, (p.returncode, p.stdout, out))
        fresh = json.loads((tree / "catalog.json").read_text())
        # The record names a secret (a name, not a value). CodeQL treats anything read under a
        # "secrets" key as sensitive, so the failure detail is a fixed text built from nothing read
        # out of the record: it states what was expected and whether the record exists at all.
        recips = fresh["key_recipients"]
        has_record = "distribute-env-secrets" in recips
        repointed = has_record and recips["distribute-env-secrets"].get("secret") == "github-token"
        check("the recipient's secret follows the repointed key", repointed,
              "expected key_recipients['distribute-env-secrets'].secret == 'github-token'"
              + ("" if has_record else " (record missing)"))


def grant_cases():
    print("\ngrants: effective GITHUB_TOKEN permissions per job")
    head = "name: t\non:\n  workflow_call:\n"
    with tempfile.TemporaryDirectory(dir=ROOT / ".scratch" if (ROOT / ".scratch").is_dir() else None) as d:
        def jobs_of(body):
            p = Path(d) / "t.yml"
            p.write_text(head + body)
            return gc.contract(p)["jobs"]

        j = jobs_of("permissions:\n  contents: read\njobs:\n  a:\n    runs-on: x\n    steps: []\n")["a"]
        check("workflow-level block is the effective grant of a job with none",
              j.get("declared_permissions") == {"contents": "read"} and j.get("permissions_source") == "workflow", j)

        j = jobs_of("permissions:\n  contents: read\njobs:\n  a:\n    runs-on: x\n    permissions:\n      id-token: write\n    steps: []\n")["a"]
        check("a job's own block wins over the workflow's",
              j.get("declared_permissions") == {"id-token": "write"} and j.get("permissions_source") == "job", j)

        j = jobs_of("jobs:\n  a:\n    runs-on: x\n    steps: []\n")["a"]
        check("no block anywhere is inherits-caller from the caller",
              j.get("declared_permissions") == "inherits-caller" and j.get("permissions_source") == "caller", j)

        j = jobs_of("permissions: {}\njobs:\n  a:\n    runs-on: x\n    steps: []\n")["a"]
        check("an empty workflow-level block is a grant of nothing, not inherits-caller",
              j.get("declared_permissions") == {} and j.get("permissions_source") == "workflow", j)

        j = jobs_of("permissions: read-all\njobs:\n  a:\n    runs-on: x\n    steps: []\n")["a"]
        check("a scalar workflow-level grant is carried through",
              j.get("declared_permissions") == "read-all" and j.get("permissions_source") == "workflow", j)

    cat = json.loads((ROOT / "catalog.json").read_text())
    jobs = [j for w in cat["workflows"].values() for j in w["jobs"].values()] if isinstance(cat.get("workflows"), dict) \
        else [j for w in cat["workflows"] for j in w["jobs"].values()]
    check("every catalog job has permissions_source", bool(jobs) and all("permissions_source" in j for j in jobs), len(jobs))


def held_self_checks():
    """The shared held marker (tests/held.py) as this harness uses it: its own open unit."""
    print("\nheld marker · self-check")
    units = ("unit-x",)
    fails, helds, lines = [], [], []
    held_marker.record("t", False, "", "unit-x", fails, helds, emit=lines.append, open_units=units)
    held_marker.record("u", True, "", "unit-x", fails, helds, emit=lines.append, open_units=units)
    held_marker.record("v", False, "", "gone", fails, helds, emit=lines.append, open_units=units)
    check("held: red is counted as held; green and an expired unit are failures",
          helds == [("t", "unit-x")] and fails == ["u", "v"], (helds, fails, lines))


# --- R1b: the contract block (everything that needs no login step) ------------------------------
# Pure functions of scripts/contract_block.py, fed synthetic workflow text and the tests' own
# tables (build-readiness C6). Positive cases assert the parsed value too, so none passes on the
# skeleton. The two login-placement rules are R1c and are not here.
import types  # noqa: E402
import hashlib  # noqa: E402

import yaml  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "contract"
cb_spec = importlib.util.spec_from_file_location("contract_block", ROOT / "scripts" / "contract_block.py")
cb = importlib.util.module_from_spec(cb_spec)
cb_spec.loader.exec_module(cb)

GAR = ("cleanup-gar-images", "retire-gar-packages")
OUTS = ("result", "http", "results")


def row(resource, status):
    return {"resource": resource, "probe_url": "https://example.invalid/{resource}", "status": status, "evidence": "test"}


TABLE = {
    "secret": row("projects/*/secrets/*", "measured"),
    "secret2": row("projects/*/secrets/*", "measured"),
    "gar-repository": row("projects/*/locations/*/repositories/*", "measured"),
    "trial-t": row("projects/*/things/*", "trial"),
    "nop-t": row("projects/*/boxes/*", "no-probe"),
}
SECRET_RES = "projects/{gcp_project}/secrets/{bundle_secret}"
GAR_RES = "projects/{gcp_project}/locations/{gcp_region}/repositories/{bundle_secret}"


def g(obj, *keys):
    """Safe lookup: None when the skeleton (or a malformed result) is not a dict/list there."""
    for k in keys:
        try:
            obj = obj[k]
        except (TypeError, KeyError, IndexError):
            return None
    return obj


def entry(**over):
    e = dict(id="bundle-read", kind="gcp-iam", identity="service_account", type="secret",
             permission="secretmanager.versions.access", resource=SECRET_RES, check="runtime", on_missing="fail")
    e.update(over)
    return {k: v for k, v in e.items() if v is not None}


def upd(base, **over):
    d = dict(base, **over)
    return {k: v for k, v in d.items() if v is not None}


def effect(**over):
    e = dict(kind="deletes", type="secret", identity="service_account", target="secret versions",
             halfway="possible")
    e.update(over)
    return {k: v for k, v in e.items() if v is not None}


def block(requires=(), inputs=None, effects=(), github_token="explicit", **extra):
    d = {"requires": list(requires), "inputs": inputs or {}, "effects": list(effects)}
    if github_token:
        d["github_token"] = github_token
    d.update(extra)
    return d


def fence(body, start="# --- contract: read by scripts/gen_catalog.py, checked in CI ---"):
    text = body if isinstance(body, str) else yaml.safe_dump(body, sort_keys=False)
    return start + "\n" + "".join(f"# {ln}\n" if ln else "#\n" for ln in text.splitlines()) + "# --- end contract ---\n"


def wfx(body=None, steps="", default="warn", fence_text=None):
    head = "name: t\n" + (fence_text if fence_text is not None else (fence(body) if body is not None else ""))
    return head + f"""on:
  workflow_call:
    inputs:
      service_account: {{type: string}}
      gcp_project: {{type: string}}
      gcp_region: {{type: string}}
      bundle_secret: {{type: string}}
      dry_run: {{type: boolean, default: true}}
      precondition_check: {{type: string, default: {default}}}
    secrets:
      tok: {{required: false}}
permissions:
  contents: read
jobs:
  j:
    runs-on: ubuntu-latest
    steps:
{steps or "      - run: echo hi" + chr(10) + "        shell: bash" + chr(10)}"""


def hstep(sid, mode, eid=None, workflow="t", identity=None, extra=""):
    s = f"      - id: {sid}\n        uses: ./actions/preconditions\n        with:\n          workflow: {workflow}\n          mode: {mode}\n"
    s += "          inputs: ${{ toJSON(inputs) }}\n"
    if eid:
        s += f"          id: {eid}\n"
    if identity:
        s += f"          identity: {identity}\n"
    return s + extra


def vstep(sid, *reads):
    body = " ".join("${{ " + r + " }}" for r in reads)
    return f"      - id: {sid}\n        shell: bash\n        run: echo \"{body}\"\n"


def wfe(text, name="t", **kw):
    kw.setdefault("probe_types", TABLE)
    kw.setdefault("recovery_workflows", ("rb",))
    kw.setdefault("guard_grandfathered", GAR)
    kw.setdefault("helper_outputs", OUTS)
    return cb.workflow_errors(text, name, **kw)


def parsed(text, name="t", **kw):
    kw.setdefault("probe_types", TABLE)
    return cb.parse_contract(text, name, **kw)


def fails(name, text, needle=None, wname="t", **kw):
    try:
        errs = wfe(text, wname, **kw)
    except Exception as e:  # a crash is a failed check, never a silent pass or an aborted run
        errs = f"{type(e).__name__}: {e}"
    ok = isinstance(errs, list) and bool(errs) and (needle is None or any(needle in str(e) for e in errs))
    check(name, ok, (needle, errs))


def passes(name, text, want, wname="t", **kw):
    """Clean AND the parsed contract satisfies `want` (a predicate over the contract dict)."""
    errs = wfe(text, wname, **kw)
    c = parsed(text, wname, **{k: kw[k] for k in ("probe_types", "recovery_workflows") if k in kw})
    check(name, errs == [] and isinstance(c, dict) and bool(want(c)), (errs, c))


def raises_contract_error(fn):
    try:
        fn()
    except cb.ContractError:
        return True
    return False


def rids(c, key="requires"):
    return [r.get("id") for r in (g(c, key) or [])]


def contract_cases():
    print("\ncontract block: parse")
    passes("block parsed: one requires entry, complete, github_token explicit", wfx(block([entry()])),
           lambda c: rids(c) == ["bundle-read"] and c["complete"] is True and c["github_token"] == "explicit")
    passes("requires: [] is an adopted contract that needs nothing", wfx(block()),
           lambda c: c["requires"] == [] and c["complete"] is True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".scratch" if (ROOT / ".scratch").is_dir() else None) as d:
        p = Path(d) / "plain.yml"
        p.write_text(wfx())
        c = gc.contract(p)
        check("no block: the key `contract` is PRESENT and None", isinstance(c, dict) and "contract" in c and c["contract"] is None, c)
        p.write_text(wfx(block([entry()])))
        c = gc.contract(p)
        check("gen_catalog.contract() carries the parsed block under `contract`",
              isinstance(c, dict) and rids(c.get("contract")) == ["bundle-read"], g(c, "contract"))

    print("\ncontract block: fail loudly on a malformed block")
    fails("unknown top-level key", wfx(block([entry()], bogus_key=1)), "bogus_key")
    fails("unknown key inside an entry", wfx(block([entry(bogus_field=1)])), "bogus_field")
    fails("unknown key inside an effect", wfx(block(effects=[effect(bogus_eff=1, halfway="no")])), "bogus_eff")
    fails("`{x}` that names no input", wfx(block([entry(resource="projects/{gcp_project}/secrets/{nope}")])), "nope")
    fails("identity that is not an input", wfx(block([entry(identity="not_an_input")])), "not_an_input")
    fails("when naming no input", wfx(block([entry(when={"no_such_input": True})])), "no_such_input")
    fails("when whose value is neither a literal nor a list", wfx(block([entry(when={"dry_run": {"a": 1}})])), "dry_run")
    fails("when literal of the wrong JSON type for the input (string `false` for a boolean)",
          wfx(block([entry(when={"dry_run": "false"})])), "dry_run")
    passes("when literal of the right type, and a list, are accepted",
           wfx(block([entry(when={"dry_run": False}), entry(id="two", when={"gcp_region": ["a", "b"]})])),
           lambda c: g(c, "requires", 0, "when") == {"dry_run": False} and g(c, "requires", 1, "when") == {"gcp_region": ["a", "b"]})
    for fld, bad in (("type", ["secret"]), ("id", ["a"]), ("identity", ["service_account"]), ("resource", ["x"]), ("kind", {"a": 1})):
        fails(f"a `{fld}` that is a list or a map (not one value) in a requires item is a finding, not a crash",
              wfx(block([entry(**{fld: bad})])), f"`{fld}` must be a single value")
    fails("an effect `type` that is a list is a finding, not a crash",
          wfx(block(effects=[effect(type=["secret"])])), "`type` must be a single value")
    fails("a top-level `github_token` that is a list is a finding", wfx(block(github_token=["explicit"])), "`github_token` must be a single value")
    fails("check: declared without why_not_runtime", wfx(block([entry(check="declared", type=None)])), "bundle-read")
    passes("check: declared with why_not_runtime is accepted",
           wfx(block([entry(check="declared", type=None, why_not_runtime="no resource-level probe")])),
           lambda c: g(c, "requires", 0, "check") == "declared")
    fails("entry with no on_missing (no reader may default it)", wfx(block([entry(on_missing=None)])), "on_missing")
    fails("entry with no check (no reader may default it)", wfx(block([entry(check=None)])), "check")
    fails("runtime entry with no type", wfx(block([entry(type=None)])), "bundle-read")
    fails("runtime entry on a type absent from PROBE_TYPES", wfx(block([entry(type="no-such-type")])), "no-such-type")
    fails("entry resource path that does not fit its row (project path for a secret type)",
          wfx(block([entry(resource="projects/{gcp_project}")])), "bundle-read")
    passes("entry path fits its row: literal `BUNDLE` and a part `{x}-key` both match a `*`",
           wfx(block([entry(resource="projects/{gcp_project}/secrets/BUNDLE"),
                      entry(id="b", resource="projects/{gcp_project}/secrets/{bundle_secret}-key")])),
           lambda c: rids(c) == ["bundle-read", "b"])
    fails("entry resource with the right segment count but a literal that differs from the row",
          wfx(block([entry(resource="projects/{gcp_project}/keys/X")])), "does not fit")
    fails("entry resource with an empty segment where the row has `*` (middle)",
          wfx(block([entry(resource="projects//secrets/X")])), "does not fit")
    fails("entry resource with an empty segment where the row has `*` (last)",
          wfx(block([entry(resource="projects/{gcp_project}/secrets/")])), "does not fit")
    passes("probe status comes from the type table: one row per status, each shown as its own value",
           wfx(block([entry(), entry(id="b2"),
                      entry(id="b3", type="trial-t", resource="projects/{gcp_project}/things/{bundle_secret}"),
                      entry(id="b4", type="nop-t", resource="projects/{gcp_project}/boxes/{bundle_secret}")])),
           lambda c: [g(c, "requires", i, "probe_status") for i in range(4)] == ["measured", "measured", "trial", "no-probe"])
    fails("on_missing with a value that is not fail, degrade or report", wfx(block([entry(on_missing="explode")])), "must be `fail`")
    fails("github_token missing", wfx(block(github_token=None)), "`github_token` must be")
    fails("github_token with an invalid value", wfx(block(github_token="bogus")), "`github_token` must be")
    fails("github_token: inherits-caller with no reason", wfx(block(github_token="inherits-caller")), "github_token_reason")
    passes("github_token: inherits-caller with a reason is accepted",
           wfx(block(github_token="inherits-caller", github_token_reason="calls a workflow that logs in itself")),
           lambda c: c["github_token"] == "inherits-caller")
    fails("two requires entries with one id", wfx(block([entry(), entry()])), "duplicate id")
    fails("typo'd start line (a `# requires:` outside a well-formed fence)",
          wfx(fence_text=fence(block([entry()]), start="# --- contrct: read by scripts/gen_catalog.py ---")), "requires")
    fails("a stray `# requires:` comment with no fence at all", wfx(fence_text="# requires: []\n"), "requires")
    fails("a stray `# effects:` comment with no fence at all", wfx(fence_text="# effects: []\n"), "effects")
    fails("a fence that is never closed", wfx(fence_text="# --- contract: read by scripts/gen_catalog.py ---\n# requires: []\n"), None)
    check("parse_contract raises ContractError (not a bare exception) for a fence that is never closed",
          raises_contract_error(lambda: cb.parse_contract(
              wfx(fence_text="# --- contract: read by scripts/gen_catalog.py ---\n# requires: []\n"), "t", probe_types=TABLE)))
    check("parse_contract raises ContractError for a `requires` item that is not a map",
          raises_contract_error(lambda: cb.parse_contract(
              wfx(fence_text=fence({"requires": ["oops"], "github_token": "explicit"})), "t", probe_types=TABLE)))
    fails("a second block", wfx(fence_text=fence(block()) + fence(block())), "second")

    print("\ncontract block: helper steps")
    fails("helper step in a workflow with no block", wfx(None, steps=hstep("p", "inputs")), "actions/preconditions")
    ruled = block(inputs={"service_account": {"non_empty": True}})
    passes("a helper step whose workflow: equals the file passes",
           wfx(ruled, steps=hstep("p", "inputs", workflow="t")), lambda c: g(c, "inputs", "service_account") == {"non_empty": True})
    fails("a helper step naming another file", wfx(ruled, steps=hstep("p", "inputs", workflow="other")), "other")
    fails("mode: inputs step in a contract whose inputs: map is empty (M4)", wfx(block(), steps=hstep("p", "inputs")), "inputs")
    fails("mode: one step naming an id the contract does not have (selects zero entries)",
          wfx(block([entry()]), steps=hstep("o", "one", eid="ghost")), "ghost")
    ws = entry(id="locked", when_state="the repository is locked", on_missing="fail")
    fails("when_state entry with no mode: one step of its own", wfx(block([ws])), "locked")
    passes("when_state entry with its mode: one step passes",
           wfx(block([ws]), steps=hstep("o", "one", eid="locked")), lambda c: g(c, "requires", 0, "when_state"))
    fails("mode: requires step for an identity whose runtime entries are all when_state (zero entries)",
          wfx(block([ws]), steps=hstep("o", "one", eid="locked") + hstep("r", "requires", identity="service_account")), "service_account")
    rep = entry(id="probe-a", on_missing="report", verdict_step="perm", type="gar-repository", resource=GAR_RES)
    fails("mode: requires step for an identity whose runtime entries are all `report` entries",
          wfx(block([rep]), steps=hstep("s", "one", eid="probe-a") + vstep("perm", "steps.s.outputs.result")
              + hstep("r", "requires", identity="service_account")), "service_account")
    two = [entry(id="e1", when_state="locked"), entry(id="e2", when_state="unlocked and enforce")]
    passes("cleanup shape: only when_state runtime entries, two mode: one steps, no mode: requires step",
           wfx(block(two), steps=hstep("a", "one", eid="e1") + hstep("b", "one", eid="e2")),
           lambda c: rids(c) == ["e1", "e2"])
    fails("a step reading a helper output the action does not declare",
          wfx(block([entry()]), steps=hstep("a", "requires", identity="service_account") + vstep("use", "steps.a.outputs.bogus_out")), "bogus_out")
    passes("a step reading a declared helper output passes",
           wfx(block([entry()]), steps=hstep("a", "requires", identity="service_account") + vstep("use", "steps.a.outputs.results")),
           lambda c: rids(c) == ["bundle-read"])

    print("\ncontract block: contracts_path")
    one = {".github/workflows/ci.yml": (FIX / "ci-selftest.yml").read_text()}
    r = cb.contracts_path_check(one)
    check("contracts_path in ci.yml's preconditions-selftest job: listed, no error",
          g(r, "sites") == [(".github/workflows/ci.yml", "preconditions-selftest")] and g(r, "errors") == [], r)
    r = cb.contracts_path_check({".github/workflows/ci.yml": (FIX / "ci-other-job.yml").read_text()})
    check("contracts_path in another job of ci.yml: error naming the job",
          bool(g(r, "errors")) and any("build" in e for e in r["errors"]), r)
    r = cb.contracts_path_check({".github/workflows/deploy.yml": (FIX / "ci-selftest.yml").read_text()})
    check("contracts_path in a workflow other than ci.yml: error", bool(g(r, "errors")), r)
    r = cb.contracts_path_check({"actions/thing/action.yml": "name: a\nruns:\n  using: composite\n  steps:\n"
                                 "    - uses: ./actions/preconditions\n      with:\n        contracts_path: x.json\n        mode: inputs\n"})
    check("contracts_path in a composite action.yml: error", bool(g(r, "errors")), r)

    print("\ncontract block: report entries and the verdict step")
    rep = entry(id="probe-a", on_missing="report", verdict_step="perm", type="gar-repository", resource=GAR_RES)
    good = hstep("s", "one", eid="probe-a") + vstep("perm", "steps.s.outputs.result")
    passes("report entry with its own mode: one step and a verdict step reading steps.S.outputs.result",
           wfx(block([rep]), steps=good), lambda c: g(c, "requires", 0, "verdict_step") == "perm" and g(c, "requires", 0, "on_missing") == "report")
    fails("report entry with no verdict_step", wfx(block([upd(rep, verdict_step=None)]), steps=hstep("s", "one", eid="probe-a")), "probe-a")
    fails("report entry on a trial type",
          wfx(block([upd(rep, type="trial-t", resource="projects/{gcp_project}/things/{bundle_secret}")]), steps=good), "probe-a")
    fails("report entry with no mode: one step of its own (no when_state)", wfx(block([rep]), steps=vstep("perm", "steps.s.outputs.result")), "probe-a")
    fails("report entry with a when_state and no mode: one step of its own",
          wfx(block([upd(rep, when_state="locked")]), steps=vstep("perm", "steps.s.outputs.result")), "probe-a")
    fails("verdict step that never reads the result", wfx(block([rep]), steps=hstep("s", "one", eid="probe-a") + vstep("perm", "inputs.dry_run")), "perm")
    fails("verdict step that reads only outputs.results (M3)",
          wfx(block([rep]), steps=hstep("s", "one", eid="probe-a") + vstep("perm", "steps.s.outputs.results")), "perm")
    fails("verdict step that reads the result of another step (M3)",
          wfx(block([rep]), steps=hstep("s", "one", eid="probe-a") + hstep("x", "one", eid="probe-a")
              + vstep("perm", "steps.x.outputs.result")), "perm")
    fails("verdict step that comes before its mode: one step",
          wfx(block([rep]), steps=vstep("perm", "steps.s.outputs.result") + hstep("s", "one", eid="probe-a")), "perm")
    rep2 = upd(rep, id="probe-b")
    both = hstep("s", "one", eid="probe-a") + hstep("t", "one", eid="probe-b")
    fails("verdict step serving two entries that references only one of them",
          wfx(block([rep, rep2]), steps=both + vstep("perm", "steps.s.outputs.result")), "perm")
    passes("verdict step serving two entries that references both",
           wfx(block([rep, rep2]), steps=both + vstep("perm", "steps.s.outputs.result", "steps.t.outputs.result")),
           lambda c: rids(c) == ["probe-a", "probe-b"])

    print("\ncontract block: effects, guards, recovery")
    gd = entry(id="guard", guards_destructive=True)
    fails("halfway: possible with no guard and no reason", wfx(block(effects=[effect()])), "secret")
    fails("destructive effect with no type", wfx(block(effects=[effect(type=None)])), "type")
    fails("destructive effect with no identity", wfx(block(effects=[effect(identity=None)])), "identity")
    fails("destructive effect with no halfway", wfx(block(effects=[effect(halfway=None)])), "halfway")
    fails("destructive effect whose type is no PROBE_TYPES row", wfx(block(effects=[effect(type="no-such-type")])), "no-such-type")
    fails("destructive effect whose identity is neither an input nor a secret", wfx(block(effects=[effect(identity="ghost")])), "ghost")
    passes("halfway: no needs no guard and no reason", wfx(block(effects=[effect(halfway="no")])),
           lambda c: g(c, "effects", 0, "halfway") == "no")
    fails("free-text unguarded_reason on a GCP effect", wfx(block(effects=[effect(unguarded_reason="we accept the risk")])), "unguarded_reason")
    fails("free-text unguarded_reason on a token effect",
          wfx(block(effects=[effect(type="nop-t", identity="tok", unguarded_reason="we accept the risk")])), "unguarded_reason")
    fails("pending-measurement:X where X is not the effect's type",
          wfx(block(effects=[effect(unguarded_reason="pending-measurement:secret2")])), "pending-measurement")
    pend = lambda t: block(effects=[effect(type=t, unguarded_reason=f"pending-measurement:{t}")])
    passes("pending-measurement:T accepted while T is trial",
           wfx(pend("trial-t")), lambda c: g(c, "effects", 0, "unguarded_reason") == "pending-measurement:trial-t")
    passes("pending-measurement:T accepted while T is measured and the default is warn",
           wfx(pend("secret"), default="warn"), lambda c: g(c, "effects", 0, "unguarded_reason") == "pending-measurement:secret")
    fails("pending-measurement:T REJECTED when T is measured and the default is strict",
          wfx(pend("secret"), default="strict"), "pending-measurement")
    results = {n: wfe(wfx(pend("secret"), default=d), n) for n, d in (("wf-warn", "warn"), ("wf-strict", "strict"))}
    check("two workflows on one measured type in one run: the warn one passes, the strict one fails, exactly 1 failure",
          all(isinstance(v, list) for v in results.values()) and results["wf-warn"] == [] and results["wf-strict"] != []
          and sum(1 for v in results.values() if v) == 1
          and g(parsed(wfx(pend("secret"), default="warn"), "wf-warn"), "effects", 0, "type") == "secret", results)
    nop = block(effects=[effect(type="nop-t", unguarded_reason="no-probe:nop-t")])
    passes("no-probe:T accepted for a no-probe row", wfx(nop), lambda c: g(c, "effects", 0, "unguarded_reason") == "no-probe:nop-t")
    tbl = dict(TABLE, **{"nop-t": row("projects/*/boxes/*", "trial")})
    fails("no-probe:T rejected once the row is trial", wfx(nop), "no-probe", probe_types=tbl)
    fails("no-probe:T rejected on a measured row", wfx(block(effects=[effect(unguarded_reason="no-probe:secret")])), "no-probe")
    passes("a guard on a measured type in a strict workflow satisfies the guard rule",
           wfx(block([gd], effects=[effect()]), default="strict"),
           lambda c: g(c, "requires", 0, "guards_destructive") is True)
    fails("a guards_destructive entry in a warn-default workflow", wfx(block([gd], effects=[effect()]), default="warn"), "guard")
    for gar in GAR:
        passes(f"the grandfathered workflow {gar} keeps its guard under a warn default",
               wfx(block([gd], effects=[effect()]), default="warn"), lambda c: g(c, "requires", 0, "guards_destructive") is True, gar)
    t_trial = entry(id="guard", guards_destructive=True, type="trial-t", resource="projects/{gcp_project}/things/{bundle_secret}")
    fails("a guard on a trial type", wfx(block([t_trial], effects=[effect(type="trial-t")]), default="strict"), "guard")
    t_nop = entry(id="guard", guards_destructive=True, type="nop-t", resource="projects/{gcp_project}/boxes/{bundle_secret}")
    fails("a guard on a no-probe type", wfx(block([t_nop], effects=[effect(type="nop-t")]), default="strict"), "guard")
    fails("a guard whose identity differs from the effect's does not satisfy the rule",
          wfx(block([entry(id="guard", guards_destructive=True, identity="gcp_project")], effects=[effect()]), default="strict"), "secret")
    rec = block(effects=[effect(unguarded_reason="recovery-path")])
    fails("recovery-path outside RECOVERY_WORKFLOWS", wfx(rec), "recovery-path", "not-listed")
    passes("recovery-path inside RECOVERY_WORKFLOWS, and the catalog shows recovery_path",
           wfx(rec), lambda c: c.get("recovery_path") is True, "rb", recovery_workflows=("rb",))
    # the fixture trips only the recovery rule: a measured guard under strict, and no `possible` effect to pair it with
    errs = wfe(wfx(block([gd], effects=[effect(halfway="no")]), default="strict"), "rb")
    check("a guard inside a recovery workflow fails with the recovery rule's own message, and no other",
          len(errs) == 1 and "is not allowed in a recovery workflow" in errs[0], errs)
    passes("a recovery workflow listed only in the table shows recovery_path (no recovery-path effect needed)",
           wfx(block()), lambda c: c.get("recovery_path") is True, "rb", recovery_workflows=("rb",))
    passes("a workflow outside the passed table shows recovery_path false, even with a recovery-path-looking name",
           wfx(block()), lambda c: c.get("recovery_path") is False, "rb", recovery_workflows=("other",))
    check("RECOVERY_WORKFLOWS ships as rollback-service alone, and parse_contract defaults to it",
          cb.RECOVERY_WORKFLOWS == ("rollback-service",)
          and g(cb.parse_contract(wfx(block()), "rollback-service", probe_types=TABLE), "recovery_path") is True
          and g(cb.parse_contract(wfx(block()), "t", probe_types=TABLE), "recovery_path") is False)
    fails("a guard AND an unguarded_reason on one effect (exactly one is allowed)",
          wfx(block([gd], effects=[effect(unguarded_reason="pending-measurement:secret")]), default="warn"),
          "exactly one", GAR[0])
    passes("the same effect with only the reason (no guard) is accepted",
           wfx(block(effects=[effect(unguarded_reason="pending-measurement:secret")]), default="warn"),
           lambda c: g(c, "effects", 0, "unguarded_reason") == "pending-measurement:secret")

    print("\ncontract block: nested trace, digest, contracts.json")
    callee = (FIX / "nested-callee.yml").read_text()
    caller = (FIX / "nested-caller.yml").read_text().replace("CALLEE", "nested-callee")
    files = {".github/workflows/nested-callee.yml": callee}
    c = cb.parse_contract(caller, "nested-caller", lambda rel: files.get(rel), probe_types=TABLE)
    check("nested: the callee's entry is listed with via and the identity mapped back through with:",
          rids(c) == ["bundle-read"] and g(c, "requires", 0, "via") == "workflow:nested-callee.yml"
          and g(c, "requires", 0, "identity") == "sa" and g(c, "complete") is True, c)
    files = {".github/workflows/nested-callee.yml": (FIX / "nested-callee-plain.yml").read_text()}
    c = cb.parse_contract(caller, "nested-caller", lambda rel: files.get(rel), probe_types=TABLE)
    check("nested callee not adopted: complete is false", isinstance(c, dict) and c.get("complete") is False, c)
    files = {".github/workflows/nested-callee.yml": callee}
    c = cb.parse_contract(caller.replace("service_account: ${{ inputs.sa }}", "service_account: literal"),
                          "nested-caller", lambda rel: files.get(rel), probe_types=TABLE)
    check("nested: an entry whose identity the caller does not map through with: is dropped and complete is false",
          isinstance(c, dict) and c.get("complete") is False and rids(c) == [], c)
    c = cb.parse_contract(caller.replace("gcp_project: ${{ inputs.project }}", "gcp_project: literal"),
                          "nested-caller", lambda rel: files.get(rel), probe_types=TABLE)
    check("nested: a resource `{x}` the caller does not map through with: gives complete false",
          isinstance(c, dict) and c.get("complete") is False, c)
    files = {}
    c = cb.parse_contract(caller, "nested-caller", lambda rel: files.get(rel), probe_types=TABLE)
    check("nested callee that cannot be loaded: complete is false, never a pass",
          isinstance(c, dict) and c.get("complete") is False, c)
    # the mapping of a traced entry onto the caller's own inputs: identity, `{x}` in the resource, `when` keys
    def nwf(body, uses=None, pairs=(), ins=("service_account", "gcp_project", "bundle_secret", "dry_run")):
        jobs = "  j:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n        shell: bash\n"
        if uses:
            jobs = f"  j:\n    uses: ./.github/workflows/{uses}.yml\n    with:\n" + "".join(f"      {k}: ${{{{ inputs.{v} }}}}\n" for k, v in pairs)
        decl = "".join(f"      {i}: {{type: {'boolean' if i == 'dry_run' else 'string'}}}\n" for i in ins)
        return "name: t\n" + (fence(body) if body is not None else "") + f"on:\n  workflow_call:\n    inputs:\n{decl}permissions:\n  contents: read\njobs:\n{jobs}"

    full = (("service_account", "sa"), ("gcp_project", "project"), ("bundle_secret", "sec"), ("dry_run", "dry"))
    inner = nwf(block([entry(id="r", resource=SECRET_RES, when={"dry_run": False})]))
    outer = lambda pairs: nwf(block(), "inner", pairs, ins=("sa", "project", "sec", "dry"))
    load = lambda rel: {".github/workflows/inner.yml": inner}.get(rel)
    c = cb.parse_contract(outer(full), "outer", load, probe_types=TABLE)
    check("nested: a resource `{x}` is renamed to the caller's input, and the `when` key too",
          g(c, "requires", 0, "resource") == "projects/{project}/secrets/{sec}" and g(c, "requires", 0, "when") == {"dry": False}
          and g(c, "complete") is True, c)
    c = cb.parse_contract(outer(tuple(p for p in full if p[0] != "dry_run")), "outer", load, probe_types=TABLE)
    check("nested: a `when` key the caller does not map through with: gives complete false",
          isinstance(c, dict) and c.get("complete") is False, c)
    mid = nwf(block(), "leaf", (), ins=())
    chain = {".github/workflows/mid.yml": mid, ".github/workflows/leaf.yml": nwf(None)}
    c = cb.parse_contract(nwf(block(), "mid", (), ins=()), "top", lambda rel: chain.get(rel), probe_types=TABLE)
    check("nested: A -> B -> C with C not adopted gives A complete false (the callee's own complete is passed up)",
          isinstance(c, dict) and c.get("complete") is False, c)
    chain[".github/workflows/leaf.yml"] = nwf(block())
    c = cb.parse_contract(nwf(block(), "mid", (), ins=()), "top", lambda rel: chain.get(rel), probe_types=TABLE)
    check("nested: the same chain with every workflow adopted is complete", isinstance(c, dict) and c.get("complete") is True, c)
    selfcall = nwf(block([entry(id="r")]), "selfcall", (("service_account", "service_account"), ("gcp_project", "gcp_project"),
                                                         ("bundle_secret", "bundle_secret")))
    try:
        c = cb.parse_contract(selfcall, "selfcall", lambda rel: selfcall if rel.endswith("selfcall.yml") else None, probe_types=TABLE)
    except RecursionError as e:
        c = f"RecursionError: {e}"
    check("nested: a workflow that calls itself stops at TRACE_DEPTH hops (its own entry plus 2 traced), complete false",
          isinstance(c, dict) and len(c["requires"]) == 3 and c.get("complete") is False, c)
    passes("github_token_reason is copied into the contract",
           wfx(block(github_token="inherits-caller", github_token_reason="needs the caller's token")),
           lambda c: c.get("github_token_reason") == "needs the caller's token")
    c = parsed(wfx(block()), waived_sites={"t": ["curl https://example.invalid/x"]})
    check("waived_sites are listed per workflow", g(c, "waived_sites") == ["curl https://example.invalid/x"], c)

    def checker(rules=3, digest=True):
        def verify(contracts):
            return hashlib.sha256(json.dumps(contracts, sort_keys=True).encode()).hexdigest() if digest else None
        return types.SimpleNamespace(DRIFT_RULES=rules, verify=verify, waived_sites=lambda: {})

    adopted = {"t": {"requires": [], "inputs": {}, "effects": [], "github_token": "explicit", "complete": True}}
    check("no workflow adopted, with a checker: drift_rules set, digest null, not an error",
          cb.contract_checks({"t": None}, checker()) == {"drift_rules": 3, "passed_digest": None})
    check("no workflow adopted, no checker: both null, not an error",
          cb.contract_checks({"t": None}, None) == {"drift_rules": None, "passed_digest": None})
    check("a non-null contract and no checker is an error", raises_contract_error(lambda: cb.contract_checks(adopted, None)))
    check("a non-null contract and a checker that returns no digest is an error",
          raises_contract_error(lambda: cb.contract_checks(adopted, checker(digest=False))))

    def finding(_c):
        raise RuntimeError("UNDECLARED a finding")
    check("a non-null contract and a checker that raises a finding is an error",
          raises_contract_error(lambda: cb.contract_checks(adopted, types.SimpleNamespace(DRIFT_RULES=3, verify=finding, waived_sites=dict))))
    a = cb.contract_checks(adopted, checker())
    changed = {"t": dict(adopted["t"], requires=[entry()])}
    b = cb.contract_checks(changed, checker())
    check("with a passing checker passed_digest is present, and changes when a contract changes",
          isinstance(g(a, "passed_digest"), str) and len(a["passed_digest"]) == 64 and g(a, "drift_rules") == 3
          and isinstance(g(b, "passed_digest"), str) and a["passed_digest"] != b["passed_digest"], (a, b))

    c = {"workflows": {"t": {"recovery_path": False, "inputs": {"service_account": {"non_empty": True}},
                             "requires": [dict(entry(when={"dry_run": False}), when_state="words", guards_destructive=False),
                                          dict(entry(id="b"), when_state=None)]}},
         "actions": {}}
    out = cb.contracts_json(c, probe_types=TABLE)
    r0, r1 = g(out, "workflows", "t", "requires", 0), g(out, "workflows", "t", "requires", 1)
    check("contracts.json: schema 1, probe_types hold only probe_url and status",
          g(out, "schema") == 1 and g(out, "probe_types", "secret") == {"probe_url": TABLE["secret"]["probe_url"], "status": "measured"}, out)
    out2 = cb.contracts_json({"workflows": {"t": {"recovery_path": True, "inputs": {},
                                                  "requires": [dict(entry(), guards_destructive=True)]}}, "actions": {}}, probe_types=TABLE)
    check("contracts.json: recovery_path and guards_destructive are written True when the contract says so",
          g(out2, "workflows", "t", "recovery_path") is True and g(out2, "workflows", "t", "requires", 0, "guards_destructive") is True, out2)
    check("contracts.json: when_state is a boolean, an entry with no when has no when key, no note keys",
          isinstance(r0, dict) and r0.get("when_state") is True and r0.get("when") == {"dry_run": False}
          and isinstance(r1, dict) and r1.get("when_state") is False and "when" not in r1
          and "why_not_runtime" not in r0 and "verdict_step" not in r0, (r0, r1))

    # PR-5, C7.1 and C7.2 (Phase B amendments 6 and 8): contracts.json lists a workflow's OWN entries only,
    # and carries each workflow's default_check.
    own_entry = ("# requires:\n#   - id: own-read\n#     kind: gcp-iam\n#     identity: sa\n#     type: secret\n"
                 "#     permission: secretmanager.versions.list\n#     resource: projects/{project}/secrets/OWN\n"
                 "#     check: runtime\n#     on_missing: fail\n")
    caller_own = caller.replace("# requires: []\n", own_entry)
    callee_files = {".github/workflows/nested-callee.yml": callee}
    load_callee = lambda rel: callee_files.get(rel)

    def nested_out(caller_text):
        pc = cb.parse_contract(caller_text, "nested-caller", load_callee, probe_types=TABLE)
        pe = cb.parse_contract(callee, "nested-callee", load_callee, probe_types=TABLE)
        out = cb.contracts_json({"workflows": {"nested-caller": pc, "nested-callee": pe}, "actions": {}}, probe_types=TABLE)
        return pc, pe, out

    def all_ids_unique(out):
        return all(len(rids(w)) == len(set(rids(w))) for w in out["workflows"].values())

    pc, _pe, out = nested_out(caller_own)
    check("contracts.json: a caller's list holds only its own entries; the callee's entry stays in the catalog with via",
          rids(pc) == ["own-read", "bundle-read"] and g(pc, "requires", 1, "via") == "workflow:nested-callee.yml"
          and rids(g(out, "workflows", "nested-caller")) == ["own-read"]
          and not any("via" in r for w in out["workflows"].values() for r in w["requires"]), (rids(pc), out))
    pc, _pe, out = nested_out(caller)
    check("contracts.json: a caller with no own entries has requires [] while its catalog list holds the callee's entry",
          rids(pc) == ["bundle-read"] and g(out, "workflows", "nested-caller", "requires") == [], (rids(pc), out))
    two_jobs = caller_own + "  call2:\n    uses: ./.github/workflows/nested-callee.yml\n    with:\n      service_account: ${{ inputs.sa }}\n      gcp_project: ${{ inputs.project }}\n"
    pc, _pe, out = nested_out(two_jobs)
    check("contracts.json: one callee called from two jobs adds no entry and no duplicate id to the caller",
          rids(pc).count("bundle-read") == 2 and rids(g(out, "workflows", "nested-caller")) == ["own-read"] and all_ids_unique(out),
          (rids(pc), out))
    _pc, _pe, out = nested_out(caller)
    check("contracts.json: the callee's own entry is listed under the callee, with the callee's input names (pin)",
          g(out, "workflows", "nested-callee", "requires", 0, "identity") == "service_account"
          and g(out, "workflows", "nested-callee", "requires", 0, "resource") == "projects/{gcp_project}/secrets/BUNDLE", out)
    via_text = caller_own.replace("#     on_missing: fail\n", "#     on_missing: fail\n#     via: workflow:other.yml\n", 1)
    try:
        via_errs = wfe(via_text, "nested-caller")
    except Exception as e:
        via_errs = [f"{type(e).__name__}: {e}"]
    check("contract block: a hand-written via on a requires entry is an unknown key (pin)",
          any("via" in str(e) for e in via_errs), via_errs)
    c_strict = parsed(wfx(block(), default="strict"))
    c_warn = parsed(wfx(block(), default="warn"))
    c_none = cb.parse_contract(caller, "nested-caller", load_callee, probe_types=TABLE)
    out = cb.contracts_json({"workflows": {"s": c_strict, "w": c_warn, "n": c_none}, "actions": {}}, probe_types=TABLE)
    check("contracts.json: each workflow carries default_check, read from the precondition_check input's default",
          [g(c_strict, "default_check"), g(c_warn, "default_check"), g(c_none, "default_check")] == ["strict", "warn", None]
          and "default_check" in c_none
          and [g(out, "workflows", k, "default_check") for k in ("s", "w", "n")] == ["strict", "warn", None]
          and all("default_check" in out["workflows"][k] for k in ("s", "w", "n")),
          (c_strict, out))


def contracts_file_cases():
    print("\ncontract block: contracts.json is generated and checked")
    with tempfile.TemporaryDirectory(dir=ROOT / ".scratch" if (ROOT / ".scratch").is_dir() else None) as d:
        tree = Path(d)
        shutil.copytree(ROOT / ".github" / "workflows", tree / ".github" / "workflows")
        shutil.copytree(ROOT / "actions", tree / "actions")
        shutil.copy(ROOT / "catalog.json", tree / "catalog.json")
        cj = tree / "actions" / "preconditions" / "contracts.json"
        p = subprocess.run([sys.executable, str(SCRIPT), "--root", str(tree)], capture_output=True, text=True, timeout=120)
        cat = json.loads((tree / "catalog.json").read_text())
        check("the generator writes actions/preconditions/contracts.json", p.returncode == 0 and cj.is_file(), (p.returncode, p.stderr[-200:]))
        check("catalog.json gains top-level probe_types and contract_checks",
              "probe_types" in cat and "contract_checks" in cat, sorted(cat))
        cj.parent.mkdir(parents=True, exist_ok=True)
        cj.write_text('{"schema": 1, "stale": true}\n')
        q = subprocess.run([sys.executable, str(SCRIPT), "--check", "--root", str(tree)], capture_output=True, text=True, timeout=120)
        check("a stale contracts.json fails --check and says which file",
              q.returncode == 1 and "contracts.json" in q.stdout + q.stderr, (q.returncode, (q.stdout + q.stderr)[-300:]))

        cj.unlink()
        q = subprocess.run([sys.executable, str(SCRIPT), "--check", "--root", str(tree)], capture_output=True, text=True, timeout=120)
        check("a MISSING contracts.json fails --check and says which file",
              q.returncode == 1 and "contracts.json" in q.stdout + q.stderr, (q.returncode, (q.stdout + q.stderr)[-300:]))

        # The generator's gates: each scenario runs the real script on its own copy of a generated tree
        # and must stop with rc 1, say why, and leave both generated files byte-identical.
        shutil.copytree(ROOT / "scripts", tree / "scripts")
        subprocess.run([sys.executable, str(SCRIPT), "--root", str(tree)], capture_output=True, text=True, timeout=120)
        ok_fence = "# --- contract: read by scripts/gen_catalog.py, checked in CI ---\n# requires: []\n# github_token: explicit\n# --- end contract ---\n"

        def gate(name, mutate, needles, forbid=("Traceback",), script_in_tree=False):
            with tempfile.TemporaryDirectory(dir=ROOT / ".scratch" if (ROOT / ".scratch").is_dir() else None) as d2:
                t = Path(d2) / "t"
                shutil.copytree(tree, t)
                mutate(t)
                files = [t / "catalog.json", t / "actions" / "preconditions" / "contracts.json"]
                before = [f.read_bytes() for f in files]
                script = t / "scripts" / "gen_catalog.py" if script_in_tree else SCRIPT
                r = subprocess.run([sys.executable, str(script), "--root", str(t)], capture_output=True, text=True, timeout=120)
                out = r.stdout + r.stderr
                check(f"generator gate: {name}: rc 1, {', '.join(needles)} named, both files unchanged, nothing in the forbidden list",
                      r.returncode == 1 and all(n in out for n in needles) and not any(x in out for x in forbid)
                      and before == [f.read_bytes() for f in files], (r.returncode, out[-400:]))

        def prepend(rel, text):
            def m(t):
                f = t / rel
                f.write_text(text + f.read_text())
            return m

        wfdir = ".github/workflows/"
        gate("a workflow_errors finding (invalid github_token)",
             prepend(wfdir + "rollback-service.yml", ok_fence.replace("github_token: explicit", "github_token: bogus")),
             ["::error::", "rollback-service", "`github_token` must be"])

        def bad_path(t):
            (t / wfdir / "zz-contract-path.yml").write_text((FIX / "ci-selftest.yml").read_text())
        gate("a contracts_path_check finding (contracts_path outside ci.yml)", bad_path,
             ["::error::", "zz-contract-path.yml", "contracts_path"])
        gate("an adopted contract and no checker", prepend(wfdir + "rollback-service.yml", ok_fence),
             ["::error::", "no contract drift checker", "rollback-service"])
        first_action = sorted((tree / "actions").glob("*/action.yml"))[0].relative_to(tree).as_posix()
        gate("a contract block in a composite action", prepend(first_action, ok_fence),
             ["::error::", first_action, "composite action"])
        gate("an unclosed fence is an ::error:: line, not a traceback",
             prepend(wfdir + "rollback-service.yml", ok_fence.split("# --- end")[0]),
             ["::error::", "rollback-service", "never closed"])
        gate("a `requires` item that is not a map is an ::error:: line, not a traceback",
             prepend(wfdir + "rollback-service.yml", "# --- contract: x ---\n# requires: [oops]\n# github_token: explicit\n# --- end contract ---\n"),
             ["::error::", "rollback-service", "must be a map"])

        rs = wfdir + "rollback-service.yml"
        fence_in_fence = "# --- contract: x ---\n" + ok_fence
        gate("a contract fence that opens inside another is an ::error:: line, not a traceback",
             prepend(rs, fence_in_fence), ["::error::", "rollback-service", "opens inside another"])
        gate("a non-comment line inside the fence is an ::error:: line, not a traceback",
             prepend(rs, ok_fence.replace("# requires: []\n", "# requires: []\nstray: 1\n")),
             ["::error::", "rollback-service", "non-comment line"])
        gate("a block that is not valid YAML is an ::error:: line, not a traceback",
             prepend(rs, ok_fence.replace("# requires: []", "# requires: [")),
             ["::error::", "rollback-service", "not valid YAML"])
        gate("a block that is not a mapping is an ::error:: line, not a traceback",
             prepend(rs, "# --- contract: x ---\n# - just\n# - a list\n# --- end contract ---\n"),
             ["::error::", "rollback-service", "not a mapping"])
        gate("a wrong-typed value in a requires item (a list for `type`) is an ::error:: line, not a traceback",
             prepend(rs, "# --- contract: x ---\n# requires:\n#   - id: a\n#     type: [secret]\n# github_token: explicit\n# --- end contract ---\n"),
             ["::error::", "rollback-service", "`type` must be a single value"])
        gate("a wrong-typed value in an effect (a list for `type`) is an ::error:: line, not a traceback",
             prepend(rs, "# --- contract: x ---\n# requires: []\n# effects:\n#   - kind: deletes\n#     type: [secret]\n# github_token: explicit\n# --- end contract ---\n"),
             ["::error::", "rollback-service", "`type` must be a single value"])

        def broken_checker(t):
            (t / "scripts" / "check_contract_drift.py").write_text("import command_calls_missing_module_xyz\n")
        gate("a checker that exists but fails to import on ANOTHER module is an ::error:: line naming it, not read as no checker",
             broken_checker, ["::error::", "command_calls_missing_module_xyz"], forbid=("no contract drift checker", "Traceback"),
             script_in_tree=True)


def main():
    grant_cases()
    contract_cases()
    contracts_file_cases()
    trace_cases()
    env_cases()
    generator_cases()
    held_self_checks()
    print(f"\n{CASES} cases, {len(FAILURES)} failed{held_marker.summary_suffix(HELD)}")
    for line in held_marker.held_lines(HELD):
        print(line)
    for f in FAILURES:
        print(f"  FAILED: {f}")
    return 1 if FAILURES or CASES == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
