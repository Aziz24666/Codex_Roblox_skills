# Roblox Codex Game Studio Kit

[![V47 Quality](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v47-quality.yml/badge.svg)](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v47-quality.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Current development: V47.0.0 — First-Session Experience and Onboarding.** The cumulative V1–V47 toolkit contains **292 native Codex skills**. V47 is staged for cross-platform and cumulative verification; its versioned GitHub Release is created only after the verified release commit reaches main.

[Latest published baseline: V46.0.0](https://github.com/Aziz24666/Codex_Roblox_skills/releases/tag/v46.0.0).

## What's new in V47

V47 adds four production-focused skills:

- **First-session onboarding architecture:** define the core player outcome, short milestones, player agency, recoverable guidance, and clean boundaries with existing quest and persistence systems.
- **Contextual tutorials:** event-driven prompts, server-verified completion, lifecycle-safe UI, skip/replay, and device-aware controls.
- **Onboarding funnel analytics:** stable sequential milestones using Roblox AnalyticsService, privacy-conscious instrumentation, and evidence-based iteration.
- **Accessible cross-device onboarding:** touch, gamepad, and keyboard/mouse hints, preferred-input adaptation, readable alternatives, reduced motion, and responsive layouts.

It also adds an offline CLI:

    python .\v47\tools\v47.py doctor --root C:\Path\To\YourGame
    python .\v47\tools\v47.py validate --root C:\Path\To\YourGame --plan .codex\onboarding\onboarding-plan.json
    python .\v47\tools\v47.py audit --root C:\Path\To\YourGame --plan .codex\onboarding\onboarding-plan.json --output .codex\reports\onboarding-audit.json
    python .\v47\tools\v47.py compare --root C:\Path\To\YourGame --baseline .codex\onboarding\baseline.json --candidate .codex\onboarding\candidate.json --output .codex\reports\onboarding-diff.json

Start with AGENTS.md, INDEX_V47.md, the V47 CLI guide, and the example plan at v47/examples/onboarding-plan.example.json.

## Cumulative skill totals

Historical cumulative totals retained for compatibility: V25 — 207 native Codex skills; V26 — 210 native Codex skills; V27 — 213 native Codex skills; V28 — 216 native Codex skills; V29 — 220 native Codex skills; V30 — 224 native Codex skills; V31 — 228 native Codex skills; V32 — 232 native Codex skills; V33 — 236 native Codex skills; V34 — 240 native Codex skills; V35 — 244 native Codex skills; V36 — 248 native Codex skills; V37 — 252 native Codex skills; V38 — 256 native Codex skills; V39 — 260 native Codex skills; V40 — 264 native Codex skills; V41 — 268 native Codex skills; V42 — 272 native Codex skills; V43 — 276 native Codex skills; V44 — 280 native Codex skills; V45 — 284 native Codex skills; V46 — 288 native Codex skills; V47 — 292 native Codex skills.

## Earlier production systems

- **V46:** deterministic procedural worlds, chunk lifecycle, device-aware budgets, and reproducible world validation.
- **V45:** quest/objective graphs, branching dialogue, quest-state integration, and narrative QA.
- **V44:** privacy-conscious playtest research, structured feedback coding, descriptive summaries, and human-owned feedback triage.
- **V43:** native Roblox experiments, AnalyticsService instrumentation, experiment reviews, and Open Cloud lifecycle guidance.
- **V42:** LiveOps event lifecycle, Experience Configs, safe feature-flag rollouts, and configuration compatibility.
- **V41:** matchmaking queues, parties/lobbies, cross-server coordination, and teleport/reconnect recovery.
- **V40:** profile lifecycle/session ownership, resilient saving, schema migrations, and idempotent rewards.
- **V39:** economy source/sink modeling, deterministic simulation, progression pacing, and fairness review.
- **V38:** incident triage, privacy-safe service health, approved mitigation/recovery, and communications.
- **V37:** project reconnaissance, feature dependency planning, scoped implementation, and evidence-based handoff.

All earlier skill releases and historical regression suites remain included in the cumulative archive.

## V47 validation boundaries

The CLI validates declared onboarding plans only. It does not execute Luau, inspect PlayerGui or RemoteEvents, write DataStores, run Studio, send AnalyticsService events, inspect live funnel dashboards, test hardware, or prove retention. Roblox's onboarding funnel events are server-side and require a published experience; Studio cannot send those events. Step numbers should remain stable and contiguous because skipped intermediate numbers can be counted as completed. The V47 example disables custom analytics fields by default and keeps player-facing tutorials skippable and replayable.

Run Studio and real-device playtests for UI lifecycle, focus, touch targets, input switching, reconnect, skip/replay, and accessibility settings. Verify actual analytics in a published test experience. Use funnel data as diagnostic evidence alongside observed playtests, not as proof of why players leave.

## Official references

- [Roblox onboarding design](https://create.roblox.com/docs/production/game-design/onboarding)
- [Roblox funnel events](https://create.roblox.com/docs/production/analytics/funnel-events)
- [Roblox AnalyticsService reference](https://create.roblox.com/docs/reference/engine/classes/AnalyticsService)
- [Roblox input](https://create.roblox.com/docs/input)
- [Roblox gamepad input](https://create.roblox.com/docs/input/gamepad)
- [Roblox cross-platform development](https://create.roblox.com/docs/projects/cross-platform)
- [Roblox instance streaming](https://create.roblox.com/docs/workspace/streaming)
