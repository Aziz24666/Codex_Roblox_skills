#!/usr/bin/env python3
"""Install V46 into a verified cumulative V1-V45 package."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

MARKER = "<!-- V46_PROCEDURAL_WORLDS_AND_STREAMING -->"
GUIDANCE = """<!-- V46_PROCEDURAL_WORLDS_AND_STREAMING -->
## V46 procedural worlds and streaming
Treat a world seed as only one part of a deterministic generation contract. Version the algorithm, generator, coordinate system, chunk dimensions, noise parameters, and ordered content pools. Derive per-chunk random streams from stable world/chunk inputs; do not let request order change the generation sequence. Keep generation bounded and give chunks stable IDs and idempotent cleanup. The server owns gameplay-critical terrain, resource state, collision, and critical spawn placement; clients may add cosmetic-only detail that cannot affect gameplay. Separate logical chunk lifecycle from Roblox instance streaming. Configure Workspace.StreamingEnabled in Studio because it is not scriptable at runtime; clients must tolerate streamed descendants being absent or arriving late. Keep StreamingTargetRadius greater than StreamingMinRadius and profile changes because larger radii increase memory/bandwidth demand. Validate golden seeds, negative coordinates, chunk edges, stream-out/re-entry, and low-end device budgets in actual Studio sessions. The V46 CLI validates manifest metadata and compares declared recipe fingerprints only; it does not generate Terrain, execute Luau, measure memory/FPS, prove runtime reproducibility, or contact Roblox. Human review and Studio/device testing are required.
""".strip() + "\n"


def _replace_once(content: str, old: str, new: str, label: str) -> str:
    if old not in content:
        raise ValueError(f"Cannot update repository audit: expected {label} pattern was not found.")
    return content.replace(old, new, 1)


def patch_repository_audit(path: Path) -> None:
    if not path.is_file():
        raise ValueError("Cumulative package is missing tools/repository_audit.py.")
    content = path.read_text(encoding="utf-8")
    if "EXPECTED_SKILLS_V46 = 288" in content:
        if 'is_v46 = (root / "v46" / "VERSION").is_file()' not in content:
            raise ValueError("Repository audit appears partially patched: V46 marker is missing.")
        if "v46/tools/v46.py" not in content:
            raise ValueError("Repository audit appears partially patched: V46 requirements are missing.")
        return

    content = _replace_once(content, "EXPECTED_SKILLS_V45 = 284\n",
                             "EXPECTED_SKILLS_V45 = 284\nEXPECTED_SKILLS_V46 = 288\n",
                             "V45 skill count")
    content = _replace_once(content, "for newer_version in range(45, 35, -1):",
                             "for newer_version in range(46, 35, -1):", "future-version link scan")
    content = _replace_once(content, '    is_v45 = (root / "v45" / "VERSION").is_file()',
                             '    is_v46 = (root / "v46" / "VERSION").is_file()\n    is_v45 = (root / "v45" / "VERSION").is_file()',
                             "V45 release marker")
    content = _replace_once(content, "    if is_v45:\n        expected_skills = EXPECTED_SKILLS_V45",
                             "    if is_v46:\n        expected_skills = EXPECTED_SKILLS_V46\n    elif is_v45:\n        expected_skills = EXPECTED_SKILLS_V45",
                             "skill-count selection")
    required_block = '''    if is_v46:
        required += (
            "INDEX_V46.md", "v46/VERSION", "v46/INDEX_V46.md", "v46/tools/v46.py",
            "v46/tools/patch_cumulative_package.py", "v46/tools/audit_cumulative_package.py",
            "v46/tests/test_v46.py", "v46/tests/requirements-test.txt",
            "v46/schemas/world-generation-manifest.schema.json",
            "v46/examples/world-generation-manifest.example.json",
            "v46/docs/PROCEDURAL_WORLD_ARCHITECTURE.md",
            "v46/docs/CHUNK_STREAMING_AND_LIFECYCLE.md", "v46/docs/DEVICE_WORLD_BUDGETS.md",
            "v46/docs/REPRODUCIBLE_GENERATION_AND_QA.md", "v46/docs/V46_CLI.md",
            ".agents/skills/roblox-deterministic-procedural-world-generation/SKILL.md",
            ".agents/skills/roblox-chunk-streaming-and-world-lifecycle/SKILL.md",
            ".agents/skills/roblox-device-aware-world-budgets-and-optimization/SKILL.md",
            ".agents/skills/roblox-procedural-world-validation-and-reproducibility/SKILL.md",
        )
'''
    content = _replace_once(content, "    for item in required:\n",
                             required_block + "    for item in required:\n", "required-file validation")
    path.write_text(content, encoding="utf-8")


def patch(package_root: Path, source_root: Path) -> int:
    root = package_root.expanduser().resolve()
    source = source_root.expanduser().resolve()
    repo = source.parent
    if not root.is_dir():
        raise ValueError("Cumulative package root must already exist.")
    version_file = source / "VERSION"
    if not version_file.is_file() or version_file.read_text(encoding="utf-8").strip() != "46.0.0":
        raise ValueError("V46 source VERSION must be 46.0.0.")
    new_skills = sorted((source / "skills").glob("*/SKILL.md"))
    if len(new_skills) != 4:
        raise ValueError(f"Expected exactly four V46 skills; found {len(new_skills)}.")

    skill_root = root / ".agents" / "skills"
    skill_root.mkdir(parents=True, exist_ok=True)
    existing_count = len(list(skill_root.glob("*/SKILL.md")))
    new_names = {item.parent.name for item in new_skills}
    collisions = {name for name in new_names if (skill_root / name / "SKILL.md").is_file()}
    if existing_count == 284 and collisions:
        raise ValueError("V46 skill name collision(s): " + ", ".join(sorted(collisions)))
    if existing_count == 288 and collisions != new_names:
        raise ValueError("A partially installed V46 skill set already exists.")
    if existing_count not in {284, 288}:
        raise ValueError(f"Expected 284 V45 skills or 288 already-patched skills; found {existing_count}.")

    shutil.copytree(source, root / "v46", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "test-output"))
    for item in new_skills:
        destination = skill_root / item.parent.name
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, destination / "SKILL.md")

    for version_number in range(37, 47):
        destination = root / f"v{version_number}" / "tools" / "audit_cumulative_package.py"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / "tools" / "audit_cumulative_package.py", destination)

    for relative in ("README.md", "INDEX.md", "tools/repository_audit.py"):
        origin = repo / relative
        if not origin.is_file():
            raise ValueError(f"Repository source is missing {relative}.")
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, destination)
    for version_number in range(37, 47):
        for filename in (f"INDEX_V{version_number}.md", f"RELEASE_NOTES_V{version_number}.md"):
            origin = repo / filename
            if origin.is_file():
                shutil.copy2(origin, root / filename)

    patch_repository_audit(root / "tools" / "repository_audit.py")
    agents = root / "AGENTS.md"
    if not agents.is_file():
        raise ValueError("Cumulative package is missing AGENTS.md.")
    current = agents.read_text(encoding="utf-8")
    if MARKER not in current:
        agents.write_text(current.rstrip() + "\n\n" + GUIDANCE, encoding="utf-8")

    final_count = len(list(skill_root.glob("*/SKILL.md")))
    if final_count != 288:
        raise ValueError(f"Expected 288 native skills after V46 installation; found {final_count}.")
    print(f"PASS: installed V46; cumulative native skills={final_count}.")
    return final_count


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
