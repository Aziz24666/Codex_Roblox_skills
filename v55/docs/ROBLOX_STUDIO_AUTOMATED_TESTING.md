# V55 — Roblox Studio Automated Testing Framework

V55 implements the roadmap milestone for testing the game itself. It builds on V52's official Studio MCP integration and V53's Luau/Rojo pipeline. It uses native Roblox Studio APIs rather than a simulated Python runner.

## Architecture

1. **Studio plugin:** developer selects Solo, 2, 4, or 8 clients. The plugin calls StudioTestService and passes a run request.
2. **Server runner:** a Script in ServerScriptService checks Studio/TestService state, waits for the requested players and client agents, loads suite ModuleScripts, registers tests, and executes the selected filter.
3. **Test modules:** game-specific tests use TestCase:Check() and TestCase:Require(). They can request client probes or UI actions through the test context.
4. **Client agent:** a LocalScript handles test requests during Studio sessions. It reports readiness and can send input into the experience GUI with UserInputService:CreateVirtualInput().
5. **Evidence:** the server returns a serializable report through StudioTestService:EndTest(). The plugin attaches available LogService history and displays JSON.
6. **Local CLI:** initializes a manifest, scaffolds files without overwriting, validates evidence, and derives passed/failed/blocked/incomplete status.

## Setup

From the Roblox game project's root:

    python <toolkit-root>/v55/tools/studio_test_framework.py --project-root . init
    python <toolkit-root>/v55/tools/studio_test_framework.py --project-root . scaffold --apply
    python <toolkit-root>/v55/tools/studio_test_framework.py --project-root . doctor --json

The scaffold command writes only under roblox-codex-tests/ and refuses to overwrite existing files. It writes a reference default.project.json for Rojo. Merge those harness nodes into the game's existing project tree; do not replace existing mappings or source files.

Install roblox-codex-tests/plugin/RobloxCodexTestRunner.plugin.lua as a local Studio plugin. Open the target place and click Roblox Codex Tests. Select Solo or a multiplayer count of 2, 4, or 8. Enter a suite name to filter, or leave it blank to run all tests. Use a disposable development/test place.

## Registering tests

Place ModuleScripts in ServerScriptService/RobloxCodexTests/Suites. Each module returns a function receiving (TestService, context) and registers one or more suites. Example:

~~~lua
return function(TestService, context)
    local suite = TestService:RegisterSuite("Inventory", {
        Tags = { "gameplay", "regression" },
        TimeoutSec = 30,
    })

    suite:RegisterTest("inventory starts empty", function(test)
        local inventory = require(game.ReplicatedStorage.Inventory)
        test:Check(#inventory.new():GetItems(), 0, "new inventory should be empty")
    end, { Tags = { "smoke" } })

    suite:RegisterTest("first client has a PlayerGui", function(test)
        local player = context.Players[1]
        test:Require(player ~= nil, true, "a test client must have joined")
        local response = context:RequestClient(player, { type = "probe" }, 10)
        test:Check(response.ok, true, "client agent should respond")
        test:Check(response.hasPlayerGui, true, "client should have PlayerGui")
    end)
end
~~~

Adapt sample tests to real project modules and expected behavior. A robust test asserts a behavior/state transition, not merely that an object exists.

## Filtering and failure reproduction

TestService supports Suite, NamePattern, TestId, and IncludeTags filters. The plugin suite box selects a suite; blank means all registered tests. Each result carries the opaque TestId returned by Roblox. The CLI replay command extracts exact TestId filters for failed/timed-out cases:

    python v55/tools/studio_test_framework.py --project-root . replay path/to/report.json --json

Pass that exact ID to TestService:RunTestsAsync({ TestId = "..." }) in a later Studio session. Never reconstruct the ID from a suite or test name.

## Multiplayer, joins, remotes, and UI

The plugin starts a real server with the selected number of simulated clients, bounded by Roblox's documented maximum of eight. The server waits for the requested clients and their agent-ready messages. The shared context exposes the observed Player list, AddPlayers(), and RequestClient(). Use these helpers in game-specific test modules to create controlled join/leave and remote-boundary cases.

The client agent supports:
- **probe:** reports PlayerGui presence and input capabilities.
- **click:** resolves a dot-separated path beneath PlayerGui, requires a GuiButton, then clicks its center.
- **key:** sends a named Enum.KeyCode press/release pair.
- **text:** types into the currently focused experience TextBox.
- **leave:** asks the client to leave the test; assert PlayerRemoving on the server rather than expecting a post-leave response.

VirtualInput may be unavailable in a particular Studio session. If CreateVirtualInput() returns nil or an input action errors, the agent reports the failure. VirtualInput is intended for the experience UI and blocks interactions with CoreGui. A successful input injection does not prove the intended game behavior; assert the resulting state in TestService.

For RemoteEvent tests, call the actual game remote and assert the real server-side result. Include valid, invalid-type, out-of-range, unauthorized, duplicate, and rate-limited cases as relevant. The framework does not infer your game's security policy or automatically test arbitrary remotes.

## Output and evidence

The plugin reads LogService history after a session and attaches the bounded entries it can retrieve. Output history may not cover every remote client/server context on every Studio version. Inspect output_log.available, scope, and entries. For missing or context-specific output, use V52's official Studio MCP get_console_output tool and preserve that output with the report. Do not label evidence complete when unavailable.

The local report validator requires a completed TestService run, non-zero test count, consistent test and aggregate counts, zero failures, all requested clients, known statuses and TestIds, and Output evidence. If any condition is not met the report is blocked or incomplete, not passed. Strict mode also rejects skipped tests unless allow_skipped is enabled in .roblox-codex/studio-tests.json.

## Running through MCP

Use V52's official Studio MCP tools to inspect the target place, verify the plugin/scripts, start approved playtests, stop them, and collect Output. A successful MCP connection or the absence of visible errors is not proof that the automated suite passed.

## Safety and limitations

- Use a disposable development place and test-only data stores; do not target production data or production publishing.
- The plugin starts sessions only when a developer presses a run button. It does not auto-publish, save, or edit a live experience.
- TestService APIs are unavailable in Edit mode and published experiences; the server runner exits if TestService.Enabled is false.
- Test callbacks execute game code. Review test modules and disable/mock external service calls.
- The runner loads only ModuleScripts in the configured suite folder. Do not place untrusted modules there.
- Multiplayer sessions consume Studio and machine resources; choose the smallest client count needed.
- CI validates the Python tool, package, schema, and harness templates. It does not claim that a real Studio game session was run.
