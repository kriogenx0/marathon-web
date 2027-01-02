// The page's own menus over the game: the pause screen, settings, the list of
// controls, and on touch screens the level and saved-game lists, whose engine
// versions are too small for a finger. A game controller works them all.
//
// shell.html sets them up with marathonMenus(page), where page has:
//   call(name, ...args)   calls an engine export (web/page.cpp, Input/mouse_sdl.cpp)
//   kept                  storage like localStorage, the player's own on the hub
//   touch()               whether the player uses the touch controls
//   resume()              goes back to the game, from a click if possible
(function () {
  // What the player uses, for hints: web_input_device() in page.h.
  const KEYS = 0, TOUCH = 1, XBOX = 2, PLAYSTATION = 3, NINTENDO = 4;
  const PADS = {
    [XBOX]: { name: 'Xbox controller', a: 'A', b: 'B', x: 'X', lb: 'LB', rb: 'RB', lt: 'LT', rt: 'RT', start: 'Menu' },
    [PLAYSTATION]: { name: 'PlayStation controller', a: 'Cross', b: 'Circle', x: 'Square', lb: 'L1', rb: 'R1', lt: 'L2', rt: 'R2', start: 'Options' },
    [NINTENDO]: { name: 'Nintendo controller', a: 'B', b: 'A', x: 'Y', lb: 'L', rb: 'R', lt: 'ZL', rt: 'ZR', start: '+' },
  };
  // Mapped as the browser's "standard" layout, whose buttons go by place.
  function padKind(pad) {
    if (/054c|sony|playstation|dualshock|dualsense/i.test(pad.id)) return PLAYSTATION;
    if (/057e|nintendo|switch|joy-con/i.test(pad.id)) return NINTENDO;
    return XBOX;
  }

  const QUICK_LOOKS = 8;
  // The engine's settings by number (marathon_get_setting in page.cpp), and
  // two that the page keeps.
  const SETTINGS = [
    { id: 0, label: 'Sound volume', max: 20 },
    { id: 1, label: 'Music volume', max: 40 },
    { id: 2, label: 'Brightness', max: 7 },
    { id: 4, label: 'Look speed', min: 25, max: 400, step: 25, unit: '%' },
    { id: 7, label: 'Field of view', min: 70, max: 110, step: 5, unit: '°' },
    { id: 5, label: 'Invert up and down' , toggle: true },
    { id: QUICK_LOOKS, label: 'Quick looks left and right', toggle: true },
    { id: 3, label: 'Frames a second', choices: [[30, '30'], [60, '60'], [120, '120'], [0, 'No limit']] },
    { id: 6, label: 'Difficulty of new games',
      choices: [[0, 'Kindergarten'], [1, 'Easy'], [2, 'Normal'], [3, 'Major Damage'], [4, 'Total Carnage']] },
    { option: 'flashing', label: 'Reduce screen flashes', toggle: true },
    { option: 'captions', label: 'Captions for the crew', toggle: true },
    { option: 'voice', label: 'Read terminals aloud', toggle: true },
  ];

  const QUICK_LOOK = 'Quick look left, right';   // listed once turned on
  const KEY_CONTROLS = [
    ['Turn and aim', 'Mouse'], ['Move, sidestep', '[W] [S], [A] [D]'], ['Fire', 'Left click or [Space]'],
    ['Second trigger', 'Right click or [Shift]'], ['Use switches, doors', '[Tab]'],
    ['Change weapon', 'Mouse wheel or [R] [F]'], ['Run', 'Hold [Ctrl]'], [QUICK_LOOK, '[Q] [E]'],
    ['Turn, look with keys', 'Arrow keys'], ['Recenter view', '[V]'], ['Map, zoom', '[M], [=] [-]'],
    ['Inventory', '[[] []]'], ['Pause', '[Esc]'],
  ];
  const TOUCH_CONTROLS = [
    ['Walk, sidestep', 'Drag on the left half'], ['Run', 'Drag to the edge of the stick'],
    ['Turn, look', 'Drag on the right half'], ['Aim while firing', 'Slide the thumb on a fire button'],
    ['Fire', 'Large button'], ['Second trigger', 'Lightning button'], ['Use switches, doors', 'Hand button'],
    ['Change weapon', 'Gun buttons'], ['Map', 'Map button, top right'],
    ['Read a terminal', 'Tap for the next page'], ['Pause', 'Menu button, top right'],
  ];
  const padControls = (p) => [
    ['Move, sidestep', 'Left stick'], ['Turn, look', 'Right stick'], ['Fire', p.rt], ['Second trigger', p.lt],
    ['Use switches, doors', p.a], ['Change weapon', `${p.lb}, ${p.rb}`], ['Run', 'Press the left stick'],
    ['Recenter view', 'Press the right stick'], [QUICK_LOOK, 'D-pad left, right'], ['Map', p.x],
    ['Read a terminal', `${p.a} next, D-pad scrolls, ${p.b} closes`], ['Pause', p.start],
  ];

  window.marathonMenus = (page) => {
    const $ = (id) => document.getElementById(id);
    const pause = $('pause'), sheet = $('sheet'), body = $('sheet-body'), title = $('sheet-title');
    let device = page.touch() ? TOUCH : KEYS;
    Object.defineProperty(window, 'marathonInputDevice', { get: () => device });

    function el(tag, props, ...children) {
      const node = Object.assign(document.createElement(tag), props);
      node.append(...children);
      return node;
    }
    const button = (text, onclick, note) => {
      const b = el('button', { type: 'button', onclick }, text);
      if (note) b.append(' ', el('span', { className: 'note' }, note));
      return b;
    };

    // One sheet over the pause screen or the main menu; closing it goes back.
    let opener = null, redraw = null;
    function openSheet(name, draw) {
      if (sheet.hidden) opener = document.activeElement;
      redraw = draw;
      title.textContent = name;
      body.replaceChildren();
      draw();
      sheet.hidden = false;
      sheet.querySelector('.panel').scrollTop = 0;
      (body.querySelector('button, input, select') || $('sheet-back')).focus({ preventScroll: true });
    }
    function closeSheet() {
      if (sheet.hidden) return;
      sheet.hidden = true;
      redraw = null;
      if (opener && opener.isConnected) opener.focus({ preventScroll: true });
    }
    $('sheet-back').onclick = closeSheet;

    /* Settings */

    const OPTION = 'marathon.option.';
    const defaults = { flashing: matchMedia('(prefers-reduced-motion: reduce)').matches, captions: false, voice: true };
    function option(name) {
      let saved = null;
      try { saved = page.kept.getItem(OPTION + name); } catch {}
      return saved === null ? defaults[name] : saved === '1';
    }
    function setOption(name, on) {
      try { page.kept.setItem(OPTION + name, on ? '1' : '0'); } catch {}
      applyOptions();
    }
    function applyOptions() {
      page.call('marathon_reduce_flashing', option('flashing') ? 1 : 0);
      if (!option('captions')) $('captions').replaceChildren();
      if (window.marathonVoice) window.marathonVoice.setEnabled(option('voice'));
    }

    function settingRow(s) {
      const get = () => s.option ? Number(option(s.option)) : page.call('marathon_get_setting', s.id);
      const set = (value) => s.option ? setOption(s.option, !!value) : page.call('marathon_set_setting', s.id, value);
      const value = get();
      let input;
      const shown = el('span', { className: 'value' });
      if (s.toggle) {
        input = el('input', { type: 'checkbox', checked: !!value });
        input.onchange = () => set(input.checked ? 1 : 0);
      } else if (s.choices) {
        input = el('select', {}, ...s.choices.map(([v, text]) => el('option', { value: v }, text)));
        input.value = value;
        input.onchange = () => set(Number(input.value));
      } else {
        input = el('input', { type: 'range', min: s.min || 0, max: s.max, step: s.step || 1, value });
        const show = () => {
          const v = Number(input.value);
          shown.textContent = s.unit ? v + s.unit : Math.round(100 * v / s.max) + '%';
          input.setAttribute('aria-valuetext', shown.textContent);
        };
        show();
        input.oninput = () => { show(); set(Number(input.value)); };
      }
      return el('label', { className: 'setting' }, el('span', { className: 'name' }, s.label), input, shown);
    }

    // The engine's own dialogs hold the rest; closing one returns to the pause
    // screen or the main menu.
    function engineDialog(run) {
      return () => { sheet.hidden = true; redraw = null; run(); };
    }
    let voiced = false;   // this game's terminals have recordings to play
    function openSettings() {
      const paused = !pause.hidden;
      if (!voiced && window.marathonVoice) {
        window.marathonVoice.recorded().then((any) => {
          if (!any || voiced) return;
          voiced = true;
          if (sheet.hidden || title.textContent !== 'SETTINGS') return;
          const row = settingRow(SETTINGS.find((s) => s.option === 'voice')), more = body.querySelector('.more');
          if (more) more.before(row); else body.append(row);
        });
      }
      openSheet('SETTINGS', () => {
        body.append(...SETTINGS.filter((s) => (s.option !== 'voice' || voiced) && (s.id !== QUICK_LOOKS || device !== TOUCH)).map(settingRow));
        const more = el('div', { className: 'more' });
        if (!paused) {
          more.append(button('MORE PREFERENCES', engineDialog(() => page.call('marathon_menu_command', 5))));
        } else if (!page.touch()) {
          more.append(button('GRAPHICS', engineDialog(() => page.call('marathon_pause_command', 2))),
            button('SOUND', engineDialog(() => page.call('marathon_pause_command', 4))),
            button('KEYS AND BUTTONS', engineDialog(() => page.call('marathon_pause_command', 3))));
        }
        if (more.children.length) body.append(more);
      });
    }

    /* Controls, for what the player is using */

    function controlList(rows) {
      const list = el('dl', { className: 'controls' });
      for (const [what, how] of rows) {
        const dd = el('dd');
        // [K] is a key.
        for (const part of how.split(/(\[.\]|\[[A-Z][a-z]+\])/)) {
          const key = /^\[(.+)\]$/.exec(part);
          dd.append(key ? el('kbd', {}, key[1]) : part);
        }
        list.append(el('dt', {}, what), dd);
      }
      return list;
    }
    function openControls() {
      openSheet('CONTROLS', () => {
        const pad = PADS[device], quickLooks = page.call('marathon_get_setting', QUICK_LOOKS);
        const rows = pad ? padControls(pad) : device === TOUCH ? TOUCH_CONTROLS : KEY_CONTROLS;
        body.append(el('p', { className: 'device' }, pad ? pad.name : device === TOUCH ? 'Touch screen' : 'Mouse and keyboard'),
          controlList(rows.filter(([what]) => what !== QUICK_LOOK || quickLooks)));
        if (device !== TOUCH && !pause.hidden)
          body.append(el('div', { className: 'more' },
            button('CHANGE CONTROLS', engineDialog(() => page.call('marathon_pause_command', 3)))));
      });
    }

    function setDevice(now) {
      if (now === device) return;
      device = now;
      if (!sheet.hidden && title.textContent === 'CONTROLS' && redraw) { body.replaceChildren(); redraw(); }
    }

    /* Lists for touch screens */

    const list = (name) => JSON.parse(UTF8ToString(page.call(name)));
    function openLevels() {
      openSheet('CHOOSE LEVEL', () => {
        body.append(...list('marathon_levels').map(({ number, name }) => button(name, () => {
          closeSheet();
          page.call('marathon_choose_level', number);
          page.call('marathon_menu_command', 20);
        })));
      });
    }
    function openSaves() {
      openSheet('LOAD GAME', () => {
        const saves = list('marathon_saved_games').sort((a, b) => b.time - a.time);
        if (!saves.length) body.append(el('p', { className: 'device' }, 'No saved games yet. Use a save terminal in the game to make one.'));
        body.append(...saves.map((save) => button(save.name, () => {
          closeSheet();
          page.call('marathon_load_saved_game', save.index);
        }, new Date(save.time * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }))));
      });
    }

    /* The pause screen */

    const resumeButton = $('resume');
    resumeButton.onclick = () => page.resume();
    $('pause-settings').onclick = openSettings;
    $('pause-controls').onclick = openControls;
    $('pause-exit').onclick = () => page.call('marathon_pause_command', 5);
    // A click beside the panel resumes, as clicking the game always has. Not a
    // tap: that is too easy to do by accident.
    pause.addEventListener('click', (e) => { if (e.target === pause && !page.touch()) page.resume(); });

    function showPause(show) {
      if (pause.hidden === !show) return;
      pause.hidden = !show;
      if (window.marathonVoice) window.marathonVoice.paused(show);
      if (show) resumeButton.focus({ preventScroll: true });
      else { sheet.hidden = true; redraw = null; $('canvas').focus({ preventScroll: true }); }
    }

    // Keys stay with the menus. Only as they go down: the engine has to hear
    // that a key held when the game was paused is up again.
    const LAYERS = [sheet, pause, $('mainmenu'), $('overlay')];
    const usable = (layer) => [...layer.querySelectorAll('button, input, select, a[href]')]
      .filter((n) => !n.disabled && n.getClientRects().length);
    function step(layer, by) {
      const all = usable(layer);
      const i = all.indexOf(document.activeElement);
      all[i < 0 ? 0 : (i + by + all.length) % all.length]?.focus();
    }
    for (const layer of [sheet, pause]) {
      layer.addEventListener('keydown', (e) => {
        e.stopPropagation();
        if (e.key === 'Escape') {
          e.preventDefault();
          if (e.repeat) return;
          if (layer === sheet) closeSheet(); else page.resume();
        } else if (e.key === 'Tab') {   // keeps to the menu
          e.preventDefault();
          step(layer, e.shiftKey ? -1 : 1);
        } else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && !/^(INPUT|SELECT)$/.test(e.target.tagName)) {
          e.preventDefault();
          step(layer, e.key === 'ArrowDown' ? 1 : -1);
        }
      });
    }

    /* Game controllers */

    // Changes the value of the focused setting; false if it isn't one.
    function nudge(by) {
      const n = document.activeElement;
      if (n.type === 'range') { by > 0 ? n.stepUp() : n.stepDown(); n.dispatchEvent(new Event('input')); return true; }
      if (n.tagName === 'SELECT') {
        n.selectedIndex = Math.max(0, Math.min(n.options.length - 1, n.selectedIndex + by));
        n.dispatchEvent(new Event('change'));
        return true;
      }
      return false;
    }
    function padPress(name, layer) {
      if (name === 'up' || name === 'down') step(layer, name === 'up' ? -1 : 1);
      else if (name === 'left' || name === 'right') { if (!nudge(name === 'left' ? -1 : 1)) step(layer, name === 'left' ? -1 : 1); }
      else if (name === 'a') (usable(layer).includes(document.activeElement) ? document.activeElement : usable(layer)[0])?.click();
      else if (name === 'b') { if (layer === sheet) closeSheet(); else if (layer === pause) page.resume(); }
      else if (name === 'start' && !pause.hidden) page.resume();
    }
    const DIRECTIONS = ['up', 'down', 'left', 'right'];
    const held = new Set(), begun = new Set();   // begun: pressed in the menu now open
    let lastLayer = null, repeatAt = 0, polling = false;
    function poll() {
      const pads = [...navigator.getGamepads()].filter((p) => p && p.connected);
      if (!pads.length) { polling = false; return; }
      requestAnimationFrame(poll);
      const now = new Set();
      for (const p of pads) {
        const down = (i) => !!p.buttons[i]?.pressed;
        const x = p.axes[0] || 0, y = p.axes[1] || 0;
        if (down(12) || y < -0.6) now.add('up');
        if (down(13) || y > 0.6) now.add('down');
        if (down(14) || x < -0.6) now.add('left');
        if (down(15) || x > 0.6) now.add('right');
        if (down(0)) now.add('a');
        if (down(1)) now.add('b');
        if (down(9)) now.add('start');
        if (p.buttons.some((b) => b.pressed) || p.axes.some((a) => Math.abs(a) > 0.6)) setDevice(padKind(p));
      }
      const layer = LAYERS.find((l) => !l.hidden) || null;
      const time = performance.now();
      // A button already down when a menu opens, such as the one that opened
      // it, doesn't press anything there. Buttons work as they come up: the
      // engine hears them too, and one still down as the game resumed would
      // pause it again.
      if (layer !== lastLayer) begun.clear();
      else if (layer) {
        for (const name of now) {
          const fresh = !held.has(name);
          if (!DIRECTIONS.includes(name)) { if (fresh) begun.add(name); continue; }
          if (!fresh && time < repeatAt) continue;
          repeatAt = time + (fresh ? 400 : 120);
          padPress(name, layer);
        }
        for (const name of [...begun]) {
          if (now.has(name)) continue;
          begun.delete(name);
          padPress(name, layer);
        }
      }
      lastLayer = layer;
      held.clear();
      for (const name of now) held.add(name);
    }
    const startPolling = () => { if (!polling) { polling = true; poll(); } };
    window.addEventListener('gamepadconnected', startPolling);
    window.addEventListener('keydown', () => setDevice(KEYS), true);
    window.addEventListener('pointerdown', (e) => setDevice(e.pointerType === 'mouse' ? KEYS : TOUCH), true);

    /* Captions, from the engine (web_caption in page.cpp) */

    window.marathonCaption = (text) => {
      if (!option('captions')) return;
      const box = $('captions');
      const same = [...box.children].find((n) => n.textContent === text);
      if (same) same.remove();
      const line = el('div', {}, text);
      box.append(line);
      while (box.children.length > 3) box.firstChild.remove();
      setTimeout(() => line.remove(), 4000);
    };

    return { showPause, openSettings, openLevels, openSaves, applyOptions };
  };
})();
