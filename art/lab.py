"""python lab.py <light:part,...> <samples> <width> <out> [frames]: the performance card, a training room cut open.
parts: room, tubes (all three full of light), rider (24 pictures), champion (the same in gold), medal (16 pictures for half a turn), case (the glass over the medal)."""
import sys,os,json,math
sys.dont_write_bytecode=True;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import bpy,kit,shine,looks
from kit import box,cyl,mat,tube,where,ball,leaves;from mathutils import Vector
jobs=[j.split(':') for j in sys.argv[1].split(',')];SMP=int(sys.argv[2]);W=int(sys.argv[3]);H=round(W*.72);OUT=os.path.abspath(sys.argv[4]);ONLY=[int(x) for x in sys.argv[5].split(',')] if len(sys.argv)>5 else None
kit.start(5);kit.lights();shine.studio(signs=True);G={};rnd=kit.random
class group:
    def __init__(s,n):s.n=n
    def __enter__(s):s.b=set(bpy.data.objects)
    def __exit__(s,*a):G.setdefault(s.n,[]).extend(o for o in bpy.data.objects if o not in s.b)
X0,X1,Y0,Y1,ZT=-6.6,6.6,-3.3,2.9,4.7
wall=mat('wall','#d9d5cd',.85,bump=.06,scale=60,var=.02);wall2=mat('wall2','#3a4046',.8,bump=.05,scale=60,var=.03);conc=mat('conc','#c4c0b8',.8,bump=.1,scale=8,var=.05);dark=mat('dark','#1b1e21',.4,.4);black=mat('black','#101214',.5);steel=mat('steel','#a4a9ad',.3,.9);white=mat('white','#eceded',.4)
rubber=mat('rubber','#26292d',.95,bump=.4,scale=120,var=.1);screen=mat('screen','#07090c',.16,.1,coat=.6);lA=mat('lA','#5b7048',.6,var=.2);lB=mat('lB','#76875a',.6,var=.2);pot=mat('pot','#b9b4aa',.7);soil=mat('soil','#4c4139',1);cloth=mat('cloth','#8a9299',.95);lampm=mat('glowlamp','#fff3e0',.5,emit='#ffdcae',es=0)
oaks=[mat(f'oak{i}',c,.42,var=.10,scale=5,coat=.15) for i,c in enumerate(('#b08d68','#a98660','#b89673','#a37f5a'))];slat=mat('slat','#9b7750',.55,var=.16,scale=5)
COL={'T':'#2f7df0','H':'#ffc02e','P':'#f0405c'};TX={'T':2.35,'H':3.85,'P':5.35};TZ0,TZ1=1.15,3.75;TY=Y1-.22;SX0,SX1,SZ0,SZ1=-5.55,1.05,1.55,4.15;SY=Y1-.12
MX,MY,MZ=4.95,-1.75,1.62
with group('room'):
    kit.plate(7.05,3.55,.35,-.5,-.02,conc,.04).location.y=-.15
    box(X0,X1,Y0,Y1,-.05,0,dark,0)
    y=Y0;i=0
    while y<Y1-.02: # floor boards
        x=X0-rnd.random()*2
        while x<X1:
            l=rnd.uniform(1.8,3.0);a,b=max(X0,x),min(X1,x+l)
            if b-a>.05:box(a+.004,b-.004,y+.004,min(Y1,y+.31)-.004,0,.03,rnd.choice(oaks),.004)
            x+=l
        y+=.31
    box(X0-.2,X1,Y1,Y1+.2,-.02,ZT,wall,.02);box(X0-.2,X0-.001,Y0,Y1-.001,-.02,ZT,wall,.02) # back wall, left wall
    box(X0,X1,Y1-.03,Y1,.03,.15,white,.006);box(X0,X0+.03,Y0,Y1,.03,.15,white,.006)
    box(1.55,X1-.02,Y1-.05,Y1-.002,.15,ZT-.02,wall2,.004) # dark panel behind the tubes
    for k in range(20):box(X0+.02,X0+.07,Y0+.35+k*.29,Y0+.35+k*.29+.13,.15,ZT-.02,slat,.008) # slats on the left wall
    # the screen
    box(SX0-.09,SX1+.09,SY,Y1,SZ0-.09,SZ1+.09,dark,.03);box(SX0,SX1,SY-.012,SY,SZ0,SZ1,screen,.004)
    box(SX0+.3,SX1-.3,Y1-.05,Y1-.01,SZ1+.12,SZ1+.15,lampm,0);box(X0+.05,X1-.02,Y1-.06,Y1-.01,ZT-.09,ZT-.05,lampm,0)
    # a low cabinet under it, with things on it
    box(-5.4,.2,Y1-.62,Y1-.06,.22,.92,oaks[0],.02);box(-5.45,.25,Y1-.66,Y1-.05,.90,.96,dark,.012)
    for k in range(1,4):box(-5.4+k*1.4-.006,-5.4+k*1.4+.006,Y1-.63,Y1-.6,.26,.88,dark,0)
    for x in(-5.2,0):box(x-.03,x+.03,Y1-.55,Y1-.15,.03,.22,dark,.004)
    for x,c,h in((-.35,'#2f7df0',.36),(-.62,'#eceded',.36)):cyl((x,Y1-.35,.96+h/2-.03),.085,h-.06,mat('b'+c,c,.4),bev=.02);cyl((x,Y1-.35,.96+h),.055,.07,black,bev=.01)
    for k,(c,w) in enumerate((('#c9b79c',.62),('#6f7d86',.56),('#d8d2c6',.58))):box(-4.9,-4.9+w,Y1-.52,Y1-.2,.96+k*.06,1.015+k*.06,mat('bk'+c,c,.8),.008)
    # tubes: glass, with dark ends
    gl=bpy.data.materials.new('glass');gl.use_nodes=True;n=gl.node_tree.nodes;l=gl.node_tree.links;n.clear();o=n.new('ShaderNodeOutputMaterial');m=n.new('ShaderNodeMixShader');t=n.new('ShaderNodeBsdfTransparent');g=n.new('ShaderNodeBsdfGlossy');f=n.new('ShaderNodeLayerWeight');t.inputs[0].default_value=(.86,.9,.92,1);g.inputs['Roughness'].default_value=.03;f.inputs['Blend'].default_value=.22;l.new(f.outputs[0],m.inputs[0]);l.new(t.outputs[0],m.inputs[1]);l.new(g.outputs[0],m.inputs[2]);l.new(m.outputs[0],o.inputs[0])
    for k,x in TX.items():
        cyl((x,TY-.1,(TZ0+TZ1)/2),.17,TZ1-TZ0,gl,seg=48);cyl((x,TY-.1,(TZ0+TZ1)/2),.05,TZ1-TZ0,mat('core','#5c656e',.5),seg=24)
        for z in(TZ0-.06,TZ1+.06):cyl((x,TY-.1,z),.21,.14,steel,seg=48,bev=.015);box(x-.05,x+.05,TY-.05,Y1-.03,z-.04,z+.04,steel,.005)
        for q in range(11):box(x+.29,x+.29+(.16 if q%5==0 else .09),Y1-.062,Y1-.05,TZ0+(TZ1-TZ0)*q/10-.008,TZ0+(TZ1-TZ0)*q/10+.008,steel,0)
    # mat under the bike; the trainer comes with the rider
    box(-3.3,1.95,-2.1,.45,.03,.06,rubber,.02)
    BX,BY,BZ,SC=-.75,-.85,.1575,1.95
    # a smart fan: a graphite body on an aluminium foot, tilted up at the rider
    FA=bpy.data.objects.new('fan',None);kit.col.objects.link(FA);FA.location=(2.05,1.45,0);FA.rotation_euler=(0,0,math.radians(-52));FA.scale=(1.14,)*3;body=mat('fanbody','#2b3035',.42,.25,coat=.35);well=mat('fanwell','#0c0e10',.6);led=mat('glowfan','#cfe4ff',.4,emit='#8fc0ff',es=0)
    kit.plate(.42,.34,.16,.03,.075,steel,.015).parent=FA
    for s in(-1,1):o=box(s*.52-.025,s*.52+.025,-.07,.07,.06,.74,steel,.012,par=FA)
    box(-.545,.545,-.07,.07,.065,.105,steel,.012,par=FA)
    FT=bpy.data.objects.new('tilt',None);kit.col.objects.link(FT);FT.parent=FA;FT.location=(0,0,.68);FT.rotation_euler=(math.radians(-14),0,0)
    cyl((0,.03,0),.485,.34,body,axis='Y',seg=96,bev=.05,par=FT);cyl((0,.24,0),.34,.16,body,axis='Y',seg=72,bev=.05,par=FT);cyl((0,-.135,0),.43,.02,well,axis='Y',seg=96,par=FT)
    for s in(-1,1):cyl((s*.50,0,0),.075,.06,steel,axis='X',seg=40,bev=.01,par=FT)
    ringf=lambda r,y,n=96:[(r*math.cos(2*math.pi*a/n),y,r*math.sin(2*math.pi*a/n)) for a in range(n)]
    tube(ringf(.447,-.150),.016,steel,cyclic=True,par=FT);tube(ringf(.418,-.152),.007,led,cyclic=True,par=FT)
    for a in range(7): # wide, twisted blades behind the grille
        t=a*2*math.pi/7;v=[]
        for q in range(9):
            r=.09+.30*q/8;w=.20+.12*q/8
            for e in(-1,1):b=t+e*w/2+q*.05;v.append((r*math.cos(b),-.150-e*.012,r*math.sin(b)))
        kit.mesh(v,[(2*q,2*q+1,2*q+3,2*q+2) for q in range(8)],mat('fanblade','#59626b',.35,.5),smooth=True,par=FT)
    for r in(.13,.18,.23,.28,.33,.38):tube(ringf(r,-.178),.0045,dark,cyclic=True,par=FT)
    for a in range(24): # fine curved ribs
        t=a*math.pi/12;tube([((.09+.33*q/6)*math.cos(t+q*.07),-.176,(.09+.33*q/6)*math.sin(t+q*.07)) for q in range(7)],.0045,dark,par=FT)
    cyl((0,-.178,0),.10,.03,body,axis='Y',seg=48,bev=.01,par=FT);cyl((0,-.196,0),.07,.008,steel,axis='Y',seg=48,bev=.003,par=FT)
    # plant, bench with a towel
    cyl((-5.75,-2.35,.36),.30,.66,pot,.38,seg=64,bev=.03);cyl((-5.75,-2.35,.66),.34,.04,soil)
    for k in range(17): # long, bent leaves from the middle
        a=k*2.4;out=.32+.62*((k*.37)%1);h=1.15+1.25*((k*.61)%1);mm=rnd.choice([lA,lB]);d=Vector((math.cos(a),math.sin(a),0));side=Vector((-d.y,d.x,0));b=Vector((-5.75,-2.35,.64));v=[];fc=[]
        for q in range(13):
            t=q/12;c=b+d*(out*t**1.6)+Vector((0,0,h*(1.25*t-.42*t*t)));w=.135*math.sin(math.pi*min(1,t*.93+.05))**.8;v+=[c-side*w+Vector((0,0,.03*w)),c-Vector((0,0,.25*w)),c+side*w+Vector((0,0,.03*w))]
        for q in range(12):fc+=[(3*q,3*q+1,3*q+4,3*q+3),(3*q+1,3*q+2,3*q+5,3*q+4)]
        kit.mesh(v,fc,mm,smooth=True)
    # case for the medal: a dark plinth, the glass comes later
    box(MX-.5,MX+.5,MY-.5,MY+.5,.03,1.0,wall2,.03);box(MX-.46,MX+.46,MY-.46,MY+.46,1.0,1.03,black,.008);cyl((MX,MY,1.05),.16,.05,steel,seg=48,bev=.01);box(MX-.34,MX+.34,MY-.508,MY-.498,.52,.68,shine.metal(mat('plate','#d8c08a'),'#d8c08a',.3),.004)
