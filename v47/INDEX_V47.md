# Roblox Codex Game Studio Kit — V47

V47.0.0 adds **4 new native Codex skills**, bringing the cumulative V1–V47 package to **292 native Codex skills**.

## V47 — First-Session Experience and Onboarding

- Player-first first-session architecture: a clear core-loop outcome, short milestone path, player agency, resumable guidance, and integration with existing progression/persistence systems.
- Contextual tutorial systems: event-driven hints, client presentation/server confirmation, lifecycle-safe UI, skip/replay, and input-aware guidance.
- Onboarding funnel analytics: stable sequential server-side milestone events using Roblox AnalyticsService, privacy-conscious measurement, and evidence-based iteration.
- Accessible cross-device onboarding: touch, gamepad, and keyboard/mouse guidance, input switching, readable alternatives, reduced motion, and responsive presentation.

## Offline plan validator

The V47 CLI validates a strict onboarding plan, step identifiers and ordering, contiguous analytics step numbers, server-verified milestones, skip/replay availability, per-input hints, accessibility declarations, server-authoritative progress persistence, privacy-conscious analytics defaults, and the playtest matrix. It can audit a plan and compare declared plan fingerprints.

## Limits

V47 validates declarations only. It does not execute Luau, inspect UI or remote handlers, write player data, run Studio, send AnalyticsService events, test hardware, inspect live funnel dashboards, or prove retention. AnalyticsService onboarding events are server-side and require a published experience; Studio cannot send those events. All earlier V1–V46 skills and historical regression suites remain included.
