/* Unit evidence for the scene wind model and the actual Three.js mesh adapter.
 * Browser pixels, recording and real-page acceptance are tested separately.
 */
"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const I = require("../static/performance_influence.js");
const three = import("../static/vendor/three-0.160.0/build/three.module.js");
const near = (a, b, tolerance = 1e-9) => assert.ok(Math.abs(a-b) <= tolerance, `${a} != ${b}`);
const norm = v => Math.hypot(...v);
const copy = value => structuredClone(value);
function stage(profiles = [{}], wind = [8, 0, 0]) {
  return {influence: {...I.defaults(), enabled: true, wind_mps: wind},
    performers: profiles.map((influence, i) => ({id: `actor${i}`, influence: I.profile(influence)}))};
}
function run(s, seconds = 1, rate = 60) {
  for (let i=0; i<Math.round(seconds*rate); i++) I.advance(s, 1/rate);
  return s;
}

test("the feature starts disabled and defaults do not share mutable wind vectors", () => {
  const a=I.defaults(), b=I.defaults();
  assert.equal(a.enabled, false); assert.equal(a.paused, false);
  a.wind_mps[0]=10; assert.equal(b.wind_mps[0], 0);
  const s={performers:[{id:"old-avatar"}]}; I.advance(s,1/60);
  assert.deepEqual(s.performers[0].response.body_offset_m,[0,0,0]);
  assert.deepEqual(s.performers[0].response.hair_offset_m,[0,0,0]);
});

test("ordinary wind moves hair while floor support holds a normally weighted body", () => {
  const s=run(stage()), p=s.performers[0], r=p.response;
  assert.ok(r.hair_offset_m[0] > 0.03);
  assert.deepEqual(r.face_offset_m,[0,0,0]);
  assert.deepEqual(r.body_offset_m,[0,0,0]);
  assert.deepEqual(r.body_velocity_mps,[0,0,0]);
  near(r.support_force_n,70*9.80665);
  assert.equal(p.influence.mass_kg,70);
});

test("face/hair gains cannot make the whole actor lighter or change its motion", () => {
  const a=run(stage([{ground_friction:0.1,face_gain:0,hair_gain:0}], [30,0,0]));
  const b=run(stage([{ground_friction:0.1,face_gain:5,hair_gain:5}], [30,0,0]));
  const ar=a.performers[0].response, br=b.performers[0].response;
  for(const key of ["body_offset_m","body_velocity_mps","body_force_n","support_force_n","body_limited"])
    assert.deepEqual(ar[key],br[key],key);
  assert.equal(b.performers[0].influence.mass_kg,70);
  assert.ok(norm(br.face_offset_m)>0); assert.ok(norm(br.hair_offset_m)>0);
});

test("the same wind distinguishes a real low-mass prop profile from a seventy kilogram actor", () => {
  const s=run(stage([{mass_kg:70},{mass_kg:2}]));
  assert.equal(s.performers[0].response.body_offset_m[0],0);
  assert.ok(s.performers[1].response.body_offset_m[0]>1);
  near(s.performers[1].response.support_force_n,2*9.80665);
});

test("drag without floor friction agrees with its independent analytic velocity", () => {
  const mass=70, rho=1.225, area=.7, speed=20, duration=1;
  const s=run(stage([{mass_kg:mass,ground_friction:0,body_limit_m:20}], [speed,0,0]));
  const k=.5*rho*area/mass;
  const expectedVelocity=speed-speed/(1+k*speed*duration);
  const expectedPosition=speed*duration-Math.log1p(k*speed*duration)/k;
  near(s.performers[0].response.body_velocity_mps[0],expectedVelocity,1e-10);
  near(s.performers[0].response.body_offset_m[0],expectedPosition,.02);
});

test("a very small elapsed time does not turn subtraction roundoff into a spurious force", () => {
  for(const dt of [1e-12,1e-20,1e-30]) {
    const s=stage([{ground_friction:0}],[20,0,0]), p=s.performers[0];
    p.response=I.emptyResponse(); p.response.body_velocity_mps=[.123,0,0];
    I.advance(s,dt);
    const relative=20-.123, drag=.5*1.225*.7, expected=drag*relative*relative/(1+drag/70*relative*dt);
    near(p.response.body_force_n[0],expected,1e-9);
    near(p.response.body_velocity_mps[0],.123+expected/70*dt,1e-15);
  }
});

