# Toolkit root and Roblox project root

V51 treats the reusable toolkit and the game being edited as separate locations.

## Root meanings

- `--toolkit-root` points to the checkout or extracted cumulative archive containing `v51/VERSION`, the registry tool, and skill sources.
- `--project-root` points to one Roblox game project. It contains project assets, scripts, optional `roblox-codex.json`, installed `.agents/skills`, and local `.roblox-codex` state.

The CLI never assumes that the current directory is both roots. An explicit `--toolkit-root` wins; otherwise a valid project config can provide it; otherwise the tool's own location is used. Resolve and inspect both roots in `doctor` output before doing an installation.

## Recommended layout

    Codex_Roblox_skills/
      v51/tools/registry.py
      v51/skills/                 # V51-owned source skills (none added)
      tools/registry.py           # convenient root entry point
      .agents/skills/             # complete cumulative installed skill set in release ZIP

    MyRobloxGame/
      roblox-codex.json           # project-specific configuration
      .agents/skills/             # toolkit-managed skills installed in this project
      .roblox-codex/
        install-manifest.json     # ownership and hashes for managed files
        skill-registry.json       # generated discovery output
        plan.json                 # generated task plan

A single toolkit checkout may be referenced by several projects. Each project owns its own config, installed copy, manifest, registry output, and plans.

## Safety properties

- Relative project paths are normalized and traversal paths are rejected.
- Symlinked path components are not followed for managed writes.
- Project config rejects unknown fields and duplicate JSON keys.
- Installation preflights every target before writing. Existing files are never silently overwritten unless they are recorded as toolkit-managed and still match the prior managed hash.
- `--dry-run` writes nothing.
- A partial source checkout cannot silently masquerade as a complete 304-skill installation.
