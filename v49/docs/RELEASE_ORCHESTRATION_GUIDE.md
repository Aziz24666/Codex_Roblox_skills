# V49 deployment, compatibility, rollback, and evidence guide

## Multi-place publishing

Treat every place as an independent target, even when one experience contains a lobby, hub, and several destinations. Record universe ID, Place ID, intended revision, artifact digest, publish method, and dependencies. Validate a directed acyclic dependency graph before upload.

The Roblox Assets API publishing guide describes an asynchronous flow. Save the Operation ID returned by the upload, poll the operation until it reaches a terminal state, then record the revisionId and isPublished result. An upload request or returned operation ID is not proof of a published revision. Confirm each required place separately; do not assume a multi-place release is atomic.

The API has documented limitations for some instance types, including EditableImage, EditableMesh, PartOperation, SurfaceAppearance, and BaseWrap. Route those changes through Studio and collect human publishing evidence. Scope API keys to the intended experience and operations, and keep them in protected CI secrets.

## Cross-version compatibility

Check old and new servers against old and new data. Use expand-and-contract migrations: add dual-read support first, preserve an old-compatible write format while old servers/rollback builds may exist, backfill safely, and remove the old representation only in a later release. Keep config keys, teleport payloads, remote contracts, and place-to-place interfaces versioned.

## Staged rollout

A declared traffic percentage is not player routing. Only use staged percentages when a separately implemented and tested cohort or feature-flag mechanism controls exposure. Otherwise stages are manual promotion gates. Define sample sizes, observation windows, error and success thresholds, stop conditions, and human approvals before launch.

## Rollback

Preserve known-good artifacts and revisions for each place. Roll back according to dependency order, treating each place and config as separate operations. Do not automatically reverse persistent data; prefer a forward fix where new writes are not readable by the previous release.

Roblox Version History restore creates a new place version and does not automatically publish that restored content to the live experience. The authorized publish and server-restart steps may still be needed.

## Evidence and handoff

Retain build hashes, CI reports, Studio test evidence, per-place operation IDs and resulting revisions, compatibility review, rollback rehearsal, owner approvals, alerts, runbook, and escalation contacts. Pending checks must remain pending. Do not include credentials or unnecessary player data.

## References

- https://create.roblox.com/docs/cloud/guides/usage-place-publishing
- https://create.roblox.com/docs/cloud/auth/api-keys
- https://create.roblox.com/docs/projects/version-history
- https://create.roblox.com/docs/production/configs
