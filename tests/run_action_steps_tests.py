"""Harness check for tests/action_steps.py `job_steps`: a job's own steps stay, and each step that
`uses:` one of this repository's composite actions is replaced IN PLACE by that action's steps.

Cases: a job that is a thin wrapper (only the action), a job that mixes own steps with an own
action (both must come back, in order), a job that `uses:` a third-party action (left alone), and a
job with two own-action steps (each expanded where it stood).

Run: .venv/bin/python tests/run_action_steps_tests.py
"""

import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from action_steps import ACTIONS, action_steps, job_steps  # noqa: E402

REF = "Just-Git-Dev/reusable-workflows/actions/{}@v0.0.0"
CASES = 0
FAILURES = []


def check(label, ok, detail=""):
    global CASES
    CASES += 1
    if not ok:
        FAILURES.append(label)
    print(f"{'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f"  {detail}"))


def own_actions(n):
    """The first `n` own actions that have at least one step (names only, sorted: deterministic)."""
    names = sorted(p.parent.name for p in ACTIONS.glob("*/action.yml"))
    names = [x for x in names if action_steps(x)]
    assert len(names) >= n, f"need {n} own actions, found {len(names)}"
    return names[:n]


def steps_of(tmp, steps):
    wf = Path(tmp) / "wf.yml"
    wf.write_text(yaml.safe_dump({"jobs": {"j": {"runs-on": "ubuntu-latest", "steps": steps}}},
                                 sort_keys=False))
    return job_steps(wf, "j")


def names(steps):
    return [s.get("name") for s in steps]


def main():
    a, b = own_actions(2)
    a_names = names(action_steps(a))
    b_names = names(action_steps(b))
    with tempfile.TemporaryDirectory() as tmp:
        got = steps_of(tmp, [{"uses": REF.format(a)}])
        check("wrapper job yields exactly the action's steps", names(got) == a_names,
              f"{names(got)} != {a_names}")

        got = steps_of(tmp, [{"name": "before", "run": "echo 1"},
                             {"uses": REF.format(a)},
                             {"name": "after", "run": "echo 2"}])
        check("mixed job yields own steps and the action's, in order",
              names(got) == ["before"] + a_names + ["after"], f"{names(got)}")

        got = steps_of(tmp, [{"name": "before", "run": "echo 1"},
                             {"name": "third party", "uses": "actions/checkout@" + "0" * 40},
                             {"name": "after", "run": "echo 2"}])
        check("third-party uses: is left in place, nothing expanded",
              names(got) == ["before", "third party", "after"], f"{names(got)}")

        got = steps_of(tmp, [{"name": "s1", "run": "echo 1"}, {"uses": REF.format(a)},
                             {"name": "s2", "run": "echo 2"}, {"uses": REF.format(b)},
                             {"name": "s3", "run": "echo 3"}])
        check("two own actions are each expanded where they stood",
              names(got) == ["s1"] + a_names + ["s2"] + b_names + ["s3"], f"{names(got)}")

    print(f"\n{CASES} cases ran, {len(FAILURES)} failed")
    return 1 if FAILURES or CASES == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
