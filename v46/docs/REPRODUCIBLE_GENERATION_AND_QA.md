# Reproducible generation and world QA

## Manifest and fingerprint

Keep the world seed, algorithm ID, generator version, chunk dimensions, origin, noise parameters, and ordered content pools in source control. Include a small test-seed set that always contains the primary world seed. Declare invariants for stable chunk identifiers, bounded content counts, safe spawn regions, and server authority.

The V46 `compare` command calculates a canonical SHA-256 fingerprint from the declared world recipe and ordered content pools. Device budgets and streaming radii are excluded because they should influence loading and presentation, not change the underlying gameplay world. A changed fingerprint identifies a changed declaration; a matching fingerprint only means the two declared recipes match.

## Regression coverage

Use golden seeds plus boundary-focused tests. Include negative coordinates, origin, chunk edges, biome transitions, maximum height, empty pools, repeated requests, cancellation, and reordered chunk-request sequences. Check seam continuity and ensure regeneration does not duplicate content. Test that client cosmetic detail can be reduced without modifying collision, rewards, spawn placement, or navigation.

Keep deterministic tests separate from engine integration tests. Offline tests can validate the manifest and its fingerprint, but only Studio/runtime tests can execute Luau, inspect actual Terrain and Instances, validate physics, or measure streaming behavior. Preserve runtime evidence with seed, device, test route, player count, Studio version, build revision, and capture date.

## Release gate

A release candidate is ready for Studio validation only when its manifest passes and the declared recipe comparison is understood. Require actual Studio playtests, representative device profiling, multiplayer checks, and human approval before publishing. A CI pass is not a substitute for those checks.