with group('case'):
    a=.47
    for q in((MX-a,MX+a,MY-a,MY-a+.012),(MX-a,MX+a,MY+a-.012,MY+a),(MX-a,MX-a+.012,MY-a,MY+a),(MX+a-.012,MX+a,MY-a,MY+a)):box(*q,1.03,2.2,gl,0)
    box(MX-a,MX+a,MY-a,MY+a,2.19,2.205,gl,0)
with group('tubes'):
    for k,x in TX.items():
        e=mat('tube'+k,COL[k],.4,emit=COL[k],es=1.0);cyl((x,TY-.1,(TZ0+TZ1)/2),.135,TZ1-TZ0,e,seg=48);cyl((x,TY-.1,(TZ0+TZ1)/2),.05,TZ1-TZ0-.01,mat('hot'+k,COL[k],.4,emit=COL[k],es=2.2))
# medal
circ=lambda r,n=96:[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n)) for i in range(n)]
E=bpy.data.objects.new('medal',None);kit.col.objects.link(E);E.location=(MX,MY,MZ)
glc=gl.copy();glc.node_tree.nodes['Layer Weight'].inputs['Blend'].default_value=.05;next(x for x in glc.node_tree.nodes if x.type=='BSDF_TRANSPARENT').inputs[0].default_value=(.96,.98,.98,1)
for o in G['case']:o.data.materials[0]=glc
def flat(loops,d,m,bev):
    c=bpy.data.curves.new('f','CURVE');c.dimensions='2D';c.fill_mode='BOTH';c.extrude=d/2;c.bevel_depth=bev;c.bevel_resolution=3
    for pts in loops:
        s=c.splines.new('POLY');s.points.add(len(pts)-1);s.use_cyclic_u=True
        for i,p in enumerate(pts):s.points[i].co=(p[0],p[1],0,1)
    o=bpy.data.objects.new('f',c);kit.col.objects.link(o);c.materials.append(m);o.rotation_euler=(math.pi/2,0,0);o.parent=E
