#!/usr/bin/env python3
"""Offline validator and comparison tool for Roblox V47 onboarding plans."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path, PureWindowsPath
from typing import Any

VERSION = "47.0.0"
MAX_INPUT_BYTES = 2 * 1024 * 1024
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
INPUTS = {"touch", "gamepad", "keyboard_mouse"}
GUIDE_MODES = {"contextual", "coachmark", "practice", "freeplay"}
TOP_FIELDS = {
    "schema_version", "project_id", "display_name", "primary_outcome",
    "target_first_session_seconds", "supported_inputs", "steps", "player_agency",
    "accessibility", "persistence", "analytics", "test_plan",
}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _string(value: Any, minimum: int, maximum: int) -> bool:
    return isinstance(value, str) and minimum <= len(value.strip()) <= maximum


def _slug(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 64 and bool(SLUG.fullmatch(value))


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


def _must_be_true(value: Any, label: str, errors: list[str]) -> None:
    if value is not True:
        errors.append(f"{label} must be true.")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"Non-standard JSON constant is not allowed: {value}")


def safe_path(root: Path, relative: str) -> Path:
    root = root.expanduser().resolve()
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("Path must be a non-empty relative path.")
    if "\\" in relative:
        raise ValueError("Windows-style path separators are not accepted.")
    candidate_part = Path(relative)
    windows_part = PureWindowsPath(relative)
    if candidate_part.is_absolute() or windows_part.is_absolute() or windows_part.drive:
        raise ValueError("Absolute paths are not accepted.")
    if any(part in {"", ".", ".."} for part in candidate_part.parts):
        raise ValueError("Path traversal or empty path components are not accepted.")
    candidate = root / candidate_part
    current = root
    for part in candidate_part.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Symlink paths are not accepted.")
    resolved = candidate.resolve(strict=False)
    if not resolved.is_relative_to(root):
        raise ValueError("Path escapes the project root.")
    return resolved


def load_json(root: Path, relative: str) -> Any:
    path = safe_path(root, relative)
    if not path.is_file():
        raise ValueError(f"Input file does not exist: {relative}")
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES}-byte size limit: {relative}")
    raw = path.read_bytes()
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=_reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid UTF-8 JSON in {relative}: {exc}") from exc


def validate_plan(plan: Any) -> list[str]:
    errors: list[str] = []
    top = _object(plan, "plan", TOP_FIELDS, TOP_FIELDS, errors)
    if not top:
        return errors
    if not _is_int(top.get("schema_version")) or top.get("schema_version") != 1:
        errors.append("schema_version must be integer 1 (boolean is not accepted).")
    if not _slug(top.get("project_id")):
        errors.append("project_id must be a lowercase stable ID.")
    if not _string(top.get("display_name"), 1, 80):
        errors.append("display_name must contain 1-80 characters.")
    if not _string(top.get("primary_outcome"), 5, 180):
        errors.append("primary_outcome must contain 5-180 characters.")
    _integer(top.get("target_first_session_seconds"),
             "target_first_session_seconds", 60, 900, errors)

    supported = top.get("supported_inputs")
    if not isinstance(supported, list) or not 2 <= len(supported) <= 3:
        errors.append("supported_inputs must contain 2-3 supported input types.")
        supported = []
    input_set: set[str] = set()
    for index, value in enumerate(supported):
        if not isinstance(value, str) or value not in INPUTS:
            errors.append(f"supported_inputs[{index}] must be one of: {', '.join(sorted(INPUTS))}.")
        elif value in input_set:
            errors.append(f"Duplicate supported input: {value}.")
        else:
            input_set.add(value)

    step_fields = {
        "step_id", "sequence", "analytics_step", "title", "objective", "guide_mode",
        "completion_signal", "server_verified", "skip_allowed", "replay_allowed",
        "estimated_seconds", "input_hints",
    }
    steps = top.get("steps")
    if not isinstance(steps, list) or not 3 <= len(steps) <= 12:
        errors.append("steps must contain 3-12 milestones.")
        steps = []
    step_ids: set[str] = set()
    signals: set[str] = set()
    for index, item in enumerate(steps):
        label = f"steps[{index}]"
        step = _object(item, label, step_fields, step_fields, errors)
        if not step:
            continue
        expected = index + 1
        step_id = step.get("step_id")
        if not _slug(step_id):
            errors.append(f"{label}.step_id must be a lowercase stable ID.")
        elif step_id in step_ids:
            errors.append(f"Duplicate step ID: {step_id}.")
        else:
            step_ids.add(step_id)
        _integer(step.get("sequence"), f"{label}.sequence", 1, 12, errors)
        if _is_int(step.get("sequence")) and step.get("sequence") != expected:
            errors.append(f"{label}.sequence must be contiguous and equal {expected}.")
        _integer(step.get("analytics_step"), f"{label}.analytics_step", 1, 100, errors)
        if _is_int(step.get("analytics_step")) and step.get("analytics_step") != expected:
            errors.append(f"{label}.analytics_step must be contiguous and equal {expected}.")
        if not _string(step.get("title"), 1, 80):
            errors.append(f"{label}.title must contain 1-80 characters.")
        if not _string(step.get("objective"), 5, 180):
            errors.append(f"{label}.objective must contain 5-180 characters.")
        if step.get("guide_mode") not in GUIDE_MODES:
            errors.append(f"{label}.guide_mode must be one of: {', '.join(sorted(GUIDE_MODES))}.")
        signal = step.get("completion_signal")
        if not _slug(signal):
            errors.append(f"{label}.completion_signal must be a lowercase stable ID.")
        elif signal in signals:
            errors.append(f"Duplicate completion signal: {signal}.")
        else:
            signals.add(signal)
        _must_be_true(step.get("server_verified"), f"{label}.server_verified", errors)
        _must_be_true(step.get("skip_allowed"), f"{label}.skip_allowed", errors)
        _must_be_true(step.get("replay_allowed"), f"{label}.replay_allowed", errors)
        _integer(step.get("estimated_seconds"), f"{label}.estimated_seconds", 5, 180, errors)

        hints = step.get("input_hints")
        if not isinstance(hints, dict):
            errors.append(f"{label}.input_hints must be an object.")
        else:
            missing_hints = input_set - set(hints)
            extra_hints = set(hints) - input_set
            if missing_hints:
                errors.append(f"{label}.input_hints is missing supported input(s): {', '.join(sorted(missing_hints))}.")
            if extra_hints:
                errors.append(f"{label}.input_hints contains unsupported input(s): {', '.join(sorted(extra_hints))}.")
            for input_name, hint in hints.items():
                if input_name in INPUTS and not _string(hint, 1, 100):
                    errors.append(f"{label}.input_hints.{input_name} must contain 1-100 characters.")

    def validate_required_flags(section: str, required: set[str]) -> None:
        obj = _object(top.get(section), section, required, required, errors)
        for key in sorted(required):
            _must_be_true(obj.get(key), f"{section}.{key}", errors)

    validate_required_flags("player_agency", {
        "tutorial_skip_available", "tutorial_replay_available",
        "guidance_never_locks_core_gameplay",
    })
    validate_required_flags("accessibility", {
        "non_color_only_signals", "captions_for_spoken_guidance",
        "reduced_motion_option", "adjustable_text_size_option",
        "hints_follow_preferred_input",
    })
    validate_required_flags("persistence", {
        "server_authoritative", "save_verified_milestones",
        "resume_after_rejoin", "replay_completed_guidance",
    })

    analytics_fields = {
        "method", "server_only", "published_experience_required",
        "log_only_verified_milestones", "skip_is_not_completion",
        "stable_contiguous_steps", "custom_fields_enabled", "no_personal_data",
    }
    analytics = _object(top.get("analytics"), "analytics", analytics_fields,
                        analytics_fields, errors)
    if analytics.get("method") != "AnalyticsService:LogOnboardingFunnelStepEvent":
        errors.append("analytics.method must be AnalyticsService:LogOnboardingFunnelStepEvent.")
    for key in analytics_fields - {"method", "custom_fields_enabled"}:
        _must_be_true(analytics.get(key), f"analytics.{key}", errors)
    if analytics.get("custom_fields_enabled") is not False:
        errors.append("analytics.custom_fields_enabled must be false by default.")

    test_fields = {
        "new_player_sessions", "touch_test", "gamepad_test", "keyboard_mouse_test",
        "small_screen_test", "skip_replay_test", "rejoin_resume_test",
        "reduced_motion_test", "published_analytics_check",
    }
    tests = _object(top.get("test_plan"), "test_plan", test_fields, test_fields, errors)
    _integer(tests.get("new_player_sessions"), "test_plan.new_player_sessions", 3, 50, errors)
    test_key_by_input = {
        "touch": "touch_test", "gamepad": "gamepad_test",
        "keyboard_mouse": "keyboard_mouse_test",
    }
    for input_name, key in test_key_by_input.items():
        expected = input_name in input_set
        if tests.get(key) is not expected:
            errors.append(f"test_plan.{key} must be {str(expected).lower()} to match supported_inputs.")
    for key in {
        "small_screen_test", "skip_replay_test", "rejoin_resume_test",
        "reduced_motion_test", "published_analytics_check",
    }:
        _must_be_true(tests.get(key), f"test_plan.{key}", errors)

    return errors


def _contract(plan: dict) -> dict:
    return {key: value for key, value in plan.items() if key != "test_plan"}


def plan_fingerprint(plan: dict) -> str:
    canonical = json.dumps(_contract(plan), sort_keys=True, separators=(",", ":"),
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
    if isinstance(left, list) and isinstance(right, list):
        changes = []
        for index in range(max(len(left), len(right))):
            path = f"{prefix}[{index}]"
            if index >= len(left) or index >= len(right):
                changes.append(path)
            else:
                changes.extend(_changed_fields(left[index], right[index], path))
        return changes
    return [] if left == right else [prefix]


def compare_plans(baseline: Any, candidate: Any) -> dict:
    left_errors = validate_plan(baseline)
    right_errors = validate_plan(candidate)
    report: dict[str, Any] = {
        "tool_version": VERSION,
        "status": "blocked" if left_errors or right_errors else "compared",
        "baseline_errors": left_errors,
        "candidate_errors": right_errors,
        "same_declared_plan": None,
        "changed_fields": [],
        "baseline_fingerprint": None,
        "candidate_fingerprint": None,
        "runtime_behavior_verified": False,
    }
    if not left_errors and not right_errors:
        report["baseline_fingerprint"] = plan_fingerprint(baseline)
        report["candidate_fingerprint"] = plan_fingerprint(candidate)
        report["same_declared_plan"] = (
            report["baseline_fingerprint"] == report["candidate_fingerprint"]
        )
        report["changed_fields"] = _changed_fields(
            _contract(baseline), _contract(candidate)
        )
    return report


def audit_plan(plan: Any) -> dict:
    errors = validate_plan(plan)
    steps = plan.get("steps", []) if isinstance(plan, dict) else []
    inputs = plan.get("supported_inputs", []) if isinstance(plan, dict) else []
    return {
        "tool_version": VERSION,
        "status": "blocked" if errors else "ready_for_studio_review",
        "valid": not errors,
        "project_id": plan.get("project_id") if isinstance(plan, dict) else None,
        "declared_step_count": len(steps) if isinstance(steps, list) else 0,
        "supported_inputs": inputs if isinstance(inputs, list) else [],
        "errors": errors,
        "runtime_ui_verified": False,
        "player_persistence_verified": False,
        "analytics_delivery_verified": False,
        "retention_verified": False,
        "required_follow_up": [
            "Run new-player playtests in Roblox Studio and on each supported device family.",
            "Verify reconnect, skip, replay, preferred-input switching, and accessibility behavior.",
            "Verify AnalyticsService delivery in a published test experience and Creator Hub; Studio cannot send funnel events.",
            "Review aggregate player outcomes with human judgment before changing the onboarding flow.",
        ],
    }


def write_report(root: Path, relative: str, report: dict) -> Path:
    target = safe_path(root, relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.is_symlink():
        raise ValueError("Report target must not be a symlink.")
    data = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=target.parent,
            prefix=target.name + ".", suffix=".tmp", delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, target)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
    return target


def _load_arg(root: Path, relative: str) -> Any:
    return load_json(root, relative)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="Check runtime and project root.")
    doctor.add_argument("--root", required=True, type=Path)

    validate = sub.add_parser("validate", help="Validate an onboarding plan.")
    validate.add_argument("--root", required=True, type=Path)
    validate.add_argument("--plan", required=True)

    audit = sub.add_parser("audit", help="Write a structured onboarding audit.")
    audit.add_argument("--root", required=True, type=Path)
    audit.add_argument("--plan", required=True)
    audit.add_argument("--output", required=True)

    compare = sub.add_parser("compare", help="Compare two valid onboarding plans.")
    compare.add_argument("--root", required=True, type=Path)
    compare.add_argument("--baseline", required=True)
    compare.add_argument("--candidate", required=True)
    compare.add_argument("--output", required=True)

    args = parser.parse_args()
    root = args.root.expanduser().resolve()
    if args.command == "doctor":
        if not root.is_dir():
            print(f"ERROR: project root does not exist: {root}")
            return 1
        print(f"V47 {VERSION} | Python {sys.version.split()[0]} | project root OK: {root}")
        return 0

    try:
        if args.command == "validate":
            plan = _load_arg(root, args.plan)
            errors = validate_plan(plan)
            if errors:
                for error in errors:
                    print("FAIL: " + error)
                return 1
            print("PASS: onboarding plan declarations are internally consistent.")
            return 0

        if args.command == "audit":
            plan = _load_arg(root, args.plan)
            report = audit_plan(plan)
            write_report(root, args.output, report)
            if report["errors"]:
                for error in report["errors"]:
                    print("FAIL: " + error)
                return 1
            print("PASS: onboarding plan is ready for Studio and published-experience review.")
            print("NOTE: runtime UI, persistence, analytics delivery, and retention are not verified.")
            return 0

        if args.command == "compare":
            baseline = _load_arg(root, args.baseline)
            candidate = _load_arg(root, args.candidate)
            report = compare_plans(baseline, candidate)
            write_report(root, args.output, report)
            if report["status"] == "blocked":
                for error in report["baseline_errors"]:
                    print("BASELINE: " + error)
                for error in report["candidate_errors"]:
                    print("CANDIDATE: " + error)
                return 1
            print("PASS: plans compared.")
            print("Same declared plan: " + str(report["same_declared_plan"]).lower())
            if report["changed_fields"]:
                print("Changed fields: " + ", ".join(report["changed_fields"]))
            return 0
    except (OSError, ValueError) as exc:
        print("ERROR: " + str(exc))
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
