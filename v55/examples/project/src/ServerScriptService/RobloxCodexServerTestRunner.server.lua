-- V55 Studio-only server test bootstrap.
-- Install through the configured Rojo source tree; this is inert in live experiences.
local TestService = game:GetService("TestService")
if not TestService.Enabled then
    return
end

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local StudioTestService = game:GetService("StudioTestService")

local argsOk, args = pcall(function()
    return StudioTestService:GetTestArgs()
end)
if not argsOk or type(args) ~= "table" or type(args.run_id) ~= "string" then
    warn("[RobloxCodex V55] No V55 runner arguments. Start this place through the Studio Test Runner plugin.")
    return
end

local runId = args.run_id
local initialClients = math.clamp(math.floor(tonumber(args.initial_clients) or 1), 1, 8)
local lateJoiners = math.clamp(math.floor(tonumber(args.late_joiners) or 0), 0, 8)
local expectedClients = math.clamp(math.floor(tonumber(args.expected_clients) or (initialClients + lateJoiners)), 1, 8)
local clientWaitSeconds = math.clamp(tonumber(args.client_wait_seconds) or 45, 1, 180)
local reportWaitSeconds = math.clamp(tonumber(args.client_report_wait_seconds) or 35, 1, 180)
local leaveWaitSeconds = math.clamp(tonumber(args.leave_wait_seconds) or 10, 1, 60)
local leaveOneClient = args.leave_one_client == true
local uiWarmupSeconds = math.clamp(tonumber(args.ui_warmup_seconds) or 0, 0, 15)

if initialClients + lateJoiners ~= expectedClients or expectedClients > 8 then
    StudioTestService:EndTest({
        version = "55.0.0",
        run_id = runId,
        status = "blocked",
        expected_clients = expectedClients,
        received_client_reports = 0,
        server = { status = "blocked", total = 0, passed = 0, failed = 0, skipped = 0, tests = {} },
        clients = {},
        leave_requested = leaveOneClient,
        leave_observed = false,
        error = "Client-count arguments are inconsistent or exceed the eight-client Studio limit.",
    })
    return
end

local bridgeName = "RobloxCodexTestBridge"
local bridge = ReplicatedStorage:FindFirstChild(bridgeName)
if bridge and not bridge:IsA("RemoteEvent") then
    StudioTestService:EndTest({
        version = "55.0.0",
        run_id = runId,
        status = "blocked",
        expected_clients = expectedClients,
        received_client_reports = 0,
        server = { status = "blocked", total = 0, passed = 0, failed = 0, skipped = 0, tests = {} },
        clients = {},
        leave_requested = leaveOneClient,
        leave_observed = false,
        error = "ReplicatedStorage.RobloxCodexTestBridge exists but is not a RemoteEvent.",
    })
    return
end
if not bridge then
    bridge = Instance.new("RemoteEvent")
    bridge.Name = bridgeName
    bridge.Parent = ReplicatedStorage
end

local readyPlayers = {}
local clientReportsByPlayer = {}
local clientReports = {}
local leaveObserved = false
local leaveRemovingObserved = false
local leaveCount = 0
local leaveTargetPlayer = nil
local requestedLeaveSent = false
local finished = false

Players.PlayerRemoving:Connect(function(player)
    leaveCount += 1
    if leaveOneClient and leaveTargetPlayer ~= nil and player == leaveTargetPlayer then
        leaveRemovingObserved = true
    end
end)

Players.ChildRemoved:Connect(function(child)
    if leaveRemovingObserved and leaveTargetPlayer ~= nil and child == leaveTargetPlayer then
        leaveObserved = true
    end
end)

bridge.OnServerEvent:Connect(function(player, action, payload)
    if action == "ready" then
        readyPlayers[player] = true
        return
    end
    if action ~= "result" or type(payload) ~= "table" or payload.run_id ~= runId then
        return
    end
    if clientReportsByPlayer[player] then
        return
    end
    local status = payload.status
    if status ~= "passed" and status ~= "failed" and status ~= "blocked" and status ~= "incomplete" then
        status = "incomplete"
    end
    local group = payload.tests
    if type(group) ~= "table" then
        group = { status = "incomplete", total = 0, passed = 0, failed = 0, skipped = 0, tests = {} }
    end
    clientReportsByPlayer[player] = true
    table.insert(clientReports, group)
    if leaveOneClient and not requestedLeaveSent then
        requestedLeaveSent = true
        leaveTargetPlayer = player
        bridge:FireClient(player, "leave", runId, math.max(1, leaveWaitSeconds - 2))
    end
end)