test("every supported high-velocity drag response fits the force range without clamping", () => {
  const s=stage([{mass_kg:500,drag_area_m2:5,drag_coefficient:3,ground_friction:2,body_limit_m:20}],
    [-100,0,0]);
  s.influence.air_density_kg_m3=10; s.influence.gravity_mps2=100;
  const p=s.performers[0]; p.response=I.emptyResponse(); p.response.body_velocity_mps=[2000,0,0];
  assert.doesNotThrow(()=>I.response(p.response));
  const dt=1e-6, relativeSpeed=2100;
  const expectedForce=-(75*relativeSpeed*relativeSpeed/(1+75/500*relativeSpeed*dt)+100000);
  I.advance(s,dt);
  assert.ok(Math.abs(expectedForce)>1e7 && Math.abs(expectedForce)<1e9);
  near(p.response.body_force_n[0],expectedForce,1e-6); near(p.response.body_force_n[2],0);
  assert.doesNotThrow(()=>I.response(p.response));
  assert.throws(()=>I.response({body_force_n:[1e9+1,0,0]}));
});

test("velocity and force bounds use vector magnitude consistently with the recorded frame schema", () => {
  for(const key of ["hair_velocity_mps","body_velocity_mps"]) {
    assert.doesNotThrow(()=>I.response({[key]:[2000,0,0]}));
    assert.throws(()=>I.response({[key]:[2000,0,2000]}));
  }
  assert.doesNotThrow(()=>I.response({body_force_n:[1e9,0,0]}));
  assert.throws(()=>I.response({body_force_n:[8e8,0,8e8]}));
});

test("turning wind off preserves the achieved translation and lets velocity settle", () => {
  for(const off of [s=>{s.influence.enabled=false;},s=>{s.performers[0].influence.enabled=false;},
    s=>{s.performers[0].influence.body_enabled=false;}]) {
    const s=run(stage([{ground_friction:.1,body_limit_m:20}],[30,0,0]));
    const before=copy(s.performers[0].response); off(s); I.advance(s,.1);
    const after=s.performers[0].response;
    assert.ok(after.body_offset_m[0]>=before.body_offset_m[0]);
    assert.ok(after.body_velocity_mps[0]<before.body_velocity_mps[0]);
    assert.ok(after.body_velocity_mps[0]>=0);
  }
});

test("pause holds the entire resolved state and scene time without changing expression data", () => {
  const s=run(stage()); s.performers[0].face={jawOpen:.67}; s.influence.paused=true;
  const before=copy(s); I.advance(s,.75); assert.deepEqual(s,before);
});

test("scene time advances once regardless of how many performers are present", () => {
  const a=stage([{}]), b=stage([{}, {}, {}, {}]); I.advance(a,.5); I.advance(b,.5);
  assert.equal(a.influence.scene_time_s,.5); assert.equal(b.influence.scene_time_s,.5);
  for(const p of b.performers) assert.deepEqual(p.response,a.performers[0].response);
});

test("thirty and sixty hertz runs agree and snapshots continue from saved velocities", () => {
  const a=run(stage([{ground_friction:.1}],[30,0,0]),1,30);
  const b=run(stage([{ground_friction:.1}],[30,0,0]),1,60);
  for(const key of ["hair_offset_m","hair_velocity_mps","body_offset_m","body_velocity_mps"])
    a.performers[0].response[key].forEach((v,i)=>near(v,b.performers[0].response[key][i],1e-9));
  const recovered=JSON.parse(JSON.stringify(a)); I.advance(a,.1); I.advance(recovered,.1);
  assert.deepEqual(recovered,a);
});

test("limits bound vector length, and maximum supported wind cannot explode numerically", () => {
  const s=stage([{mass_kg:1,drag_area_m2:5,drag_coefficient:3,ground_friction:0,
    body_limit_m:.2,hair_limit_m:.05,face_limit_m:.002,hair_gain:5,face_gain:5}],[70,0,70]);
  s.influence.air_density_kg_m3=10; s.influence.gravity_mps2=0; I.advance(s,1);
  const r=s.performers[0].response;
  assert.ok(norm(r.body_offset_m)<=.2+1e-9); assert.ok(norm(r.hair_offset_m)<=.05+1e-9);
  assert.ok(norm(r.face_offset_m)<=.002+1e-9); assert.equal(r.body_limited,true);
  assert.deepEqual(r.body_velocity_mps,[0,0,0]);
  assert.doesNotThrow(()=>I.response(r));
});

