/* PubCast world walk: your dog.
 *
 * Josie, 2026-11-30: "it'll follow you around and program in some simple commands. Here, fetch, sit, stay, play dead
 * with like little animation ... sit, stay, speak, fetch, and we just do a little animation of the human throwing
 * something. You know, a ball just appears out of nowhere. Who cares where it comes from? Treat. Give it a treat. Or
 * just the person just pulls a treat out of their pocket. Dog comes up, nom nom nom nom nom nom nom ... and it barks
 * with a happy face, or barks with a sad face, or barks with a confused face. You know, emojis."
 *
 * The dog is the Husky from the avatar library, driven by this page. Everyone else in the same picture sees it: what it
 * is doing goes out with this walker's presence (modules/pubworld_private.py keeps only the fields below), and their
 * pages draw it with the same body moves (showBody). Its own clips: Walk, Gallop, Idle, Idle_2_HeadLow (sad), Eating,
 * Death (play dead, and backwards to get up), Jump_ToIdle (a hop when it barks), Idle_HitReact_Left (confused). It has
 * no sit clip, so "sit" is a pose built from its bones (static/world_walk_glb.js POSES.sit). There is no bark recording:
 * a bark is a speech bubble with the face.
 *
 * The person's throw uses their avatar's own arm clip (the Walking girl's Mocap_Wave) when it has one; a flat figure or a
 * body without one simply has the ball appear in their hand.
 */
