# V51 — Unified Architecture and Integration Foundation

V51 fixes the toolkit's foundation rather than adding four more skill folders. The cumulative count remains **304 native Codex skills**.

## Architecture changes

- **Separate roots:** every CLI action distinguishes `--toolkit-root` from `--project-root`. A game project no longer needs to be the toolkit checkout.
- **Canonical registry:** the registry discovers `SKILL.md` sources from installed `.agents/skills`, root `skills`, and versioned `v*/skills` / `v*/codex-skills` directories. It validates front matter, deduplicates by skill name, selects installed copies first and then the newest version source, and records shadowed source conflicts.
- **Complete source checkout:** `hydrate` restores the 304 verified skill files from the immutable V50.0.0 cumulative ZIP. The archive URL and SHA-256 are pinned in the tool. Only skill Markdown files are written; existing mismatched files are preserved and cause a hard stop.
- **Project config:** `roblox-codex.json` stores the toolkit path, target skill directory, preferred and disabled skills, and planner switches.
- **Safe installation:** installer preflights the full operation, writes an ownership manifest, supports dry-run, updates only files it previously managed when their hashes still match, and refuses unmanaged or locally modified destinations.
- **Dynamic planning:** task stages are added from request categories and risk signals instead of always creating the same five-stage graph. Preferred and disabled skills affect ranking.
- **Diagnostics:** `doctor` reports complete versus partial discovery. `discover` writes an auditable JSON registry.

## Quick start

From a V51 toolkit checkout, hydrate the full skill baseline once:

    python v51/tools/registry.py hydrate --toolkit-root .

Create a config inside a separate Roblox project:

    python v51/tools/registry.py config-init --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame

Then inspect and use the registry from that game project:

    python v51/tools/registry.py doctor --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame
    python v51/tools/registry.py discover --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame
    python v51/tools/registry.py install --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame --dry-run
    python v51/tools/registry.py plan --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame --request "Build secure multiplayer checkpoints with persistence and mobile performance checks"

For source repositories where hydration has not been run, `doctor` and `discover` report a partial registry. Installing a partial set requires the deliberately explicit `--allow-partial` flag.

## Source precedence and conflicts

An installed skill at `.agents/skills/<name>/SKILL.md` takes precedence. Otherwise the highest numbered versioned source wins. Ties are resolved by a stable path ordering. All alternate paths and different-content collisions are preserved in the registry output; the tool does not delete historical sources. The cumulative archive audit requires one unique installed skill per expected skill name.

## Verification boundaries

The registry reads skill metadata and content to compute source hashes. Hydration reads a public pinned ZIP and writes only `.agents/skills/*/SKILL.md`. Installation writes selected skill files and `.roblox-codex/install-manifest.json` within the explicitly selected project. Planning creates a task proposal only. Nothing in V51 executes project code, edits game scripts, launches Studio, runs multiplayer tests, contacts Roblox services, publishes places, or proves that a suggested skill was actually applied.
