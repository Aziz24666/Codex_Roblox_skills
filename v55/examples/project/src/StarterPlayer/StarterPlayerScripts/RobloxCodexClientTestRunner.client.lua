-- V55 Studio-only client test bootstrap.
-- TestService is disabled in published experiences; this script is inert there.
local TestService = game:GetService("TestService")
if not TestService.Enabled then
    return
end

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local StudioTestService = game:GetService("StudioTestService")
local UserInputService = game:GetService("UserInputService")

local bridge = ReplicatedStorage:WaitForChild("RobloxCodexTestBridge", 45)
if not bridge or not bridge:IsA("RemoteEvent") then
    warn("[RobloxCodex V55] Test bridge did not appear.")
    return
end

local handledRuns = {}
local leaveRunId = nil

local function runUiInput(points)
    if type(points) ~= "table" or #points == 0 then
        return { status = "not_requested", points = 0 }
    end
    if #points > 10 then
        return { status = "blocked", points = 0, error = "UI input sequence exceeds the ten-point limit." }
    end
    local ok, virtualInput = pcall(function()
        return UserInputService:CreateVirtualInput()
    end)
    if not ok or not virtualInput then
        return { status = "blocked", points = 0, error = "VirtualInput is not available in this client test session." }
    end
    local sent = 0
    for _, point in points do
        if typeof(point) ~= "Vector2" then
            return { status = "blocked", points = sent, error = "UI input point is not a Vector2." }
        end
        local pointOk, pointError = pcall(function()
            virtualInput:SendMousePosition(point)
            virtualInput:SendMouseButton(point, Enum.UserInputType.MouseButton1, true, 0)
            virtualInput:SendMouseButton(point, Enum.UserInputType.MouseButton1, false, 0)
        end)
        if not pointOk then
            return { status = "incomplete", points = sent, error = string.sub(tostring(pointError), 1, 500) }
        end
        sent += 1
        task.wait(0.15)
    end
    return { status = "sent", points = sent }
end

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

bridge.OnClientEvent:Connect(function(action, runId, options)
    if action == "leave" then
        if type(runId) == "string" and leaveRunId == runId then
            local leaveWaitSeconds = math.clamp(tonumber(options) or 8, 1, 30)
            task.spawn(function()
                local deadline = os.clock() + leaveWaitSeconds
                while os.clock() < deadline do
                    local canLeaveOk, canLeave = pcall(function()
                        return StudioTestService:CanLeaveTest()
                    end)
                    if canLeaveOk and canLeave == true then
                        local leaveOk, leaveError = pcall(function()
                            StudioTestService:LeaveTest()
                        end)
                        if not leaveOk then
                            warn("[RobloxCodex V55] Client leave request failed: " .. tostring(leaveError))
                        end
                        return
                    end
                    task.wait(0.1)
                end
                warn("[RobloxCodex V55] CanLeaveTest did not permit departure before the leave timeout.")
            end)
        end
        return
    end

    if action ~= "run" or type(runId) ~= "string" or handledRuns[runId] then
        return
    end
    handledRuns[runId] = true
    options = type(options) == "table" and options or {}
    if options.leave_one_client == true then
        leaveRunId = runId
    end

    task.spawn(function()
        local warmup = math.clamp(tonumber(options.ui_warmup_seconds) or 0, 0, 15)
        if warmup > 0 then
            task.wait(warmup)
        end

        local uiInput = runUiInput(options.ui_tap_points)
        local group
        local ok, err = pcall(function()
            local testCases = require(ReplicatedStorage:WaitForChild("RobloxCodexTests"):WaitForChild("ClientTests"))
            local suite = TestService:RegisterSuite("Roblox Codex Client Smoke", {
                Tags = { "v55", "client", "smoke" },
                TimeoutSec = 20,
            })
            testCases.Register(suite, {
                player = Players.LocalPlayer,
                player_gui = Players.LocalPlayer:WaitForChild("PlayerGui", 10),
                ui_input = uiInput,
                requested_ui_points = type(options.ui_tap_points) == "table" and #options.ui_tap_points or 0,
            })
            local result = TestService:RunTestsAsync({ Suite = "Roblox Codex Client Smoke" })
            group = summarize(result)
        end)

        if not ok then
            group = {
                status = "blocked",
                total = 0,
                passed = 0,
                failed = 0,
                skipped = 0,
                tests = {},
                error = redact(err),
            }
        end

        group.ui_input = uiInput
        if (uiInput.status == "blocked" or uiInput.status == "incomplete") and group.status == "passed" then
            group.status = "incomplete"
        end
        bridge:FireServer("result", {
            run_id = runId,
            status = group.status,
            tests = group,
        })
    end)
end)
bridge:FireServer("ready")

