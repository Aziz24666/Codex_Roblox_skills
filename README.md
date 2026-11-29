# Roblox Codex Game Studio Kit

[![V48 Quality](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v48-quality.yml/badge.svg)](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v48-quality.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Current development: V48.0.0 — Ethical Monetization and Purchase Reliability.** The cumulative V1–V48 toolkit contains **296 native Codex skills**. V48 is in staging verification; [V47.0.0](https://github.com/Aziz24666/Codex_Roblox_skills/releases/tag/v47.0.0) remains the latest published release until V48 is explicitly released.

## What's new in V48

V48 adds four production-focused skills:

- **Ethical monetization and product catalogs:** choose game passes, developer products, and subscriptions by their actual lifecycle; clearly define known benefits; keep core gameplay complete without purchases; avoid competitive advantages and paid random rewards.
- **Developer-product receipt reliability:** one server-owned receipt architecture, PurchaseId idempotency, durable fulfillment, safe retry decisions, and recovery from duplicate delivery or storage failure.
- **Subscription entitlement lifecycle:** server-checked status, join and status-change reconciliation, term-bound benefit expiry, permanent pass migration, and platform parity.
- **Transparent shop UX and commerce analytics:** dynamic price display, clear recurring terms and benefits, accessible device-aware presentation, and a funnel that distinguishes prompt attempts from confirmed fulfillment.

It also adds an offline commerce-plan CLI:

    python .\v48\tools\v48.py doctor --root .
    python .\v48\tools\v48.py validate --root . --plan v48/examples/commerce-plan.example.json
    python .\v48\tools\v48.py audit --root . --plan v48/examples/commerce-plan.example.json --output .codex\reports\commerce-audit.json
    python .\v48\tools\v48.py fingerprint --root . --plan v48/examples/commerce-plan.example.json
    python .\v48\tools\v48.py compare --root . --baseline .codex\commerce\baseline.json --candidate .codex\commerce\candidate.json --output .codex\reports\commerce-diff.json

Start with AGENTS.md, INDEX_V48.md, the V48 CLI guide, and the example plan at v48/examples/commerce-plan.example.json.

## Cumulative skill totals

Historical cumulative totals retained for compatibility: V25 — 207 native Codex skills; V26 — 210 native Codex skills; V27 — 213 native Codex skills; V28 — 216 native Codex skills; V29 — 220 native Codex skills; V30 — 224 native Codex skills; V31 — 228 native Codex skills; V32 — 232 native Codex skills; V33 — 236 native Codex skills; V34 — 240 native Codex skills; V35 — 244 native Codex skills; V36 — 248 native Codex skills; V37 — 252 native Codex skills; V38 — 256 native Codex skills; V39 — 260 native Codex skills; V40 — 264 native Codex skills; V41 — 268 native Codex skills; V42 — 272 native Codex skills; V43 — 276 native Codex skills; V44 — 280 native Codex skills; V45 — 284 native Codex skills; V46 — 288 native Codex skills; V47 — 292 native Codex skills; V48 — 296 native Codex skills.

## Earlier production systems

- **V47.0.0:** first-session onboarding, contextual tutorials, funnel analytics, and accessible cross-device guidance.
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

## V48 validation boundaries

The CLI validates a declared commerce plan only. It does not execute Luau, confirm Roblox product or subscription IDs, contact MarketplaceService, verify real receipts, write DataStores, query live subscription status, check current prices, run Studio, or prove revenue, fairness outcomes, or player satisfaction. Its audit status is \`ready_for_studio_review\`, not "purchase verified".

Developer-product fulfillment must use a server receipt callback and durable idempotency; a closed purchase prompt is not proof of a successful purchase. Choose one supported receipt handler architecture, and verify current return enum values in the API reference. Subscription status must be checked on the server and reconciled when players join and when status changes. A transient API failure is not proof that a subscription is inactive.

V48 intentionally excludes paid random rewards and purchase patterns built on false scarcity, fake discounts, inaccurate/restarting countdowns, guilt, or pressure prompts. Paid benefits should be known before purchase, optional purchases must not obstruct the core loop, and subscription benefits must remain consistent across supported platforms.

Run a published test experience for purchase, duplicate receipt, retry, reconnect, subscription status, expiry, and price-change scenarios. Test shop navigation on touch, gamepad, and keyboard/mouse, and complete a human policy and product-value review before release.

## Official references

- [Roblox monetization](https://create.roblox.com/docs/production/monetization)
- [MarketplaceService API](https://create.roblox.com/docs/reference/engine/classes/MarketplaceService)
- [Developer products](https://create.roblox.com/docs/production/monetization/developer-products)
- [Passes](https://create.roblox.com/docs/production/monetization/passes)
- [Subscriptions](https://create.roblox.com/docs/production/monetization/subscriptions)
- [Regional pricing](https://create.roblox.com/docs/production/monetization/regional-pricing)
- [Price optimization](https://create.roblox.com/docs/production/monetization/price-optimization)
