# V52 source package

V52 integrates the official Roblox Studio MCP server with Codex. It adds a workstation preflight, a non-destructive Codex CLI configuration writer, and a read-only MCP handshake that checks the published tool surface and lists connected Studio sessions.

The integration uses Roblox Studio's built-in stdio server. It does not install a third-party bridge, store credentials, publish experiences, or replace the existing V1–V51 toolkit.

See [INDEX_V52.md](INDEX_V52.md), [docs/STUDIO_MCP_INTEGRATION.md](docs/STUDIO_MCP_INTEGRATION.md), [tools/studio_mcp.py](tools/studio_mcp.py), and [tests/](tests/).

Run:

    python v52/tools/studio_mcp.py doctor
    python v52/tools/studio_mcp.py configure
    python v52/tools/studio_mcp.py configure --apply
    python v52/tools/studio_mcp.py probe

The probe only initializes the official MCP server, lists its tools, and calls `list_roblox_studios`. It does not inspect or edit game scripts, execute Luau, start playtests, save places, or publish games.
