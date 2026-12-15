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
  const parentQ=new THREE.Quaternion(),cameraQ=new THREE.Quaternion(),spin=new THREE.Quaternion(),axis=new THREE.Vector3(0,0,1);
  return {orient(camera){
    if(!camera||!ring.parent)return;
    ring.parent.getWorldQuaternion(parentQ);
    camera.getWorldQuaternion(cameraQ);
    spin.setFromAxisAngle(axis,-phase);
    ring.quaternion.copy(parentQ.invert()).multiply(cameraQ).multiply(spin);
  },step(dt,mood,override,activity=0){
    if(!Number.isFinite(dt)||dt<=0)return;
    const p=profiles[mood]||profiles.neutral;
    const bound=(v,lo,hi,f)=>Number.isFinite(v)?Math.min(hi,Math.max(lo,v)):f;
    const values=[bound(override?.swirl_speed,.08,4,p[0]),bound(override?.brightness,0,1.5,p[1]),bound(override?.saturation,0,1.2,p[2]),bound(override?.hue_shift,-.2,.2,p[3])];
    const k=1-Math.exp(-3*dt);
    Object.keys(current).forEach((key,i)=>{current[key]+=(values[i]-current[key])*k;});
    const motion=1+2.5*Math.max(0,Math.min(2,Number(activity)||0));
    phase=(phase+dt*current.speed*motion)%(2*Math.PI);
    ring.rotation.z=-phase; // clockwise when facing local +Z
    base.getHSL(hsl);
    material.color.setHSL((hsl.h+current.hue+1)%1,Math.min(1,hsl.s*current.saturation),hsl.l);
    material.color.multiplyScalar(current.brightness);
    material.opacity=Math.min(.95,opacity*(.35+.65*current.brightness));
  }};
}

/* Living energy: independent of locomotion, speech, gesture, and camera.
   All materials share a continuously advancing clock. The stroke silhouette
   stays attached to its morph; pressure travels through it instead of
   switching the entire face on and off. */
