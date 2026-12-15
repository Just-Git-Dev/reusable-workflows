"""Prevention check for the Kubernetes rollout wait: every command in this repository that changes a
Kubernetes workload is allowed only in one named function of the action `actions/roll-k8s-workload`
(or carries a waiver here), so no deploy path can change a workload and finish without the wait.

Commands are found by position, not by text. The shell lexer of `scripts/command_calls.py` returns
the words of every command; a `kubectl`/`helm` counts only as a command word (after an optional
leading `timeout ...`, `exec` or an array expansion). Words inside a quoted string, an `echo` or a
here-document are message text. Here-document bodies are removed before lexing. Today's Helm
bodies are `set -- helm upgrade ...` then `"$@"`: the lexer returns those as kind `set`, so both
forms are read.

Read-only verbs are an allow-list; anything else is a change. `helm rollback`, `helm uninstall` and
`kubectl rollout undo` are allowed nowhere. While the action does not exist its checks FAIL.

Run: .venv/bin/python tests/run_k8s_wait_coverage_tests.py
"""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from command_calls import _Lexer, assemble  # noqa: E402

ACTION = "roll-k8s-workload"
ACTION_DIR = ROOT / "actions" / ACTION
# Built from parts: a literal `uses: <repo>/actions/...@` in a test trips the pin-coverage check.
USES_PREFIX = "Just-Git-Dev/" + "reusable-workflows/actions/" + ACTION + "@"

# (file in the action, function, command): each exactly one call-site command.
ALLOWED = [
    ("roll-kubectl.sh", "change_workload", "kubectl set image"),
    ("roll-kubectl.sh", "change_workload", "kubectl set env"),
    ("roll-kubectl.sh", "undo_change", "kubectl patch"),
    ("roll-kubectl.sh", "stamp_commit", "kubectl annotate"),
    ("roll-helm.sh", "upgrade_release", "helm upgrade"),
]
NEVER = ("helm rollback", "helm uninstall", "kubectl rollout undo")

WAIVER_REASONS = ("not-a-workload",)
# (workflow file, step name, command, reason). A waiver that matches nothing fails.
WAIVERS = [
    ("manage-config-secrets.yml", "Apply ConfigMap", "kubectl apply", "not-a-workload"),
    ("manage-config-secrets.yml", "Materialize secrets", "kubectl apply", "not-a-workload"),
]

KUBECTL_READ = {"get", "describe", "logs", "events", "auth", "version", "config"}
KUBECTL_ROLLOUT_READ = {"status", "history"}
HELM_READ = {"status", "history", "version"}
KUBECTL_VALUE_FLAGS = {"-n", "--namespace", "--context", "--cluster", "--user", "--kubeconfig",
                       "--token", "--server", "-s"}
HELM_VALUE_FLAGS = {"-n", "--namespace", "--kube-context", "--kubeconfig", "--kube-token",
                    "--kube-apiserver"}
TIMEOUT_VALUE_FLAGS = {"-s", "--signal", "-k", "--kill-after"}
ARRAY_WORD = re.compile(r"""^["']?\$\{\w+\[[@*]\]""")
HEREDOC = re.compile(r"""<<-?\s*(['"]?)([A-Za-z_][\w.-]*)\1""")

CASES = 0
FAILURES = []


def check(label, ok, detail=""):
    global CASES
    CASES += 1
    if not ok:
        FAILURES.append(label)
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f"  {detail}"))


def strip_heredocs(text):
    """Drop here-document bodies, and their `<<TAG` markers, so the lexer never reads message text."""
    out, tag, strip = [], None, False
    for line in text.split("\n"):
        if tag is not None:
            if (line.lstrip("\t") if strip else line).rstrip("\r") == tag:
                tag = None
            continue
        m = HEREDOC.search(line)
        if m and "<<<" not in line:
            tag, strip = m.group(2), "<<-" in line
            line = HEREDOC.sub("", line)
        out.append(line)
    return "\n".join(out)


