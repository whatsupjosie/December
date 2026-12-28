const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {test} = require('node:test');

test('audio-clock reference preserves exact fifteen-second samples while main thread is absent', () => {
  const marks = [];
  const scope = vm.createContext({sampleRate:48000, currentFrame:0, Math, Number,
    AudioWorkletProcessor:class {constructor(){this.port={postMessage:mark=>marks.push(mark)};}},
    registerProcessor:(name, Type)=>{scope.Type=Type;}
  });
  vm.runInContext(fs.readFileSync('static/production25d_clacker_worklet.js','utf8'), scope);
  const processor = new scope.Type({processorOptions:{originFrame:48000}});
  let betweenPower=0, pulsePower=0;
  for(let frame=0;frame<32*48000;frame+=128){
    scope.currentFrame=frame;
    const samples=new Float32Array(128);
    assert.equal(processor.process([],[[samples]]),true);
    for(let i=0;i<samples.length;i++){
      const elapsed=frame+i-48000, phase=elapsed%(15*48000);
      if(elapsed<0||phase>=2400)betweenPower+=samples[i]*samples[i];
      else pulsePower+=samples[i]*samples[i];
    }
  }
  assert.deepEqual(marks.map(m=>[m.sequence,m.frame]),[[1,768000],[2,1488000]]);
  assert.equal(betweenPower,0);
  assert.ok(pulsePower>100);
  processor.port.onmessage({data:'stop'});
  assert.equal(processor.process([],[[new Float32Array(128)]]),false);
  assert.throws(()=>new scope.Type({processorOptions:{originFrame:NaN}}),/Invalid clacker origin/);
});

test('the recording port gets both edges, mid-pulse reattachment and no audio samples', () => {
  const scope = vm.createContext({sampleRate:44100, currentFrame:0, Math, Number,
    AudioWorkletProcessor:class {constructor(){this.port={postMessage(){}};}},
    registerProcessor:(_, Type)=>{scope.Type=Type;}
  });
  vm.runInContext(fs.readFileSync('static/production25d_clacker_worklet.js','utf8'), scope);
  const processor = new scope.Type({processorOptions:{originFrame:0}});
  const attach = () => {
    const events = [];
    processor.port.onmessage({data:{pulses:{
      postMessage:value=>events.push(value),close:()=>events.push('closed')
    }}});
    return events;
  };
  const tick = frame => {
    scope.currentFrame = frame;
    processor.process([], [[new Float32Array(128)]]);
  };
  const at = 15*44100;
  const first = attach();
  tick(at-129);
  tick(at-1);
  tick(at+127);
  const second = attach();
  tick(at+255);
  tick(at+22050);
  tick(at+22178);
  processor.port.onmessage({data:'stop'});
  const values=events=>events.map(m=>typeof m==='string'?m:[m.lit,m.at]);
  assert.deepEqual(values(first),[[false,at-129],[true,at],'closed']);
  assert.deepEqual(values(second),[[true,at],[false,at+22050],'closed']);
});

test('video worker delivers sampled timestamps through delayed messages and never relights a blackout',async()=>{
  const saved=[], notices=[];
  const scope=vm.createContext({
    performance:{now:()=>{throw Error('worker receipt time used');}},
    self:{postMessage:e=>notices.push(e)},
    VideoFrame:class {
      constructor(source,{timestamp}){this.timestamp=timestamp;this.pixels=source.pixels;}
      close(){this.closed=true;}
    },
    OffscreenCanvas:class {
      getContext(){return {
        drawImage:frame=>{this.pixels=frame.pixels;},
        fillRect:x=>{this.pixels=x?this.pixels+'+dash':'black';}
      };}
    }
  });
  vm.runInContext(fs.readFileSync('static/production25d_video_worker.js','utf8'),scope);
  const pulses={},writer={write:async frame=>{saved.push([frame.timestamp,frame.pixels]);}};
  const send=data=>scope.self.onmessage({data});
  const edge=(lit,at)=>pulses.onmessage({data:{lit,at}});
  send({output:{getWriter:()=>writer},rate:48000,width:1280,height:720,pulses});
  send({frame:{pixels:'avatar',close(){}},at:48000});
  edge(true,60000);
  edge(false,84000);
  send({frame:null,at:96000});
  edge(true,108000);
  edge(false,132000);
  send({frame:{pixels:'set',close(){}},at:144000});
  await Promise.resolve();
  assert.deepEqual(saved,[[1000000,'avatar'],[1250000,'avatar+dash'],[1750000,'avatar'],[2000000,'black'],[3000000,'set']]);
  assert.equal(notices.filter(n=>n.written).length,3);
  assert.equal(notices.some(n=>n.error),false);
});

test('Studio samples before rendering and submits Program before drawing Preview',()=>{
  const app=fs.readFileSync('static/production25d_app.js','utf8');
  const source=app.slice(app.indexOf('function frame(now){'),app.indexOf('async function inspectProduction('));
  const calls=[], clock={currentTime:3,sampleRate:44100};
  const state={lastTick:100,performers:[],pkg:{},recorder:{state:'recording'},audioContext:clock,
    programVideo:{submit:(visible,at)=>calls.push(['submit',visible,at])}};
  const scope=vm.createContext({
    window:{requestAnimationFrame(){}},document:{hidden:false},state,
    updatePeteMouth(){},Influence:{advance(){}},influencePanel:null,webcam:{renderStatus(){}},
    Render:{renderCamera(ctx,pkg,shot,frame){
      calls.push([ctx,frame.sceneSampleFrame]);
      clock.currentTime+=.4;
    }},pr:'program',pv:'preview',world:{},effectiveShot:()=>null,
    el:{},poolSceneIssue:()=>null,log:e=>{throw Error(e);}
  });
  vm.runInContext(source+';frame(170)',scope);
  assert.deepEqual(calls,[['program',132300],['submit',true,132300],['preview',132300]]);
});