(() => {
  "use strict";
  const W = () => window.PubCastWalk, G = () => window.PubCastGLB;
  const KEY = "pet:me";
  const AVATAR_ID = "husky";
  const FALLBACK_URL = "/static/world/test_avatars/Husky_36in.glb";
  const DOG_IN = 36;                 // the Husky's height (the library's canonical height for it)
  const WALK_IN_S = 44, RUN_IN_S = 150;   // a trot and a gallop, real inches per second
  const NEAR_IN = 34;                // where it settles beside you
  const FAR_IN = 64;                 // further than this and it comes back to you
  const RUN_IF_IN = 150;             // further than this it gallops
  const BALL_IN = 2.7;               // a tennis ball
  const BARK_S = 1.8;                // how long a bark's bubble shows
  const LONELY_IN = 200, LONELY_S = 7, LONELY_EVERY_S = 12;   // left staying while you walk far away: a sad bark now and then
  const FACES = { happy: "\u{1F604}", sad: "\u{1F622}", confused: "\u{1F615}" };
  const STORE = "pubcast.pet.v1";

  /* What each moment shows on the dog's body. The same table drives this page and the other players' pages. */
  function bodyFor(act, mood, moving) {
    if (act === "sit") return { name: "sit", spec: { pose: "sit" } };
    if (act === "dead") return { name: "dead", spec: { clip: "\\|Death$", hold: true } };
    if (act === "up") return { name: "up", spec: { clip: "\\|Death$", reverse: true, speed: 1.6 } };
    if (act === "eat") return { name: "eat", spec: { clip: "Eating", loop: true } };
    if (act === "pickup") return { name: "pickup", spec: { clip: "Eating", hold: true, speed: 2 } };
    if (moving) return null;                                   // walking and galloping are the body's own
    if (act === "speak") return { name: "speak", spec: { clip: "Jump_ToIdle", hold: true } };
    if (mood === "confused") return { name: "confused", spec: { clip: "HitReact_Left", hold: true } };
    if (mood === "sad") return { name: "sad", spec: { clip: "Idle_2_HeadLow", loop: true } };
    return null;
  }
  const shown = new Map();                                     // glb key -> name of the body move last applied
  function showBody(key, act, mood, moving) {
    const g = G(); if (!g || !g.has(key)) return;
    const b = bodyFor(act, mood, moving), name = b ? b.name : "";
    if (shown.get(key) === name) return;
    shown.set(key, name);
    if (!b) { g.act(key, null); return; }
    if (!g.act(key, b.spec)) g.act(key, null);                 // a body without that clip or pose just stands
  }

  /* ---------------------------------------------------------------- state */
  const D = {
    on: false, loading: false, pos: null, room: "", view: "", face: [0, 1], moving: false, run: false,
    mode: "follow",                // follow | stay | sit | dead
    act: "follow", mood: "", moodUntil: 0, words: "", seq: 0,
    task: null,                    // {kind: "fetch" | "treat", phase, t, ...}
    ball: null,                    // {pos, h (inches above the floor), state: hand | air | ground | mouth, ...}
    treat: false,                  // the treat in the person's hand
    cue: "", cueSeq: 0,            // the person's own move: "throw" or "treat"
    path: [], goal: null, planAt: 0, upUntil: 0, then: null, lonelySince: 0, lonelyAt: 0, settled: true,
  };
  const now = () => performance.now() / 1000;
  const ownerIn = () => { const S = W().S; return S.room && S.view ? { room: S.room.id, view: S.view.id } : null; };
  const samePicture = () => { const o = ownerIn(); return !!o && D.room === o.room && D.view === o.view; };
  const save = () => { try { localStorage.setItem(STORE, JSON.stringify({ on: D.on })); } catch (e) { /* storage is a convenience */ } };

  function ppiAt(p) {
    const w = W(), z = w.zoneAt(w.S.view, p);
    const px = w.pxForInches(1, p, z);
    return px && px > 0 ? px : null;
  }
  const distIn = (a, b) => { const k = ppiAt(b) || ppiAt(a) || 1; return Math.hypot(a[0] - b[0], a[1] - b[1]) / k; };

  function bark(mood, words) {
    D.mood = mood; D.words = words || "Woof!"; D.moodUntil = now() + BARK_S; D.seq++;
    if (mood === "happy" && D.mode !== "sit" && D.mode !== "dead" && !D.task) { D.act = "speak"; D.actUntil = now() + 1.1; }
  }
  function say(text) { const el = document.getElementById("petStatus"); if (el) el.textContent = text; }

  /* Where the dog stands when it comes to you: beside and a little behind you, on walkable floor. */
  function besideOwner(fromSide) {
    const w = W(), S = w.S, k = ppiAt(S.pos) || 1;
    const back = Math.hypot(S.vel[0], S.vel[1]) > 0.1 ? S.vel : [0, 1];
    const side = fromSide || [-back[1], back[0]];
    const q = [S.pos[0] + side[0] * NEAR_IN * k - back[0] * 10 * k, S.pos[1] + side[1] * NEAR_IN * k * 0.5 - back[1] * 10 * k];
    return w.nearestWalkable(S.view, q, 600);
  }
  function arrive() {
    const o = ownerIn(); if (!o || !W().S.view.zones.length) return false;
    D.room = o.room; D.view = o.view; D.pos = besideOwner(); D.path = []; D.goal = null; D.settled = true;
    return true;
  }

  /* ---------------------------------------------------------------- commands */
  async function bring() {
    if (D.on || D.loading) return;
    const g = G(), w = W();
    if (!g || !w) { say("The 3D renderer is not ready yet."); return; }
    const entry = (w.S.library || []).find(a => a.id === AVATAR_ID);
    D.loading = true; say("Whistling for your dog…");
    try { await g.load(KEY, entry ? entry.url : FALLBACK_URL, "Husky"); }
    catch (e) { D.loading = false; say("The dog could not be loaded: " + String(e && e.message || e).slice(0, 120)); return; }
    D.loading = false; D.on = true; D.mode = "follow"; D.act = "follow"; D.task = null; D.ball = null; D.treat = false;
    shown.delete(KEY);
    if (!arrive()) say("Your dog will join you on a picture with a floor.");
    else { bark("happy", "Woof!"); say("Your dog is here."); }
    save(); sync();
  }
  function sendHome() {
    if (!D.on) return;
    D.on = false; D.task = null; D.ball = null; D.treat = false; D.pos = null;
    const g = G(); if (g) g.clear(KEY);
    shown.delete(KEY); save(); sync(); say("Your dog went home.");
  }
  /* Playing dead first gets up (Death backwards), then does what it was asked. */
  function afterGettingUp(fn) {
    if (D.mode === "dead" || D.act === "up") {
      D.mode = "follow"; D.act = "up"; D.upUntil = now() + 0.7; D.then = fn; return;
    }
    fn();
  }
  function endTask() {
    if (D.task && D.task.kind === "fetch" && D.ball && D.ball.state !== "ground") D.ball = null;
    D.task = null; D.treat = false;
  }
  const command = {
    come() {
      if (!D.on) return;
      afterGettingUp(() => {
        endTask(); D.mode = "follow"; D.act = "follow";
        if (!samePicture()) arrive();
        D.settled = false; say("Here, boy!");
      });
    },
    sit() {
      if (!D.on) return;
      afterGettingUp(() => { endTask(); D.mode = "sit"; D.act = "sit"; D.path = []; D.goal = null; say("Sit."); });
    },
    stay() {
      if (!D.on) return;
      afterGettingUp(() => { endTask(); D.mode = "stay"; D.act = "stay"; D.path = []; D.goal = null; D.lonelySince = 0; say("Stay."); });
    },
    speak() {
      if (!D.on) return;
      if (D.mode === "dead") { bark("confused", "Woof?"); return; }        // it is busy playing dead
      bark("happy", "Woof! Woof!"); say("Speak!");
    },
    fetch() {
      if (!D.on) return;
      const w = W(), S = w.S;
      if (!S.view.zones.length || !samePicture()) { bark("confused", "Woof?"); say("Your dog needs to be with you on a floor to fetch."); return; }
      if (D.task) { bark("confused", "Woof?"); return; }
      afterGettingUp(() => {
        // where the ball lands: eight to fourteen feet out into the open floor (toward the middle of the floor you stand on)
        const zone = w.zoneAt(S.view, S.pos) || S.view.zones[0], mid = w.centroid(zone.points);
        const toMid = [mid[0] - S.pos[0], mid[1] - S.pos[1]];
        const dir = Math.hypot(toMid[0], toMid[1]) > 4 ? toMid : Math.hypot(S.vel[0], S.vel[1]) > 0.1 ? S.vel : [0, 1];
        const len = Math.hypot(dir[0], dir[1]) || 1, k = ppiAt(S.pos) || 1;
        const far = (96 + Math.random() * 72) * k, spin = (Math.random() - 0.5) * 0.8;
        const c = Math.cos(spin), s = Math.sin(spin), ux = dir[0] / len, uy = dir[1] / len;
        const want = [S.pos[0] + (ux * c - uy * s) * far, S.pos[1] + (ux * s + uy * c) * far];
        const land = w.nearestWalkable(S.view, want, 800);
        if (!w.floorContains(S.view, land)) { bark("confused", "Woof?"); return; }
        D.mode = "follow"; D.act = "follow";
        D.task = { kind: "fetch", phase: "wind", t: now(), land };
        D.cue = "throw"; D.cueSeq++;
        if (G() && G().has(S.char)) G().playClip(S.char, "wave");
        D.ball = { pos: handPoint(), h: 52, state: "hand" };
        say("Fetch!");
      });
    },
    treat() {
      if (!D.on) return;
      if (!samePicture()) { bark("confused", "Woof?"); say("Your dog needs to be with you to take a treat."); return; }
      if (D.task) { bark("confused", "Woof?"); return; }
      afterGettingUp(() => {
        D.mode = "follow"; D.act = "treat";
        D.task = { kind: "treat", phase: "reach", t: now() };
        D.cue = "treat"; D.cueSeq++; D.treat = true;
        const S = W().S;
        if (G() && G().has(S.char)) G().playClip(S.char, "wave");
        say("Treat!");
      });
    },
    dead() {
      if (!D.on) return;
      endTask(); D.mode = "dead"; D.act = "dead"; D.path = []; D.goal = null; say("Bang! Play dead.");
    },
  };
  function handPoint() { const S = W().S, k = ppiAt(S.pos) || 1; const f = Math.hypot(S.vel[0], S.vel[1]) > 0.1 ? S.vel : [0.6, 0.4]; return [S.pos[0] + f[0] * 9 * k, S.pos[1] + f[1] * 4 * k]; }

  /* ---------------------------------------------------------------- moving */
  function headTo(goal, run, dt) {
    const w = W(), S = w.S, v = S.view;
    if (!D.goal || Math.hypot(goal[0] - D.goal[0], goal[1] - D.goal[1]) > 6 || now() - D.planAt > 1.5) {
      D.goal = goal; D.planAt = now();
      D.path = w.findPath ? (w.findPath(v, D.pos, goal) || [goal]) : [goal];
    }
    const k = ppiAt(D.pos) || 1;
    let budget = (run ? RUN_IN_S : WALK_IN_S) * k * dt;
    let moved = false;
    while (budget > 0 && D.path.length) {
      const q = D.path[0], dx = q[0] - D.pos[0], dy = q[1] - D.pos[1], d = Math.hypot(dx, dy);
      if (d < 0.5) { D.path.shift(); continue; }
      const step = Math.min(budget, d);
      D.pos = [D.pos[0] + dx / d * step, D.pos[1] + dy / d * step];
      D.face = [dx / d, dy / d]; budget -= step; moved = true;
      if (step >= d - 1e-6) D.path.shift();
    }
    D.moving = moved; D.run = moved && !!run;
    return !D.path.length;
  }
  function faceToward(p) { if (!D.pos) return; const dx = p[0] - D.pos[0], dy = p[1] - D.pos[1], d = Math.hypot(dx, dy); if (d > 1) D.face = [dx / d, dy / d]; }
  function stand() { D.moving = false; D.run = false; D.path = []; D.goal = null; }

  /* One frame of the dog's life (called by the walker every frame). */
  function step(dt) {
    if (!D.on) return;
    const w = W(), S = w.S, t = now();
    if (!S.view || !S.room) return;
    if (!samePicture()) {
      if (D.mode === "follow" && S.view.zones.length) { arrive(); endTask(); }
      else { D.moving = false; return; }                       // waiting where you left it
    }
    if (!D.pos || !S.view.zones.length) return;
    if (D.mood && t > D.moodUntil) { D.mood = ""; D.words = ""; }
    if (D.act === "speak" && t > (D.actUntil || 0)) D.act = D.mode === "follow" ? "follow" : D.mode;
    if (D.act === "up") {                                     // getting up from playing dead
      stand();
      if (t >= D.upUntil) { D.act = "follow"; const fn = D.then; D.then = null; if (fn) fn(); }
      return;
    }
    if (D.ball && D.ball.state === "ground" && t > (D.ball.gone || Infinity)) D.ball = null;   // a dropped ball fades away
    if (D.mode === "dead" || D.mode === "sit") { stand(); return; }
    if (D.task && D.task.kind === "fetch") return fetchStep(dt, t);
    if (D.task && D.task.kind === "treat") return treatStep(dt, t);
    if (D.mode === "stay") {
      stand(); faceToward(S.pos);
      const far = distIn(D.pos, S.pos) > LONELY_IN;
      if (!far) D.lonelySince = 0;
      else if (!D.lonelySince) D.lonelySince = t;
      else if (t - D.lonelySince > LONELY_S && t - D.lonelyAt > LONELY_EVERY_S) { D.lonelyAt = t; bark("sad", "Woo…"); }
      return;
    }
    // follow
    const d = distIn(D.pos, S.pos);
    if (d > FAR_IN || (!D.settled && d > NEAR_IN + 6)) {
      D.settled = false;
      const done = headTo(besideOwner(), d > RUN_IF_IN, dt);
      if (done || distIn(D.pos, S.pos) <= NEAR_IN + 4) { D.settled = true; stand(); }
    } else { D.settled = true; stand(); if (!S.moving) faceToward(S.pos); }
  }

  function fetchStep(dt, t) {
    const S = W().S, T = D.task, b = D.ball;
    if (!b) { endTask(); return; }
    if (T.phase === "wind") {                                  // the throw: the ball leaves the hand after the arm swings
      stand(); faceToward(T.land); b.pos = handPoint();
      if (t - T.t > 0.45) { T.phase = "air"; T.t = t; T.from = b.pos.slice(); b.state = "air"; }
      return;
    }
    if (T.phase === "air" || T.phase === "chase") {
      if (b.state === "air") {
        const f = Math.min(1, (t - T.t) / 0.85);
        b.pos = [T.from[0] + (T.land[0] - T.from[0]) * f, T.from[1] + (T.land[1] - T.from[1]) * f];
        b.h = 52 * (1 - f) + 70 * 4 * f * (1 - f);             // out of the hand, up, and down to the floor
        if (f >= 1) { b.state = "ground"; b.h = 0; }
      }
      T.phase = "chase";
      const arrived = headTo(T.land, true, dt);
      if (arrived && b.state === "ground") { T.phase = "pickup"; T.t = t; stand(); faceToward(T.land); D.act = "pickup"; }
      return;
    }
    if (T.phase === "pickup") {
      stand();
      if (t - T.t > 0.55) { b.state = "mouth"; T.phase = "return"; D.act = "return"; }
      return;
    }
    if (T.phase === "return") {
      const done = headTo(besideOwner(), distIn(D.pos, S.pos) > 70, dt);
      carry();
      if (done || distIn(D.pos, S.pos) <= NEAR_IN + 4) {
        stand(); faceToward(S.pos);
        b.state = "ground"; b.h = 0; b.pos = [D.pos[0] + (S.pos[0] - D.pos[0]) * 0.45, D.pos[1] + (S.pos[1] - D.pos[1]) * 0.45];
        b.gone = t + 1.6; D.task = null; D.act = "follow"; D.settled = true;
        bark("happy", "Woof!");
      }
    }
  }
  function carry() {                                           // the ball in its mouth, at its head, in front of it
    const k = ppiAt(D.pos) || 1;
    D.ball.pos = [D.pos[0] + D.face[0] * 16 * k, D.pos[1] + D.face[1] * 6 * k];
    D.ball.h = 17;
  }
  function treatStep(dt, t) {
    const S = W().S, T = D.task;
    if (T.phase === "reach") {                                 // the treat comes out of the pocket
      if (t - T.t > 0.5) { T.phase = "come"; T.t = t; }
      stand(); faceToward(S.pos); return;
    }
    if (T.phase === "come") {
      const goal = besideOwner(), d = distIn(D.pos, S.pos);
      const done = d <= 24 || headTo(goal, d > RUN_IF_IN, dt);
      if (done || d <= 24) { stand(); faceToward(S.pos); T.phase = "eat"; T.t = t; D.treat = false; D.act = "eat"; D.mood = ""; D.words = "nom nom nom"; D.moodUntil = t + 2.7; D.seq++; }
      return;
    }
    if (T.phase === "eat") {
      stand(); faceToward(S.pos);
      if (t - T.t > 2.7) { D.task = null; D.act = "follow"; D.settled = true; bark("happy", "Woof!"); }
    }
  }

  /* ---------------------------------------------------------------- drawing */
  /* The dog as a figure for the walker's figure list (drawn and occluded like any avatar), or null. */
  function figure() {
    if (!D.on || !D.pos || !samePicture() || !G() || !G().has(KEY)) return null;
    const w = W(), z = w.zoneAt(w.S.view, D.pos), H = w.pxForInches(DOG_IN, D.pos, z);
    if (!H) return null;
    showBody(KEY, D.act, D.mood, D.moving);
    return { char: "pete", glb: KEY, p: D.pos, H, main: false, pet: true, mine: true, tag: "",
             motion: { vx: D.face[0], vy: D.face[1], moving: D.moving, run: D.run, face: D.face } };
  }
  /* Pets of the other players: their body moves follow what their owner's page says. */
  const lastCue = new Map();
  function remote(key, pet, peerKey) {
    showBody(key, pet.act, pet.mood, pet.moving);
    const seen = lastCue.get(peerKey);
    if (pet.cue && seen !== undefined && seen !== pet.seq && G() && G().has(peerKey)) G().playClip(peerKey, "wave");
    lastCue.set(peerKey, pet.seq);
  }

  /* Ball, treat and barks over the picture (screen space): for this page's dog and for everyone else's. */
  function overlay(c) {
    const w = W(), S = w.S;
    if (D.on && D.pos && samePicture()) {
      drawProps(c, { pos: D.pos, ball: D.ball ? D.ball.pos : null, bh: D.ball ? D.ball.h : 0, mood: D.mood, words: D.words, act: D.act },
                D.treat ? S.pos : null);
    }
    for (const pr of S.peers.values()) {
      if (!pr.pet || !pr.petDp) continue;
      const p = pr.pet;
      drawProps(c, { pos: pr.petDp, ball: p.ball, bh: p.bh || 0, mood: p.mood, words: p.words || (p.act === "eat" ? "nom nom nom" : p.mood ? "Woof!" : ""), act: p.act },
                p.cue === "treat" && p.act === "treat" ? pr.dp : null);
    }
  }
  function drawProps(c, d, treatAt) {
    const w = W(), S = w.S, s = S.fit.s;
    const kAt = p => ppiAt(p) || 1;
    if (d.ball) {                                              // a tennis ball, its shadow on the floor under it
      const k = kAt(d.ball), [bx, by] = w.toScreen(d.ball), r = Math.max(2.5, BALL_IN / 2 * k * s), lift = (d.bh || 0) * k * s;
      c.save();
      c.fillStyle = "rgba(0,0,0,.28)"; c.beginPath(); c.ellipse(bx, by, r * 1.1, r * 0.45, 0, 0, Math.PI * 2); c.fill();
      c.fillStyle = "#d4ec3a"; c.strokeStyle = "#7d8f12"; c.lineWidth = Math.max(1, r * 0.15);
      c.beginPath(); c.arc(bx, by - lift - r, r, 0, Math.PI * 2); c.fill(); c.stroke();
      c.strokeStyle = "rgba(255,255,255,.85)"; c.lineWidth = Math.max(1, r * 0.12);
      c.beginPath(); c.arc(bx - r * 0.9, by - lift - r, r * 0.7, -0.9, 0.9); c.stroke();
      c.beginPath(); c.arc(bx + r * 0.9, by - lift - r, r * 0.7, Math.PI - 0.9, Math.PI + 0.9); c.stroke();
      c.restore();
    }
    if (treatAt) {                                             // the treat in the person's hand
      const k = kAt(treatAt), [tx, ty] = w.toScreen(treatAt), size = Math.max(12, 6 * k * s);
      c.save(); c.font = size + "px system-ui, 'Segoe UI Emoji', 'Apple Color Emoji', sans-serif"; c.textAlign = "center"; c.textBaseline = "middle";
      c.fillText("\u{1F9B4}", tx + 10 * k * s, ty - 34 * k * s); c.restore();
    }
    if (d.words) {                                             // the bark: a speech bubble with the face
      const k = kAt(d.pos), [hx, hy] = w.toScreen(d.pos), top = hy - DOG_IN * k * s * (d.act === "dead" ? 0.45 : 1.0);
      const face = FACES[d.mood] || "", text = (face ? face + " " : "") + d.words;
      c.save(); c.font = "600 15px system-ui, 'Segoe UI Emoji', 'Apple Color Emoji', sans-serif";
      const tw = c.measureText(text).width + 18, bh = 28, bx = Math.min(Math.max(hx - tw / 2, 4), S.fit.cw - tw - 4), byy = Math.max(top - bh - 14, 4);
      c.fillStyle = "rgba(255,255,255,.96)"; c.strokeStyle = "rgba(20,20,30,.55)"; c.lineWidth = 1.5;
      c.beginPath(); c.roundRect ? c.roundRect(bx, byy, tw, bh, 12) : c.rect(bx, byy, tw, bh); c.fill(); c.stroke();
      c.beginPath(); c.moveTo(Math.min(Math.max(hx - 6, bx + 10), bx + tw - 16), byy + bh); c.lineTo(Math.min(Math.max(hx, bx + 14), bx + tw - 10), byy + bh + 10); c.lineTo(Math.min(Math.max(hx + 6, bx + 20), bx + tw - 4), byy + bh); c.closePath(); c.fill();
      c.fillStyle = "#16161f"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(text, bx + tw / 2, byy + bh / 2 + 1);
      c.restore();
    }
  }

  /* ---------------------------------------------------------------- the others' view */
  /* What goes out with presence (the server keeps exactly these, cleaned): nothing while the dog is not with you. */
  function presence() {
    if (!D.on || !D.pos || !samePicture()) return null;
    return { avatar: AVATAR_ID, name: "", pos: [D.pos[0], D.pos[1]], vx: D.face[0], vy: D.face[1], moving: D.moving, run: D.run,
             act: D.act === "pickup" ? "fetch" : D.act, mood: D.mood, words: D.words.slice(0, 24), ball: D.ball ? [D.ball.pos[0], D.ball.pos[1]] : null,
             bh: D.ball ? Math.round(D.ball.h) : 0, cue: D.task ? D.cue : "", seq: D.cueSeq };
  }
  /* While it is doing anything, the walker sends its quick moves so the others see it smoothly. */
  function busy() { return D.on && (D.moving || !!D.task || !!D.mood || (D.ball && D.ball.state !== "ground")); }

  /* ---------------------------------------------------------------- panel */
  function sync() {
    const on = D.on;
    const bringBtn = document.getElementById("petBring"); if (bringBtn) { bringBtn.textContent = on ? "Send the dog home" : "Bring your dog"; bringBtn.setAttribute("aria-pressed", String(on)); }
    for (const b of document.querySelectorAll("[data-pet-cmd]")) b.disabled = !on;
  }
  function wire() {
    const bringBtn = document.getElementById("petBring");
    if (!bringBtn || bringBtn.dataset.wired) return;
    bringBtn.dataset.wired = "1";
    bringBtn.addEventListener("click", () => (D.on ? sendHome() : bring()));
    for (const b of document.querySelectorAll("[data-pet-cmd]")) b.addEventListener("click", () => { const f = command[b.dataset.petCmd]; if (f) f(); });
    sync();
    try { const kept = JSON.parse(localStorage.getItem(STORE) || "null"); if (kept && kept.on) setTimeout(() => bring(), 600); } catch (e) { /* storage is a convenience */ }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", wire); else wire();

  window.PubCastPet = { step, figure, overlay, presence, busy, remote, command, bring, sendHome, bodyFor, state: D, KEY };
})();
