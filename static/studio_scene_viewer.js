const follow = document.getElementById("program");
let cut=null;
const marker = document.getElementById("marker");
const take = decodeURIComponent(location.hash.slice(1));
const base = "/api/recording/" + encodeURIComponent(take);
const index = document.getElementById("index");
const angle = document.getElementById("angle");
const status = document.getElementById("status");
const renderer = window.PubCastReconstruct;
const packages = renderer.packages();
const play = document.getElementById("play");
const sound = document.getElementById("sound");
const master = document.getElementById("master");
const masterDownload = document.getElementById("master-download");
const save = document.getElementById("export");
const download = document.getElementById("download");
const canvas = document.getElementById("out");
const mime = canvas.captureStream && window.MediaRecorder && ["video/mp4;codecs=avc1.42001f","video/mp4"]
  .find(type=>MediaRecorder.isTypeSupported(type));
if (!mime) save.title="This browser cannot record MP4. Use Rebuild video on a host with Chromium and FFmpeg.";
let current, openingScene, playback, signature;
function beginExport(controller,audioTrack) {
  const format=audioTrack?["video/mp4;codecs=avc1.42001f,mp4a.40.2","video/mp4"].find(t=>MediaRecorder.isTypeSupported(t)):mime;
  if(!format)throw Error("MP4 with sound is unavailable in this browser.");
  const stream = canvas.captureStream(30);
  if(audioTrack)stream.addTrack(audioTrack);
  const chunks = [];
  let recorder, failure, bytes = 0;
  const release = ()=>stream.getTracks().forEach(track=>track.stop());
  try {
    recorder = new MediaRecorder(stream,{mimeType:format,videoBitsPerSecond:5000000});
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
        const previous = download.href;
        download.href = URL.createObjectURL(new Blob(chunks, {type: "video/mp4"}));
        if (previous) URL.revokeObjectURL(previous);
        download.download=take.replace(/[^a-z0-9_-]/gi,"_")+(audioTrack?"-preview.mp4":"-silent-preview.mp4");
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

function draw(dt = 0, events = [], seconds = current.seconds) {
  const cameras = packages[current.scene.package].cameras;
  const shot = cameras.find(camera => camera.id === angle.value);
  const frame = {animation_events:events,scene: current.scene, shot, stamp: Number(index.value), dt};
  if(playback && follow.checked){
    const find=id=>cameras.find(c=>"p25d_"+current.scene.package+"_"+c.id===id);
    const next=find(cut?.source), previous=find(cut?.previous);
    if(!next)frame.black_output=true;
    else if(previous&&cut.duration>0&&seconds<cut.at+cut.duration){
      frame.shot=previous;
      frame.mix_to=next;
      frame.mix=Math.max(0,(seconds-cut.at)/cut.duration);
    }else frame.shot=next;
  }
  renderer.inspectFrame(frame);
  status.textContent = "Update " + index.value + " of " + index.max +
    " · " + seconds.toFixed(2) + " s · " + current.scene.package + (playback?" · playing":" · still preview");
}

async function load() {
  marker.textContent="";
  master.disabled = save.disabled = play.disabled = index.disabled = angle.disabled = true;
  status.textContent = "Loading stage…";
  try {
    current = await read("/scene-update?index=" + (Number(index.value) - 1));
    if(Number(index.value)===1)openingScene=current.scene;
    await prepare(current.scene);
    master.disabled = play.disabled = false;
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
function nextPaint(signal){
  return new Promise((resolve,reject)=>{
    const stop=()=>{cancelAnimationFrame(id);reject(signal.reason);};
    signal.addEventListener("abort",stop,{once:true});
    const id=requestAnimationFrame(()=>{signal.removeEventListener("abort",stop);resolve();});
  });
}
async function run(exportVideo) {
  if (playback) { playback.abort(); return; }
  const controller = playback = new AbortController();
  const signal = controller.signal;
  master.disabled = save.disabled = index.disabled = angle.disabled = true;
  cut=null;
  follow.disabled=sound.disabled=true;
  let finish, completed=false, context, player, track, url;
  play.textContent = "Stop";
  status.textContent = "Opening recording…";
  marker.textContent="";
  let count=0, clock=0, start, sampled=0, lastAdvance;
  try {
    if(sound.checked){
      context=new AudioContext();
      await context.resume();
      status.textContent="Mixing recorded sound…";
      const response=await fetch(base+"/scene-audio",{cache:"no-store",signal});
      if(response.status===204)throw Error("No recorded sound. Uncheck Take sound to play silently.");
      if(!response.ok)throw Error((await response.json()).detail||"Audio preview failed.");
      url=URL.createObjectURL(await response.blob());
      player=new Audio(url);
      const node=context.createMediaElementSource(player);
      node.connect(context.destination);
      if(exportVideo){
        const capture=context.createMediaStreamDestination();
        node.connect(capture);
        track=capture.stream.getAudioTracks()[0];
      }
    }
    // Clear any retained gesture and seat weights when restarting a take.
    for(const actor of current.scene.performers) window.PubCastGLB.clear(actor.id);
    signature = null;
    for await (const item of updates(signal)) {
      signal.throwIfAborted();
      const target = item.end ?? item.seconds;
      if(start===undefined){
        // Load the opening cast before starting either clock, even after scrubbing.
        await prepare(item.scene||openingScene||(await read("/scene-update?index=0")).scene);
        signal.throwIfAborted();
        const ctx=canvas.getContext("2d");
        ctx.fillStyle="#000";
        ctx.fillRect(0,0,canvas.width,canvas.height);
        if(exportVideo)finish=beginExport(controller,track);
        if(player){
          signal.addEventListener("abort",()=>player.pause(),{once:true});
          await player.play();
        }
        start=lastAdvance=performance.now();
      }
      while (clock < target) {
        // One display refresh can span multiple recorded updates. Consume
        // all due events before waiting for another paint.
        if(sampled<=clock){
          await nextPaint(signal);
          signal.throwIfAborted();
          const now=performance.now();
          if(player?.error)throw Error("Playback of the recorded sound failed.");
          sampled=player&&!player.ended?player.currentTime:(now-start)/1000;
          if(sampled<=clock){
            if(now-lastAdvance>10000)throw Error("Sound playback stalled. Retry or disable Take sound.");
            continue;
          }
          lastAdvance=now;
        }
        const next=Math.min(target,clock+.1,sampled);
        if(count)draw(next-clock,[],next);
        clock = next;
      }
      if (item.end != null) break;
      if(item.switch){
        cut={...item.switch,at:target};
        if(count&&follow.checked)draw(0,[],target);
        continue;
      }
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
      angle.disabled = exportVideo||follow.checked;
      draw(0,item.events);
    }
    completed = count>0;
    status.textContent = count+" recorded updates played.";
    if(finish&&completed)await new Promise(resolve=>setTimeout(resolve,100));
  } catch(error) {
    status.textContent = signal.aborted ? "Stopped at update "+index.value : error.message;
  } finally {
    player?.pause();
    if(finish){
      try {await finish(completed);}
      catch(error){status.textContent=error.message;}
    }
    controller.abort();
    if(url)URL.revokeObjectURL(url);
    if(context)await context.close().catch(()=>{});
    follow.disabled=sound.disabled=false;
    playback = null;
    master.disabled=false;
    save.disabled = !mime;
    play.textContent = "Play from start";
    index.disabled = false;
    angle.disabled = !signature;
  }
};
window.addEventListener("pagehide",()=>playback?.abort());

// Use the stopped take and the host's verified fixed-frame renderer for masters.
master.onclick=async()=>{
  play.disabled=save.disabled=master.disabled=index.disabled=angle.disabled=follow.disabled=sound.disabled=true;
  const request=async(url,opts)=>{
    const res=await fetch(url,{cache:"no-store",...opts});
    const body=await res.json();
    if(!res.ok)throw Error(body.detail||"Could not rebuild take");
    return body;
  };
  try{
    status.textContent="Queueing full-quality MP4…";
    const camera=follow.checked?"program":"p25d_"+current.scene.package+"_"+angle.value;
    let job=await request(base+"/reconstruct",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({camera,audio:sound.checked?"require_take":"none",size:"720p",fps:30,quality:"standard"})});
    const url="/api/reconstruction/jobs/"+encodeURIComponent(job.job_id);
    while(["queued","rendering","cancelling"].includes(job.state)){
      status.textContent=job.progress?.phase==="publishing"?"Saving verified MP4…":job.progress?"Rendering "+job.progress.frames_done+" / "+job.progress.frames_total:job.state;
      await new Promise(resolve=>setTimeout(resolve,1000));
      job=await request(url);
    }
    if(job.state!=="complete")throw Error(job.error||job.state);
    status.textContent="Verified MP4 saved with the take.";
    masterDownload.onclick = async () => {
      masterDownload.disabled = true;
      try {
        await saveMaster(url + "/video", job.result);
      } catch (error) {
        if (error.name !== "AbortError") status.textContent = error.message;
      } finally {
        masterDownload.disabled = false;
      }
    };
    masterDownload.hidden = false;
  }catch(error){status.textContent=error.message;}
  finally{
    play.disabled=master.disabled=index.disabled=angle.disabled=follow.disabled=sound.disabled=false;
    save.disabled=!mime;
  }
};

// Keep small downloads one-click. For large masters, ask for a destination
// while the click still carries user activation, then stream with backpressure.
async function saveMaster(url, result) {
  const memoryLimit = 64 * 1024 * 1024;
  let destination;
  if (result.bytes > memoryLimit && window.showSaveFilePicker) {
    destination = await window.showSaveFilePicker({
      suggestedName: result.file,
      types: [{description: "MP4 video", accept: {"video/mp4": [".mp4"]}}],
    });
  }

  // Same-origin fetch carries Reach authentication. A plain link omits it.
  const response = await fetch(url, {cache: "no-store"});
  if (!response.ok || !response.body || response.headers.get("Content-Type") !== "video/mp4") {
    await response.body?.cancel();
    throw Error("Could not download the saved MP4.");
  }
  const expected = result.bytes ?? Number(response.headers.get("Content-Length"));
  if (!Number.isSafeInteger(expected) || expected <= 0) {
    await response.body.cancel();
    throw Error("Could not determine the saved MP4 size.");
  }
  if (!destination && expected > memoryLimit) {
    await response.body.cancel();
    throw Error("This MP4 is saved with the take. Open it in a browser with streaming Save As to download it.");
  }

  const reader = response.body.getReader();
  const chunks = [];
  let writer;
  let received = 0;
  try {
    if (destination) writer = await destination.createWritable();
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      received += value.byteLength;
      if (received > expected) throw Error("The MP4 size changed during download.");
      if (writer) await writer.write(value);
      else chunks.push(value);
    }
    if (received !== expected) throw Error("The MP4 download was incomplete. Please retry.");
    if (writer) {
      await writer.close();
      return;
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob(chunks, {type: "video/mp4"}));
    link.download = result.file;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  } catch (error) {
    await reader.cancel().catch(() => {});
    await writer?.abort().catch(() => {});
    throw error;
  }
}
