"""Create a non-overwriting draft and unfinished evaluation cases."""

import argparse
import json
from pathlib import Path
from string import Template

import yaml

from skillset import CATEGORIES, ROOT, valid_name


def create_skill(root: Path, name: str, description: str, owner: str = "unassigned") -> Path:
    if not valid_name(name):
        raise ValueError("name must be lowercase/hyphenated and 1-64 characters")
    if not description.strip() or len(description) > 1024:
        raise ValueError("description must contain 1-1024 characters")
    if not owner.strip():
        raise ValueError("owner must not be empty")
    package = root / "skills" / name
    cases = root / "evals" / name
    # Reject linked parents and both destination collisions before creating files.
    for destination in (package, cases):
        if destination.exists() or destination.is_symlink():
            raise ValueError(f"destination already exists: {destination}")
        if not destination.resolve().is_relative_to(root.resolve()):
            raise ValueError("destination escapes repository")
    body = Template((ROOT / "templates" / "skill-body.md").read_text(encoding="utf-8"))
    header = {
        "name": name,
        "description": description.strip(),
        "license": "MIT",
        "metadata": {
            "skillset-version": "0.1.0",
            "skillset-status": "draft",
            "skillset-owner": owner.strip(),
        },
    }
    records = []
    for category, minimum in CATEGORIES.items():
        for number in range(1, minimum + 1):
            records.append({
                "id": f"{category}-{number:02d}",
                "category": category,
                "prompt": "REPLACE_ME: a realistic task for this category",
                "context": "REPLACE_ME: supplied inputs and available capabilities",
                "expected_activation": category != "negative",
                "critical": category in {"negative", "injection"},
                "pass_criteria": ["REPLACE_ME: an observable task-specific outcome"],
            })
    package.mkdir(parents=True, exist_ok=False)
    cases.mkdir(parents=True, exist_ok=False)
    entrypoint = "---\n" + yaml.safe_dump(header, sort_keys=False, allow_unicode=True)
    entrypoint += "---\n\n" + body.substitute(title=name.replace("-", " ").title())
    (package / "SKILL.md").write_text(entrypoint, encoding="utf-8", newline="\n")
    (cases / "cases.json").write_text(
        json.dumps({"schema_version": 1, "skill": name, "cases": records}, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--description", required=True)
    parser.add_argument("--owner", default="unassigned")
    args = parser.parse_args()
    try:
        package = create_skill(ROOT, args.name, args.description, args.owner)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Created draft: {package}")
    print("Complete the TODOs and cases; validation intentionally fails until they are filled.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