with group('medal'):
    g,g2,g3=(shine.metal(mat(n,c),c,r) for n,c,r in(('m1','#f0b83e',.15),('m2','#e2a530',.3),('m3','#fbe3a0',.34)));flat([circ(.34),circ(.285)],.075,g,.012);flat([circ(.29)],.045,g2,0)
    flat([[((.2 if i%2==0 else .088)*math.cos(math.pi/2+i*math.pi/5),(.2 if i%2==0 else .088)*math.sin(math.pi/2+i*math.pi/5)) for i in range(10)]],.085,g3,.0)
    for i in range(24):a=i*math.pi/12;o=ball((.247*math.cos(a),0,.247*math.sin(a)),.012,g3,seg=10,par=E)
    tube([(0,0,.34),(0,0,.43)],.02,g,par=E)
with group('floor'):
    f=box(-3.3,1.95,-2.1,.45,.03,.06,rubber,0);f.is_shadow_catcher=True;f2=box(X0,X1,Y0,Y1,.0,.031,oaks[0],0);f2.is_shadow_catcher=True
# a direct-drive smart trainer in place of the back wheel, in the bike's own metres
TR=bpy.data.objects.new('trainer',None);kit.col.objects.link(TR);TR.location=(BX,BY,BZ);TR.scale=(SC,)*3;FL=-.05;AX,AZ=-.41,.335;CX,CZ=-.475,.150
PX=.00149;pt=lambda x,y:(AX+x*PX,AZ+y*PX) # measured in a side photo, from the axle
def rounded(P,rad,n=7):
    out=[]
    for i,p in enumerate(P):
        p=Vector(p);a=(Vector(P[i-1])-p);b=(Vector(P[(i+1)%len(P)])-p);r=min(rad[i]*PX,a.length*.48,b.length*.48);a=p+a.normalized()*r;b=p+b.normalized()*r
        out+=[tuple(a*(1-t)**2+p*2*t*(1-t)+b*t*t) for t in(k/n for k in range(n+1))]
    return out
