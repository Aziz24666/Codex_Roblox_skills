#!/usr/bin/env python3
"""Install V47 into a verified cumulative V1-V46 package."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

MARKER = "<!-- V47_FIRST_SESSION_ONBOARDING -->"
GUIDANCE = """<!-- V47_FIRST_SESSION_ONBOARDING -->
## V47 first-session experience and onboarding
Design onboarding around one observable first-session outcome and a small number of meaningful milestones. Use short contextual guidance, let players skip and replay help, and never lock core gameplay behind a tutorial overlay. Keep tutorial presentation separate from gameplay authority: the client displays hints, while the server verifies real actions and owns persisted milestone state. Persist stable step IDs through the existing profile lifecycle and make completion idempotent across reconnects. For touch, gamepad, and keyboard/mouse, adapt hints to the player's preferred input and test device-specific focus, layout, and touch targets. Make instructions understandable without color, audio, or motion alone; provide captions/text equivalents, reduced-motion choices, and readable text sizing. Roblox AnalyticsService:LogOnboardingFunnelStepEvent is server-side and available only in published experiences; Studio cannot send funnel events. Use stable, contiguous step numbers and emit only after the server verifies the actual milestone. Skipping a later step number can cause intermediate steps to be counted as completed, so never log tutorial skips as milestone success. Keep custom fields disabled unless a reviewed, low-cardinality need exists; do not collect chat, free text, usernames, or unrelated personal data. The V47 CLI validates declared onboarding plans only; it does not execute Luau, verify UI, write DataStores, send analytics, or prove retention. Require Studio/device playtests, published-experience analytics checks, and human review.
""".strip() + "\n"


def _replace_once(content: str, old: str, new: str, label: str) -> str:
    if old not in content:
        raise ValueError(f"Cannot update repository audit: expected {label} pattern was not found.")
    return content.replace(old, new, 1)


def patch_repository_audit(path: Path) -> None:
    if not path.is_file():
        raise ValueError("Cumulative package is missing tools/repository_audit.py.")
    content = path.read_text(encoding="utf-8")
    if "EXPECTED_SKILLS_V47 = 292" in content:
        if 'is_v47 = (root / "v47" / "VERSION").is_file()' not in content:
            raise ValueError("Repository audit appears partially patched: V47 marker is missing.")
        if "v47/tools/v47.py" not in content:
            raise ValueError("Repository audit appears partially patched: V47 requirements are missing.")
        return

    content = _replace_once(
        content, "EXPECTED_SKILLS_V46 = 288\n",
        "EXPECTED_SKILLS_V46 = 288\nEXPECTED_SKILLS_V47 = 292\n",
        "V46 skill count",
    )
    content = _replace_once(
        content, "for newer_version in range(46, 35, -1):",
        "for newer_version in range(47, 35, -1):", "future-version link scan",
    )
    content = _replace_once(
        content, '    is_v46 = (root / "v46" / "VERSION").is_file()',
        '    is_v47 = (root / "v47" / "VERSION").is_file()\n'
        '    is_v46 = (root / "v46" / "VERSION").is_file()',
        "V46 release marker",
    )
    content = _replace_once(
        content, "    if is_v46:\n        expected_skills = EXPECTED_SKILLS_V46",
        "    if is_v47:\n        expected_skills = EXPECTED_SKILLS_V47\n"
        "    elif is_v46:\n        expected_skills = EXPECTED_SKILLS_V46",
        "skill-count selection",
    )
    required_block = '''    if is_v47:
        required += (
            "INDEX_V47.md", "v47/VERSION", "v47/INDEX_V47.md", "v47/tools/v47.py",
            "v47/tools/patch_cumulative_package.py", "v47/tools/audit_cumulative_package.py",
            "v47/tests/test_v47.py", "v47/tests/requirements-test.txt",
            "v47/schemas/onboarding-plan.schema.json",
            "v47/examples/onboarding-plan.example.json",
            "v47/docs/FIRST_SESSION_ARCHITECTURE.md",
            "v47/docs/CONTEXTUAL_TUTORIALS.md", "v47/docs/ONBOARDING_FUNNEL_ANALYTICS.md",
            "v47/docs/ACCESSIBLE_CROSS_DEVICE_UX.md", "v47/docs/V47_CLI.md",
            ".agents/skills/roblox-first-session-onboarding-architecture/SKILL.md",
            ".agents/skills/roblox-contextual-tutorial-and-guidance-systems/SKILL.md",
            ".agents/skills/roblox-onboarding-funnel-analytics-and-iteration/SKILL.md",
            ".agents/skills/roblox-accessible-cross-device-onboarding/SKILL.md",
        )
'''
    content = _replace_once(
        content, "    for item in required:\n",
        required_block + "    for item in required:\n",
        "required-file validation",
    )
    path.write_text(content, encoding="utf-8")


def patch(package_root: Path, source_root: Path) -> int:
    root = package_root.expanduser().resolve()
    source = source_root.expanduser().resolve()
    repo = source.parent
    if not root.is_dir():
        raise ValueError("Cumulative package root must already exist.")
    version_file = source / "VERSION"
    if not version_file.is_file() or version_file.read_text(encoding="utf-8").strip() != "47.0.0":
        raise ValueError("V47 source VERSION must be 47.0.0.")
    new_skills = sorted((source / "skills").glob("*/SKILL.md"))
    if len(new_skills) != 4:
        raise ValueError(f"Expected exactly four V47 skills; found {len(new_skills)}.")

    skill_root = root / ".agents" / "skills"
    skill_root.mkdir(parents=True, exist_ok=True)
    existing_count = len(list(skill_root.glob("*/SKILL.md")))
    new_names = {item.parent.name for item in new_skills}
    collisions = {name for name in new_names if (skill_root / name / "SKILL.md").is_file()}
    if existing_count == 288 and collisions:
        raise ValueError("V47 skill name collision(s): " + ", ".join(sorted(collisions)))
    if existing_count == 292 and collisions != new_names:
        raise ValueError("A partially installed V47 skill set already exists.")
    if existing_count not in {288, 292}:
        raise ValueError(f"Expected 288 V46 skills or 292 already-patched skills; found {existing_count}.")

    shutil.copytree(
        source, root / "v47", dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "test-output"),
    )
    for item in new_skills:
        destination = skill_root / item.parent.name
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, destination / "SKILL.md")

    # Keep the same V47 cumulative auditor in all versioned auditor locations.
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
    for version_number in range(37, 48):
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
    if final_count != 292:
        raise ValueError(f"Expected 292 native skills after V47 installation; found {final_count}.")
    print(f"PASS: installed V47; cumulative native skills={final_count}.")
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
