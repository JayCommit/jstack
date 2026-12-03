"""Build and verify self-contained skill archives; install or back up exact copies."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_STORED, BadZipFile, ZipFile, ZipInfo

import yaml

from skillset import ROOT, VERSION, check_links, check_package, is_link, parse_skill, valid_name

MANIFEST = "skillset-manifest.json"
LIMIT = 8 * 1024 * 1024
MAX_FILES = 512
MAX_ARCHIVE = LIMIT + 1024 * 1024
COMPONENT = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\Z")
DEVICE = re.compile(r"(?i)(?:con|prn|aux|nul|com[0-9]|lpt[0-9])\Z")
RESOURCE_DIRS = {"references", "assets", "examples", "agents"}
MAX_PATH_DEPTH = 8
MAX_PATH_LENGTH = 180
MAX_COMPONENT_LENGTH = 80
ROOT_FILES = {"SKILL.md", "LICENSE", "NOTICE"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def header(skill: str, version: str, files: dict[str, bytes]) -> dict:
    return {
        "schema_version": 1,
        "skill": skill,
        "version": version,
        "files": {name: sha(data) for name, data in sorted(files.items())},
    }


def json_bytes(obj: dict) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")


def check_payload_paths(names):
    folded = set()
    spellings = {}
    for name in names:
        parts = name.split("/")
        if len(name) > MAX_PATH_LENGTH or len(parts) > MAX_PATH_DEPTH or any(
            len(part) > MAX_COMPONENT_LENGTH for part in parts
        ):
            raise ValueError("archive path exceeds the release length or depth limit")
        if not all(COMPONENT.fullmatch(part) and not DEVICE.fullmatch(part.split(".")[0]) for part in parts):
            raise ValueError(f"nonportable archive path: {name}")
        if (len(parts) == 1 and name not in ROOT_FILES | {MANIFEST}) or (
            len(parts) > 1 and parts[0] not in RESOURCE_DIRS
        ):
            raise ValueError(f"file is outside the release layout: {name}")
        if parts[0] == "agents" and name != "agents/openai.yaml":
            raise ValueError(f"unsupported agent metadata file: {name}")
        for end in range(1, len(parts) + 1):
            prefix = "/".join(parts[:end])
            key = prefix.casefold()
            if spellings.setdefault(key, prefix) != prefix:
                raise ValueError(f"case-colliding archive path: {name}")
        if name.casefold() in folded:
            raise ValueError(f"duplicate archive path: {name}")
        folded.add(name.casefold())
    if any(any("/".join(n.split("/")[:i]) in folded for i in range(1, n.count("/") + 1)) for n in folded):
        raise ValueError("archive path is both a file and a directory")


def tree_files(tree: Path) -> dict[str, bytes]:
    if not tree.is_dir() or is_link(tree):
        raise ValueError(f"expected a real directory: {tree}")
    files = {}
    total = 0
    for base, dirs, names in os.walk(tree, followlinks=False):
        folder = Path(base)
        for name in dirs + names:
            p = folder / name
            if is_link(p):
                raise ValueError(f"linked resource: {p.relative_to(tree)}")
        for name in names:
            p = folder / name
            size = p.stat().st_size
            total += size
            if not p.is_file() or total > LIMIT or len(files) >= MAX_FILES:
                raise ValueError("unsupported file type, file count, or payload size")
            files[p.relative_to(tree).as_posix()] = p.read_bytes()
    check_payload_paths(files)
    return files


def build(root: Path, skill: str, archive: Path):
    if not valid_name(skill) or DEVICE.fullmatch(skill):
        raise ValueError("invalid skill name")
    source = root / "skills" / skill
    files = tree_files(source)
    failures = check_package(source, root / "evals")
    if failures:
        raise ValueError("; ".join(failures))
    if MANIFEST in files:
        raise ValueError("canonical sources cannot contain a generated manifest")
    license_path = root / "LICENSE"
    if "LICENSE" not in files:
        if not license_path.is_file() or is_link(license_path) or license_path.stat().st_size > LIMIT:
            raise ValueError("missing or invalid repository license")
        files["LICENSE"] = license_path.read_bytes()
    notice_path = root / "NOTICE"
    if notice_path.exists() or is_link(notice_path):
        if not notice_path.is_file() or is_link(notice_path) or notice_path.stat().st_size > LIMIT:
            raise ValueError("invalid repository notice")
        notice = notice_path.read_bytes()
        if "NOTICE" not in files:
            files["NOTICE"] = notice
        elif files["NOTICE"] != notice:
            files["NOTICE"] = notice.rstrip() + b"\n\n" + files["NOTICE"]
    if not files["LICENSE"].strip():
        raise ValueError("license is empty")
    version = parse_skill(source / "SKILL.md")[0]["metadata"]["skillset-version"]
    files[MANIFEST] = json_bytes(header(skill, version, files))
    if len(files) > MAX_FILES or sum(map(len, files.values())) > LIMIT:
        raise ValueError("archive exceeds the release limits")
    with ZipFile(archive, mode="x") as output:
        for name, data in sorted(files.items()):
            item = ZipInfo(f"{skill}/{name}", (1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o644) << 16
            item.compress_type = ZIP_STORED
            output.writestr(item, data)
    return verify(archive)[0]


def read_archive(archive: Path, expected_digest: str | None) -> tuple[str, dict[str, bytes]]:
    if expected_digest is not None and not re.fullmatch(r"[A-Fa-f0-9]{64}", expected_digest):
        raise ValueError("expected SHA-256 must be 64 hexadecimal characters")
    if not archive.is_file() or is_link(archive):
        raise ValueError("expected a regular archive file")
    # Hash and parse the same bounded byte snapshot.
    with archive.open("rb") as stream:
        contents = stream.read(MAX_ARCHIVE + 1)
    if len(contents) > MAX_ARCHIVE:
        raise ValueError("archive exceeds the compressed file size limit")
    if expected_digest is not None and sha(contents) != expected_digest.lower():
        raise ValueError("archive hash does not match the expected SHA-256")
    with ZipFile(BytesIO(contents)) as input_zip:
        entries = input_zip.infolist()
        if not entries or len(entries) > MAX_FILES or sum(i.file_size for i in entries) > LIMIT:
            raise ValueError("invalid file count or unpacked size")
        roots = {i.filename.partition("/")[0] for i in entries}
        if len(roots) != 1 or not valid_name(skill := next(iter(roots))) or DEVICE.fullmatch(skill):
            raise ValueError("archive needs exactly one valid skill directory")
        paths = [i.filename.partition("/")[2] for i in entries]
        check_payload_paths(paths)
        for item in entries:
            kind = stat.S_IFMT(item.external_attr >> 16)
            if item.is_dir() or kind not in {0, stat.S_IFREG} or item.flag_bits & 1:
                raise ValueError("directories, special files, and encrypted entries are not allowed")
            if item.compress_type != ZIP_STORED:
                raise ValueError("only stored entries are allowed in this release format")
        return skill, {p: input_zip.read(i) for p, i in zip(paths, entries)}


def verify(archive: Path, expected_digest: str | None = None) -> tuple[dict, dict[str, bytes]]:
    skill, files = read_archive(archive, expected_digest)
    if not {"SKILL.md", "LICENSE", MANIFEST} <= files.keys():
        raise ValueError("archive is missing its skill, license, or manifest")
    manifest_bytes = files.pop(MANIFEST)
    found = json.loads(manifest_bytes)
    if not isinstance(found, dict) or manifest_bytes != json_bytes(found):
        raise ValueError("manifest must be a canonical JSON object")
    version = found.get("version")
    if not isinstance(version, str) or not VERSION.fullmatch(version) or found != header(skill, version, files):
        raise ValueError("manifest does not match archive names, version, and file hashes")
    # Check name, version, license, and local Markdown links before installation.
    # A content hash detects corruption; it is not signer authentication.
    with tempfile.TemporaryDirectory(prefix="skillset-verify-") as temporary:
        tree = Path(temporary) / skill
        tree.mkdir()
        write_files(tree, files)
        metadata, body = parse_skill(tree / "SKILL.md")
        md = metadata.get("metadata")
        if (
            metadata.get("name") != skill or metadata.get("license") != "MIT"
            or not isinstance(md, dict) or md.get("skillset-version") != version
            or not body or not files["LICENSE"].strip()
        ):
            raise ValueError("skill metadata or license disagrees with the release")
        errors = [
            error
            for p in tree.rglob("*.md")
            for error in check_links(p, tree)
        ]
        if errors:
            raise ValueError("; ".join(errors))
    files[MANIFEST] = manifest_bytes
    return found, files


def write_files(target: Path, files: dict[str, bytes]):
    for name, data in sorted(files.items()):
        path = target.joinpath(*name.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)


def check_directory(path: Path) -> Path:
    if not path.is_dir() or is_link(path):
        raise ValueError(f"expected an existing real directory: {path}")
    return path.resolve()


def install(archive: Path, destination: Path, expected_digest: str | None = None) -> Path:
    manifest, files = verify(archive, expected_digest)
    target = check_directory(destination) / manifest["skill"]
    target.mkdir()  # Exclusive: never merge into, or overwrite, an existing skill.
    try:
        write_files(target, files)
    except BaseException:
        shutil.rmtree(target)
        raise
    return target


def deactivate(archive: Path, destination: Path, backup: Path, expected_digest: str | None = None) -> Path:
    manifest, files = verify(archive, expected_digest)
    root = check_directory(destination)
    target = root / manifest["skill"]
    if tree_files(target) != files:
        raise ValueError("installed files differ from the artifact; nothing moved")
    parent = check_directory(backup.parent)
    reserve = parent / backup.name
    if reserve.is_relative_to(root):
        raise ValueError("backup must be outside the skill discovery directory")
    reserve.mkdir()  # Exclusive backup namespace; never replace an old backup.
    saved = reserve / manifest["skill"]
    try:
        target.rename(saved)  # Same-filesystem move; no destructive cross-device fallback.
    except OSError:
        reserve.rmdir()
        raise
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    pack = sub.add_parser("build")
    pack.add_argument("skill")
    pack.add_argument("archive", type=Path)
    pack.add_argument("--root", type=Path, default=ROOT)
    for name in ("verify", "install", "deactivate"):
        action = sub.add_parser(name)
        action.add_argument("archive", type=Path)
        if name == "install":
            trust = action.add_mutually_exclusive_group(required=True)
            trust.add_argument("--sha256", help="expected archive digest from a trusted source")
            trust.add_argument("--local-build", action="store_true", help="install an archive you built yourself")
        else:
            action.add_argument("--sha256", help="expected archive digest from a trusted source")
        if name != "verify":
            action.add_argument("destination", type=Path)
        if name == "deactivate":
            action.add_argument("backup", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "build":
            result = build(args.root, args.skill, args.archive)
        elif args.command == "verify":
            result = verify(args.archive, args.sha256)[0]
        elif args.command == "install":
            result = str(install(args.archive, args.destination, args.sha256))
        else:
            result = str(deactivate(args.archive, args.destination, args.backup, args.sha256))
    except (OSError, ValueError, BadZipFile, yaml.YAMLError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