test("a body held at its director limit has no unresolved force or velocity", () => {
  const s=stage([{ground_friction:0,body_limit_m:.01}],[20,0,0]);
  const p=s.performers[0]; p.response=I.emptyResponse();
  p.response.body_offset_m=[.01,0,0]; p.response.body_velocity_mps=[1,0,0];
  for(let step=0;step<2;step++) {
    I.advance(s,1/120);
    assert.equal(p.response.body_limited,true);
    assert.deepEqual(p.response.body_offset_m,[.01,0,0]);
    assert.deepEqual(p.response.body_velocity_mps,[0,0,0]);
    assert.deepEqual(p.response.body_force_n,[0,0,0]);
  }
  s.influence.wind_mps=[-20,0,0]; I.advance(s,1/120);
  assert.ok(p.response.body_offset_m[0]<.01);
  assert.ok(p.response.body_velocity_mps[0]<0);
  assert.ok(p.response.body_force_n[0]<0);
});

test("narrowing a body limit at zero elapsed time resolves the constrained velocity", () => {
  const s=run(stage([{ground_friction:0,body_limit_m:20}],[30,0,0]));
  const p=s.performers[0]; assert.ok(p.response.body_velocity_mps[0]>0);
  p.influence.body_limit_m=.01; I.advance(s,0);
  assert.equal(p.response.body_limited,true);
  near(norm(p.response.body_offset_m),.01);
  assert.deepEqual(p.response.body_velocity_mps,[0,0,0]);
  assert.deepEqual(p.response.body_force_n,[0,0,0]);
});

test("changed face/hair limits apply at zero time while preserving the body state", () => {
  const s=run(stage([{face_gain:5,hair_gain:5,ground_friction:.1}],[30,0,0]));
  const before=copy(s.performers[0].response); s.performers[0].influence.face_gain=0;
  s.performers[0].influence.hair_limit_m=.01; I.advance(s,0);
  const after=s.performers[0].response;
  assert.deepEqual(after.face_offset_m,[0,0,0]); assert.ok(norm(after.hair_offset_m)<=.01+1e-12);
  for(const key of ["body_offset_m","body_velocity_mps","body_force_n","support_force_n"])
    assert.deepEqual(after[key],before[key],key);
  assert.equal(after.scene_time_s,before.scene_time_s);
});

test("invalid values and a bad later actor cannot partially advance the scene", () => {
  const s=stage([{},{}]); s.performers[1].influence.mass_kg=NaN; const before=copy(s);
  assert.throws(()=>I.advance(s,.1)); assert.deepEqual(s,before);
  for(const dt of [-1,NaN,Infinity,1.01]) assert.throws(()=>I.advance(stage(),dt));
  assert.throws(()=>I.environment({wind_mps:[1,1,0]}));
  assert.throws(()=>I.environment({wind_mps:[100,0,100]}));
  assert.throws(()=>I.profile({face_gain:6}));
  assert.throws(()=>I.profile(JSON.parse('{"__proto__":{}}')));
});

test("sparse vectors are rejected before an invalid scene can be published", () => {
  for(const index of [0,1,2]) {
    const value=[0,0,0]; delete value[index];
    assert.throws(()=>I.environment({wind_mps:value}));
    assert.throws(()=>I.response({hair_offset_m:value}));
    const s=stage([{},{}]); s.performers[1].response={body_velocity_mps:value};
    const before=copy(s); assert.throws(()=>I.advance(s,0)); assert.deepEqual(s,before);
  }
});

test("selected reset preserves other actors and every response profile", () => {
  const s=run(stage([{ground_friction:.1},{ground_friction:.1}],[30,0,0]));
  const untouched=copy(s.performers[1]), profiles=s.performers.map(p=>copy(p.influence)), time=s.influence.scene_time_s;
  assert.equal(I.reset(s,["actor0"]),1);
  assert.deepEqual(s.performers[0].response.body_offset_m,[0,0,0]);
  assert.deepEqual(s.performers[1],untouched); assert.deepEqual(s.performers.map(p=>p.influence),profiles);
  assert.equal(s.influence.scene_time_s,time);
  const before=copy(s); assert.throws(()=>I.reset(s,["actor0","missing"])); assert.deepEqual(s,before);
  assert.equal(I.reset(s),2);
});

