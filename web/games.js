// The games this site plays, and which one this page is for.
//
// Each has its own data package (web/package-data.sh), mounted at /game, and
// its own saved games and preferences. The page loads one game: the one in
// ?game=, or else the one played last. With neither, or with ?choose, it asks.
(function () {
  const GAMES = {
    marathon: {
      title: 'MARATHON', name: 'Marathon', year: 1994, data: 'marathon', map: '/game/Map.scen',
      about: 'Aliens board the colony ship Marathon. Where it all began.',
    },
    marathon2: {
      title: 'MARATHON 2', name: 'Marathon 2', year: 1995, data: 'marathon2', map: '/game/Map.sceA',
      about: 'Durandal. Seventeen years later, on the S’pht homeworld.',
    },
    // The site's first game: its package and its saves keep the names they had.
    infinity: {
      title: 'MARATHON INFINITY', name: 'Marathon Infinity', short: 'Infinity', year: 1996, data: 'game', map: '/game/Map.sceA',
      about: 'The last chapter, across shifting realities.',
    },
  };
  const FIRST = 'infinity';

  const params = new URLSearchParams(location.search);
  // On Dance Party Games people share browsers, so what was played last is
  // kept per player (see hub.js), and not at all without one.
  const onHub = params.has('dpg');
  const player = params.get('dpg_player');
  const prefix = onHub ? (player ? `marathon.player.${player}.` : null) : 'marathon.';

  function read(key) {
    try { return prefix && localStorage.getItem(prefix + key); } catch { return null; }
  }
  function lastPlayed() {
    const last = read('last');
    if (GAMES[last]) return last;
    // From before there was a choice.
    return read('resume.game') ? FIRST : null;
  }

  const asked = params.get('game');
  const id = GAMES[asked] ? asked : params.has('choose') ? null : lastPlayed();

  // This page's address for a game, or for the choice between them.
  function address(game) {
    const to = new URLSearchParams(params);
    to.delete('choose');
    to.delete('game');
    to.set(game ? 'game' : 'choose', game || '');
    return location.pathname + '?' + to;
  }

  window.marathonGames = {
    all: GAMES, FIRST, id, current: id && GAMES[id], address,
    // Names kept in the browser: the first game's have no game in them.
    suffix: id && id !== FIRST ? id : '',
    remember() { try { if (prefix) localStorage.setItem(prefix + 'last', id); } catch {} },
  };
})();
