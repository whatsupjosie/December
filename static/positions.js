/* The owner's page for sessions and positions, and the security log (modules/positions_routes.py).
 * The server decides what each signed-in person may see or do. Words are only ever shown with textContent.
 */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const el = (tag, props, ...kids) => { const n = document.createElement(tag); Object.assign(n, props || {}); n.append(...kids); return n; };
  const say = text => { $('status').textContent = text; };
  let data = null, rooms = [];

  async function call(method, path, body) {
    const res = await fetch(path, { method, cache: 'no-store', headers: body ? { 'Content-Type': 'application/json' } : {},
                                    body: body ? JSON.stringify(body) : undefined });
    let out = null;
    try { out = await res.json(); } catch (_) { out = null; }
    if (!res.ok) throw new Error((out && typeof out.detail === 'string' && out.detail) || `The studio answered ${res.status}.`);
    return out;
  }
  async function act(method, path, body, done) {
    try {
      const out = await call(method, path, body);
      await load();
      say(out?.cricket_cleanup === 'pending' ? `${done} Cricket housekeeping will retry when PubCast restarts.` : done);
      return true;
    }
    catch (error) { say(`Not done: ${error.message}`); return false; }
  }
  const nameOf = user => ((data.people || []).find(p => p.user.toLowerCase() === String(user).toLowerCase()) || {}).name || user;
  const positionName = id => ((data.positions || []).find(p => p.id === id) || {}).name || id;
  const option = (value, text) => el('option', { value, textContent: text });
  const check = (name, value, text) => el('label', {}, el('input', { type: 'checkbox', name, value }), document.createTextNode(text));
  const ticked = (root, name) => [...root.querySelectorAll(`input[name="${name}"]:checked`)].map(i => i.value);
  const others = () => data.people.filter(p => p.role !== 'owner');
  const plus = extras => (extras && extras.length ? ` · also: ${extras.map(k => data.authorities[k] || k).join(', ')}` : '');
  const fits = (position, session) => !['director', 'host'].includes(position) || position === session.lead;

  function giveForm(session) {
    const who = el('select', { name: 'user' }, ...others().map(p => option(p.user, `${p.name} (${p.user})`)));
    who.setAttribute('aria-label', `Person for ${session.name}`);
    const position = el('select', { name: 'position' }, ...data.positions.filter(p => fits(p.id, session)).map(p => option(p.id, p.name)));
    position.setAttribute('aria-label', `Position in ${session.name}`);
    const extras = el('details', {}, el('summary', { textContent: 'Also give them…' }),
      el('div', { className: 'checks' }, ...Object.entries(data.authorities).map(([key, text]) => check('extra', key, text))));
    const give = el('button', { type: 'button', textContent: 'Give position', disabled: !others().length });
    give.addEventListener('click', () => act('POST', `/api/positions/sessions/${session.id}/grants`,
      { user: who.value, position: position.value, extras: ticked(extras, 'extra') }, 'Position given.'));
    return el('div', { className: 'card give' }, el('div', { className: 'row' }, who, position, give), extras);
  }

  function renderSessions() {
    const open = data.sessions.filter(s => s.closed === null);
    $('sessionList').replaceChildren(...(open.length ? open.map(session => {
      const held = data.holdings.filter(h => h.session_id === session.id);
      const close = el('button', { type: 'button', textContent: 'Close session' });
      close.addEventListener('click', () => act('POST', `/api/positions/sessions/${session.id}/close`, null, 'Session closed.'));
      const rows = held.map(h => {
        const grant = data.assignments.find(a => a.session_id === session.id && a.user.toLowerCase() === h.user.toLowerCase() && a.position === h.position);
        const from = grant || (h.saved && data.saved.find(s => s.user.toLowerCase() === h.user.toLowerCase() && s.position === h.position));
        const row = el('div', { className: 'row' }, el('span', { textContent: `${nameOf(h.user)} · ${positionName(h.position)}${h.saved ? ' · saved' : ''}${plus(from && from.extras)}` }));
        if (grant) {
          const back = el('button', { type: 'button', textContent: 'Take back' });
          back.addEventListener('click', () => act('POST', `/api/positions/grants/${grant.id}/revoke`, null, 'Taken back.'));
          row.append(back);
        }
        return row;
      });
      const rec = el('button', { type: 'button', textContent: session.anyone_records ? 'Stop guests recording' : 'Let everyone record' });
      rec.addEventListener('click', () => act('POST', '/api/positions/recording', { session_id: session.id, anyone: !session.anyone_records },
        session.anyone_records ? 'Guests can’t record in this session now.' : 'Everyone may record in this session now.'));
      const card = el('div', { className: 'card' },
        el('div', { className: 'row' }, el('h3', { textContent: `${session.name} · ${session.kind}` }), close),
        el('div', { className: 'row recording' }, el('span', { className: 'meta', textContent: session.anyone_records
          ? 'Recording: everyone may record, guests included.' : 'Recording: guests can’t record. The host can let everyone.' }), rec),
        el('div', { className: 'meta', textContent: session.rooms.length ? `Rooms: ${session.rooms.map(r => (rooms.find(x => x[0] === r) || [r, r])[1]).join(', ')}` : 'Everywhere' }),
        ...(rows.length ? rows : [el('div', { className: 'meta', textContent: 'Nobody holds a position here, so it is all yours.' })]),
        giveForm(session));
      card.dataset.session = session.name;
      return card;
    }) : [el('div', { className: 'meta', textContent: 'No session is open, so everything comes to you.' })]));
    // The owner's own switch, for anywhere no open session covers.
    const house = el('button', { type: 'button', textContent: data.house_records ? 'Stop guests recording' : 'Let everyone record' });
    house.addEventListener('click', () => act('POST', '/api/positions/recording', { session_id: '', anyone: !data.house_records },
      data.house_records ? 'Guests can’t record where no session is open.' : 'Everyone may record where no session is open.'));
    $('sessionList').append(el('div', { className: 'card', id: 'houseRecording' }, el('div', { className: 'row' },
      el('span', { textContent: data.house_records ? 'Where no session is open, everyone may record, guests included.'
                                                   : 'Where no session is open, guests can’t record.' }), house)));
  }

  function renderSaved() {
    $('savedList').replaceChildren(...(data.saved.length ? data.saved.map(saved => {
      const remove = el('button', { type: 'button', textContent: 'Remove' });
      remove.addEventListener('click', () => act('POST', `/api/positions/saved/${saved.id}/remove`, null, 'Removed.'));
      return el('div', { className: 'row' }, el('span', { textContent: `${nameOf(saved.user)} · ${positionName(saved.position)} · ${saved.sessions[0] === '*' ? 'all my sessions' : saved.sessions.join(', ')}${plus(saved.extras)}` }), remove);
    }) : [el('div', { className: 'meta', textContent: 'Nothing saved.' })]));
    const form = $('savedForm');
    const keep = { user: form.user.value, position: form.position.value, scope: ticked($('savedScope'), 'scope') };
    form.user.replaceChildren(...others().map(p => option(p.user, `${p.name} (${p.user})`)));
    form.position.replaceChildren(...data.positions.map(p => option(p.id, p.name)));
    if (keep.user) form.user.value = keep.user;
    if (keep.position) form.position.value = keep.position;
    const names = [...new Set(data.sessions.map(s => s.name))];
    $('savedScope').replaceChildren(check('scope', '*', 'All my sessions'), ...names.map(n => check('scope', n, n)));
    for (const box of $('savedScope').querySelectorAll('input')) box.checked = keep.scope.includes(box.value);
    allCoversTheRest();
    const given = ticked($('savedExtraList'), 'extra');
    $('savedExtraList').replaceChildren(...Object.entries(data.authorities).map(([key, text]) => check('extra', key, text)));
    for (const box of $('savedExtraList').querySelectorAll('input')) box.checked = given.includes(box.value);
    $('presetList').replaceChildren(...data.positions.map(p => el('div', { className: 'card' }, el('h3', { textContent: p.name }),
      el('div', { className: 'meta', textContent: p.authorities.map(a => data.authorities[a]).join(' · ') }))));
  }

  const ACTIONS = { LOG_READ: 'Looked at the log', BAN: 'Booted or banned', UNBAN: 'Let back in', MUTE: 'Muted', UNMUTE: 'Unmuted', CHAT_BAN: 'Banned from chat', CHAT_UNBAN: 'Let back into chat',
                    TIMEOUT: 'Sent to the waiting room', TIMEOUT_END: 'Out of the waiting room',
                    SYSTEM_WARNING: 'Warning from the system', FREEZE: 'Frozen', UNFREEZE: 'Unfrozen',
                    TALK_APPOINT: 'Appointed to a talking-to', TALK_GLITCH: 'Talking-to: let in, a glitch',
                    TALK_LAST_WARNING: 'Talking-to: let in with a last warning', TALK_LET_GO: 'Talking-to: let go for the day',
                    OWNER_OVERRULED: 'Owner overruled', POSITION_GRANT: 'Position given', POSITION_REVOKE: 'Position taken back',
                    POSITION_SAVED: 'Assignment saved', POSITION_SAVED_REMOVED: 'Saved assignment removed',
                    POSITION_AUTO_ASSIGN: 'Position given automatically', SESSION_OPEN: 'Session opened', SESSION_CLOSE: 'Session closed',
                    REQUEST_SECURITY: 'Security flag', REQUEST_HELP: 'Asked for help', REQUEST_HOST: 'Asked for whoever is in charge',
                    REQUEST_OWNER: 'Asked for the owner', REQUEST_JEREMY: 'Asked for Jeremy', REQUEST_PASSWORD: 'Password question',
                    REQUEST_ABOUT: 'Recorded who a request concerns', ACTOR_DIFFERS: 'Recorded under another name',
                    CASE_ROUTED: 'Jeremy Cricket sent it on', JEREMY_INTAKE: 'Passed to Jeremy', JEREMY_DONE: 'Jeremy finished it',
                    MIXER_MUTE: 'Muted on the production mixer', MIXER_UNMUTE: 'Unmuted on the production mixer',
                    MIXER_SOLO: 'Soloed on the production mixer', MIXER_SOLO_CLEAR: 'Solo cleared on the production mixer',
                    INVESTIGATION_OPENED: 'Three people reported the same problem', INVESTIGATION_JOINED: 'Another person reported it',
                    INVESTIGATION_TRACED: 'Traced the commands', INVESTIGATION_CHECK: 'Checklist marked',
                    INVESTIGATION_DECIDED: 'Investigation decided',
                    CADET_PUT_ON: 'Cadet put on equipment', CADET_STOOD_DOWN: 'Cadet stood down', CADET_ORDER: 'Order given to a Cadet',
                    CADET_SWITCH: 'Cadet switched', CADET_CUE: 'Cadet cued', CADET_FRAME: 'Cadet framed a camera',
                    CADET_LET_GO_CAMERA: 'Cadet let go of a camera', CADET_LET_GO: 'Cadet let go: switched by hand',
                    CADET_ORDER_DONE: 'Cadet finished an order', CADET_ORDER_STOPPED: 'Cadet order stopped',
                    CADET_STEP_FAILED: 'Cadet stopped at a step',
                    AUTO_SECURITY_FLAG: 'Automatic security noticed something', SIGN_IN_FAILED: 'Sign-in refused',
                    LINK_OFFERED: 'Link code made', LINK_MADE: 'Linked to another copy', LINK_ENDED: 'Link ended', LINK_CALL_REFUSED: 'A call from another copy was refused',
                    LINKED_BOOT: 'Booted on every linked copy', LINKED_BOOT_REFUSED: 'A boot from a linked copy was refused',
                    AUTO_SECURITY_ACTED: 'Automatic security acted (can be undone)', AUTO_SECURITY_UNDONE: 'Automatic security undone',
                    AUTO_SECURITY_DRAFTED: 'Automatic security drafted a next step', AUTO_SECURITY_WARNING_SENT: 'Drafted warning sent',
                    AUTO_SECURITY_SET_ASIDE: 'Drafted step set aside', AUTO_SECURITY_ROOM_RULE: 'Room choice for automatic security (no longer used)',
                    CONTROL_REFUSED: 'A control command was refused', CONTROL_UNSIGNED: 'A control command came with no sign-in',
                    CHAT_FLOOD_REFUSED: 'Chat refused for sending too fast', SYSTEM_WARNING: 'System warning sent' };

  async function showLog(related) {
    try {
      const out = await call('GET', '/api/positions/log' + (related ? `?related_to=${related}` : '?limit=200'));
      const intact = out.intact ? (out.intact.ok ? ' The entries check out unaltered.' : ` WARNING: the log was altered at entry ${out.intact.broken_at}.`) : '';
      $('logNote').textContent = (out.whole_log ? (related ? 'Entries that belong with the one you picked.' : 'Newest first.') : 'You can see only what you reported or did yourself.') + intact;
      $('logAll').textContent = related ? 'Show all' : 'Refresh log';
      $('logList').replaceChildren(...(out.entries.length ? out.entries.map(e => {
        const more = el('button', { type: 'button', textContent: 'Related' });
        more.addEventListener('click', () => showLog(e.log_id));
        const card = el('div', { className: 'card entry' },
          el('div', { className: 'row' }, el('strong', { textContent: (ACTIONS[e.action] || e.action) + (e.why ? ` · ${e.why}` : '') }), more),
          el('div', { textContent: `By: ${data ? nameOf(e.actor_id) : e.actor_id}${e.target_id ? ` · Concerning: ${data ? nameOf(e.target_id) : e.target_id}` : ''}` }),
          el('div', { className: 'meta', textContent: `${new Date(e.timestamp * 1000).toLocaleString()} · ${e.details || ''}` }),
          ...(e.address ? [el('div', { className: 'meta address', textContent: `Sent from address ${e.address}` })] : []));
        card.dataset.action = e.action;
        return card;
      }) : [el('div', { className: 'meta', textContent: 'No entries.' })]));
    } catch (error) { say(`The log is not available: ${error.message}`); }
  }

  // "All my sessions" already includes each one, so the single ticks are greyed out while it is on.
  function allCoversTheRest() {
    const all = $('savedScope').querySelector('input[value="*"]');
    for (const box of $('savedScope').querySelectorAll('input')) if (box !== all) box.disabled = !!(all && all.checked);
    $('savedForm').elements.namedItem('other').disabled = !!(all && all.checked);
  }

  async function load() {
    const me = await call('GET', '/api/positions/me');
    for (const id of ['sessions', 'savedSection', 'presets']) $(id).hidden = !me.owner;
    await renderLinks();
    await renderAuto();
    if (!me.owner) return;
    data = await call('GET', '/api/positions');
    renderSessions();
    renderSaved();
    await renderCrickets();
  }

  // Who has a Cricket now, in which session (GET /api/cricket/issued, staff only). Never anyone's conversation.
  async function renderCrickets() {
    let issued;
    try { issued = (await call('GET', '/api/cricket/issued')).crickets || []; }
    catch (_) { $('cricketSection').hidden = true; return; }
    $('cricketSection').hidden = false;
    $('cricketList').replaceChildren(...(issued.length ? issued.map(c =>
      el('div', { className: 'row' }, el('span', { textContent: `${nameOf(c.person)} · ${c.name} · ${c.session_name}` })))
      : [el('div', { className: 'meta', textContent: 'Nobody has opened their Cricket yet.' })]));
  }

  // Automatic security (GET /api/security/...): holds undone with one press, drafts the host sends or sets aside.
  // A drafted warning is only ever sent by a person's press.
  async function renderAuto() {
    let holds, drafts;
    try {
      [holds, drafts] = await Promise.all([call('GET', '/api/security/holds'), call('GET', '/api/security/suggestions')]);
    } catch (_) { $('autoSection').hidden = true; return; }
    $('autoSection').hidden = false;
    const when = t => new Date(t * 1000).toLocaleString();
    $('autoHolds').replaceChildren(...(holds.holds.length ? holds.holds.map(h => {
      const row = el('div', { className: 'card' }, el('strong', { textContent: `${h.what}${h.active ? '' : ' (undone)'}` }),
        el('div', { textContent: h.words }),
        el('div', { className: 'meta', textContent: h.active ? `Since ${when(h.at)}` : `Undone by ${h.lifted_by}, ${when(h.lifted_at)}` }));
      if (h.active && holds.may_lift) {
        const undo = el('button', { type: 'button', textContent: 'Undo' });
        undo.addEventListener('click', () => act('POST', `/api/security/holds/${encodeURIComponent(h.id)}/lift`, null, 'Undone.'));
        row.append(undo);
      }
      return row;
    }) : [el('div', { className: 'meta', textContent: 'Automatic security has not held anything.' })]));
    $('autoDrafts').replaceChildren(...(drafts.suggestions.length ? drafts.suggestions.map(s => {
      const card = el('div', { className: 'card' }, el('strong', { textContent: `About ${s.target}: ${s.step}` }),
        el('div', { textContent: s.why }),
        ...(s.text ? [el('div', { textContent: `The warning they would see: "${s.text}"` })] : []),
        el('div', { className: 'meta', textContent: s.status === 'open' ? `Drafted ${when(s.at)}`
          : `${s.status === 'sent' ? 'Sent' : 'Set aside'} by ${s.decided_by}` }));
      if (s.related && s.related.length) {
        card.append(el('details', {}, el('summary', { textContent: `Related events (${s.related.length})` }),
          ...s.related.map(e => el('div', { className: 'meta',
            textContent: `${ACTIONS[e.action] || e.action}${e.why ? ' (' + e.why + ')' : ''}` }))));
      }
      if (s.status === 'open' && drafts.may_send) {
        if (s.level) {
          const send = el('button', { type: 'button', textContent: 'Send this warning' });
          send.addEventListener('click', () => act('POST', `/api/security/suggestions/${encodeURIComponent(s.id)}/send`, null, 'Warning sent.'));
          card.append(send);
        }
        const aside = el('button', { type: 'button', textContent: 'Set aside' });
        aside.addEventListener('click', () => act('POST', `/api/security/suggestions/${encodeURIComponent(s.id)}/set-aside`, null, 'Set aside.'));
        card.append(aside);
      }
      return card;
    }) : [el('div', { className: 'meta', textContent: 'Nothing drafted.' })]));
  }

  // Linked copies (GET /api/linked-copies): the owner links and unlinks; whoever may boot here can boot everywhere.
  async function renderLinks() {
    let got;
    try { got = await call('GET', '/api/linked-copies'); }
    catch (_) { $('linkSection').hidden = true; return; }
    $('linkSection').hidden = false;
    $('linkOffer').hidden = $('linkJoin').hidden = !got.may_link;
    $('linkBoot').hidden = !got.may_boot;
    for (const form of [$('linkOffer'), $('linkJoin')]) {
      const address = form.elements.namedItem('address');
      if (!address.value) address.value = location.origin;
    }
    const words = { offered: 'waiting for the other owner to use the code', linked: 'linked' };
    $('linkList').replaceChildren(...(got.links.length ? got.links.map(link => {
      const row = el('div', { className: 'row' },
        el('span', { textContent: `${link.name} · ${words[link.state] || link.state}${link.address ? ' · ' + link.address : ''}` }));
      if (got.may_link) {
        const end = el('button', { type: 'button', textContent: link.state === 'offered' ? 'Cancel the code' : 'End the link' });
        end.addEventListener('click', () => act('DELETE', `/api/linked-copies/${encodeURIComponent(link.id)}`, null, 'Link ended.'));
        row.append(end);
      }
      return row;
    }) : [el('div', { className: 'meta', textContent: 'This copy is not linked to any other.' })]));
  }
  $('linkOffer').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.target;
    try {
      const made = await call('POST', '/api/linked-copies/offer', { name: form.elements.namedItem('name').value,
                                                                     address: form.elements.namedItem('address').value });
      await renderLinks();
      $('linkCode').textContent = `Give this code to the other owner privately. It works once: ${made.code}`;
      say('Link code made.');
    } catch (error) { say(`Not done: ${error.message}`); }
  });
  $('linkJoin').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.target;
    if (await act('POST', '/api/linked-copies/join', { code: form.elements.namedItem('code').value,
                                                       name: form.elements.namedItem('name').value,
                                                       address: form.elements.namedItem('address').value }, 'Linked.')) form.reset();
  });
  $('linkBoot').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.target;
    try {
      const done = await call('POST', '/api/linked-copies/boot', { user_id: form.elements.namedItem('user_id').value,
                                                                   reason: form.elements.namedItem('reason').value });
      $('linkBootResult').textContent = ['Here: booted.', ...done.copies.map(c => `${c.name}: ${c.result}.`)].join(' ');
      say('Booted.');
      form.reset();
    } catch (error) { say(`Not done: ${error.message}`); }
  });

  $('openForm').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.target;
    const kind = form.elements.namedItem('kind').value;
    if (await act('POST', '/api/positions/sessions', { name: form.elements.namedItem('name').value, kind, rooms: ticked(form, 'room') }, 'Session opened.')) form.reset();
  });
  $('savedForm').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.target;
    const scope = ticked($('savedScope'), 'scope');
    const other = form.elements.namedItem('other').value.trim();
    if (other) scope.push(other);
    const done = await act('POST', '/api/positions/saved', { user: form.elements.namedItem('user').value, position: form.elements.namedItem('position').value,
                                          sessions: scope.includes('*') ? '*' : scope, extras: ticked($('savedExtraList'), 'extra') }, 'Saved.');
    if (done) {                       // an extra is never carried over to the next person by accident
      for (const box of $('savedExtraList').querySelectorAll('input')) box.checked = false;
      $('savedExtras').open = false;
    }
  });
  $('logAll').addEventListener('click', () => showLog(null));
  $('savedScope').addEventListener('change', allCoversTheRest);

  (async () => {
    try {
      const world = await (await fetch('/static/world/world.json', { cache: 'no-cache' })).json();
      rooms = Object.entries(world.rooms || {}).map(([id, room]) => [room.id || id, room.name || room.label || room.title || id]);
    } catch (_) { rooms = []; }                       // without the list, a session simply covers everywhere
    $('rooms').replaceChildren(...rooms.map(([id, name]) => check('room', id, name)));
    try { await load(); say(''); } catch (error) { say(error.message); }
  })();
})();
