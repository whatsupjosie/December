// Deterministic 30 Hz scheduling check for the production viewer module.
// The renderer is an observation point. No WebGL or MediaRecorder claims.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
let time=0;
const controls={}, frames=[];
globalThis.document={getElementById(id){
  return controls[id]??={getContext:()=>({fillRect(){}}),value:"1",replaceChildren(first){this.value=first.value;}};
}};
globalThis.Option=class {constructor(label,value){this.value=value;}};
globalThis.location={hash:"#clock"};
globalThis.window={addEventListener(){},PubCastGLB:{clear(){}},PubCastReconstruct:{
  packages:()=>({news:{cameras:[{id:"wide"},{id:"tight"}]}}),
  prepare:async()=>{},inspectFrame:frame=>frames.push(frame)
}};
globalThis.performance={now:()=>time};
globalThis.requestAnimationFrame=callback=>callback(time+=1000/30);
const rows=Array.from({length:121},(_,i)=>({seconds:i/120,scene:{package:"news",performers:[],sequence:i}}));
const stream=[{seconds:0,switch:{source:"p25d_news_wide"}},...rows.slice(0,60),
  {seconds:.5,switch:{previous:"p25d_news_wide",source:"p25d_news_tight",duration:.25}},
  ...rows.slice(60),{end:1}].map(r=>JSON.stringify(r)+"\n").join("");
globalThis.fetch=async path=>path.endsWith("scene-playback")?new Response(stream):
  Response.json(path.endsWith("scene-summary")?{performance_frames:rows.length}:rows[0]);
const source=readFileSync("static/studio_scene_viewer.js","utf8");
await import("data:text/javascript;base64,"+Buffer.from(source).toString("base64"));
controls.program.checked=true;
await controls.play.onclick();
assert.equal(controls.status.textContent,"121 recorded updates played.");
assert.equal(frames.at(-1).shot.id,"tight");
assert(frames.some(f=>f.mix>0&&f.mix<1));
assert(time>=1000&&time<=1040,"1 second took "+time+" ms");

// A delayed first picture must not trim the beginning of the take.
let blackAt, pictureAt;
controls.out.getContext=()=>({fillRect(){blackAt=time;}});
window.PubCastReconstruct.inspectFrame=()=>{pictureAt??=time;};
const delayed=[{seconds:0,switch:{source:"p25d_news_wide"}},{...rows[0],seconds:.5},{end:1}];
globalThis.fetch=async path=>path.endsWith("scene-playback")?
  new Response(delayed.map(r=>JSON.stringify(r)+"\n").join("")):Response.json(delayed[1]);
time=0;
await controls.play.onclick();
assert.equal(blackAt,0);
assert(pictureAt>=500&&pictureAt<540);
assert(time>=1000&&time<=1040);

// A failed sound-enabled retry must leave the last preview downloadable.
controls.download.href = "blob:previous-preview";
controls.download.hidden = false;
controls.sound.checked = true;
globalThis.AudioContext = class {
  async resume() {}
  async close() {}
};
globalThis.fetch = async () => new Response(null, {status: 204});
await controls.export.onclick();
assert.match(controls.status.textContent, /No recorded sound/);
assert.equal(controls.download.href, "blob:previous-preview");
assert.equal(controls.download.hidden, false);

// Exercise the real download handler with a bounded stream and an observed sink.
const chunk = new Uint8Array(1024 * 1024);
const bytes = 65 * chunk.length;
let writes = 0, closed = false, aborted = false, available = 65;
window.showSaveFilePicker = async () => ({
  async createWritable() {
    return {
      async write(data) { assert.equal(data.byteLength, chunk.length); writes++; },
      async close() { closed = true; },
      async abort() { aborted = true; }
    };
  }
});
globalThis.fetch = async path => {
  if (path.endsWith("/reconstruct")) {
    return Response.json({state: "complete", job_id: "large", result: {bytes, file: "large.mp4"}});
  }
  assert.equal(path, "/api/reconstruction/jobs/large/video");
  return new Response(new ReadableStream({
    pull(controller) {
      if (available-- > 0) controller.enqueue(chunk);
      else controller.close();
    }
  }), {headers: {"Content-Type": "video/mp4"}});
};
await controls.master.onclick();
await controls["master-download"].onclick();
assert.equal(writes, 65);
assert(closed && !aborted);
available = 3;
closed = false;
await controls["master-download"].onclick();
assert(aborted && !closed);
assert.match(controls.status.textContent, /incomplete/);
assert.equal(controls["master-download"].disabled, false);
