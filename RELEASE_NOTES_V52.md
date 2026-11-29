# V52.0.0 — Roblox Studio MCP Integration

## Added

- Integration with the official Roblox Studio built-in MCP server over local stdio.
- Windows and macOS launcher detection using Roblox's documented paths; unsupported platforms are reported explicitly.
- Codex CLI configuration preview and opt-in writer for `$CODEX_HOME/config.toml` / `~/.codex/config.toml`.
- Safe config update behavior: TOML validation, unrelated-server preservation, conflict refusal, timestamped backup, atomic write, post-write validation, and idempotence.
- Read-only MCP initialize, tools/list, and list_roblox_studios probe.
- Live tool-surface validation for script search/read/edit, DataModel inspection, Luau execution, playtest control, and Output collection.
- Multiple Studio session selection and explicit `studio_id` guardrails.
- Change review, execution approval, playtest evidence, save, and publishing boundaries.
- Cross-platform unit tests with a deterministic simulated MCP process.

## Compatibility

V52 preserves the complete V1–V51 cumulative toolkit and all **304 native Codex skills**. V52 adds integration tooling and does not inflate the native skill count. V51's registry, installer, and planner remain unchanged.

## Safety and limitations

- Only the official documented Roblox Studio launcher paths are used; V52 does not invent a Linux launcher or require third-party bridges.
- The configuration writer changes Codex config only with explicit `--apply`, backs up an existing config, and refuses conflicts or malformed TOML.
- The MCP probe performs read-only operations only. It never edits scripts, executes Luau, starts playtests, saves places, or publishes.
- MCP clients can read and modify open places. Obtain user approval before script edits and state-changing Luau execution. Obtain approval before playtests and saves. V52 does not publish production experiences.
- CI uses a deterministic fake MCP process. It cannot prove connection to a physical Roblox Studio instance; live verification is performed on the developer workstation.

## Release gate

Run V52 tests on Ubuntu and Windows, validate schemas, probe the MCP protocol using a fake stdio server, patch the published V51 cumulative ZIP, run V26–V52 regression suites and V37–V52 package audits, verify 304 native skills, remove generated artifacts, compare ZIP/TAR.XZ contents, and validate release checksums.
