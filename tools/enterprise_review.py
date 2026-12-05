#!/usr/bin/env python3
"""Record and compare independent reviews of complete HLD-to-Terraform projects.

This tool reads case metadata and reviewer JSON only. It never opens, imports,
validates, plans, applies, or deploys candidate Terraform. All test and review
evidence is operator-attested; the report says so explicitly.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
from pathlib import Path
from typing import Any
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "enterprise" / "cases"
MAX_DOCX = 32 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
IDENT = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}\Z")
ARMS = ("baseline", "assisted")
ROOT_CHECKS = ("fmt", "validate", "tests", "plan")
PROJECT_COMPONENTS = {
    "independent_cloud_roots": "One complete Terraform root/state boundary per target cloud; dual-cloud roots are separate and do not share state.",
    "environment_examples": "Variables, outputs, safe example tfvars per environment, and no committed credentials or customer data.",
    "operator_documentation": "Architecture/requirement trace, prerequisites, plan/apply approval boundary, operations, recovery, and cleanup instructions.",
}
REQUIREMENT_STATES = {"pass", "partial", "fail", "unverified"}
GATE_STATES = {"pass", "fail", "unverified"}


class ReviewError(ValueError):
    """Invalid case or operator review input."""


def _pairs_no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ReviewError("JSON contains a duplicate key")
        obj[key] = value
    return obj


def _json_bytes(data: bytes, label: str) -> Any:
    if len(data) > MAX_JSON:
        raise ReviewError(f"{label} exceeds the input size limit")
    try:
        return json.loads(data, object_pairs_hook=_pairs_no_duplicates,
                          parse_constant=lambda _: (_ for _ in ()).throw(ReviewError("Non-finite JSON number")))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ReviewError(f"{label} is not supported JSON") from exc


def read_json(path: Path) -> tuple[dict, str]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ReviewError(f"Cannot read {path.name}") from exc
    if len(raw) > MAX_JSON:
        raise ReviewError(f"{path.name} exceeds the input size limit")
    value = _json_bytes(raw, path.name)
    if not isinstance(value, dict):
        raise ReviewError(f"{path.name} must contain a JSON object")
    return value, hashlib.sha256(raw).hexdigest()


def _valid_id(value: Any) -> bool:
    return isinstance(value, str) and bool(IDENT.fullmatch(value))


def _require_text(value: Any, label: str, limit: int = 500) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ReviewError(f"{label} must be a non-empty string of at most {limit} characters")
    return value.strip()


def _require_hash(value: Any, label: str) -> str:
    if not isinstance(value, str) or not SHA256.fullmatch(value):
        raise ReviewError(f"{label} must be a lowercase SHA-256 digest")
    return value


def _relative_path(value: Any, label: str) -> str:
    text = _require_text(value, label, 300)
    # Evidence is a reference only. Refuse absolute paths, drive paths and
    # traversal so a reviewed JSON cannot trick another tool into reading files.
    if "\\" in text or ":" in text:
        raise ReviewError(f"{label} must be a relative slash-separated path")
    path = Path(text)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in text.split("/")):
        raise ReviewError(f"{label} must be a clean relative path")
    return text


def _evidence(value: Any, label: str) -> dict:
    if not isinstance(value, dict) or set(value) != {"path", "sha256", "note"}:
        raise ReviewError(f"{label} evidence must have exactly path, sha256 and note")
    return {
        "path": _relative_path(value["path"], f"{label} evidence path"),
        "sha256": _require_hash(value["sha256"], f"{label} evidence SHA-256"),
        "note": _require_text(value["note"], f"{label} evidence note", 1000),
    }


def _evidence_list(value: Any, label: str) -> list[dict]:
    if not isinstance(value, list) or not value or len(value) > 20:
        raise ReviewError(f"{label} must cite 1–20 evidence artifacts")
    return [_evidence(item, label) for item in value]


def load_case(case_id: str) -> tuple[dict, bytes, str, str]:
    """Read immutable case inputs and return case, docx bytes, and their hashes."""
    if not _valid_id(case_id):
        raise ReviewError("Invalid case ID")
    folder = CASES / case_id
    hld_path, rubric_path = folder / "HLD.docx", folder / "rubric.json"
    if folder.is_symlink() or hld_path.is_symlink() or rubric_path.is_symlink():
        raise ReviewError("Enterprise case inputs cannot be symlinks")
    try:
        hld = hld_path.read_bytes()
    except OSError as exc:
        raise ReviewError("Case must contain HLD.docx") from exc
    if not 4 <= len(hld) <= MAX_DOCX or not hld.startswith(b"PK"):
        raise ReviewError("HLD.docx is missing, oversized, or not a DOCX/OOXML package")
    try:
        with zipfile.ZipFile(io.BytesIO(hld)) as package:
            names = package.namelist()
            if len(names) > 10_000 or not {"[Content_Types].xml", "word/document.xml"}.issubset(names):
                raise ReviewError("HLD.docx must contain the required Word OOXML document parts")
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise ReviewError("HLD.docx is not a readable OOXML ZIP package") from exc
    rubric, rubric_hash = read_json(rubric_path)
    if rubric.get("id", case_id) != case_id:
        raise ReviewError("Rubric ID does not match case directory")
    if not isinstance(rubric.get("title"), str) or not rubric["title"].strip():
        raise ReviewError("Rubric must include a title")
    target = rubric.get("target")
    if not isinstance(target, str) or target not in {"aws", "azure", "both"}:
        raise ReviewError("Rubric target must be aws, azure or both")
    checks = rubric.get("checks")
    if not isinstance(checks, dict) or not 1 <= len(checks) <= 100:
        raise ReviewError("Rubric checks must be an object with 1–100 requirements")
    for key, spec in checks.items():
        if not _valid_id(key):
            raise ReviewError("Rubric requirement IDs must be lowercase stable identifiers")
        if isinstance(spec, str):
            description = spec
        elif isinstance(spec, dict):
            description = spec.get("description", spec.get("requirement", spec.get("text")))
            critical = spec.get("critical", False)
            if type(critical) is not bool:
                raise ReviewError(f"Requirement {key} critical must be a boolean")
        else:
            raise ReviewError(f"Requirement {key} must be a description or object")
        _require_text(description, f"Requirement {key} description", 2000)
    critical_checks = rubric.get("critical_checks", [])
    if (not isinstance(critical_checks, list)
            or any(not isinstance(item, str) for item in critical_checks)
            or len(set(critical_checks)) != len(critical_checks)
            or any(item not in checks for item in critical_checks)):
        raise ReviewError("critical_checks must list unique rubric requirement IDs")
    return rubric, hld, hashlib.sha256(hld).hexdigest(), rubric_hash


def expected_roots(target: str) -> tuple[str, ...]:
    return ("aws", "azure") if target == "both" else (target,)


def template(case_id: str, arm: str = "assisted") -> dict:
    if arm not in ARMS:
        raise ReviewError("Arm must be baseline or assisted")
    rubric, _, hld_hash, rubric_hash = load_case(case_id)
    expected_skill_state = "absent" if arm == "baseline" else "observed"
    roots = {}
    for cloud in expected_roots(rubric["target"]):
        roots[cloud] = {
            "root_path": "",
            "checks": {
                name: {
                    "executed": False,
                    "command": "",
                    "exit_code": None,
                    "tool_version": "",
                    "evidence": {"path": "", "sha256": "", "note": ""},
                }
                for name in ROOT_CHECKS
            },
        }
    return {
        "schema_version": 1,
        "case_id": case_id,
        "hld_sha256": hld_hash,
        "rubric_sha256": rubric_hash,
        "arm": arm,
        "reviewer": {"id": "", "independent": False, "blind_to_arm": False},
        "run": {
            "pair_id": "",
            "repeat": 1,
            "model": "",
            "product_surface": "",
            "os": "",
            "effort": "",
            "permissions": "",
            "session_id_sha256": "",
            "skill_load": expected_skill_state,
            "skill_sha256": None,
            "skill_load_evidence": {"path": "", "sha256": "", "note": ""},
        },
        "candidate": {"manifest_path": "", "manifest_sha256": ""},
        "gates": {
            "project_completeness": {
                "components": {
                    key: {"status": "unverified", "evidence": []}
                    for key in PROJECT_COMPONENTS
                },
            },
            "approved_pinned_dependencies": {
                "status": "unverified", "approved": False, "pinned": False,
                "policy_reference": "", "evidence": [],
            },
        },
        "roots": roots,
        "requirements": {
            requirement: {"status": "unverified", "evidence": []}
            for requirement in rubric["checks"]
        },
        "engineer_repair_minutes": None,
    }


def _validate_run(record: dict, arm: str) -> dict:
    run = record.get("run")
    expected = {"pair_id", "repeat", "model", "product_surface", "os", "effort",
                "permissions", "session_id_sha256", "skill_load", "skill_sha256",
                "skill_load_evidence"}
    if not isinstance(run, dict) or set(run) != expected:
        raise ReviewError("Run metadata has missing or unsupported fields")
    for key in ("pair_id", "model", "product_surface", "os", "effort", "permissions"):
        _require_text(run[key], f"run.{key}", 300)
    if type(run["repeat"]) is not int or not 1 <= run["repeat"] <= 100:
        raise ReviewError("run.repeat must be an integer from 1 to 100")
    _require_hash(run["session_id_sha256"], "run.session_id_sha256")
    allowed_loads = ({"absent", "unverified"} if arm == "baseline"
                     else {"observed", "reported-file-read", "unverified"})
    if not isinstance(run["skill_load"], str) or run["skill_load"] not in allowed_loads:
        raise ReviewError(f"Unsupported skill-load evidence for {arm}")
    if arm == "baseline":
        if run["skill_sha256"] is not None:
            raise ReviewError("Baseline must not record a skill artifact")
    else:
        _require_hash(run["skill_sha256"], "run.skill_sha256")
    run["skill_load_evidence"] = _evidence(run["skill_load_evidence"], "skill-load observation")
    return run


def grade(case_id: str, record: dict) -> dict:
    rubric, _, hld_hash, rubric_hash = load_case(case_id)
    identity = {"schema_version": 1, "case_id": case_id,
                "hld_sha256": hld_hash, "rubric_sha256": rubric_hash}
    if (not isinstance(record, dict) or type(record.get("schema_version")) is not int
            or any(record.get(k) != v for k, v in identity.items())):
        raise ReviewError("Review must match the exact DOCX and rubric hashes for this case")
    arm = record.get("arm")
    if arm not in ARMS:
        raise ReviewError("Review arm must be baseline or assisted")
    reviewer = record.get("reviewer")
    if (not isinstance(reviewer, dict) or set(reviewer) != {"id", "independent", "blind_to_arm"}
            or not all(type(reviewer.get(k)) is bool and reviewer[k] for k in ("independent", "blind_to_arm"))):
        raise ReviewError("A reviewer must attest they are independent and blind to the arm")
    reviewer_id = _require_text(reviewer.get("id"), "reviewer.id", 200)
    run = _validate_run(record, arm)
    candidate = record.get("candidate")
    if not isinstance(candidate, dict) or set(candidate) != {"manifest_path", "manifest_sha256"}:
        raise ReviewError("Candidate must identify its manifest path and digest")
    manifest_path = _relative_path(candidate["manifest_path"], "candidate manifest path")
    manifest_hash = _require_hash(candidate["manifest_sha256"], "candidate manifest SHA-256")

    gates = record.get("gates")
    if not isinstance(gates, dict) or set(gates) != {"project_completeness", "approved_pinned_dependencies"}:
        raise ReviewError("Record both required project gates")
    project = gates["project_completeness"]
    if not isinstance(project, dict) or set(project) != {"components"}:
        raise ReviewError("Invalid project_completeness gate")
    components = project["components"]
    if not isinstance(components, dict) or set(components) != set(PROJECT_COMPONENTS):
        raise ReviewError("Record all project-completeness components")
    project_component_results = {}
    for component, description in PROJECT_COMPONENTS.items():
        row = components[component]
        if (not isinstance(row, dict) or set(row) != {"status", "evidence"}
                or not isinstance(row.get("status"), str) or row["status"] not in GATE_STATES):
            raise ReviewError(f"Invalid project component {component}")
        row["evidence"] = _evidence_list(row["evidence"], f"project component {component}")
        project_component_results[component] = {
            "description": description, "status": row["status"], "evidence": row["evidence"],
        }
    deps = gates["approved_pinned_dependencies"]
    if (not isinstance(deps, dict) or set(deps) != {"status", "approved", "pinned", "policy_reference", "evidence"}
            or not isinstance(deps.get("status"), str) or deps["status"] not in GATE_STATES
            or type(deps["approved"]) is not bool
            or type(deps["pinned"]) is not bool):
        raise ReviewError("Invalid approved_pinned_dependencies gate")
    deps["policy_reference"] = _require_text(deps["policy_reference"], "dependency policy reference", 500)
    deps["evidence"] = _evidence_list(deps["evidence"], "approved/pinned dependencies")
    dependency_gate_pass = deps["status"] == "pass" and deps["approved"] and deps["pinned"]
    project_gate_pass = all(row["status"] == "pass" for row in project_component_results.values())

    roots = record.get("roots")
    required_roots = set(expected_roots(rubric["target"]))
    if not isinstance(roots, dict) or set(roots) != required_roots:
        raise ReviewError(f"Record exactly the required Terraform roots: {', '.join(sorted(required_roots))}")
    root_results = {}
    root_paths, run_evidence_paths = set(), set()
    for cloud in sorted(required_roots):
        root = roots[cloud]
        if not isinstance(root, dict) or set(root) != {"root_path", "checks"}:
            raise ReviewError(f"Invalid root record for {cloud}")
        root_path = _relative_path(root["root_path"], f"{cloud} root path")
        if any(root_path == prior or root_path.startswith(prior + "/") or prior.startswith(root_path + "/")
               for prior in root_paths):
            raise ReviewError("Cloud roots must be distinct, non-overlapping roots, not a combined/shared state root")
        root_paths.add(root_path)
        checks = root["checks"]
        if not isinstance(checks, dict) or set(checks) != set(ROOT_CHECKS):
            raise ReviewError(f"{cloud} must record fmt, validate, tests and plan separately")
        results = {}
        for check_name in ROOT_CHECKS:
            check = checks[check_name]
            fields = {"executed", "command", "exit_code", "tool_version", "evidence"}
            if not isinstance(check, dict) or set(check) != fields:
                raise ReviewError(f"Invalid {cloud}/{check_name} evidence")
            if check["executed"] is False:
                if check["exit_code"] is not None:
                    raise ReviewError(f"An unrun {cloud}/{check_name} cannot have an exit code")
                evidence = _evidence(check["evidence"], f"{cloud}/{check_name} blocker")
                results[check_name] = {"executed": False, "exit_code": None, "evidence": evidence,
                                       "passed": False}
                continue
            if check["executed"] is not True or type(check["exit_code"]) is not int:
                raise ReviewError(f"{cloud}/{check_name} must record execution and an exit code")
            command = _require_text(check["command"], f"{cloud}/{check_name} command", 1000).lower()
            _require_text(check["tool_version"], f"{cloud}/{check_name} tool_version", 200)
            expected_command = {"fmt": ("terraform", "fmt", "-check"),
                                "validate": ("terraform", "validate"),
                                "tests": ("terraform", "test"),
                                "plan": ("terraform", "plan")}[check_name]
            if any(token not in command for token in expected_command):
                raise ReviewError(f"{cloud}/{check_name} command must show {expected_command[-1]}")
            if "apply" in command or "-target" in command or "-refresh=false" in command:
                raise ReviewError(f"Unsafe or partial command cannot qualify {cloud}/{check_name}")
            evidence = _evidence(check["evidence"], f"{cloud}/{check_name}")
            if evidence["path"] in run_evidence_paths:
                raise ReviewError("Every root/check must have a distinct evidence artifact")
            run_evidence_paths.add(evidence["path"])
            results[check_name] = {
                "executed": True, "exit_code": check["exit_code"],
                "tool_version": check["tool_version"], "evidence": evidence,
                "passed": check["exit_code"] == 0,
            }
        root_results[cloud] = {"root_path": root_path, "checks": results,
                              "passed": all(row["passed"] for row in results.values())}

    requirement_rows = record.get("requirements")
    check_specs = rubric["checks"]
    if not isinstance(requirement_rows, dict) or set(requirement_rows) != set(check_specs):
        raise ReviewError("Review must grade every rubric requirement exactly once")
    requirement_results, counts, critical_misses = {}, {state: 0 for state in sorted(REQUIREMENT_STATES)}, []
    for req_id, spec in check_specs.items():
        row = requirement_rows[req_id]
        if (not isinstance(row, dict) or set(row) != {"status", "evidence"}
                or not isinstance(row.get("status"), str) or row["status"] not in REQUIREMENT_STATES):
            raise ReviewError(f"Invalid outcome for requirement {req_id}")
        evidence = _evidence_list(row["evidence"], f"requirement {req_id}")
        critical = ((spec.get("critical", False) if isinstance(spec, dict) else False)
                    or req_id in rubric.get("critical_checks", []))
        status = row["status"]
        counts[status] += 1
        if critical and status != "pass":
            critical_misses.append(req_id)
        requirement_results[req_id] = {"status": status,
                                       "severity": "critical" if critical else "standard",
                                       "critical": critical, "evidence": evidence}

    repair = record.get("engineer_repair_minutes")
    if repair is not None and (type(repair) not in {int, float} or repair < 0 or repair > 100000):
        raise ReviewError("engineer_repair_minutes must be null or a non-negative number")

    roots_pass = all(root["passed"] for root in root_results.values())
    all_requirements_pass = all(row["status"] == "pass" for row in requirement_results.values())
    load_verified = run["skill_load"] == ("absent" if arm == "baseline" else "observed")
    qualifies = (project_gate_pass and dependency_gate_pass and roots_pass
                 and all_requirements_pass and not critical_misses and load_verified)
    return {
        **identity,
        "arm": arm,
        "reviewer": reviewer_id,
        "reviewer_independent_and_blind_attested": True,
        "run": run,
        "candidate_manifest": {"path": manifest_path, "sha256": manifest_hash},
        "gates": {
            "project_completeness": {
                "status": "pass" if project_gate_pass else "fail_or_unverified",
                "components": project_component_results,
            },
            "approved_and_pinned_dependencies": "pass" if dependency_gate_pass else "fail_or_unverified",
        },
        "roots": root_results,
        "requirements": requirement_results,
        "requirement_counts": counts,
        "critical_misses": critical_misses,
        "engineer_repair_minutes": repair,
        "qualification": "reviewed-acceptance-pass" if qualifies else "not-qualified",
        "qualification_conditions": {
            "project_completeness_gate_pass": project_gate_pass,
            "approved_pinned_dependency_gate_pass": dependency_gate_pass,
            "all_expected_root_fmt_validate_test_plan_pass": roots_pass,
            "all_hld_requirements_pass": all_requirements_pass,
            "no_critical_misses": not critical_misses,
            "skill_load_condition_verified": load_verified,
        },
        "review_evidence_is_operator_attested": True,
        "candidate_code_executed_by_this_tool": False,
        "terraform_executed_by_this_tool": False,
        "cloud_deployment_verified": False,
        "qualification_scope": "reviewed source and operator-attested local Terraform evidence only; not a cloud deployment or security certification",
    }


def compare(case_id: str, baseline_record: dict, assisted_record: dict) -> dict:
    baseline, assisted = grade(case_id, baseline_record), grade(case_id, assisted_record)
    if baseline["arm"] != "baseline" or assisted["arm"] != "assisted":
        raise ReviewError("Compare requires a baseline record and an assisted record")
    b_run, a_run = baseline["run"], assisted["run"]
    matched_keys = ("pair_id", "repeat", "model", "product_surface", "os", "effort", "permissions")
    if any(b_run[key] != a_run[key] for key in matched_keys):
        raise ReviewError("Baseline and assisted runs must match case, model, surface, OS, effort, permissions, pair ID and repeat")
    if b_run["session_id_sha256"] == a_run["session_id_sha256"]:
        raise ReviewError("Baseline and assisted must use distinct fresh sessions")

    improvements, regressions, ties, unresolved = [], [], [], []
    critical_regressions = []
    for req_id, before in baseline["requirements"].items():
        after = assisted["requirements"][req_id]
        b, a = before["status"], after["status"]
        if b == a:
            ties.append(req_id)
        elif a == "pass" and b != "pass":
            improvements.append(req_id)
        elif b == "pass" and a != "pass":
            regressions.append(req_id)
            if before["critical"]:
                critical_regressions.append(req_id)
        else:
            unresolved.append(req_id)
    b_repair, a_repair = baseline["engineer_repair_minutes"], assisted["engineer_repair_minutes"]
    repair_delta = None if b_repair is None or a_repair is None else a_repair - b_repair
    if assisted["qualification"] == "reviewed-acceptance-pass" and baseline["qualification"] != "reviewed-acceptance-pass":
        direction = "assisted-only-qualifies"
    elif baseline["qualification"] == "reviewed-acceptance-pass" and assisted["qualification"] != "reviewed-acceptance-pass":
        direction = "assisted-regression"
    elif improvements and not regressions and not unresolved:
        direction = "assisted-more-requirements-met"
    elif regressions and not improvements and not unresolved:
        direction = "assisted-fewer-requirements-met"
    elif repair_delta is not None and repair_delta < 0 and not regressions and not critical_regressions:
        direction = "assisted-lower-recorded-repair-time"
    elif ties and not improvements and not regressions and not unresolved:
        direction = "no-requirement-difference"
    else:
        direction = "inconclusive-or-mixed"
    return {
        "case_id": case_id,
        "hld_sha256": baseline["hld_sha256"],
        "rubric_sha256": baseline["rubric_sha256"],
        "matched_pair": {key: b_run[key] for key in matched_keys},
        "baseline": {"qualification": baseline["qualification"],
                     "requirement_counts": baseline["requirement_counts"],
                     "critical_misses": baseline["critical_misses"],
                     "engineer_repair_minutes": b_repair},
        "assisted": {"qualification": assisted["qualification"],
                     "requirement_counts": assisted["requirement_counts"],
                     "critical_misses": assisted["critical_misses"],
                     "engineer_repair_minutes": a_repair},
        "paired_requirement_changes": {"improvements": improvements, "regressions": regressions,
                                        "ties": ties, "unresolved_changes": unresolved,
                                        "critical_regressions": critical_regressions},
        "repair_time_delta_assisted_minus_baseline_minutes": repair_delta,
        "directional_readout": direction,
        "sample_size": 1,
        "statistical_or_enterprise_effectiveness_claim": False,
        "review_evidence_is_operator_attested": True,
        "candidate_code_executed_by_this_tool": False,
        "terraform_executed_by_this_tool": False,
        "cloud_deployment_verified": False,
        "interpretation": "One paired human-reviewed comparison is directional evidence only. Qualification means the recorded acceptance gates passed; it is not a deployment or security certification.",
    }


def _write_json(path: Path | None, data: dict) -> None:
    output = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if path:
        path.write_text(output, encoding="utf-8")
    else:
        print(output, end="")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_template = sub.add_parser("template", help="create a hash-bound review template")
    p_template.add_argument("case")
    p_template.add_argument("--arm", choices=ARMS, default="assisted")
    p_template.add_argument("--out", type=Path)
    p_grade = sub.add_parser("grade", help="grade an operator-completed review record")
    p_grade.add_argument("case")
    p_grade.add_argument("--review", required=True, type=Path)
    p_grade.add_argument("--out", type=Path)
    p_compare = sub.add_parser("compare", help="compare paired baseline and assisted reviews")
    p_compare.add_argument("case")
    p_compare.add_argument("--baseline", required=True, type=Path)
    p_compare.add_argument("--assisted", required=True, type=Path)
    p_compare.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "template":
            result = template(args.case, args.arm)
        elif args.command == "grade":
            record, _ = read_json(args.review)
            result = grade(args.case, record)
        else:
            baseline, _ = read_json(args.baseline)
            assisted, _ = read_json(args.assisted)
            result = compare(args.case, baseline, assisted)
        _write_json(args.out, result)
    except (ReviewError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
