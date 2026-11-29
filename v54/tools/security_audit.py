#!/usr/bin/env python3
"""Read-only heuristic security and trust-boundary review for Roblox Luau projects."""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath

VERSION = "54.0.0"
CONFIG = ".roblox-codex/security-audit.json"
BUILTIN_EXCLUDES = {
    ".git", ".roblox-codex", "__pycache__", "node_modules", "Packages",
    "vendor", "build", "target", "dist",
}
MAX_CONFIG_BYTES = 1024 * 1024
DEFAULT_MAX_FILE_BYTES = 1024 * 1024
MAX_ALLOWED_FILE_BYTES = 8 * 1024 * 1024

SECRET_PATTERN = re.compile(
    r"""(?i)\b(?:api[_-]?key|secret(?:_key)?|access[_-]?token|auth[_-]?token|password|passwd|client[_-]?secret|authorization|credential)\b\s*[:=]\s*(?P<quote>["'])(?P<value>[^"'\r\n]{12,})(?P=quote)"""
)

RULES = {
    "SEC001": {
        "severity": "critical", "confidence": "high", "category": "secrets",
        "pattern": SECRET_PATTERN, "title": "Possible hardcoded credential",
        "recommendation": "Remove the literal credential, rotate it if it was real, and use an approved secret-management path. Never commit Roblox cookies or API keys.",
        "secret": True,
    },
    "EXEC001": {
        "severity": "critical", "confidence": "high", "category": "dynamic-execution",
        "pattern": re.compile(r"\bloadstring\s*\("),
        "title": "Dynamic code loading",
        "recommendation": "Remove dynamic code loading unless the feature is essential, tightly controlled, and explicitly reviewed. Prefer versioned source shipped with the experience.",
    },
    "EXEC002": {
        "severity": "high", "confidence": "high", "category": "dynamic-dependencies",
        "pattern": re.compile(r"\brequire\s*\(\s*\d{5,}\s*\)"),
        "title": "Numeric asset require",
        "recommendation": "Verify the asset owner, provenance, permissions, and exact code. Prefer reviewed in-project ModuleScripts over opaque external asset IDs.",
    },
    "EXEC003": {
        "severity": "review", "confidence": "medium", "category": "environment-mutation",
        "pattern": re.compile(r"\b(?:getfenv|setfenv)\s*\("),
        "title": "Environment access or mutation",
        "recommendation": "Review why the environment API is needed and whether a narrower dependency-injection approach is safer.",
    },
    "NET001": {
        "severity": "review", "confidence": "low", "category": "remote-boundaries",
        "pattern": re.compile(r"\bOnServerEvent\s*:\s*Connect\s*\(|\bOnServerInvoke\s*="),
        "title": "Server remote entry point",
        "recommendation": "Manually verify server-side type, ownership, permission, state, range, and rate-limit checks. Treat every client argument as untrusted; the presence of this handler is not itself a vulnerability.",
    },
    "NET002": {
        "severity": "review", "confidence": "low", "category": "network-egress",
        "pattern": re.compile(r"\b(?:HttpService|httpService)\s*:\s*(?:GetAsync|PostAsync|RequestAsync)\s*\("),
        "title": "HTTP request",
        "recommendation": "Review the destination, response validation, data disclosure, retry limits, and whether credentials are kept out of URLs and logs.",
    },
    "DATA001": {
        "severity": "review", "confidence": "low", "category": "persistence",
        "pattern": re.compile(r"\b\w*[Dd]ata[Ss]tore\w*\s*:\s*(?:GetAsync|SetAsync|UpdateAsync|RemoveAsync)\s*\("),
        "title": "DataStore operation",
        "recommendation": "Review protected-call handling, retry/backoff, session ownership, schema compatibility, idempotency, and recovery behavior.",
    },
    "CLIENT001": {
        "severity": "info", "confidence": "low", "category": "client-context",
        "pattern": re.compile(r"\b(?:Players\s*\.\s*LocalPlayer|LocalPlayer)\b"),
        "title": "Client-local context",
        "recommendation": "Keep client code presentation-focused. The server must independently validate rewards, inventory, damage, purchases, progression, and other authoritative state.",
    },
}

PLACEHOLDER_VALUES = (
    "your_", "replace_", "placeholder", "changeme", "change_me",
    "example_", "redacted", "dummy", "todo", "xxx",
)


class AuditError(ValueError):
    """Raised when project paths or audit configuration are unsafe or invalid."""


def default_config() -> dict:
    return {
        "schema_version": 1,
        "version": VERSION,
        "source_paths": ["src"],
        "exclude_patterns": ["**/generated/**", "**/vendor/**", "**/Packages/**"],
        "max_file_bytes": DEFAULT_MAX_FILE_BYTES,
        "disabled_rules": [],
    }


