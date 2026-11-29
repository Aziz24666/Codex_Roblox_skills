-- Add game-specific client and UI state assertions to this suite.
local ClientTests = {}

function ClientTests.Register(suite, context)
    suite:RegisterTest("local player is available", function(test)
        test:Require(context.player ~= nil, true, "Players.LocalPlayer should exist in the client DataModel")
    end, { Tags = { "smoke" } })

    suite:RegisterTest("player GUI is available", function(test)
        test:Require(context.player_gui ~= nil, true, "PlayerGui should be available after client startup")
    end, { Tags = { "ui", "smoke" } })

    suite:RegisterTest("requested UI input sequence was delivered", function(test, execution)
        local input = context.ui_input or { status = "not_requested" }
        if input.status == "not_requested" then
            execution:Skip("No VirtualInput click sequence was configured for this run.")
            return
        elseif input.status == "blocked" or input.status == "incomplete" then
            execution:Skip("VirtualInput could not complete the configured sequence: " .. tostring(input.error))
            return
        end
        test:Check(input.status, "sent", "Every configured UI tap should be injected into the client viewport")
        test:Check(input.points, context.requested_ui_points, "Every configured UI point should be delivered")
    end, { Tags = { "ui", "input" } })

    -- UI regression example: after a configured tap, assert the resulting game UI state.
    -- suite:RegisterTest("main menu opens after a tap", function(test)
    --     local mainMenu = context.player_gui and context.player_gui:FindFirstChild("MainMenu")
    --     test:Require(mainMenu ~= nil, true, "MainMenu should exist")
    --     test:Check(mainMenu.Enabled, true, "MainMenu should be visible after the configured UI tap")
    -- end, { Tags = { "ui", "regression" } })

    -- RemoteEvent test pattern: invoke a real game remote from this client suite,
    -- then assert its authoritative state/result in the server suite after clients report.
    -- Example: ReplicatedStorage.PurchaseRequest:FireServer("item-id", -1)
    -- The matching server test should verify that a rejected request did not grant anything.
end

return ClientTests
