-- V55 client test agent. It only handles requests from the V55 server test runner.
local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local StudioTestService = game:GetService("StudioTestService")

if not RunService:IsStudio() then return end

local player = Players.LocalPlayer
local folder = ReplicatedStorage:WaitForChild("RobloxCodexTestControl", 30)
if not folder then
    warn("[RobloxCodex V55] Test control folder was not replicated to this client.")
    return
end
local controlEvent = folder:WaitForChild("Control", 10)
if not controlEvent or not controlEvent:IsA("RemoteEvent") then
    warn("[RobloxCodex V55] Test control RemoteEvent is missing.")
    return
end

local function findGui(path)
    if typeof(path) ~= "string" or path == "" then return nil, "A PlayerGui-relative path is required." end
    local current = player:WaitForChild("PlayerGui")
    for _, segment in ipairs(string.split(path, ".")) do
        if segment == "" or segment == "PlayerGui" or segment == "CoreGui" then
            return nil, "Path segments must name experience GUI descendants only."
        end
        current = current:FindFirstChild(segment)
        if not current then return nil, "GUI path was not found: " .. path end
    end
    if not current:IsA("GuiObject") then return nil, "Target is not a GuiObject." end
    return current
end

local function withVirtualInput(callback)
    local input = UserInputService:CreateVirtualInput()
    if not input then return { ok = false, reason = "VirtualInput is unavailable in this Studio session." } end
    local ok, result = pcall(callback, input)
    if not ok then return { ok = false, reason = tostring(result) } end
    return result or { ok = true }
end

local function execute(command)
    if typeof(command) ~= "table" or typeof(command.type) ~= "string" then
        return { ok = false, reason = "Malformed command." }
    end
    if command.type == "probe" then
        local playerGui = player:FindFirstChildOfClass("PlayerGui")
        local input = UserInputService:CreateVirtualInput()
        return {
            ok = true, hasPlayerGui = playerGui ~= nil,
            touch_enabled = UserInputService.TouchEnabled,
            keyboard_enabled = UserInputService.KeyboardEnabled,
            mouse_enabled = UserInputService.MouseEnabled,
            virtual_input_available = input ~= nil,
        }
    elseif command.type == "click" then
        local target, reason = findGui(command.path)
        if not target then return { ok = false, reason = reason } end
        if not target:IsA("GuiButton") then return { ok = false, reason = "Click targets must be GuiButton instances." } end
        local center = target.AbsolutePosition + target.AbsoluteSize / 2
        return withVirtualInput(function(input)
            input:SendMousePosition(center)
            input:SendMouseButton(center, Enum.UserInputType.MouseButton1, true, 0)
            input:SendMouseButton(center, Enum.UserInputType.MouseButton1, false, 0)
            return { ok = true, action = "click", path = command.path }
        end)
    elseif command.type == "key" then
        if typeof(command.keyCode) ~= "string" or command.keyCode == "Escape" then
            return { ok = false, reason = "A supported non-system Enum.KeyCode name is required." }
        end
        local keyCode = Enum.KeyCode[command.keyCode]
        if not keyCode then return { ok = false, reason = "Unknown Enum.KeyCode: " .. command.keyCode } end
        return withVirtualInput(function(input)
            input:SendKey(true, keyCode, false)
            input:SendKey(false, keyCode, false)
            return { ok = true, action = "key", keyCode = command.keyCode }
        end)
    elseif command.type == "text" then
        if typeof(command.text) ~= "string" or #command.text > 1000 then
            return { ok = false, reason = "Text input must be a string of at most 1000 bytes." }
        end
        local focused = UserInputService:GetFocusedTextBox()
        if not focused or not focused:IsA("TextBox") then
            return { ok = false, reason = "No experience TextBox is currently focused." }
        end
        return withVirtualInput(function(input)
            input:SendTextInput(command.text)
            return { ok = true, action = "text" }
        end)
    elseif command.type == "leave" then
        task.delay(0.25, function()
            pcall(function()
                if StudioTestService:CanLeaveTest() then StudioTestService:LeaveTest() end
            end)
        end)
        return { ok = true, action = "leave_requested" }
    end
    return { ok = false, reason = "Unsupported V55 client command." }
end

controlEvent.OnClientEvent:Connect(function(message)
    if typeof(message) ~= "table" or message.kind ~= "command" then return end
    local ok, result = pcall(execute, message.command)
    if not ok then result = { ok = false, reason = tostring(result) } end
    controlEvent:FireServer({ kind = "response", id = message.id, result = result })
end)
controlEvent:FireServer({ kind = "ready" })
