# V49.0.0 — Advanced Deployment and Release Orchestration

## Added

Four native Codex skills:
- Multi-place release coordination with explicit Place IDs, dependency graphs, artifact digests, operation confirmation, and recovery order.
- Cross-version compatibility and migration gates for old/new servers, profile schemas, configs, and cross-place contracts.
- Human-gated staged rollout planning, stop conditions, and rollback rehearsal.
- Release evidence collection and operations handoff with owner, alert, and escalation records.

The V49 offline CLI adds:
- Strict Draft 2020-12 release-plan schema and semantic validation.
- Place key/ID uniqueness, start-place, dependency, cycle, artifact digest, and version checks.
- Semantic-version and data read/write compatibility checks.
- Ordered rollout percentages, thresholds, minimum samples, and mandatory human promotion gates.
- Rollback target alignment, human approval, and rehearsal-state checks.
- Required evidence categories and secret/path-traversal protection.
- Canonical design fingerprints, structural comparison, and machine-readable release-gate reports.
- Cumulative V48-to-V49 overlay installer and 300-skill package auditor.

## Important limitations

The CLI validates declarations only. It does not call Roblox Open Cloud, upload a place, poll a live publish operation, verify a resulting place version, execute Roblox Studio, route player traffic, authenticate human approvals, execute rollback, or verify production health. A percentage in the plan is a declared target unless a separate verified mechanism controls exposure.

Roblox Assets API place publishing is asynchronous. Record and poll each operation independently; capture the resulting revision and published state. Version-history restore creates a new place version and does not automatically publish that restored version to the live experience.

## Compatibility

V49 retains the published V1–V48 package and adds four native skills, increasing the cumulative skill count from 296 to 300.

## Release gate

Run CI, the cumulative package auditor, and historical regression suites. Complete Roblox Studio and published-test-experience checks, per-place operation and revision confirmation, data compatibility review, rollback rehearsal, and human release/operations approval before production deployment.
