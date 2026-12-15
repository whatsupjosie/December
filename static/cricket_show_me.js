/* Show me and Take me there: your Cricket points at the control a manual entry names, or takes you to it.

   The places come from the manual itself (GET /api/cricket/place?title=...), read by modules/manual_map.py from
   USER_MANUAL.md, main.py and the world map. Nothing here is written by hand about where things are.

   Show me lights up the control on the page you are on. Take me there opens the page the entry names (with
   ?show=<control> so the control lights up when it loads), or, on the walking page, walks you to the room the entry
   names. Take me there never opens a door you could not open yourself, and does nothing while you are frozen or in a
   time-out. A personal Cricket may open menus and show controls; it never changes a setting or runs equipment
   (the user, Sept 22, kept in the Cricket plan, section 5). Lighting a control up does not press it.

   Built by Claude Opus 5.5, 2026-12-13. */
(function () {
  'use strict';
  const LIT_MS = 7000;
  let lit = null;

  function plain(s) { return String(s || '').replace(/\s+/g, ' ').trim().toLowerCase(); }

  function textOf(el) {
    return plain(el.getAttribute('aria-label') || el.textContent || el.value || el.getAttribute('title') || '');
  }

  function visible(el) {
    if (!el.isConnected) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
  }

  // The control whose own words are the label: exact first, then one that starts with it. Buttons and links before
  // headings, so "People here" finds the button, not a heading that happens to say the same.
  function find(label) {
    // A path such as "Jeremy → Cases": the last step if it is already on screen (the panel is open), otherwise the
    // nearest step before it that is, so the person sees where to press first (2026-12-15).
    const steps = String(label || '').split('→').map(s => s.trim()).filter(Boolean);
    if (steps.length > 1) {
      for (let i = steps.length - 1; i >= 0; i -= 1) {
        const step = find(steps[i]);
        if (step) return step;
      }
      return null;
    }
    const want = plain(label);
    if (!want) return null;
    const groups = ['button, [role="button"], a, summary, input[type="button"], input[type="submit"], select',
                    'label, legend, [aria-label], [title]', 'h1, h2, h3, h4, h5, h6, b, strong'];
    for (const exact of [true, false]) {
      for (const selector of groups) {
        for (const el of document.querySelectorAll(selector)) {
          if (el.closest('[data-cricket-show-skip]')) continue;
          const t = textOf(el);
          if ((exact ? t === want : t.startsWith(want) && t.length <= want.length + 24) && visible(el)) return el;
        }
      }
    }
    return null;
  }

  function unlight() {
    if (!lit) return;
    lit.el.style.outline = lit.outline; lit.el.style.outlineOffset = lit.offset;
    lit.tag.remove(); clearTimeout(lit.timer); lit = null;
  }

  function light(el, label) {
    unlight();
    const tag = document.createElement('div');
    tag.setAttribute('role', 'status');
    tag.dataset.cricketShowSkip = '1';
    tag.textContent = 'Here: ' + label;
    Object.assign(tag.style, { position: 'fixed', zIndex: 2147483000, background: '#2a6b3a', color: '#fff',
      font: '600 13px system-ui,sans-serif', padding: '4px 8px', borderRadius: '6px', pointerEvents: 'none' });
    lit = { el, tag, outline: el.style.outline, offset: el.style.outlineOffset, timer: 0 };
    el.style.outline = '3px solid #6ee38a'; el.style.outlineOffset = '3px';
    el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'smooth' });
    document.body.appendChild(tag);
    const place = () => {
      if (!lit) return;
      const r = el.getBoundingClientRect();
      tag.style.left = Math.max(4, Math.min(innerWidth - tag.offsetWidth - 4, r.left)) + 'px';
      tag.style.top = Math.max(4, r.top - tag.offsetHeight - 8) + 'px';
    };
    place(); setTimeout(place, 400);
    lit.timer = setTimeout(unlight, LIT_MS);
  }

  // Show the first control of the entry that is on this page. Returns the label shown, or '' if none is here.
  function show(controls) {
    for (const c of controls || []) {
      const label = typeof c === 'string' ? c : c.label;
      const el = find(label);
      if (el) { light(el, label); return label; }
    }
    return '';
  }

  async function place(title) {
    const res = await fetch('/api/cricket/place?title=' + encodeURIComponent(title), { cache: 'no-store' });
    if (!res.ok) return null;
    return res.json();
  }

  function here(page) {
    if (!page) return true;
    const path = location.pathname.replace(/\/+$/, '') || '/';
    return path === page || (page === '/walk' && path === '/world-walk') || (page === '/world-walk' && path === '/walk');
  }

  // Take me there. Returns words for the Cricket panel to show.
  function go(p) {
    if (!p) return 'I could not find that place in the manual.';
    // Your Cricket can go only where you can (the user, 2026-12-13: a Cricket has its user's permissions).
    if (p.room && p.door === 'knock') return 'That room\'s door is shut to you right now. You can knock when you get there.';
    if (p.room && p.door === 'closed') return 'That room is closed to you right now, so I won\'t take you in.';
    const walk = window.PubCastWalk;
    if (p.room && walk && typeof walk.takeMeTo === 'function' && here('/walk')) {
      const said = walk.takeMeTo(p.room);
      if (said) return said;                                    // a locked door, a frozen guest: it says why
      setTimeout(() => show(p.controls), 900);
      return 'On my way to ' + (p.room_name || 'there') + '.';
    }
    if (p.page && !here(p.page)) {
      const first = (p.controls || [])[0];
      const url = new URL(p.page, location.href);
      if (first) url.searchParams.set('show', typeof first === 'string' ? first : first.label);
      location.assign(url.pathname + url.search);
      return 'Opening it.';
    }
    return show(p.controls) ? 'It\'s lit up for you.' : 'You\'re already here. I couldn\'t spot it on screen; it may be inside a menu that\'s closed.';
  }

  // A page opened by Take me there lights its control once it has drawn.
  function fromAddress() {
    const label = new URLSearchParams(location.search).get('show');
    if (!label || label.length > 80) return;
    let tries = 0;
    const attempt = () => { if (!show([label]) && ++tries < 10) setTimeout(attempt, 500); };
    setTimeout(attempt, 300);
  }

  window.PubCastShowMe = { find, show, place, go, here, unlight };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fromAddress); else fromAddress();
})();