export function createLivingEnergyDriver(root,meta){
  if(meta?.kind!=="alpha-orb" || meta.material_family!=="translucent_energy")return null;
  const body=root.getObjectByName("EnergySphere");
  const threads=root.getObjectByName("EnergyThreads");
  const baseRadius=Math.max(.01,Number(meta.recipe?.diameter||24)*.0254/2/1.36);
  const clock={value:0},scale={value:1/baseRadius};
  const mode={ribbon:0,vortex:1,storm:2,orbit:3}[meta.recipe?.pattern]??0;
  const pattern={value:mode},seen=new Set();
  const names=new Set(["Flowing energy","Threads","Face filaments","Brow filaments","Glove energy","Rear ring energy"]);
  root.traverse(mesh=>{
    if(!mesh.isMesh)return;
    for(const material of [].concat(mesh.material||[])){
      if(!material?.isMeshBasicMaterial||!names.has(material.name)||seen.has(material))continue;
      seen.add(material);
      const isRing=material.name==="Rear ring energy";
      const isBody=material.name==="Flowing energy"||material.name==="Threads";
      const isFace=material.name==="Face filaments"||material.name==="Brow filaments";
      const prior=material.onBeforeCompile;
      const key=material.customProgramCacheKey();
      material.onBeforeCompile=function(shader,renderer){
        prior.call(this,shader,renderer);
        shader.uniforms.alphaLivingClock=clock;
        shader.uniforms.alphaLivingScale=scale;
        shader.uniforms.alphaLivingPattern=pattern;
        shader.vertexShader=shader.vertexShader.replace("#include <common>","#include <common>\nvarying vec3 vAlphaStroke; uniform float alphaLivingScale;");
        // Bind to the rest coordinates so expression morphs cannot cause texture swimming.
        shader.vertexShader=shader.vertexShader.replace("#include <begin_vertex>","#include <begin_vertex>\nvAlphaStroke=position*alphaLivingScale;");
        shader.fragmentShader=shader.fragmentShader.replace("#include <common>","#include <common>\nvarying vec3 vAlphaStroke; uniform float alphaLivingClock; uniform float alphaLivingPattern;");
        const pressure=isRing?
          "float a=atan(vAlphaStroke.y,vAlphaStroke.x); float q=length(vAlphaStroke.xy); float flow=sin(19.0*a+38.0*q+alphaLivingClock*3.0+1.1*sin(5.0*a));":
          isBody?
          "vec3 p=vAlphaStroke; float a=atan(p.x,p.z); float q=p.y+0.27*p.x+0.09*alphaLivingPattern*sin(3.0*a); float flow=sin(29.0*q+7.0*a-alphaLivingClock*2.4+1.4*sin(11.0*q+3.0*a));":
          "vec3 p=vAlphaStroke; float flow=sin(39.0*p.x+47.0*p.y+11.0*p.z-alphaLivingClock*3.5+1.5*sin(18.0*p.y));";
        const amount=isFace?".32":".43";
        shader.fragmentShader=shader.fragmentShader.replace("#include <color_fragment>","#include <color_fragment>\n"+pressure+"\nfloat grain=sin(dot(vAlphaStroke,vec3(113.0,157.0,73.0))+alphaLivingClock*5.1); diffuseColor.a *= 0.90+"+amount+"*flow+0.09*grain; diffuseColor.a=clamp(diffuseColor.a,0.0,0.95);");
      };
      if(material.name==="Face filaments"){
        // The eyes are filled ovals whose surface is flowing energy (the owner, 2026-12-15: "The surface
        // of them has to flow and move. It's an energy state thing."). Drawn in rest coordinates, so the
        // flow stays inside the eye through every expression and the speech shape.
        const sizes={oval:[.118,.186],round:[.145,.145],slim:[.084,.19]}[meta.recipe?.eyes]||[.118,.186];
        const eyeSize={value:new THREE.Vector2(sizes[0],sizes[1])};
        const living=material.onBeforeCompile;
        material.onBeforeCompile=function(shader,renderer){
          living.call(this,shader,renderer);
          shader.uniforms.alphaEyeSize=eyeSize;
          shader.fragmentShader=shader.fragmentShader.replace("uniform float alphaLivingPattern;","uniform float alphaLivingPattern; uniform vec2 alphaEyeSize;");
          shader.fragmentShader=shader.fragmentShader.replace("diffuseColor.a=clamp(diffuseColor.a,0.0,0.95);",
            "diffuseColor.a=clamp(diffuseColor.a,0.0,0.95);\n"+
            "vec2 eyeL=(vAlphaStroke.xy-vec2(-0.31,0.25))/alphaEyeSize, eyeR=(vAlphaStroke.xy-vec2(0.31,0.25))/alphaEyeSize;\n"+
            "vec2 eyeD=dot(eyeL,eyeL)<dot(eyeR,eyeR)?eyeL:eyeR; float eyeQ=length(eyeD);\n"+
            "if(eyeQ<1.08){\n"+
            "  float side=sign(vAlphaStroke.x); float t=alphaLivingClock; vec2 d=eyeD;\n"+
            "  float q=d.y*0.85+d.x*0.5*side+0.18*sin(2.3*d.x*side+1.7*d.y+t*0.9)+0.07*sin(7.0*d.y-t*1.6);\n"+
            "  float lines=pow(0.5+0.5*sin(32.0*q-t*3.2),7.0);\n"+
            "  float fine=0.45*pow(0.5+0.5*sin(61.0*q+9.0*d.x*side-t*4.6),12.0)*smoothstep(0.35,1.0,sin(11.0*d.y-4.0*d.x*side+t*3.1+2.0*sin(7.0*q)));\n"+
            "  float broken=smoothstep(-0.1,0.9,sin(5.0*d.x*side-3.0*d.y+t*2.3+2.0*sin(13.0*q)));\n"+
            "  float e=0.5+0.5*sin(3.0*eyeQ+2.0*q-t*1.7);\n"+
            "  diffuseColor.rgb=mix(diffuseColor.rgb*(0.72+0.38*e),vec3(1.0,0.96,0.70),clamp(0.75*lines*broken+fine,0.0,0.78));\n"+
            "  diffuseColor.a=mix(diffuseColor.a,0.90+0.08*e,1.0-smoothstep(0.90,1.0,eyeQ));\n"+
            "}");
        };
      }
      material.customProgramCacheKey=()=>key+"|alpha-living-v2|"+material.name;
      material.needsUpdate=true;
    }
  });
  let lastStamp=null,phase=0,threadPhase=0,output=0;
  return {step(dt,stamp,activity=0){
    if(!Number.isFinite(dt)||dt<=0||(Number.isFinite(stamp)&&stamp===lastStamp)){
      // A zero-delta camera render may have re-applied the native mixer pose.
      if(body)body.rotation.y=phase;
      if(threads)threads.rotation.y=-threadPhase;
      return false;
    }
    if(Number.isFinite(stamp))lastStamp=stamp;
    dt=Math.min(.1,dt);
    // Slow continuous circulation independent of the idle/walk animation mixer.
    output+=(Math.max(0,Math.min(2,Number(activity)||0))-output)*(1-Math.exp(-3*dt));
    const speed=.25+.75*output;
    phase=(phase+dt*[.26,.48,.63,.18][mode]*speed)%(Math.PI*2);
    threadPhase=(threadPhase+dt*[.26,.48,.63,.18][mode]*.7*speed)%(Math.PI*2);
    clock.value+=dt*speed;
    if(body)body.rotation.y=phase;
    if(threads)threads.rotation.y=-threadPhase;
    return true;
  },get time(){return clock.value}};
}
