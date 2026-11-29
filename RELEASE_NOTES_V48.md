# V48.0.0 — Ethical Monetization and Purchase Reliability

## Added

Four native Codex skills covering:
- Fair, player-first product catalogs for game passes, developer products, and subscriptions.
- Server-authoritative, idempotent developer-product receipt fulfillment and recovery.
- Subscription eligibility, status reconciliation, benefit parity, cancellation awareness, and expiry handling.
- Transparent shop presentation, dynamically sourced prices, privacy-conscious commerce analytics, and cross-device QA.

The V48 offline CLI adds:
- Strict JSON Schema and semantic validation for commerce plans.
- Product ID/key uniqueness and product-kind-specific ID rules.
- Consistency checks for repeatability, recurring entitlements, and non-competitive benefits.
- Receipt-handler ownership, PurchaseId idempotency, durable-write, retry, and decision checks.
- Server-only entitlement checks and subscription lifecycle declarations.
- Transparent price/benefit presentation and anti-pressure UX requirements.
- Purchase, duplicate-delivery, recovery, subscription, price-change, accessibility, and platform-parity test declarations.
- Canonical SHA-256 fingerprints and baseline/candidate comparison.

## Fairness and player safety

V48 intentionally excludes paid random rewards and purchase patterns based on false scarcity, misleading discounts, restarting countdowns, or pressure prompts. Paid products must clearly describe their benefits and prices before a purchase prompt. Optional purchases must not obstruct the core gameplay loop or provide a competitive advantage.

## Compatibility

V48 retains all V1–V47 capabilities and adds four new skills, increasing the cumulative count from 292 to 296.

## Verification boundaries

The CLI validates a declared commerce plan and its test checklist only. It does not execute Luau, validate live product IDs, contact MarketplaceService, confirm real purchase receipts, inspect DataStores, query subscription state, test Creator Hub configuration, or prove revenue or player satisfaction. Run Studio and published-experience tests with test products, review receipt redelivery and recovery, verify benefits across supported devices, and complete human policy review before release.
