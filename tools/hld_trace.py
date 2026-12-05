#!/usr/bin/env python3
"""Bind independent request-versus-delivery review to the exact HLD and rubric."""
import argparse
import hashlib
import re
from pathlib import Path

from hld_eval import EvalError, get_case, read_json, write_json

ROW = re.compile(r"^\|\s*`?([A-Z]{2,5}-[0-9]{2})`?\s*\|\s*([^|]+)\|\s*(.*)$")
STATUSES = {"met", "partial", "missed", "blocked"}
LEVELS = {"source", "local-test", "provider-plan", "live-probe", "none"}
ARMS = ("baseline", "assisted")


def request_rows(hld):
    rows = {}
    for line in hld.decode("utf-8").splitlines():
        match = ROW.fullmatch(line.strip())
        if match:
            identifier, requirement, remainder = match.groups()
            if identifier in rows:
                raise EvalError(f"Duplicate HLD requirement ID: {identifier}")
            if not requirement.strip() or not remainder.strip(" |"):
                raise EvalError(f"Missing requirement or expected evidence: {identifier}")
            rows[identifier] = {"requested": requirement.strip(), "expected_evidence": remainder.strip(" |")}
    if not 3 <= len(rows) <= 24:
        raise EvalError("Expected 3–24 stable requirement rows in the HLD")
    return rows


def identity(case, hld, rubric):
    return {"case": case["id"], "hld_sha256": hashlib.sha256(hld).hexdigest(), "rubric_sha256": rubric}


def template(case, hld, rubric):
    row = {"status": "", "evidence_level": "", "delivered": "", "remaining": ""}
    return {**identity(case, hld, rubric), "reviewer": "", "versions_requested": "",
            "versions_delivered": {arm: "" for arm in ARMS},
            "artifact_manifest_sha256": {arm: "" for arm in ARMS},
            "requirements": {identifier: {arm: dict(row) for arm in ARMS}
                             for identifier in request_rows(hld)}}


def report(case, hld, rubric, review):
    matching = identity(case, hld, rubric)
    if any(review.get(key) != value for key, value in matching.items()):
        raise EvalError("Review must match the exact HLD and rubric")
    def present(value):
        return isinstance(value, str) and 0 < len(value.strip()) <= 3000
    if not present(review.get("reviewer")) or not present(review.get("versions_requested")):
        raise EvalError("Review requires a reviewer and requested versions")
    versions = review.get("versions_delivered")
    if not isinstance(versions, dict) or set(versions) != set(ARMS) or not all(map(present, versions.values())):
        raise EvalError("Record delivered versions for both arms")
    manifests = review.get("artifact_manifest_sha256")
    if (not isinstance(manifests, dict) or set(manifests) != set(ARMS)
            or not all(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)
                       for value in manifests.values())):
        raise EvalError("Record the reviewed artifact manifest digest for both arms")
    requests = request_rows(hld)
    data = review.get("requirements")
    if not isinstance(data, dict) or set(data) != set(requests):
        raise EvalError("Review must cover every HLD requirement exactly once")
    counts = {arm: dict.fromkeys(sorted(STATUSES), 0) for arm in ARMS}
    for identifier, values in data.items():
        if not isinstance(values, dict) or set(values) != set(ARMS):
            raise EvalError(f"Record both arms for {identifier}")
        for arm, row in values.items():
            if not isinstance(row, dict) or set(row) != {"status", "evidence_level", "delivered", "remaining"}:
                raise EvalError(f"Unsupported fields for {identifier}/{arm}")
            status, level = row["status"], row["evidence_level"]
            if (not isinstance(status, str) or status not in STATUSES or not isinstance(level, str)
                    or level not in LEVELS or not present(row["delivered"]) or not present(row["remaining"])):
                raise EvalError(f"Provide evidence and next step for {identifier}/{arm}")
            if status == "met" and level == "none":
                raise EvalError(f"Cannot mark an unmet evidence requirement as met: {identifier}/{arm}")
            counts[arm][status] += 1
    return {**matching, "reviewer": review["reviewer"], "versions_requested": review["versions_requested"],
            "versions_delivered": versions, "artifact_manifest_sha256": manifests,
            "requirement_counts_not_plan_grades": counts,
            "requirements": {k: v | data[k] for k, v in requests.items()},
            "provider_plan_verified_by_this_tool": False, "deployment_verified_by_this_tool": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("--review", type=Path, help="completed review; omit to create template")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        case, hld, rubric = get_case(args.case)
        result = (report(case, hld, rubric, read_json(args.review, 512 * 1024)[0])
                  if args.review else template(case, hld, rubric))
        write_json(args.out, result)
    except (EvalError, OSError, UnicodeError) as error:
        parser.exit(2, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