def _validate_relative(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AuditError(f"{label} must be a non-empty relative path or pattern.")
    normalized = value.strip().replace("\\", "/")
    win = PureWindowsPath(value.strip())
    posix = PurePosixPath(normalized)
    if win.is_absolute() or bool(win.drive) or posix.is_absolute() or ".." in posix.parts:
        raise AuditError(f"{label} must not be absolute or contain parent traversal: {value}")
    return normalized


def resolve_project_path(root: Path, value: str) -> Path:
    normalized = _validate_relative(value, "Project path")
    root = root.expanduser().resolve()
    cursor = root
    for part in PurePosixPath(normalized).parts:
        if part in ("", "."):
            continue
        cursor = cursor / part
        if cursor.is_symlink():
            raise AuditError(f"Project paths cannot traverse symlinks: {value}")
    resolved = (root / Path(*PurePosixPath(normalized).parts)).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise AuditError(f"Path escapes the project root: {value}") from exc
    return resolved


def validate_config(data: object) -> dict:
    if not isinstance(data, dict):
        raise AuditError("Config must be a JSON object.")
    if data.get("schema_version") != 1:
        raise AuditError("schema_version must be 1.")
    if data.get("version") != VERSION:
        raise AuditError(f"Config version must be {VERSION}.")
    sources = data.get("source_paths")
    if not isinstance(sources, list) or not sources:
        raise AuditError("source_paths must be a non-empty array.")
    for value in sources:
        _validate_relative(value, "source_paths entry")
    excludes = data.get("exclude_patterns")
    if not isinstance(excludes, list):
        raise AuditError("exclude_patterns must be an array.")
    for value in excludes:
        _validate_relative(value, "exclude_patterns entry")
    max_bytes = data.get("max_file_bytes")
    if (not isinstance(max_bytes, int) or isinstance(max_bytes, bool)
            or not 1024 <= max_bytes <= MAX_ALLOWED_FILE_BYTES):
        raise AuditError(f"max_file_bytes must be between 1024 and {MAX_ALLOWED_FILE_BYTES}.")
    disabled = data.get("disabled_rules")
    if not isinstance(disabled, list) or any(not isinstance(x, str) for x in disabled):
        raise AuditError("disabled_rules must be an array of rule IDs.")
    unknown = sorted(set(disabled) - set(RULES))
    if unknown:
        raise AuditError("Unknown disabled rule IDs: " + ", ".join(unknown))
    return data


def config_path(root: Path) -> Path:
    return resolve_project_path(root, CONFIG)


def write_json_atomic(path: Path, data: dict, overwrite: bool = False) -> None:
    path = path.expanduser().absolute()
    if path.exists() and not overwrite:
        raise AuditError(f"Config already exists; refusing to overwrite it: {path}")
    if path.parent.is_symlink() or (path.exists() and path.is_symlink()):
        raise AuditError("Refusing to write through a symlink.")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists() and not overwrite:
            raise AuditError(f"Config appeared during initialization; refusing to overwrite it: {path}")
        os.replace(temp_name, path)
        if os.name != "nt":
            os.chmod(path, 0o600)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def load_config(root: Path) -> tuple[dict, Path, bool]:
    path = config_path(root)
    if not path.exists():
        return validate_config(default_config()), path, False
    if not path.is_file() or path.stat().st_size > MAX_CONFIG_BYTES:
        raise AuditError(f"Config is missing, not a file, or too large: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AuditError(f"Cannot read JSON config: {exc}") from exc
    return validate_config(data), path, True


def _inside_excluded(relative: str, patterns: list[str]) -> bool:
    parts = PurePosixPath(relative).parts
    if any(part in BUILTIN_EXCLUDES for part in parts):
        return True
    for pattern in patterns:
        trimmed = pattern.rstrip("/")
        if fnmatch.fnmatchcase(relative, pattern) or relative == trimmed or relative.startswith(trimmed + "/"):
            return True
    return False


def discover_luau_files(root: Path, config: dict) -> list[Path]:
    root = root.expanduser().resolve()
    sources = [resolve_project_path(root, value) for value in config["source_paths"]]
    for source in sources:
        if not source.is_dir():
            raise AuditError(f"Configured source directory does not exist: {source}")
    found: set[Path] = set()
    for source in sources:
        for path in source.rglob("*"):
            if path.is_symlink():
                raise AuditError(f"Source trees cannot contain symlink entries: {path}")
            if not path.is_file() or path.suffix.lower() not in (".lua", ".luau"):
                continue
            relative = path.relative_to(root).as_posix()
            if _inside_excluded(relative, config["exclude_patterns"]):
                continue
            resolved = path.resolve()
            try:
                resolved.relative_to(root)
            except ValueError as exc:
                raise AuditError(f"Source path escapes project root: {path}") from exc
            found.add(resolved)
    return sorted(found, key=lambda item: item.relative_to(root).as_posix().casefold())


def mask_lua(source: str, mask_strings: bool = False) -> str:
    """Mask Lua comments, and optionally string literals, while preserving offsets and newlines."""
    chars = list(source)
    length = len(source)
    index = 0
    quote: str | None = None
    long_comment_close: str | None = None
    long_string_close: str | None = None

    def blank(start: int, end: int) -> None:
        for position in range(start, min(end, length)):
            if chars[position] not in "\r\n":
                chars[position] = " "

    while index < length:
        if long_comment_close is not None:
            if source.startswith(long_comment_close, index):
                end = index + len(long_comment_close)
                blank(index, end)
                index = end
                long_comment_close = None
            else:
                blank(index, index + 1)
                index += 1
            continue
        if long_string_close is not None:
            if source.startswith(long_string_close, index):
                end = index + len(long_string_close)
                if mask_strings:
                    blank(index, end)
                index = end
                long_string_close = None
            else:
                if mask_strings:
                    blank(index, index + 1)
                index += 1
            continue
        if quote is not None:
            if source[index] == "\\":
                index = min(length, index + 2)
                continue
            if source[index] == quote:
                if mask_strings:
                    blank(index, index + 1)
                quote = None
                index += 1
                continue
            if mask_strings:
                blank(index, index + 1)
            index += 1
            continue
        if source.startswith("--", index):
            opener = re.match(r"--\[(=*)\[", source[index:])
            if opener:
                end = index + len(opener.group(0))
                blank(index, end)
                long_comment_close = "]" + opener.group(1) + "]"
                index = end
            else:
                end = source.find("\n", index)
                if end < 0:
                    end = length
                blank(index, end)
                index = end
            continue
        if source[index] in ("'", '"'):
            quote = source[index]
            if mask_strings:
                blank(index, index + 1)
            index += 1
            continue
        if source[index] == "[":
            opener = re.match(r"\[(=*)\[", source[index:])
            if opener:
                end = index + len(opener.group(0))
                long_string_close = "]" + opener.group(1) + "]"
                if mask_strings:
                    blank(index, end)
                index = end
                continue
        index += 1
    return "".join(chars)


def _is_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    if lowered in {"example", "sample", "none", "null", "false", "true"}:
        return True
    return lowered.startswith(PLACEHOLDER_VALUES)


def _redact(line: str) -> str:
    def replacement(match: re.Match) -> str:
        token = match.group(0)
        start = match.start("value") - match.start()
        end = match.end("value") - match.start()
        return token[:start] + "[REDACTED]" + token[end:]
    return SECRET_PATTERN.sub(replacement, line)


def _make_finding(relative: str, line_number: int, rule_id: str, rule: dict, raw_line: str) -> dict:
    snippet = _redact(raw_line).strip()
    if len(snippet) > 200:
        snippet = snippet[:197] + "..."
    return {
        "rule_id": rule_id, "severity": rule["severity"], "confidence": rule["confidence"],
        "category": rule["category"], "file": relative, "line": line_number,
        "title": rule["title"], "recommendation": rule["recommendation"], "snippet": snippet,
    }


def scan_project(root: Path, config: dict) -> dict:
    root = root.expanduser().resolve()
    config = validate_config(config)
    files = discover_luau_files(root, config)
    report = {
        "version": VERSION, "project_root": str(root), "status": "passed",
        "files_discovered": len(files), "files_scanned": 0, "files_skipped": 0,
        "findings": [], "summary": {"critical": 0, "high": 0, "review": 0, "info": 0},
        "limitations": [
            "This is a heuristic text scan, not a Luau parser or proof of security.",
            "Review findings in project context; absence of findings does not establish that a game is secure.",
        ],
    }
    if not files:
        report["status"] = "blocked"
        report["message"] = "No .lua or .luau source files were found in the configured source paths."
        return report
    disabled = set(config["disabled_rules"])
    for path in files:
        relative = path.relative_to(root).as_posix()
        try:
            size = path.stat().st_size
        except OSError as exc:
            report["files_skipped"] += 1
            report["findings"].append({
                "rule_id": "SCAN002", "severity": "review", "confidence": "high",
                "category": "scan-integrity", "file": relative, "line": 1,
                "title": "Could not inspect source file",
                "recommendation": "Resolve the read error and rerun the audit; this file was not scanned.",
                "snippet": str(exc)[:200],
            })
            continue
        if size > config["max_file_bytes"]:
            report["files_skipped"] += 1
            report["findings"].append({
                "rule_id": "SCAN001", "severity": "review", "confidence": "high",
                "category": "scan-integrity", "file": relative, "line": 1,
                "title": "Source file exceeded the configured size limit",
                "recommendation": "Review this file separately or increase max_file_bytes after considering scan cost. It was not scanned.",
                "snippet": f"{size} bytes exceeds {config['max_file_bytes']} bytes.",
            })
            continue
        try:
            raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            report["files_skipped"] += 1
            report["findings"].append({
                "rule_id": "SCAN002", "severity": "review", "confidence": "high",
                "category": "scan-integrity", "file": relative, "line": 1,
                "title": "Could not decode source file as UTF-8",
                "recommendation": "Resolve the encoding/read issue and rerun the audit; this file was not scanned.",
                "snippet": str(exc)[:200],
            })
            continue
        comment_masked = mask_lua(raw, mask_strings=False).splitlines()
        code_masked = mask_lua(raw, mask_strings=True).splitlines()
        original_lines = raw.splitlines()
        report["files_scanned"] += 1
        for line_number, (comment_line, code_line, raw_line) in enumerate(
            zip(comment_masked, code_masked, original_lines), 1
        ):
            if "SEC001" not in disabled:
                for match in SECRET_PATTERN.finditer(comment_line):
                    if not _is_placeholder(match.group("value")):
                        report["findings"].append(
                            _make_finding(relative, line_number, "SEC001", RULES["SEC001"], raw_line)
                        )
            for rule_id, rule in RULES.items():
                if rule_id in disabled or rule.get("secret"):
                    continue
                for _match in rule["pattern"].finditer(code_line):
                    report["findings"].append(
                        _make_finding(relative, line_number, rule_id, rule, raw_line)
                    )
    report["findings"].sort(
        key=lambda item: (item["file"].casefold(), item["line"], item["rule_id"])
    )
    for finding in report["findings"]:
        severity = finding["severity"]
        report["summary"][severity] = report["summary"].get(severity, 0) + 1
    severities = {item["severity"] for item in report["findings"]}
    if severities.intersection({"critical", "high"}):
        report["status"] = "failed"
    elif "review" in severities or report["files_skipped"]:
        report["status"] = "review"
    return report


def doctor(root: Path, config: dict, config_found: bool) -> dict:
    root = root.expanduser().resolve()
    sources = []
    for value in config["source_paths"]:
        path = resolve_project_path(root, value)
        sources.append({"path": path.relative_to(root).as_posix(), "exists": path.is_dir()})
    blocked = [item for item in sources if not item["exists"]]
    return {
        "version": VERSION, "project_root": str(root), "config_path": CONFIG,
        "config_found": config_found, "source_paths": sources,
        "status": "blocked" if blocked else "passed",
        "message": "Configured source paths are ready." if not blocked else "One or more source directories are missing.",
    }


def _print_report(report: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return
    if "findings" not in report:
        print(f"V54 security audit: {report['status']}")
        print(report.get("message", ""))
        return
    print(f"V54 security audit: {report['status']}")
    print(f"Files discovered: {report['files_discovered']}; scanned: {report['files_scanned']}; skipped: {report['files_skipped']}")
    print("Findings: " + ", ".join(f"{key}={value}" for key, value in report["summary"].items()))
    for item in report["findings"]:
        print(f"[{item['severity'].upper()}] {item['rule_id']} {item['file']}:{item['line']} — {item['title']}")
        if item["snippet"]:
            print("  " + item["snippet"])
        print("  " + item["recommendation"])
    for limitation in report.get("limitations", []):
        print("LIMITATION: " + limitation)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Create project config without overwriting existing files.")
    doctor_parser = commands.add_parser("doctor", help="Validate config and source directories.")
    doctor_parser.add_argument("--json", action="store_true")
    scan_parser = commands.add_parser("scan", help="Run the read-only Luau security review.")
    scan_parser.add_argument("--json", action="store_true")
    scan_parser.add_argument("--strict", action="store_true", help="Return non-zero for manual-review findings too.")
    args = parser.parse_args(argv)
    root = args.project_root.expanduser().resolve()
    try:
        config, path, config_found = load_config(root)
        if args.command == "init":
            write_json_atomic(path, config, overwrite=False)
            print(f"Created project-local config: {path}")
            return 0
        if args.command == "doctor":
            report = doctor(root, config, config_found)
            _print_report(report, args.json)
            return 0 if report["status"] == "passed" else 2
        report = scan_project(root, config)
        _print_report(report, args.json)
        if report["status"] == "failed":
            return 1
        if report["status"] == "blocked":
            return 2
        if args.strict and report["status"] == "review":
            return 1
        return 0
    except (AuditError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
