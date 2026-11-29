#!/usr/bin/env python3
"""Configure, collect, analyze, and compare Roblox performance benchmarks for V56."""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

VERSION = "56.0.0"
CONFIG_REL = ".roblox-codex/performance.json"
MAX_CONFIG_BYTES = 256 * 1024
MAX_CAPTURE_BYTES = 128 * 1024 * 1024
MAX_OUTPUT_BYTES = 128 * 1024 * 1024
MARKER = "[ROBLOX_CODEX_PERF]"
TEMPLATES = {
    "src/ReplicatedStorage/RobloxCodexPerformanceConfig.lua": "RobloxCodexPerformanceConfig.lua",
    "src/ServerScriptService/RobloxCodexPerformance.server.lua": "RobloxCodexPerformance.server.lua",
    "src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformance.client.lua": "RobloxCodexPerformance.client.lua",
}


class PerformanceError(ValueError):
    """Raised for invalid configuration, unsafe paths, or contradictory evidence."""


def default_config() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "version": VERSION,
        "source_root": "src",
        "project": {
            "name": "My Roblox Game",
            "revision": "working-tree",
            "build_fingerprint": "set-before-benchmark",
        },
        "benchmark": {
            "run_id": "replace-before-each-run",
            "scenario": "representative-gameplay",
            "repetition": 1,
            "duration_seconds": 300,
            "sample_interval_seconds": 5,
            "warmup_seconds": 15,
            "expected_clients": 2,
            "allow_non_studio": False,
            "allowed_test_place_id": 0,
        },
        "device_profile": {
            "id": "desktop-reference",
            "target": "desktop",
            "capture_mode": "desktop-reference",
        },
        "network_profile": {
            "id": "baseline",
            "latency_ms": 0,
            "jitter_ms": 0,
            "packet_loss_percent": 0,
            "inbound": {"latency_ms": 0, "jitter_ms": 0, "packet_loss_percent": 0},
            "outbound": {"latency_ms": 0, "jitter_ms": 0, "packet_loss_percent": 0},
            "simulator_applied": False,
        },
        "analysis": {
            "minimum_samples": 5,
            "minimum_repetitions": 3,
            "noise_floor_percent": 3.0,
            "frame_time_regression_percent": 5.0,
            "memory_regression_percent": 5.0,
            "network_regression_percent": 10.0,
        },
    }


