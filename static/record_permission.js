/* Who may record on their own device, asked of PubCast before any studio page records (modules/positions.py,
 * may_record; route GET /api/positions/recording).
 *
 * Josie, 2026-12-13: "Guests should not be able to record unless the host lifts that ban. Because the recording is for
 * somebody's project ... So unless they say everybody and anybody can record and tape whatever the hell they want,
 * yeah, guests should be blocked from recording."
 *
 * check(room)        -> Promise<{allowed, reason}>. Anything but a clear yes from the server is a no.
 * watch(room, stop)  -> a function that ends the watch. While a recording runs, PubCast is asked again every few
 *                       seconds; if the host puts the ban back, stop(reason) is called once and the page ends the take
 *                       (what was already recorded while it was allowed is kept).
 *
 * This only governs PubCast's own record buttons. It cannot reach a screen recorder or camera outside PubCast.
 */
(function (global) {
  'use strict';
  const EVERY_MS = 5000;
  const NO_ANSWER = 'PubCast could not say whether you may record here, so recording stays off.';

  async function check(room) {
    let res, body = null;
    try {
      res = await global.fetch('/api/positions/recording?room=' + encodeURIComponent(String(room || '')),
                               { cache: 'no-store', credentials: 'same-origin' });
    } catch (_) { return { allowed: false, reason: NO_ANSWER }; }
    try { body = await res.json(); } catch (_) { body = null; }
    if (res.status === 401 || res.status === 403) {
      const said = body && typeof body.detail === 'string' ? body.detail : '';
      return { allowed: false, answered: true, reason: said === 'Sign in first.' ? 'Sign in to record.' : (said || 'You can’t record here.') };
    }
    if (!res.ok || !body || body.allowed !== true) {
      return { allowed: false, answered: !!(res.ok && body), reason: (body && typeof body.reason === 'string' && body.reason) || NO_ANSWER };
    }
    return { allowed: true, answered: true, reason: '' };
  }

  function watch(room, stop) {
    let ended = false, timer = 0;
    const tick = async () => {
      if (ended) return;
      const now = await check(room);
      if (ended) return;
      // Only a clear no from PubCast ends a take; a page that briefly can't reach the server keeps recording.
      if (!now.allowed && now.answered) { ended = true; try { stop(now.reason); } catch (_) {} return; }
      timer = setTimeout(tick, EVERY_MS);
    };
    timer = setTimeout(tick, EVERY_MS);
    return () => { ended = true; clearTimeout(timer); };
  }

  global.PubCastRecordPermission = Object.freeze({ check, watch, EVERY_MS });
})(typeof window !== 'undefined' ? window : globalThis);
