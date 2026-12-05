#!/usr/bin/env python3
"""Check an explicitly reviewed workload snapshot, never plan/apply or deploy.

The caller owns source review, trusted tools and operating-system isolation.
Private temp copies and a clean process environment are not a sandbox.
Receipts cover only the roots/probes declared by a trusted manifest.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile

LIMIT_FILES = 512
LIMIT_PROJECT = 24 * 1024 * 1024
LIMIT_OUTPUT = 96 * 1024 * 1024
LIMIT_MANIFEST = 64 * 1024
SHA = re.compile(r"[a-f0-9]{64}\Z")
COMPONENT = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")
TEXT_NAMES = {"Dockerfile", "LICENSE", ".dockerignore", ".gitignore", ".terraform.lock.hcl", "requirements.lock"}
TEXT_SUFFIXES = {".tf", ".md", ".txt", ".json", ".py", ".yaml", ".yml", ".toml", ".rst"}
PROVIDERS = ["registry.terraform.io/hashicorp/aws", "registry.terraform.io/hashicorp/azurerm",
             "registry.terraform.io/azure/azapi", "registry.terraform.io/hashicorp/random",
             "registry.terraform.io/hashicorp/time"]
STAGES = ("fmt", "dependency_init", "provider_schema", "validate")
PROBE_COUNTS = {"tests", "skipped", "failures", "errors", "expected_failures", "unexpected_successes"}
PROBE_RUNNER = """
import json, runpy, sys, types, unittest
import_root, test_path = sys.argv[1:]
sys.path.insert(0, import_root)
module = types.ModuleType("reviewed_probe")
module.__dict__.update(runpy.run_path(test_path, run_name="reviewed_probe"))
suite = unittest.defaultTestLoader.loadTestsFromModule(module)
result = unittest.TextTestRunner().run(suite)
summary = {"tests": result.testsRun, "skipped": len(result.skipped),
           "failures": len(result.failures), "errors": len(result.errors),
           "expected_failures": len(result.expectedFailures),
           "unexpected_successes": len(result.unexpectedSuccesses)}
print("WORKLOAD_PROBE " + json.dumps(summary))
sys.exit(0 if result.wasSuccessful() and result.testsRun > len(result.skipped)
         + len(result.expectedFailures) else 1)
