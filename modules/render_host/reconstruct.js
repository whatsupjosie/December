/* PubCast reconstruction render host.
 *
 * Draws recorded 2.5D production frames with the live studio's own renderer, one frame per call
 * entry, on a fixed time step, so the same performance data always gives the same pictures.
 * The rebuild driver supplies fixed frame steps. The recording library can also inspect one still locally.
 *
 * Copyright 2026 Rearview Foresight. Feic Mo Chroí — See My Heart.
 */
(function () {
"use strict";
const Core = window.PubCast25D, Renderer = window.PubCast25DRenderer;
const W = Renderer.W, H = Renderer.H;
const AVATARS = {female: "/static/world/test_avatars/WalkingGirl.glb", male: "/static/world/test_avatars/MakeHuman_Male.glb"};
const out = document.getElementById("out");
const outCtx = out.getContext("2d", {alpha: false});
const world = document.createElement("canvas"); world.width = W; world.height = H;
const mixCanvas = document.createElement("canvas"); mixCanvas.width = W; mixCanvas.height = H;
const mixCtx = mixCanvas.getContext("2d", {alpha: false});
let pkg = null, assets = {}, loaded = new Map(), scale = 1;
// The sizes a reconstruction may be drawn at: the studio's 1280x720 picture times a whole or half step, so every
// line lands on the same place in the picture at any size.
const SIZES = {"1280x720": 1, "1920x1080": 1.5, "2560x1440": 2, "3840x2160": 3};
function setSize(width, height) {
  const k = SIZES[width + "x" + height];
  if (!k) throw Error("Picture size must be one of " + Object.keys(SIZES).join(", ") + ": " + width + "x" + height);
  if (k === scale && out.width === width) return;
  for (const c of [out, world, mixCanvas]) { c.width = width; c.height = height; }
  scale = k;
}

function glb() {
  if (window.PubCastGLB) return Promise.resolve(window.PubCastGLB);
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error("3D actor renderer did not load")), 20000);
    document.addEventListener("pubcast-glb-ready", () => { clearTimeout(timer); resolve(window.PubCastGLB); }, {once: true});
  });
}
function staticPath(value) {
  if (value == null || value === "") return null;
  if (typeof value !== "string" || !(/^\/static\/[A-Za-z0-9_\-./]+$/.test(value) || value === "/assets/pete_avatar_pubcast_v56.glb") || value.includes("..")) throw Error("Asset path is not a supported bundled asset: " + value);
  return value;
}
function image(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(Error("Set image could not be read: " + url));
    img.src = url;
  });
}
function shotOf(spec) {
  if (!spec || !Array.isArray(spec.center) || spec.center.length !== 2) throw Error("Shot needs center [x, y]");
  const center = spec.center.map(Number), zoom = Number(spec.zoom);
  if (!center.every(n => Number.isFinite(n) && n >= 0 && n <= 1)) throw Error("Shot center must be within 0..1");
  if (!Number.isFinite(zoom) || zoom < 1 || zoom > 4) throw Error("Shot zoom must be within 1..4");
  return {center, zoom};
}

async function prepare(spec) {
  // No partially loaded set may be rendered or mistaken for the previous set.
  // Publish readiness only after every required actor and image has loaded.
  pkg = null;
  setSize(spec.width == null ? W : spec.width, spec.height == null ? H : spec.height);
  const engine = await glb();
  if (!Core.PACKAGES[spec.package]) throw Error("Unknown production package: " + spec.package);
  const nextPackage = Core.PACKAGES[spec.package];
  const requested = new Map(), nextAssets = {};
  for (const p of spec.performers || []) {
    const url = p.avatar_url ? staticPath(p.avatar_url) : AVATARS[p.avatar];
    if (!url) throw Error("Performer " + p.id + " has no avatar");
    if (requested.has(p.id)) throw Error("Duplicate performer: " + p.id);
    requested.set(p.id, url);
  }
  // A new cast member or set image must not restart another actor's clip.
  // A changed avatar is replaced by load() only after its new asset succeeds.
  for (const id of loaded.keys()) if (!requested.has(id)) { engine.clear(id); loaded.delete(id); }
  const report = {package: nextPackage.id, performers: [], assets: {}, width: out.width, height: out.height};
  for (const p of spec.performers || []) {
    const url = requested.get(p.id);
    const info = loaded.get(p.id) === url && engine.has(p.id)
      ? engine.info(p.id) : await engine.load(p.id, url, p.slot || p.id);
    loaded.set(p.id, url);
    report.performers.push({id: p.id, url, clips: info.clips, tris: info.tris, bones: info.bones, skinned: info.skinned});
  }
  for (const layer of ["back", "mid", "front"]) {
    const url = staticPath(spec.assets && spec.assets[layer]);
    if (url) { nextAssets[layer] = await image(url); report.assets[layer] = url; }
  }
  engine.setHologram(!!spec.hologram);
  assets = nextAssets; pkg = nextPackage;
  return report;
}

