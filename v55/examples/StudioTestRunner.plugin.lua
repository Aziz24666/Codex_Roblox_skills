-- V55 Studio Test Runner plugin source.
-- This plugin starts Studio-only test sessions; it never saves or publishes a place.
local StudioTestService = game:GetService("StudioTestService")
local LogService = game:GetService("LogService")
local HttpService = game:GetService("HttpService")
local ServerScriptService = game:GetService("ServerScriptService")

local toolbar = plugin:CreateToolbar("Roblox Codex")
local toggleButton = toolbar:CreateButton("V55 Tests", "Open the Roblox Codex Studio Test Runner", "")
local widgetInfo = DockWidgetPluginGuiInfo.new(
    Enum.InitialDockState.Right,
    false,
    true,
    430,
    620,
    340,
    420
)
local widget = plugin:CreateDockWidgetPluginGui("RobloxCodexV55StudioTests", widgetInfo)
widget.Title = "Roblox Codex — Studio Tests"

local frame = Instance.new("Frame")
frame.Name = "Root"
frame.Size = UDim2.fromScale(1, 1)
frame.BackgroundColor3 = Color3.fromRGB(32, 34, 38)
frame.Parent = widget

local padding = Instance.new("UIPadding")
padding.PaddingTop = UDim.new(0, 10)
padding.PaddingBottom = UDim.new(0, 10)
padding.PaddingLeft = UDim.new(0, 10)
padding.PaddingRight = UDim.new(0, 10)
padding.Parent = frame

local layout = Instance.new("UIListLayout")
layout.Padding = UDim.new(0, 7)
layout.SortOrder = Enum.SortOrder.LayoutOrder
layout.Parent = frame

local function label(text, height)
    local item = Instance.new("TextLabel")
    item.BackgroundTransparency = 1
    item.Size = UDim2.new(1, 0, 0, height or 22)
    item.Font = Enum.Font.Gotham
    item.TextSize = 13
    item.TextColor3 = Color3.fromRGB(235, 235, 235)
    item.TextXAlignment = Enum.TextXAlignment.Left
    item.Text = text
    item.Parent = frame
    return item
end

local function input(placeholder, defaultText)
    local item = Instance.new("TextBox")
    item.Size = UDim2.new(1, 0, 0, 30)
    item.BackgroundColor3 = Color3.fromRGB(52, 55, 61)
    item.BorderSizePixel = 0
    item.ClearTextOnFocus = false
    item.Font = Enum.Font.Code
    item.TextSize = 13
    item.TextColor3 = Color3.fromRGB(245, 245, 245)
    item.PlaceholderColor3 = Color3.fromRGB(165, 165, 165)
    item.PlaceholderText = placeholder
    item.Text = defaultText
    item.Parent = frame
    return item
end

local function button(text)
    local item = Instance.new("TextButton")
    item.Size = UDim2.new(1, 0, 0, 34)
    item.BackgroundColor3 = Color3.fromRGB(52, 95, 145)
    item.BorderSizePixel = 0
    item.Font = Enum.Font.GothamSemibold
    item.TextSize = 13
    item.TextColor3 = Color3.new(1, 1, 1)
    item.Text = text
    item.Parent = frame
    return item
end

label("Initial clients (1–8)")
local initialClientsBox = input("Initial clients", "2")
label("Late joiners (0–8; total must be 8 or fewer)")
local lateJoinersBox = input("Additional clients added during the session", "0")
label("Optional UI tap sequence: x,y;x,y (main play viewport coordinates)")
local tapSequenceBox = input("Example: 320,240;480,360", "")
local leaveButton = button("Client leave test: OFF (click to toggle)")
local runButton = button("Start Studio test (click to approve)")
local statusLabel = label("Status: idle", 24)
statusLabel.TextColor3 = Color3.fromRGB(190, 220, 190)
local outputBox = Instance.new("TextBox")
outputBox.Size = UDim2.new(1, 0, 1, -260)
outputBox.BackgroundColor3 = Color3.fromRGB(22, 24, 27)
outputBox.BorderSizePixel = 0
outputBox.ClearTextOnFocus = false
outputBox.MultiLine = true
outputBox.TextEditable = false
outputBox.TextWrapped = false
outputBox.TextXAlignment = Enum.TextXAlignment.Left
outputBox.TextYAlignment = Enum.TextYAlignment.Top
outputBox.Font = Enum.Font.Code
outputBox.TextSize = 11
outputBox.TextColor3 = Color3.fromRGB(225, 225, 225)
outputBox.Text = "Run results and captured Studio Output will appear here."
outputBox.Parent = frame

local leaveOneClient = false
local MAX_LOGS = 200
local capturedLogs = {}
local logsTruncated = false

toggleButton.Click:Connect(function()
    widget.Enabled = not widget.Enabled
end)

leaveButton.Activated:Connect(function()
    leaveOneClient = not leaveOneClient
    leaveButton.Text = leaveOneClient and "Client leave test: ON" or "Client leave test: OFF (click to toggle)"
end)

