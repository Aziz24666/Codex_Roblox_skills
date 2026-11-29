# V50 — Autonomous Game Development Orchestration

V50 is the final integration milestone of the V40–V50 roadmap. It adds four native skills and the unified project orchestration CLI.

## Four new skills

- roblox-autonomous-project-reconnaissance-and-health
- roblox-task-decomposition-and-skill-routing
- roblox-recoverable-implementation-orchestration
- roblox-evidence-driven-release-readiness-and-handoff

## Unified CLI

Run from a toolkit checkout or cumulative archive:

    python tools/project.py doctor --root .
    python tools/project.py analyze --root . --output reports/project-analysis.json
    python tools/project.py plan --root . --request "Implement a co-op checkpoint system" --output reports/plan.json
    python tools/project.py validate --root . --plan reports/plan.json
    python tools/project.py report --root . --plan reports/plan.json --journal reports/checkpoints.json --output reports/readiness.json

For recoverable progress, use the additional checkpoint command with a stable task ID, status, journal path, and evidence file.

## What V50 coordinates

1. Read-only project reconnaissance and architecture mapping.
2. Request decomposition into a dependency-aware task graph.
3. Transparent routing to installed Codex skills.
4. Bounded implementation with plan-bound resumable checkpoints.
5. Automated/static/Studio evidence collection and release-readiness reporting.
6. Human-reviewed handoff, unresolved risk ownership, and production approval.

## Cumulative compatibility

V50 retains all V1–V49 skills and adds four, taking the cumulative count from 300 to **304 native Codex skills**.

## Verification boundaries

The scanner and router use static heuristics. The CLI does not execute Luau, edit game source, open Studio, run live multiplayer tests, query production services, publish places, or authenticate approvals. A readiness report summarizes declared task states and local evidence paths; it is not proof of test execution or production approval.
