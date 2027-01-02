// A Lua script for the browser tests that stands the player in front of the
// level's first save terminal, facing it. Once the game can save, it prints
// SAVE READY. After `awayAfter` ticks it puts the player back where the level
// started, and prints SPOT with how far from the terminal the player is, each
// half second. With `dies` the player dies there.
const script = ({ awayAfter = 0, dies = false } = {}) => `Triggers = {}
local AWAY, DIES = ${awayAfter}, ${dies}
local n, used, spot, home = 0, nil, nil, nil
function Triggers.pattern_buffer() used = used or n end
local function find()
  for s in Sides() do
    local c = s.control_panel
    if c and tostring(c.type and c.type.class) == "pattern buffer" then
      local a, b, q = s.line.endpoints[0], s.line.endpoints[1], s.polygon
      local x, y, dx, dy = (a.x + b.x) / 2, (a.y + b.y) / 2, a.y - b.y, b.x - a.x
      local len = math.sqrt(dx * dx + dy * dy)
      if (q.x - x) * dx + (q.y - y) * dy < 0 then len = -len end
      dx, dy = dx / len, dy / len
      local px, py = x + dx * 0.45, y + dy * 0.45
      local p = q:contains(px, py) and q or q:find_polygon(x + dx * 0.03, y + dy * 0.03, px, py)
      if p then return { x = px, y = py, p = p, yaw = math.deg(math.atan2(-dy, -dx)) % 360 } end
    end
  end
end
function Triggers.idle()
  n = n + 1
  local p = Players[0]
  spot = spot or find()
  if not spot then return end
  if Game.ticks < 60 and n == 30 then
    home = { x = p.x, y = p.y, z = p.z, p = p.polygon }
    p:position(spot.x, spot.y, spot.p.floor.height, spot.p)
    p.yaw, p.pitch = spot.yaw, 0
  end
  if home and n == 100 then print("SAVE READY") end   -- the engine saves no sooner than 2 s into a level
  if home and used and AWAY > 0 and n == used + AWAY then
    p:position(home.x, home.y, home.z, home.p)
    if DIES then p:damage(5000) end
  end
  if n % 15 == 0 then print(string.format("SPOT %.2f %s", math.sqrt((p.x - spot.x) ^ 2 + (p.y - spot.y) ^ 2), p.dead and "dead" or "alive")) end
end`;

// Installs the script. Call it before the game starts.
export const install = (frame, options) => frame.evaluate((lua) => {
  FS.mkdirTree('/game/Plugins/ZZ Save');
  FS.writeFile('/game/Plugins/ZZ Save/Plugin.xml', '<plugin name="ZZ Save" version="1.0" minimum_version="20150620"><solo_lua file="save.lua"><write_access>world</write_access></solo_lua></plugin>');
  FS.writeFile('/game/Plugins/ZZ Save/save.lua', lua);
}, script(options));

// What the script last said: { ready, away, dead }.
export function watch(page) {
  const seen = { ready: false, away: null, dead: false };
  page.on('console', (m) => {
    const t = m.text(), spot = t.match(/SPOT (\S+) (\w+)/);
    if (/SAVE READY/.test(t)) seen.ready = true;
    if (spot) { seen.away = +spot[1]; seen.dead = spot[2] === 'dead'; }
  });
  return seen;
}

// The saved games in the browser's copy of the disk.
export const savedGames = (frame) => frame.evaluate(() => {
  const found = [], root = '/home/web_user/.alephone/Quick Saves';
  const walk = (dir) => { for (const f of FS.readdir(dir)) if (f !== '.' && f !== '..') FS.isDir(FS.stat(`${dir}/${f}`).mode) ? walk(`${dir}/${f}`) : f.endsWith('.sgaA') && found.push(f); };
  if (FS.analyzePath(root).exists) walk(root);
  return found;
});

// Presses the action key. The game looks at its keys once a picture, so the key
// stays down for a few pictures: a slow machine wouldn't see a short press.
// However long it is down, the terminal is used once.
export async function useTerminal(page, game = page) {
  const drawn = await game.evaluate(() => Module.marathon3d?.renderer?.stats.frames ?? 0);
  await page.keyboard.down('Tab');
  await new Promise((r) => setTimeout(r, 200));
  // While the key brings a dead player back, the game loads and draws nothing.
  await game.waitForFunction((n) => (Module.marathon3d?.renderer?.stats.frames ?? n) >= n, drawn + 4, { timeout: 10_000 }).catch(() => {});
  await page.keyboard.up('Tab');
}