def command_words(words):
    """The words from the real command word on: skip `timeout ...`, `exec`, array expansions."""
    i = 0
    while i < len(words):
        w = words[i]
        if w.val == "exec" or ARRAY_WORD.match(w.raw):
            i += 1
        elif w.val == "timeout":
            i += 1
            while i < len(words) and words[i].val.startswith("-"):
                i += 2 if words[i].val in TIMEOUT_VALUE_FLAGS else 1
            i += 1  # the duration
        else:
            break
    return words[i:]


def classify(words):
    """(name, is_change) of a kubectl/helm command from its words, or None for any other command."""
    vals = [w.val for w in words]
    if not vals or vals[0] not in ("kubectl", "helm"):
        return None
    tool, flags = vals[0], (KUBECTL_VALUE_FLAGS if vals[0] == "kubectl" else HELM_VALUE_FLAGS)
    rest, i = [], 1
    while i < len(vals):
        v = vals[i]
        if v.startswith("-"):
            i += 2 if v in flags else 1
        else:
            rest.append(v)
            i += 1
    verb = rest[0] if rest else ""
    sub = rest[1] if len(rest) > 1 else ""
    name = f"{tool} {verb}"
    if tool == "kubectl" and verb in ("set", "rollout"):
        name += f" {sub}"
    if "--dry-run=client" in vals:
        return name, False
    if tool == "kubectl":
        read = verb in KUBECTL_READ or (verb == "rollout" and sub in KUBECTL_ROLLOUT_READ)
    else:
        read = verb in HELM_READ
    return name, not read


def commands(text, label):
    """Every kubectl/helm command in a shell body: (name, is_change, func, line)."""
    out = []
    for c in assemble(_Lexer(strip_heredocs(text)).run().items, label):
        if c.kind == "cmd":
            words = c.words
        elif c.kind == "set":
            words = c.value  # `set -- helm upgrade ...` then `"$@"`
        else:
            continue
        got = classify(command_words(list(words)))
        if got:
            out.append((got[0], got[1], c.func, c.line))
    return out


def collect():
    """Every run body: (file label, step name, text). Workflow and action steps, then action scripts."""
    bodies = {"workflows": 0, "action_files": 0, "list": []}
    for p in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        bodies["workflows"] += 1
        doc = yaml.safe_load(p.read_text())
        for job in (doc.get("jobs") or {}).values():
            for st in job.get("steps") or []:
                if "run" in st:
                    bodies["list"].append((p.name, st.get("name", ""), st["run"], False))
    for p in sorted((ROOT / "actions").glob("*/action.yml")):
        bodies["action_files"] += 1
        doc = yaml.safe_load(p.read_text())
        for st in doc["runs"].get("steps") or []:
            if "run" in st:
                bodies["list"].append((f"actions/{p.parent.name}/action.yml", st.get("name", ""), st["run"], True))
    for p in sorted((ROOT / "actions").glob("**/*.sh")):
        bodies["action_files"] += 1
        rel = str(p.relative_to(ROOT))
        bodies["list"].append((rel, "", p.read_text(), True))
    return bodies


def scan(bodies, waivers):
    """Walk every body. Returns (K, C, V, unwaived, matched_waivers, by_action_file)."""
    k = c = v = 0
    unwaived, matched, in_action = [], set(), {}
    for label, step, text, _is_action in bodies:
        for name, change, func, line in commands(text, label):
            k += 1
            if not change:
                continue
            c += 1
            if label.startswith("actions/" + ACTION + "/"):
                in_action.setdefault(Path(label).name, []).append((name, func, line))
                continue
            hit = [i for i, w in enumerate(waivers)
                   if w[0] == label and w[1] == step and w[2] == name and name not in NEVER]
            if hit:
                v += 1
                matched.update(hit)
            else:
                unwaived.append((label, step, name, line))
    return k, c, v, unwaived, matched, in_action


