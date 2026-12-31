-- Overlay HUD for the browser build.
--
-- The game view fills the whole screen and a compact HUD is drawn over its
-- bottom edge: a motion sensor in the left corner with the health and oxygen
-- bars beside it, and the current weapon's picture (the classic HUD's own art)
-- and ammo on the right. Changes to the inventory pop up a short list in the
-- top-right corner, and the motion sensor's corners light up as the compass.
-- The gauge and the sensor are pictures of real instruments (art/, drawn by
-- tools/hud/hud.py); without them everything falls back to plain rectangles.

Triggers = {}

local SHIELD_STEP = 150      -- one health bar's worth of suit energy
local OXYGEN_MAX = 10800
local SENSOR_RANGE = 8       -- world units the motion sensor reaches

local COLORS = {
  shield = { {0.85, 0.15, 0.10}, {0.95, 0.80, 0.15}, {0.70, 0.30, 0.95} },
  oxygen = {0.25, 0.65, 1.0},
  empty = {0.10, 0.10, 0.12},
  outline = {0, 0, 0},
  text = {0.85, 0.95, 0.85},
  dim = {0.45, 0.55, 0.45},
  sensor = {0.20, 0.55, 0.25},
  sensor_bg = {0.02, 0.07, 0.03, 1},
  round = {0.47, 1.0, 0.59},          -- matches the vector gun's line colour
  round_empty = {0.47, 1.0, 0.59, 0.18},
  compass = {0.55, 1.0, 0.55},
  blip = {
    ["friend"] = {0.35, 1.0, 0.35},
    ["alien"] = {1.0, 0.30, 0.25},
    ["hostile player"] = {1.0, 0.85, 0.20},
  },
}

local layout = {}

-- The classic HUD's weapon pictures and bullet icons, from the Interface
-- collection, scaled to the current screen and cached.
local weapon_pictures = {}

-- Scaled to `w` x `h` if given, else by the screen scale.
-- Browser build only: Screen.web_weapon hands the picture to the page.
local function web_weapon(index, x, y, w, h)
  if not Screen.web_weapon then return false end
  return Screen.web_weapon(index, x or 0, y or 0, w or 0, h or 0)
end

local function weapon_picture(index, w, h, traced)
  -- Unused slots are -1 (NONE), which Shapes.new rejects with an error.
  if index == nil or index < 0 then return nil end
  local key = index .. (traced and "v" or "") .. "@" .. layout.u .. ":" .. tostring(w) .. "x" .. tostring(h)
  if weapon_pictures[key] == nil then
    -- Prefer the retraced (vector-style) version shipped with this plugin;
    -- fall back to the game's own bitmap when there isn't one.
    local ok, shape = false, nil
    if traced then ok, shape = pcall(Images.new, {path = "weapons/" .. index .. ".png"}) end
    local k = 0.8 * layout.u
    if ok and shape then k = k / 4 end   -- traced pictures are drawn at 4x
    if not ok or not shape then
      ok, shape = pcall(Shapes.new, {collection = Collections["interface"],
                                     texture_index = index, type = TextureTypes["interface"]})
    end
    if not ok then shape = nil end
    if shape then
      shape:rescale(w or math.floor(shape.unscaled_width * k), h or math.floor(shape.unscaled_height * k))
    end
    weapon_pictures[key] = shape or false
  end
  return weapon_pictures[key] or nil
end

-- The instruments' pictures, scaled once for the current screen.
local art = {}

local function picture(name, w, h)
  local key = name .. "@" .. w .. "x" .. h
  if art[key] == nil then
    local ok, image = pcall(Images.new, {path = "art/" .. name .. ".png"})
    if ok and image then image:rescale(w, h) end
    art[key] = ok and image or false
  end
  return art[key] or nil
end

