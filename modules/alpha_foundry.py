"""Alpha Foundry: portable, procedural, animated glTF 2.0 avatars.
No image service, external assets, or browser WebGL required to forge.
"""
from __future__ import annotations
import colorsys
import io
import json
import math
import re
import struct
import numpy as np
from PIL import Image

MOODS = ("smile", "happy", "laugh", "surprised", "neutral", "sad")
DEFAULT = dict(name="Alpha", color="#ffce21", halo="#b6cd22", pattern="ribbon",
               eyes="oval", mouth="classic", accessory="none", mood="smile",
               diameter=24, hover=42, float_speed=.65, travel=1, energy=1)
def recipe(value):
    if not isinstance(value, dict):
        raise ValueError("Alpha settings must be an object")
    d = dict(DEFAULT)
    for k in d:
        if k in value:
            d[k] = value[k]
    if not isinstance(d["name"], str) or not d["name"].strip():
        raise ValueError("Name is required")
    d["name"] = d["name"].strip()[:80]
    if "color" in value and "halo" not in value and isinstance(d["color"],str) and re.fullmatch(r"#[0-9a-fA-F]{6}",d["color"]):
        h,s,v=colorsys.rgb_to_hsv(*rgb(d["color"]))
        d["halo"]="#"+"".join(f"{round(c*255):02x}" for c in colorsys.hsv_to_rgb((h+.5)%1,max(.55,s),max(.75,v)))
    for k in ("color", "halo"):
        if not isinstance(d[k], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", d[k]):
            raise ValueError(k + " must be a hex color")
    for k, options in dict(pattern=("ribbon","vortex","storm","orbit"), eyes=("oval","round","slim"),
                           mouth=("classic","small","wide"), accessory=("none","lashes","glasses","bow"),
                           mood=MOODS).items():
        if d[k] not in options:
            raise ValueError("Invalid " + k)
    for k, lo, hi in (("diameter",12,36),("hover",20,60),("float_speed",0,2),("travel",.3,2),("energy",0,2)):
        v = d[k]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo <= v <= hi:
            raise ValueError(k+" out of range")
        d[k] = float(v)
    if d["hover"] < d["diameter"]/2:
        raise ValueError("Hover center must be above the orb radius")
    return d

def rgb(h):
    return np.array([int(h[i:i+2],16)/255 for i in (1,3,5)])
def neon(c):
    """The same hue, pushed to full brightness and a little more saturation: a neon version of the colour."""
    h,sat,v=colorsys.rgb_to_hsv(*c)
    return colorsys.hsv_to_rgb(h,min(1.,sat*1.08+.04),1.)

def png(a):
    f=io.BytesIO()
    Image.fromarray(np.uint8(np.clip(a,0,1)*255)).save(f,format="PNG")
    return f.getvalue()

def energy_texture(d, halo=False):
    # Latitude-longitude samples represent points on the actual spherical surface.
    u,v=np.meshgrid(np.linspace(-np.pi,np.pi,1024),np.linspace(0,np.pi,512))
    x,y,z=np.sin(v)*np.sin(u),np.cos(v),np.sin(v)*np.cos(u)
    tilt={"ribbon":.58,"vortex":1.55,"storm":2.45,"orbit":.12}[d["pattern"]]
    q=y*np.cos(.55)+x*np.sin(.55)+.14*tilt*np.sin(u*2+v*3)*np.sin(v)
    # Nonuniform drifting strokes and pencil-grain pressure, rather than
    # uniform sinusoidal stripes. Deterministic so preview/export agree.
    rng=np.random.default_rng(109)
    a=np.zeros_like(q)
    for i in range(34):
        phase=(q*rng.uniform(45,155)+np.sin(u*(2+i%4)+v*(5+i%3)+i)*rng.uniform(.4,2.2)
               +.8*np.sin(u*9+v*11+i*.7))
        mask=(.5+.5*np.sin(u*(2+i%5)+v*(3+i%4)+i))**2
        grain=.25+.75*(.5+.5*np.sin(u*177+v*189+i))**.7
        a+=np.power(.5+.5*np.sin(phase),rng.uniform(13,35))*mask*grain*rng.uniform(.05,.19)
    a=np.clip(a,0,1)
    c=rgb(d["halo"] if halo else d["color"])
    if halo:
        # A transparent shell, not a billboard ring.
        return png(np.dstack((np.broadcast_to(c,(512,1024,3)),.16+.76*a)))
    # Brighter and more electric (owner, 2026-12-15): denser energy burns toward white, like neon.
    lum=np.clip(.22+2.4*a*(.65+.30*d["energy"]),0,1)
    col=np.clip(lum[...,None]*np.asarray(neon(c))+(.75*a*a)[...,None],0,1)
    return png(np.dstack((col,np.clip(.06+1.9*a,0,.92))))

class Builder:
    def __init__(self):
        self.bin=bytearray()
        self.doc=dict(asset={"version":"2.0","generator":"PubCast Alpha Foundry"},scene=0,
                      scenes=[{"nodes":[]}],nodes=[],meshes=[],materials=[],accessors=[],bufferViews=[],
                      images=[],textures=[],samplers=[{"wrapS":10497,"wrapT":33071}])
    def view(self,data,target=None):
        while len(self.bin)%4:self.bin.append(0)
        i=len(self.doc["bufferViews"]); v=dict(buffer=0,byteOffset=len(self.bin),byteLength=len(data))
        if target:v["target"]=target
        self.doc["bufferViews"].append(v);self.bin.extend(data);return i
    def acc(self,a,kind,indices=False,bounds=False):
        a=np.asarray(a,dtype="<u4" if indices else "<f4")
        v=self.view(a.tobytes(),34963 if indices else None)
        q=dict(bufferView=v,componentType=5125 if indices else 5126,count=len(a),type=kind)
        if bounds:q.update(min=np.atleast_1d(a.min(axis=0)).tolist(),max=np.atleast_1d(a.max(axis=0)).tolist())
        i=len(self.doc["accessors"]);self.doc["accessors"].append(q);return i
    def tex(self,data):
        i=len(self.doc["images"]);self.doc["images"].append(dict(bufferView=self.view(data),mimeType="image/png"))
        self.doc["textures"].append(dict(source=i,sampler=0));return i
    def mat(self,name,color=(1,1,1,1),tex=None,alpha=False):
        m=dict(name=name,pbrMetallicRoughness=dict(baseColorFactor=list(color),metallicFactor=0,roughnessFactor=1),
               extensions={"KHR_materials_unlit":{}},doubleSided=alpha)
        if tex is not None:m["pbrMetallicRoughness"]["baseColorTexture"]={"index":tex}
        if alpha:m["alphaMode"]="BLEND"
        self.doc["extensionsUsed"]=["KHR_materials_unlit"]
        i=len(self.doc["materials"]);self.doc["materials"].append(m);return i
    def mesh(self,name,p,idx,mat,uv=None,colors=None,targets=None,mode=4):
        attrs={"POSITION":self.acc(p,"VEC3",bounds=True)}
        if uv is not None:attrs["TEXCOORD_0"]=self.acc(uv,"VEC2")
        if colors is not None:attrs["COLOR_0"]=self.acc(colors,"VEC4")
        prim=dict(attributes=attrs,indices=self.acc(idx,"SCALAR",indices=True),material=mat,mode=mode)
        mesh=dict(name=name,primitives=[prim])
        if targets:
            prim["targets"]=[{"POSITION":self.acc(delta,"VEC3",bounds=True)} for delta in targets]
            mesh["weights"]=[0.0]*len(targets)
            mesh["extras"]={"targetNames":list(MOODS[1:])+["vis_open_ah"]}
        i=len(self.doc["meshes"]);self.doc["meshes"].append(mesh)
        j=len(self.doc["nodes"]);self.doc["nodes"].append(dict(name=name,mesh=i))
        return j
    def finish(self):
        while len(self.bin)%4:self.bin.append(0)
        self.doc["buffers"]=[{"byteLength":len(self.bin)}]
        j=json.dumps(self.doc,separators=(",",":"),allow_nan=False).encode()
        j+=b" "*((-len(j))%4)
        return struct.pack("<III",0x46546c67,2,28+len(j)+len(self.bin))+struct.pack("<II",len(j),0x4e4f534a)+j+struct.pack("<II",len(self.bin),0x004e4942)+self.bin

def sphere(r,ny=48,nx=96):
    v,u=np.meshgrid(np.linspace(0,np.pi,ny+1),np.linspace(-np.pi,np.pi,nx+1),indexing="ij")
    p=np.stack((np.sin(v)*np.sin(u),np.cos(v),np.sin(v)*np.cos(u)),axis=-1).reshape(-1,3)*r
    uv=np.stack(((u+np.pi)/(2*np.pi),v/np.pi),axis=-1).reshape(-1,2)
    ix=[]
    for y in range(ny):
        for x in range(nx):
            a=y*(nx+1)+x;b=a+nx+1
            ix.extend((a,b,a+1,a+1,b,b+1))
    return p,uv,ix

def surface(x,y):
    return (x,y,math.sqrt(max(.004,1-x*x-y*y))*1.004+.006)

def face(d,mood):
    """Real tapering, interrupted pencil strokes mapped to the sphere.
    Stroke topology is invariant across expressions, including the speech morph.
    The eyes are solid filled ovals with no pupil, iris or inner marks (owner, 2026-12-15).
    """
    p=[];ix=[];c=[]
    tint=neon(rgb(d["color"]))
    # glTF vertex colours are linear light: convert, or a solid fill shows washed-out instead of neon.
    # Halfway to linear: saturated neon that still sits with the face's strokes instead of turning orange.
    eye_tint=tuple(float(.5*v+.5*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)) for v in tint)
    rng=np.random.default_rng(372)
    def stroke(fn,opacity=.75,width=.004,steps=64):
        start=len(p)
        phase=rng.uniform(0,math.tau)
        for j in range(steps+1):
            u=j/steps
            x,y=fn(u)
            x+=.0018*math.sin(u*39+phase)+.0011*math.sin(u*91+phase)
            y+=.0021*math.sin(u*47+phase)+.0013*math.sin(u*103+phase)
            dx,dy=fn(min(1,u+.001));ax,ay=fn(max(0,u-.001))
            vx,vy=dx-ax,dy-ay
            norm=max(1e-8,math.hypot(vx,vy))
            envelope=.12+.88*math.sin(math.pi*u)**.35
            grain=.22+.78*(.5+.5*math.sin(u*223+phase+.8*math.sin(u*79)))**.7
            w=width*envelope*(.6+.4*grain)
            for edge in (-1,1):
                p.append(surface(x-edge*vy/norm*w,y+edge*vx/norm*w))
                c.append((*tint,float(opacity*envelope*grain)))
        for j in range(steps):
            k=start+j*2;ix.extend((k,k+1,k+2,k+1,k+3,k+2))
    ew,eh={"oval":(.118,.186),"round":(.145,.145),"slim":(.084,.19)}[d["eyes"]]
    for sign in (-1,1):
        def eye(x,y):
            if mood in ("happy","laugh"):
                y=y*.17+.075*(1-(x/ew)**2)
            elif mood=="surprised":y*=1.18
            elif mood=="sad":y=y*.72+sign*x*.22
            elif mood=="neutral":y*=.85
            return sign*.31+x,.25+y
        # A solid, filled oval: no pupil, iris or inner marks (the owner, 2026-12-15: "No pupil",
        # "filled in dots, well, ovals"). A fixed polar grid, so every expression and the speech
        # morph keep the same vertices; a thin outer band fades out so the edge glows.
        rings,segments=10,64
        centre=len(p)
        p.append(surface(*eye(0.,0.)));c.append((*eye_tint,1.))
        for r in range(1,rings+1):
            q=r/rings*1.06
            fade=1. if q<=.94 else max(0.,(1.06-q)/.12)
            for k in range(segments):
                a=math.tau*k/segments
                p.append(surface(*eye(ew*q*math.cos(a),eh*q*math.sin(a))))
                c.append((*eye_tint,float(fade)))
        for k in range(segments):
            k2=(k+1)%segments
            ix.extend((centre,centre+1+k,centre+1+k2))
        for r in range(1,rings):
            a0=centre+1+(r-1)*segments;a1=centre+1+r*segments
            for k in range(segments):
                k2=(k+1)%segments
                ix.extend((a0+k,a1+k,a1+k2,a0+k,a1+k2,a0+k2))
    w={"classic":.59,"small":.43,"wide":.67}[d["mouth"]]
    for lower in (False,True):
        for k in range(16):
            offset=rng.uniform(-.027,.027)
            start=rng.uniform(0,.055);end=rng.uniform(.945,1)
            phase=rng.uniform(0,math.tau)
            def mouth(u):
                u=start+(end-start)*u
                x=w*(2*u-1);arc=math.sin(math.pi*u)
                if mood=="surprised":
                    x=.11*(2*u-1);y=-.31+(-1 if lower else 1)*.13*arc
                elif mood=="sad":y=-.37+.20*arc
                elif mood=="neutral":y=-.29+.025*arc;x*=.65
                else:
                    y=-.15-.31*arc
                    if mood=="happy":y+=(-.105 if lower else .045)*arc
                    elif mood=="laugh":y+=(-.25 if lower else .055)*arc
                    elif mood=="vis_open_ah":y+=(-.15 if lower else .035)*arc
                return x,y+offset*(.3+.7*arc)+.005*math.sin(u*17+phase)
            stroke(mouth,rng.uniform(.62,1.),rng.uniform(.0026,.0058),96)
    # Raised, hand-sketched smile corners; collapse into other expressions.
    for sign in (-1,1):
        for k in range(6):
            delta=rng.uniform(-.012,.012)
            def corner(u):
                if mood in ("sad","neutral","surprised"):
                    x=w*(.65 if mood=="neutral" else 1)
                    if mood=="surprised":x=.11
                    return sign*x,-.31 if mood=="surprised" else (-.29 if mood=="neutral" else -.37)
                a=(u-.5)*math.pi
                return sign*(w+.08*math.sin(a)), -.15+.045*math.cos(a)+delta
            stroke(corner,.85,.0036,30)
    return np.array(p),ix,np.array(c)

