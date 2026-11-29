#!/usr/bin/env python3
"""Overlay V55 Studio testing tools onto the published cumulative V54 package."""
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
    if (root / "v54/VERSION").read_text(encoding="utf-8").strip() != "54.0.0":
        raise ValueError("Expected the published V54.0.0 cumulative baseline.")
    if (root / "v55").exists():
        raise ValueError("A v55 directory already exists; refusing to overwrite it.")
    if (source / "v55/VERSION").read_text(encoding="utf-8").strip() != "55.0.0":
        raise ValueError("Source root must contain V55.0.0.")

    shutil.copytree(
        source / "v55",
        root / "v55",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "reports", "test-output"),
    )
    for name in ("README.md", "INDEX.md", "INDEX_V55.md", "RELEASE_NOTES_V55.md", "AGENTS.md"):
        source_file = source / name
        if not source_file.is_file():
            raise ValueError(f"Source root is missing required cumulative file: {name}")
        shutil.copy2(source_file, root / name)

    skills = list((root / ".agents/skills").glob("*/SKILL.md"))
    if len(skills) != 304:
        raise ValueError(f"Expected 304 native Codex skills from V54; found {len(skills)}.")
    registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
    if registry.get("complete") is not True or registry.get("skill_count") != 304:
        raise ValueError("Inherited skill registry is not complete at 304 skills.")

    required = (
        "v55/VERSION",
        "v55/README.md",
        "v55/INDEX_V55.md",
        "v55/tools/studio_test.py",
        "v55/tools/build_plugin.py",
        "v55/tools/patch_cumulative_package.py",
        "v55/tools/audit_cumulative_package.py",
        "v55/tests/test_studio_test.py",
        "v55/tests/test_build_plugin.py",
        "v55/docs/ROBLOX_STUDIO_AUTOMATED_TESTING.md",
        "v55/schemas/studio-test-config.schema.json",
        "v55/examples/studio-test-config.example.json",
        "v55/examples/StudioTestRunner.plugin.lua",
        "v55/examples/project/src/ServerScriptService/RobloxCodexServerTestRunner.server.lua",
        "v55/examples/project/src/StarterPlayer/StarterPlayerScripts/RobloxCodexClientTestRunner.client.lua",
        "v55/examples/project/src/ReplicatedStorage/RobloxCodexTests/ServerTests.lua",
        "v55/examples/project/src/ReplicatedStorage/RobloxCodexTests/ClientTests.lua",
        "INDEX_V55.md",
        "RELEASE_NOTES_V55.md",
    )
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        raise ValueError("Cumulative V55 package is missing: " + ", ".join(missing))
    print("PASS: V55 overlay installed; all 304 inherited native skills preserved.")
    return {"native_skills": len(skills), "version": 55}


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
