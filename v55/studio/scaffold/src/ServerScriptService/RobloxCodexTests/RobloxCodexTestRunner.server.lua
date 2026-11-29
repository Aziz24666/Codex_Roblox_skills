-- V55 TestService runner. It intentionally does nothing outside Studio playtesting.
local RunService = game:GetService("RunService")
local TestService = game:GetService("TestService")
local StudioTestService = game:GetService("StudioTestService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local LogService = game:GetService("LogService")
local HttpService = game:GetService("HttpService")

if not RunService:IsStudio() or not TestService.Enabled then
    return
end

local function enumName(value)
    return typeof(value) == "EnumItem" and value.Name or tostring(value or "")
end

local function outputHistory(limit)
    local ok, history = pcall(function()
        return LogService:GetLogHistory()
    end)
    if not ok or typeof(history) ~= "table" then
        return { available = false, scope = "server", entries = {} }
    end
    local entries = {}
    for index = math.max(1, #history - limit + 1), #history do
        local item = history[index]
        table.insert(entries, {
            message = tostring(item.message or ""),
            message_type = enumName(item.messageType),
            timestamp = tonumber(item.timestamp) or 0,
        })
    end
    return { available = true, scope = "server-session", entries = entries }
end

local argsOk, args = pcall(function()
    return StudioTestService:GetTestArgs()
end)
if not argsOk or typeof(args) ~= "table" then
    pcall(function()
        StudioTestService:EndTest({
            schema_version = 1, version = "55.0.0", run_complete = false,
            blocked_reason = "StudioTestService did not provide a valid test argument table.",
            requested_clients = 1, observed_clients = #Players:GetPlayers(),
            test_run = nil, output_log = outputHistory(200),
        })
    end)
    return
end

local requestedClients = math.clamp(tonumber(args.clientCount) or 1, 1, 8)
local joinTimeout = math.clamp(tonumber(args.joinTimeoutSec) or 30, 5, 180)
local outputLimit = math.clamp(tonumber(args.outputLimit) or 200, 1, 512)
local runId = tostring(args.runId or HttpService:GenerateGUID(false))
local startedAt = DateTime.now().UnixTimestampMillis

local remoteFolder = ReplicatedStorage:FindFirstChild("RobloxCodexTestControl")
if remoteFolder and not remoteFolder:IsA("Folder") then
    pcall(function()
        StudioTestService:EndTest({
            schema_version = 1, version = "55.0.0", run_id = runId,
            run_complete = false, blocked_reason = "RobloxCodexTestControl exists with the wrong class.",
            mode = requestedClients == 1 and "solo" or "multiplayer",
            requested_clients = requestedClients, observed_clients = 0,
            test_run = nil, output_log = outputHistory(outputLimit),
        })
    end)
    return
end
if not remoteFolder then
    remoteFolder = Instance.new("Folder")
    remoteFolder.Name = "RobloxCodexTestControl"
    remoteFolder.Parent = ReplicatedStorage
end

local controlEvent = remoteFolder:FindFirstChild("Control")
if controlEvent and not controlEvent:IsA("RemoteEvent") then
    pcall(function()
        StudioTestService:EndTest({
            schema_version = 1, version = "55.0.0", run_id = runId,
            run_complete = false, blocked_reason = "RobloxCodexTestControl.Control exists with the wrong class.",
            mode = requestedClients == 1 and "solo" or "multiplayer",
            requested_clients = requestedClients, observed_clients = 0,
            test_run = nil, output_log = outputHistory(outputLimit),
        })
    end)
    return
end
if not controlEvent then
    controlEvent = Instance.new("RemoteEvent")
    controlEvent.Name = "Control"
    controlEvent.Parent = remoteFolder
end

local readyPlayers = {}
controlEvent.OnServerEvent:Connect(function(player, message)
    if typeof(message) == "table" and message.kind == "ready" then
        readyPlayers[player] = true
    end
end)

local deadline = os.clock() + joinTimeout
while os.clock() < deadline do
    local playerCount = #Players:GetPlayers()
    local readyCount = 0
    for player in pairs(readyPlayers) do
        if player.Parent == Players then readyCount += 1 end
    end
    if playerCount >= requestedClients and readyCount >= requestedClients then break end
    task.wait(0.1)
end

local players = Players:GetPlayers()
local readyCount = 0
for player in pairs(readyPlayers) do
    if player.Parent == Players then readyCount += 1 end
end
if #players < requestedClients or readyCount < requestedClients then
    pcall(function()
        StudioTestService:EndTest({
            schema_version = 1, version = "55.0.0", run_id = runId,
            run_complete = false,
            blocked_reason = string.format("Timed out waiting for clients: requested %d, observed %d players and %d ready agents.", requestedClients, #players, readyCount),
            mode = requestedClients == 1 and "solo" or "multiplayer",
            requested_clients = requestedClients, observed_clients = readyCount,
            test_run = nil, output_log = outputHistory(outputLimit),
        })
    end)
    return
end

table.sort(players, function(left, right) return left.UserId < right.UserId end)
local contextModule = require(script.Parent:WaitForChild("TestContext"))
local context = contextModule.new(controlEvent, players, StudioTestService)

local suitesFolder = script.Parent:FindFirstChild("Suites")
local registrationErrors = {}
if not suitesFolder or not suitesFolder:IsA("Folder") then
    table.insert(registrationErrors, "Missing Suites folder beside the V55 runner.")
else
    local modules = suitesFolder:GetChildren()
    table.sort(modules, function(left, right) return left.Name < right.Name end)
    for _, moduleScript in ipairs(modules) do
        if moduleScript:IsA("ModuleScript") then
            local requireOk, register = pcall(require, moduleScript)
            if not requireOk then
                table.insert(registrationErrors, moduleScript.Name .. " failed to load: " .. tostring(register))
            elseif typeof(register) ~= "function" then
                table.insert(registrationErrors, moduleScript.Name .. " must return function(TestService, context).")
            else
                local registerOk, registerError = pcall(register, TestService, context)
                if not registerOk then
                    table.insert(registrationErrors, moduleScript.Name .. " failed to register: " .. tostring(registerError))
                end
            end
        end
    end
end

local function finishBlocked(reason)
    pcall(function()
        StudioTestService:EndTest({
            schema_version = 1, version = "55.0.0", run_id = runId,
            run_complete = false, blocked_reason = reason,
            mode = requestedClients == 1 and "solo" or "multiplayer",
            requested_clients = requestedClients, observed_clients = readyCount,
            test_run = nil, output_log = outputHistory(outputLimit),
        })
    end)
end

if #registrationErrors > 0 then
    finishBlocked(table.concat(registrationErrors, "\n"))
    return
end

local filter = {}
if typeof(args.suiteName) == "string" and args.suiteName ~= "" then filter.Suite = args.suiteName end
if typeof(args.testId) == "string" and args.testId ~= "" then filter.TestId = args.testId end
if typeof(args.namePattern) == "string" and args.namePattern ~= "" then filter.NamePattern = args.namePattern end
if typeof(args.includeTags) == "table" and #args.includeTags > 0 then filter.IncludeTags = args.includeTags end

local runOk, result = pcall(function()
    return TestService:RunTestsAsync(next(filter) and filter or nil)
end)

local testRun = nil
if runOk and result then
    local tests = {}
    for _, item in ipairs(result:GetTests()) do
        local failures = {}
        local failuresOk, failureItems = pcall(function() return item:GetFailures() end)
        if failuresOk and typeof(failureItems) == "table" then
            for _, failure in ipairs(failureItems) do
                local message = ""
                pcall(function() message = tostring(failure.Message) end)
                table.insert(failures, { message = message, line = tonumber(failure.Line) or 0 })
            end
        end
        table.insert(tests, {
            test_id = tostring(item.TestId), test_name = tostring(item.TestName),
            suite_name = tostring(item.SuiteName), status = enumName(item.Status),
            duration_sec = tonumber(item.Duration) or 0,
            passed_checks = tonumber(item.PassedChecks) or 0,
            failed_checks = tonumber(item.FailedChecks) or 0,
            skip_reason = tostring(item.SkipReason or ""),
            uncaught_error = tostring(item.UncaughtError or ""), failures = failures,
        })
    end
    testRun = {
        status = enumName(result.Status),
        total = tonumber(result.Total) or #tests,
        passed = tonumber(result.Passed) or 0,
        failed = tonumber(result.Failed) or 0,
        skipped = tonumber(result.Skipped) or 0,
        duration_sec = tonumber(result.Duration) or 0,
        summary = tostring(result.Summary or ""), tests = tests,
    }
end

local report = {
    schema_version = 1, version = "55.0.0", run_id = runId,
    started_at_unix_ms = startedAt,
    completed_at_unix_ms = DateTime.now().UnixTimestampMillis,
    run_complete = runOk and testRun ~= nil,
    mode = requestedClients == 1 and "solo" or "multiplayer",
    requested_clients = requestedClients, observed_clients = readyCount,
    test_run = testRun, output_log = outputHistory(outputLimit),
}
if not runOk then
    report.blocked_reason = "TestService:RunTestsAsync failed: " .. tostring(result)
elseif testRun and testRun.status == "NoTests" then
    report.blocked_reason = "No TestService tests matched the selected filter."
end

local endOk, endError = pcall(function() StudioTestService:EndTest(report) end)
if not endOk then warn("[RobloxCodex V55] Could not return test report: " .. tostring(endError)) end
