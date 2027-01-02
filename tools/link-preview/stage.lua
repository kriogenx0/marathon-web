-- The player fires both magnums at three Pfhor fighters under the moon in
-- Marathon 2's fourth level. make.mjs runs this.
Triggers = {}
local X, Y, YAW, PITCH = -11.285, 6.0, 27, -2
-- Kind, how far ahead of the player, how far to the right, turned by. Nobody
-- stands in the line of fire, or their blood covers the floor.
local CAST = {
  { "major fighter", 1.25, 0.56, -15 },
  { "minor fighter", 1.75, -0.95, 15 },
  { "minor projectile fighter", 3.0, -0.75, 5 },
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
  local x, y, q = spot(0, 0)
  p:position(x, y, q.floor.height, q)
  p.yaw, p.pitch = YAW, PITCH
  if ticks == 30 then
    p.items["pistol"] = 2
    p.items["pistol ammo"] = 40
  end
  if ticks == 40 then
    for m in Monsters() do if not m.player then m:delete() end end
    for i, c in ipairs(CAST) do
      local cx, cy, on = spot(c[2], c[3])
      local m = Monsters.new(cx, cy, 0, on, c[1])
      m.active = false
      actors[i] = { m = m, x = cx, y = cy, on = on, yaw = (YAW + 180 + c[4]) % 360 }
    end
    p.weapons["pistol"]:select()
    print("LINK PREVIEW STAGED")
  end
  if ticks > 75 then                                -- one gun, then the other
    local t = (ticks - 75) % 24
    p.action_flags.left_trigger = t < 2
    p.action_flags.right_trigger = t >= 12 and t < 14
  end
  for _, a in ipairs(actors) do
    if a.m.valid then
      a.m.life = 500
      a.m:position(a.x, a.y, a.on.floor.height, a.on)
      a.m.yaw = a.yaw
    end
  end
end
