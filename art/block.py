"""python block.py <light:part,...> <width> <samples> <out>   parts: block, water, treeA, treeB, post. Writes places.json too.
Every part is cut from the same view, so its place in the picture is known."""
import sys,os,json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from base import *
jobs=[j.split(':') for j in sys.argv[1].split(',')];W=int(sys.argv[2]);SMP=int(sys.argv[3]);OUT=os.path.abspath(sys.argv[4])
X0,X1,Y0,Y1,ZB=-7.5,7.5,-3.1,3.4,-3.35
TANKS={'low':(-6.55,-2.45),'high':(-2.05,2.05),'peak':(2.45,6.55)};TZ0,TZ1,TY1=-2.85,-.6,-1.5
WATER={'low':'#2f7df0','high':'#ffd428','peak':'#e2405a'}
conc=mat('conc','#c4c0b8',.8,bump=.1,scale=8,var=.05);kerb=mat('kerb','#d3d0c9',.75,bump=.08,scale=14,var=.05);inner=mat('inner','#b9c2c8',.55,var=.03,scale=4)
asph=mat('asph','#45494e',.9,bump=.5,scale=90,var=.12);paint=mat('paint','#eceae3',.6);frame=mat('frame','#1b1e21',.35,.5)
grass=mat('grass','#6a7550',1,bump=.6,scale=70,var=.25);leafA=mat('leafA','#5b7048',.6,var=.2);leafB=mat('leafB','#76875a',.6,var=.2);bark=mat('bark','#74675a',.9,bump=.4)
white=mat('white','#eceded',.4);red=mat('red','#c8372d',.5);lamp=mat('lamp','#fff3e0',.5,emit='#ffe2bd',es=0)
G={}
class group:
    def __init__(s,n):s.n=n
    def __enter__(s):s.b=set(bpy.data.objects)
    def __exit__(s,*a):G.setdefault(s.n,[]).extend(o for o in bpy.data.objects if o not in s.b)
def plate(x0,x1,y0,y1,r,z0,z1,m,bev=.03):
    v=[]
    for cx,cy,a in((x1-r,y1-r,0),(x0+r,y1-r,90),(x0+r,y0+r,180),(x1-r,y0+r,270)):
        for i in range(17):t=math.radians(a+i*90/16);v.append((cx+r*math.cos(t),cy+r*math.sin(t)))
    n=len(v);me=bpy.data.meshes.new('p');me.from_pydata([(a,b,z0) for a,b in v]+[(a,b,z1) for a,b in v],[],[tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]);me.update();return add(me,m,bev=bev)
def cut(o,x0,x1,y0,y1,z0,z1):
    c=box(x0,x1,y0,y1,z0,z1,conc,0);c.hide_render=True;c.name='cutter';m=o.modifiers.new('c','BOOLEAN');m.object=c;m.operation='DIFFERENCE';m.solver='EXACT'
    o.modifiers.move(len(o.modifiers)-1,0)
R=.75;RY0,RY1=-2.05,1.25
with group('block'):
    body=plate(X0,X1,Y0,Y1,R,ZB,-.1,conc,.035)
    for a,b in TANKS.values():cut(body,a,b,Y0-1,TY1,TZ0,TZ1)
    top=plate(X0,X1,Y0,Y1,R,-.1,-.01,kerb,.03)
    lawn=plate(X0+.1,X1-.1,Y0+.1,Y1-.1,R-.1,-.05,.045,grass,.02);cut(lawn,X0-1,X1+1,RY0-.14,RY1+.14,-1,1)
    box(X0+.004,X1-.004,RY0,RY1,-.03,.0,asph,.004)
    for y in(RY0+.13,RY1-.13):box(X0+.01,X1-.01,y-.03,y+.03,0,.004,paint,0)
    for a,b in TANKS.values():
        box(a,b,TY1-.02,TY1+.01,TZ0,TZ1,inner,0)
        for x in(a,b):box(x-.012,x+.012,Y0+.05,TY1,TZ0,TZ1,inner,0)
        box(a,b,Y0+.05,TY1,TZ0-.012,TZ0+.012,inner,0);box(a+.25,b-.25,Y0+.5,Y0+.62,TZ1-.05,TZ1-.01,lamp,0)
        for z in(TZ0,TZ1):box(a-.06,b+.06,Y0-.05,Y0+.04,z-.05,z+.05,frame,.015)
        for x in(a,b):box(x-.05,x+.05,Y0-.05,Y0+.04,TZ0-.05,TZ1+.05,frame,.015)
    x=X0+.7
    while x<X1-.6:
        r=random.uniform(.14,.25);leaves((x,-2.68+random.uniform(-.06,.06),.03+r*.5),(r*1.4,r*.8,r*.75),int(2400*r),random.choice([leafA,leafB]),.05);x+=random.choice([.35,.45,.9,1.5])