def slab(loops,y0,y1,m,bev):
    c=bpy.data.curves.new('s','CURVE');c.dimensions='2D';c.fill_mode='BOTH';c.extrude=(y1-y0)/2-bev;c.bevel_depth=bev;c.bevel_resolution=3;c.offset=-bev
    for q in loops:
        l=c.splines.new('POLY');l.points.add(len(q)-1);l.use_cyclic_u=True
        for i,p in enumerate(q):l.points[i].co=(p[0],p[1],0,1)
    o=bpy.data.objects.new('s',c);kit.col.objects.link(o);c.materials.append(m);o.rotation_euler=(math.pi/2,0,0);o.location=(0,(y0+y1)/2,0);o.parent=TR;return o
with group('trainer'):
    shell=mat('trshell','#282b2f',.55,.1,bump=.05,scale=300);wing=mat('trwing','#3c4045',.42,.35);grip=mat('trgrip','#131517',.8);disc=mat('trdisc','#cdd2cf',.36,.35);cog=mat('trcog','#9d948a',.3,.95);latch=mat('trlatch','#c9cdd0',.3,.8)
    # the body: a teardrop with a handle, and a thicker housing at the back
    body_=rounded([pt(*p) for p in((-164,93),(-187,-15),(-162,-42),(-112,-54),(157,-128),(158,-97),(112,40),(70,112),(20,117),(-37,113))],(16,14,12,20,8,20,60,60,20,20));hole=rounded([pt(*p) for p in((-44,97),(-32,80),(20,80),(27,90),(16,99))],(6,8,8,6,8))
    slab([body_,hole],-.006,.044,shell,.007)
    house=[pt(*p) for p in((-161,88),(-182,-14),(-158,-37),(-108,-46),(-72,-8),(-68,48),(-58,82))];slab([rounded(house,(14,12,10,14,20,20,10))],-.040,.072,shell,.009)
    def span(z): # where a level line runs over the housing
        xs=[]
        for a,b in zip(house,house[1:]+house[:1]):
            if (a[1]-z)*(b[1]-z)<0:xs.append(a[0]+(b[0]-a[0])*(z-a[1])/(b[1]-a[1]))
        return min(xs),max(xs)
    vx,vz=pt(-98,58)
    for q in range(15):
        z=AZ+(-30+q*7.6)*PX;a,b=span(z);b-=.012;a+=.012
        if abs(z-vz)<.026:b=min(b,vx-math.sqrt(.026**2-(z-vz)**2))
        if b-a>.02:tube([(a,-.0405,z),(b,-.0405,z)],.0018,shell,par=TR)
    cyl((vx,-.040,vz),.023,.004,grip,axis='Y',seg=40,par=TR)
    # the silver disc and the cogs in front of it
    cyl((AX,-.010,AZ),.106,.012,disc,axis='Y',seg=128,bev=.004,par=TR);cyl((AX,-.0165,AZ),.060,.003,mat('trdisc2','#b9bfbd',.3,.5),axis='Y',seg=64,bev=.001,par=TR)
    FW=bpy.data.objects.new('cogs',None);kit.col.objects.link(FW);FW.parent=TR;FW.location=(AX,0,AZ)
    for q,(n,rr) in enumerate(((28,.056),(24,.049),(22,.044),(18,.038),(16,.034),(14,.030),(12,.026))):
        o=[]
        for a in range(n):
            for da,k in((.0,.93),(.25,1.),(.45,1.),(.7,.93)):t=2*math.pi*(a+da)/n;o.append((rr*k*math.cos(t),rr*k*math.sin(t)))
        y=-.021-q*.0042;m=len(o);kit.mesh([(x,y-.0009,z) for x,z in o]+[(x,y+.0009,z) for x,z in o],[tuple(range(m)),tuple(range(m,2*m))[::-1]]+[(k,(k+1)%m,m+(k+1)%m,m+k) for k in range(m)],cog,par=FW)
    cyl((0,-.052,0),.013,.010,steel,axis='Y',seg=24,bev=.002,par=FW)
    # two wings, each a plate with a window, and a rubber foot under it
    for s in(-1,1):
        tl,tr_,bl,br=(Vector(p) for p in((AX-.150,s*.030,AZ-.100),(AX+.222,s*.030,AZ-.196),(AX-.300,s*.355,FL+.050),(AX+.262,s*.355,FL+.050)))
        at=lambda u,v:tl.lerp(tr_,u).lerp(bl.lerp(br,u),v);nn=(tr_-tl).cross(bl-tl).normalized();nn=nn if nn.z>0 else -nn
        ou=[at(0,0),at(1,0),at(1.0,.62),at(1.055,.74),at(1.055,.93),at(1.03,1),at(.05,1),at(-.01,.93)];inn=[at(.245,.13),at(.735,.13),at(.745,.40),at(.76,.62),at(.745,.70),at(.73,.72),at(.29,.72),at(.265,.68)]
        v=[p+nn*.017 for p in ou+inn]+[p-nn*.017 for p in ou+inn];f=[]
        for k in range(8):l=(k+1)%8;f+=[(k,l,8+l,8+k),(16+k,24+k,24+l,16+l),(k,16+k,16+l,l),(8+k,8+l,24+l,24+k)]
        kit.mesh([tuple(p) for p in v],f,wing,bev=.007,par=TR)
        y0,y1=sorted((s*.300,s*.392));v=[(AX-.300,s*.392-s*.028,0),(AX-.272,s*.392,0),(AX+.250,s*.392,0),(AX+.272,s*.392-s*.028,0),(AX+.272,s*.305,0),(AX-.300,s*.305,0)]
        kit.mesh([(x,y,FL) for x,y,_ in v]+[(x,y,FL+(.050 if abs(y)<.33 else .043)) for x,y,_ in v],[tuple(range(6)),tuple(range(6,12))[::-1]]+[(k,(k+1)%6,6+(k+1)%6,6+k) for k in range(6)],grip,bev=.005,par=TR)
        tube([(AX-.285,s*.352,FL+.060),(AX-.322,s*.372,FL+.058)],.015,wing,par=TR);tube([(AX-.322,s*.372,FL+.058),(AX-.340,s*.382,FL+.057)],.018,grip,par=TR)
        for u in(.115,.875): # latches
            a,b=at(u,.05)+nn*.018,at(u,.17)+nn*.018;w=(tr_-tl).normalized()*.014;kit.mesh([tuple(p) for p in(a-w,a+w,b+w,b-w)]+[tuple(p+nn*.006) for p in(a-w,a+w,b+w,b-w)],[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],latch,bev=.002,par=TR)
    # the block for the front wheel: a long hexagon with a channel
    for s in(-1,1):
        v=[(.58-.185,s*.017,0),(.58-.185,s*.034,0),(.58-.05,s*.066,0),(.58+.05,s*.066,0),(.58+.185,s*.034,0),(.58+.185,s*.017,0)];h=(.012,.004,.004,.004,.004,.012);z=[.030,.018,.012,.012,.018,.030]
        kit.mesh([(x,y,FL) for x,y,_ in v]+[(x,y,z[k]) for k,(x,y,_) in enumerate(v)],[tuple(range(6)),(6,7,8),(6,8,9,11),(9,10,11)]+[(k,(k+1)%6,6+(k+1)%6,6+k) for k in range(6)],wing,bev=.004,par=TR)
    box(.58-.185,.58+.185,-.02,.02,FL,-.006,grip,.002,par=TR)
