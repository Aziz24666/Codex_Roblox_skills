---
name: roblox-developer-product-receipt-reliability
description: Implement server-authoritative, idempotent Roblox developer-product receipt fulfillment with durable grants, retries, and recovery tests.
---

# Developer-product receipt reliability

A purchase prompt is not a receipt, and a receipt is not complete until the purchased benefit has been durably granted. Design developer-product fulfillment around server-owned receipt handling, an idempotency key, durable state, and explicit retry behavior. A receipt can be delivered again; the same purchase must never grant the benefit twice.

## Select one receipt architecture

Roblox documents the `MarketplaceService.ProcessReceipt` callback and the newer `MarketplaceService:BindReceiptHandler()` API. Choose the approach that matches the APIs supported by the experience and the current Creator Hub requirements. Do not register competing receipt handlers for the same product set. Give one server-owned service responsibility for dispatching every developer-product receipt. With filtered `BindReceiptHandler` handlers, ensure each product ID is claimed by exactly one handler and that a deliberate catch-all policy exists for unclaimed products.

For `BindReceiptHandler`, use the documented `Enum.ReceiptType.DeveloperProduct` transaction type and the corresponding `Enum.ReceiptDecision` result. For `ProcessReceipt`, use the documented `Enum.ProductPurchaseDecision` result. Return the API's retry result when the player is unavailable, the product is unknown, or durable fulfillment has not completed. Never acknowledge a receipt that has not been fully granted.

## Use PurchaseId for idempotency

Use the receipt's stable `PurchaseId` as the idempotency key. Before granting a benefit, check whether that purchase has already been committed. Commit the receipt record and the durable benefit together where the profile/data model permits. If the architecture spans more than one durable store, document the recovery protocol as a saga with explicit pending, committed, and reconciliation states; do not claim cross-store atomicity.

The DataStore `UpdateAsync` transform must be deterministic, non-yielding, and free of external side effects. Do not call remotes, change Instances, mutate leaderstats, send analytics, or perform another DataStore write from inside the transform callback. Apply in-memory presentation only after the durable transaction succeeds. Use the existing profile/session ownership layer and its concurrency protections.

## Receipt processing algorithm

1. Resolve the player from the receipt's user ID. If the player is not on this server, defer the receipt using the documented retry result.
2. Validate that the product ID exists in the server-owned catalog and that its configured grant handler matches the product type.
3. Load or reconcile the authoritative player profile using the existing data lifecycle.
4. Apply the receipt idempotently using `PurchaseId`; the durable result must record the completed grant.
5. If the receipt was already committed, return the successful decision without granting it again.
6. If storage fails, the product mapping is missing, or the grant cannot be committed, leave the receipt unresolved so Roblox can redeliver it.
7. After a successful durable commit, update in-memory state and emit privacy-conscious analytics outside the storage transform.
8. Return the API-specific success decision only after the grant is durable.

Do not use `PromptProductPurchaseFinished` as proof of purchase or as the fulfillment callback. Roblox explicitly says this event does not confirm that the backend transaction succeeded. The server receipt path is authoritative.

## Design for recovery

Test a repeated receipt on the same server, a repeated receipt on a different server, a player who has left, a DataStore outage, a server shutdown during processing, a product ID absent from the catalog, a duplicate concurrent delivery, and a successful grant followed by a client disconnect. Confirm that unresolved receipts remain retryable and completed receipts cannot grant twice.

Keep the receipt ledger compatible with profile migrations. Decide how the system retains purchase IDs, how it avoids unbounded profile growth, and how old receipts are reconciled before compaction. Never delete idempotency evidence while an unresolved receipt could still be replayed. Document operational alerts and a support-safe reconciliation procedure.

## Observability

Log structured operational outcomes such as receipt accepted, already committed, deferred, unknown product, storage failure, and grant committed. Avoid logging raw player data or unnecessary identifiers. Correlate support cases using approved internal references and restrict access to transaction logs.

The V48 validator checks the declared architecture and test coverage. It does not execute receipt handlers, contact MarketplaceService, verify DataStore transactions, or prove exact-once behavior.

## Official references

- https://create.roblox.com/docs/reference/engine/classes/MarketplaceService
- https://create.roblox.com/docs/production/monetization/developer-products
