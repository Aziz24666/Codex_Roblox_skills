#!/usr/bin/env python3
"""Audit the reconstructed cumulative V1-V49 Roblox Codex package."""
from __future__ import annotations
import argparse
from pathlib import Path

EXPECTED_SKILLS=300
HISTORICAL=("207 native Codex skills","210 native Codex skills","213 native Codex skills","216 native Codex skills","220 native Codex skills","224 native Codex skills","228 native Codex skills","232 native Codex skills","236 native Codex skills","240 native Codex skills","244 native Codex skills","248 native Codex skills","252 native Codex skills","256 native Codex skills","260 native Codex skills","264 native Codex skills","268 native Codex skills","272 native Codex skills","276 native Codex skills","280 native Codex skills","284 native Codex skills","288 native Codex skills","292 native Codex skills","296 native Codex skills","300 native Codex skills")
SKILLS=("roblox-multi-place-release-coordination","roblox-release-compatibility-and-migration-gates","roblox-staged-rollout-and-rollback-rehearsals","roblox-release-evidence-and-operational-handoff")
REQUIRED=("AGENTS.md","README.md","LICENSE","INDEX.md",*(f"INDEX_V{n}.md" for n in range(37,50)),"tools/repository_audit.py",
 "v49/VERSION","v49/INDEX_V49.md","v49/tools/v49.py","v49/tools/patch_cumulative_package.py","v49/tools/audit_cumulative_package.py",
 "v49/tests/test_v49.py","v49/tests/requirements-test.txt","v49/schemas/release-plan.schema.json","v49/examples/release-plan.example.json",
 "v49/docs/RELEASE_ORCHESTRATION_GUIDE.md",*(f".agents/skills/{name}/SKILL.md" for name in SKILLS))

def audit(root:Path)->list[str]:
    root=root.expanduser().resolve()
    if not root.is_dir(): return ["Package root is not a directory."]
    issues=[f"Missing required file: {p}" for p in REQUIRED if not (root/p).is_file()]
    skill_root=root/".agents"/"skills"; skills=list(skill_root.glob("*/SKILL.md")) if skill_root.is_dir() else []
    if len(skills)!=EXPECTED_SKILLS: issues.append(f"Expected {EXPECTED_SKILLS} native skills; found {len(skills)}.")
    version=root/"v49"/"VERSION"; actual=version.read_text(encoding="utf-8").strip() if version.is_file() else ""
    if actual!="49.0.0": issues.append(f"Unexpected V49 version: {actual!r}.")
    readme=(root/"README.md").read_text(encoding="utf-8") if (root/"README.md").is_file() else ""
    if "V49.0.0" not in readme or "300 native Codex skills" not in readme: issues.append("README must describe V49.0.0 and 300 native skills.")
    missing=[label for label in HISTORICAL if label not in readme]
    if missing: issues.append("README is missing historical skill totals: "+", ".join(missing)+".")
    agents=(root/"AGENTS.md").read_text(encoding="utf-8") if (root/"AGENTS.md").is_file() else ""
    if "<!-- V49_RELEASE_ORCHESTRATION -->" not in agents: issues.append("AGENTS.md is missing V49 release-orchestration guidance.")
    for path in skills:
        body=path.read_text(encoding="utf-8")
        if body.startswith("---\n"):
            meta=body.splitlines()[1:3]
            if len(meta)<2 or not meta[0].startswith("name: ") or not meta[1].startswith("description: "):
                issues.append(f"Malformed skill metadata: {path.relative_to(root).as_posix()}")
    return issues

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--root",required=True,type=Path); a=p.parse_args()
    problems=audit(a.root)
    if problems:
        for item in problems: print("FAIL: "+item)
        return 1
    print("PASS: cumulative V1-V49 package audit (300 native skills)."); return 0

if __name__=="__main__": raise SystemExit(main())