local function layout_screen()
  art = {}
  local w, h = Screen.width, Screen.height
  local u = math.max(1, h / 480)   -- one unit at 640x480
  local margin = math.floor(10 * u)
  local bar_h = math.floor(9 * u)
  local sensor = math.floor(70 * u)

  layout = {
    u = u,
    margin = margin,
    bar_w = math.floor(math.min(180 * u, w * 0.3)),
    bar_h = bar_h,
    oxy_h = math.max(2, math.floor(bar_h / 2)),
    gauge_h = bar_h + math.max(3, math.floor(3 * u)) + math.max(2, math.floor(bar_h / 2)),
    sensor = sensor,
    dial = math.floor(sensor * 80 / 70),   -- its rim stands a little outside the sensor's square
    font = Fonts.new{file = "mono", size = math.max(10, math.floor(13 * u)), style = 1},
    small = Fonts.new{file = "mono", size = math.max(8, math.floor(10 * u))},
  }

  -- The 3D view, map and terminals all get the whole screen.
  Screen.world_rect.x, Screen.world_rect.y = 0, 0
  Screen.world_rect.width, Screen.world_rect.height = w, h
  Screen.map_rect.x, Screen.map_rect.y = 0, 0
  Screen.map_rect.width, Screen.map_rect.height = w, h

  -- Terminals keep their 640x320 shape, scaled to fit, with room beside them
  -- for the page's buttons on touch screens.
  local touch = Screen.web_touch == true
  layout.touch = touch
  local tw = math.min(w - (touch and math.floor(h * 0.32) or 0), h * 2)
  local th = math.floor(tw / 2)
  Screen.term_rect.width, Screen.term_rect.height = tw, th
  Screen.term_rect.x = math.floor((w - tw) / 2)
  Screen.term_rect.y = math.floor((h - th) / 2)

  -- Keep chat and on-screen messages clear of the HUD strip.
  Screen.text_margins.left = margin
  Screen.text_margins.right = margin
  Screen.text_margins.top = margin
  Screen.text_margins.bottom = layout.dial + 2 * margin
end

function Triggers.init()
  layout_screen()
end

function Triggers.resize()
  layout_screen()
end

-- `fraction` of a lit tube, from its left end. False without its picture.
local function tube(name, x, y, w, h, fraction, color)
  local image = picture(name, w, h)
  if not image then return false end
  local fill = math.floor(w * math.max(0, math.min(1, fraction)))
  if fill > 0 then
    image.tint_color = color
    image.crop_rect.width = fill
    image:draw(x, y)
  end
  return true
end

local function bar(x, y, w, h, fraction, color)
  Screen.fill_rect(x - 1, y - 1, w + 2, h + 2, COLORS.outline)
  Screen.fill_rect(x, y, w, h, COLORS.empty)
  local fill = math.floor(w * math.max(0, math.min(1, fraction)))
  if fill > 0 then
    Screen.fill_rect(x, y, fill, h, color)
  end
end

local function draw_health(x, y)
  local L = layout
  local life = math.max(0, Player.life)
  -- Each 150 points of energy is one layer: red, then yellow, then purple.
  local layer = math.min(3, math.floor(life / SHIELD_STEP))
  local rest = life - layer * SHIELD_STEP
  if layer >= 3 then rest = SHIELD_STEP end

  -- The housing holds both tubes; its windows sit exactly behind them.
  local ku, kv = L.bar_w / 180, L.gauge_h / 16
  local housing = picture("gauge", math.floor(188 * ku + 0.5), math.floor(24 * kv + 0.5))
  if housing then
    housing:draw(x - 4 * ku, y - 4 * kv)
    if layer > 0 then
      tube("fill_health", x, y, L.bar_w, L.bar_h, 1, COLORS.shield[layer])
    end
    if layer < 3 then
      tube("fill_health", x, y, L.bar_w, L.bar_h, rest / SHIELD_STEP, COLORS.shield[layer + 1])
    end
    tube("fill_oxygen", x, y + L.gauge_h - L.oxy_h, L.bar_w, L.oxy_h, Player.oxygen / OXYGEN_MAX, COLORS.oxygen)
    local shine = picture("tube", L.bar_w, L.gauge_h)
    if shine then shine:draw(x, y) end
    return true
  end

  Screen.fill_rect(x - 1, y - 1, L.bar_w + 2, L.bar_h + 2, COLORS.outline)
  if layer > 0 then
    Screen.fill_rect(x, y, L.bar_w, L.bar_h, COLORS.shield[layer])
  else
    Screen.fill_rect(x, y, L.bar_w, L.bar_h, COLORS.empty)
  end
  if layer < 3 and rest > 0 then
    Screen.fill_rect(x, y, math.floor(L.bar_w * rest / SHIELD_STEP), L.bar_h,
                     COLORS.shield[layer + 1])
  end
end

