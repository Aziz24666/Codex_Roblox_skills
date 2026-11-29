#!/usr/bin/env python3
"""Overlay V53 engineering tools onto the published cumulative V52 package."""
from __future__ import annotations
import argparse
import json
import shutil
from pathlib import Path

def patch(package_root: Path, source_root: Path) -> dict[str, int]:
    root = package_root.expanduser().resolve()
    source = source_root.expanduser().resolve()
    if not root.is_dir() or not source.is_dir():
        raise ValueError("Package root and source root must both exist.")
    if (root / "v52/VERSION").read_text(encoding="utf-8").strip() != "52.0.0":
        raise ValueError("Expected the published V52.0.0 cumulative baseline.")
    if (root / "v53").exists():
        raise ValueError("A v53 directory already exists; refusing to overwrite it.")
    if (source / "v53/VERSION").read_text(encoding="utf-8").strip() != "53.0.0":
        raise ValueError("Source root must contain V53.0.0.")
    shutil.copytree(
        source / "v53", root / "v53",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "test-output", "reports"),
    )
    for name in ("README.md", "INDEX.md", "INDEX_V53.md", "RELEASE_NOTES_V53.md", "AGENTS.md"):
        shutil.copy2(source / name, root / name)
    skills = list((root / ".agents/skills").glob("*/SKILL.md"))
    if len(skills) != 304:
        raise ValueError(f"Expected 304 native Codex skills from V52; found {len(skills)}.")
    registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
    if registry.get("complete") is not True or registry.get("skill_count") != 304:
        raise ValueError("Inherited skill registry is not complete at 304 skills.")
    required = (
        "v53/VERSION", "v53/tools/luau_pipeline.py", "v53/tools/patch_cumulative_package.py",
        "v53/tools/audit_cumulative_package.py", "v53/tests/test_luau_pipeline.py",
        "v53/docs/LUAU_ENGINEERING_AND_BUILD_AUTOMATION.md",
        "v53/schemas/luau-pipeline.schema.json",
    )
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        raise ValueError("Cumulative V53 package is missing: " + ", ".join(missing))
    print("PASS: V53 overlay installed; all 304 inherited native skills preserved.")
    return {"native_skills": len(skills), "version": 53}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        patch(args.package_root, args.source_root)
        return 0
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc))
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
