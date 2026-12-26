-- Local review in a disposable Studio play session. Coordinates are in unscaled workshop studs.
local Lighting=game:GetService("Lighting")
return function(record)
    local camera=assert(workspace.CurrentCamera)
    local view=record.views[1]
    local oldType,oldCF,oldFov=camera.CameraType,camera.CFrame,camera.FieldOfView
    local folder=Instance.new("Folder")
    folder.Name="SurfaceCalibration"
    local size=camera.ViewportSize
    assert(size.Y>0 and math.abs(size.X/size.Y-16/9)<.01,"Match the 16:9 reference")
    for _,p in ipairs(record.inspection.cards) do
        for i,value in ipairs({.18,.8}) do
            local part=Instance.new("Part")
            local grey=1.055*value^(1/2.4)-.055
            part.Name=if i==1 then "Grey" else "White"
            part.Size=Vector3.new(.72,.72,.05)
            part.Position=Vector3.new(p[1]+(i-1)*.78,p[2],p[3])
            part.Material=Enum.Material.SmoothPlastic
            part.Color=Color3.new(grey,grey,grey)
            part.Anchored=true
            part.CanCollide,part.CanTouch,part.CanQuery=false,false,false
            part.Parent=folder
        end
    end
    folder.Parent=workspace
    camera.CameraType=Enum.CameraType.Scriptable
    camera.CFrame=CFrame.lookAt(Vector3.new(table.unpack(view.eye)),Vector3.new(table.unpack(view.target)))
    camera.FieldOfView=math.deg(2*math.atan(math.tan(math.rad(view.fov)*.5)*size.Y/size.X))
    local log={view=view.name,verticalFOV=camera.FieldOfView,size=size,clock=Lighting.ClockTime,
        exposure=Lighting.ExposureCompensation,sun=Lighting:GetSunDirection(),brightness=Lighting.Brightness,
        ambient=Lighting.Ambient,ambientOutside=Lighting.OutdoorAmbient}
    local function stop()
        folder:Destroy()
        camera.FieldOfView,camera.CFrame,camera.CameraType=oldFov,oldCF,oldType
    end
    return log,stop
end

