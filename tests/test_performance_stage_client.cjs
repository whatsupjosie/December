"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const Client=require("../static/performance_stage_client.js");
const Render=require("../static/production25d_renderer.js"),Core=require("../static/production25d_core.js");
const reply=(data,status=200)=>({ok:status===200,status,json:async()=>structuredClone(data)});
const scene=()=>({package:"news",performers:[{id:"a",position:[.5,.8]}]});
const state=()=>({generation:0,revision:0,stage:scene(),baseline:{available:true,package:"news",performer_ids:["a"]}});

test("partial frame receipts keep the saved baseline and detached public values",async()=>{
 let frames=0;
 const client=Client.create({snapshot:scene,apply:()=>{},fetch:async(_url,options)=>options.method==="GET"?reply(state()):
   reply({ok:true,generation:0,revision:0,sequence:++frames})});
 await client.connect();await client.publish(1000);
 assert.equal(client.state().host.baseline.available,true);
 const changed=client.state();changed.host.baseline.performer_ids.push("not-real");
 assert.deepEqual(client.state().host.baseline.performer_ids,["a"]);
});

test("reset waits for the old frame, preserves current unselected state, then sends only new tokens",async()=>{
 let release,hold=true;const calls=[],applied=[];
 const client=Client.create({snapshot:scene,apply:s=>applied.push(s),fetch:async(url,options)=>{
   calls.push({url,body:options.body&&JSON.parse(options.body)});
   if(options.method==="GET")return reply(state());
   if(url.endsWith("/frame")){
     if(hold){hold=false;await new Promise(resolve=>{release=resolve;});}
     const last=calls.at(-1).body;
     return reply({ok:true,generation:last.expected_generation,revision:last.expected_revision});
   }
   return reply({...state(),generation:1,revision:1});
 }});
 await client.connect();const sending=client.publish(1000),reset=client.command("back-to-one",{scope:"selected",performer_ids:["a"]});
 assert.equal(client.state().busy,true);assert.equal(await client.publish(2000),null);
 assert.equal(calls.length,2);release();await sending;await reset;
 assert.deepEqual(calls.map(x=>x.url.split("/").at(-1)),["state","frame","frame","back-to-one"]);
 assert.equal(applied.length,1);await client.publish(3000);
 assert.equal(calls.at(-1).body.expected_generation,1);
 assert.equal(calls.at(-1).body.expected_revision,1);
});

test("stale generation stops publishing until explicit reconnect adopts authority",async()=>{
 let conflict=true,requests=0;const adopted=[];
 const client=Client.create({snapshot:scene,apply:s=>adopted.push(s),fetch:async(url)=>{
   requests++;if(url.endsWith("state"))return reply({...state(),generation:conflict?0:2,revision:conflict?0:2});
   return conflict?reply({detail:"stale"},409):reply({ok:true,generation:2,revision:2});
 }});
 await client.connect();await assert.rejects(client.publish(1000),/Stage changed/);
 assert.equal(client.state().blocked,true);const before=requests;
 await client.publish(2000);await assert.rejects(client.command("baseline"),/Reconnect/);assert.equal(requests,before);
 conflict=false;await client.connect(true);assert.equal(adopted.length,1);
 await client.publish(3000);assert.equal(client.state().blocked,false);
});

test("a failed reset keeps the local stage and exposes the failure",async()=>{
 const messages=[],applied=[];
 const client=Client.create({snapshot:scene,apply:s=>applied.push(s),onStatus:(...a)=>messages.push(a),fetch:async(url,options)=>{
   if(options.method==="GET")return reply(state());
   if(url.endsWith("/frame"))return reply({ok:true,generation:0,revision:0});
   return reply({detail:"Disk unavailable"},503);
 }});
 await client.connect();await assert.rejects(client.command("back-to-one",{scope:"all"}),/Disk unavailable/);
 assert.equal(applied.length,0);assert.equal(client.state().busy,false);
 assert.deepEqual(messages.at(-1),["Disk unavailable",true]);
});

