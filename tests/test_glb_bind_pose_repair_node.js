/* Real source joint/vertex data, Three.js skinning and a narrow repair guard. */
"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path");
const repair = require("../static/glb_bind_pose_repair.js").repair;
const three = import("../static/vendor/three-0.160.0/build/three.module.js");
const sourcePath = path.join(__dirname,"../assets/pete_avatar_pubcast_v56.glb");
const original = fs.readFileSync(sourcePath);

async function pete() {
  const T = await three, jsonSize = original.readUInt32LE(12);
  const doc = JSON.parse(original.subarray(20,20+jsonSize).toString());
  const bin = original.subarray(28+jsonSize);
  function accessor(index) {
    const a=doc.accessors[index], v=doc.bufferViews[a.bufferView];
    const width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16}[a.type];
    const C=a.componentType===5126?Float32Array:Uint16Array, result=new C(width*a.count);
    const start=(v.byteOffset||0)+(a.byteOffset||0), stride=v.byteStride||width*C.BYTES_PER_ELEMENT;
    for(let row=0;row<a.count;row++) for(let col=0;col<width;col++) {
      const at=start+row*stride+col*C.BYTES_PER_ELEMENT;
      result[row*width+col]=C===Float32Array?bin.readFloatLE(at):bin.readUInt16LE(at);
    }
    return new T.BufferAttribute(result,width);
  }
  const skin=doc.skins[0], root=new T.Group(), byIndex=new Map();
  const bones=skin.joints.map(index=>{const n=doc.nodes[index], b=new T.Bone(); b.name=n.name;
    b.position.fromArray(n.translation); b.quaternion.fromArray(n.rotation); b.scale.fromArray(n.scale);
    byIndex.set(index,b); return b;});
  for(const index of skin.joints) for(const child of doc.nodes[index].children||[]) byIndex.get(index).add(byIndex.get(child));
  root.add(bones[0]);
  const raw=accessor(skin.inverseBindMatrices).array;
  // Three's Skeleton.clone shares this inverse array with the source skeleton.
  const sourceInverses=bones.map((_,i)=>new T.Matrix4().fromArray(raw,i*16)), meshes=[];
  const attrs={POSITION:"position",NORMAL:"normal",TEXCOORD_0:"uv",JOINTS_0:"skinIndex",WEIGHTS_0:"skinWeight"};
  for(const node of doc.nodes.filter(n=>Number.isInteger(n.mesh))) {
    const source=doc.meshes[node.mesh], prim=source.primitives[0], g=new T.BufferGeometry();
    for(const [key,index] of Object.entries(prim.attributes)) g.setAttribute(attrs[key],accessor(index));
    g.setIndex(accessor(prim.indices));
    if(prim.targets) { g.morphTargetsRelative=true; g.morphAttributes.position=prim.targets.map(t=>accessor(t.POSITION)); }
    const mesh=new T.SkinnedMesh(g,new T.MeshBasicMaterial()); mesh.name=node.name;
    mesh.userData={...source.extras,...node.extras}; root.add(mesh);
    mesh.bind(new T.Skeleton(bones,sourceInverses),new T.Matrix4()); meshes.push(mesh);
  }
  root.updateMatrixWorld(true);
  return {T,doc,root,meshes,bones,sourceInverses};
}

test("known Pete identity binds are repaired to its actual rest geometry without modifying source data", async()=>{
  const f=await pete(), snapshots=f.meshes.map(m=>({geometry:m.geometry,
    attributes:Object.fromEntries(Object.entries(m.geometry.attributes).map(([k,a])=>[k,Array.from(a.array)])),
    morphs:(m.geometry.morphAttributes.position||[]).map(a=>Array.from(a.array)), weights:m.morphTargetInfluences?.slice()}));
  const boneTransforms=f.bones.map(b=>b.matrixWorld.toArray());
  const before=new f.T.Box3().setFromObject(f.root,true).getSize(new f.T.Vector3());
  assert.ok(before.y>3.5);
  assert.deepEqual(repair(f.root,f.doc),{id:"pete_v56_identity_inverse_binds",meshes:28,joints:56,source_unchanged:true});
  const position=new f.T.Vector3(), rest=new f.T.Vector3();
  for(const [index,mesh] of f.meshes.entries()) {
    const snapshot=snapshots[index]; assert.equal(mesh.geometry,snapshot.geometry);
    for(const [key,array] of Object.entries(snapshot.attributes)) assert.deepEqual(Array.from(mesh.geometry.attributes[key].array),array);
    assert.deepEqual((mesh.geometry.morphAttributes.position||[]).map(a=>Array.from(a.array)),snapshot.morphs);
    assert.deepEqual(mesh.morphTargetInfluences,snapshot.weights);
    for(let i=0;i<mesh.geometry.attributes.position.count;i++) {
      mesh.getVertexPosition(i,position); rest.fromBufferAttribute(mesh.geometry.attributes.position,i);
      assert.ok(position.distanceTo(rest)<1e-6,`${mesh.name} vertex ${i} is displaced in its rest pose`);
    }
  }
  assert.deepEqual(f.bones.map(b=>b.matrixWorld.toArray()),boneTransforms);
  for(const matrix of f.sourceInverses) assert.ok(matrix.equals(new f.T.Matrix4()),"source inverse array was mutated");
  const after=new f.T.Box3().setFromObject(f.root,true).getSize(new f.T.Vector3());
  assert.ok(after.y>2.11 && after.y<2.12);
  assert.equal(repair(f.root,f.doc),null,"corrected binds must not be repaired again");
  assert.deepEqual(fs.readFileSync(sourcePath),original);
});

test("other exports and already authored inverse binds are not rewritten", async()=>{
  for(const alter of [f=>{f.doc.asset.generator="Another exporter";},
    f=>{f.doc.extras.character="Another character";},
    f=>{f.doc.extras.pubcast_version="5.7";},
    f=>{f.sourceInverses[1].makeTranslation(0,-1,0);},
    f=>{f.root.position.x=1;}]) {
    const f=await pete(); alter(f);
    const before=f.meshes.map(m=>m.skeleton.boneInverses.map(x=>x.toArray()));
    assert.equal(repair(f.root,f.doc),null);
    assert.deepEqual(f.meshes.map(m=>m.skeleton.boneInverses.map(x=>x.toArray())),before);
  }
});
