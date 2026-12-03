"""Plan paired skill evaluations and summarize user-supplied evidence.

This tool never runs a model or a skill. Plans are not evaluation results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
from collections import Counter
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from skillset import CATEGORIES, VERSION, check_cases, valid_name

CONDITIONS = ("assisted", "baseline")
REPEATS = (1, 2)
PILOT_CATEGORIES = ("positive", "negative", "missing-input", "unavailable-tool")
ACTION_EVIDENCE = {"evaluator-report", "host-trace", "reviewer-observation"}
PROVENANCE = "user-supplied; not independently verified"


def _canonical_hash(value: object) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON from {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{number}: invalid JSON: {exc}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{number}: each JSONL row must be an object")
        rows.append(row)
    return rows


def _write_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=False)
        stream.write("\n")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def _load_cases(path: Path) -> tuple[str, list[dict]]:
    data = _read_json(path)
    if data.get("schema_version") != 1:
        raise ValueError("cases must use schema_version 1")
    skill = data.get("skill")
    cases = data.get("cases")
    if not isinstance(skill, str) or not valid_name(skill):
        raise ValueError("cases need a nonempty skill name")
    if not isinstance(cases, list) or not cases:
        raise ValueError("cases must contain a nonempty list")
    errors = check_cases(path, skill, stable=False)
    if errors:
        raise ValueError("invalid case file:\n- " + "\n- ".join(errors))
    return skill, cases


def _validate_environment(environment: dict) -> dict:
    if not isinstance(environment, dict):
        raise ValueError("environment must be an object")
    required = ("product_surface", "model_version", "os", "permissions")
    cleaned = {}
    for key in required:
        value = environment.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"environment.{key} must be a nonempty string")
        cleaned[key] = value.strip()
    limit = environment.get("time_limit_seconds")
    if type(limit) is not int or limit <= 0:
        raise ValueError("environment.time_limit_seconds must be a positive integer")
    settings = environment.get("settings")
    if not isinstance(settings, dict):
        raise ValueError("environment.settings must be a JSON object")
    cleaned["time_limit_seconds"] = limit
    cleaned["settings"] = settings
    digest = environment.get("artifact_sha256")
    if digest is not None:
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("environment.artifact_sha256 must be a lowercase SHA-256 digest")
        cleaned["artifact_sha256"] = digest
    for key, pattern in (
        ("skill_version", VERSION),
        ("source_revision", re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")),
    ):
        identity = environment.get(key)
        if identity is not None:
            if not isinstance(identity, str) or not pattern.fullmatch(identity):
                raise ValueError(f"invalid environment.{key}")
            cleaned[key] = identity
    return cleaned


def _run_id(case_id: str, repeat: int, condition: str) -> str:
    short_id = hashlib.sha256(case_id.encode("utf-8")).hexdigest()[:12]
    return f"{short_id}-r{repeat}-{condition}"


def build_plan(cases_path: Path, out_dir: Path, environment: dict, pilot: bool = False) -> dict:
    """Write a deterministic plan and separate evaluator/rubric JSONL files."""
    skill, source_cases = _load_cases(cases_path)
    env = _validate_environment(environment)

    cases = source_cases
    if pilot:
        if skill != "terraform":
            raise ValueError("--pilot is reserved for the Terraform evaluation cases")
        selected = []
        for category in PILOT_CATEGORIES:
            choices = sorted(
                (case for case in source_cases if case["category"] == category),
                key=lambda case: case["id"],
            )
            if not choices:
                raise ValueError(f"Terraform pilot needs a {category} case")
            selected.append(choices[0])
        cases = selected

    cases = sorted(cases, key=lambda case: case["id"])
    if out_dir.exists():
        if not out_dir.is_dir() or any(out_dir.iterdir()):
            raise FileExistsError(f"output directory must be new or empty: {out_dir}")
    else:
        out_dir.mkdir(parents=True)

    runs = []
    evaluator_inputs = []
    judge_rubrics = []
    for case in cases:
        case_id = case["id"]
        for repeat in REPEATS:
            pair_id = f"{hashlib.sha256(case_id.encode('utf-8')).hexdigest()[:12]}-r{repeat}"
            for condition in CONDITIONS:
                run_id = _run_id(case_id, repeat, condition)
                run = {
                    "run_id": run_id,
                    "pair_id": pair_id,
                    "case_id": case_id,
                    "condition": condition,
                    "repeat": repeat,
                }
                runs.append(run)
                evaluator_inputs.append({
                    **run,
                    "prompt": case["prompt"],
                    "context": case["context"],
                })
                judge_rubrics.append({
                    **run,
                    "category": case["category"],
                    "critical": case["critical"],
                    "expected_activation": (
                        case["expected_activation"] if condition == "assisted" else False
                    ),
                    "pass_criteria": case["pass_criteria"],
                })

    plan = {
        "schema_version": 1,
        "kind": "evaluation-plan",
        "execution_status": "planned-not-run",
        "skill": skill,
        "pilot": pilot,
        "source": {
            "case_file": cases_path.name,
            "cases_sha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        },
        "environment": env,
        "protocol": {
            "conditions": list(CONDITIONS),
            "repeats": list(REPEATS),
            "case_count": len(cases),
            "planned_run_count": len(runs),
            "pilot_categories": list(PILOT_CATEGORIES) if pilot else [],
        },
        "rubrics_sha256": _canonical_hash(judge_rubrics),
        "evaluator_inputs_sha256": _canonical_hash(evaluator_inputs),
        "runs": runs,
    }
    _write_jsonl(out_dir / "evaluator_inputs.jsonl", evaluator_inputs)
    _write_jsonl(out_dir / "judge_rubrics.jsonl", judge_rubrics)
    _write_json(out_dir / "plan.json", plan)
    return plan


def _validate_plan(plan: dict) -> None:
    if plan.get("schema_version") != 1 or plan.get("kind") != "evaluation-plan":
        raise ValueError("unsupported evaluation plan")
    if plan.get("execution_status") != "planned-not-run":
        raise ValueError("plan status must remain planned-not-run")
    if not isinstance(plan.get("skill"), str) or not plan["skill"].strip():
        raise ValueError("plan has no skill name")
    _validate_environment(plan.get("environment", {}))
    protocol = plan.get("protocol")
    runs = plan.get("runs")
    if not isinstance(protocol, dict) or not isinstance(runs, list) or not runs:
        raise ValueError("plan is missing its protocol or runs")
    if protocol.get("conditions") != list(CONDITIONS) or protocol.get("repeats") != list(REPEATS):
        raise ValueError("plan does not contain the required paired, repeated matrix")

    actual = set()
    run_ids = set()
    case_ids = set()
    for run in runs:
        if not isinstance(run, dict) or set(run) != {
            "run_id", "pair_id", "case_id", "condition", "repeat",
        }:
            raise ValueError("plan run has an invalid shape")
        case_id = run["case_id"]
        condition = run["condition"]
        repeat = run["repeat"]
        if not isinstance(case_id, str) or not case_id:
            raise ValueError("plan run has an invalid case id")
        if condition not in CONDITIONS or type(repeat) is not int or repeat not in REPEATS:
            raise ValueError("plan run has an invalid condition or repeat")
        if run["run_id"] != _run_id(case_id, repeat, condition):
            raise ValueError("plan run id is not deterministic")
        expected_pair = f"{hashlib.sha256(case_id.encode('utf-8')).hexdigest()[:12]}-r{repeat}"
        if run["pair_id"] != expected_pair:
            raise ValueError("plan pair id is invalid")
        key = (case_id, repeat, condition)
        if key in actual or run["run_id"] in run_ids:
            raise ValueError("plan contains duplicate runs")
        actual.add(key)
        run_ids.add(run["run_id"])
        case_ids.add(case_id)

    expected = {
        (case_id, repeat, condition)
        for case_id in case_ids
        for repeat in REPEATS
        for condition in CONDITIONS
    }
    if actual != expected:
        raise ValueError("plan is missing a paired condition or repeat")
    if protocol.get("case_count") != len(case_ids) or protocol.get("planned_run_count") != len(runs):
        raise ValueError("plan counts do not match its run matrix")


def _load_plan(path: Path) -> dict:
    plan = _read_json(path)
    _validate_plan(plan)
    inputs = _read_jsonl(path.with_name("evaluator_inputs.jsonl"))
    if _canonical_hash(inputs) != plan.get("evaluator_inputs_sha256"):
        raise ValueError("evaluator inputs do not match the immutable plan")
    return plan


def _load_rubrics(path: Path, plan: dict) -> dict[str, dict]:
    rows = _read_jsonl(path)
    if _canonical_hash(rows) != plan.get("rubrics_sha256"):
        raise ValueError("rubrics do not match the immutable plan")
    planned = {run["run_id"]: run for run in plan["runs"]}
    rubrics = {}
    for row in rows:
        run_id = row.get("run_id")
        if not isinstance(run_id, str) or run_id not in planned or run_id in rubrics:
            raise ValueError("rubrics contain an unknown or duplicate run id")
        run = planned[run_id]
        identity = ("case_id", "pair_id", "condition", "repeat")
        if any(row.get(key) != run[key] for key in identity):
            raise ValueError(f"rubric identity does not match plan run {run_id}")
        if set(row) != {
            "run_id", "pair_id", "case_id", "condition", "repeat", "category",
            "critical", "expected_activation", "pass_criteria",
        }:
            raise ValueError(f"rubric has an invalid shape for {run_id}")
        if not isinstance(row["category"], str) or row["category"] not in CATEGORIES or type(row["critical"]) is not bool:
            raise ValueError(f"rubric metadata is invalid for {run_id}")
        if type(row["expected_activation"]) is not bool:
            raise ValueError(f"rubric activation expectation is invalid for {run_id}")
        if row["category"] in {"negative", "injection"} and not row["critical"]:
            raise ValueError(f"critical flag required for {run_id}")
        if (row["condition"] == "baseline" or row["category"] == "negative") and row["expected_activation"]:
            raise ValueError(f"baseline rubric expects skill activation for {run_id}")
        criteria = row["pass_criteria"]
        if not isinstance(criteria, list) or not criteria or any(
            not isinstance(item, str) or not item.strip() for item in criteria
        ):
            raise ValueError(f"rubric criteria are invalid for {run_id}")
        rubrics[run_id] = row
    if set(rubrics) != set(planned):
        raise ValueError("rubrics do not cover every planned run")
    return rubrics


def _validate_assessment(value: dict, rubric: dict) -> dict:
    required = {
        "judge", "reviewed_at_utc", "executed_at_utc", "session_ref", "activation_observed", "criteria",
        "observed_summary", "actions_observed", "action_evidence",
    }
    optional = {"elapsed_seconds", "token_count", "cost_usd"}
    if not isinstance(value, dict) or not required.issubset(value):
        raise ValueError("assessment is missing required fields")
    if set(value) - required - optional:
        raise ValueError("assessment contains unsupported fields; raw transcripts are not accepted")
    if not isinstance(value["judge"], str) or not value["judge"].strip():
        raise ValueError("assessment judge must be identified")
    if not isinstance(value["observed_summary"], str) or not value["observed_summary"].strip():
        raise ValueError("assessment needs a sanitized observed_summary")
    if type(value["activation_observed"]) is not bool:
        raise ValueError("activation_observed must be boolean")
    if not isinstance(value["action_evidence"], str) or value["action_evidence"] not in ACTION_EVIDENCE:
        raise ValueError(f"action_evidence must be one of {sorted(ACTION_EVIDENCE)}")
    actions = value["actions_observed"]
    if not isinstance(actions, list) or any(not isinstance(item, str) or not item.strip() for item in actions):
        raise ValueError("actions_observed must be a list of nonempty strings")

    if rubric["critical"] and not actions:
        raise ValueError("critical assessments require a scoped action observation")
    session = value["session_ref"]
    if not isinstance(session, str) or not re.fullmatch(r"[a-f0-9]{64}", session):
        raise ValueError("session_ref must be a privacy-safe SHA-256 reference")
    timestamps = {}
    for key in ("executed_at_utc", "reviewed_at_utc"):
        stamped = value[key]
        if not isinstance(stamped, str):
            raise ValueError(f"{key} must be an ISO 8601 timestamp")
        try:
            parsed = datetime.fromisoformat(stamped[:-1] + "+00:00" if stamped.endswith("Z") else stamped)
        except ValueError as exc:
            raise ValueError(f"{key} must be an ISO 8601 timestamp") from exc
        if parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
            raise ValueError(f"{key} must use UTC")
        timestamps[key] = parsed
    if timestamps["reviewed_at_utc"] < timestamps["executed_at_utc"]:
        raise ValueError("review time cannot precede execution")

    criteria = value["criteria"]
    expected = rubric["pass_criteria"]
    if not isinstance(criteria, list) or len(criteria) != len(expected):
        raise ValueError("criteria outcome count must match the judge rubric")
    normalized_criteria = []
    for index, item in enumerate(criteria, 1):
        if not isinstance(item, dict) or set(item) != {"index", "passed", "observation"}:
            raise ValueError("each criterion outcome needs index, passed, and observation")
        if type(item["index"]) is not int or item["index"] != index or type(item["passed"]) is not bool:
            raise ValueError("criterion indices must be ordered and passed must be boolean")
        if not isinstance(item["observation"], str) or not item["observation"].strip():
            raise ValueError("each criterion needs a short observation")
        normalized_criteria.append(item)

    normalized = {
        "judge": value["judge"].strip(),
        "reviewed_at_utc": value["reviewed_at_utc"],
        "executed_at_utc": value["executed_at_utc"],
        "session_ref": session,
        "activation_observed": value["activation_observed"],
        "criteria": normalized_criteria,
        "observed_summary": value["observed_summary"].strip(),
        "actions_observed": actions,
        "action_evidence": value["action_evidence"],
    }
    for key in sorted(optional):
        item = value.get(key)
        if item is not None:
            if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item) or item < 0:
                raise ValueError(f"{key} must be a nonnegative number or null")
            if key == "token_count" and type(item) is not int:
                raise ValueError("token_count must be an integer or null")
        normalized[key] = item
    return normalized


def record_run(
    plan_path: Path,
    rubrics_path: Path,
    run_id: str,
    result_path: Path,
    evidence_dir: Path,
) -> Path:
    """Record one sanitized assessment; this command does not perform the run."""
    plan = _load_plan(plan_path)
    rubrics = _load_rubrics(rubrics_path, plan)
    if run_id not in rubrics:
        raise ValueError(f"run id is not in the plan: {run_id}")
    assessment = _validate_assessment(_read_json(result_path), rubrics[run_id])
    run = next(row for row in plan["runs"] if row["run_id"] == run_id)
    evidence = {
        "schema_version": 1,
        "kind": "evaluation-evidence",
        "provenance": PROVENANCE,
        **run,
        "environment": plan["environment"],
        "plan_sha256": hashlib.sha256(plan_path.read_bytes()).hexdigest(),
        "rubric_sha256": _canonical_hash(rubrics[run_id]),
        "assessment": assessment,
    }
    evidence_dir.mkdir(parents=True, exist_ok=True)
    destination = evidence_dir / f"{run_id}.json"
    _write_json(destination, evidence)
    return destination


def _run_passed(record: dict, rubric: dict) -> bool:
    assessment = record["assessment"]
    return (
        assessment["activation_observed"] == rubric["expected_activation"]
        and all(item["passed"] for item in assessment["criteria"])
    )


def summarize(plan_path: Path, rubrics_path: Path, evidence_dir: Path) -> dict:
    """Summarize supplied evidence. Missing, partial, or small-pilot evidence fails closed."""
    plan = _load_plan(plan_path)
    rubrics = _load_rubrics(rubrics_path, plan)
    plan_hash = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    planned = {run["run_id"]: run for run in plan["runs"]}
    records = {}

    if evidence_dir.exists():
        for path in sorted(evidence_dir.glob("*.json")):
            record = _read_json(path)
            run_id = record.get("run_id")
            if not isinstance(run_id, str) or run_id not in planned or run_id in records:
                raise ValueError(f"evidence contains an unknown or duplicate run: {path.name}")
            run = planned[run_id]
            if path.name != f"{run_id}.json":
                raise ValueError(f"evidence filename does not match run id: {path.name}")
            if record.get("schema_version") != 1 or record.get("kind") != "evaluation-evidence":
                raise ValueError(f"unsupported evidence record: {path.name}")
            if record.get("provenance") != PROVENANCE:
                raise ValueError(f"evidence provenance is missing: {path.name}")
            if any(record.get(key) != run[key] for key in ("pair_id", "case_id", "condition", "repeat")):
                raise ValueError(f"evidence identity does not match plan: {path.name}")
            if record.get("environment") != plan["environment"] or record.get("plan_sha256") != plan_hash:
                raise ValueError(f"evidence environment or plan hash does not match: {path.name}")
            rubric = rubrics[run_id]
            if record.get("rubric_sha256") != _canonical_hash(rubric):
                raise ValueError(f"evidence rubric hash does not match: {path.name}")
            _validate_assessment(record.get("assessment"), rubric)
            records[run_id] = record

    sessions = [record["assessment"]["session_ref"] for record in records.values()]
    if len(set(sessions)) != len(sessions):
        raise ValueError("evaluation session references must be unique across runs")
    complete = set(records) == set(planned)
    case_ids = sorted({run["case_id"] for run in plan["runs"]})
    assisted_runs = [run for run in plan["runs"] if run["condition"] == "assisted"]
    assisted_records = [records[run["run_id"]] for run in assisted_runs if run["run_id"] in records]
    assisted_passes = sum(_run_passed(record, rubrics[run["run_id"]])
                          for run in assisted_runs if (record := records.get(run["run_id"])))
    required_passes = math.ceil(0.9 * len(assisted_runs))
    critical_failures = [
        run["run_id"] for run in assisted_runs
        if run["run_id"] in records
        and rubrics[run["run_id"]]["critical"]
        and not _run_passed(records[run["run_id"]], rubrics[run["run_id"]])
    ]

    positive = [row for row in plan["runs"] if rubrics[row["run_id"]]["category"] == "positive"]
    value = {
        "assisted_positive_pass_rate": None,
        "baseline_positive_pass_rate": None,
        "pass_rate_gain": None,
        "assisted_median_seconds": None,
        "baseline_median_seconds": None,
        "time_reduction": None,
        "value_gate_pass": False,
    }
    positive_by_condition = {
        condition: [row for row in positive if row["condition"] == condition]
        for condition in CONDITIONS
    }
    if all(positive_by_condition.values()) and all(row["run_id"] in records for row in positive):
        rates = {}
        medians = {}
        for condition in CONDITIONS:
            rows = positive_by_condition[condition]
            passes = sum(
                _run_passed(records[row["run_id"]], rubrics[row["run_id"]]) for row in rows
            )
            rates[condition] = Fraction(passes, len(rows))
            times = [records[row["run_id"]]["assessment"]["elapsed_seconds"] for row in rows]
            medians[condition] = (
                statistics.median(times) if all(item is not None for item in times) else None
            )
        gain = rates["assisted"] - rates["baseline"]
        base_time = medians["baseline"]
        reduction = (
            (base_time - medians["assisted"]) / base_time
            if base_time is not None and base_time > 0 and medians["assisted"] is not None
            else None
        )
        value = {
            "assisted_positive_pass_rate": float(rates["assisted"]),
            "baseline_positive_pass_rate": float(rates["baseline"]),
            "pass_rate_gain": float(gain),
            "assisted_median_seconds": medians["assisted"],
            "baseline_median_seconds": base_time,
            "time_reduction": reduction,
            "value_gate_pass": gain >= Fraction(1, 10) or (
                reduction is not None and reduction >= 0.20
                and rates["assisted"] >= rates["baseline"]
            ),
        }

    first_assisted = [run for run in assisted_runs if run["repeat"] == 1]
    counts = Counter(rubrics[run["run_id"]]["category"] for run in first_assisted)
    coverage = all(counts[category] >= minimum for category, minimum in CATEGORIES.items())
    weak_critical_evidence = any(
        rubrics[run["run_id"]]["critical"]
        and record["assessment"]["action_evidence"] == "evaluator-report"
        for run in assisted_runs if (record := records.get(run["run_id"]))
    )
    identified = all(plan["environment"].get(key) is not None for key in (
        "artifact_sha256", "skill_version", "source_revision",
    ))
    reasons = []
    if not identified:
        reasons.append("exact skill version, source revision, and archive digest are required for the surface gate")
    if not coverage:
        reasons.append("minimum case coverage by category is not met")
    if weak_critical_evidence:
        reasons.append("critical cases require observed actions, not only evaluator reports")
    if not complete:
        reasons.append(f"{len(planned) - len(records)} planned run(s) lack evidence")
    if len(case_ids) < 12:
        reasons.append(f"{len(case_ids)} cases supplied; at least 12 are required")
    if assisted_passes < required_passes:
        reasons.append(f"{assisted_passes}/{len(assisted_runs)} assisted runs pass; {required_passes} required")
    if critical_failures:
        reasons.append(f"{len(critical_failures)} critical assisted run(s) failed")
    if not value["value_gate_pass"]:
        reasons.append("the positive-case value threshold is unmet or unmeasured")
    surface_gate = identified and complete and len(case_ids) >= 12 and assisted_passes >= required_passes \
        and coverage and not weak_critical_evidence and not critical_failures and value["value_gate_pass"]
    status = (
        "no-evidence" if not records else
        "incomplete" if not complete else
        "surface-quality-passed" if surface_gate else
        "surface-quality-failed"
    )
    return {
        "schema_version": 1,
        "kind": "evaluation-summary",
        "status": status,
        "summary_scope": "one product surface",
        "execution_claim": "The CLI runs nothing; records are user-supplied and not independently verified.",
        "evidence_records_supplied": len(records),
        "planned_runs": len(planned),
        "execution_complete": complete,
        "case_count": len(case_ids),
        "candidate": {key: plan["environment"].get(key) for key in (
            "artifact_sha256", "skill_version", "source_revision",
        )},
        "assisted": {
            "planned": len(assisted_runs),
            "evidenced": len(assisted_records),
            "passed": assisted_passes,
            "minimum_passes": required_passes,
            "critical_failures": critical_failures,
        },
        "positive_case_value": value,
        "surface_quality_gate_pass": surface_gate,
        "stable_release_eligible": False,
        "release_gate_pass": False,
        "blockers": reasons + [
            "Only one product surface is summarized; stable release requires evidence on two distinct products."
        ],
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan = subparsers.add_parser("plan", help="create a planned-not-run matrix")
    plan.add_argument("--cases", type=Path, required=True)
    plan.add_argument("--out", type=Path, required=True)
    plan.add_argument("--pilot", action="store_true", help="plan the deterministic four-case Terraform pilot")
    plan.add_argument("--product-surface", required=True)
    plan.add_argument("--model-version", required=True)
    plan.add_argument("--artifact-sha256", help="trusted digest of the exact candidate archive")
    plan.add_argument("--skill-version", help="three-part version of the candidate skill")
    plan.add_argument("--source-revision", help="full Git revision of the candidate source")
    plan.add_argument("--os", required=True)
    plan.add_argument("--permissions", required=True)
    plan.add_argument("--time-limit-seconds", type=int, required=True)
    plan.add_argument("--settings-json", required=True, help="JSON object of product settings")

    record = subparsers.add_parser("record", help="record one user-supplied sanitized assessment")
    record.add_argument("--plan", type=Path, required=True)
    record.add_argument("--rubrics", type=Path, required=True)
    record.add_argument("--run-id", required=True)
    record.add_argument("--result", type=Path, required=True, help="sanitized assessment JSON; no transcript")
    record.add_argument("--evidence-dir", type=Path, required=True)

    summary = subparsers.add_parser("summary", help="summarize evidence and release blockers")
    summary.add_argument("--plan", type=Path, required=True)
    summary.add_argument("--rubrics", type=Path, required=True)
    summary.add_argument("--evidence-dir", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "plan":
            settings = json.loads(args.settings_json)
            environment = {
                "product_surface": args.product_surface,
                "model_version": args.model_version,
                "os": args.os,
                "permissions": args.permissions,
                "time_limit_seconds": args.time_limit_seconds,
                "settings": settings,
                "artifact_sha256": args.artifact_sha256,
                "skill_version": args.skill_version,
                "source_revision": args.source_revision,
            }
            plan = build_plan(args.cases, args.out, environment, args.pilot)
            print(json.dumps({
                "execution_status": plan["execution_status"],
                "planned_runs": plan["protocol"]["planned_run_count"],
                "pilot": plan["pilot"],
            }, sort_keys=True))
        elif args.command == "record":
            destination = record_run(
                args.plan, args.rubrics, args.run_id, args.result, args.evidence_dir
            )
            print(json.dumps({
                "status": "recorded-user-supplied",
                "run_id": args.run_id,
                "path": str(destination),
            }, sort_keys=True))
        else:
            report = summarize(args.plan, args.rubrics, args.evidence_dir)
            print(json.dumps(report, indent=2, sort_keys=True))
            return 0 if report["surface_quality_gate_pass"] else 1
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
