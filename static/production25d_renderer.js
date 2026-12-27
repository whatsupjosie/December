/* PubCast 2.5D scene compositor. Original procedural development sets, separable layers,
 * real stage-world camera crops, foreground occlusion, and existing PubCastGLB actors.
 * The resulting canvas pixels are the input to actual program recording.
 */
(function (root, factory) {
  const api=factory();
  if (typeof module==="object" && module.exports) module.exports=api;
  else root.PubCast25DRenderer=api;
})(typeof globalThis!=="undefined"?globalThis:this,function(){
"use strict";
const W=1280,H=720, TAU=Math.PI*2;
function rect(c,x,y,w,h,color){c.fillStyle=color;c.fillRect(x,y,w,h);}
function circle(c,x,y,r,color){c.fillStyle=color;c.beginPath();c.arc(x,y,r,0,TAU);c.fill();}
function text(c,s,x,y,size,color,align="center"){c.save();c.fillStyle=color;c.font="bold "+size+"px system-ui,sans-serif";c.textAlign=align;c.fillText(s,x,y);c.restore();}
function imageCover(ctx,img,dx,dy,dw,dh){
  if(!img||!img.complete||!img.naturalWidth)return false;
  const scale=Math.max(dw/img.naturalWidth,dh/img.naturalHeight);
  const sw=dw/scale,sh=dh/scale;
  ctx.drawImage(img,(img.naturalWidth-sw)/2,(img.naturalHeight-sh)/2,sw,sh,dx,dy,dw,dh);
  return true;
}
function drawBack(c,pkg,assets,shift){
 const [dark,mid,light]=pkg.theme;
 const g=c.createLinearGradient(0,0,W,H);g.addColorStop(0,dark);g.addColorStop(.67,mid);g.addColorStop(1,dark);
 c.fillStyle=g;c.fillRect(0,0,W,H);
 c.save();c.translate(shift*.17,0);
 if(!imageCover(c,assets.back,0,0,W,H)){
   rect(c,50,36,W-100,440,"#09101a55");
   for(let i=0;i<10;i++){rect(c,65+i*130,60,7,430,light+"44");}
   circle(c,640,280,330,light+"14");
   text(c,pkg.graphics,640,143,46,light);
   rect(c,115,178,1050,4,light+"88");
 }
 c.restore();
}
function drawMiddle(c,pkg,assets,shift){
 const [dark,mid,light]=pkg.theme;
 c.save();c.translate(shift*.48,0);
 if(!imageCover(c,assets.mid,0,0,W,H)){
  const floor=c.createLinearGradient(0,420,0,H);floor.addColorStop(0,dark);floor.addColorStop(1,"#090f1a");
  rect(c,0,452,W,268,floor);rect(c,0,455,W,4,light+"77");
  for(let i=0;i<7;i++){c.strokeStyle=light+"22";c.lineWidth=2;c.beginPath();c.moveTo(640,453);c.lineTo(i*240-80,720);c.stroke();}
  if(pkg.furnishings.includes("screen")){
    rect(c,900,199,255,175,"#080e18");rect(c,910,210,235,155,mid);
    text(c,"PRODUCTION",1027,290,24,"#f2f4f4");
  }
  if(pkg.furnishings.includes("curtain")){
    for(let i=0;i<12;i++) rect(c,i*111,80,62,365,mid+(i%2?"77":"44"));
  }
  if(pkg.furnishings.includes("scoreboard")){
    rect(c,445,180,390,170,"#0b1021");rect(c,456,191,368,148,mid);
    text(c,"SCOREBOARD",640,240,29,light);
  }
 }
 c.restore();
}
function drawFurniture(c,pkg,assets,shift){
 if(assets.front&&assets.front.complete&&assets.front.naturalWidth){
  c.save();c.translate(shift*.95,0);imageCover(c,assets.front,0,0,W,H);c.restore();return;
 }
 const [dark,mid,light]=pkg.theme;
 c.save();c.translate(shift*.82,0);
 if(pkg.furnishings.includes("desk")){
   rect(c,320,580,640,111,dark);rect(c,308,570,662,17,light);rect(c,370,603,540,8,mid);
 }
 if(pkg.furnishings.includes("panel")){
   rect(c,160,590,960,100,dark);rect(c,155,579,970,17,light);
 }
 if(pkg.furnishings.includes("podiums")){
   for(const x of [235,595,955]){rect(c,x,589,108,135,dark);rect(c,x-8,578,124,17,light);}
 }
 if(pkg.furnishings.includes("sofa")){
   rect(c,760,618,270,65,dark);rect(c,745,581,299,54,mid);rect(c,755,630,285,12,light+"55");
 }
 if(pkg.furnishings.includes("chairs")){
   rect(c,735,650,85,48,dark);rect(c,735,588,85,74,mid);
 }
 if(pkg.furnishings.includes("risers")){
   rect(c,195,658,890,45,dark);rect(c,190,653,900,8,light);
 }
 c.restore();
}
function drawOverlay(c,pkg,state){
 if(state?.lowerThird){
   rect(c,42,580,775,100,"#0b172add");rect(c,42,580,9,100,pkg.theme[2]);
   text(c,pkg.graphics,72,619,22,pkg.theme[2],"left");
   c.save();c.beginPath();c.rect(72,630,727,42);c.clip();
   c.font="bold 27px system-ui,sans-serif";let label=String(state.lowerText||"");
   while(label.length&&c.measureText(label).width>727)label=label.slice(0,-1);
   if(label!==String(state.lowerText||"")){while(label.length&&c.measureText(label+"…").width>727)label=label.slice(0,-1);label+="…";}
   text(c,label,72,660,27,"#f8faff","left");c.restore();
 }
 if(pkg.id==="game"){
   rect(c,1002,27,240,92,"#101827e8");
   text(c,"PLAYER 1   "+(state?.scores?.[0]||0),1121,65,20,"#fff");
   text(c,"PLAYER 2   "+(state?.scores?.[1]||0),1121,96,20,"#fff");
 }
 if(state?.blackout)rect(c,0,0,W,H,"#000000");
}
const voxelGeometry = new WeakMap();
const voxelFaces = [
 {normal:[0,1,0], shade:1, corners:[[0,1,0],[0,1,1],[1,1,1],[1,1,0]]},
 {normal:[1,0,0], shade:.72, corners:[[1,0,0],[1,1,0],[1,1,1],[1,0,1]]},
 {normal:[-1,0,0], shade:.72, corners:[[0,0,0],[0,0,1],[0,1,1],[0,1,0]]},
 {normal:[0,0,1], shade:.86, corners:[[0,0,1],[1,0,1],[1,1,1],[0,1,1]]},
 {normal:[0,0,-1], shade:.86, corners:[[0,0,0],[0,1,0],[1,1,0],[1,0,0]]},
];

function projectVoxelProp(prop) {
 const radians=prop.angle*Math.PI/180, cos=Math.cos(radians), sin=Math.sin(radians);
 const rotate=(x,z)=>[x*cos-z*sin,x*sin+z*cos];
 const minY=Math.min(...prop.blocks.map(block=>block.y));
 const occupied=new Set(prop.blocks.map(({x,y,z})=>[x,y,z].join(",")));
 const faces=[],surfaces=new Map();
 let minX=Infinity,maxX=-Infinity,minScreenY=Infinity,maxY=-Infinity;
 for(const block of prop.blocks){
  for(const face of voxelFaces){
   const [nx,ny,nz]=face.normal,[viewX,viewZ]=rotate(nx,nz);
   if(!ny&&viewX+viewZ<=1e-7)continue;
   if(occupied.has([block.x+nx,block.y+ny,block.z+nz].join(",")))continue;
   let distance=0;
   const points=face.corners.map(([dx,dy,dz])=>{
    const [x,z]=rotate(block.x+dx,block.z+dz);
    const px=x-z,py=(x+z)*.45-(block.y+dy-minY);
    minX=Math.min(minX,px);maxX=Math.max(maxX,px);maxY=Math.max(maxY,py);minScreenY=Math.min(minScreenY,py);
    distance+=x+z+(block.y+dy)*.9;
    return [px,py];
   });
   if(ny===1){
     const plane=surfaces.get(block.y)||{count:0,x:0,y:0};
     for(const [x,y] of points){plane.x+=x;plane.y+=y;plane.count++;}
     surfaces.set(block.y,plane);
   }
   const source=/^#[0-9a-f]{6}$/i.test(block.color)?block.color:"#8a7f72";
   const rgb=[1,3,5].map(i=>Math.round(parseInt(source.slice(i,i+2),16)*face.shade));
   faces.push({points,distance,color:`rgb(${rgb.join(",")})`});
  }
 }
 faces.sort((a,b)=>a.distance-b.distance);
 // The broadest exposed horizontal layer supports the pelvis. Narrow
 // raised trim and the back of a chair should not lift the sitter.
 const [[,plane]]=[...surfaces].sort(([a,u],[b,v])=>v.count-u.count||b-a);
 return {faces,seatX:plane.x/plane.count,seatY:plane.y/plane.count,center:(minX+maxX)/2,bottom:maxY,top:minScreenY,width:maxX-minX};
}

function drawVoxelProp(ctx,prop,shift,attachment){
 if(!prop?.blocks?.length)return;
 let model=voxelGeometry.get(prop);
 if(!model){model=projectVoxelProp(prop);voxelGeometry.set(prop,model);}
 if(!model.width)return;
 ctx.save();
 ctx.translate(attachment?.x??(prop.x*W-shift*.65),attachment?.y??(prop.y*H));
 const scale=prop.size*W/model.width;
 const w=attachment?.seatWeight||0;
 const pivotX=model.center+(model.seatX-model.center)*w;
 const pivotY=attachment?.center?(model.top+model.bottom)/2:model.bottom+(model.seatY-model.bottom)*w;
 ctx.scale(scale,scale);ctx.translate(-pivotX,-pivotY);
 for(const face of model.faces){
  ctx.beginPath();
  ctx.moveTo(...face.points[0]);
  for(const point of face.points.slice(1))ctx.lineTo(...point);
  ctx.closePath();ctx.fillStyle=face.color;ctx.fill();
 }
 ctx.restore();
}

// renderScale draws the same 1280x720 picture at more pixels (2 gives 2560x1440): every shape, line and letter is
// drawn at that size, not stretched afterwards. The canvases passed in must be W*scale by H*scale. Left out, or 1,
// the drawing calls are exactly the ones the live studio has always made.
// Above 1, renderCamera also draws a closer camera straight at its crop, so a close-up keeps the full detail of the
// bigger picture instead of enlarging a part of it. The picture lands in the same place either way.
function scaleOf(state){const k=Number(state&&state.renderScale);return Number.isFinite(k)&&k>0?k:1;}
function renderWorld(c,pkg,state,shot,dt){
 const k=scaleOf(state);
 paintWorld(c,pkg,state,shot,dt,k,0,0,1);
}
// The world drawn with world point (x,y) at device pixel ((x-x0)*s, (y-y0)*s); zoom is how much closer than the whole
// picture that is, so the 3D actors are rendered at the pixels they will really cover.
function attachmentContact(state){
 const prop=state.voxelProp;
 if(!prop?.attachment_performer_id)return null;
 const actor=state.performers?.find(p=>p.id===prop.attachment_performer_id);
 if(!actor||!state.avatarBridge?.has?.(actor.id))return null;
 if(prop.attachment_pose?.endsWith("_hand")&&!state.avatarBridge.hasStudioJoint?.(actor.id,prop.attachment_pose))return null;
 const pos=actor.position||[.5,.82];
 const dx=(pos[0]-prop.x)*W,dy=(pos[1]-prop.y)*H/.35;
 if(Math.hypot(dx,dy)>prop.size*W/2)return null;
 return {prop_id:prop.prop_id,performer:actor.id,seatRequested:prop.attachment_pose==="seat"&&!actor.moving};
}
function paintWorld(c,pkg,state,shot,dt,s,x0,y0,zoom){
 c.setTransform(s,0,0,s,0-x0*s,0-y0*s);c.clearRect(0,0,W,H);
 const shift=(shot.center[0]-.5)*100;
 const assets=state.assets||{};
 drawBack(c,pkg,assets,shift);
 drawMiddle(c,pkg,assets,shift);
 const prop=state.voxelProp;
 if(!prop?.attachment_performer_id)drawVoxelProp(c,prop,shift);
 const glb=state.avatarBridge,contact=attachmentContact(state);
 for(const p of state.performers||[]){
    const pos=p.position||[.5,.82];
    const height=220+(pos[1]-.8)*115;
    // Stage projection only: the response remains SI metres in the recorded
    // frame. A displayed adult spans 1.75 m; floor depth is foreshortened .35.
    // Rendering another camera never integrates the response a second time.
    const metresToPixels=height/1.75,body=p.response?.body_offset_m||[0,0,0];
    const x=pos[0]*W+(Number.isFinite(body[0])?body[0]:0)*metresToPixels;
    const y=pos[1]*H+(Number.isFinite(body[2])?body[2]:0)*metresToPixels*.35;
    if(!glb?.has?.(p.id)) continue; // no fake sprite fallback
    const attached=contact?.performer===p.id;
    const seated=attached&&contact.seatRequested;
    const hand=attached&&prop.attachment_pose?.endsWith("_hand");
    const contactJoint=hand?prop.attachment_pose:seated&&glb.hasStudioJoint?.(p.id,"seat")?"seat":null;
    const drawContact=point=>{
      if(hand){
        if(point)drawVoxelProp(c,prop,shift,{...point,center:true});
        return;
      }
      const surface=y-(prop.attachment_height_m??0)*metresToPixels;
      // Keep the measured height as the starting surface. Blend toward the
      // pelvis as Sit_Idle takes over, allowing for soft tissue below the joint.
      const w=point?.weight||0;
      drawVoxelProp(c,prop,shift,{seatWeight:w,x:w?x+(point.x-x)*w:x,
        y:w?surface+(point.y+.09*metresToPixels-surface)*w:surface});
    };
    if(attached&&!contactJoint)drawContact(null);
    try{if(glb.draw(c,p.id,x,y,height,{vx:p.vx||0,vy:p.vy||0,moving:!!p.moving,dt:dt||0,pxScale:(state.pixelScale||1)*zoom,
      response:p.response,recordedPlayback:state.recordedPlayback===true,seated,contactJoint,drawContact,gripWidth:hand?prop.size*W:0,cacheFrame:true,reuseFrame:state.reuseActorFrame===true,frameStamp:state.actorFrameStamp})===false)
        throw Error("renderer declined the actor frame");}
    catch(e){if(!state.avatarError)state.avatarError="3D actor render failed ("+p.id+"): "+e.message;}
 }
 drawFurniture(c,pkg,assets,shift);
}
function renderCamera(c,pkg,shot,state,world,dt){
 const source=PubShot(shot),k=scaleOf(state);
 if(k===1){
  renderWorld(world.getContext("2d"),pkg,state,shot,dt);
  c.save();c.setTransform(1,0,0,1,0,0);c.clearRect(0,0,W,H);
  c.drawImage(world,source.x,source.y,source.w,source.h,0,0,W,H);
 }else{
  // The world canvas holds exactly this camera's crop, at the output's pixels, and is copied across one to one.
  const zoom=W/source.w,wc=world.getContext("2d");
  wc.setTransform(1,0,0,1,0,0);wc.clearRect(0,0,world.width,world.height);
  paintWorld(wc,pkg,state,shot,dt,k*zoom,source.x,source.y,zoom);
  c.save();c.setTransform(k,0,0,k,0,0);c.clearRect(0,0,W,H);
  c.drawImage(world,0,0,W*k,H*k,0,0,W,H);
 }
 drawOverlay(c,pkg,state);c.restore();
}
function PubShot(s){
 const w=W/s.zoom,h=H/s.zoom;return {x:Math.max(0,Math.min(W-w,s.center[0]*W-w/2)),y:Math.max(0,Math.min(H-h,s.center[1]*H-h/2)),w,h};
}
return {W,H,renderWorld,renderCamera,attachmentContact,viewport:PubShot};
});
