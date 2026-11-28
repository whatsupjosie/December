/* One shared look enhancement for Foundry, world and production GLB renderers.
   The GLB remains portable; this material hook adds view-dependent rim shading
   to the actual sphere and halo meshes, never to gloves or the face. */
import * as THREE from "three";
export function applyAlphaEnergyLook(root,meta){
  if(meta?.kind!=="alpha-orb" || meta.version!==1)return 0;
  const seen=new Set();
  root.traverse(mesh=>{
    if(!mesh.isMesh)return;
    if(meta.material_family==="translucent_energy")for(const m of [].concat(mesh.material||[]))if(m?.transparent)m.depthWrite=false;
    for(const m of [].concat(mesh.material||[])){
      if(seen.has(m)||!m?.isMeshBasicMaterial||!["Flowing energy","Energy halo"].includes(m.name))continue;
      seen.add(m);
      const halo=m.name==="Energy halo";
      const hex=halo?meta.recipe?.halo:meta.recipe?.color;
      const tint=new THREE.Color(/^#[0-9a-f]{6}$/i.test(hex||"")?hex:"#ffce21");
      if(halo){m.depthWrite=false;m.side=THREE.FrontSide;}
      m.onBeforeCompile=shader=>{
        shader.uniforms.alphaEnergyTint={value:tint};
        shader.vertexShader=shader.vertexShader.replace("#include <common>",
          "#include <common>\nvarying vec3 vAlphaNormal; varying vec3 vAlphaView;");
        shader.vertexShader=shader.vertexShader.replace("#include <begin_vertex>",
          "#include <begin_vertex>\nvAlphaNormal=normalize(normalMatrix*normalize(position));\nvAlphaView=-(modelViewMatrix*vec4(position,1.0)).xyz;");
        shader.fragmentShader=shader.fragmentShader.replace("#include <common>",
          "#include <common>\nvarying vec3 vAlphaNormal; varying vec3 vAlphaView; uniform vec3 alphaEnergyTint;");
        const code=halo?
          "diffuseColor.a*=0.18+2.1*rim; diffuseColor.rgb=mix(diffuseColor.rgb,alphaEnergyTint*diffuse,0.5);":
          "diffuseColor.rgb=diffuseColor.rgb*(0.46+0.28*facing)+alphaEnergyTint*diffuse*(0.63*rim);";
        shader.fragmentShader=shader.fragmentShader.replace("#include <color_fragment>",
          "#include <color_fragment>\nfloat facing=clamp(dot(normalize(vAlphaNormal),isOrthographic?vec3(0.,0.,1.):normalize(vAlphaView)),0.,1.);\nfloat rim=pow(1.-facing,2.6);\n"+code);
      };
      m.customProgramCacheKey=()=>halo?"alpha-rim-halo-v1":"alpha-rim-body-v1";
      m.needsUpdate=true;
    }
  });
  return seen.size;
}

/* Ring phase belongs to the actor clock, never the camera. The stored base
   color remains independent of body color and mood modulation is reversible. */
export function createRearRingDriver(root,meta){
  if(!meta?.rear_ring)return null;
  const ring=root.getObjectByName(meta.rear_ring.node);
  if(!ring?.material?.color)return null;
  const material=ring.material, base=material.color.clone(), opacity=material.opacity;
  const current={speed:.55,brightness:.8,saturation:1,hue:0}, hsl={};
  const profiles={
    neutral:[.55,.8,1,0],smile:[.65,.85,1,0],happy:[.95,1.1,1,.025],joy:[.95,1.1,1,.025],
    laugh:[1.4,1.2,1,.04],amusement:[1.4,1.2,1,.04],sad:[.18,.4,.48,-.035],grief:[.18,.4,.48,-.035],
    fear:[2.1,1.15,.85,-.085],surprised:[1.55,1.15,1,-.03],surprise:[1.55,1.15,1,-.03],
    anger:[2.4,1.25,1,.09],embarrassment:[.75,.78,.85,.055]};
  let phase=0;
  return {step(dt,mood,override){
    if(!Number.isFinite(dt)||dt<=0)return;
    const p=profiles[mood]||profiles.neutral;
    const bound=(v,lo,hi,f)=>Number.isFinite(v)?Math.min(hi,Math.max(lo,v)):f;
    const values=[bound(override?.swirl_speed,0,4,p[0]),bound(override?.brightness,0,1.5,p[1]),bound(override?.saturation,0,1.2,p[2]),bound(override?.hue_shift,-.2,.2,p[3])];
    const k=1-Math.exp(-3*dt);
    Object.keys(current).forEach((key,i)=>{current[key]+=(values[i]-current[key])*k;});
    phase=(phase+dt*current.speed)%(2*Math.PI);
    ring.rotation.z=-phase; // clockwise when facing local +Z
    base.getHSL(hsl);
    material.color.setHSL((hsl.h+current.hue+1)%1,Math.min(1,hsl.s*current.saturation),hsl.l);
    material.color.multiplyScalar(current.brightness);
    material.opacity=Math.min(.95,opacity*(.35+.65*current.brightness));
  }};
}