function sceneState(scene, frame, reuse) {
  return {
    performers: (scene.performers || []).map(p => ({
      id: p.id, position: p.position, vx: p.vx || 0, vy: p.vy || 0, moving: !!p.moving,
      influence: p.influence, response: p.response})),
    influence: scene.influence,
    lowerThird: !!scene.lowerThird, lowerText: scene.lowerText || "", scores: scene.scores || [0, 0],
    blackout: !!scene.blackout || !!frame.black_output, voxelProp: scene.voxelProp || null, assets,
    avatarBridge: window.PubCastGLB, pixelScale: scale, renderScale: scale, recordedPlayback: true,
    reuseActorFrame: reuse, actorFrameStamp: frame.stamp};
}

function drawOne(ctx, frame) {
  const engine = window.PubCastGLB, scene = frame.scene || {};
  for (const p of scene.performers || []) {
    if (!loaded.has(p.id) || !engine.has(p.id)) throw Error("Recorded performer is not loaded: " + p.id);
  }
  const events = frame.animation_events || (frame.gestures || []).map(data => ({kind: "gesture", data}));
  for (const event of events) {
    const data = event.data || {};
    if (event.kind === "reset" && data.action === "back_to_one") {
      const ids = data.scope === "all" ? Array.from(loaded.keys()) : data.performer_ids || [];
      for (const id of ids) if (loaded.has(id)) engine.stopClip(id);
    } else if (event.kind === "gesture") {
      if (loaded.has(data.performer) && !engine.playClip(data.performer, String(data.clip)))
        frame.notes.push("no clip " + data.clip + " on " + data.performer);
    }
  }
  for (const p of scene.performers || []) {
    if (loaded.has(p.id) && Number.isFinite(p.jaw)) engine.setJaw(p.id, p.jaw);
  }
  const shot = shotOf(frame.shot);
  const primary = sceneState(scene, frame, false);
  Renderer.renderCamera(ctx, pkg, shot, primary, world, frame.dt);
  if (primary.avatarError) throw Error(primary.avatarError);
  if (frame.mix_to && frame.mix > 0) {
    // A dissolve: the incoming camera sees the same actor pose (no second animation step).
    const incoming = sceneState(scene, frame, true);
    Renderer.renderCamera(mixCtx, pkg, shotOf(frame.mix_to), incoming, world, 0);
    if (incoming.avatarError) throw Error(incoming.avatarError);
    ctx.save(); ctx.globalAlpha = Math.min(1, frame.mix); ctx.drawImage(mixCanvas, 0, 0); ctx.restore();
  }
}

function renderFrames(frames, options) {
  if (!pkg) throw Error("prepare() first");
  const format = options && options.format === "jpeg" ? "image/jpeg" : "image/png";
  const quality = options && Number.isFinite(options.quality) ? options.quality : 0.95;
  const results = [];
  for (const frame of frames) {
    frame.notes = [];
    try {
      drawOne(outCtx, frame);
      const url = out.toDataURL(format, quality);
      results.push({stamp: frame.stamp, data: url.slice(url.indexOf(",") + 1), notes: frame.notes});
    } catch (e) {
      results.push({stamp: frame.stamp, error: String(e && e.message || e), notes: frame.notes});
    }
  }
  return results;
}

function inspectFrame(frame) {
  if (!pkg) throw Error("Load the recorded set first.");
  drawOne(outCtx, {...frame, notes: []});
}

window.PubCastReconstruct = {prepare, renderFrames, inspectFrame, get width() { return out.width; }, get height() { return out.height; },
  sizes: () => Object.keys(SIZES),
  packages: () => Object.fromEntries(Object.entries(Core.PACKAGES).map(([id, p]) => [id,
    {cameras: p.cameras.map(c => ({id: c.id, label: c.label, center: c.center, zoom: c.zoom})),
     performers: p.performers.map(x => ({id: x.id, slot: x.slot, avatar: x.avatar, position: x.position}))}]))};
document.documentElement.dataset.reconstruct = "ready";
})();