-- The compass lights up corners of the motion sensor, as on the classic one.
local function draw_compass(x, y, s, lamps)
  local c = Player.compass
  if lamps then
    for _, corner in ipairs({"nw", "ne", "sw", "se"}) do
      local lamp = c[corner] and picture("lamp_" .. corner, s, s)
      if lamp then lamp:draw(x, y) end
    end
    return
  end
  local k = math.max(4, math.floor(s / 5))
  local t = math.max(2, math.floor(2 * layout.u))
  local corners = {
    {c.nw, x, y, 1, 1}, {c.ne, x + s, y, -1, 1},
    {c.sw, x, y + s, 1, -1}, {c.se, x + s, y + s, -1, -1},
  }
  for _, q in ipairs(corners) do
    if q[1] then
      local cx, cy, dx, dy = q[2], q[3], q[4], q[5]
      local hx = dx > 0 and cx or cx - k
      local vy = dy > 0 and cy or cy - k
      Screen.fill_rect(hx, dy > 0 and cy or cy - t, k, t, COLORS.compass)
      Screen.fill_rect(dx > 0 and cx or cx - t, vy, t, k, COLORS.compass)
    end
  end
end

-- Each kind of contact has its own shape as well as its colour: a cross for
-- friends, a diamond for aliens, a hollow square for hostile players.
local BLIP_ART = {["friend"] = "blip_friend", ["alien"] = "blip_alien", ["hostile player"] = "blip_hostile"}

local function draw_blip(kind, x, y, size, color)
  local glow = BLIP_ART[kind] and picture(BLIP_ART[kind], 2 * size, 2 * size)   -- half of it is halo
  if glow then
    glow.tint_color = color
    glow:draw(x - size, y - size)
    return
  end
  local t = math.max(1, math.floor(size / 3))
  local r = size / 2
  if kind == "friend" then
    Screen.fill_rect(x - r, y - t / 2, size, t, color)
    Screen.fill_rect(x - t / 2, y - r, t, size, color)
  elseif kind == "hostile player" then
    Screen.frame_rect(x - r, y - r, size, size, color, t)
  else
    local rows = math.max(3, math.floor(size))
    for i = 0, rows - 1 do
      local from_middle = math.abs((i + 0.5) / rows * 2 - 1)
      local rw = math.max(1, size * (1 - from_middle))
      Screen.fill_rect(x - rw / 2, y - r + i * size / rows, rw, math.ceil(size / rows), color)
    end
  end
end

local function draw_sensor(cx, cy)
  local L = layout
  local s = L.sensor
  local x, y = cx - s / 2, cy - s / 2
  local ms = Player.motion_sensor
  if not ms.active then return end

  local ds = L.dial
  local dx, dy = math.floor(cx - ds / 2), math.floor(cy - ds / 2)
  local dial = picture("dial", ds, ds)
  if dial then
    dial:draw(dx, dy)
    draw_compass(dx, dy, ds, true)
  else
    -- Solid backing so the radar reads clearly over any scene.
    Screen.fill_rect(x, y, s, s, COLORS.sensor_bg)
    Screen.frame_rect(x, y, s, s, COLORS.outline, 3)
    Screen.frame_rect(x + 1, y + 1, s - 2, s - 2, COLORS.sensor, 1)
    draw_compass(x + 1, y + 1, s - 2)
  end
  -- Centre mark: where the player stands, facing up.
  local d = math.max(2, math.floor(2 * L.u))
  Screen.fill_rect(cx - d / 2, cy - d / 2, d, d, COLORS.text)

  local half = s / 2 - 3
  local bs = math.max(5, math.floor(6 * L.u))
  for i = 0, #ms.blips - 1 do
    local b = ms.blips[i]
    -- 0 degrees is to the player's right, 90 is behind them.
    local a = math.rad(b.direction)
    local r = math.min(1, b.distance / SENSOR_RANGE) * half
    local bx = cx + math.cos(a) * r
    local by = cy + math.sin(a) * r
    local color = COLORS.blip[b.type.mnemonic] or COLORS.text
    if b.intensity > 0 then
      local k = 1 - b.intensity / 6
      color = {color[1] * k, color[2] * k, color[3] * k}
    end
    draw_blip(b.type.mnemonic, bx, by, bs, color)
  end
  local glass = dial and picture("glass", ds, ds)
  if glass then glass:draw(dx, dy) end
end

-- Inventory: the current section's items, shown for a few seconds whenever
-- the section or what the player carries changes (the classic panel showed
-- it all the time).
local INVENTORY_SECONDS = 5
local inventory = {signature = nil, shown_at = -1000}

