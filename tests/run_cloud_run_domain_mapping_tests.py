#!/usr/bin/env python3
"""cloud-run-domain-mapping.yml: step bodies (actions/cloud-run-domain-mapping/*.sh) and structure.

Spec: docs/cloud-run-domain-mapping.md, "Test cases" 1-16. The scripts run with stub `gcloud`,
`dig`, `curl` and `date` on PATH; every stub appends its argv to one log, so order and absence of
writes are asserted from the log.

Usage:  python3 tests/run_cloud_run_domain_mapping_tests.py
"""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACT = ROOT / "actions" / "cloud-run-domain-mapping"
WF = ROOT / ".github" / "workflows" / "cloud-run-domain-mapping.yml"
P = "proj"
SA = "domain-mapper@proj.iam.gserviceaccount.com"
NOW = 1_800_000_000
CASES = 0
FAILURES = []

GCLOUD = r'''#!/usr/bin/env bash
echo "gcloud $*" >> "$STUB_DIR/log"
case "$*" in
  "auth print-access-token"*) [ -f "$STUB_DIR/tokfail" ] && exit 1; echo tok; exit 0 ;;
  "run services describe "*)
    svc=$4
    if [ -f "$STUB_DIR/svc-$svc.err" ]; then cat "$STUB_DIR/svc-$svc.err" >&2; exit 1; fi
    echo '{}'; exit 0 ;;
  "beta run domain-mappings describe "*)
    d=${5#--domain=}
    if [ -f "$STUB_DIR/map-$d.json" ]; then cat "$STUB_DIR/map-$d.json"; exit 0; fi
    echo "ERROR: (gcloud.beta.run.domain-mappings.describe) NOT_FOUND: Domain mapping not found" >&2; exit 1 ;;
  "beta run domain-mappings create "*) exit 0 ;;
esac
exit 0
'''
DIG = r'''#!/usr/bin/env bash
echo "dig $*" >> "$STUB_DIR/log"
# dig +short <TYPE> <name> @<resolver>
f="$STUB_DIR/$(echo "$2" | tr A-Z a-z)-$3"
[ -f "$f" ] && cat "$f"
exit 0
'''
CURL = r'''#!/usr/bin/env bash
echo "curl $*" >> "$STUB_DIR/log"
out=""
while [ $# -gt 0 ]; do [ "$1" = "-o" ] && out=$2; shift; done
[ -n "$out" ] && cat "$STUB_DIR/authdomains.json" > "$out"
printf '200'
'''
DATE = r'''#!/usr/bin/env bash
if [ "$1" = "+%s" ]; then echo "$FAKE_NOW"; exit 0; fi
exec /bin/date "$@"
'''


def check(name, ok, detail=""):
    global CASES
    CASES += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        FAILURES.append(name)
        print(f"       {detail}")


def mapping_json(service, ready="True", cert="True", age_h=1, msg="waiting for certificate"):
    ts = NOW - int(age_h * 3600)
    iso = __import__("datetime").datetime.fromtimestamp(ts, __import__("datetime").timezone.utc)
    return json.dumps({
        "metadata": {"creationTimestamp": iso.strftime("%Y-%m-%dT%H:%M:%S.123456Z")},
        "spec": {"routeName": service},
        "status": {"conditions": [
            {"type": "Ready", "status": ready, "message": msg},
            {"type": "CertificateProvisioned", "status": cert, "message": msg}]}})


