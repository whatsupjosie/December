"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const Client=require("../static/performance_stage_client.js");
const Influence=require("../static/performance_influence.js");
const appPath=path.join(__dirname,"../static/production25d_app.js");
const appSource=fs.readFileSync(appPath,"utf8");

// Execute the real application functions with controlled browser/GLB boundaries.
// This catches restore wiring errors that math-only or client-only tests miss.
function sourceBetween(name,next){
  const start=appSource.search(new RegExp("^(?:async )?function "+name+"\\(","m"));
  const end=appSource.search(new RegExp("^(?:async )?function "+next+"\\(","m"));
  assert.ok(start>=0&&end>start,"Application function boundaries remain identifiable: "+name);
  return appSource.slice(start,end);
}
const applicationFunctions=[
  sourceBetween("applyPerformanceStage","reconnectPerformance"),
  sourceBetween("showVoxelPlacement","loadVoxelPlacement"),
  sourceBetween("loadVoxelPlacement","saveVoxelPlacement"),
  sourceBetween("chooseImage","loadActors"),
  sourceBetween("loadActors","castPete"),
].join("\n");
const origin="https://pubcast.test/static/production25d.html";
const actor=(id="a")=>({id,slot:id.toUpperCase(),avatar:"male",position:[.5,.8],jaw:0});
const sourceFor=p=>p.avatar_url||"./world/test_avatars/"+(p.avatar==="female"?"WalkingGirl":"MakeHuman_Male")+".glb";
const scene=performers=>({package:"news",performers,assets:{},scores:[0,0],blackout:false});
const detached=value=>JSON.parse(JSON.stringify(value));
const reply=data=>({ok:true,status:200,json:async()=>detached(data)});

function fixture(options={}){
  const performers=options.performers||[actor()],loaded=new Map(),jawCalls=[],stoppedClips=[],loadCalls=[],logs=[],images=[],revoked=[];
  if(options.cache!==false)for(const p of performers)loaded.set(p.id,{sourceUrl:new URL(sourceFor(p),origin).href,clips:[],jaw:p.jaw||0});
  const bridge={
    has:id=>loaded.has(id),info:id=>loaded.get(id),clear:id=>loaded.delete(id),
    async load(id,url,slot){
      loadCalls.push({id,url,slot});
      if(options.failLoad)throw Error("Fixture GLB unavailable");
      const info={sourceUrl:options.wrongSource?new URL("/wrong.glb",origin).href:new URL(url,origin).href,clips:[],jaw:0};
      if(!options.missingAfterLoad)loaded.set(id,info);
      return info;
    },
    setJaw(id,value){jawCalls.push({id,value});if(loaded.has(id))loaded.get(id).jaw=value;},
    stopClip(id){stoppedClips.push(id);},
  };
  class LocalURL extends URL {
    static createObjectURL(){return "blob:fixture-image";}
    static revokeObjectURL(url){revoked.push(url);}
  }
  class ImageFixture {constructor(){images.push(this);}}
  const state={pkg:{id:"news"},performers,assets:{},assetByPackage:{},assetUrls:{},
    influence:Influence.defaults(),voxelProp:null,avatarGeneration:0,avatarLoadingGeneration:-1,
    loadedActorIds:new Set(loaded.keys()),session:null,panicActive:false,influenceBusy:false};
  const el={performer:{value:performers[0]?.id||"",replaceChildren(){},appendChild(){}},avatarStatus:{},assetInfo:{}};
  const widgets=new Map(),widget=id=>{
    if(!widgets.has(id))widgets.set(id,{value:"",options:[],replaceChildren(...options){this.options=options;},add(option){this.options.push(option);}});
    return widgets.get(id);
  };
  const sandbox={state,el,window:{PubCastGLB:options.noBridge?null:bridge},Influence,structuredClone,URL:LocalURL,
    Image:ImageFixture,location:{href:origin},performance:{now:()=>1234},document:{createElement:()=>({})},
    $:widget,Option:function(text,value){this.text=text;this.value=value;},
    voxelRequest:endpoint=>options.voxelRequest?.(endpoint),
    influencePanel:null,setControls(){},loadGenre(id){
      if(!options.allowPackageSwitch)throw Error("Unexpected package switch");
      state.pkg={id};state.panicActive=false;state.blackout=false;
    },
    log:message=>logs.push(message),emit(){},error:message=>logs.push(message)};
  vm.createContext(sandbox);vm.runInContext(applicationFunctions,sandbox,{filename:appPath});
  return {state,el,sandbox,bridge,loaded,jawCalls,stoppedClips,loadCalls,logs,images,revoked,widgets};
}

