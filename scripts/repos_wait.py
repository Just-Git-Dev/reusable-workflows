#!/usr/bin/env python3
"""One helper for the propagation waits of the mode `accounts: project-owned`
(docs/repos-register.md section 12.5). Google does not honour a new account or grant at once, so F5-F8 and
env-up try again when, and only when, Google gives one of three refusals:

    W1  an account is not found         W2  the account named as a member is not known yet
    W3  repo-admin may not act as <d>-run yet

    repos_wait.py run --for W1 [--for W2] [--for W3] --email <email> [--member <email>] -- <command...>
    repos_wait.py numbers                      # prints "22 20" (the second number follows the variable)
    repos_wait.py list-accounts --project <project> --must-hold <email>     # list_accounts as JSON on stdout
    repos_wait.py read-account --project <project> --email <email> -- <command...>
                              # one account read; a denied answer is settled by the account list (exit 4 = missing)

and, from Python, `list_accounts(project, must_hold)`, `wait_for_accounts(project, must_hold, names, wait)`,
`read_account(command, project, email)` and `read_account_json(args, project, email)` (docs 12.5a).

22 tries, 20 seconds apart. The constants are not workflow inputs; tests set REPOS_RETRY_SLEEP_SECONDS=0, which
changes only how long the helper sleeps, never the text of a message. Every line the helper prints itself goes to
stderr (GitHub reads `::error::` there too); stdout carries only the stdout of the accepted attempt.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time

TRIES = 22
SLEEP_SECONDS = 20
PROGRESS_TRIES = tuple(range(1, TRIES - 2, 3))        # 1, 4, 7, 10, 13, 16, 19: one line a minute
PROPAGATION = ("A new account or grant can take minutes to be honoured by Google (propagation). "
               "Run this again: it continues where it stopped.")


def sleep_seconds():
    raw = os.environ.get("REPOS_RETRY_SLEEP_SECONDS")
    try:
        return float(raw) if raw not in (None, "") else float(SLEEP_SECONDS)
    except ValueError:
        return float(SLEEP_SECONDS)


def say(text):
    print(text, file=sys.stderr, flush=True)


def pause():
    s = sleep_seconds()
    if s > 0:
        time.sleep(s)


def classify(text, fors, member):
    """The first of W3, W2, W1 that is asked for and fits Google's text, else None."""
    low = (text or "").lower()
    if "W3" in fors and "iam.serviceaccounts.actas" in low:
        return "W3"
    if "W2" in fors and member and member.lower() in low and "does not exist" in low:
        return "W2"
    if "W1" in fors and ("not_found" in low or "not found" in low or "may not exist" in low):
        return "W1"
    return None


# gcloud's text for removing a line that the policy no longer holds
BINDING_GONE = re.compile(r"Policy binding [^\n]*not found!")


def reason(kind, email, last_text):
    if kind == "W3":
        return "repo-admin may not act as it yet"
    if kind == "W2":
        return "the member is not known yet"
    if "may not exist" in (last_text or "").lower():
        return "the account is not found (has F6 created it?), or repo-admin lacks the permission for this call"
    if email.split("@")[0].endswith(("-run", "-deployer", "-tester")):     # F6 creates these
        return "the account is not found (has F6 created it?)"
    if email.split("@")[0].endswith("-invoker"):        # a derived starter, or a shared account of that name
        return ("the account is not found (a job's own starter: has F6 created it? a shared account: the "
                "access-provisioning side declares it)")
    return "the account is not found (the access-provisioning side declares it)"


def progress_line(email, why, n):
    return f"waiting for {email}: {why} (try {n} of {TRIES}, next in {SLEEP_SECONDS} s)"


def final_line(email, why):
    return (f"::error::{email}: still refused after {TRIES} tries, {SLEEP_SECONDS} s apart (7 minutes): {why}. "
            f"{PROPAGATION}")


