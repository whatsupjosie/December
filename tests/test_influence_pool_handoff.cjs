"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const {Scope}=require("../static/camera_pool_async.js");
const filename=path.join(__dirname,"../static/camera_pool_controller.js"),code=fs.readFileSync(filename,"utf8");
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function piece(start,end){
 const at=code.indexOf(start),until=code.indexOf(end,at);
 assert.ok(at>=0&&until>at,"Pool controller boundary: "+start);return code.slice(at,until);
}
function fixture({failClose=false}={}){
 let time=1000,releaseScene,releaseClose;const calls=[],messages=[];
 const sid="pool_"+"a".repeat(32),sourceRequests=new Scope(),view=new Scope(),closing=new Scope();
 const source={id:sid,production:"studio-production",paused:false,stateAt:time,
   liveState:{assignments:[{source_id:"p25d_news_close"}]}};
 const sandbox={source,sid,state:{id:sid,assignments:source.liveState.assignments},sourceRequests,view,closing,
   sourceJob:null,sourceStateJob:null,refreshJob:null,disposed:false,creating:false,retryClose:"",closeJobs:new Map(),
   performance:{now:()=>time},window:{PubCast25DStudio:{state:()=>({session:source.production}),poolSnapshot:()=>({package:"news",performers:[]})}},
   buttons(){},draw(){},clearImages(){},removeWorker:async()=>{},message:text=>messages.push(text),
   $:()=>({value:""}),currentImage:()=>({image:{stale:true}}),
   api:(scope,url,method="GET",body,ticket=scope.version)=>scope.operation(async()=>{
     calls.push({url,method,body});
     if(method==="PUT")return new Promise(resolve=>{releaseScene=resolve;});
     if(method==="DELETE"){
       if(failClose){failClose=false;throw Error("Host connection lost");}
       return new Promise(resolve=>{releaseClose=resolve;});
     }
     throw Error("Unexpected pool request "+method+" "+url);
   },1000,ticket),
 };
 vm.createContext(sandbox);
 vm.runInContext(piece(" async function pump(){"," async function mutate(")+
   piece(" function close(id){"," $(\"poolCreate\").onclick")+
   piece(" window.PubCastCameraPool="," window.addEventListener(\"production25d-ready\""),sandbox,{filename});
 return {sandbox,source,calls,messages,api:sandbox.window.PubCastCameraPool,
   releaseScene:value=>releaseScene(value),releaseClose:value=>releaseClose(value),advance:ms=>{time+=ms;}};
}

test("unsupported local motion withdraws the pool before local source publication resumes",async()=>{
 const f=fixture();const pending=f.sandbox.pump();await tick();
 f.api.renderLocally("Retained body response is rendered locally.");
 assert.equal(f.source.paused,true);assert.equal(f.sandbox.state,null);
 assert.equal(f.api.localPublishingReady(),false);assert.equal(f.api.previewFor("p25d_news_close"),null);
 await tick();
 assert.deepEqual(f.calls.map(c=>c.method),["PUT","DELETE"]);
 // A fetch implementation or already accepted request can finish after abort.
 // Its old scene must not restart the publisher or repopulate the pool view.
 f.releaseScene({ok:true,sequence:1});await pending;await tick();
 assert.equal(f.sandbox.sourceStateJob,null);assert.equal(f.sandbox.state,null);
 assert.equal(f.api.localPublishingReady(),false);
 f.releaseClose({ok:true});await tick();
 assert.equal(f.sandbox.source,null);assert.equal(f.sandbox.sid,"");
 assert.equal(f.api.localPublishingReady(),true);
 assert.match(f.messages.at(-1),/Create a new pool when the stage is compatible/);
});

test("unconfirmed pool closure remains explicit and retries without reviving stale previews",async()=>{
 const f=fixture({failClose:true});f.api.renderLocally("Live gesture animation is rendered locally.");await tick();
 assert.equal(f.source.paused,true);assert.equal(f.api.localPublishingReady(),false);
 assert.equal(f.api.previewFor("p25d_news_close"),null);
 assert.match(f.messages.at(-1),/server closure unconfirmed/);
 f.advance(6000);await f.sandbox.pump();await tick();
 assert.equal(f.calls.filter(c=>c.method==="DELETE").length,2);
 f.releaseClose({ok:true});await tick();assert.equal(f.api.localPublishingReady(),true);
});