def validate_relative_path(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PerformanceError(f"{label} must be a non-empty relative path.")
    raw = value.strip()
    normalized = raw.replace("\\\\", "/")
    windows = PureWindowsPath(raw)
    posix = PurePosixPath(normalized)
    if windows.is_absolute() or windows.drive or posix.is_absolute() or ".." in posix.parts:
        raise PerformanceError(f"{label} must not be absolute or contain parent traversal: {raw}")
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
            raise PerformanceError(f"Project path cannot traverse symlinks: {relative}")
    resolved = (root / Path(*PurePosixPath(normalized).parts)).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise PerformanceError(f"Project path escapes selected root: {relative}") from exc
    return resolved


def _int(value: object, label: str, minimum: int, maximum: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= maximum:
        raise PerformanceError(f"{label} must be an integer from {minimum} to {maximum}.")
    return value


def _number(value: object, label: str, minimum: float = 0.0, maximum: float = 1e9) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PerformanceError(f"{label} must be a number.")
    number = float(value)
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise PerformanceError(f"{label} must be finite and between {minimum} and {maximum}.")
    return number


def validate_config(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PerformanceError("Config must be a JSON object.")
    if value.get("schema_version") != 1 or value.get("version") != VERSION:
        raise PerformanceError(f"Config must use schema_version 1 and version {VERSION}.")
    validate_relative_path(value.get("source_root"), "source_root")
    project = value.get("project")
    benchmark = value.get("benchmark")
    device = value.get("device_profile")
    network = value.get("network_profile")
    analysis = value.get("analysis")
    for obj, name in ((project, "project"), (benchmark, "benchmark"), (device, "device_profile"), (network, "network_profile"), (analysis, "analysis")):
        if not isinstance(obj, dict):
            raise PerformanceError(f"{name} must be an object.")
    for key in ("name", "revision", "build_fingerprint"):
        if not isinstance(project.get(key), str) or not project[key].strip():
            raise PerformanceError(f"project.{key} must be a non-empty string.")
    for key in ("run_id", "scenario"):
        if not isinstance(benchmark.get(key), str) or not benchmark[key].strip():
            raise PerformanceError(f"benchmark.{key} must be a non-empty string.")
    _int(benchmark.get("repetition"), "benchmark.repetition", 1, 1000)
    duration = _int(benchmark.get("duration_seconds"), "benchmark.duration_seconds", 30, 21600)
    interval = _int(benchmark.get("sample_interval_seconds"), "benchmark.sample_interval_seconds", 5, 120)
    _int(benchmark.get("warmup_seconds"), "benchmark.warmup_seconds", 0, 600)
    if math.ceil(duration / interval) > 720:
        raise PerformanceError("duration_seconds / sample_interval_seconds must produce no more than 720 samples.")
    allow_non_studio = benchmark.get("allow_non_studio")
    if not isinstance(allow_non_studio, bool):
        raise PerformanceError("benchmark.allow_non_studio must be a boolean.")
    place_id = _int(benchmark.get("allowed_test_place_id"), "benchmark.allowed_test_place_id", 0, 2**53 - 1)
    clients = _int(benchmark.get("expected_clients"), "benchmark.expected_clients", 1, 200)
    if not allow_non_studio and clients > 8:
        raise PerformanceError("Studio benchmarks support at most eight expected clients; larger cohorts require an explicitly isolated test place.")
    if allow_non_studio and place_id <= 0:
        raise PerformanceError("Non-Studio capture requires a non-zero allowed_test_place_id.")
    for obj, keys, label in (
        (device, ("id", "target", "capture_mode"), "device_profile"),
        (network, ("id",), "network_profile"),
    ):
        for key in keys:
            if not isinstance(obj.get(key), str) or not obj[key].strip():
                raise PerformanceError(f"{label}.{key} must be a non-empty string.")
    if device.get("target") not in ("desktop", "mobile", "tablet", "console", "unknown"):
        raise PerformanceError("device_profile.target must be desktop, mobile, tablet, console, or unknown.")
    if device.get("capture_mode") not in ("real-hardware", "studio-device-emulator", "desktop-reference"):
        raise PerformanceError("device_profile.capture_mode is unsupported.")
    _number(network.get("latency_ms"), "network_profile.latency_ms", 0, 5000)
    _number(network.get("jitter_ms"), "network_profile.jitter_ms", 0, 5000)
    _number(network.get("packet_loss_percent"), "network_profile.packet_loss_percent", 0, 100)
    for direction in ("inbound", "outbound"):
        values = network.get(direction, {"latency_ms": network["latency_ms"], "jitter_ms": network["jitter_ms"], "packet_loss_percent": network["packet_loss_percent"]})
        if not isinstance(values, dict):
            raise PerformanceError(f"network_profile.{direction} must be an object.")
        for metric, maximum in (("latency_ms", 5000), ("jitter_ms", 5000), ("packet_loss_percent", 100)):
            _number(values.get(metric), f"network_profile.{direction}.{metric}", 0, maximum)
    if not isinstance(network.get("simulator_applied"), bool):
        raise PerformanceError("network_profile.simulator_applied must be a boolean.")
    directional_values = [network.get(direction, {}) for direction in ("inbound", "outbound")]
    if (any(network[key] > 0 for key in ("latency_ms", "jitter_ms", "packet_loss_percent"))
            or any(item.get(metric, 0) > 0 for item in directional_values for metric in ("latency_ms", "jitter_ms", "packet_loss_percent"))) and not network["simulator_applied"]:
        # A profile may be prepared before a Studio operator applies it. This is a valid config,
        # but captured runs remain explicitly incomplete until the operator attests it was applied.
        pass
    for key in ("minimum_samples", "minimum_repetitions"):
        _int(analysis.get(key), f"analysis.{key}", 1, 100)
    if math.floor(duration / interval) < analysis["minimum_samples"]:
        raise PerformanceError("Benchmark duration and sample interval cannot produce the configured minimum_samples.")
    for key in ("noise_floor_percent", "frame_time_regression_percent", "memory_regression_percent", "network_regression_percent"):
        _number(analysis.get(key), f"analysis.{key}", 0, 1000)
    return value


def config_path(project_root: Path) -> Path:
    return resolve_project_path(project_root, CONFIG_REL)


def _atomic_write(path: Path, data: str | bytes, overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink() or (path.exists() and not overwrite) or path.is_symlink():
        raise PerformanceError(f"Refusing to overwrite or write through a symlink: {path}")
    mode = "wb" if isinstance(data, bytes) else "w"
    kwargs = {} if mode == "wb" else {"encoding": "utf-8", "newline": "\n"}
    with tempfile.NamedTemporaryFile(mode, dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False, **kwargs) as stream:
        temporary = Path(stream.name)
        stream.write(data)
        stream.flush()
    try:
        if path.exists() and not overwrite:
            raise PerformanceError(f"File appeared during write; refusing to overwrite: {path}")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json_new(path: Path, value: dict[str, Any]) -> None:
    _atomic_write(path, json.dumps(value, indent=2, sort_keys=True) + "\n")


def load_config(project_root: Path) -> tuple[dict[str, Any], Path, bool]:
    path = config_path(project_root)
    if not path.exists():
        return validate_config(default_config()), path, False
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_CONFIG_BYTES:
        raise PerformanceError(f"Config is missing, unsafe, or exceeds {MAX_CONFIG_BYTES} bytes: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PerformanceError(f"Could not read config: {exc}") from exc
    return validate_config(value), path, True


def template_root() -> Path:
    return Path(__file__).resolve().parents[1] / "examples"


def _lua_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def render_lua_config(config: dict[str, Any]) -> str:
    """Render the Studio ModuleScript from the validated project-local JSON source of truth."""
    validate_config(config)
    project = config["project"]
    benchmark = config["benchmark"]
    device = config["device_profile"]
    network = config["network_profile"]
    inbound = network.get("inbound", {"latency_ms": network["latency_ms"], "jitter_ms": network["jitter_ms"], "packet_loss_percent": network["packet_loss_percent"]})
    outbound = network.get("outbound", {"latency_ms": network["latency_ms"], "jitter_ms": network["jitter_ms"], "packet_loss_percent": network["packet_loss_percent"]})
    values = [
        ("version", VERSION),
        ("run_id", benchmark["run_id"]),
        ("project_name", project["name"]),
        ("project_revision", project["revision"]),
        ("build_fingerprint", project["build_fingerprint"]),
        ("scenario", benchmark["scenario"]),
        ("repetition", benchmark["repetition"]),
        ("device_profile_id", device["id"]),
        ("device_target", device["target"]),
        ("capture_mode", device["capture_mode"]),
        ("network_profile_id", network["id"]),
        ("network_latency_ms", network["latency_ms"]),
        ("network_jitter_ms", network["jitter_ms"]),
        ("network_packet_loss_percent", network["packet_loss_percent"]),
        ("network_inbound_latency_ms", inbound["latency_ms"]),
        ("network_inbound_jitter_ms", inbound["jitter_ms"]),
        ("network_inbound_packet_loss_percent", inbound["packet_loss_percent"]),
        ("network_outbound_latency_ms", outbound["latency_ms"]),
        ("network_outbound_jitter_ms", outbound["jitter_ms"]),
        ("network_outbound_packet_loss_percent", outbound["packet_loss_percent"]),
        ("network_simulator_applied", network["simulator_applied"]),
        ("duration_seconds", benchmark["duration_seconds"]),
        ("sample_interval_seconds", benchmark["sample_interval_seconds"]),
        ("warmup_seconds", benchmark["warmup_seconds"]),
        ("expected_clients", benchmark["expected_clients"]),
        ("minimum_samples", config["analysis"]["minimum_samples"]),
        ("allow_non_studio", benchmark["allow_non_studio"]),
        ("allowed_test_place_id", benchmark["allowed_test_place_id"]),
    ]
    lines = ["-- Generated from .roblox-codex/performance.json by V56. Do not edit by hand.", "return {"]
    for key, value in values:
        literal = _lua_string(value) if isinstance(value, str) else ("true" if value is True else "false" if value is False else str(value))
        lines.append(f"    {key} = {literal},")
    lines.append("}")
    return "\n".join(lines)


def scaffold(project_root: Path, config: dict[str, Any], dry_run: bool = False) -> list[Path]:
    root = project_root.expanduser().resolve()
    source_root = validate_relative_path(config["source_root"], "source_root")
    outputs: list[tuple[Path, Path]] = []
    for destination, template_name in TEMPLATES.items():
        relative = destination.replace("src/", source_root.rstrip("/") + "/", 1)
        target = resolve_project_path(root, relative)
        template = (template_root() / template_name).resolve()
        try:
            template.relative_to(template_root().resolve())
        except ValueError as exc:
            raise PerformanceError("Template path escaped the toolkit examples directory.") from exc
        if target.exists() or target.is_symlink() or not template.is_file() or template.is_symlink():
            raise PerformanceError(f"Unsafe, missing, or existing scaffold path: {target}")
        outputs.append((target, template))
    if dry_run:
        return [target for target, _ in outputs]
    written: list[Path] = []
    try:
        for target, template in outputs:
            if template.name == "RobloxCodexPerformanceConfig.lua":
                _atomic_write(target, render_lua_config(config))
            else:
                _atomic_write(target, template.read_bytes())
            written.append(target)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return [target for target, _ in outputs]


def _finite_metric(value: object, label: str, allow_none: bool = False) -> float | None:
    if value is None and allow_none:
        return None
    return _number(value, label, 0, 1e9)


def validate_capture(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PerformanceError("Capture must be a JSON object.")
    if value.get("schema_version") != 1 or value.get("toolkit_version") != VERSION:
        raise PerformanceError(f"Capture must use schema_version 1 and toolkit_version {VERSION}.")
    run = value.get("run")
    if not isinstance(run, dict):
        raise PerformanceError("Capture run metadata is missing.")
    required_text = ("run_id", "project_name", "project_revision", "build_fingerprint", "scenario", "device_profile_id", "device_target", "capture_mode", "network_profile_id", "engine_version", "started_at")
    for key in required_text:
        if not isinstance(run.get(key), str) or not run[key].strip():
            raise PerformanceError(f"Capture run.{key} must be a non-empty string.")
    _int(run.get("repetition"), "run.repetition", 1, 1000)
    _int(run.get("expected_clients"), "run.expected_clients", 1, 200)
    _int(run.get("duration_seconds"), "run.duration_seconds", 30, 21600)
    _int(run.get("sample_interval_seconds"), "run.sample_interval_seconds", 5, 120)
    if run.get("device_target") not in ("desktop", "mobile", "tablet", "console", "unknown"):
        raise PerformanceError("Capture run.device_target is unsupported.")
    if run.get("capture_mode") not in ("real-hardware", "studio-device-emulator", "desktop-reference"):
        raise PerformanceError("Capture run.capture_mode is unsupported.")
    if not isinstance(run.get("allow_non_studio"), bool):
        raise PerformanceError("Capture run.allow_non_studio must be boolean.")
    place_id = _int(run.get("place_id"), "run.place_id", 0, 2**53 - 1)
    allowed_place_id = _int(run.get("allowed_test_place_id"), "run.allowed_test_place_id", 0, 2**53 - 1)
    if run["allow_non_studio"] and (place_id <= 0 or allowed_place_id <= 0 or place_id != allowed_place_id):
        raise PerformanceError("Non-Studio capture must match the exact explicitly allowed test place ID.")
    if not run["allow_non_studio"] and run["expected_clients"] > 8:
        raise PerformanceError("Studio capture cannot expect more than eight clients.")
    for key in ("network_latency_ms", "network_jitter_ms", "network_packet_loss_percent",
                "network_inbound_latency_ms", "network_inbound_jitter_ms", "network_inbound_packet_loss_percent",
                "network_outbound_latency_ms", "network_outbound_jitter_ms", "network_outbound_packet_loss_percent"):
        _finite_metric(run.get(key), f"run.{key}")
    if not isinstance(run.get("network_simulator_applied"), bool):
        raise PerformanceError("run.network_simulator_applied must be a boolean attestation.")
    samples = value.get("samples")
    if not isinstance(samples, list) or not samples:
        raise PerformanceError("Capture must contain at least one sample.")
    last_sequence = 0
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict) or sample.get("record_type") != "sample":
            raise PerformanceError(f"samples[{index}] is not a sample record.")
        if sample.get("run_id") != run["run_id"]:
            raise PerformanceError(f"samples[{index}].run_id does not match run metadata.")
        sequence = _int(sample.get("sequence"), f"samples[{index}].sequence", 1, 720)
        if sequence <= last_sequence:
            raise PerformanceError("Sample sequence values must be strictly increasing.")
        last_sequence = sequence
        elapsed = _finite_metric(sample.get("elapsed_seconds"), f"samples[{index}].elapsed_seconds")
        if elapsed is not None and elapsed > run["duration_seconds"] + run.get("sample_interval_seconds", 120):
            raise PerformanceError(f"samples[{index}].elapsed_seconds exceeds the benchmark duration.")
        server = sample.get("server")
        if not isinstance(server, dict):
            raise PerformanceError(f"samples[{index}].server must be an object.")
        _finite_metric(server.get("memory_mb"), f"samples[{index}].server.memory_mb", allow_none=True)
        _finite_metric(server.get("heartbeat_work_ms"), f"samples[{index}].server.heartbeat_work_ms", allow_none=True)
        _int(server.get("player_count"), f"samples[{index}].server.player_count", 0, 200)
        frame = server.get("frame_time")
        if not isinstance(frame, dict):
            raise PerformanceError(f"samples[{index}].server.frame_time must be an object.")
        for key in ("p50_ms", "p95_ms", "p99_ms", "max_ms", "over_16_7ms_pct", "over_33_3ms_pct"):
            _finite_metric(frame.get(key), f"samples[{index}].server.frame_time.{key}")
        clients = sample.get("clients")
        if not isinstance(clients, list):
            raise PerformanceError(f"samples[{index}].clients must be an array.")
        seen_slots: set[str] = set()
        for ci, client in enumerate(clients):lowed_test_place_id"]),
    ]
    lines = ["-- Generated from .roblox-codex/performance.json by V56. Do not edit by hand.", "return {"]
    for key, value in values:
        literal = _lua_string(value) if isinstance(value, str) else ("true" if value is True else "false" if value is False else str(value))
        lines.append(f"    {key} = {literal},")
    lines.append("}")
    return "\n".join(lines)


def scaffold(project_root: Path, config: dict[str, Any], dry_run: bool = False) -> list[Path]:
    root = project_root.expanduser().resolve()
    source_root = validate_relative_path(config["source_root"], "source_root")
    outputs: list[tuple[Path, Path]] = []
    for destination, template_name in TEMPLATES.items():
        relative = destination.replace("src/", source_root.rstrip("/") + "/", 1)
        target = resolve_project_path(root, relative)
        template = (template_root() / template_name).resolve()
        try:
            template.relative_to(template_root().resolve())
        except ValueError as exc:
            raise PerformanceError("Template path escaped the toolkit examples directory.") from exc
        if target.exists() or target.is_symlink() or not template.is_file() or template.is_symlink():
            raise PerformanceError(f"Unsafe, missing, or existing scaffold path: {target}")
        outputs.append((target, template))
    if dry_run:
        return [target for target, _ in outputs]
    written: list[Path] = []
    try:
        for target, template in outputs:
            if template.name == "RobloxCodexPerformanceConfig.lua":
                _atomic_write(target, render_lua_config(config))
            else:
                _atomic_write(target, template.read_bytes())
            written.append(target)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return [target for target, _ in outputs]


def _finite_metric(value: object, label: str, allow_none: bool = False) -> float | None:
    if value is None and allow_none:
        return None
    return _number(value, label, 0, 1e9)


def validate_capture(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PerformanceError("Capture must be a JSON object.")
    if value.get("schema_version") != 1 or value.get("toolkit_version") != VERSION:
        raise PerformanceError(f"Capture must use schema_version 1 and toolkit_version {VERSION}.")
    run = value.get("run")
    if not isinstance(run, dict):
        raise PerformanceError("Capture run metadata is missing.")
    required_text = ("run_id", "project_name", "project_revision", "build_fingerprint", "scenario", "device_profile_id", "device_target", "capture_mode", "network_profile_id", "engine_version", "started_at")
    for key in required_text:
        if not isinstance(run.get(key), str) or not run[key].strip():
            raise PerformanceError(f"Capture run.{key} must be a non-empty string.")
    _int(run.get("repetition"), "run.repetition", 1, 1000)
    _int(run.get("expected_clients"), "run.expected_clients", 1, 200)
    _int(run.get("duration_seconds"), "run.duration_seconds", 30, 21600)
    _int(run.get("sample_interval_seconds"), "run.sample_interval_seconds", 5, 120)
    if run.get("device_target") not in ("desktop", "mobile", "tablet", "console", "unknown"):
        raise PerformanceError("Capture run.device_target is unsupported.")
    if run.get("capture_mode") not in ("real-hardware", "studio-device-emulator", "desktop-reference"):
        raise PerformanceError("Capture run.capture_mode is unsupported.")
    if not isinstance(run.get("allow_non_studio"), bool):
        raise PerformanceError("Capture run.allow_non_studio must be boolean.")
    place_id = _int(run.get("place_id"), "run.place_id", 0, 2**53 - 1)
    allowed_place_id = _int(run.get("allowed_test_place_id"), "run.allowed_test_place_id", 0, 2**53 - 1)
    if run["allow_non_studio"] and (place_id <= 0 or allowed_place_id <= 0 or place_id != allowed_place_id):
        raise PerformanceError("Non-Studio capture must match the exact explicitly allowed test place ID.")
    if not run["allow_non_studio"] and run["expected_clients"] > 8:
        raise PerformanceError("Studio capture cannot expect more than eight clients.")
    for key in ("network_latency_ms", "network_jitter_ms", "network_packet_loss_percent",
                "network_inbound_latency_ms", "network_inbound_jitter_ms", "network_inbound_packet_loss_percent",
                "network_outbound_latency_ms", "network_outbound_jitter_ms", "network_outbound_packet_loss_percent"):
        _finite_metric(run.get(key), f"run.{key}")
    if not isinstance(run.get("network_simulator_applied"), bool):
        raise PerformanceError("run.network_simulator_applied must be a boolean attestation.")
    samples = value.get("samples")
    if not isinstance(samples, list) or not samples:
        raise PerformanceError("Capture must contain at least one sample.")
    last_sequence = 0
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict) or sample.get("record_type") != "sample":
            raise PerformanceError(f"samples[{index}] is not a sample record.")
        if sample.get("run_id") != run["run_id"]:
            raise PerformanceError(f"samples[{index}].run_id does not match run metadata.")
        sequence = _int(sample.get("sequence"), f"samples[{index}].sequence", 1, 720)
        if sequence <= last_sequence:
            raise PerformanceError("Sample sequence values must be strictly increasing.")
        last_sequence = sequence
        elapsed = _finite_metric(sample.get("elapsed_seconds"), f"samples[{index}].elapsed_seconds")
        if elapsed is not None and elapsed > run["duration_seconds"] + run.get("sample_interval_seconds", 120):
            raise PerformanceError(f"samples[{index}].elapsed_seconds exceeds the benchmark duration.")
        server = sample.get("server")
        if not isinstance(server, dict):
            raise PerformanceError(f"samples[{index}].server must be an object.")
        _finite_metric(server.get("memory_mb"), f"samples[{index}].server.memory_mb", allow_none=True)
        _finite_metric(server.get("heartbeat_work_ms"), f"samples[{index}].server.heartbeat_work_ms", allow_none=True)
        _int(server.get("player_count"), f"samples[{index}].server.player_count", 0, 200)
        frame = server.get("frame_time")
        if not isinstance(frame, dict):
            raise PerformanceError(f"samples[{index}].server.frame_time must be an object.")
        for key in ("p50_ms", "p95_ms", "p99_ms", "max_ms", "over_16_7ms_pct", "over_33_3ms_pct"):
            _finite_metric(frame.get(key), f"samples[{index}].server.frame_time.{key}")
        clients = sample.get("clients")
        if not isinstance(clients, list):
            raise PerformanceError(f"samples[{index}].clients must be an array.")
        seen_slots: set[str] = set()
        for ci, client in enumerate(clients):
lowed_test_place_id"]),
    ]
    lines = ["-- Generated from .roblox-codex/performance.json by V56. Do not edit by hand.", "return {"]
    for key, value in values:
        literal = _lua_string(value) if isinstance(value, str) else ("true" if value is True else "false" if value is False else str(value))
        lines.append(f"    {key} = {literal},")
    lines.append("}")
    return "\n".join(lines)


def scaffold(project_root: Path, config: dict[str, Any], dry_run: bool = False) -> list[Path]:
    root = project_root.expanduser().resolve()
    source_root = validate_relative_path(config["source_root"], "source_root")
    outputs: list[tuple[Path, Path]] = []
    for destination, template_name in TEMPLATES.items():
        relative = destination.replace("src/", source_root.rstrip("/") + "/", 1)
        target = resolve_project_path(root, relative)
        template = (template_root() / template_name).resolve()
        try:
            template.relative_to(template_root().resolve())
        except ValueError as exc:
            raise PerformanceError("Template path escaped the toolkit examples directory.") from exc
        if target.exists() or target.is_symlink() or not template.is_file() or template.is_symlink():
            raise PerformanceError(f"Unsafe, missing, or existing scaffold path: {target}")
        outputs.append((target, template))
    if dry_run:
        return [target for target, _ in outputs]
    written: list[Path] = []
    try:
        for target, template in outputs:
            if template.name == "RobloxCodexPerformanceConfig.lua":
                _atomic_write(target, render_lua_config(config))
            else:
                _atomic_write(target, template.read_bytes())
            written.append(target)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return [target for target, _ in outputs]


def _finite_metric(value: object, label: str, allow_none: bool = False) -> float | None:
    if value is None and allow_none:
        return None
    return _number(value, label, 0, 1e9)


def validate_capture(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PerformanceError("Capture must be a JSON object.")
    if value.get("schema_version") != 1 or value.get("toolkit_version") != VERSION:
        raise PerformanceError(f"Capture must use schema_version 1 and toolkit_version {VERSION}.")
    run = value.get("run")
    if not isinstance(run, dict):
        raise PerformanceError("Capture run metadata is missing.")
    required_text = ("run_id", "project_name", "project_revision", "build_fingerprint", "scenario", "device_profile_id", "device_target", "capture_mode", "network_profile_id", "engine_version", "started_at")
    for key in required_text:
        if not isinstance(run.get(key), str) or not run[key].strip():
            raise PerformanceError(f"Capture run.{key} must be a non-empty string.")
    _int(run.get("repetition"), "run.repetition", 1, 1000)
    _int(run.get("expected_clients"), "run.expected_clients", 1, 200)
    _int(run.get("duration_seconds"), "run.duration_seconds", 30, 21600)
    _int(run.get("sample_interval_seconds"), "run.sample_interval_seconds", 5, 120)
    if run.get("device_target") not in ("desktop", "mobile", "tablet", "console", "unknown"):
        raise PerformanceError("Capture run.device_target is unsupported.")
    if run.get("capture_mode") not in ("real-hardware", "studio-device-emulator", "desktop-reference"):
        raise PerformanceError("Capture run.capture_mode is unsupported.")
    if not isinstance(run.get("allow_non_studio"), bool):
        raise PerformanceError("Capture run.allow_non_studio must be boolean.")
    place_id = _int(run.get("place_id"), "run.place_id", 0, 2**53 - 1)
    allowed_place_id = _int(run.get("allowed_test_place_id"), "run.allowed_test_place_id", 0, 2**53 - 1)
    if run["allow_non_studio"] and (place_id <= 0 or allowed_place_id <= 0 or place_id != allowed_place_id):
        raise PerformanceError("Non-Studio capture must match the exact explicitly allowed test place ID.")
    if not run["allow_non_studio"] and run["expected_clients"] > 8:
        raise PerformanceError("Studio capture cannot expect more than eight clients.")
    for key in ("network_latency_ms", "network_jitter_ms", "network_packet_loss_percent",
                "network_inbound_latency_ms", "network_inbound_jitter_ms", "network_inbound_packet_loss_percent",
                "network_outbound_latency_ms", "network_outbound_jitter_ms", "network_outbound_packet_loss_percent"):
        _finite_metric(run.get(key), f"run.{key}")
    if not isinstance(run.get("network_simulator_applied"), bool):
        raise PerformanceError("run.network_simulator_applied must be a boolean attestation.")
    samples = value.get("samples")
    if not isinstance(samples, list) or not samples:
        raise PerformanceError("Capture must contain at least one sample.")
    last_sequence = 0
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict) or sample.get("record_type") != "sample":
            raise PerformanceError(f"samples[{index}] is not a sample record.")
        if sample.get("run_id") != run["run_id"]:
            raise PerformanceError(f"samples[{index}].run_id does not match run metadata.")
        sequence = _int(sample.get("sequence"), f"samples[{index}].sequence", 1, 720)
        if sequence <= last_sequence:
            raise PerformanceError("Sample sequence values must be strictly increasing.")
        last_sequence = sequence
        elapsed = _finite_metric(sample.get("elapsed_seconds"), f"samples[{index}].elapsed_seconds")
        if elapsed is not None and elapsed > run["duration_seconds"] + run.get("sample_interval_seconds", 120):
            raise PerformanceError(f"samples[{index}].elapsed_seconds exceeds the benchmark duration.")
        server = sample.get("server")
        if not isinstance(server, dict):
            raise PerformanceError(f"samples[{index}].server must be an object.")
        _finite_metric(server.get("memory_mb"), f"samples[{index}].server.memory_mb", allow_none=True)
        _finite_metric(server.get("heartbeat_work_ms"), f"samples[{index}].server.heartbeat_work_ms", allow_none=True)
        _int(server.get("player_count"), f"samples[{index}].server.player_count", 0, 200)
        frame = server.get("frame_time")
        if not isinstance(frame, dict):
            raise PerformanceError(f"samples[{index}].server.frame_time must be an object.")
        for key in ("p50_ms", "p95_ms", "p99_ms", "max_ms", "over_16_7ms_pct", "over_33_3ms_pct"):
            _finite_metric(frame.get(key), f"samples[{index}].server.frame_time.{key}")
        clients = sample.get("clients")
        if not isinstance(clients, list):
            raise PerformanceError(f"samples[{index}].clients must be an array.")
        seen_slots: set[str] = set()
        for ci, client in enumerate(clients):

            if not isinstance(client, dict) or not isinstance(client.get("client_slot"), str) or not client["client_slot"].strip():
                raise PerformanceError(f"samples[{index}].clients[{ci}] needs a client_slot.")
            if client["client_slot"] in seen_slots:
                raise PerformanceError(f"samples[{index}] contains duplicate client slots.")
            seen_slots.add(client["client_slot"])
            if not isinstance(client.get("fresh"), bool):
                raise PerformanceError(f"samples[{index}].clients[{ci}].fresh must be boolean.")
            if client.get("fresh"):
                _finite_metric(client.get("memory_mb"), f"samples[{index}].clients[{ci}].memory_mb", allow_none=True)
                cframe = client.get("frame_time")
                if not isinstance(cframe, dict):
                    raise PerformanceError(f"samples[{index}].clients[{ci}].frame_time must be an object.")
                for key in ("p50_ms", "p95_ms", "p99_ms", "max_ms", "over_16_7ms_pct", "over_33_3ms_pct",
                            "render_cpu_p50_native", "render_cpu_p95_native", "render_gpu_p50_native", "render_gpu_p95_native"):
                    _finite_metric(cframe.get(key), f"samples[{index}].clients[{ci}].frame_time.{key}", allow_none=True)
                network = client.get("network")
                if not isinstance(network, dict):
                    raise PerformanceError(f"samples[{index}].clients[{ci}].network must be an object.")
                for key in ("rtt_p50_ms", "rtt_p95_ms", "jitter_p95_ms"):
                    _finite_metric(network.get(key), f"samples[{index}].clients[{ci}].network.{key}", allow_none=True)
                sent = _int(network.get("probe_sent_count"), f"samples[{index}].clients[{ci}].network.probe_sent_count", 0, 1000000)
                timed_out = _int(network.get("probe_timeout_count"), f"samples[{index}].clients[{ci}].network.probe_timeout_count", 0, 1000000)
                if timed_out > sent:
                    raise PerformanceError(f"samples[{index}].clients[{ci}] probe timeouts exceed sent probes.")
                device = client.get("device")
                if not isinstance(device, dict):
                    raise PerformanceError(f"samples[{index}].clients[{ci}].device must be an object.")
                for key in ("touch_enabled", "keyboard_enabled", "gamepad_enabled"):
                    if not isinstance(device.get(key), bool):
                        raise PerformanceError(f"samples[{index}].clients[{ci}].device.{key} must be boolean.")
                for key in ("viewport_x", "viewport_y"):
                    _finite_metric(device.get(key), f"samples[{index}].clients[{ci}].device.{key}")
    summary = value.get("summary")
    if not isinstance(summary, dict):
        raise PerformanceError("Capture summary is required; a complete run_end record must be present.")
    if not isinstance(summary.get("completed"), bool):
        raise PerformanceError("Capture summary.completed must be boolean.")
    summary_samples = _int(summary.get("sample_count"), "summary.sample_count", 0, 720)
    if summary_samples != len(samples):
        raise PerformanceError("Capture summary.sample_count does not match sample records.")
    summary_expected = summary.get("expected_clients")
    if summary_expected is not None:
        summary_expected = _int(summary_expected, "summary.expected_clients", 1, 200)
        if summary_expected != run["expected_clients"]:
            raise PerformanceError("Capture summary.expected_clients does not match run metadata.")
    summary_observed = summary.get("observed_clients")
    if summary_observed is not None:
        _int(summary_observed, "summary.observed_clients", 0, 200)
    if summary.get("completed") is True and (summary_expected is None or summary_observed is None):
        raise PerformanceError("A completed capture must include final expected and observed client counts.")
    imported = value.get("import", {})
    if not isinstance(imported, dict):
        raise PerformanceError("Capture import metadata must be an object.")
    for key in ("markers_seen", "malformed_markers"):
        if key in imported:
            _int(imported[key], f"import.{key}", 0, 1000000)
    return value
mples", [])) < minimum_samples:
        issues.append(f"Only {len(capture.get('samples', []))} samples were captured; at least {minimum_samples} are required.")
    summary = capture.get("summary", {})
    if summary.get("sample_count") != len(capture.get("samples", [])):
        issues.append("run_end sample_count does not match the captured sample records.")
    imported = capture.get("import", {})
    if imported.get("malformed_markers", 0):
        issues.append(f"{imported['malformed_markers']} performance marker(s) could not be parsed.")
    run = capture["run"]
    if (any(run.get(key, "").lower().startswith(("set-before", "replace", "todo")) for key in ("build_fingerprint", "run_id", "project_revision"))
            or run.get("project_revision", "").lower() in ("working-tree", "unknown", "unspecified")):
        issues.append("Run metadata still contains a placeholder project revision, run ID, or build fingerprint.")
    constrained_network = any(run.get(k, 0) > 0 for k in (
        "network_latency_ms", "network_jitter_ms", "network_packet_loss_percent",
        "network_inbound_latency_ms", "network_inbound_jitter_ms", "network_inbound_packet_loss_percent",
        "network_outbound_latency_ms", "network_outbound_jitter_ms", "network_outbound_packet_loss_percent",
    ))
    if constrained_network and run.get("network_simulator_applied") is not True:
        issues.append("A constrained network profile was declared but its application was not attested.")
    expected = run.get("expected_clients", 1)
    observed_slots = {client.get("client_slot") for sample in capture.get("samples", []) for client in sample.get("clients", []) if client.get("fresh") is True}
    if len(observed_slots) < expected:
        issues.append(f"Only {len(observed_slots)} distinct client slot(s) supplied fresh samples; {expected} were expected.")
    if any(not client.get("fresh", False) for sample in capture.get("samples", []) for client in sample.get("clients", [])):
        issues.append("One or more client sample windows were stale or missing.")
    first_slots = {client.get("client_slot") for client in capture.get("samples", [{}])[0].get("clients", []) if client.get("fresh") is True}
    if len(first_slots) < expected:
        issues.append(f"The first sample window had only {len(first_slots)} fresh client slot(s); {expected} were expected before timing began.")
    if first_slots and len(first_slots) != expected:
        issues.append(f"The first sample contained {len(first_slots)} client slots but exactly {expected} were configured.")
    for index, sample in enumerate(capture.get("samples", []), start=1):
        slots = {client.get("client_slot") for client in sample.get("clients", []) if client.get("fresh") is True}
        if slots != first_slots:
            issues.append(f"Client cohort changed or was incomplete in sample window {index}.")
            break
        if sample.get("server", {}).get("player_count") != expected:
            issues.append(f"Player count differed from the configured cohort in sample window {index}.")
            break
    summary_observed = summary.get("observed_clients")
    if summary_observed != expected:
        issues.append("The final observed player count did not match the configured cohort.")
    if summary.get("expected_clients") != expected:
        issues.append("The run_end expected client count did not match run metadata.")
    return {"status": "complete" if not issues else "incomplete", "issues": issues, "sample_count": len(capture.get("samples", [])), "observed_client_slots": sorted(observed_slots)}


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * percentile
    lower = int(math.floor(rank))
    upper = int(math.ceil(rank))
    fraction = rank - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def session_metrics(capture: dict[str, Any]) -> dict[str, float | None]:
    server_frames: list[float] = []
    server_memory: list[float] = []
    server_heartbeat_work: list[float] = []
    client_frames: list[float] = []
    client_memory: list[float] = []
    client_memory_by_window: list[float] = []
    rtts: list[float] = []
    latest_network_by_slot: dict[str, dict[str, Any]] = {}
    for sample in capture["samples"]:
        server = sample["server"]
        frame = server["frame_time"]
        server_frames.append(float(frame["p95_ms"]))
        if server.get("memory_mb") is not None:
            server_memory.append(float(server["memory_mb"]))
        if server.get("heartbeat_work_ms") is not None:
            server_heartbeat_work.append(float(server["heartbeat_work_ms"]))
        sample_client_memory: list[float] = []
        for client in sample.get("clients", []):
            if client.get("fresh") is not True:
                continue
            cframe = client["frame_time"]
            client_frames.append(float(cframe["p95_ms"]))
            if client.get("memory_mb") is not None:
                client_memory.append(float(client["memory_mb"]))
                sample_client_memory.append(float(client["memory_mb"]))
            network = client["network"]
            if network.get("rtt_p95_ms") is not None:
                rtts.append(float(network["rtt_p95_ms"]))
            latest_network_by_slot[client["client_slot"]] = network
        if sample_client_memory:
            client_memory_by_window.append(statistics.median(sample_client_memory))
    sent_count = sum(float(item.get("probe_sent_count") or 0) for item in latest_network_by_slot.values())
    timeout_count = sum(float(item.get("probe_timeout_count") or 0) for item in latest_network_by_slot.values())
    def growth(values: list[float]) -> float | None:
        if len(values) < 4:
            return None
        width = max(1, len(values) // 4)
        early = statistics.median(values[:width])
        late = statistics.median(values[-width:])
        return ((late - early) / early * 100.0) if early > 0 else None

    return {
        "server_frame_p95_ms": _percentile(server_frames, 0.95),
        "client_frame_p95_ms": _percentile(client_frames, 0.95),
        "client_render_cpu_p95_native": _percentile([float(c["frame_time"]["render_cpu_p95_native"]) for s in capture["samples"] for c in s.get("clients", []) if c.get("fresh") is True and c["frame_time"].get("render_cpu_p95_native") is not None], 0.95),
        "client_render_gpu_p95_native": _percentile([float(c["frame_time"]["render_gpu_p95_native"]) for s in capture["samples"] for c in s.get("clients", []) if c.get("fresh") is True and c["frame_time"].get("render_gpu_p95_native") is not None], 0.95),
        "server_memory_peak_mb": max(server_memory) if server_memory else None,
        "client_memory_peak_mb": max(client_memory) if client_memory else None,
        "server_memory_growth_percent": growth(server_memory),
        "client_memory_growth_percent": growth(client_memory_by_window),
        "server_heartbeat_work_p95_ms": _percentile(server_heartbeat_work, 0.95),
        "ping_rtt_p95_ms": _percentile(rtts, 0.95),
        "ping_timeout_rate_percent": (100.0 * timeout_count / sent_count) if sent_count else None,
        "server_frame_over_33_3ms_percent": _percentile([float(s["server"]["frame_time"]["over_33_3ms_pct"]) for s in capture["samples"]], 0.95),
        "client_frame_over_33_3ms_percent": _percentile([float(c["frame_time"]["over_33_3ms_pct"]) for s in capture["samples"] for c in s.get("clients", []) if c.get("fresh") is True], 0.95),
    }


def _compatibility_key(capture: dict[str, Any]) -> tuple[Any, ...]:
    run = capture["run"]
    return (
        run["scenario"], run["device_profile_id"], run["device_target"], run["capture_mode"],
        run["network_profile_id"], run["network_latency_ms"], run["network_jitter_ms"],
        run["network_packet_loss_percent"],
        run["network_inbound_latency_ms"], run["network_inbound_jitter_ms"], run["network_inbound_packet_loss_percent"],
        run["network_outbound_latency_ms"], run["network_outbound_jitter_ms"], run["network_outbound_packet_loss_percent"],
        run["network_simulator_applied"], run["allow_non_studio"], run["place_id"], run["allowed_test_place_id"],
        run["expected_clients"], run["duration_seconds"], run["sample_interval_seconds"], run["engine_version"], run["project_name"],
    )


def _mad(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    center = statistics.median(values)
    return statistics.median([abs(v - center) for v in values])


def compare_captures(baseline: list[dict[str, Any]], candidate: list[dict[str, Any]], config: dict[str, Any]) -> dict[str, Any]:
    analysis = config["analysis"]
    minimum = analysis["minimum_repetitions"]
    issues: list[str] = []
    if len(baseline) < minimum or len(candidate) < minimum:
        issues.append(f"At least {minimum} baseline and {minimum} candidate repetitions are required.")
    for label, group in (("baseline", baseline), ("candidate", candidate)):
        for capture in group:
            quality = assess_quality(capture, analysis["minimum_samples"])
            if quality["status"] != "complete":
                issues.append(f"{label} run {capture['run']['run_id']} is incomplete: " + "; ".join(quality["issues"]))
    all_runs = baseline + candidate
    if all_runs:
        baseline_ids = {item["run"]["run_id"] for item in baseline}
        candidate_ids = {item["run"]["run_id"] for item in candidate}
        if baseline_ids & candidate_ids:
            issues.append("Baseline and candidate groups reuse run IDs; each run must be unique.")
        keys = {_compatibility_key(item) for item in all_runs}
        if len(keys) != 1:
            issues.append("Baseline and candidate runs do not share the same scenario, engine, device, network, and client-count profile.")
    for label, group in (("baseline", baseline), ("candidate", candidate)):
        repetitions = [item["run"]["repetition"] for item in group]
        if len(repetitions) != len(set(repetitions)):
            issues.append(f"{label} group contains duplicate repetition numbers.")
        run_ids = [item["run"]["run_id"] for item in group]
        if len(run_ids) != len(set(run_ids)):
            issues.append(f"{label} group contains duplicate run IDs; every capture must be a distinct session.")
        fingerprints = {item["run"]["build_fingerprint"] for item in group}
        if len(fingerprints) > 1:
            issues.append(f"{label} group mixes build fingerprints.")
    if issues:
        return {"version": VERSION, "status": "incomplete", "issues": issues, "metrics": {}}

    baseline_by_rep = {item["run"]["repetition"]: item for item in baseline}
    candidate_by_rep = {item["run"]["repetition"]: item for item in candidate}
    if set(baseline_by_rep) != set(candidate_by_rep):
        return {"version": VERSION, "status": "incomplete", "issues": ["Baseline and candidate repetition numbers must match exactly for paired comparison."], "metrics": {}}

    base_values = {k: session_metrics(v) for k, v in baseline_by_rep.items()}
    cand_values = {k: session_metrics(v) for k, v in candidate_by_rep.items()}
    metric_policy = {
        "server_frame_p95_ms": ("frame_time_regression_percent", "lower is better"),
        "client_frame_p95_ms": ("frame_time_regression_percent", "lower is better"),
        "client_render_cpu_p95_native": ("frame_time_regression_percent", "lower is better"),
        "client_render_gpu_p95_native": ("frame_time_regression_percent", "lower is better"),
        "server_frame_over_33_3ms_percent": ("frame_time_regression_percent", "lower is better"),
        "client_frame_over_33_3ms_percent": ("frame_time_regression_percent", "lower is better"),
        "server_memory_peak_mb": ("memory_regression_percent", "lower is better"),
        "client_memory_peak_mb": ("memory_regression_percent", "lower is better"),
        "server_heartbeat_work_p95_ms": ("frame_time_regression_percent", "lower is better"),
        "ping_rtt_p95_ms": ("network_regression_percent", "lower is better"),
        "ping_timeout_rate_percent": ("network_regression_percent", "lower is better"),
    }
    output: dict[str, Any] = {}
    outcomes: set[str] = set()
    for metric, (threshold_key, _) in metric_policy.items():
        paired: list[float] = []
        base_series: list[float] = []
        cand_series: list[float] = []
        for repetition in sorted(base_values):
            b = base_values[repetition].get(metric)
            c = cand_values[repetition].get(metric)
            if b is None or c is None or b == 0:
                continue
            base_series.append(float(b))
            cand_series.append(float(c))
            paired.append((float(c) - float(b)) / float(b) * 100.0)
        if len(paired) < minimum:
            output[metric] = {
                "status": "insufficient_pairs",
                "baseline_median": statistics.median(base_series) if base_series else None,
                "candidate_median": statistics.median(cand_series) if cand_series else None,
                "change_percent": None,
                "paired_repetitions": len(paired),
                "required_repetitions": minimum,
            }
            continue
        center = statistics.median(base_series)
        base_noise = (1.4826 * _mad(base_series) / center * 100.0) if center > 0 else 0.0
        candidate_center = statistics.median(cand_series)
        candidate_noise = (1.4826 * _mad(cand_series) / candidate_center * 100.0) if candidate_center > 0 else 0.0
        robust_noise = max(base_noise, candidate_noise)
        threshold = max(float(analysis["noise_floor_percent"]), 2.0 * robust_noise, float(analysis[threshold_key]))
        change = statistics.median(paired)
        if change > threshold:
            status = mples", [])) < minimum_samples:
        issues.append(f"Only {len(capture.get('samples', []))} samples were captured; at least {minimum_samples} are required.")
    summary = capture.get("summary", {})
    if summary.get("sample_count") != len(capture.get("samples", [])):
        issues.append("run_end sample_count does not match the captured sample records.")
    imported = capture.get("import", {})
    if imported.get("malformed_markers", 0):
        issues.append(f"{imported['malformed_markers']} performance marker(s) could not be parsed.")
    run = capture["run"]
    if (any(run.get(key, "").lower().startswith(("set-before", "replace", "todo")) for key in ("build_fingerprint", "run_id", "project_revision"))
            or run.get("project_revision", "").lower() in ("working-tree", "unknown", "unspecified")):
        issues.append("Run metadata still contains a placeholder project revision, run ID, or build fingerprint.")
    constrained_network = any(run.get(k, 0) > 0 for k in (
        "network_latency_ms", "network_jitter_ms", "network_packet_loss_percent",
        "network_inbound_latency_ms", "network_inbound_jitter_ms", "network_inbound_packet_loss_percent",
        "network_outbound_latency_ms", "network_outbound_jitter_ms", "network_outbound_packet_loss_percent",
    ))
    if constrained_network and run.get("network_simulator_applied") is not True:
        issues.append("A constrained network profile was declared but its application was not attested.")
    expected = run.get("expected_clients", 1)
    observed_slots = {client.get("client_slot") for sample in capture.get("samples", []) for client in sample.get("clients", []) if client.get("fresh") is True}
    if len(observed_slots) < expected:
        issues.append(f"Only {len(observed_slots)} distinct client slot(s) supplied fresh samples; {expected} were expected.")
    if any(not client.get("fresh", False) for sample in capture.get("samples", []) for client in sample.get("clients", [])):
        issues.append("One or more client sample windows were stale or missing.")
    first_slots = {client.get("client_slot") for client in capture.get("samples", [{}])[0].get("clients", []) if client.get("fresh") is True}
    if len(first_slots) < expected:
        issues.append(f"The first sample window had only {len(first_slots)} fresh client slot(s); {expected} were expected before timing began.")
    if first_slots and len(first_slots) != expected:
        issues.append(f"The first sample contained {len(first_slots)} client slots but exactly {expected} were configured.")
    for index, sample in enumerate(capture.get("samples", []), start=1):
        slots = {client.get("client_slot") for client in sample.get("clients", []) if client.get("fresh") is True}
        if slots != first_slots:
            issues.append(f"Client cohort changed or was incomplete in sample window {index}.")
            break
        if sample.get("server", {}).get("player_count") != expected:
            issues.append(f"Player count differed from the configured cohort in sample window {index}.")
            break
    summary_observed = summary.get("observed_clients")
    if summary_observed != expected:
        issues.append("The final observed player count did not match the configured cohort.")
    if summary.get("expected_clients") != expected:
        issues.append("The run_end expected client count did not match run metadata.")
    return {"status": "complete" if not issues else "incomplete", "issues": issues, "sample_count": len(capture.get("samples", [])), "observed_client_slots": sorted(observed_slots)}


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * percentile
    lower = int(math.floor(rank))
    upper = int(math.ceil(rank))
    fraction = rank - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def session_metrics(capture: dict[str, Any]) -> dict[str, float | None]:
    server_frames: list[float] = []
    server_memory: list[float] = []
    server_heartbeat_work: list[float] = []
    client_frames: list[float] = []
    client_memory: list[float] = []
    client_memory_by_window: list[float] = []
    rtts: list[float] = []
    latest_network_by_slot: dict[str, dict[str, Any]] = {}
    for sample in capture["samples"]:
        server = sample["server"]
        frame = server["frame_time"]
        server_frames.append(float(frame["p95_ms"]))
        if server.get("memory_mb") is not None:
            server_memory.append(float(server["memory_mb"]))
        if server.get("heartbeat_work_ms") is not None:
            server_heartbeat_work.append(float(server["heartbeat_work_ms"]))
        sample_client_memory: list[float] = []
        for client in sample.get("clients", []):
            if client.get("fresh") is not True:
                continue
            cframe = client["frame_time"]
            client_frames.append(float(cframe["p95_ms"]))
            if client.get("memory_mb") is not None:
                client_memory.append(float(client["memory_mb"]))
                sample_client_memory.append(float(client["memory_mb"]))
            network = client["network"]
            if network.get("rtt_p95_ms") is not None:
                rtts.append(float(network["rtt_p95_ms"]))
            latest_network_by_slot[client["client_slot"]] = network
        if sample_client_memory:
            client_memory_by_window.append(statistics.median(sample_client_memory))
    sent_count = sum(float(item.get("probe_sent_count") or 0) for item in latest_network_by_slot.values())
    timeout_count = sum(float(item.get("probe_timeout_count") or 0) for item in latest_network_by_slot.values())
    def growth(values: list[float]) -> float | None:
        if len(values) < 4:
            return None
        width = max(1, len(values) // 4)
        early = statistics.median(values[:width])
        late = statistics.median(values[-width:])
        return ((late - early) / early * 100.0) if early > 0 else None

    return {
        "server_frame_p95_ms": _percentile(server_frames, 0.95),
        "client_frame_p95_ms": _percentile(client_frames, 0.95),
        "client_render_cpu_p95_native": _percentile([float(c["frame_time"]["render_cpu_p95_native"]) for s in capture["samples"] for c in s.get("clients", []) if c.get("fresh") is True and c["frame_time"].get("render_cpu_p95_native") is not None], 0.95),
        "client_render_gpu_p95_native": _percentile([float(c["frame_time"]["render_gpu_p95_native"]) for s in capture["samples"] for c in s.get("clients", []) if c.get("fresh") is True and c["frame_time"].get("render_gpu_p95_native") is not None], 0.95),
        "server_memory_peak_mb": max(server_memory) if server_memory else None,
        "client_memory_peak_mb": max(client_memory) if client_memory else None,
        "server_memory_growth_percent": growth(server_memory),
        "client_memory_growth_percent": growth(client_memory_by_window),
        "server_heartbeat_work_p95_ms": _percentile(server_heartbeat_work, 0.95),
        "ping_rtt_p95_ms": _percentile(rtts, 0.95),
        "ping_timeout_rate_percent": (100.0 * timeout_count / sent_count) if sent_count else None,
        "server_frame_over_33_3ms_percent": _percentile([float(s["server"]["frame_time"]["over_33_3ms_pct"]) for s in capture["samples"]], 0.95),
        "client_frame_over_33_3ms_percent": _percentile([float(c["frame_time"]["over_33_3ms_pct"]) for s in capture["samples"] for c in s.get("clients", []) if c.get("fresh") is True], 0.95),
    }


def _compatibility_key(capture: dict[str, Any]) -> tuple[Any, ...]:
    run = capture["run"]
    return (
        run["scenario"], run["device_profile_id"], run["device_target"], run["capture_mode"],
        run["network_profile_id"], run["network_latency_ms"], run["network_jitter_ms"],
        run["network_packet_loss_percent"],
        run["network_inbound_latency_ms"], run["network_inbound_jitter_ms"], run["network_inbound_packet_loss_percent"],
        run["network_outbound_latency_ms"], run["network_outbound_jitter_ms"], run["network_outbound_packet_loss_percent"],
        run["network_simulator_applied"], run["allow_non_studio"], run["place_id"], run["allowed_test_place_id"],
        run["expected_clients"], run["duration_seconds"], run["sample_interval_seconds"], run["engine_version"], run["project_name"],
    )


def _mad(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    center = statistics.median(values)
    return statistics.median([abs(v - center) for v in values])


def compare_captures(baseline: list[dict[str, Any]], candidate: list[dict[str, Any]], config: dict[str, Any]) -> dict[str, Any]:
    analysis = config["analysis"]
    minimum = analysis["minimum_repetitions"]
    issues: list[str] = []
    if len(baseline) < minimum or len(candidate) < minimum:
        issues.append(f"At least {minimum} baseline and {minimum} candidate repetitions are required.")
    for label, group in (("baseline", baseline), ("candidate", candidate)):
        for capture in group:
            quality = assess_quality(capture, analysis["minimum_samples"])
            if quality["status"] != "complete":
                issues.append(f"{label} run {capture['run']['run_id']} is incomplete: " + "; ".join(quality["issues"]))
    all_runs = baseline + candidate
    if all_runs:
        baseline_ids = {item["run"]["run_id"] for item in baseline}
        candidate_ids = {item["run"]["run_id"] for item in candidate}
        if baseline_ids & candidate_ids:
            issues.append("Baseline and candidate groups reuse run IDs; each run must be unique.")
        keys = {_compatibility_key(item) for item in all_runs}
        if len(keys) != 1:
            issues.append("Baseline and candidate runs do not share the same scenario, engine, device, network, and client-count profile.")
    for label, group in (("baseline", baseline), ("candidate", candidate)):
        repetitions = [item["run"]["repetition"] for item in group]
        if len(repetitions) != len(set(repetitions)):
            issues.append(f"{label} group contains duplicate repetition numbers.")
        run_ids = [item["run"]["run_id"] for item in group]
        if len(run_ids) != len(set(run_ids)):
            issues.append(f"{label} group contains duplicate run IDs; every capture must be a distinct session.")
        fingerprints = {item["run"]["build_fingerprint"] for item in group}
        if len(fingerprints) > 1:
            issues.append(f"{label} group mixes build fingerprints.")
    if issues:
        return {"version": VERSION, "status": "incomplete", "issues": issues, "metrics": {}}

    baseline_by_rep = {item["run"]["repetition"]: item for item in baseline}
    candidate_by_rep = {item["run"]["repetition"]: item for item in candidate}
    if set(baseline_by_rep) != set(candidate_by_rep):
        return {"version": VERSION, "status": "incomplete", "issues": ["Baseline and candidate repetition numbers must match exactly for paired comparison."], "metrics": {}}

    base_values = {k: session_metrics(v) for k, v in baseline_by_rep.items()}
    cand_values = {k: session_metrics(v) for k, v in candidate_by_rep.items()}
    metric_policy = {
        "server_frame_p95_ms": ("frame_time_regression_percent", "lower is better"),
        "client_frame_p95_ms": ("frame_time_regression_percent", "lower is better"),
        "client_render_cpu_p95_native": ("frame_time_regression_percent", "lower is better"),
        "client_render_gpu_p95_native": ("frame_time_regression_percent", "lower is better"),
        "server_frame_over_33_3ms_percent": ("frame_time_regression_percent", "lower is better"),
        "client_frame_over_33_3ms_percent": ("frame_time_regression_percent", "lower is better"),
        "server_memory_peak_mb": ("memory_regression_percent", "lower is better"),
        "client_memory_peak_mb": ("memory_regression_percent", "lower is better"),
        "server_heartbeat_work_p95_ms": ("frame_time_regression_percent", "lower is better"),
        "ping_rtt_p95_ms": ("network_regression_percent", "lower is better"),
        "ping_timeout_rate_percent": ("network_regression_percent", "lower is better"),
    }
    output: dict[str, Any] = {}
    outcomes: set[str] = set()
    for metric, (threshold_key, _) in metric_policy.items():
        paired: list[float] = []
        base_series: list[float] = []
        cand_series: list[float] = []
        for repetition in sorted(base_values):
            b = base_values[repetition].get(metric)
            c = cand_values[repetition].get(metric)
            if b is None or c is None or b == 0:
                continue
            base_series.append(float(b))
            cand_series.append(float(c))
            paired.append((float(c) - float(b)) / float(b) * 100.0)
        if len(paired) < minimum:
            output[metric] = {
                "status": "insufficient_pairs",
                "baseline_median": statistics.median(base_series) if base_series else None,
                "candidate_median": statistics.median(cand_series) if cand_series else None,
                "change_percent": None,
                "paired_repetitions": len(paired),
                "required_repetitions": minimum,
            }
            continue
        center = statistics.median(base_series)
        base_noise = (1.4826 * _mad(base_series) / center * 100.0) if center > 0 else 0.0
        candidate_center = statistics.median(cand_series)
        candidate_noise = (1.4826 * _mad(cand_series) / candidate_center * 100.0) if candidate_center > 0 else 0.0
        robust_noise = max(base_noise, candidate_noise)
        threshold = max(float(analysis["noise_floor_percent"]), 2.0 * robust_noise, float(analysis[threshold_key]))
        change = statistics.median(paired)
        if change > threshold:
            status = "regression"
        elif change < -threshold:
            status = "improvement"
        else:
            status = "within_noise_or_threshold"
        outcomes.add(status)
        output[metric] = {
            "status": status,
            "baseline_median": statistics.median(base_series),
            "candidate_median": statistics.median(cand_series),
            "change_percent": change,
            "decision_threshold_percent": threshold,
            "baseline_spread_mad_percent": robust_noise,
            "paired_repetitions": len(paired),
        }
    if "regression" in outcomes and "improvement" in outcomes:
        status = "mixed"
    elif "regression" in outcomes:
        status = "regression"
    elif "improvement" in outcomes:
        status = "improvement"
    elif outcomes:
        status = "no_material_change"
    else:
        status = "inconclusive"
    return {
        "version": VERSION,
        "status": status,
        "issues": [],
        "comparison": {
            "scenario": baseline[0]["run"]["scenario"],
            "device_profile_id": baseline[0]["run"]["device_profile_id"],
            "network_profile_id": baseline[0]["run"]["network_profile_id"],
            "engine_version": baseline[0]["run"]["engine_version"],
            "baseline_build_fingerprint": baseline[0]["run"]["build_fingerprint"],
            "candidate_build_fingerprint": candidate[0]["run"]["build_fingerprint"],
            "paired_repetitions": sorted(base_by_rep for base_by_rep in baseline_by_rep),
            "minimum_repetitions": minimum,
        },
        "metrics": output,
        "recommendations": optimization_recommendations({}, {"status": status, "metrics": output}),
        "interpretation": "Changes are compared across matched repetitions. Thresholds include the configured floor, measured baseline spread, and per-metric regression guard. This is comparative evidence, not proof of a universal device or network result.",
    }


def optimization_recommendations(metrics: dict[str, float | None], comparison: dict[str, Any] | None = None) -> list[dict[str, str]]:
    """Generate deterministic, evidence-triggered investigation suggestions; never auto-edit game code."""
    recommendations: list[dict[str, str]] = []
    if comparison is not None:
        metric_advice = {
            "server_frame_p95_ms": ("Server simulation / scheduler", "Inspect server hot paths, physics load, and work performed per Heartbeat. Use MicroProfiler before changing algorithms."),
            "client_frame_p95_ms": ("Client frame pacing", "Profile the affected device with MicroProfiler and inspect per-frame Lua work, rendering complexity, and streaming behavior."),
            "client_render_cpu_p95_native": ("Client render CPU", "Compare the same engine-native Stats.RenderCPUFrameTime values, then use a MicroProfiler trace to identify expensive render-thread tasks."),
            "client_render_gpu_p95_native": ("Client render GPU", "Compare the same engine-native Stats.RenderGPUFrameTime values and inspect GPU-bound effects, materials, shadows, draw calls, and the MicroProfiler timeline."),
            "server_frame_over_33_3ms_percent": ("Server frame spikes", "Reproduce the same scenario and profile expensive server tasks, physics, and replication bursts."),
            "client_frame_over_33_3ms_percent": ("Client frame spikes", "Capture a device MicroProfiler trace around the spike and inspect draw calls, effects, UI, and per-frame scripts."),
            "server_memory_peak_mb": ("Server memory", "Compare Developer Console memory categories and inspect retained Instances, caches, and long-lived tables."),
            "client_memory_peak_mb": ("Client memory", "Compare client memory categories on the target hardware and inspect textures, meshes, UI assets, and retained Instances."),
            "server_heartbeat_work_p95_ms": ("Server scheduler work", "Inspect server scheduler / Heartbeat work and move non-urgent work out of per-frame callbacks."),
            "ping_rtt_p95_ms": ("Round-trip latency", "Check the same inbound and outbound network profile, reduce unnecessary request/response round trips, and verify server acknowledgement paths."),
            "ping_timeout_rate_percent": ("Performance probe timeouts", "Investigate missed diagnostic ping responses and server/client stalls. This is not a packet-loss measurement."),
        }
        for key, result in comparison.get("metrics", {}).items():
            if result.get("status") == "regression" and key in metric_advice:
                title, action = metric_advice[key]
                recommendations.append({"priority": "high", "area": title, "suggestion": action, "trigger": f"Matched baseline/candidate comparison marked {key} as a regression."})
        if comparison.get("status") == "mixed":
            recommendations.append({"priority": "medium", "area": "Trade-off review", "suggestion": "Review the regressing and improving metrics together; do not accept a change based on one headline number when another important area regressed.", "trigger": "The paired comparison contains both improvements and regressions."})
        return recommendations

    def add(priority: str, area: str, suggestion: str, key: str, threshold: float) -> None:
        value = metrics.get(key)
        if value is not None and value >= threshold:
            recommendations.append({"priority": priority, "area": area, "suggestion": suggestion, "trigger": f"{key} was {value:.2f}, at or above the {threshold:.2f} investigation threshold."})

    add("high", "Client frame pacing", "Capture a MicroProfiler trace on the target device. Inspect per-frame Lua work, render complexity, UI, particles, and streaming before optimizing.", "client_frame_p95_ms", 33.3)
    add("medium", "Client frame pacing", "Review the 16.7 ms frame budget and look for repeated work on RenderStepped / PreRender; confirm on a physical target device.", "client_frame_p95_ms", 16.7)
    add("high", "Server frame pacing", "Profile server Heartbeat work, physics, replication, and expensive loops in the same workload scenario.", "server_frame_p95_ms", 33.3)
    add("medium", "Server scheduler work", "Inspect scheduler work and expensive server callbacks; move non-urgent work out of per-frame paths where safe.", "server_heartbeat_work_p95_ms", 16.7)
    add("medium", "Long-session server memory", "Compare Developer Console memory categories and inspect retained Instances, caches, event connections, and tables; repeat after a controlled cleanup cycle.", "server_memory_growth_percent", 10.0)
    add("medium", "Long-session client memory", "Check client memory categories and asset/Instance lifetimes on the same device; confirm that memory stabilizes after repeated gameplay loops.", "client_memory_growth_percent", 10.0)
    add("medium", "Probe response timeouts", "Investigate delayed or missing diagnostic ping responses and correlate them with server/client stalls. Do not interpret this rate as packet loss.", "ping_timeout_rate_percent", 1.0)
    return recommendations


def import_output_file(input_path: Path) -> dict[str, Any]:
    if input_path.is_symlink() or not input_path.is_file() or input_path.stat().st_size > MAX_OUTPUT_BYTES:
        raise PerformanceError(f"Output log is missing, unsafe, or exceeds {MAX_OUTPUT_BYTES} bytes: {input_path}")
    try:
        return import_output_text(input_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise PerformanceError(f"Could not read Studio Output capture: {exc}") from exc


def _print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def _project_file(root: Path, value: str, label: str) -> Path:
    return resolve_project_path(root, value)


def command_init(args: argparse.Namespace) -> int:
    _, path, exists = load_config(args.project_root)
    if exists:
        raise PerformanceError(f"Config already exists; refusing to overwrite: {path}")
    write_json_new(path, default_config())
    print(f"Created {path}. Set the run ID, revision, build fingerprint, device, network and repetition before capture.")
    return 0


def command_scaffold(args: argparse.Namespace) -> int:
    config, _, _ = load_config(args.project_root)
    paths = scaffold(args.project_root, config, dry_run=args.dry_run)
    for path in paths:
        print(("WOULD CREATE " if args.dry_run else "CREATED ") + str(path))
    print("No existing files were overwritten.")
    return 0


def command_render_config(args: argparse.Namespace) -> int:
    config, _, exists = load_config(args.project_root)
    if not exists:
        raise PerformanceError("Run init before rendering the Studio ModuleScript.")
    target = resolve_project_path(args.project_root, f"{config['source_root'].rstrip('/')}/ReplicatedStorage/RobloxCodexPerformanceConfig.lua")
    if not target.is_file() or target.is_symlink():
        raise PerformanceError(f"Performance ModuleScript is missing; run scaffold first: {target}")
    _atomic_write(target, render_lua_config(config), overwrite=args.overwrite)
    print(f"Updated {target} from {CONFIG_REL}.")
    return 0


def command_validate(args: argparse.Namespace) -> int:
    config, path, exists = load_config(args.project_root)
    result = {"status": "passed", "config_path": str(path), "config_found": exists, "run_ready": True, "issues": []}
    b = config["benchmark"]
    p = config["project"]
    for label, value in (("run_id", b["run_id"]), ("project.revision", p["revision"]), ("project.build_fingerprint", p["build_fingerprint"])):
        if value.lower().startswith(("replace", "set-before", "todo")) or (label == "project.revision" and value.lower() in ("working-tree", "unknown", "unspecified")):
            result["run_ready"] = False
            result["issues"].append(f"{label} is still a placeholder.")
    profile = config["network_profile"]
    constrained = any(profile.get(key, 0) > 0 for key in ("latency_ms", "jitter_ms", "packet_loss_percent"))
    constrained = constrained or any(
        profile.get(direction, {"latency_ms": profile["latency_ms"], "jitter_ms": profile["jitter_ms"], "packet_loss_percent": profile["packet_loss_percent"]})[key] > 0
        for direction in ("inbound", "outbound") for key in ("latency_ms", "jitter_ms", "packet_loss_percent")
    )
    if constrained and not profile["simulator_applied"]:
        result["run_ready"] = False
        result["issues"].append("A non-zero network profile is configured but has not been attested as applied in Studio.")
    if not exists:
        result["status"] = "blocked"
        result["issues"].append("Run init to create a project-local configuration.")
    if result["issues"]:
        result["status"] = "blocked"
    _print_json(result)
    return 0 if result["status"] == "passed" else 2


def command_doctor(args: argparse.Namespace) -> int:
    config, path, exists = load_config(args.project_root)
    files = []
    missing = []
    for destination in TEMPLATES:
        relative = destination.replace("src/", config["source_root"].rstrip("/") + "/", 1)
        target = resolve_project_path(args.project_root, relative)
        (files if target.is_file() and not target.is_symlink() else missing).append(relative)
    result = {"status": "passed" if exists and not missing else "blocked", "config_path": str(path), "config_found": exists, "probe_files": files, "missing_probe_files": missing, "runtime_capture_executed": False}
    _print_json(result)
    return 0 if result["status"] == "passed" else 2


def command_import(args: argparse.Namespace) -> int:
    root = args.project_root.expanduser().resolve()
    input_path = _project_file(root, args.input, "input")
    output_path = _project_file(root, args.output, "output")
    capture = import_output_file(input_path)
    minimum = load_config(root)[0]["analysis"]["minimum_samples"] if config_path(root).is_file() else 5
    capture["quality"] = assess_quality(capture, minimum)
    write_json_new(output_path, capture) if not args.overwrite else _atomic_write(output_path, json.dumps(capture, indent=2, sort_keys=True) + "\n", overwrite=True)
    _print_json({"status": capture["quality"]["status"], "output": str(output_path), "quality": capture["quality"]})
    return 0 if capture["quality"]["status"] == "complete" else 2


def command_analyze(args: argparse.Namespace) -> int:
    root = args.project_root.expanduser().resolve()
    capture = load_capture(_project_file(root, args.input, "input"))
    config = load_config(root)[0]
    quality = assess_quality(capture, config["analysis"]["minimum_samples"])
    metrics = session_metrics(capture)
    report = {"version": VERSION, "status": quality["status"], "quality": quality, "run": capture["run"], "metrics": metrics, "recommendations": optimization_recommendations(metrics)}
    output = _project_file(root, args.output, "output") if args.output else None
    if output:
        data = json.dumps(report, indent=2, sort_keys=True) + "\n"
        _atomic_write(output, data, overwrite=args.overwrite)
    _print_json(report)
    return 0 if quality["status"] == "complete" else 2


def command_compare(args: argparse.Namespace) -> int:
    root = args.project_root.expanduser().resolve()
    config = load_config(root)[0]
    baseline = [load_capture(_project_file(root, item, "baseline")) for item in args.baseline]
    candidate = [load_capture(_project_file(root, item, "candidate")) for item in args.candidate]
    report = compare_captures(baseline, candidate, config)
    output = _project_file(root, args.output, "output")
    _atomic_write(output, json.dumps(report, indent=2, sort_keys=True) + "\n", overwrite=args.overwrite)
    _print_json(report)
    return 1 if report["status"] in ("regression", "mixed") else 0 if report["status"] in ("improvement", "no_material_change") else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Create a project-local performance benchmark config.")
    init.set_defaults(func=command_init)
    scaffold_parser = sub.add_parser("scaffold", help="Create non-overwriting Luau performance probes.")
    scaffold_parser.add_argument("--dry-run", action="store_true")
    scaffold_parser.set_defaults(func=command_scaffold)
    render = sub.add_parser("render-config", help="Regenerate the Studio ModuleScript from JSON configuration.")
    render.add_argument("--overwrite", action="store_true", help="Explicitly replace the existing generated ModuleScript.")
    render.set_defaults(func=command_render_config)
    validate = sub.add_parser("validate", help="Validate benchmark config and run metadata.")
    validate.set_defaults(func=command_validate)
    doctor = sub.add_parser("doctor", help="Check config and probe installation; does not run Roblox.")
    doctor.set_defaults(func=command_doctor)
    imp = sub.add_parser("import-output", help="Convert marked Studio Output lines into a structured capture.")
    imp.add_argument("--input", required=True, help="Project-relative text file containing copied Studio Output lines.")
    imp.add_argument("--output", required=True, help="Project-relative JSON capture destination.")
    imp.add_argument("--overwrite", action="store_true")
    imp.set_defaults(func=command_import)
    analyze = sub.add_parser("analyze", help="Analyze one captured benchmark run.")
    analyze.add_argument("--input", required=True)
    analyze.add_argument("--output")
    analyze.add_argument("--overwrite", action="store_true")
    analyze.set_defaults(func=command_analyze)
    compare = sub.add_parser("compare", help="Compare matched baseline/candidate repetitions.")
    compare.add_argument("--baseline", action="append", required=True)
    compare.add_argument("--candidate", action="append", required=True)
    compare.add_argument("--output", required=True)
    compare.add_argument("--overwrite", action="store_true")
    compare.set_defaults(func=command_compare)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.project_root = args.project_root.expanduser().resolve()
        if not args.project_root.is_dir():
            raise PerformanceError(f"Project root is not a directory: {args.project_root}")
        return args.func(args)
    except (OSError, UnicodeError, PerformanceError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
