"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const Client=require("../static/performance_stage_client.js");
const Influence=require("../static/performance_influence.js");
const appPath=path.join(__dirname,"../static/production25d_app.js"),app=fs.readFileSync(appPath,"utf8");
const plain=value=>JSON.parse(JSON.stringify(value));
const origin="https://pubcast.test/static/production25d.html";
const reply=data=>({ok:true,status:200,json:async()=>plain(data)});
function between(source,name,next){
 const start=source.search(new RegExp("^(?:async )?function "+name+"\\(","m"));
 const end=source.search(new RegExp("^(?:async )?function "+next+"\\(","m"));
 assert.ok(start>=0&&end>start,"Application boundaries remain identifiable: "+name);
 return source.slice(start,end);
}
function appFixture(){
 const frames=[],draws=[],poolDraws=[],cues=[],bridgeInfo=new Map();
 const actor={id:"p25d-news-1",slot:"Anchor",avatar:"male",position:[.5,.8],vx:0,vy:0,moving:false,
   influence:Influence.profile()};
 bridgeInfo.set(actor.id,{sourceUrl:new URL("./world/test_avatars/MakeHuman_Male.glb",origin).href,jaw:0});
 const state={pkg:{id:"news"},performers:[actor],assets:{},influence:Influence.defaults(),scores:[0,0],
   programId:"wide",previewId:"close",lastTick:1000,lowerThird:false,lowerText:"",blackout:false};
 state.avatarBridge={info:id=>bridgeInfo.get(id),playClip:id=>{bridgeInfo.get(id).gesture={clip:"Wave",elapsed:0,duration:2};return true;}};
 const sandbox={state,Influence,URL,structuredClone,location:{href:origin,origin:new URL(origin).origin},
   el:{performer:{value:actor.id}},performance:{now:()=>2000},document:{hidden:false},
   window:{requestAnimationFrame(){},PubCastCameraPool:{previewFor:()=>({pooled:true})}},
   webcam:{actor:()=>null,renderStatus(){}},influencePanel:null,framingOverrides:new Map(),
   Render:{renderCamera:(ctx,_pkg,_shot,scene)=>draws.push({ctx,scene})},
   Core:{W:1280,H:720},pr:{},pv:{drawImage:image=>poolDraws.push(image)},world:{},
   effectiveShot:id=>({id}),updatePeteMouth(){},log(){},cue:(...args)=>cues.push(args),error:message=>{throw Error(message);},SAVE_FRAME_MS:250};
 const client=Client.create({snapshot:()=>sandbox.performanceSnapshot(),apply(){},fetch:async(url,options)=>{
   if(options.method==="GET")return reply({generation:0,revision:0});
   frames.push(JSON.parse(options.body));return reply({generation:0,revision:0});
 }});
 sandbox.stageClient=client;
 let poolFunctions="";
 if(/^function poolSceneIssue\(/m.test(app))poolFunctions=between(app,"poolSceneIssue","performanceSnapshot");
 else {
   const inline=app.match(/poolSnapshot:\(\)=>\{([\s\S]*?)\n \}\};/);
   assert.ok(inline,"Studio exposes poolSnapshot");poolFunctions="function poolSnapshot(){"+inline[1]+"\n}";
 }
 vm.createContext(sandbox);
 vm.runInContext([poolFunctions,between(app,"performanceSnapshot","applyPerformanceStage"),
   between(app,"animate","reset"),between(app,"frame","initializeControls")].join("\n"),sandbox,{filename:appPath});
 return {sandbox,state,actor,client,frames,draws,poolDraws,cues,bridgeInfo};
}

test("a real Studio gesture reaches the performance frame once",async()=>{
 const f=appFixture();await f.client.connect();
 await f.sandbox.animate();await f.client.publish(2000,true);await f.client.publish(2300,true);
 const gestures=f.frames.flatMap(frame=>frame.gestures||[]);
 assert.equal(gestures.length,1,"The clicked animation must enter the scene recorder once");
 assert.equal(gestures[0].performer,f.actor.id);
 assert.match(gestures[0].clip,/wave/i);
});

test("retained body travel after wind is disabled stays in local preview",()=>{
 const f=appFixture();
 f.actor.response={...Influence.emptyResponse(),body_offset_m:[1,0,0]};
 f.sandbox.frame(2000);
 assert.equal(f.poolDraws.length,0,"A worker scene without body response cannot replace the current preview");
 assert.equal(f.draws.length,2);
 assert.equal(f.draws[1].scene.performers[0].response.body_offset_m[0],1);
 assert.throws(()=>f.sandbox.poolSnapshot(),/response|travel|locally/i);
});

