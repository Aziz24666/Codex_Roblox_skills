# Device-aware procedural world budgets

Set low, medium, and high device profiles before adding density. Define maximum active chunks, instances per chunk, and a memory planning ceiling for each. A profile is not a measured performance guarantee: use it to bound your own generator and then compare those limits with real Studio and device captures.

## Budgeting principles

- Make the low-end mobile profile a first-class release target.
- Keep collision and gameplay geometry separate from cosmetic decoration.
- Bound candidate placement, generated instances, retries, and queued chunk work.
- Prefer fewer combined or appropriately batched objects over many tiny Parts.
- Use distance-based detail and lightweight far-field representations.
- Avoid persistent model streaming unless the gameplay contract genuinely requires it.
- Preserve spawn safety, navigation, accessibility cues, and gameplay-critical geometry when reducing detail.

Instance streaming can reduce join time and client memory in large worlds, but it is not a substitute for limits on server generation, replicated data, or the number of live Instances.

## Measure the result

Collect repeatable measurements for join time, client memory, server memory, frame pacing, server heartbeat, replication volume, and chunk generation. Use a low-end mobile device or a representative constrained profile, not desktop alone. Keep test route, player count, seed, device, Studio version, and build revision with each capture. Compare repeated runs and investigate outliers rather than making decisions from a single measurement.

The V46 CLI validates that declared budgets exist and increase monotonically across tiers. It does not measure memory, frame rate, network bandwidth, or actual instance counts.

References: [Improve performance](https://create.roblox.com/docs/performance-optimization/improve), [Performance optimization](https://create.roblox.com/docs/performance-optimization), [Streaming techniques](https://create.roblox.com/docs/workspace/streaming/techniques).
