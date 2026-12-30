"""Blender helpers for the block. Taken over by the shared kit where it has the same thing."""
import bpy,math,random
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as w2c
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene;col=S.collection
def hexc(h):
    c=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    return [x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in c]+[1]
def mat(name,c,r=.6,m=0,bump=0,scale=40,var=0,coat=0,emit=None,es=0):
    M=bpy.data.materials.new(name);M.use_nodes=True;n=M.node_tree.nodes;l=M.node_tree.links;b=n['Principled BSDF']
    b.inputs['Base Color'].default_value=hexc(c);b.inputs['Roughness'].default_value=r;b.inputs['Metallic'].default_value=m;b.inputs['Coat Weight'].default_value=coat
    if emit:b.inputs['Emission Color'].default_value=hexc(emit);b.inputs['Emission Strength'].default_value=es
    if bump or var:
        t=n.new('ShaderNodeTexCoord');z=n.new('ShaderNodeTexNoise');z.inputs['Scale'].default_value=scale;z.inputs['Detail'].default_value=6;l.new(t.outputs['Object'],z.inputs['Vector'])
        if bump:u=n.new('ShaderNodeBump');u.inputs['Strength'].default_value=bump;u.inputs['Distance'].default_value=.02;l.new(z.outputs['Fac'],u.inputs['Height']);l.new(u.outputs['Normal'],b.inputs['Normal'])
        if var:
            x=n.new('ShaderNodeHueSaturation');x.inputs['Color'].default_value=hexc(c);k=n.new('ShaderNodeMapRange');k.inputs['To Min'].default_value=1-var;k.inputs['To Max'].default_value=1+var;k.inputs['From Min'].default_value=.3;k.inputs['From Max'].default_value=.7;l.new(z.outputs['Fac'],k.inputs['Value']);l.new(k.outputs['Result'],x.inputs['Value']);l.new(x.outputs['Color'],b.inputs['Base Color'])
    return M
def add(me,m,name='o',bev=0,seg=3,smooth=False):
    o=bpy.data.objects.new(name,me);col.objects.link(o);me.materials.append(m)
    if bev:b=o.modifiers.new('b','BEVEL');b.width=bev;b.segments=seg;b.limit_method='ANGLE'
    if smooth or bev:
        for p in me.polygons:p.use_smooth=True
        if bev:o.modifiers.new('w','WEIGHTED_NORMAL')
    return o
def box(x0,x1,y0,y1,z0,z1,m,bev=.012):
    v=[(x,y,z) for x in(x0,x1) for y in(y0,y1) for z in(z0,z1)];f=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    me=bpy.data.meshes.new('b');me.from_pydata(v,[],f);me.update();return add(me,m,bev=bev)
def cyl(p,r,h,m,r2=None,axis='Z',seg=32,bev=0):
    bpy.ops.mesh.primitive_cone_add(vertices=seg,radius1=r,radius2=r if r2 is None else r2,depth=h,location=p,rotation={'Z':(0,0,0),'X':(0,math.pi/2,0),'Y':(math.pi/2,0,0)}[axis]);o=bpy.context.object;o.data.materials.append(m)
    for q in o.data.polygons:q.use_smooth=len(q.vertices)<5
    if bev:b=o.modifiers.new('b','BEVEL');b.width=bev;b.segments=3
    return o
def tube(pts,r,m,name='t'):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.bevel_depth=r;c.bevel_resolution=4;s=c.splines.new('POLY');s.points.add(len(pts)-1)
    for i,p in enumerate(pts):s.points[i].co=(*p,1)
    o=bpy.data.objects.new(name,c);col.objects.link(o);c.materials.append(m);return o
def leaves(c,r,n,m,s=.09,flat=1):
    v=[];f=[]
    for i in range(n):
        d=Vector((random.gauss(0,1),random.gauss(0,1),random.gauss(0,1))).normalized()*(random.random()**.4);p=Vector((c[0]+d.x*r[0],c[1]+d.y*r[1],c[2]+d.z*r[2]))
        a=Vector((random.gauss(0,1),random.gauss(0,1),random.gauss(0,flat))).normalized();b=a.cross(Vector((random.random()-.5,random.random()-.5,1))).normalized();k=s*random.uniform(.6,1.2);j=len(v);v+=[p-a*k,p+b*k*.45,p+a*k,p-b*k*.45];f.append((j,j+1,j+2,j+3))
    me=bpy.data.meshes.new('l');me.from_pydata(v,[],f);me.update();return add(me,m)
def camera(target,W,ratio=.72):
    cd=bpy.data.cameras.new('c');cam=bpy.data.objects.new('c',cd);col.objects.link(cam);S.camera=cam;T=Vector(target);az,el,d=math.radians(28),math.radians(24),46
    cam.location=T+Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))*d;cam.rotation_euler=(T-cam.location).to_track_quat('-Z','Y').to_euler();cd.sensor_width=36;cd.lens=36*d/19.2;cd.clip_end=200
    S.render.resolution_x=W;S.render.resolution_y=int(W*ratio);S.render.film_transparent=True;S.render.image_settings.file_format='PNG';S.render.image_settings.color_mode='RGBA';bpy.context.view_layer.update();return cam
def spot(p):
    q=w2c(S,S.camera,Vector(p));return [round(q.x,5),round(1-q.y,5)]
def engine(samples):
    S.render.engine='CYCLES';C=S.cycles;C.samples=samples;C.use_denoising=True;C.denoiser='OPENIMAGEDENOISE';C.max_bounces=8;C.transparent_max_bounces=16;C.use_adaptive_sampling=True;C.sample_clamp_indirect=6
    p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='METAL';p.get_devices()
    for q in p.devices:q.use=q.type=='METAL'
    S.render.use_persistent_data=True;C.device='GPU';S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast'
L_={}
def lights():
    wd=bpy.data.worlds.new('w');S.world=wd;wd.use_nodes=True
    s=bpy.data.lights.new('sun','SUN');o=bpy.data.objects.new('sun',s);col.objects.link(o)
    f=bpy.data.lights.new('fill','AREA');f.shape='RECTANGLE';f.size=f.size_y=14;g=bpy.data.objects.new('fill',f);col.objects.link(g);g.location=(-14,-16,16);g.rotation_euler=Vector((14,16,-14)).to_track_quat('-Z','Y').to_euler()
    L_.update(bg=wd.node_tree.nodes['Background'],sun=o,fill=g)
ST={'day':('#cfe0f2',.95,4.2,'#fff1dc',(.75,1,-1.25),.035,500,.12),'dusk':('#9a93b8',.5,2.8,'#ff9a5c',(1.4,.75,-.5),.05,320,.25),
'night':('#4a6396',.34,.75,'#a9c2ff',(.75,1,-1.1),.06,170,.45),'grey':('#c3ccd3',.85,.5,'#e8eef2',(.3,.6,-1.6),.9,500,-.12)}
def lit(s):
    wc,ws,se,sc,sd,sa,fe,ex=ST[s];L_['bg'].inputs[0].default_value=hexc(wc);L_['bg'].inputs[1].default_value=ws;sun=L_['sun'];sun.data.energy=se;sun.data.color=hexc(sc)[:3];sun.data.angle=sa;sun.rotation_euler=Vector(sd).to_track_quat('-Z','Y').to_euler();L_['fill'].data.energy=fe;L_['fill'].data.color=hexc(wc)[:3];S.view_settings.exposure=ex
def render(path):
    S.render.filepath=path;bpy.ops.render.render(write_still=True);print('DONE',path,flush=True)
