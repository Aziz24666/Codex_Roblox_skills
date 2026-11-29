---
name: roblox-multi-place-release-coordination
description: Coordinate versioned Roblox experience releases across multiple places with explicit dependencies, artifacts, publish confirmations, and recovery ordering.
---

# Multi-place release coordination

Treat an experience as a release unit made of individually versioned places, not as one atomic file. A lobby, hub, tutorial, dungeon, and destination place can be updated independently. Build an explicit manifest before publishing anything.

## Canonical place manifest

For every place, record a stable internal key, universe ID, Place ID, role, current version, intended version, artifact path, artifact SHA-256, publish method, dependencies, and required/optional status. Verify the Place ID and universe relationship in Creator Hub or through an authorized API. Never infer an ID from a place name.

Use one manifest for publishing, test routing, evidence, and rollback. Keep environment-specific IDs in protected deployment configuration. Never put API keys, cookies, session tokens, or credentials in a plan or repository.

## Dependency graph

Represent place dependencies as a directed acyclic graph. Reject unknown nodes, duplicate IDs, self-dependencies, and cycles. A lobby should not expose a destination route until the destination and its required contract are ready.

A safe default is to publish and verify destination places before updating the starting place. Derive the real order from the game's runtime contract; this is not a universal platform rule. Use reverse dependency order for recovery when appropriate.

## Publish and confirm every place

Roblox's Assets API place-publishing workflow is asynchronous. A successful upload request returns an Operation ID, not immediate proof of a published version. Poll the operation until it reaches a terminal state. On success, capture the resulting revision/version and published state. On failure, preserve the error and stop dependent publishing.

Track each operation independently. Do not assume a multi-place deployment is transactional or that a successful lobby upload proves every destination is updated. Retain Place ID, artifact digest, operation ID, terminal result, resulting revision, timestamp, environment, and operator.

The publishing API has documented limitations for certain instance types, including EditableImage, EditableMesh, PartOperation, SurfaceAppearance, and BaseWrap. Use Studio where required and capture the human publishing confirmation.

## Least privilege and verification

Use API keys scoped to the intended experience and required operations. Store them in protected CI secrets, never in a manifest or build log. Separate development, staging, and production targets. Verify place revisions, start-place routing, teleports, reconnects, and shared contracts in a published test experience.

## Failure handling

Stop when a required place publish fails, an operation remains unresolved, the reported revision differs from the manifest, a dependency is not ready, or a runtime smoke test fails. Do not blindly retry an upload or advance the next place without checking the prior operation state.

Keep the last known-good artifact for every place. For a partial release, explicitly choose whether to complete compatible remaining places, disable the new route, or restore prior content. Record the decision and owner.

## Checklist

1. Verify every Place ID and universe association.
2. Validate unique IDs, roles, dependencies, and dependency ordering.
3. Build and hash every required artifact.
4. Confirm least-privilege publishing permissions.
5. Publish each place and poll its operation to completion.
6. Record resulting revision IDs and published state.
7. Run Studio smoke, teleport, reconnect, and multi-place tests.
8. Confirm the starting place exposes only verified destinations.
9. Preserve prior artifacts and the approved recovery runbook.

## Official references

- https://create.roblox.com/docs/cloud/guides/usage-place-publishing
- https://create.roblox.com/docs/cloud/auth/api-keys
- https://create.roblox.com/docs/projects/version-history
