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
    check("the catalog's top level is exactly what a caller reads",
          sorted(cat) == ["$comment", "actions", "key_recipients", "workflows"], sorted(cat))
    check("no workflow entry carries a `contract` key",
          not [n for n, w in cat["workflows"].items() if "contract" in w])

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
        check("fixture: distribute-env-secrets mints with secrets.app_key", text.count(old) == 2, text.count(old))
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


def main():
    grant_cases()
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
