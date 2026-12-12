#!/usr/bin/env python3
"""ensure-turnstile: step bodies (actions/ensure-turnstile/*.sh) against stub curl and gh.

Spec: docs/ensure-turnstile.md "Test cases" 1-13. Stub `curl` answers Cloudflare from a per-test
table and logs method + URL (never the body); stub `gh` logs argv and stdin length and answers
environment, list and get calls from the same table. The steps run as the workflow runs them:
preflight.sh (T2, T3: refuses before any Cloudflare call), then ensure.sh.

One deliberate exemption in case 10: a `::add-mask::<value>` line is how the runner is TOLD to mask
a value, so it carries the value on stdout by construction; those lines are dropped before the
"secret never in stdout" check.

Usage:  python3 tests/run_ensure_turnstile_tests.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACT = ROOT / "actions" / "ensure-turnstile"
WORKFLOW = ROOT / ".github" / "workflows" / "ensure-turnstile.yml"
MARKER = "SECRETMARKER-7f3a91c2d4"
ORG, SREPO, KREPO = "acme-org", "backend", "frontend"
SNAME, KVAR = "TURNSTILE_SECRET", "TURNSTILE_SITE_KEY"
WIDGET = "app-login-stage"
CF = "https://api.cloudflare.com/client/v4/accounts/acct123/challenges/widgets"
CASES = 0
FAILURES = []

STUB_CURL = r'''#!/usr/bin/env python3
import json, os, re, sys
a = sys.argv[1:]
sys.stdin.read()  # the bearer config; never logged
method, out, url = "GET", None, a[-1]
for i, x in enumerate(a):
    if x == "--request": method = a[i + 1]
    if x == "--output": out = a[i + 1]
scn = json.load(open(os.environ["STUB_SCN"]))
open(os.environ["STUB_LOG"], "a").write("curl %s %s\n" % (method, url))
ov = scn.get("cf_override")
if ov:
    body, code = ov["body"], ov.get("status", 200)
elif method == "GET":
    m = re.search(r"page=(\d+)", url)
    body = {"success": True, "result": scn.get("pages", {}).get(m.group(1) if m else "1", [])}
    code = 200
elif url.endswith("/rotate_secret"):
    body, code = {"success": True, "result": {"secret": scn["marker"]}}, 200
else:
    body, code = {"success": True, "result": {"sitekey": "NEWKEY", "secret": scn["marker"]}}, 200
open(out, "w").write(json.dumps(body))
sys.stdout.write(str(code))
'''

STUB_GH = r'''#!/usr/bin/env python3
import json, os, re, sys
a = sys.argv[1:]
scn = json.load(open(os.environ["STUB_SCN"]))
log = open(os.environ["STUB_LOG"], "a")
stdin = "" if sys.stdin.isatty() else sys.stdin.read()
log.write("gh %s | stdin_len=%d\n" % (" ".join(a), len(stdin)))
if a[:2] in (["secret", "set"], ["variable", "set"]):
    open(os.path.join(os.environ["STUB_DIR"], "stdin-" + a[2]), "w").write(stdin)
    sys.exit(0)
if a[:2] == ["variable", "get"]:
    name, env, repo = a[2], a[a.index("--env") + 1], a[a.index("--repo") + 1].split("/")[1]
    v = scn.get("env_vars", {}).get(repo, {}).get(env, {}).get(name)
    if v is None:
        sys.stderr.write("HTTP 404: Not Found\n"); sys.exit(1)
    print(v); sys.exit(0)
if a[0] == "api":
    path = [x for x in a[1:] if x.startswith("repos/")][0]
    if "-X" in a or "--method" in a:
        sys.exit(0)
    m = re.fullmatch(r"repos/[^/]+/([^/]+)/environments/([^/]+)", path)
    if m:
        if scn.get("envs", {}).get(m.group(1), {}).get(m.group(2), True):
            print("{}"); sys.exit(0)
        sys.stderr.write("gh: Not Found (HTTP 404)\n"); sys.exit(1)
    m = re.fullmatch(r"repos/[^/]+/([^/]+)/environments/([^/]+)/secrets", path)
    if m:
        names = scn.get("env_secrets", {}).get(m.group(1), {}).get(m.group(2), [])
        print(json.dumps({"secrets": [{"name": n} for n in names]})); sys.exit(0)
    m = re.fullmatch(r"repos/[^/]+/([^/]+)/actions/(secrets|variables|organization-secrets|organization-variables)", path)
    if m:
        kind = m.group(2)
        names = scn.get(kind.replace("-", "_"), {}).get(m.group(1), [])
        print(json.dumps({kind.split("-")[-1]: [{"name": n} for n in names]})); sys.exit(0)
sys.stderr.write("stub gh: unhandled %s\n" % a); sys.exit(2)
'''


def check(name, ok, detail=""):
    global CASES
    CASES += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        FAILURES.append(name)
        print(f"       {detail}")


def widget(name=WIDGET, sitekey="KEY1", domains=("stage.example.test",)):
    return {"name": name, "sitekey": sitekey, "domains": list(domains), "mode": "managed"}


def run(scn, steps=("preflight", "ensure"), **over):
    """Run the step scripts in order, stopping at the first failure. Returns a result dict."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        for n, src in (("curl", STUB_CURL), ("gh", STUB_GH)):
            f = tmp / "bin" / n
            f.write_text(src)
            f.chmod(0o755)
        (tmp / "scn.json").write_text(json.dumps(dict(scn, marker=MARKER)))
        e = dict(os.environ, PATH=f"{tmp}/bin:{os.environ['PATH']}", STUB_SCN=str(tmp / "scn.json"),
                 STUB_LOG=str(tmp / "log"), STUB_DIR=str(tmp), GITHUB_STEP_SUMMARY=str(tmp / "summary"),
                 TMPDIR=str(tmp), ORG=ORG, ENV_NAME="stage", WIDGET_NAME=WIDGET,
                 DOMAINS="stage.example.test", WIDGET_MODE="managed", SECRET_REPO=SREPO,
                 SECRET_NAME=SNAME, SITEKEY_REPO=KREPO, SITEKEY_VAR=KVAR, ACCOUNT_ID="acct123",
                 ROTATE="false", DRY_RUN="false", CF_TURNSTILE_TOKEN="cf-token-xyz", GH_TOKEN="gh-token-xyz")
        e.update(over)
        (tmp / "log").write_text("")
        (tmp / "summary").write_text("")
        out, rc = "", 0
        for s in steps:
            p = subprocess.run(["bash", "--noprofile", "--norc", str(ACT / f"{s}.sh")],
                               capture_output=True, text=True, env=e, cwd=tmp, stdin=subprocess.DEVNULL)
            out += p.stdout + p.stderr
            rc = p.returncode
            if rc != 0:
                break
        return {"rc": rc, "out": out, "log": (tmp / "log").read_text().splitlines(),
                "summary": (tmp / "summary").read_text(),
                "stdin": {p.name[6:]: p.read_text() for p in tmp.glob("stdin-*")}}


