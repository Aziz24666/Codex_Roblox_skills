#!/usr/bin/env python3
"""Validate and report Roblox Studio automated test evidence for V55."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

VERSION = "55.0.0"
CONFIG_PATH = ".roblox-codex/studio-tests.json"
MAX_CONFIG_BYTES = 1024 * 1024
MAX_REPORT_BYTES = 8 * 1024 * 1024
DEFAULT_MANIFEST = {
    "schema_version": 1, "version": VERSION, "test_root": "roblox-codex-tests",
    "max_clients": 8, "join_timeout_sec": 30, "output_limit": 200,
    "require_output_log": True, "allow_skipped": False,
}
SCAFFOLD_MAP = {
    "default.project.json": "default.project.json",
    "src/ServerScriptService/RobloxCodexTests/RobloxCodexTestRunner.server.lua": "src/ServerScriptService/RobloxCodexTests/RobloxCodexTestRunner.server.lua",
    "src/ServerScriptService/RobloxCodexTests/TestContext.lua": "src/ServerScriptService/RobloxCodexTests/TestContext.lua",
    "src/ServerScriptService/RobloxCodexTests/Suites/SmokeTests.lua": "src/ServerScriptService/RobloxCodexTests/Suites/SmokeTests.lua",
    "src/StarterPlayer/StarterPlayerScripts/RobloxCodexClientAgent.client.lua": "src/StarterPlayer/StarterPlayerScripts/RobloxCodexClientAgent.client.lua",
    "plugin/RobloxCodexTestRunner.plugin.lua": "plugin/RobloxCodexTestRunner.plugin.lua",
}


class FrameworkError(ValueError):
    """Raised when a manifest, report, or project path is invalid."""


def validate_relative_path(value: object, label: str = "path") -> str:
    if not isinstance(value, str) or not value.strip():
        raise FrameworkError(f"{label} must be a non-empty relative path.")
    raw = value.strip()
    normalized = raw.replace("\\", "/")
    win = PureWindowsPath(raw)
    posix = PurePosixPath(normalized)
    if win.is_absolute() or bool(win.drive) or posix.is_absolute() or ".." in posix.parts:
        raise FrameworkError(f"{label} must not be absolute or contain parent traversal: {raw}")
    if any(part in ("", ".") for part in posix.parts):
        raise FrameworkError(f"{label} must not contain empty or current-directory components: {raw}")
    return posix.as_posix()


def resolve_project_path(root: Path, relative: str, *, allow_missing: bool = True) -> Path:
    normalized = validate_relative_path(relative)
    root = root.expanduser().resolve()
    candidate = root
    for part in PurePosixPath(normalized).parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise FrameworkError(f"Project path traverses a symlink: {relative}")
    resolved = candidate.resolve(strict=not allow_missing)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise FrameworkError(f"Project path escapes project root: {relative}") from exc
    return resolved


def validate_manifest(data: object) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise FrameworkError("Manifest must be a JSON object.")
    expected = set(DEFAULT_MANIFEST)
    unknown = sorted(set(data) - expected)
    missing = sorted(expected - set(data))
    if unknown:
        raise FrameworkError("Unknown manifest fields: " + ", ".join(unknown))
    if missing:
        raise FrameworkError("Missing manifest fields: " + ", ".join(missing))
    if data.get("schema_version") != 1 or data.get("version") != VERSION:
        raise FrameworkError(f"Manifest schema_version must be 1 and version must be {VERSION}.")
    validate_relative_path(data.get("test_root"), "test_root")
    for key, low, high in (("max_clients", 1, 8), ("join_timeout_sec", 5, 180), ("output_limit", 1, 512)):
        value = data.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
            raise FrameworkError(f"{key} must be an integer between {low} and {high}.")
    for key in ("require_output_log", "allow_skipped"):
        if not isinstance(data.get(key), bool):
            raise FrameworkError(f"{key} must be a boolean.")
    return dict(data)


def read_json(path: Path, max_bytes: int) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise FrameworkError(f"Expected a regular non-symlink file: {path}")
    if path.stat().st_size > max_bytes:
        raise FrameworkError(f"JSON file exceeds the {max_bytes}-byte limit: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise FrameworkError(f"Could not read valid UTF-8 JSON from {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise FrameworkError(f"Expected a JSON object in {path}")
    return value


def atomic_write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or path.exists():
        raise FrameworkError(f"Refusing to overwrite an existing path: {path}")
    fd, temp_name = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists() or path.is_symlink():
            raise FrameworkError(f"Target appeared during initialization: {path}")
        os.replace(temp_name, path)
        if os.name != "nt":
            os.chmod(path, 0o600)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def config_path(project_root: Path) -> Path:
    return resolve_project_path(project_root, CONFIG_PATH)


def load_manifest(project_root: Path) -> tuple[dict[str, Any], Path, bool]:
    path = config_path(project_root)
    if not path.exists():
        return validate_manifest(DEFAULT_MANIFEST), path, False
    return validate_manifest(read_json(path, MAX_CONFIG_BYTES)), path, True


def nonnegative_int(value: object, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise FrameworkError(f"{label} must be a non-negative integer.")
    return value


def classify_report(report: object, manifest: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(report, dict):
        raise FrameworkError("Studio report must be a JSON object.")
    if report.get("schema_version") != 1 or report.get("version") != VERSION:
        raise FrameworkError(f"Report schema_version must be 1 and version must be {VERSION}.")
    mode = report.get("mode")
    if mode not in ("solo", "multiplayer"):
        raise FrameworkError("Report mode must be solo or multiplayer.")
    requested = nonnegative_int(report.get("requested_clients"), "requested_clients")
    observed = nonnegative_int(report.get("observed_clients"), "observed_clients")
    if requested < 1 or requested > manifest["max_clients"]:
        raise FrameworkError("requested_clients is outside the configured client limit.")
    run_complete = report.get("run_complete") is True
    test_run = report.get("test_run")
    output_log = report.get("output_log")
    blocked_reason = report.get("blocked_reason")
    problems: list[str] = []

    if blocked_reason:
        status = "blocked"
        problems.append(str(blocked_reason))
    elif not isinstance(test_run, dict):
        status = "incomplete"
        problems.append("No TestService result was returned.")
    else:
        run_status = test_run.get("status")
        total = nonnegative_int(test_run.get("total"), "test_run.total")
        passed = nonnegative_int(test_run.get("passed"), "test_run.passed")
        failed = nonnegative_int(test_run.get("failed"), "test_run.failed")
        skipped = nonnegative_int(test_run.get("skipped"), "test_run.skipped")
        tests = test_run.get("tests")
        if not isinstance(tests, list):
            raise FrameworkError("test_run.tests must be an array.")
        if run_status == "NoTests" or total == 0:
            status = "blocked"
            problems.append("TestService did not run any matching tests.")
        elif failed > 0 or run_status == "Fail":
            status = "failed"
            problems.append("One or more TestService cases failed or timed out.")
        else:
            statuses = [item.get("status") for item in tests if isinstance(item, dict)]
            known = {"Pass", "Fail", "TimedOut", "Skipped"}
            if any(value not in known for value in statuses):
                status = "incomplete"
                problems.append("A test result has a missing or unknown status.")
            elif len(tests) != total or passed + failed + skipped != total:
                status = "incomplete"
                problems.append("TestService result counts do not match per-test evidence.")
            elif any(not isinstance(item, dict) or not item.get("test_id") for item in tests):
                status = "incomplete"
                problems.append("A per-test result is missing its opaque TestId.")
            elif any(item.get("status") in ("Fail", "TimedOut") for item in tests if isinstance(item, dict)):
                status = "failed"
                problems.append("Per-test evidence includes a failure or timeout.")
            elif not run_complete:
                status = "incomplete"
                problems.append("The Studio session did not report a completed run.")
            elif observed < requested:
                status = "incomplete"
                problems.append(f"Only {observed} of {requested} requested clients were observed.")
            elif skipped and not manifest["allow_skipped"]:
                status = "incomplete"
                problems.append("Skipped tests are not allowed by the project manifest.")
            elif run_status != "Pass" or passed == 0:
                status = "incomplete"
                problems.append("TestService did not return a positive Pass result.")
            else:
                status = "passed"

    output_available = isinstance(output_log, dict) and output_log.get("available") is True
    output_entries = output_log.get("entries") if isinstance(output_log, dict) else None
    if not isinstance(output_entries, list):
        output_entries = []
    if status == "passed" and manifest["require_output_log"] and not output_available:
        status = "incomplete"
        problems.append("Output log evidence is unavailable.")
    normalized = dict(report)
    normalized["status"] = status
    normalized["evidence_validation"] = {
        "valid": status == "passed", "problems": problems,
        "output_entries": len(output_entries), "output_available": output_available,
        "requested_clients": requested, "observed_clients": observed,
    }
    return normalized


def scaffold(project_root: Path, toolkit_root: Path, manifest: dict[str, Any], apply: bool) -> list[str]:
    test_root = resolve_project_path(project_root, manifest["test_root"])
    source_root = (toolkit_root / "v55/studio/scaffold").resolve()
    if not source_root.is_dir():
        raise FrameworkError(f"V55 scaffold source folder is missing: {source_root}")
    actions: list[str] = []
    for source_name, target_name in SCAFFOLD_MAP.items():
        source = source_root / source_name
        target = test_root / target_name
        if not source.is_file() or source.is_symlink():
            raise FrameworkError(f"Required scaffold source is missing or unsafe: {source}")
        try:
            target.relative_to(project_root.expanduser().resolve())
        except ValueError as exc:
            raise FrameworkError(f"Scaffold target escapes project root: {target}") from exc
        cursor = project_root.expanduser().resolve()
        for part in target.relative_to(cursor).parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise FrameworkError(f"Scaffold target traverses a symlink: {cursor}")
        if target.exists():
            raise FrameworkError(f"Refusing to overwrite existing scaffold file: {target}")
        actions.append(str(target.relative_to(project_root.expanduser().resolve())).replace("\\", "/"))
    if not apply:
        return actions
    created: list[Path] = []
    try:
        for source_name, target_name in SCAFFOLD_MAP.items():
            source = source_root / source_name
            target = test_root / target_name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(source.read_text(encoding="utf-8"))
            created.append(target)
    except Exception:
        for path in reversed(created):
            try:
                path.unlink()
            except OSError:
                pass
        raise
    return actions


def doctor(project_root: Path, manifest: dict[str, Any], configured: bool) -> dict[str, Any]:
    test_root = resolve_project_path(project_root, manifest["test_root"])
    expected = [test_root / item for item in SCAFFOLD_MAP.values()]
    missing = [str(item) for item in expected if not item.is_file()]
    return {
        "version": VERSION, "project_root": str(project_root.expanduser().resolve()),
        "config_initialized": configured, "manifest_valid": True,
        "harness_files_present": not missing, "missing_harness_files": missing,
        "studio_connection": "not_checked", "runtime_tests": "not_run",
        "status": "ready" if configured and not missing else "blocked",
    }


def render_summary(report: dict[str, Any]) -> str:
    run = report.get("test_run") or {}
    validation = report.get("evidence_validation") or {}
    lines = [
        f"V55 Studio test status: {report.get('status', 'unknown')}",
        f"Mode: {report.get('mode', 'unknown')}",
        f"Clients: {report.get('observed_clients', 0)}/{report.get('requested_clients', 0)}",
        f"Tests: {run.get('passed', 0)} passed, {run.get('failed', 0)} failed, {run.get('skipped', 0)} skipped ({run.get('total', 0)} total)",
        f"Output evidence: {'available' if validation.get('output_available') else 'unavailable'} ({validation.get('output_entries', 0)} entries)",
    ]
    for problem in validation.get("problems", []):
        lines.append("Evidence issue: " + str(problem))
    return "\n".join(lines)


def build_replay_plan(report: dict[str, Any]) -> dict[str, Any]:
    run = report.get("test_run")
    if not isinstance(run, dict) or not isinstance(run.get("tests"), list):
        raise FrameworkError("Report has no per-test results to replay.")
    cases = []
    for item in run["tests"]:
        if isinstance(item, dict) and item.get("status") in ("Fail", "TimedOut"):
            test_id = item.get("test_id")
            if isinstance(test_id, str) and test_id:
                cases.append({
                    "test_id": test_id, "test_name": item.get("test_name", ""),
                    "status": item.get("status"), "filter": {"TestId": test_id},
                })
    return {
        "version": VERSION, "source_run_id": report.get("run_id"),
        "replay_count": len(cases), "replay_filters": cases,
        "note": "Use the exact opaque TestId with TestService:RunTestsAsync({ TestId = id }); do not reconstruct IDs from names.",
    }


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Create a project-local V55 manifest without overwriting files.")
    doctor_parser = sub.add_parser("doctor", help="Check manifest and scaffold presence; does not connect to Studio.")
    doctor_parser.add_argument("--json", action="store_true")
    scaffold_parser = sub.add_parser("scaffold", help="Preview or create the Studio harness files.")
    scaffold_parser.add_argument("--apply", action="store_true", help="Write files; default is preview only.")
    validate_parser = sub.add_parser("validate", help="Validate the project test manifest.")
    validate_parser.add_argument("--json", action="store_true")
    report_parser = sub.add_parser("report", help="Classify an exported Studio JSON report.")
    report_parser.add_argument("report", type=Path)
    report_parser.add_argument("--json", action="store_true")
    report_parser.add_argument("--strict", action="store_true", help="Return non-zero unless evidence is passed.")
    replay_parser = sub.add_parser("replay", help="Extract exact TestId replay filters from failed tests.")
    replay_parser.add_argument("report", type=Path)
    replay_parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    project_root = args.project_root.expanduser().resolve()
    try:
        if not project_root.is_dir():
            raise FrameworkError(f"Project root is not a directory: {project_root}")
        manifest, path, configured = load_manifest(project_root)
        if args.command == "init":
            if configured:
                raise FrameworkError(f"Manifest already exists; refusing to overwrite it: {path}")
            atomic_write_json(path, DEFAULT_MANIFEST)
            print(f"Created {path}")
            return 0
        if args.command == "scaffold":
            actions = scaffold(project_root, Path(__file__).resolve().parents[2], manifest, args.apply)
            prefix = "Created" if args.apply else "Would create"
            for item in actions:
                print(f"{prefix}: {item}")
            print("No existing file was overwritten.")
            return 0
        if args.command == "doctor":
            result = doctor(project_root, manifest, configured)
            print(json.dumps(result, indent=2, sort_keys=True) if args.json else json.dumps(result, indent=2))
            return 0 if result["status"] == "ready" else 2
        if args.command == "validate":
            result = {"version": VERSION, "manifest": manifest, "valid": True, "path": str(path)}
            print(json.dumps(result, indent=2, sort_keys=True) if args.json else f"PASS: valid V55 manifest at {path}")
            return 0
        if args.command == "report":
            result = classify_report(read_json(args.report, MAX_REPORT_BYTES), manifest)
            print(json.dumps(result, indent=2, sort_keys=True) if args.json else render_summary(result))
            if result["status"] in ("failed", "blocked"):
                return 1
            if args.strict and result["status"] != "passed":
                return 1
            return 0
        if args.command == "replay":
            normalized = classify_report(read_json(args.report, MAX_REPORT_BYTES), manifest)
            result = build_replay_plan(normalized)
            print(json.dumps(result, indent=2, sort_keys=True) if args.json else render_summary(normalized) + "\n" + json.dumps(result, indent=2))
            return 0
        parser.error("Unknown command.")
    except (OSError, UnicodeError, FrameworkError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
