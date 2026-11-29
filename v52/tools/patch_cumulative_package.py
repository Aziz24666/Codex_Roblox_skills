#!/usr/bin/env python3
"""Overlay the V52 integration onto the published cumulative V51 package."""
from __future__ import annotations
import argparse
import json
import shutil
from pathlib import Path

def patch(package_root: Path, source_root: Path) -> None:
    root = package_root.expanduser().resolve()
    source = source_root.expanduser().resolve()
    if not root.is_dir() or not source.is_dir():
        raise ValueError("Package and source roots must exist.")
    if (root / "v51/VERSION").read_text(encoding="utf-8").strip() != "51.0.0":
        raise ValueError("Expected the published V51.0.0 cumulative baseline.")
    if (root / "v52").exists():
        raise ValueError("A v52 directory already exists; refusing to overwrite it.")
    if (source / "v52/VERSION").read_text(encoding="utf-8").strip() != "52.0.0":
        raise ValueError("Source root must contain V52.0.0.")
    shutil.copytree(source / "v52", root / "v52",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "test-output", "reports"))
    for name in ("README.md", "INDEX.md", "INDEX_V52.md", "RELEASE_NOTES_V52.md", "AGENTS.md"):
        shutil.copy2(source / name, root / name)
    skills = list((root / ".agents/skills").glob("*/SKILL.md"))
    if len(skills) != 304:
        raise ValueError(f"Expected 304 native skills; found {len(skills)}.")
    registry_path = root / ".roblox-codex/skill-registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    if registry.get("complete") is not True or registry.get("skill_count") != 304:
        raise ValueError("The inherited V51 registry is not complete at 304 skills.")
    if registry.get("toolkit_root") not in (".", None):
        raise ValueError("The inherited registry has a non-portable toolkit root.")
    required = (
        "v52/VERSION", "v52/tools/studio_mcp.py", "v52/tests/test_studio_mcp.py",
        "v52/docs/STUDIO_MCP_INTEGRATION.md", "v52/schemas/studio-mcp-diagnostics.schema.json",
    )
    missing = [item for item in required if not (root / item).is_file()]
    if missing:
        raise ValueError("Missing V52 package files: " + ", ".join(missing))
    print("PASS: V52 overlay installed; cumulative V51 baseline retains all 304 native skills.")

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
