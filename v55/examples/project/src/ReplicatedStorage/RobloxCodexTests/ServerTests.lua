-- Add game-specific server checks to this suite.
-- This suite runs after all client suites have reported. It can therefore assert
-- server-authoritative state after client RemoteEvent interactions have completed.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local ServerTests = {}

function ServerTests.Register(suite, context)
    suite:RegisterTest("server services are available", function(test)
        test:Check(Players ~= nil, true, "Players service should be available on the server")
        test:Check(ReplicatedStorage ~= nil, true, "ReplicatedStorage should be available")
        test:Check(Workspace ~= nil, true, "Workspace should be available")
    end, { Tags = { "smoke" } })

    suite:RegisterTest("expected active multiplayer cohort remains connected", function(test)
        local expected = context.expected_active_clients or context.expected_clients
        test:Check(#Players:GetPlayers() >= expected, true,
            "The expected active Studio test clients should remain connected")
    end, { Tags = { "multiplayer", "join", "leave" } })

    suite:RegisterTest("test bridge is a RemoteEvent", function(test)
        local bridge = ReplicatedStorage:FindFirstChild("RobloxCodexTestBridge")
        test:Require(bridge ~= nil, true, "The V55 test bridge should exist")
        test:Check(bridge:IsA("RemoteEvent"), true, "The V55 test bridge should be a RemoteEvent")
    end, { Tags = { "multiplayer" } })

    -- RemoteEvent test pattern:
    -- 1. In ClientTests, call the game's real RemoteEvent with a test request.
    -- 2. Keep the game-specific state server-authoritative.
    -- 3. Here, inspect the server-owned state after the client suite completes
    --    and assert that valid requests had the expected effect and invalid
    --    requests did not mutate rewards, inventory, or progression.
    -- Replace the assertions with paths and invariants from your own game.
end

return ServerTests
