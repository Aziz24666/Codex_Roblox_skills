-- V56 server-side performance probe.
-- It emits bounded, JSON-lines evidence. It does not change game state or publish anything.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Stats = game:GetService("Stats")
local HttpService = game:GetService("HttpService")

local configModule = ReplicatedStorage:FindFirstChild("RobloxCodexPerformanceConfig")
if not configModule or not configModule:IsA("ModuleScript") then
    warn("[ROBLOX_CODEX_PERF] V56 config ModuleScript is missing; probe stopped.")
    return
end
local okConfig, config = pcall(require, configModule)
if not okConfig or type(config) ~= "table" then
    warn("[ROBLOX_CODEX_PERF] V56 config could not be loaded; probe stopped.")
    return
end

local inStudio = RunService:IsStudio()
local explicitlyAllowedTestPlace = config.allow_non_studio == true
    and type(config.allowed_test_place_id) == "number"
    and config.allowed_test_place_id > 0
    and game.PlaceId == config.allowed_test_place_id
if not inStudio and not explicitlyAllowedTestPlace then
    warn("[ROBLOX_CODEX_PERF] Capture blocked: Studio is required unless this exact isolated test place is explicitly allowed.")
    return
end
if type(config.run_id) ~= "string" or config.run_id == "" or string.sub(config.run_id, 1, 7) == "replace"
    or type(config.build_fingerprint) ~= "string" or config.build_fingerprint == ""
    or string.sub(config.build_fingerprint, 1, 10) == "set-before" then
    warn("[ROBLOX_CODEX_PERF] Capture blocked: set a unique run_id and build_fingerprint in the config module.")
    return
end

local function integer(value, minimum, maximum)
    return type(value) == "number" and value % 1 == 0 and value >= minimum and value <= maximum
end
if not integer(config.duration_seconds, 30, 21600)
    or not integer(config.sample_interval_seconds, 5, 120)
    or math.floor(config.duration_seconds / config.sample_interval_seconds) < (config.minimum_samples or 5)
    or not integer(config.warmup_seconds, 0, 600)
    or not integer(config.expected_clients, 1, 200)
    or math.ceil(config.duration_seconds / config.sample_interval_seconds) > 720
    or (not explicitlyAllowedTestPlace and config.expected_clients > 8) then
    warn("[ROBLOX_CODEX_PERF] Capture blocked: duration, interval, warmup, sample cap, or client count is invalid.")
    return
end

local function getOrCreate(parent, className, name)
    local existing = parent:FindFirstChild(name)
    if existing then
        if not existing:IsA(className) then
            error(name .. " exists with the wrong class")
        end
        return existing
    end
    local object = Instance.new(className)
    object.Name = name
    object.Parent = parent
    return object
end

local okBridge, bridgeOrError = pcall(function()
    local folder = getOrCreate(ReplicatedStorage, "Folder", "RobloxCodexPerformance")
    return getOrCreate(folder, "RemoteEvent", "Telemetry")
end)
if not okBridge then
    warn("[ROBLOX_CODEX_PERF] Capture blocked: " .. tostring(bridgeOrError))
    return
end
local bridge = bridgeOrError

local function emit(record)
    local ok, encoded = pcall(function()
        return HttpService:JSONEncode(record)
    end)
    if ok then
        print("[ROBLOX_CODEX_PERF]" .. encoded)
    else
        warn("[ROBLOX_CODEX_PERF] Could not encode a bounded capture record.")
    end
end

local function percentile(values, fraction)
    if #values == 0 then
        return 0
    end
    local copy = table.clone(values)
    table.sort(copy)
    local position = 1 + (#copy - 1) * fraction
    local lower = math.floor(position)
    local upper = math.ceil(position)
    if lower == upper then
        return copy[lower]
    end
    return copy[lower] + (copy[upper] - copy[lower]) * (position - lower)
end

local function frameStats(values)
    local over16 = 0
    local over33 = 0
    local maximum = 0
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
        over_16_7ms_pct = count > 0 and (over16 / count * 100) or 0,
        over_33_3ms_pct = count > 0 and (over33 / count * 100) or 0,
    }
end

local function totalMemoryMb()
    local ok, value = pcall(function()
        return Stats:GetTotalMemoryUsageMb()
    end)
    if ok and type(value) == "number" and value >= 0 then
        return value
    end
    return nil
end

local serverFrames = {}
local latestClientSamples = {}
local clientSlots = {}
local networkState = {}
local readyClients = {}
local lastClientSampleAt = {}
local nextSlot = 0
local pingSequence = 0
local startedAt = os.clock()
local active = true

RunService.Heartbeat:Connect(function(deltaTime)
    if active and type(deltaTime) == "number" and deltaTime > 0 and deltaTime < 10 and #serverFrames < 25000 then
        table.insert(serverFrames, deltaTime * 1000)
    end
end)

