// Saved progress on Dance Party Games (https://dancepartygames.com/developers,
// "Save progress"). Opened from the hub, the game runs in a frame and the hub
// keeps one save per player, so the game in progress and the saved games
// follow the player to any device. Off the hub this does nothing.
//
// A hub save is at most 64 KB of JSON and a Marathon save is about 330 KB, but
// nearly all of that is the level, which the shipped Map file already has. So
// each save is stored as its difference from that level (XOR, then gzip):
// about 5 KB.
//
// The three games share the player's one save. Each has a part of it, and
// saving one game carries the other games' parts along.
(function () {
  const HUB = 'https://dancepartygames.com';
  const params = new URLSearchParams(location.search);
  const on = params.has('dpg') && window.parent !== window;
  const player = params.get('dpg_player');

  const FORMAT = 1;
  const MAX_BYTES = 64 * 1024;       // the hub's limit on the JSON
  const ANSWER_MS = 15000;
  const PROGRESS_MAX = 60;
  const { id: GAME, current, FIRST } = window.marathonGames;
  const RESUME = 'resume/';          // names of the game in progress's files
  const SAVE_DIRS = ['Quick Saves', 'Saved Games'];   // in ~/.alephone; quick saves are in a folder per scenario

  // --- The hub's menu ---

  // Alt+M (Option+M on a Mac) opens it. A key pressed in the game never reaches
  // the hub, so it's passed on; the first message lets the menu name the shortcut.
  if (on) {
    addEventListener('keydown', (e) => {
      if (e.code !== 'KeyM' || !e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || e.repeat) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (document.exitPointerLock) document.exitPointerLock();   // the menu needs the mouse
      window.parent.postMessage({ type: 'dpg:menu' }, HUB);
    }, true);
    window.parent.postMessage({ type: 'dpg:menu-key' }, HUB);
  }

  // --- Messages to the hub ---

  let lastId = 0;
  function ask(message) {
    return new Promise((resolve) => {
      const id = ++lastId;
      const done = (answer) => {
        clearTimeout(timer);
        removeEventListener('message', listen);
        resolve(answer);
      };
      const listen = (e) => { if (e.origin === HUB && e.data && e.data.id === id) done(e.data); };
      const timer = setTimeout(() => done(null), ANSWER_MS);
      addEventListener('message', listen);
      window.parent.postMessage({ ...message, id }, HUB);
    });
  }

  // --- Bytes ---

  function toBase64(bytes) {
    let s = '';
    for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(s);
  }
  function fromBase64(text) {
    const s = atob(text), bytes = new Uint8Array(s.length);
    for (let i = 0; i < s.length; i++) bytes[i] = s.charCodeAt(i);
    return bytes;
  }
  async function through(bytes, stream) {
    return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer());
  }

  // --- Wad files (Source_Files/Files/wad.h): maps and saved games ---

  const HEADER = 128, ENTRY = 16, OLD_ENTRY = 12, LEVEL_NAME = { at: 18, length: 66 };
  const view = (bytes) => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);

  // The wads listed in a file's directory. read(at, length) returns bytes.
  // Marathon 1's map is of the first version, with shorter records.
  function directory(read) {
    const h = view(read(0, HEADER));
    const old = h.getInt16(0) === 0;
    const at = h.getInt32(72), count = h.getInt16(76), size = old ? 8 : h.getInt16(78) + h.getInt16(82);
    const list = view(read(at, count * size));
    const wads = [];
    for (let i = 0; i < count; i++) wads.push({
      start: list.getInt32(i * size), length: list.getInt32(i * size + 4),
      index: old ? i : list.getInt16(i * size + 8), entry: old ? OLD_ENTRY : ENTRY,
    });
    return wads;
  }

  // Where each chunk of a wad is, by its four-letter tag.
  function chunks(read, wad) {
    const found = new Map();
    for (let next = 0; wad.length > 0;) {
      const e = view(read(wad.start + next, wad.entry));
      const tag = String.fromCharCode(e.getUint8(0), e.getUint8(1), e.getUint8(2), e.getUint8(3));
      found.set(tag, { at: wad.start + next + wad.entry, length: e.getInt32(8) });
      const following = e.getInt32(4);
      if (following <= next) break;  // 0 ends the list
      next = following;
    }
    return found;
  }

  function levelName(read, wad) {
    const info = wad.get('Minf');
    if (!info) return '';
    const name = read(info.at + LEVEL_NAME.at, LEVEL_NAME.length);
    const end = name.indexOf(0);
    return new TextDecoder('macintosh').decode(end < 0 ? name : name.subarray(0, end)).trim();
  }

  const reader = (bytes) => (at, length) => {
    if (at < 0 || length < 0 || at + length > bytes.length) throw new Error('Not a saved game');
    return bytes.subarray(at, at + length);
  };

  // The shipped map's levels, read as needed (the file is 20 MB).
  let map = null;
  function openMap() {
    if (map) return map;
    const file = FS.open(current.map, 'r');
    const raw = (at, length) => {
      const bytes = new Uint8Array(length);
      if (FS.read(file, bytes, 0, length, at) !== length) throw new Error('The map file is cut short');
      return bytes;
    };
    // The file may carry a 128-byte MacBinary header, which starts with a zero.
    const base = raw(0, 1)[0] === 0 && raw(1, 1)[0] > 0 ? HEADER : 0;
    const read = (at, length) => raw(base + at, length);
    const levels = directory(read).map((wad) => ({ index: wad.index, chunks: chunks(read, wad) }));
    for (const level of levels) level.name = levelName(read, level.chunks);
    map = { read, levels, checksum: view(read(0, HEADER)).getUint32(68) };
    return map;
  }

  // XORs a saved game with a level of the map, in place. The file's own
  // structure is left alone, so doing it twice gives the saved game back.
  // The chunk named `except` is left out.
  function xorWithLevel(bytes, level, except) {
    const read = reader(bytes);
    const game = directory(read).find((wad) => wad.index === 0);
    let same = 0;
    for (const [tag, chunk] of chunks(read, game)) {
      const original = level.chunks.get(tag);
      if (!original || tag === except) continue;
      const length = Math.min(chunk.length, original.length);
      const from = openMap().read(original.at, length);
      for (let i = 0; i < length; i++) if ((bytes[chunk.at + i] ^= from[i]) === 0) same++;
    }
    return same;
  }

  // The engine works out Marathon 1's map indexes (lists of nearby lines,
  // points and polygons) anew, so they are the map's own in another order, and
  // XOR doesn't make them small. They are stored as runs copied from the
  // map's: how many words follow as they are, those words, how far to move in
  // the map's, how many words to copy, and so on, all in 16-bit words.
  const INDEXES = 'iidx', RUN = 3;

  function words(bytes) {
    const v = view(bytes);
    return Array.from({ length: bytes.length >> 1 }, (_, i) => v.getInt16(i * 2));
  }
  function wordBytes(list) {
    const bytes = new Uint8Array(list.length * 2), v = view(bytes);
    list.forEach((word, i) => v.setInt16(i * 2, word));
    return bytes;
  }
  function describe(from, to) {
    const places = new Map();
    const key = (list, i) => list.slice(i, i + RUN).join();
    for (let i = 0; i + RUN <= from.length; i++) {
      const k = key(from, i);
      if (places.has(k)) places.get(k).push(i); else places.set(k, [i]);
    }
    const out = [];
    let at = 0, plain = [];
    for (let i = 0; i < to.length;) {
      let best = 0, place = 0;
      for (const p of places.get(key(to, i)) || []) {
        let n = 0;
        while (i + n < to.length && p + n < from.length && to[i + n] === from[p + n]) n++;
        if (n > best || (n === best && Math.abs(p - at) < Math.abs(place - at))) { best = n; place = p; }
      }
      if (best < RUN) { plain.push(to[i++]); continue; }
      out.push(plain.length, ...plain, place - at, best);
      plain = [];
      at = place + best;
      i += best;
    }
    out.push(plain.length, ...plain);
    return out;
  }
  function follow(from, steps) {
    const to = [];
    for (let s = 0, at = 0; s < steps.length;) {
      const plain = steps[s++];
      for (let i = 0; i < plain; i++) to.push(steps[s++]);
      if (s >= steps.length) break;
      at += steps[s++];
      for (let n = steps[s++]; n > 0; n--) to.push(from[at++]);
    }
    return to;
  }

  // Where the map indexes are in a saved game, and the map's own.
  function mapIndexes(bytes, level) {
    const original = level && level.chunks.get(INDEXES);
    const read = reader(bytes);
    const chunk = chunks(read, directory(read).find((wad) => wad.index === 0)).get(INDEXES);
    if (!original || !chunk) return null;
    return { saved: bytes.subarray(chunk.at, chunk.at + chunk.length), own: openMap().read(original.at, original.length) };
  }

  // Waits for the levels a saved game could be on: the map file may still be
  // missing some (later.js).
  async function levelsOf(bytes) {
    const read = reader(bytes);
    const name = levelName(read, chunks(read, directory(read).find((wad) => wad.index === 0)));
    for (const level of openMap().levels) if (level.name === name) await window.marathonLater?.levelHere(level.index);
  }

  // A saved game's difference from the level it's on. Some level names are
  // used twice; the level that leaves the least difference is the one.
  function shrink(bytes) {
    const read = reader(bytes);
    const name = levelName(read, chunks(read, directory(read).find((wad) => wad.index === 0)));
    let best = { bytes, level: null, same: -1 };
    for (const level of openMap().levels) {
      if (level.name !== name) continue;
      const copy = bytes.slice();
      const same = xorWithLevel(copy, level);
      if (same > best.same) best = { bytes: copy, level, same };
    }
    if (GAME !== 'marathon' || !best.level) return { bytes: best.bytes, level: best.level?.index ?? null, name };
    const packed = bytes.slice();
    xorWithLevel(packed, best.level, INDEXES);
    const { saved, own } = mapIndexes(packed, best.level) || {};
    if (!saved) return { bytes: best.bytes, level: best.level.index, name };
    const indexes = wordBytes(describe(words(own), words(saved)));
    saved.fill(0);
    return { bytes: packed, level: best.level.index, name, indexes };
  }

  // --- The save ---

  // The hub's save holds { v, map, files, stamp } for the first game, whose
  // saves came before there were others, and the same for each other game in
  // `games`, by its id. The stamp is new whenever a game's files change, and
  // tells whether a browser's copy is of the same save.
  const partOf = (data, game) => (game === FIRST ? data : data && data.games && data.games[game]) || {};
  function whole(parts) {
    const { [FIRST]: first, ...games } = parts;
    return { v: FORMAT, files: [], ...first, ...(Object.keys(games).length && { games }) };
  }
  const bytesOf = (data) => new TextEncoder().encode(JSON.stringify(data)).length;

  // The other games' parts as the hub has them, by game.
  let others = {};
  let own = null;            // this game's part as last packed

  // files: [{ name, bytes, time, game }], most important first. Files that
  // don't fit the hub's limit are left out: this game's first file always
  // goes in, then the games in progress, then saved games, this game's first.
  // Returns null when even the first file doesn't fit.
  async function pack(files) {
    const mine = [];
    let progress = '';
    for (const file of files) {
      const packed = { name: file.name, time: file.time };
      let bytes = file.bytes;
      if (file.game) {
        await levelsOf(bytes);
        const small = shrink(bytes);
        bytes = small.bytes;
        if (small.level !== null) packed.level = small.level;
        if (small.indexes) packed.indexes = toBase64(await through(small.indexes, new CompressionStream('gzip')));
        if (!progress) progress = small.name;
      }
      packed.z = toBase64(await through(bytes, new CompressionStream('gzip')));
      mine.push(packed);
    }
    const parts = { [GAME]: { map: openMap().checksum, files: [], stamp: own?.stamp || newStamp() } };
    for (const game in others) parts[game] = { ...others[game], files: [] };
    const queue = [[GAME, mine], ...Object.entries(others).map(([game, part]) => [game, part.files])]
      .flatMap(([game, list]) => list.map((file) => ({ game, file, saved: !file.name.startsWith(RESUME) })));
    const [first, ...rest] = queue;
    let size = 0;
    for (const { game, file } of [first, ...rest.filter((q) => !q.saved), ...rest.filter((q) => q.saved)]) {
      parts[game].files.push(file);
      size = bytesOf(whole(parts));
      if (size <= MAX_BYTES) continue;
      parts[game].files.pop();
      if (file === first.file) return null;
    }
    for (const game in others) if (!parts[game].files.length) delete parts[game];
    if (own && JSON.stringify(own.files) !== JSON.stringify(parts[GAME].files)) parts[GAME].stamp = newStamp();
    own = parts[GAME];
    if (GAME !== FIRST && progress) progress = `${current.name}: ${progress}`;
    return { data: whole(parts), progress: [...progress].slice(0, PROGRESS_MAX).join('') };
  }

  const newStamp = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);

  // This game's files in a hub save, or null if it has none.
  async function unpack(save) {
    if (!save || save.v !== FORMAT || !Array.isArray(save.files)) throw new Error('This save is from a different version of the game');
    const data = partOf(save, GAME);
    if (!Array.isArray(data.files) || !data.files.length) return null;
    if (data.map !== openMap().checksum) throw new Error('This save is for a different map file');
    const files = [];
    for (const packed of data.files) {
      if (!safeName(packed.name)) continue;
      const bytes = await through(fromBase64(packed.z), new DecompressionStream('gzip'));
      if (packed.level !== undefined) {
        const level = openMap().levels.find((l) => l.index === packed.level);
        if (!level) throw new Error('This save is on a level the game doesn’t have');
        await window.marathonLater?.levelHere(level.index);
        xorWithLevel(bytes, level, packed.indexes && INDEXES);
        if (packed.indexes) {
          const { saved, own } = mapIndexes(bytes, level);
          const steps = words(await through(fromBase64(packed.indexes), new DecompressionStream('gzip')));
          saved.set(wordBytes(follow(words(own), steps)));
        }
      }
      files.push({ name: packed.name, time: packed.time, bytes });
    }
    return files;
  }

  function safeName(name) {
    const parts = String(name).split('/');
    return parts.length > 1 && parts.every((part) => part && part !== '.' && part !== '..') &&
      (parts[0] + '/' === RESUME || SAVE_DIRS.includes(parts[0]));
  }

  // The player's own save the engine goes back to when they die, if the
  // revert sidecar (save_resume_game in Files/game_wad.cpp) names one: its path.
  function revertTarget(bytes) {
    const v = view(bytes);
    const fixed = 4 + 12;
    if (bytes.length < fixed + 1 || !bytes[fixed]) return null;
    const path = fixed + 1 + v.getUint32(4, true) + v.getUint32(8, true) + v.getUint32(12, true);
    return new TextDecoder().decode(bytes.subarray(path));
  }

  // --- Used by the page (shell.html) ---

  let canSave = false;       // only once the hub's save has been read, so it's never replaced unseen
  let lastSent = '';
  let sending = null, again = false;

  // Reads the player's save: { files, stamp }, files null when this game has none.
  // Throws with a message for the player.
  async function load() {
    if (typeof CompressionStream === 'undefined') throw new Error('This browser is too old to save progress to Dance Party Games.');
    const answer = await ask({ type: 'dpg:load' }) || await ask({ type: 'dpg:load' });
    if (!answer || !answer.ok) throw new Error((answer && answer.error) || 'Can’t reach Dance Party Games, so progress won’t be saved there.');
    let files = null, stamp = answer.savedAt;
    if (answer.data) {
      try {
        files = await unpack(answer.data);
        others = {};
        for (const game of [FIRST, ...Object.keys(answer.data.games || {})]) {
          const { map, files: kept, stamp: at } = partOf(answer.data, game);
          if (game !== GAME && Array.isArray(kept) && kept.length) others[game] = { map, files: kept, stamp: at };
          // Saves from before there were stamps go by when the hub got them.
          if (game === GAME && at) stamp = at;
        }
      } catch (e) {
        console.warn('Could not read the save from Dance Party Games', e);
        throw new Error('Your saved progress couldn’t be opened, so it was left as it is. Progress made now won’t be saved to Dance Party Games.');
      }
    }
    canSave = true;
    return { files, stamp };
  }

  // Sends what collect() returns, one save at a time; a call made meanwhile
  // sends once more afterwards. saved(stamp) runs after each that worked.
  // Throws with a message for the player.
  function save(collect, saved) {
    if (!canSave) return Promise.resolve();
    if (sending) { again = true; return sending; }
    sending = (async () => {
      do {
        again = false;
        const files = collect();
        if (!files.length) continue;
        const packed = await pack(files);
        if (!packed) throw new Error('This game is too big to save to Dance Party Games.');
        const text = JSON.stringify(packed);
        if (text === lastSent) continue;
        const answer = await ask({ type: 'dpg:save', ...packed });
        if (!answer || !answer.ok) throw new Error((answer && answer.error) || 'Can’t reach Dance Party Games. Your progress isn’t being saved there.');
        lastSent = text;
        saved(own.stamp);
      } while (again);
    })().finally(() => { sending = null; });
    return sending;
  }

  window.marathonHub = {
    get canSave() { return canSave; },
    on, player, load, save, pack, unpack, revertTarget, toBase64, fromBase64, RESUME, SAVE_DIRS,
  };
})();
