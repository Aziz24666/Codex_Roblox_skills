#!/usr/bin/env python3
"""V50 project reconnaissance, task orchestration, checkpoint, and evidence CLI.

This tool performs bounded, read-only project inspection. It does not edit game
source, execute Luau, launch Roblox Studio, publish places, or authenticate approvals.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

VERSION = "50.0.0"
MAX_FILES = 12000
MAX_SCRIPT_BYTES = 512_000
MAX_TOTAL_SCRIPT_BYTES = 24_000_000
MAX_JSON_BYTES = 2_000_000
IGNORED_DIRS = {
    ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".venv", "venv", "node_modules", "target", "dist", "build", "DerivedDataCache",
    ".idea", ".vscode", "Packages",
}
SCRIPT_SUFFIXES = {".lua", ".luau"}
PROJECT_MARKERS = {
    "default.project.json", "aftman.toml", "rokit.toml", "wally.toml",
    "selene.toml", "stylua.toml", "foreman.toml",
}
SECRET_NAME_PATTERNS = (
    re.compile(r"(^|[._-])\.env($|[._-])", re.I),
    re.compile(r"(credential|secret|private[-_]?key|service[-_]?account)", re.I),
    re.compile(r"\.(pem|p12|pfx|key)$", re.I),
)
SIGNAL_PATTERNS = {
    "remote_events": re.compile(r"\b(RemoteEvent|OnServerEvent|OnClientEvent|FireServer|FireClient)\b"),
    "remote_functions": re.compile(r"\b(RemoteFunction|OnServerInvoke|OnClientInvoke|InvokeServer|InvokeClient)\b"),
    "data_stores": re.compile(r"\b(DataStoreService|GetDataStore|GetOrderedDataStore|UpdateAsync|GetAsync|SetAsync)\b"),
    "teleports": re.compile(r"\b(TeleportService|TeleportAsync|TeleportToPrivateServer|TeleportData)\b"),
    "marketplace": re.compile(r"\b(MarketplaceService|ProcessReceipt|BindReceiptHandler|PromptProductPurchase)\b"),
    "pathfinding": re.compile(r"\b(PathfindingService|CreatePath|ComputeAsync)\b"),
    "npc_ai": re.compile(r"\b(PathfindingService|Humanoid:MoveTo|MoveToFinished|BehaviorTree|StateMachine)\b"),
    "audio": re.compile(r"\b(SoundService|SoundGroup|PlaybackSpeed|RollOffMaxDistance|AudioEmitter|AudioListener)\b"),
    "streaming": re.compile(r"\b(StreamingEnabled|ModelStreamingMode|RequestStreamAroundAsync|StreamingMinRadius)\b"),
    "http": re.compile(r"\b(HttpService|RequestAsync|GetAsync|PostAsync)\b"),
    "dynamic_code": re.compile(r"\b(loadstring|LoadStringEnabled)\b"),
    "receipt_lifecycle": re.compile(r"\b(BindReceiptHandler|ProcessReceipt)\b"),
}
ROUTE_RULES = {
    "persistence": {
        "terms": ("datastore", "data store", "save", "saving", "profile", "persistence", "migration", "player data", "reward grant"),
        "skills": ("roblox-profile-lifecycle-and-session-ownership", "roblox-resilient-data-saving-and-recovery", "roblox-safe-profile-schema-migrations", "roblox-idempotent-rewards-and-receipt-processing"),
    },
    "multiplayer": {
        "terms": ("matchmaking", "party", "parties", "lobby", "teleport", "cross-server", "reconnect", "remote event", "remote function", "network"),
        "skills": ("roblox-skill-based-matchmaking-queue-design", "roblox-party-and-lobby-lifecycle", "roblox-cross-server-matchmaking-coordination", "roblox-teleport-reconnect-and-server-handoff"),
    },
    "economy": {
        "terms": ("economy", "currency", "coins", "shop", "inventory", "crafting", "xp", "experience points", "monetization", "developer product", "game pass"),
        "skills": ("roblox-economy-source-and-sink-architecture", "roblox-deterministic-economy-simulation", "roblox-progression-pacing-and-reward-curves", "roblox-economy-fairness-and-abuse-review"),
    },
    "liveops": {
        "terms": ("liveops", "live ops", "event", "events", "feature flag", "configuration", "remote config", "seasonal"),
        "skills": ("roblox-live-event-lifecycle-and-scheduling", "roblox-experience-config-and-feature-flag-management", "roblox-safe-live-config-rollouts", "roblox-liveops-config-compatibility-and-rollback"),
    },
    "ai": {
        "terms": ("npc", "ai", "artificial intelligence", "behavior tree", "pathfinding", "enemy", "boss", "agent"),
        "skills": ("roblox-npc-state-machine-and-behavior-tree-design", "roblox-npc-navigation-and-pathfinding", "roblox-group-ai-and-coordination", "roblox-performance-aware-game-ai"),
    },
    "characters": {
        "terms": ("character", "rig", "rigging", "r6", "r15", "animation", "avatar", "skin", "cosmetic", "customization"),
        "skills": ("roblox-character-rig-and-avatar-pipeline", "roblox-animation-state-and-transition-systems", "roblox-character-customization-and-cosmetics", "roblox-rig-compatibility-and-validation"),
    },
    "worlds": {
        "terms": ("terrain", "world generation", "procedural", "chunk", "streaming", "map generation", "environment"),
        "skills": ("roblox-deterministic-procedural-world-generation", "roblox-chunk-streaming-and-world-lifecycle", "roblox-device-aware-world-budgets-and-optimization", "roblox-procedural-world-validation-and-reproducibility"),
    },
    "audio": {
        "terms": ("audio", "sound", "music", "sound effect", "spatial audio", "mixing"),
        "skills": ("roblox-spatial-and-environmental-audio", "roblox-adaptive-music-and-sound-effects", "roblox-audio-interaction-and-feedback", "roblox-audio-performance-and-accessibility"),
    },
    "testing": {
        "terms": ("test", "testing", "regression", "studio", "qa", "quality assurance", "bug", "verification", "test harness"),
        "skills": ("roblox-automated-studio-test-architecture", "roblox-multiplayer-and-device-regression-testing", "roblox-test-evidence-and-regression-tracking", "roblox-studio-test-harness-and-result-import"),
    },
    "release": {
        "terms": ("release", "deploy", "deployment", "publish", "rollback", "place version", "compatibility", "ci/cd"),
        "skills": ("roblox-multi-place-release-coordination", "roblox-release-compatibility-and-migration-gates", "roblox-staged-rollout-and-rollback-rehearsals", "roblox-release-evidence-and-operational-handoff"),
    },
    "safety": {
        "terms": ("moderation", "safety", "ugc", "text filtering", "report abuse", "appeal", "trust and safety"),
        "skills": ("roblox-text-filtering-and-ugc-safety", "roblox-moderation-case-and-appeal-workflows", "roblox-player-safety-by-design"),
    },
    "ui": {
        "terms": ("ui", "interface", "hud", "menu", "accessibility", "localization", "onboarding", "tutorial", "mobile"),
        "skills": ("roblox-accessibility-and-inclusive-interaction-v36", "roblox-responsive-ui-and-readability-v36", "roblox-localization-and-rtl-readiness-v36", "roblox-first-session-onboarding-architecture"),
    },
}
V50_SKILLS = (
    "roblox-autonomous-project-reconnaissance-and-health",
    "roblox-task-decomposition-and-skill-routing",
    "roblox-recoverable-implementation-orchestration",
    "roblox-evidence-driven-release-readiness-and-handoff",
)
SECRET_KEYS = {"api_key", "apikey", "access_token", "token", "secret", "password", "credential", "credentials"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def safe_relative(value: Any, label: str, errors: list[str]) -> None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label} must be a non-empty relative path.")
        return
    normalized = value.replace("\\", "/")
    if (
        PurePosixPath(normalized).is_absolute()
        or PureWindowsPath(value).is_absolute()
        or PureWindowsPath(value).drive
        or any(part in {"", ".", ".."} for part in normalized.split("/"))
        or "\x00" in value
    ):
        errors.append(f"{label} must be normalized and must not escape the project root.")


def safe_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("A non-empty relative path is required.")
    normalized = relative.replace("\\", "/")
    if (
        PurePosixPath(normalized).is_absolute()
        or PureWindowsPath(relative).is_absolute()
        or PureWindowsPath(relative).drive
        or any(part in {"", ".", ".."} for part in normalized.split("/"))
        or "\x00" in relative
    ):
        raise ValueError(f"Unsafe relative path: {relative!r}")
    base = root.expanduser().resolve()
    target = (base / Path(*PurePosixPath(normalized).parts)).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"Path escapes selected root: {relative!r}")
    return target


def reject_secrets(value: Any, label: str, errors: list[str]) -> None:
    if isinstance(value, dict):
        normalized_secrets = {re.sub(r"[^a-z0-9]", "", item) for item in SECRET_KEYS}
        for key, child in value.items():
            key_norm = re.sub(r"[^a-z0-9]", "", str(key).lower())
            if key_norm in normalized_secrets:
                errors.append(f"{label}.{key} must not contain credentials; use a protected secret store.")
            reject_secrets(child, f"{label}.{key}", errors)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            reject_secrets(child, f"{label}[{index}]", errors)


def duplicate_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(root: Path, relative: str) -> Any:
    path = safe_path(root, relative)
    if not path.is_file():
        raise ValueError(f"JSON file does not exist: {relative}")
    if path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError(f"JSON file exceeds the {MAX_JSON_BYTES}-byte safety limit: {relative}")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=duplicate_object_pairs)


def write_json(root: Path, relative: str, value: Any) -> None:
    target = safe_path(root, relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=target.parent, prefix=".project-", suffix=".tmp", delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
    finally:
        if temp.exists():
            temp.unlink()


def canonical_fingerprint(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def available_skills(root: Path) -> set[str]:
    names: set[str] = set()
    skills_root = root / ".agents" / "skills"
    if skills_root.is_dir():
        for directory in skills_root.iterdir():
            if directory.is_dir() and (directory / "SKILL.md").is_file():
                names.add(directory.name)
    # Always include V50's own skills when running from the toolkit source tree.
    for name in V50_SKILLS:
        if (root / "v50" / "skills" / name / "SKILL.md").is_file() or (root / ".agents" / "skills" / name / "SKILL.md").is_file():
            names.add(name)
    return names


def _is_secret_filename(name: str) -> bool:
    return any(pattern.search(name) for pattern in SECRET_NAME_PATTERNS)


def _walk_project(root: Path):
    count = 0
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        kept = []
        for name in sorted(dirs):
            candidate = current_path / name
            if name in IGNORED_DIRS:
                continue
            if candidate.is_symlink():
                continue
            if name.startswith(".") and name != ".agents":
                continue
            kept.append(name)
        dirs[:] = kept
        for name in sorted(files):
            path = current_path / name
            if path.is_symlink():
                continue
            yield path
            count += 1
            if count >= MAX_FILES:
                return


def analyze_project(root: Path) -> dict[str, Any]:
    base = root.expanduser().resolve()
    if not base.is_dir():
        raise ValueError(f"Project root is not a directory: {base}")
    extension_counts: Counter[str] = Counter()
    directory_counts: Counter[str] = Counter()
    signals: Counter[str] = Counter()
    project_markers: list[str] = []
    script_samples: list[str] = []
    secret_candidates: list[str] = []
    oversized_scripts: list[str] = []
    malformed_json: list[str] = []
    top_level = sorted(p.name for p in base.iterdir() if p.is_dir() and not p.is_symlink() and p.name not in IGNORED_DIRS)
    files_seen = 0
    bytes_scanned = 0
    luau_files = 0
    total_size = 0
    truncated = False
    ro_proj_valid: bool | None = None
    ro_proj_path: str | None = None
    for path in _walk_project(base):
        if files_seen >= MAX_FILES:
            truncated = True
            break
        files_seen += 1
        relative = path.relative_to(base).as_posix()
        suffix = path.suffix.lower()
        extension_counts[suffix or "[no extension]"] += 1
        total_size += path.stat().st_size
        if relative.count("/") > 0:
            directory_counts[relative.split("/", 1)[0]] += 1
        if path.name in PROJECT_MARKERS:
            project_markers.append(relative)
        if _is_secret_filename(path.name):
            secret_candidates.append(relative)
        if path.name == "default.project.json" and path.stat().st_size <= MAX_JSON_BYTES:
            ro_proj_path = relative
            try:
                content = json.loads(path.read_text(encoding="utf-8"))
                ro_proj_valid = isinstance(content, dict) and isinstance(content.get("tree"), dict)
                if not ro_proj_valid:
                    malformed_json.append(relative + " (expected an object with a tree object)")
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                ro_proj_valid = False
                malformed_json.append(relative + f" ({type(exc).__name__})")
        if suffix in SCRIPT_SUFFIXES:
            luau_files += 1
            size = path.stat().st_size
            if size > MAX_SCRIPT_BYTES:
                oversized_scripts.append(relative)
                continue
            if bytes_scanned + size > MAX_TOTAL_SCRIPT_BYTES:
                truncated = True
                continue
            try:
                source = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            bytes_scanned += size
            script_samples.append(relative)
            for key, pattern in SIGNAL_PATTERNS.items():
                signals[key] += len(pattern.findall(source))
    native_skills = available_skills(base)
    project_files = [
        relative for relative in project_markers
        if Path(relative).name in {"default.project.json", "aftman.toml", "rokit.toml", "wally.toml"}
    ]
    model_files = extension_counts[".rbxl"] + extension_counts[".rbxlx"] + extension_counts[".rbxm"] + extension_counts[".rbxmx"]
    looks_like_roblox = bool(ro_proj_path or model_files or luau_files)
    findings: list[dict[str, str]] = []
    if not looks_like_roblox:
        findings.append({"severity": "warning", "code": "NO_ROBLOX_PROJECT_MARKER", "message": "No Rojo project manifest, Roblox place/model file, or Luau source was detected."})
    if ro_proj_path and ro_proj_valid is False:
        findings.append({"severity": "error", "code": "INVALID_ROJO_PROJECT_JSON", "message": "default.project.json could not be parsed as an object containing a tree object."})
    if not (base / "README.md").is_file():
        findings.append({"severity": "info", "code": "README_MISSING", "message": "No root README.md was found; project setup context may need documenting."})
    for candidate in secret_candidates:
        findings.append({"severity": "warning", "code": "POTENTIAL_SECRET_FILE", "path": candidate, "message": "A filename resembles a credential or private-key file. The file contents were not read."})
    if signals["dynamic_code"]:
        findings.append({"severity": "warning", "code": "DYNAMIC_CODE_SIGNAL", "message": "Dynamic-code API names were detected. Review platform availability, permissions, and security implications."})
    if signals["http"]:
        findings.append({"severity": "info", "code": "HTTP_SERVICE_SIGNAL", "message": "HttpService usage was detected; review endpoint allowlists, secrets, timeouts, and server-side ownership."})
    if signals["data_stores"]:
        findings.append({"severity": "info", "code": "DATASTORE_SIGNAL", "message": "DataStore API names were detected; this scan does not prove safe session ownership, retries, or migration behavior."})
    if signals["remote_events"] or signals["remote_functions"]:
        findings.append({"severity": "info", "code": "REMOTE_BOUNDARY_SIGNAL", "message": "Remote boundary APIs were detected; server-side validation and rate limits need a dedicated review."})
    return {
        "schema_version": 1,
        "tool_version": VERSION,
        "project": {"name": base.name, "root": ".", "looks_like_roblox": looks_like_roblox, "rojo_manifest": ro_proj_path, "rojo_manifest_valid_shape": ro_proj_valid},
        "inventory": {
            "files_seen": files_seen, "total_file_bytes": total_size, "luau_files": luau_files,
            "luau_bytes_read": bytes_scanned, "native_codex_skills_available": len(native_skills),
            "place_and_model_files": model_files, "top_level_directories": top_level,
            "extension_counts": dict(sorted(extension_counts.items())),
            "top_level_file_counts": dict(sorted(directory_counts.items())),
            "project_markers": sorted(project_markers),
        },
        "signals": dict(sorted(signals.items())),
        "script_sample_paths": script_samples[:200],
        "oversized_scripts_not_read": oversized_scripts[:200],
        "potential_secret_files_not_read": secret_candidates[:100],
        "malformed_project_json": malformed_json,
        "findings": findings,
        "scan_limits": {
            "max_files": MAX_FILES, "max_single_script_bytes": MAX_SCRIPT_BYTES,
            "max_total_script_bytes": MAX_TOTAL_SCRIPT_BYTES, "truncated_or_limited": truncated or files_seen >= MAX_FILES,
            "read_only": True, "followed_symlinks": False, "executed_project_code": False,
        },
        "coverage": {
            "inspected_file_count": files_seen, "script_content_scan_complete": not truncated and not oversized_scripts,
            "studio_test_executed": False, "live_game_checked": False, "remote_calls_tested": False,
            "data_store_behavior_verified": False, "deployment_state_verified": False,
        },
    }


def _matching_skill_names(root: Path, category: str) -> list[str]:
    installed = available_skills(root)
    expected = list(ROUTE_RULES.get(category, {}).get("skills", ()))
    selected = [name for name in expected if name in installed]
    return selected


def classify_request(request: str) -> list[str]:
    lowered = request.lower()
    categories = []
    for category, config in ROUTE_RULES.items():
        if any(term in lowered for term in config["terms"]):
            categories.append(category)
    return categories or ["general"]


def create_plan(root: Path, request: str, analysis: dict[str, Any] | None = None) -> dict[str, Any]:
    if not request.strip():
        raise ValueError("The implementation request must not be empty.")
    categories = classify_request(request)
    selected: list[str] = []
    for category in categories:
        for name in _matching_skill_names(root, category):
            if name not in selected:
                selected.append(name)
    for name in V50_SKILLS:
        if name not in selected:
            selected.append(name)
    analysis_fp = canonical_fingerprint(analysis) if analysis is not None else None
    tasks = [
        {
            "task_id": "reconnaissance", "kind": "inspect", "title": "Reconnaissance and architecture map",
            "objective": "Inspect the relevant code, assets, data boundaries, and existing patterns before changing files.",
            "depends_on": [], "suggested_skills": [V50_SKILLS[0]], "affected_areas": ["project structure", "existing architecture"],
            "verification": ["Map relevant files and runtime owners", "Identify dependencies and change impact", "Record unknowns rather than assuming"],
            "status": "planned", "requires_human_review": False,
        },
        {
            "task_id": "decomposition", "kind": "design", "title": "Decompose the request and select workflows",
            "objective": "Turn the requested outcome into bounded changes with explicit interfaces, dependencies, and acceptance criteria.",
            "depends_on": ["reconnaissance"], "suggested_skills": list(dict.fromkeys([V50_SKILLS[1], *selected])),
            "affected_areas": ["feature boundaries", "interfaces", "task dependencies"],
            "verification": ["Review the task graph and scope", "Confirm selected skills apply to the inspected project", "Agree on acceptance criteria"],
            "status": "planned", "requires_human_review": True,
        },
        {
            "task_id": "implementation", "kind": "implement", "title": "Implement in recoverable increments",
            "objective": "Make one bounded change at a time, keep checkpoints, and preserve a recoverable working state.",
            "depends_on": ["decomposition"], "suggested_skills": list(dict.fromkeys([V50_SKILLS[2], *selected])),
            "affected_areas": ["requested feature", "existing dependent systems"],
            "verification": ["Keep changes scoped and reviewable", "Record checkpoint and changed-file evidence", "Do not overwrite user data or secrets"],
            "status": "planned", "requires_human_review": True,
        },
        {
            "task_id": "verification", "kind": "verify", "title": "Verify behavior and collect evidence",
            "objective": "Run the available static, automated, integration, and Studio checks and identify what could not be executed.",
            "depends_on": ["implementation"], "suggested_skills": list(dict.fromkeys([V50_SKILLS[3], *selected])),
            "affected_areas": ["tests", "Roblox Studio", "multiplayer flows", "performance and safety"],
            "verification": ["Run applicable automated tests", "Run Studio and multiplayer checks where available", "Attach immutable logs and test evidence", "Mark unavailable checks as pending"],
            "status": "planned", "requires_human_review": True,
        },
        {
            "task_id": "handoff", "kind": "handoff", "title": "Readiness review and handoff",
            "objective": "Summarize changes, verification evidence, remaining risks, and required human decisions.",
            "depends_on": ["verification"], "suggested_skills": [V50_SKILLS[3]],
            "affected_areas": ["release notes", "operations handoff", "remaining risks"],
            "verification": ["Review the generated readiness report", "Confirm unresolved blockers have owners", "Obtain human approval before publishing or production actions"],
            "status": "planned", "requires_human_review": True,
        },
    ]
    return {
        "schema_version": 1, "tool_version": VERSION, "created_at": utc_now(),
        "project_name": root.expanduser().resolve().name, "request": request.strip(),
        "routing": {"method": "deterministic-keyword-and-installed-skill-match", "categories": categories, "suggested_skills": selected + [name for name in V50_SKILLS if name not in selected]},
        "analysis_fingerprint": analysis_fp, "tasks": tasks,
        "execution_policy": {
            "automatic_code_execution": False, "automatic_file_writes": False,
            "human_review_required_for_scope_and_release": True,
            "checkpoint_journal_required_for_recoverable_execution": True,
        },
    }


def validate_plan(plan: Any, root: Path) -> list[str]:
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["Plan root must be an object."]
    allowed = {"schema_version", "tool_version", "created_at", "project_name", "request", "routing", "analysis_fingerprint", "tasks", "execution_policy"}
    unknown = sorted(set(plan) - allowed)
    if unknown:
        errors.append("Unsupported plan fields: " + ", ".join(unknown) + ".")
    if plan.get("schema_version") != 1 or isinstance(plan.get("schema_version"), bool):
        errors.append("schema_version must be integer 1.")
    if plan.get("tool_version") != VERSION:
        errors.append(f"tool_version must be {VERSION}.")
    if not isinstance(plan.get("request"), str) or not plan.get("request", "").strip():
        errors.append("request must be a non-empty string.")
    if not isinstance(plan.get("project_name"), str) or not plan.get("project_name", "").strip():
        errors.append("project_name must be a non-empty string.")
    reject_secrets(plan, "plan", errors)
    tasks = plan.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errors.append("tasks must be a non-empty array.")
        tasks = []
    elif len(tasks) > 250:
        errors.append("tasks must not exceed 250 entries.")
    ids: set[str] = set()
    dependencies: dict[str, list[str]] = {}
    installed = available_skills(root)
    for index, raw in enumerate(tasks):
        label = f"tasks[{index}]"
        if not isinstance(raw, dict):
            errors.append(f"{label} must be an object.")
            continue
        task_id = raw.get("task_id")
        if not isinstance(task_id, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,47}", task_id):
            errors.append(f"{label}.task_id must be a stable lowercase identifier.")
            task_id = f"<invalid-{index}>"
        if task_id in ids:
            errors.append(f"Duplicate task_id: {task_id}.")
        ids.add(task_id)
        if raw.get("kind") not in {"inspect", "design", "implement", "verify", "handoff", "review"}:
            errors.append(f"{label}.kind is invalid.")
        for field in ("title", "objective"):
            if not isinstance(raw.get(field), str) or not raw.get(field, "").strip():
                errors.append(f"{label}.{field} must be non-empty.")
        deps = raw.get("depends_on")
        if not isinstance(deps, list) or any(not isinstance(x, str) for x in deps):
            errors.append(f"{label}.depends_on must be an array of task IDs.")
            deps = []
        if len(deps) != len(set(deps)):
            errors.append(f"{label}.depends_on must not contain duplicates.")
        if task_id in deps:
            errors.append(f"{label} cannot depend on itself.")
        dependencies[task_id] = deps
        skills = raw.get("suggested_skills")
        if not isinstance(skills, list) or any(not isinstance(x, str) or not x.strip() for x in skills):
            errors.append(f"{label}.suggested_skills must be an array of non-empty skill names.")
        else:
            if len(skills) != len(set(skills)):
                errors.append(f"{label}.suggested_skills must not contain duplicates.")
            for skill in skills:
                if skill not in installed and skill not in V50_SKILLS:
                    errors.append(f"{label} references skill not installed or built into V50: {skill}.")
        for field in ("affected_areas", "verification"):
            value = raw.get(field)
            if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
                errors.append(f"{label}.{field} must be an array of non-empty strings.")
        if raw.get("status") != "planned":
            errors.append(f"{label}.status must be planned in a new orchestration plan.")
        if not isinstance(raw.get("requires_human_review"), bool):
            errors.append(f"{label}.requires_human_review must be boolean.")
    for task_id, deps in dependencies.items():
        for dep in deps:
            if dep not in ids:
                errors.append(f"Task {task_id!r} depends on unknown task {dep!r}.")
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(task_id: str) -> None:
        if task_id in visiting:
            errors.append(f"Task dependency cycle detected at {task_id!r}.")
            return
        if task_id in visited:
            return
        visiting.add(task_id)
        for dep in dependencies.get(task_id, []):
            if dep in dependencies:
                visit(dep)
        visiting.remove(task_id)
        visited.add(task_id)

    for task_id in dependencies:
        visit(task_id)
    policy = plan.get("execution_policy")
    if not isinstance(policy, dict):
        errors.append("execution_policy must be an object.")
    else:
        for field in ("automatic_code_execution", "automatic_file_writes"):
            if policy.get(field) is not False:
                errors.append(f"execution_policy.{field} must be false for the offline planner.")
        if policy.get("human_review_required_for_scope_and_release") is not True:
            errors.append("Human review must be required for scope and release.")
        if policy.get("checkpoint_journal_required_for_recoverable_execution") is not True:
            errors.append("A checkpoint journal must be required.")
    routing = plan.get("routing")
    if not isinstance(routing, dict) or routing.get("method") != "deterministic-keyword-and-installed-skill-match":
        errors.append("routing.method must identify the deterministic skill-routing method.")
    return sorted(set(errors))


def _plan_fingerprint(plan: dict[str, Any]) -> str:
    return canonical_fingerprint({key: value for key, value in plan.items() if key != "created_at"})


def _load_journal(root: Path, relative: str, fingerprint: str) -> dict[str, Any]:
    target = safe_path(root, relative)
    if not target.exists():
        return {"schema_version": 1, "plan_fingerprint": fingerprint, "events": []}
    journal = load_json(root, relative)
    if not isinstance(journal, dict) or journal.get("schema_version") != 1 or not isinstance(journal.get("events"), list):
        raise ValueError("Checkpoint journal has an invalid shape.")
    if journal.get("plan_fingerprint") != fingerprint:
        raise ValueError("Checkpoint journal belongs to a different plan fingerprint.")
    seen: set[str] = set()
    for event in journal["events"]:
        if not isinstance(event, dict) or not isinstance(event.get("event_id"), str):
            raise ValueError("Checkpoint journal contains a malformed event.")
        if event["event_id"] in seen:
            raise ValueError("Checkpoint journal contains duplicate event IDs.")
        seen.add(event["event_id"])
        if not isinstance(event.get("task_id"), str) or event.get("status") not in {"in_progress", "completed", "blocked", "pending", "skipped"}:
            raise ValueError("Checkpoint journal contains an invalid task ID or status.")
        if not isinstance(event.get("note"), str) or not isinstance(event.get("evidence"), list):
            raise ValueError("Checkpoint journal contains invalid note/evidence fields.")
        if not isinstance(event.get("recorded_at"), str):
            raise ValueError("Checkpoint journal event is missing recorded_at.")
        for evidence_path in event["evidence"]:
            if not isinstance(evidence_path, str):
                raise ValueError("Checkpoint journal evidence paths must be strings.")
            safe_path(root, evidence_path)
    return journal


def _latest_states(events: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    states: dict[str, dict[str, Any]] = {}
    for event in events:
        states[event["task_id"]] = event
    return states


def record_checkpoint(root: Path, plan: dict[str, Any], journal_path: str, task_id: str, status: str, note: str, evidence: list[str], event_id: str | None = None) -> dict[str, Any]:
    plan_errors = validate_plan(plan, root)
    if plan_errors:
        raise ValueError("Plan is invalid: " + "; ".join(plan_errors))
    task_by_id = {task["task_id"]: task for task in plan["tasks"]}
    if task_id not in task_by_id:
        raise ValueError(f"Unknown task ID: {task_id}")
    if status not in {"in_progress", "completed", "blocked", "pending", "skipped"}:
        raise ValueError("status must be in_progress, completed, blocked, pending, or skipped.")
    fp = _plan_fingerprint(plan)
    journal = _load_journal(root, journal_path, fp)
    latest = _latest_states(journal["events"])
    task = task_by_id[task_id]
    previous_status = latest.get(task_id, {}).get("status", "planned")
    transitions = {
        "planned": {"in_progress", "blocked", "skipped"},
        "in_progress": {"in_progress", "completed", "blocked", "pending"},
        "blocked": {"in_progress", "pending"},
        "pending": {"in_progress", "blocked"},
        "completed": set(), "skipped": set(),
    }
    if status not in transitions.get(previous_status, set()):
        raise ValueError(f"Invalid checkpoint transition for {task_id}: {previous_status} -> {status}.")
    if status in {"in_progress", "completed"}:
        incomplete = [dep for dep in task["depends_on"] if latest.get(dep, {}).get("status") != "completed"]
        if incomplete:
            raise ValueError("Task dependencies must be completed first: " + ", ".join(incomplete))
    resolved_evidence = []
    for item in evidence:
        target = safe_path(root, item)
        if not target.is_file():
            raise ValueError(f"Evidence file does not exist: {item}")
        resolved_evidence.append(item.replace("\\", "/"))
    if status == "completed" and not resolved_evidence:
        raise ValueError("A completed task requires at least one existing evidence file.")
    identifier = event_id or str(uuid.uuid4())
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{7,127}", identifier):
        raise ValueError("event_id must be 8-128 safe identifier characters.")
    event = {
        "event_id": identifier, "task_id": task_id, "status": status,
        "note": note, "evidence": resolved_evidence, "recorded_at": utc_now(),
    }
    for existing in journal["events"]:
        if existing["event_id"] == identifier:
            comparable = {key: existing.get(key) for key in ("task_id", "status", "note", "evidence")}
            candidate = {key: event[key] for key in ("task_id", "status", "note", "evidence")}
            if comparable == candidate:
                return {"recorded": False, "duplicate": True, "event": existing}
            raise ValueError("event_id already exists with different checkpoint data.")
    journal["events"].append(event)
    write_json(root, journal_path, journal)
    return {"recorded": True, "duplicate": False, "event": event}


def build_report(root: Path, plan: dict[str, Any], journal_path: str | None) -> dict[str, Any]:
    errors = validate_plan(plan, root)
    fp = _plan_fingerprint(plan) if isinstance(plan, dict) else ""
    journal: dict[str, Any] = {"events": []}
    if journal_path and not errors:
        journal = _load_journal(root, journal_path, fp)
    latest = _latest_states(journal.get("events", []))
    known_task_ids = {task.get("task_id") for task in plan.get("tasks", []) if isinstance(task, dict)}
    for event in journal.get("events", []):
        if event.get("task_id") not in known_task_ids:
            errors.append(f"Checkpoint journal references unknown task: {event.get('task_id')!r}.")
    task_rows = []
    evidence_missing = []
    for task in plan.get("tasks", []) if isinstance(plan, dict) else []:
        event = latest.get(task.get("task_id"), {})
        state = event.get("status", "planned")
        refs = event.get("evidence", [])
        missing_refs = [ref for ref in refs if not safe_path(root, ref).is_file()]
        evidence_missing.extend({"task_id": task.get("task_id"), "path": ref} for ref in missing_refs)
        task_rows.append({
            "task_id": task.get("task_id"), "title": task.get("title"),
            "status": state, "evidence": refs, "missing_evidence": missing_refs,
            "last_checkpoint": event.get("recorded_at"),
            "requires_human_review": task.get("requires_human_review", True),
        })
    counts = Counter(row["status"] for row in task_rows)
    blocked = counts["blocked"] > 0
    all_completed = bool(task_rows) and counts["completed"] == len(task_rows)
    skipped = counts["skipped"] > 0
    if errors or blocked or skipped or evidence_missing:
        status = "blocked"
    elif not all_completed:
        status = "in_progress" if counts["in_progress"] or counts["completed"] or counts["pending"] else "not_started"
    else:
        status = "ready_for_human_release_review"
    return {
        "schema_version": 1, "tool_version": VERSION, "status": status,
        "plan_fingerprint": fp, "plan_valid": not errors, "validation_errors": errors,
        "task_counts": dict(sorted(counts.items())), "tasks": task_rows,
        "pending_tasks": [row["task_id"] for row in task_rows if row["status"] in {"planned", "pending", "in_progress"}],
        "blocked_tasks": [row["task_id"] for row in task_rows if row["status"] == "blocked"],
        "skipped_tasks": [row["task_id"] for row in task_rows if row["status"] == "skipped"],
        "missing_evidence": evidence_missing,
        "human_review_required": any(row["requires_human_review"] for row in task_rows),
        "external_verification": {
            "luau_executed": False, "roblox_studio_launched": False,
            "studio_tests_executed": False, "live_multiplayer_tested": False,
            "production_traffic_verified": False, "place_published": False,
            "human_approval_authenticated": False,
        },
        "limitations": [
            "Project reconnaissance is bounded and static; heuristics can miss dynamic dependencies and runtime behavior.",
            "Skill routing is deterministic keyword matching against installed skill names, not an AI judgment or proof a skill was applied.",
            "Checkpoint events record human/tool-reported progress; they do not execute code or independently verify test claims.",
            "ready_for_human_release_review is not permission to publish and does not prove Roblox Studio or live-game testing.",
        ],
    }


def command_doctor(args: argparse.Namespace) -> int:
    project_root = args.root.expanduser().resolve()
    if not project_root.is_dir():
        print(f"FAIL: project root is not a directory: {project_root}")
        return 1
    script = Path(__file__).resolve()
    toolkit_root = script.parents[1]
    if not (toolkit_root / "VERSION").is_file() and (toolkit_root / "v50" / "VERSION").is_file():
        toolkit_root = toolkit_root / "v50"
    required = ("VERSION", "tools/project.py", "schemas/orchestration-plan.schema.json", "tests/test_project.py")
    missing = [path for path in required if not (toolkit_root / path).is_file()]
    if missing:
        print("FAIL: missing V50 toolkit files: " + ", ".join(missing))
        return 1
    version = (toolkit_root / "VERSION").read_text(encoding="utf-8").strip()
    if version != VERSION:
        print(f"FAIL: expected V50 {VERSION}, found {version!r}")
        return 1
    print(f"PASS: V50 {VERSION}; project={project_root}; Python={sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    return 0


def command_analyze(args: argparse.Namespace) -> int:
    report = analyze_project(args.root)
    if args.output:
        write_json(args.root, args.output, report)
        print(f"Project analysis written to {args.output}; {report['inventory']['files_seen']} files inspected.")
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def command_plan(args: argparse.Namespace) -> int:
    analysis = load_json(args.root, args.analysis) if args.analysis else analyze_project(args.root)
    plan = create_plan(args.root, args.request, analysis)
    errors = validate_plan(plan, args.root)
    if errors:
        for error in errors:
            print("FAIL: " + error)
        return 1
    write_json(args.root, args.output, plan)
    print(f"PASS: orchestration plan written to {args.output}; {len(plan['tasks'])} tasks, {len(plan['routing']['suggested_skills'])} suggested skills.")
    return 0


def command_validate(args: argparse.Namespace) -> int:
    plan = load_json(args.root, args.plan)
    errors = validate_plan(plan, args.root)
    if errors:
        for error in errors:
            print("FAIL: " + error)
        return 1
    print(f"PASS: valid task graph with {len(plan['tasks'])} tasks.")
    return 0


def command_checkpoint(args: argparse.Namespace) -> int:
    plan = load_json(args.root, args.plan)
    result = record_checkpoint(args.root, plan, args.journal, args.task, args.status, args.note, args.evidence, args.event_id)
    event = result["event"]
    action = "already recorded" if result["duplicate"] else "recorded"
    print(f"PASS: checkpoint {action}: {event['task_id']} -> {event['status']} ({event['event_id']}).")
    return 0


def command_report(args: argparse.Namespace) -> int:
    plan = load_json(args.root, args.plan)
    report = build_report(args.root, plan, args.journal)
    write_json(args.root, args.output, report)
    print(f"{report['status']}: report written to {args.output}")
    return 1 if report["validation_errors"] else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, function, help_text in (
        ("doctor", command_doctor, "check V50 tools and runtime"),
        ("analyze", command_analyze, "inspect project structure and static Luau signals"),
        ("plan", command_plan, "create a deterministic skill-routed task graph"),
        ("validate", command_validate, "validate task graph, skills, and dependencies"),
        ("checkpoint", command_checkpoint, "record a resumable task checkpoint with evidence"),
        ("report", command_report, "summarize progress, blockers, and evidence readiness"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("--root", required=True, type=Path)
        if name == "analyze":
            command.add_argument("--output")
        elif name == "plan":
            command.add_argument("--request", required=True)
            command.add_argument("--analysis")
            command.add_argument("--output", required=True)
        elif name == "validate":
            command.add_argument("--plan", required=True)
        elif name == "checkpoint":
            command.add_argument("--plan", required=True)
            command.add_argument("--journal", required=True)
            command.add_argument("--task", required=True)
            command.add_argument("--status", required=True)
            command.add_argument("--note", default="")
            command.add_argument("--evidence", action="append", default=[])
            command.add_argument("--event-id")
        elif name == "report":
            command.add_argument("--plan", required=True)
            command.add_argument("--journal")
            command.add_argument("--output", required=True)
        command.set_defaults(func=function)
    args = parser.parse_args()
    try:
        return args.func(args)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