local function freshNetworkState(player)
    networkState[player] = { pending = {}, rtts = {}, previousRtt = nil, jitter = {}, sent = 0, timeouts = 0 }
end

Players.PlayerAdded:Connect(function(player)
    nextSlot += 1
    clientSlots[player] = "client-" .. tostring(nextSlot)
    freshNetworkState(player)
end)
for _, player in ipairs(Players:GetPlayers()) do
    nextSlot += 1
    clientSlots[player] = "client-" .. tostring(nextSlot)
    freshNetworkState(player)
end

Players.PlayerRemoving:Connect(function(player)
    clientSlots[player] = nil
    latestClientSamples[player] = nil
    networkState[player] = nil
    readyClients[player] = nil
    lastClientSampleAt[player] = nil
end)

bridge.OnServerEvent:Connect(function(player, action, payload)
    if not active or not clientSlots[player] then return end
    if action == "ready" then
        readyClients[player] = true
    elseif action == "client_sample" and type(payload) == "table" then
        local frame = payload.frame_time
        local device = payload.device
        if type(frame) ~= "table" or type(device) ~= "table" then return end
        for _, key in ipairs({ "p50_ms", "p95_ms", "p99_ms", "max_ms", "over_16_7ms_pct", "over_33_3ms_pct" }) do
            if type(frame[key]) ~= "number" or frame[key] < 0 or frame[key] > 100000 then return end
        end
        if type(device.touch_enabled) ~= "boolean" or type(device.keyboard_enabled) ~= "boolean"
            or type(device.gamepad_enabled) ~= "boolean" or type(device.viewport_x) ~= "number"
            or type(device.viewport_y) ~= "number" or device.viewport_x < 0 or device.viewport_x > 10000
            or device.viewport_y < 0 or device.viewport_y > 10000 then return end
        local currentTime = os.clock()
        local lastReceived = lastClientSampleAt[player] or 0
        if currentTime - lastReceived < math.max(1, config.sample_interval_seconds - 1) then return end
        if type(payload.memory_mb) == "number" and (payload.memory_mb < 0 or payload.memory_mb > 2000000) then return end
        lastClientSampleAt[player] = currentTime
        latestClientSamples[player] = {
            received_at = currentTime,
            frame_time = frame,
            memory_mb = type(payload.memory_mb) == "number" and payload.memory_mb >= 0 and payload.memory_mb or nil,
            device = device,
        }
    elseif action == "pong" and type(payload) == "string" then
        local state = networkState[player]
        local sentAt = state and state.pending[payload]
        if sentAt then
            state.pending[payload] = nil
            local rtt = math.max(0, (os.clock() - sentAt) * 1000)
            table.insert(state.rtts, rtt)
            if state.previousRtt then
                table.insert(state.jitter, math.abs(rtt - state.previousRtt))
            end
            state.previousRtt = rtt
        end
    end
end)

local runDeadline = nil
local function sendPings()
    while active do
        task.wait(2)
        if not active or (runDeadline and os.clock() >= runDeadline - 8) then break end
        pingSequence += 1
        local nonce = tostring(pingSequence)
        for player, state in pairs(networkState) do
            state.sent += 1
            state.pending[nonce] = os.clock()
            bridge:FireClient(player, "ping", nonce)
            task.delay(8, function()
                local stillPending = networkState[player]
                if stillPending and stillPending.pending[nonce] then
                    stillPending.pending[nonce] = nil
                    stillPending.timeouts += 1
                end
            end)
        end
    end
end

local engineVersion = _VERSION
local versionOk, engineVersionValue = pcall(version)
if versionOk and type(engineVersionValue) == "string" and engineVersionValue ~= "" then
    engineVersion = engineVersionValue
end

