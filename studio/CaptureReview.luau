-- Call on a client during a representative route. Supply the actual server WorldTest result.
local Run=game:GetService("RunService")
return function(data,device,routeTest,seconds)
    assert(Run:IsClient() and type(device)=="string" and #device>0)
    local start=os.clock()
    local frames={}
    local worst,where=0,nil
    while os.clock()-start<math.clamp(seconds or 20,3,180) do
        local dt=Run.RenderStepped:Wait()*1000
        table.insert(frames,dt)
        if dt>worst and workspace.CurrentCamera then
            worst=dt
            local p=workspace.CurrentCamera.CFrame.Position
            where={p.X,p.Y,p.Z}
        end
    end
    table.sort(frames)
    local result={buildId=data.buildId,device=device,frames=#frames,p95ms=frames[math.ceil(#frames*.95)],medianMs=frames[math.ceil(#frames*.5)],worstMs=worst,worstCamera=where,streaming=workspace.StreamingEnabled,traversalPassed=routeTest~=nil and routeTest.passed==true and routeTest.buildId==data.buildId}
    return game:GetService("HttpService"):JSONEncode(result)
end