async function fixture() {
  const T=await three, root=new T.Group();
  const source=new T.PlaneGeometry(.2,.2,2,2);
  const hair=new T.Mesh(source,new T.MeshBasicMaterial()); hair.userData.layer="hair"; hair.name="authored_hair";
  const faceGeometry=source.clone();
  faceGeometry.morphTargetsRelative=true;
  faceGeometry.morphAttributes.position=[new T.Float32BufferAttribute(new Float32Array(source.attributes.position.array.length).fill(.001),3)];
  const face=new T.Mesh(faceGeometry,new T.MeshBasicMaterial()); face.userData={layer:"face",part:"face_mesh"};
  face.morphTargetDictionary={jawOpen:0}; face.morphTargetInfluences[0]=.67;
  const body=new T.Mesh(source,new T.MeshBasicMaterial()); body.userData.layer="body";
  root.add(hair,face,body); root.updateMatrixWorld(true);
  return {T,root,source,hair,face,body};
}

test("a real Three.js binding deforms declared hair independently while face and body remain exact", async () => {
  const f=await fixture(), oldFace=Array.from(f.face.geometry.attributes.position.array), oldBody=Array.from(f.body.geometry.attributes.position.array);
  const b=I.bind(f.root), r=I.emptyResponse(); r.hair_offset_m=[.06,0,0];
  assert.equal(b.capabilities.hair,true); assert.equal(b.capabilities.face,true);
  const result=b.apply(r); assert.equal(result.hair,1); assert.equal(result.face,0);
  assert.notDeepEqual(Array.from(f.hair.geometry.attributes.position.array),Array.from(f.source.attributes.position.array));
  assert.deepEqual(Array.from(f.face.geometry.attributes.position.array),oldFace);
  assert.deepEqual(Array.from(f.body.geometry.attributes.position.array),oldBody);
  assert.equal(f.face.morphTargetInfluences[0],.67);
  b.restore(); assert.deepEqual(Array.from(f.hair.geometry.attributes.position.array),Array.from(f.source.attributes.position.array));
});

test("face response preserves expression weights, morph deltas, UVs and source geometry", async () => {
  const f=await fixture(), source=f.face.geometry, weights=f.face.morphTargetInfluences.slice();
  const original=Array.from(source.attributes.position.array), morph=Array.from(source.morphAttributes.position[0].array), uv=Array.from(source.attributes.uv.array);
  const b=I.bind(f.root), r=I.emptyResponse(); r.face_offset_m=[.02,0,0];
  b.apply(r);
  assert.notDeepEqual(Array.from(f.face.geometry.attributes.position.array),original);
  assert.deepEqual(f.face.morphTargetInfluences,weights);
  assert.deepEqual(Array.from(f.face.geometry.morphAttributes.position[0].array),morph);
  assert.deepEqual(Array.from(f.face.geometry.attributes.uv.array),uv);
  assert.deepEqual(Array.from(source.attributes.position.array),original);
  b.restore(); assert.deepEqual(Array.from(f.face.geometry.attributes.position.array),original);
});

test("private geometry prevents one performer response from changing another instance", async () => {
  const f=await fixture(), other=new f.T.Group(), mesh=new f.T.Mesh(f.source,new f.T.MeshBasicMaterial());
  mesh.userData.layer="hair"; other.add(mesh); other.updateMatrixWorld(true);
  const a=I.bind(f.root), b=I.bind(other), r=I.emptyResponse(); r.hair_offset_m=[.1,0,0];
  const before=Array.from(mesh.geometry.attributes.position.array); a.apply(r);
  assert.deepEqual(Array.from(mesh.geometry.attributes.position.array),before);
  assert.notEqual(mesh.geometry,f.hair.geometry);
  a.dispose(); b.dispose(); assert.equal(mesh.geometry,f.source);
});

test("wind direction is transformed from world space and a hair root stays anchored", async () => {
  const f=await fixture(); f.root.rotation.y=Math.PI/2; f.root.scale.set(2,3,4); f.root.updateMatrixWorld(true);
  const before=Array.from(f.hair.geometry.attributes.position.array), b=I.bind(f.root), r=I.emptyResponse(); r.hair_offset_m=[.07,0,0]; b.apply(r);
  const after=f.hair.geometry.attributes.position.array;
  for(let k=0;k<before.length;k+=3) {
    const u=new f.T.Vector3(...before.slice(k,k+3)).applyMatrix4(f.hair.matrixWorld);
    const v=new f.T.Vector3(after[k],after[k+1],after[k+2]).applyMatrix4(f.hair.matrixWorld).sub(u);
    near(v.y,0,1e-7); near(v.z,0,1e-7);
    if(before[k+1]>.099) near(v.x,0,1e-7);
    if(before[k+1]<-.099) near(v.x,.07/I.physicalHeightM,1e-7);
  }
  b.restore();
});