local run = {
    run_id = config.run_id,
    project_name = tostring(config.project_name or "unspecified"),
    project_revision = tostring(config.project_revision or "unknown"),
    build_fingerprint = tostring(config.build_fingerprint),
    scenario = tostring(config.scenario or "unspecified"),
    repetition = config.repetition,
    device_profile_id = tostring(config.device_profile_id or "unknown"),
    device_target = tostring(config.device_target or "unknown"),
    capture_mode = tostring(config.capture_mode or "studio-device-emulator"),
    network_profile_id = tostring(config.network_profile_id or "baseline"),
    network_latency_ms = tonumber(config.network_latency_ms) or 0,
    network_jitter_ms = tonumber(config.network_jitter_ms) or 0,
    network_packet_loss_percent = tonumber(config.network_packet_loss_percent) or 0,
    network_inbound_latency_ms = tonumber(config.network_inbound_latency_ms) or 0,
    network_inbound_jitter_ms = tonumber(config.network_inbound_jitter_ms) or 0,
    network_inbound_packet_loss_percent = tonumber(config.network_inbound_packet_loss_percent) or 0,
    network_outbound_latency_ms = tonumber(config.network_outbound_latency_ms) or 0,
    network_outbound_jitter_ms = tonumber(config.network_outbound_jitter_ms) or 0,
    network_outbound_packet_loss_percent = tonumber(config.network_outbound_packet_loss_percent) or 0,
    network_simulator_applied = config.network_simulator_applied == true,
    expected_clients = config.expected_clients,
    allow_non_studio = explicitlyAllowedTestPlace,
    duration_seconds = config.duration_seconds,
    sample_interval_seconds = config.sample_interval_seconds,
    engine_version = engineVersion,
    place_id = game.PlaceId,
    allowed_test_place_id = tonumber(config.allowed_test_place_id) or 0,
    started_at = "pending-client-readiness",
}

task.wait(config.warmup_seconds)
serverFrames = {}
local readyDeadline = os.clock() + 60
local function readyCount()
    local count = 0
    for player, ready in pairs(readyClients) do
        if ready and player.Parent == Players and clientSlots[player] then count += 1 end
    end
    return count
end
while active and readyCount() < config.expected_clients and os.clock() < readyDeadline do
    task.wait(0.25)
end
local benchmarkParticipants = {}
for player, ready in pairs(readyClients) do
    if ready and player.Parent == Players and clientSlots[player] then
        table.insert(benchmarkParticipants, { player = player, slot = clientSlots[player] })
    end
end
table.sort(benchmarkParticipants, function(a, b) return a.slot < b.slot end)
run.started_at = DateTime.now():ToIsoDate()
run.ready_clients_at_start = #benchmarkParticipants
emit({ record_type = "run_start", run = run })
for _, participant in ipairs(benchmarkParticipants) do
    bridge:FireClient(participant.player, "start")
end
local sampleCount = 0
local maxObservedClients = #Players:GetPlayers()
local runStart = os.clock()
runDeadline = runStart + config.duration_seconds
task.spawn(sendPings)

while active and os.clock() < runDeadline and sampleCount < 720 do
    task.wait(config.sample_interval_seconds)
    if not active then break end
    sampleCount += 1
    local now = os.clock()
    maxObservedClients = math.max(maxObservedClients, #Players:GetPlayers())
    local clientRows = {}
    local staleAfter = config.sample_interval_seconds * 2 + 2
    for _, participant in ipairs(benchmarkParticipants) do
        local player = participant.player
        local slot = participant.slot
        local latest = latestClientSamples[player]
        local state = networkState[player]
        local isConnected = player.Parent == Players
        local isFresh = isConnected and latest ~= nil and (now - latest.received_at) <= staleAfter
        local row = {
            client_slot = slot,
            fresh = isFresh,
            network = {
                rtt_p50_ms = state and percentile(state.rtts, 0.50) or nil,
                rtt_p95_ms = state and percentile(state.rtts, 0.95) or nil,
                jitter_p95_ms = state and percentile(state.jitter, 0.95) or nil,
                probe_sent_count = state and state.sent or 0,
                probe_timeout_count = state and state.timeouts or 0,
            },
        }
        if isFresh then
            row.frame_time = latest.frame_time
            row.memory_mb = latest.memory_mb
            row.device = latest.device
        end
        table.insert(clientRows, row)
        if state then
            state.rtts = {}
            state.jitter = {}
        end
    end
    table.sort(clientRows, function(a, b) return a.client_slot < b.client_slot end)
    local serverFrame = frameStats(serverFrames)
    serverFrames = {}
    emit({
        record_type = "sample",
        run_id = run.run_id,
        sequence = sampleCount,
        elapsed_seconds = now - runStart,
        server = {
            memory_mb = totalMemoryMb(),
            heartbeat_work_ms = (function()
                local ok, value = pcall(function() return Stats.HeartbeatTime end)
                return ok and type(value) == "number" and value >= 0 and value * 1000 or nil
            end)(),
            frame_time = serverFrame,
            player_count = #Players:GetPlayers(),
        },
        clients = clientRows,
    })
end

local observed = #Players:GetPlayers()
for player in pairs(clientSlots) do
    bridge:FireClient(player, "stop")
end
active = false
emit({
    record_type = "run_end",
    run_id = run.run_id,
    completed = os.clock() >= runDeadline,
    duration_seconds = os.clock() - runStart,
    sample_count = sampleCount,
    observed_clients = observed,
    max_observed_clients = maxObservedClients,
    expected_clients = config.expected_clients,
    reason = sampleCount >= 720 and "sample safety limit reached" or nil,
})
