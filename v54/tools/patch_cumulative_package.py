#!/usr/bin/env python3
"""Overlay V54 security review tools onto the published cumulative V53 package."""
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
    if (root / "v53/VERSION").read_text(encoding="utf-8").strip() != "53.0.0":
        raise ValueError("Expected the published V53.0.0 cumulative baseline.")
    if (root / "v54").exists():
        raise ValueError("A v54 directory already exists; refusing to overwrite it.")
    if (source / "v54/VERSION").read_text(encoding="utf-8").strip() != "54.0.0":
        raise ValueError("Source root must contain V54.0.0.")
    shutil.copytree(source / "v54", root / "v54",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "test-output", "reports"))
    for name in ("README.md", "INDEX.md", "INDEX_V54.md", "RELEASE_NOTES_V54.md", "AGENTS.md"):
        shutil.copy2(source / name, root / name)
    skills = list((root / ".agents/skills").glob("*/SKILL.md"))
    if len(skills) != 304:
        raise ValueError(f"Expected 304 native Codex skills from V53; found {len(skills)}.")
    registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
    if registry.get("complete") is not True or registry.get("skill_count") != 304:
        raise ValueError("Inherited skill registry is not complete at 304 skills.")
    required = (
        "v54/VERSION", "v54/README.md", "v54/INDEX_V54.md",
        "v54/tools/security_audit.py", "v54/tools/patch_cumulative_package.py",
        "v54/tools/audit_cumulative_package.py", "v54/tests/test_security_audit.py",
        "v54/docs/ROBLOX_SECURITY_AUDIT.md", "v54/schemas/security-audit-config.schema.json",
        "v54/examples/security-audit-config.example.json",
    )
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        raise ValueError("Cumulative V54 package is missing: " + ", ".join(missing))
    print("PASS: V54 overlay installed; all 304 inherited native skills preserved.")
    return {"native_skills": len(skills), "version": 54}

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
