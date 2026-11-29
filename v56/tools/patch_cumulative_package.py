#!/usr/bin/env python3
"""Overlay V56 performance engineering onto the published cumulative V55 package."""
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
    if (root / "v55/VERSION").read_text(encoding="utf-8").strip() != "55.0.0":
        raise ValueError("Expected the published V55.0.0 cumulative baseline.")
    if (root / "v56").exists():
        raise ValueError("A v56 directory already exists; refusing to overwrite it.")
    if (source / "v56/VERSION").read_text(encoding="utf-8").strip() != "56.0.0":
        raise ValueError("Source root must contain V56.0.0.")

    shutil.copytree(source / "v56", root / "v56",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".pytest_cache", "reports", "test-output"))
    root_files = ("README.md", "INDEX.md", "INDEX_V56.md", "RELEASE_NOTES_V56.md", "AGENTS.md", "ROADMAP_MILESTONE_STATUS.md")
    for name in root_files:
        source_file = source / name
        if not source_file.is_file() or source_file.is_symlink():
            raise ValueError(f"Source root is missing required cumulative file: {name}")
        shutil.copy2(source_file, root / name)

    skills = list((root / ".agents/skills").glob("*/SKILL.md"))
    if len(skills) != 304:
        raise ValueError(f"Expected 304 native Codex skills from V55; found {len(skills)}.")
    registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
    if registry.get("complete") is not True or registry.get("skill_count") != 304:
        raise ValueError("Inherited skill registry is not complete at 304 skills.")

    required = (
        "v56/VERSION", "v56/README.md", "v56/INDEX_V56.md", "v56/tools/performance.py",
        "v56/tools/patch_cumulative_package.py", "v56/tools/audit_cumulative_package.py",
        "v56/tests/test_performance.py", "v56/docs/ADVANCED_PERFORMANCE_DEVICE_ENGINEERING.md",
        "v56/schemas/performance-config.schema.json", "v56/schemas/performance-capture.schema.json",
        "v56/examples/performance-config.example.json", "v56/examples/performance-capture.example.json",
        "v56/examples/project/src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformanceClient.client.lua",
        "v56/examples/project/src/ServerScriptService/RobloxCodexPerformanceServer.server.lua",
        "INDEX_V56.md", "RELEASE_NOTES_V56.md", "ROADMAP_MILESTONE_STATUS.md",
    )
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        raise ValueError("Cumulative V56 package is missing: " + ", ".join(missing))
    if (root / "tools/registry.py").read_bytes() != (root / "v51/tools/registry.py").read_bytes():
        raise ValueError("Root registry differs from the inherited V51 canonical registry.")
    print("PASS: V56 overlay installed; V1-V55 files and all 304 native skills preserved.")
    return {"native_skills": len(skills), "version": 56}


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
