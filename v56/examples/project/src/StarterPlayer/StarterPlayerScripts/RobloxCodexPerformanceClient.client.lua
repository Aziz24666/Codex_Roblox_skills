-- V56 read-only client performance collector.
-- Put this LocalScript in StarterPlayerScripts after copying it from the example path.
-- Set the metadata below for every benchmark run. Run on the intended physical target.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Stats = game:GetService("Stats")
local UserInputService = game:GetService("UserInputService")
local HttpService = game:GetService("HttpService")

local SETTINGS = {
    enabled = false, -- Change to true only for an explicitly started benchmark session.
    runId = "replace-with-unique-run-id",
    buildId = "replace-with-commit-or-build-id",
    scenarioId = "main-gameplay-loop",
    deviceClass = "mobile-low-end", -- e.g. mobile-low-end, mobile-high-end, desktop-low-end, desktop-high-end, console
    deviceLabel = "replace-with-device-model",
    operatingSystem = "replace-with-os-and-version",
    networkProfile = { label = "uncontrolled", latency_ms = nil, jitter_ms = nil, packet_loss_pct = nil },
    durationSeconds = 180,
    warmupSeconds = 30,
    sampleIntervalSeconds = 0.25,
}

if not SETTINGS.enabled then
    warn("Roblox Codex V56 performance collector is disabled. Set SETTINGS.enabled = true to start a controlled capture.")
    return
end

local player = Players.LocalPlayer
local function playerFingerprint(): string
    local ids = {}
    for _, item in Players:GetPlayers() do
        table.insert(ids, tostring(item.UserId))
    end
    table.sort(ids)
    return table.concat(ids, ",")
end

local inputCapabilities = {}
if UserInputService.TouchEnabled then table.insert(inputCapabilities, "touch") end
if UserInputService.KeyboardEnabled then table.insert(inputCapabilities, "keyboard") end
if UserInputService.GamepadEnabled then table.insert(inputCapabilities, "gamepad") end
if UserInputService.MouseEnabled then table.insert(inputCapabilities, "mouse") end

local metrics = {}
local function metric(name: string, unit: string)
    metrics[name] = { unit = unit, samples = {} }
end
local function add(name: string, value: number?)
    if value ~= nil and value == value and value >= 0 and value < math.huge then
        table.insert(metrics[name].samples, value)
    end
end

metric("client_frame_ms", "ms")
metric("client_render_cpu_ms", "ms")
metric("client_render_gpu_ms", "ms")
metric("network_ping_ms", "ms")
metric("instance_count", "count")
metric("scene_drawcalls", "count")
metric("scene_triangles", "count")
metric("data_send_kbps", "KB/s")
metric("data_receive_kbps", "KB/s")
if Stats.MemoryTrackingEnabled then metric("memory_mb", "MB") end

local initialPlayers = playerFingerprint()
local sessionStable = true
Players.PlayerAdded:Connect(function() sessionStable = false end)
Players.PlayerRemoving:Connect(function() sessionStable = false end)
local startedAt = DateTime.now():ToIsoDate()
local startClock = os.clock()
local lastSample = 0
local sampleConnection
local finished = false

local function finish()
    if finished then return end
    finished = true
    if sampleConnection then sampleConnection:Disconnect() end
    local capture = {
        schema_version = 1,
        version = "56.0.0",
        run_id = SETTINGS.runId,
        build_id = SETTINGS.buildId,
        scenario_id = SETTINGS.scenarioId,
        role = "client",
        started_at_utc = startedAt,
        duration_seconds = SETTINGS.durationSeconds,
        warmup_seconds = SETTINGS.warmupSeconds,
        environment = {
            device_class = SETTINGS.deviceClass,
            device_label = SETTINGS.deviceLabel,
            os = SETTINGS.operatingSystem,
            input_capabilities = inputCapabilities,
            network_profile = SETTINGS.networkProfile,
            player_count = #Players:GetPlayers(),
            session_stable = sessionStable and initialPlayers == playerFingerprint(),
        },
        metrics = metrics,
    }
    print("ROBLOX_CODEX_PERF_CAPTURE:" .. HttpService:JSONEncode(capture))
end

sampleConnection = RunService.PreRender:Connect(function()
    local elapsed = os.clock() - startClock
    if elapsed < SETTINGS.warmupSeconds then return end
    if elapsed >= SETTINGS.warmupSeconds + SETTINGS.durationSeconds then
        finish()
        return
    end
    if elapsed - lastSample < SETTINGS.sampleIntervalSeconds then return end
    lastSample = elapsed

    add("client_frame_ms", Stats.FrameTime * 1000)
    add("client_render_cpu_ms", Stats.RenderCPUFrameTime * 1000)
    add("client_render_gpu_ms", Stats.RenderGPUFrameTime * 1000)
    add("network_ping_ms", player:GetNetworkPing() * 1000)
    add("instance_count", Stats.InstanceCount)
    add("scene_drawcalls", Stats.SceneDrawcallCount)
    add("scene_triangles", Stats.SceneTriangleCount)
    add("data_send_kbps", Stats.DataSendKbps)
    add("data_receive_kbps", Stats.DataReceiveKbps)
    if metrics.memory_mb then
        local ok, value = pcall(function() return Stats:GetTotalMemoryUsageMb() end)
        if ok then add("memory_mb", value) end
    end
end)

task.delay(SETTINGS.warmupSeconds + SETTINGS.durationSeconds + 5, finish)
