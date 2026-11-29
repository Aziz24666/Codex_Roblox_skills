#!/usr/bin/env python3
"""Scaffold, validate, and inspect Roblox Studio automated test runs for V55."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

VERSION = "55.0.0"
CONFIG_REL = ".roblox-codex/studio-tests.json"
MAX_CONFIG_BYTES = 1024 * 1024
MAX_REPORT_BYTES = 5 * 1024 * 1024
MAX_CLIENTS = 8

TEMPLATES = {
    "src/ServerScriptService/RobloxCodexServerTestRunner.server.lua":
        "project/src/ServerScriptService/RobloxCodexServerTestRunner.server.lua",
    "src/StarterPlayer/StarterPlayerScripts/RobloxCodexClientTestRunner.client.lua":
        "project/src/StarterPlayer/StarterPlayerScripts/RobloxCodexClientTestRunner.client.lua",
    "src/ReplicatedStorage/RobloxCodexTests/ServerTests.lua":
        "project/src/ReplicatedStorage/RobloxCodexTests/ServerTests.lua",
    "src/ReplicatedStorage/RobloxCodexTests/ClientTests.lua":
        "project/src/ReplicatedStorage/RobloxCodexTests/ClientTests.lua",
    ".roblox-codex/plugins/RobloxCodexStudioTestRunner.plugin.lua":
        "StudioTestRunner.plugin.lua",
}

REQUIRED_MARKERS = {
    "ServerScriptService/RobloxCodexServerTestRunner.server.lua": (
        "TestService:RegisterSuite", "RunTestsAsync", "StudioTestService:EndTest",
        "OnServerEvent", "AddPlayers", 'action == "ready"',
        "readyPlayers[player] = true", "waitForReadyPlayers(expectedClients",
        "player == leaveTargetPlayer", "Players.ChildRemoved:Connect(function(child)",
        "child == leaveTargetPlayer",
    ),
    "StarterPlayer/StarterPlayerScripts/RobloxCodexClientTestRunner.client.lua": (
        "TestService:RegisterSuite", "RunTestsAsync", "FireServer", "CanLeaveTest",
        "LeaveTest", 'bridge:FireServer("ready")',
    ),
    "ReplicatedStorage/RobloxCodexTests/ServerTests.lua": ("suite:RegisterTest",),
    "ReplicatedStorage/RobloxCodexTests/ClientTests.lua": ("suite:RegisterTest",),
}


class StudioTestError(ValueError):
    """Raised when project configuration, paths, or evidence are unsafe or invalid."""


def default_config() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "version": VERSION,
        "source_root": "src",
        "default_clients": 2,
        "client_wait_seconds": 45,
        "client_report_wait_seconds": 35,
        "leave_wait_seconds": 10,
    }


def validate_relative_path(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise StudioTestError(f"{label} must be a non-empty relative path.")
    raw = value.strip()
    normalized = raw.replace("\\", "/")
    windows = PureWindowsPath(raw)
    posix = PurePosixPath(normalized)
    if windows.is_absolute() or windows.drive or posix.is_absolute() or ".." in posix.parts:
        raise StudioTestError(f"{label} must not be absolute or contain parent traversal: {raw}")
    return normalized


def resolve_project_path(project_root: Path, relative: str) -> Path:
    normalized = validate_relative_path(relative, "Project path")
    root = project_root.expanduser().resolve()
    current = root
    for part in PurePosixPath(normalized).parts:
        if part in ("", "."):
            continue
        current = current / part
        if current.is_symlink():
            raise StudioTestError(f"Project path cannot traverse symlinks: {relative}")
    resolved = (root / Path(*PurePosixPath(normalized).parts)).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise StudioTestError(f"Project path escapes the selected root: {relative}") from exc
    return resolved


def validate_config(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise StudioTestError("Config must be a JSON object.")
    if value.get("schema_version") != 1:
        raise StudioTestError("schema_version must be 1.")
    if value.get("version") != VERSION:
        raise StudioTestError(f"Config version must be {VERSION}.")
    validate_relative_path(value.get("source_root"), "source_root")
    for key, minimum, maximum in (
        ("default_clients", 1, MAX_CLIENTS),
        ("client_wait_seconds", 1, 180),
        ("client_report_wait_seconds", 1, 180),
        ("leave_wait_seconds", 1, 60),
    ):
        number = value.get(key)
        if not isinstance(number, int) or isinstance(number, bool) or not minimum <= number <= maximum:
            raise StudioTestError(f"{key} must be an integer from {minimum} to {maximum}.")
    return value


def config_path(project_root: Path) -> Path:
    return resolve_project_path(project_root, CONFIG_REL)


def write_json_new(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() or path.is_symlink():
        raise StudioTestError(f"Refusing to overwrite an existing file: {path}")
    data = json.dumps(value, indent=2, sort_keys=True) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                                     dir=path.parent, prefix=f".{path.name}.",
                                     suffix=".tmp", delete=False) as stream:
        temp_path = Path(stream.name)
        stream.write(data)
        stream.flush()
    try:
        if path.exists() or path.is_symlink():
            raise StudioTestError(f"File appeared during write; refusing to overwrite: {path}")
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


def load_config(project_root: Path) -> tuple[dict[str, Any], Path, bool]:
    path = config_path(project_root)
    if not path.exists():
        return validate_config(default_config()), path, False
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_CONFIG_BYTES:
        raise StudioTestError(f"Config is not a regular file or exceeds {MAX_CONFIG_BYTES} bytes: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise StudioTestError(f"Could not read config: {exc}") from exc
    return validate_config(value), path, True


def template_root() -> Path:
    return Path(__file__).resolve().parents[1] / "examples"


def scaffold(project_root: Path, config: dict[str, Any], dry_run: bool = False) -> list[Path]:
    root = project_root.expanduser().resolve()
    source_root = validate_relative_path(config["source_root"], "source_root")
    outputs: list[tuple[Path, Path]] = []
    for destination_suffix, template_suffix in TEMPLATES.items():
        if destination_suffix.startswith("src/"):
            relative = destination_suffix.replace("src/", source_root.rstrip("/") + "/", 1)
        else:
            relative = destination_suffix
        target = resolve_project_path(root, relative)
        template = (template_root() / template_suffix).resolve()
        try:
            template.relative_to(template_root().resolve())
        except ValueError as exc:
            raise StudioTestError("Template path escaped the toolkit examples directory.") from exc
        if not template.is_file() or template.is_symlink():
            raise StudioTestError(f"Required V55 template is missing or unsafe: {template}")
        if target.exists() or target.is_symlink():
            raise StudioTestError(f"Refusing to overwrite an existing project file: {target}")
        outputs.append((target, template))
    if dry_run:
        return [target for target, _ in outputs]

    written: list[Path] = []
    try:
        for target, template in outputs:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.parent.is_symlink():
                raise StudioTestError(f"Refusing to write through a symlink: {target.parent}")
            with tempfile.NamedTemporaryFile("wb", dir=target.parent,
                                             prefix=f".{target.name}.", suffix=".tmp",
                                             delete=False) as stream:
                temp_path = Path(stream.name)
                stream.write(template.read_bytes())
                stream.flush()
            try:
                if target.exists() or target.is_symlink():
                    raise StudioTestError(f"File appeared during scaffold; refusing to overwrite: {target}")
                temp_path.replace(target)
                written.append(target)
            finally:
                temp_path.unlink(missing_ok=True)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return [target for target, _ in outputs]


def validate_project(project_root: Path, config: dict[str, Any]) -> dict[str, Any]:
    source_root = validate_relative_path(config["source_root"], "source_root")
    problems: list[str] = []
    checked: list[str] = []
    for suffix, markers in REQUIRED_MARKERS.items():
        relative = f"{source_root}/{suffix}"
        try:
            path = resolve_project_path(project_root, relative)
            if not path.is_file() or path.is_symlink():
                problems.append(f"Missing required test file: {relative}")
                continue
            if path.stat().st_size > 2 * 1024 * 1024:
                problems.append(f"Test file exceeds 2 MiB: {relative}")
                continue
            content = path.read_text(encoding="utf-8")
            missing = [marker for marker in markers if marker not in content]
            if missing:
                problems.append(f"{relative} is missing required markers: {', '.join(missing)}")
            checked.append(relative)
        except (OSError, UnicodeError, StudioTestError) as exc:
            problems.append(f"Could not inspect {relative}: {exc}")
    plugin_relative = ".roblox-codex/plugins/RobloxCodexStudioTestRunner.plugin.lua"
    try:
        plugin = resolve_project_path(project_root, plugin_relative)
        if not plugin.is_file() or plugin.is_symlink():
            problems.append(f"Missing required Studio plugin source: {plugin_relative}")
        else:
            checked.append(plugin_relative)
    except StudioTestError as exc:
        problems.append(str(exc))
    return {
        "status": "passed" if not problems else "blocked",
        "files_checked": checked,
        "issues": problems,
        "runtime_tests_executed": False,
    }


def redact_sensitive_text(value: object) -> str:
    text = str(value)[:1000]
    text = re.sub(r"(?i)\b(?:gh[pousr]_[A-Za-z0-9_-]{8,}|rbx[A-Za-z0-9_-]{8,})\b", "[REDACTED]", text)
    text = re.sub(r"(?i)\b(Bearer)\s+[A-Za-z0-9._~+/-]+=*", r"\1 [REDACTED]", text)
    text = re.sub(r"(?i)\b(api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[^,\s;'\"\]]+", r"\1=[REDACTED]", text)
    return text

def _valid_count(value: object, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise StudioTestError(f"{name} must be a non-negative integer.")
    return value


def _validate_test_group(group: object, label: str) -> dict[str, Any]:
    if not isinstance(group, dict):
        raise StudioTestError(f"{label} must be an object.")
    status = group.get("status")
    if status not in ("passed", "failed", "blocked", "incomplete"):
        raise StudioTestError(f"{label}.status is invalid.")
    counts = {key: _valid_count(group.get(key), f"{label}.{key}")
              for key in ("total", "passed", "failed", "skipped")}
    if counts["passed"] + counts["failed"] + counts["skipped"] > counts["total"]:
        raise StudioTestError(f"{label} result counts exceed total.")
    tests = group.get("tests")
    if not isinstance(tests, list):
        raise StudioTestError(f"{label}.tests must be an array.")
    observed = {"Pass": 0, "Fail": 0, "TimedOut": 0, "Skipped": 0, "Unknown": 0}
    for index, item in enumerate(tests):
        if not isinstance(item, dict) or not isinstance(item.get("test_id"), str) or not item["test_id"].strip():
            raise StudioTestError(f"{label}.tests[{index}] must contain a non-empty test_id.")
        test_status = item.get("status")
        if test_status not in observed:
            raise StudioTestError(f"{label}.tests[{index}].status is invalid.")
        observed[test_status] += 1
    if counts["total"] != len(tests):
        raise StudioTestError(f"{label}.total must match the number of detailed test results.")
    if status == "passed" and observed["Unknown"] != 0:
        raise StudioTestError(f"{label} cannot be passed while one or more test results are unknown.")
    if status in ("passed", "failed"):
        if observed["Pass"] != counts["passed"] or observed["Fail"] + observed["TimedOut"] != counts["failed"] or observed["Skipped"] != counts["skipped"]:
            raise StudioTestError(f"{label} summary counts do not match its detailed test results.")
    if status == "passed" and (
        counts["total"] == 0 or counts["failed"] != 0 or counts["passed"] == 0
    ):
        raise StudioTestError(f"{label} cannot be passed without at least one passing test and zero failures.")
    if status == "failed" and counts["failed"] == 0:
        raise StudioTestError(f"{label} cannot be failed without a failed or timed-out test.")
    return group


def validate_report(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise StudioTestError("Report must be a JSON object.")
    if value.get("version") != VERSION:
        raise StudioTestError(f"Report version must be {VERSION}.")
    if not isinstance(value.get("run_id"), str) or not value["run_id"].strip():
        raise StudioTestError("Report run_id must be a non-empty string.")
    status = value.get("status")
    if status not in ("passed", "failed", "blocked", "incomplete"):
        raise StudioTestError("Report status must be passed, failed, blocked, or incomplete.")
    for field in ("leave_requested", "leave_observed"):
        if not isinstance(value.get(field), bool):
            raise StudioTestError(f"{field} must be a boolean.")
    leave_target_observed = value.get("leave_target_observed", False)
    if not isinstance(leave_target_observed, bool):
        raise StudioTestError("leave_target_observed must be a boolean.")
    if value["leave_observed"] != leave_target_observed:
        raise StudioTestError("leave_observed must be backed by matching target-player departure evidence.")
    if value["leave_observed"] and not value["leave_requested"]:
        raise StudioTestError("leave_observed cannot be true when leave_requested is false.")
    expected = _valid_count(value.get("expected_clients"), "expected_clients")
    received = _valid_count(value.get("received_client_reports"), "received_client_reports")
    if not 1 <= expected <= MAX_CLIENTS:
        raise StudioTestError(f"expected_clients must be between 1 and {MAX_CLIENTS}.")
    if received > expected:
        raise StudioTestError("received_client_reports cannot exceed expected_clients.")
    server = _validate_test_group(value.get("server"), "server")
    clients = value.get("clients")
    if not isinstance(clients, list) or len(clients) != received:
        raise StudioTestError("clients must contain exactly received_client_reports entries.")
    for index, client in enumerate(clients):
        _validate_test_group(client, f"clients[{index}]")
    if status == "passed":
        if received != expected:
            raise StudioTestError("A report cannot pass with missing client evidence.")
        if server["status"] != "passed" or any(client["status"] != "passed" for client in clients):
            raise StudioTestError("A report cannot pass when server or client test evidence is not passed.")
        if value.get("leave_requested") is True and value.get("leave_observed") is not True:
            raise StudioTestError("A report cannot pass when a requested client leave was not observed.")
    if status == "failed":
        any_failed = server["status"] == "failed" or any(c["status"] == "failed" for c in clients)
        if not any_failed:
            raise StudioTestError("A failed report must contain at least one failed server/client group.")
    return value


def load_report(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_REPORT_BYTES:
        raise StudioTestError(f"Report is missing, unsafe, or exceeds {MAX_REPORT_BYTES} bytes: {path}")
    try:
        return validate_report(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise StudioTestError(f"Could not read report: {exc}") from exc


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip()).strip("-").lower()
    return (slug[:48].rstrip("-") or "case")


def regression_candidates(report: dict[str, Any]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    groups = [("server", report["server"])] + [
        (f"client-{index + 1}", group) for index, group in enumerate(report["clients"])
    ]
    for group_name, group in groups:
        for test in group["tests"]:
            if test.get("status") in ("Fail", "TimedOut", "Unknown"):
                candidates.append({
                    "group": group_name,
                    "test_id": test["test_id"],
                    "test_name": test.get("test_name", test["test_id"]),
                    "status": test.get("status"),
                    "uncaught_error": redact_sensitive_text(test.get("uncaught_error", "")),
                    "failures": [
                        {
                            "line": failure.get("line"),
                            "message": redact_sensitive_text(failure.get("message", "")),
                        }
                        for failure in (test.get("failures", [])[:20] if isinstance(test.get("failures", []), list) else [])
                        if isinstance(failure, dict)
                    ],
                })
    return candidates


def write_regression(project_root: Path, config: dict[str, Any], report: dict[str, Any],
                     test_id: str, kind: str, name: str | None = None) -> Path:
    if report.get("status") != "failed":
        raise StudioTestError("Regression scaffolds can only be generated from a failed report.")
    matches = [item for item in regression_candidates(report) if item["test_id"] == test_id]
    if not matches:
        raise StudioTestError("The requested test_id is not a failed/timeout/unknown test in this report.")
    if kind not in ("server", "client"):
        raise StudioTestError("kind must be server or client.")
    failed = matches[0]
    display_name = name.strip() if isinstance(name, str) and name.strip() else failed["test_name"]
    literal_name = json.dumps(f"Regression: {display_name}", ensure_ascii=True)
    literal_id = json.dumps(failed["test_id"], ensure_ascii=True)
    literal_error = json.dumps(failed["uncaught_error"], ensure_ascii=True)
    source_root = validate_relative_path(config["source_root"], "source_root")
    service_path = ("ServerScriptService" if kind == "server" else "StarterPlayer/StarterPlayerScripts")
    folder = "Regressions"
    relative = f"{source_root}/{service_path}/RobloxCodexTests/{folder}/Regression_{slugify(display_name)}.lua"
    destination = resolve_project_path(project_root, relative)
    if destination.exists() or destination.is_symlink():
        raise StudioTestError(f"Refusing to overwrite an existing regression case: {destination}")
    source = (
        "-- Generated by V55 from captured Studio failure evidence.\n"
        "-- Complete the arrange/act/assert steps, then remove the intentional Skip.\n"
        "local function register(suite)\n"
        f"    suite:RegisterTest({literal_name}, function(test, context)\n"
        f"        local originalTestId = {literal_id}\n"
        f"        local originalError = {literal_error}\n"
        "        -- TODO Arrange: recreate the smallest deterministic state for this failure.\n"
        "        -- TODO Act: perform the action that originally triggered the failure.\n"
        "        -- TODO Assert: use test:Check(actual, expected, message) for the fixed behavior.\n"
        "        -- Keep this skipped until the reproduction and assertion are implemented.\n"
        "        context:Skip(\"Generated regression scaffold is not implemented yet.\")\n"
        "    end, { Tags = { \"regression\" } })\n"
        "end\n\n"
        "return register\n"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.parent.is_symlink():
        raise StudioTestError(f"Refusing to write through a symlink: {destination.parent}")
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                                     dir=destination.parent, prefix=f".{destination.name}.",
                                     suffix=".tmp", delete=False) as stream:
        temp_path = Path(stream.name)
        stream.write(source)
        stream.flush()
    try:
        if destination.exists() or destination.is_symlink():
            raise StudioTestError(f"File appeared during regression creation: {destination}")
        temp_path.replace(destination)
    finally:
        temp_path.unlink(missing_ok=True)
    return destination


def emit(value: dict[str, Any]) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Create a project-local Studio test config without overwriting.")
    sub.add_parser("doctor", help="Check project config and scaffold prerequisites.")
    scaffold_cmd = sub.add_parser("scaffold", help="Add V55 server/client runners and Studio plugin source.")
    scaffold_cmd.add_argument("--dry-run", action="store_true")
    sub.add_parser("validate", help="Validate scaffold structure and required Studio APIs.")
    report_cmd = sub.add_parser("report", help="Validate a captured Studio run report.")
    report_cmd.add_argument("--input", type=Path, required=True)
    regression_cmd = sub.add_parser("regression", help="Generate a skipped regression scaffold from a failed report.")
    regression_cmd.add_argument("--report", type=Path, required=True)
    regression_cmd.add_argument("--test-id", required=True)
    regression_cmd.add_argument("--kind", choices=("server", "client"), required=True)
    regression_cmd.add_argument("--name")
    args = parser.parse_args(argv)
    project_root = args.project_root.expanduser().resolve()

    try:
        if args.command == "init":
            path = config_path(project_root)
            write_json_new(path, default_config())
            emit({"status": "passed", "config": str(path), "version": VERSION})
            return 0

        config, config_file, exists = load_config(project_root)
        if args.command == "doctor":
            source = resolve_project_path(project_root, config["source_root"])
            status = "passed" if exists and source.is_dir() else "blocked"
            emit({
                "status": status,
                "version": VERSION,
                "config": str(config_file),
                "config_exists": exists,
                "source_root": str(source),
                "source_root_exists": source.is_dir(),
                "recommendation": "Run init, create the configured source root, then run scaffold." if status != "passed" else "Run scaffold and validate before connecting Studio.",
                "runtime_tests_executed": False,
            })
            return 0 if status == "passed" else 2

        if args.command == "scaffold":
            paths = scaffold(project_root, config, dry_run=args.dry_run)
            emit({"status": "passed", "dry_run": args.dry_run, "files": [str(p) for p in paths], "written": not args.dry_run})
            return 0

        if args.command == "validate":
            result = validate_project(project_root, config)
            emit(result)
            return 0 if result["status"] == "passed" else 2

        if args.command == "report":
            report_path = args.input if args.input.is_absolute() else resolve_project_path(project_root, args.input.as_posix())
            report = load_report(report_path)
            summary = {
                "status": report["status"],
                "run_id": report["run_id"],
                "expected_clients": report["expected_clients"],
                "received_client_reports": report["received_client_reports"],
                "server": {k: report["server"][k] for k in ("total", "passed", "failed", "skipped")},
                "clients": [{k: group[k] for k in ("total", "passed", "failed", "skipped")} for group in report["clients"]],
                "runtime_evidence_present": True,
            }
            emit(summary)
            return {"passed": 0, "failed": 1, "blocked": 2, "incomplete": 2}[report["status"]]

        if args.command == "regression":
            report_path = args.report if args.report.is_absolute() else resolve_project_path(project_root, args.report.as_posix())
            report = load_report(report_path)
            if report["status"] != "failed":
                raise StudioTestError("Regression scaffolds can only be generated from a failed report.")
            destination = write_regression(project_root, config, report, args.test_id, args.kind, args.name)
            emit({"status": "passed", "file": str(destination), "test_id": args.test_id, "runtime_test_created": False})
            return 0

    except (OSError, UnicodeError, StudioTestError, json.JSONDecodeError) as exc:
        emit({"status": "blocked", "error": str(exc)})
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