local function redact(message)
    message = tostring(message)
    message = message:gsub("gh[pousr]_[%w_%-]+", "[REDACTED]")
    message = message:gsub("rbx[a-zA-Z0-9_%-]+", "[REDACTED]")
    message = message:gsub("([Aa][Pp][Ii][Kk][Ee][Yy]%s*[:=]%s*)[^%s]+", "%1[REDACTED]")
    message = message:gsub("([Tt][Oo][Kk][Ee][Nn]%s*[:=]%s*)[^%s]+", "%1[REDACTED]")
    return string.sub(message, 1, 600)
end

local function parseTapSequence(value)
    local points = {}
    if value == nil or string.gsub(value, "%s", "") == "" then
        return points
    end
    for token in string.gmatch(value, "[^;]+") do
        local xText, yText = string.match(token, "^%s*(%d+)%s*,%s*(%d+)%s*$")
        local x = tonumber(xText)
        local y = tonumber(yText)
        if not x or not y or x > 7680 or y > 4320 then
            error("Each UI point must be integer x,y within 0..7680 by 0..4320.")
        end
        table.insert(points, Vector2.new(x, y))
        if #points > 10 then
            error("A UI tap sequence is limited to ten points.")
        end
    end
    return points
end

runButton.Activated:Connect(function()
    local initialClients = tonumber(initialClientsBox.Text)
    local lateJoiners = tonumber(lateJoinersBox.Text)
    if not initialClients or initialClients % 1 ~= 0 or initialClients < 1 or initialClients > 8 then
        statusLabel.Text = "Status: blocked — initial clients must be 1–8."
        return
    end
    if not lateJoiners or lateJoiners % 1 ~= 0 or lateJoiners < 0 or initialClients + lateJoiners > 8 then
        statusLabel.Text = "Status: blocked — client total must be 1–8."
        return
    end
    if not ServerScriptService:FindFirstChild("RobloxCodexServerTestRunner") then
        statusLabel.Text = "Status: blocked — scaffold the V55 server runner first."
        return
    end

    local tapPoints
    local parseOk, parseError = pcall(function()
        tapPoints = parseTapSequence(tapSequenceBox.Text)
    end)
    if not parseOk then
        statusLabel.Text = "Status: blocked — " .. tostring(parseError)
        return
    end

    local runId = HttpService:GenerateGUID(false)
    local expectedClients = initialClients + lateJoiners
    local args = {
        run_id = runId,
        initial_clients = initialClients,
        late_joiners = lateJoiners,
        expected_clients = expectedClients,
        client_wait_seconds = 45,
        client_report_wait_seconds = 35,
        leave_wait_seconds = 10,
        leave_one_client = leaveOneClient,
        ui_warmup_seconds = #tapPoints > 0 and 3.5 or 0,
        ui_tap_points = tapPoints,
    }

    capturedLogs = {}
    logsTruncated = false
    statusLabel.Text = "Status: starting Studio test…"
    outputBox.Text = "Waiting for Studio test results…"
    runButton.Active = false
    runButton.AutoButtonColor = false

    local connection = LogService.MessageOut:Connect(function(message, messageType)
        if #capturedLogs >= MAX_LOGS then
            logsTruncated = true
            return
        end
        local typeName = "Message"
        pcall(function()
            typeName = messageType.Name
        end)
        table.insert(capturedLogs, {
            type = typeName,
            message = redact(message),
        })
    end)

    task.spawn(function()
        local ok, result = pcall(function()
            return StudioTestService:ExecuteMultiplayerTestAsync(initialClients, args)
        end)
        connection:Disconnect()

        local finalReport
        if ok and type(result) == "table" then
            result.studio_output = capturedLogs
            result.studio_output_truncated = logsTruncated
            result.version = result.version or "55.0.0"
            finalReport = result
            if result.status == "passed" then
                statusLabel.Text = "Status: PASSED — review the evidence below."
            elseif result.status == "failed" then
                statusLabel.Text = "Status: FAILED — inspect failed tests and Output."
            elseif result.status == "blocked" then
                statusLabel.Text = "Status: BLOCKED — inspect the reason below."
            else
                statusLabel.Text = "Status: INCOMPLETE — evidence is missing or unfinished."
            end
        else
            finalReport = {
                version = "55.0.0",
                run_id = runId,
                status = "incomplete",
                expected_clients = expectedClients,
                received_client_reports = 0,
                server = { status = "blocked", total = 0, passed = 0, failed = 0, skipped = 0, tests = {} },
                clients = {},
                leave_requested = leaveOneClient,
                leave_observed = false,
                error = ok and "Studio returned no structured EndTest report." or redact(result),
                studio_output = capturedLogs,
                studio_output_truncated = logsTruncated,
            }
            statusLabel.Text = "Status: INCOMPLETE — no valid server report was returned."
        end

        local jsonOk, encoded = pcall(function()
            return HttpService:JSONEncode(finalReport)
        end)
        outputBox.Text = jsonOk and encoded or "Could not encode report: " .. redact(encoded)
        runButton.Active = true
        runButton.AutoButtonColor = true
    end)
end)