def watermat(c):
    M=bpy.data.materials.new('w');M.use_nodes=True;n=M.node_tree.nodes;l=M.node_tree.links;n.clear();o=n.new('ShaderNodeOutputMaterial');a=n.new('ShaderNodeAddShader');t=n.new('ShaderNodeBsdfTransparent');e=n.new('ShaderNodeEmission')
    k=hexc(c);t.inputs[0].default_value=[min(1,x*.85+.13) for x in k[:3]]+[1];e.inputs[0].default_value=k;e.inputs[1].default_value=.12;l.new(t.outputs[0],a.inputs[0]);l.new(e.outputs[0],a.inputs[1]);l.new(a.outputs[0],o.inputs[0]);return M,e
WM=[]
with group('water'):
    for n,(a,b) in TANKS.items():
        m,e=watermat(WATER[n]);WM.append(e);box(a+.02,b-.02,Y0+.06,Y0+.07,TZ0+.02,TZ1-.02,m,0)
TX,TY=0,2.45
with group('treeA'): # a slim cypress
    tube([(TX,TY,0),(TX,TY,.6)],.06,bark)
    for z,r in((.75,.26),(1.15,.36),(1.6,.36),(2.05,.31),(2.5,.24),(2.9,.15),(3.2,.08)):leaves((TX,TY,z),(r,r,.36),int(5200*r),leafA,.075)
with group('treeB'):
    tube([(TX,TY,0),(TX+.03,TY,.7),(TX-.02,TY,1.4)],.06,bark)
    for dx,dy,z,r in((0,0,1.75,.62),(.38,.1,1.5,.42),(-.4,-.05,1.55,.42),(.05,-.1,2.2,.42)):leaves((TX+dx,TY+dy,z),(r,r,r*.85),int(4200*r),random.choice([leafA,leafB]),.08)
with group('post'):
    box(-.07,.07,1.62,1.68,0,.62,white,.02);box(-.072,.072,1.618,1.682,.44,.54,red,.004)
with group('floor'):
    f=box(X0,X1,Y0,Y1,-.02,.044,grass,0);f.is_shadow_catcher=True
camera((0,.1,-.55),W);H=int(W*.72)
row=lambda y,h:[[round(x,2)]+spot((x,y,0))+[round((spot((x,y,0))[1]-spot((x,y,h))[1])/(spot((0,y,0))[1]-spot((0,y,h))[1]),4)] for x in [X0+i*(X1-X0)/12 for i in range(13)]]
P={'you':row(-1.25,2),'pace':row(.42,2),'mid':row(-.4,2),'tree':row(TY,2),'post':row(1.65,2),
'tanks':{n:{k:[spot((x,y,z)) for x,z in((a,TZ1),(b,TZ1),(b,TZ0),(a,TZ0))] for k,y in(('front',Y0-.01),('back',TY1-.02))} for n,(a,b) in TANKS.items()}}
json.dump(P,open(OUT+'/places.json','w'))
engine(SMP);lights()
CROP={'treeA':((-.7,2.2),(1.75,3.4),(-.05,3.7)),'treeB':((-1.2,2.6),(1.3,3.4),(-.05,2.9)),'post':((-.2,.7),(1.5,2.1),(-.05,.75)),'water':((-6.7,6.7),(Y0-.1,Y0),(TZ0-.1,TZ1+.1))}
places={}
for s,part in jobs:
    show={'block':['block'],'water':['block','water']}.get(part,[part,'floor'])
    for g,os_ in G.items():
        for o in os_:o.hide_render=g not in show or o.name.startswith('cutter')
    lit(s);S.view_settings.exposure+=.45 if s=='night' else 0;night=s in('night','dusk');lamp.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value={'day':5,'grey':5,'dusk':11,'night':13}[s]
    for e in WM:e.inputs[1].default_value=.22 if night else .3
    r=S.render;r.use_border=r.use_crop_to_border=part in CROP
    if part in CROP:
        q=[spot((x,y,z)) for x in CROP[part][0] for y in CROP[part][1] for z in CROP[part][2]];x0,x1=max(0,min(p[0] for p in q)),min(1,max(p[0] for p in q));y0,y1=max(0,min(p[1] for p in q)),min(1,max(p[1] for p in q))
        x0,x1=math.floor(x0*W)/W,math.ceil(x1*W)/W;y0,y1=math.floor(y0*H)/H,math.ceil(y1*H)/H
        r.border_min_x,r.border_max_x,r.border_min_y,r.border_max_y=x0,x1,1-y1,1-y0;places[part]=[round(v,5) for v in(x0,y0,x1-x0,y1-y0)]
    render(f'{OUT}/{part}-{s}.png')
P['crops']=places;json.dump(P,open(OUT+'/places.json','w'))
