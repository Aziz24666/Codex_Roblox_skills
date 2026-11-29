# V48 — Transparent shop UX and commerce measurement

## Product presentation

Show the user what a product does before presenting a purchase prompt. State whether the entitlement is permanent, repeatable, or subscription-based, and for subscriptions show the recurring price and duration clearly. Use accessible product images, concise descriptions, readable text, clear focus order, and a reliable close action.

Fetch current prices dynamically. The MarketplaceService reference currently lists `GetProductInfoAsync` (with `GetProductInfo` deprecated) and `GetDeveloperProductsAsync`; use the current supported call for the chosen product type. For subscriptions, use the relevant subscription product information API. Handle failed lookups as a temporary unavailable state, not as a fabricated or stale price.

## Honest offer behavior

Do not use false scarcity, fake discounts, inaccurate or restarting timers, guilt, or high-pressure calls to action. Do not repeatedly reopen an offer after a player dismisses it. Do not make a shop overlay interrupt critical gameplay or turn the core loop into a paywall. The player must be able to close the shop and continue playing.

V48 excludes paid random rewards. A buyer should know the outcome and benefit before choosing to purchase. Avoid competitive power advantages and make sure free players retain a complete and enjoyable core experience.

## Accessible interaction

Support touch, gamepad, and keyboard/mouse where the experience supports them. Make the selected product obvious, keep the close action reachable, ensure navigation order is predictable, and use text or icons in addition to color. Test small screens, different aspect ratios, reduced motion, localization expansion, and focus restoration after the Roblox purchase prompt closes.

## Funnel semantics

Keep prompt activity distinct from a confirmed sale:
1. Shop surface eligible and shown.
2. Product details viewed.
3. Purchase prompt requested.
4. Platform prompt closed (attempt state only).
5. Server receipt confirmed (developer products).
6. Ownership or subscription status confirmed (passes/subscriptions).
7. Durable benefit fulfilled or entitlement reconciled.

Never count a prompt-close event as proof of purchase. Do not infer revenue from client UI events. Use server-confirmed transaction evidence and aggregate reports. Keep event dimensions minimal and do not capture chat, free text, or unrelated personal data.

Review conversion alongside player feedback, support contacts, refund signals where available, retention, and whether players understand what they receive. A purchase metric is not a substitute for product quality or trust.

## References

- https://create.roblox.com/docs/production/monetization
- https://create.roblox.com/docs/production/monetization/regional-pricing
- https://create.roblox.com/docs/production/monetization/price-optimization
- https://create.roblox.com/docs/reference/engine/classes/MarketplaceService
