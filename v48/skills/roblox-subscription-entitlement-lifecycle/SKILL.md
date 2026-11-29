---
name: roblox-subscription-entitlement-lifecycle
description: Build reliable Roblox subscription entitlements with server-side status checks, lifecycle reconciliation, benefit parity, and clear recurring-offer presentation.
---

# Subscription entitlement lifecycle

A subscription is a recurring agreement, not a permanent pass. The experience must honor the described benefits for the full active term and stop granting term-bound benefits when the subscription is no longer active. Treat Roblox subscription status as the source of truth; do not infer entitlement from a purchase button, client state, or an old local flag.

## Define the subscription before implementation

Give each subscription a concise name, distinct benefits, clear price, billing duration, and plain-language description. Avoid confusing overlapping offers. Roblox subscriptions are auto-renewing, and an experience can have multiple subscriptions owned simultaneously; mutually exclusive Bronze/Silver/Gold-style tiers are not supported as exclusive ownership. Design benefit sets that remain coherent when a player owns more than one subscription.

Roblox requires the same benefits across platforms and devices for a given subscription. Do not direct players from inside the Roblox app to buy on another platform. Do not require extra tasks after payment before the player receives the advertised benefits. Honor the offering for the full term.

## Reconcile server-side status

Use `MarketplaceService:GetUserSubscriptionStatusAsync(player, subscriptionId)` on the server to check current status. Handle API failures separately from an inactive subscription: a failed lookup is unknown, not proof that the user is unsubscribed. Keep an existing entitlement intact during a transient status-service failure until a successful authoritative reconciliation or a reviewed policy says otherwise.

Check status on player join and listen to `Players.UserSubscriptionStatusChanged` for relevant subscription changes. Reconcile status after a purchase prompt or a subscription change rather than trusting the prompt's UI callback. Offer subscription purchase prompts only where the product is available for the player's supported region and platform.

## Model term-bound benefits explicitly

Represent entitlement state with the subscription ID, active/inactive/unknown status, last successful verification time, and the product/benefit schema version. Grant or refresh a benefit only after an authoritative active status is confirmed. When status becomes inactive, revoke only the benefits that are contractually tied to that subscription. Preserve independent purchases, earned content, and permanent game-pass benefits.

If a subscription replaces an existing pass, preserve benefits for existing pass owners. During migration, check the permanent pass entitlement before applying the subscription-only expiry rule. Avoid a migration that silently removes a permanent benefit from someone who already owns it.

## Failure and concurrency behavior

Wrap asynchronous status queries in a protected call and define a bounded retry/backoff policy. Do not let a temporary network or service error cause a player to lose a benefit. Make repeated active-status events idempotent. Make repeated inactive-status events idempotent. Reconcile again on join so missed status events do not leave stale entitlements forever.

Keep server authority for every protected benefit. A client may render a subscribed badge or shop state, but it must not set its own entitlement, currency, inventory, or access permissions. Use the existing profile lifecycle and avoid competing sources of truth.

## Test matrix

Test initial subscription purchase, purchase through the experience's Store page while already in-game, player rejoin, status API failure, active-to-inactive transition, cancellation before expiry, expiry after the paid term, multiple distinct subscriptions, pass-to-subscription migration, unsupported regions/platforms, and consistent benefit delivery across desktop, mobile, and console. Record a manual test trace for the real published test experience; Studio-only mocks are not proof of live subscription behavior.

The V48 validator checks declared lifecycle coverage only. It does not query current Roblox status or verify a live renewal/cancellation.

## Official references

- https://create.roblox.com/docs/production/monetization/subscriptions
- https://create.roblox.com/docs/reference/engine/classes/MarketplaceService
