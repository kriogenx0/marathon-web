// The files the first level doesn't need, fetched while the game can already
// be played.
//
// They are most of a game's size, so they aren't in its data package:
// web/pack-later.py puts them in packs, and the package only lists those
// (later.json). Until a file is here it is empty, and a sound, a level or a
// picture of the map file is all zeroes. The engine asks for each file as it
// needs it (web/page.h) and makes do until it comes: with the original
// pictures and sprites, or by waiting for a level. What it has asked for is
// fetched first.
//
// Everything is kept in the browser for the next visit. On phones, where memory
// is short, files the level doesn't use are only kept there, not loaded.
(function () {
  const AT_ONCE = 4;                 // downloads; twice that when the game asks for more
  const TRIES = 6;                   // waiting 2, 4, 8... seconds in between

  let packs = [];                    // as in later.json, in the order to fetch them
  const byFile = new Map(), bySound = new Map(), byLevel = new Map(), byResource = new Map();
  let level = new Set();             // packs the current level has asked for
  let waitingFor = null;             // the level's pack the engine is waiting for
  let busy = 0;
  let cache = null;                  // resolves to the browser's Cache, or null

  const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
  const here = (pack) => !pack || pack.state === 'here';
  const address = (pack) => 'packs/' + pack.pack;

  // Pieces go into files that are in memory already; whole files take more.
  const onlyKeep = (pack) => window.marathonSaveMemory && !pack.pieces;
  function wantedLater(pack) {
    if (pack.hold || pack.kept) return false;
    if (!window.marathonSaveMemory) return true;
    // On a phone, the 3D models of other levels would be a lot of mobile data.
    return !navigator.connection?.saveData && pack.kind !== 'model';
  }
  function next() {
    const waiting = packs.filter((pack) => pack.state === 'waiting');
    return waiting.find((pack) => pack.asked) || (busy < AT_ONCE && waiting.find(wantedLater)) || null;
  }

  async function read(answer, pack) {
    const bytes = new Uint8Array(pack.size);
    let at = 0;
    for (const reader = answer.body.getReader(); ;) {
      const { done, value } = await reader.read();
      if (done) break;
      if (at + value.length > pack.size) throw new Error(`more than ${pack.size} bytes`);
      bytes.set(value, at);
      at += value.length;
      pack.got = at;
      changed();
    }
    if (at !== pack.size) throw new Error(`${at} bytes, not ${pack.size}`);
    return bytes;
  }

  async function download(pack) {
    const answer = await fetch(address(pack), { priority: pack.asked ? 'high' : 'low' });
    if (!answer.ok) throw new Error(String(answer.status));
    return answer;
  }

  async function get(pack) {
    const store = await cache;
    const kept = await store?.match(address(pack)).catch(() => null);
    if (kept) {
      try { return await read(kept, pack); } catch { await store.delete(address(pack)); }
    }
    const bytes = await read(await download(pack), pack);
    store?.put(address(pack), new Response(bytes)).catch(() => {});   // no room, or a private window
    return bytes;
  }

  function put(pack, bytes) {
    let at = 0;
    if (pack.pieces) {
      const file = FS.open('/game/' + pack.into, 'r+');
      for (const [place, length] of pack.pieces) {
        FS.write(file, bytes, at, length, place);
        at += length;
      }
      FS.close(file);
    } else {
      for (const [name, length] of pack.files) {
        FS.writeFile('/game/' + name, bytes.subarray(at, at + length), { canOwn: true });
        at += length;
      }
    }
    pack.state = 'here';
    Module._marathon_files_arrived();
    for (const done of pack.then || []) done();
  }

  // Keeps a pack for when a level uses it, without reading it into memory.
  async function keep(pack) {
    const store = await cache;
    if (store && !(await store.match(address(pack)))) await store.put(address(pack), await download(pack));
    pack.kept = true;
    pack.state = 'waiting';
  }

  async function work(pack) {
    busy++;
    pack.state = 'busy';
    try {
      if (onlyKeep(pack) && !pack.asked) await keep(pack);
      else put(pack, await get(pack));
    } catch (e) {
      console.warn(`Could not fetch ${pack.pack}:`, e.message);
      pack.got = 0;
      pack.tries = (pack.tries || 0) + 1;
      // Given up on until the connection is back, or the game asks again. Not
      // when the player is waiting for it.
      if (pack.tries >= TRIES && pack !== waitingFor) pack.state = 'lost';
      else sleep(Math.min(1000 * 2 ** pack.tries, pack === waitingFor ? 10_000 : 60_000)).then(() => { pack.state = 'waiting'; fetchMore(); });
    }
    busy--;
    changed();
    fetchMore();
  }
  function fetchMore() {
    for (let pack; busy < 2 * AT_ONCE && (pack = next());) work(pack);
  }
  function findLost() {
    for (const pack of packs) if (pack.state === 'lost') Object.assign(pack, { state: 'waiting', tries: 0 });
    fetchMore();
  }
  addEventListener('online', findLost);

  // The engine needs a pack. Returns whether it is still to come.
  function want(pack) {
    if (pack) pack.asked = true;
    if (here(pack)) return false;
    if (!level.has(pack)) {
      level.add(pack);
      if (pack.state === 'lost') Object.assign(pack, { state: 'waiting', tries: 0 });
      fetchMore();
      changed();
    }
    return true;
  }

  // Tells the page how much of the level is here, at most ten times a second.
  let telling = false;
  function changed() {
    if (telling) return;
    telling = true;
    setTimeout(() => { telling = false; window.marathonLevelProgress?.(progress()); }, 100);
  }
  function progress() {
    let size = 0, got = 0, left = 0;
    for (const pack of level) {
      size += pack.size;
      got += here(pack) ? pack.size : pack.got || 0;
      if (!here(pack)) left++;
    }
    return { left, done: size ? got / size : 1, waiting: !here(waitingFor) };
  }

  async function openCache() {
    try {
      // On Dance Party Games and off it, each game has a cache of its own.
      const store = await caches.open('marathon-packs.' + window.marathonGames.id);
      const current = new Set(packs.map((pack) => new URL(address(pack), location.href).href));
      for (const request of await store.keys()) if (!current.has(request.url)) await store.delete(request);
      return store;
    } catch { return null; }         // blocked, or not over https
  }

  window.marathonLater = {
    // Before the engine starts, because it only knows files that are there.
    start() {
      if (!FS.analyzePath('/game/later.json').exists) return;
      packs = JSON.parse(FS.readFile('/game/later.json', { encoding: 'utf8' }));
      for (const pack of packs) {
        pack.state = 'waiting';
        for (const [name] of pack.files || []) {
          byFile.set('/game/' + name, pack);
          FS.mkdirTree('/game/' + name.slice(0, name.lastIndexOf('/')));
          FS.writeFile('/game/' + name, '');
        }
        if (pack.sound !== undefined) bySound.set(pack.sound, pack);
        if (pack.level !== undefined) byLevel.set(pack.level, pack);
        if (pack.resource) byResource.set(pack.resource.join(), pack);
      }
      cache = openCache();
      fetchMore();
    },

    // Asked by the engine (web/page.cpp): whether these are still to come.
    wantFile: (path) => want(byFile.get(path)),
    wantSound: (place) => want(bySound.get(place)),
    wantResource: (type, id) => want(byResource.get([type, id].join())),
    wantLevel(number) {
      waitingFor = byLevel.get(number);
      return want(waitingFor);
    },
    // A new level begins: what it asks for from now on is its own.
    enterLevel() { level = new Set(); changed(); },
    artOnItsWay: () => [...level].some((pack) => pack.kind === 'art' && pack.state === 'busy'),

    // For the saves on Dance Party Games (hub.js), which need the level itself.
    levelHere(number) {
      const pack = byLevel.get(number);
      if (here(pack)) return Promise.resolve();
      pack.asked = true;
      if (pack.state === 'lost') pack.state = 'waiting';
      fetchMore();
      return new Promise((done) => { (pack.then ||= []).push(done); });
    },

    progress,
    get packs() { return packs; },
    get left() { return packs.filter((pack) => !here(pack) && !pack.hold).length; },
  };
})();
