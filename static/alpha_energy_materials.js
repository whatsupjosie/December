/* One shared look enhancement for Foundry, world and production GLB renderers.
   The GLB remains portable; this material hook adds view-dependent rim shading
   to the actual sphere and halo meshes, never to gloves or the face. */
import * as THREE from "three";
export function applyAlphaEnergyLook(root,meta){
  if(meta?.kind!=="alpha-orb" || meta.version!==1)return 0;
  const seen=new Set();
  root.traverse(mesh=>{
    if(!mesh.isMesh)return;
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
