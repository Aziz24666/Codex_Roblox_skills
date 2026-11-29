# V50.0.0 — Autonomous Game Development Orchestration

## Added

Four roadmap skills:
- Project reconnaissance and health mapping.
- Dependency-aware task decomposition and deterministic skill routing.
- Recoverable implementation orchestration with plan-bound checkpoint journals.
- Evidence-driven release readiness and human handoff.

Unified project CLI:
- doctor: validate the installed V50 CLI and runtime.
- analyze: bounded read-only inventory and Luau API-signal scan.
- plan: generate a five-stage dependency graph with installed-skill suggestions.
- validate: check task IDs, dependencies, cycles, skill references, and execution policy.
- checkpoint: record resumable task state and existing evidence paths atomically.
- report: summarize completion, blockers, missing evidence, and human-review status.

## Safeguards

- Static inspection only; project code is never executed.
- Project traversal skips symlinks and common generated/vendor directories, and applies file/byte limits.
- Potential credential files are named in findings but not read.
- Plans use safe relative paths and reject credential-shaped fields.
- Task graph and skill references are validated before progress is recorded.
- Checkpoint journals are atomic, idempotent by event ID, and bound to a plan fingerprint.
- A completed task requires an evidence file that exists.
- The report distinguishes human release review from actual publishing or Studio verification.

## Compatibility

V50 preserves the published V1–V49 cumulative toolkit and adds four native skills, increasing the native skill count from 300 to 304.

## Important limitations

V50 does not autonomously edit project source, execute Luau, run tests, open Roblox Studio, test live multiplayer, query DataStores, publish places, route player traffic, authenticate approvals, or verify evidence contents. A report of ready_for_human_release_review is a handoff state only; production decisions remain with responsible humans.

## Release gate

Run cross-platform tests, the V26–V50 regression suites, all cumulative audits, project CLI smoke tests, 304-skill verification, and ZIP/TAR.XZ equivalence plus SHA-256 checks before publication.
