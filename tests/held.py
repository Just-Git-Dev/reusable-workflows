"""Strict "held red" marker for a test that cannot pass until a LATER unit lands.

A held test is run every time, counted and listed by name, so a red that is waiting for its
unit cannot hide a new failure. Three rules, all mechanical:

  * A held test that FAILS on its assertion is reported `held <name> (red until <unit>)` and is
    counted as held, not failed.
  * A held test that PASSES is a FAILURE: the unit that turned it green must remove the marker
    in the same PR.
  * A marker naming a unit that is not in OPEN_UNITS is a FAILURE. The unit that turns its tests
    green takes its own name out of OPEN_UNITS in the same PR, so once the tuple is empty no
    held marker can exist.

A crash or any error other than the assertion is never "held": an exception raised by the test
body propagates out of the harness as it does for any other test.

`record()` is harness-agnostic: each harness's `check()` calls it with its own failure and held
lists, so the `check(name, cond, detail="", held=None)` signature is the same everywhere.
"""

OPEN_UNITS = ("group-0", "I4")


def record(name, cond, detail, held, failures, helds, emit=print, open_units=OPEN_UNITS):
    """Judge one check. Appends to `failures` (a name) or `helds` (a (name, unit) pair).

    `open_units` defaults to OPEN_UNITS; a self-check passes its own tuple so it does not
    depend on which real units are still open."""
    if held is None:
        if cond:
            emit(f"  ok   {name}")
        else:
            emit(f"  FAIL {name} {detail}")
            failures.append(name)
        return
    if held not in open_units:
        emit(f"  FAIL {name} held until '{held}', which is not an open unit {tuple(open_units)}: remove the marker")
        failures.append(name)
    elif cond:
        emit(f"  FAIL {name} passes but is held until {held}: remove the marker")
        failures.append(name)
    else:
        emit(f"  held {name} (red until {held})")
        helds.append((name, held))


def held(unit):
    """Decorator for a function-style test (`run_ci_make_tests.py`): red until `unit`."""
    def mark(fn):
        fn.held_until = unit
        return fn
    return mark


def run_test(name, fn, failures, helds, emit=print, open_units=OPEN_UNITS):
    """Run one function-style test. An AssertionError is the red assertion; any other
    exception propagates (a crash is never held). An unmarked test is judged as usual."""
    unit = getattr(fn, "held_until", None)
    try:
        fn()
        cond, detail = True, ""
    except AssertionError as e:
        cond, detail = False, f": {e}" if str(e) else ""
    if unit is None:
        emit(f"  ok   {name}" if cond else f"  FAIL {name}{detail}")
        if not cond:
            failures.append(name)
        return
    record(name, cond, detail, unit, failures, helds, emit=emit, open_units=open_units)


def summary_suffix(helds):
    """`, H held red` when something is held; empty (summary unchanged byte for byte) at 0."""
    return f", {len(helds)} held red" if helds else ""


def held_lines(helds):
    """One `HELD: <name> (until <unit>)` line per held test."""
    return [f"HELD: {name} (until {unit})" for name, unit in helds]