local function inventory_lines()
  local current = Player.inventory_sections.current
  local lines, signature = {}, current and tostring(current.index) or ""
  for i = 0, #Player.items - 1 do
    local item = Player.items[i]
    local section = item.inventory_section
    if item.count > 0 then
      signature = signature .. ":" .. i .. "=" .. item.count
      if current and section and section.index == current.index then
        if item.count > 1 then
          lines[#lines + 1] = string.format("%d %s", item.count, item.plural or item.singular or "")
        else
          lines[#lines + 1] = item.singular or ""
        end
      end
    end
  end
  return lines, signature, current
end

local function draw_inventory(right, top)
  local L = layout
  local lines, signature, current = inventory_lines()
  if signature ~= inventory.signature then
    -- No pop-up when a level starts, only on later changes.
    if inventory.signature ~= nil then inventory.shown_at = Game.ticks end
    inventory.signature = signature
  end
  if Game.ticks - inventory.shown_at > INVENTORY_SECONDS * 30 or #lines == 0 then return end

  local title = current and current.name or ""
  local lh = L.small.line_height
  local y = top
  local tw = L.small:measure_text(title)
  L.small:draw_text(title, right - tw, y, COLORS.dim)
  y = y + lh
  for _, line in ipairs(lines) do
    local w = L.small:measure_text(line)
    L.small:draw_text(line, right - w, y, COLORS.text)
    y = y + lh
  end
end

-- One trigger's loaded ammo as the classic HUD drew it: a grid of bullet
-- icons (filled, then empty), or an energy bar. Drawn with its right edge at
-- `right` and bottom at `bottom`; returns its width and height.
local function draw_ammo_graphic(trigger, right, bottom)
  local L = layout
  local k = 0.8 * L.u
  local bullets = trigger.bullet_display
  if bullets and bullets.across and bullets.across > 0 then
    -- The classic panel spaces bullets by width x height; draw each icon at
    -- exactly that size so the row ends where it should.
    -- Each round is drawn as a crisp shape (a body with a narrower tip)
    -- rather than the classic bitmap, so it stays sharp beside the vector gun.
    local bw = math.max(2, math.floor(bullets.width * k))
    local bh = math.max(3, math.floor(bullets.height * k))
    local across, down = bullets.across, math.max(1, bullets.down or 1)
    local w, h = across * bw, down * bh
    local x0, y0 = right - w, bottom - h
    local inset = math.max(1, math.floor(bw * 0.2))
    local body_w = math.max(1, bw - 2 * inset)
    local tip = math.max(1, math.floor(bh * 0.25))
    local tip_in = math.floor(body_w * 0.25)
    for n = 0, across * down - 1 do
      local col, row = n % across, math.floor(n / across)
      if bullets.right_to_left then col = across - 1 - col end
      local c = n < trigger.rounds and COLORS.round or COLORS.round_empty
      local x, y = x0 + col * bw + inset, y0 + row * bh + 1
      Screen.fill_rect(x + tip_in, y, body_w - 2 * tip_in, tip, c)
      Screen.fill_rect(x, y + tip, body_w, bh - tip - 2, c)
    end
    return w, h
  end
  local energy = trigger.energy_display
  if energy and energy.maximum and energy.maximum > 0 then
    local w = math.floor(energy.width * k)
    local h = math.max(3, math.floor(energy.height * k))
    bar(right - w, bottom - h, w, h, trigger.rounds / energy.maximum, COLORS.oxygen)
    return w, h
  end
  return 0, 0
end

-- A small, faint crosshair: four short ticks around the centre with a gap.
local function draw_crosshair(cx, cy)
  local u = layout.u
  local gap, len = math.floor(3 * u), math.floor(4 * u)
  local t = math.max(1, math.floor(u * 0.75))
  local c = {0.75, 1, 0.75, 0.45}
  Screen.fill_rect(cx - gap - len, cy - t / 2, len, t, c)
  Screen.fill_rect(cx + gap, cy - t / 2, len, t, c)
  Screen.fill_rect(cx - t / 2, cy - gap - len, t, len, c)
  Screen.fill_rect(cx - t / 2, cy + gap, t, len, c)
end

local function draw_weapon(right, bottom, picture_at)
  local L = layout
  local weapon = Player.weapons.current
  if not weapon then   -- some levels take the player's weapons away
    web_weapon(-1)
    return
  end

  local name = weapon.name or ""
  local nw, nh = L.font:measure_text(name)
  local index = weapon.shape and weapon.shape.texture_index
  -- Size and place the picture from the game's own bitmap.
  local original = weapon_picture(index)
  if picture_at then
    -- Touch screens: the buttons own the corners, so the ammo and name go
    -- above the picture, centred with it.
    bottom = picture_at.bottom - (original and original.height + math.floor(4 * L.u) or 0)
    right = math.floor(picture_at.cx + math.max(nw, 150 * L.u) / 2)
  end
  local y = bottom - nh

  local trigger = weapon.primary
  if trigger and trigger.ammo_type then
    local reserve = Player.items[trigger.ammo_type].count
    local ammo = string.format("%d", trigger.rounds)
    local extra = string.format(" x%d", reserve)
    local aw, ah = L.font:measure_text(ammo)
    local ew = L.small:measure_text(extra)
    L.small:draw_text(extra, right - ew, bottom - ah + (ah - L.small.line_height), COLORS.dim)
    L.font:draw_text(ammo, right - ew - aw, bottom - ah, COLORS.text)
    y = bottom - ah - nh
    -- The classic bullet icons or energy bar, left of the count.
    local gw, gh = draw_ammo_graphic(trigger, right - ew - aw - math.floor(8 * L.u), bottom - math.floor(2 * L.u))
    if gh > ah then y = bottom - gh - nh end
  end

  local second = weapon.secondary
  if second and second.ammo_type and trigger and second.ammo_type ~= trigger.ammo_type then
    local s = string.format("%d x%d", second.rounds, Player.items[second.ammo_type].count)
    local sw, sh = L.small:measure_text(s)
    y = y - sh
    L.small:draw_text(s, right - sw, y + nh, COLORS.dim)
  end

  L.font:draw_text(name, right - nw, y, COLORS.text)

  if not original then
    web_weapon(-1)
    return
  end
  local px = right - original.width
  local py = y - original.height - math.floor(4 * L.u)
  if picture_at then   -- touch screens: centred at the bottom of the screen
    px = math.floor(picture_at.cx - original.width / 2)
    py = picture_at.bottom - original.height
  end
  -- In the browser the page draws a vector version on top; otherwise
  -- (or if it has none for this weapon) draw the bitmap here.
  if not web_weapon(index, px, py, original.width, original.height) then
    local picture = weapon_picture(index, original.width, original.height, true) or original
    picture:draw(px, py)
  end
end

function Triggers.draw()
  if Player.dead then web_weapon(-1) return end
  local L = layout
  local w, h = Screen.width, Screen.height
  local bottom = h - L.margin

  local touch = Screen.web_touch == true
  if touch ~= L.touch then
    layout_screen()
    return
  end
  -- A terminal there takes the whole screen, with buttons beside it.
  if touch and Screen.term_active then return end

  -- Health bar, with oxygen as a thin bar beneath it.
  -- The motion sensor has the corner, so the bars start to its right; on touch
  -- screens, and while it is off, they have the corner themselves.
  local x = L.margin
  if not touch and Player.motion_sensor.active then x = x + L.dial + L.margin end
  if not draw_health(x, bottom - L.gauge_h) then
    bar(x, bottom - L.oxy_h, L.bar_w, L.oxy_h, Player.oxygen / OXYGEN_MAX, COLORS.oxygen)
  end

  -- Keep on-screen messages (top left) clear of the sensor on touch screens.
  Screen.text_margins.top = touch and (L.sensor + 2 * L.margin) or L.margin
  if touch then
    -- Touch screens: the stick and buttons own the bottom corners, so the
    -- motion sensor moves to the top left and the gun to the bottom centre.
    draw_sensor(L.margin + L.sensor / 2, L.margin + L.sensor / 2)
    draw_weapon(w - L.margin, bottom, {cx = math.floor(w / 2), bottom = bottom})
  else
    draw_sensor(L.margin + math.floor(L.dial / 2), bottom - math.floor(L.dial / 2))
    draw_weapon(w - L.margin, bottom)
  end
  if not Screen.term_active and not Screen.map_active then
    local wr = Screen.world_rect
    draw_crosshair(math.floor(wr.x + wr.width / 2), math.floor(wr.y + wr.height / 2))
  end
  if not Screen.term_active and not Screen.map_active then
    draw_inventory(w - L.margin, L.margin)
  end
end