def self_checks():
    def names(body):
        return [(n, ch) for n, ch, _f, _l in commands(body, "synthetic")]

    check("self: a body with `kubectl set image` is flagged",
          names('kubectl set image "deploy/x" "x=img" --namespace ns') == [("kubectl set image", True)])
    check("self: `timeout -s INT 5 helm upgrade x y` is flagged as `helm upgrade`",
          names("timeout -s INT 5 helm upgrade x y") == [("helm upgrade", True)])
    check('self: `echo "run: helm rollback x 3"` is not flagged',
          names('echo "run: helm rollback x 3"') == [])
    check("self: a printed recovery command in a quoted message is not flagged",
          names('printf "%s\\n" "kubectl -n ns set image deploy/x x=img"') == [])
    check("self: a Helm command in the `set --` form is flagged",
          names('set -- helm upgrade --install "$R" "$C" \\\n  --namespace "$NS"\n"$@"')
          == [("helm upgrade", True)])
    check("self: here-document text is not flagged (plain and quoted tags)",
          names("cat <<EOF\nkubectl set image x\nhelm upgrade a b\nEOF\n"
                "cat <<'END' > f\nkubectl patch x\nEND\n") == [])
    check("self: a command after the here-document is still found",
          names("cat <<EOF\ntext\nEOF\nkubectl patch deploy/x -p '{}'") == [("kubectl patch", True)])
    check("self: `exec helm upgrade` is flagged",
          names("exec helm upgrade x y") == [("helm upgrade", True)])
    check("self: an array expansion before the command word is skipped",
          names('${LIMIT[@]+"${LIMIT[@]}"} kubectl set env deploy/x A=b') == [("kubectl set env", True)])
    check("self: a command after `then` and after `&&` is flagged",
          names("if x; then\n  kubectl annotate deploy/x a=b\nfi\ny && kubectl patch d/x -p z")
          == [("kubectl annotate", True), ("kubectl patch", True)])
    check("self: `kubectl rollout undo` is a change, `rollout status` is not",
          names("kubectl rollout undo deploy/x\nkubectl rollout status deploy/x --timeout=5s")
          == [("kubectl rollout undo", True), ("kubectl rollout status", False)])
    check("self: get/describe/helm status/history are read-only",
          names("kubectl get pods\nkubectl describe pod x\nhelm status r\nhelm history r")
          == [("kubectl get", False), ("kubectl describe", False), ("helm status", False),
              ("helm history", False)])
    check("self: `kubectl create ... --dry-run=client` is read-only",
          names("kubectl create configmap x --dry-run=client -o yaml > f") == [("kubectl create", False)])
    check("self: a global flag before the verb does not hide it",
          names("kubectl -n ns --context c set image d/x x=i") == [("kubectl set image", True)])
    check("self: the enclosing function of a command is reported",
          [(n, f) for n, _c, f, _l in commands("f() {\n  kubectl patch d/x -p z\n}\nf", "s")]
          == [("kubectl patch", "f")])
    k, c, v, unwaived, matched, _ = scan(
        [("a.yml", "S", "kubectl apply -f x", False)], [("a.yml", "S", "kubectl apply", "not-a-workload")])
    check("self: a waiver matching its file, step and command waives it",
          (k, c, v, unwaived, matched) == (1, 1, 1, [], {0}))
    k, c, v, unwaived, matched, _ = scan(
        [("a.yml", "S", "kubectl apply -f x", False)], [("a.yml", "Other", "kubectl apply", "not-a-workload")])
    check("self: a waiver for another step does not waive, and is reported unmatched",
          len(unwaived) == 1 and matched == set())
    k, c, v, unwaived, matched, _ = scan(
        [("a.yml", "S", "helm rollback r 3", False)], [("a.yml", "S", "helm rollback", "not-a-workload")])
    check("self: `helm rollback` cannot be waived", len(unwaived) == 1 and v == 0)
    check("self: every waiver reason is in the closed set",
          all(w[3] in WAIVER_REASONS for w in WAIVERS))


def func_calls(text, label):
    """Calls to shell functions in a script: {function name: [(calling function, line)]}."""
    out = {}
    for c in assemble(_Lexer(strip_heredocs(text)).run().items, label):
        words = command_words(list(c.words)) if c.kind == "cmd" else []
        if words:
            out.setdefault(words[0].val, []).append((c.func, c.line))
    return out


