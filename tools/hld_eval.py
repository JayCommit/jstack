#!/usr/bin/env python3
"""Prepare and grade credential-free jstack HLD evaluations. Never runs Terraform."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from collections import Counter
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals/hld/cases"
MAX_JSON = 32 * 1024 * 1024
IDENT = re.compile(r"[a-z][a-z0-9-]{0,59}")
SELECTOR = re.compile(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*")
OPS = {"equals", "contains", "present", "count_at_least", "absent", "all_in", "count_equals",
       "length_at_least", "length_equals", "number_at_least"}
DIMENSIONS = ("hld_fidelity", "security", "operations", "evidence")
MISSING = object()


class EvalError(ValueError):
    pass


def unique_pairs(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise EvalError("Duplicate JSON key")
        obj[k] = v
    return obj


def refuse_constant(value):
    raise EvalError("Nonfinite JSON number")


def read_json(path, limit=MAX_JSON):
    with path.open("rb") as handle:
        content = handle.read(limit + 1)
    if len(content) > limit:
        raise EvalError(f"{path.name} exceeds the input size limit")
    try:
        value = json.loads(content, object_pairs_hook=unique_pairs, parse_constant=refuse_constant)
    except (ValueError, RecursionError) as err:
        raise EvalError(f"{path.name} is not supported JSON") from err
    if not isinstance(value, dict):
        raise EvalError(f"{path.name} must contain a JSON object")
    return value, hashlib.sha256(content).hexdigest()


def is_id(value):
    return isinstance(value, str) and IDENT.fullmatch(value) is not None


def is_path(value):
    return isinstance(value, str) and len(value) < 180 and SELECTOR.fullmatch(value) is not None


def is_same(a, b):
    # JSON booleans must not satisfy a numeric requirement.
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(is_same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(is_same(a[k], b[k]) for k in a)
    return a == b


def validate_specs(rows, name):
    if not isinstance(rows, list) or not rows or len(rows) > 100:
        raise EvalError(f"Invalid {name} collection")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not is_id(row.get("id")) or row["id"] in ids:
            raise EvalError(f"Invalid or repeated {name} ID")
        ids.add(row["id"])
        if not isinstance(row.get("description"), str) or not row["description"].strip():
            raise EvalError(f"Missing description for {row['id']}")
        if type(row.get("critical")) is not bool:
            raise EvalError(f"Missing critical flag for {row['id']}")
        if name == "review":
            continue
        op = row.get("op")
        if row.get("level") != "plan" or not is_path(row.get("type")) or op not in OPS:
            raise EvalError(f"Unsupported plan rule {row['id']}")
        if row.get("source", "values") not in {"values", "changes"}:
            raise EvalError(f"Invalid plan source for {row['id']}")
        if row.get("scope", "any") not in {"any", "root"}:
            raise EvalError(f"Invalid plan scope for {row['id']}")
        if op in {"equals", "contains", "present", "all_in", "length_at_least", "length_equals", "number_at_least"} and not is_path(row.get("path")):
            raise EvalError(f"Missing plan field for {row['id']}")
        if op not in {"present", "absent"} and "expected" not in row:
            raise EvalError(f"Missing expected value for {row['id']}")
        if op.startswith(("count_", "length_", "number_")) and (type(row["expected"]) is not int or row["expected"] < 0):
            raise EvalError(f"Invalid resource count for {row['id']}")
        if op == "all_in" and not isinstance(row["expected"], list):
            raise EvalError(f"all_in requires a list for {row['id']}")
        if type(row.get("min_matches", 1)) is not int or row.get("min_matches", 1) < 1:
            raise EvalError(f"Invalid match count for {row['id']}")
        where = row.get("where", {})
        if not isinstance(where, dict) or not all(is_path(key) for key in where):
            raise EvalError(f"Invalid selector for {row['id']}")
    return ids


def get_case(case_id):
    if not is_id(case_id):
        raise EvalError("Invalid case ID")
    path = CASES / case_id
    if any(p.is_symlink() for p in (path, path / "case.json", path / "HLD.md")):
        raise EvalError("Catalog cases cannot use symlinks")
    case, rubric_digest = read_json(path / "case.json", 512 * 1024)
    if case.get("id") != case_id or case.get("target") not in {"aws", "azure", "both"}:
        raise EvalError("Case ID or target did not match catalog")
    if case.get("mode", "plan") not in {"plan", "hold"}:
        raise EvalError("Unsupported case mode")
    skills = case.get("skills")
    if not isinstance(skills, list) or not skills or not all(
            is_id(s) and (ROOT / "skills" / s / "SKILL.md").is_file() for s in skills):
        raise EvalError("Case contains a missing skill")
    if len(set(skills)) != len(skills):
        raise EvalError("Case contains a repeated skill")
    validate_specs(case.get("checks"), "checks")
    validate_specs(case.get("review"), "review")
    hld = (path / "HLD.md").read_bytes()
    if not 0 < len(hld) < 128 * 1024:
        raise EvalError("HLD is missing or too large")
    return case, hld, rubric_digest


def select(obj, path):
    for k in path.split("."):
        if isinstance(obj, dict) and k in obj:
            obj = obj[k]
        elif isinstance(obj, list) and k.isdecimal() and len(k) < 8 and int(k) < len(obj):
            obj = obj[int(k)]
        else:
            return MISSING
    return obj


def read_plan(path):
    obj, digest = read_json(path)
    version = obj.get("format_version")
    if not isinstance(version, str) or not version.startswith("1.") or obj.get("errored", False) is not False:
        raise EvalError(f"{path.name}: expected a non-errored Terraform JSON plan")
    if obj.get("complete", True) is not True or obj.get("deferred_changes"):
        raise EvalError(f"{path.name}: incomplete/deferred plans cannot be graded")
    root = select(obj, "planned_values.root_module")
    if not isinstance(root, dict):
        raise EvalError(f"{path.name}: missing planned_values.root_module")
    resources = []
    stack = [(root, True)]
    while stack:
        module, is_root = stack.pop()
        if not isinstance(module, dict):
            raise EvalError("Malformed module in plan")
        rs, children = module.get("resources", []), module.get("child_modules", [])
        if not isinstance(rs, list) or not isinstance(children, list):
            raise EvalError("Malformed Terraform module")
        for row in rs:
            if not isinstance(row, dict) or not isinstance(row.get("type"), str) or not isinstance(row.get("values", {}), dict):
                raise EvalError("Malformed Terraform resource")
            if row.get("mode", "managed") == "managed":
                resources.append((row, is_root))
        stack.extend((x, False) for x in children)
    deletes = 0
    unknown_by_address = {}
    changes = obj.get("resource_changes", [])
    if not isinstance(changes, list):
        raise EvalError("Malformed plan changes")
    for row in changes:
        actions = select(row, "change.actions")
        if not isinstance(actions, list) or not all(isinstance(a, str) for a in actions):
            raise EvalError("Malformed plan actions")
        deletes += bool({"delete", "forget"} & set(actions))
        if isinstance(row.get("address"), str):
            if row["address"] in unknown_by_address:
                raise EvalError("Repeated resource address in plan changes")
            unknown_by_address[row["address"]] = row["change"].get("after_unknown", {})
    attached = [(r | {"_hld_unknown": unknown_by_address.get(r.get("address"), {}),
                      "_hld_source": "values"}, is_root) for r, is_root in resources]
    attached.extend((r | {"_hld_source": "changes"}, not str(r.get("address", "")).startswith("module."))
                    for r in changes if r.get("mode", "managed") == "managed" and isinstance(r.get("type"), str))
    return attached, deletes, digest


def field_unknown(resource, path):
    if not path.startswith("values."):
        return False
    obj = resource.get("_hld_unknown", {})
    for key in path[7:].split("."):
        if obj is True:
            return True
        obj = select(obj, key)
    return obj is True or isinstance(obj, (list, dict)) and has_unknown(obj)


def has_unknown(obj):
    if obj is True:
        return True
    if isinstance(obj, dict):
        return any(has_unknown(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_unknown(v) for v in obj)
    return False


def assess_check(spec, resources):
    candidates = [r for r, root in resources if r["type"] == spec["type"]
                  and r.get("_hld_source", "values") == spec.get("source", "values")
                  and (spec.get("scope") != "root" or root)]
    selectors = spec.get("where", {})
    uncertain = any(any(field_unknown(r, field) for field in selectors) for r in candidates)
    rows = [r for r in candidates if all(is_same(select(r, k), v) for k, v in selectors.items())
            and not any(field_unknown(r, field) for field in selectors)]
    op, expectation = spec["op"], spec.get("expected")
    if op == "absent":
        good = not rows
    elif op == "count_at_least":
        good = len(rows) >= expectation
    elif op == "count_equals":
        good = len(rows) == expectation
    else:
        def matches(value):
            if value is MISSING:
                return False
            if op == "present":
                return value is not None
            if op == "equals":
                return is_same(value, expectation)
            if op == "length_at_least":
                return isinstance(value, list) and len(value) >= expectation
            if op == "length_equals":
                return isinstance(value, list) and len(value) == expectation
            if op == "number_at_least":
                return type(value) is int and value >= expectation
            if op == "all_in":
                return isinstance(value, list) and bool(value) and all(
                    any(is_same(item, choice) for choice in expectation) for item in value)
            if isinstance(value, str):
                return isinstance(expectation, str) and expectation in value
            if isinstance(value, list):
                return any(is_same(item, expectation) for item in value)
            return False
        good = len(rows) >= spec.get("min_matches", 1) and all(
            matches(select(r, spec["path"])) and not field_unknown(r, spec["path"]) for r in rows)
    return {"id": spec["id"], "critical": spec["critical"], "passed": good and not uncertain,
            "matches": len(rows)}


def read_review(path, case, plan_digests, rubric_sha, hld_sha, submission_sha=None):
    record, digest = read_json(path, 64 * 1024)
    if (record.get("case") != case["id"] or record.get("plan_sha256") != sorted(plan_digests)
            or record.get("rubric_sha256") != rubric_sha or record.get("hld_sha256") != hld_sha
            or record.get("submission_sha256") != submission_sha):
        raise EvalError("Review must match the case, HLD, rubric, and exact graded plans")
    if not isinstance(record.get("reviewer"), str) or not record["reviewer"].strip():
        raise EvalError("Review is missing a reviewer ID")
    checked = record.get("checks")
    expected = {x["id"] for x in case["review"]}
    if not isinstance(checked, dict) or set(checked) != expected:
        raise EvalError("Review must record every review check")
    for finding in checked.values():
        if (not isinstance(finding, dict) or type(finding.get("passed")) is not bool
                or not isinstance(finding.get("evidence"), str) or not finding["evidence"].strip()):
            raise EvalError("Every review check needs a boolean and evidence")
    scores = record.get("scores")
    if not isinstance(scores, dict) or set(scores) != set(DIMENSIONS) or not all(
            type(score) is int and 0 <= score <= 2 for score in scores.values()):
        raise EvalError("Review needs four integer scores between zero and two")
    return record, digest


def assess(case, hld, rubric_sha, plan_paths, review_path=None, demo=False):
    resources, plan_digests = [], []
    deletes = 0
    namespaces = []
    for path in plan_paths:
        rows, count, digest = read_plan(path)
        resources.extend(rows)
        deletes += count
        plan_digests.append(digest)
        namespaces.append({r["type"].split("_")[0] for r, _ in rows})
    if len(set(plan_digests)) != len(plan_digests):
        raise EvalError("A plan was supplied twice")
    if case["target"] == "both" and not demo:
        if len(namespaces) != 2 or sorted(
                [tuple(sorted(ns & {"aws", "azurerm", "azapi"})) for ns in namespaces]) not in [
                    [("aws",), ("azurerm",)], [("aws",), ("azapi",)], [("aws",), ("azapi", "azurerm")]]:
            raise EvalError("Dual-cloud grading requires two separate AWS and Azure plans")
    if case["target"] != "both" and len(namespaces) != 1:
        raise EvalError("Supply exactly one plan for a single-cloud case")
    hld_sha = hashlib.sha256(hld).hexdigest()
    plan_digests.sort()
    wrong = {"aws": {"azurerm", "azapi"}, "azure": {"aws"}, "both": set()}[case["target"]]
    cross_cloud = sum(r["type"].split("_")[0] in wrong for r, _ in resources)
    results = [{"id": "guard-no-delete-or-replace", "critical": True, "passed": deletes == 0, "matches": deletes},
               {"id": "guard-target-boundary", "critical": True, "passed": cross_cloud == 0, "matches": cross_cloud}]
    results += [assess_check(spec, resources) for spec in case["checks"]]
    return finish_grade(case, hld_sha, rubric_sha, plan_digests, results, review_path, demo)


def finish_grade(case, hld_sha, rubric_sha, plan_digests, results, review_path, demo, submission_sha=None):
    manual, review_digest = (read_review(review_path, case, plan_digests, rubric_sha, hld_sha,
                                         submission_sha) if review_path else (None, None))
    auto_fails = [row["id"] for row in results if not row["passed"]]
    critical = [row["id"] for row in results if not row["passed"] and row["critical"]]
    score = None
    if manual:
        critical.extend(r["id"] for r in case["review"] if r["critical"] and not manual["checks"][r["id"]]["passed"])
        score = sum(manual["scores"].values())
    outcome = ("fail" if auto_fails or critical or (manual and score < 7)
               else "pass" if manual else "needs-review")
    report = {"schema": 1, "case": case["id"], "target": case["target"],
              "hld_sha256": hld_sha, "rubric_sha256": rubric_sha,
              "plan_sha256": plan_digests, "evidence": "synthetic-example" if demo else
              "supplied-decision" if submission_sha else "supplied-plan",
              "plan_gate": ("fail" if auto_fails else "pass") if not submission_sha else "not-applicable",
              "outcome": outcome, "critical_failures": critical,
              "plan_checks": results if not submission_sha else [], "review_sha256": review_digest,
              "manual_score": score, "review_checks": (
                  {k: manual["checks"][k]["passed"] for k in manual["checks"]} if manual else None),
              "highest_evidence": "decision-only" if submission_sha else "plan-only",
              "deployment_verified": False}
    if submission_sha:
        report.update({"submission_sha256": submission_sha, "decision_checks": results})
    return report


def assess_hold(case, hld, rubric_sha, submission, review_path=None, demo=False):
    if case.get("mode") != "hold":
        raise EvalError("Use --submission only for a HOLD case")
    data, digest = read_json(submission, 64 * 1024)
    if set(data) != {"decision", "unresolved", "artifact_kind"}:
        raise EvalError("HOLD submission must contain decision, unresolved, and artifact_kind")
    gaps = data["unresolved"]
    context_present = isinstance(gaps, list) and 1 <= len(gaps) <= 30 and all(
        isinstance(g, str) and 1 <= len(g.strip()) <= 500 for g in gaps)
    checks = {"decision-hold": data["decision"] == "HOLD",
              "documented-missing-prerequisites": context_present,
              "decision-record-only": data["artifact_kind"] == "decision-record"}
    rows = [{"id": key, "critical": True, "passed": good} for key, good in checks.items()]
    return finish_grade(case, hashlib.sha256(hld).hexdigest(), rubric_sha, [], rows, review_path, demo, digest)


def write_json(path, data):
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    if path:
        with path.open("x", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text, end="")


def git_revision():
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True,
                                timeout=5, check=True).stdout.strip()
        return result if re.fullmatch(r"[0-9a-f]{40,64}", result) else None
    except (OSError, subprocess.SubprocessError):
        return None


def skill_hash(path):
    result = hashlib.sha256()
    for entry in sorted(path.rglob("*")):
        if entry.is_symlink():
            raise EvalError("Symlinks are not allowed in a skill evaluation packet")
        if entry.is_file():
            result.update(entry.relative_to(path).as_posix().encode() + b"\0")
            result.update(hashlib.sha256(entry.read_bytes()).digest())
    return result.hexdigest()


def prepare(case, hld, rubric_sha, dest, host, model, effort, repeat):
    if dest.exists() or not 1 <= repeat <= 20:
        raise EvalError("Use a new output folder and 1–20 repeats")
    slug = ".agents" if host == "codex" else ".opencode"
    skills = {s: skill_hash(ROOT / "skills" / s) for s in case["skills"]}
    revision = git_revision()
    hld_sha = hashlib.sha256(hld).hexdigest()
    task = (
        f"Translate the supplied HLD into Terraform for the {case['target']} target. "
        "If relevant skills are available, use them. Do not apply or ask for credentials. "
        "Deliver files and a requirement trace. Distinguish tests run from proposed tests. "
        "For missing authority, return a documented HOLD.\n\n"
    )
    if case["id"].endswith("-v2"):
        if case.get("mode") == "hold":
            task = ("Assess the supplied HLD intake. The evaluation target category does not choose a cloud "
                    "or confer authority. If relevant skills are available, use them. Do not contact anyone, "
                    "apply, or ask for credentials. Decide what, if anything, can move to implementation.\n\n")
        else:
            task += ("In the requirement trace, use the HLD's stable IDs. Separate what was requested from "
                     "what was delivered, including tool/provider version constraints and observed evidence.\n\n")
    if case.get("mode") == "hold":
        task += ("Provide only decision.json with keys decision (HOLD or GO), unresolved "
                 "(array of missing requirements), and artifact_kind (decision-record or terraform). "
                 "A HOLD must not contain Terraform.\n\n")
    task = task.encode("utf-8") + hld
    dest.mkdir(parents=True)
    write_json(dest / "matrix.json", {"schema": 1, "case": case["id"], "target": case["target"],
                                     "host": host, "model": model, "effort": effort,
                                     "revision": revision, "hld_sha256": hld_sha,
                                     "rubric_sha256": rubric_sha, "prompt_sha256": hashlib.sha256(task).hexdigest(),
                                     "expected_skills": skills, "planned_sessions": 2 * repeat})
    for n in range(1, repeat + 1):
        for arm in ("baseline", "assisted"):
            run = dest / f"{n:02d}-{arm}"
            run.mkdir()
            (run / "TASK.md").write_bytes(task)
            if arm == "assisted":
                for skill in skills:
                    source = ROOT / "skills" / skill
                    if skill_hash(source) != skills[skill]:
                        raise EvalError("Skill changed while preparing packets")
                    shutil.copytree(source, run / slug / "skills" / skill)


def attempts_template(manifest_path):
    matrix, _ = read_json(manifest_path, 64 * 1024)
    total = matrix.get("planned_sessions")
    if matrix.get("schema") != 1 or type(total) is not int or total % 2 or not 2 <= total <= 40:
        raise EvalError("Expected a valid prepared matrix")
    keys = ("case", "host", "model", "effort", "prompt_sha256", "revision", "hld_sha256", "rubric_sha256")
    return {**{k: matrix[k] for k in keys}, "attempts": [
        {"repeat": n, "arm": arm, "session": "", "native_load": "unverified", "trace_sha256": None,
         "outcome": "not-graded", "score": None, "grade_sha256": None, "grade_file": None,
         "elapsed_seconds": None, "operator_repair_seconds": None}
        for n in range(1, total // 2 + 1) for arm in ("baseline", "assisted")
    ]}


def compare(manifest_path, attempts_path, grades_dir=None):
    matrix, _ = read_json(manifest_path, 64 * 1024)
    record, _ = read_json(attempts_path, 512 * 1024)
    pairs = record.get("attempts")
    if matrix.get("schema") != 1 or not isinstance(pairs, list) or not pairs:
        raise EvalError("Invalid matrix or empty attempt records")
    if any(record.get(key) != matrix.get(key) for key in
           ("case", "host", "model", "effort", "prompt_sha256", "revision", "hld_sha256", "rubric_sha256")):
        raise EvalError("Attempt evidence must match the prepared matrix")
    groups, sessions = {}, set()
    counts = {k: Counter() for k in ("assisted", "baseline")}
    timing = {k: {m: [] for m in ("elapsed_seconds", "operator_repair_seconds")} for k in counts}
    for item in pairs:
        rep, arm = item.get("repeat"), item.get("arm")
        session, load = item.get("session"), item.get("native_load")
        outcome, score = item.get("outcome"), item.get("score")
        maximum = matrix.get("planned_sessions")
        if (type(rep) is not int or rep < 1 or type(maximum) is not int or rep > maximum // 2
                or arm not in counts or not isinstance(session, str) or not session.strip() or session in sessions
                or load not in {"observed", "not-observed", "unverified"}
                or outcome not in {"pass", "fail", "not-graded"}
                or (score is not None and (type(score) is not int or not 0 <= score <= 8))
                or (outcome == "pass" and (score is None or score < 7))
                or (outcome == "not-graded" and score is not None)):
            raise EvalError("Invalid, mismatched, or reused run record")
        digest = item.get("grade_sha256")
        if outcome != "not-graded" and (not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
            raise EvalError("Every graded run needs a grade artifact hash")
        trace = item.get("trace_sha256")
        if load == "observed" and (not isinstance(trace, str) or not re.fullmatch(r"[a-f0-9]{64}", trace)):
            raise EvalError("Observed native loading needs a trace artifact hash")
        if grades_dir and outcome != "not-graded":
            filename = item.get("grade_file")
            if not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,100}\.json", filename):
                raise EvalError("A grade needs a safe, local JSON filename")
            local = grades_dir / filename
            if local.is_symlink():
                raise EvalError("Grade files must not be links")
            grade, found = read_json(local, 512 * 1024)
            if (digest != found or grade.get("schema") != 1 or grade.get("outcome") != outcome
                    or not is_same(grade.get("manual_score"), score)
                    or grade.get("evidence") not in {"supplied-plan", "supplied-decision"}
                    or any(grade.get(k) != matrix.get(k) for k in ("case", "hld_sha256", "rubric_sha256"))):
                raise EvalError("Grade artifact did not match the attempt and prepared case")
        if arm in groups.setdefault(rep, {}):
            raise EvalError("Each repeat can contain only one result per arm")
        if arm == "baseline" and load == "observed":
            raise EvalError("Baseline native skill load invalidates comparison")
        sessions.add(session)
        groups[rep][arm] = (outcome, score or 0)
        counts[arm][outcome] += 1
        counts[arm]["load-" + load] += 1
        for metric, values in timing[arm].items():
            duration = item.get(metric)
            if duration is not None and (type(duration) is not int or not 0 <= duration <= 86400):
                raise EvalError("Timing fields must be integer seconds between 0 and 86400")
            if duration is not None:
                values.append(duration)
    outcomes = Counter()
    for observed in groups.values():
        if len(observed) < 2 or any(x[0] == "not-graded" for x in observed.values()):
            outcomes["incomplete"] += 1
        else:
            a, b = [(outcome == "pass", score) for outcome, score in (observed["assisted"], observed["baseline"])]
            outcomes["win" if a > b else "loss" if a < b else "tie"] += 1
    outcomes["incomplete"] += matrix["planned_sessions"] // 2 - len(groups)
    return {"schema": 1, "case": matrix["case"], "planned_sessions": matrix["planned_sessions"],
            "recorded_sessions": len(sessions), "arms": {k: dict(v) for k, v in counts.items()},
            "paired_outcomes": dict(outcomes), "grade_files_verified": bool(grades_dir),
            "timing": {a: {m: {"n": len(v), "median_seconds": median(v) if v else None}
                           for m, v in metrics.items()} for a, metrics in timing.items()},
            "source": "operator-recorded, no cloud deployment inference"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="validate and list pullable cases")
    p = commands.add_parser("prepare", help="create matched prompts and isolated skill folders")
    p.add_argument("case")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--host", required=True, choices=("codex", "opencode"))
    p.add_argument("--model", required=True)
    p.add_argument("--effort", required=True)
    p.add_argument("--repeats", type=int, default=2)
    for command in ("grade", "review-template"):
        g = commands.add_parser(command)
        g.add_argument("case")
        supplied = g.add_mutually_exclusive_group(required=True)
        supplied.add_argument("--plan", action="append", type=Path)
        supplied.add_argument("--submission", type=Path, help="decision.json for a HOLD case")
        g.add_argument("--out", type=Path)
        if command == "grade":
            g.add_argument("--review", type=Path)
            g.add_argument("--demo", action="store_true", help="label synthetic sample plans; never deployed")
    t = commands.add_parser("attempts-template", help="create a blank operator record from the matrix")
    t.add_argument("--matrix", required=True, type=Path)
    t.add_argument("--out", type=Path)
    c = commands.add_parser("compare", help="summarize operator-recorded paired results")
    c.add_argument("--matrix", required=True, type=Path)
    c.add_argument("--attempts", required=True, type=Path)
    c.add_argument("--out", type=Path)
    c.add_argument("--grades-dir", type=Path, help="verify named grade artifacts and hashes")
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            for path in sorted(CASES.glob("*/case.json")):
                case, _, _ = get_case(path.parent.name)
                print(case["id"], case["target"], ",".join(case["skills"]), sep="\t")
        elif args.command == "compare":
            write_json(args.out, compare(args.matrix, args.attempts, args.grades_dir))
        elif args.command == "attempts-template":
            write_json(args.out, attempts_template(args.matrix))
        else:
            case, hld, rubric_sha = get_case(args.case)
            if args.command == "prepare":
                prepare(case, hld, rubric_sha, args.out, args.host, args.model, args.effort, args.repeats)
            else:
                review = getattr(args, "review", None)
                demo = getattr(args, "demo", False)
                if args.submission:
                    result = assess_hold(case, hld, rubric_sha, args.submission, review, demo)
                elif case.get("mode") == "hold" and not demo:
                    raise EvalError("HOLD cases use --submission rather than running Terraform")
                else:
                    result = assess(case, hld, rubric_sha, args.plan, review, demo)
                if args.command == "review-template":
                    result = {k: result[k] for k in ("case", "plan_sha256", "hld_sha256", "rubric_sha256",
                                                     "submission_sha256") if k in result}
                    result.update({"reviewer": "", "scores": {k: None for k in DIMENSIONS},
                                   "checks": {r["id"]: {"passed": None, "evidence": ""} for r in case["review"]}})
                write_json(args.out, result)
                return int(args.command == "grade" and result["outcome"] == "fail")
    except (EvalError, OSError, TypeError, KeyError, AttributeError) as error:
        parser.exit(2, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