def accessory(d):
    paths=[];gold=rgb(d["color"])
    if d["accessory"]=="glasses":
        for s in (-1,1):
            t=np.linspace(0,2*np.pi,80);paths.append([(s*.31+.19*np.cos(a),.25+.25*np.sin(a)) for a in t])
        paths.append([(-.12,.26),(0,.3),(.12,.26)])
    if d["accessory"]=="lashes":
        for s in (-1,1):
            for i in range(3):
                paths.append([(s*(.38+i*.027),.37-i*.025),(s*(.45+i*.027),.46-i*.018)])
    if d["accessory"]=="bow":
        for s in (-1,1):
            t=np.linspace(0,2*np.pi,60);paths.append([(.30+s*.14*(1-np.cos(a)),.66+.075*np.sin(a)) for a in t])
        t=np.linspace(0,2*np.pi,40);paths.append([(.30+.04*np.cos(a),.66+.04*np.sin(a)) for a in t])
    p=[];ix=[]
    for path in paths:
        start=len(p)
        for x,y in path:p.extend((surface(x,y-.009),surface(x,y+.009)))
        for i in range(len(path)-1):
            a=start+2*i;ix.extend((a,a+1,a+2,a+1,a+3,a+2))
    return np.array(p),ix

def forge(value):
    d=recipe(value);b=Builder()
    # Canonical diameter is the overall resting height, including the vertical ring.
    radius=d["diameter"]*.0254/2/1.36
    p,uv,ix=sphere(1)
    body=b.mesh("EnergySphere",p*radius,ix,b.mat("Flowing energy",tex=b.tex(energy_texture(d)),alpha=True),uv=uv)
    children=[body]
    # Local +Z is the face; the ring is in XY, behind the entire sphere.
    # Real narrow ribbons, not spherical shells or an overhead halo.
    rng_ring=np.random.default_rng(293)
    rp=[];ri=[];rc=[]
    # Unequal arcs, overlapping retraces, varied widths and broken pressure.
    # The brightest marks cluster irregularly rather than drawing a perfect band.
    for i in range(94):
        begin=rng_ring.uniform(0,math.tau)
        length=rng_ring.uniform(1.45,7.25)
        t=np.linspace(begin,begin+length,193)
        u=np.linspace(0,1,len(t))
        phase=rng_ring.uniform(0,math.tau)
        r=1.255+rng_ring.uniform(-.085,.075)+.024*np.sin(t*3+phase)+.015*np.sin(7*t+i)+.006*np.sin(17*t+phase)
        r=np.clip(r,1.10,1.356)
        width=rng_ring.uniform(.0018,.005)
        pressure=(.12+.88*np.sin(np.pi*u)**.4)*(.24+.76*(.5+.5*np.sin(t*37+phase+.7*np.sin(t*19)))**.65)
        start=len(rp)
        for j,angle in enumerate(t):
            alpha=float(pressure[j]*rng_ring.uniform(.16,.42))   # faint wisps inside the aura
            for side in (-1,1):
                rr=min(1.36,r[j]+side*width*pressure[j])
                rp.append((rr*math.cos(angle),rr*math.sin(angle),-1.08+.022*math.sin(angle*4+i)))
                rc.append((1.,1.,1.,alpha))
        for j in range(len(t)-1):
            k=start+2*j;ri.extend((k,k+1,k+2,k+1,k+3,k+2))
    # Four short broken wisps establish canonical extrema, not a closed outline.
    for a in (0,math.pi/2,math.pi,3*math.pi/2):
        t=np.linspace(a-.15,a+.15,41);start=len(rp)
        for j,angle in enumerate(t):
            for r in (1.355,1.36):
                rp.append((r*math.cos(angle),r*math.sin(angle),-1.08))
                rc.append((1.,1.,1.,float(.08*math.sin(math.pi*j/40))))
        for j in range(len(t)-1):
            k=start+2*j;ri.extend((k,k+1,k+2,k+1,k+3,k+2))
    # The aura (owner, 2026-12-15: "The halo needs to be a little more glowy"; then "[the rear ring] should be
    # fainter ... I think of it as an aura"): one smooth glow from the sphere's edge out to the ring's outer limit,
    # strongest a little way out and fading to nothing at both edges, uneven around the circle so its turning
    # shows. Same mesh and material as the wisps, so it turns and pulses with them.
    radii=np.linspace(1.0,1.36,13)
    profile=np.clip(np.sin(np.pi*(radii-1.0)/.36),0,1)**1.6*np.exp(-((radii-1.17)/.16)**2)   # clip: sin(pi) is a hair below 0
    profile/=profile.max()
    n=361;t=np.linspace(0,math.tau,n);start=len(rp)
    for j,angle in enumerate(t):
        k=.30*(.55+.45*(.5+.5*math.sin(angle*2+.7))*(.7+.3*math.sin(angle*5+1.9)))
        for r,w in zip(radii,profile):
            rp.append((r*math.cos(angle),r*math.sin(angle),-1.09))
            rc.append((1.,1.,1.,float(k*w)))
    rows=len(radii)
    for j in range(n-1):
        for row in range(rows-1):
            a0=start+j*rows+row;b0=a0+rows
            ri.extend((a0,a0+1,b0,a0+1,b0+1,b0))
    ring=b.mesh("RearEnergyRing",np.array(rp)*radius,ri,b.mat("Rear ring energy",(*neon(rgb(d["halo"])),.8),alpha=True),colors=rc)
    # Pivot is in the ring plane: rotate around local Z without changing offset.
    children.append(ring)
    # Hand-drawn surface flow: real curved ribbon strokes of varying lengths,
    # pressure and thickness. Each follows the sphere, not a flat face plane.
    rng=np.random.default_rng(71);p=[];ix=[];colors=[]
    tint=neon(rgb(d["color"]))
    for i in range(104):
        begin=rng.uniform(0,math.tau);length=rng.uniform(.7,5.5)
        t=np.linspace(begin,begin+length,129);u=np.linspace(0,1,len(t))
        yaw=rng.uniform(-.9,.9);tilt=rng.uniform(-.5,.5)
        base_lat=rng.uniform(-1.40,1.40)
        lat=base_lat+.055*np.sin(t*3+i)+.018*np.sin(t*11+i*.8)
        radius_local=1.003+rng.uniform(0,.04)+.008*np.sin(t*5+i)
        pressure=(.08+.92*np.sin(np.pi*u)**.4)*(.22+.78*(.5+.5*np.sin(t*45+i))**.55)
        width=rng.uniform(.0018,.0045)
        start=len(p)
        for j,angle in enumerate(t):
            for edge in (-1,1):
                l=lat[j]+edge*width*pressure[j]
                q=np.array([math.cos(l)*math.cos(angle),math.sin(l),math.cos(l)*math.sin(angle)])
                # Tilt the flow diagonally, with small per-strand variation.
                rot=.59+tilt
                x,y=q[0]*math.cos(rot)-q[1]*math.sin(rot),q[0]*math.sin(rot)+q[1]*math.cos(rot)
                z=q[2]
                xyz=np.array([x*math.cos(yaw)-z*math.sin(yaw),y,x*math.sin(yaw)+z*math.cos(yaw)])
                p.append(xyz*radius_local[j])
                colors.append((*tint,float(pressure[j]*rng.uniform(.38,.88))))
        for j in range(len(t)-1):
            k=start+j*2;ix.extend((k,k+1,k+2,k+1,k+3,k+2))
    children.append(b.mesh("EnergyThreads",np.array(p)*radius,ix,b.mat("Threads",alpha=True),colors=colors))
    base,idx,colors=face(d,"smile")
    variants=[face(d,m)[0] for m in (*MOODS[1:],"vis_open_ah")]
    face_node=b.mesh("Expression",base*radius,idx,b.mat("Face filaments",alpha=True),colors=colors,
                     targets=[(q-base)*radius for q in variants])
    children.append(face_node)
    p,idx=accessory(d)
    if len(p):children.append(b.mesh("Accessory",p*radius,idx,b.mat("Accessory",(*rgb(d["color"]),1),alpha=True)))
    root=len(b.doc["nodes"])
    b.doc["nodes"].append(dict(name="AlphaRoot",children=children,translation=[0,radius*1.36,0]))
    b.doc["scenes"][0]["nodes"]=[root]
    b.doc["asset"]["extras"]={"pubcast":{"kind":"alpha-orb","version":1,"recipe":d,"rear_ring":{"node":"RearEnergyRing","plane":"XY","radius_ratio":1.36,"offset_z_ratio":-1.08,"clockwise":True,"camera_facing":True},"eyes":{"pupils":False,"iris":False,"sclera":False},"material_family":"translucent_energy"}}
    b.doc["nodes"][face_node]["weights"]=[float(m==d["mood"]) for m in (*MOODS[1:],"vis_open_ah")]
    animations=[]
    def clip(name,seconds,sequence,bob=True):
        times=np.array(seconds,np.float32);weights=np.array(sequence,np.float32).reshape(-1)
        n=len(seconds)
        sam=[dict(input=b.acc(times,"SCALAR",bounds=True),output=b.acc(weights,"SCALAR"),interpolation="LINEAR")]
        chans=[dict(sampler=0,target=dict(node=face_node,path="weights"))]
        if bob:
            bob_times=np.linspace(0,seconds[-1],65,dtype=np.float32)
            amplitude=.012 if name=="Idle" else .045
            trans=np.array([[radius*amplitude*.2*math.sin(2*math.pi*t/seconds[-1]),radius*1.36+radius*amplitude*math.sin(2*math.pi*t/seconds[-1]),0] for t in bob_times])
            sam.append(dict(input=b.acc(bob_times,"SCALAR",bounds=True),output=b.acc(trans,"VEC3"),interpolation="LINEAR"))
            chans.append(dict(sampler=1,target=dict(node=root,path="translation")))
        if name in ("Idle","Walk"):
            # Energy circulates independently of the face, on the actual mesh.
            rot_times=np.linspace(0,seconds[-1],5,dtype=np.float32)
            ti=b.acc(rot_times,"SCALAR",bounds=True)
            for node,direction in ((body,1),(children[2],-1)):
                angles=direction*np.linspace(0,2*np.pi,5)
                rots=np.stack((np.zeros(5),np.sin(angles/2),np.zeros(5),np.cos(angles/2)),axis=-1)
                si=len(sam);sam.append(dict(input=ti,output=b.acc(rots,"VEC4"),interpolation="LINEAR"))
                chans.append(dict(sampler=si,target=dict(node=node,path="rotation")))
        animations.append(dict(name=name,samplers=sam,channels=chans))
    def weights(m):return [float(m==x) for x in (*MOODS[1:],"vis_open_ah")]
    hold=d["mood"];period=4/max(.15,d["float_speed"])
    # Locomotion preserves the selected expression; EVO owns emotional changes.
    seq=[hold]*8
    times=np.array([0,.23,.25,.28,.50,.72,.90,1])*period
    clip("Idle",times.tolist(),[weights(m) for m in seq],d["float_speed"]>0)
    clip("Walk",[0,.45,.9,1.35,1.8],[weights(hold)]*5,d["float_speed"]>0)
    for m in MOODS:
        clip(m.title(),[0,.22,1.5,1.8],[weights(hold),weights(m),weights(m),weights(hold)],False)
    b.doc["animations"]=animations
    from .alpha_performance_assets import add_performance_assets, add_expression_brows
    add_performance_assets(b,root,radius)
    add_expression_brows(b,root,radius)
    return b.finish(),d