local function redact(value)
    local message = tostring(value or "")
    message = message:gsub("gh[pousr]_[%w_%-]+", "[REDACTED]")
    message = message:gsub("rbx[a-zA-Z0-9_%-]+", "[REDACTED]")
    message = message:gsub("([Aa][Pp][Ii][Kk][Ee][Yy]%s*[:=]%s*)[^%s]+", "%1[REDACTED]")
    message = message:gsub("([Tt][Oo][Kk][Ee][Nn]%s*[:=]%s*)[^%s]+", "%1[REDACTED]")
    message = message:gsub("([Ss][Ee][Cc][Rr][Ee][Tt]%s*[:=]%s*)[^%s]+", "%1[REDACTED]")
    return string.sub(message, 1, 1000)
end

local function summarize(result)
    local tests = {}
    for _, item in result:GetTests() do
        local entry = {
            test_id = item.TestId,
            test_name = item.TestName,
            status = item.Status.Name,
            skip_reason = item.SkipReason,
            failed_checks = item.FailedChecks,
            passed_checks = item.PassedChecks,
            uncaught_error = redact(item.UncaughtError),
            failures = {},
        }
        for _, failure in item:GetFailures() do
            table.insert(entry.failures, {
                line = failure.Line,
                message = redact(failure.Message),
            })
        end
        table.insert(tests, entry)
    end
    local status = "incomplete"
    if result.Status == Enum.TestRunStatus.Pass
        and result.Total > 0
        and result.Passed > 0
        and result.Failed == 0 then
        status = "passed"
    elseif result.Status == Enum.TestRunStatus.Fail or result.Failed > 0 then
        status = "failed"
    elseif result.Total == 0 or result.Status == Enum.TestRunStatus.NoTests or result.Passed == 0 then
        status = "blocked"
    end
    return {
        status = status,
        total = result.Total,
        passed = result.Passed,
        failed = result.Failed,
        skipped = result.Skipped,
        tests = tests,
    }
end

local function finish(report)
    if finished then
        return
    end
    finished = true
    local ok, err = pcall(function()
        StudioTestService:EndTest(report)
    end)
    if not ok then
        warn("[RobloxCodex V55] Could not return the test report to Studio: " .. tostring(err))
    end
end

local function countReadyConnectedPlayers()
    local count = 0
    for _, player in Players:GetPlayers() do
        if readyPlayers[player] == true then
            count += 1
        end
    end
    return count
end

local function waitForReadyPlayers(expectedCount, deadline)
    while os.clock() < deadline do
        local connectedCount = #Players:GetPlayers()
        local readyCount = countReadyConnectedPlayers()
        if connectedCount > expectedCount then
            return false, readyCount, connectedCount
        end
        if connectedCount == expectedCount and readyCount == expectedCount then
            return true, readyCount, connectedCount
        end
        task.wait(0.1)
    end
    return false, countReadyConnectedPlayers(), #Players:GetPlayers()
end

