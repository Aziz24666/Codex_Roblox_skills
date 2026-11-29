# Roblox Codex Game Studio Kit

[![V49 Quality](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v49-quality.yml/badge.svg)](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v49-quality.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Current development: V49.0.0 — Advanced Deployment and Release Orchestration.** The cumulative V1–V49 toolkit contains **300 native Codex skills**.

## What's new in V49

- **Multi-place release coordination:** place registry, dependency graph, per-place build hashes, operation polling, version confirmation, and partial-release recovery.
- **Cross-version compatibility gates:** old/new server and data compatibility, expand-and-contract migrations, config contracts, and rollback-safe writes.
- **Staged rollout and rollback rehearsal:** measurable promotion gates, stop conditions, manual approvals, and dependency-aware recovery.
- **Release evidence and operations handoff:** traceable CI/Studio/publish evidence, release ownership, alerts, runbooks, and escalation.

Offline release-plan CLI:

    python v49/tools/v49.py doctor --root .
    python v49/tools/v49.py validate --root . --plan v49/examples/release-plan.example.json
    python v49/tools/v49.py audit --root . --plan v49/examples/release-plan.example.json --output v49/reports/release-audit.json
    python v49/tools/v49.py fingerprint --root . --plan v49/examples/release-plan.example.json
    python v49/tools/v49.py compare --root . --baseline v49/examples/release-plan.example.json --candidate v49/examples/release-plan.example.json --output v49/reports/release-diff.json

Start with AGENTS.md, INDEX_V49.md, the V49 CLI guide in v49/docs, and v49/examples/release-plan.example.json.

## Cumulative skill totals

Historical cumulative totals retained for compatibility: V25 — 207 native Codex skills; V26 — 210 native Codex skills; V27 — 213 native Codex skills; V28 — 216 native Codex skills; V29 — 220 native Codex skills; V30 — 224 native Codex skills; V31 — 228 native Codex skills; V32 — 232 native Codex skills; V33 — 236 native Codex skills; V34 — 240 native Codex skills; V35 — 244 native Codex skills; V36 — 248 native Codex skills; V37 — 252 native Codex skills; V38 — 256 native Codex skills; V39 — 260 native Codex skills; V40 — 264 native Codex skills; V41 — 268 native Codex skills; V42 — 272 native Codex skills; V43 — 276 native Codex skills; V44 — 280 native Codex skills; V45 — 284 native Codex skills; V46 — 288 native Codex skills; V47 — 292 native Codex skills; V48 — 296 native Codex skills; V49 — 300 native Codex skills.

## Prior releases

- **V48.0.0:** ethical monetization, reliable developer-product receipts, subscription entitlement lifecycle, transparent shop UX, and commerce analytics.
- **V47:** accessible first-session onboarding, contextual tutorials, and onboarding funnel analytics.
- **V46:** deterministic procedural worlds, chunk lifecycle, device-aware budgets, and reproducible world validation.
- **V45:** quest/objective graphs, branching dialogue, quest-state integration, and narrative QA.
- **V44:** privacy-conscious playtest research, structured feedback coding, and player feedback triage.
- **V43:** native Roblox experiments, AnalyticsService instrumentation, and Open Cloud lifecycle guidance.
- **V42:** LiveOps event lifecycle, Experience Configs, safe feature-flag rollouts, and configuration compatibility.
- **V41:** matchmaking queues, parties/lobbies, cross-server coordination, and teleport/reconnect recovery.
- **V40:** profile lifecycle/session ownership, resilient saving, schema migrations, and idempotent rewards.
- **V39:** economy source/sink modeling, deterministic simulation, progression pacing, and fairness review.

All earlier skill releases and historical regression suites remain included in the cumulative archive.

## V49 verification boundaries

The CLI validates release-plan declarations and evidence states only. It does not call Roblox Open Cloud, publish place files, poll live operation IDs, confirm real place revisions, execute Studio, route player traffic, authenticate approvals, execute rollback, or prove production health. A status of ready_for_release_gate_review means the supplied manifest says its declared gates are satisfied; it is not a production deployment certificate.

A Roblox Assets API place upload is asynchronous. Each Operation ID must reach a terminal success state before recording the resulting revision and published state. Multi-place releases require independent confirmation for each place. Roblox version-history restore creates a new version and does not itself publish restored content to the live experience.

Keep Open Cloud credentials in protected CI secrets with minimum permissions. Never commit API keys, session cookies, or tokens to manifests or logs.

## Official references

- [Roblox place publishing](https://create.roblox.com/docs/cloud/guides/usage-place-publishing)
- [Roblox API keys](https://create.roblox.com/docs/cloud/auth/api-keys)
- [Roblox version history](https://create.roblox.com/docs/projects/version-history)
- [Experience configs](https://create.roblox.com/docs/production/configs)
- [Experience configs cloud guide](https://create.roblox.com/docs/cloud/guides/configs)
