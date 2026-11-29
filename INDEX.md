# Current toolkit index

The current development version is **V51.0.0 — Unified Architecture and Integration Foundation** with **304 native Codex skills**. See [INDEX_V51.md](INDEX_V51.md) and [the V51 feature index](v51/INDEX_V51.md).

V51 centralizes skill discovery, validates registry metadata and source precedence, separates the toolkit from every game project, hydrates the pinned complete baseline, safely installs toolkit-managed skills, and creates request-specific task plans. It preserves all V1–V50 capabilities and does not inflate the native skill count.

Use `python v51/tools/registry.py --help` for commands. In a fresh source checkout, run `hydrate` before expecting a complete 304-skill registry. Use explicit `--toolkit-root` and `--project-root` values to work across separate directories.

The registry, installer, and planner are local utilities. They do not execute Luau, edit game source, launch Studio, test production services, or publish Roblox experiences.
