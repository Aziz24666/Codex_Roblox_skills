# Chunk streaming and lifecycle

## Two separate layers

Your chunk manager owns logical state: request, generation, activation, cancellation, unloading, and regeneration. Roblox instance streaming owns which eligible Workspace descendants are replicated to a client based on its replication focus and memory conditions. A chunk manager must clean up its own queues, caches, and ownership even when instances stream out on a client.

Model lifecycle transitions explicitly, bound the generation queue, prevent duplicate chunk activation, and make cleanup idempotent. Keep durable player state outside transient chunk Instances. Client code must tolerate Workspace descendants arriving late or disappearing; re-resolve references and avoid assuming the entire world is present after join.

## Roblox streaming settings

Configure `Workspace.StreamingEnabled` in Studio. It is not scriptable from a normal runtime script. Roblox documents that instance streaming applies to eligible descendants of Workspace, not content kept in ReplicatedStorage. Keep StreamingTargetRadius greater than StreamingMinRadius to preserve the streaming buffer. Larger radii have memory and bandwidth costs, so profile before changing them.

Choose StreamOutBehavior intentionally:
- `LowMemory` only streams content out under low-memory conditions.
- `Opportunistic` can stream content beyond StreamingTargetRadius out even without memory pressure.
- `Default` follows Roblox's default policy and may change with engine updates.

Test the impact on traversal, camera, interaction, and client-side references. Review StreamingIntegrityMode and ModelStreamingMode when models contain scripts or interdependent descendants.

## Testing checklist

- Cross chunk edges repeatedly in both directions.
- Test rapid movement and teleports with variable network conditions.
- Test death, respawn, reconnect, and returning to a previously visited region.
- Confirm client logic handles missing streamed descendants.
- Confirm server gameplay decisions do not depend on client visibility.
- Inspect the Studio streaming debug view and test real devices.

References: [Instance streaming](https://create.roblox.com/docs/workspace/streaming), [Streaming techniques](https://create.roblox.com/docs/workspace/streaming/techniques), [StreamOutBehavior enum](https://create.roblox.com/docs/reference/engine/enums/StreamOutBehavior), [Workspace reference](https://create.roblox.com/docs/reference/engine/classes/Workspace).
