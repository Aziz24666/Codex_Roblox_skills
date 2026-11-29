# V48 — Subscription entitlements and lifecycle

## Subscription is term-bound

Subscriptions auto-renew. Benefits are valid only while the current Roblox subscription status says the user is subscribed. Provide the same benefits for a given plan across platforms, make price and duration clear, and honor the described offering for the paid term. Do not direct players from inside Roblox to purchase on another platform.

Roblox does not support mutually exclusive subscription tiers within one experience. Multiple distinct subscriptions can be owned simultaneously. Design benefit sets so that overlap is predictable and documented.

## Server-side status

Use `MarketplaceService:GetUserSubscriptionStatusAsync(player, subscriptionId)` from the server. A failed request is an unknown state, not proof of inactivity. Protect status calls with `pcall` and apply bounded retry/backoff. Keep a temporary service error from silently revoking a benefit that was already confirmed active.

Reconcile when:
- A player joins.
- `Players.UserSubscriptionStatusChanged` fires for a subscription the experience owns.
- A purchase prompt completes or the experience receives a relevant lifecycle callback.
- A recovery path identifies stale entitlement state.

The status-change event can catch a purchase made through the experience's Store page while the player is already in-game. The server still verifies status using the MarketplaceService API.

## Entitlement state and expiry

Represent each entitlement as a stable subscription ID, status, last confirmed check, and benefit schema version. Active status grants the defined term-bound benefits. Inactive status removes only subscription benefits. Preserve permanent pass ownership, earned progress, purchased cosmetics, and unrelated profile data.

When migrating a permanent game pass to a subscription, preserve the permanent benefit for all previous pass owners. Check the pass entitlement before applying subscription expiry logic. A subscription migration must never silently remove a benefit a player already owns permanently.

## Availability and platform parity

Only show a subscription offer where it is supported for the player's region and platform. The purchase button may prompt the platform, but the server is responsible for status checks and protected benefits. The same subscription must deliver the same advertised benefits regardless of where it was purchased.

## Verification

Use a published test experience and test join reconciliation, status changes, cancellation, expiry, service failures, multiple subscriptions, pass-to-subscription migration, and cross-platform benefit parity. Studio mocks are not sufficient to prove live billing or status behavior.

## Official reference

https://create.roblox.com/docs/production/monetization/subscriptions
