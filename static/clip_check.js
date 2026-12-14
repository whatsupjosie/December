/* Control Room shoot editor: "Preview first 30 s" and "Check this clip"
 * (server side: modules/clip_check_routes.py).
 *
 * The preview sends only the start of the file. Phones and cameras usually write the index of an
 * MP4 or MOV (the "moov" box) at the END, so the slice is the start of the picture data followed
 * by that index; without it FFmpeg cannot read the slice at all.
 */
(function (global) {
"use strict";

const SECONDS = 30;
const MB = 1024 * 1024;
const SEND_WHOLE_UNDER = 8 * MB;      // slicing a small file saves nothing
const SAMPLE_CAP = 200 * MB;          // the server takes 256 MB for a preview
const UNKNOWN_LENGTH_SLICE = 24 * MB; // used when a file does not say how long it is
const CHECK_MAX_BYTES = 2 * 1024 * MB;
const CHECK_MAX_SECONDS = 15 * 60;

const view = async (blob, start, end) => new DataView(await blob.slice(start, end).arrayBuffer());
const fourcc = (data, at) => String.fromCharCode(data.getUint8(at), data.getUint8(at + 1), data.getUint8(at + 2), data.getUint8(at + 3));
const u64 = (data, at) => data.getUint32(at) * 4294967296 + data.getUint32(at + 4);

// The top-level boxes of an MP4/MOV file, or null when this is not one.
async function mp4Index(blob) {
  const found = {mdat: null, moov: null, fragmented: false};
  let at = 0;
  for (let count = 0; count < 256 && at + 8 <= blob.size; count++) {
    const head = await view(blob, at, Math.min(at + 16, blob.size));
    let size = head.getUint32(0), header = 8;
    const type = fourcc(head, 4);
    if (count === 0 && !["ftyp", "moov", "mdat", "wide", "free", "skip", "pnot"].includes(type)) return null;
    if (size === 1) {
      if (head.byteLength < 16) break;
      size = u64(head, 8); header = 16;
    } else if (size === 0) size = blob.size - at;
    if (size < header) break;
    const box = {start: at, header, size: Math.min(size, blob.size - at)};
    if (type === "mdat" && (!found.mdat || box.size > found.mdat.size)) found.mdat = box;
    if (type === "moov") found.moov = box;
    if (type === "moof") { found.fragmented = true; break; }
    at += size;
  }
  return found.mdat || found.fragmented ? found : null;
}

// Length of the clip in seconds from moov/mvhd, or 0.
async function mp4Seconds(blob, moov) {
  const end = moov.start + moov.size;
  let at = moov.start + moov.header;
  while (at + 8 <= end) {
    const head = await view(blob, at, at + 8);
    const size = head.getUint32(0);
    if (fourcc(head, 4) === "mvhd") {
      const body = await view(blob, at + 8, Math.min(at + 40, end));
      const long = body.getUint8(0) === 1;
      const scale = body.getUint32(long ? 20 : 12);
      const length = long ? u64(body, 24) : body.getUint32(16);
      return scale ? length / scale : 0;
    }
    if (size < 8) break;
    at += size;
  }
  return 0;
}

// Bytes that should hold the first SECONDS of a file this long, with room for uneven bit rates.
function sliceBytes(size, total, factor) {
  const estimate = total > 0 && Number.isFinite(total)
    ? Math.ceil(size * Math.min(1, (SECONDS + 3) / total) * 1.2) + MB
    : UNKNOWN_LENGTH_SLICE;
  return Math.min(SAMPLE_CAP, estimate * factor);
}

// What to send for a preview: {body, partial}. `duration` is the browser's reading, if it has one.
async function buildSample(file, {factor = 1, duration = 0} = {}) {
  const whole = {body: file, partial: false};
  if (file.size <= SEND_WHOLE_UNDER) return whole;
  const index = await mp4Index(file);
  if (index && !index.fragmented && index.mdat && index.moov) {
    const {mdat, moov} = index;
    const total = await mp4Seconds(file, moov) || duration;
    const dataStart = mdat.start + mdat.header;
    const dataEnd = mdat.start + mdat.size;
    const cut = Math.min(dataEnd, dataStart + sliceBytes(mdat.size - mdat.header, total, factor));
    if (moov.start < mdat.start) {
      return cut >= file.size ? whole : {body: file.slice(0, cut), partial: true};
    }
    if (cut >= dataEnd && file.size <= SAMPLE_CAP) return whole;
    // Everything before the cut keeps its place, so the index still points at the right bytes.
    // Only the picture box's declared size changes, so the index can follow it.
    const header = new DataView(new ArrayBuffer(mdat.header));
    const length = cut - mdat.start;
    if (mdat.header === 16) {
      header.setUint32(0, 1);
      header.setUint32(8, Math.floor(length / 4294967296));
      header.setUint32(12, length % 4294967296);
    } else header.setUint32(0, length);
    [..."mdat"].forEach((letter, i) => header.setUint8(4 + i, letter.charCodeAt(0)));
    return {body: new Blob([file.slice(0, mdat.start), header.buffer, file.slice(dataStart, cut),
                            file.slice(moov.start, moov.start + moov.size)]), partial: true};
  }
  const cut = sliceBytes(file.size, duration, factor);
  return cut >= file.size ? whole : {body: file.slice(0, cut), partial: true};
}

if (typeof module !== "undefined" && module.exports) module.exports = {buildSample, mp4Index, mp4Seconds};
if (typeof document === "undefined") return;

const $ = id => document.getElementById(id);
const ui = {
  preview: $("ed-clip-preview"), check: $("ed-clip-check"), pick: $("ed-clip-pick"),
  panel: $("ed-clip-panel"), status: $("ed-clip-status"), cancel: $("ed-clip-cancel"),
  close: $("ed-clip-close"), video: $("ed-clip-sample"), report: $("ed-clip-report"),
};
if (!ui.check || !ui.preview || !ui.panel) return;

let picked = null, waiting = null, request = null, running = 0, sampleURL = null;

const size = bytes => bytes >= 1024 * MB ? (bytes / (1024 * MB)).toFixed(1) + " GB"
  : bytes >= MB ? Math.round(bytes / MB) + " MB" : Math.max(1, Math.round(bytes / 1024)) + " KB";

function say(text, failed = false) {
  ui.panel.hidden = false;
  ui.status.textContent = text;
  ui.status.style.color = failed ? "#ff8585" : "#91dfaf";
}

function clearResults() {
  ui.video.onerror = ui.video.ontimeupdate = null;
  ui.video.pause(); ui.video.removeAttribute("src"); ui.video.load(); ui.video.hidden = true;
  if (sampleURL) URL.revokeObjectURL(sampleURL);
  sampleURL = null;
  ui.report.textContent = ""; ui.report.hidden = true;
}

function busy(on) {
  ui.preview.disabled = ui.check.disabled = on;
  ui.cancel.hidden = !on;
}

// Clips recorded in the Studio are named by their take, so give the server an ending it knows.
function fileName(name, blob) {
  if (/\.(mp4|mov|m4v|webm|mkv|avi|mpg|mpeg|3gp|3g2|wmv|arv|mp3|wav|wave|m4a|m4b|m4p|m4r|aac|ogg|oga|opus|flac|aif|aiff|amr|caf|wma)$/i.test(name)) return name;
  const endings = {"video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm",
    "video/x-matroska": ".mkv", "audio/webm": ".webm", "audio/mp4": ".m4a", "audio/wav": ".wav",
    "audio/mpeg": ".mp3", "audio/ogg": ".ogg"};
  return name + (endings[String(blob.type).split(";")[0]] || ".mp4");
}

// The browser's own reading of the length; 0 when it cannot tell (some codecs, some recordings).
function mediaSeconds(blob) {
  return new Promise(resolve => {
    const media = document.createElement(String(blob.type).startsWith("audio/") ? "audio" : "video");
    const url = URL.createObjectURL(blob);
    let settled = false;
    const done = value => {
      if (settled) return;
      settled = true; clearTimeout(timer);
      media.removeAttribute("src"); media.load(); URL.revokeObjectURL(url);
      resolve(value);
    };
    const timer = setTimeout(() => done(0), 5000);
    media.preload = "metadata";
    media.onloadedmetadata = () => done(Number.isFinite(media.duration) ? media.duration : 0);
    media.onerror = () => done(0);
    media.src = url;
  });
}

// XMLHttpRequest rather than fetch, because only it reports how much has been sent.
function send(url, body, name, responseType, progress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    request = xhr;
    xhr.open("POST", url);
    xhr.responseType = responseType;
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.setRequestHeader("X-Filename", encodeURIComponent(name));
    const token = global.ReachAuth?.getToken();
    if (token) xhr.setRequestHeader("Authorization", "Bearer " + token);
    xhr.upload.onprogress = event => { if (event.lengthComputable) progress(event.loaded / event.total); };
    xhr.upload.onload = () => progress(1);
    xhr.onerror = () => reject(Error("PubCast did not answer. Check that it is still running."));
    xhr.onabort = () => reject(Object.assign(Error("Cancelled."), {cancelled: true}));
    xhr.onload = async () => {
      if (xhr.status >= 200 && xhr.status < 300) return resolve(xhr);
      let detail = "";
      try {
        const data = responseType === "blob" ? JSON.parse(await xhr.response.text()) : xhr.response;
        if (typeof data?.detail === "string") detail = data.detail;
      } catch (_) { /* the answer was not JSON */ }
      if (xhr.status === 401) detail = "You are signed out. Sign in again, then press the button again.";
      reject(Object.assign(Error(detail || "PubCast refused the file (" + xhr.status + ")."), {status: xhr.status}));
    };
    xhr.send(body);
  });
}

