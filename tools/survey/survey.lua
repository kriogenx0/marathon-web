-- Walks a level's most telling views, one after another, for shoot.mjs:
-- rooms, skies, liquids and control panels. The choice depends only on the
-- map, so two runs on the same level give the same views to compare.
Triggers = {}
-- shoot.mjs may set these: one kind of view only, how many pictures of each
-- (4 ticks apart), a splash in front of each liquid, and how far to look up
-- (or down, if negative) in every view.
local ONLY, BURST, SPLASH, PITCH = SURVEY_ONLY, SURVEY_BURST or 1, SURVEY_SPLASH, SURVEY_PITCH
-- ONLY=terminal looks at computer terminals and save points from in front and
-- from the side. LOGONS: opens that many of the level's terminals instead.
local LOGONS = SURVEY_LOGONS
local HOLD, START = 50 + 4 * BURST, 60
local views, n = {}, 0

local function crossing(q, x, y, a, reach)
  -- How far a line of sight runs from x, y before a solid wall.
  local c, d = q, 0
  local tx, ty = x + reach * math.cos(a), y + reach * math.sin(a)
  for _ = 1, 24 do
    local l = c:find_line_crossed_leaving(x, y, tx, ty)
    if not l then return reach end
    local e0, e1 = l.endpoints[0], l.endpoints[1]
    local ex, ey = e1.x - e0.x, e1.y - e0.y
    local den = math.cos(a) * ey - math.sin(a) * ex
    if math.abs(den) > 1e-6 then d = ((e0.x - x) * ey - (e0.y - y) * ex) / den end
    if l.solid then return d end
    local nx = (l.clockwise_polygon and l.clockwise_polygon.index == c.index)
      and l.counterclockwise_polygon or l.clockwise_polygon
    if not nx or nx.index == c.index then return d end
    if nx.ceiling.height - nx.floor.height < 0.3 or nx.floor.height > q.floor.height + 0.6 then return d end
    c = nx
  end
  return d
end

local function best_yaw(q, want)
  local top, yaw = -1, 0
  for deg = 0, 345, 15 do
    local a = math.rad(deg)
    local s = 0
    for _, off in ipairs({ -25, 0, 25 }) do
      s = s + math.min(crossing(q, q.x, q.y, a + math.rad(off), 12), want)
    end
    if s > top then top, yaw = s, deg end
  end
  return yaw, top
end

local function standable(q) return q.ceiling.height - q.floor.height >= 0.9 and q.area > 0.6 end
local function light(q)
  local ok, v = pcall(function() return q.floor.light.intensity + q.ceiling.light.intensity end)
  return ok and v * 4 or 0
end
local function landscape(s)
  local ok, mode = pcall(function() return tostring(s.transfer_mode) end)
  return ok and string.find(mode, "landscape") ~= nil
end

local function far(list, q)
  for _, v in ipairs(list) do
    if (v.x - q.x) ^ 2 + (v.y - q.y) ^ 2 < 25 then return false end
  end
  return true
end

