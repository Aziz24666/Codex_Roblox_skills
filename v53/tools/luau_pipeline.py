#!/usr/bin/env python3
"""Project-aware Luau quality checks and safe Rojo build orchestration."""
from __future__ import annotations
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "53.0.0"
CONFIG = Path(".roblox-codex/luau-pipeline.json")
TOOLS = {
    "luau_analyze": ["luau-analyze"],
    "selene": ["selene"],
    "stylua": ["stylua"],
    "rojo": ["rojo"],
}
TIMEOUTS = {"analysis_seconds": 120, "format_seconds": 120, "build_seconds": 180}
EXCLUDES = {".git", ".roblox-codex", "node_modules", "target", "build", "__pycache__"}

class PipelineError(ValueError):
    pass

def defaults():
    return {
        "schema_version": 1, "version": VERSION,
        "source_paths": ["src"], "exclude_paths": [],
        "project_file": "default.project.json",
        "build_output": "build/experience.rbxlx",
        "tools": {k: {"enabled": True, "command": v[:]} for k, v in TOOLS.items()},
        "timeouts": TIMEOUTS.copy(),
    }

def inside(root: Path, path: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False

def project_path(root: Path, value: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise PipelineError("Project paths must be non-empty relative paths.")
    rel = Path(value)
    if rel.is_absolute() or ".." in rel.parts:
        raise PipelineError(f"Absolute paths and parent traversal are forbidden: {value}")
    root = root.expanduser().resolve()
    cursor = root
    for part in rel.parts:
        if part in ("", "."):
            continue
        cursor = cursor / part
        if cursor.is_symlink():
            raise PipelineError(f"Project paths cannot traverse symlinks: {value}")
    resolved = (root / rel).resolve()
    if not inside(root, resolved):
        raise PipelineError(f"Path escapes project root: {value}")
    return resolved

def validate(data):
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise PipelineError("Config must be a JSON object with schema_version 1.")
    if data.get("version") != VERSION:
        raise PipelineError(f"Config version must be {VERSION}.")
    for key in ("source_paths", "exclude_paths"):
        value = data.get(key)
        if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
            raise PipelineError(f"{key} must be an array of non-empty relative paths.")
    if not data["source_paths"]:
        raise PipelineError("source_paths must not be empty.")
    for key in ("project_file", "build_output"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise PipelineError(f"{key} must be a non-empty relative path.")
    tools = data.get("tools")
    if not isinstance(tools, dict):
        raise PipelineError("tools must be an object.")
    for name in TOOLS:
        item = tools.get(name)
        if (not isinstance(item, dict) or not isinstance(item.get("enabled"), bool)
                or not isinstance(item.get("command"), list) or not item["command"]
                or any(not isinstance(x, str) or not x for x in item["command"])):
            raise PipelineError(f"tools.{name} needs enabled:boolean and command:string[].")
    timeouts = data.get("timeouts")
    if not isinstance(timeouts, dict):
        raise PipelineError("timeouts must be an object.")
    for key in TIMEOUTS:
        value = timeouts.get(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not 1 <= value <= 1800:
            raise PipelineError(f"timeouts.{key} must be between 1 and 1800 seconds.")
    return data

def load(root):
    path = project_path(root, CONFIG.as_posix())
    if not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise PipelineError(f"Pipeline config missing or too large: {path}. Run init first.")
    try:
        return validate(json.loads(path.read_text(encoding="utf-8"))), path
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PipelineError(f"Cannot read JSON config: {exc}") from exc

def atomic_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink() or (path.exists() and path.is_symlink()):
        raise PipelineError("Refusing to write through a symlink.")
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        if os.name != "nt":
            os.chmod(path, 0o600 if path.name == CONFIG.name else 0o644)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def discover(root, config):
    root = root.resolve()
    sources = [project_path(root, p) for p in config["source_paths"]]
    excludes = [project_path(root, p) for p in config["exclude_paths"]]
    for p in sources:
        if not p.is_dir():
            raise PipelineError(f"Configured source directory does not exist: {p}")
    found = set()
    for source in sources:
        for p in source.rglob("*"):
            if p.is_symlink():
                raise PipelineError(f"Source trees cannot contain symlink entries: {p}")
            if p.is_file() and p.suffix.lower() in (".lua", ".luau"):
                relparts = p.relative_to(root).parts
                if any(part in EXCLUDES for part in relparts):
                    continue
                if any(inside(ex, p.resolve()) for ex in excludes):
                    continue
                resolved = p.resolve()
                if not inside(root, resolved):
                    raise PipelineError(f"Source escapes project root: {p}")
                found.add(resolved)
    return sorted(found, key=lambda p: p.as_posix().casefold())

def command_for(config, name):
    item = config["tools"][name]
    if not item["enabled"]:
        raise PipelineError(f"{name} is disabled in the project config.")
    cmd = item["command"][:]
    exe = cmd[0]
    if Path(exe).is_absolute():
        if not Path(exe).is_file():
            raise FileNotFoundError(f"Configured executable not found: {exe}")
    elif shutil.which(exe) is None:
        raise FileNotFoundError(f"Required executable not found on PATH: {exe}")
    return cmd

def invoke(config, name, args, root, timeout):
    try:
        cmd = command_for(config, name) + args
    except (PipelineError, FileNotFoundError) as exc:
        return {"tool": name, "status": "blocked", "exit_code": None,
                "command": None, "stdout": "", "stderr": str(exc)}
    try:
        done = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout,
                              check=False, shell=False)
        return {"tool": name, "status": "passed" if done.returncode == 0 else "failed",
                "exit_code": done.returncode, "command": cmd,
                "stdout": done.stdout[-20000:], "stderr": done.stderr[-20000:]}
    except subprocess.TimeoutExpired:
        return {"tool": name, "status": "timeout", "exit_code": None,
                "command": cmd, "stdout": "", "stderr": f"Timed out after {timeout:g}s."}
    except OSError as exc:
        return {"tool": name, "status": "failed", "exit_code": None,
                "command": cmd, "stdout": "", "stderr": str(exc)}

def quality(root, config, stages=None, apply=False):
    root = root.expanduser().resolve()
    files = discover(root, config)
    stages = stages or set(("luau_analyze", "selene", "stylua"))
    report = {"version": VERSION, "project_root": str(root), "source_file_count": len(files),
              "files": [p.relative_to(root).as_posix() for p in files],
              "results": [], "status": "passed"}
    if not files:
        report["status"] = "blocked"
        report["results"].append({"tool": "discovery", "status": "blocked",
            "exit_code": None, "stderr": "No .lua or .luau files were found."})
        return report
    for name in ("luau_analyze", "selene", "stylua"):
        if name not in stages:
            continue
        args = report["files"][:]
        timeout = config["timeouts"]["analysis_seconds"]
        if name == "stylua":
            if not apply:
                args.insert(0, "--check")
            timeout = config["timeouts"]["format_seconds"]
        report["results"].append(invoke(config, name, args, root, timeout))
    states = {r["status"] for r in report["results"]}
    if "failed" in states or "timeout" in states:
        report["status"] = "failed"
    elif "blocked" in states:
        report["status"] = "blocked"
    return report

def build(root, config, overwrite=False):
    root = root.expanduser().resolve()
    manifest = project_path(root, config["project_file"])
    output = project_path(root, config["build_output"])
    if not manifest.is_file():
        raise PipelineError(f"Rojo project manifest not found: {manifest}")
    if not output.parent.exists():
        output.parent.mkdir(parents=True, exist_ok=True)
    try:
        obj = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PipelineError(f"Rojo manifest must be valid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise PipelineError("Rojo manifest must contain a JSON object.")
    if output == manifest:
        raise PipelineError("Build output cannot overwrite the Rojo manifest.")
    if output.exists() and not overwrite:
        raise PipelineError(f"Build artifact already exists; use --overwrite to replace it: {output}")
    result = invoke(config, "rojo", ["build", manifest.relative_to(root).as_posix(),
                    "--output", output.relative_to(root).as_posix()],
                    root, config["timeouts"]["build_seconds"])
    result["output_path"] = output.relative_to(root).as_posix()
    if result["status"] == "passed":
        if not output.is_file() or output.stat().st_size == 0:
            result["status"] = "failed"
            result["stderr"] = "Rojo exited successfully but did not create a non-empty artifact."
        else:
            result["artifact_bytes"] = output.stat().st_size
    return result

def load_config(root, allow_missing=False):
    path = project_path(root, CONFIG.as_posix())
    if not path.exists() and allow_missing:
        return defaults(), path
    return load(root)

# Stable test/integration API names.
default_config = defaults
validate_config = validate
resolve_project_path = project_path
discover_luau_files = discover
run_quality = quality
run_rojo_build = build
write_json_atomic = atomic_json

def doctor(root, config):
    report = {"version": VERSION, "status": "ready", "tools": {}, "source_paths": []}
    for item in config["source_paths"]:
        entry = {"path": item, "exists": False}
        try:
            path = project_path(root, item)
            entry["exists"] = path.is_dir()
            if not entry["exists"]:
                entry["error"] = "Configured source directory does not exist."
        except PipelineError as exc:
            entry["error"] = str(exc)
        report["source_paths"].append(entry)
        if not entry["exists"]:
            report["status"] = "blocked"
    for name in TOOLS:
        try:
            cmd = command_for(config, name)
            report["tools"][name] = {"available": True, "executable": shutil.which(cmd[0]) or cmd[0]}
        except (PipelineError, FileNotFoundError) as exc:
            report["tools"][name] = {"available": False, "error": str(exc)}
            report["status"] = "blocked"
    return report

def emit(report, as_json):
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        print(f"V53 Luau pipeline: {report.get('status', 'unknown').upper()}")
        for r in report.get("results", []):
            print(f"- {r['tool']}: {r['status']}")
            if r.get("stderr"):
                print(r["stderr"][:1200])
        if report.get("output_path"):
            print("Build output: " + report["output_path"])

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    subs = parser.add_subparsers(dest="action", required=True)
    init = subs.add_parser("init")
    init.add_argument("--force", action="store_true")
    doctor_p = subs.add_parser("doctor"); doctor_p.add_argument("--json", action="store_true")
    for name in ("analyze", "lint", "format", "check"):
        p = subs.add_parser(name); p.add_argument("--json", action="store_true")
        if name == "format": p.add_argument("--apply", action="store_true")
    build_p = subs.add_parser("build")
    build_p.add_argument("--overwrite", action="store_true"); build_p.add_argument("--json", action="store_true")
    verify = subs.add_parser("verify")
    verify.add_argument("--build", action="store_true"); verify.add_argument("--overwrite", action="store_true")
    verify.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = args.project_root.expanduser().resolve()
    if not root.is_dir():
        print(f"ERROR: project root is not a directory: {root}", file=sys.stderr); return 2
    try:
        if args.action == "init":
            path = project_path(root, CONFIG.as_posix())
            if path.exists() and not args.force:
                raise PipelineError(f"Config already exists; refusing to overwrite: {path}")
            atomic_json(path, defaults())
            print(f"Created pipeline config: {path}"); return 0
        config, _ = load(root)
        if args.action == "doctor":
            report = doctor(root, config); emit(report, args.json)
            return 0 if report["status"] == "ready" else 1
        stages = {"analyze": {"luau_analyze"}, "lint": {"selene"},
                  "format": {"stylua"}, "check": set(("luau_analyze", "selene", "stylua"))}
        if args.action in stages:
            report = quality(root, config, stages[args.action], getattr(args, "apply", False))
            report["format_mode"] = "apply" if getattr(args, "apply", False) else "check"
            emit(report, args.json); return 0 if report["status"] == "passed" else 1
        if args.action == "build":
            result = build(root, config, args.overwrite)
            report = {"version": VERSION, "status": result["status"], "results": [result],
                      "output_path": result.get("output_path")}
            emit(report, args.json); return 0 if result["status"] == "passed" else 1
        if args.action == "verify":
            q = quality(root, config)
            b = build(root, config, args.overwrite) if args.build and q["status"] == "passed" else None
            status = b["status"] if b and b["status"] != "passed" else q["status"]
            report = {"version": VERSION, "status": status, "quality": q, "build": b}
            emit(report, args.json); return 0 if status == "passed" else 1
    except (OSError, UnicodeError, PipelineError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr); return 2
    return 2

if __name__ == "__main__":
    raise SystemExit(main())