// False only when the host says it has no FFmpeg. Any other trouble shows up when the file is sent.
async function hostCanReadVideo() {
  try {
    const token = global.ReachAuth?.getToken();
    const answer = await (global.ReachAuth?.nativeFetch || fetch)("/api/media/clip/ready",
      {headers: token ? {Authorization: "Bearer " + token} : {}});
    return !answer.ok || (await answer.json()).ffmpeg !== false;
  } catch (_) { return true; }
}

const NO_FFMPEG = "FFmpeg is not installed on the computer running PubCast";

// Without FFmpeg the preview still answers "is this the right file": the browser plays it itself.
function playFromDevice(clip) {
  sampleURL = URL.createObjectURL(clip.blob);
  ui.video.onerror = () => say(NO_FFMPEG + ", and this browser cannot play " + clip.name + " by itself.", true);
  ui.video.ontimeupdate = () => { if (ui.video.currentTime >= SECONDS) ui.video.pause(); };
  ui.video.src = sampleURL; ui.video.hidden = false;
  say(NO_FFMPEG + ", so " + clip.name + " is playing straight from this device. Nothing was sent.");
}

async function preview(clip, stillWanted) {
  const name = fileName(clip.name, clip.blob);
  say("Reading " + clip.name + "…");
  if (!await hostCanReadVideo()) { if (stillWanted()) playFromDevice(clip); return; }
  const duration = await mediaSeconds(clip.blob);
  // If the first slice cannot be read, try once with a larger one.
  for (const factor of [1, 4]) {
    const sample = await buildSample(clip.blob, {factor, duration});
    if (!stillWanted()) return;
    const amount = sample.partial ? size(sample.body.size) + " of " + size(clip.blob.size) : "all " + size(clip.blob.size);
    let xhr;
    try {
      xhr = await send("/api/media/clip/preview", sample.body, name, "blob", part => say(part < 1
        ? "Sending " + amount + " of " + clip.name + ": " + Math.floor(part * 100) + "%"
        : "Making the preview of " + clip.name + "…"));
    } catch (error) {
      if (error.status === 422 && sample.partial && factor === 1) continue;
      throw error;
    }
    const seconds = Math.round(Number(xhr.getResponseHeader("X-Sample-Seconds")) || 0);
    sampleURL = URL.createObjectURL(xhr.response);
    ui.video.src = sampleURL; ui.video.hidden = false;
    const what = sample.partial || seconds >= SECONDS ? "The first " + seconds + " seconds of " : "All " + seconds + " seconds of ";
    const sound = xhr.getResponseHeader("X-Has-Audio") === "1" ? "" : " No sound came through in this preview.";
    say(what + clip.name + ". Sent " + amount + "." + sound);
    return;
  }
}

