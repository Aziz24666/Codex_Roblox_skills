---
name: roblox-transparent-shop-ux-and-commerce-analytics
description: Build accessible, transparent Roblox shops with dynamic price display, optional purchase flows, fair messaging, and privacy-conscious commerce measurement.
---

# Transparent shop UX and commerce analytics

A shop should explain the product, price, duration, and effect before opening the Roblox purchase prompt. Make the choice deliberate and reversible until the platform prompt is confirmed. The interface must remain understandable on touch, gamepad, and keyboard/mouse, and players must be able to close the shop and continue playing.

## Present accurate information

Fetch current product information and price through supported MarketplaceService APIs. The current MarketplaceService reference marks `GetProductInfo` as deprecated and lists `GetProductInfoAsync`; use current APIs such as `GetProductInfoAsync` or `GetDeveloperProductsAsync` as appropriate, and verify behavior against the current API reference. Do not hard-code price text. Managed pricing and price optimization can cause different users or regions to see different valid prices, so the client presentation must reflect the price supplied for that user while the platform prompt remains authoritative.

For subscriptions, make recurring duration and price clear before prompting. Explain what is included and what happens when a term ends. Show whether an item is permanent, repeatable, or term-bound. Ensure product names and descriptions do not promise benefits that the server does not actually grant.

## Keep offers optional and honest

Never block core gameplay behind a shop overlay. Do not interrupt a player's critical action with a purchase prompt, or repeatedly reopen a dismissed offer. Do not claim that inventory is scarce when it is not, fabricate discounts, or use countdowns that restart. Avoid guilt, urgency, fear-of-missing-out, confusing button labels, or any other pressure that undermines a deliberate choice. Use calm labels such as "View item" or "See price" and make "Close" clear.

Do not create a paid random reward mechanic. Keep the outcome known before purchase. Use a product-value review to check that free players can still understand and enjoy the core loop and that optional purchases do not confer an unfair competitive advantage.

## Design inclusive, accessible commerce UI

Use responsive layouts, clear focus order, large touch targets, readable text, strong contrast, non-color-only status signals, and gamepad navigation. Announce product name, price, duration, and confirmation state to assistive technology where supported. Do not rely on hover-only interactions, tiny close icons, animation, sound, or color alone. Test the shop at small screen sizes and with reduced-motion settings.

## Measure the complete funnel

Separate each stage in your event design:
- Eligible shop surface viewed.
- Product detail viewed.
- Purchase prompt requested.
- Platform prompt closed (attempt outcome only; not proof of purchase).
- Server receipt confirmed for a developer product.
- Entitlement ownership/status confirmed for a pass or subscription.
- Durable benefit successfully fulfilled.
- Subscription status changed or term expired.

Do not report prompt closures as successful purchases. For developer products, use the server receipt path to confirm fulfillment. For passes and subscriptions, query ownership/status on the server. Keep events aggregate and privacy-minimal; do not collect chat, free text, or unrelated personal information. Avoid event dimensions that reveal sensitive player attributes.

## Test and review

Validate prices after managed-pricing changes, compare product descriptions with actual grants, test purchase cancellation and error states, and verify that a returning player sees current ownership. Cover touch, gamepad, keyboard/mouse, localization expansion, high-contrast alternatives, and small screens. Review support tickets and player feedback alongside revenue metrics. A higher prompt or conversion count is not a success if players feel misled or cannot access the advertised benefit.

The V48 plan validator does not inspect live UI, price feeds, policy eligibility, real prompts, or analytics dashboards. Require published-experience and real-device checks plus human policy review.

## Official references

- https://create.roblox.com/docs/production/monetization
- https://create.roblox.com/docs/production/monetization/regional-pricing
- https://create.roblox.com/docs/production/monetization/price-optimization
- https://create.roblox.com/docs/reference/engine/classes/MarketplaceService
