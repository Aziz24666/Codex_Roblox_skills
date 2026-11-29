# V48 — Monetization architecture and catalog

## Objective

A commerce system is a set of product definitions, purchase prompts, durable transaction handling, and entitlement checks. A shop UI alone is not a monetization architecture. Design one canonical catalog and route each transaction to the existing profile, inventory, and entitlement services.

## Product semantics

| Roblox product | Intended lifecycle | Server authority |
|---|---|---|
| Game pass | Permanent, one-time ownership | Check ownership through MarketplaceService |
| Developer product | Repeatable purchase | Fulfill each receipt idempotently |
| Subscription | Recurring, term-bound benefits | Query current subscription status and reconcile changes |

Do not re-label a repeatable developer product as a permanent entitlement. Do not model a subscription as a permanent pass. Define a stable internal product key, Roblox ID, product type, exact benefit, repeatability, price source, and rollout state for every entry.

## Canonical catalog

Keep internal product keys stable and map them to Roblox IDs in server-owned configuration. The client may request a product prompt, but the server decides which product IDs are valid and which benefits can be granted. Reject unknown IDs and unexpected product types. Validate that pass and developer-product IDs belong to the current experience and that subscription identifiers are the correct IDs from Creator Hub.

Store product presentation separately from entitlement state. Localize names and descriptions without changing the internal product key. Avoid maintaining separate catalogs in UI scripts, receipt scripts, and profile scripts; they will drift.

## Value and player fairness

Prefer optional cosmetics, social expression, decorative customization, and clear supporter benefits. Keep core gameplay complete for players who do not buy anything. V48 requires product outcomes to be known before purchase and excludes paid random rewards and competitive-power advantages.

Do not use false scarcity, fake discounts, misleading countdowns, recurring popups, guilt language, or confusing prompts. The Roblox monetization guidance requires honest, user-friendly presentation and discourages high-pressure language, especially toward minors. A high conversion number is not a justification for a confusing or unfair offer.

## Prices and managed pricing

Do not hard-code displayed prices. Use current MarketplaceService methods, such as `GetProductInfoAsync` or `GetDeveloperProductsAsync`, for product details and prices where appropriate. Use subscription information APIs for subscription offers. Handle loading and lookup errors without inventing a value. The Roblox platform purchase prompt remains the final authority for the amount charged.

Managed pricing can change the amount displayed for eligible users and regions. The shop must show the correct current price for the current user rather than a stale global label. Verify the current Creator Hub settings and current API docs before shipping a pricing change.

## Integration boundaries

Use the existing player profile/session ownership system. Keep permanent passes, repeatable receipts, and term-limited subscriptions as separate entitlement sources. A single entitlement service should combine these sources into effective player capabilities without allowing the client to write ownership.

Treat the purchase UI as a request surface. It may ask the server for a catalog entry and request a Roblox prompt, but it cannot grant inventory, currency, access, or status. Server-side entitlement checks protect every meaningful benefit.

## Failure handling

Document which service owns receipt registration, which service owns the durable grant, how duplicate receipts are detected, what happens when the player leaves, and how support staff reconcile a failed grant. Test shutdowns, retries, and data-store errors. Never acknowledge a developer-product receipt before the benefit and receipt state are durably committed.

## Evidence boundary

The V48 plan is a static design contract. It does not validate Roblox IDs, Creator Hub configuration, MarketplaceService responses, or actual purchase behavior. Use a published test experience for live purchase and subscription verification.