def func_body(text, name):
    """Lines of `name() { ... }` up to the closing brace at column 0, or None."""
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if re.match(rf"^(function\s+)?{re.escape(name)}\s*\(\)\s*\{{", ln):
            for j in range(i + 1, len(lines)):
                if lines[j] == "}":
                    return "\n".join(lines[i:j + 1])
    return None


def action_checks(in_action):
    """The checks on the action's own files. They fail, never skip, while the action is missing."""
    missing = f"{ACTION_DIR.relative_to(ROOT)}/action.yml does not exist yet"
    check("action: actions/roll-k8s-workload/action.yml exists", (ACTION_DIR / "action.yml").exists(), missing)
    for fname in sorted({a[0] for a in ALLOWED}):
        p = ACTION_DIR / fname
        check(f"action: {fname} exists", p.exists(), f"{p.relative_to(ROOT)} does not exist yet")

    # Each changing command is allowed in one named function, exactly once.
    for fname, func, cmd in ALLOWED:
        found = [x for x in in_action.get(fname, []) if x[0] == cmd and x[1] == func]
        check(f"action: {fname} `{cmd}` appears exactly once, in {func}()", len(found) == 1,
              f"found {len(found)} (file {'present' if (ACTION_DIR / fname).exists() else 'missing'})")
    allowed = {(a[0], a[1], a[2]) for a in ALLOWED}
    stray = [(f, n, fn, ln) for f, items in sorted(in_action.items()) for n, fn, ln in items
             if (f, fn, n) not in allowed]
    check("action: no other changing command anywhere in the action (lib.sh, validate.sh, ...)",
          not stray, f"{stray[:5]}")
    allowed_n = {}
    for fname, func, cmd in ALLOWED:
        allowed_n[(fname, func, cmd)] = allowed_n.get((fname, func, cmd), 0) + 1
    over = {k: sum(1 for n, fn, _l in in_action.get(k[0], []) if (n, fn) == (k[2], k[1])) for k in allowed_n}
    check("action: no allowed command is repeated", all(n <= 1 for n in over.values()), f"{over}")
    for never in NEVER:
        n = sum(1 for items in in_action.values() for x in items if x[0] == never)
        check(f"action: `{never}` is allowed nowhere as a command", n == 0, f"found {n}")

    # Order and call sites on main, by function call.
    kp = ACTION_DIR / "roll-kubectl.sh"
    if not kp.exists():
        for label in ("main calls change_workload exactly once", "wait_rollout has exactly two call sites",
                      "undo_change and stamp_commit are called once each, after decide",
                      "the first wait_rollout is after change_workload, the second after undo_change"):
            check(f"action: roll-kubectl.sh {label}", False, f"{kp.relative_to(ROOT)} does not exist yet")
    else:
        text = kp.read_text()
        calls = func_calls(text, "roll-kubectl.sh")
        defined = {n for n in ("main", "decide", "change_workload", "wait_rollout", "undo_change",
                               "stamp_commit") if func_body(text, n)}
        for n in ("main", "decide", "change_workload", "wait_rollout", "undo_change", "stamp_commit"):
            check(f"action: roll-kubectl.sh defines {n}()", n in defined, "no such function")

        def sites(n):
            return [(f, ln) for f, ln in calls.get(n, []) if f != n]
        for n in ("change_workload", "undo_change", "stamp_commit"):
            s = sites(n)
            check(f"action: roll-kubectl.sh calls {n} from exactly one place, in main",
                  len(s) == 1 and s[0][0] == "main", f"call sites: {s}")
        w = sites("wait_rollout")
        check("action: roll-kubectl.sh calls wait_rollout from exactly two places", len(w) == 2, f"call sites: {w}")
        pos = {n: (sites(n) or [(None, None)])[0][1] for n in ("decide", "change_workload", "undo_change",
                                                              "stamp_commit")}
        check("action: roll-kubectl.sh calls decide from main", any(f == "main" for f, _ in sites("decide")),
              f"call sites: {sites('decide')}")
        ok = all(isinstance(v, int) for v in pos.values())
        check("action: change_workload is called before the first wait_rollout",
              ok and len(w) >= 1 and pos["change_workload"] < min(ln for _f, ln in w), f"{pos} {w}")
        check("action: the second wait_rollout is after undo_change",
              ok and len(w) == 2 and pos["undo_change"] < max(ln for _f, ln in w), f"{pos} {w}")
        check("action: undo_change and stamp_commit are called after decide",
              ok and pos["decide"] is not None and pos["decide"] < pos["undo_change"]
              and pos["decide"] < pos["stamp_commit"], f"{pos}")

    hp = ACTION_DIR / "roll-helm.sh"
    if not hp.exists():
        check("action: roll-helm.sh upgrade_release contains the token --wait", False,
              f"{hp.relative_to(ROOT)} does not exist yet")
    else:
        body = func_body(hp.read_text(), "upgrade_release")
        check("action: roll-helm.sh upgrade_release contains the token --wait",
              bool(body) and "--wait" in body, "upgrade_release() missing or has no --wait")
    for fname in ("roll-kubectl.sh", "roll-helm.sh"):
        p = ACTION_DIR / fname
        if not p.exists():
            check(f"action: {fname} contains no trap", False, f"{p.relative_to(ROOT)} does not exist yet")
        else:
            traps = [c for c in assemble(_Lexer(strip_heredocs(p.read_text())).run().items, fname)
                     if c.kind == "cmd" and command_words(list(c.words)) and command_words(list(c.words))[0].val == "trap"]
            check(f"action: {fname} contains no trap", not traps, f"{len(traps)} trap command(s)")