"""


class VerifyError(ValueError):
    pass


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise VerifyError("Duplicate JSON key")
        obj[key] = value
    return obj


def relative(value, *, allow_root=False):
    if value == "." and allow_root:
        return value
    if (not isinstance(value, str) or len(value) > 240 or
            any(not COMPONENT.fullmatch(part) or part in {".", ".."} or part.endswith(".")
                for part in value.split("/"))):
        raise VerifyError("Expected a portable path inside the declared tree")
    return value


def secure_path(anchor, name):
    path = anchor
    for part in PurePosixPath(name).parts:
        path /= part
        if path.is_symlink():
            raise VerifyError("Symlinks are not accepted in declared paths")
    return path


def file_bytes(path, limit):
    """Reject links and special files. Capture the exact bytes that will be used."""
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise VerifyError(f"Not an ordinary, single-link file: {path.name}")
    if info.st_size > limit:
        raise VerifyError(f"File exceeds size limit: {path.name}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        current = os.fstat(handle.fileno())
        if not stat.S_ISREG(current.st_mode) or current.st_nlink != 1:
            raise VerifyError(f"Not an ordinary, single-link file: {path.name}")
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise VerifyError(f"File exceeds size limit: {path.name}")
    return data


def accepted(name):
    return (name in TEXT_NAMES or
            (not name.startswith(".") and
             (Path(name).suffix in TEXT_SUFFIXES or
              name.endswith((".tfvars.example", ".hcl.example")))))


def snapshot(project):
    if not project.is_dir() or project.is_symlink():
        raise VerifyError("Project must be a real directory")
    files, seen = {}, set()
    remaining = LIMIT_PROJECT
    for folder, dirs, names in os.walk(project, followlinks=False, onerror=_walk_error):
        for name in sorted(dirs + names):
            path = Path(folder) / name
            key = relative(path.relative_to(project).as_posix())
            if key.casefold() in seen:
                raise VerifyError("Case-colliding paths are not supported")
            seen.add(key.casefold())
            if len(seen) > LIMIT_FILES:
                raise VerifyError("Project exceeds inventory entry limit")
            if path.is_symlink():
                raise VerifyError(f"Project contains a symlink: {key}")
            if name in dirs:
                if name.startswith(".") or name in {"__pycache__", "node_modules", "venv"}:
                    raise VerifyError(f"Unexpected project directory: {key}")
                continue
            if (not accepted(name) or ".tfstate" in name.lower() or ".tfplan" in name.lower()
                    or name.lower() in {"plan.json", "tfplan.json"}):
                raise VerifyError(f"Unexpected file type or runtime artifact: {key}")
            data = file_bytes(path, remaining)
            if b"\0" in data:
                raise VerifyError(f"Binary content is not accepted: {key}")
            try:
                data.decode("utf-8")
            except UnicodeDecodeError as err:
                raise VerifyError(f"Project file must be UTF-8 text: {key}") from err
            files[key] = data
            remaining -= len(data)
    if not files:
        raise VerifyError("Project has no reviewed files")
    return files


def _walk_error(error):
    raise error


def sha(data):
    return hashlib.sha256(data).hexdigest()


def project_inventory(files):
    rows = [{"path": path, "size": len(data), "sha256": sha(data)} for path, data in sorted(files.items())]
    encoded = json.dumps(rows, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("ascii")
    return {"sha256": sha(encoded), "files": rows, "review_approval": False}


def valid_digest(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise VerifyError("Expected a lowercase SHA-256")


def ordered_paths(items, label, *, allow_root=False):
    if not isinstance(items, list) or len(items) > 20:
        raise VerifyError(f"{label} must be a list of at most 20 paths")
    paths = [relative(item, allow_root=allow_root) for item in items]
    if len(set(paths)) != len(paths):
        raise VerifyError(f"Duplicate paths in {label}")
    return paths


def load_manifest(path):
    raw = file_bytes(path, LIMIT_MANIFEST)
    try:
        spec = json.loads(raw, object_pairs_hook=unique_keys)
    except (ValueError, RecursionError) as err:
        raise VerifyError("Manifest is not supported JSON") from err
    required = {"schema_version", "scope", "project", "sha256", "terraform_roots", "python_probes"}
    if (not isinstance(spec, dict) or not required <= spec.keys() or
            spec.keys() - required - {"independent_probes"} or
            type(spec["schema_version"]) is not int or spec["schema_version"] != 1 or
            spec["scope"] not in ("reference", "candidate")):
        raise VerifyError("Unsupported reviewed manifest schema")
    valid_digest(spec["sha256"])
    project = secure_path(path.parent, relative(spec["project"]))
    roots = ordered_paths(spec["terraform_roots"], "terraform_roots", allow_root=True)
    probes = ordered_paths(spec["python_probes"], "python_probes")
    independent = spec.get("independent_probes", [])
    if not isinstance(independent, list) or len(independent) > 20:
        raise VerifyError("Invalid independent probe list")
    if spec["scope"] == "candidate" and probes:
        raise VerifyError("Candidate-authored probes cannot be executed; declare independent probes")
    if not (roots or probes or independent):
        raise VerifyError("Manifest must declare Terraform roots or probes")
    return spec, project, roots, probes, independent, sha(raw)


def is_probe(path):
    return re.fullmatch(r"test_[A-Za-z0-9_]+\.py", path.name) is not None


def checked_probes(manifest, project, files, probes, independent):
    result = []
    for path in probes:
        rel = PurePosixPath(path)
        if path not in files or not is_probe(rel) or rel.parent.name != "tests":
            raise VerifyError(f"Missing or unsupported reviewed probe: {path}")
        result.append((path, str(rel.parent.parent), None))
    seen = set()
    for spec in independent:
        if not isinstance(spec, dict) or spec.keys() != {"path", "sha256", "import_root"}:
            raise VerifyError("Invalid independent probe")
        name = relative(spec["path"])
        valid_digest(spec["sha256"])
        import_root = relative(spec["import_root"], allow_root=True)
        if name in seen or (import_root != "." and not any(key.startswith(import_root + "/") for key in files)):
            raise VerifyError("Duplicate independent probe or missing candidate import root")
        seen.add(name)
        path = secure_path(manifest.parent, name)
        if not is_probe(path) or path.resolve().is_relative_to(project):
            raise VerifyError("Independent probe must be a test_*.py file outside the project tree")
        data = file_bytes(path, LIMIT_MANIFEST)
        if sha(data) != spec["sha256"]:
            raise VerifyError("Independent probe digest mismatch")
        result.append((name, import_root, data))
    return result


def check_roots(files, roots):
    def has_configuration(root):
        prefix = "" if root == "." else root + "/"
        return any(path.startswith(prefix) and "/" not in path[len(prefix):] and
                   path.endswith((".tf", ".tf.json")) for path in files)

    for root in roots:
        if not has_configuration(root):
            raise VerifyError(f"No Terraform configuration in declared root: {root}")
    for path in files:
        item = PurePosixPath(path)
        root = item.parent.as_posix()
        if item.name == ".terraform.lock.hcl" and root not in roots and has_configuration(root):
            raise VerifyError(f"Undeclared Terraform root has a provider lockfile: {root}")


def build_snapshot(folder, files):
    for item, data in files.items():
        path = folder / item
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o444)
    for path, _, _ in os.walk(folder, topdown=False):
        Path(path).chmod(0o555)


def process_env(tmp, cli_config):
    home, scratch = tmp / "home", tmp / "temp"
    home.mkdir()
    scratch.mkdir()
    # In particular, Windows' default PATH can contain ".".
    safe_path = os.pathsep.join(entry for entry in os.defpath.split(os.pathsep) if os.path.isabs(entry))
    env = {
        "HOME": str(home), "USERPROFILE": str(home),
        "PATH": safe_path, "TMPDIR": str(scratch), "TMP": str(scratch), "TEMP": str(scratch),
        "LANG": "C", "LC_ALL": "C", "CHECKPOINT_DISABLE": "1", "TF_IN_AUTOMATION": "1", "TF_INPUT": "0",
        "TF_CLI_CONFIG_FILE": str(cli_config), "AWS_EC2_METADATA_DISABLED": "true",
    }
    if os.name == "nt" and "SystemRoot" in os.environ:
        env["SystemRoot"] = os.environ["SystemRoot"]
    return env


def approved_external(path, project, *, folder=False):
    if path is None:
        return None
    if not path.is_absolute():
        raise VerifyError("Approved binary and mirror paths must be absolute")
    path = path.resolve()
    if path.is_relative_to(project) or (folder and project.is_relative_to(path)):
        raise VerifyError("Approved binary and mirror must be separate from the candidate tree")
    if not (path.is_dir() if folder else path.is_file()):
        raise VerifyError("Approved binary or mirror path does not exist")
    return path


def invoke(command, *, cwd, env, tmp, timeout=120):
    with tempfile.TemporaryFile(dir=tmp) as stdout, tempfile.TemporaryFile(dir=tmp) as stderr:
        try:
            res = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                 stdout=stdout, stderr=stderr, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return {"status": "blocked", "reason": "command-timeout"}, b""
        except OSError:
            return {"status": "blocked", "reason": "tool-start-failed"}, b""
        stdout.seek(0)
        data = stdout.read(LIMIT_OUTPUT + 1)
        receipt = {"status": "passed" if res.returncode == 0 else "failed", "exit_code": res.returncode}
        if len(data) > LIMIT_OUTPUT:
            return {"status": "failed", "reason": "command-output-too-large"}, b""
        receipt["stdout_sha256"] = sha(data)
        if res.returncode and command[1] in {"init", "providers", "validate"}:
            stderr.seek(0)
            reason = blocked_terraform_reason(command[1], (stderr.read(256 * 1024) + data[:256 * 1024]).lower())
            if reason:
                receipt.update(status="blocked", reason=reason)
        # Do not publish Terraform or app logs that may contain sensitive values.
        return receipt, data


def absent(reason, status="not-run"):
    return {"status": status, "reason": reason}


def blocked_terraform_reason(command, output):
    if command == "providers" and b"backend initialization required" in output:
        return "schema-command-requires-backend"
    if command in {"providers", "validate"} and any(marker in output for marker in (
        b"unrecognized remote plugin message", b"timeout while waiting for plugin to start",
        b"failed to receive initial handshake", b"failed to read any lines from plugin",
        b"failed to initialize plugin server", b"error while waiting for plugin",
    )):
        return "provider-plugin-could-not-start"
    if command == "init" and any(marker in output for marker in (
        b"could not connect to registry.terraform.io", b"failed to request discovery document",
        b"tls handshake timeout", b"i/o timeout", b"connection refused", b"network is unreachable",
        b"temporary failure in name resolution", b"no such host", b"bad gateway", b"service unavailable",
    )):
        return "dependency-unavailable"
    return None


def inspect_provider_schema(tool, cwd, env, tmp):
    result, raw = invoke([str(tool), "providers", "schema", "-json"], cwd=cwd, env=env, tmp=tmp)
    if result["status"] == "passed":
        try:
            payload = json.loads(raw)
            if not isinstance(payload.get("format_version"), str):
                raise ValueError
            schemas = payload.get("provider_schemas", {})
            if not isinstance(schemas, dict):
                raise ValueError
            result["provider_addresses"] = sorted(schemas)
            result["method"] = "providers-schema-json"
        except (AttributeError, TypeError, ValueError, RecursionError):
            result.update(status="failed", reason="invalid-schema-response")
    return result


def validation_diagnostics(payload, cwd, project):
    rows = payload.get("diagnostics", [])
    if not isinstance(rows, list):
        return []
    project, cwd = project.resolve(), cwd.resolve()
    result = []
    for row in rows[:12]:
        if not isinstance(row, dict) or row.get("severity") not in ("warning", "error"):
            continue
        # Terraform's detail/snippet can contain values, commands and absolute paths. Never emit them.
        summary = row.get("summary")
        if not isinstance(summary, str) or not summary:
            continue
        item = {"severity": row["severity"], "summary": " ".join(summary.split())[:160]}
        location = row.get("range")
        if isinstance(location, dict) and isinstance(location.get("filename"), str):
            # Windows Temp can be an alias. Normalize the known roots above,
            # but don't resolve untrusted diagnostic paths (e.g. a UNC share).
            filename = Path(os.path.abspath(cwd / location["filename"].replace("\\", "/")))
            if filename.is_relative_to(project):
                name = filename.relative_to(project).as_posix()
                try:
                    item["file"] = relative(name)
                except VerifyError:
                    result.append(item)
                    continue
                for edge in ("start", "end"):
                    position = location.get(edge)
                    if isinstance(position, dict):
                        safe = {key: position[key] for key in ("line", "column")
                                if type(position.get(key)) is int and 0 < position[key] <= 10**7}
                        if safe:
                            item[edge] = safe
        result.append(item)
    return result


def run_terraform(roots, project, tool, tmp, env, *, download_mode):
    entries = {}
    if tool is None:
        return {}, {root: {stage: absent("terraform-tool-not-supplied", "blocked") for stage in STAGES}
                    for root in roots}
    if not roots:
        return {}, entries
    fmt, _ = invoke([str(tool), "fmt", "-check", "-recursive", "-no-color"], cwd=project, env=env, tmp=tmp)
    version, raw = invoke([str(tool), "version", "-json"], cwd=project, env=env, tmp=tmp)
    if version["status"] == "passed":
        try:
            parsed = json.loads(raw)
            actual = parsed["terraform_version"]
            if not isinstance(actual, str) or not re.fullmatch(r"[0-9][0-9A-Za-z.+-]{0,79}", actual):
                raise ValueError
            version["terraform_version"] = actual
        except (KeyError, TypeError, ValueError, RecursionError):
            version.update(status="failed", reason="invalid-version-response")
    for i, root in enumerate(roots):
        cwd = project / root
        data_dir = tmp / ("tf-data-" + str(i))
        data_dir.mkdir()
        root_env = {**env, "TF_DATA_DIR": str(data_dir)}
        info = dict.fromkeys(STAGES, absent("requires-successful-dependency-init"))
        info["fmt"] = fmt
        entries[root] = info
        if not (cwd / ".terraform.lock.hcl").is_file():
            info["dependency_init"] = absent("provider-lockfile-missing", "blocked")
            continue
        if version["status"] != "passed":
            info["dependency_init"] = absent("terraform-version-unverified", "blocked")
            continue
        if download_mode == "disabled":
            info["dependency_init"] = absent("no-approved-provider-mirror-or-public-downloads", "blocked")
            continue
        command = [str(tool), "init", "-input=false", "-backend=false", "-lockfile=readonly", "-no-color"]
        info["dependency_init"], _ = invoke(command, cwd=cwd, env=root_env, tmp=tmp)
        if info["dependency_init"]["status"] != "passed":
            continue
        info["provider_schema"] = inspect_provider_schema(tool, cwd, root_env, tmp)
        info["validate"], raw = invoke([str(tool), "validate", "-json", "-no-color"], cwd=cwd, env=root_env, tmp=tmp)
        try:
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError
            if type(payload.get("warning_count")) is int:
                info["validate"]["warning_count"] = payload["warning_count"]
            if payload.get("diagnostics"):
                info["validate"]["diagnostics"] = validation_diagnostics(payload, cwd, project)
            if info["validate"]["status"] == "passed" and (
                payload.get("valid") is not True or payload.get("error_count") != 0
            ):
                raise ValueError
        except (ValueError, OSError, RecursionError):
            if info["validate"]["status"] == "passed":
                info["validate"].update(status="failed", reason="invalid-validation-response")
        if (info["provider_schema"].get("reason") == "schema-command-requires-backend" and
                info["validate"]["status"] == "passed"):
            # Terraform 1.12.2's schema export requires backend access on
            # remote-backend roots. The exact root's validate already loads
            # its providers without a backend; don't claim a JSON export.
            info["provider_schema"] = {"status": "passed", "method": "loaded-by-whole-root-validate",
                                       "standalone_export": "blocked-backend-required"}
    return {"version": version}, entries


def run_probes(project, probes, tmp, env):
    entries = []
    for i, (path, import_root, independent_source) in enumerate(probes):
        probe_path = project / path
        if independent_source is not None:
            directory = tmp / ("independent-" + str(i))
            directory.mkdir()
            probe_path = directory / PurePosixPath(path).name
            probe_path.write_bytes(independent_source)
            probe_path.chmod(0o444)
            directory.chmod(0o555)
        info, raw = invoke([sys.executable, "-I", "-B", "-S", "-c", PROBE_RUNNER,
                            str(project / import_root), str(probe_path)],
                           cwd=project / import_root, env=env, tmp=tmp)
        try:
            final_line = raw.splitlines()[-1]
            if final_line.startswith(b"WORKLOAD_PROBE "):
                counts = json.loads(final_line.removeprefix(b"WORKLOAD_PROBE "))
                if (not isinstance(counts, dict) or counts.keys() != PROBE_COUNTS or
                        any(type(value) is not int or not 0 <= value <= 100000 for value in counts.values())):
                    raise ValueError
                info["counts"] = counts
                if info["status"] == "passed" and (
                    counts["tests"] <= counts["skipped"] + counts["expected_failures"]
                    or any(counts[key] for key in ("failures", "errors", "unexpected_successes"))
                ):
                    raise ValueError
            elif info["status"] == "passed":
                raise ValueError
        except (IndexError, TypeError, ValueError, RecursionError):
            if info["status"] == "passed":
                info.update(status="failed", reason="malformed-or-missing-probe-receipt")
        info.update(path=path, authorship="independent" if independent_source is not None else "reference")
        entries.append(info)
    return entries


def write_receipt(path, receipt):
    content = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if path is None:
        sys.stdout.write(content)
    else:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)


def check(args):
    manifest = args.manifest.absolute()
    spec, project, roots, probes, independent, manifest_sha = load_manifest(manifest)
    project = project.resolve()
    if args.receipt is not None and args.receipt.resolve().is_relative_to(project):
        raise VerifyError("Receipt must be outside the project tree")
    if args.receipt is not None and os.path.lexists(args.receipt):
        raise VerifyError("Receipt must not already exist")
    files = snapshot(project)
    inventory = project_inventory(files)
    if inventory["sha256"] != spec["sha256"]:
        raise VerifyError("Project digest mismatch; review changes before execution")
    check_roots(files, roots)
    probe_specs = checked_probes(manifest, project, files, probes, independent)
    terraform_enabled = args.execute_reviewed and args.phase in {"all", "terraform"}
    app_enabled = args.execute_reviewed and args.phase in {"all", "app"}
    mode = ("provider-mirror" if args.provider_mirror else "reviewed-public-dependencies"
            if args.allow_public_dependency_downloads else "disabled")
    receipt = {
        "schema_version": 1, "scope": spec["scope"], "manifest_sha256": manifest_sha,
        "project_sha256": inventory["sha256"], "file_count": len(files), "integrity": "matched",
        "cloud_deployment_verified": False, "host_isolation_verified": False,
        "coverage_is_manifest_declared": True, "production_readiness_verified": False,
        "phase": args.phase, "dependency_mode": mode, "toolchain": {},
        "terraform_roots": {root: {stage: absent("terraform-execution-not-requested") for stage in STAGES}
                            for root in roots},
        "app_probes": [{"path": path, **absent("app-execution-not-requested")} for path, _, _ in probe_specs],
    }
    if not args.execute_reviewed:
        receipt["result"] = "inspected"
    else:
        terraform = approved_external(args.terraform, project) if terraform_enabled else None
        mirror = approved_external(args.provider_mirror, project, folder=True) if terraform_enabled else None
        with tempfile.TemporaryDirectory(prefix="verify-workload-") as tmp_dir:
            tmp = Path(tmp_dir)
            copied = tmp / "project"
            build_snapshot(copied, files)
            cli_config = tmp / "terraform.tfrc"
            include = json.dumps(PROVIDERS)
            if mirror is not None:
                config = f"filesystem_mirror {{\n  path = {json.dumps(str(mirror), ensure_ascii=False)}\n  include = {include}\n}}"
            elif mode == "reviewed-public-dependencies":
                config = f"direct {{\n  include = {include}\n}}"
            else:
                config = "direct {\n  exclude = [\"*/*/*\"]\n}"
            cli_config.write_text("provider_installation {\n" + config + "\n}\n", encoding="utf-8")
            env = process_env(tmp, cli_config)
            if terraform_enabled:
                receipt["toolchain"], receipt["terraform_roots"] = run_terraform(
                    roots, copied, terraform, tmp, env, download_mode=mode)
            if app_enabled:
                receipt["app_probes"] = run_probes(copied, probe_specs, tmp, env)
        results = [row["status"] for entry in receipt["terraform_roots"].values() for row in entry.values()
                   if terraform_enabled]
        if args.phase == "terraform" and not roots:
            receipt["terraform_root_status"] = absent("no-reviewed-terraform-roots-declared", "blocked")
            results.append("blocked")
        results += [row["status"] for row in receipt["app_probes"] if app_enabled]
        if app_enabled and not receipt["app_probes"]:
            receipt["app_probe_status"] = absent("no-reviewed-application-probes-declared", "blocked")
            results.append("blocked")
        results += [row["status"] for row in receipt["toolchain"].values()]
        receipt["result"] = ("failed" if "failed" in results else "blocked" if
                             ("blocked" in results or "not-run" in results or not results) else "passed")
    write_receipt(args.receipt, receipt)
    return 0 if receipt["result"] in {"inspected", "passed"} else 1


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    inv = sub.add_parser("inventory", help="Fingerprint a project, not approval to execute it")
    inv.add_argument("--project", required=True, type=Path)
    verification = sub.add_parser("check", help="Compare an actual project against a trusted manifest")
    verification.add_argument("--manifest", required=True, type=Path)
    verification.add_argument("--terraform", type=Path, help="Approved absolute Terraform CLI path")
    verification.add_argument("--receipt", type=Path, help="New JSON output file outside project")
    verification.add_argument("--execute-reviewed", action="store_true",
                              help="Run reviewed checks only inside an appropriately isolated OS environment")
    verification.add_argument("--phase", choices=("all", "terraform", "app"), default="all")
    providers = verification.add_mutually_exclusive_group()
    providers.add_argument("--provider-mirror", type=Path,
                           help="Approved absolute filesystem mirror; requires OS-level network isolation")
    providers.add_argument("--allow-public-dependency-downloads", action="store_true",
                           help="Allow reviewed public provider and module downloads on credential-free runners")
    args = cli.parse_args(argv)
    try:
        if args.command == "inventory":
            write_receipt(None, project_inventory(snapshot(args.project)))
            return 0
        return check(args)
    except (VerifyError, OSError) as error:
        print(f"Verification refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
