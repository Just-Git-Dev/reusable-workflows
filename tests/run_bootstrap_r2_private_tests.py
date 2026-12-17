#!/usr/bin/env python3
"""Step-body tests for bootstrap-r2-bucket.yml: private mode, the mode input, and "public mode is unchanged"
(docs/bootstrap-r2-bucket.md, "Test cases for v8.2.0", cases 1 to 11).

The workflow's real `run:` bodies are taken from the YAML and run, in order, under `bash -eo pipefail`, with a
stub `curl` that records every call and answers from a table. A step's `env:` expressions are resolved the way
GitHub would (inputs with the workflow's own defaults, earlier steps' outputs, the token), and a step whose
`if:` is false is skipped, so the wiring is tested as well as the bodies.

Case 1 compares the calls and the output of three public runs with a result saved from the workflow as it was
before v8.2.0 (BASELINE below), field by field.

Usage:  python3 tests/run_bootstrap_r2_private_tests.py
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOC = yaml.safe_load((ROOT / ".github" / "workflows" / "bootstrap-r2-bucket.yml").read_text())
STEPS = DOC["jobs"]["bootstrap"]["steps"]
INPUT_DEFAULTS = {k: v.get("default", "") for k, v in (DOC.get(True) or DOC["on"])["workflow_call"]["inputs"].items()}
FAILURES = []
RAN = 0

ACCT = "a" * 32
ZONE = "b" * 32
API = "https://api.cloudflare.com/client/v4"
BKT = "/accounts/%s/r2/buckets" % ACCT

CURL = r'''#!/usr/bin/env python3
import json, os, sys
d = os.environ["STUB_DIR"]
a = sys.argv[1:]
method, data, out, wfmt, url, hdrs = "GET", None, None, None, None, []
i = 0
while i < len(a):
    x = a[i]
    if x == "-X": method = a[i + 1]; i += 2
    elif x in ("-H", "--header"): hdrs.append(a[i + 1]); i += 2
    elif x in ("--max-time", "--connect-timeout", "-m"): i += 2
    elif x in ("-d", "--data", "--data-binary"):
        v = a[i + 1]
        data = open(v[1:]).read() if v.startswith("@") else v
        i += 2
    elif x == "-o": out = a[i + 1]; i += 2
    elif x == "-w": wfmt = a[i + 1]; i += 2
    elif x.startswith("-"): i += 1
    else: url = x; i += 1
key = url.split("?")[0].replace("https://api.cloudflare.com/client/v4", "")
with open(d + "/calls.jsonl", "a") as f:
    f.write(json.dumps({"method": method, "key": key, "data": data, "headers": hdrs}) + "\n")
if method == "PUT":
    open(d + "/uploaded", "w").write(data or "")
resp = json.load(open(d + "/responses.json"))
rk = method + " " + key
status, body = 599, ""
if rk in resp:
    st = json.load(open(d + "/n.json")) if os.path.exists(d + "/n.json") else {}
    n = st.get(rk, 0)
    seq = resp[rk]
    status, body = seq[min(n, len(seq) - 1)]
    st[rk] = n + 1
    json.dump(st, open(d + "/n.json", "w"))
    if body == "@UPLOADED":
        body = open(d + "/uploaded").read()
    elif not isinstance(body, str):
        body = json.dumps(body)
if status == 0:
    if wfmt: sys.stdout.write(wfmt.replace("%{http_code}", "000"))
    sys.exit(7)
if out: open(out, "w").write(body)
else: sys.stdout.write(body)
if wfmt: sys.stdout.write(wfmt.replace("%{http_code}", str(status)))
'''


def check(name, cond, detail=""):
    global RAN
    RAN += 1
    if not cond:
        FAILURES.append(name)
        print(f"FAIL {name}\n     {str(detail)[:600]}")


def ok(result):
    return [200, {"success": True, "result": result}]


def resolve(env, inputs, outputs):
    out = {}
    for k, v in env.items():
        def sub(m):
            e = m.group(1).strip()
            if e.startswith("inputs."):
                return str(inputs[e[7:]])
            if e == "secrets.cloudflare_api_token":
                return "tok-test"
            if e == "github.run_id":
                return "77"
            if e == "github.run_attempt":
                return "1"
            m2 = re.fullmatch(r"steps\.([\w-]+)\.outputs\.(\w+)", e)
            if m2:
                return outputs.get(m2.group(1), {}).get(m2.group(2), "")
            raise SystemExit(f"unresolvable expression {e!r}")
        out[k] = re.sub(r"\$\{\{(.*?)\}\}", sub, str(v))
    return out


def cond(expr, inputs):
    if expr is None:
        return True
    e = expr.strip()
    m = re.fullmatch(r"(?:\$\{\{)?\s*inputs\.mode\s*(==|!=)\s*'private'\s*(?:\}\})?", e)
    if not m:
        raise SystemExit(f"unsupported if: {expr!r}")
    return (inputs["mode"] == "private") == (m.group(1) == "==")


def run_pipeline(given, responses):
    """Run the job's steps in order the way Actions does; stop at the first failure."""
    inputs = dict(INPUT_DEFAULTS)
    inputs.update({"account_id": ACCT, "bucket_name": "my-bucket"})
    inputs.update(given)
    steps, outputs = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        (tmp / "bin" / "curl").write_text(CURL)
        (tmp / "bin" / "curl").chmod(0o755)
        (tmp / "bin" / "sleep").write_text("#!/bin/bash\nexit 0\n")
        (tmp / "bin" / "sleep").chmod(0o755)
        (tmp / "responses.json").write_text(json.dumps(responses))
        for s in STEPS:
            if not cond(s.get("if"), inputs):
                continue
            gh_out = tmp / "gh_out"
            gh_out.write_text("")
            e = dict(os.environ)
            e.update({"PATH": f"{tmp / 'bin'}:{e['PATH']}", "STUB_DIR": str(tmp), "GITHUB_OUTPUT": str(gh_out),
                      "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"), "WORKFLOW_VERSION": "test"})
            e.update(resolve(s.get("env", {}), inputs, outputs))
            (tmp / "summary.md").write_text("")
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", s["run"]],
                               capture_output=True, text=True, env=e, cwd=tmp)
            outs = dict(l.split("=", 1) for l in gh_out.read_text().splitlines() if "=" in l)
            if s.get("id"):
                outputs[s["id"]] = outs
            steps.append({"name": s["name"], "rc": p.returncode, "stdout": p.stdout, "stderr": p.stderr,
                          "outputs": outs, "summary": (tmp / "summary.md").read_text()})
            if p.returncode != 0:
                break
        log = tmp / "calls.jsonl"
        calls = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    job = {
        "changed": outputs.get("summary", {}).get("changed", ""),
        "public_url": outputs.get("summary", {}).get("public_url", ""),
        "bucket_created": outputs.get("bucket", {}).get("bucket_created", ""),
        # the job output is `inputs.mode == 'private' && 'false' || steps.domain...` (asserted in main)
        "domain_attached": "false" if inputs["mode"] == "private" else outputs.get("domain", {}).get("domain_attached", ""),
    }
    return {"rc": steps[-1]["rc"] if steps else 0, "steps": steps, "calls": calls, "job": job,
            "text": "".join(x["stdout"] + x["stderr"] for x in steps)}