test("full restore clears absent optional response, profile and replacement avatar fields",async()=>{
  const original={...actor(),avatar_url:"/assets/pete_avatar_pubcast_v56.glb",influence:{mass_kg:180},
    response:{body_offset_m:[2,0,0],body_velocity_mps:[3,0,0]},jaw:.7};
  const f=fixture({performers:[original]});
  f.state.influence={...Influence.defaults(),enabled:true,wind_mps:[40,0,0]};
  await f.sandbox.applyPerformanceStage(scene([{...actor(),avatar:"female"}]));
  const restored=f.state.performers[0];
  for(const field of ["response","influence","avatar_url"])assert.equal(Object.hasOwn(restored,field),false,field);
  assert.equal(restored.avatar,"female");
  assert.deepEqual(f.state.influence,Influence.defaults());
  assert.match(f.bridge.info("a").sourceUrl,/WalkingGirl\.glb$/);
  assert.equal(f.state.peteActor,null);
  assert.deepEqual(f.jawCalls,[{id:"a",value:0}]);
});

test("selected restore preserves current unselected performer, live jaw, graphics and environment",async()=>{
  const a={...actor("a"),response:{body_offset_m:[1,0,0]},jaw:.4};
  const b={...actor("b"),influence:{mass_kg:91},response:{body_offset_m:[4,0,0]},jaw:.1};
  const f=fixture({performers:[a,b]});
  f.bridge.info("b").jaw=.85;
  const environment={...Influence.defaults(),enabled:true,wind_mps:[25,0,0]};
  const assets={back:{src:"https://pubcast.test/static/current-set.png"}},scores=[9,8],prop={prop_id:"current-prop"};
  Object.assign(f.state,{influence:environment,assets,scores,voxelProp:prop,lowerThird:true,lowerText:"CURRENT CUE",blackout:true});
  const saved={...scene([{...actor("a"),position:[.2,.8]},{...actor("b"),influence:{mass_kg:20},jaw:0}]),
    influence:Influence.defaults(),lowerThird:false,lowerText:"OLD CUE",voxelProp:null};
  await f.sandbox.applyPerformanceStage(saved,{scope:"selected",performer_ids:["a"]});
  assert.equal(f.state.performers[0].position[0],.2);
  assert.equal(f.state.performers[0].response,undefined);
  assert.equal(f.state.performers[1],b);
  assert.equal(f.state.performers[1].influence.mass_kg,91);
  assert.equal(f.state.performers[1].response.body_offset_m[0],4);
  assert.equal(f.bridge.info("b").jaw,.85);
  assert.deepEqual(f.jawCalls,[{id:"a",value:0}]);
  assert.equal(f.state.influence,environment);assert.equal(f.state.assets,assets);
  assert.equal(f.state.voxelProp,prop);assert.equal(f.state.scores,scores);
  assert.equal(f.state.lowerThird,true);assert.equal(f.state.lowerText,"CURRENT CUE");assert.equal(f.state.blackout,true);
});

for(const [name,options] of [["unavailable renderer",{noBridge:true}],
  ["failed GLB load",{cache:false,failLoad:true}],["missing loaded actor",{cache:false,missingAfterLoad:true}],
  ["wrong loaded source",{cache:false,wrongSource:true}]]){
  test("strict restore rejects "+name,async()=>{
    const f=fixture(options);
    await assert.rejects(f.sandbox.applyPerformanceStage(scene([actor()])),/unavailable|could not be loaded/);
  });
}

