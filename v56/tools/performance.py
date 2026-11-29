#!/usr/bin/env python3
"""Capture validation and noise-aware comparison for Roblox V56 performance runs."""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

VERSION = "56.0.0"
CONFIG_REL = ".roblox-codex/performance.json"
REPORT_DIR = ".roblox-codex/performance"
MAX_JSON_BYTES = 8 * 1024 * 1024
MIN_RUNS_PER_BUILD = 3
MIN_SAMPLES_PER_METRIC = 10
METRICS = {
    "client_frame_ms": "ms", "client_render_cpu_ms": "ms", "client_render_gpu_ms": "ms",
    "server_heartbeat_ms": "ms", "server_physics_step_ms": "ms", "memory_mb": "MB",
    "network_ping_ms": "ms", "instance_count": "count", "scene_drawcalls": "count",
    "scene_triangles": "count", "data_send_kbps": "KB/s", "data_receive_kbps": "KB/s",
}
LOWER_IS_BETTER = set(METRICS)
RECOMMENDATIONS = {
    "client_frame_ms": "Inspect client script work, render workload, and MicroProfiler frame tasks on the same device.",
    "client_render_cpu_ms": "Inspect CPU-side render work, draw-call count, UI complexity, and MicroProfiler render tasks.",
    "client_render_gpu_ms": "Inspect GPU-bound effects, shadows, materials, transparency, and scene complexity.",
    "server_heartbeat_ms": "Profile server scripts, event fan-out, loops, and per-frame work under the same player load.",
    "server_physics_step_ms": "Inspect active assemblies, constraints, collision complexity, and physics ownership.",
    "memory_mb": "Compare memory growth over a longer matched session; inspect retained Instances, assets, and connections.",
    "network_ping_ms": "Keep route and server region fixed; inspect server heartbeat and replication volume before attributing cause.",
    "instance_count": "Inspect unexpected Instance creation, cleanup paths, and long-lived references.",
    "scene_drawcalls": "Inspect material/mesh batching, transparency, UI, and repeated unique render state.",
    "scene_triangles": "Inspect mesh LOD, visible geometry, and scene density on the same camera path.",
    "data_send_kbps": "Inspect replication frequency, remote payload size, and server-to-client update volume.",
    "data_receive_kbps": "Inspect client request frequency and payload size; validate remote traffic patterns.",
}


class PerformanceError(ValueError):
    """Invalid, unsafe, or incomparable performance evidence."""


def default_config() -> dict[str, Any]:
    return {
        "schema_version": 1, "version": VERSION, "source_root": "src",
        "scenario_id": "main-gameplay-loop", "build_id": "local-dev",
        "device_class": "unspecified", "device_label": "fill-in-device-model",
        "os": "fill-in-operating-system", "network_profile": {
            "label": "uncontrolled", "latency_ms": None, "jitter_ms": None, "packet_loss_pct": None
        },
        "player_count": 1, "duration_seconds": 180, "warmup_seconds": 30,
        "sample_interval_seconds": 0.25,
    }