local function pick(kind, count, score, pitch)
  local all = {}
  for q in Polygons() do
    if standable(q) then
      local s, yaw = score(q)
      if s then all[#all + 1] = { s = s, x = q.x, y = q.y, p = q, yaw = yaw, i = q.index } end
    end
  end
  table.sort(all, function(a, b) if a.s ~= b.s then return a.s > b.s end return a.i < b.i end)
  local got = {}
  for _, v in ipairs(all) do
    if #got >= count then break end
    if far(got, v) then
      v.kind, v.pitch = kind .. (#got + 1), pitch
      got[#got + 1] = v
      views[#views + 1] = v
    end
  end
end

-- A spot `away` from the middle of line `l`, on polygon `q`'s side of it. It is
-- often outside a panel's own recess, so it says which polygon that is.
-- `aside` moves the spot along the wall, still looking at the line's middle.
local function in_front(q, l, away, aside)
  local e0, e1 = l.endpoints[0], l.endpoints[1]
  local mx, my = (e0.x + e1.x) / 2, (e0.y + e1.y) / 2
  local nx, ny = e0.y - e1.y, e1.x - e0.x
  local len = math.sqrt(nx * nx + ny * ny)
  if (q.x - mx) * nx + (q.y - my) * ny < 0 then len = -len end
  nx, ny = nx / len, ny / len
  local x0, y0, x, y = mx + nx * 0.03, my + ny * 0.03, mx + nx * away, my + ny * away
  x, y = x - ny * (aside or 0), y + nx * (aside or 0)
  local at, clear = q, true
  for _ = 1, 6 do
    local cross = at:find_line_crossed_leaving(x0, y0, x, y)
    if not cross then break end
    local other = cross.clockwise_polygon
    if other and other.index == at.index then other = cross.counterclockwise_polygon end
    if cross.solid or not other then clear = false break end
    at = other
  end
  return x, y, at, clear, math.deg(math.atan2(my - y, mx - x)) % 360
end

-- The same wall art is on computer terminals and pattern buffers.
local function plan_terminals()
  local seen = {}
  for s in Sides() do
    local c = s.control_panel
    local class = c and c.type and tostring(c.type.class)
    if (class == "terminal" or class == "pattern buffer") and #views < 6 then
      local x, y, at, clear, yaw = in_front(s.polygon, s.line, 0.85)
      if clear and at.ceiling.height - at.floor.height >= 0.8 and far(seen, { x = x, y = y }) then
        seen[#seen + 1] = { x = x, y = y }
        views[#views + 1] = { kind = "terminal" .. #seen, x = x, y = y, p = at, yaw = yaw, pitch = 0 }
        local x2, y2, at2, clear2, yaw2 = in_front(s.polygon, s.line, 0.7, 0.7)
        if clear2 and at2.ceiling.height - at2.floor.height >= 0.8 then
          views[#views + 1] = { kind = "terminal" .. #seen .. "-side", x = x2, y = y2, p = at2, yaw = yaw2, pitch = 0 }
        end
      end
    end
  end
  print("SURVEY VIEWS of " .. #seen .. " terminals")
end

local function plan_logons()
  local p = Players[0]
  for i = 0, LOGONS - 1 do
    views[#views + 1] = { kind = "logon" .. i, logon = i, x = p.x, y = p.y, p = p.polygon, yaw = p.yaw, pitch = 0 }
  end
end

-- One of each switch, chip slot and breakable panel in the level, on and off.
-- The pictures that go together are (on, off) in each collection.
local function switches()
  local pairs_ = { [8] = { { 1, 2 }, { 5, 6 } }, [24] = { { 5, 0 } } }
  local seen, count = {}, 0
  for s in Sides() do
    local t = s.primary
    if s.control_panel and not t.empty and count < 9 then
      local c, b = t.collection.index or t.collection, t.texture_index
      for _, pair in ipairs(pairs_[c] or { { 0, 1 } }) do
        local id = c .. "_" .. pair[1] .. "_" .. math.floor(t.texture_x * 64 + 0.5) % 128 .. "_" .. math.floor(t.texture_y * 64 + 0.5) % 128
        if (b == pair[1] or b == pair[2]) and not seen[id] then
          local x, y, at, clear, yaw = in_front(s.polygon, s.line, 0.75)
          if clear and at.ceiling.height - at.floor.height >= 0.7 then
            seen[id], count = true, count + 1
            for i, state in ipairs({ "on", "off" }) do
              views[#views + 1] = { kind = "switch" .. id .. "-" .. state, x = x, y = y, p = at, yaw = yaw, pitch = 0,
                side = s, bitmap = pair[i] }
            end
          end
        end
      end
    end
  end
end

local function plan()
  if LOGONS then return plan_logons() end
  if ONLY == "terminal" then return plan_terminals() end
  pick("room", 3, function(q)
    if q.media or landscape(q.ceiling) then return nil end
    local yaw, s = best_yaw(q, 5)
    return s + math.min(q.ceiling.height - q.floor.height, 2) + light(q), yaw
  end, 0)
  pick("sky", 2, function(q)
    if not landscape(q.ceiling) then return nil end
    local yaw, s = best_yaw(q, 9)
    return s, yaw
  end, 14)
  pick("liquid", 2, function(q)
    if not q.media or q.media.height <= q.floor.height + 0.1 then return nil end
    local yaw, s = best_yaw(q, 6)
    return s + math.min(q.area, 8) / 4 + light(q), yaw
  end, -18)
  local kinds, count = {}, 0
  for s in Sides() do
    local c = s.control_panel
    if c then count = count + 1 end
    if c and #kinds < 5 then
      local id = tostring(c.type and c.type.index)
      local seen = false
      for _, k in ipairs(kinds) do seen = seen or k == id end
      local q, l = s.polygon, s.line
      if not seen then
        local x, y, at, clear, yaw = in_front(q, l, 0.9)
        if clear and at.ceiling.height - at.floor.height >= 0.8 then
          kinds[#kinds + 1] = id
          views[#views + 1] = { kind = "panel" .. #kinds, x = x, y = y, p = at,
            yaw = yaw, pitch = 0 }
        end
      end
    end
  end
  local grilles = {}
  for s in Sides() do
    if #grilles >= 2 then break end
    if not s.transparent.empty and s.line.length > 0.7 then
      local x, y, at, clear, yaw = in_front(s.polygon, s.line, 1.2)
      if clear and at.ceiling.height - at.floor.height >= 0.8 and far(grilles, { x = x, y = y }) then
        grilles[#grilles + 1] = { kind = "grille" .. (#grilles + 1), x = x, y = y, p = at, yaw = yaw, pitch = 0 }
        views[#views + 1] = grilles[#grilles]
      end
    end
  end
  if SURVEY_SWITCHES then switches() end
  if ONLY then
    local kept = {}
    for _, v in ipairs(views) do if string.find(v.kind, ONLY, 1, true) then kept[#kept + 1] = v end end
    views = kept
  end
  print("SURVEY VIEWS include " .. #kinds .. " kinds of " .. count .. " panels")
end

function Triggers.idle()
  n = n + 1
  local p = Players[0]
  p.life, p.oxygen = 450, 10800
  if n == 40 then
    local ok, err = pcall(plan)
    if not ok then print("SURVEY ERROR " .. tostring(err)) end
    print("SURVEY VIEWS " .. #views)
  elseif n >= START and #views > 0 then
    local i = math.floor((n - START) / HOLD) + 1
    local v = views[i]
    if not v then
      if i == #views + 1 and (n - START) % HOLD == 0 then print("SURVEY DONE") end
      return
    end
    local z = v.p.floor.height
    if v.p.media and v.p.media.height > z then z = v.p.media.height end
    p:position(v.x, v.y, z, v.p)
    p.yaw, p.pitch = v.yaw, PITCH or v.pitch
    if v.side then v.side.primary.texture_index = v.bitmap end
    local t = (n - START) % HOLD
    -- Shot at once: reading a terminal stops the level, and the page soon turns.
    if v.logon then
      if t == 2 then p:activate_terminal(v.logon) print("SURVEY SHOT " .. v.kind) end
      return
    end
    if SPLASH and v.p.media and t == 20 then
      local a = math.rad(v.yaw)
      for _, at in ipairs({ { 1.6, 0.35 }, { 2.4, -0.7 } }) do
        local x, y = v.x + at[1] * math.cos(a) - at[2] * math.sin(a), v.y + at[1] * math.sin(a) + at[2] * math.cos(a)
        local q = v.p:contains(x, y) and v.p or v.p:find_polygon(v.x, v.y, x, y)
        if q and q.media then
          local ok, err = pcall(function() Effects.new(x, y, q.media.height, q, "medium " .. tostring(q.media.type) .. " splash") end)
          if not ok then print("SURVEY ERROR " .. tostring(err)) end
        end
      end
    end
    if t == 30 and BURST == 1 then print("SURVEY SHOT " .. v.kind)
    elseif BURST > 1 and t >= 24 and (t - 24) % 4 == 0 and (t - 24) / 4 < BURST then
      print("SURVEY SHOT " .. v.kind .. string.format("-%02d", (t - 24) / 4))
    end
  end
end