def run(mappings, *, cname=None, a=None, maps=None, svc_err=None, auth=("example.dev",),
        dry_run="false", env_name="repo-admin", ref="refs/heads/main", stuck="24", tokfail=False):
    """cname/a: {domain: answer}; maps: {domain: json}; svc_err: {service: stderr}."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "bin").mkdir()
        for n, body in (("gcloud", GCLOUD), ("dig", DIG), ("curl", CURL), ("date", DATE)):
            (tmp / "bin" / n).write_text(body)
            (tmp / "bin" / n).chmod(0o755)
        (tmp / "log").write_text("")
        if tokfail:
            (tmp / "tokfail").write_text("1")
        (tmp / "authdomains.json").write_text(json.dumps({"domains": [{"id": d} for d in auth]}))
        for d, v in (cname or {}).items():
            (tmp / f"cname-{d}").write_text(v + "\n")
        for d, v in (a or {}).items():
            (tmp / f"a-{d}").write_text(v + "\n")
        for d, v in (maps or {}).items():
            (tmp / f"map-{d}.json").write_text(v)
        for s, v in (svc_err or {}).items():
            (tmp / f"svc-{s}.err").write_text(v + "\n")
        e = dict(os.environ, PATH=f"{tmp}/bin:{os.environ['PATH']}", STUB_DIR=str(tmp),
                 FAKE_NOW=str(NOW), RUNNER_TEMP=str(tmp), MAPPINGS=mappings, PROJECT=P, SA=SA,
                 DNS_RESOLVER="1.1.1.1", STUCK_AFTER_HOURS=stuck, DRY_RUN=dry_run,
                 ENVIRONMENT=env_name, REF=ref, GITHUB_OUTPUT=str(tmp / "out"),
                 GITHUB_STEP_SUMMARY=str(tmp / "summary"))
        out = ""
        rc = 0
        for script in ("guard.sh", "check.sh", "create.sh"):
            p = subprocess.run(["bash", "--noprofile", "--norc", str(ACT / script)],
                               capture_output=True, text=True, env=e, cwd=tmp)
            out += p.stdout + p.stderr
            rc = p.returncode
            if rc != 0:
                break
        return {"rc": rc, "out": out, "log": (tmp / "log").read_text().splitlines()}


def creates(r):
    return [l for l in r["log"] if " domain-mappings create " in l]


def writes(r):
    return [l for l in r["log"] if " create " in l or " delete " in l or " update " in l]


def cf(r):
    return [l for l in r["log"] if l.startswith("curl") and "cloudflare.com" in l]


GOOD = {"a.example.dev": "ghs.googlehosted.com."}
ONE = "a.example.dev svc-a us-central1"
ALL = []  # every result, for case 11


def main():
    print("\nstructure")
    check("workflow file exists", WF.is_file())
    src = WF.read_text() if WF.is_file() else ""
    check("declares no secrets", "secrets:" not in src and "secrets." not in src)
    check("no cloudflare.com string", "cloudflare.com" not in src.lower())
    scripts = "".join(p.read_text() for p in ACT.glob("*.sh")) if ACT.is_dir() else ""
    check("scripts never call Cloudflare", "cloudflare" not in scripts.lower())
    check("workflow has workflow_call and dry_run input", "workflow_call" in src and "dry_run" in src)
    check("workflow calls the three scripts",
          all(s in src for s in ("guard.sh", "check.sh", "create.sh")))

    print("\n1. create")
    r = run(ONE, cname=GOOD)
    ALL.append(r)
    exp = f"gcloud beta run domain-mappings create --service=svc-a --domain=a.example.dev --region=us-central1 --project={P}"
    check("1 exactly one create, exact argv", creates(r) == [exp], r["log"])
    check("1 exit 0", r["rc"] == 0, r["out"])

    print("\n2/3. CNAME")
    r = run(ONE, cname={"a.example.dev": "other.example.net."})
    ALL.append(r)
    check("2 exit 1", r["rc"] == 1, r["out"])
    check("2 names DNS fix + answer found",
          "ghs.googlehosted.com" in r["out"] and "other.example.net" in r["out"]
          and "proxied: false" in r["out"], r["out"])
    check("2 no create", not creates(r), r["log"])
    r = run(ONE)
    ALL.append(r)
    check("2b nothing answered: exit 1, says none", r["rc"] == 1 and "none" in r["out"], r["out"])
    r = run(ONE, a={"a.example.dev": "104.21.0.1"})
    ALL.append(r)
    check("3 A answers: probably proxied", r["rc"] == 1 and "probably proxied" in r["out"], r["out"])
    check("3 no create", not creates(r), r["log"])

    print("\n4-7. mapping state")
    r = run(ONE, cname=GOOD, maps={"a.example.dev": mapping_json("svc-a")})
    ALL.append(r)
    check("4 no-op exit 0", r["rc"] == 0 and "no-op" in r["out"], r["out"])
    check("4 no write", not writes(r), r["log"])
    r = run(ONE, cname=GOOD, maps={"a.example.dev": mapping_json("svc-a", "Unknown", "Unknown", age_h=2)})
    ALL.append(r)
    check("5 pending: warning, exit 0", r["rc"] == 0 and "::warning::" in r["out"]
          and "waiting for certificate" in r["out"], r["out"])
    check("5 no write", not writes(r), r["log"])
    r = run(ONE, cname=GOOD, maps={"a.example.dev": mapping_json("svc-a", "Unknown", "Unknown", age_h=30)})
    ALL.append(r)
    check("6 stuck: exit 1 with hand-delete fix",
          r["rc"] == 1 and "delete it by hand" in r["out"] and "30" in r["out"], r["out"])
    check("6 no delete/create", not writes(r), r["log"])
    r = run(ONE, cname=GOOD, maps={"a.example.dev": mapping_json("other-svc")})
    ALL.append(r)
    check("7 other service: never re-targets", r["rc"] == 1 and "never re-targets" in r["out"]
          and "other-svc" in r["out"], r["out"])
    check("7 no write", not writes(r), r["log"])

    print("\n8-10")
    r = run(ONE, cname=GOOD, auth=("elsewhere.org",))
    ALL.append(r)
    check("8 ownership refused with Search Console fix",
          r["rc"] == 1 and "Search Console" in r["out"], r["out"])
    check("8 CNAME not asked", not any(l.startswith("dig") for l in r["log"]), r["log"])
    two = "a.example.dev svc-a us-central1\nb.example.dev svc-b us-central1"
    r = run(two, cname={"a.example.dev": "ghs.googlehosted.com."},
            maps={"b.example.dev": mapping_json("zzz")})
    ALL.append(r)
    check("9 second refused: first not created either", r["rc"] == 1 and not creates(r), r["log"])
    r = run(two, cname={"a.example.dev": "ghs.googlehosted.com.", "b.example.dev": "ghs.googlehosted.com."})
    ALL.append(r)
    check("9b both fine: two creates in input order",
          [c.split("--domain=")[1].split()[0] for c in creates(r)] == ["a.example.dev", "b.example.dev"],
          r["log"])
    r = run(ONE, cname=GOOD, dry_run="true")
    ALL.append(r)
    check("10 dry run: would create, no create", r["rc"] == 0 and "would create" in r["out"]
          and not creates(r), r["out"])

    print("\n12-16")
    r = run("a.example.dev svc-a")
    ALL.append(r)
    check("12 malformed line: exit 1, no gcloud call",
          r["rc"] == 1 and not any(l.startswith("gcloud") for l in r["log"]), r["out"])
    r = run("# comment\n\n" + ONE, cname=GOOD)
    ALL.append(r)
    check("12b comments and blanks skipped", r["rc"] == 0 and len(creates(r)) == 1, r["out"])
    r = run("example.dev svc-a us-central1")
    ALL.append(r)
    check("13 apex refused before gcloud", r["rc"] == 1 and "apex" in r["out"]
          and not any(l.startswith("gcloud") for l in r["log"]), r["out"])
    r = run(ONE, cname=GOOD, maps={"a.example.dev": mapping_json("svc-a")})
    ALL.append(r)
    kinds = {l.split()[0] if l.startswith(("dig", "curl")) else " ".join(l.split()[1:5]) for l in r["log"]}
    check("14 re-run: zero writes", not writes(r), r["log"])
    check("14 only describe/dig/authorizeddomains/token",
          all(("describe" in l or l.startswith("dig") or "authorizeddomains" in l
               or "print-access-token" in l) for l in r["log"]), r["log"])
    r = run(ONE, cname=GOOD, svc_err={"svc-a": "ERROR: (gcloud.run.services.describe) NOT_FOUND: Cannot find service"})
    ALL.append(r)
    check("15 service missing: names F7", r["rc"] == 1 and "F7" in r["out"], r["out"])
    check("15 no dig, no create", not any(l.startswith("dig") for l in r["log"]) and not creates(r), r["log"])
    r = run(ONE, cname=GOOD, svc_err={"svc-a": "ERROR: PERMISSION_DENIED: no access"})
    ALL.append(r)
    check("15b permission denied: CANNOT-VERIFY, not 'does not exist'",
          r["rc"] == 1 and "CANNOT-VERIFY" in r["out"] and "does not exist" not in r["out"], r["out"])
    r = run(ONE, cname=GOOD, tokfail=True)
    check("15c SA cannot authenticate: exit 1 with the domain-mapper declare-it fix",
          r["rc"] == 1 and "declare the domain-mapper SA" in r["out"] and not creates(r), r["out"])
    r = run(ONE, cname=GOOD, maps={"a.example.dev": mapping_json("svc-a")})
    ALL.append(r)
    idx = []
    for needle in ("authorizeddomains", "run services describe", "dig ", "domain-mappings describe"):
        idx.append(next((i for i, l in enumerate(r["log"]) if needle in l), -1))
    check("16 order: authorized GET, service, dig, mapping describe",
          -1 not in idx and idx == sorted(idx), (idx, r["log"]))

    print("\nguard + inputs")
    r = run(ONE, cname=GOOD, env_name="dev")
    check("guard: wrong environment refused, no gcloud",
          r["rc"] == 1 and not any(l.startswith("gcloud") for l in r["log"]), r["out"])
    r = run(ONE, cname=GOOD, ref="refs/heads/feature")
    check("guard: non-main ref refused", r["rc"] == 1, r["out"])
    r = run(ONE, cname=GOOD, stuck="abc")
    check("stuck_after_hours must be a number", r["rc"] == 1, r["out"])

    print("\n11. never calls Cloudflare")
    check("11 no cloudflare.com in any curl log", all(not cf(x) for x in ALL))

    print(f"\n{CASES} checks, {len(FAILURES)} failed")
    raise SystemExit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
