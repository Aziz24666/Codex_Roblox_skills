#!/usr/bin/env python3
"""Offline validator and reproducibility checker for Roblox V46 world manifests."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

VERSION = "46.0.0"
MAX_INPUT_BYTES = 2 * 1024 * 1024
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TIERS = {"low": 0, "medium": 1, "high": 2}
CATEGORIES = {"terrain", "prop", "poi", "foliage", "decoration"}
INVARIANTS = {
    "stable-chunk-identifiers", "bounded-content-counts", "safe-spawn-regions",
    "server-authoritative-gameplay", "chunk-edge-continuity",
    "idempotent-chunk-cleanup", "deterministic-pool-order",
}
REQUIRED_INVARIANTS = {
    "stable-chunk-identifiers", "bounded-content-counts",
    "safe-spawn-regions", "server-authoritative-gameplay",
}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _string(value: Any, minimum: int, maximum: int) -> bool:
    return isinstance(value, str) and minimum <= len(value.strip()) <= maximum


def _slug(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 80 and bool(SLUG.fullmatch(value))


def _object(value: Any, label: str, required: set[str], allowed: set[str],
            errors: list[str]) -> dict:
    if not isinstance(value, dict):
        errors.append(f"{label} must be an object.")
        return {}
    missing = sorted(required - set(value))
    extra = sorted(set(value) - allowed)
    if missing:
        errors.append(f"{label} is missing fields: {', '.join(missing)}.")
    if extra:
        errors.append(f"{label} has unsupported fields: {', '.join(extra)}.")
    return value


def _integer(value: Any, label: str, minimum: int, maximum: int,
             errors: list[str]) -> None:
    if not _is_int(value) or not minimum <= value <= maximum:
        errors.append(f"{label} must be an integer from {minimum} to {maximum}.")


def _number(value: Any, label: str, minimum: float, maximum: float,
            errors: list[str], *, exclusive_minimum: bool = False) -> None:
    valid = _is_number(value)
    if valid:
        valid = (minimum < value if exclusive_minimum else minimum <= value) and value <= maximum
    if not valid:
        operator = "greater than" if exclusive_minimum else "at least"
        errors.append(f"{label} must be {operator} {minimum} and at most {maximum}.")


def _enum(value: Any, label: str, allowed: set[str], errors: list[str]) -> None:
    if not isinstance(value, str) or value not in allowed:
        errors.append(f"{label} must be one of: {', '.join(sorted(allowed))}.")


def validate_manifest(manifest: Any) -> list[str]:
    errors: list[str] = []
    top_fields = {"schema_version", "project_id", "display_name", "world", "streaming",
                  "authority", "content_pools", "budgets", "test_seeds", "invariants"}
    top = _object(manifest, "manifest", top_fields, top_fields, errors)
    if not top:
        return errors
    if not _is_int(top.get("schema_version")) or top.get("schema_version") != 1:
        errors.append("schema_version must be integer 1 (boolean is not accepted).")
    if not _slug(top.get("project_id")):
        errors.append("project_id must be a lowercase stable ID.")
    if not _string(top.get("display_name"), 1, 80):
        errors.append("display_name must contain 1-80 characters.")

    world_fields = {"seed", "algorithm", "generator_version", "chunk_size", "chunk_height",
                    "origin", "noise", "deterministic", "stable_iteration_order"}
    world = _object(top.get("world"), "world", world_fields, world_fields, errors)
    if world:
        _integer(world.get("seed"), "world.seed", 0, 2147483647, errors)
        algorithm = world.get("algorithm")
        if not _string(algorithm, 2, 64) or not SLUG.fullmatch(algorithm or ""):
            errors.append("world.algorithm must be a lowercase versioned algorithm ID.")
        if not _string(world.get("generator_version"), 1, 32):
            errors.append("world.generator_version must contain 1-32 characters.")
        _integer(world.get("chunk_size"), "world.chunk_size", 64, 2048, errors)
        _integer(world.get("chunk_height"), "world.chunk_height", 64, 4096, errors)
        if world.get("deterministic") is not True:
            errors.append("world.deterministic must be true.")
        if world.get("stable_iteration_order") is not True:
            errors.append("world.stable_iteration_order must be true.")
        origin_fields = {"x", "z"}
        origin = _object(world.get("origin"), "world.origin", origin_fields, origin_fields, errors)
        if origin:
            _integer(origin.get("x"), "world.origin.x", -1000000, 1000000, errors)
            _integer(origin.get("z"), "world.origin.z", -1000000, 1000000, errors)
        noise_fields = {"scale", "octaves", "persistence", "lacunarity", "height_scale", "waterline"}
        noise = _object(world.get("noise"), "world.noise", noise_fields, noise_fields, errors)
        if noise:
            _number(noise.get("scale"), "world.noise.scale", 0, 100000, errors, exclusive_minimum=True)
            _integer(noise.get("octaves"), "world.noise.octaves", 1, 8, errors)
            _number(noise.get("persistence"), "world.noise.persistence", 0, 1, errors)
            _number(noise.get("lacunarity"), "world.noise.lacunarity", 1, 4, errors)
            _number(noise.get("height_scale"), "world.noise.height_scale", 0, 2048, errors, exclusive_minimum=True)
            _number(noise.get("waterline"), "world.noise.waterline", -512, 512, errors)

    streaming_fields = {"instance_streaming_enabled", "streaming_min_radius", "streaming_target_radius",
                        "stream_out_behavior", "load_radius_chunks", "unload_radius_chunks",
                        "prefetch_radius_chunks"}
    streaming = _object(top.get("streaming"), "streaming", streaming_fields, streaming_fields, errors)
    if streaming:
        if streaming.get("instance_streaming_enabled") is not True:
            errors.append("streaming.instance_streaming_enabled must be true for this large-world profile.")
        _integer(streaming.get("streaming_min_radius"), "streaming.streaming_min_radius", 64, 4096, errors)
        _integer(streaming.get("streaming_target_radius"), "streaming.streaming_target_radius", 128, 8192, errors)
        _enum(streaming.get("stream_out_behavior"), "streaming.stream_out_behavior",
              {"Default", "LowMemory", "Opportunistic"}, errors)
        _integer(streaming.get("load_radius_chunks"), "streaming.load_radius_chunks", 1, 16, errors)
        _integer(streaming.get("unload_radius_chunks"), "streaming.unload_radius_chunks", 2, 24, errors)
        _integer(streaming.get("prefetch_radius_chunks"), "streaming.prefetch_radius_chunks", 0, 16, errors)
        minimum, target = streaming.get("streaming_min_radius"), streaming.get("streaming_target_radius")
        if _is_int(minimum) and _is_int(target) and target <= minimum:
            errors.append("streaming_target_radius must be greater than streaming_min_radius.")
        load, unload, prefetch = (streaming.get(k) for k in
                                  ("load_radius_chunks", "unload_radius_chunks", "prefetch_radius_chunks"))
        if _is_int(load) and _is_int(unload) and unload <= load:
            errors.append("unload_radius_chunks must exceed load_radius_chunks.")
        if _is_int(prefetch) and _is_int(load) and prefetch > load:
            errors.append("prefetch_radius_chunks must not exceed load_radius_chunks.")

    authority_fields = {"gameplay_generation", "critical_spawn_placement", "cosmetic_detail_generation"}
    authority = _object(top.get("authority"), "authority", authority_fields, authority_fields, errors)
    if authority:
        if authority.get("gameplay_generation") != "server":
            errors.append("authority.gameplay_generation must be server.")
        if authority.get("critical_spawn_placement") != "server":
            errors.append("authority.critical_spawn_placement must be server.")
        _enum(authority.get("cosmetic_detail_generation"), "authority.cosmetic_detail_generation",
              {"server", "client"}, errors)

    pool_fields = {"pool_id", "category", "asset_key", "weight", "minimum_tier", "maximum_tier"}
    pools = top.get("content_pools")
    if not isinstance(pools, list) or not 1 <= len(pools) <= 128:
        errors.append("content_pools must contain 1-128 entries.")
        pools = []
    pool_ids: set[str] = set()
    for index, item in enumerate(pools):
        label = f"content_pools[{index}]"
        pool = _object(item, label, pool_fields, pool_fields, errors)
        if not pool:
            continue
        pool_id = pool.get("pool_id")
        if not _slug(pool_id):
            errors.append(f"{label}.pool_id must be a lowercase stable ID.")
        elif pool_id in pool_ids:
            errors.append(f"Duplicate content pool ID: {pool_id}.")
        else:
            pool_ids.add(pool_id)
        _enum(pool.get("category"), f"{label}.category", CATEGORIES, errors)
        if not _slug(pool.get("asset_key")):
            errors.append(f"{label}.asset_key must be a lowercase asset key.")
        _number(pool.get("weight"), f"{label}.weight", 0, 10000, errors, exclusive_minimum=True)
        _enum(pool.get("minimum_tier"), f"{label}.minimum_tier", set(TIERS), errors)
        _enum(pool.get("maximum_tier"), f"{label}.maximum_tier", set(TIERS), errors)
        low, high = pool.get("minimum_tier"), pool.get("maximum_tier")
        if isinstance(low, str) and isinstance(high, str) and low in TIERS and high in TIERS:
            if TIERS[low] > TIERS[high]:
                errors.append(f"{label}.minimum_tier must not exceed maximum_tier.")

    budget_fields = {"device_tier", "max_active_chunks", "max_instances_per_chunk", "max_memory_mib"}
    budgets = top.get("budgets")
    if not isinstance(budgets, list) or len(budgets) != 3:
        errors.append("budgets must define exactly one low, medium, and high device tier.")
        budgets = []
    budget_by_tier: dict[str, dict] = {}
    for index, item in enumerate(budgets):
        label = f"budgets[{index}]"
        budget = _object(item, label, budget_fields, budget_fields, errors)
        if not budget:
            continue
        tier = budget.get("device_tier")
        _enum(tier, f"{label}.device_tier", set(TIERS), errors)
        if isinstance(tier, str) and tier in TIERS:
            if tier in budget_by_tier:
                errors.append(f"Duplicate device budget tier: {tier}.")
            else:
                budget_by_tier[tier] = budget
        _integer(budget.get("max_active_chunks"), f"{label}.max_active_chunks", 1, 1024, errors)
        _integer(budget.get("max_instances_per_chunk"), f"{label}.max_instances_per_chunk", 1, 50000, errors)
        _integer(budget.get("max_memory_mib"), f"{label}.max_memory_mib", 64, 8192, errors)
    if set(budget_by_tier) != set(TIERS):
        errors.append("budgets must contain each tier exactly once: low, medium, high.")
    for field in ("max_active_chunks", "max_instances_per_chunk", "max_memory_mib"):
        values = [budget_by_tier[tier].get(field) for tier in ("low", "medium", "high")
                  if tier in budget_by_tier]
        if len(values) == 3 and all(_is_int(value) for value in values):
            if not values[0] <= values[1] <= values[2]:
                errors.append(f"Device budget {field} must be non-decreasing from low to high.")

    seeds = top.get("test_seeds")
    if not isinstance(seeds, list) or not 1 <= len(seeds) <= 32:
        errors.append("test_seeds must contain 1-32 seeds.")
        seeds = []
    seen_seeds: set[int] = set()
    for index, seed in enumerate(seeds):
        _integer(seed, f"test_seeds[{index}]", 0, 2147483647, errors)
        if _is_int(seed):
            if seed in seen_seeds:
                errors.append(f"Duplicate test seed: {seed}.")
            seen_seeds.add(seed)
    world_seed = world.get("seed") if isinstance(world, dict) else None
    if _is_int(world_seed) and world_seed not in seen_seeds:
        errors.append("test_seeds must include world.seed.")

    invariants = top.get("invariants")
    if not isinstance(invariants, list) or not 4 <= len(invariants) <= 16:
        errors.append("invariants must contain 4-16 declared invariants.")
        invariants = []
    string_invariants = [value for value in invariants if isinstance(value, str)]
    if len(string_invariants) != len(set(string_invariants)):
        errors.append("invariants must not contain duplicates.")
    for index, invariant in enumerate(invariants):
        _enum(invariant, f"invariants[{index}]", INVARIANTS, errors)
    missing = REQUIRED_INVARIANTS - set(string_invariants)
    if missing:
        errors.append("Missing required invariants: " + ", ".join(sorted(missing)) + ".")
    return errors


def _recipe(manifest: dict) -> dict:
    return {"world": manifest["world"], "content_pools": manifest["content_pools"]}


def recipe_fingerprint(manifest: dict) -> str:
    canonical = json.dumps(_recipe(manifest), sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _changed_fields(left: Any, right: Any, prefix: str = "") -> list[str]:
    if isinstance(left, dict) and isinstance(right, dict):
        changes: list[str] = []
        for key in sorted(set(left) | set(right)):
            path = f"{prefix}.{key}" if prefix else key
            if key not in left or key not in right:
                changes.append(path)
            else:
                changes.extend(_changed_fields(left[key], right[key], path))
        return changes
    return [] if left == right else [prefix]


def compare_manifests(baseline: Any, candidate: Any) -> dict:
    baseline_errors = validate_manifest(baseline)
    candidate_errors = validate_manifest(candidate)
    report: dict[str, Any] = {
        "tool_version": VERSION,
        "status": "blocked" if baseline_errors or candidate_errors else "compared",
        "baseline_errors": baseline_errors,
        "candidate_errors": candidate_errors,
        "same_declared_recipe": None,
        "changed_recipe_fields": [],
        "baseline_fingerprint": None,
        "candidate_fingerprint": None,
        "runtime_output_verified": False,
    }
    if not baseline_errors and not candidate_errors:
        report["baseline_fingerprint"] = recipe_fingerprint(baseline)
        report["candidate_fingerprint"] = recipe_fingerprint(candidate)
        report["same_declared_recipe"] = report["baseline_fingerprint"] == report["candidate_fingerprint"]
        report["changed_recipe_fields"] = _changed_fields(_recipe(baseline), _recipe(candidate))
    return report


def audit_manifest(manifest: Any) -> dict:
    errors = validate_manifest(manifest)
    world = manifest.get("world", {}) if isinstance(manifest, dict) else {}
    pools = manifest.get("content_pools", []) if isinstance(manifest, dict) else []
    return {
        "schema_version": 1,
        "tool_version": VERSION,
        "project_id": manifest.get("project_id") if isinstance(manifest, dict) else None,
        "status": "blocked" if errors else "ready_for_studio_validation",
        "errors": errors,
        "recipe_fingerprint": recipe_fingerprint(manifest) if not errors else None,
        "world_seed": world.get("seed") if isinstance(world, dict) else None,
        "content_pool_count": len(pools) if isinstance(pools, list) else 0,
        "test_seed_count": len(manifest.get("test_seeds", [])) if isinstance(manifest, dict)
                           and isinstance(manifest.get("test_seeds"), list) else 0,
        "human_review_required": True,
        "warnings": [
            "This audit checks declared manifest metadata only; it does not run the world generator.",
            "A matching recipe fingerprint does not prove runtime terrain, physics, or visual output is identical.",
            "Device budgets are declared targets, not measured memory or frame-time results.",
            "Workspace.StreamingEnabled must be configured in Studio and tested with actual clients.",
            "Gameplay-critical generation and spawn placement must remain server-authoritative.",
        ],
    }


def _pairs_no_duplicates(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str):
    raise ValueError(f"Non-standard JSON constant is not allowed: {value}")


def safe_path(root: Path, relative: str) -> Path:
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Project root must exist and be a directory.")
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ValueError("Path must be project-relative and use forward slashes.")
    candidate = Path(relative)
    if candidate.is_absolute() or not candidate.parts or any(part in {"", ".", ".."} for part in candidate.parts):
        raise ValueError("Absolute paths, empty segments, and traversal are not allowed.")
    current = root
    for part in candidate.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Symlink paths are not allowed.")
    resolved = current.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("Path escapes the project root.")
    return resolved


def load_json(root: Path, relative: str) -> Any:
    path = safe_path(root, relative)
    if not path.is_file():
        raise ValueError(f"Input file does not exist: {relative}")
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES}-byte limit: {relative}")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_pairs_no_duplicates,
                      parse_constant=_reject_constant)


def write_report(root: Path, relative: str, report: dict) -> None:
    path = safe_path(root, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temporary = handle.name
            json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    doctor = sub.add_parser("doctor")
    doctor.add_argument("--root", required=True, type=Path)
    for name in ("validate", "audit"):
        command = sub.add_parser(name)
        command.add_argument("--root", required=True, type=Path)
        command.add_argument("--manifest", required=True)
        if name == "audit":
            command.add_argument("--output", required=True)
    compare = sub.add_parser("compare")
    compare.add_argument("--root", required=True, type=Path)
    compare.add_argument("--baseline", required=True)
    compare.add_argument("--candidate", required=True)
    compare.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        root = args.root.expanduser().resolve()
        if not root.is_dir():
            raise ValueError("Project root must exist and be a directory.")
        if args.command == "doctor":
            print(f"V46 doctor: root={root}; Python={sys.version_info.major}.{sys.version_info.minor}; offline mode.")
            return 0
        if args.command == "compare":
            baseline = load_json(root, args.baseline)
            candidate = load_json(root, args.candidate)
            report = compare_manifests(baseline, candidate)
            write_report(root, args.output, report)
            if report["status"] == "blocked":
                for error in report["baseline_errors"]:
                    print("BASELINE FAIL: " + error)
                for error in report["candidate_errors"]:
                    print("CANDIDATE FAIL: " + error)
                return 1
            print("PASS: declared generation recipe matches." if report["same_declared_recipe"]
                  else "INFO: declared generation recipe changed.")
            print("Runtime output verified: no (Studio validation is separate).")
            return 0
        manifest = load_json(root, args.manifest)
        errors = validate_manifest(manifest)
        if args.command == "validate":
            for error in errors:
                print("FAIL: " + error)
            if errors:
                return 1
            print("PASS: world-generation manifest is structurally valid.")
            return 0
        report = audit_manifest(manifest)
        write_report(root, args.output, report)
        for error in errors:
            print("FAIL: " + error)
        for warning in report["warnings"]:
            print("WARN: " + warning)
        print(f"World manifest audit: {report['status']}.")
        return 1 if errors else 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
