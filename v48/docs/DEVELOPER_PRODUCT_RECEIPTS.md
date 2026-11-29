# V48 — Developer-product receipts and recovery

## Authoritative event

Do not use `PromptProductPurchaseFinished` to decide whether a developer product was purchased. Roblox documents that this event only indicates that a prompt closed; it does not prove that the backend purchase succeeded. Fulfillment must be driven by the server receipt API.

The current MarketplaceService reference lists `BindReceiptHandler` and `ProcessReceipt`. Select one supported architecture for the experience:
- `MarketplaceService:BindReceiptHandler(Enum.ReceiptType.DeveloperProduct, handler, filter)`, using the corresponding `Enum.ReceiptDecision` values; or
- `MarketplaceService.ProcessReceipt`, using `Enum.ProductPurchaseDecision` values.

Do not run overlapping receipt registration paths for the same product set. Centralize ownership and test the exact API and decision values used by the project against the current Creator Hub reference.

## Durable idempotency

Use `receiptInfo.PurchaseId` as the unique idempotency key. Roblox can redeliver unresolved receipts, including when the player rejoins. A repeated purchase ID must resolve to the previously committed result and must not grant a second benefit.

Prefer committing the receipt marker and the persistent benefit in the same authoritative profile update. If separate durable stores are unavoidable, design a documented saga:
1. Persist a pending transaction with a stable ID.
2. Apply the benefit idempotently.
3. Persist the completed transaction state.
4. Reconcile pending transactions on join and through an operational repair path.
5. Do not return the success decision until the durable benefit is safely committed.

Do not claim cross-store atomicity when the platform does not provide a transaction spanning those stores. Treat the profile/session service as the owner of player data.

## DataStore transform rules

A DataStore `UpdateAsync` transform may be retried. It must not yield or produce external side effects. Do not mutate Instances, fire remotes, call another DataStore, log a purchase as complete, or modify leaderstats inside the transform function. Return the next persistent state from the transform; after the durable operation succeeds, update the in-memory representation and emit success analytics.

Plan for bounded receipt-history storage and compaction. Do not remove idempotency records for unresolved receipts. Document how schema migrations retain the receipt ledger and how a player can recover a committed purchase after reconnecting.

## Required decision behavior

- Player not present: defer using the selected receipt API's retry decision.
- DataStore or profile failure: do not acknowledge; leave the receipt retryable.
- Unknown product ID: do not grant anything; defer and alert for configuration repair.
- Already committed PurchaseId: acknowledge successfully without granting again.
- New valid receipt: grant the expected product and record the receipt durably before acknowledging.

## Operational test matrix

Test a first purchase, a duplicate call on one server, a duplicate across two servers, a server restart, a player who leaves before delivery, a temporary DataStore outage, a product catalog mismatch, a grant failure, and a successful durable grant followed by a client disconnect. Verify both player-visible state and persistent profile state after each recovery.

## Roblox references

- https://create.roblox.com/docs/reference/engine/classes/MarketplaceService
- https://create.roblox.com/docs/production/monetization/developer-products
