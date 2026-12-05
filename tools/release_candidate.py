"""Build offline, reproducible packages from a committed source revision.

This is a packaging receipt, not signed provenance or approval to publish.
Use only a reviewed source repository. No network or global installs.
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

import package_skill
from skillset import ROOT, VERSION, valid_name

FULL_SHA = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=30)


def source_at(root: Path, revision: str, out: Path) -> tuple[str, str]:
    if not FULL_SHA.fullmatch(revision):
        raise ValueError("Pass the complete reviewed commit SHA, not a moving ref")
    commit = git(root, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
    if commit != revision:
        raise ValueError("The supplied SHA does not identify that exact commit")
    tree = git(root, "rev-parse", revision + "^{tree}").decode().strip()
    paths = ["skills", "evals"]
    for file in ("LICENSE", "NOTICE"):
        if git(root, "ls-tree", revision, "--", file).strip():
            paths.append(file)
    data = git(root, "archive", "--format=tar", revision, "--", *paths)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for member in archive.getmembers():
            if not (member.isdir() or member.isfile()):
                raise ValueError(f"Non-regular source entry: {member.name}")
        archive.extractall(out, filter="data")
    return commit, tree


def create(root: Path, revision: str, version: str, output: Path) -> dict:
    """Package all skills, then smoke-test installs/deactivation in a temp tree."""
    if not VERSION.fullmatch(version):
        raise ValueError("Pass a valid skill version")
    if output.exists() or output.is_symlink():
        raise ValueError("Use a new output directory")
    if not output.parent.is_dir() or output.parent.is_symlink():
        raise ValueError("Use an existing real output parent directory")
    with tempfile.TemporaryDirectory(prefix=".jstack-release-", dir=output.parent) as temporary:
        work = Path(temporary)
        source = work / "source"
        publishable = work / "bundle"
        discovery = work / "discovery"
        backup = work / "backup"
        for location in (source, publishable, discovery, backup):
            location.mkdir()
        commit, tree = source_at(root, revision, source)
        packages = []
        for path in sorted((source / "skills").glob("*/SKILL.md")):
            name = path.parent.name
            if not valid_name(name):
                raise ValueError(f"Invalid package name: {name}")
            artifact = f"{name}-{version}.zip"
            archive = publishable / artifact
            manifest = package_skill.build(source, name, archive)
            if manifest["version"] != version:
                raise ValueError(f"Requested version does not match {name}")
            digest = package_skill.sha(archive.read_bytes())
            package_skill.verify(archive, digest)
            package_skill.install(archive, discovery, digest)
            package_skill.deactivate(archive, discovery, backup / name, digest)
            packages.append({"skill": name, "file": artifact, "sha256": digest})
        if not packages or list(discovery.iterdir()):
            raise ValueError("Expected packages and empty discovery after deactivation")
        receipt = {
            "schema_version": 1,
            "kind": "offline-packaging-receipt",
            "source_commit": commit,
            "source_tree": tree,
            "version": version,
            "checks": {"archive_verify": "passed", "fresh_install": "passed",
                       "deactivation": "passed", "previous_release_rollback": "not-run",
                       "native_skill_activation": "not-run", "signature": "not-created"},
            "packages": packages,
        }
        (publishable / "CANDIDATE.json").write_bytes(package_skill.json_bytes(receipt))
        (publishable / "SHA256SUMS.txt").write_bytes(
            "".join(f"{p['sha256']}  {p['file']}\n" for p in packages).encode()
        )
        if output.exists() or output.is_symlink():
            raise ValueError("Output already appeared; choose a new path")
        publishable.rename(output)
        return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Exact reviewed Git commit SHA")
    parser.add_argument("--version", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = create(ROOT, args.revision, args.version, args.out)
    except (ValueError, OSError, subprocess.SubprocessError, tarfile.TarError) as exc:
        parser.exit(2, f"Candidate build failed: {exc}\n")
    print(f"Built {len(result['packages'])} offline candidate packages; nothing published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
