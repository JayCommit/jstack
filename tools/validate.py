"""Check source packages and case definitions, without running models or scripts."""

import argparse
from pathlib import Path

from skillset import ROOT, validate_repository


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    parser.add_argument("--require-skills", action="store_true", help="fail an empty library")
    args = parser.parse_args()
    count, errors = validate_repository(args.root.resolve(), args.require_skills)
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        print(f"Failed: {len(errors)} structural issue(s) across {count} skill folder(s).")
        return 1
    print(f"Structural checks passed: {count} skill package(s).")
    if count == 0:
        print("Foundation only: no skill behavior or runtime compatibility has been tested.")
    else:
        print("Behavioral evidence and release gates require separate review; see docs/EVALUATION.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