test("reconnect reserves the authority until its state has been applied",async()=>{
 let release,delayed=false,requests=0;const adopted=[];
 const client=Client.create({snapshot:scene,apply:s=>adopted.push(s),fetch:async()=>{
   requests++;if(delayed)await new Promise(resolve=>{release=resolve;});
   return reply({...state(),generation:delayed?3:0,revision:delayed?3:0});
 }});
 await client.connect();delayed=true;const reconnect=client.connect(true);
 assert.equal(client.state().busy,true);assert.equal(await client.publish(1000),null);
 await assert.rejects(client.command("baseline"),/already in progress/);
 assert.equal(requests,2);release();await reconnect;
 assert.equal(adopted.length,1);assert.equal(client.state().host.generation,3);assert.equal(client.state().busy,false);
});

test("closing during reconnect cannot apply a late response",async()=>{
 let release;const adopted=[];
 const client=Client.create({snapshot:scene,apply:s=>adopted.push(s),fetch:async()=>{
   await new Promise(resolve=>{release=resolve;});return reply(state());
 }});
 const pending=client.connect(true);client.close();release();
 await assert.rejects(pending,/closed/);assert.equal(adopted.length,0);
});

test("recording failure stays visible even when the stage reset succeeds",async()=>{
 const messages=[];
 const client=Client.create({snapshot:scene,apply:()=>{},onStatus:(...args)=>messages.push(args),fetch:async(url)=>
   reply({...state(),...(url.endsWith("back-to-one")?{generation:1,revision:1,recording_warning:"Active take write failed."}:{})})});
 await client.connect();await client.command("back-to-one",{scope:"all"});
 assert.match(messages.at(-1)[0],/Active take write failed/);assert.equal(messages.at(-1)[1],true);
});

test("two camera draws consume a frozen body and surface response without changing it",()=>{
 const draws=[],ctx=new Proxy({},{get:(_t,k)=>k==="createLinearGradient"?()=>({addColorStop(){}}):k==="measureText"?()=>({width:0}):()=>{}});
 const world={getContext:()=>ctx},response={body_offset_m:[1,0,2],hair_offset_m:[.1,0,0],face_offset_m:[0,0,0]};
 const original=JSON.stringify(response),performer={id:"a",position:[.5,.8],response};
 const stage={performers:[performer],assets:{},avatarBridge:{has:()=>true,draw:(_c,_id,x,y,h,raw)=>draws.push({x,y,h,raw})}};
 Render.renderCamera(ctx,Core.PACKAGES.news,Core.PACKAGES.news.cameras[0],stage,world,1/30);
 Render.renderCamera(ctx,Core.PACKAGES.news,Core.PACKAGES.news.cameras[1],{...stage,reuseActorFrame:true},world,0);
 assert.equal(JSON.stringify(response),original);assert.equal(draws.length,2);
 assert.equal(draws[0].x,640+220/1.75);assert.equal(draws[0].y,576+2*220/1.75*.35);
 assert.equal(draws[0].x,draws[1].x);assert.equal(draws[1].raw.response,response);
 assert.equal(draws[1].raw.reuseFrame,true);
});

test("a delayed gesture receipt cannot acknowledge an identical newer cue",async()=>{
 let release,hold=true;const frames=[];
 const client=Client.create({snapshot:scene,apply(){},fetch:async(_url,options)=>{
   if(options.method==="GET")return reply(state());
   frames.push(JSON.parse(options.body));
   if(hold){hold=false;await new Promise(resolve=>{release=resolve;});}
   return reply({generation:0,revision:0});
 }});
 await client.connect();client.queueGesture("a","Wave");
 const pending=client.publish(1000);client.queueGesture("a","Wave");
 release();await pending;
 assert.equal(client.state().pendingGestures,1);
 await client.publish(1200);await client.publish(1400);
 assert.deepEqual(frames.map(f=>f.gestures?.length||0),[1,1,0]);
});

