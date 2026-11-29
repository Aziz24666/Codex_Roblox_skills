# Canonical skill registry and safe installation

## Registry behavior

`discover` scans these toolkit-owned locations:

1. `.agents/skills/*/SKILL.md` — installed skill source; highest precedence.
2. `skills/*/SKILL.md` — root-level source tree.
3. `v*/skills/*/SKILL.md` — versioned source trees.
4. `v*/codex-skills/*/SKILL.md` — legacy versioned source trees.

Every candidate must have valid UTF-8, bounded file size, YAML front matter with a valid `name` and non-empty `description`, and a folder name that matches the front-matter name. Symlinked files and parent paths are skipped. Candidates with the same skill name are collapsed into one record; installed paths win, followed by the newest versioned source. Alternate paths, hashes, and differing-content collisions remain visible in `source_conflicts`.

A registry is `complete` only when it contains the exact expected number of unique valid skills and no metadata issues. V51 expects the V50 cumulative total of 304. It does not invent missing entries and does not increment the skill count.

## Hydration

A normal Git source checkout is not the complete distributable skill set. Run `hydrate` to restore the 304 `.agents/skills/*/SKILL.md` files from the public V50.0.0 archive. The URL and SHA-256 are pinned in `tools/registry.py`. The archive must fit the configured size and entry limits, contain exactly 304 unique skill files, and pass metadata and path checks. Only selected skill files are written. No archive file is blindly extracted.

Hydration is idempotent when existing files match. It aborts before writing if an existing path is unsafe or content differs. It never overwrites a changed local file.

## Project config

Use `config-init` once per project. The JSON schema is documented in `schemas/project-config.schema.json` and illustrated by `examples/project-config.example.json`. Fields:

- `toolkit_root`: absolute or project-relative path to the toolkit.
- `skills_dir`: safe relative destination for installed skills.
- `preferred_skills`: names to rank above other matches.
- `disabled_skills`: names that must not be suggested.
- `planner.include_security_review` and `planner.include_release_handoff`: optional stage switches.

## Installer lifecycle

1. Build and validate the registry from the toolkit root.
2. Refuse a partial registry unless `--allow-partial` is explicitly supplied.
3. Validate project paths, symlinks, existing manifest, destination type, and every source hash.
4. Refuse untracked or locally modified destination content.
5. Stage files and atomically replace eligible toolkit-managed files.
6. Update `.roblox-codex/install-manifest.json` with the source path and installed SHA-256.
7. Restore replaced files if an operation fails.

The manifest is an ownership record, not a security boundary. Review changes before accepting them into the game project. Uninstall and deletion are deliberately outside V51's installer scope.

## Dynamic planner

The planner classifies request text into domains, scores registry names/descriptions, ranks project preferences, filters disabled skills, and inserts integration, security, performance, and release stages only when detected and enabled. It is deterministic heuristic routing. It does not understand the project as deeply as an AI coding agent and it does not execute its plan.
