// The 3D models, fetched while the game can already be played.
//
// They are most of a game's size, so they aren't in its data package:
// web/pack-models.py puts each model's files in a pack of its own, and the
// package only lists the packs. Until a model is here its files are empty, and
// the engine shows the original sprites; it takes the model in when told that
// it came (OGL_LoadArrivedModel). The current level's models are fetched first,
// and on phones only those, to save memory.
(function () {
  const PLUGIN = '/game/Plugins/3D Enemies/';
  const AT_ONCE = 4;
  const TRIES = 6;                   // waiting 2, 4, 8... seconds in between

  let waiting = [];                  // packs to fetch, in the order of packs.json
  let lost = [];                     // packs given up on until the connection is back
  let wanted = new Set();            // the current level's collections
  let busy = 0;

  const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

  function next() {
    const urgent = waiting.findIndex((p) => p.collections.some((c) => wanted.has(c)));
    if (urgent < 0 && window.marathonSaveMemory) return undefined;
    return waiting.splice(Math.max(urgent, 0), 1)[0];
  }

  async function get(pack) {
    const answer = await fetch('models/' + pack.pack);
    if (!answer.ok) throw new Error(`${pack.pack}: ${answer.status}`);
    const bytes = new Uint8Array(await answer.arrayBuffer());
    const size = pack.files.reduce((sum, [, length]) => sum + length, 0);
    if (bytes.length !== size) throw new Error(`${pack.pack}: ${bytes.length} bytes, not ${size}`);
    return bytes;
  }

  function put(pack, bytes) {
    let at = 0;
    for (const [name, length] of pack.files) {
      FS.writeFile(PLUGIN + name, bytes.subarray(at, at + length), { canOwn: true });
      at += length;
    }
    Module._marathon_models_arrived();
  }

  async function work() {
    busy++;
    for (let pack; (pack = next());) {
      try {
        put(pack, await get(pack));
      } catch (e) {
        console.warn('Could not fetch a 3D model:', e.message);
        pack.tries = (pack.tries || 0) + 1;
        await sleep(1000 * 2 ** pack.tries);
        (pack.tries < TRIES ? waiting : lost).push(pack);
      }
    }
    busy--;
  }
  function fetchAll() {
    for (let n = Math.min(AT_ONCE - busy, waiting.length); n > 0; n--) work();
  }

  addEventListener('online', () => {
    for (const pack of lost) pack.tries = 0;
    waiting.push(...lost.splice(0));
    fetchAll();
  });

  window.marathonModels = {
    // Before the engine starts, because it only knows files that are there.
    start() {
      if (!FS.analyzePath(PLUGIN + 'packs.json').exists) return;
      waiting = JSON.parse(FS.readFile(PLUGIN + 'packs.json', { encoding: 'utf8' }));
      FS.mkdirTree(PLUGIN + 'models');
      for (const pack of waiting) for (const [name] of pack.files) FS.writeFile(PLUGIN + name, '');
      fetchAll();
    },
    // The engine starts a level that uses these collections.
    want(collections) { wanted = new Set(collections); fetchAll(); },
    get left() { return waiting.length + lost.length + busy; },
  };
})();