def hex_calls(r):
    return [(c["method"], c["key"]) for c in r["calls"]]


# ---- the three public runs saved from the workflow as it was before v8.2.0 -------------------------------------
PUB = {"custom_domain": "dl.example.com", "zone_id": ZONE}
PUB_URL = "https://dl.example.com"
PROBE = "/_probe-77-1.txt"
PROBE_OBJ = BKT + "/my-bucket/objects" + PROBE
PUBLIC_SCENARIOS = {
    "fresh": (PUB, {
        "GET " + BKT + "/my-bucket": [[404, {"success": False}]],
        "POST " + BKT: [ok({})],
        "GET " + BKT + "/my-bucket/domains/custom": [ok({"domains": []})],
        "POST " + BKT + "/my-bucket/domains/custom": [ok({})],
        "GET " + BKT + "/my-bucket/domains/managed": [ok({"enabled": True})],
        "PUT " + BKT + "/my-bucket/domains/managed": [ok({})],
        "PUT " + PROBE_OBJ: [ok({})],
        "DELETE " + PROBE_OBJ: [ok({})],
        "GET " + PUB_URL + PROBE: [[200, "@UPLOADED"]],
        "GET " + PUB_URL + "/": [[403, ""]],
    }),
    "steady": (PUB, {
        "GET " + BKT + "/my-bucket": [ok({})],
        "GET " + BKT + "/my-bucket/domains/custom": [ok({"domains": [{"domain": "dl.example.com", "zoneId": ZONE, "enabled": True}]})],
        "GET " + BKT + "/my-bucket/domains/managed": [ok({"enabled": False})],
        "PUT " + PROBE_OBJ: [ok({})],
        "DELETE " + PROBE_OBJ: [[404, ""]],
        "GET " + PUB_URL + PROBE: [[404, ""], [200, "@UPLOADED"]],
        "GET " + PUB_URL + "/": [[404, ""]],
    }),
    "eu-hint": (dict(PUB, jurisdiction="eu", location_hint="weur"), {
        "GET " + BKT + "/my-bucket": [[404, {"success": False}]],
        "POST " + BKT: [ok({})],
        "GET " + BKT + "/my-bucket/domains/custom": [ok({"domains": [{"domain": "dl.example.com", "zoneId": ZONE, "enabled": False}]})],
        "PUT " + BKT + "/my-bucket/domains/custom/dl.example.com": [ok({})],
        "GET " + BKT + "/my-bucket/domains/managed": [ok({})],
        "PUT " + PROBE_OBJ: [ok({})],
        "DELETE " + PROBE_OBJ: [ok({})],
        "GET " + PUB_URL + PROBE: [[200, "@UPLOADED"]],
        "GET " + PUB_URL + "/": [[403, ""]],
    }),
}