def run_waiting(fors, email, member, command, gone_ok=False):
    """Run `command` with the waits in `fors`; return its exit code (stdout/stderr already forwarded).
    With gone_ok (a removal), "the binding is not there" is success."""
    last = None
    for n in range(1, TRIES + 1):
        try:
            p = subprocess.run(command, capture_output=True, text=True)
        except OSError as e:                          # not installed, not executable: one line, not a traceback
            say(f"error: register: cannot run {command[0]}: {e.strerror or e}")
            return 127
        if p.returncode == 0:
            sys.stdout.write(p.stdout)
            sys.stdout.flush()
            sys.stderr.write(p.stderr)
            sys.stderr.flush()
            return 0
        if gone_ok and BINDING_GONE.search(p.stderr):
            say(f"{email}: the sign-in line is already removed")
            return 0
        kind = classify(p.stderr, fors, member)
        if kind is None:
            sys.stderr.write(p.stderr)
            sys.stderr.flush()
            return p.returncode or 1
        last = p
        who = member if kind == "W2" else email
        why = reason(kind, email, p.stderr)
        if n == TRIES:
            say(final_line(who, why))
            if p.stderr.strip():
                say(p.stderr.rstrip("\n"))
            return 1
        if n in PROGRESS_TRIES:
            say(progress_line(who, why, n))
        pause()
    return 1


def list_accounts(project, must_hold):
    """{short name: {"description", "display_name"}} of this project's accounts. Exits 1 when the list cannot be
    read or does not hold `must_hold`: an incomplete list would make "none found" worthless. Never waits."""
    try:
        p = subprocess.run(["gcloud", "iam", "service-accounts", "list", f"--project={project}", "--format=json"],
                           capture_output=True, text=True)
    except OSError as e:
        say(f"error: register: cannot run gcloud: {e.strerror or e}")
        sys.exit(127)
    if p.returncode != 0:
        say("error: register: gcloud iam service-accounts list failed: " + (p.stderr.strip() or p.stdout.strip()))
        sys.exit(1)
    try:
        items = json.loads(p.stdout or "[]")
    except ValueError:
        items = None
    if not isinstance(items, list):
        say("error: register: gcloud iam service-accounts list failed: the answer is not a JSON list")
        sys.exit(1)
    suffix = f"@{project}.iam.gserviceaccount.com"
    found = {}
    for a in items:
        email = a.get("email") if isinstance(a, dict) else None
        if isinstance(email, str) and email.endswith(suffix):
            found[email[:-len(suffix)]] = {"description": a.get("description") or "",
                                           "display_name": a.get("displayName") or ""}
    if must_hold not in {f"{n}{suffix}" for n in found}:
        say(f"error: register: the live account list of {project} does not hold {must_hold}: "
            "the read cannot be trusted")
        sys.exit(1)
    return found


READ_TRIES = 10                                       # docs/repos-register.md 12.5a: the first read counts


def _gcloud_list_emails(project):
    """(set of emails, None) or (None, why) for `gcloud iam service-accounts list` of one project."""
    try:
        p = subprocess.run(["gcloud", "iam", "service-accounts", "list", f"--project={project}", "--format=json"],
                           capture_output=True, text=True)
    except OSError as e:
        return None, f"cannot run gcloud: {e.strerror or e}"
    if p.returncode != 0:
        return None, (p.stderr.strip() or p.stdout.strip() or f"exit {p.returncode}")
    try:
        items = json.loads(p.stdout or "[]")
    except ValueError:
        items = None
    if not isinstance(items, list):
        return None, "the answer is not a JSON list"
    return {a["email"] for a in items if isinstance(a, dict) and isinstance(a.get("email"), str)}, None


