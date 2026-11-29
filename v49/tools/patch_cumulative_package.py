#!/usr/bin/env python3
"""Install V49 into a published V48 cumulative Roblox Codex package."""
from __future__ import annotations
import argparse, shutil
from pathlib import Path

MARKER = "<!-- V49_RELEASE_ORCHESTRATION -->"
GUIDANCE = """<!-- V49_RELEASE_ORCHESTRATION -->
## V49 release-orchestration guardrails

Validate the V49 release manifest before multi-place deployment. Confirm every place upload independently by polling its operation to a terminal result and verifying its revision/published state. Do not infer an atomic multi-place release. Keep API credentials in protected secrets, never in plans or logs. Roblox version-history restore creates a new place version and does not itself publish it. A percentage in a plan is not a traffic-routing mechanism. The V49 offline report validates declarations only; it cannot authenticate approvals or prove a Studio test, publish, rollback, or production rollout.
"""

def patch(package_root: Path, source_root: Path) -> int:
    root=package_root.expanduser().resolve(); source=source_root.expanduser().resolve()
    if not root.is_dir() or not source.is_dir(): raise ValueError("Both roots must be existing directories.")
    version_source=source/"v49"
    if not (version_source/"VERSION").is_file(): raise ValueError("Source root is missing v49/VERSION.")
    version=(version_source/"VERSION").read_text(encoding="utf-8").strip()
    if version!="49.0.0": raise ValueError(f"Expected V49 49.0.0, found {version!r}.")
    existing=root/"v49"/"VERSION"
    if existing.is_file() and existing.read_text(encoding="utf-8").strip()!=version:
        raise ValueError("Package already contains a different V49 version.")
    shutil.copytree(version_source,root/"v49",dirs_exist_ok=True,ignore=shutil.ignore_patterns("__pycache__","*.pyc",".pytest_cache","reports"))
    source_skills=sorted((version_source/"skills").glob("*/SKILL.md"))
    if len(source_skills)!=4: raise ValueError(f"Expected four V49 skill sources, found {len(source_skills)}.")
    skill_root=root/".agents"/"skills"; skill_root.mkdir(parents=True,exist_ok=True)
    for item in source_skills:
        target=skill_root/item.parent.name; target.mkdir(parents=True,exist_ok=True); shutil.copy2(item,target/"SKILL.md")
    for rel in ("README.md","INDEX.md","INDEX_V49.md","RELEASE_NOTES_V49.md","AGENTS.md","tools/repository_audit.py"):
        origin=source/rel
        if not origin.is_file(): raise ValueError(f"Source root is missing {rel}.")
        target=root/rel; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(origin,target)
    for n in range(37,50):
        for name in (f"INDEX_V{n}.md",f"RELEASE_NOTES_V{n}.md"):
            origin=source/name
            if origin.is_file(): shutil.copy2(origin,root/name)
        target=root/f"v{n}"/"tools"/"audit_cumulative_package.py"
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(version_source/"tools"/"audit_cumulative_package.py",target)
    agents=root/"AGENTS.md"; current=agents.read_text(encoding="utf-8")
    if MARKER not in current: agents.write_text(current.rstrip()+"\n\n"+GUIDANCE,encoding="utf-8")
    count=len(list(skill_root.glob("*/SKILL.md")))
    if count!=300: raise ValueError(f"Expected 300 native skills after V49 installation; found {count}.")
    print(f"PASS: installed V49; cumulative native skills={count}.")
    return count

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package-root",required=True,type=Path); p.add_argument("--source-root",required=True,type=Path)
    a=p.parse_args()
    try: patch(a.package_root,a.source_root); return 0
    except (OSError,ValueError) as exc: print("ERROR: "+str(exc)); return 2

if __name__=="__main__": raise SystemExit(main())
