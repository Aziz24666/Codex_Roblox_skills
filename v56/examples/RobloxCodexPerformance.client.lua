-- V56 client-side performance probe. Client telemetry is untrusted diagnostic data only.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Stats = game:GetService("Stats")
local UserInputService = game:GetService("UserInputService")

local configModule = ReplicatedStorage:WaitForChild("RobloxCodexPerformanceConfig", 15)
if not configModule or not configModule:IsA("ModuleScript") then return end
local okConfig, config = pcall(require, configModule)
if not okConfig or type(config) ~= "table" then return end
local inStudio = RunService:IsStudio()
local explicitlyAllowedTestPlace = config.allow_non_studio == true
    and type(config.allowed_test_place_id) == "number"
    and config.allowed_test_place_id > 0
    and game.PlaceId == config.allowed_test_place_id
if not inStudio and not explicitlyAllowedTestPlace then return end

local folder = ReplicatedStorage:WaitForChild("RobloxCodexPerformance", 15)
local bridge = folder and folder:WaitForChild("Telemetry", 15)
if not bridge or not bridge:IsA("RemoteEvent") then return end

local frameSamples = {}
local renderCpuSamples = {}
local renderGpuSamples = {}
local collecting = false
RunService.PreRender:Connect(function(deltaTime)
    if not collecting or #frameSamples >= 25000 then return end
    local engineFrameSeconds = Stats.FrameTime
    local frameSeconds = (type(engineFrameSeconds) == "number" and engineFrameSeconds > 0 and engineFrameSeconds < 10)
        and engineFrameSeconds or deltaTime
    if type(frameSeconds) == "number" and frameSeconds > 0 and frameSeconds < 10 then
        table.insert(frameSamples, frameSeconds * 1000)
    end
    local cpuValue = Stats.RenderCPUFrameTime
    if type(cpuValue) == "number" and cpuValue >= 0 and cpuValue < 100000 then
        table.insert(renderCpuSamples, cpuValue)
    end
    local gpuValue = Stats.RenderGPUFrameTime
    if type(gpuValue) == "number" and gpuValue >= 0 and gpuValue < 100000 then
        table.insert(renderGpuSamples, gpuValue)
    end
end)

local function percentile(values, fraction)
    if #values == 0 then return 0 end
    local copy = table.clone(values)
    table.sort(copy)
    local position = 1 + (#copy - 1) * fraction
    local lower = math.floor(position)
    local upper = math.ceil(position)
    if lower == upper then return copy[lower] end
    return copy[lower] + (copy[upper] - copy[lower]) * (position - lower)
end

local function frameStats(values)
    local over16, over33, maximum = 0, 0, 0
    for _, value in ipairs(values) do
        if value > 16.7 then over16 += 1 end
        if value > 33.3 then over33 += 1 end
        if value > maximum then maximum = value end
    end
    local count = #values
    return {
        sample_count = count,
        p50_ms = percentile(values, 0.50),
        p95_ms = percentile(values, 0.95),
        p99_ms = percentile(values, 0.99),
        max_ms = maximum,
        over_16_7ms_pct = count > 0 and over16 / count * 100 or 0,
        over_33_3ms_pct = count > 0 and over33 / count * 100 or 0,
    }
end

local function totalMemoryMb()
    local ok, value = pcall(function()
        return Stats:GetTotalMemoryUsageMb()
    end)
    if ok and type(value) == "number" and value >= 0 then return value end
    return nil
end

local function deviceSnapshot()
    local camera = workspace.CurrentCamera
    local viewport = camera and camera.ViewportSize or Vector2.zero
    return {
        touch_enabled = UserInputService.TouchEnabled,
        keyboard_enabled = UserInputService.KeyboardEnabled,
        gamepad_enabled = UserInputService.GamepadEnabled,
        viewport_x = viewport.X,
        viewport_y = viewport.Y,
    }
end

bridge.OnClientEvent:Connect(function(action, payload)
    if action == "start" then
        frameSamples = {}
        renderCpuSamples = {}
        renderGpuSamples = {}
        collecting = true
    elseif action == "stop" then
        collecting = false
    elseif collecting and action == "ping" and type(payload) == "string" then
        bridge:FireServer("pong", payload)
    end
end)

task.wait(config.warmup_seconds or 0)
bridge:FireServer("ready")
while not collecting do
    task.wait(0.25)
end
-- Send the first completed window before the server's first sample boundary.
-- Later sends stay one interval apart so each server window receives fresh client data.
local function sendSample()
    local snapshot = frameStats(frameSamples)
    snapshot.render_cpu_p50_native = percentile(renderCpuSamples, 0.50)
    snapshot.render_cpu_p95_native = percentile(renderCpuSamples, 0.95)
    snapshot.render_gpu_p50_native = percentile(renderGpuSamples, 0.50)
    snapshot.render_gpu_p95_native = percentile(renderGpuSamples, 0.95)
    frameSamples = {}
    renderCpuSamples = {}
    renderGpuSamples = {}
    bridge:FireServer("client_sample", {
        frame_time = snapshot,
        memory_mb = totalMemoryMb(),
        device = deviceSnapshot(),
    })
end

task.wait(math.max(1, config.sample_interval_seconds - 1))
if collecting then sendSample() end
while collecting do
    task.wait(config.sample_interval_seconds)
    if not collecting then break end
    sendSample()
end
