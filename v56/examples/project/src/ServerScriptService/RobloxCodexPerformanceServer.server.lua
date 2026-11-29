-- V56 read-only server performance collector.
-- Set the metadata below and capture the matching client run separately.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Stats = game:GetService("Stats")
local HttpService = game:GetService("HttpService")

local SETTINGS = {
    enabled = false, -- Change to true only for an explicitly started benchmark session.
    runId = "replace-with-unique-run-id",
    buildId = "replace-with-commit-or-build-id",
    scenarioId = "main-gameplay-loop",
    deviceClass = "server",
    deviceLabel = "Roblox-server-instance",
    operatingSystem = "managed-roblox-server",
    networkProfile = { label = "uncontrolled", latency_ms = nil, jitter_ms = nil, packet_loss_pct = nil },
    durationSeconds = 180,
    warmupSeconds = 30,
    sampleIntervalSeconds = 0.25,
}

if not SETTINGS.enabled then
    warn("Roblox Codex V56 performance collector is disabled. Set SETTINGS.enabled = true to start a controlled capture.")
    return
end

local function playerFingerprint(): string
    local ids = {}
    for _, item in Players:GetPlayers() do table.insert(ids, tostring(item.UserId)) end
    table.sort(ids)
    return table.concat(ids, ",")
end

local metrics = {}
local function metric(name: string, unit: string)
    metrics[name] = { unit = unit, samples = {} }
end
local function add(name: string, value: number?)
    if value ~= nil and value == value and value >= 0 and value < math.huge then
        table.insert(metrics[name].samples, value)
    end
end

metric("server_heartbeat_ms", "ms")
metric("server_physics_step_ms", "ms")
metric("network_ping_ms", "ms")
metric("instance_count", "count")
metric("data_send_kbps", "KB/s")
metric("data_receive_kbps", "KB/s")
if Stats.MemoryTrackingEnabled then metric("memory_mb", "MB") end

local initialPlayers = playerFingerprint()
local sessionStable = true
Players.PlayerAdded:Connect(function() sessionStable = false end)
Players.PlayerRemoving:Connect(function() sessionStable = false end)
local initialCount = #Players:GetPlayers()
local startedAt = DateTime.now():ToIsoDate()
local startClock = os.clock()
local lastSample = 0
local finished = false
local sampleConnection

local function finish()
    if finished then return end
    finished = true
    if sampleConnection then sampleConnection:Disconnect() end
    local capture = {
        schema_version = 1, version = "56.0.0", run_id = SETTINGS.runId,
        build_id = SETTINGS.buildId, scenario_id = SETTINGS.scenarioId, role = "server",
        started_at_utc = startedAt, duration_seconds = SETTINGS.durationSeconds,
        warmup_seconds = SETTINGS.warmupSeconds,
        environment = {
            device_class = SETTINGS.deviceClass, device_label = SETTINGS.deviceLabel,
            os = SETTINGS.operatingSystem, input_capabilities = {}, network_profile = SETTINGS.networkProfile,
            player_count = initialCount, session_stable = sessionStable and initialPlayers == playerFingerprint(),
        },
        metrics = metrics,
    }
    print("ROBLOX_CODEX_PERF_CAPTURE:" .. HttpService:JSONEncode(capture))
end

sampleConnection = RunService.Heartbeat:Connect(function()
    local elapsed = os.clock() - startClock
    if elapsed < SETTINGS.warmupSeconds then return end
    if elapsed >= SETTINGS.warmupSeconds + SETTINGS.durationSeconds then finish(); return end
    if elapsed - lastSample < SETTINGS.sampleIntervalSeconds then return end
    lastSample = elapsed
    add("server_heartbeat_ms", Stats.HeartbeatTime * 1000)
    add("server_physics_step_ms", Stats.PhysicsStepTime * 1000)
    add("instance_count", Stats.InstanceCount)
    add("data_send_kbps", Stats.DataSendKbps)
    add("data_receive_kbps", Stats.DataReceiveKbps)
    local pingTotal, pingCount = 0, 0
    for _, player in Players:GetPlayers() do
        local ok, pingSeconds = pcall(function() return player:GetNetworkPing() end)
        if ok and pingSeconds >= 0 then pingTotal += pingSeconds * 1000; pingCount += 1 end
    end
    if pingCount > 0 then add("network_ping_ms", pingTotal / pingCount) end
    if metrics.memory_mb then
        local ok, value = pcall(function() return Stats:GetTotalMemoryUsageMb() end)
        if ok then add("memory_mb", value) end
    end
end)

task.delay(SETTINGS.warmupSeconds + SETTINGS.durationSeconds + 5, finish)
