-- V55 Studio plugin: run TestService suites in a disposable Studio test place.
local HttpService = game:GetService("HttpService")
local StudioTestService = game:GetService("StudioTestService")
local LogService = game:GetService("LogService")

local toolbar = plugin:CreateToolbar("Roblox Codex")
local toggleButton = toolbar:CreateButton(
    "RobloxCodexTests", "Open V55 automated tests",
    "rbxassetid://4458901886", "Roblox Codex Tests"
)
local widgetInfo = DockWidgetPluginGuiInfo.new(
    Enum.InitialDockState.Right, false, true, 440, 560, 360, 360
)
local widget = plugin:CreateDockWidgetPluginGui("RobloxCodexV55TestRunner", widgetInfo)
widget.Title = "Roblox Codex Tests — V55"

local root = Instance.new("Frame")
root.Size = UDim2.fromScale(1, 1)
root.BackgroundColor3 = Color3.fromRGB(35, 38, 45)
root.Parent = widget

local title = Instance.new("TextLabel")
title.Size = UDim2.new(1, -24, 0, 34)
title.Position = UDim2.fromOffset(12, 10)
title.BackgroundTransparency = 1
title.Text = "Roblox Codex — Studio Test Runner"
title.TextColor3 = Color3.new(1, 1, 1)
title.TextSize = 18
title.Font = Enum.Font.SourceSansBold
title.TextXAlignment = Enum.TextXAlignment.Left
title.Parent = root

local suiteBox = Instance.new("TextBox")
suiteBox.Size = UDim2.new(1, -24, 0, 32)
suiteBox.Position = UDim2.fromOffset(12, 54)
suiteBox.PlaceholderText = "Suite name (blank = all suites)"
suiteBox.Text = ""
suiteBox.ClearTextOnFocus = false
suiteBox.TextColor3 = Color3.new(1, 1, 1)
suiteBox.BackgroundColor3 = Color3.fromRGB(54, 59, 69)
suiteBox.Parent = root

local status = Instance.new("TextLabel")
status.Size = UDim2.new(1, -24, 0, 44)
status.Position = UDim2.fromOffset(12, 96)
status.BackgroundTransparency = 1
status.Text = "Review the target place before starting a test."
status.TextWrapped = true
status.TextColor3 = Color3.fromRGB(220, 220, 220)
status.TextSize = 14
status.TextXAlignment = Enum.TextXAlignment.Left
status.Parent = root

local output = Instance.new("TextBox")
output.Size = UDim2.new(1, -24, 1, -194)
output.Position = UDim2.fromOffset(12, 184)
output.BackgroundColor3 = Color3.fromRGB(24, 27, 33)
output.TextColor3 = Color3.fromRGB(230, 230, 230)
output.TextSize = 12
output.Font = Enum.Font.Code
output.TextXAlignment = Enum.TextXAlignment.Left
output.TextYAlignment = Enum.TextYAlignment.Top
output.TextWrapped = false
output.MultiLine = true
output.ClearTextOnFocus = false
output.TextEditable = false
output.Text = "No run report yet. Select Solo, 2, 4, or 8 clients."
output.Parent = root

local running = false
local function getLogHistory()
    local ok, history = pcall(function() return LogService:GetLogHistory() end)
    if ok and typeof(history) == "table" then return true, history end
    return false, {}
end

