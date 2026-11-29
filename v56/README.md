# V56 source package

V56 adds an evidence-oriented Roblox performance and device-engineering workflow. It combines project-local benchmark configuration, generated server/client Luau probes, bounded Studio Output capture, session analysis, paired before/after comparisons, and deterministic optimization suggestions.

See [INDEX_V56.md](INDEX_V56.md), [the performance and device engineering guide](docs/PERFORMANCE_AND_DEVICE_ENGINEERING.md), [the configuration schema](schemas/performance-config.schema.json), and [the CLI](tools/performance.py).

V56 preserves the cumulative V1–V55 package and all **304 native Codex skills**. It adds no new skill folders. Static CI tests Python tooling and compiles the Luau sources; it cannot launch Roblox Studio, create a real player cohort, or verify physical-device performance.
