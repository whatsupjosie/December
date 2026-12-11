/**
 * PubCast AI — app.js
 * Main application controller.
 * Requires ws.js and ui.js to be loaded first.
 */
(function initApp() {

  // ── WebSocket connection ────────────────────────────────────────────────
  const ROOM = 'main';
  const hub  = new WSHub(`/ws/${ROOM}`, {
    onOpen:  () => console.log('[pubcast] WS connected'),
    onClose: () => console.log('[pubcast] WS disconnected'),
    onEvent: onWsEvent,
  });

  function onWsEvent(ev) {
    // Forward to control_stations hook if present
    if (typeof window.__pubcastStationsHook === 'function') {
      window.__pubcastStationsHook(ev);
    }

    switch (ev.type) {
      case 'presence':
        window.uiSetPresence(ev.participants ? ev.participants.length : 0);
        ev.participants && renderRoster(ev.participants);
        break;
      case 'say':
        window.uiAppendChat(ev.sender_id, ev.text);
        break;
      case 'production_state':
        applyProductionState(ev.payload || ev);
        break;
      case 'stream_chunk':
        // agent streaming — append to last agent row or create new
        appendAgentChunk(ev.sender_id, ev.delta);
        break;
    }
  }

  // ── Production state ────────────────────────────────────────────────────
  async function loadProductionState() {
    try {
      const res = await fetch('/api/state/production');
      if (!res.ok) return;
      const state = await res.json();
      applyProductionState(state);
      populateControlForm(state);
    } catch (e) { console.warn('[pubcast] Could not load production state', e); }
  }

  function localReplayUrl(raw) {
    const path = String(raw || '').trim().replace(/^\/?assets\//i, '');
    if (!path || path.startsWith('/') || path.includes('\\') ||
        /^[a-z][a-z\d+.-]*:/i.test(path) || /[?#\x00-\x1f]/.test(path) ||
        path.split('/').some(segment => !segment || segment === '.' || segment === '..')) return '';
    return '/assets/' + path.split('/').map(encodeURIComponent).join('/');
  }

  function applyProductionState(s) {
    const onAir     = s.on_air || false;
    const lower     = s.lower_third || '';
    const bug       = s.bug || '';
    const camera    = s.camera || 'wide';
    const lighting  = s.lighting || 'normal';
    const isReplay  = s.mode === 'REPLAY';

    // Green room monitor
    const replay    = document.getElementById('replay-video');
    const liveBanner= document.getElementById('live-banner');
    const lowerEl   = document.getElementById('lower-third');
    const badge     = document.getElementById('program-badge');

    if (badge) badge.textContent = onAir ? (isReplay ? 'REPLAY' : 'LIVE') : 'OFF';
    if (replay && liveBanner) {
      const url = isReplay && onAir ? localReplayUrl(s.replay_asset) : '';
      if (url) {
        if (replay.getAttribute('src') !== url) replay.src = url;
        replay.classList.remove('hidden');
        liveBanner.classList.add('hidden');
        if (replay.paused) {
          const playback = replay.play();
          if (playback && typeof playback.catch === 'function') playback.catch(() => {
            if (badge) badge.textContent = 'REPLAY — USE PLAYER CONTROLS';
          });
        }
      } else {
        replay.pause();
        replay.classList.add('hidden');
        liveBanner.classList.toggle('hidden', !onAir);
        if (onAir && isReplay && badge) badge.textContent = 'REPLAY ASSET UNAVAILABLE';
      }
    }
    if (lowerEl) lowerEl.textContent = lower;
    for (const id of ['program-bug', 'studio-bug']) {
      const graphic = document.getElementById(id);
      if (graphic) {
        graphic.textContent = bug;
        graphic.classList.toggle('hidden', !onAir || !bug);
      }
    }

    // Studio view
    const studioOnAir = document.getElementById('studio-onair');
    const studioLower = document.getElementById('studio-lower-third');
    const cameraMode  = document.getElementById('camera-mode');
    const lightMode   = document.getElementById('lighting-mode');

    if (studioOnAir) studioOnAir.classList.toggle('hidden', !onAir);
    if (studioLower) studioLower.textContent = lower;
    if (cameraMode)  cameraMode.textContent  = camera;
    if (lightMode)   lightMode.textContent   = lighting;
  }

  function populateControlForm(s) {
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.value = val; };
    set('prod-mode',    s.mode    || 'LIVE');
    set('prod-onair',   String(!!s.on_air));
    set('prod-showmode', s.show_mode || 'auto');
    set('prod-rating',  s.content_rating || 'adult');
    set('prod-replay',  s.replay_asset || '');
    set('prod-lower',   s.lower_third  || '');
    set('chy-lower',    s.lower_third  || '');
    set('chy-bug',      s.bug || '');
    set('vtr-asset',    s.replay_asset || '');
    set('prod-camera',  s.camera   || 'wide');
    set('prod-lighting',s.lighting || 'normal');
    const pre = document.getElementById('prod-json');
    if (pre) pre.textContent = JSON.stringify(s, null, 2);
  }

  // Crew desk (GET /api/production/crew): the live or rehearsal session, strikes and the
  // signals sent to the director. Read every 5 seconds while the Control page has the box.
  const crewDesk = document.getElementById('crew-desk');
  async function refreshCrewDesk() {
    if (!crewDesk) return;
    try {
      const res = await fetch('/api/production/crew');
      if (!res.ok) { crewDesk.textContent = ''; return; }
      const d = await res.json();
      if (!d.active) {
        crewDesk.textContent = 'Crew desk: holding (show mode is not live or rehearsal).' +
          (d.last_report ? ' Last session: ' + d.last_report.split('\n').slice(0, 3).join(' | ') : '');
        return;
      }
      const strikes = Object.entries(d.strikes || {}).filter(([, n]) => n > 0)
        .map(([who, n]) => who + ' ' + n).join(', ') || 'none';
      const calls = (d.director || []).slice(-3)
        .map(x => x.command + (x.participant_id ? ' (' + x.participant_id + ')' : '')).join(', ') || 'none';
      crewDesk.textContent = 'Crew desk: ' + d.broadcast_mode + ', rated ' + d.content_rating +
        '. Strikes: ' + strikes + '. To the director: ' + calls + '.';
    } catch (_) { crewDesk.textContent = ''; }
  }
  if (crewDesk) { refreshCrewDesk(); setInterval(refreshCrewDesk, 5000); }

  // Station controls can update this preview immediately after a confirmed host write;
  // WebSocket updates remain authoritative for other clients and rooms.
  window.PubCastProductionView = Object.freeze({apply: applyProductionState, populate: populateControlForm});

  // Control form submit
  const controlForm = document.getElementById('control-form');
  if (controlForm) {
    controlForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = {
        mode:          document.getElementById('prod-mode')?.value,
        on_air:        document.getElementById('prod-onair')?.value === 'true',
        show_mode:     document.getElementById('prod-showmode')?.value || 'auto',
        content_rating: document.getElementById('prod-rating')?.value || 'adult',
        replay_asset:  document.getElementById('prod-replay')?.value || '',
        lower_third:   document.getElementById('prod-lower')?.value  || '',
        camera:        document.getElementById('prod-camera')?.value  || 'wide',
        lighting:      document.getElementById('prod-lighting')?.value || 'normal',
      };
      try {
        const res = await fetch('/api/state/production', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        let data = null;
        try { data = await res.json(); } catch (_) {}
        if (!res.ok || !data || typeof data !== 'object') {
          throw Error('Production state save rejected (HTTP ' + res.status + ')');
        }
        const confirmed = Object.entries(payload).every(([key,value]) => data[key] === value);
        if (!confirmed) throw Error('The production host did not confirm all requested fields');
        applyProductionState(data);
        populateControlForm(data);
        const status = document.getElementById('control-form-status');
        if (status) status.textContent = 'Production settings saved to the host.';
      } catch (e) {
        console.error('[pubcast] Control push failed', e);
        let status = document.getElementById('control-form-status');
        if (!status) {
          status = document.createElement('output');
          status.id = 'control-form-status';
          status.setAttribute('role', 'status');
          controlForm.appendChild(status);
        }
        status.textContent = e.message;
      }
    });
  }

  // ── Wardrobe / user state ───────────────────────────────────────────────
  async function loadUserState() {
    try {
      const res = await fetch('/api/state/user');
      if (!res.ok) return;
      const u = await res.json();
      const nameEl  = document.getElementById('displayName');
      const colorEl = document.getElementById('avatarColor');
      const badgeEl = document.getElementById('badge');
      if (nameEl  && u.display_name) nameEl.value  = u.display_name;
      if (colorEl && u.avatar_color) colorEl.value = u.avatar_color;
      if (badgeEl && u.badge)        badgeEl.value = u.badge;
      updateMirror(u);
    } catch (e) { console.warn('[pubcast] Could not load user state', e); }
  }

  function updateMirror(u) {
    const preview = document.getElementById('avatar-preview');
    const nameEl  = document.getElementById('name-preview');
    if (preview) preview.style.background = u.avatar_color || '#00e0ff';
    if (nameEl)  nameEl.textContent = u.display_name || 'You';
  }

  const wardrobeForm = document.getElementById('wardrobe-form');
  if (wardrobeForm) {
    wardrobeForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const u = {
        display_name: document.getElementById('displayName')?.value || '',
        avatar_color: document.getElementById('avatarColor')?.value || '#00e0ff',
        badge:        document.getElementById('badge')?.value        || '',
      };
      try {
        const response = await fetch('/api/state/user', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(u),
        });
        const saved = await response.json();
        if (!response.ok || !saved.ok ||
            saved.display_name !== u.display_name || saved.avatar_color !== u.avatar_color ||
            saved.badge !== u.badge) throw Error('Host did not confirm the wardrobe save');
        updateMirror(saved);
        const result = document.getElementById('wardrobe-result');
        if (result) result.textContent = 'Wardrobe saved to the host.';
      } catch (e) {
        console.error('[pubcast] Wardrobe save failed', e);
        const result = document.getElementById('wardrobe-result');
        if (result) result.textContent = 'Save failed: ' + e.message;
      }
    });

    // Live mirror preview on color change
    document.getElementById('avatarColor')?.addEventListener('input', (e) => {
      const preview = document.getElementById('avatar-preview');
      if (preview) preview.style.background = e.target.value;
    });
  }

  // ── File upload ─────────────────────────────────────────────────────────
  const uploadForm = document.getElementById('upload-form');
  if (uploadForm) {
    uploadForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const file    = document.getElementById('uploadFile')?.files[0];
      const target  = document.getElementById('uploadTarget')?.value || '';
      const resultEl= document.getElementById('upload-result');
      if (!file) return;
      const fd = new FormData();
      fd.append('file', file);
      if (target) fd.append('target', target);
      try {
        if (resultEl) resultEl.textContent = 'Uploading…';
        const res = await fetch('/api/upload', { method: 'POST', body: fd });
        const data = await res.json();
        if (!res.ok || data.ok !== true) {
          const reason = data.detail || data.error || 'upload rejected';
          throw Error(typeof reason === 'string' ? reason : JSON.stringify(reason));
        }
        if (resultEl) resultEl.textContent = data.asset ?
          '✓ Replay uploaded: ' + data.asset + '. Open Control Room > VTR, then Load.' :
          '✓ Uploaded: ' + (data.filename || 'file');
        if (data.asset) {
          const assetInput = document.getElementById('vtr-asset');
          if (assetInput) assetInput.value = data.asset;
        }
      } catch (e) {
        if (resultEl) resultEl.textContent = '✗ Upload failed: ' + e.message;
        console.error('[pubcast] Upload error', e);
      }
    });
  }

  // ── Chat ────────────────────────────────────────────────────────────────
  const chatForm = document.getElementById('chat-form');
  if (chatForm) {
    chatForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const input = document.getElementById('chat-input');
      const text  = input?.value.trim();
      if (!text) return;
      hub.send({ type: 'chat', text, t: Date.now() / 1000 });
      window.uiAppendChat('You', text, 'self');
      if (input) input.value = '';
    });
  }

  // ── Roster ──────────────────────────────────────────────────────────────
  function renderRoster(participants) {
    const list = document.getElementById('roster');
    if (!list) return;
    list.innerHTML = '';
    participants.forEach(p => {
      const li = document.createElement('li');
      li.textContent = `${p.display_name || p.participant_id} (${p.role})`;
      list.appendChild(li);
    });
  }

  // ── Agent stream chunk accumulator ─────────────────────────────────────
  const _agentBuffers = {};
  function appendAgentChunk(senderId, delta) {
    const log = document.getElementById('chat-log');
    if (!log) return;
    let row = document.getElementById(`agent-stream-${senderId}`);
    if (!row) {
      row = document.createElement('div');
      row.id = `agent-stream-${senderId}`;
      row.className = 'chat-row agent';
      const name = document.createElement('span');
      name.className = 'chat-name';
      name.textContent = senderId + ': ';
      const msg = document.createElement('span');
      msg.className = 'agent-text';
      row.appendChild(name);
      row.appendChild(msg);
      log.appendChild(row);
      _agentBuffers[senderId] = '';
    }
    _agentBuffers[senderId] = (_agentBuffers[senderId] || '') + delta;
    const textEl = row.querySelector('.agent-text');
    if (textEl) textEl.textContent = _agentBuffers[senderId];
    log.scrollTop = log.scrollHeight;
  }

  // ── Bootstrap ───────────────────────────────────────────────────────────
  loadProductionState();
  loadUserState();

})();
