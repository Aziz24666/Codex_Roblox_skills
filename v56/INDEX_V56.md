# V56 — Advanced Performance and Device Engineering

V56 is the performance measurement milestone in the V51–V60 roadmap.

## Deliverables

- Project-local, reproducible benchmark configuration tied to a revision and build fingerprint.
- Server and client Luau probes for server heartbeat/frame pacing, client render-frame pacing, process memory, player cohort size, device input/viewport characteristics, and server-observed ping round trips.
- Device profiles that distinguish real hardware, Studio device emulation, and desktop reference captures.
- Separate inbound/outbound network profiles and operator attestation for the Studio Network Simulator.
- Bounded JSON-lines output and a CLI that imports, validates, analyzes, and compares captures.
- Matched baseline/candidate repetitions, robust median absolute deviation (MAD) noise handling, regression/improvement/inconclusive outcomes, and rule-based investigation suggestions.
- Long-session capture support up to six hours and measurement of real connected cohorts up to 200 clients in an explicitly allowed isolated test place. The probe does not manufacture virtual players.
- Cross-platform Python tests, pinned Luau compilation, cumulative V1–V56 audits, archive parity, and SHA-256 verification.

## Quick start

From a Roblox project root, with the toolkit checkout available:

```sh
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . init
# Edit .roblox-codex/performance.json: use a real revision/build fingerprint and unique run ID.
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . validate
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . scaffold
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . doctor
```

The scaffold creates the ModuleScript, server Script, and client LocalScript under the configured source root. It renders the ModuleScript from the JSON configuration, so the JSON file is the source of truth. After changing the JSON configuration, regenerate the ModuleScript with `render-config --overwrite` and sync it into the place.

For capture import and analysis, see the full [V56 performance guide](docs/PERFORMANCE_AND_DEVICE_ENGINEERING.md).

## Compatibility and evidence boundaries

- Preserves all 304 inherited native Codex skills and the cumulative V1–V55 toolkit. No duplicate skills are added.
- Studio mode is capped at eight expected clients. Larger cohorts require the explicit `allow_non_studio` gate and exact allowed test-place ID in a non-production test experience.
- V56 measures players already connected to the server; it does not create synthetic clients or claim that a server-load generator ran.
- Studio device emulation is a layout/input approximation, not physical-device memory, frame-rate, or thermal evidence. Real low-end device claims require a real device capture.
- Ping timeout rate describes unanswered diagnostic probes, not packet loss. Packet-loss settings are recorded as operator-attested Network Simulator configuration; they are not independently verified by the scripts.
- A missing run-end marker, stale client, absent expected client slot, placeholder build identity, or unattested constrained network profile makes the capture incomplete.
- A successful CLI validation or CI run is not a Roblox Studio playtest and is not a performance result for a published experience.
