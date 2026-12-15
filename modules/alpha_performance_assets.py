"""Portable Alpha glove geometry and action clips, authored in the Foundry."""
import math
import numpy as np


def add_performance_assets(b, root, radius):
    """Add resting-hidden four-digit gloves with independent finger pivots."""
    doc = b.doc
    hands = {}
    # Same translucent energy family as the sphere, with no white material.
    color=doc['asset']['extras']['pubcast']['recipe']['color']
    tint=np.array([int(color[k:k+2],16)/255 for k in (1,3,5)])
    energy=b.mat('Glove energy',alpha=True)
    def oval(name, axes):
        t, a = np.meshgrid(np.linspace(0, math.pi, 15), np.linspace(0, 2*math.pi, 25), indexing='ij')
        n = np.stack((np.sin(t)*np.cos(a), np.cos(t), np.sin(t)*np.sin(a)), -1).reshape(-1, 3)
        p = n*np.array(axes)*radius
        strand=(.5+.5*np.sin(a.reshape(-1)*9+t.reshape(-1)*24+2*np.sin(t.reshape(-1)*7)))**5
        shade=.55+.35*strand
        colors=np.column_stack((shade[:,None]*tint[None,:],.12+.55*strand))
        idx=[]
        for y in range(14):
            for x in range(24):
                q=y*25+x; r=q+25; idx.extend((q,q+1,r,q+1,r+1,r))
        return b.mesh(name,p,idx,energy,colors=colors)
    for side, sign in [('Left',-1),('Right',1)]:
        palm=oval(side+'Palm',(.19,.19,.105))
        cuff=oval(side+'Cuff',(.14,.068,.12));doc['nodes'][cuff]['translation']=[0,-.19*radius,0]
        kids=[palm,cuff]; fingers=[]
        for i,(x,length) in enumerate([(-.115,.23),(0,.275),(.115,.23),(.207,.15)]):
            thumb=i==3
            f=oval(side+('Thumb' if thumb else 'Finger'+str(i+1)),(.069,length*.65,.068))
            doc['nodes'][f]['translation']=[0,length*.48*radius,0]
            pivot=len(doc['nodes']);doc['nodes'].append(dict(name=side+'Digit'+str(i),children=[f],translation=[sign*x*radius,(.025 if thumb else .13)*radius,0],rotation=[0,0,-sign*.38 if thumb else 0,math.sqrt(1-.38**2) if thumb else 1]))
            fingers.append(pivot);kids.append(pivot)
        hand=len(doc['nodes']);doc['nodes'].append(dict(name=side+'Glove',children=kids,scale=[0,0,0],translation=[0,0,0]))
        doc['nodes'][root]['children'].append(hand);hands[side]=(hand,fingers,sign)
    def quat(angle, axis=2):
        q=[0.,0.,0.,math.cos(angle/2)];q[axis]=math.sin(angle/2);return q
    # Each clip has anticipation, visible action, release and an exact hidden end.
    # All hand locations are relative to the real sphere, in its local 3D space.
    actions={
        'Wave': [('Right', [(1.0,.12,.38),(1.25,.48,.42),(1.25,.56,.42),(1.25,.48,.42),(1.22,.40,.42),(1.0,.12,.38)], [0,-.35,.45,-.45,.2,0], [0]*6)],
        'Point': [('Right',[(.8,-.1,.3),(1.25,.1,.36),(1.38,.12,.36),(1.38,.12,.36),(1.2,.1,.36),(.8,-.1,.3)],[0,-1.4,-1.57,-1.57,-1.3,0],[0,.7,1,1,.7,0])],
        'Clap': [(s,[(k*.95,-.35,.5),(k*.63,-.3,.82),(k*.16,-.3,1.03),(k*.47,-.3,.9),(k*.16,-.3,1.03),(k*.95,-.35,.5)],[0,-k*.8,-k*1.2,-k*.8,-k*1.2,0],[0]*6) for s,k in [('Left',-1),('Right',1)]],
        'HandshakeOffer': [('Right',[(.8,-.3,.3),(1.2,-.33,.55),(1.48,-.3,.65),(1.48,-.21,.65),(1.48,-.3,.65),(.8,-.3,.3)],[0,-1.2,-1.45,-1.45,-1.45,0],[0,.3,.7,.7,.3,0])],
    }
    for name, tracks in actions.items():
        times=[0,.20,.48,.83,1.13,1.55]
        samplers=[]; channels=[]; ti=b.acc(np.array(times),'SCALAR',bounds=True)
        def track(node,path,values,kind):
            s=len(samplers);samplers.append(dict(input=ti,output=b.acc(np.asarray(values),kind),interpolation='LINEAR'));channels.append(dict(sampler=s,target=dict(node=node,path=path)))
        for side,positions,angles,curls in tracks:
            hand,digits,sign=hands[side]
            track(hand,'scale',[[v]*3 for v in (0,1,1,1,1,0)],'VEC3')
            track(hand,'translation',np.array(positions)*radius,'VEC3')
            track(hand,'rotation',[quat(v) for v in angles],'VEC4')
            for i,node in enumerate(digits):
                if i==3:continue
                # Point holds the index extended; other fingers curl.
                track(node,'rotation',[quat(-v*1.25 if not(name=='Point' and i==0) else 0,0) for v in curls],'VEC4')
        doc['animations'].append(dict(name=name,samplers=samplers,channels=channels))
    doc['asset']['extras']['pubcast']['gesture_capabilities']={'hands':'four-digit translucent energy gloves','clips':list(actions),'idle_visible':False,'handshake':'offer only; shared contact solver required'}


