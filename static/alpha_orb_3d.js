/* Alpha: genuine mesh-based energy orb, shared by Bella Faux Pas world.
   Three.js is the repository's offline vendor copy. No baked images. */
import * as THREE from "three";
const fallback=window.PubCastAlphaOrb;
const vertex=`
varying vec3 p; varying vec3 n; varying vec3 v;
void main(){p=position;vec4 mv=modelViewMatrix*vec4(position,1.);n=normalize(normalMatrix*normal);v=normalize(-mv.xyz);gl_Position=projectionMatrix*mv;}
`;
const fragment=`
precision highp float;
varying vec3 p;varying vec3 n;varying vec3 v;
uniform vec3 ink,halo;uniform float time,energy,pattern,eye,mouth,opening,brow,eyeShape,mouthSize,accessory;
float band(float d,float w){return exp(-pow(d/w,2.));}
float ell(vec2 q,vec2 r){return (length(q/r)-1.)*min(r.x,r.y);}
float stroke(float d){return .85*band(d,.012)+.27*band(d,.032)+.10*band(d,.060);}
float fil(float q,float k){return pow(.5+.5*sin(q),k);}
void main(){
 vec3 q=normalize(p);float z=clamp(dot(normalize(n),normalize(v)),0.,1.);float rim=pow(1.-z,3.0);
 float a=atan(q.z,q.x);float b=asin(clamp(q.y,-1.,1.));
 float twist=pattern<.5?.55:pattern<1.5?1.9:pattern<2.5?3.1:.14;
 float k=b+twist*.32*sin(a+b*1.3+time*.33);
 float f=fil(k*115.+3.*sin(a*5.+b*8.-time*.8)+1.5*sin(a*13.+b*19.),14.);
 f+=.45*fil(k*207.+4.*sin(a*3.-b*11.+time*.5),12.);
 f+=.22*fil((b+.28*sin(a*2.+time*.2))*88.+2.*sin(a*7.),8.);
 vec2 xy=vec2(q.x,-q.y);float face=0.;float x=abs(xy.x);float ex=x-.31;float ey=xy.y+.25;
 float ew=eyeShape<.5?.12:eyeShape<1.5?.145:.085;
 float eh=(eyeShape> .5 && eyeShape<1.5?.145:.19)*max(eye,.05);
 if(eye<.25){float u=ex/.13;face+=stroke(ey+.09*(1.-u*u))*(1.-smoothstep(.92,1.05,abs(u)));}
 else {float d=ell(vec2(ex,ey),vec2(ew,eh));face+=stroke(d);face+=step(d,0.)*(.34+.40*fil((ex-ey*.48)*185.+sin(ey*90.),8.));}
 if(abs(brow)>.15){float u=ex/.14;float curve=-.23-.036*(1.-u*u)+brow*.06*u;face+=.74*stroke(ey-curve)*(1.-smoothstep(.88,1.03,abs(u)));}
 float w=mouthSize<.5?.61:mouthSize<1.5?.42:.69;
 float u=xy.x/w;float arc=.18+mouth*.60*cos(u*1.5707963);
 if(opening>.45&&abs(mouth)<.15){face+=stroke(ell(xy-vec2(0.,.33),vec2(.10,.13)));}
 else {float mask=1.-smoothstep(.95,1.04,abs(u));face+=1.25*stroke(xy.y-arc)*mask;
 if(opening>.05)face+=stroke(xy.y-arc-opening*.35*cos(u*1.5707963))*mask;
 if(mouth>.3){float corner=ell(vec2(x-w,xy.y-.19),vec2(.075,.04));face+=.5*stroke(corner)*(1.-smoothstep(.19,.24,xy.y));}}
 if(accessory>.5&&accessory<1.5){for(int i=0;i<3;i++){float j=float(i);float t=ex-.07-j*.026;face+=stroke(ey+.12+j*.016+t*.9)*(1.-smoothstep(.045,.065,abs(t)));}}
 if(accessory>1.5&&accessory<2.5){face+=.85*stroke(ell(vec2(ex,ey),vec2(.19,.25)));face+=.7*stroke(ey+.025)*(1.-smoothstep(.10,.13,x));}
 if(accessory>2.5&&accessory<3.5){vec2 h=xy-vec2(.32,-.67);face+=stroke(ell(vec2(abs(h.x)-.11,h.y),vec2(.11,.075)));face+=stroke(length(h)-.045);}
 if(accessory>3.5){vec2 h=(xy-vec2(.49,-.63))*9.;h.y=-h.y;h.x=abs(h.x);float d=length(h-vec2(.35,.24))-.42;float d2=abs(h.x+h.y*.85-.55);face+=.7*stroke(min(abs(d),d2)*.11)*(1.-smoothstep(.7,.9,length(h)));}
 face*=smoothstep(0.,.10,q.z); // surface features exist on front hemisphere only
 float body=(.055+.23*f)*(.45+.55*z)+.38*rim;
 float intensity=body*(.6+.4*energy)+face*(.8+.2*energy);
 vec3 rgb=mix(ink,vec3(1.,.98,.85),clamp(face*.22+rim*.15,0.,.75))*intensity;
 gl_FragColor=vec4(rgb,clamp(.12+body*.53+face*.75,0.,1.));
}
`;
const haloFrag=`
precision highp float; varying vec3 p;varying vec3 n;varying vec3 v;uniform vec3 halo;uniform float time,energy;
void main(){float f=pow(1.-abs(dot(normalize(n),normalize(v))),5.);vec3 q=normalize(p);float a=atan(q.y,q.x);float threads=pow(.5+.5*sin(a*41.+sin(a*9.+time)*2.+q.z*16.),6.);float alpha=f*(.12+.30*threads)*(.6+.35*energy);gl_FragColor=vec4(halo*alpha,alpha);}
`;
const moods={smile:[1,.57,0,0],happy:[.2,.85,.27,0],laugh:[.08,.88,.63,0],surprised:[1.24,0,.65,0],neutral:[.83,0,0,0],sad:[.65,-.55,0,1],skeptical:[.43,-.1,0,-.7]};
function create(canvas,input={}){
 const renderer=new THREE.WebGLRenderer({canvas,alpha:true,antialias:true,premultipliedAlpha:false,preserveDrawingBuffer:true});
 renderer.setSize(640,640,false);renderer.setClearColor(0,0);
 const scene=new THREE.Scene(),camera=new THREE.OrthographicCamera(-1.45,1.45,1.45,-1.45,.1,20);camera.position.z=5;
 const group=new THREE.Group();scene.add(group);
 const geometry=new THREE.SphereGeometry(1,64,48);
 const uniforms={ink:{value:new THREE.Color()},halo:{value:new THREE.Color()},time:{value:0},energy:{value:1},pattern:{value:0},eye:{value:1},mouth:{value:.57},opening:{value:0},brow:{value:0},eyeShape:{value:0},mouthSize:{value:0},accessory:{value:0}};
 const material=new THREE.ShaderMaterial({vertexShader:vertex,fragmentShader:fragment,uniforms,transparent:true,depthWrite:true});
 const sphere=new THREE.Mesh(geometry,material);group.add(sphere);
 const auraMat=new THREE.ShaderMaterial({vertexShader:vertex,fragmentShader:haloFrag,uniforms,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,side:THREE.BackSide});
 for(const scale of [1.025,1.052,1.088]){const shell=new THREE.Mesh(geometry,auraMat);shell.scale.setScalar(scale);shell.renderOrder=2;group.add(shell);}
 let settings=fallback.normalize(input),angle=0,time=0,flow=0,float=0,expr=moods[settings.mood].slice();
 function update(patch){settings=fallback.normalize({...settings,...patch});}
 function frame(dt=0,want=angle){dt=Number.isFinite(dt)?Math.min(.1,Math.max(0,dt)):0;time+=dt;flow+=dt*settings.flow;float+=dt*settings.speed;
 want=Number.isFinite(want)?want:angle;angle+=Math.atan2(Math.sin(want-angle),Math.cos(want-angle))*(1-Math.exp(-9*dt));group.rotation.y=angle;group.position.y=Math.sin(float*1.9)*settings.height/222;
 const target=moods[settings.mood];for(let i=0;i<4;i++)expr[i]+=(target[i]-expr[i])*(1-Math.exp(-8*dt));
 const blink=1-.97*Math.pow(Math.sin(time*.62+1),24);uniforms.eye.value=expr[0]*blink;uniforms.mouth.value=expr[1];uniforms.opening.value=expr[2];uniforms.brow.value=expr[3];
 uniforms.ink.value.set(settings.color);uniforms.halo.value.set(settings.halo);uniforms.time.value=flow;uniforms.energy.value=settings.power;
 for(const [u,k] of [['pattern','pattern'],['eyeShape','eyes'],['mouthSize','mouthshape'],['accessory','accessory']])uniforms[u].value=fallback.choices[k].indexOf(settings[k]);
 renderer.render(scene,camera);
 }
 frame(0);
 return {canvas,update,frame,get look(){return {...settings}},kind:'webgl-mesh',geometry,stats:{meshes:4,bones:0,tris:geometry.index.count/3*4},dispose(){geometry.dispose();material.dispose();auraMat.dispose();renderer.dispose();}};
}
window.PubCastAlpha3D={create};
document.dispatchEvent(new Event('pubcast-alpha-3d-ready'));
