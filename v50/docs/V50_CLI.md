# V50 unified project orchestration CLI

Run from a toolkit checkout or extracted cumulative package using Python 3.10 or later. The CLI uses only the standard library.

## Core workflow

    python tools/project.py doctor --root .
    python tools/project.py analyze --root . --output reports/project-analysis.json
    python tools/project.py plan --root . --request "Implement a co-op checkpoint system" --analysis reports/project-analysis.json --output reports/plan.json
    python tools/project.py validate --root . --plan reports/plan.json
    python tools/project.py report --root . --plan reports/plan.json --journal reports/checkpoints.json --output reports/readiness.json

The same commands can be run through v50/tools/project.py.

## Recoverable checkpoints

    python tools/project.py checkpoint --root . --plan reports/plan.json --journal reports/checkpoints.json --task reconnaissance --status in_progress
    python tools/project.py checkpoint --root . --plan reports/plan.json --journal reports/checkpoints.json --task reconnaissance --status completed --evidence reports/reconnaissance-evidence.json

A completed task requires an evidence file that exists under the project root. Dependencies must already be completed before a dependent task can be started or completed.

## Command behavior

- doctor checks required V50 files and Python runtime.
- analyze performs bounded read-only file and Luau signal inspection.
- plan creates a deterministic, skill-routed five-stage task graph.
- validate checks task IDs, skill installation, dependencies, cycles, secret fields, and safe execution-policy declarations.
- checkpoint atomically records a task status and evidence references against a plan fingerprint.
- report summarizes task states, pending work, missing evidence, and release-review status.

## Important status boundary

ready_for_human_release_review is not production-ready. It means all plan tasks are declared completed and evidence files exist. The CLI does not execute Luau, run Roblox Studio, test live services, publish places, authenticate approvals, or prove the evidence contents.