def add_expression_brows(b, root, radius):
    """Surface-bound eyebrows share the existing facial emotion clips."""
    doc=b.doc
    face=next(i for i,n in enumerate(doc['nodes']) if n['name']=='Expression')
    color=doc['asset']['extras']['pubcast']['recipe']['color']
    tint=np.array([int(color[k:k+2],16)/255 for k in (1,3,5)])
    names=['smile','happy','laugh','surprised','neutral','sad','brow_hold']
    def shape(mood):
        pts=[];colors=[];idx=[]
        rng=np.random.default_rng(813)
        for sign in (-1,1):
            for strand in range(9):
                start=len(pts)
                offset=rng.uniform(-.022,.022)
                phase=rng.uniform(0,math.tau)
                left=rng.uniform(0,.10);right=rng.uniform(.90,1)
                width=rng.uniform(.0018,.004)
                opacity=rng.uniform(.32,.70)
                for i in range(65):
                    t=i/64;u=left+(right-left)*t
                    x=sign*(.31+.155*(2*u-1))
                    arch=math.sin(math.pi*u)
                    y=.51+.05*arch
                    if mood in ('happy','laugh'):y=.46+.045*arch
                    if mood=='surprised':y=.60+.07*arch
                    if mood=='neutral':y=.49+.015*arch
                    if mood=='sad':y=.51-.10*(u-.5)+.025*arch
                    pressure=(.1+.9*math.sin(math.pi*t)**.4)*(.22+.78*(.5+.5*math.sin(t*119+phase))**.65)
                    for edge in (-1,1):
                        yy=y+offset+.003*math.sin(t*27+phase)+edge*width*pressure
                        z=math.sqrt(max(.001,1-x*x-yy*yy))*1.012+.008
                        pts.append((x,yy,z));colors.append((*tint,float(opacity*pressure)))
                for i in range(64):
                    a=start+i*2;idx.extend((a,a+1,a+2,a+1,a+3,a+2))
        return np.asarray(pts),idx,np.asarray(colors)
    base,idx,colors=shape('smile')
    targets=[(shape(m if m!='brow_hold' else 'smile')[0]-base)*radius for m in names[1:]]
    brow=b.mesh('ExpressionBrows',base*radius,idx,b.mat('Brow filaments',alpha=True),colors=colors,targets=targets)
    doc['meshes'][doc['nodes'][brow]['mesh']]['extras']['targetNames']=names[1:]
    doc['nodes'][brow]['weights']=list(doc['nodes'][face]['weights'])
    doc['nodes'][root]['children'].append(brow)
    for clip in doc['animations']:
        channels=[c for c in clip['channels'] if c['target']=={'node':face,'path':'weights'}]
        for c in channels:clip['channels'].append(dict(sampler=c['sampler'],target=dict(node=brow,path='weights')))
