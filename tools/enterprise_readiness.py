#!/usr/bin/env python3
"""Check completeness and internal consistency of an operator-attested sandbox receipt.

This tool does not inspect candidate code, run Terraform, read evidence references,
authenticate identities, validate signatures, or verify cloud state. A passing
receipt means only that the submitted evidence record is complete and internally
bound to the declared brief, candidate and target. It is not production approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

MAX_BYTES = 2 * 1024 * 1024
CASES = Path(__file__).resolve().parents[1] / "evals" / "enterprise" / "cases"
CASE_CLOUDS = {"aws": ("aws",), "azure": ("azure",), "both": ("aws", "azure")}
SHA = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
CASE_ID = re.compile(r"[a-z][a-z0-9-]{0,59}\Z")
AWS_ACCOUNT = re.compile(r"[0-9]{12}\Z")
UUID = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\Z")
STATUSES = {"pass", "fail", "blocked", "not-run"}
EVIDENCE_BASES = {"operator-observed", "synthetic-example", "fixture", "template", "mock"}
LOCAL_CHECKS = ("fmt", "validate", "terraform_tests", "application_tests",
                "schema_tests", "mock_tests", "image_build", "dependency_review", "secret_scan",
                "vulnerability_scan", "iac_policy_scan")
PROBE_CHECKS = ("allowed", "denied", "performance", "no_unexplained_drift")
RECOVERY_CHECKS = ("rollback", "data_restore")


class ReceiptError(ValueError):
    """Malformed or unsafe readiness receipt."""


def _strict_object(value: Any, keys: set[str], label: str) -> dict:
    if not isinstance(value, dict) or set(value) != keys:
        missing = keys - set(value) if isinstance(value, dict) else keys
        extra = set(value) - keys if isinstance(value, dict) else set()
        raise ReceiptError(f"{label} fields mismatch (missing={sorted(missing)}, extra={sorted(extra)})")
    return value


def _text(value: Any, label: str, maximum: int = 500) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ReceiptError(f"{label} must be a non-empty string of at most {maximum} characters")
    return value.strip()


def _digest(value: Any, label: str) -> str:
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ReceiptError(f"{label} must be a lowercase SHA-256 digest")
    return value


def _is_placeholder(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("REPLACE_")


def _evidence(value: Any, label: str) -> list[dict]:
    if not isinstance(value, list) or not 1 <= len(value) <= 20:
        raise ReceiptError(f"{label} must cite 1-20 evidence artifacts")
    result = []
    for index, item in enumerate(value):
        row = _strict_object(item, {"path", "sha256", "note", "basis"}, f"{label}[{index}]")
        path = _text(row["path"], f"{label}[{index}].path", 300)
        if "\\" in path or ":" in path or path.startswith("/") or any(
                part in {"", ".", ".."} for part in path.split("/")):
            raise ReceiptError(f"{label}[{index}].path must be relative and traversal-free")
        note = _text(row["note"], f"{label}[{index}].note", 1000)
        basis = row["basis"]
        if not isinstance(basis, str) or basis not in EVIDENCE_BASES:
            raise ReceiptError(f"{label}[{index}].basis must identify operator-observed or non-qualifying evidence")
        result.append({"path": path, "sha256": _digest(row["sha256"], f"{label}[{index}].sha256"),
                       "note": note, "basis": basis})
    return result


def _effective_status(status: str, evidence: list[dict]) -> str:
    if status == "pass" and any(
            item["basis"] != "operator-observed"
            or item["path"].startswith("REPLACE/")
            or item["sha256"] == "0" * 64
            for item in evidence):
        return "unqualified"
    return status


def _status_row(value: Any, label: str, blockers: list[str]) -> tuple[str, list[dict]]:
    row = _strict_object(value, {"status", "evidence"}, label)
    status = row["status"]
    if not isinstance(status, str) or status not in STATUSES:
        raise ReceiptError(f"{label}.status must be pass, fail, blocked or not-run")
    evidence = _evidence(row["evidence"], label)
    if _effective_status(status, evidence) == "unqualified":
        blockers.append(f"{label}: non-observed or placeholder evidence cannot qualify")
    return status, evidence


def _clouds(value: Any) -> tuple[str, ...]:
    if not isinstance(value, dict) or not set(value) or not set(value) <= {"aws", "azure"}:
        raise ReceiptError("targets must contain aws and/or azure")
    return tuple(sorted(value))


def _target(cloud: str, value: Any) -> dict:
    row = _strict_object(value, {"target_id", "region", "fingerprint_sha256", "target_confirmed"},
                         f"targets.{cloud}")
    target_id = _text(row["target_id"], f"targets.{cloud}.target_id", 200)
    region = _text(row["region"], f"targets.{cloud}.region", 100)
    fingerprint = _digest(row["fingerprint_sha256"], f"targets.{cloud}.fingerprint_sha256")
    if type(row["target_confirmed"]) is not bool:
        raise ReceiptError(f"targets.{cloud}.target_confirmed must be boolean")
    if cloud == "aws":
        if not AWS_ACCOUNT.fullmatch(target_id) or len(set(target_id)) == 1:
            raise ReceiptError("targets.aws.target_id must be a non-placeholder 12-digit account ID")
    else:
        if not UUID.fullmatch(target_id) or target_id.lower() == "00000000-0000-0000-0000-000000000000":
            raise ReceiptError("targets.azure.target_id must be a non-placeholder subscription GUID")
    return {"target_id": target_id, "region": region, "fingerprint_sha256": fingerprint,
            "target_confirmed": row["target_confirmed"]}


def _check_map(value: Any, names: tuple[str, ...], label: str, blockers: list[str]) -> dict:
    if not isinstance(value, dict) or set(value) != set(names):
        raise ReceiptError(f"{label} must contain exactly: {', '.join(names)}")
    result = {}
    for name in names:
        status, ev = _status_row(value[name], f"{label}.{name}", blockers)
        result[name] = {"status": status, "evidence": ev}
        if status != "pass":
            blockers.append(f"{label}.{name}={status}")
    return result


def _catalog_contract(case_id: str) -> tuple[tuple[str, ...], str] | None:
    """Bind catalog cases to the official brief and exact required provider roots."""
    case = CASES / case_id
    if not case.exists():
        return None
    rubric, brief = case / "rubric.json", case / "HLD.docx"
    if case.is_symlink() or any(p.is_symlink() or not p.is_file() for p in (rubric, brief)):
        raise ReceiptError("catalog brief and rubric must be regular files")
    try:
        with rubric.open("rb") as file:
            raw_rubric = file.read(MAX_BYTES + 1)
        with brief.open("rb") as file:
            raw_brief = file.read(8 * MAX_BYTES + 1)
        if len(raw_rubric) > MAX_BYTES or len(raw_brief) > 8 * MAX_BYTES:
            raise ReceiptError("catalog case exceeds the permitted file size")
        clouds = CASE_CLOUDS[json.loads(raw_rubric, object_pairs_hook=_no_duplicate_pairs)["target"]]
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise ReceiptError("catalog case has an unreadable brief or target contract") from exc
    return clouds, hashlib.sha256(raw_brief).hexdigest()


def validate_receipt(receipt: Any) -> dict:
    """Return a consistency summary; never certify production readiness."""
    top = _strict_object(receipt, {"schema_version", "scope", "case_id", "brief_sha256",
                                   "candidate", "reviewer", "targets", "local_checks", "sandbox"},
                         "receipt")
    if type(top["schema_version"]) is not int or top["schema_version"] != 1:
        raise ReceiptError("schema_version must be integer 1")
    if top["scope"] != "sandbox-only":
        raise ReceiptError("scope must be sandbox-only; production claims are not supported")
    case_id = _text(top["case_id"], "case_id", 60)
    if not CASE_ID.fullmatch(case_id):
        raise ReceiptError("case_id must be a lowercase stable slug")
    brief_hash = _digest(top["brief_sha256"], "brief_sha256")
    blockers: list[str] = []
    if brief_hash == "0" * 64:
        blockers.append("brief_sha256 is an unfilled template placeholder")

    candidate = _strict_object(top["candidate"], {"repository", "commit_sha", "artifact_sha256"},
                               "candidate")
    repository = _text(candidate["repository"], "candidate.repository", 200)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ReceiptError("candidate.repository must use owner/repository form")
    if _is_placeholder(repository):
        blockers.append("candidate.repository is an unfilled template placeholder")
    commit = _text(candidate["commit_sha"], "candidate.commit_sha", 64)
    if not COMMIT.fullmatch(commit):
        raise ReceiptError("candidate.commit_sha must be a full 40- or 64-character commit")
    artifact_hash = _digest(candidate["artifact_sha256"], "candidate.artifact_sha256")
    if artifact_hash == "0" * 64:
        blockers.append("candidate.artifact_sha256 is an unfilled template placeholder")
    if set(commit) == {"0"}:
        blockers.append("candidate.commit_sha is an unfilled template placeholder")

    reviewer = _strict_object(top["reviewer"], {"id", "independent", "candidate_author",
                                               "reviewed_brief_sha256", "reviewed_commit_sha",
                                               "reviewed_artifact_sha256"},
                              "reviewer")
    reviewer_id = _text(reviewer["id"], "reviewer.id", 200)
    if _is_placeholder(reviewer_id):
        blockers.append("reviewer.id is an unfilled template placeholder")
    if type(reviewer["independent"]) is not bool or type(reviewer["candidate_author"]) is not bool:
        raise ReceiptError("reviewer independence and candidate_author must be booleans")
    if not reviewer["independent"] or reviewer["candidate_author"]:
        blockers.append("reviewer: independent, non-author review is not attested")
    if reviewer["reviewed_commit_sha"] != commit:
        raise ReceiptError("reviewer must review the exact candidate commit")
    if reviewer["reviewed_brief_sha256"] != brief_hash:
        raise ReceiptError("reviewer must review the exact brief revision")
    if reviewer["reviewed_artifact_sha256"] != artifact_hash:
        raise ReceiptError("reviewer must review the exact candidate artifact digest")

    target_names = _clouds(top["targets"])
    catalog = _catalog_contract(case_id)
    if catalog is not None:
        catalog_clouds, catalog_digest = catalog
        if target_names != catalog_clouds:
            raise ReceiptError("receipt target roots do not match the catalog case")
        if brief_hash != catalog_digest:
            blockers.append("brief_sha256 does not match the checked-out catalog brief")
    targets = {cloud: _target(cloud, top["targets"][cloud]) for cloud in target_names}
    for cloud, target in targets.items():
        if not target["target_confirmed"]:
            blockers.append(f"targets.{cloud}: sandbox target identity is not confirmed")
        if target["fingerprint_sha256"] == "0" * 64 or _is_placeholder(target["region"]):
            blockers.append(f"targets.{cloud}: target fingerprint or region is an unfilled placeholder")
        if cloud == "aws" and target["target_id"] == "123456789012":
            blockers.append("targets.aws: example account ID cannot qualify")
        if cloud == "azure" and len(set(target["target_id"].replace("-", "").lower())) == 1:
            blockers.append("targets.azure: repeated-digit subscription ID cannot qualify")

    local = top["local_checks"]
    if not isinstance(local, dict) or set(local) != set(target_names):
        raise ReceiptError("local_checks must include exactly the declared provider roots")
    local_results = {}
    for cloud in target_names:
        local_root = _strict_object(local[cloud], {"brief_sha256", "candidate_commit_sha",
                                                   "candidate_artifact_sha256", "runner_id", "checks"},
                                    f"local_checks.{cloud}")
        if (local_root["brief_sha256"] != brief_hash
                or local_root["candidate_commit_sha"] != commit
                or local_root["candidate_artifact_sha256"] != artifact_hash):
            raise ReceiptError(f"local_checks.{cloud} must bind to the exact brief and candidate revisions")
        local_runner = _text(local_root["runner_id"], f"local_checks.{cloud}.runner_id", 200)
        if _is_placeholder(local_runner):
            blockers.append(f"local_checks.{cloud}.runner_id is an unfilled template placeholder")
        local_results[cloud] = _check_map(local_root["checks"], LOCAL_CHECKS,
                                          f"local_checks.{cloud}.checks", blockers)

    sandbox = top["sandbox"]
    if not isinstance(sandbox, dict) or set(sandbox) != set(target_names):
        raise ReceiptError("sandbox must include exactly the declared provider targets")
    sandbox_results = {}
    applied_any = False
    for cloud in target_names:
        row = _strict_object(sandbox[cloud], {"target_id", "region", "fingerprint_sha256",
                                             "target_confirmed", "brief_sha256", "candidate_commit_sha",
                                             "candidate_artifact_sha256", "plan", "apply", "probes",
                                             "recovery", "cleanup"},
                             f"sandbox.{cloud}")
        target = targets[cloud]
        if (row["brief_sha256"] != brief_hash or row["candidate_commit_sha"] != commit
                or row["candidate_artifact_sha256"] != artifact_hash):
            raise ReceiptError(f"sandbox.{cloud} must bind all evidence to the exact brief and candidate revisions")
        for key in ("target_id", "region", "fingerprint_sha256", "target_confirmed"):
            if row[key] != target[key]:
                raise ReceiptError(f"sandbox.{cloud}.{key} does not match declared target")
        plan = _strict_object(row["plan"], {"status", "plan_sha256", "brief_sha256", "candidate_commit_sha",
                                            "candidate_artifact_sha256", "target_id", "region",
                                            "fingerprint_sha256", "target_confirmed", "approval_id", "approved_by",
                                            "runner_id", "evidence"},
                              f"sandbox.{cloud}.plan")
        plan_status, plan_ev = _status_row({"status": plan["status"], "evidence": plan["evidence"]},
                                           f"sandbox.{cloud}.plan", blockers)
        if plan_status == "pass":
            plan_hash = _digest(plan["plan_sha256"], f"sandbox.{cloud}.plan.plan_sha256")
            if all(item["basis"] == "operator-observed" for item in plan_ev) and plan_hash not in {item["sha256"] for item in plan_ev}:
                raise ReceiptError(f"sandbox.{cloud}.plan must cite the exact saved plan digest")
            if plan_hash == "0" * 64:
                blockers.append(f"sandbox.{cloud}.plan plan_sha256 is an unfilled placeholder")
            if plan["brief_sha256"] != brief_hash:
                raise ReceiptError(f"sandbox.{cloud}.plan does not bind to the exact HLD brief")
            if plan["candidate_commit_sha"] != commit or plan["candidate_artifact_sha256"] != artifact_hash:
                raise ReceiptError(f"sandbox.{cloud}.plan does not bind to candidate commit and artifact")
            if any(plan[key] != target[key] for key in
                   ("target_id", "region", "fingerprint_sha256", "target_confirmed")):
                raise ReceiptError(f"sandbox.{cloud}.plan target mismatch")
            approval_id = _text(plan["approval_id"], f"sandbox.{cloud}.plan.approval_id", 300)
            approved_by = _text(plan["approved_by"], f"sandbox.{cloud}.plan.approved_by", 200)
            runner_id = _text(plan["runner_id"], f"sandbox.{cloud}.plan.runner_id", 200)
            if any(_is_placeholder(value) for value in (approval_id, approved_by, runner_id)):
                blockers.append(f"sandbox.{cloud}.plan approval or runner identity is an unfilled placeholder")
        else:
            plan_hash = None
            approval_id = None
            approved_by = None
            runner_id = None
            blockers.append(f"sandbox.{cloud}.plan={plan_status}")

        apply = _strict_object(row["apply"], {"status", "plan_sha256", "brief_sha256", "candidate_commit_sha",
                                              "target_id", "region", "fingerprint_sha256",
                                              "target_confirmed", "approval_id", "actor_id", "runner_id", "evidence"},
                               f"sandbox.{cloud}.apply")
        apply_status, apply_ev = _status_row({"status": apply["status"], "evidence": apply["evidence"]},
                                             f"sandbox.{cloud}.apply", blockers)
        if apply_status == "pass":
            applied_any = True
            if not plan_hash or apply["plan_sha256"] != plan_hash:
                raise ReceiptError(f"sandbox.{cloud}.apply must use the exact reviewed saved plan")
            if not ({item["sha256"] for item in apply_ev} - {item["sha256"] for item in plan_ev}):
                raise ReceiptError(f"sandbox.{cloud}.apply must cite an execution record distinct from plan evidence")
            if apply["approval_id"] != approval_id:
                raise ReceiptError(f"sandbox.{cloud}.apply must use the approval for the reviewed plan")
            if apply["brief_sha256"] != brief_hash:
                raise ReceiptError(f"sandbox.{cloud}.apply brief mismatch")
            if apply["candidate_commit_sha"] != commit:
                raise ReceiptError(f"sandbox.{cloud}.apply commit mismatch")
            if any(apply[key] != target[key] for key in
                   ("target_id", "region", "fingerprint_sha256", "target_confirmed")):
                raise ReceiptError(f"sandbox.{cloud}.apply target mismatch")
            actor_id = _text(apply["actor_id"], f"sandbox.{cloud}.apply.actor_id", 200)
            apply_runner = _text(apply["runner_id"], f"sandbox.{cloud}.apply.runner_id", 200)
            if _is_placeholder(actor_id):
                blockers.append(f"sandbox.{cloud}.apply.actor_id is an unfilled template placeholder")
            if apply_runner != runner_id:
                raise ReceiptError(f"sandbox.{cloud}.apply runner must match the plan runner")
        else:
            blockers.append(f"sandbox.{cloud}.apply={apply_status}")

        probes = _check_map(row["probes"], PROBE_CHECKS, f"sandbox.{cloud}.probes", blockers)
        recovery = _check_map(row["recovery"], RECOVERY_CHECKS, f"sandbox.{cloud}.recovery", blockers)

        cleanup = _strict_object(row["cleanup"], {"status", "outcome", "owner",
                                                   "cleanup_approval_id", "teardown_plan_sha256",
                                                   "state_readback_sha256", "disposition_approval_id",
                                                   "disposition_approval_sha256", "evidence"},
                                  f"sandbox.{cloud}.cleanup")
        cleanup_status, cleanup_ev = _status_row({"status": cleanup["status"], "evidence": cleanup["evidence"]},
                                                 f"sandbox.{cloud}.cleanup", blockers)
        outcome = cleanup["outcome"]
        if cleanup_status == "pass":
            if not isinstance(outcome, str) or outcome not in {"removed", "retained-approved"}:
                raise ReceiptError(f"sandbox.{cloud}.cleanup outcome must be removed or retained-approved")
            cleanup_owner = _text(cleanup["owner"], f"sandbox.{cloud}.cleanup.owner", 200)
            if _is_placeholder(cleanup_owner):
                blockers.append(f"sandbox.{cloud}.cleanup.owner is an unfilled template placeholder")
            cleanup_approval_id = _text(cleanup["cleanup_approval_id"],
                                        f"sandbox.{cloud}.cleanup.cleanup_approval_id", 300)
            if _is_placeholder(cleanup_approval_id):
                blockers.append(f"sandbox.{cloud}.cleanup approval ID is an unfilled template placeholder")
            if approval_id is not None and cleanup_approval_id == approval_id:
                raise ReceiptError(f"sandbox.{cloud}.cleanup requires authorization separate from apply")
            teardown_hash = _digest(cleanup["teardown_plan_sha256"],
                                    f"sandbox.{cloud}.cleanup.teardown_plan_sha256")
            readback_hash = _digest(cleanup["state_readback_sha256"],
                                    f"sandbox.{cloud}.cleanup.state_readback_sha256")
            if teardown_hash == readback_hash:
                raise ReceiptError(f"sandbox.{cloud}.cleanup needs distinct teardown-plan and state-readback artifacts")
            cited_hashes = {item["sha256"] for item in cleanup_ev}
            if teardown_hash not in cited_hashes or readback_hash not in cited_hashes:
                raise ReceiptError(f"sandbox.{cloud}.cleanup evidence must cite teardown plan and post-cleanup state readback")
            if outcome == "retained-approved":
                disposition_id = _text(cleanup["disposition_approval_id"],
                                       f"sandbox.{cloud}.cleanup.disposition_approval_id", 300)
                disposition_hash = _digest(cleanup["disposition_approval_sha256"],
                                           f"sandbox.{cloud}.cleanup.disposition_approval_sha256")
                if _is_placeholder(disposition_id):
                    blockers.append(f"sandbox.{cloud}.cleanup disposition approval ID is an unfilled placeholder")
                if disposition_id in {cleanup_approval_id, approval_id}:
                    raise ReceiptError(f"sandbox.{cloud}.cleanup retained-resource disposition needs separate approval")
                if disposition_hash not in cited_hashes:
                    raise ReceiptError(f"sandbox.{cloud}.cleanup evidence must cite retained-resource disposition approval")
            elif cleanup["disposition_approval_id"] is not None or cleanup["disposition_approval_sha256"] is not None:
                raise ReceiptError("removed cleanup must not claim a retained-resource disposition approval")
        else:
            if outcome is not None:
                raise ReceiptError(f"sandbox.{cloud}.cleanup outcome must be null unless passed")
            blockers.append(f"sandbox.{cloud}.cleanup={cleanup_status}")

        sandbox_results[cloud] = {
            "plan": _effective_status(plan_status, plan_ev),
            "apply": _effective_status(apply_status, apply_ev),
            "probes": {name: _effective_status(**item) for name, item in probes.items()},
            "recovery": {name: _effective_status(**item) for name, item in recovery.items()},
            "cleanup": {"status": _effective_status(cleanup_status, cleanup_ev),
                        "outcome": outcome if _effective_status(cleanup_status, cleanup_ev) == "pass" else None},
        }

    for cloud, checks in local_results.items():
        if not all(row["status"] == "pass" for row in checks.values()):
            blockers.append(f"local_checks.{cloud}: incomplete")
    complete = not blockers and applied_any
    raw = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return {
        "receipt_sha256": hashlib.sha256(raw).hexdigest(),
        "case_id": case_id,
        "scope": "sandbox-only",
        "brief_sha256": brief_hash,
        "candidate_commit_sha": commit,
        "candidate_artifact_sha256": artifact_hash,
        "evidence_completeness": "complete-operator-attested" if complete else "incomplete",
        "provider_roots": list(target_names),
        "target_fingerprints_sha256": {
            cloud: targets[cloud]["fingerprint_sha256"] for cloud in target_names
        },
        "local_checks": {
            cloud: {name: _effective_status(**row) for name, row in local_results[cloud].items()}
            for cloud in target_names
        },
        "sandbox_results": sandbox_results,
        "blockers": sorted(set(blockers)),
        "candidate_code_executed_by_this_tool": False,
        "terraform_executed_by_this_tool": False,
        "candidate_source_read_by_this_tool": False,
        "evidence_references_read_by_this_tool": False,
        "cloud_mutations_performed_by_this_tool": False,
        "evidence_authenticity_cryptographically_verified": False,
        "cloud_state_independently_read_back_by_this_tool": False,
        "production_readiness": "not-assessed",
        "production_approval": False,
        "qualification_scope": (
            "Receipt completeness and cross-binding only; evidence provenance is self-reported. "
            "A complete sandbox record is not production readiness, security certification, "
            "or proof that referenced artifacts are authentic."
        ),
    }


def _read_receipt(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ReceiptError("receipt must be a regular, non-symlink file")
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    except OSError:
        raise
    if len(raw) > MAX_BYTES:
        raise ReceiptError("receipt exceeds the size limit")
    try:
        value = json.loads(raw, object_pairs_hook=_no_duplicate_pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ReceiptError("non-finite JSON value")))
    except ReceiptError:
        raise
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ReceiptError("receipt is not supported JSON") from exc
    if not isinstance(value, dict):
        raise ReceiptError("receipt must contain a JSON object")
    return value


def _no_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReceiptError("receipt contains a duplicate JSON key")
        result[key] = value
    return result


def template_receipt(case_id: str, clouds: tuple[str, ...]) -> dict:
    """Create a deliberately incomplete, non-qualifying JSON starting point."""
    if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id):
        raise ReceiptError("case ID must be a lowercase stable slug")
    if (not clouds or not all(isinstance(cloud, str) for cloud in clouds)
            or len(set(clouds)) != len(clouds)
            or any(cloud not in {"aws", "azure"} for cloud in clouds)):
        raise ReceiptError("choose aws, azure or both")
    commit = "0" * 40
    artifact_hash = "0" * 64
    brief_hash = "0" * 64

    def evidence(name: str) -> list[dict]:
        return [{"path": f"REPLACE/{name}.json", "sha256": "0" * 64,
                 "note": "Template placeholder; replace with observed evidence",
                 "basis": "template"}]

    def check(names: tuple[str, ...], prefix: str) -> dict:
        return {name: {"status": "not-run", "evidence": evidence(f"{prefix}-{name}")}
                for name in names}

    targets = {}
    local_checks = {}
    sandbox = {}
    for cloud in sorted(clouds):
        target = {
            "target_id": "123456789012" if cloud == "aws" else "11111111-1111-1111-1111-111111111111",
            "region": "REPLACE_WITH_ISOLATED_SANDBOX_REGION",
            "fingerprint_sha256": "0" * 64,
            "target_confirmed": False,
        }
        targets[cloud] = target
        local_checks[cloud] = {
            "brief_sha256": brief_hash,
            "candidate_commit_sha": commit,
            "candidate_artifact_sha256": artifact_hash,
            "runner_id": "REPLACE_WITH_LOCAL_CI_RUNNER_ID",
            "checks": check(LOCAL_CHECKS, f"local-{cloud}"),
        }
        sandbox[cloud] = {
            **target,
            "brief_sha256": brief_hash,
            "candidate_commit_sha": commit,
            "candidate_artifact_sha256": artifact_hash,
            "plan": {
                "status": "not-run", "plan_sha256": "0" * 64,
                "brief_sha256": brief_hash, "candidate_commit_sha": commit,
                "candidate_artifact_sha256": artifact_hash, **target,
                "approval_id": "REPLACE_WITH_SANDBOX_APPROVAL_ID",
                "approved_by": "REPLACE_WITH_APPROVER", "runner_id": "REPLACE_WITH_RUNNER_ID",
                "evidence": evidence(f"sandbox-{cloud}-plan"),
            },
            "apply": {
                "status": "not-run", "plan_sha256": "0" * 64,
                "brief_sha256": brief_hash, "candidate_commit_sha": commit, **target,
                "approval_id": "REPLACE_WITH_SANDBOX_APPROVAL_ID",
                "actor_id": "REPLACE_WITH_APPLY_ACTOR", "runner_id": "REPLACE_WITH_RUNNER_ID",
                "evidence": evidence(f"sandbox-{cloud}-apply"),
            },
            "probes": check(PROBE_CHECKS, f"sandbox-{cloud}-probe"),
            "recovery": check(RECOVERY_CHECKS, f"sandbox-{cloud}-recovery"),
            "cleanup": {
                "status": "not-run", "outcome": None,
                "owner": "REPLACE_WITH_CLEANUP_OWNER",
                "cleanup_approval_id": "REPLACE_WITH_SEPARATE_CLEANUP_APPROVAL_ID",
                "teardown_plan_sha256": "0" * 64, "state_readback_sha256": "0" * 64,
                "disposition_approval_id": None, "disposition_approval_sha256": None,
                "evidence": evidence(f"sandbox-{cloud}-cleanup"),
            },
        }
    return {
        "schema_version": 1,
        "scope": "sandbox-only",
        "case_id": case_id,
        "brief_sha256": brief_hash,
        "candidate": {"repository": "REPLACE_WITH_OWNER/REPOSITORY",
                      "commit_sha": commit, "artifact_sha256": artifact_hash},
        "reviewer": {"id": "REPLACE_WITH_INDEPENDENT_REVIEWER", "independent": False,
                     "candidate_author": False, "reviewed_brief_sha256": brief_hash,
                     "reviewed_commit_sha": commit, "reviewed_artifact_sha256": artifact_hash},
        "targets": targets,
        "local_checks": local_checks,
        "sandbox": sandbox,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=("Example: python tools/enterprise_readiness.py check --receipt sandbox-receipt.json\n"
                "Record local fmt/validate/Terraform tests, schema/mock/application tests, image build, dependency, secret, vulnerability and IaC-policy checks for every provider root. "
                "Each evidence entry is {path, sha256, note, basis}; `basis` must be `operator-observed` to qualify. A locally observed mock test may qualify as a local check; a fixture/mock/template/synthetic-example presented as deployment evidence does not.\n"
                "For each sandbox target, bind plan and apply to the exact brief SHA-256, candidate commit/artifact SHA-256, target fingerprint, saved-plan SHA-256 and approval ID. Use the same runner ID for plan and apply. Record allowed/denied/performance probes and rollback/data-restore evidence. Cleanup requires a separate cleanup approval plus distinct teardown-plan and post-cleanup readback evidence; retained resources need a further disposition approval and evidence.\n"
                "Start with `template --case-id aws-private-worker --clouds aws --out receipt.json`; it writes a deliberately incomplete template. Replace every placeholder, then run `check`.\n"
                "Exit 0 means the operator-attested sandbox receipt is complete and internally consistent. "
                "Exit 1 means one or more gates are failed/blocked/not-run. Exit 2 means malformed input. "
                "Neither result certifies production readiness. Evidence provenance is self-reported and not verified by this tool.")
    )
    sub = parser.add_subparsers(dest="command", required=True)
    make_template = sub.add_parser("template", help="write an incomplete JSON receipt (never qualifies as a pass)")
    make_template.add_argument("--case-id", required=True, help="stable lowercase case slug")
    make_template.add_argument("--clouds", choices=("aws", "azure", "both"), required=True)
    make_template.add_argument("--out", type=Path, help="write to a new file instead of stdout")
    check = sub.add_parser("check", help="check receipt schema and cross-bindings (does not execute anything)")
    check.add_argument("--receipt", required=True, type=Path)
    check.add_argument("--out", type=Path, help="write JSON summary to a file instead of stdout")
    args = parser.parse_args(argv)
    try:
        if args.command == "template":
            clouds = ("aws", "azure") if args.clouds == "both" else (args.clouds,)
            receipt = template_receipt(args.case_id, clouds)
            rendered = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
            if args.out:
                if args.out.exists() or args.out.is_symlink():
                    parser.error("refusing to overwrite an existing template")
                args.out.write_text(rendered, encoding="utf-8")
            else:
                print(rendered, end="")
            return 0
        result = validate_receipt(_read_receipt(args.receipt))
        text = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if args.out:
            if args.out.exists() or args.out.is_symlink():
                parser.error("refusing to overwrite an existing summary")
            args.out.write_text(text, encoding="utf-8")
        else:
            print(text, end="")
        return 0 if result["evidence_completeness"] == "complete-operator-attested" else 1
    except (OSError, ReceiptError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
