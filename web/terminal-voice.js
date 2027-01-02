// Reads terminals aloud, and turns their pages in step with the voice.
//
// The engine tells the page which text group is on a terminal's screen and
// which part of it shows (web_terminal_page in page.cpp). The voice reads it
// a paragraph at a time from clips recorded by tools/terminal-voice: each
// clip is named by a hash of its paragraph's letters and digits, so it is
// found from the text itself, however the engine groups it.
//
// When the voice gets past the end of the page, the page turns as Return
// would. Turning a page by hand takes over: the voice then reads what is on
// the page the player chose and stops turning pages for that terminal. The
// voice never leaves a terminal by itself. It can be turned off in settings
// (menus.js), and then terminals are read by hand as before.
//
// Scrambled text (Infinity's ^codes, runs of hex) and paragraphs of machine
// garbage aren't read as words: a garbled burst of the voice plays for each
// (tools/terminal-voice/garble.py), or radio static if GARBLE says so. The
// rules match scrambled() and machine() in tools/terminal-voice/terminals.py.
(function () {
  const FOLDERS = { marathon: 'm1', marathon2: 'm2', infinity: 'inf' };
  const PAUSE_BETWEEN = 500;  // ms between paragraphs
  const GARBLE = 'glitch';     // or 'static': what scrambled text sounds like
  const GARBLES = 12;          // clips of each in voice/garble/
  const MOST_GARBLES = 4;      // a long run of garbage plays no more than this
  const game = window.marathonGames && window.marathonGames.id;
  const base = `voice/${FOLDERS[game] || ''}/`;
  const garbleBase = `voice/garble/${GARBLE}/`;

  let enabled = true;
  let paused = false;
  let index = null;       // the game's clips: { key: seconds }
  let loading = null;
  const audio = new Audio();
  audio.preload = 'auto';

  // What is on screen, and what the voice is doing with it.
  let group = '';          // the whole text group
  let paras = [];          // [{ key, start, end }] in the group
  let page = [0, 0];       // shown part of the group
  let more = false;        // another group to read follows
  let at = -1;             // paragraph being read
  let byHand = false;      // the player turned a page: no more turning by voice
  let expected = null;     // a page turn the voice asked for
  let timer = 0;

  // The same key as tools/terminal-voice/terminals.py.
  function key(text) {
    let h = 0x811c9dc5;
    for (const c of text.toLowerCase().replace(/[^a-z0-9]/g, '')) {
      h = Math.imul(h ^ c.charCodeAt(0), 0x01000193) >>> 0;
    }
    return h.toString(16).padStart(8, '0');
  }

  const strip = (w) => w.replace(/^[.,;:!?()[\]"']+|[.,;:!?()[\]"']+$/g, '');
  function scrambled(word) {
    const w = strip(word);
    return word.startsWith('^') || /^[0-9A-Fa-f]{12,}$/.test(w) ||
      (/^[0-9A-F]{6,}$/.test(w) && /\d/.test(w) && /[A-F]/.test(w));
  }
  function machine(word) {
    return scrambled(word) || /[{}=\\|$_#@]/.test(word) || /^[0-9A-F]{4}$/.test(word.replace(/^[",]+|[",]+$/g, '')) ||
      (/\d/.test(word) && /[A-Za-z]/.test(word) && word.length > 8);
  }
  // How many garbled bursts a paragraph gets: one per word that is
  // scrambled or broken up by runs of symbols, or, for a paragraph that is
  // mostly machine garbage, one per line.
  function garbles(body) {
    const words = body.split(/\s+/).filter(Boolean);
    let n = words.filter((w) => scrambled(w) || /[~`#@%^&*$|{}\\]{2,}/.test(w)).length;
    if (words.length && words.filter(machine).length > words.length / 2) {
      n = body.split(/[\r\n\0]/).filter((l) => l.trim()).length;
    }
    return Math.min(n, MOST_GARBLES);
  }

  // Paragraphs end at blank lines; style codes never reach this text.
  function split(text) {
    const out = [];
    const re = /[\r\n\0][ \t]*[\r\n\0]+/g;
    let start = 0, m;
    const add = (end) => {
      const body = text.slice(start, end);
      if (/[A-Za-z]{2}/.test(body)) out.push({ key: key(body.trim()), start, end, garbles: garbles(body) });
    };
    while ((m = re.exec(text))) { add(m.index); start = m.index + m[0].length; }
    add(text.length);
    return out;
  }

  function load() {
    if (!loading) {
      loading = fetch(base + 'index.json')
        .then((r) => (r.ok ? r.json() : {}))
        .catch(() => ({}))
        .then((clips) => { index = clips; });
    }
    return loading;
  }

  function stop() {
    clearTimeout(timer);
    queue = [];
    audio.pause();
    at = -1;
  }

  function turn() {
    if (byHand || !enabled || !index || !Object.keys(index).length || !window.Module || !Module._marathon_terminal_turn) return;
    // The next page starts where this one ends, or at 0 in the next group.
    expected = page[1] < group.length ? page[1] : 0;
    Module._marathon_terminal_turn(1);
  }

  // Reads paragraph i, or the next one with something to hear: its clip,
  // then a garbled burst for each scrambled word in it.
  let queue = [];
  function sounds(p) {
    if (!Object.keys(index).length) return [];   // this game isn't recorded yet
    const q = index[p.key] ? [base + p.key + '.m4a'] : [];
    // 0 seconds marks a paragraph with nothing readable in it.
    const n = index[p.key] === 0 ? Math.max(p.garbles, 2) : p.garbles;
    for (let j = 0; j < n; j++) q.push(garbleBase + (parseInt(p.key, 16) + j) % GARBLES + '.m4a');
    return q;
  }
  function read(i) {
    clearTimeout(timer);
    while (i < paras.length && !sounds(paras[i]).length) i++;
    at = i;
    if (i >= paras.length) {
      // The group is read out: go on to the next one only if it is more text.
      if (more) timer = setTimeout(turn, PAUSE_BETWEEN);
      return;
    }
    if (paras[i].start >= page[1]) { turn(); return; }   // read on the next page
    queue = sounds(paras[i]);
    next();
  }
  function next() {
    audio.src = queue.shift();
    if (!paused) audio.play().catch(() => {});
  }

  // Phones let an element make sound by itself only once it has played during
  // a touch or key press, and a terminal opens a moment after one. So the
  // first press of all plays a silent clip on it.
  const SILENCE = 'data:audio/wav;base64,UklGRiUAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQEAAACAAA==';
  const PRESSES = ['touchend', 'click', 'keydown'];
  function unlock() {
    if (!audio.src) audio.src = SILENCE;
    else if (audio.src !== SILENCE) { locked(false); return; }   // already reading
    audio.play().then(() => locked(false)).catch(() => {});      // or on the next press
  }
  function locked(on) {
    for (const press of PRESSES) window[on ? 'addEventListener' : 'removeEventListener'](press, unlock, true);
  }
  locked(true);

  audio.addEventListener('ended', () => {
    if (audio.src === SILENCE) return;
    if (queue.length) next();
    else timer = setTimeout(() => read(at + 1), PAUSE_BETWEEN);
  });

  // A long paragraph runs onto the next page: turn when the voice gets there.
  audio.addEventListener('timeupdate', () => {
    const p = paras[at];
    if (!p || byHand || !audio.duration || expected !== null || !audio.src.includes(p.key)) return;
    const reached = p.start + (p.end - p.start) * (audio.currentTime / audio.duration);
    if (reached >= page[1] && page[1] < group.length) turn();
  });

  function shown(text, start, end, nextIsText) {
    if (start < 0) { group = ''; paras = []; byHand = false; expected = null; stop(); return; }
    const newGroup = text !== group;
    const asked = expected !== null && start === expected;
    expected = null;
    page = [start, end]; more = nextIsText;
    if (newGroup) {
      // A new group the voice didn't ask for, in a terminal already open, was
      // the player's turn: it takes over for the rest of this terminal.
      // Leaving a page with nothing to read (the logon, which the game turns
      // by itself) isn't taking over.
      if (!asked && index && paras.some((p) => sounds(p).length)) byHand = true;
      group = text;
      paras = split(text);
      stop();
      // Nothing happens in a game with no recordings: no sound, no page turns.
      if (enabled) load().then(() => { if (group === text && Object.keys(index).length) read(firstOnPage()); });
      return;
    }
    if (asked || !enabled || !index || !Object.keys(index).length) {
      // The voice turned the page: keep reading where it is.
      if (asked && at >= 0 && audio.paused && !paused) read(at);
      return;
    }
    // The player turned the page: read what is on it, and turn no more.
    byHand = true;
    const p = paras[at];
    if (!p || p.end <= start || p.start >= end) { stop(); read(firstOnPage()); }
    else if (audio.paused && !paused) read(at);   // it was waiting for this page
  }

  function firstOnPage() {
    const i = paras.findIndex((p) => p.end > page[0]);
    return i < 0 ? paras.length : i;
  }

  window.marathonVoice = {
    page: shown,
    // Whether this game has any recordings: the setting only shows then.
    recorded: () => load().then(() => Object.keys(index).length > 0),
    // The pause menu stops the voice; it reads on when the game goes on.
    paused(on) {
      paused = on;
      if (on) audio.pause();
      else if (at >= 0 && at < paras.length && audio.src && !audio.ended) audio.play().catch(() => {});
    },
    setEnabled(on) {
      enabled = on;
      if (!on) stop();
    },
  };
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) audio.pause();
    else window.marathonVoice.paused(paused);
  });
})();