test("active gestures and mouth weights cannot be silently dropped from a pool job",()=>{
 for(const update of [{gesture:{clip:"Wave",elapsed:.2,duration:2}},{jaw:.8}]){
   const f=appFixture();Object.assign(f.bridgeInfo.get(f.actor.id),update);
   assert.throws(()=>f.sandbox.poolSnapshot(),/gesture|mouth|locally/i);
   f.sandbox.frame(2000);assert.equal(f.poolDraws.length,0);
 }
 const idle=appFixture();assert.equal(idle.sandbox.poolSnapshot().performers.length,1);
 idle.sandbox.frame(2000);assert.equal(idle.poolDraws.length,1);
});

test("the gesture control cannot run while a scene restore owns the stage",async()=>{
 const f=appFixture();f.state.influenceBusy=true;
 await assert.rejects(Promise.resolve().then(()=>f.sandbox.animate()),/restore|stage command/i);
 assert.equal(f.bridgeInfo.get(f.actor.id).gesture,undefined);
 assert.equal(f.frames.length,0);
});

test("webcam motion is explicit about scene-data limits and remains locally renderable",()=>{
 const f=appFixture();f.sandbox.webcam.actor=()=>f.actor.id;
 assert.throws(()=>f.sandbox.performanceSnapshot(),/local Program video.*Stop webcam performance/);
 assert.throws(()=>f.sandbox.poolSnapshot(),/Webcam body and face motion/);
 f.sandbox.frame(2000);assert.equal(f.draws.length,2);assert.equal(f.poolDraws.length,0);
});

test("starting webcam performance respects an active stage restore without opening the camera",()=>{
 const listeners={},status={},button={addEventListener:(name,fn)=>{listeners[name]=fn;}},camera={reportValidity:()=>true,value:"0"};
 let opened=0;
 const sandbox={window:{},fetch:async()=>{opened++;throw Error("Unexpected camera request");},setTimeout};
 vm.createContext(sandbox);vm.runInContext(fs.readFileSync(path.join(__dirname,"../static/production25d_webcam.js"),"utf8"),sandbox);
 sandbox.window.PubCastStudioWebcam.create({button,camera,status,selectedActor:()=>"a",bridge:()=>({liveCapabilities:()=>({body:true})}),
   beforeStart:()=>{throw Error("Wait for the stage restore.");}});
 listeners.click();
 assert.equal(opened,0);assert.equal(status.textContent,"Wait for the stage restore.");
});

test("Back to One controls require a known usable baseline after initial or failed connection",()=>{
 class Element {
   constructor(tag="input"){this.tag=tag;this.children=[];this.style={};this.listeners={};}
   addEventListener(name,fn){this.listeners[name]=fn;}
   append(...children){this.children.push(...children);}
   appendChild(child){this.append(child);}
   replaceChildren(...children){this.children=children;}
   setAttribute(name,value){this[name]=value;}
   querySelectorAll(selector){
     const all=this.children.flatMap(child=>[child,...(child.querySelectorAll?.("input")||[])]);
     return all.filter(node=>node.tag==="input"&&(selector!=="input:checked"||node.checked));
   }
 }
 const elements=new Map(),document={getElementById:id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id);},
   createElement:tag=>new Element(tag),createTextNode:text=>({text})};
 let report={connected:false,busy:false,blocked:false,host:null};
 const sandbox={window:{PubCastInfluence:Influence},document};
 vm.createContext(sandbox);vm.runInContext(fs.readFileSync(path.join(__dirname,"../static/production25d_influence.js"),"utf8"),sandbox);
 const stage={performers:[],influence:Influence.defaults()};
 const panel=sandbox.window.PubCastInfluencePanel.mount({stage:()=>stage,client:{state:()=>report},currentActor:()=>""});
 assert.equal(elements.get("backSelected").disabled,true);assert.equal(elements.get("backAll").disabled,true);
 report={...report,connected:true,host:{baseline:{available:true,package:"news",performer_ids:[]}}};panel.hostState(report.host);
 assert.equal(elements.get("backAll").disabled,false);
 report.blocked=true;panel.message("Connection failed",true);panel.busy(false);
 assert.equal(elements.get("backSelected").disabled,true);assert.equal(elements.get("backAll").disabled,true);
});