def validate_relative_path(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PerformanceError(f"{label} must be a non-empty relative path.")
    raw = value.strip()
    posix = PurePosixPath(raw.replace("\\", "/"))
    windows = PureWindowsPath(raw)
    if posix.is_absolute() or windows.is_absolute() or windows.drive or ".." in posix.parts:
        raise PerformanceError(f"{label} must be a safe relative path: {raw}")
    return posix.as_posix()


def resolve_project_path(project_root: Path, relative: str) -> Path:
    rel = validate_relative_path(relative, "Project path")
    root = project_root.expanduser().resolve()
    current = root
    for part in PurePosixPath(rel).parts:
        if part in ("", "."):
            continue
        current = current / part
        if current.is_symlink():
            raise PerformanceError(f"Project path cannot traverse symlinks: {relative}")
    target = (root / Path(*PurePosixPath(rel).parts)).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise PerformanceError(f"Project path escapes project root: {relative}") from exc
    return target


def validate_config(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PerformanceError("Config must be a JSON object.")
    if value.get("schema_version") != 1 or value.get("version") != VERSION:
        raise PerformanceError(f"Config schema_version must be 1 and version must be {VERSION}.")
    validate_relative_path(value.get("source_root"), "source_root")
    for key, low, high in (("player_count", 1, 100), ("duration_seconds", 30, 7200),
                           ("warmup_seconds", 0, 600)):
        number = value.get(key)
        if not isinstance(number, int) or isinstance(number, bool) or not low <= number <= high:
            raise PerformanceError(f"{key} must be an integer from {low} to {high}.")
    interval = value.get("sample_interval_seconds")
    if not isinstance(interval, (int, float)) or isinstance(interval, bool) or not 0.05 <= interval <= 5:
        raise PerformanceError("sample_interval_seconds must be between 0.05 and 5.")
    for key in ("scenario_id", "build_id", "device_class", "device_label", "os"):
        if not isinstance(value.get(key), str) or not value[key].strip() or len(value[key]) > 160:
            raise PerformanceError(f"{key} must be a non-empty string of at most 160 characters.")
    network = value.get("network_profile")
    if not isinstance(network, dict) or not isinstance(network.get("label"), str) or not network["label"].strip():
        raise PerformanceError("network_profile.label must be a non-empty string.")
    for key, maximum in (("latency_ms", 60000), ("jitter_ms", 60000), ("packet_loss_pct", 100)):
        number = network.get(key)
        if number is not None and (not isinstance(number, (int, float)) or isinstance(number, bool)
                                   or not math.isfinite(number) or number < 0 or number > maximum):
            raise PerformanceError(f"network_profile.{key} must be null or a valid non-negative number.")
    return value


def read_json(path: Path) -> Any:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_JSON_BYTES:
        raise PerformanceError(f"Expected a regular JSON file no larger than {MAX_JSON_BYTES} bytes: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PerformanceError(f"Cannot read JSON {path}: {exc}") from exc


def write_json_new(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() or path.is_symlink():
        raise PerformanceError(f"Refusing to overwrite existing file: {path}")
    payload = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent,
                                     prefix=f".{path.name}.", suffix=".tmp", delete=False) as stream:
        temp = Path(stream.name)
        stream.write(payload)
        stream.flush()
    try:
        if path.exists() or path.is_symlink():
            raise PerformanceError(f"File appeared during write; refusing to overwrite: {path}")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def validate_capture(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PerformanceError("Capture must be a JSON object.")
    required = ("schema_version", "version", "run_id", "build_id", "scenario_id", "role", "started_at_utc",
                "duration_seconds", "warmup_seconds", "environment", "metrics")
    missing = [key for key in required if key not in value]
    if missing:
        raise PerformanceError("Capture missing required fields: " + ", ".join(missing))
    if value["schema_version"] != 1 or value["version"] != VERSION:
        raise PerformanceError(f"Capture must use schema 1 and V{VERSION}.")
    if value["role"] not in ("client", "server"):
        raise PerformanceError("Capture role must be client or server.")
    for key in ("run_id", "build_id", "scenario_id"):
        if not isinstance(value[key], str) or not value[key].strip() or len(value[key]) > 160:
            raise PerformanceError(f"Capture {key} must be a non-empty string.")
    try:
        stamp = datetime.fromisoformat(str(value["started_at_utc"]).replace("Z", "+00:00"))
    except ValueError as exc:
        raise PerformanceError("started_at_utc must be an ISO-8601 timestamp.") from exc
    if stamp.tzinfo is None:
        raise PerformanceError("started_at_utc must include a timezone.")
    for key, low, high in (("duration_seconds", 30, 7200), ("warmup_seconds", 0, 600)):
        number = value[key]
        if not isinstance(number, (int, float)) or isinstance(number, bool) or not low <= number <= high:
            raise PerformanceError(f"Capture {key} must be between {low} and {high}.")
    env = value["environment"]
    if not isinstance(env, dict):
        raise PerformanceError("environment must be an object.")
    for key in ("device_class", "device_label", "os", "network_profile", "session_stable"):
        if key not in env:
            raise PerformanceError(f"environment.{key} is required.")
    for key in ("device_class", "device_label", "os"):
        if not isinstance(env[key], str) or not env[key].strip():
            raise PerformanceError(f"environment.{key} must be a non-empty string.")
    if not isinstance(env.get("input_capabilities"), list) or not all(isinstance(x, str) for x in env["input_capabilities"]):
        raise PerformanceError("environment.input_capabilities must be an array of strings.")
    players = env.get("player_count")
    if not isinstance(players, int) or isinstance(players, bool) or not 1 <= players <= 100:
        raise PerformanceError("environment.player_count must be an integer from 1 to 100.")
    if not isinstance(env["session_stable"], bool):
        raise PerformanceError("environment.session_stable must be a boolean.")
    network = env["network_profile"]
    if not isinstance(network, dict) or not isinstance(network.get("label"), str):
        raise PerformanceError("environment.network_profile.label is required.")
    for key, maximum in (("latency_ms", 60000), ("jitter_ms", 60000), ("packet_loss_pct", 100)):
        num = network.get(key)
        if num is not None and (not isinstance(num, (int, float)) or isinstance(num, bool)
                                or not math.isfinite(num) or num < 0 or num > maximum):
            raise PerformanceError(f"environment.network_profile.{key} is invalid.")
    metrics = value["metrics"]
    if not isinstance(metrics, dict) or not metrics:
        raise PerformanceError("metrics must be a non-empty object.")
    for name, record in metrics.items():
        if name not in METRICS:
            raise PerformanceError(f"Unknown metric: {name}")
        if not isinstance(record, dict) or record.get("unit") != METRICS[name]:
            raise PerformanceError(f"{name}.unit must be {METRICS[name]!r}.")
        samples = record.get("samples")
        if not isinstance(samples, list) or len(samples) < MIN_SAMPLES_PER_METRIC:
            raise PerformanceError(f"{name} requires at least {MIN_SAMPLES_PER_METRIC} samples.")
        for sample in samples:
            if not isinstance(sample, (int, float)) or isinstance(sample, bool) or not math.isfinite(sample) or sample < 0:
                raise PerformanceError(f"{name} samples must be finite non-negative numbers.")
    return value


def _match_key(run: dict[str, Any]) -> tuple[Any, ...]:
    env = run["environment"]
    net = env["network_profile"]
    return (run["scenario_id"], run["role"], env["device_class"], env["device_label"], env["os"],
            tuple(sorted(env["input_capabilities"])), net.get("label"), net.get("latency_ms"),
            net.get("jitter_ms"), net.get("packet_loss_pct"), env["player_count"],
            run["duration_seconds"], run["warmup_seconds"])


def _mad(values: list[float], center: float) -> float:
    return statistics.median([abs(x - center) for x in values]) if values else 0.0


def compare_runs(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> dict[str, Any]:
    for run in before + after:
        validate_capture(run)
    if len(before) < MIN_RUNS_PER_BUILD or len(after) < MIN_RUNS_PER_BUILD:
        return {"version": VERSION, "status": "incomplete", "reason": f"At least {MIN_RUNS_PER_BUILD} runs per build are required.", "before_runs": len(before), "after_runs": len(after), "metrics": {}}
    if len({run["build_id"] for run in before}) != 1 or len({run["build_id"] for run in after}) != 1:
        return {"version": VERSION, "status": "incomplete", "reason": "Each comparison side must contain captures from exactly one build.", "before_runs": len(before), "after_runs": len(after), "metrics": {}}
    if before[0]["build_id"] == after[0]["build_id"]:
        return {"version": VERSION, "status": "incomplete", "reason": "Before and after captures must identify different builds.", "before_runs": len(before), "after_runs": len(after), "metrics": {}}
    if len({run["role"] for run in before + after}) != 1:
        return {"version": VERSION, "status": "incomplete", "reason": "Compare client captures with client captures or server captures with server captures, not mixed roles.", "before_runs": len(before), "after_runs": len(after), "metrics": {}}
    keys_before = {_match_key(run) for run in before}
    keys_after = {_match_key(run) for run in after}
    if any(not run["environment"]["session_stable"] for run in before + after):
        return {"version": VERSION, "status": "incomplete", "reason": "Player load changed during at least one capture.", "before_runs": len(before), "after_runs": len(after), "metrics": {}}
    if len(keys_before) != 1 or len(keys_after) != 1 or keys_before != keys_after:
        return {"version": VERSION, "status": "incomplete", "reason": "Benchmark sessions are not matched on scenario, device, OS, inputs, network profile, player load, duration, and warmup.", "before_runs": len(before), "after_runs": len(after), "metrics": {}}
    metric_sets = [set(run["metrics"]) for run in before + after]
    if any(metric_set != metric_sets[0] for metric_set in metric_sets[1:]):
        return {"version": VERSION, "status": "incomplete", "reason": "Metric coverage differs between runs; missing measurements are not silently ignored.", "before_runs": len(before), "after_runs": len(after), "metrics": {}}
    results: dict[str, Any] = {}
    for name in sorted(metric_sets[0]):
        b_values = [float(statistics.median(run["metrics"][name]["samples"])) for run in before]
        a_values = [float(statistics.median(run["metrics"][name]["samples"])) for run in after]
        b_med, a_med = statistics.median(b_values), statistics.median(a_values)
        b_mad, a_mad = _mad(b_values, b_med), _mad(a_values, a_med)
        noise = max(1.4826 * b_mad, 1.4826 * a_mad, abs(b_med) * 0.01, 0.01)
        delta = a_med - b_med
        if abs(delta) <= noise:
            status = "within_noise"
        else:
            status = "regression" if delta > 0 else "improvement"
        results[name] = {
            "unit": METRICS[name], "before_median": round(b_med, 6), "after_median": round(a_med, 6),
            "delta": round(delta, 6), "delta_pct": round((delta / b_med) * 100, 3) if b_med else None,
            "before_mad": round(b_mad, 6), "after_mad": round(a_mad, 6),
            "noise_threshold": round(noise, 6), "status": status,
            "recommendation": RECOMMENDATIONS[name] if status == "regression" else None,
        }
    overall = "regression" if any(x["status"] == "regression" for x in results.values()) else (
        "improved" if any(x["status"] == "improvement" for x in results.values()) else "within_noise")
    return {"version": VERSION, "status": overall, "before_runs": len(before), "after_runs": len(after),
            "match": {"scenario_id": before[0]["scenario_id"], "role": before[0]["role"], "device": before[0]["environment"]["device_label"],
                      "device_class": before[0]["environment"]["device_class"],
                      "player_count": before[0]["environment"]["player_count"]},
            "metrics": results,
            "limitations": ["Matched captures are observations, not causal proof.",
                            "Network jitter and packet loss are externally supplied profile metadata, not measured by this collector.",
                            "Use Roblox MicroProfiler and target devices to investigate regressions."]}


def load_capture_dir(directory: Path) -> list[dict[str, Any]]:
    if not directory.is_dir() or directory.is_symlink():
        raise PerformanceError(f"Capture directory must be a real directory: {directory}")
    paths = sorted(directory.glob("*.json"))
    if not paths:
        raise PerformanceError(f"No JSON captures found in {directory}")
    return [validate_capture(read_json(path)) for path in paths]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Create a non-overwriting project config")
    sub.add_parser("scaffold", help="Copy read-only client/server collector examples")
    sub.add_parser("validate", help="Validate project config and collector scaffold")
    doctor = sub.add_parser("doctor", help="Check configuration and output directory")
    doctor.add_argument("--json", action="store_true")
    capture = sub.add_parser("capture", help="Validate one JSON capture")
    capture.add_argument("--input", required=True, type=Path)
    capture.add_argument("--output", type=Path)
    compare = sub.add_parser("compare", help="Compare matched repeated baseline and candidate captures")
    compare.add_argument("--before-dir", required=True, type=Path)
    compare.add_argument("--after-dir", required=True, type=Path)
    compare.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.project_root.expanduser().resolve()
    try:
        cfg_path = resolve_project_path(root, CONFIG_REL)
        if args.command == "init":
            write_json_new(cfg_path, default_config())
            print(f"Created {cfg_path}")
        elif args.command == "scaffold":
            cfg = validate_config(read_json(cfg_path))
            targets = []
            for rel in ("src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformanceClient.client.lua",
                        "src/ServerScriptService/RobloxCodexPerformanceServer.server.lua"):
                target_rel = rel.replace("src/", cfg["source_root"].rstrip("/") + "/", 1)
                target = resolve_project_path(root, target_rel)
                source = Path(__file__).resolve().parents[1] / "examples/project" / rel
                if not source.is_file() or source.is_symlink():
                    raise PerformanceError(f"Required collector template missing: {source}")
                if target.exists() or target.is_symlink():
                    raise PerformanceError(f"Refusing to overwrite existing project file: {target}")
                targets.append((target, source))
            written = []
            try:
                for target, source in targets:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if target.parent.is_symlink():
                        raise PerformanceError(f"Refusing to write through a symlink: {target.parent}")
                    payload = source.read_bytes()
                    with tempfile.NamedTemporaryFile("wb", dir=target.parent, prefix=f".{target.name}.", suffix=".tmp", delete=False) as stream:
                        temp_path = Path(stream.name)
                        stream.write(payload)
                        stream.flush()
                    try:
                        if target.exists() or target.is_symlink():
                            raise PerformanceError(f"File appeared during scaffold; refusing to overwrite: {target}")
                        temp_path.replace(target)
                        written.append(target)
                    finally:
                        temp_path.unlink(missing_ok=True)
            except Exception:
                for target in written:
                    target.unlink(missing_ok=True)
                raise
            print("Scaffolded:\n" + "\n".join(str(x) for x in written))
        elif args.command in ("validate", "doctor"):
            cfg = validate_config(read_json(cfg_path))
            paths = [resolve_project_path(root, cfg["source_root"] + "/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformanceClient.client.lua"),
                     resolve_project_path(root, cfg["source_root"] + "/ServerScriptService/RobloxCodexPerformanceServer.server.lua")]
            result = {"status": "passed" if all(p.is_file() and not p.is_symlink() for p in paths) else "blocked",
                      "config": str(cfg_path), "collector_files": [str(p) for p in paths]}
            if args.command == "doctor" and args.json:
                print(json.dumps(result, indent=2))
            else:
                print(json.dumps(result, indent=2))
            return 0 if result["status"] == "passed" else 2
        elif args.command == "capture":
            value = validate_capture(read_json(args.input))
            result = {"status": "passed", "run_id": value["run_id"], "build_id": value["build_id"],
                      "metrics": sorted(value["metrics"]), "samples": {k: len(v["samples"]) for k, v in value["metrics"].items()}}
            if args.output:
                write_json_new(args.output, result)
            print(json.dumps(result, indent=2))
        elif args.command == "compare":
            result = compare_runs(load_capture_dir(args.before_dir), load_capture_dir(args.after_dir))
            if args.output:
                write_json_new(args.output, result)
            print(json.dumps(result, indent=2))
            return 0 if result["status"] in ("improved", "regression", "within_noise") else 3
        return 0
    except (OSError, UnicodeError, PerformanceError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
