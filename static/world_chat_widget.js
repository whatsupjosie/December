/* One shared PubCast chat room (the world room unless the widget names another with data-room, e.g. the hosts'
   "hostline"); never touches 2i documents or private chats. Jeremy's system lines may carry buttons for the hosts
   (letting a visitor in); those post only to the door routes, and the server checks the role again. */
(() => {
  'use strict';
  const identity = () => (window.ReachAuth && window.ReachAuth.getUser()) || {};
  const clientName = () => identity().username || identity().user_id || localStorage.getItem('pubcast.clientId') || 'anon';
  const requestTimeoutMs = 12000;
  const fetchRoom = async (url, options = {}) => {
    const response = await fetch(url, { ...options, cache: 'no-store', signal: options.signal || AbortSignal.timeout(requestTimeoutMs), headers: {'Accept':'application/json', ...(options.headers || {})} });
    if (!response.ok) {
      let detail;
      try { detail = (await response.json()).detail; } catch (_) {}
      throw new Error(typeof detail === 'string' ? detail : `Room HTTP ${response.status}`);
    }
    return response.json();
  };
  const ACTION_PATHS = /^\/api\/pubworld\/doors\/(answer|answer-all)$/;
  function attach(root) {
    const ROOM = /^[a-z0-9][a-z0-9_-]{0,63}$/.test(root.dataset.room || '') ? root.dataset.room : 'world';
    const LABEL = root.dataset.roomLabel || 'World room';
    const drafts = new Map();                       // message id -> {open, note}: a host's half-written note survives a refresh
    const log = root.querySelector('[data-world-messages]');
    const status = root.querySelector('[data-world-status]');
    const form = root.querySelector('[data-world-form]');
    const input = root.querySelector('[data-world-input]');
    const send = root.querySelector('[data-world-send]');
    const mic = root.querySelector('[data-world-mic]');
    if (mic) window.PubcastSpeech?.bindDictation(mic, input);
    let previous = '', inflight = false, sending = false, socket = null, pendingSend = null;
    let notice = '', noticeUntil = 0;                // what a Mute just did, kept in view past the next refresh
    let deliveryNotice = '';
    const draftOwner = identity().user_id;
    const draftKey = draftOwner && root.hasAttribute('data-world-restore-draft')
      ? `pubcast.2i.chat-draft.${ROOM}.${draftOwner}` : null;
    if (draftKey) {
      try {
        const saved = JSON.parse(sessionStorage.getItem(draftKey));
        if (typeof saved?.text === 'string') {
          input.value = saved.text;
          if (saved.pendingId && saved.text.trim()) {
            pendingSend = {text: saved.text, id: saved.pendingId};
            deliveryNotice = 'Previous delivery unconfirmed. Check room history before resending.';
          }
        }
      } catch (_) { /* The live composer still works when storage is unavailable. */ }
    }
    function preserveDraft() {
      if (!draftKey) return;
      try {
        if (input.value) {
          const pendingId = pendingSend?.text === input.value ? pendingSend.id : null;
          sessionStorage.setItem(draftKey, JSON.stringify({text: input.value, pendingId}));
        } else {
          sessionStorage.removeItem(draftKey);
        }
      } catch (_) { /* Keep the live text if storage is unavailable. */ }
    }
    input.addEventListener('input', preserveDraft);
    if (deliveryNotice) status.textContent = deliveryNotice;
    function visible() { return root.getClientRects().length > 0 && (!root.closest('details') || root.closest('details').open); }
    // Josie: "any user, any guest can mute any individual that they want, only to them though, not to the whole room."
    function muteLink(message) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'world-mute';
      button.textContent = 'Mute';
      button.title = `Stop hearing ${message.user || 'this person'}. Only you are affected; nobody is told.`;
      button.setAttribute('aria-label', `Mute ${message.user || 'this person'} for yourself`);
      button.addEventListener('click', async () => {
        button.disabled = true;
        try {
          await fetchRoom('/api/speech/mutes', { method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ user_id: message.user_id, name: String(message.user || message.user_id) }) });
          notice = `${message.user || 'They'} is muted for you only. Unmute from your Cricket.`;
          noticeUntil = Date.now() + 8000;
          status.textContent = notice;
          previous = '';
          await refresh();
        } catch (error) { status.textContent = `Not muted: ${error.message}`; button.disabled = false; }
      });
      return button;
    }
    // The shared room, its websocket and its export never receive private findings.
    const ownerToken = () => ROOM === 'hostline' && identity().role === 'owner'
      ? window.ReachAuth?.getToken?.() || '' : '';
    let privateSession = '';
    let before = '', openRevision = '';
    const history = document.createElement('button');
    history.type = 'button';
    history.hidden = true;
    if (ROOM === 'hostline') root.insertBefore(history, log);
    function pageOfPlans(cursor) {
      before = cursor;
      openRevision = '';
      previous = '';
      log.querySelectorAll('[data-jeremy-private]').forEach(node => node.remove());
      void refresh();
    }
    function renderPlan(entry, message, token) {
      const reading = message.interpretation;
      if (reading?.recipient === 'pub_manager') {
        const detail = document.createElement('details');
        const heading = document.createElement('summary');
        heading.textContent = 'Pub Manager review · 2i dictionary and thesaurus';
        detail.append(heading);
        const note = text => {
          const line = document.createElement('p');
          line.textContent = text;
          detail.append(line);
        };
        if (reading.goal) note('Stated outcome — ' + reading.goal);
        for (const sense of reading.dictionary || []) {
          const definitions = sense.sample_definitions || [sense.shared_definition];
          note(sense.word + ' — ' + definitions.join(' / '));
        }
        if (reading.lookup_incomplete) note('Part of the offline lookup was unavailable.');
        note('WordNet 3.1 · Princeton University. Possible meanings only. No work authorized.');
        entry.append(detail);
      }
      const plan = message.blueprint;
      if (!plan) return;
      const line = document.createElement('p');
      entry.append(line);
      if (plan.state === 'withdrawn') {
        line.textContent = 'Blueprint withdrawn. No current permission.';
        return;
      }
      line.textContent = plan.pitch;
      const detail = document.createElement('details');
      const summary = document.createElement('summary');
      const labels = {pending: 'Awaiting your decision', approved: 'Prototype approved',
        revoked: 'Permission revoked', declined: 'Declined'};
      summary.textContent = 'Blueprint · ' + labels[plan.state] + ' · No work started';
      const body = document.createElement('div');
      body.textContent = plan.plan;
      const controls = document.createElement('div');
      controls.className = 'world-actions';
      const outcome = document.createElement('div');
      outcome.setAttribute('role', 'status');
      detail.append(summary, body, controls, outcome);
      detail.open = openRevision === plan.revision;
      detail.ontoggle = () => {
        if (!detail.isConnected) return;
        if (detail.open) openRevision = plan.revision;
        else if (openRevision === plan.revision) openRevision = '';
      };
      entry.append(detail);
      function action(label, decision) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.textContent = label;
        btn.onclick = async () => {
          if (token !== ownerToken() || !detail.isConnected) return;
          if (decision === 'approve-prototype' && !window.confirm(
            'Allow an isolated prototype of this exact blueprint? No work will start. Production changes are excluded.')) return;
          if (token !== ownerToken()) return;
          for (const child of controls.children) child.disabled = true;
          try {
            await fetchRoom('/api/cricket/jeremy/blueprints', {
              method: 'POST', headers: {'Content-Type': 'application/json'},
              body: JSON.stringify({id: message.privateFinding, revision: plan.revision, decision}),
            });
            if (token !== ownerToken()) return;
            outcome.textContent = 'Decision recorded. No job started.';
            void refresh();
          } catch (error) {
            outcome.textContent = 'Decision unconfirmed. Check the recorded state before retrying. ' + error.message;
            for (const child of controls.children) child.disabled = false;
          }
        };
        controls.append(btn);
      }
      if (plan.can_approve) action('Approve prototype', 'approve-prototype');
      if (plan.state === 'pending') {
        action('Decline', 'decline');
        if (!plan.can_approve) outcome.textContent = 'Unknown build. Approval unavailable.';
      }
      if (plan.state === 'approved') action('Revoke permission', 'revoke');
    }
    function forgetFindings() {
      history.hidden = true;
      history.onclick = null;
      before = openRevision = '';
      if (!privateSession) return;
      log.querySelectorAll('[data-jeremy-private]').forEach(node => node.remove());
      privateSession = previous = '';
    }
    if (ROOM === 'hostline') {
      window.addEventListener('pubcast:session-changed', forgetFindings);
      window.addEventListener('storage', () => {
        if (privateSession !== ownerToken()) forgetFindings();
      });
    }
    async function refresh() {
      if (privateSession !== ownerToken()) forgetFindings();
      if (inflight || !visible() || document.hidden) return;
      inflight = true;
      try {
        const token = ownerToken();
        const cursor = before;
        const feedPath = '/api/cricket/jeremy/findings' + (cursor ? '?before=' + cursor : '');
        const [room, findings] = await Promise.all([
          fetchRoom(`/api/chat/rooms/${ROOM}?limit=100`),
          token ? fetchRoom(feedPath, {signal: AbortSignal.timeout(1200)}).catch(() => null) : null,
        ]);
        if (token !== ownerToken() || document.hidden) { forgetFindings(); return; }
        if (cursor !== before) return;
        privateSession = token;
        history.hidden = !token;
        history.textContent = cursor ? 'Back to latest findings' : 'Private blueprint history';
        history.onclick = () => pageOfPlans(cursor ? '' : '9223372036854775807');
        const trusted = new Set();
        const entries = Array.isArray(room.recent_messages) ? room.recent_messages : [];
        if (findings?.messages?.length) {
          for (const message of findings.messages) {
            const privateLine = {
            user: 'Jeremy · Owner only', user_id: 'jeremy', system: true,
            t: message.t, text: message.text, privateFinding: message.id,
            blueprint: message.blueprint, interpretation: message.interpretation,
            };
            trusted.add(privateLine);
            entries.push(privateLine);
          }
          entries.sort((a, b) => a.t - b.t);
        }
        const snapshot = JSON.stringify([cursor, entries]);
        if (snapshot !== previous) {
          const pinned = log.scrollHeight - log.scrollTop - log.clientHeight < 56;
          const items = document.createDocumentFragment();
          const settled = new Set(entries.filter(m => m.system && m.ref && !m.actions).map(m => m.ref));
          for (const message of entries) {
            const entry = document.createElement('article');
            entry.className = 'world-entry';
            entry.dataset.self = String(message.user_id === clientName());
            const who = document.createElement('strong');
            who.textContent = String(message.user || message.user_id || 'Participant');
            if (trusted.has(message)) {
              entry.dataset.jeremyPrivate = String(message.privateFinding);
              who.textContent += ' · ' + new Date(message.t * 1000).toLocaleString();
            }
            const text = document.createElement('span');
            text.textContent = String(message.text ?? '');
            entry.append(who, text);
            if (trusted.has(message)) renderPlan(entry, message, token);
            if (message.system !== true && message.user_id && message.user_id !== clientName()) entry.append(muteLink(message));
            if (message.system === true) {
              entry.dataset.system = 'true';
              if (Array.isArray(message.actions)) entry.append(actionsFor(message, settled.has(message.ref)));
            }
            items.append(entry);
          }
          if (cursor && findings) {
            const page = document.createElement('button');
            page.type = 'button';
            page.dataset.jeremyPrivate = 'history';
            const older = findings.messages.length === 20;
            page.textContent = older ? 'Older blueprints' : 'End of blueprints · Return to latest';
            page.onclick = () => pageOfPlans(older ? String(findings.messages[0].id) : '');
            items.append(page);
          }
          log.replaceChildren(items);
          previous = snapshot;
          if (pinned) log.scrollTop = log.scrollHeight;
        }
        const connected = socket && socket.readyState === WebSocket.OPEN;
        if (sending || deliveryNotice) return;
        status.textContent = notice && Date.now() < noticeUntil ? notice
          : `${LABEL} · ${entries.length} recent messages · ${connected ? 'live' : 'reconnecting / refresh'}`
            + (token && !findings ? ' · Private findings unavailable' : '');
      } catch (error) {
        forgetFindings();
        if (!sending && !deliveryNotice) status.textContent = `${LABEL} unavailable: ${error.message}`;
      }
      finally { inflight = false; }
    }
    /* Buttons beside one of Jeremy's lines. A "note" action ("No") first opens a short note for the visitor. */
    function actionsFor(message, done) {
      const row = document.createElement('div');
      row.className = 'world-actions';
      const out = document.createElement('span');
      out.className = 'world-action-out';
      out.setAttribute('role', 'status');
      if (done) { out.textContent = 'Answered.'; row.append(out); return row; }
      const draft = drafts.get(message.message_id) || {open: false, note: ''};
      const go = async (action, extra) => {
        for (const b of row.querySelectorAll('button')) b.disabled = true;
        try {
          const response = await fetch(action.post, {method: 'POST', cache: 'no-store',
            headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
            body: JSON.stringify(Object.assign({}, action.body || {}, extra || {}))});
          if (response.ok) { out.textContent = 'Done.'; drafts.delete(message.message_id); return; }
          out.textContent = response.status === 409 ? 'Already answered, or they left.'
                          : response.status === 403 ? 'Only a host can answer.' : `The host answered ${response.status}.`;
        } catch (error) { out.textContent = `Not sent: ${error.message}`; }
        for (const b of row.querySelectorAll('button')) b.disabled = false;
      };
      let noteBox = null, noteInput = null;
      for (const action of message.actions) {
        if (!action || typeof action.post !== 'string' || !ACTION_PATHS.test(action.post)) continue;
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = String(action.label || 'OK');
        if (action.note) {
          button.addEventListener('click', () => { draft.open = true; drafts.set(message.message_id, draft); noteBox.hidden = false; noteInput.focus(); });
          noteBox = document.createElement('div');
          noteBox.className = 'world-action-note';
          noteBox.hidden = !draft.open;
          noteInput = document.createElement('input');
          noteInput.maxLength = 200;
          noteInput.placeholder = 'A kind note for them (optional)';
          noteInput.setAttribute('aria-label', 'A note for the visitor');
          noteInput.value = draft.note;
          noteInput.addEventListener('input', () => { draft.note = noteInput.value; drafts.set(message.message_id, draft); });
          const sendNo = document.createElement('button');
          sendNo.type = 'button';
          sendNo.textContent = 'Send';
          sendNo.addEventListener('click', () => go(action, {note: noteInput.value.trim()}));
          noteBox.append(noteInput, sendNo);
        } else {
          button.addEventListener('click', () => go(action));
        }
        row.append(button);
      }
      row.append(out);
      if (noteBox) row.append(noteBox);
      return row;
    }
    function ensureSocket() {
      if (!visible() || document.hidden || socket || typeof WebSocket !== 'function') return;
      try {
        const path = `/ws/chat/${ROOM}?client_id=` + encodeURIComponent(clientName());
        const href = window.ReachAuth ? window.ReachAuth.websocketURL(path) : (() => {
          const url = new URL(path, location.href);
          url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
          return url.href;
        })();
        const connected = new WebSocket(href);
        socket = connected;
        connected.onopen = refresh;
        connected.onmessage = event => {
          try {
            const payload = JSON.parse(event.data);
            if (payload.type === 'chat' || payload.type === 'history') refresh();
          } catch (_) { /* The REST transcript remains authoritative. */ }
        };
        connected.onclose = () => {
          if (socket === connected) { socket = null; refresh(); }
        };
        connected.onerror = () => { try { connected.close(); } catch (_) {} };
      } catch (_) { socket = null; } // REST polling remains a functioning fallback.
    }
    const download = root.querySelector('[data-world-export]') || document.querySelector('[data-world-export]');
    if (download) download.addEventListener('click', async () => {
      download.disabled = true;
      try {
        const response = await fetch(`/api/chat/rooms/${ROOM}/export`, {cache:'no-store', signal:AbortSignal.timeout(requestTimeoutMs)});
        if (!response.ok) throw new Error(`Room log HTTP ${response.status}`);
        const blob = await response.blob();
        const objectURL = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = objectURL;
        link.download = ROOM === 'world' ? 'PubCast_World_Chat_full_log.jsonl' : `PubCast_${ROOM}_full_log.jsonl`;
        document.body.append(link); link.click(); link.remove();
        setTimeout(() => URL.revokeObjectURL(objectURL), 1000);
        status.textContent = `Full ${LABEL.toLowerCase()} log downloaded.`;
      } catch (error) { status.textContent = `Room log export failed: ${error.message}`; }
      finally { download.disabled = false; }
    });
    root.closest('details')?.addEventListener('toggle', ensureSocket);
    function newMessageId() {
      // A random v4 UUID is the durable server receipt key. Keep the same key
      // after a transport failure, but never reuse it for changed draft text.
      if (window.crypto?.randomUUID) return window.crypto.randomUUID();
      if (!window.crypto?.getRandomValues) throw new Error('Secure random IDs unavailable');
      const bytes = window.crypto.getRandomValues(new Uint8Array(16));
      bytes[6] = (bytes[6] & 15) | 64; bytes[8] = (bytes[8] & 63) | 128;
      const hex = Array.from(bytes, value => value.toString(16).padStart(2, '0')).join('');
      return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;
    }
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (sending || !input.value.trim()) return;
      const exact = input.value;
      if (!pendingSend || pendingSend.text !== exact) {
        try { pendingSend = {text:exact, id:newMessageId()}; }
        catch (error) { status.textContent = `Cannot prepare message: ${error.message}`; return; }
      }
      deliveryNotice = '';
      preserveDraft();
      sending = true; send.disabled = true;
      status.textContent = 'Sending…';
      try {
        const receipt = await fetchRoom(`/api/chat/rooms/${ROOM}/send`, {method:'POST', headers:{'Content-Type':'application/json', 'X-Client-Id':clientName()},
          body:JSON.stringify({text:exact, client_message_id:pendingSend.id})});
        // An acknowledged retry is NOT a second message. Only clear text once
        // the server confirms that the original UUID was actually committed.
        if (input.value === exact) input.value = '';
        pendingSend = null;
        preserveDraft();
        notice = receipt.duplicate ? 'Message was already saved · no duplicate sent.' : 'Message sent.';
        if (receipt.warnings?.length) notice += ` ${receipt.warnings.join('; ')}`;
        noticeUntil = Date.now() + 8000;
        status.textContent = notice;
        input.focus();
      } catch (error) {
        if (/(muted|banned from) (in )?chat/.test(error.message)) {
          pendingSend = null;
          preserveDraft();
          notice = error.message;
          noticeUntil = Date.now() + 8000;
          status.textContent = notice;
        } else {
          deliveryNotice = `Delivery unconfirmed: ${error.message}. Check room history before resending; your draft is still here.`;
          status.textContent = deliveryNotice;
        }
      }
      finally { sending = false; send.disabled = false; void refresh(); }
    });
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {event.preventDefault(); form.requestSubmit();}
    });
    function connect() { ensureSocket(); refresh(); }
    let timer = setInterval(connect, 2000);
    connect();
    window.addEventListener('pagehide', () => {
      forgetFindings();
      clearInterval(timer);
      const closing = socket;
      socket = null;
      closing?.close();
    });
    window.addEventListener('pageshow', event => {
      if (!event.persisted) return;
      clearInterval(timer);
      timer = setInterval(connect, 2000);
      connect();
    });
    root.addEventListener('world-chat:refresh', refresh);
  }
  document.querySelectorAll('[data-world-chat]').forEach(attach);
})();