def snapshot(r):
    return {"rc": r["rc"], "calls": r["calls"], "job": r["job"],
            "steps": [{k: v for k, v in s.items()} for s in r["steps"]]}


# SHA-256 of each run's snapshot (calls with method, path, body and headers; each step's rc, stdout, stderr,
# outputs and summary; the job outputs), taken from the workflow as released in v8.1.0, with the same stub.
BASELINE = {
    "fresh": "ab8b6987207fa8e49e6dff8689c24073e501a7e2f9881618334cee0643e95666",
    "steady": "c11d253333be38b866a6ba808f3f3cef14c65807e3da9133716e74906579c060",
    "eu-hint": "55eff97f8f43a58165416f8d4f07883ef81cdd7c79f616d64488fa887f04867f",
}


def digest(r):
    return hashlib.sha256(json.dumps(snapshot(r), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ---- private-mode fixtures ---------------------------------------------------------------------------------------
PRIV = {"mode": "private"}
G_BUCKET = "GET " + BKT + "/my-bucket"
G_CUSTOM = "GET " + BKT + "/my-bucket/domains/custom"
G_MANAGED = "GET " + BKT + "/my-bucket/domains/managed"
CLEAN = {G_BUCKET: [ok({})], G_CUSTOM: [ok({"domains": []})], G_MANAGED: [ok({"enabled": False})]}


def with_(base, **over):
    d = dict(base)
    d.update(over)
    return d


def msg_domains(names):
    return ("::error::bucket my-bucket is meant to be private but has custom domain(s): %s. Detach them in the "
            "Cloudflare dashboard (R2 → my-bucket → Settings → Custom Domains), then re-run." % names)


MSG_R2DEV = ("::error::bucket my-bucket is meant to be private but its r2.dev public URL is on. Switch it off in "
             "the Cloudflare dashboard (R2 → my-bucket → Settings → Public Development URL), then re-run.")


def could_not(what):
    return ("::error::could not tell whether bucket my-bucket is private: Cloudflare's answer has no %s." % what)


def only_gets(r):
    return all(c["method"] == "GET" for c in r["calls"])


def no_object_or_zone(r):
    return all("/objects" not in c["key"] and "/zones" not in c["key"] and c["method"] == "GET" for c in r["calls"])


def main():
    # 1. public mode, `mode` not given: same calls, same output as before v8.2.0.
    for name, (given, resp) in PUBLIC_SCENARIOS.items():
        r = run_pipeline(given, resp)
        check(f"1 public {name}: runs to success", r["rc"] == 0, r["text"])
        check(f"1 public {name}: calls, output and outputs equal the saved result",
              digest(r) == BASELINE[name], json.dumps(snapshot(r))[:300])
    r = run_pipeline(dict(PUB, mode="public"), PUBLIC_SCENARIOS["fresh"][1])
    check("1 `mode: public` given: equal to the saved result", digest(r) == BASELINE["fresh"])
    check("1 the mode input defaults to public", INPUT_DEFAULTS.get("mode") == "public", INPUT_DEFAULTS)
    check("1 custom_domain and zone_id are no longer required inputs",
          all(not (DOC.get(True) or DOC["on"])["workflow_call"]["inputs"][k].get("required") for k in ("custom_domain", "zone_id")))

    # 2. public mode without custom_domain / without zone_id.
    for miss, text in (("custom_domain", "::error::custom_domain is required with mode: public."),
                       ("zone_id", "::error::zone_id is required with mode: public.")):
        given = {k: v for k, v in PUB.items() if k != miss}
        r = run_pipeline(given, {})
        check(f"2 public without {miss}: exit 1 with its message", r["rc"] == 1 and text in r["text"], r["text"])
        check(f"2 public without {miss}: no call", r["calls"] == [], r["calls"])

    # 3. `mode: ''` and `mode: Private` are refused.
    for val in ("", "Private"):
        r = run_pipeline(dict(PUB, mode=val), {})
        want = "::error::mode must be public or private (got '%s')." % val
        check(f"3 mode {val!r}: refused with the message", r["rc"] == 1 and want in r["text"], r["text"])
        check(f"3 mode {val!r}: no call", r["calls"] == [])

    # 4. private with custom_domain or zone_id set.
    want = "::error::custom_domain and zone_id must be empty with mode: private."
    for label, extra in (("custom_domain", {"custom_domain": "dl.example.com"}), ("zone_id", {"zone_id": ZONE}),
                         ("both", PUB)):
        r = run_pipeline(dict(PRIV, **extra), {})
        check(f"4 private with {label} set: exit 1 with the message", r["rc"] == 1 and want in r["text"], r["text"])
        check(f"4 private with {label} set: no call", r["calls"] == [])

    # 5. private, the bucket is absent: created, both checks run, outputs.
    resp = with_(CLEAN, **{G_BUCKET: [[404, {"success": False}]], "POST " + BKT: [ok({})]})
    r = run_pipeline(PRIV, resp)
    check("5 private, bucket absent: success", r["rc"] == 0, r["text"])
    check("5 private, bucket absent: GET, POST, then both checks",
          hex_calls(r) == [("GET", BKT + "/my-bucket"), ("POST", BKT),
                           ("GET", BKT + "/my-bucket/domains/custom"), ("GET", BKT + "/my-bucket/domains/managed")],
          hex_calls(r))
    check("5 private, bucket absent: changed and bucket_created true, domain_attached false, public_url empty",
          r["job"] == {"changed": "true", "public_url": "", "bucket_created": "true", "domain_attached": "false"}, r["job"])
    check("5 the job's domain_attached output falls back to false when the domain step is skipped",
          DOC["jobs"]["bootstrap"]["outputs"]["domain_attached"].replace(" ", "")
          == "${{inputs.mode=='private'&&'false'||steps.domain.outputs.domain_attached}}", DOC["jobs"]["bootstrap"]["outputs"])
    rp = run_pipeline(PUB, {G_BUCKET: [[500, "oops"]]})
    check("5 public, bucket step fails: run exits 1 and domain_attached stays empty (as in v8.1.0)",
          rp["rc"] == 1 and rp["job"]["domain_attached"] == "", (rp["rc"], rp["job"]))
    summ = "".join(s["summary"] for s in r["steps"])
    check("5 private summary shows Bucket, Custom domains none, r2.dev off",
          "| Bucket | created |" in summ and "| Custom domains | none |" in summ
          and "| r2.dev public URL | off |" in summ, summ)

    # 6. private, bucket exists and is clean: only GETs, changed false.
    r = run_pipeline(PRIV, CLEAN)
    check("6 private clean: success", r["rc"] == 0, r["text"])
    check("6 private clean: only GET calls (bucket, custom, managed)",
          only_gets(r) and hex_calls(r) == [("GET", BKT + "/my-bucket"), ("GET", BKT + "/my-bucket/domains/custom"),
                                            ("GET", BKT + "/my-bucket/domains/managed")], hex_calls(r))
    check("6 private clean: changed false, bucket_created false, domain_attached false, public_url empty",
          r["job"] == {"changed": "false", "public_url": "", "bucket_created": "false", "domain_attached": "false"}, r["job"])
    check("6 private clean: summary has Bucket already present",
          "| Bucket | already present |" in "".join(s["summary"] for s in r["steps"]))

    # 7. one enabled domain, one disabled domain: each fails and is named.
    for label, d in (("enabled", {"domain": "dl.example.com", "zoneId": ZONE, "enabled": True}),
                     ("disabled", {"domain": "old.example.com", "zoneId": ZONE, "enabled": False})):
        r = run_pipeline(PRIV, with_(CLEAN, **{G_CUSTOM: [ok({"domains": [d]})]}))
        check(f"7 private, {label} domain: exit 1, domain named",
              r["rc"] == 1 and msg_domains(d["domain"]) in r["text"], r["text"])
        check(f"7 private, {label} domain: nothing removed (GETs only)", only_gets(r), hex_calls(r))
    r = run_pipeline(PRIV, with_(CLEAN, **{G_CUSTOM: [ok({"domains": [{"domain": "a.example.com", "enabled": True},
                                                                     {"domain": "b.example.com", "enabled": False}]})]}))
    check("7 private, two domains: both named", r["rc"] == 1 and msg_domains("a.example.com, b.example.com") in r["text"], r["text"])

    # 8. r2.dev on: fails; with a domain as well, both messages.
    r = run_pipeline(PRIV, with_(CLEAN, **{G_MANAGED: [ok({"enabled": True})]}))
    check("8 private, r2.dev on: exit 1 with the message", r["rc"] == 1 and MSG_R2DEV in r["text"], r["text"])
    check("8 private, r2.dev on: no PUT, nothing switched off", only_gets(r), hex_calls(r))
    r = run_pipeline(PRIV, with_(CLEAN, **{G_MANAGED: [ok({"enabled": True})],
                                           G_CUSTOM: [ok({"domains": [{"domain": "dl.example.com", "enabled": True}]})]}))
    check("8 private, domain and r2.dev: both messages printed",
          r["rc"] == 1 and msg_domains("dl.example.com") in r["text"] and MSG_R2DEV in r["text"], r["text"])

    # 9. an answer with a missing field is "cannot tell", never "none" or "off".
    for label, body in (("no domains", {}), ("domains null", {"domains": None})):
        r = run_pipeline(PRIV, with_(CLEAN, **{G_CUSTOM: [ok(body)]}))
        check(f"9 private, {label}: exit 1 with could not tell",
              r["rc"] == 1 and could_not("domains list") in r["text"], r["text"])
    r = run_pipeline(PRIV, with_(CLEAN, **{G_MANAGED: [ok({})]}))
    check("9 private, no enabled: exit 1 with could not tell",
          r["rc"] == 1 and could_not("enabled field") in r["text"], r["text"])
    r = run_pipeline(PRIV, with_(CLEAN, **{G_MANAGED: [ok({"enabled": None})]}))
    check("9 private, enabled null: exit 1 with could not tell",
          r["rc"] == 1 and could_not("enabled field") in r["text"], r["text"])
    r = run_pipeline(PRIV, with_(CLEAN, **{G_CUSTOM: [[200, {"success": True}]]}))
    check("9 private, no result at all: exit 1 with could not tell", r["rc"] == 1 and "could not tell" in r["text"], r["text"])
    r = run_pipeline(PRIV, with_(CLEAN, **{G_CUSTOM: [ok({"domains": []})]}))
    check("9 private, empty domains list: passes", r["rc"] == 0, r["text"])

    # 10. either check answers 403, 500 or success false: exit 1.
    bad = {"403": [[403, {"success": False, "errors": [{"code": 10000, "message": "forbidden"}]}]],
           "500": [[500, "oops"]],
           "success false": [[200, {"success": False, "errors": [{"code": 1, "message": "no"}]}]],
           "transport": [[0, ""]],
           # a 200 that says success false, or has no body, must not read as a clean answer
           "success false, clean-looking result": [[200, {"success": False, "result": {"domains": [], "enabled": False}}]],
           "200 with an empty body": [[200, ""]]}
    for which, key in (("custom", G_CUSTOM), ("managed", G_MANAGED)):
        for label, seq in bad.items():
            r = run_pipeline(PRIV, with_(CLEAN, **{key: seq}))
            check(f"10 private, {which} check answers {label}: exit 1", r["rc"] == 1, r["text"])
            check(f"10 private, {which} check answers {label}: not read as clean",
                  "::error::" in r["text"] and r["job"]["changed"] == "", r["text"])
    r = run_pipeline(PRIV, with_(CLEAN, **{G_CUSTOM: bad["500"], G_MANAGED: [ok({"enabled": True})]}))
    check("10 private, custom unreadable and r2.dev on: both reported", r["rc"] == 1 and MSG_R2DEV in r["text"], r["text"])

    # 11. no private case ever sends a PUT, a DELETE or any call to an object or a zone.
    cases = [CLEAN, with_(CLEAN, **{G_BUCKET: [[404, {}]], "POST " + BKT: [ok({})]}),
             with_(CLEAN, **{G_MANAGED: [ok({"enabled": True})]}),
             with_(CLEAN, **{G_CUSTOM: [ok({"domains": [{"domain": "x.example.com", "enabled": True}]})]}),
             with_(CLEAN, **{G_CUSTOM: bad["500"]})]
    for i, resp in enumerate(cases):
        r = run_pipeline(PRIV, resp)
        post_ok = all(c["method"] == "GET" or (c["method"] == "POST" and c["key"] == BKT) for c in r["calls"])
        check(f"11 private case {i}: no PUT, DELETE, object or zone call",
              post_ok and all("/objects" not in c["key"] and "/zones" not in c["key"] for c in r["calls"]), hex_calls(r))
    r = run_pipeline(dict(PRIV, jurisdiction="eu"), CLEAN)
    check("11 private, jurisdiction header sent on the checks",
          r["rc"] == 0 and all("cf-r2-jurisdiction: eu" in c["headers"] for c in r["calls"]), r["calls"])

    print(f"{RAN} checks run, {len(FAILURES)} failed")
    if FAILURES:
        sys.exit(1)
    if RAN == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
