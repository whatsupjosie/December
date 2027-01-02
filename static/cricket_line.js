/* The Cricket: each signed-in person's private line (modules/cricket_line.py).
 * One button. Anyone: help, Jeremy, whoever is in charge, the owner, a password or security, and the answers.
 * Whoever may answer also gets the desk; whoever is in charge also hears of every boot (modules/positions_routes.py).
 * The server is the only record; this page reads it again whenever it is told something changed, and on a timer.
 * Words are only ever shown with textContent. The only controls here are the ones a position allows (mute, boot,
 * ban, undo), and each takes a second press or its own button. The server checks every one.
 */
(function () {
  'use strict';
  if (window.PubCastCricket) return;

  const ASKS = [
    ['help', 'Help me'],
    ['jeremy', 'Ask for Jeremy'],
    ['host', 'Ask for the host'],
    ['owner', 'Ask the owner'],
    ['password', 'Password help'],
    ['security', 'Flag security'],
    ['maintenance', 'Flag a system problem'],
  ];
  const ROUTED = { host: 'whoever is in charge', security: 'security', owner: 'the owner' };
  const KIND = { help: 'Help', jeremy: 'For Jeremy', host: 'For whoever is in charge', owner: 'For the owner', password: 'Password', security: 'Security', maintenance: 'Maintenance', talk: 'Talking-to' };
  const SEEN_KEY = 'pubcast.cricket.seen';

  const css = `
  /* Colours, in one place. Each follows the page's own colour when it has one; the value after the comma is the
     walking page's. To recolour the Cricket, change them here. */
  #cricketBtn, #memoryBtn, #jeremyBtn, :is(#cricketPanel, #memoryPanel, #jeremyPanel) { --cr-accent: var(--accent, #ffd36b); --cr-bg: var(--bg, #12131a); --cr-panel: var(--panel, #1b1d27);
    --cr-line: var(--line, #343748); --cr-ink: var(--ink, #eceef6); }
  #cricketBtn, #memoryBtn, #jeremyBtn { cursor: pointer; font: inherit; }
  #cricketBtn.cricket-floating, #memoryBtn.cricket-floating, #jeremyBtn.cricket-floating { position: fixed; right: 12px; bottom: calc(68px + env(safe-area-inset-bottom, 0px)); z-index: 40; padding: 10px 16px; border-radius: 999px;
    background: var(--cr-panel); color: var(--cr-ink); border: 2px solid var(--cr-accent); }
  #cricketBtn[data-news="1"] { outline: 3px solid var(--cr-accent); font-weight: 700; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) { position: fixed; right: 8px; bottom: calc(68px + env(safe-area-inset-bottom, 0px)); top: 8px; width: min(370px, calc(100vw - 16px)); z-index: 60;
    display: flex; flex-direction: column; background: var(--cr-panel); color: var(--cr-ink);
    border: 2px solid var(--cr-accent); border-radius: 14px; box-shadow: 0 12px 40px rgba(0,0,0,.55);
    font: 14px/1.4 system-ui, -apple-system, "Segoe UI", sans-serif; }
  /* A <dialog> is height: fit-content with 1em padding by default. Without height: auto it grew with its content past the
     bottom of the screen and nothing inside could be scrolled to (found 2026-12-16: 15 cases = a 2,100 px panel on a 700 px
     screen). height: auto lets top + bottom size it like the Cricket panel, and .cr-body then scrolls. */
  :is(#memoryPanel, #jeremyPanel) { margin: 0; padding: 0; left: auto; height: auto; max-width: none; max-height: none; box-sizing: border-box; }
  :is(#memoryPanel, #jeremyPanel):not([open]), #memoryBtn[hidden], #jeremyBtn[hidden] { display: none; }
  :is(#memoryPanel, #jeremyPanel)::backdrop { background: rgba(0, 0, 0, .4); }
  #memoryBtn.cricket-floating { bottom: calc(119px + env(safe-area-inset-bottom, 0px)); }
  #jeremyBtn.cricket-floating { bottom: calc(170px + env(safe-area-inset-bottom, 0px)); }
  :is(#memoryPanel, #jeremyPanel) strong, :is(#memoryPanel, #jeremyPanel) summary { overflow-wrap: anywhere; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel)[hidden], :is(#cricketPanel, #memoryPanel, #jeremyPanel) [hidden] { display: none !important; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) header { color: var(--cr-ink); display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-bottom: 1px solid var(--cr-line); }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) header strong { flex: 1; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-body { overflow: auto; padding: 10px 12px; display: flex; flex-direction: column; gap: 10px; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-list { display: flex; flex-direction: column; gap: 10px; flex-shrink: 0; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-body > * { flex-shrink: 0; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) h3 { margin: 4px 0 0; font-size: 13px; text-transform: uppercase; letter-spacing: .06em; opacity: .75; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) button { font: inherit; cursor: pointer; border-radius: 8px; padding: 6px 10px;
    background: transparent; color: inherit; border: 1px solid var(--cr-line); }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) button:disabled { opacity: .5; cursor: default; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) button[aria-pressed="true"] { border-color: var(--cr-accent); border-width: 2px; font-weight: 700; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) textarea { width: 100%; box-sizing: border-box; min-height: 56px; border-radius: 8px; padding: 6px 8px;
    font: inherit; background: var(--cr-bg); color: inherit; border: 1px solid var(--cr-line); resize: vertical; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-card { border: 1px solid var(--cr-line); border-radius: 10px; padding: 8px; display: flex; flex-direction: column; gap: 6px; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-card[data-urgent="1"] { border-color: #d9534f; border-width: 2px; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-card[data-status="closed"] { opacity: .65; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-meta { font-size: 12px; opacity: .8; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-said { white-space: pre-wrap; overflow-wrap: anywhere; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-said b { margin-right: 6px; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-note { font-size: 12px; min-height: 1em; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) input:not([type="checkbox"]), :is(#cricketPanel, #memoryPanel, #jeremyPanel) select { font: inherit; border-radius: 8px; padding: 5px 8px; min-width: 0;
    background: var(--cr-bg); color: inherit; border: 1px solid var(--cr-line); }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) a { color: var(--cr-accent); }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) summary { cursor: pointer; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) .cr-toggle { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; margin-right: 6px; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) input.cr-switch { appearance: none; -webkit-appearance: none; width: 38px; height: 22px; margin: 0; border-radius: 999px; position: relative;
    cursor: pointer; background: var(--cr-bg); border: 1px solid var(--cr-line); }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) input.cr-switch::after { content: ""; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%; background: currentColor; transition: left .12s; }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) input.cr-switch:checked { background: var(--cr-accent); border-color: var(--cr-accent); }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) input.cr-switch:checked::after { left: 18px; background: var(--cr-bg); }
  :is(#cricketPanel, #memoryPanel, #jeremyPanel) input.cr-switch:focus-visible { outline: 2px solid var(--cr-accent); outline-offset: 2px; }
  #jeremyProtocols form :is(input, select, textarea, button) { font: inherit; font-size: max(1rem, 1em); min-height: 48px; max-width: 100%; box-sizing: border-box; }
  #jeremyProtocols form fieldset { border: 0; margin: 0; padding: 0; min-width: 0; }
  #jeremyProtocols form legend { padding: 0; margin-bottom: .5rem; }`;

  const el = (tag, props, ...kids) => {
    const node = document.createElement(tag);
    Object.assign(node, props || {});
    node.append(...kids);
    return node;
  };
  const token = () => !!(window.ReachAuth && window.ReachAuth.getToken && window.ReachAuth.getToken());
  const newId = () => 'r-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);

  let mine = null;                                          // my positions, boot notices and who is inside
  let state = null, kind = 'help', requestId = newId(), timer = null, inflight = false, again = false, refusal = '';
  const cards = new Map();                                  // report id -> its card, kept so a half-typed reply survives

  let seen = {};
  try { seen = JSON.parse(localStorage.getItem(SEEN_KEY) || '{}') || {}; } catch (_) { seen = {}; }
  const remember = () => { try { localStorage.setItem(SEEN_KEY, JSON.stringify(seen)); } catch (_) { /* a convenience only */ } };

  const style = el('style', { textContent: css });
  const button = el('button', { id: 'cricketBtn', type: 'button', textContent: 'Cricket', hidden: true });
  button.setAttribute('aria-haspopup', 'dialog');
  const title = el('strong', { id: 'cricketTitle', textContent: 'Your Cricket' });
  const shut = el('button', { type: 'button', textContent: 'Close' });
  const asks = el('div', { className: 'cr-row' });
  const words = el('textarea', { id: 'cricketWords', maxLength: 1000, placeholder: 'What’s going on?' });
  words.setAttribute('aria-label', 'Tell your Cricket');
  const send = el('button', { id: 'cricketSend', type: 'button', textContent: 'Send privately' });
  const symptom = el('select', { id: 'cricketMaintenanceSymptom', hidden: true });
  symptom.setAttribute('aria-label', 'System symptom');
  const deskRef = el('input', { type: 'text', maxLength: 24, hidden: true,
    placeholder: 'Audio desk maintenance code', autocapitalize: 'off', spellcheck: false });
  deskRef.setAttribute('aria-label', 'Audio desk maintenance code');
  function showDeskRef() {
    deskRef.hidden = kind !== 'maintenance' || !state?.maintenance_symptoms[symptom.value]?.desk;
  }
  symptom.addEventListener('change', () => { requestId = newId(); showDeskRef(); });
  deskRef.addEventListener('input', () => { requestId = newId(); });
  const receipt = el('div', { className: 'cr-note', id: 'cricketReceipt' });
  receipt.setAttribute('role', 'status');
  const charge = el('div', { className: 'cr-meta', id: 'cricketCharge' });
  const compose = el('div', {}, charge, asks, symptom, deskRef, words, el('div', { className: 'cr-row' }, send), receipt);
  const boots = el('div', { className: 'cr-list', id: 'cricketBoots' });
  const people = el('details', { id: 'cricketPeople', hidden: true }, el('summary', { textContent: 'People here' }));
  const peopleList = el('div', { className: 'cr-list' });
  const peopleNote = el('div', { className: 'cr-note' });
  peopleNote.setAttribute('role', 'status');
  people.append(peopleList, peopleNote);
  const manage = el('a', { id: 'cricketPositions', href: '/positions', textContent: 'Positions and security log', hidden: true });
  const section = (id, label) => {
    const list = el('div', { className: 'cr-list' });
    const note = el('div', { className: 'cr-note' });
    note.setAttribute('role', 'status');
    const heading = el('summary', { textContent: label });
    return { box: el('details', { id, hidden: true }, heading, list, note), heading, list, note };
  };
  const waitingRoom = section('cricketWaiting', 'Waiting to be let in');
  const outNow = section('cricketOut', 'Out right now');
  const outChat = section('cricketOutChat', 'Banned from chat');
  const iMuted = section('cricketMuted', 'People you have muted');        // anyone's own list: only they are affected
  let myMutes = [];
  const talks = section('cricketTalks', 'Talking-tos');
  const forJeremy = section('cricketJeremy', 'Cases');                // Jeremy's intake: the owner reads it
  const memoryAsks = section('cricketMemory', 'Memory requests');           // asking to see one memory (2026-12-13)
  const curiosity = section("jeremyCuriosity", "Curiosity");
  const caseLibrary = section('jeremyCaseLog', 'Case log');
  const maintenance = section('jeremyMaintenance', 'Maintenance');
  maintenance.box.addEventListener('toggle', () => { if (maintenance.box.open) loadMaintenance(); });
  const operatingContext = section('jeremyOperatingContext', 'Operating context');
  const protocols = section('jeremyProtocols', 'Protocols');
  const jeremyButton = el('button', { id: 'jeremyBtn', type: 'button', textContent: 'Jeremy', hidden: true });
  const jeremyHeading = el('strong', { id: 'jeremyTitle', textContent: 'Jeremy' });
  const closeJeremy = el('button', { type: 'button', textContent: 'Close', autofocus: true });
  const jeremyPanel = el('dialog', { id: 'jeremyPanel' },
    el('header', {}, jeremyHeading, closeJeremy),
    el('div', { className: 'cr-body' }, forJeremy.box, maintenance.box, curiosity.box, operatingContext.box, protocols.box, caseLibrary.box));
  jeremyPanel.setAttribute('aria-labelledby', jeremyHeading.id);
  jeremyButton.setAttribute('aria-haspopup', 'dialog');
  jeremyButton.setAttribute('aria-controls', jeremyPanel.id);
  const openJeremy = (showLog = false) => {
    if (jeremyButton.hidden || jeremyPanel.open) return;
    jeremyPanel.showModal();
    forJeremy.box.open = !showLog;
    maintenance.box.open = false;
    caseLibrary.box.open = showLog;
    if (showLog) caseLibrary.heading.focus();
    refresh();
  };
  jeremyButton.addEventListener('click', () => openJeremy());
  closeJeremy.addEventListener('click', () => jeremyPanel.close());
  jeremyPanel.addEventListener('keydown', event => event.stopPropagation());
  jeremyPanel.addEventListener('close', () => {
    if (jeremyPanel.open) return;
    projectName.value = '';
    curiosity.box.open = false;
    curiosity.list.replaceChildren();
    curiosity.note.textContent = '';
    caseLibrary.box.open = false;
    caseLibrary.list.replaceChildren();
    delete caseLibrary.list.dataset.shape;
    caseLibrary.note.textContent = '';
    operatingContext.box.open = protocols.box.open = false;
    operatingContext.list.replaceChildren();
  });
  const caseLogLink = () => {
    const link = el('button', { type: 'button', textContent: 'Jeremy’s case log', hidden: true });
    link.setAttribute('aria-haspopup', 'dialog');
    link.setAttribute('aria-controls', jeremyPanel.id);
    link.addEventListener('click', () => openJeremy(true));
    return link;
  };
  const cricketLogLink = caseLogLink();
  const memoryLogLink = caseLogLink();
  const jeremyStores = el('div', { className: 'cr-list' });
  const alexStores = el('div', { className: 'cr-list' });
  const otherStores = el('div', { className: 'cr-list' });
  const storeStatus = el('div', { className: 'cr-note' });
  storeStatus.setAttribute('role', 'status');
  const memoryButton = el('button', { id: 'memoryBtn', type: 'button', textContent: 'Memory', hidden: true });
  const memoryHeading = el('strong', { id: 'memoryTitle', textContent: 'Memory library' });
  const closeMemory = el('button', { type: 'button', textContent: 'Close', autofocus: true });
  const memoryPanel = el('dialog', { id: 'memoryPanel' },
    el('header', {}, memoryHeading, closeMemory),
    el('div', { className: 'cr-body' },
      el('h3', { textContent: 'Jeremy' }), memoryLogLink, jeremyStores,
      el('h3', { textContent: 'Alex' }), alexStores,
      el('h3', { textContent: 'Other memory stores' }), otherStores, storeStatus));
  memoryPanel.setAttribute('aria-labelledby', memoryHeading.id);
  memoryButton.setAttribute('aria-haspopup', 'dialog');
  memoryButton.setAttribute('aria-controls', memoryPanel.id);
  const openMemory = () => {
    if (memoryButton.hidden || memoryPanel.open) return;
    memoryPanel.showModal();
    loadMemoryStores();
    refresh();
  };
  memoryButton.addEventListener('click', openMemory);
  closeMemory.addEventListener('click', () => memoryPanel.close());
  memoryPanel.addEventListener('keydown', event => event.stopPropagation());
  memoryPanel.addEventListener('close', () => {
    if (!memoryPanel.open) clearMemoryStores();
  });
  const lookingInto = section('cricketInvestigations', 'Looking into it');   // three people, same problem (2026-12-13)
  const cadets = section('cricketCadets', 'Cadets');                       // bots that follow orders (2026-12-13)
  const recordingBox = section('cricketRecording', 'Who may record');       // guests can't, unless the host says (2026-12-13)
  let cadetsState = null;
  const composers = new Map();                                // a Cadet's half-written order, kept across refreshes
  let memoryAccess = null;
  let investigationsState = null;
  let talksSeen = 0;
  let atDoor = [];                                           // the older waiting room's queue (owner and moderator accounts)
  const typed = new Map();                                   // half-typed boot reasons, kept across refreshes
  const mineHead = el('h3', { textContent: 'Your conversations' });
  const mineList = el('div', { className: 'cr-list', id: 'cricketMine' });
  const deskHead = el('h3', { textContent: 'Desk', hidden: true });
  const deskList = el('div', { className: 'cr-list', id: 'cricketDesk', hidden: true });
  const panel = el('div', { id: 'cricketPanel', hidden: true },
    el('header', {}, title, shut), el('div', { className: 'cr-body' }, boots, manage, talks.box, compose, deskHead, deskList, cricketLogLink, lookingInto.box, cadets.box, recordingBox.box, memoryAsks.box, waitingRoom.box, people, outNow.box, outChat.box, iMuted.box, mineHead, mineList));
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-labelledby', 'cricketTitle');

  words.addEventListener('input', () => { requestId = newId(); });       // changed words are a new report, not a retry
  for (const [key, label] of ASKS) {
    const b = el('button', { type: 'button', textContent: label });
    b.dataset.kind = key;
    b.setAttribute('aria-pressed', String(key === kind));
    b.addEventListener('click', () => {
      kind = key; requestId = newId(); receipt.textContent = '';
      symptom.hidden = key !== 'maintenance';
      showDeskRef();
      words.placeholder = key === 'password' ? 'Which password do you need? Don’t type any password here.' : 'What’s going on?';
      for (const other of asks.children) other.setAttribute('aria-pressed', String(other === b));
      words.focus();
    });
    asks.append(b);
  }

  async function call(method, path, body) {
    const res = await fetch(path, { method, cache: 'no-store', headers: body ? { 'Content-Type': 'application/json' } : {},
                                    body: body ? JSON.stringify(body) : undefined });
    let data = null;
    try { data = await res.json(); } catch (_) { data = null; }
    if (!res.ok) throw new Error((data && typeof data.detail === 'string' && data.detail)
      || (data && typeof data.detail?.message === 'string' && data.detail.message) || `The studio answered ${res.status}.`);
    return data;
  }

  send.addEventListener('click', async () => {
    const text = words.value.trim();
    if (!text) { receipt.textContent = 'Say what is going on first.'; words.focus(); return; }
    const where = (window.PubCastWhere && window.PubCastWhere()) || {};
    const sentAs = kind;
    if (sentAs === 'maintenance' && !symptom.value) {
      receipt.textContent = 'Choose the system symptom first.';
      symptom.focus();
      return;
    }
    if (sentAs === 'maintenance' && !deskRef.hidden && !/^[a-f0-9]{24}$/.test(deskRef.value.trim())) {
      receipt.textContent = 'Enter the affected audio desk’s maintenance code.';
      deskRef.focus();
      return;
    }
    send.disabled = true; receipt.textContent = 'Sending…';
    try {
      const out = await call('POST', '/api/cricket/reports', { kind: sentAs, text, room: where.room || '', view: where.view || '', request_id: requestId,
        ...(sentAs === 'maintenance' ? { maintenance_symptom: symptom.value, maintenance_scope: deskRef.hidden ? '' : deskRef.value.trim() } : {}) });
      words.value = ''; requestId = newId();
      receipt.textContent = out.manual || sentAs === 'maintenance' ? out.went_to : (out.went_to || 'Sent privately.') + ' It is kept until someone answers.';
      await refresh();
    } catch (error) { receipt.textContent = `Not sent: ${error.message}`; }       // the words stay, and so does the request id
    send.disabled = false;
  });

  function makeCard(id, desk) {
    const head = el('div', { className: 'cr-meta' });
    const related = el('div', { className: 'cr-meta', hidden: true });
    const talk = el('div', {});
    const input = el('textarea', { maxLength: 1000, placeholder: desk ? 'Answer them privately' : 'Add something' });
    input.setAttribute('aria-label', desk ? 'Your answer' : 'Add to this conversation');
    const all = el('input', { type: 'checkbox' });
    const allText = el('span', {});
    const allRow = el('label', { className: 'cr-row cr-all', hidden: true }, all, allText);
    const reply = el('button', { type: 'button', textContent: desk ? 'Answered' : 'Send', className: 'cr-reply' });
    // 2026-12-07: staff can answer without giving up the person's place in line.
    const hold = el('button', { type: 'button', textContent: 'Still working on it', className: 'cr-hold', hidden: !desk });
    hold.title = 'Sends your words (or "Still working on it.") and keeps them waiting in the same place in line';
    const done = el('button', { type: 'button', textContent: desk ? 'Close it' : 'Close', className: 'cr-close' });
    const note = el('div', { className: 'cr-note' });
    note.setAttribute('role', 'status');
    const urgency = el('select', { className: 'cr-urgency' }, ...[['critical', 'Mission-critical'], ['important', 'Important'], ['small', 'Simple request']]
      .map(([value, textContent]) => el('option', { value, textContent })));
    urgency.setAttribute('aria-label', 'How urgent');
    const who = el('input', { className: 'cr-who', maxLength: 128, placeholder: 'Who or what it concerns' });
    who.setAttribute('aria-label', 'Who or what it concerns');
    const record = el('button', { type: 'button', textContent: 'Record', className: 'cr-record' });
    const tags = el('div', { className: 'cr-row cr-tags', hidden: !desk }, urgency, who, record);
    const node = el('div', { className: 'cr-card' }, head, related, talk, tags, input, allRow, el('div', { className: 'cr-row' }, reply, hold, done), note);
    node.dataset.report = id;
    const act = async (path, body, after) => {
      reply.disabled = hold.disabled = done.disabled = true; note.textContent = 'Sending…';
      try { const out = await call('POST', `/api/cricket/reports/${encodeURIComponent(id)}/${path}`, body); note.textContent = after(out); await refresh(); }
      catch (error) { note.textContent = `Not sent: ${error.message}`; }
      reply.disabled = hold.disabled = done.disabled = false;
    };
    reply.addEventListener('click', () => {
      const text = input.value.trim();
      if (!text) { note.textContent = 'Write something first.'; input.focus(); return; }
      act('messages', { text, to_group: !allRow.hidden && all.checked }, out => {
        input.value = ''; all.checked = false;
        return out.sent_to > 1 ? `Sent to ${out.sent_to} people, each privately.` : 'Sent.';
      });
    });
    hold.addEventListener('click', () => {
      const text = input.value.trim() || 'Still working on it.';
      act('messages', { text, hold: true, to_group: !allRow.hidden && all.checked }, out => {
        input.value = ''; all.checked = false;
        return (out.sent_to > 1 ? `Sent to ${out.sent_to} people, each privately.` : 'Sent.') + ' They keep their place in line.';
      });
    });
    done.addEventListener('click', () => act('close', {}, () => 'Closed.'));
    urgency.addEventListener('change', () => act('mark', { urgency: urgency.value }, () => 'Changed.'));
    record.addEventListener('click', () => act('mark', { concerning: who.value }, () => 'Recorded.'));
    return { node, head, related, talk, input, allRow, allText, reply, hold, done, tags, urgency, who, shown: '' };
  }

  function fill(card, r, desk) {
    const snapshot = JSON.stringify(r);
    if (card.shown === snapshot) return;
    card.shown = snapshot;
    const status = r.status === 'closed' ? 'Closed' : r.status === 'answered' ? 'Answered'
      : desk && r.working ? `${r.working} is working on it` : desk ? 'Needs an answer' : 'Waiting';
    card.head.textContent = [desk ? (r.name || r.user) : '', KIND[r.kind] || r.kind, status, desk && r.room ? `in ${r.room}` : '',
                             desk && r.sessions && r.sessions.length ? r.sessions.join(', ') : '',
                             desk && r.routed ? `Jeremy Cricket sent it to ${ROUTED[r.routed] || r.routed}` : '',
                             desk && r.concerning ? `concerns ${r.concerning}` : '',
                             desk && r.unclear && r.unclear.length ? `which one: ${r.unclear.join(' or ')}?` : '',
                             new Date(r.updated * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })].filter(Boolean).join(' · ');
    card.node.dataset.status = r.status;
    card.node.dataset.urgent = (r.kind === 'security' || r.urgency === 'critical') && r.status !== 'closed' ? '1' : '0';
    if (desk) {
      card.tags.hidden = r.status === 'closed';
      if (document.activeElement !== card.urgency) card.urgency.value = r.urgency;
      if (document.activeElement !== card.who) card.who.value = r.concerning || '';
    }
    const others = desk && r.related ? r.related.length : 0;
    card.related.hidden = card.allRow.hidden = !others;
    if (others) {
      card.related.textContent = `May be the same problem as ${others} other${others > 1 ? 's' : ''} (not confirmed).`;
      card.allText.textContent = `Send my answer to all ${others + 1}, each privately`;
    }
    card.input.hidden = card.reply.hidden = card.done.hidden = r.status === 'closed';
    card.hold.hidden = !desk || r.status === 'closed';
    if (r.kind === 'talk') { card.done.hidden = true; card.tags.hidden = true; }    // it ends with the decision
    if (r.status === 'closed') card.allRow.hidden = true;
    card.talk.replaceChildren(...r.messages.map(m => el('div', { className: 'cr-said' },
      el('b', { textContent: m.from + (m.cricket ? ' (from the manual)' : m.staff ? ' (staff)' : '') + ':' }), el('span', { textContent: m.text }),
      ...(m.cricket ? placeButtons(m.text) : []))));
  }

  // Show me and Take me there under an answer from the manual (modules/manual_map.py finds the place; the page
  // script static/cricket_show_me.js lights the control up or takes you there). Never presses anything.
  const places = new Map();
  function placeButtons(text) {
    const said = /It's in the manual under “([^”]+)”/.exec(text || '');
    const show = window.PubCastShowMe;
    if (!said || !show) return [];
    const title = said[1];
    const note = el('span', { className: 'cr-place-note', role: 'status' });
    const lookup = () => places.has(title) ? Promise.resolve(places.get(title))
      : show.place(title).then(p => { places.set(title, p); return p; });
    const showMe = el('button', { type: 'button', className: 'cr-place', textContent: 'Show me' });
    const takeMe = el('button', { type: 'button', className: 'cr-place', textContent: 'Take me there' });
    showMe.addEventListener('click', async () => {
      const p = await lookup();
      if (!p) { note.textContent = 'That one doesn’t point at a button I can show.'; return; }
      note.textContent = show.show(p.controls) ? '' : (show.here(p.page) ? 'I couldn’t spot it on screen; it may be inside a menu that’s closed.'
        : 'It’s on another page. Press Take me there.');
    });
    takeMe.addEventListener('click', async () => {
      const p = await lookup();
      note.textContent = p ? show.go(p) : 'That one doesn’t point at a page or a room.';
    });
    return [el('div', { className: 'cr-place-row' }, showMe, takeMe, note)];
  }

  function list(host, reports, desk, empty) {
    const keep = new Set();
    const typing = document.activeElement;                    // the order can change under someone typing
    let at = 0;
    for (const r of reports) {
      const key = (desk ? 'd:' : 'm:') + r.id;
      keep.add(key);
      let card = cards.get(key);
      if (!card) { card = makeCard(r.id, desk); cards.set(key, card); }
      fill(card, r, desk);
      if (host.children[at] !== card.node) host.insertBefore(card.node, host.children[at] || null);   // moved only when needed, so typing keeps focus
      at += 1;
    }
    for (const [key, card] of cards) {
      if (key.startsWith(desk ? 'd:' : 'm:') && !keep.has(key)) { card.node.remove(); cards.delete(key); }
    }
    if (!reports.length) host.replaceChildren(el('div', { className: 'cr-meta', textContent: empty }));
    else while (host.children.length > reports.length) host.lastChild.remove();
    if (typing && typing.isConnected && host.contains(typing) && document.activeElement !== typing) typing.focus();
  }

  const DONE_TO = { session: 'booted', temporary: 'banned for a day', permanent: 'banned', waiting: 'sent to the waiting room',
                    talking: 'put in the waiting room for a talking-to' };
  // Let go from a talking-to lasts 24 hours (the words are main.py's LET_GO_REASON; the older wording is from bans
  // made before 2026-12-13, which ended at midnight).
  const LET_GO = {'Banned for 24 hours, not permanently.': 'let go for 24 hours',
                  'Banned for the rest of the day, not permanently.': 'let go for the rest of the day'};
  const doneTo = x => LET_GO[x.reason] || DONE_TO[x.kind] || 'banned';
  const day = at => new Date(at * 1000).toLocaleDateString([], { month: 'short', day: 'numeric' });

  // The waiting room and the day ban for one person: what is true now, and what can be done about it.
  function waitingControls(p, may, row, typed, reason, confirm) {
    const record = p.record || { warnings: 0, cooled: false, ready: false };
    const parts = [el('div', { className: 'cr-meta', textContent: `Waiting-room warnings today: ${record.warnings}. ` + (record.ready
      ? 'A day ban is allowed.' : record.cooled ? 'Cool-down sat out. A day ban needs one more warning.' : 'No cool-down sat out yet.') })];
    if (record.last_warning) {
      parts.push(el('div', { className: 'cr-meta', textContent: `Had a last warning on ${day(record.last_warning)}. A ban for good is the owner’s decision.` }));
    }
    if (may.has('waiting_room') && p.waiting_kind === 'talk') {
      parts.push(el('div', { textContent: 'Waiting for a talking-to. It ends when they are let in or let go.' }));
    } else if (may.has('waiting_room')) {
      if (p.waiting_kind) {
        const until = new Date(p.waiting_until * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
        parts.push(el('div', { textContent: p.waiting_kind === 'tuneup' ? 'In a tune-up, sorting out their avatar.' : `In the waiting room until ${until}.` }));
        confirm('waiting_room', 'Bring back', '/api/host/end-timeout', () => ({ user_id: p.user }), `${p.name} is out of the waiting room.`);
      }
      const keep = (name, field) => {
        field.dataset.keep = name;
        if (typed.has(`${p.user} ${name}`)) field.value = typed.get(`${p.user} ${name}`);
        field.setAttribute('aria-label', `${name} for ${p.name}`);
        return field;
      };
      const pick = pairs => el('select', {}, ...pairs.map(([value, textContent]) => el('option', { value, textContent })));
      const why = keep('Why', pick([['timeout', 'Time-out'], ['talk', 'Talking-to'], ['tuneup', 'Tune-up (not a warning)']]));
      const long = keep('How long', pick([['300', '5 minutes'], ['600', '10 minutes'], ['900', '15 minutes'], ['1800', '30 minutes'], ['3600', '1 hour']]));
      const warning = keep('Warning', el('input', { maxLength: 300, placeholder: 'Warning or note they will see' }));
      const untimed = () => { long.disabled = why.value !== 'timeout'; };   // a talking-to and a tune-up have no timer
      why.addEventListener('change', untimed);
      untimed();
      const send = el('button', { type: 'button', textContent: 'Send to waiting room' });
      send.addEventListener('click', async () => {
        try {
          const words = warning.value.trim();                        // no words typed: a plain stay, not a warning
          const note = !words && why.value === 'timeout' ? ' No warning typed, so this does not count toward a day ban.' : '';
          const sentAs = why.value !== 'timeout' || words ? why.value : '';
          await call('POST', '/api/host/timeout', { user_id: p.user, kind: sentAs, duration_seconds: Number(long.value), warning: words, reason: reason.value });
          typed.delete(`${p.user} Warning`); warning.value = '';
          peopleNote.textContent = `${p.name} was sent to the waiting room.${note}`; await refresh();
        } catch (error) { peopleNote.textContent = `Not done: ${error.message}`; }
      });
      parts.push(el('div', { className: 'cr-row' }, why, long), warning, send);
    }
    if (may.has('ban') || may.has('ban_day')) {
      const day = confirm('ban_day', 'Ban for a day', '/api/governance/ban', () => ({ user_id: p.user, reason: reason.value, ban_type: 'temporary', duration_hours: 24 }),
        `${p.name} was banned for a day.`, may.has('ban') ? 'ban' : 'ban_day');
      if (day) day.disabled = !(may.has('ban') || record.ready);        // the server holds the same rule
    }
    return parts;
  }

  function renderBoots() {
    const notices = (mine && mine.notices) || [];
    const may = new Set((mine && mine.authorities) || []);
    const shape = JSON.stringify([notices, [...may]]);
    if (boots.dataset.shape === shape) return;
    boots.dataset.shape = shape;
    boots.replaceChildren(...notices.map(n => {
      const note = el('div', { className: 'cr-note' });
      const run = async path => {
        try { await call('POST', `/api/positions/notices/${n.id}/${path}`); await refresh(); }
        catch (error) { note.textContent = `Not done: ${error.message}`; }
      };
      const row = el('div', { className: 'cr-row' });
      const waiting = n.kind === 'waiting' || n.kind === 'talking';
      if (!n.undone && n.kind !== 'talking' && may.has(waiting ? 'waiting_room' : 'unban')) {      // a talk is decided, not undone
        const undo = el('button', { type: 'button', textContent: waiting ? 'Undo: bring them back' : 'Undo: let them back in', className: 'cr-undo' });
        undo.addEventListener('click', () => run('undo'));
        row.append(undo);
      }
      const ok = el('button', { type: 'button', textContent: 'Got it', className: 'cr-seen' });
      ok.addEventListener('click', () => run('seen'));
      row.append(ok);
      const card = el('div', { className: 'cr-card cr-boot' },
        el('div', { textContent: `${n.target_name} was ${doneTo(n)} by ${n.by_name}.${n.undone ? (waiting ? ' Since back.' : ' Since let back in.') : ''}` }),
        el('div', { className: 'cr-meta', textContent: `${n.reason || 'No reason given'} · ${new Date(n.at * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}` }),
        row, note);
      card.dataset.urgent = n.undone ? '0' : '1';
      return card;
    }));
  }

  // A list is only rebuilt when it changes, so a refresh never moves a button out from under a finger.
  function rows(part, items, empty, build) {
    const shape = JSON.stringify(items);
    if (part.list.dataset.shape === shape) return;
    part.list.dataset.shape = shape;
    part.list.replaceChildren(...(items.length ? items.map(build) : [el('div', { className: 'cr-meta', textContent: empty })]));
  }
  function press(part, label, path, body, done, method = 'POST') {      // `body` may be a function, read when pressed
    const button = el('button', { type: 'button', textContent: label });
    button.addEventListener('click', async () => {
      button.disabled = true;
      try {
        const reply = await call(method, path, typeof body === 'function' ? body() : body);
        part.note.textContent = typeof done === 'function' ? done(reply) : done;
        await refresh();
        if (typeof body === 'function') button.disabled = false;
      }
      catch (error) {
        part.note.textContent = path.endsWith('/tried') && error instanceof TypeError
          ? 'Delivery unconfirmed. Check the case or retry the same entry here.'
          : `Not done: ${error.message}`;
        button.disabled = false;
      }
    });
    return button;
  }

  function renderTalks() {
    const waitingFor = (mine && mine.talks) || [];
    talks.box.hidden = !waitingFor.length && !talks.note.textContent;
    talks.heading.textContent = `Talking-tos (${waitingFor.length})`;
    if (waitingFor.length > talksSeen) talks.box.open = true;               // someone new is waiting: show it
    talksSeen = waitingFor.length;
    const around = ((mine && mine.inside) || []).map(p => ({ user: p.user, name: p.name }));
    rows(talks, waitingFor.map(t => Object.assign({ around: around.filter(p => p.user !== t.user) }, t)), 'Nobody is waiting for one.', t => {
      const card = el('div', { className: 'cr-card' }, el('div', { textContent: `${t.name} is waiting. Sent by ${t.by_name}.` }),
        el('div', { className: 'cr-meta', textContent: t.note || 'No note' }));
      card.dataset.person = t.user;
      if (t.last_warning) card.append(el('div', { className: 'cr-meta', textContent: `Had a last warning on ${day(t.last_warning)}. A ban for good is the owner’s decision.` }));
      if (t.appointee) card.append(el('div', { className: 'cr-meta', textContent: `Handed to ${t.appointee_name}.` }));
      const path = what => `/api/positions/talks/${encodeURIComponent(t.user)}/${what}`;
      if (t.may_decide) {
        card.append(el('div', { className: 'cr-meta', textContent: 'Talk with them in the Desk, then choose.' }));
        const decide = (outcome, label, done) => {
          const button = el('button', { type: 'button', textContent: label });
          button.dataset.outcome = outcome;
          let armed = null;
          button.addEventListener('click', async () => {
            if (!armed) {
              button.textContent = `Press again: ${label.toLowerCase()}`;
              armed = setTimeout(() => { armed = null; button.textContent = label; }, 4000);
              return;
            }
            clearTimeout(armed); armed = null; button.textContent = label;
            try { await call('POST', path('decide'), { outcome }); talks.note.textContent = done; await refresh(); }
            catch (error) { talks.note.textContent = `Not done: ${error.message}`; }
          });
          return button;
        };
        card.append(el('div', { className: 'cr-row' },
          decide('glitch', 'Let in: it was a glitch', `${t.name} is back in.`),
          decide('last_warning', 'Let in: last warning', `${t.name} is back in, with a last warning.`),
          decide('let_go', 'Let go for 24 hours', `${t.name} was let go, banned for 24 hours.`)));
      }
      if (t.may_appoint && t.around.length) {
        const who = el('select', {}, ...t.around.map(p => el('option', { value: p.user, textContent: p.name })));
        who.setAttribute('aria-label', `Who should talk with ${t.name}`);
        card.append(el('div', { className: 'cr-row' }, who,
          press(talks, 'Appoint them to talk', path('appoint'), () => ({ appointee: who.value }), 'Handed over.')));
      }
      return card;
    });
  }

  // What Jeremy Cricket, Alex, the Pub Manager and E-Pete put in front of Jeremy (GET /api/cricket, owner only).
  // A timer can rebuild a case card after the server commits but before the
  // browser gets a receipt. Keep unresolved requests outside that card.
  const pendingTries = new Map();
  let attemptSession = '';
  function syncAttemptSession() {
    const next = window.ReachAuth?.getToken?.() || '';
    if (attemptSession !== next) pendingTries.clear();
    attemptSession = next;
  }

  async function loadMaintenance() {
    const session = window.ReachAuth?.getToken?.();
    try {
      const data = await call('GET', '/api/cricket/maintenance');
      if (session !== window.ReachAuth?.getToken?.() || jeremyButton.hidden || !jeremyPanel.open || !maintenance.box.open) return;
      rows(maintenance, data.incidents, 'No maintenance incidents.', incident => {
        const target = data.targets[incident.target];
        const symptomNames = incident.symptoms.map(key => data.symptoms[key]);
        const card = el('div', { className: 'cr-card' },
          el('strong', { textContent: symptomNames.join(' · ') }),
          el('div', { className: 'cr-meta', textContent:
            `${incident.id} · ${incident.priority} · ${incident.closed === null ? 'Open' : 'Verified closed'} · ${incident.reports.length} report(s)` }),
          el('div', { textContent: `Jeeves assignment: ${target}` }));
        if (incident.scope) card.append(el('div', { className: 'cr-meta', textContent:
          `Audio desk ${incident.scope}` }));
        if (incident.symptoms.length > 1) {
          card.append(el('div', { className: 'cr-meta', textContent: 'The symptoms share a subsystem. The cause is unverified.' }));
        }
        const latest = incident.checkpoints[0];
        if (latest) {
          const evidence = el('details', {}, el('summary', { textContent: 'Investigation history' }));
          for (const checkpoint of incident.checkpoints) {
            const when = new Date(checkpoint.at * 1000).toLocaleString();
            const details = value => [
              Number.isFinite(value.cpu_percent) ? `CPU ${value.cpu_percent.toFixed(1)}%` : '',
              Number.isFinite(value.memory_percent) ? `memory ${value.memory_percent.toFixed(1)}%` : '',
              Number.isFinite(value.age_seconds) ? `sample age ${value.age_seconds.toFixed(2)} s` : '',
            ].filter(Boolean).join(' · ');
            const facts = Object.entries(checkpoint.observation).map(([key, value]) =>
              typeof value === 'object' && !Array.isArray(value)
                ? `${data.symptoms[key] || data.targets[key] || key} · ${value.state || ''} · ${value.evidence || ''}${details(value) ? ' · ' + details(value) : ''}`
                : `${key}: ${data.targets[value] || value}`);
            evidence.append(el('div', { className: 'cr-meta', textContent:
              `${when} · ${checkpoint.action} · revision ${checkpoint.revision} · ${facts.join(' · ')}` }));
          }
          card.append(evidence);
        }
        if (incident.closed === null) {
          const controls = el('div', { className: 'cr-row' });
          const alternate = incident.target === 'host_resources' ? incident.dependency : 'host_resources';
          if (incident.escalation) card.append(el('div', { className: 'cr-meta', textContent:
            incident.escalation === 'escalated' ? 'Sent to Jeremy' : incident.escalation === 'escalation_superseded'
              ? 'Verified before handoff' : 'Waiting for Jeremy’s intake' }));
          const actions = [
            ['diagnose', 'Run Jeeves check'],
            ['redirect', `Check ${data.targets[alternate]} instead`, alternate],
            ['verify', 'Verify original symptoms'],
          ];
          if (!incident.escalation && latest) actions.push(['escalate', 'Send to Jeremy']);
          for (const [action, label, target] of actions) {
            const button = el('button', { type: 'button', textContent: label });
            button.addEventListener('click', async () => {
              for (const control of controls.children) control.disabled = true;
              try {
                await call('POST', `/api/cricket/maintenance/${incident.id}`,
                  { action, revision: incident.revision, ...(target ? { target } : {}) });
                maintenance.note.textContent = '';
                await loadMaintenance();
                await refresh();
              } catch (error) {
                await loadMaintenance();
                maintenance.note.textContent = error.message;
                for (const control of controls.children) control.disabled = false;
              }
            });
            controls.append(button);
          }
          card.append(controls);
        }
        return card;
      });
    } catch (error) {
      maintenance.note.textContent = error.message;
    }
  }

  function renderJeremy() {
    syncAttemptSession();
    const items = state.jeremy;
    jeremyButton.hidden = cricketLogLink.hidden = memoryLogLink.hidden = !Array.isArray(items);
    forJeremy.box.hidden = maintenance.box.hidden = curiosity.box.hidden = caseLibrary.box.hidden = operatingContext.box.hidden = protocols.box.hidden = jeremyButton.hidden;
    if (jeremyButton.hidden) {
      maintenance.box.open = false;
      maintenance.list.replaceChildren();
      delete maintenance.list.dataset.shape;
      clearProtocolView();
      pendingTries.clear();
    }
    const openRevisions = new Map((Array.isArray(items) ? items : []).filter(i => i.status === 'waiting').map(i => [i.id, i.revision]));
    for (const [id, pending] of pendingTries) {
      if (pending.revision !== openRevisions.get(id)) pendingTries.delete(id);
    }
    if (jeremyButton.hidden && jeremyPanel.open) jeremyPanel.close();
    if (!Array.isArray(items)) return;
    if (jeremyPanel.open && maintenance.box.open) loadMaintenance();
    const open = items.filter(i => i.status === 'waiting');
    forJeremy.heading.textContent = `Cases (${open.length} open)`;
    rows(forJeremy, items, 'Nothing for Jeremy.', i => {
      const card = el('div', { className: 'cr-card' },
        el('div', { textContent: `${i.from} · ${i.urgency}${i.times > 1 ? ` · ${i.times} times` : ''} · ${i.subject}` }),
        el('div', { className: 'cr-meta', textContent: i.summary }));
      card.dataset.item = i.id;
      const provenance = el('details', {}, el('summary', { textContent: 'Incident and report references' }));
      provenance.append(el('p', { className: 'cr-meta', textContent:
        'Reports of the same occurrence must share one incident reference. Different report IDs alone do not prove different incidents. Linking this item applies to future attempts; earlier evidence needs a recorded correction.' }));
      const source = el('input', { type: 'text', maxLength: 80, value: i.incident_source || 'owner' });
      source.setAttribute('aria-label', `Incident reference source for ${i.id}`);
      const reference = el('input', { type: 'text', maxLength: 160, value: i.incident_ref || '', placeholder: 'Incident reference' });
      reference.setAttribute('aria-label', `Incident reference for ${i.id}`);
      const reason = el('input', { type: 'text', maxLength: 600, placeholder: 'Why these reports describe this occurrence' });
      reason.setAttribute('aria-label', `Reason for incident link ${i.id}`);
      provenance.append(el('p', { className: 'cr-meta', textContent: i.incident_ref
        ? `Current incident: ${i.incident_source} / ${i.incident_ref}`
        : 'Incident identity is unverified. Its history is kept, but it cannot count as an independent success.' }),
        el('div', { className: 'cr-row' }, source, reference, reason),
        press(forJeremy, 'Save incident link', `/api/cricket/jeremy/${encodeURIComponent(i.id)}/incident`,
          () => ({ incident_source: source.value, incident_ref: reference.value, reason: reason.value, revision: i.revision }),
          'Incident link saved. Earlier attempts retain their original evidence.'),
        el('div', { className: 'cr-meta', textContent: `Intake report: ${i.id}. ` +
          (i.reports || []).map(r => `${r.source}: ${r.ref}`).join('; ') }));
      card.append(provenance);
      if (i.check) card.append(el('div', { className: 'cr-meta', textContent: i.check }));
      if (i.maintenance_verification) {
        const proof = i.maintenance_verification;
        const when = new Date(proof.verified_at * 1000).toLocaleString();
        card.append(el('div', { className: 'cr-meta' },
          el('strong', { textContent: 'Maintenance recovery verified' }),
          el('div', { textContent: `${proof.incident_id} · ${when}` }),
          ...proof.symptoms.map(fact => el('div', { textContent: fact.evidence }))));
      }
      if (i.operating_context && i.operating_context.snapshot_id) {
        const saved = el('details', {}, el('summary', { textContent: 'System observation when this case arrived' }));
        saved.append(contextView(i.operating_context));
        card.append(saved);
      }
      // Jeremy's case memory (modules/jeremy_cases.py): what was tried on this one, and what worked before
      (i.tried || []).forEach(t => {
        const line = el('div', { className: 'cr-meta', textContent: `Tried ${t.n}: ${t.course} (${t.result_words})`
          + (t.undone ? `. Undone${t.undone_how ? `: ${t.undone_how}` : ''}.` : '') });
        // A failed try is undone before the next (blueprint 9.3): its undo is named, and saying it was done opens the next try
        if (i.status !== 'done' && (t.result === 'red' || t.result === 'partial') && t.undo && !t.undone) {
          line.append(' ', el('span', { textContent: `Undo it first: ${t.undo}.` }), ' ',
            press(forJeremy, 'It was undone', `/api/cricket/jeremy/${encodeURIComponent(i.id)}/undone`, { try: t.n },
                  'Kept: that try was undone. The next try can go ahead.'));
        }
        if (i.done_try === t.id && t.result === 'green' && !t.undone) {
          line.append(' ', press(forJeremy, 'Record reversal', `/api/cricket/jeremy/${encodeURIComponent(i.id)}/undone`,
                                 { try: t.n }, 'The reversal was recorded.'));
        }
        if (i.status !== 'done' && t.result === 'unknown') {
          const path = `/api/cricket/jeremy/${encodeURIComponent(i.id)}/settle`;
          for (const [result, label] of [['green', 'Worked'], ['red', 'Didn’t work'], ['partial', 'Partly worked']]) {
            line.append(' ', press(forJeremy, label, path, { try: t.n, result }, 'Outcome recorded.'));
          }
        }
        const kept = t.evidence || {};
        const original = t.original_evidence || {};
        const context = kept.evidence_context ? JSON.parse(kept.evidence_context) : null;
        const correction = el('details', {}, el('summary', { textContent: `Evidence for try ${t.n}` }));
        correction.append(el('p', { textContent: context
          ? `Recorded situation: ${context.situation}. ${context.detail || ''}`
          : 'The original situation detail was not recorded. It remains unknown.' }),
          el('p', { textContent: `Original incident: ${original.incident_source || 'unknown'} / ${original.incident_ref || 'unknown'}. ` +
            `Current evidence link: ${kept.incident_source || 'unknown'} / ${kept.incident_ref || 'unknown'}.` }));
        (kept.corrections || []).forEach(c => correction.append(el('p', { className: 'cr-meta',
          textContent: `Correction by ${c.by}: ${c.reason}` })));
        const correctedSource = el('input', { type: 'text', maxLength: 80, value: kept.incident_source || i.incident_source || 'owner' });
        correctedSource.setAttribute('aria-label', `Corrected incident source for try ${t.n} in ${i.id}`);
        const correctedRef = el('input', { type: 'text', maxLength: 160, value: kept.incident_ref || i.incident_ref || '' });
        correctedRef.setAttribute('aria-label', `Corrected incident reference for try ${t.n} in ${i.id}`);
        const correctedSituation = el('input', { type: 'text', maxLength: 200, value: context?.situation || '', placeholder: 'Situation at the time of this attempt' });
        correctedSituation.setAttribute('aria-label', `Corrected situation for try ${t.n} in ${i.id}`);
        const correctedDetail = el('input', { type: 'text', maxLength: 400, value: context?.detail || '', placeholder: 'Program observation at that time' });
        correctedDetail.setAttribute('aria-label', `Corrected detail for try ${t.n} in ${i.id}`);
        const correctionReason = el('input', { type: 'text', maxLength: 600, placeholder: 'Evidence and reason for this correction' });
        correctionReason.setAttribute('aria-label', `Evidence correction reason for try ${t.n} in ${i.id}`);
        correction.append(el('p', { className: 'cr-meta', textContent:
          'A correction preserves the original observation. Use only the program’s situation and observation, never a person’s private words. It does not change the time or procedure originally tried.' }),
          el('div', { className: 'cr-row' }, correctedSource, correctedRef, correctedSituation, correctedDetail, correctionReason),
          press(forJeremy, 'Record evidence correction', `/api/cricket/jeremy/${encodeURIComponent(i.id)}/evidence-correction`, () => ({
            try: t.n, expected: kept.correction || 0, reason: correctionReason.value,
            incident_source: correctedSource.value, incident_ref: correctedRef.value,
            ...(correctedSituation.value ? { situation: correctedSituation.value, detail: correctedDetail.value } : {})
          }), 'Correction recorded beside the original evidence.'));
        line.append(correction);
        card.append(line);
      });
      if (i.status === 'done') {
        card.append(el('div', { className: 'cr-meta', textContent: `Done by ${i.done_by}: ${i.outcome}` }));
        return card;
      }
      const outcome = el('input', { type: 'text', maxLength: 400, placeholder: 'What was tried' });
      let selectedCourse = null;
      outcome.setAttribute('aria-label', `What was tried about ${i.subject}`);
      const suggest = i.suggest;
      if (suggest?.unattributed_history) card.append(el('p', { className: 'cr-meta', textContent:
        `The case store also holds ${suggest.unattributed_history} earlier attempt reports whose original context was not recorded. They remain in their case histories and are not matched to this situation.` }));
      if (suggest && suggest.courses && suggest.courses.length) {
        const before = el('div', { className: 'cr-meta cr-before' }, el('div', { textContent: `Repair options (${suggest.basis})` }));
        suggest.courses.forEach(c => {
          const use = el('button', { type: 'button', textContent: 'Use this' });
          use.setAttribute('aria-label', `Use: ${c.course}`);
          use.addEventListener('click', () => {
            outcome.value = c.course;
            selectedCourse = c;
            outcome.focus();
          });
          const evidence = c.current_evidence;
          const current = evidence?.known_cases
            ? `. Current build: ${evidence.worked} worked, ${evidence.failed} failed, ${evidence.partly} partly`
            : '';
          const qualification = c.check && !c.here ? `. ${c.check.do}: ${c.check.why}` : '';
          const excluded = Object.keys(evidence?.excluded || {}).length
            ? `. Evidence limits: ${Object.keys(evidence.excluded).join('; ')}` : '';
          before.append(el('div', { className: 'cr-row' },
            el('span', { textContent: `${c.course}: ${c.said}, ${c.how_sure}${current}${qualification}${excluded}${c.here ? `. Already tried on this one: ${c.here}` : ''}` }), use));
        });
        card.append(before);
        if (suggest.next && suggest.next.said) card.append(el('div', { className: 'cr-meta cr-next', textContent: suggest.next.said }));
      } else if (suggest) {
        card.append(el('div', { className: 'cr-meta', textContent: suggest.said }));
      }
      ((suggest && suggest.dug && suggest.dug.came_from) || []).forEach(step => card.append(
        el('div', { className: 'cr-meta', textContent: `${step.why.split(':')[0][0].toUpperCase()}${step.why.split(':')[0].slice(1)}: ${step.situation}` })));
      const pending = pendingTries.get(i.id);
      if (pending) outcome.value = pending.course;
      const tried = path => (result, label, done) => {
        let sent;
        return press(forJeremy, label, path, () => {
          syncAttemptSession();
          const prior = pendingTries.get(i.id);
          sent = prior && prior.revision === i.revision && prior.result === result && prior.course === outcome.value
            ? prior : { course: outcome.value, result, revision: i.revision,
              ...(selectedCourse?.course === outcome.value ? {
                action: selectedCourse.action || '',
                ...(typeof selectedCourse.undo === 'string' ? { undo: selectedCourse.undo } : {})
              } : {}),
              operation_id: crypto.getRandomValues(new Uint32Array(4)).join('-') };
          pendingTries.set(i.id, sent);
          return sent;
        }, reply => {
          if (pendingTries.get(i.id) === sent) pendingTries.delete(i.id);
          return typeof done === 'function' ? done(reply) : done;
        });
      };
      const at = tried(`/api/cricket/jeremy/${encodeURIComponent(i.id)}/tried`);
      card.append(el('div', { className: 'cr-row' }, outcome),
        el('div', { className: 'cr-row' },
          at('green', 'Worked', reply => reply.kept_open
            ? 'Result kept in case history. The current incident is still open.'
            : 'Done. Kept in Jeremy’s case memory as worked.'),
          at('partial', 'Partly', 'Kept open. Jeremy’s case memory has it as partly worked.'),
          at('red', 'Didn’t work', 'Kept open for the next try. Jeremy’s case memory has it as didn’t work.'),
          at('unknown', 'Not sure yet', 'Kept open until the outcome is known.')));
      return card;
    });
  }

  function motionDetail(row) {
    const facts = row.facts;
    if (row.system !== "motion" || !Number.isInteger(facts?.recent_frames)) return "";
    const receipt = {
      accepted: " The renderer accepted recent avatar motion.",
      rejected: " The renderer refused recent avatar motion.",
      awaiting: " No recent avatar motion receipt from the renderer.",
      disconnected: " The avatar motion channel is disconnected."
    }[facts.renderer_receipt] || "";
    if (!facts.recent_frames) return " No tracking samples in the preceding second." + receipt;
    const guidance = {
      sanitize_or_reacquire_motion_frame: " Check the motion input or capture the frame again.",
      use_primary_body_intent_only: " Use the main body movement until tracking returns."
    };
    const advice = Object.keys(guidance).filter(hint => facts.tracking_guidance?.includes(hint))
      .map(hint => guidance[hint]).join("");
    return " Avatar tracking applied " + facts.applied_segments + "/" + facts.expected_segments +
      " segments. Dropped segments: " + facts.dropped_segments +
      ". Invalid channels: " + facts.invalid_channels + "." + receipt + advice;
  }

  function contextView(context) {
    const time = new Date(context.observed_at * 1000).toLocaleString();
    const words = value => value === true ? 'yes' : value === false ? 'no' : 'not checked';
    return el('div', { className: 'cr-meta' },
      el('p', { textContent: `Observed ${time}. This describes system state; it does not authorize actions.` }),
      el('ul', {}, ...(context.systems || []).map(s => el('li', {
        textContent: `${s.system.replaceAll('_', ' ')}: initialized ${words(s.initialized)}; available ${words(s.available)}; output verified ${words(s.output_verified)}.` + motionDetail(s)
      }))));
  }

  function loadMemorySection(section, path, mayRead, renderSection) {
    let generation = 0;
    section.box.addEventListener('toggle', async () => {
      const request = ++generation;
      if (!section.box.open || !jeremyPanel.open || !mayRead()) return;
      section.note.textContent = 'Loading…';
      try {
        const data = await call('GET', path);
        if (request !== generation || !section.box.open || !jeremyPanel.open || !mayRead()) return;
        renderSection(data);
        section.note.textContent = '';
      } catch (error) {
        if (request === generation && section.box.open && jeremyPanel.open && mayRead()) {
          section.note.textContent = error.message;
        }
      }
    });
  }

  loadMemorySection(operatingContext, '/api/jeremy/operating-context', () => Array.isArray(state?.jeremy), data => {
    operatingContext.list.replaceChildren(contextView(data.context));
  });

  // Explicit protocol edits retain the words and compare the revision actually read.
  const protocolForm = el('form', { method: 'post', action: '/api/jeremy/protocols', className: 'cr-list' });
  protocolForm.setAttribute('aria-label', 'Revise a protocol');
  const protocolTopic = el('input', { id: 'jeremyProtocolTopic', name: 'topic', type: 'text', required: true, maxLength: 120 });
  const protocolScope = el('input', { id: 'jeremyProtocolScope', name: 'scope', type: 'text', required: true, maxLength: 120, value: 'global' });
  for (const input of [protocolTopic, protocolScope]) {
    input.setAttribute('autocapitalize', 'none'); input.setAttribute('autocorrect', 'off'); input.spellcheck = false;
  }
  const protocolRead = el('button', { type: 'button', textContent: 'Read current protocol' });
  const protocolCurrent = el('div', { className: 'cr-meta', id: 'jeremyProtocolCurrent' });
  const protocolOperation = el('select', { id: 'jeremyProtocolOperation', name: 'operation', required: true },
    el('option', { value: '', textContent: 'Choose what this change means' }),
    ...[['establish', 'Establish a rule'], ['supplement', 'Add to a rule'], ['replace', 'Replace selected entries'],
        ['retract', 'Retract selected entries'], ['archive', 'Keep this text as a reference'], ['clarify', 'Clarify selected entries']]
      .map(([value, textContent]) => el('option', { value, textContent })));
  const protocolTargets = el('input', { id: 'jeremyProtocolTargets', name: 'target_ids', type: 'text', maxLength: 1000 });
  protocolTargets.setAttribute('inputmode', 'numeric');
  const protocolText = el('textarea', { id: 'jeremyProtocolText', name: 'content', rows: 5, required: true, maxLength: 20000 });
  const protocolSave = el('button', { type: 'submit', textContent: 'Save protocol revision' });
  const protocolHint = el('p', { id: 'jeremyProtocolHint', className: 'cr-meta',
    textContent: 'Read the current revision first. Entry IDs identify the clauses to change. Keeping a reference leaves the active rule intact. Original entries remain in history. Automatic answers currently use the global scope; other scopes are not applied automatically.' });
  protocolTargets.setAttribute('aria-describedby', protocolHint.id);
  const field = (label, input) => el('div', { className: 'cr-list' }, el('label', { htmlFor: input.id, textContent: label }), input);
  const protocolFields = el('fieldset', { className: 'cr-list' }, el('legend', { textContent: 'Revise a protocol' }));
  protocolFields.append(field('Topic (required)', protocolTopic), field('Scope (required)', protocolScope), protocolRead,
    protocolCurrent, protocolHint, field('Change (required)', protocolOperation),
    field('Entry IDs, separated by commas', protocolTargets), field('Exact text or revision note (required)', protocolText), protocolSave);
  protocolForm.append(protocolFields);
  protocols.box.insertBefore(protocolForm, protocols.list);
  let loadedProtocol = null, protocolReadGeneration = 0, protocolSaving = false;
  function clearProtocolView() {
    loadedProtocol = null; ++protocolReadGeneration;
    protocolCurrent.replaceChildren(); protocols.list.replaceChildren();
    protocols.note.textContent = ''; protocolText.value = ''; protocolTargets.value = '';
  }
  function showProtocol(view, history = []) {
    loadedProtocol = { topic: view.topic, scope: view.scope, revision: view.revision };
    const text = el('div', { textContent: view.content || (view.status === 'ambiguous'
      ? 'Unresolved entries: Jeremy will not answer from this rule until its meaning is resolved.' : 'No active rule.') });
    text.style.whiteSpace = 'pre-wrap';
    protocolCurrent.replaceChildren(el('p', { textContent: `Revision ${view.revision} · ${view.status}. Active entries: ${(view.active_ids || []).join(', ') || 'none'}. Clarifications: ${(view.clarification_ids || []).join(', ') || 'none'}. Unresolved entries: ${(view.unresolved_ids || []).join(', ') || 'none'}.` }), text);
    if (history.length) {
      const details = el('details', {}, el('summary', { textContent: 'Retained protocol history' }));
      details.append(el('ul', {}, ...history.map(entry => {
        const date = new Date(entry.created_at * 1000).toLocaleString();
        const line = el('li', { textContent: `Entry ${entry.id} · ${entry.operation || 'legacy'} · ${entry.source || 'source unknown'} · ${date}: ${entry.content}` });
        line.style.whiteSpace = 'pre-wrap'; return line;
      })));
      protocolCurrent.append(details);
    }
  }
  async function readProtocol() {
    if (protocolSaving) return;
    if (!protocolTopic.reportValidity() || !protocolScope.reportValidity()) return;
    const topic = protocolTopic.value, scope = protocolScope.value;
    const generation = ++protocolReadGeneration;
    try {
      const data = await call('GET', `/api/jeremy/protocols?topic=${encodeURIComponent(topic)}&scope=${encodeURIComponent(scope)}`);
      if (generation !== protocolReadGeneration || topic !== protocolTopic.value || scope !== protocolScope.value || jeremyButton.hidden) return;
      showProtocol(data.view, data.history);
      protocols.note.textContent = `Read revision ${data.view.revision}.`;
    } catch (error) { if (generation === protocolReadGeneration) protocols.note.textContent = error.message; }
  }
  protocolRead.addEventListener('click', readProtocol);
  for (const input of [protocolTopic, protocolScope]) input.addEventListener('input', () => {
    loadedProtocol = null; ++protocolReadGeneration;
    protocolCurrent.replaceChildren();
  });
  protocolTargets.addEventListener('input', () => protocolTargets.setCustomValidity(''));
  protocolForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (!loadedProtocol || loadedProtocol.topic !== protocolTopic.value || loadedProtocol.scope !== protocolScope.value) {
      protocols.note.textContent = 'Read this topic and scope before saving a revision.'; protocolRead.focus(); return;
    }
    const targetWords = protocolTargets.value.trim();
    const ids = targetWords ? targetWords.split(',').map(value => Number(value.trim())) : [];
    if (ids.some(value => !Number.isSafeInteger(value) || value < 1)) {
      protocolTargets.setCustomValidity('Use positive entry IDs separated by commas.'); protocolTargets.reportValidity(); return;
    }
    if (protocolSaving) return;
    ++protocolReadGeneration;
    protocolSaving = protocolFields.disabled = true;
    try {
      const result = await call('POST', '/api/jeremy/protocols', { ...loadedProtocol,
        expected_revision: loadedProtocol.revision, operation: protocolOperation.value,
        target_ids: ids, content: protocolText.value });
      if (!token() || jeremyButton.hidden) { clearProtocolView(); return; }
      showProtocol(result.view);
      protocols.note.textContent = `Saved entry ${result.entry_id}, revision ${result.view.revision}. Earlier entries remain in history.`;
      protocolText.value = ''; protocolTargets.value = ''; protocolOperation.value = '';
    } catch (error) {
      protocols.note.textContent = `Not saved: ${error.message} Your text is still here. Read the protocol again if its revision changed.`;
    } finally { protocolSaving = protocolFields.disabled = false; }
  });
  loadMemorySection(protocols, '/api/jeremy/protocols', () => Array.isArray(state?.jeremy), data => {
    protocols.list.replaceChildren(...(data.views || []).map(view => {
      const choose = el('button', { type: 'button', textContent: `Read ${view.topic} (${view.status})` });
      choose.addEventListener('click', () => {
        if (protocolSaving) return;
        protocolTopic.value = view.topic; protocolScope.value = view.scope; loadedProtocol = null; readProtocol();
      });
      return choose;
    }));
  });

  const curiosityPath = '/api/cricket/jeremy/curiosity';
  const projectName = el('input', { maxLength: 160, placeholder: 'Shelved project', required: true });
  projectName.setAttribute('aria-label', 'Shelved project');
  const projectForm = el('form', { className: 'cr-row' }, projectName,
    el('button', { type: 'submit', textContent: 'Add to passive' }));
  curiosity.box.insertBefore(projectForm, curiosity.list);
  projectForm.addEventListener('submit', async event => {
    event.preventDefault();
    const project = projectName.value.trim();
    const submit = projectForm.querySelector('button');
    submit.disabled = true;
    try {
      await call('POST', curiosityPath, { project, lane: 'passive' });
      if (projectName.value.trim() === project) projectName.value = '';
      await showCuriosity(0);
    } catch (error) {
      curiosity.note.textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
  let curiosityRequest = 0;
  async function showCuriosity(offset, entry, lane) {
    const request = ++curiosityRequest;
    const visible = () => request === curiosityRequest && curiosity.box.open &&
      jeremyPanel.open && Array.isArray(state?.jeremy);
    if (!visible()) return;
    curiosity.note.textContent = 'Loading…';
    try {
      if (entry) await call('POST', curiosityPath, { id: entry.id, version: entry.version, lane });
      const page = await call('GET', curiosityPath + '?offset=' + offset);
      if (!visible()) return;
      const control = (label, action) => el('button', { type: 'button', textContent: label, onclick: action });
      const date = seconds => new Date(seconds * 1000).toLocaleString();
      curiosity.list.replaceChildren(control('Refresh', () => showCuriosity(offset)));
      if (offset) curiosity.list.append(control('Previous', () => showCuriosity(offset - 50)));
      for (const item of page.entries) {
        const active = item.lane === 'active';
        const due = item.due * 1000 <= Date.now() ? 'due at next idle opportunity' : 'due ' + date(item.due);
        curiosity.list.append(el('div', { className: 'cr-card' },
          el('strong', { textContent: item.situation }),
          el('div', { textContent: (active ? 'Active' : 'Passive') + ' · ' + item.status + ' · ' + due }),
          el('div', { className: 'cr-meta', textContent: item.checked == null ?
            'Awaiting first review' : date(item.checked) + ' · ' + item.note }),
          control(active ? 'Move to passive (3 days)' : 'Move to active (5 minutes)',
            () => showCuriosity(offset, item, active ? 'passive' : 'active'))));
        if (item.source === 'project') {
          const requestPlan = control('Request blueprint', async () => {
            if (!visible()) return;
            requestPlan.disabled = true;
            try {
              await call('POST', '/api/cricket/jeremy/blueprints', {project_id: item.id, version: item.version});
              if (!visible()) return;
              requestPlan.textContent = 'Queued for next idle review';
              curiosity.note.textContent = 'Look for the private pitch in Host Line. No work authorized.';
            } catch (error) {
              if (visible()) curiosity.note.textContent = error.message;
              requestPlan.disabled = false;
            }
          });
          curiosity.list.lastElementChild.append(requestPlan);
        }
      }
      if (page.more) curiosity.list.append(control('Next', () => showCuriosity(offset + 50)));
      curiosity.note.textContent = page.entries.length ? '' : 'No follow-ups on this page.';
    } catch (error) {
      if (visible()) curiosity.note.textContent = error.message;
    }
  }
  curiosity.box.addEventListener('toggle', () => showCuriosity(0));

  loadMemorySection(caseLibrary, '/api/cricket/jeremy/library', () => Array.isArray(state?.jeremy), data => {
    const result = { green: 'Worked', red: 'Didn’t work', partial: 'Partly worked', unknown: 'Outcome unknown' };
    rows(caseLibrary, data.recent || [], 'No case history yet.', entry => {
      const tries = (entry.tries || []).map(attempt => el('div', {
        className: 'cr-said', textContent: `${attempt.course} — ${result[attempt.result] || 'Outcome unknown'}`,
      }));
      return el('div', { className: 'cr-card' },
        el('strong', { textContent: entry.situation }),
        el('div', { className: 'cr-meta', textContent: entry.status === 'closed' ? 'Closed' : 'Open' }),
        ...tries);
    });
  });

  const memoryGroups = new Map([
    ['jeremy', jeremyStores], ['jeremy_cases', jeremyStores],
    ['vessel', alexStores], ['alex_core', alexStores],
  ]);
  let memoryLoad = 0;

  function clearMemoryStores() {
    memoryLoad++;
    for (const group of [jeremyStores, alexStores, otherStores]) group.replaceChildren();
    storeStatus.textContent = '';
  }

  async function loadMemoryStores() {
    clearMemoryStores();
    const request = memoryLoad;
    storeStatus.textContent = 'Loading memory stores…';
    try {
      const data = await call('GET', '/api/pubpartner/memory');
      if (request !== memoryLoad || !memoryPanel.open || !mine?.owner) return;
      for (const store of data.stores || []) {
        const group = memoryGroups.get(store.id) || otherStores;
        const status = store.ok === false ? 'Needs attention' : store.ok === true ? 'Available' : 'Status unavailable';
        group.append(el('div', { className: 'cr-card' }, el('strong', { textContent: store.label }),
          el('div', { className: 'cr-said', textContent: store.holds || '' }),
          el('div', { className: 'cr-meta', textContent: status })));
      }
      storeStatus.textContent = data.stores?.length ? '' : 'No memory stores reported.';
    } catch (error) {
      if (request === memoryLoad && memoryPanel.open && mine?.owner) storeStatus.textContent = error.message;
    }
  }

  // Memory requests (modules/memory_access.py). The user, 2026-12-13: "If they want access to a specific memory, they
  // can request it from Jeremy. And Jeremy can raise it to the person. And if the person authorizes it, then they can
  // see it." The person deciding sees the memory; the person asking sees it only after a yes.
  const STATUS_WORDS = { asked: 'waiting for Jeremy', raised: 'waiting for the person it belongs to', allowed: 'allowed', declined: 'declined' };
  function askForm() {
    const character = el('input', { type: 'text', maxLength: 128, placeholder: 'Which character' });
    character.setAttribute('aria-label', 'Which character’s memory');
    const which = el('input', { type: 'text', maxLength: 400, placeholder: 'Which memory you mean, in a few words' });
    which.setAttribute('aria-label', 'Which memory you mean');
    const send = press(memoryAsks, 'Ask Jeremy', '/api/memory/access', () => ({ character: character.value.trim(), why: which.value.trim() }),
                       'Sent. Jeremy asks the person it belongs to; only their yes opens it.');
    return el('div', { className: 'cr-row cr-memory-ask' }, character, which, send);
  }
  function renderMemory() {
    const m = memoryAccess;
    const items = [];
    if (m) {
      (m.to_decide || []).forEach(r => items.push({ kind: 'decide', r }));
      (m.to_raise || []).forEach(r => items.push({ kind: 'raise', r }));
      (m.mine || []).forEach(r => items.push({ kind: 'mine', r }));
    }
    memoryAsks.box.hidden = !m;                                   // anyone signed in can ask
    if (!memoryAsks.box.querySelector('.cr-memory-ask')) memoryAsks.box.insertBefore(askForm(), memoryAsks.list);
    const waiting = items.filter(i => i.kind !== 'mine').length;
    memoryAsks.heading.textContent = `Memory requests${waiting ? ` (${waiting} for you)` : ''}`;
    rows(memoryAsks, items, 'No memory requests.', ({ kind: k, r }) => {
      const card = el('div', { className: 'cr-card' });
      card.dataset.memoryRequest = r.id;
      card.dataset.kind = k;
      if (k === 'decide') {
        card.append(el('div', { textContent: `${r.asker} asks to see one of ${r.character}'s memories.` }),
          el('div', { className: 'cr-meta', textContent: r.content ? `The memory: ${r.content}` : 'The memory itself is no longer kept.' }),
          ...(r.why ? [el('div', { className: 'cr-meta', textContent: `Why: ${r.why}` })] : []),
          el('div', { className: 'cr-row' },
            press(memoryAsks, 'Allow', `/api/memory/access/${encodeURIComponent(r.id)}/decide`, { allow: true }, 'Allowed. They can see that one memory.'),
            press(memoryAsks, 'Decline', `/api/memory/access/${encodeURIComponent(r.id)}/decide`, { allow: false }, 'Declined. It stays closed to them.')));
      } else if (k === 'raise') {
        const which = el('input', { type: 'text', maxLength: 64, placeholder: 'Which memory (its id)', value: r.memory || '' });
        which.setAttribute('aria-label', `Which memory request ${r.id} means`);
        const who = el('input', { type: 'text', maxLength: 128, placeholder: 'Whose memory is it? (their account name)' });
        who.setAttribute('aria-label', `Whose memory request ${r.id} is about`);
        card.append(el('div', { textContent: `${r.asker} asks to see one of ${r.character}'s memories.` }),
          ...(r.why ? [el('div', { className: 'cr-meta', textContent: `Which one, in their words: ${r.why}` })] : []),
          el('div', { className: 'cr-row' }, which, who,
            press(memoryAsks, 'Ask them', `/api/memory/access/${encodeURIComponent(r.id)}/raise`,
                  () => ({ person: who.value.trim(), memory: which.value.trim() }), 'Asked. Only their yes opens it.')));
      } else {
        card.append(el('div', { textContent: `You asked to see one of ${r.character}'s memories: ${STATUS_WORDS[r.status] || r.status}.` }));
        if (r.status === 'allowed') {
          const shown = el('div', { className: 'cr-meta' });
          const open = el('button', { type: 'button', textContent: 'Open it' });
          open.addEventListener('click', async () => {
            try { shown.textContent = (await call('GET', `/api/memory/access/${encodeURIComponent(r.id)}/memory`)).memory.content; }
            catch (error) { shown.textContent = `Not opened: ${error.message}`; }
          });
          card.append(el('div', { className: 'cr-row' }, open), shown);
        }
      }
      return card;
    });
  }

  // The investigation at three reports (modules/investigation.py). The user, 2026-12-04: "is this a system error? Is
  // this a hack job? Is this a virus? And they start going through that checklist." The trace says where commands came
  // from ("came from this account"), never who did it.
  function renderInvestigations() {
    const v = investigationsState;
    lookingInto.box.hidden = !v;
    if (!v) return;
    const open = v.items.filter(i => i.status === 'open');
    lookingInto.heading.textContent = `Looking into it${open.length ? ` (${open.length})` : ''}`;
    rows(lookingInto, v.items, 'Nothing being looked into.', i => {
      const card = el('div', { className: 'cr-card' });
      card.dataset.investigation = i.id;
      const path = `/api/cricket/investigations/${encodeURIComponent(i.id)}`;
      card.append(el('div', { textContent: `${i.people.length} different people reported what may be the same problem${i.room ? ` in ${i.room}` : ''}.` }),
        el('div', { className: 'cr-meta', textContent: `Who reported it: ${i.people.join(', ')}` }));
      if (i.status !== 'open') {
        card.append(el('div', { className: 'cr-meta', textContent: `Decided by ${i.decided_by}: ${i.outcome_words}${i.account ? ` (account ${i.account})` : ''}.` }));
        return card;
      }
      for (const [item, question] of Object.entries(v.checks)) {
        const now = i.checks[item] || '';
        card.append(el('div', { className: 'cr-row' }, el('span', { textContent: `${question} ${now ? now.charAt(0).toUpperCase() + now.slice(1) + '.' : 'Not checked yet.'}` }),
          press(lookingInto, 'Yes', path + '/check', { item, answer: 'yes' }, 'Marked.'),
          press(lookingInto, 'No', path + '/check', { item, answer: 'no' }, 'Marked.')));
      }
      const traced = el('div', { className: 'cr-meta cr-trace' });
      const traceButton = el('button', { type: 'button', textContent: 'Trace the commands' });
      traceButton.addEventListener('click', async () => {
        try {
          const t = await call('GET', path + '/trace');
          traced.replaceChildren(el('div', { textContent: t.reading }), ...t.commands.map(c => el('div', {
            textContent: `Came from account ${c.account || 'unknown'}${c.address ? `, address ${c.address}` : ''}: ${c.actions.join(', ').toLowerCase()} reached ${c.people.join(', ')} (${c.count} time${c.count === 1 ? '' : 's'}).`
              + (c.accounts_at_address.length > 1 ? ` Accounts seen at this address: ${c.accounts_at_address.join(', ')}.` : '') })));
        } catch (error) { traced.textContent = `Not traced: ${error.message}`; }
      });
      const outcome = el('select', {}, ...Object.entries(v.outcomes).map(([k, words]) => el('option', { value: k, textContent: words })));
      outcome.setAttribute('aria-label', 'What it was');
      const account = el('input', { type: 'text', maxLength: 80, placeholder: 'Account the commands came from' });
      account.setAttribute('aria-label', 'Account the commands came from');
      card.append(el('div', { className: 'cr-row' }, traceButton), traced,
        el('div', { className: 'cr-row' }, outcome, account,
          press(lookingInto, 'Decide', path + '/decide', () => ({ outcome: outcome.value, account: account.value.trim() }), 'Decided. It is in the security log.')));
      return card;
    });
  }

  // Cricket Cadets (modules/cricket_cadets.py). The user, 2026-12-13: "Basically, the shift is to follow orders.
  // Complexities of orders." The director or the owner puts a Cadet on the switcher and writes its order one step a
  // line; the Cadet works it through the console's own studio actions and lets go if anyone switches by hand.
  // A Cadet goes on the switcher or on one camera of its own (the plan, step 8); one Cadet per piece.
  const equipment = el('select', { id: 'cricketCadetEquipment' });
  equipment.setAttribute('aria-label', 'What the Cadet runs');
  function putOnForm() {
    const name = el('input', { type: 'text', maxLength: 40, placeholder: 'Cadet’s name' });
    name.setAttribute('aria-label', 'Cadet’s name');
    return el('div', { className: 'cr-row cr-cadet-new' }, name, equipment,
      press(cadets, 'Put on', '/api/cricket/cadets', () => ({ name: name.value.trim(), equipment: equipment.value || 'switcher' }),
            'Put on. Give it an order below.'));
  }
  function fillEquipment(v) {
    const options = [['switcher', 'The switcher']].concat(v.cameras.map(c => [`camera:${c.id}`, `Camera ${c.id}`]));
    const shape = JSON.stringify(options);
    if (equipment.dataset.shape === shape) return;
    const chosen = equipment.value;
    equipment.dataset.shape = shape;
    equipment.replaceChildren(...options.map(([value, label]) => el('option', { value, textContent: label })));
    if (options.some(o => o[0] === chosen)) equipment.value = chosen;
  }
  // Who is here and who is talking or moving, as the Cadets see it (the plan, steps 2 and 4).
  const whoHere = el('details', { className: 'cr-cadet-who' }, el('summary', { textContent: 'Who the Cadets can see' }));
  const whoList = el('div', { className: 'cr-list' });
  whoHere.append(whoList);
  function renderWho(v) {
    const who = v.who;
    whoHere.hidden = !who;
    if (!who) return;
    const people = who.people.map(p => `${p.name}${p.room ? ` (${p.room})` : ''}: ${p.left_out ? `left out: ${p.left_out}` : [p.talking ? 'talking' : '', p.moving ? 'moving' : '', p.metres ? 'on the stage' : 'not on the stage'].filter(Boolean).join(', ')}`);
    const feed = who.feed.slice(-6).reverse().map(e => `${e.name} ${e.what}`);
    const shape = JSON.stringify([people, feed]);
    if (whoList.dataset.shape === shape) return;
    whoList.dataset.shape = shape;
    whoList.replaceChildren(
      ...(people.length ? people.map(t => el('div', { className: 'cr-meta', textContent: t })) : [el('div', { className: 'cr-meta', textContent: 'Nobody is here.' })]),
      el('div', { className: 'cr-meta', textContent: feed.length ? `Lately: ${feed.join(' · ')}` : '' }));
  }
  function composer(c) {
    if (composers.has(c.name)) return composers.get(c.name);
    const lines = el('textarea', { rows: 5, maxLength: 4000, placeholder: 'One step a line, like:\npreview cam_2\ncut\nhold 8\ncue after the intro\ntake cam_1' });
    lines.setAttribute('aria-label', `Order for Cadet ${c.name}, one step a line`);
    const transition = el('select', {}, el('option', { value: 'cut', textContent: 'Cut' }), el('option', { value: 'dissolve', textContent: 'Dissolve' }));
    transition.setAttribute('aria-label', 'How the Cadet changes shots');
    const dissolve = el('input', { type: 'number', min: 0, max: 4000, step: 100, value: 600 });
    dissolve.setAttribute('aria-label', 'Dissolve length in milliseconds');
    const hold = el('input', { type: 'number', min: 0, max: 600, step: 1, value: 0 });
    hold.setAttribute('aria-label', 'Seconds to hold each shot it takes');
    const repeat = el('input', { type: 'number', min: 1, max: 50, step: 1, value: 1 });
    repeat.setAttribute('aria-label', 'How many times to run the order');
    const give = press(cadets, 'Give the order', `/api/cricket/cadets/${encodeURIComponent(c.name)}/orders`, () => ({
      text: lines.value, repeat: parseInt(repeat.value, 10) || 1,
      style: { transition: transition.value, dissolve_ms: parseInt(dissolve.value, 10) || 0, hold_after_take: parseFloat(hold.value) || 0 } }),
      `Cadet ${c.name} is following the order.`);
    const box = el('div', { className: 'cr-cadet-order' }, lines,
      el('div', { className: 'cr-row' }, el('span', { textContent: 'Style:' }), transition, dissolve, el('span', { textContent: 'ms · hold' }), hold,
        el('span', { textContent: 's · times' }), repeat, give));
    composers.set(c.name, box);
    return box;
  }
  function renderCadets() {
    const v = cadetsState;
    cadets.box.hidden = !v;
    if (!v) return;
    if (!cadets.box.querySelector('.cr-cadet-new')) {
      cadets.box.insertBefore(putOnForm(), cadets.list);
      cadets.box.insertBefore(el('div', { className: 'cr-meta', textContent: `Steps: ${v.lines.join(' · ')}` }), cadets.list);
      cadets.box.insertBefore(el('div', { className: 'cr-meta', textContent: `Styles: ${Object.entries(v.styles || {}).map(([k, w]) => `${k}: ${w}`).join(' ')}` }), cadets.list);
      cadets.box.insertBefore(whoHere, cadets.list);
    }
    fillEquipment(v);
    renderWho(v);
    const working = v.cadets.filter(c => c.current).length;
    cadets.heading.textContent = `Cadets${working ? ` (${working} working)` : ''}`;
    const cams = v.cameras.map(c => c.id).join(', ');
    rows(cadets, v.cadets, 'No Cadet is on anything.', c => {
      const card = el('div', { className: 'cr-card' });
      card.dataset.cadet = c.name;
      const path = `/api/cricket/cadets/${encodeURIComponent(c.name)}`;
      card.append(el('div', { textContent: `Cadet ${c.name} · ${c.equipment_words.toLowerCase()} · put on by ${c.put_on_by}` }));
      const o = c.current || c.recent[0];
      if (o) {
        const where = o.state === 'running' || o.state === 'waiting_for_cue' || o.state === 'waiting_for_help'
          ? ` · step ${o.at_step} of ${o.steps.length}${o.repeat > 1 ? `, time ${o.round} of ${o.repeat}` : ''}` : '';
        card.append(el('div', { className: 'cr-meta', textContent: `${o.state_words}${where} · order from ${o.given_by}` }),
          el('ol', { className: 'cr-meta' }, ...o.lines.map((line, i) => el('li', { textContent: line + (c.current && i + 1 === o.at_step ? '  ◀' : '') }))));
        if (o.note) card.append(el('div', { className: 'cr-meta', textContent: o.note }));
        if (c.current && o.live) card.append(el('div', { className: 'cr-meta', textContent: o.live }));
        if (o.choices && o.choices.length) card.append(el('div', { className: 'cr-meta', textContent: 'Its own choices: ' + o.choices.slice(-5).join(' · ') }));
        if (c.current && o.question) {          // a Cadet unsure mid-order asks; it holds a safe shot while it waits
          card.append(el('div', { textContent: `Asks: ${o.question.question}` }),
            el('div', { className: 'cr-row' }, ...o.question.choices.map((choice, i) =>
              press(cadets, choice, path + '/answer', { question: o.question.id, choice: i }, 'Answered.'))));
        }
      }
      const buttons = el('div', { className: 'cr-row' });
      if (c.current && c.current.state === 'waiting_for_cue') buttons.append(press(cadets, 'Cue', path + '/cue', {}, 'Cued.'));
      if (c.current) buttons.append(press(cadets, 'Stop the order', path + '/stop', {}, 'Stopped.'));
      buttons.append(press(cadets, 'Stand down', path + '/stand-down', {}, `Cadet ${c.name} stood down.`));
      card.append(buttons);
      if (!c.current) card.append(el('div', { className: 'cr-meta', textContent: `Cameras: ${cams || 'none registered'}` }), composer(c));
      return card;
    });
  }

  // Josie, 2026-12-13: guests "should be blocked from recording" unless the host lifts that ban for everyone.
  function renderRecording() {
    const switches = (mine && mine.recording_switches) || [];
    recordingBox.box.hidden = !switches.length;
    rows(recordingBox, switches, '', sw => {
      const where = sw.session ? sw.session : 'Anywhere no session is open';
      const card = el('div', { className: 'cr-card' },
        el('div', { textContent: where }),
        el('div', { className: 'cr-meta', textContent: sw.anyone_records
          ? 'Everyone may record, guests included.'
          : 'Guests can’t record. You, the host and the owner can.' }),
        press(recordingBox, sw.anyone_records ? 'Stop guests recording' : 'Let everyone record', '/api/positions/recording',
              { session_id: sw.session_id, anyone: !sw.anyone_records },
              sw.anyone_records ? `Guests can’t record now (${where}). A guest’s recording stops within seconds.`
                                : `Everyone may record now (${where}).`));
      card.dataset.recordingSession = sw.session_id;
      return card;
    });
  }

  function renderOut() {
    const list = (mine && mine.out) || [];
    outNow.box.hidden = !(mine && mine.authorities.includes('unban'));
    outNow.heading.textContent = `Out right now (${list.length})`;
    rows(outNow, list, 'Nobody is out.', b => {
      const card = el('div', { className: 'cr-card' },
        el('div', { textContent: `${b.name}: ${doneTo(b)} by ${b.by_name}` }),
        el('div', { className: 'cr-meta', textContent: b.reason || 'No reason given' }),
        b.owners_decision ? el('div', { className: 'cr-meta', textContent: 'The owner’s decision. Only the owner can undo it.' })
          : press(outNow, 'Let back in', '/api/governance/unban', { user_id: b.user }, `${b.name} can come back (they reload the page).`));
      card.dataset.person = b.user;
      return card;
    });
  }

  function renderChatOut() {
    const list = (mine && mine.chat_out) || [];
    outChat.box.hidden = !(mine && mine.authorities.includes('chat_ban'));
    outChat.heading.textContent = `Banned from chat (${list.length})`;
    rows(outChat, list, 'Nobody is banned from chat.', b => {
      const card = el('div', { className: 'cr-card' },
        el('div', { textContent: `${b.name}: banned from chat by ${b.by_name}` }),
        el('div', { className: 'cr-meta', textContent: b.reason || 'No reason given' }),
        b.owners_decision ? el('div', { className: 'cr-meta', textContent: 'The owner’s decision. Only the owner can undo it.' })
          : press(outChat, 'Let back into chat', '/api/governance/chat-unban', { user_id: b.user }, `${b.name} can use chat again.`));
      card.dataset.person = b.user;
      return card;
    });
  }

  function renderMyMutes() {                                  // everyone has this; it changes only what they themselves hear
    iMuted.box.hidden = !myMutes.length && !iMuted.note.textContent;
    iMuted.heading.textContent = `People you have muted (${myMutes.length})`;
    rows(iMuted, myMutes.map(m => ({ id: m.user, name: m.name || m.user })), 'You have not muted anyone.', m => {
      const card = el('div', { className: 'cr-card' }, el('div', { textContent: m.name }),
        el('div', { className: 'cr-meta', textContent: 'Only you don’t hear them. Nobody else is told.' }),
        press(iMuted, 'Unmute', `/api/speech/mutes/${encodeURIComponent(m.id)}`, null, `You can hear ${m.name} again.`, 'DELETE'));
      card.dataset.person = m.id;
      return card;
    });
  }

  function renderWaitingRoom() {
    waitingRoom.box.hidden = !(mine && mine.may_admit) || (!atDoor.length && !waitingRoom.note.textContent);
    waitingRoom.heading.textContent = `Waiting to be let in (${atDoor.length})`;
    rows(waitingRoom, atDoor.map(w => ({ id: w.entry_id, name: w.display_name, room: w.target_room })), 'Nobody is waiting.', w => {
      const base = `/api/governance/waiting-room/${encodeURIComponent(w.id)}`;
      return el('div', { className: 'cr-card' }, el('div', { textContent: `${w.name} (for ${w.room})` }),
        el('div', { className: 'cr-row' },
          press(waitingRoom, 'Let in', `${base}/approve`, {}, `${w.name} was let in.`),
          press(waitingRoom, 'Turn away', `${base}/deny`, {}, `${w.name} was turned away.`)));
    });
  }

  const warned = new Map();       // when each person was last sent a warning from this page
  // Someone with a position but no moderator account has no host panel, so their controls are here.
  function renderPeople() {
    const may = new Set((mine && mine.authorities) || []);
    const inside = (mine && mine.inside) || [];
    people.hidden = !['boot', 'ban', 'ban_day', 'mute', 'waiting_room', 'chat_ban'].some(a => may.has(a));
    if (people.hidden) return;
    const shape = JSON.stringify([inside, [...may]]);
    if (peopleList.dataset.shape === shape) return;
    peopleList.dataset.shape = shape;
    for (const card of peopleList.querySelectorAll('.cr-card[data-person]')) {
      typed.set(card.dataset.person, card.querySelector('input').value);
      for (const field of card.querySelectorAll('[data-keep]')) typed.set(`${card.dataset.person} ${field.dataset.keep}`, field.value);
    }
    peopleList.replaceChildren(...(inside.length ? inside.map(p => {
      const reason = el('input', { maxLength: 512, placeholder: 'Reason (kept in the security log)' });
      reason.setAttribute('aria-label', `Reason for ${p.name}`);
      reason.value = typed.get(p.user) || '';
      const row = el('div', { className: 'cr-row' });
      const control = (authority, label, path, body, done, held = authority) => {
        if (!may.has(held)) return null;
        const button = el('button', { type: 'button', textContent: label });
        let armed = null;
        button.addEventListener('click', async () => {
          if (!armed) {                                      // a second press confirms; no pop-up that stops the page
            button.textContent = `Press again to ${label.toLowerCase()}`;
            armed = setTimeout(() => { armed = null; button.textContent = label; }, 4000);
            return;
          }
          clearTimeout(armed); armed = null; button.textContent = label;
          try { await call('POST', path, body()); peopleNote.textContent = done; await refresh(); }
          catch (error) { peopleNote.textContent = `Not done: ${error.message}`; }
        });
        row.append(button);
        return button;
      };
      if (may.has('mute')) {                                 // muted is a state, so it is a switch: it shows what is true
        const box = el('input', { type: 'checkbox', className: 'cr-switch cr-mute', checked: !!p.muted });
        box.setAttribute('role', 'switch');
        box.disabled = !!p.owners_mute;                       // the owner's mute is the owner's to lift (the server holds it too)
        box.addEventListener('change', async () => {
          const on = box.checked;
          box.disabled = true;
          try {
            await call('POST', `/api/governance/${on ? 'mute' : 'unmute'}`, { user_id: p.user });
            peopleNote.textContent = on ? `${p.name} is muted. No chat, and their microphone is not passed on.` : `${p.name} can speak again.`;
          } catch (error) { box.checked = !on; peopleNote.textContent = `Not done: ${error.message}`; }
          box.disabled = false;
          await refresh();
        });
        row.append(el('label', { className: 'cr-toggle' }, box, document.createTextNode(p.owners_mute ? 'Muted by the owner' : 'Muted')));
      }
      if (may.has('chat_ban')) {                              // out of text chat until lifted; the microphone is not touched
        const box = el('input', { type: 'checkbox', className: 'cr-switch cr-chatban', checked: !!p.chat_banned });
        box.setAttribute('role', 'switch');
        box.addEventListener('change', async () => {
          const on = box.checked;
          box.disabled = true;
          try {
            await call('POST', `/api/governance/${on ? 'chat-ban' : 'chat-unban'}`, { user_id: p.user, reason: reason.value });
            peopleNote.textContent = on ? `${p.name} is banned from chat.` : `${p.name} can use chat again.`;
          } catch (error) { box.checked = !on; peopleNote.textContent = `Not done: ${error.message}`; }
          box.disabled = false;
          await refresh();
        });
        row.append(el('label', { className: 'cr-toggle' }, box, document.createTextNode('Banned from chat')));
      }
      const sys = p.system_warnings || { sent: 0, received: 0 };
      if (may.has('waiting_room') || may.has('boot')) {        // the two messages from the system come first
        const warn = el('button', { type: 'button', className: 'cr-warn',
          textContent: sys.sent >= 2 ? 'Both warnings sent' : sys.sent ? 'Send second warning' : 'Send first warning' });
        warn.disabled = sys.sent >= 2 || sys.sent > sys.received || Date.now() - (warned.get(p.user) || 0) < 3000;
        warn.addEventListener('click', async () => {
          warn.disabled = true; warned.set(p.user, Date.now());      // so a double press is not both warnings
          try {
            const done = await call('POST', '/api/governance/warn', { user_id: p.user });
            peopleNote.textContent = done.delivered ? `Warning ${done.level} of 2 reached ${p.name}.`
              : `${p.name} is not connected. They get it when they come back, and it counts then.`;
          } catch (error) { peopleNote.textContent = `Not done: ${error.message}`; }
          setTimeout(() => { peopleList.dataset.shape = ''; renderPeople(); }, 3100);
          await refresh();
        });
        row.append(warn);
      }
      if (may.has('waiting_room')) {                           // frozen is a state too, so it is a switch
        const box = el('input', { type: 'checkbox', className: 'cr-switch cr-freeze', checked: !!p.frozen });
        box.setAttribute('role', 'switch');
        box.disabled = !p.frozen && !p.may_escalate;
        box.addEventListener('change', async () => {
          const on = box.checked;
          box.disabled = true;
          try {
            await call('POST', `/api/governance/${on ? 'freeze' : 'unfreeze'}`, { user_id: p.user, reason: reason.value });
            peopleNote.textContent = on ? `${p.name} is frozen.` : `${p.name} can move again.`;
          } catch (error) { box.checked = !on; peopleNote.textContent = `Not done: ${error.message}`; }
          box.disabled = false;
          await refresh();
        });
        row.append(el('label', { className: 'cr-toggle' }, box, document.createTextNode('Frozen')));
      }
      const boot = control('boot', 'Boot', '/api/governance/kick', () => ({ user_id: p.user, reason: reason.value }), `${p.name} was booted.`);
      if (boot) boot.disabled = !p.may_escalate;             // the server holds the same rule
      control('ban', 'Ban', '/api/governance/ban', () => ({ user_id: p.user, reason: reason.value, ban_type: 'permanent' }), `${p.name} was banned.`);
      const waits = waitingControls(p, may, row, typed, reason, control);
      const count = el('div', { className: 'cr-meta', textContent: `Warnings from the system today: ${sys.received} of 2.`
        + (sys.sent > sys.received ? ' One has not reached them yet.' : '') });
      const card = el('div', { className: 'cr-card' }, el('div', { textContent: p.name }), count, reason, row, ...waits);
      card.dataset.person = p.user;
      return card;
    }) : [el('div', { className: 'cr-meta', textContent: 'Nobody else is inside.' })]));
  }

  function render() {
    title.textContent = state.cricket;
    title.title = state.issued ? `Your own Cricket for ${state.issued.session}` : '';
    const holding = mine && mine.positions.length ? ` You are ${mine.positions.map(p => `${p.position.toLowerCase()} for ${p.session}`).join(', ')}.` : '';
    charge.textContent = (mine && mine.owner ? 'You are the owner.' : `In charge right now: the ${state.in_charge}.`) + holding;
    manage.hidden = !(mine && (mine.owner || mine.authorities.includes('read_log')));
    const choices = Object.entries(state.maintenance_symptoms || {});
    const maintenanceAsk = asks.querySelector('[data-kind="maintenance"]');
    maintenanceAsk.hidden = choices.length === 0;
    if (choices.length && !symptom.options.length) symptom.append(
      el('option', { value: '', textContent: 'Choose a system symptom' }),
      ...choices.map(([value, spec]) => el('option', { value, textContent: spec.title })));
    renderBoots();
    renderPeople();
    renderTalks();
    renderJeremy();
    renderMemory();
    memoryButton.hidden = !mine?.owner;
    if (memoryButton.hidden && memoryPanel.open) memoryPanel.close();
    renderInvestigations();
    renderCadets();
    renderRecording();
    renderOut();
    renderChatOut();
    renderMyMutes();
    renderWaitingRoom();
    send.disabled = !!state.cannot_send;
    if (state.cannot_send) receipt.textContent = refusal = state.cannot_send;
    else if (refusal && receipt.textContent === refusal) receipt.textContent = refusal = '';
    const staff = !!state.staff;
    deskHead.hidden = deskList.hidden = !staff;
    if (staff) list(deskList, state.desk, true, 'Nobody is waiting.');
    list(mineList, state.mine, false, state.issued ? state.issued.greeting : 'Nothing yet.');
    if (!panel.hidden) {
      for (const r of state.mine) if (r.status === 'answered') seen[r.id] = r.updated;
      remember();
    }
    const answers = state.mine.filter(r => r.status === 'answered' && seen[r.id] !== r.updated).length;
    const waiting = state.desk.filter(r => r.status === 'waiting').length;
    const parts = ['Cricket'];
    const booted = ((mine && mine.notices) || []).filter(n => !n.undone).length;
    const sent = ((mine && mine.notices) || []).filter(n => !n.undone && (n.kind === 'waiting' || n.kind === 'talking')).length;
    if (booted - sent) parts.push(`${booted - sent} booted`);
    if (sent) parts.push(`${sent} to the waiting room`);
    if (answers) parts.push(`${answers} answer${answers > 1 ? 's' : ''}`);
    if (waiting) parts.push(`${waiting} waiting`);
    if (atDoor.length) parts.push(`${atDoor.length} at the door`);
    button.textContent = parts.join(' · ');
    button.dataset.news = answers || waiting || booted || atDoor.length ? '1' : '0';
  }

  function clearOwnerDesk() {
    ++curiosityRequest;
    syncAttemptSession();
    pendingTries.clear();
    state = mine = null;
    button.hidden = panel.hidden = memoryButton.hidden = jeremyButton.hidden = true;
    if (jeremyPanel.open) jeremyPanel.close();
    if (memoryPanel.open) memoryPanel.close();
    projectName.value = '';
    clearProtocolView();
    clearMemoryStores();
    for (const part of [curiosity, forJeremy, maintenance, caseLibrary, operatingContext]) {
      part.list.replaceChildren();
      delete part.list.dataset.shape;
      part.note.textContent = '';
    }
  }
  window.addEventListener('pubcast:session-changed', clearOwnerDesk);
  window.addEventListener('storage', () => {
    if (attemptSession !== (window.ReachAuth?.getToken?.() || '')) clearOwnerDesk();
  });

  async function refresh() {
    clearTimeout(timer);
    if (inflight) { again = true; return; }
    syncAttemptSession();
    if (!token()) {
      clearProtocolView();
      memoryButton.hidden = jeremyButton.hidden = true;
      if (jeremyPanel.open) jeremyPanel.close();
      if (memoryPanel.open) memoryPanel.close();
    }
    if (token() && !document.hidden) {
      inflight = true;
      const session = attemptSession;
      try {
        const where = (window.PubCastWhere && window.PubCastWhere()) || {};
        state = await call('GET', '/api/cricket' + (where.room ? `?room=${encodeURIComponent(where.room)}` : ''));
        try { mine = await call('GET', '/api/positions/me'); } catch (_) { mine = null; }   // someone booted holds nothing
        try { myMutes = (await call('GET', '/api/speech/mutes')).mutes; } catch (_) { myMutes = []; }
        try { memoryAccess = await call('GET', '/api/memory/access'); } catch (_) { memoryAccess = null; }
        try { investigationsState = state.staff ? await call('GET', '/api/cricket/investigations') : null; } catch (_) { investigationsState = null; }
        try { cadetsState = state.staff ? await call('GET', '/api/cricket/cadets') : null; } catch (_) { cadetsState = null; }   // the director and the owner
        try { atDoor = mine && mine.may_admit ? (await call('GET', '/api/governance/waiting-room')).waiting : []; }
        catch (_) { atDoor = []; }
        if (session === window.ReachAuth?.getToken?.()) {
          button.hidden = false;
          render();
        } else {
          clearOwnerDesk();
          again = true;
        }
      } catch (error) {
        memoryButton.hidden = jeremyButton.hidden = true;
        if (jeremyPanel.open) jeremyPanel.close();
        if (memoryPanel.open) memoryPanel.close();
        if (!panel.hidden) receipt.textContent = `Your Cricket can’t reach the studio: ${error.message}`;
      }
      inflight = false;
    }
    if (again) { again = false; return refresh(); }
    timer = setTimeout(refresh, panel.hidden && !memoryPanel.open && !jeremyPanel.open ? 15000 : 4000);
  }

  // Opened from the waiting screen: bring their talking-to into view.
  function showTalk() {
    const find = () => {
      const r = state && state.mine.find(x => x.kind === 'talk' && x.status !== 'closed');
      const card = r && cards.get('m:' + r.id);
      if (card) { card.node.scrollIntoView({ block: 'center' }); card.input.focus(); }
      return !!card;
    };
    if (!find()) refresh().then(() => setTimeout(find, 300));
  }
  function open() { panel.hidden = false; if (state) render(); refresh(); words.focus(); }
  function close() { panel.hidden = true; button.focus(); }
  button.addEventListener('click', () => (panel.hidden ? open() : close()));
  shut.addEventListener('click', close);
  // keys typed in the Cricket stay in the Cricket: they must not walk the avatar or leave the room
  panel.addEventListener('keydown', e => { e.stopPropagation(); if (e.key === 'Escape') close(); });
  window.addEventListener('pubcast:world', e => { if (e.detail && e.detail.type === 'cricket_changed') refresh(); });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });

  function mount() {
    document.head.append(style);
    const banner = document.getElementById('banner');
    if (banner) { button.className = 'chip'; banner.append(button); }
    else { button.className = 'cricket-floating'; document.body.append(button); }
    for (const launcher of [jeremyButton, memoryButton]) {
      launcher.className = banner ? 'chip' : 'cricket-floating';
      (banner || document.body).append(launcher);
    }
    document.body.append(panel, jeremyPanel, memoryPanel);
    refresh();
  }
  window.PubCastCricket = Object.freeze({ open, close, refresh, showTalk });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
})();
