"""python riders.py <light:rider,...> <frames> <width> <samples> <out>   rider: behind, pace, ahead, grey. One turn of the crank."""
import sys,os,json,math
sys.dont_write_bytecode=True;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import kit,shine,looks
jobs=[j.split(':') for j in sys.argv[1].split(',')];N=int(sys.argv[2]);W=int(sys.argv[3]);SMP=int(sys.argv[4]);OUT=os.path.abspath(sys.argv[5]);H=round(W*.72)
ONLY=[int(x) for x in sys.argv[6].split(',')] if len(sys.argv)>6 else range(N)
kit.start();kit.lights();GOLD=any(w in('ahead','mask') for _,w in jobs)
if GOLD:shine.studio()
f=kit.box(-7,7,-2.05,1.25,-.03,0,kit.mat('road','#45494e',.9),0);f.is_shadow_catcher=True
kit.camera((0,.1,-.55),19.2,W,.72,24,28)
q=[kit.where((x,y,z)) for x in(-1.6,3.1) for y in(-.95,1.2) for z in(-.02,2.75)]
x0,x1=math.floor(min(p[0] for p in q)*W)/W,math.ceil(max(p[0] for p in q)*W)/W;y0,y1=math.floor(min(p[1] for p in q)*H)/H,math.ceil(max(p[1] for p in q)*H)/H
r=kit.S.render;r.use_border=r.use_crop_to_border=True;r.border_min_x,r.border_max_x,r.border_min_y,r.border_max_y=x0,x1,1-y1,1-y0
json.dump({'crop':[round(v,5) for v in(x0,y0,x1-x0,y1-y0)],'foot':kit.where((0,-.4,0)),'head':kit.where((.4,-.4,2.45)),'lamp':kit.where((1.0,-.4,1.38))},open(OUT+'/rider.json','w'))
looks.key((0,-.4,1.2),1)
for s,who in jobs:
    kit.look(s)
    if GOLD:shine.studio_light(s)
    looks.KEY.data.energy={'day':0,'dusk':150,'night':170}[s]
    if s=='night':kit.S.view_settings.exposure+=.45
    for i in ONLY:
        path=f'{OUT}/r-{who}-{s}-{i:02d}.png'
        if os.path.exists(path):continue
        c=looks.rider(who,(0,-.4,0),i/N,1.55)
        if who=='mask':f.hide_render=True;kit.S.view_settings.exposure=0
        kit.render(path+'.tmp.png',4 if who=='mask' else SMP);os.rename(path+'.tmp.png',path);kit.remove(c)
print('DONE',flush=True)
