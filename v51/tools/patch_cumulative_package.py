#!/usr/bin/env python3
"""Install V51 architecture tooling into the published V50 cumulative package."""
from __future__ import annotations

import argparse
import importlib.util
import shutil
from pathlib import Path

MARKER = "<!-- V51_UNIFIED_FOUNDATION -->"
GUIDANCE = """<!-- V51_UNIFIED_FOUNDATION -->
## V51 unified foundation guardrails

Keep toolkit and game project roots separate. Use the canonical registry to discover and validate skills; never invent missing entries or call a partial registry complete. Installed copies take precedence over versioned sources, and content collisions remain visible. Hydrate only from the pinned V50.0.0 archive after SHA-256 verification. Preserve user-owned and locally modified project skill files. Keep project config, install manifest, registry output, and task plans inside the selected project. Treat deterministic planner suggestions as proposals, not proof of execution. V51 does not execute Luau, edit game source, open Studio, test live services, or publish Roblox experiences.
"""


def load_registry_module(path: Path):
    spec = importlib.util.spec_from_file_location("v51_registry", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Could not load V51 registry tool: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def patch(package_root: Path, source_root: Path) -> dict[str, int]:
    root = package_root.expanduser().resolve()
    source = source_root.expanduser().resolve()
    if not root.is_dir() or not source.is_dir():
        raise ValueError("Both package-root and source-root must be existing directories.")
    version_source = source / "v51"
    version_file = version_source / "VERSION"
    if not version_file.is_file() or version_file.read_text(encoding="utf-8").strip() != "51.0.0":
        raise ValueError("Source root must contain v51/VERSION set to 51.0.0.")
    current = root / "v51" / "VERSION"
    if current.is_file() and current.read_text(encoding="utf-8").strip() != "51.0.0":
        raise ValueError("Package already contains a different V51 version.")

    shutil.copytree(
        version_source,
        root / "v51",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "test-output", "reports"),
    )
    for relative in (
        "README.md", "INDEX.md", "INDEX_V51.md", "RELEASE_NOTES_V51.md",
        "AGENTS.md", "tools/registry.py",
    ):
        origin = source / relative
        if not origin.is_file():
            raise ValueError(f"Repository source is missing {relative}.")
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, destination)

    registry_source = root / "v51" / "tools" / "registry.py"
    root_registry = root / "tools" / "registry.py"
    if registry_source.read_bytes() != root_registry.read_bytes():
        raise ValueError("Root tools/registry.py differs from v51/tools/registry.py.")

    agents = root / "AGENTS.md"
    text = agents.read_text(encoding="utf-8")
    if MARKER not in text:
        agents.write_text(text.rstrip() + "\n\n" + GUIDANCE, encoding="utf-8")

    skills_root = root / ".agents" / "skills"
    skills = sorted(skills_root.glob("*/SKILL.md")) if skills_root.is_dir() else []
    if len(skills) != 304:
        raise ValueError(f"Expected 304 existing native skills from the V50 baseline; found {len(skills)}.")

    module = load_registry_module(registry_source)
    registry = module.build_registry(root)
    if not registry["complete"] or registry["skill_count"] != 304:
        details = " | ".join(registry["issues"][:20])
        raise ValueError(
            f"V51 registry is not complete: {registry['skill_count']}/{registry['expected_skill_count']}; "
            f"metadata issues={len(registry['issues'])}. Details: {details}"
        )
    registry["toolkit_root"] = "."  # portable when extracted to another machine
    manifest = root / ".roblox-codex" / "skill-registry.json"
    module.write_json(manifest, registry)

    required = (
        "v51/VERSION", "v51/INDEX_V51.md", "v51/README.md",
        "v51/tools/registry.py", "v51/tools/patch_cumulative_package.py",
        "v51/tools/audit_cumulative_package.py", "v51/tests/test_registry.py",
        "v51/schemas/skill-registry.schema.json", "v51/schemas/project-config.schema.json",
        "v51/examples/project-config.example.json", "v51/docs/TOOLKIT_PROJECT_SEPARATION.md",
        "v51/docs/REGISTRY_AND_INSTALLATION.md", ".roblox-codex/skill-registry.json",
    )
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        raise ValueError("Patched cumulative package is missing: " + ", ".join(missing))

    print("PASS: installed V51 foundation; native skill count remains 304; portable registry generated.")
    return {"skill_count": len(skills), "registry_records": registry["skill_count"], "registry_conflicts": len(registry["source_conflicts"])}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        patch(args.package_root, args.source_root)
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print("ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())