async function skinnedFixture(blended=false) {
  const T=await three, root=new T.Group(), pelvis=new T.Bone(), hairBone=new T.Bone();
  pelvis.name="pelvis"; hairBone.name="hair_tip"; hairBone.position.y=.05;
  pelvis.add(hairBone); root.add(pelvis);
  const source=new T.PlaneGeometry(.2,.2,2,2), count=source.attributes.position.count;
  const indices=[], weights=[];
  for(let k=0;k<count;k++) {
    const w=blended?(k%3+1)/4:1;
    indices.push(0,1,0,0); weights.push(1-w,w,0,0);
  }
  source.setAttribute("skinIndex",new T.Uint16BufferAttribute(indices,4));
  source.setAttribute("skinWeight",new T.Float32BufferAttribute(weights,4));
  const mesh=new T.SkinnedMesh(source,new T.MeshBasicMaterial());
  mesh.userData.layer="hair"; mesh.name="articulated_hair"; root.add(mesh);
  root.updateMatrixWorld(true); mesh.bind(new T.Skeleton([pelvis,hairBone]),mesh.matrixWorld);
  return {T,root,pelvis,hairBone,mesh,source};
}

test("articulated hair keeps world wind direction when its child joint rotates", async () => {
  const f=await skinnedFixture(), b=I.bind(f.root);
  f.hairBone.rotation.y=Math.PI/2; f.root.updateMatrixWorld(true);
  const before=Array.from({length:f.source.attributes.position.count},(_,k)=>
    f.mesh.getVertexPosition(k,new f.T.Vector3()).applyMatrix4(f.mesh.matrixWorld));
  const original=Array.from(f.source.attributes.position.array), r=I.emptyResponse(); r.hair_offset_m=[.07,0,0];
  b.apply(r);
  for(let k=0;k<before.length;k++) {
    const y=f.source.attributes.position.getY(k), weight=y>0?0:y<0?1:.5;
    const delta=f.mesh.getVertexPosition(k,new f.T.Vector3()).applyMatrix4(f.mesh.matrixWorld).sub(before[k]);
    near(delta.x,.07/I.physicalHeightM*weight,1e-7); near(delta.y,0,1e-7); near(delta.z,0,1e-7);
  }
  assert.deepEqual(Array.from(f.source.attributes.position.array),original);
  b.restore(); assert.deepEqual(Array.from(f.mesh.geometry.attributes.position.array),original);
});

test("blended skinning and nonuniform actor transforms preserve each vertex's world wind displacement", async () => {
  const f=await skinnedFixture(true), b=I.bind(f.root);
  f.root.rotation.set(.08,.4,0); f.root.scale.set(2,1.5,.7);
  f.pelvis.rotation.y=-.3; f.hairBone.rotation.y=.9; f.hairBone.scale.set(1.2,1,.8);
  f.root.updateMatrixWorld(true);
  const before=Array.from({length:f.source.attributes.position.count},(_,k)=>
    f.mesh.getVertexPosition(k,new f.T.Vector3()).applyMatrix4(f.mesh.matrixWorld));
  const skinIndices=Array.from(f.source.attributes.skinIndex.array), skinWeights=Array.from(f.source.attributes.skinWeight.array);
  const r=I.emptyResponse(); r.hair_offset_m=[.03,0,.02]; b.apply(r);
  for(let k=0;k<before.length;k++) {
    const y=f.source.attributes.position.getY(k), weight=y>0?0:y<0?1:.5;
    const delta=f.mesh.getVertexPosition(k,new f.T.Vector3()).applyMatrix4(f.mesh.matrixWorld).sub(before[k]);
    for(let axis=0;axis<3;axis++) near(delta.getComponent(axis),r.hair_offset_m[axis]/I.physicalHeightM*weight,1e-7);
  }
  assert.deepEqual(Array.from(f.source.attributes.skinIndex.array),skinIndices);
  assert.deepEqual(Array.from(f.source.attributes.skinWeight.array),skinWeights);
  assert.ok(f.mesh.geometry.attributes.normal.array.every(Number.isFinite));
});

