#!/usr/bin/env python3
"""No unpinned `uses:` may be waived: report zizmor `unpinned-uses` findings that an ignore hides.

`make zizmor` already fails on a `uses:` that is not a full commit SHA, but it honours
`# zizmor: ignore[unpinned-uses]` comments and ignores in zizmor.yml. In a composite action no other
check here catches such a waived tag. This runs zizmor with `--no-ignores` and fails on every
`unpinned-uses` finding, hidden or not. Waivers of other rules are not affected.

A positive control runs first: a waived tag in tests/fixtures/zizmor-pin-waivers/ must be reported.
If it is not, the gate is inactive and this exits 1, never "no findings".

Usage:  python3 scripts/zizmor_pin_waivers.py [--root DIR]
Exit:   0 clean, 1 findings or inactive control, 2 zizmor could not run.
"""
import argparse
import sys
from pathlib import Path

from zizmor_excessive_permissions import count_inputs, run_zizmor, where

RULE = "unpinned-uses"
CONTROL = Path("tests/fixtures/zizmor-pin-waivers/waived-tag/action.yml")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    root = Path(ap.parse_args().root).resolve()

    if not (root / CONTROL).is_file():
        print(f"{RULE}: control fixture {CONTROL} is missing")
        return 1
    hits, examined = run_zizmor([str(CONTROL)], root, rule=RULE, no_ignores=True)
    if examined != 1 or not hits:
        print(f"{RULE}: the gate is INACTIVE: positive control not reported "
              f"(examined {examined}, reported {len(hits)})")
        return 1

    hits, examined = run_zizmor([".github/workflows", "actions"], root, rule=RULE, no_ignores=True)
    found = count_inputs(root)
    if examined == 0 or examined != found:
        print(f"{RULE}: zizmor examined {examined} files but {found} workflow and action files exist; "
              "refusing to call that clean")
        return 1
    for f in hits:
        print(f"  {where(f)}")
    if hits:
        print(f"{RULE}: pin these to a full commit SHA; an ignore comment does not waive this rule here")
    print(f"{RULE} (ignores not honoured): examined {examined} files, {len(hits)} findings; "
          "positive control reported")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
