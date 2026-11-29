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
    for obj, keys, 