test("failed local actor restore blocks further publication and never reports reset success",async()=>{
  const f=fixture({cache:false,failLoad:true}),saved=scene([actor()]),statuses=[];let requests=0;
  const client=Client.create({snapshot:()=>saved,apply:(...args)=>f.sandbox.applyPerformanceStage(...args),
    onStatus:(...status)=>statuses.push(status),fetch:async(url,options)=>{
      requests++;
      if(options.method==="GET")return reply({generation:0,revision:0,stage:saved});
      if(url.endsWith("/frame"))return reply({generation:0,revision:0});
      return reply({generation:1,revision:1,stage:saved});
    }});
  await client.connect();
  await assert.rejects(client.command("back-to-one",{scope:"all"}),/could not be loaded/);
  assert.equal(client.state().blocked,true);assert.equal(client.state().busy,false);
  assert.equal(statuses.at(-1)[1],true);
  assert.equal(statuses.some(([message])=>message.includes("saved scene is restored")),false);
  const before=requests;assert.equal(await client.publish(2000,true),null);assert.equal(requests,before);
});

test("a full restore does not release an active panic blackout",async()=>{
  const f=fixture();f.state.panicActive=true;f.state.blackout=true;
  await f.sandbox.applyPerformanceStage(scene([actor()]));
  assert.equal(f.state.panicActive,true);assert.equal(f.state.blackout,true);
});

test("a package change during full restore keeps a previously asserted panic",async()=>{
  const f=fixture({allowPackageSwitch:true});f.state.panicActive=true;f.state.blackout=true;
  await f.sandbox.applyPerformanceStage({...scene([actor()]),package:"sports"},{action:"back-to-one",scope:"all"});
  assert.equal(f.state.pkg.id,"sports");assert.equal(f.state.panicActive,true);assert.equal(f.state.blackout,true);
});

test("Back to One cancels only the adopted performers' transient gestures",async()=>{
  const f=fixture({performers:[actor("a"),actor("b")]});
  await f.sandbox.applyPerformanceStage(scene([actor("a"),actor("b")]),
    {action:"back-to-one",scope:"selected",performer_ids:["a"]});
  assert.deepEqual(f.stoppedClips,["a"]);
  await f.sandbox.applyPerformanceStage(scene([actor("a"),actor("b")]),{action:"back-to-one",scope:"all"});
  assert.deepEqual(f.stoppedClips,["a","a","b"]);
});

test("a delayed set-prop preflight cannot overwrite a completed baseline restore",async()=>{
  const releases=new Map();
  const f=fixture({voxelRequest:endpoint=>new Promise(resolve=>releases.set(endpoint,resolve))});
  const pending=f.sandbox.loadVoxelPlacement(f.state.pkg);
  const restored={prop_id:"saved-prop",x:.3,y:.6,size:.2,angle:0,blocks:[{x:0,y:0,z:0,color:"#654321"}]};
  await f.sandbox.applyPerformanceStage({...scene([actor()]),voxelProp:restored},{action:"back-to-one",scope:"all"});
  releases.get("assets")({props:[]});releases.get("news")({placement:{...restored,prop_id:"late-prop",x:.9}});
  await pending;
  assert.equal(f.state.voxelProp.prop_id,"saved-prop");assert.equal(f.state.voxelProp.x,.3);
  assert.equal(f.widgets.get("voxelProp").value,"saved-prop");
  assert.equal(f.widgets.get("voxelX").value,30);
  assert.equal(f.widgets.get("voxelStatus").textContent,"Placed: saved-prop");
});

test("a selected actor-only reset leaves an unrelated prop preflight live",async()=>{
  const releases=new Map();
  const f=fixture({voxelRequest:endpoint=>new Promise(resolve=>releases.set(endpoint,resolve))});
  const pending=f.sandbox.loadVoxelPlacement(f.state.pkg);
  await f.sandbox.applyPerformanceStage(scene([actor()]),{action:"back-to-one",scope:"selected",performer_ids:["a"]});
  releases.get("assets")({props:[]});releases.get("news")({placement:{prop_id:"current-prop",x:.9,y:.7,size:.2,angle:0}});
  await pending;assert.equal(f.state.voxelProp.prop_id,"current-prop");
});

test("a late image from another package cannot revoke or replace the current set image",()=>{
  const f=fixture();
  f.sandbox.chooseImage({files:[{size:10,type:"image/png",name:"previous.png"}]},"back");
  const current={src:"blob:current-image"};f.state.pkg={id:"sports"};f.state.assets={back:current};
  f.state.assetUrls.sportsback=current.src;
  f.images[0].onload();
  assert.equal(f.state.assets.back,current);assert.equal(f.state.assetUrls.sportsback,current.src);
  assert.deepEqual(f.revoked,["blob:fixture-image"]);assert.equal(f.state.assetLoads,0);
});
