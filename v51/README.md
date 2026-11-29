# V51 source package

V51 establishes a unified architecture for the cumulative Roblox Codex Game Studio Kit without adding duplicate skill-count padding. It introduces the canonical skill registry, toolkit/project root separation, project-local configuration, checksum-pinned V50 skill hydration, safe managed installation, and request-specific task planning.

See [INDEX_V51.md](INDEX_V51.md), [docs/](docs/), [schemas/](schemas/), [examples/](examples/), [tests/](tests/), and [tools/](tools/).

The registry CLI is offline by default. Its explicit `hydrate` command downloads only the pinned public V50 skill archive and validates its SHA-256 before writing. Install and planner actions are local; they do not execute Luau, connect to Roblox Studio, or publish an experience.
