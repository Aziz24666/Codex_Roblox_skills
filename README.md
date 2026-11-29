# Roblox Codex Game Studio Kit

[![V50 Quality](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v50-quality.yml/badge.svg)](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v50-quality.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Current development: V50.0.0 — Autonomous Game Development Orchestration.** The cumulative V1–V50 toolkit contains **304 native Codex skills**.

## What's new in V50

V50 is the roadmap's final integration release. It coordinates the toolkit into a project-aware build, test, and ship workflow through four new skills:

- **Project reconnaissance and health:** bounded, read-only mapping of files, tooling, Luau signals, service boundaries, and verification gaps.
- **Task decomposition and skill routing:** dependency-aware task graphs and transparent routing to installed Codex skills.
- **Recoverable implementation orchestration:** task checkpoints, plan fingerprints, safe relative evidence paths, and resumable progress records.
- **Evidence-driven release readiness:** structured completion reports that distinguish static checks, automated tests, Studio validation, live-game verification, and human approvals.

The unified project CLI:

    python tools/project.py doctor --root .
    python tools/project.py analyze --root . --output reports/project-analysis.json
    python tools/project.py plan --root . --request "Implement a co-op checkpoint system" --output reports/plan.json
    python tools/project.py validate --root . --plan reports/plan.json
    python tools/project.py checkpoint --root . --plan reports/plan.json --journal reports/checkpoints.json --task reconnaissance --status in_progress
    python tools/project.py report --root . --plan reports/plan.json --journal reports/checkpoints.json --output reports/readiness.json

V50 contains **304 native Codex skills** across the cumulative V1–V50 toolkit.

## Cumulative skill totals

Historical cumulative totals retained for compatibility: V25 — 207 native Codex skills; V26 — 210 native Codex skills; V27 — 213 native Codex skills; V28 — 216 native Codex skills; V29 — 220 native Codex skills; V30 — 224 native Codex skills; V31 — 228 native Codex skills; V32 — 232 native Codex skills; V33 — 236 native Codex skills; V34 — 240 native Codex skills; V35 — 244 native Codex skills; V36 — 248 native Codex skills; V37 — 252 native Codex skills; V38 — 256 native Codex skills; V39 — 260 native Codex skills; V40 — 264 native Codex skills; V41 — 268 native Codex skills; V42 — 272 native Codex skills; V43 — 276 native Codex skills; V44 — 280 native Codex skills; V45 — 284 native Codex skills; V46 — 288 native Codex skills; V47 — 292 native Codex skills; V48 — 296 native Codex skills; V49 — 300 native Codex skills; V50 — 304 native Codex skills.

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

## V50 verification boundaries

The V50 CLI uses bounded static inspection and deterministic keyword routing. It does not execute Luau, automatically edit source files, launch Roblox Studio, run multiplayer sessions, test live DataStores or marketplace flows, publish places, route production traffic, authenticate approvals, or prove evidence contents.

Checkpoint journals record task states and references to files that exist. They are tied to a plan fingerprint and support resumability; they are not a sandbox or an execution engine. A status of ready_for_human_release_review means all planned task records declare completion with evidence paths present. It is not a production release certificate.

Keep credentials outside the project reports and journal. Review all generated tasks and skill suggestions before implementation. Record unavailable Studio or live-service checks as pending and obtain human approval before publishing.

## Official references

- [Roblox place publishing](https://create.roblox.com/docs/cloud/guides/usage-place-publishing)
- [Roblox API keys](https://create.roblox.com/docs/cloud/auth/api-keys)
- [Roblox version history](https://create.roblox.com/docs/projects/version-history)
- [Experience configs](https://create.roblox.com/docs/production/configs)
- [Experience configs cloud guide](https://create.roblox.com/docs/cloud/guides/configs)
