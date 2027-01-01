// Downloads a game's data package (web/package-data.sh) and keeps it in the
// browser for the next visit.
//
// It is read into memory just once: Emscripten's own loader holds a 100 MB
// package two or three times over while it loads and stores it, which is
// enough for a phone to close the page. The package's .data.js, always asked
// for anew, says which package this is (marathonPackage: its size and a hash
// of its contents).
(function () {
  const CACHE = 'marathon-packages';
  const PIECE = 8 * 1024 * 1024;       // kept in pieces, to copy little at a time
  const OLD = 'EM_PRELOAD_CACHE';      // where Emscripten's loader kept them

  const pieces = (size) => Math.ceil(size / PIECE);
  // The last piece is stored last, so a package cut short is never complete.
  const key = (name, hash, n) => `packages/${name}/${hash}/${n}`;

  async function fromCache(cache, name, { size, hash }, progress) {
    if (!cache || !(await cache.match(key(name, hash, pieces(size) - 1)))) return null;
    const bytes = new Uint8Array(size);
    for (let n = 0; n < pieces(size); n++) {
      const piece = await cache.match(key(name, hash, n));
      const part = piece && new Uint8Array(await piece.arrayBuffer());
      const at = n * PIECE;
      if (!part || part.length !== Math.min(PIECE, size - at)) return null;
      bytes.set(part, at);
      progress(at + part.length, size);
    }
    return bytes;
  }

  async function keep(cache, name, { size, hash }, bytes) {
    if (!cache) return;
    try {
      // This package's older versions.
      for (const request of await cache.keys())
        if (new URL(request.url).pathname.includes(`/packages/${name}/`)) await cache.delete(request);
      for (let n = 0; n < pieces(size); n++)
        await cache.put(key(name, hash, n), new Response(bytes.slice(n * PIECE, (n + 1) * PIECE)));
    } catch (e) {
      console.warn('Could not keep the game for the next visit', e);   // no room, or a private window
    }
  }

  async function download(fetch, name, { size }, progress) {
    const answer = await fetch(name);
    if (!answer.ok) throw new Error(`${name}: ${answer.status}`);
    const bytes = new Uint8Array(size);
    let at = 0;
    for (const reader = answer.body.getReader(); ;) {
      const { done, value } = await reader.read();
      if (done) break;
      if (at + value.length > size) throw new Error(`${name}: more than ${size} bytes`);
      bytes.set(value, at);
      at += value.length;
      progress(at, size);
    }
    if (at !== size) throw new Error(`${name}: ${at} bytes, not ${size}`);
    return bytes;
  }

  // Answers the loader's fetch(name) in place of the browser's.
  window.marathonFetchPackage = async (fetch, name, progress) => {
    const wanted = window.marathonPackage;
    const cache = await window.caches?.open(CACHE).catch(() => null);
    let bytes = await fromCache(cache, name, wanted, progress).catch(() => null);
    if (!bytes) {
      bytes = await download(fetch, name, wanted, progress);
      keep(cache, name, wanted, bytes);
    }
    try { indexedDB.deleteDatabase(OLD); } catch {}
    // No body: the loader then takes arrayBuffer() as it is, without a copy.
    return { ok: true, arrayBuffer: async () => bytes.buffer };
  };
})();
