# V52 — Roblox Studio MCP Integration

V52 connects Codex to Roblox Studio's **official, built-in MCP server** rather than introducing a competing bridge.

## Deliverables

- Platform-aware detection of the official Roblox Studio MCP launcher.
- Workstation diagnostics for Studio MCP launcher presence, Codex CLI presence, and Codex `config.toml` validity/configuration.
- A Codex CLI MCP configuration generator for Windows and macOS.
- An opt-in configuration writer that preserves unrelated entries, backs up an existing config, validates TOML, and refuses conflicting or unsafe files.
- A read-only stdio MCP handshake that validates key tool availability and calls `list_roblox_studios`.
- Multiple-instance guidance based on explicit `studio_id` selection.
- A Studio workflow covering script search/read, DataModel inspection, approved script editing, Luau execution, playtest control, and Output collection.
- Human approval and no-publish guardrails.
- Cross-platform unit tests with a deterministic fake MCP process; cumulative V1–V51 tests and package audits remain release gates.

## Quick start

1. In Roblox Studio, open **Assistant → … → Manage MCP Servers** and enable **Studio as MCP server**.
2. In the same panel, use **Quick connect → Codex CLI**, or run the toolkit's configuration helper:

       python v52/tools/studio_mcp.py doctor
       python v52/tools/studio_mcp.py configure
       python v52/tools/studio_mcp.py configure --apply

3. Restart Codex CLI after changing its MCP configuration.
4. Verify the connection:

       python v52/tools/studio_mcp.py probe

5. In Codex, call `list_roblox_studios`, select the intended session, and pass its `studio_id` to every subsequent Studio tool call.

## Platform support

The official Roblox guide documents a Windows launcher at `%LOCALAPPDATA%\Roblox\mcp.bat` and a macOS launcher at `/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP`. V52 configures those documented launchers. The official guide currently does not document a Linux launcher; V52 reports Linux as unsupported instead of inventing a path or substituting an unofficial bridge.

## Compatibility

V52 preserves all V1–V51 capabilities and all **304 native Codex skills**. It adds integration tooling and guidance, not duplicate skill folders. The V51 registry and project installer remain available and unchanged.

## Verification boundary

A successful probe proves that the local MCP process completed initialization, exposed the required tool names, and returned a response to `list_roblox_studios`. A returned Studio instance is evidence of a discoverable session. It does not prove that every Studio operation works, that the correct project is selected, or that game behavior is correct. Real edit and playtest verification must happen in the user's Studio session.