local function runSession(clientCount)
    if running then status.Text = "A test session is already running." return end
    if StudioTestService.EditModeActive ~= true then
        status.Text = "Studio is not idle in Edit mode. Stop any current playtest first."
        return
    end

    running = true
    status.Text = "Starting " .. (clientCount == 1 and "solo" or tostring(clientCount) .. "-client") .. " Studio tests..."
    output.Text = "Running. Studio may open multiple client windows."
    local runId = HttpService:GenerateGUID(false)
    local logOkBefore, beforeHistory = getLogHistory()
    local beforeCount = #beforeHistory
    local startMillis = DateTime.now().UnixTimestampMillis

    task.spawn(function()
        local args = {
            version = "55.0.0", runId = runId, clientCount = clientCount,
            joinTimeoutSec = 30, outputLimit = 200, suiteName = suiteBox.Text,
        }
        local callOk, serverReport = pcall(function()
            if clientCount == 1 then
                return StudioTestService:ExecutePlayModeAsync(args)
            end
            return StudioTestService:ExecuteMultiplayerTestAsync(clientCount, args)
        end)
        local logOkAfter, afterHistory = getLogHistory()
        local entries = {}
        if logOkAfter then
            local first = 1
            if logOkBefore and #afterHistory >= beforeCount then first = beforeCount + 1 end
            first = math.max(first, #afterHistory - 199)
            for index = first, #afterHistory do
                local item = afterHistory[index]
                table.insert(entries, {
                    message = tostring(item.message or ""),
                    message_type = typeof(item.messageType) == "EnumItem" and item.messageType.Name or tostring(item.messageType or ""),
                    timestamp = tonumber(item.timestamp) or 0,
                })
            end
        end

        local testRun = callOk and typeof(serverReport) == "table" and serverReport.test_run or nil
        local report = {
            schema_version = 1, version = "55.0.0", run_id = runId,
            started_at_unix_ms = startMillis,
            completed_at_unix_ms = DateTime.now().UnixTimestampMillis,
            run_complete = callOk and typeof(serverReport) == "table" and serverReport.run_complete == true,
            mode = clientCount == 1 and "solo" or "multiplayer",
            requested_clients = clientCount,
            observed_clients = callOk and typeof(serverReport) == "table" and tonumber(serverReport.observed_clients) or 0,
            test_run = testRun,
            server_report = callOk and serverReport or nil,
            output_log = {
                available = logOkAfter,
                scope = "Studio-visible-history-best-effort",
                entries = entries,
            },
        }
        if not callOk then
            report.blocked_reason = "StudioTestService could not start/complete session: " .. tostring(serverReport)
        elseif typeof(serverReport) ~= "table" then
            report.blocked_reason = "StudioTestService returned no serializable server report."
        elseif serverReport.blocked_reason then
            report.blocked_reason = tostring(serverReport.blocked_reason)
        end

        local failed = testRun and tonumber(testRun.failed) or 0
        local total = testRun and tonumber(testRun.total) or 0
        local passed = testRun and tonumber(testRun.passed) or 0
        local skipped = testRun and tonumber(testRun.skipped) or 0
        if report.blocked_reason then
            report.status = "blocked"
        elseif failed > 0 then
            report.status = "failed"
        elseif not report.run_complete or total == 0 or passed == 0
            or report.observed_clients < clientCount or not logOkAfter or skipped > 0 then
            report.status = "incomplete"
        else
            report.status = "passed"
        end

        pcall(function() plugin:SetSetting("RobloxCodexV55LastRun", report) end)
        local encodeOk, encoded = pcall(function() return HttpService:JSONEncode(report) end)
        output.Text = encodeOk and encoded or ("Report encoding failed: " .. tostring(encoded))
        status.Text = "Run status: " .. report.status .. " | " .. tostring(passed)
            .. " passed, " .. tostring(failed) .. " failed, " .. tostring(skipped) .. " skipped"
        running = false
    end)
end

local function addButton(label, count, offset)
    local button = Instance.new("TextButton")
    button.Size = UDim2.fromOffset(92, 30)
    button.Position = UDim2.fromOffset(12 + offset, 144)
    button.Text = label
    button.TextSize = 14
    button.Font = Enum.Font.SourceSansBold
    button.TextColor3 = Color3.new(1, 1, 1)
    button.BackgroundColor3 = Color3.fromRGB(54, 93, 145)
    button.Parent = root
    button.Activated:Connect(function() runSession(count) end)
end

addButton("Solo", 1, 0)
addButton("2 clients", 2, 100)
addButton("4 clients", 4, 200)
addButton("8 clients", 8, 300)
toggleButton.Click:Connect(function() widget.Enabled = not widget.Enabled end)
