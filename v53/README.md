# V53 — Luau Engineering and Build Automation

V53 adds a project-aware pipeline for Luau analysis, Selene linting, StyLua formatting checks, and Rojo place builds.

Quick start:

```sh
python v53/tools/luau_pipeline.py --project-root . init
python v53/tools/luau_pipeline.py --project-root . doctor --json
python v53/tools/luau_pipeline.py --project-root . check --json
python v53/tools/luau_pipeline.py --project-root . verify --build --json
```

Read [the V53 engineering guide](docs/LUAU_ENGINEERING_AND_BUILD_AUTOMATION.md). V53 orchestrates installed executables; it does not download or install third-party tools. Missing tools are reported as blocked. Formatting is check-only unless `format --apply` is supplied, and a build artifact is not overwritten without `--overwrite`.

V53 preserves the full V1–V52 cumulative toolkit and all 304 native Codex skills. It adds tools and quality gates without duplicating skill folders or changing the inherited registry. A successful Rojo build does not prove runtime behavior or replace a Studio playtest.
