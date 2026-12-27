"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const source=fs.readFileSync(path.join(__dirname,"../static/production25d_webcam.js"),"utf8");
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const response=(body,status=200)=>({ok:status>=200&&status<300,status,json:async()=>body});
const frame={sequence:1,joints:{Head:[0,1,0,1,1]},face:{jawOpen:.5}};

function fixture({stopFails=false,holdStop=false,hangStop=false}={}){
 const listeners={},timers=[],poses=[],requests=[],status={},button={addEventListener:(name,fn)=>{listeners[name]=fn;}};
 const camera={reportValidity:()=>true,value:"0"};let frameCount=0,releaseFrame,releaseStop;
 const sandbox={window:hangStop?{AbortSignal:{timeout:()=>{
   const controller=new AbortController();setTimeout(()=>controller.abort(Error("Fixture request deadline")),20);return controller.signal;
 }}}:{},setTimeout:fn=>{timers.push(fn);},fetch:async(url,options={})=>{
   const method=options.method||"GET";requests.push({url,method});
   if(method==="POST")return response({session:"owned-webcam-session"});
   if(method==="GET"){
     if(++frameCount===1)return response({frame});
     return new Promise(resolve=>{releaseFrame=()=>resolve(response({frame:{...frame,sequence:2}}));});
   }
   if(hangStop)return new Promise((_,reject)=>options.signal?.addEventListener("abort",()=>reject(options.signal.reason),{once:true}));
   if(stopFails){stopFails=false;return response({detail:"Native camera did not stop"},503);}
   if(holdStop)return new Promise(resolve=>{releaseStop=status=>resolve(response({ok:true},status));});
   return response({ok:true});
 }};
 vm.createContext(sandbox);vm.runInContext(source,sandbox);
 const api=sandbox.window.PubCastStudioWebcam.create({button,camera,status,selectedActor:()=>"actor-a",bridge:()=>({
   liveCapabilities:()=>({body:true,face:true}),setLiveFrame:(_actor,value)=>poses.push(value),liveApplied:()=>({body:true,face:true}),
 })});
 return {api,button,camera,status,poses,requests,timers,start:()=>listeners.click(),
   releaseFrame:()=>releaseFrame(),releaseStop:status=>releaseStop(status)};
}

test("failed native stop keeps a retryable session and never reapplies a late webcam pose",async()=>{
 const f=fixture({stopFails:true});f.start();await tick();
 assert.equal(f.api.actor(),"actor-a");assert.equal(f.poses.at(-1),frame);
 f.timers.shift()();await tick(); // Hold the next tracking response across stop.
 await f.api.stop();
 assert.equal(f.poses.at(-1),null);assert.equal(f.api.actor(),"actor-a");
 assert.equal(f.button.textContent,"Retry stopping webcam");assert.equal(f.button.disabled,false);
 assert.equal(f.camera.disabled,true);assert.match(f.status.textContent,/stop is unconfirmed/);
 f.api.renderStatus();assert.match(f.status.textContent,/stop is unconfirmed/);
 f.releaseFrame();await tick();assert.equal(f.poses.at(-1),null);
 const received=f.poses.filter(Boolean);assert.equal(received.length,1,"A late poll cannot restart local performance after Stop");
 await f.api.stop();
 assert.equal(f.api.actor(),null);assert.equal(f.camera.disabled,false);
 assert.equal(f.requests.filter(r=>r.method==="DELETE").length,2);
 assert.equal(f.requests.filter(r=>r.method==="POST").length,1,"Retry must stop the same session, not open another camera");
 assert.match(f.status.textContent,/performance stopped/);
});

test("concurrent stop attempts share one closure request and release only after confirmation",async()=>{
 const f=fixture({holdStop:true});f.start();await tick();
 const first=f.api.stop(),second=f.api.stop();await tick();
 assert.equal(f.requests.filter(r=>r.method==="DELETE").length,1);
 assert.equal(f.api.actor(),"actor-a");assert.equal(f.button.disabled,true);
 f.releaseStop(200);await Promise.all([first,second]);
 assert.equal(f.api.actor(),null);assert.equal(f.poses.at(-1),null);assert.equal(f.button.disabled,false);
 f.timers.shift()();await tick();assert.equal(f.requests.filter(r=>r.method==="GET").length,1);
});

test("an already unavailable session releases the local handle without claiming native shutdown",async()=>{
 const f=fixture({holdStop:true});f.start();await tick();
 const stopping=f.api.stop();await tick();f.releaseStop(404);await stopping;
 assert.equal(f.api.actor(),null);assert.equal(f.poses.at(-1),null);
 assert.match(f.status.textContent,/session is no longer available/);
 assert.match(f.status.textContent,/reconnect stage data/);
 f.timers.shift()();await tick();
});

test("a timed-out closure keeps its stop handle and makes Retry available",async()=>{
 const f=fixture({hangStop:true});f.start();await tick();
 await f.api.stop();
 assert.equal(f.api.actor(),"actor-a");assert.equal(f.poses.at(-1),null);
 assert.equal(f.button.disabled,false);assert.equal(f.button.textContent,"Retry stopping webcam");
 assert.match(f.status.textContent,/stop is unconfirmed/);
 f.timers.shift()();await tick();
});
