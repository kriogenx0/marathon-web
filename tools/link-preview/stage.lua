-- Three Pfhor fighters under the moon in Marathon 2's fourth level, seen from a
-- low camera without the player's weapon. make.mjs runs this.
Triggers = {}
local X, Y, FLOOR, YAW, PITCH = -11.285, 6.0, 249, 42, 9
-- Kind, how far ahead of the camera, how far to its right, turned by.
local CAST = {
  { "major fighter", 1.02, 0.30, -5 },
  { "minor fighter", 1.9, 0.0, 5 },
  { "minor projectile fighter", 1.7, 1.1, -5 },
}
local ticks, actors = 0, {}

local function spot(ahead, right)
  local a = math.rad(YAW)
  local x, y = X + ahead * math.cos(a) - right * math.sin(a), Y + ahead * math.sin(a) + right * math.cos(a)
  for q in Polygons() do if q:contains(x, y) then return x, y, q end end
end

function Triggers.idle()
  ticks = ticks + 1
  local p = Players[0]
  p.life, p.oxygen = 450, 10800
  local x, y, q = spot(-0.6, 0)                     -- behind the camera
  p:position(x, y, q.floor.height, q)
  p.yaw, p.pitch = YAW, PITCH
  if ticks == 40 then
    for m in Monsters() do if not m.player then m:delete() end end
    for i, c in ipairs(CAST) do
      local cx, cy, on = spot(c[2], c[3])
      local m = Monsters.new(cx, cy, 0, on, c[1])
      m.active = false
      actors[i] = { m = m, x = cx, y = cy, on = on, yaw = (YAW + 180 + c[4]) % 360 }
    end
    local camera = Cameras.new()
    for _ = 1, 2 do
      camera.path_points:new(X, Y, 0.33, Polygons[FLOOR], 30000)
      camera.path_angles:new(YAW, PITCH, 30000)
    end
    camera:activate(p)
    print("LINK PREVIEW STAGED")
  end
  for _, a in ipairs(actors) do
    if a.m.valid then
      a.m.life = 500
      a.m:position(a.x, a.y, a.on.floor.height, a.on)
      a.m.yaw = a.yaw
    end
  end
end