test("reset drains bounded cue batches before its control boundary",async()=>{
 const calls=[];
 const client=Client.create({snapshot:scene,apply(){},fetch:async(url,options)=>{
   if(options.method==="GET")return reply(state());
   calls.push({kind:url.split("/").at(-1),body:JSON.parse(options.body)});
   return reply({...state(),generation:url.endsWith("back-to-one")?1:0,revision:url.endsWith("back-to-one")?1:0});
 }});
 await client.connect();for(let i=0;i<17;i++)client.queueGesture("a","Wave");
 await client.command("back-to-one",{scope:"selected",performer_ids:["a"]});
 assert.deepEqual(calls.map(c=>c.kind),["frame","frame","frame","back-to-one"]);
 assert.deepEqual(calls.slice(0,-1).map(c=>c.body.gestures.length),[8,8,1]);
 assert.equal(client.state().pendingGestures,0);
 await client.publish(2000);assert.equal(calls.at(-1).body.gestures,undefined);
});

test("lost gesture receipts are not retried after adopting host authority",async()=>{
 const frames=[],messages=[];let loseReceipt=true;
 const client=Client.create({snapshot:scene,apply(){},onStatus:(...args)=>messages.push(args),fetch:async(_url,options)=>{
   if(options.method==="GET")return reply(state());
   frames.push(JSON.parse(options.body));
   if(loseReceipt)throw Error("Connection lost after sending");
   return reply({generation:0,revision:0});
 }});
 await client.connect();client.queueGesture("a","Wave");
 await assert.rejects(client.publish(1000),/Connection lost/);
 assert.equal(client.state().pendingGestures,1);
 loseReceipt=false;await client.connect(true);
 assert.equal(client.state().pendingGestures,0);
 assert.match(messages.at(-1)[0],/Unconfirmed gesture cues were not replayed/);
 await client.publish(1200);
 assert.deepEqual(frames.map(f=>f.gestures?.length||0),[1,0]);
});

test("changing sets while a cue is in flight cannot consume the new set's cue",async()=>{
 let release,hold=true;const frames=[];
 const client=Client.create({snapshot:scene,apply(){},fetch:async(_url,options)=>{
   if(options.method==="GET")return reply(state());
   frames.push(JSON.parse(options.body));
   if(hold){hold=false;await new Promise(resolve=>{release=resolve;});}
   return reply({generation:0,revision:0});
 }});
 await client.connect();client.queueGesture("a","Wave");const pending=client.publish(1000);
 client.discardGestures();client.queueGesture("a","Wave");release();await pending;
 assert.equal(client.state().pendingGestures,1);
 await client.publish(1200);assert.equal(frames[1].gestures.length,1);
});

for(const phase of ["request","body"]){
 test("a stalled stage "+phase+" releases command ownership and permits reconnect",async()=>{
   let stalled=false,late;const applied=[];
   const client=Client.create({snapshot:scene,apply:s=>applied.push(s),requestTimeoutMs:20,fetch:async()=>{
     if(!stalled)return reply(state());
     if(phase==="request")return new Promise(resolve=>{late=resolve;});
     return {ok:true,status:200,json:()=>new Promise(resolve=>{late=resolve;})};
   }});
   await client.connect();stalled=true;
   await assert.rejects(client.connect(true),/timed out/);
   assert.equal(client.state().busy,false);assert.equal(client.state().blocked,true);
   stalled=false;await client.connect(true);
   late(phase==="request"?reply({...state(),generation:9,revision:9}):{...state(),generation:9,revision:9});
   await new Promise(resolve=>setImmediate(resolve));
   assert.equal(client.state().host.generation,0);assert.equal(applied.length,1);
 });
}

test("closing releases a request even when the fetcher ignores abort",async()=>{
 const client=Client.create({snapshot:scene,apply(){},fetch:()=>new Promise(()=>{})});
 const pending=client.connect(true);client.close();
 await assert.rejects(pending,/closed/);
 assert.equal(client.state().busy,false);
});
