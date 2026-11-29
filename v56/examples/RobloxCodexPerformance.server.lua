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

