-- Server-side helpers shared by V55 TestService suites.
local Context = {}

function Context.new(controlEvent, players, studioTestService)
    local context = { Players = players, ClientCount = #players }
    local nextRequestId = 0

    function context:RefreshPlayers()
        self.Players = game:GetService("Players"):GetPlayers()
        self.ClientCount = #self.Players
        return self.Players
    end

    function context:RequestClient(player, command, timeoutSeconds)
        assert(typeof(player) == "Instance" and player:IsA("Player"), "RequestClient requires a Player")
        assert(typeof(command) == "table", "RequestClient requires a command table")
        local timeout = math.clamp(tonumber(timeoutSeconds) or 10, 1, 60)
        nextRequestId += 1
        local requestId = nextRequestId
        local responseSignal = Instance.new("BindableEvent")
        local finished = false
        local responseConnection = controlEvent.OnServerEvent:Connect(function(sender, message)
            if not finished and sender == player and typeof(message) == "table"
                and message.kind == "response" and message.id == requestId then
                finished = true
                responseSignal:Fire(message.result)
            end
        end)
        task.delay(timeout, function()
            if not finished then
                finished = true
                responseSignal:Fire({ ok = false, reason = "Timed out waiting for the client agent." })
            end
        end)
        controlEvent:FireClient(player, { kind = "command", id = requestId, command = command })
        local result = responseSignal.Event:Wait()
        responseConnection:Disconnect()
        responseSignal:Destroy()
        if typeof(result) ~= "table" then
            return { ok = false, reason = "Client returned an invalid response." }
        end
        return result
    end

    function context:AddPlayers(count)
        local amount = math.floor(tonumber(count) or 0)
        assert(amount >= 1 and amount <= 7, "AddPlayers count must be between 1 and 7")
        studioTestService:AddPlayers(amount)
    end

    return context
end

return Context