async function check(clip, stillWanted) {
  if (String(clip.blob.type).startsWith("audio/")) throw Error(clip.name + " is sound only. This check reads picture files.");
  if (clip.blob.size > CHECK_MAX_BYTES) throw Error(clip.name + " is " + size(clip.blob.size) + ". This check takes files up to 2 GB.");
  say("Reading " + clip.name + "…");
  // Say no before sending anything, not after.
  if (await mediaSeconds(clip.blob) > CHECK_MAX_SECONDS) throw Error(clip.name + " is longer than 15 minutes, the most this check takes.");
  if (!await hostCanReadVideo()) throw Error(NO_FFMPEG + ", so it cannot check video yet. Nothing was sent.");
  if (!stillWanted()) return;
  const xhr = await send("/api/media/clip/check", clip.blob, fileName(clip.name, clip.blob), "json", part => say(part < 1
    ? "Sending all " + size(clip.blob.size) + " of " + clip.name + ": " + Math.floor(part * 100) + "%"
    : "Measuring " + clip.name + ". A long clip can take a few minutes."));
  ui.report.textContent = xhr.response.report;
  ui.report.hidden = false;
  say("Checked " + clip.name + ".");
}

async function run(action, clipSource) {
  const mine = ++running;
  const stillWanted = () => mine === running;
  clearResults(); busy(true);
  try {
    const clip = await clipSource();
    if (stillWanted()) await action(clip, stillWanted);
  } catch (error) {
    if (stillWanted()) say(error.message || String(error), !error.cancelled);
  } finally {
    if (stillWanted()) { busy(false); request = null; }
  }
}

// The clip selected in the bin, else (for the check) the file last previewed, else ask for one.
function start(action, reuse) {
  const editor = global.PubCastShootAssembly;
  if (editor?.hasSelectedClip?.()) return run(action, () => editor.selectedClip());
  if (reuse && picked) return run(action, async () => picked);
  waiting = action;
  ui.pick.value = "";
  ui.pick.click(); // must happen inside the button press, or the browser will not open the chooser
}

function stop(message) {
  running++;
  request?.abort(); request = null;
  busy(false);
  if (message) say(message);
}

ui.preview.addEventListener("click", () => start(preview, false));
ui.check.addEventListener("click", () => start(check, true));
ui.pick.addEventListener("change", () => {
  const file = ui.pick.files[0];
  if (!file || !waiting) return;
  picked = {blob: file, name: file.name};
  run(waiting, async () => picked);
});
ui.cancel.addEventListener("click", () => stop("Cancelled."));
ui.close.addEventListener("click", () => { stop(); clearResults(); ui.panel.hidden = true; });
})(typeof window !== "undefined" ? window : globalThis);
