#!/usr/bin/env python3
"""V51 toolkit/project separation, skill registry, safe installer, and dynamic planner.

The default operations are local and read-only. The explicit hydrate command may
fetch the pinned public V50 release archive; it verifies its SHA-256 before use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

VERSION = "51.0.0"
EXPECTED_SKILLS = 304
BASELINE_URL = "https://github.com/Aziz24666/Codex_Roblox_skills/releases/download/v50.0.0/roblox-codex-game-studio-kit-v50.zip"
BASELINE_SHA256 = "58484b8e2f5ec8885e46073660d2a06de327d6ac57ccfbf286a5c758bd9268ec"
BASELINE_ARCHIVE_LIMIT = 32 * 1024 * 1024
SKILL_FILE_LIMIT = 1024 * 1024
SKILL_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,95}$")
FRONT_NAME = re.compile(r"^name:\s*['\"]?([a-z0-9][a-z0-9-]{0,95})['\"]?\s*$", re.I)
FRONT_DESCRIPTION = re.compile(r"^description:\s*(.*?)\s*$", re.I)
VERSION_DIR = re.compile(r"^v(\d+)$")
CONFIG_NAME = "roblox-codex.json"
MANIFEST_RELATIVE = ".roblox-codex/install-manifest.json"
DEFAULT_SKILLS_DIR = ".agents/skills"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def safe_project_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("A non-empty relative project path is required.")
    normalized = relative.replace("\\", "/")
    if (
        PurePosixPath(normalized).is_absolute()
        or PureWindowsPath(relative).is_absolute()
        or PureWindowsPath(relative).drive
        or any(part in {"", ".", ".."} for part in normalized.split("/"))
        or "\x00" in relative
    ):
        raise ValueError(f"Unsafe project-relative path: {relative!r}")
    base = root.expanduser().resolve()
    cursor = base
    for part in PurePosixPath(normalized).parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError(f"Refusing to follow a symlinked project path: {relative!r}")
    target = (base / Path(*PurePosixPath(normalized).parts)).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"Project path escapes project root: {relative!r}")
    return target


def parse_skill(path: Path, toolkit_root: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) > SKILL_FILE_LIMIT:
        raise ValueError(f"Skill file exceeds {SKILL_FILE_LIMIT} bytes: {path}")
    content = raw.decode("utf-8")
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"Missing YAML front matter: {path}")
    closing = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if closing is None:
        raise ValueError(f"Unterminated YAML front matter: {path}")
    name = description = None
    for line in lines[1:closing]:
        if name is None:
            match = FRONT_NAME.match(line.strip())
            if match:
                name = match.group(1)
        if description is None:
            match = FRONT_DESCRIPTION.match(line.strip())
            if match:
                description = match.group(1).strip().strip("'\"")
    if not name or not SKILL_NAME.fullmatch(name):
        raise ValueError(f"Invalid or missing skill name metadata: {path}")
    if not description:
        raise ValueError(f"Missing skill description metadata: {path}")
    relative = path.resolve().relative_to(toolkit_root.resolve()).as_posix()
    version = None
    for parent in path.parents:
        match = VERSION_DIR.match(parent.name)
        if match:
            version = int(match.group(1))
            break
    folder_alias_match = re.fullmatch(re.escape(name) + r"-v(\d+)", path.parent.name)
    folder_name_alias = path.parent.name != name
    if folder_name_alias:
        if folder_alias_match is None:
            raise ValueError(f"Skill folder {path.parent.name!r} does not match metadata name {name!r} or a recognized version-suffixed alias.")
        alias_version = int(folder_alias_match.group(1))
        if version is not None and version != alias_version:
            raise ValueError(f"Skill folder version suffix v{alias_version} conflicts with source directory version v{version}: {path}")
        if version is None:
            version = alias_version
    if relative.startswith(".agents/skills/"):
        source_kind = "installed"
        priority = 100_000
    elif "/codex-skills/" in relative:
        source_kind = "version-source"
        priority = version or 0
    elif "/skills/" in relative:
        source_kind = "version-source"
        priority = version or 0
    else:
        source_kind = "toolkit-source"
        priority = version or 0
    return {
        "name": name,
        "description": description,
        "source_path": relative,
        "install_path": f"{DEFAULT_SKILLS_DIR}/{name}/SKILL.md",
        "sha256": sha256_bytes(raw),
        "source_kind": source_kind,
        "source_version": version,
        "folder_name_alias": folder_name_alias,
        "_priority": priority,
    }


def skill_candidates(toolkit_root: Path) -> list[Path]:
    root = toolkit_root.expanduser().resolve()
    candidates: set[Path] = set()
    patterns = (
        ".agents/skills/*/SKILL.md",
        "skills/*/SKILL.md",
        "v*/skills/*/SKILL.md",
        "v*/codex-skills/*/SKILL.md",
    )
    for pattern in patterns:
        for path in root.glob(pattern):
            try:
                relative = path.relative_to(root)
            except ValueError:
                continue
            cursor = root
            symlinked = False
            for part in relative.parts:
                cursor = cursor / part
                if cursor.is_symlink():
                    symlinked = True
                    break
            if not symlinked and path.is_file():
                candidates.add(path.resolve())
    return sorted(candidates, key=lambda p: p.as_posix().casefold())


def build_registry(toolkit_root: Path, expected_count: int = EXPECTED_SKILLS) -> dict[str, Any]:
    root = toolkit_root.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Toolkit root is not a directory: {root}")
    issues: list[str] = []
    grouped: dict[str, list[dict[str, Any]]] = {}
    for path in skill_candidates(root):
        try:
            item = parse_skill(path, root)
        except (OSError, UnicodeError, ValueError) as exc:
            issues.append(str(exc))
            continue
        grouped.setdefault(item["name"], []).append(item)
    records: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for name, options in sorted(grouped.items()):
        options.sort(key=lambda x: (x["_priority"], x["source_path"]), reverse=True)
        selected = options[0]
        alternates = []
        for alternative in options[1:]:
            alternates.append({"source_path": alternative["source_path"], "sha256": alternative["sha256"]})
            if alternative["sha256"] != selected["sha256"]:
                conflicts.append({"name": name, "selected": selected["source_path"], "shadowed": alternative["source_path"], "reason": "different-content-source"})
        record = {key: value for key, value in selected.items() if not key.startswith("_")}
        record["alternate_sources"] = alternates
        records.append(record)
    complete = len(records) == expected_count and not issues
    return {
        "schema_version": 1,
        "registry_version": VERSION,
        "toolkit_root": str(root),
        "expected_skill_count": expected_count,
        "skill_count": len(records),
        "complete": complete,
        "status": "complete" if complete else "partial",
        "skills": records,
        "source_conflicts": conflicts,
        "issues": issues,
        "discovery_roots": [".agents/skills", "skills", "v*/skills", "v*/codex-skills"],
    }


def load_config(project_root: Path) -> dict[str, Any]:
    path = project_root / CONFIG_NAME
    defaults: dict[str, Any] = {
        "schema_version": 1,
        "toolkit_root": None,
        "skills_dir": DEFAULT_SKILLS_DIR,
        "preferred_skills": [],
        "disabled_skills": [],
        "planner": {"include_security_review": True, "include_release_handoff": True},
    }
    if not path.exists():
        return defaults
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 128 * 1024:
        raise ValueError(f"Project config is not a safe regular file: {path}")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=duplicate_pairs)
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("roblox-codex.json must be an object with schema_version=1.")
    allowed = set(defaults)
    extra = set(data) - allowed
    if extra:
        raise ValueError("Unknown project configuration keys: " + ", ".join(sorted(extra)))
    merged = {**defaults, **data}
    toolkit_setting = merged["toolkit_root"]
    if toolkit_setting is not None and (not isinstance(toolkit_setting, str) or not toolkit_setting.strip()):
        raise ValueError("toolkit_root must be a non-empty path string or null.")
    if not isinstance(merged["skills_dir"], str):
        raise ValueError("skills_dir must be a relative path string.")
    safe_project_path(project_root, merged["skills_dir"])
    for field in ("preferred_skills", "disabled_skills"):
        values = merged[field]
        if not isinstance(values, list) or not all(isinstance(v, str) and SKILL_NAME.fullmatch(v) for v in values):
            raise ValueError(f"{field} must be an array of valid skill names.")
        if len(values) != len(set(values)):
            raise ValueError(f"{field} must not contain duplicates.")
    planner = merged["planner"]
    if not isinstance(planner, dict) or set(planner) - {"include_security_review", "include_release_handoff"}:
        raise ValueError("planner may contain only include_security_review and include_release_handoff.")
    for key, value in planner.items():
        if not isinstance(value, bool):
            raise ValueError(f"planner.{key} must be boolean.")
    return merged


def default_toolkit_root() -> Path:
    # registry.py lives in <toolkit>/v51/tools or <toolkit>/tools.
    script = Path(__file__).resolve()
    if script.parent.name == "tools" and script.parent.parent.name == "v51":
        return script.parents[2]
    return script.parents[1]


def resolve_toolkit_root(explicit: Path | None, project_root: Path, config: dict[str, Any]) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    configured = config.get("toolkit_root")
    if configured:
        path = Path(configured).expanduser()
        return (project_root / path).resolve() if not path.is_absolute() else path.resolve()
    return default_toolkit_root()


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise ValueError(f"Refusing to write through symlinked parent: {path.parent}")
    fd, temporary = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_json(path: Path, value: Any) -> None:
    payload = json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    atomic_write(path, payload.encode("utf-8"))


def hydrate_archive(toolkit_root: Path, archive_path: Path, expected_sha256: str, expected_count: int = EXPECTED_SKILLS) -> dict[str, Any]:
    """Safely hydrate only .agents/skills/*/SKILL.md from a verified archive."""
    archive_path = archive_path.expanduser().resolve()
    if not archive_path.is_file() or archive_path.stat().st_size > BASELINE_ARCHIVE_LIMIT:
        raise ValueError("Baseline archive is missing or exceeds the configured size limit.")
    actual = sha256_file(archive_path)
    if actual.lower() != expected_sha256.lower():
        raise ValueError(f"Baseline archive SHA-256 mismatch: expected {expected_sha256}, received {actual}.")
    root = toolkit_root.expanduser().resolve()
    extracted: dict[str, bytes] = {}
    total_skill_bytes = 0
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            infos = archive.infolist()
            if len(infos) > 5000:
                raise ValueError("Baseline archive contains too many entries.")
            for info in infos:
                name = info.filename.replace("\\", "/")
                parts = PurePosixPath(name).parts
                if PurePosixPath(name).is_absolute() or any(p in {"", ".", ".."} for p in parts):
                    raise ValueError(f"Unsafe archive entry path: {name!r}")
                if not name.startswith("roblox-codex-game-studio-kit-v50/.agents/skills/") or not name.endswith("/SKILL.md"):
                    continue
                relative = name.split("roblox-codex-game-studio-kit-v50/", 1)[1]
                subparts = PurePosixPath(relative).parts
                if len(subparts) != 4 or subparts[0:2] != (".agents", "skills") or subparts[-1] != "SKILL.md":
                    raise ValueError(f"Unexpected skill archive layout: {name!r}")
                if info.file_size > SKILL_FILE_LIMIT or info.is_dir():
                    raise ValueError(f"Skill archive entry is invalid or too large: {name!r}")
                total_skill_bytes += info.file_size
                if total_skill_bytes > 16 * 1024 * 1024:
                    raise ValueError("Extracted skill content exceeds the 16 MiB safety limit.")
                content = archive.read(info)
                if len(content) != info.file_size:
                    raise ValueError(f"Truncated archive entry: {name!r}")
                skill_name = subparts[2]
                if not SKILL_NAME.fullmatch(skill_name):
                    raise ValueError(f"Invalid skill folder name in archive: {skill_name!r}")
                parse_skill_content(content, skill_name)
                if skill_name in extracted:
                    raise ValueError(f"Duplicate skill entry in baseline archive: {skill_name!r}")
                extracted[skill_name] = content
    except zipfile.BadZipFile as exc:
        raise ValueError("Baseline archive is not a valid ZIP file.") from exc
    if len(extracted) != expected_count:
        raise ValueError(f"Expected {expected_count} unique skill files in baseline archive; found {len(extracted)}.")
    skills_root = root / ".agents" / "skills"
    conflicts: list[str] = []
    for name, content in extracted.items():
        target = skills_root / name / "SKILL.md"
        if target.exists():
            if target.is_symlink() or not target.is_file():
                conflicts.append(f"unsafe existing destination: {target}")
            elif target.read_bytes() != content:
                conflicts.append(f"existing content differs; preserved without overwrite: {target}")
    if conflicts:
        raise ValueError("Hydration stopped before writing because conflicts were found: " + "; ".join(conflicts[:10]))
    created = 0
    unchanged = 0
    created_paths: list[Path] = []
    try:
        for name, content in sorted(extracted.items()):
            target = skills_root / name / "SKILL.md"
            if target.is_file():
                unchanged += 1
                continue
            cursor = root
            for part in (".agents", "skills", name):
                cursor = cursor / part
                if cursor.is_symlink():
                    raise ValueError(f"Refusing to write through symlinked skill path: {cursor}")
            atomic_write(target, content)
            created_paths.append(target)
            created += 1
    except Exception:
        for target in reversed(created_paths):
            target.unlink(missing_ok=True)
            for parent in (target.parent, target.parent.parent, target.parent.parent.parent):
                try:
                    parent.rmdir()
                except OSError:
                    break
        raise
    return {"expected_skill_count": expected_count, "hydrated": created, "unchanged": unchanged, "skill_count": len(extracted), "complete": True}


def parse_skill_content(content: bytes, expected_name: str) -> None:
    text = content.decode("utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"Skill {expected_name!r} is missing YAML front matter.")
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        raise ValueError(f"Skill {expected_name!r} has unterminated YAML front matter.")
    found_name = found_description = False
    for line in lines[1:end]:
        match_name = FRONT_NAME.match(line.strip())
        match_desc = FRONT_DESCRIPTION.match(line.strip())
        if match_name and match_name.group(1) == expected_name:
            found_name = True
        if match_desc and match_desc.group(1).strip().strip("'\""):
            found_description = True
    if not found_name or not found_description:
        raise ValueError(f"Skill {expected_name!r} has invalid metadata.")


def install_skills(toolkit_root: Path, project_root: Path, allow_partial: bool = False, dry_run: bool = False) -> dict[str, Any]:
    config = load_config(project_root)
    registry = build_registry(toolkit_root)
    if not registry["complete"] and not allow_partial:
        raise ValueError(
            f"Toolkit registry is partial ({registry['skill_count']}/{registry['expected_skill_count']} skills). "
            "Run the explicit hydrate command in the toolkit checkout, or pass --allow-partial to install only discovered skills."
        )
    skills_dir = config["skills_dir"]
    destination_root = safe_project_path(project_root, skills_dir)
    manifest_path = safe_project_path(project_root, MANIFEST_RELATIVE)
    old_manifest: dict[str, Any] = {"managed_skills": {}}
    if manifest_path.exists():
        if manifest_path.is_symlink() or manifest_path.stat().st_size > 1024 * 1024:
            raise ValueError("Existing install manifest is not a safe regular file.")
        old_manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=duplicate_pairs)
        if not isinstance(old_manifest, dict) or not isinstance(old_manifest.get("managed_skills", {}), dict):
            raise ValueError("Existing install manifest has an invalid shape.")
    managed = old_manifest.get("managed_skills", {})
    operations: list[dict[str, str]] = []
    for item in registry["skills"]:
        name = item["name"]
        source = safe_project_path(toolkit_root, item["source_path"])
        target = safe_project_path(project_root, f"{skills_dir}/{name}/SKILL.md")
        new_hash = item["sha256"]
        if target.exists():
            if target.is_symlink() or not target.is_file():
                raise ValueError(f"Unsafe existing skill destination: {target}")
            current_hash = sha256_file(target)
            if current_hash == new_hash:
                operations.append({"name": name, "action": "unchanged"})
                continue
            previous = managed.get(name)
            if not isinstance(previous, dict) or current_hash != previous.get("sha256"):
                raise ValueError(f"Refusing to overwrite unmanaged or locally modified skill: {target}")
            operations.append({"name": name, "action": "update"})
        else:
            operations.append({"name": name, "action": "install"})
        if not source.is_file() or sha256_file(source) != new_hash:
            raise ValueError(f"Skill source changed during installation: {item['source_path']}")
    summary = {"skill_count": len(registry["skills"]), "complete_registry": registry["complete"], "operations": operations, "dry_run": dry_run}
    if dry_run:
        return summary

    destination_root.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".v51-install-", dir=str(manifest_path.parent)))
    backups: list[tuple[Path, Path | None]] = []
    try:
        for item in registry["skills"]:
            source = safe_project_path(toolkit_root, item["source_path"])
            staged = stage / item["name"] / "SKILL.md"
            staged.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, staged)
        # Preflight above has already ruled out unmanaged conflicts. Commit each file atomically.
        for item in registry["skills"]:
            target = safe_project_path(project_root, f"{skills_dir}/{item['name']}/SKILL.md")
            staged = stage / item["name"] / "SKILL.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            backup: Path | None = None
            if target.exists():
                backup = stage / "backups" / item["name"] / "SKILL.md"
                backup.parent.mkdir(parents=True, exist_ok=True)
                os.replace(target, backup)
            backups.append((target, backup))
            os.replace(staged, target)
        merged = dict(managed)
        for item in registry["skills"]:
            merged[item["name"]] = {"sha256": item["sha256"], "source_path": item["source_path"]}
        manifest = {
            "schema_version": 1,
            "toolkit_version": VERSION,
            "toolkit_root": str(toolkit_root.expanduser().resolve()),
            "skills_dir": skills_dir,
            "managed_skill_count": len(merged),
            "managed_skills": merged,
        }
        write_json(manifest_path, manifest)
    except Exception:
        for target, backup in reversed(backups):
            if target.exists():
                target.unlink()
            if backup is not None and backup.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(backup, target)
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return summary


CATEGORY_TERMS: dict[str, tuple[str, ...]] = {
    "persistence": ("datastore", "data store", "save", "saving", "profile", "persistence", "migration", "player data", "inventory data"),
    "multiplayer": ("multiplayer", "network", "remote event", "remote function", "matchmaking", "party", "lobby", "teleport", "server client"),
    "economy": ("economy", "currency", "coins", "shop", "inventory", "crafting", "monetization", "developer product", "game pass", "subscription"),
    "interface": ("ui", "interface", "hud", "menu", "mobile", "onboarding", "tutorial", "accessibility"),
    "world": ("world", "terrain", "procedural", "map generation", "chunk", "streaming", "environment"),
    "characters": ("character", "rig", "r15", "r6", "animation", "avatar", "skin", "npc", "enemy", "boss"),
    "audio": ("audio", "sound", "music", "sound effect", "spatial audio"),
    "performance": ("performance", "optimize", "optimization", "memory", "frame rate", "fps", "latency", "mobile device"),
    "testing": ("test", "testing", "regression", "studio", "qa", "verify", "verification", "bug", "reproducible"),
    "security": ("security", "exploit", "abuse", "validation", "rate limit", "server authoritative", "remote security", "purchase receipt", "permissions"),
    "release": ("release", "deploy", "deployment", "publish", "rollback", "ship", "production"),
}


def classify_request(request: str) -> list[str]:
    text = request.casefold()
    return [category for category, terms in CATEGORY_TERMS.items() if any(term in text for term in terms)] or ["general"]


def match_skills(
    registry: dict[str, Any],
    categories: list[str],
    preferred: list[str],
    disabled: list[str],
    request: str = "",
    limit: int = 12,
) -> list[str]:
    ignored = {
        "the", "and", "for", "with", "from", "into", "that", "this", "then", "than",
        "make", "build", "create", "implement", "using", "use", "need", "want", "game",
        "feature", "system", "project", "please", "should", "could", "would", "about",
    }
    tokens = {
        token for token in re.findall(r"[a-z0-9]+", request.casefold())
        if len(token) > 2 and token not in ignored
    }
    scored: list[tuple[int, str]] = []
    for skill in registry["skills"]:
        name = skill["name"]
        if name in disabled:
            continue
        text = (name + " " + skill["description"]).casefold().replace("-", " ")
        score = sum(2 for token in tokens if token in text)
        for category in categories:
            if category in text:
                score += 4
        if name in preferred:
            score += 50
        if score:
            scored.append((score, name))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [name for _, name in scored[:limit]]


def create_dynamic_plan(toolkit_root: Path, project_root: Path, request: str, registry: dict[str, Any] | None = None) -> dict[str, Any]:
    if not request.strip():
        raise ValueError("The implementation request must not be empty.")
    config = load_config(project_root)
    registry = registry or build_registry(toolkit_root)
    categories = classify_request(request)
    suggested = match_skills(registry, categories, config["preferred_skills"], config["disabled_skills"], request)
    lower = request.casefold()
    tasks: list[dict[str, Any]] = []

    def add(task_id: str, kind: str, title: str, objective: str, dependencies: list[str], checks: list[str], review: bool = False) -> None:
        tasks.append({
            "task_id": task_id, "kind": kind, "title": title, "objective": objective,
            "depends_on": dependencies, "suggested_skills": suggested[:6],
            "acceptance_checks": checks, "status": "planned", "requires_human_review": review,
        })

    add("inspect_project", "inspect", "Inspect the selected game project", "Map relevant scripts, assets, modules, project configuration, and existing ownership boundaries before changing files.", [], ["Identify existing project conventions and likely change impact", "Record missing context and unavailable tools explicitly"])
    add("define_scope", "design", "Define scope and acceptance criteria", "Translate the request into a bounded design, interfaces, dependencies, and observable acceptance criteria.", ["inspect_project"], ["Review the proposed design and dependencies", "Define success and failure conditions"], True)
    integration_needed = any(term in lower for term in ("remote", "datastore", "data store", "marketplace", "teleport", "httpservice", "integration", "cross-server", "multiplayer"))
    if integration_needed:
        add("integration_contracts", "integrate", "Define integration and service contracts", "Identify client/server ownership, API boundaries, failure modes, retries, and data contracts for connected systems.", ["define_scope"], ["Document interface ownership and validation rules", "Specify unavailable external-service checks"], True)
    add("implement_feature", "implement", "Implement in reviewable increments", "Make small, reversible changes that preserve user data and existing architecture.", ["integration_contracts"] if integration_needed else ["define_scope"], ["Keep edits scoped and inspectable", "Record changed files and checkpoint details"], True)
    security_requested = any(term in lower for term in ("security", "exploit", "remote", "purchase", "receipt", "currency", "datastore", "data store", "http", "player data", "permissions"))
    if security_requested and config["planner"].get("include_security_review", True):
        add("security_review", "review", "Review trust boundaries and failure handling", "Check server authority, untrusted inputs, data integrity, privacy, and abuse resistance where relevant.", ["implement_feature"], ["Review every client-controlled input and privileged operation", "Record risks that require real Studio or live-service verification"], True)
    verification_parent = "security_review" if security_requested and config["planner"].get("include_security_review", True) else "implement_feature"
    add("verify_feature", "verify", "Verify the requested behavior", "Run applicable static, automated, and Studio checks; separate passed, failed, blocked, and not-run checks.", [verification_parent], ["Run relevant automated tests and static checks", "Use Studio or multiplayer verification when available", "Attach real logs and mark unavailable checks as pending"], True)
    if any(term in lower for term in ("performance", "optimize", "optimization", "fps", "memory", "latency", "mobile")):
        add("performance_review", "measure", "Measure performance impact", "Use matched baselines and repeatable device/network scenarios before accepting performance changes.", ["verify_feature"], ["Record baseline and candidate measurements", "Distinguish measured gains from hypotheses"], True)
        final_parent = "performance_review"
    else:
        final_parent = "verify_feature"
    if config["planner"].get("include_release_handoff", True) and ("release" in categories or any(term in lower for term in ("publish", "deploy", "ship", "production", "release"))):
        add("release_handoff", "handoff", "Prepare a human-reviewed release handoff", "Summarize changes, evidence, compatibility, rollback considerations, and decisions still requiring an authorized person.", [final_parent], ["Verify release artifacts and evidence references", "Require explicit human go/no-go before publishing"], True)
    return {
        "schema_version": 1,
        "tool_version": VERSION,
        "project_root": str(project_root.expanduser().resolve()),
        "toolkit_root": str(toolkit_root.expanduser().resolve()),
        "request": request.strip(),
        "routing": {"method": "registry-metadata-keyword-scoring", "categories": categories, "suggested_skills": suggested, "registry_status": registry["status"], "registry_skill_count": registry["skill_count"], "registry_expected_skill_count": registry["expected_skill_count"]},
        "tasks": tasks,
        "execution_policy": {"automatic_code_execution": False, "automatic_file_writes": False, "human_review_required_for_scope_and_release": True},
        "limitations": ["Task selection and skill matching are deterministic heuristics, not an AI decision or proof that a skill was applied.", "The planner does not execute Luau, edit game files, open Roblox Studio, run multiplayer sessions, or publish experiences."],
    }


def command_context(args: argparse.Namespace) -> tuple[Path, Path, dict[str, Any]]:
    project_root = args.project_root.expanduser().resolve()
    if not project_root.is_dir():
        raise ValueError(f"Project root is not a directory: {project_root}")
    config = load_config(project_root)
    toolkit_root = resolve_toolkit_root(args.toolkit_root, project_root, config)
    if not toolkit_root.is_dir():
        raise ValueError(f"Toolkit root is not a directory: {toolkit_root}")
    return toolkit_root, project_root, config


def command_doctor(args: argparse.Namespace) -> int:
    toolkit_root, project_root, _ = command_context(args)
    version_path = toolkit_root / "v51" / "VERSION"
    if not version_path.is_file():
        raise ValueError(f"Toolkit root is missing v51/VERSION: {toolkit_root}")
    version = version_path.read_text(encoding="utf-8").strip()
    if version != VERSION:
        raise ValueError(f"Expected toolkit V{VERSION}, found {version!r}.")
    registry = build_registry(toolkit_root)
    status = "PASS" if registry["complete"] else "WARN"
    print(f"{status}: V{VERSION}; toolkit={toolkit_root}; project={project_root}; skills={registry['skill_count']}/{registry['expected_skill_count']} ({registry['status']}).")
    if not registry["complete"]:
        print("Run 'hydrate' in this toolkit checkout to restore the pinned cumulative skill set.")
    return 0


def command_discover(args: argparse.Namespace) -> int:
    toolkit_root, project_root, _ = command_context(args)
    registry = build_registry(toolkit_root)
    output = safe_project_path(project_root, args.output)
    write_json(output, registry)
    print(f"{registry['status'].upper()}: wrote {registry['skill_count']} skill records to {output} (expected {registry['expected_skill_count']}).")
    return 0


def command_config_init(args: argparse.Namespace) -> int:
    toolkit_root = args.toolkit_root.expanduser().resolve() if args.toolkit_root else default_toolkit_root()
    project_root = args.project_root.expanduser().resolve()
    if not project_root.is_dir():
        raise ValueError(f"Project root is not a directory: {project_root}")
    path = project_root / CONFIG_NAME
    if path.exists():
        raise ValueError(f"Refusing to overwrite existing project config: {path}")
    try:
        toolkit_value = os.path.relpath(toolkit_root, project_root).replace(os.sep, "/")
    except ValueError:
        toolkit_value = str(toolkit_root)
    config = {
        "schema_version": 1,
        "toolkit_root": toolkit_value,
        "skills_dir": DEFAULT_SKILLS_DIR,
        "preferred_skills": [],
        "disabled_skills": [],
        "planner": {"include_security_review": True, "include_release_handoff": True},
    }
    write_json(path, config)
    print(f"PASS: created project config {path}; toolkit root kept separate at {toolkit_root}.")
    return 0


def command_hydrate(args: argparse.Namespace) -> int:
    toolkit_root = args.toolkit_root.expanduser().resolve() if args.toolkit_root else default_toolkit_root()
    archive = args.archive.expanduser().resolve() if args.archive else None
    expected = args.expected_sha256 or (BASELINE_SHA256 if archive is None else None)
    if archive is None:
        request = urllib.request.Request(BASELINE_URL, headers={"User-Agent": f"RobloxCodexKit/{VERSION}"})
        with urllib.request.urlopen(request, timeout=45) as response:
            data = response.read(BASELINE_ARCHIVE_LIMIT + 1)
        if len(data) > BASELINE_ARCHIVE_LIMIT:
            raise ValueError("Downloaded baseline archive exceeds the size limit.")
        with tempfile.NamedTemporaryFile(prefix="v51-baseline-", suffix=".zip", delete=False) as handle:
            handle.write(data)
            archive = Path(handle.name)
        cleanup = True
    else:
        cleanup = False
    try:
        if not expected:
            raise ValueError("--expected-sha256 is required when --archive is provided.")
        summary = hydrate_archive(toolkit_root, archive, expected)
    finally:
        if cleanup and archive is not None:
            archive.unlink(missing_ok=True)
    print(f"PASS: hydrated {summary['hydrated']} skills; {summary['unchanged']} already matched; total={summary['skill_count']}.")
    return 0


def command_install(args: argparse.Namespace) -> int:
    toolkit_root, project_root, _ = command_context(args)
    summary = install_skills(toolkit_root, project_root, args.allow_partial, args.dry_run)
    print(f"PASS: {'dry-run ' if args.dry_run else ''}install plan; skills={summary['skill_count']}; complete_registry={summary['complete_registry']}; operations={len(summary['operations'])}.")
    for item in summary["operations"]:
        print(f"  {item['action']}: {item['name']}")
    return 0


def command_plan(args: argparse.Namespace) -> int:
    toolkit_root, project_root, _ = command_context(args)
    plan = create_dynamic_plan(toolkit_root, project_root, args.request)
    output = safe_project_path(project_root, args.output)
    write_json(output, plan)
    print(f"PASS: dynamic plan written to {output}; tasks={len(plan['tasks'])}; skills={len(plan['routing']['suggested_skills'])}; categories={','.join(plan['routing']['categories'])}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("doctor", "validate toolkit and selected project roots"),
        ("discover", "build a registry from toolkit-owned skill sources"),
        ("config-init", "create a project-local toolkit configuration"),
        ("hydrate", "restore the pinned cumulative skills into a source checkout"),
        ("install", "safely install or update toolkit-managed project skills"),
        ("plan", "create a project-specific task graph with dynamic stages"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("--project-root", type=Path, default=Path.cwd())
        if name not in {"config-init", "hydrate"}:
            command.add_argument("--toolkit-root", type=Path)
        else:
            command.add_argument("--toolkit-root", type=Path)
        if name == "discover":
            command.add_argument("--output", default=".roblox-codex/skill-registry.json")
            command.set_defaults(func=command_discover)
        elif name == "doctor":
            command.set_defaults(func=command_doctor)
        elif name == "config-init":
            command.set_defaults(func=command_config_init)
        elif name == "hydrate":
            command.add_argument("--archive", type=Path, help="Use a local pinned-baseline ZIP instead of downloading it")
            command.add_argument("--expected-sha256")
            command.set_defaults(func=command_hydrate)
        elif name == "install":
            command.add_argument("--allow-partial", action="store_true")
            command.add_argument("--dry-run", action="store_true")
            command.set_defaults(func=command_install)
        elif name == "plan":
            command.add_argument("--request", required=True)
            command.add_argument("--output", default=".roblox-codex/plan.json")
            command.set_defaults(func=command_plan)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError, urllib.error.URLError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
