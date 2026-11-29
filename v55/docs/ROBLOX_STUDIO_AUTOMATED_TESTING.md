# V55 — Roblox Studio Automated Testing Framework

V55 adds a Studio-only automated test harness for real Roblox gameplay projects. It uses Roblox's TestService, StudioTestService, and VirtualInput APIs, building on V52's official Studio MCP integration.

## Deliverables

- Separate server and client TestService suites.
- A server-enforced ready handshake: every initial client must be ready before late joiners are added, and every expected client (including late joiners) must be ready before test-start messages are sent.
- Plugin-driven multiplayer tests with up to eight simulated clients, staggered late joins, and a leave check tied to the exact client selected for disconnection.
- Optional client-side UI taps injected with VirtualInput, plus game-specific UI assertions.
- RemoteEvent test patterns: client suites send test requests; the server suite runs after client reports and verifies server-authoritative state.
- Bounded Studio Output capture from LogService.MessageOut, with basic redaction.
- Python CLI for config initialization, safe scaffolding, structural checks, report validation, and regression scaffolds.
- A .rbxmx builder that sets Plugin RunContext.
- Failed-test regression scaffolds that deliberately remain skipped until a developer implements and verifies them.

V55 preserves all **304 native Codex skills** and adds no duplicate skill folders.

## Quick start

Run the commands from your game-project root, replacing TOOLKIT_ROOT with your cumulative toolkit checkout path.

~~~sh
python TOOLKIT_ROOT/v55/tools/studio_test.py --project-root . init
python TOOLKIT_ROOT/v55/tools/studio_test.py --project-root . scaffold
python TOOLKIT_ROOT/v55/tools/studio_test.py --project-root . validate
python TOOLKIT_ROOT/v55/tools/studio_test.py --project-root . doctor
~~~

The default source root is src. Generated scripts and test modules are placed under src/; the plugin source copy is placed under .roblox-codex/plugins/. Change source_root in .roblox-codex/studio-tests.json before scaffolding if your Rojo source directory differs. Merge or sync the generated files into the source tree already mapped by your existing Rojo project. Scaffold refuses to overwrite files.

Build the local Studio plugin model from the toolkit checkout:

~~~sh
python v55/tools/build_plugin.py --output ./RobloxCodexStudioTestRunner-v55.rbxmx
~~~

Install that model locally as a development plugin in Studio. Do not insert it into the game DataModel or publish it as a game asset. Open the intended place and use the Roblox Codex — Studio Tests dock widget. A run starts only after you explicitly click Start Studio test.

## Authoring tests

Edit src/ReplicatedStorage/RobloxCodexTests/ClientTests.lua for client-visible state, PlayerGui, menus, and UI interactions. The plugin accepts up to ten screen-space x,y points separated by semicolons, for example 320,240;480,360. The same sequence is injected into each simulated client after the ready handshake and warmup. VirtualInput cannot interact with Roblox CoreGui. A delivered click proves only that input was injected; add assertions that check the expected UI behavior.

Edit src/ReplicatedStorage/RobloxCodexTests/ServerTests.lua for server-authoritative state checks. It runs after client suites report, so use it to verify the actual result of client RemoteEvent interactions. For example, assert that a rejected client request did not change server-owned currency, inventory, rewards, or progression. Adapt the example to your own game schema; V55 does not guess remote names or state locations.

The plugin can start 1–8 clients and add late joiners, with the total limited to eight. The server waits for a ready acknowledgement from every connected client before dispatching the run. Its optional leave test targets one identified client after that client reports; the client retries until CanLeaveTest() returns true, and the server confirms that exact Player through PlayerRemoving followed by the matching Players.ChildRemoved event before counting the departure. The run remains incomplete when the selected player is not actually removed from Players.

## Results and report validation

The plugin displays a JSON result returned by StudioTestService:EndTest(). Copy the JSON to a project-local file such as .roblox-codex/reports/latest-studio-run.json, then run:

~~~sh
python TOOLKIT_ROOT/v55/tools/studio_test.py --project-root . report --input .roblox-codex/reports/latest-studio-run.json
~~~

V55 uses four distinct statuses:
- **passed**: server and every expected client supplied complete evidence; every group has at least one passing test and no failed/timed-out tests; any requested leave was observed.
- **failed**: at least one suite has a failed or timed-out test.
- **blocked**: a required suite could not run or setup was blocked.
- **incomplete**: expected client evidence is missing, a requested leave was not observed, a result is unknown, or evidence is otherwise incomplete.

A NoTests or all-skipped run is not a pass. The server and client runners require at least one passing test and zero failed/timed-out tests before classifying a suite as passed. The CLI cross-checks test counts against detailed test results before accepting a report as passed. The plugin captures at most 200 Output messages observed through LogService.MessageOut and redacts common token patterns only. Redaction is not a guarantee; never put credentials, cookies, personal information, or secrets in test names, assertion messages, errors, or Output. Review reports before sharing.

## Regression scaffolding

Generate a scaffold from a failed report:

~~~sh
python TOOLKIT_ROOT/v55/tools/studio_test.py --project-root . regression --report .roblox-codex/reports/latest-studio-run.json --test-id "Suite::test id" --kind server
~~~

The test ID must refer to a failed, timed-out, or unknown result. The new file is non-overwriting and intentionally calls context:Skip(). Recreate the smallest deterministic failure, write the assertions, register the returned module, and remove the skip only after verifying the regression in Studio. A generated TODO is not a working test.

## Safety and verification boundaries

- TestService.Enabled is false in Edit mode and published live servers. The sample runners check it before registering or running tests.
- ExecuteMultiplayerTestAsync is called by the plugin; AddPlayers and EndTest remain server-side; client LeaveTest calls check CanLeaveTest first.
- V55 does not save places, publish experiences, call Open Cloud, or directly access DataStores. Custom tests should use isolated test fixtures and must not mutate production data.
- Scaffolding never overwrites existing project files, and the plugin builder refuses to overwrite its output.
- The Python CLI validates configuration and captured evidence; it does not control Studio or claim that runtime tests occurred.
- CI compiles the Luau examples and runs Python/cumulative regression checks. Actual Studio multiplayer, UI, join/leave, deliberate-failure, and Output-capture acceptance tests still require Roblox Studio.

## Official Roblox references

- [TestService](https://create.roblox.com/docs/reference/engine/classes/TestService)
- [TestSuite](https://create.roblox.com/docs/reference/engine/classes/TestSuite)
- [TestCase](https://create.roblox.com/docs/reference/engine/classes/TestCase)
- [TestRunResult](https://create.roblox.com/docs/reference/engine/classes/TestRunResult)
- [StudioTestService](https://create.roblox.com/docs/reference/engine/classes/StudioTestService)
- [VirtualInput](https://create.roblox.com/docs/reference/engine/classes/VirtualInput)
- [Studio testing modes](https://create.roblox.com/docs/studio/testing-modes)