local function run()
    local initialReady, initialReadyCount, initialConnectedCount =
        waitForReadyPlayers(initialClients, os.clock() + clientWaitSeconds)
    if not initialReady then
        finish({
            version = "55.0.0",
            run_id = runId,
            status = "incomplete",
            expected_clients = expectedClients,
            received_client_reports = 0,
            server = { status = "blocked", total = 0, passed = 0, failed = 0, skipped = 0, tests = {} },
            clients = {},
            leave_requested = leaveOneClient,
            leave_observed = false,
            ready_client_count = initialReadyCount,
            connected_client_count = initialConnectedCount,
            error = string.format(
                "Initial client readiness timed out or the cohort size was unexpected (%d connected, %d ready; expected %d).",
                initialConnectedCount, initialReadyCount, initialClients
            ),
        })
        return
    end

    if lateJoiners > 0 then
        local addOk, addError = pcall(function()
            StudioTestService:AddPlayers(lateJoiners)
        end)
        if not addOk then
            finish({
                version = "55.0.0",
                run_id = runId,
                status = "blocked",
                expected_clients = expectedClients,
                received_client_reports = 0,
                server = { status = "blocked", total = 0, passed = 0, failed = 0, skipped = 0, tests = {} },
                clients = {},
                leave_requested = leaveOneClient,
                leave_observed = false,
                error = "StudioTestService:AddPlayers failed: " .. tostring(addError),
            })
            return
        end
    end

    local allClientsReady, allClientsReadyCount, allClientsConnectedCount =
        waitForReadyPlayers(expectedClients, os.clock() + clientWaitSeconds)
    if not allClientsReady then
        finish({
            version = "55.0.0",
            run_id = runId,
            status = "incomplete",
            expected_clients = expectedClients,
            received_client_reports = 0,
            server = { status = "blocked", total = 0, passed = 0, failed = 0, skipped = 0, tests = {} },
            clients = {},
            leave_requested = leaveOneClient,
            leave_observed = false,
            ready_client_count = allClientsReadyCount,
            connected_client_count = allClientsConnectedCount,
            error = string.format(
                "Full client readiness timed out or the cohort size was unexpected (%d connected, %d ready; expected %d).",
                allClientsConnectedCount, allClientsReadyCount, expectedClients
            ),
        })
        return
    end

    bridge:FireAllClients("run", runId, {
        ui_warmup_seconds = uiWarmupSeconds,
        ui_tap_points = type(args.ui_tap_points) == "table" and args.ui_tap_points or {},
        leave_one_client = leaveOneClient,
    })

    local reportDeadline = os.clock() + reportWaitSeconds
    while #clientReports < expectedClients and os.clock() < reportDeadline do
        task.wait(0.1)
    end

    if leaveOneClient and requestedLeaveSent then
        local leaveDeadline = os.clock() + leaveWaitSeconds + 1
        while not leaveObserved and os.clock() < leaveDeadline do
            task.wait(0.1)
        end
    end

    local serverGroup
    local serverOk, serverError = pcall(function()
        local serverCases = require(ReplicatedStorage:WaitForChild("RobloxCodexTests"):WaitForChild("ServerTests"))
        local suite = TestService:RegisterSuite("Roblox Codex Server Smoke", {
            Tags = { "v55", "server", "smoke" },
            TimeoutSec = 20,
        })
        serverCases.Register(suite, {
            expected_clients = expectedClients,
            expected_active_clients = math.max(0, expectedClients - (leaveObserved and 1 or 0)),
            initial_clients = initialClients,
            late_joiners = lateJoiners,
        })
        local result = TestService:RunTestsAsync({ Suite = "Roblox Codex Server Smoke" })
        serverGroup = summarize(result)
    end)
    if not serverOk then
        serverGroup = {
            status = "blocked",
            total = 0,
            passed = 0,
            failed = 0,
            skipped = 0,
            tests = {},
            error = redact(serverError),
        }
    end



    local anyFailed = serverGroup.status == "failed"
    local anyBlocked = serverGroup.status == "blocked"
    for _, client in clientReports do
        anyFailed = anyFailed or client.status == "failed"
        anyBlocked = anyBlocked or client.status == "blocked"
    end

    local status = "passed"
    if anyFailed then
        status = "failed"
    elseif anyBlocked then
        status = "blocked"
    elseif #clientReports ~= expectedClients or serverGroup.status ~= "passed" then
        status = "incomplete"
    elseif leaveOneClient and not leaveObserved then
        status = "incomplete"
    else
        for _, client in clientReports do
            if client.status ~= "passed" then
                status = "incomplete"
                break
            end
        end
    end

    finish({
        version = "55.0.0",
        run_id = runId,
        status = status,
        expected_clients = expectedClients,
        received_client_reports = #clientReports,
        server = serverGroup,
        clients = clientReports,
        leave_requested = leaveOneClient,
        leave_observed = leaveObserved,
        connected_clients_at_start = allClientsConnectedCount,
        ready_clients_at_start = allClientsReadyCount,
        leave_target_observed = leaveTargetPlayer ~= nil and leaveObserved,
        player_leave_events = leaveCount,
        completed_at_unix = os.time(),
    })
end

task.spawn(run)
