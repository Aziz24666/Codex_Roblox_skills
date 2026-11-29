-- Example suite. Replace these checks with behavior assertions from the actual game.
return function(TestService, context)
    local smoke = TestService:RegisterSuite("Smoke", {
        Tags = { "smoke" },
        TimeoutSec = 30,
    })

    smoke:RegisterTest("server is in a Studio test session", function(test)
        test:Check(TestService.Enabled, true, "TestService must be enabled during playtesting")
    end)

    smoke:RegisterTest("at least one client joined", function(test)
        test:Require(#context.Players >= 1, true, "The server should observe at least one test player")
    end)

    smoke:RegisterTest("first client agent responds", function(test)
        local player = context.Players[1]
        test:Require(player ~= nil, true, "A test player must exist")
        local response = context:RequestClient(player, { type = "probe" }, 10)
        test:Check(response.ok, true, "The client agent should answer the probe")
        test:Check(response.hasPlayerGui, true, "The client should have a PlayerGui")
    end)
end