test("a singular blended skin pose fails atomically without leaving another mesh deformed", async () => {
  const f=await skinnedFixture(true), extra=new f.T.Mesh(f.source.clone(),new f.T.MeshBasicMaterial());
  extra.userData.layer="hair"; f.root.add(extra);
  for(let k=0;k<f.source.attributes.skinWeight.count;k++) f.source.attributes.skinWeight.setXYZW(k,.5,.5,0,0);
  const b=I.bind(f.root), original=Array.from(extra.geometry.attributes.position.array);
  f.hairBone.rotation.y=Math.PI; const r=I.emptyResponse(); r.hair_offset_m=[.05,0,0];
  assert.throws(()=>b.apply(r),/singular.*skin|skin.*singular/i);
  assert.deepEqual(Array.from(extra.geometry.attributes.position.array),original);
  assert.deepEqual(Array.from(f.mesh.geometry.attributes.position.array),Array.from(f.source.attributes.position.array));
  f.hairBone.rotation.y=.2; assert.doesNotThrow(()=>b.apply(r)); b.restore();
});

test("malformed skin bindings report unavailable regions without replacing their source geometry", async () => {
  for(const alter of [
    f=>f.source.deleteAttribute("skinWeight"),
    f=>f.source.attributes.skinIndex.setX(0,999),
    f=>f.source.attributes.skinWeight.setXYZW(0,.2,.2,0,0),
    f=>{f.mesh.skeleton.bones[1]=null;},
    f=>{f.mesh.skeleton.boneInverses[1]=null;},
  ]) {
    const f=await skinnedFixture(); alter(f); const b=I.bind(f.root);
    assert.equal(b.capabilities.hair,false); assert.equal(f.mesh.geometry,f.source);
    assert.match(b.capabilities.reason,/skin|joint|bind/);
    const r=I.emptyResponse(); r.hair_offset_m=[.02,0,0]; assert.deepEqual(b.apply(r).unsupported,["hair"]);
  }
});

test("quantized geometry is explicitly unavailable rather than deformed as raw integer coordinates", async () => {
  const T=await three, root=new T.Group(), g=new T.PlaneGeometry(.2,.2,2,2);
  const encoded=Array.from(g.attributes.position.array,x=>Math.round(x*32767));
  g.setAttribute("position",new T.Int16BufferAttribute(encoded,3,true));
  const before=Array.from(g.attributes.position.array);
  const mesh=new T.Mesh(g,new T.MeshBasicMaterial()); mesh.userData.layer="hair"; root.add(mesh);
  const b=I.bind(root); assert.equal(b.capabilities.hair,false); assert.equal(mesh.geometry,g);
  assert.match(b.capabilities.reason,/floating.point/);
  assert.deepEqual(Array.from(g.attributes.position.array),before);
});

test("finite transforms cannot publish overflowing float geometry", async () => {
  const f=await fixture(), b=I.bind(f.root), r=I.emptyResponse(); r.hair_offset_m=[.5,0,0];
  const before=Array.from(f.hair.geometry.attributes.position.array);
  f.hair.scale.set(1e-40,1e20,1e20);
  assert.throws(()=>b.apply(r),/finite|invalid|overflow/i);
  assert.deepEqual(Array.from(f.hair.geometry.attributes.position.array),before);
  assert.ok(f.hair.geometry.attributes.normal.array.every(Number.isFinite));
});

test("rendering a recorded response twice cannot accumulate deformation or advance a clock", async () => {
  const f=await fixture(), b=I.bind(f.root), r=I.emptyResponse(12.5); r.hair_offset_m=[.06,0,.02]; r.face_offset_m=[.01,0,0];
  const saved=copy(r); b.apply(r); const first=Array.from(f.hair.geometry.attributes.position.array);
  b.restore(); b.apply(JSON.parse(JSON.stringify(r)));
  assert.deepEqual(Array.from(f.hair.geometry.attributes.position.array),first); assert.deepEqual(r,saved);
  b.restore(); b.apply(null); assert.equal(b.status().hair,0);
});

