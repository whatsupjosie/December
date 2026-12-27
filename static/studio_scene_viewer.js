const marker = document.getElementById("marker");
const take = decodeURIComponent(location.hash.slice(1));
const base = "/api/recording/" + encodeURIComponent(take);
const index = document.getElementById("index");
const angle = document.getElementById("angle");
const status = document.getElementById("status");
const renderer = window.PubCastReconstruct;
const packages = renderer.packages();
const play = document.getElementById("play");
const save = document.getElementById("export");
const download = document.getElementById("download");
const canvas = document.getElementById("out");
const mime = canvas.captureStream && window.MediaRecorder && ["video/mp4;codecs=avc1.42001f","video/mp4"]
  .find(type=>MediaRecorder.isTypeSupported(type));
if (!mime) save.title="This browser cannot record MP4. Use Rebuild video on a host with Chromium and FFmpeg.";
let current, playback, signature;
function beginExport(controller) {
  const stream = canvas.captureStream(30);
  const chunks = [];
  let recorder, failure, bytes = 0;
  const release = ()=>stream.getTracks().forEach(track=>track.stop());
  try {
    recorder = new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:5000000});
    const done = new Promise(resolve=>{recorder.onstop=resolve;});
    recorder.onerror = e=>{failure=e.error||Error("MP4 encoding failed.");controller.abort();};
    recorder.ondataavailable = e=>{
      bytes += e.data.size;
      if(bytes>128*1024*1024){
        failure=Error("Preview exceeds 128 MiB. Use Rebuild video for long recordings.");
        controller.abort();
      } else if(e.data.size) chunks.push(e.data);
    };
    recorder.start(1000);
    return async keep=>{
      try {
        if(recorder.state!=="inactive")recorder.stop();
        await done;
        if(failure)throw failure;
        if(!keep||controller.signal.aborted)return;
        if(!chunks.length)throw Error("The browser produced no MP4 frames.");
        if(download.href)URL.revokeObjectURL(download.href);
        download.href=URL.createObjectURL(new Blob(chunks,{type:"video/mp4"}));
        download.download=take.replace(/[^a-z0-9_-]/gi,"_")+"-silent-preview.mp4";
        download.hidden=false;
      } finally {release();}
    };
  } catch(error){release();throw error;}
}
async function prepare(scene) {
  const pkg = packages[scene.package];
  if (!pkg?.cameras?.length) throw Error("The recorded set is unavailable on this host.");
  const key = JSON.stringify([scene.package, scene.assets, scene.hologram,
    scene.performers.map(p=>[p.id,p.slot,p.avatar,p.avatar_url])]);
  if (key===signature) return;
  signature = null;
  const selected = angle.value;
  angle.replaceChildren(...pkg.cameras.map(c => new Option(c.label || c.id, c.id)));
  if (pkg.cameras.some(c => c.id === selected)) angle.value = selected;
  await renderer.prepare(scene);
  signature = key;
}

async function read(path) {
  const response = await fetch(base + path, {cache: "no-store"});
  const data = await response.json();
  if (!response.ok) throw Error(data.detail || "Could not read the recording.");
  return data;
}

function draw(dt = 0, events = []) {
  const cameras = packages[current.scene.package].cameras;
  const shot = cameras.find(camera => camera.id === angle.value);
  const frame = {animation_events:events,scene: current.scene, shot, stamp: Number(index.value), dt};
  renderer.inspectFrame(frame);
  status.textContent = "Update " + index.value + " of " + index.max +
    " · " + current.seconds.toFixed(2) + " s · " + current.scene.package + (playback?" · playing":" · still preview");
}

async function load() {
  marker.textContent="";
  save.disabled = play.disabled = index.disabled = angle.disabled = true;
  status.textContent = "Loading stage…";
  try {
    current = await read("/scene-update?index=" + (Number(index.value) - 1));
    await prepare(current.scene);
    play.disabled = false;
    save.disabled = !mime;
    draw(0.1);
    angle.disabled = false;
  } catch (error) {
    status.textContent = error.message;
  } finally {
    index.disabled = false;
  }
}

index.onchange = load;
angle.onchange = () => {
  try { draw(); } catch (error) { status.textContent = error.message; }
};
try {
  const summary = await read("/scene-summary");
  if (!summary.performance_frames) throw Error("No Studio updates recorded.");
  index.max = summary.performance_frames;
  await load();
} catch (error) {
  status.textContent = error.message;
}

async function* updates(signal) {
  const res = await fetch(base+"/scene-playback",{signal,cache:"no-store"});
  if (!res.ok) throw Error((await res.json()).detail || "Cannot open this take.");
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    while (true) {
      const {value,done} = await reader.read();
      if (done) throw Error("Playback stream ended early.");
      buffer += value;
      let split;
      while ((split=buffer.indexOf("\n"))>=0) {
        const item = JSON.parse(buffer.slice(0,split));
        buffer = buffer.slice(split+1);
        if (item.error) throw Error(item.error);
        yield item;
        if (item.end != null) return;
      }
    }
  } finally { await reader.cancel().catch(()=>{}); }
}

play.onclick = ()=>run(false);
save.onclick = ()=>run(true);
async function run(exportVideo) {
  if (playback) { playback.abort(); return; }
  const controller = playback = new AbortController();
  const signal = controller.signal;
  save.disabled = index.disabled = angle.disabled = true;
  if(exportVideo)download.hidden=true;
  let finish, completed=false;
  play.textContent = "Stop";
  status.textContent = "Opening recording…";
  marker.textContent="";
  let count=0, clock=0, start;
  try {
    // Clear any retained gesture and seat weights when restarting a take.
    for(const actor of current.scene.performers) window.PubCastGLB.clear(actor.id);
    signature = null;
    for await (const item of updates(signal)) {
      signal.throwIfAborted();
      const target = item.end ?? item.seconds;
      if (count) {
        while (clock < target) {
          const now = await new Promise(resolve=>requestAnimationFrame(resolve));
          signal.throwIfAborted();
          const next = Math.min(target,(now-start)/1000);
          if(next<=clock)continue;
          draw(Math.min(.1,next-clock));
          clock = next;
        }
      }
      if (item.end != null) break;
      if(item.marker){
        const {room,program,preview,audio,jeremy}=item.marker;
        const levels=Object.entries(audio.rms_dbfs).map(([k,v])=>k+" "+v+" dBFS").join(", ");
        marker.textContent=[target.toFixed(2)+" s · "+room.id, "Program "+(program||"unset"),
          "Preview "+(preview||"unset"),"Mix "+audio.mix_sequence,levels||"no fresh levels",jeremy].join(" · ");
        continue;
      }
      await prepare(item.scene);
      signal.throwIfAborted();
      current = item;
      index.value = ++count;
      angle.disabled = exportVideo;
      if(count===1) {
        if(exportVideo)finish=beginExport(controller);
        clock = target;
        start = performance.now()-target*1000;
      }
      draw(0,item.events);
    }
    completed = count>0;
    status.textContent = count+" recorded updates played.";
    if(finish&&completed)await new Promise(resolve=>setTimeout(resolve,100));
  } catch(error) {
    status.textContent = signal.aborted ? "Stopped at update "+index.value : error.message;
  } finally {
    if(finish){
      try {await finish(completed);}
      catch(error){status.textContent=error.message;}
    }
    controller.abort();
    playback = null;
    save.disabled = !mime;
    play.textContent = "Play from start";
    index.disabled = false;
    angle.disabled = !signature;
  }
};
window.addEventListener("pagehide",()=>playback?.abort());
