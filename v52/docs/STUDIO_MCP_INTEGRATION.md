# Roblox Studio MCP integration

## Architecture

V52 uses the MCP server built into Roblox Studio. The server is a local process using stdio transport. Codex is the MCP client; Roblox Studio remains the authority for the open place and its DataModel. The toolkit adds setup, diagnostics, and workflow guardrails. It does not proxy game operations through a custom plugin or remote service.

Official reference: https://create.roblox.com/docs/studio/mcp

## 1. Enable the server in Studio

1. Install and open the latest Roblox Studio.
2. Open **Assistant**.
3. Select **… → Manage MCP Servers**.
4. Enable **Studio as MCP server**.
5. Keep the target place open.

Studio's MCP panel shows a green connection indicator and the number of connected clients after a client connects.

## 2. Connect Codex

### Recommended: Studio Quick connect

In **Assistant → … → Manage MCP Servers → Quick connect**, enable **Codex CLI** when it appears. This is Roblox's supported quick-connect path and avoids manually editing the Codex config.

### Manual Codex CLI configuration

Codex CLI reads its user configuration from `$CODEX_HOME/config.toml`, or `~/.codex/config.toml` when `CODEX_HOME` is not set.

First inspect the workstation:

    python v52/tools/studio_mcp.py doctor

Preview the exact Codex configuration stanza:

    python v52/tools/studio_mcp.py configure

Apply it only after reviewing the preview:

    python v52/tools/studio_mcp.py configure --apply

The helper adds the `[mcp_servers.Roblox_Studio]` entry and does not replace unrelated MCP servers. If the same server key already exists with different settings, it stops and leaves the file untouched. When modifying an existing config, it creates a timestamped backup first and writes atomically. Restart Codex CLI after configuration.

### Documented launch commands

Windows:

    cmd.exe /c %LOCALAPPDATA%\Roblox\mcp.bat

macOS:

    /Applications/RobloxStudio.app/Contents/MacOS/StudioMCP

V52 does not guess a Linux executable. If Roblox publishes a supported Linux launcher later, update the platform adapter and tests against the official documentation first.

## 3. Check the live MCP connection

Run:

    python v52/tools/studio_mcp.py probe

The probe starts the official local launcher, performs the MCP initialize handshake, requests `tools/list`, checks that the essential V52 tool surface is present, then calls only `list_roblox_studios`. It closes the process afterwards.

The probe is read-only. It never calls `multi_edit`, `execute_luau`, `start_stop_play`, `save_place`, or any publish operation.

Interpretation:

- `connected`: the server returned one or more Studio sessions.
- `no_studios`: the MCP server responded but no Studio sessions were returned. Check that Studio is open and MCP is enabled.
- `studio_list_unparsed`: the server and tool responded, but its result did not match a recognized structured response. Treat session discovery as unverified.
- An error or timeout: initialization, tool discovery, or the read-only session-list call failed. Inspect Studio's MCP panel, launcher path, and Codex config.

A local probe is independent from Codex's own client session. Confirm Codex's connection in the Studio MCP panel as well.

## 4. Select the correct Studio instance

Call `list_roblox_studios` before any project-specific operation. Review the returned Studio name, `studio_id`, and place ID. If multiple sessions are listed and the intended project is ambiguous, ask the user which one to target. Never silently select the first result.

Pass the selected `studio_id` to **every subsequent tool call**. This prevents requests being sent to another open place or Studio window.

## 5. Supported workflow and tool mapping

| Task | Official Studio MCP tools |
|---|---|
| Session discovery | `list_roblox_studios` |
| Studio state / health | `get_studio_state` |
| Script search by name | `script_search` |
| Search source contents | `script_grep` |
| Read a script / line range | `script_read` |
| Inspect Explorer / DataModel | `search_game_tree`, `inspect_instance` |
| Apply reviewed script edits | `multi_edit` |
| Run Luau | `execute_luau` |
| Start / stop playtest | `start_stop_play` |
| Read Output window | `get_console_output` |

Tool availability can vary by Studio version. The connected server's `tools/list` response is authoritative for the running installation.

## 6. Required change-control workflow

### Before editing

1. Confirm the selected Studio and place with the user when ambiguous.
2. Read `get_studio_state` and inspect the relevant DataModel paths.
3. Search and read the existing scripts before designing a change.
4. Explain the intended file paths, behavior, and scope.
5. Present the proposed edits as a reviewable diff or precise change list.
6. Wait for the user's explicit approval before calling `multi_edit`.

Use `multi_edit` with `datamodel_type: "Edit"` for place edits. Do not treat a successful tool response as proof of gameplay correctness; reread the changed scripts and run relevant tests.

### Luau execution

Treat `execute_luau` as code execution inside Studio. Explain the exact snippet and target DataModel (`Edit`, `Client`, or `Server`) before running it. Require explicit approval for code that changes the place, alters runtime state, writes data, or interacts with external services. Do not execute unknown or unreviewed snippets.

### Playtesting and Output

1. State the test scenario and what it is intended to verify.
2. Start playtesting only with user approval.
3. Select the appropriate server/client context and collect Output.
4. Record actual warnings, errors, and observed behavior.
5. Stop playtesting when the planned checks are complete.
6. Distinguish passed, failed, blocked, and not-run checks. Attach the real tool output as evidence.

Never infer a passing test from a successful playtest start or from the absence of visible errors in an incomplete log.

### Saving and publishing

Do not save or publish merely because a test passed. Saving a place can create a new version; ask before saving unless the user clearly requested that action. V52 does not automate production publishing. Production publishing remains a separate, human-approved workflow.

## 7. Privacy and trust

The official Studio MCP server gives connected clients the ability to read and modify the open place. Only connect a client you trust. Do not put Roblox passwords, API keys, cookies, or other credentials in prompts, config files, logs, or MCP arguments. Use Studio's permission controls for any Open Cloud tools that may be exposed by the connected installation.

## 8. Troubleshooting

- **No launcher:** update/reinstall Roblox Studio and confirm the documented launcher exists.
- **No Codex entry:** run `configure`, inspect its output, then run `configure --apply` and restart Codex.
- **Invalid config:** run `doctor`; fix TOML syntax before changing the file. V52 refuses to overwrite malformed TOML.
- **No connected session:** open the target place, enable Studio MCP, and inspect the green connection indicator.
- **More than one Studio:** call `list_roblox_studios` and use the exact chosen `studio_id` on each operation.
- **Missing tools:** update Roblox Studio and check the live `tools/list` surface; V52 does not fake unavailable capabilities.
