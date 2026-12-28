const test = require('node:test');
const assert = require('node:assert/strict');
const clock = require('../static/program_audio_timing.js');
const Capture = require('../static/production25d_capture.js');
global.crypto = require('node:crypto').webcrypto;

function minute(offset) {
 const ticks=new clock.Window();
 for(let i=0;i<=300;i++)ticks.observe(i*9600,i*9600+offset*48,48000);
 return ticks;
}
test('mean is a rolling minute of signed sample offsets and never counts a repeated reading',()=>{
 const w=new clock.Window();
 for(let i=0;i<300;i++){
  w.observe(i*9600,i*9600+(i%2?96:-48),48000);
  w.observe(i*9600+128,i*9600+20000,48000);
 }
 assert.deepEqual(w.read(299*9600),{frame:299*9600,meanMs:.5,offsetMs:2,seconds:59,ready:false,count:300});
 w.observe(300*9600,300*9600-48*301,48000);
 assert.deepEqual(w.read(300*9600),{frame:300*9600,meanMs:-.5,offsetMs:-301,seconds:60,ready:true,count:300});
 assert.equal(w.read(301*9600).count,300);
});
test('stale, discontinuous and missing sources cannot impersonate a full minute',()=>{
 const w=minute(8.25);
 assert.equal(w.read(60*48000).offsetMs,8.3);
 assert.equal(w.read(61*48000),null);
 w.observe(61*48000,61*48000,48000);
 assert.equal(w.read(61*48000).count,1);
 w.observe(62*44100,62*44100,44100);
 assert.equal(w.read(62*44100).ready,false);
 w.observe(63*44100,null,44100);
 assert.equal(w.read(63*44100),null);
});
test('signed self delays share one non-negative hold without changing relative offsets',()=>{
 assert.deepEqual(clock.plan([40,-300,-75.2]),{holdMs:300,delays:[340,0,224.8]});
 assert.deepEqual(clock.plan([12,14]),{holdMs:0,delays:[12,14]});
 assert.deepEqual(clock.plan([-5000,5000]),{holdMs:5000,delays:[0,10000]});
 for(const values of [[NaN],[Infinity],[],[5001],[-5001],['1'],[null]])assert.throws(()=>clock.plan(values));
});
test('auto reads current complete means and applies once to the right live graph',()=>{
 const writes=[],track={enabled:true,readyState:'live',muted:false};
 const inputs=new Map([['a',14],['b',-760]].map(([id,n])=>[id,{id,timing:minute(n),
   stream:{getAudioTracks:()=>[track]},delay:{delayTime:{setValueAtTime:(s,t)=>writes.push([id,s,t])}}}]));
 const m={inputs,context:{sampleRate:48000,currentTime:60,state:'running'},notifyInputs(){}};
 const req=[{id:'a',ms:0},{id:'b',ms:0}];
 assert.throws(()=>clock.apply(m,req.slice().reverse(),'auto'));
 assert.throws(()=>clock.apply(m,[req[0],{id:'b',ms:5001}]));
 m.context.currentTime=61;
 assert.throws(()=>clock.apply(m,req,'auto'));
 m.context.currentTime=60;track.muted=true;
 assert.throws(()=>clock.apply(m,req,'auto'));
 track.muted=false;m.context.state='suspended';
 assert.throws(()=>clock.apply(m,req,'auto'));
 m.context.state='running';
 assert.throws(()=>clock.apply(m,req,'auto'));
 inputs.get('a').timing=minute(14);
 assert.equal(writes.length,0);
 for(let i=0;i<2;i++)assert.deepEqual(clock.apply(m,req,'auto'),{holdMs:760,delays:[774,0],corrections:[14,-760]});
 assert.deepEqual(writes,[['a',.774,60],['b',0,60],['a',.774,60],['b',0,60]]);
 assert.equal(clock.snapshot(m)[0].measurement.offsetMs,14);
 assert.deepEqual(clock.apply(m,req,'reset').delays,[0,0]);
});
test('a delayed writer checkpoints original measurements and open gaps at chunk time',async()=>{
 const timing={feedTiming:{end:{atFrame:7}},playoutGaps:[{startFrame:5,endFrame:null}]},seen=[];
 const writer=Capture.create({id:'v',owner:'a',session:{},timing,store:{appendCapture:async(...args)=>seen.push(args[4])}});
 writer.push(new Blob(['a']),1000);
 timing.feedTiming.end.atFrame=9;timing.playoutGaps[0].endFrame=8;
 writer.push(new Blob(['b']),2000);
 assert.equal((await writer.settle()).error,null);
 assert.deepEqual(seen.map(s=>[s.feedTiming.end.atFrame,s.playoutGaps[0].endFrame]),[[7,null],[9,8]]);
});
test('a future render quantum cannot blank a valid reading or move the mean early',()=>{
 const w=minute(-120);
 const previous=w.read(60*48000);
 w.observe(60*48000+9600,60*48000+19200,48000);
 assert.deepEqual(w.read(60*48000+8800),previous);
 assert.equal(w.read(60*48000+9600).offsetMs,200);
 w.clear();
 assert.equal(w.read(60*48000+8800),null);
});
const post=require('../static/production25d_post_timing.js');
test('post offsets account for late joins and advance without cutting off the head',()=>{
 const take={id:'t',offsetMs:1700};
 const voices=[1700,1710,5700].map(offsetMs=>({offsetMs,parentTakeId:'t',kind:'voice',preFader:true}));
 assert.deepEqual(post.layout(take,voices,[0,-80,100]),{rate:48000,pictureStart:3360,starts:[3360,0,200160]});
 assert.throws(()=>post.layout(take,voices,[-10000,0,0]));
 assert.throws(()=>post.layout({id:'other',offsetMs:0},voices,[0,0,0]));
 voices[2].kind='sync-reference';
 assert.throws(()=>post.layout(take,voices,[0,0,0]));
});
test('WAV alignment preserves stereo, silence length, first and final frame',async()=>{
 const wave=post.wav({numberOfChannels:2,length:2,sampleRate:48000,
  getChannelData:i=>i?[.5,-.5]:[-1,1]},48);
 const view=new DataView(await wave.arrayBuffer());
 assert.equal(view.getUint16(22,true),2);
 assert.equal(view.getUint32(24,true),48000);
 assert.equal(view.getUint32(40,true),200);
 const samples=Array.from(new Int16Array(view.buffer,44));
 assert.deepEqual(samples,[...Array(96).fill(0),-32768,16384,32767,-16384]);
});
