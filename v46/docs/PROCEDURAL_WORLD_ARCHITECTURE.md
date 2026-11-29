# Procedural world architecture

## Generation contract

A repeatable world is not defined by a seed alone. Version the complete recipe: seed, algorithm identifier, generator version, coordinate system, chunk dimensions, noise parameters, origin, and ordered content pools. If any of these can change output, it belongs in the recipe fingerprint.

Prefer a pure, deterministic generation stage that turns immutable inputs into data records. Keep chunk selection and generation separate from Instance creation. Define stable chunk IDs from integer coordinates and versioned IDs for authored content. Derive per-chunk random streams from the world seed and chunk coordinates; avoid one shared stream whose sequence depends on which chunk happened to load first. Sort candidate pools and use stable iteration before weighted selection.

Use bounded loops, sample counts, retries, and output budgets. A malformed content pool or impossible placement must fail with a bounded diagnostic rather than retry forever. Keep spawn safety zones, traversable paths, gameplay resources, collision, and rewards in server-authoritative data. Cosmetic-only client details must not affect gameplay state or confer visibility or reward advantages.

## Chunk boundaries

Use integer chunk coordinates as the canonical identity and map world positions through one documented coordinate transform. Test negative coordinates explicitly; integer division and floor behavior can create asymmetry around the origin. Share edge samples between neighbors or use a deterministic border rule so adjacent chunks do not produce cracks, gaps, or inconsistent height values.

Define a lifecycle and cancellation policy before implementation. A chunk that unloads during generation must not leak Instances or later publish stale content. Repeated requests should either join the same in-flight generation or return the existing result. Regeneration after a generator-version update must be explicit and compatible with persisted player progress.

## Recommended implementation sequence

1. Freeze the generation contract and stable IDs.
2. Build a deterministic data-only sampler and per-chunk seed derivation.
3. Add coordinate, edge, biome, and spawn invariants.
4. Add bounded placement and content-pool selection.
5. Add server-owned gameplay data and separate cosmetic detail.
6. Add the chunk lifecycle and streaming integration.
7. Add device budgets and profile representative scenarios.
8. Save the manifest, fingerprints, test seeds, and actual Studio evidence with the release.

The V46 fingerprint hashes declared world-generation and ordered content-pool inputs. It deliberately excludes device budgets and streaming radii because those should not alter the underlying generated recipe. It does not hash generated geometry or prove runtime output equality.
