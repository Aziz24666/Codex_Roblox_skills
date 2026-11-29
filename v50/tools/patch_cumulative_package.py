#!/usr/bin/env python3
"""Install V50 into the published V49 cumulative Roblox Codex package."""
from __future__ import annotations
import argparse
import shutil
from pathlib import Path

MARKER = "<!-- V50_PROJECT_ORCHESTRATION -->"
GUIDANCE = """<!-- V50_PROJECT_ORCHESTRATION -->
## V50 project orchestration guardrails

Start with project reconnaissance. Use the V50 project plan to decompose requests and route to installed skills, then validate the task graph before implementation. Record resumable checkpoints and evidence references as work progresses. Recheck the actual project and working tree after interruption. The offline CLI does not execute Luau, edit source, launch Studio, run multiplayer tests, publish places, authenticate approvals, or prove that evidence is genuine. A ready_for_human_release_review report still requires a real human go/no-go.
"""

def patch(package_root: Path, source_root: Path) -> int:
    root = package_root.expanduser().resolve()
    source = source_root.expanduser().resolve()
    if not root.is_dir() or not source.is_dir():
        raise ValueError("Both package-root and source-root must be existing directories.")
    version_source = source / "v50"
    if not (version_source / "VERSION").is_file():
        raise ValueError("Source root is missing v50/VERSION.")
    version = (version_source / "VERSION").read_text(encoding="utf-8").strip()
    if version != "50.0.0":
        raise ValueError(f"Expected V50 50.0.0, found {version!r}.")
    existing = root / "v50" / "VERSION"
    if existing.is_file() and existing.read_text(encoding="utf-8").strip() != version:
        raise ValueError("Package already contains a different V50 version.")

    shutil.copytree(
        version_source, root / "v50", dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "test-output", "reports"),
    )
    source_skills = sorted((version_source / "skills").glob("*/SKILL.md"))
    if len(source_skills) != 4:
        raise ValueError(f"Expected exactly four V50 skill sources, found {len(source_skills)}.")
    skill_root = root / ".agents" / "skills"
    skill_root.mkdir(parents=True, exist_ok=True)
    for skill in source_skills:
        destination = skill_root / skill.parent.name
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copy2(skill, destination / "SKILL.md")

    required_sources = (
        "README.md", "INDEX.md", "INDEX_V50.md", "RELEASE_NOTES_V50.md",
        "AGENTS.md", "tools/repository_audit.py", "tools/project.py",
    )
    for relative in required_sources:
        origin = source / relative
        if not origin.is_file():
            raise ValueError(f"Repository source is missing {relative}.")
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, destination)

    for version_number in range(37, 51):
        for filename in (f"INDEX_V{version_number}.md", f"RELEASE_NOTES_V{version_number}.md"):
            origin = source / filename
            if origin.is_file():
                shutil.copy2(origin, root / filename)
        destination = root / f"v{version_number}" / "tools" / "audit_cumulative_package.py"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(version_source / "tools" / "audit_cumulative_package.py", destination)

    agents = root / "AGENTS.md"
    current = agents.read_text(encoding="utf-8")
    if MARKER not in current:
        agents.write_text(current.rstrip() + "\n\n" + GUIDANCE, encoding="utf-8")

    count = len(list(skill_root.glob("*/SKILL.md")))
    if count != 304:
        raise ValueError(f"Expected 304 native skills after V50 installation; found {count}.")
    if (root / "tools" / "project.py").read_bytes() != (root / "v50" / "tools" / "project.py").read_bytes():
        raise ValueError("Root project.py wrapper differs from the V50 CLI source.")
    print(f"PASS: installed V50; cumulative native skills={count}.")
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        patch(args.package_root, args.source_root)
        return 0
    except (OSError, ValueError) as exc:
        print("ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