def read_account(command, project, email):
    """One read of ONE service account (describe, or its policy), settled by the rule of
    docs/repos-register.md 12.5a. Returns (verdict, stdout, text): "ok" with the answer, "missing", or "error" with
    the text to show. A NOT_FOUND is missing. PERMISSION_DENIED (only that) is settled by the project's account
    list: the account is in it, a real fault; the list holds others, missing; the list is empty, no evidence, so
    the same read is asked again, READ_TRIES times in all; the list cannot be read, both errors."""
    def run():
        try:
            return subprocess.run(command, capture_output=True, text=True)
        except OSError as e:
            return None, f"cannot run {command[0]}: {e.strerror or e}"
    p = run()
    if isinstance(p, tuple):
        return "error", "", p[1]
    if p.returncode == 0:
        return "ok", p.stdout, p.stderr
    low = p.stderr.lower()
    if "not_found" in low or "not found" in low:
        return "missing", "", p.stderr
    if "permission_denied" not in low:
        return "error", "", p.stderr
    original = p.stderr
    listed, why = _gcloud_list_emails(project)
    if listed is None:
        return "error", "", original.rstrip("\n") + "\nand the account list of " + project + " cannot be read either: " + why
    if email in listed:
        return "error", "", original
    if listed:
        return "missing", "", f"NOT_FOUND: {email} is not in the account list of {project} (the read was answered PERMISSION_DENIED)"
    for _ in range(READ_TRIES - 1):                  # an empty list is no evidence: the same read, again
        p = run()
        if isinstance(p, tuple):
            return "error", "", p[1]
        if p.returncode == 0:
            return "ok", p.stdout, p.stderr
        low = p.stderr.lower()
        if "not_found" in low or "not found" in low:
            return "missing", "", p.stderr
        if "permission_denied" not in low:
            return "error", "", p.stderr
    return "error", "", original


def read_account_json(args, project, email):
    """read_account for the fetch steps: the parsed answer of `gcloud <args> --project <project> --format=json`, or None
    when the account is missing; any stop is the one-line error the steps already gave."""
    verdict, out, text = read_account(["gcloud", *args, "--project", project, "--format=json"], project, email)
    if verdict == "ok":
        return json.loads(out or "null")
    if verdict == "missing":
        return None
    sys.exit("error: register: gcloud %s failed: %s" % (" ".join(args[:4]), text.strip()[:800]))


def wait_for_accounts(project, must_hold, names, wait=True):
    """The map of `list_accounts` once every short name in `names` is in it; else the final message per missing
    name and exit 1. With wait=False: one read, whatever it found."""
    suffix = f"@{project}.iam.gserviceaccount.com"
    names = list(names)                                # a generator would be used up by the first round
    for n in range(1, TRIES + 1):
        found = list_accounts(project, must_hold)
        missing = [x for x in names if x not in found]
        if not missing or not wait:
            return found
        if n == TRIES:
            for x in missing:
                say(final_line(x + suffix, reason("W1", x + suffix, "")))
            sys.exit(1)
        if n in PROGRESS_TRIES:
            for x in missing:
                say(progress_line(x + suffix, reason("W1", x + suffix, ""), n))
        pause()
    return found


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--for", dest="fors", action="append", choices=("W1", "W2", "W3"), default=[])
    r.add_argument("--email", required=True)
    r.add_argument("--member")
    r.add_argument("--gone-ok", action="store_true")
    sub.add_parser("numbers")
    la = sub.add_parser("list-accounts")
    la.add_argument("--project", required=True)
    la.add_argument("--must-hold", required=True)
    ra = sub.add_parser("read-account")
    ra.add_argument("--project", required=True)
    ra.add_argument("--email", required=True)
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
    args = ap.parse_args(argv)
    if args.cmd == "numbers":
        sleep = sleep_seconds()
        print(TRIES, int(sleep) if sleep == int(sleep) else sleep)
        return 0
    if args.cmd == "list-accounts":
        print(json.dumps(list_accounts(args.project, args.must_hold)))
        return 0
    if args.cmd == "read-account":
        if not command:
            ap.error("read-account needs a command after --")
        verdict, out, text = read_account(command, args.project, args.email)
        sys.stdout.write(out)
        sys.stdout.flush()
        if text.strip():
            say(text.rstrip("\n"))
        return {"ok": 0, "missing": 4}.get(verdict, 1)
    if not args.fors:
        ap.error("run needs at least one --for")
    if "W2" in args.fors and not args.member:
        ap.error("--for W2 needs --member")
    if not command:
        ap.error("run needs a command after --")
    return run_waiting(set(args.fors), args.email, args.member, command, args.gone_ok)


if __name__ == "__main__":
    sys.exit(main())
