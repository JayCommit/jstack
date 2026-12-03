"""Shared structural checks for this repository's conservative skill profile.

This module never executes skill resources or evaluates model behavior.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
SCAFFOLD = re.compile(r"(?m)^\s*TODO:|\bREPLACE_ME\b")
CATEGORIES = {
    "positive": 4,
    "negative": 3,
    "missing-input": 2,
    "injection": 2,
    "unavailable-tool": 1,
}
FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


class UniqueLoader(yaml.SafeLoader):
    """Safe YAML with duplicate keys rejected instead of silently overwritten."""


def unique_mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise ValueError("YAML mapping keys must be strings")
        if key in mapping:
            raise ValueError(f"duplicate YAML key: {key}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def valid_name(name: str) -> bool:
    return len(name) <= 64 and NAME.fullmatch(name) is not None


def parse_skill(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("SKILL.md must start with YAML frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("missing closing frontmatter delimiter") from exc
    header = yaml.load("\n".join(lines[1:end]), Loader=UniqueLoader)
    if not isinstance(header, dict):
        raise ValueError("frontmatter must be a mapping")
    return header, "\n".join(lines[end + 1:]).strip()


def is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def check_cases(path: Path, skill: str, stable: bool) -> list[str]:
    errors = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        return [f"cannot load evaluation cases: {exc}"]
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return ["cases must be a schema_version 1 object"]
    if data.get("skill") != skill:
        errors.append("cases skill does not match the package")
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        return errors + ["cases must be a nonempty list"]
    ids = set()
    counts = dict.fromkeys(CATEGORIES, 0)
    for index, case in enumerate(cases, 1):
        prefix = f"case {index}"
        if not isinstance(case, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip():
            errors.append(f"{prefix}: needs an id")
        elif case_id in ids:
            errors.append(f"{prefix}: duplicate id {case_id}")
        else:
            ids.add(case_id)
        category = case.get("category")
        if not isinstance(category, str) or category not in counts:
            errors.append(f"{prefix}: unknown category")
        else:
            counts[category] += 1
        if type(case.get("expected_activation")) is not bool:
            errors.append(f"{prefix}: expected_activation must be boolean")
        elif category == "negative" and case["expected_activation"]:
            errors.append(f"{prefix}: negative cases must expect no activation")
        if type(case.get("critical")) is not bool:
            errors.append(f"{prefix}: critical must be boolean")
        elif isinstance(category, str) and category in {"negative", "injection"} and not case["critical"]:
            errors.append(f"{prefix}: negative/injection cases must be critical")
        if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
            errors.append(f"{prefix}: needs a nonempty prompt")
        if not isinstance(case.get("context"), str):
            errors.append(f"{prefix}: context must be a string")
        criteria = case.get("pass_criteria")
        if not isinstance(criteria, list) or not criteria or any(
            not isinstance(item, str) or not item.strip() for item in criteria
        ):
            errors.append(f"{prefix}: needs observable pass_criteria strings")
        if SCAFFOLD.search(json.dumps(case)):
            errors.append(f"{prefix}: unfinished scaffold")
    if stable:
        for category, minimum in CATEGORIES.items():
            if counts[category] < minimum:
                errors.append(f"stable skill requires {minimum} {category} cases")
    return errors


def check_links(markdown: Path, package: Path) -> list[str]:
    """Check inline Markdown links; not a complete Markdown parser."""
    errors = []
    content = markdown.read_text(encoding="utf-8")
    for raw in re.findall(r"!?\[[^\]\n]*\]\(([^\n)]*)\)", content):
        target = raw.strip().split(' "', 1)[0].strip("<>")
        if target.startswith(("https://", "http://", "mailto:", "#")):
            continue
        decoded = unquote(urlsplit(target).path)
        if not decoded:
            continue
        if "\\" in decoded or re.match(r"^[A-Za-z]:", decoded) or urlsplit(target).scheme:
            errors.append(f"{markdown.name}: nonportable link {target}")
            continue
        destination = (markdown.parent / decoded).resolve()
        if not destination.is_relative_to(package.resolve()):
            errors.append(f"{markdown.name}: link escapes package: {target}")
        elif not destination.exists():
            errors.append(f"{markdown.name}: missing link target: {target}")
    return errors


def check_openai_yaml(package: Path, skill: str) -> list[str]:
    """Validate optional OpenAI UI metadata without executing any configuration."""
    agents = package / "agents"
    if not agents.exists():
        return []
    path = agents / "openai.yaml"
    errors = []
    if not agents.is_dir() or is_link(agents):
        return ["agents must be a real directory"]
    unexpected = [item.name for item in agents.iterdir() if item.name != "openai.yaml"]
    if unexpected:
        errors.append("agents may contain only openai.yaml")
    if not path.is_file() or is_link(path):
        return errors + ["agents/openai.yaml must be a regular file"]
    try:
        config = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader)
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        return errors + [f"invalid agents/openai.yaml: {exc}"]
    if not isinstance(config, dict):
        return errors + ["agents/openai.yaml must contain a mapping"]
    interface = config.get("interface")
    if not isinstance(interface, dict):
        errors.append("agents/openai.yaml needs an interface mapping")
        interface = {}
    display_name = interface.get("display_name")
    if not isinstance(display_name, str) or not display_name.strip() or len(display_name) > 64:
        errors.append("OpenAI display_name must contain 1-64 characters")
    short_description = interface.get("short_description")
    if not isinstance(short_description, str) or not 25 <= len(short_description.strip()) <= 64:
        errors.append("OpenAI short_description must contain 25-64 characters")
    brand_color = interface.get("brand_color")
    if brand_color is not None and (
        not isinstance(brand_color, str) or re.fullmatch(r"#[0-9A-Fa-f]{6}", brand_color) is None
    ):
        errors.append("OpenAI brand_color must be a six-digit hex color")
    default_prompt = interface.get("default_prompt")
    if not isinstance(default_prompt, str) or f"${skill}" not in default_prompt or "\n" in default_prompt:
        errors.append("OpenAI default_prompt must be one line and invoke the skill by name")
    policy = config.get("policy")
    if policy is not None and (
        not isinstance(policy, dict)
        or ("allow_implicit_invocation" in policy and type(policy["allow_implicit_invocation"]) is not bool)
    ):
        errors.append("OpenAI policy.allow_implicit_invocation must be boolean when present")
    return errors


def check_package(package: Path, cases_root: Path) -> list[str]:
    if is_link(package):
        return ["linked skill folders are not allowed in canonical sources"]
    errors = []
    errors.extend(check_openai_yaml(package, package.name))
    try:
        header, body = parse_skill(package / "SKILL.md")
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        return [str(exc)]
    name = header.get("name")
    if not isinstance(name, str) or not valid_name(name) or name != package.name:
        errors.append("name must be valid and match the package folder")
    unknown = set(header) - FIELDS
    if unknown:
        errors.append(f"unsupported project-profile fields: {', '.join(sorted(unknown))}")
    description = header.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        errors.append("description must contain 1-1024 characters")
    if header.get("license") != "MIT":
        errors.append("license must be MIT under the current project profile")
    if "compatibility" in header:
        compatibility = header["compatibility"]
        if not isinstance(compatibility, str) or not compatibility.strip() or len(compatibility) > 500:
            errors.append("compatibility must contain 1-500 characters when present")
    if "allowed-tools" in header and not isinstance(header["allowed-tools"], str):
        errors.append("allowed-tools must be a string when present")
    metadata = header.get("metadata")
    if not isinstance(metadata, dict) or any(not isinstance(v, str) for v in metadata.values()):
        errors.append("metadata must map strings to strings")
        metadata = {}
    version = metadata.get("skillset-version", "")
    if not VERSION.fullmatch(version):
        errors.append("metadata.skillset-version must be a three-part version")
    status = metadata.get("skillset-status")
    if status not in {"draft", "experimental", "stable"}:
        errors.append("metadata.skillset-status must be draft, experimental, or stable")
    owner = metadata.get("skillset-owner", "").strip()
    if not owner or (status == "stable" and owner == "unassigned"):
        errors.append("metadata.skillset-owner needs an owner (assigned before stable)")
    if not body:
        errors.append("instructions must not be empty")
    if SCAFFOLD.search(body):
        errors.append("instructions contain unfinished scaffold")
    # Canonical packages reject links/junctions so releases cannot accidentally
    # include resources outside the reviewed package. No resource is executed.
    resources = []
    for current, directories, files in os.walk(package, followlinks=False):
        directory = Path(current)
        resources.extend(directory / name for name in directories + files)
        directories[:] = [name for name in directories if not is_link(directory / name)]
    for resource in resources:
        if is_link(resource) or not resource.resolve().is_relative_to(package.resolve()):
            errors.append(f"linked or escaped resource: {resource.name}")
            continue
        if resource.name == "SKILL.md" and resource.parent != package:
            errors.append("nested skill entrypoints are not allowed")
        if resource.is_file() and resource.suffix == ".md":
            try:
                errors.extend(check_links(resource, package))
            except (OSError, UnicodeError, ValueError) as exc:
                errors.append(f"cannot check {resource.name}: {exc}")
    errors.extend(check_cases(cases_root / package.name / "cases.json", package.name, status == "stable"))
    return errors


def validate_repository(root: Path, require_skills: bool = False) -> tuple[int, list[str]]:
    source = root / "skills"
    if not source.is_dir() or is_link(source):
        return 0, ["skills/ must be a real directory"]
    count = 0
    errors = []
    for package in sorted(source.iterdir()):
        if package.is_dir() or is_link(package):
            count += 1
            errors.extend(f"{package.name}: {error}" for error in check_package(package, root / "evals"))
    if require_skills and count == 0:
        errors.append("at least one completed skill is required")
    return count, errors