def posts(r):
    return [l for l in r["log"] if l.startswith("curl POST")]


def sets(r):
    return [l for l in r["log"] if re.match(r"gh (secret|variable) set ", l)]


def load_workflow():
    if not WORKFLOW.exists():
        return None
    import yaml
    return yaml.safe_load(WORKFLOW.read_text())


def mint_permissions(wf):
    """{'write': {...}, 'dry': {...}} from the two App-token mint steps."""
    found = {}
    for s in (wf["jobs"]["ensure"]["steps"] if wf else []):
        if "create-github-app-token" not in str(s.get("uses", "")):
            continue
        cond = str(s.get("if", "")).replace(" ", "")
        kind = "write" if "!inputs.dry_run" in cond else "dry"
        found[kind] = {k: str(v) for k, v in (s.get("with") or {}).items() if k.startswith("permission-")}
    return found


def main():
    ok_env = {"env_secrets": {SREPO: {"stage": [SNAME]}}, "env_vars": {KREPO: {"stage": {KVAR: "KEY1"}}}}
    exists = dict(ok_env, pages={"1": [widget()]})

    print("\n1. no widget: create, then env-scoped writes only")
    r = run({})
    check("rc 0", r["rc"] == 0, r["out"])
    check("one POST to .../challenges/widgets", posts(r) == [f"curl POST {CF}"], r["log"])
    check("exact secret set", f"gh secret set {SNAME} --env stage --repo {ORG}/{SREPO} | stdin_len={len(MARKER)}" in r["log"], r["log"])
    check("exact variable set", f"gh variable set {KVAR} --env stage --repo {ORG}/{KREPO} | stdin_len=6" in r["log"], r["log"])
    check("every set carries --env stage", len(sets(r)) == 2 and all("--env stage" in l for l in sets(r)), sets(r))
    check("summary names the sync-bundle-key next step", "sync-bundle-key" in r["summary"], r["summary"])

    print("\n2. existing widget, secret present, key equal: zero writes (idempotence)")
    r = run(exists)
    check("rc 0", r["rc"] == 0, r["out"])
    check("no POST", posts(r) == [], r["log"])
    check("no set", sets(r) == [], r["log"])
    check("summary says unchanged", "unchanged" in r["summary"], r["summary"])

    print("\n3. site key differs: only the variable is written")
    r = run(dict(ok_env, pages={"1": [widget(sitekey="KEY2")]}))
    check("rc 0", r["rc"] == 0, r["out"])
    check("only gh variable set --env stage", len(sets(r)) == 1 and sets(r)[0].startswith(f"gh variable set {KVAR} --env stage"), sets(r))
    check("no POST", posts(r) == [], r["log"])
    r = run(dict(exists, env_vars={}))
    check("variable missing: written", len(sets(r)) == 1 and "variable set" in sets(r)[0], r["log"])

    print("\n4. existing widget, secret absent in the Environment, rotate false")
    r = run({"pages": {"1": [widget()]}, "env_secrets": {SREPO: {"stage": []}}})
    check("exit 1", r["rc"] == 1, r["out"])
    check("names rotate_secret: true", "rotate_secret: true" in r["out"], r["out"])
    check("no write", sets(r) == [] and posts(r) == [], r["log"])

    print("\n5. rotate_secret true")
    r = run(exists, ROTATE="true")
    check("rc 0", r["rc"] == 0, r["out"])
    check("one POST .../KEY1/rotate_secret", posts(r) == [f"curl POST {CF}/KEY1/rotate_secret"], r["log"])
    check("one gh secret set --env stage", len(sets(r)) == 1 and sets(r)[0].startswith(f"gh secret set {SNAME} --env stage"), sets(r))
    src = (ACT / "ensure.sh").read_text() if (ACT / "ensure.sh").exists() else ""
    check("rotate body has invalidate_immediately false", "invalidate_immediately: false" in src, "ensure.sh")

    print("\n6. T2: a fallback name at repo or org level refuses before any Cloudflare call")
    for label, key, repo, name in (("repo-level secret", "secrets", SREPO, SNAME),
                                   ("repo-level variable", "variables", KREPO, KVAR),
                                   ("org-level secret", "organization_secrets", SREPO, SNAME),
                                   ("org-level variable", "organization_variables", KREPO, KVAR)):
        r = run(dict(exists, **{key: {repo: [name]}}))
        check(f"{label}: exit 1", r["rc"] == 1, r["out"])
        check(f"{label}: names the name", name in r["out"] and "Environments" in r["out"], r["out"])
        check(f"{label}: no curl at all, no set", not any(l.startswith("curl") for l in r["log"]) and sets(r) == [], r["log"])

    print("\n7. T3: missing Environment refuses, naming F9; never creates one")
    for repo in (SREPO, KREPO):
        r = run({"envs": {repo: {"stage": False}}})
        check(f"{repo}: exit 1 naming F9", r["rc"] == 1 and "F9" in r["out"], r["out"])
        check(f"{repo}: no POST, no set", posts(r) == [] and sets(r) == [], r["log"])
    for scn, kw in (({}, {}), (exists, {"ROTATE": "true"}), ({"envs": {SREPO: {"stage": False}}}, {})):
        r = run(scn, **kw)
        check("no create-environment call (PUT)",
              not any(" -X " in l or "--method" in l or "PUT" in l for l in r["log"]), r["log"])

    print("\n8. duplicate widget names")
    r = run(dict(ok_env, pages={"1": [widget(), widget(sitekey="KEY9")]}))
    check("exit 1 'delete the duplicates'", r["rc"] == 1 and "delete the duplicates" in r["out"], r["out"])
    check("no write", sets(r) == [] and posts(r) == [], r["log"])

    print("\n9. dry run")
    r = run({}, DRY_RUN="true")
    check("create dry run: rc 0, no POST, no set", r["rc"] == 0 and posts(r) == [] and sets(r) == [], r["out"])
    check("summary 'would create'", "would create" in r["summary"], r["summary"])
    r = run(dict(ok_env, pages={"1": [widget(sitekey="KEY2")]}), DRY_RUN="true")
    check("differing key: 'would write site key', read happened, no set",
          "would write site key" in r["summary"] and any(l.startswith("gh variable get") for l in r["log"]) and sets(r) == [],
          r["summary"])
    r = run(exists, DRY_RUN="true")
    check("equal key: unchanged", "unchanged" in r["summary"] and sets(r) == [], r["summary"])
    r = run(exists, DRY_RUN="true", ROTATE="true")
    check("rotate dry run: 'would rotate', no POST", "would rotate" in r["summary"] and posts(r) == [], r["summary"])
    r = run({"pages": {"1": [widget()]}, "env_secrets": {SREPO: {"stage": []}}}, DRY_RUN="true")
    check("dry run refuses as case 4", r["rc"] == 1 and "rotate_secret: true" in r["out"], r["out"])
    r = run({"secrets": {SREPO: [SNAME]}}, DRY_RUN="true")
    check("dry run refuses as case 6", r["rc"] == 1, r["out"])
    r = run({"envs": {KREPO: {"stage": False}}}, DRY_RUN="true")
    check("dry run refuses as case 7", r["rc"] == 1 and "F9" in r["out"], r["out"])
    wf = load_workflow()
    perms = mint_permissions(wf)
    check("a write mint and a dry mint exist", set(perms) == {"write", "dry"}, perms)
    check("dry-run mint requests only read permissions",
          bool(perms.get("dry")) and all(v == "read" for v in perms["dry"].values()), perms)

    print("\n10. the secret value never leaves by stdout, stderr, summary or argv")
    for label, kw, scn in (("create", {}, {}), ("rotate", {"ROTATE": "true"}, exists)):
        r = run(scn, **kw)
        shown = "\n".join(l for l in r["out"].splitlines() if not l.startswith("::add-mask::"))
        check(f"{label}: not in output", MARKER not in shown, shown)
        check(f"{label}: not in summary", MARKER not in r["summary"], r["summary"])
        check(f"{label}: not in any argv log", not any(MARKER in l for l in r["log"]), r["log"])
        check(f"{label}: reached gh secret set on stdin", r["stdin"].get(SNAME) == MARKER, r["stdin"])
        check(f"{label}: masked", f"::add-mask::{MARKER}" in r["out"].splitlines(), r["out"])
        check(f"{label}: no token echoed", "cf-token-xyz" not in shown and "gh-token-xyz" not in shown, shown)

    print("\n11. pagination")
    page1 = [widget(name=f"other-{i}", sitekey=f"K{i}") for i in range(50)]
    r = run(dict(ok_env, pages={"1": page1, "2": [widget()]}))
    check("found on page 2: no create, no set", r["rc"] == 0 and posts(r) == [] and sets(r) == [], r["out"])
    check("two GETs", len([l for l in r["log"] if l.startswith("curl GET")]) == 2, r["log"])

    print("\n12. HTTP 200 with success false")
    body = {"success": False, "errors": [{"code": 10000, "message": "Authentication error"}], "result": {"secret": MARKER}}
    r = run({"cf_override": {"status": 200, "body": body}})
    check("exit 1", r["rc"] == 1, r["out"])
    check("error list shown", "Authentication error" in r["out"], r["out"])
    check("body not shown", MARKER not in r["out"], r["out"])

    print("\n13. structure")
    check("workflow file exists", WORKFLOW.exists(), str(WORKFLOW))
    text = WORKFLOW.read_text() if WORKFLOW.exists() else ""
    allsrc = text + "".join(p.read_text() for p in sorted(ACT.glob("*")) if p.is_file()) if ACT.exists() else text
    check("step scripts exist", all((ACT / f"{s}.sh").exists() for s in ("preflight", "ensure")), str(ACT))
    hosts = set(re.findall(r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)+\.(?:com|dev|io|net|org|app|test|local)\b", allsrc))
    check("no domain literal", not (hosts - {"api.cloudflare.com", "github.com", "docs.github.com"}), sorted(hosts))
    check("no org literal beyond the platform's own", not re.search(r"\bacme-org\b", allsrc), "")
    # actions: read is the ONLY permission that serves GET repos/{o}/{r}/environments/<env> (the
    # T3 preflight); environments: write does not (first live run answered 403; docs "Secrets" table).
    check("write mint: exactly environments write, actions read, secrets read, actions-variables read",
          perms.get("write") == {"permission-environments": "write", "permission-actions": "read",
                                 "permission-secrets": "read", "permission-actions-variables": "read"}, perms)
    check("dry mint: exactly environments read, actions read, secrets read, actions-variables read",
          perms.get("dry") == {"permission-environments": "read", "permission-actions": "read",
                               "permission-secrets": "read", "permission-actions-variables": "read"}, perms)
    raw = WORKFLOW.read_text()
    m = re.search(r"^\s+uses: \S+/reusable-workflows/actions/ensure-turnstile@([0-9a-f]{40})(\s+#\s+(v\d+\.\d+\.\d+)\s*)$", raw, re.M)
    ver = re.search(r"^  WORKFLOW_VERSION: (v\d+\.\d+\.\d+)$", raw, re.M)
    check("the action ref is `@<40 hex>  # <WORKFLOW_VERSION>` on the raw line (a tag name fails)",
          bool(m and ver) and m.group(3) == ver.group(1), [l for l in raw.splitlines() if "actions/ensure-turnstile@" in l])
    check("every workflow run: declares shell: bash",
          wf is not None and all(s.get("shell") == "bash" for s in wf["jobs"]["ensure"]["steps"] if "run" in s), "")
    check("no create-environment call in any step body", not re.search(r"-X\s+PUT|--method\s+PUT", allsrc), "")

    print(f"\n{CASES} cases ran, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