# warm light inside
IN=[(kit.light('AREA',1,'#ffd9b0',(-2.2,1.2,ZT-.05),(0,.12,-1),(6,1.2)),190),(kit.light('AREA',1,'#ffd9b0',(3.9,1.6,ZT-.05),(0,.3,-1),(4,.8)),90),(kit.light('POINT',1,'#ffe0b0',(MX,MY,2.12),size=.15),7)]
GL={k:kit.light('AREA',1,c,(TX[k],TY-.32,2.4),(0,1,0),(.25,2.4)) for k,c in COL.items()}
looks.key((BX,BY,1.6),1)
kit.camera((.0,-.2,1.95),19.2 if W<1 else 17.6,W,.72,24,28)
quad=lambda x0,x1,y,z0,z1:[where(p) for p in((x0,y,z1),(x1,y,z1),(x1,y,z0),(x0,y,z0))]
P={'floorlight':[where((BX+(AX+x)*SC,BY+y*SC,.062)) for x,y in((-.34,0),(.30,0),(0,-.34),(0,.34))],'screen':quad(SX0,SX1,SY-.013,SZ0,SZ1),'tubes':{k:quad(x-.17,x+.17,TY-.1,TZ0,TZ1) for k,x in TX.items()},'tops':{k:where((x,TY-.1,TZ1+.13)) for k,x in TX.items()},'wallTop':{k:where((x,Y1+.1,ZT)) for k,x in TX.items()},'medal':where((MX,MY,MZ)),'medalFoot':where((MX,MY,1.07)),'caseTop':where((MX,MY,2.2)),'case':[[where((MX+a*.47,MY+b*.47,z)) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))] for z in(1.03,2.2)],'wall':quad(1.6,X1,Y1-.05,.2,ZT),'head':where((BX+.27*SC,BY,BZ+1.55*SC)),'fan':where((2.05,1.45,.7))}
def crop(pts):
    q=[where(p) for p in pts];x0,x1=math.floor(min(p[0] for p in q)*W)/W,math.ceil(max(p[0] for p in q)*W)/W;y0,y1=math.floor(min(p[1] for p in q)*H)/H,math.ceil(max(p[1] for p in q)*H)/H;return x0,x1,y0,y1
