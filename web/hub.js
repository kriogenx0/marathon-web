// Saved progress on Dance Party Games (https://dancepartygames.com/developers,
// "Save progress"). Opened from the hub, the game runs in a frame and the hub
// keeps one save per player, so the game in progress and the saved games
// follow the player to any device. Off the hub this does nothing.
//
// A hub save is at most 64 KB of JSON and a Marathon save is about 330 KB, but
// nearly all of that is the level, which the shipped Map file already has. So
// each save is stored as its difference from that level (XOR, then gzip):
// about 5 KB.
(function () {
  const HUB = 'https://dancepartygames.com';
  const params = new URLSearchParams(location.search);
  const on = params.has('dpg') && window.parent !== window;
  const player = params.get('dpg_player');

  const FORMAT = 1;
  const MAX_BYTES = 64 * 1024;       // the hub's limit on the JSON
  const ANSWER_MS = 15000;
  const PROGRESS_MAX = 60;
  const MAP = '/game/Map.sceA';
  const RESUME = 'resume/';          // names of the game in progress's files
  const SAVE_DIRS = ['Quick Saves', 'Saved Games'];   // in ~/.alephone; quick saves are in a folder per scenario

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

  const HEADER = 128, ENTRY = 16, LEVEL_NAME = { at: 18, length: 66 };
  const view = (bytes) => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);

  // The wads listed in a file's directory. read(at, length) returns bytes.
  function directory(read) {
    const h = view(read(0, HEADER));
    const at = h.getInt32(72), count = h.getInt16(76), size = h.getInt16(78) + h.getInt16(82);
    const list = view(read(at, count * size));
    const wads = [];
    for (let i = 0; i < count; i++)
      wads.push({ start: list.getInt32(i * size), length: list.getInt32(i * size + 4), index: list.getInt16(i * size + 8) });
    return wads;
  }

  // Where each chunk of a wad is, by its four-letter tag.
  function chunks(read, wad) {
    const found = new Map();
    for (let next = 0; wad.length > 0;) {
      const e = view(read(wad.start + next, ENTRY));
      const tag = String.fromCharCode(e.getUint8(0), e.getUint8(1), e.getUint8(2), e.getUint8(3));
      found.set(tag, { at: wad.start + next + ENTRY, length: e.getInt32(8) });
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
    const file = FS.open(MAP, 'r');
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
  function xorWithLevel(bytes, level) {
    const read = reader(bytes);
    const game = directory(read).find((wad) => wad.index === 0);
    let same = 0;
    for (const [tag, chunk] of chunks(read, game)) {
      const original = level.chunks.get(tag);
      if (!original) continue;
      const length = Math.min(chunk.length, original.length);
      const from = openMap().read(original.at, length);
      for (let i = 0; i < length; i++) if ((bytes[chunk.at + i] ^= from[i]) === 0) same++;
    }
    return same;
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
      if (same > best.same) best = { bytes: copy, level: level.index, same };
    }
    return { bytes: best.bytes, level: best.level, name };
  }

  // --- The save ---

  // files: [{ name, bytes, time, game }], most important first. Files that
  // don't fit the hub's limit are left out. Returns null when the first
  // doesn't fit.
  async function pack(files) {
    const data = { v: FORMAT, map: openMap().checksum, files: [] };
    const size = () => new TextEncoder().encode(JSON.stringify(data)).length;
    let progress = '';
    for (const file of files) {
      const packed = { name: file.name, time: file.time };
      let bytes = file.bytes;
      if (file.game) {
        const small = shrink(bytes);
        bytes = small.bytes;
        if (small.level !== null) packed.level = small.level;
        if (!progress) progress = small.name;
      }
      packed.z = toBase64(await through(bytes, new CompressionStream('gzip')));
      data.files.push(packed);
      if (size() > MAX_BYTES) {
        data.files.pop();
        if (!data.files.length) return null;
      }
    }
    return { data, progress: [...progress].slice(0, PROGRESS_MAX).join('') };
  }

  async function unpack(data) {
    if (!data || data.v !== FORMAT || !Array.isArray(data.files)) throw new Error('This save is from a different version of the game');
    if (data.map !== openMap().checksum) throw new Error('This save is for a different map file');
    const files = [];
    for (const packed of data.files) {
      if (!safeName(packed.name)) continue;
      const bytes = await through(fromBase64(packed.z), new DecompressionStream('gzip'));
      if (packed.level !== undefined) {
        const level = openMap().levels.find((l) => l.index === packed.level);
        if (!level) throw new Error('This save is on a level the game doesn’t have');
        xorWithLevel(bytes, level);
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

  // Reads the player's save: { files, savedAt }, files null on a first visit.
  // Throws with a message for the player.
  async function load() {
    if (typeof CompressionStream === 'undefined') throw new Error('This browser is too old to save progress to Dance Party Games.');
    const answer = await ask({ type: 'dpg:load' }) || await ask({ type: 'dpg:load' });
    if (!answer || !answer.ok) throw new Error((answer && answer.error) || 'Can’t reach Dance Party Games, so progress won’t be saved there.');
    let files = null;
    if (answer.data) {
      try { files = await unpack(answer.data); } catch (e) {
        console.warn('Could not read the save from Dance Party Games', e);
        throw new Error('Your saved progress couldn’t be opened, so it was left as it is. Progress made now won’t be saved to Dance Party Games.');
      }
    }
    canSave = true;
    return { files, savedAt: answer.savedAt };
  }

  // Sends what collect() returns, one save at a time; a call made meanwhile
  // sends once more afterwards. saved(savedAt) runs after each that worked.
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
        saved(answer.savedAt);
      } while (again);
    })().finally(() => { sending = null; });
    return sending;
  }

  window.marathonHub = { on, player, load, save, pack, unpack, revertTarget, toBase64, fromBase64, RESUME, SAVE_DIRS };
})();