test("missing semantic regions are reported instead of moving the whole avatar", async () => {
  const T=await three, root=new T.Group(), m=new T.Mesh(new T.BoxGeometry(),new T.MeshBasicMaterial()); root.add(m);
  const before=Array.from(m.geometry.attributes.position.array), b=I.bind(root), r=I.emptyResponse(); r.hair_offset_m=[.1,0,0];
  assert.equal(b.capabilities.hair,false); assert.equal(b.capabilities.face,false);
  assert.match(b.capabilities.reason,/No authored/);
  assert.deepEqual(b.apply(r).unsupported,["hair"]); assert.deepEqual(Array.from(m.geometry.attributes.position.array),before);
});

test("a failed later region cannot leave earlier geometry deformed", async () => {
  const f=await fixture(), b=I.bind(f.root), r=I.emptyResponse(); r.hair_offset_m=[.05,0,0]; r.face_offset_m=[.01,0,0];
  const before=Array.from(f.hair.geometry.attributes.position.array); f.face.scale.x=0;
  assert.throws(()=>b.apply(r),/singular/);
  assert.deepEqual(Array.from(f.hair.geometry.attributes.position.array),before);
  f.face.scale.x=1; b.apply(r); b.restore(); assert.deepEqual(Array.from(f.hair.geometry.attributes.position.array),before);
});

test("maximum wind on a tilted thin fringe is bounded visibly instead of dropping the actor", async () => {
  const f=await fixture(); f.root.rotation.z=-.1; f.hair.scale.y=.1;
  const b=I.bind(f.root), r=I.emptyResponse(); r.hair_offset_m=[.5,0,0];
  const before=Array.from(f.hair.geometry.attributes.position.array), frozen=copy(r);
  const result=b.apply(r);
  assert.equal(result.hair,1); assert.equal(result.limited.length,1);
  assert.equal(result.limited[0].mesh,"authored_hair");
  assert.ok(result.limited[0].scale>0 && result.limited[0].scale<1);
  assert.ok(f.hair.geometry.attributes.position.array.every(Number.isFinite));
  assert.ok(f.hair.geometry.attributes.normal.array.every(Number.isFinite));
  assert.notDeepEqual(Array.from(f.hair.geometry.attributes.position.array),before);
  const held=Array.from(f.hair.geometry.attributes.position.array);
  b.restore(); b.apply(r); assert.deepEqual(Array.from(f.hair.geometry.attributes.position.array),held);
  assert.deepEqual(r,frozen); assert.equal(f.face.morphTargetInfluences[0],.67);
  b.restore(); assert.deepEqual(Array.from(f.hair.geometry.attributes.position.array),before);
});

test("the fold guard covers a sparse box fringe between its endpoint vertices", async () => {
  const T=await three, root=new T.Group(); root.scale.setScalar(1/2.11933); root.rotation.z=-.035;
  const hair=new T.Mesh(new T.BoxGeometry(.14,.0177,.045),new T.MeshBasicMaterial());
  hair.userData.layer="hair"; root.add(hair);
  const before=Array.from(hair.geometry.attributes.position.array), b=I.bind(root), r=I.emptyResponse();
  r.hair_offset_m=[.5,0,0]; const result=b.apply(r);
  assert.equal(result.limited.length,1);
  const after=hair.geometry.attributes.position.array;
  for(let k=1;k<before.length;k+=3) if(before[k]<0) assert.ok(after[k]<.0177/2);
  b.restore(); assert.deepEqual(Array.from(hair.geometry.attributes.position.array),before);
});

test("the existing Pete asset really has declared regions and face morphs; hair-bone names alone are insufficient", () => {
  const bytes=fs.readFileSync(path.join(__dirname,"../assets/pete_avatar_pubcast_v56.glb"));
  const size=bytes.readUInt32LE(12), gltf=JSON.parse(bytes.subarray(20,20+size).toString());
  const hair=gltf.meshes.filter(m=>m.extras?.layer==="hair"), face=gltf.meshes.find(m=>m.extras?.part==="face_mesh");
  assert.equal(hair.length,4); assert.ok(face.primitives[0].targets.length>=15);
  const bin=bytes.subarray(28+size), skin=gltf.skins[0];
  for(const mesh of hair) {
    const a=gltf.accessors[mesh.primitives[0].attributes.JOINTS_0], view=gltf.bufferViews[a.bufferView];
    assert.equal(a.componentType,5123);
    for(let n=0;n<a.count;n++) {
      const at=(view.byteOffset||0)+(a.byteOffset||0)+n*(view.byteStride||8);
      const joint=bin.readUInt16LE(at);
      assert.equal(gltf.nodes[skin.joints[joint]].name,"root");
    }
  }
});