def continue_on_error_checks():
    """No step that calls the action, and no step inside it, may carry `continue-on-error`."""
    callers = bad = 0
    for p in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        doc = yaml.safe_load(p.read_text())
        for job in (doc.get("jobs") or {}).values():
            for st in job.get("steps") or []:
                if str(st.get("uses", "")).startswith(USES_PREFIX):
                    callers += 1
                    if "continue-on-error" in st:
                        bad += 1
                        print(f"     {p.name}: step {st.get('name')!r} has continue-on-error")
    check("steps that call the action carry no continue-on-error", bad == 0, f"{bad} of {callers}")
    ap = ACTION_DIR / "action.yml"
    if not ap.exists():
        check("steps inside the action carry no continue-on-error", False,
              f"{ap.relative_to(ROOT)} does not exist yet")
    else:
        steps = yaml.safe_load(ap.read_text())["runs"].get("steps") or []
        check("steps inside the action carry no continue-on-error",
              bool(steps) and not any("continue-on-error" in s for s in steps), f"{len(steps)} steps")


def main():
    self_checks()
    data = collect()
    k, c, v, unwaived, matched, in_action = scan(
        [(a, b, t, i) for a, b, t, i in data["list"]], WAIVERS)
    print(f"examined {data['workflows']} workflows, {data['action_files']} action files, "
          f"{len(data['list'])} bodies; {k} commands, {c} changing, {v} waived")
    for label, n in (("workflows", data["workflows"]), ("action files", data["action_files"]),
                     ("bodies", len(data["list"])), ("commands", k), ("changing commands", c),
                     ("waived commands", v)):
        check(f"count: {label} examined is not zero", n > 0, "0 examined")

    for label, step, name, line in unwaived:
        print(f"     unwaived: {label}:{line} step {step!r}: {name}")
    kube = [u for u in unwaived if u[2].startswith("kubectl")]
    helm = [u for u in unwaived if u[2].startswith("helm")]
    check("no unwaived kubectl change outside the action", not kube,
          f"{len(kube)} kubectl changes in {sorted({u[0] for u in kube})}")
    check("no unwaived `helm upgrade` outside the action", not helm,
          f"{len(helm)} helm commands in {sorted({u[0] for u in helm})}")
    for i, w in enumerate(WAIVERS):
        check(f"waiver {w[0]} / {w[1]!r} / {w[2]} matches a command", i in matched, "matches nothing")

    action_checks(in_action)
    continue_on_error_checks()
    print(f"\n{CASES} cases, {len(FAILURES)} failed")
    sys.exit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
