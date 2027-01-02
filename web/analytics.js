// Counts visits and games started with Umami, Alex's own analytics server
// (https://analytics.homecloud.one), to see which posts about the game brought
// people in. It sets no cookies. A post's link names where it was posted
// (utm_source) and games.js carries that on to the game's address, so a start
// is counted for the post too. The script tag is in shell.html; with it
// missing or blocked, this does nothing.
(function () {
  const params = new URLSearchParams(location.search);

  // Dance Party Games puts who is playing in the address. That isn't sent.
  function withoutPlayer(address) {
    if (!address) return address;
    const url = new URL(address, location.href);
    for (const name of [...url.searchParams.keys()]) if (name.startsWith('dpg')) url.searchParams.delete(name);
    return url.href;
  }

  // Umami calls this with everything it is about to send (data-before-send).
  window.marathonBeforeSend = (type, payload) =>
    ({ ...payload, url: withoutPlayer(payload.url), referrer: withoutPlayer(payload.referrer) });

  window.marathonCountPlay = (game) => {
    if (!window.umami) return;
    const source = params.get('utm_source') || (params.has('dpg') ? 'dancepartygames' : 'none');
    window.umami.track('play', { game, source: source.slice(0, 50) });
  };
})();