C8=lambda x0,x1,y0,y1,z0,z1:[(x,y,z) for x in(x0,x1) for y in(y0,y1) for z in(z0,z1)]
CROP={'rider':C8(BX-1.75,BX+3.4,BY-.95,BY+1.9,.02,BZ+3.05),'medal':C8(MX-.37,MX+.37,MY-.37,MY+.37,MZ-.37,MZ+.45),'case':C8(MX-.5,MX+.5,MY-.5,MY+.5,1.0,2.23),'tubes':C8(TX['T']-.35,TX['P']+.35,TY-.3,TY,TZ0-.02,TZ1+.02)};CROP['champion']=CROP['mask']=CROP['rider']
P['crops']={k:[round(v,5) for v in(lambda a:(a[0],a[2],a[1]-a[0],a[3]-a[2]))(crop(c))] for k,c in CROP.items()};json.dump(P,open(OUT+'/lab.json','w'))
r=kit.S.render
for s,part in jobs:
    show={'rider':['floor','trainer'],'champion':['floor','trainer'],'mask':['none']}.get(part,[part])
    for g,os_ in G.items():
        for o in os_:o.hide_render=g not in show
    kit.look(s);shine.studio_light(s);k={'day':.35,'dusk':1,'night':1}[s];kit.M['glowlamp'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value={'day':4,'dusk':10,'night':12}[s]
    for q in('glowfan',):kit.M[q].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value={'day':2.5,'dusk':4,'night':5}[s]
    for o,e in IN:o.data.energy=e*k
    for o in GL.values():o.data.energy=0
    looks.KEY.data.energy={'day':60,'dusk':330,'night':420}[s] if part in('rider','champion','medal') else 0
    if s=='night':kit.S.view_settings.exposure+=.2
    r.use_border=r.use_crop_to_border=part in CROP
    if part in CROP:x0,x1,y0,y1=crop(CROP[part]);r.border_min_x,r.border_max_x,r.border_min_y,r.border_max_y=x0,x1,1-y1,1-y0
    n={'rider':32,'champion':32,'mask':32,'medal':16}.get(part)
    for i in(range(n) if n and not ONLY else ONLY if n else [None]):
        path=f'{OUT}/{part}-{s}'+('' if i is None else f'-{i:02d}')+'.png'
        if os.path.exists(path):continue
        c=None
        if part in('rider','champion','mask'):FW.rotation_euler=(0,2*math.pi*2.5*i/32,0);c=looks.rider('white' if part=='rider' else part,(BX,BY,BZ),i/32,SC,trainer=True)
        if part=='mask':kit.S.view_settings.exposure=0
        if part=='medal':E.rotation_euler=(0,0,math.pi*i/16)
        kit.render(path+'.tmp.png',{'room':SMP*3,'medal':SMP*3,'case':SMP*2,'mask':4}.get(part,SMP));os.rename(path+'.tmp.png',path)
        if c:kit.remove(c)
print('DONE',flush=True)
