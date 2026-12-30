"""Shared Blender kit for the training cards: materials, shapes, lights, camera and a road cyclist.

Run with ~/.cache/ha-art-venv/bin/python (bpy 5.3.1). Units are free; the cyclist is in metres and takes a scale.
World: x is right in the picture, y goes away from the viewer, z is up.

  import kit; kit.start()
  kit.cyclist(at=(0,0,0), heading=0, pitch=0, crank=0, fresh=1, jersey="#e9b43a", scale=1)
  kit.camera(target, width_in_units, px_wide, ratio); kit.lights(); kit.look("day"); kit.render("out.png", 48)
"""
import bpy, math, random, sys
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view as w2c

M = {}
def start(seed=7):
    global S, col
    random.seed(seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene; col = S.collection; M.clear(); LIGHTS.clear()

def hexc(h):
    c = [int(h[i:i+2], 16)/255 for i in (1, 3, 5)]
    return [x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in c]+[1]

def mat(name, c, r=.6, m=0, bump=0, scale=40, var=0, coat=0, emit=None, es=0):
    if name in M: return M[name]
    a = M[name] = bpy.data.materials.new(name); a.use_nodes = True
    n, l = a.node_tree.nodes, a.node_tree.links; b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = hexc(c); b.inputs['Roughness'].default_value = r
    b.inputs['Metallic'].default_value = m; b.inputs['Coat Weight'].default_value = coat
    if emit: b.inputs['Emission Color'].default_value = hexc(emit); b.inputs['Emission Strength'].default_value = es
    if bump or var:
        t = n.new('ShaderNodeTexCoord'); z = n.new('ShaderNodeTexNoise')
        z.inputs['Scale'].default_value = scale; z.inputs['Detail'].default_value = 6; l.new(t.outputs['Object'], z.inputs['Vector'])
        if bump:
            u = n.new('ShaderNodeBump'); u.inputs['Strength'].default_value = bump; u.inputs['Distance'].default_value = .02
            l.new(z.outputs['Fac'], u.inputs['Height']); l.new(u.outputs['Normal'], b.inputs['Normal'])
        if var:
            x = n.new('ShaderNodeHueSaturation'); x.inputs['Color'].default_value = hexc(c); k = n.new('ShaderNodeMapRange')
            for key, v in (('To Min', 1-var), ('To Max', 1+var), ('From Min', .3), ('From Max', .7)): k.inputs[key].default_value = v
            l.new(z.outputs['Fac'], k.inputs['Value']); l.new(k.outputs['Result'], x.inputs['Value']); l.new(x.outputs['Color'], b.inputs['Base Color'])
    return a

def add(me, m, bev=0, seg=3, smooth=False, par=None):
    o = bpy.data.objects.new('o', me); col.objects.link(o)
    if m: me.materials.append(m)
    if bev: b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = seg; b.limit_method = 'ANGLE'
    if smooth or bev:
        for p in me.polygons: p.use_smooth = True
        if bev: o.modifiers.new('w', 'WEIGHTED_NORMAL')
    if par: o.parent = par
    return o

def mesh(v, f, m, **k):
    me = bpy.data.meshes.new('m'); me.from_pydata([tuple(p) for p in v], [], f); me.update(); return add(me, m, **k)

def box(x0, x1, y0, y1, z0, z1, m, bev=.012, par=None):
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    return mesh(v, [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)], m, bev=bev, par=par)

def cyl(p, r, h, m, r2=None, axis='Z', seg=32, bev=0, par=None):
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, location=p,
        rotation={'Z': (0,0,0), 'X': (0,math.pi/2,0), 'Y': (math.pi/2,0,0)}[axis])
    o = bpy.context.object; o.data.materials.append(m)
    for q in o.data.polygons: q.use_smooth = len(q.vertices) < 5
    if bev: b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = 3
    if par: o.parent = par
    return o

def ball(p, r, m, rot=None, seg=28, par=None):
    r = (r, r, r) if isinstance(r, (int, float)) else r
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg//2, radius=1, location=p)
    o = bpy.context.object; o.scale = r; o.data.materials.append(m)
    if rot: o.rotation_euler = rot
    for q in o.data.polygons: q.use_smooth = True
    if par: o.parent = par
    return o

def tube(pts, r, m, par=None, smooth=False, cyclic=False):
    """A line with a thickness: one radius, or one for each point. Its ends are round."""
    c = bpy.data.curves.new('t', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = 1; c.bevel_resolution = 5; c.use_fill_caps = True
    rs = r if isinstance(r, (list, tuple)) else [r]*len(pts)
    s = c.splines.new('NURBS' if smooth else 'POLY'); s.points.add(len(pts)-1); s.use_cyclic_u = cyclic
    if smooth: s.order_u = 3; s.use_endpoint_u = True; s.resolution_u = 8
    for i, p in enumerate(pts): s.points[i].co = (*p, 1); s.points[i].radius = rs[i]
    o = bpy.data.objects.new('t', c); col.objects.link(o); c.materials.append(m)
    if par: o.parent = par
    return o

def limb(a, b, radii, m, par):
    """A limb with round ends: its radii at even distances from a to b, so it can have muscles."""
    a, b = Vector(a), Vector(b); n = len(radii)-1; fine = []
    for i in range(n*4+1):
        k, t = min(i//4, n-1), i/4-min(i//4, n-1); g = lambda q: radii[max(0, min(n, q))]
        fine.append(.5*(2*g(k)+(g(k+1)-g(k-1))*t+(2*g(k-1)-5*g(k)+4*g(k+1)-g(k+2))*t*t+(3*g(k)-g(k-1)-3*g(k+1)+g(k+2))*t**3))
    ball(a, fine[0], m, par=par, seg=24); ball(b, fine[-1], m, par=par, seg=24)
    tube([a.lerp(b, i/(n*4)) for i in range(n*4+1)], fine, m, par=par)

def leaves(c, r, n, m, s=.09, flat=1):
    v, f = [], []
    for _ in range(n):
        d = Vector([random.gauss(0, 1) for _ in range(3)]).normalized()*(random.random()**.4)
        p = Vector([c[i]+d[i]*r[i] for i in range(3)])
        a = Vector((random.gauss(0,1), random.gauss(0,1), random.gauss(0,flat))).normalized()
        b = a.cross(Vector((random.random()-.5, random.random()-.5, 1))).normalized(); k = s*random.uniform(.6, 1.2); j = len(v)
        v += [p-a*k, p+b*k*.45, p+a*k, p-b*k*.45]; f.append((j, j+1, j+2, j+3))
    return mesh(v, f, m)

def plate(a, b, r, z0, z1, m, bev=.03, turn=0):
    """A flat plate with round corners, a and b its half sizes, turned around z."""
    v = []; c, s = math.cos(turn), math.sin(turn)
    for cx, cy, t0 in ((a-r, b-r, 0), (r-a, b-r, 90), (r-a, r-b, 180), (a-r, r-b, 270)):
        for i in range(17):
            t = math.radians(t0+i*5.625); x, y = cx+r*math.cos(t), cy+r*math.sin(t); v.append((x*c-y*s, x*s+y*c))
    n = len(v)
    return mesh([(x, y, z0) for x, y in v]+[(x, y, z1) for x, y in v],
        [tuple(range(n))[::-1], tuple(range(n, 2*n))]+[(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)], m, bev=bev)

def blade(pts, m, par=None, n=20):
    """An aero tube: at each point (place, depth along the bike, width), with an oval section."""
    v, P = [], [Vector(p) for p, _, _ in pts]
    for i, (p, deep, wide) in enumerate(pts):
        d = (P[min(i+1, len(P)-1)]-P[max(i-1, 0)]).normalized(); side = Vector((0, 1, 0)); side = (side-d*side.dot(d)).normalized(); up = d.cross(side)
        for k in range(n): a = 2*math.pi*k/n; v.append(P[i]+up*deep*math.sin(a)+side*wide*math.cos(a))
    q = len(pts); f = [(i*n+k, i*n+(k+1)%n, (i+1)*n+(k+1)%n, (i+1)*n+k) for i in range(q-1) for k in range(n)]
    return mesh(v, f+[tuple(range(n))[::-1], tuple(range((q-1)*n, q*n))], m, smooth=True, par=par)

# ---- the cyclist ----

def joint(a, b, la, lb, way):
    """The knee or elbow between a and b, bent towards `way`."""
    a, b, way = Vector(a), Vector(b), Vector(way); d = b-a; L = min(d.length, la+lb-.001); u = d.normalized()
    x = (la*la-lb*lb+L*L)/(2*L); h = math.sqrt(max(0, la*la-x*x)); side = (way-u*way.dot(u)).normalized()
    return a+u*x+side*h

def cyclist(at=(0,0,0), heading=0, pitch=0, crank=0, fresh=1, jersey="#f3f3f1", accent="#d3202f", frame="#f0f0ee", rim=None, trim="#17191c", second="#1f8a4c", helmet="#f3f3f1", scale=1, resting=False, name=None, lean=0, trainer=False, human=True):
    """A road cyclist riding along +x. `heading` turns to the left and `pitch` is uphill, both in degrees. `crank` is in
    turns, and 0 to 1 loops without a seam. `fresh` is 1 for strong and 0 for tired; the hands are on the hoods. `lean` tips him to the left. Returns its parent object."""
    root = bpy.data.objects.new('cyclist', None); col.objects.link(root); K = dict(par=root); tag = (name or jersey)+trim+accent+helmet
    J, A = mat('jersey'+tag, jersey, .62, bump=.05, scale=90), mat('accent'+tag, accent, .5)
    F, RIM = mat('frame'+tag, frame, .22, .1, coat=1), mat('rim'+tag, rim or "#17191c", .3, .2, coat=.6)
    T, G, HM = mat('trim'+tag, trim, .6), mat('second'+tag, second, .55), mat('helmet'+tag, helmet, .28, coat=.7)
    shoe, sole, hair = mat('shoe', '#f1f1ef', .3, coat=.5), mat('sole', '#17181a', .4), mat('hair', '#b98d4f', .8)
    skin, bib, tyre = mat('skin', '#c98f6c', .5), mat('bib', '#1a1c20', .7), mat('tyre', '#141516', .8)
    metal, sock, lens = mat('metal', '#b9bec2', .28, .9), mat('sock', '#eef0ef', .7), mat('lens', '#0b0d10', .08, .2, coat=1)
    R = .335; rear, front, bb = Vector((-.41, 0, R)), Vector((.58, 0, R)), Vector((0, 0, .27)); w = crank*2*math.pi
    # wheels: 2.5 turns for one of the crank, and 12 spokes, so the last picture runs into the first
    for hub in ((front,) if trainer else (rear, front)):
        ring = lambda r: [(hub.x+r*math.cos(i*math.pi/28), 0, hub.z+r*math.sin(i*math.pi/28)) for i in range(56)]
        tube(ring(R-.012), .0135, tyre, cyclic=True, **K)
        for y in (-1, 1):  # a deep carbon rim: two walls that meet the tyre
            v = [(hub.x+q*math.cos(i*math.pi/32), y*w_, hub.z+q*math.sin(i*math.pi/32)) for q, w_ in ((R-.022, .012), (R-.045, .0135), (R-.075, .006)) for i in range(64)]
            mesh(v, [(j*64+i, j*64+(i+1)%64, (j+1)*64+(i+1)%64, (j+1)*64+i) for j in range(2) for i in range(64)], RIM, smooth=True, **K)
        cyl(hub, .022, .09, metal, axis='Y', seg=16, **K)
        for i in range(12):
            t = (0 if trainer else -w*2.5)+i*math.pi/6; tube([(hub.x, (-1)**i*.025, hub.z), (hub.x+(R-.074)*math.cos(t), 0, hub.z+(R-.074)*math.sin(t))], .0026, metal, **K)
    # frame
    seat, head, low, saddle = Vector((-.135, 0, .74)), Vector((.405, 0, .855)), Vector((.435, 0, .70)), Vector((-.175, 0, .965))
    blade([(bb+Vector((-.012, 0, .01)), .030, .021), (bb.lerp(seat, .5), .024, .014), (seat, .021, .013)], T, **K)
    blade([(seat+Vector((-.004, 0, -.02)), .019, .013), (seat.lerp(head, .5), .017, .013), (head+Vector((0, 0, -.02)), .022, .016)], F, **K)
    blade([(bb, .034, .024), (bb.lerp(low, .45), .038, .019), (low+Vector((-.008, 0, .02)), .034, .017)], F, **K)
    blade([(low+Vector((.004, 0, -.02)), .030, .019), (low.lerp(head, .5), .027, .018), (head+Vector((-.002, 0, .012)), .025, .018)], F, **K)
    blade([(bb+Vector((-.002, 0, -.002)), .0355, .0252), (bb.lerp(low, .30), .0385, .0212)], T, **K); blade([(bb.lerp(low, .315), .0385, .0210), (bb.lerp(low, .345), .0386, .0208)], A, **K)
    blade([(seat+Vector((0, 0, -.03)), .018, .011), (saddle+Vector((.004, 0, -.02)), .015, .009)], bib, **K); drop = bb.lerp(seat, .66)
    for s in (-1, 1):
        blade([(rear+Vector((0, s*.055, 0)), .010, .006), (rear.lerp(bb, .55)+Vector((0, s*.047, -.006)), .015, .008), (bb+Vector((-.03, s*.03, 0)), .020, .009)], T, **K)
        blade([(rear+Vector((0, s*.055, 0)), .009, .005), (rear.lerp(drop, .6)+Vector((0, s*.045, .012)), .010, .006), (drop+Vector((0, s*.014, 0)), .014, .007)], T, **K)
        blade([(low+Vector((.004, s*.032, -.03)), .026, .010), ((.497, s*.047, .53), .022, .008), (front+Vector((0, s*.05, 0)), .011, .006)], F, **K)
    blade([((.415, -.034, .665), .026, .014), ((.415, .034, .665), .026, .014)], F, **K)
    for s in (-1, 1):  # accent on fork and seat tube
        blade([((.5135, s*.0488, .445), .0195, .0080), ((.565, s*.0498, .365), .0125, .0065)], T, **K); blade([((.5080, s*.0486, .458), .0200, .0082), ((.5125, s*.0488, .447), .0197, .0081)], A, **K)
    blade([(saddle+Vector((-.13, 0, .016)), .012, .062), (saddle+Vector((-.03, 0, .010)), .013, .042), (saddle+Vector((.13, 0, .008)), .009, .017)], bib, **K)
    blade([((.402, 0, .872), .020, .019), ((.41, 0, .905), .018, .018), ((.50, 0, .922), .013, .017)], bib, **K)  # one piece with the bar
    for s in (-1, 1): blade([((.498, 0, .922), .016, .010), ((.500, s*.10, .924), .018, .008), ((.500, s*.19, .925), .013, .011)], bib, **K)
    for s in (-1, 1):
        tube([(.50, s*.19, .925), (.565, s*.198, .925), (.605, s*.205, .87), (.572, s*.212, .80), (.49, s*.22, .79)], .0125, bib, smooth=True, **K)
        blade([((.535, s*.197, .928), .016, .014), ((.585, s*.200, .940), .020, .016), ((.622, s*.200, .968), .019, .014), ((.632, s*.200, .995), .010, .011)], bib, **K)
        tube([(.622, s*.202, .955), (.640, s*.206, .90), (.628, s*.210, .845)], .0055, metal, smooth=True, **K)  # brake lever
    ball((.13, 0, .47), (.032, .031, .085), T, rot=(0, .62, 0), **K)  # bottle
    # drivetrain, on the right side
    cyl(bb+Vector((0, -.062, 0)), .086, .006, T, axis='Y', seg=40, **K)
    if not trainer: cyl(rear+Vector((0, -.045, 0)), .045, .02, metal, axis='Y', seg=24, **K)
    for s in (1, -1): tube([(bb.x, -.062, bb.z+s*.09), (rear.x, -.05, rear.z+s*.045)], .004, tyre, **K)
    def done():
        root.location = at; root.scale = (scale,)*3
        root.rotation_euler = (Matrix.Rotation(math.radians(heading), 3, 'Z') @ Matrix.Rotation(-math.radians(pitch), 3, 'Y') @ Matrix.Rotation(-math.radians(lean), 3, 'X')).to_euler(); return root
    if human:  # a real body, see human.py; what follows below is the old one, made of simple shapes
        import human as H; H.dress(sys.modules[__name__], root, bb, w, fresh, resting, J, A, T, G, HM, bib, skin, shoe, sole, sock, mat('shield', '#2a1216', .06, .55, coat=1), metal); return done()
    # rider
    tired = 1-fresh; bob = math.sin(w*2)*.006*(1+tired); roll = math.sin(w)*.010*(1+tired*1.6); hip = Vector((-.15, 0, 1.01)); chest = Vector((.285-.015*tired, roll, 1.262-.022*tired+bob)); neck = chest+Vector((.092, -roll*.4, .052))
    skull = chest+Vector((.205-.012*tired, -roll*.6, .150-.075*tired))
    for s, off in ((-1, 0), (1, math.pi)):  # right leg first: it is the near one when riding to the right
        t = -w+off; pedal = bb+Vector((.17*math.cos(t), s*.115, .17*math.sin(t))); down = .25*math.cos(t)
        if resting and s == -1: pedal = Vector((.02, -.27, .03)); down = 0
        else: tube([bb+Vector((0, s*.075, 0)), Vector((pedal.x, s*.085, pedal.z))], .012, metal, **K); box(pedal.x-.035, pedal.x+.035, pedal.y-.04, pedal.y+.04, pedal.z-.01, pedal.z+.008, bib, .004, par=root)
        tilt = -.06-.13*down; heel = pedal+Vector((-.115, 0, .050-tilt*.35)); ankle = heel+Vector((.004, 0, .085)); toe = pedal+Vector((.075, 0, .030+tilt*.22))
        top = hip+Vector((.0, s*.078, -.03)); knee = joint(top, ankle, .435, .425, (1, s*.06, .15)); cuff = top.lerp(knee, .74)
        limb(top, cuff, [.082, .080, .071, .058], bib, root); limb(top.lerp(knee, .70), knee, [.0545, .0505, .0475], skin, root); d = (knee-top).normalized()
        tube([cuff-d*.034, cuff-d*.004], .0605, J, **K); tube([cuff-d*.044, cuff-d*.035], .0615, A, **K)
        limb(knee, ankle, [.0465, .0475, .0400, .0300, .0260], skin, root); back_ = Vector((-(knee.z-ankle.z), 0, knee.x-ankle.x)).normalized()
        ball(knee.lerp(ankle, .27)+back_*.017, (.036, .036, .095), skin, rot=(0, math.atan2(knee.x-ankle.x, knee.z-ankle.z), 0), **K)
        limb(ankle.lerp(knee, .36), ankle, [.0385, .0320, .0290], sock, root)
        side = Vector((0, 0, .012)); mid = heel.lerp(toe, .55)
        blade([(heel+side+Vector((-.022, 0, .006)), .016, .014), (heel+side, .034, .027), (mid+side+Vector((0, 0, .004)), .031, .032), (toe+side*.6+Vector((-.02, 0, 0)), .021, .036), (toe+side*.4+Vector((.028, 0, -.002)), .010, .020)], shoe, **K)
        blade([(heel+Vector((-.02, 0, -.013)), .007, .018), (mid+Vector((0, 0, -.015)), .006, .028), (toe+Vector((-.01, 0, -.012)), .006, .035), (toe+Vector((.030, 0, -.004)), .005, .018)], sole, **K)
        ball(mid+side+Vector((.0, s*.030, .008)), (.012, .006, .012), sole, seg=12, **K)
    # back: a lofted, rounded shape from hips to neck
    spine = [(hip+Vector((-.050, 0, -.02)), .078, .112), (hip+Vector((-.015, 0, .050)), .098, .130), (hip.lerp(chest, .35)+Vector((-.030, 0, .060)), .092, .124), (hip.lerp(chest, .7)+Vector((-.030, 0, .046)), .100, .146), (chest+Vector((-.004, 0, .008)), .094, .158), (neck, .052, .062)]
    P = [p for p, _, _ in spine]; v, f, n = [], [], 56; steps = 12; rows = (len(spine)-1)*steps+1
    def cat(a, b, c, d, t): return .5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3)
    line = []
    for q in range(rows):
        i, t = min(q//steps, len(spine)-2), q/steps; t -= i; g = lambda k: spine[max(0, min(len(spine)-1, k))]
        line.append(tuple(cat(g(i-1)[j], g(i)[j], g(i+1)[j], g(i+2)[j], t) for j in range(3)))
    for q, (p, h, wd) in enumerate(line):
        d = (line[min(q+1, rows-1)][0]-line[max(q-1, 0)][0]).normalized(); up = Vector((-d.z, 0, d.x))
        for k in range(n):  # The rings are slanted, so the lines of the kit run down towards the belly.
            a = 2*math.pi*k/n; z = max(0, min(rows-1.001, q-math.sin(a)*4*math.sin(math.pi*q/(rows-1)))); j = int(z); (p, h, wd), (p2, h2, wd2) = line[j], line[j+1]; t = z-j
            v.append(p.lerp(p2, t)+up*(h+(h2-h)*t)*math.sin(a)+Vector((0, (wd+(wd2-wd)*t)*math.cos(a), 0)))
    f = [(q*n+k, q*n+(k+1)%n, (q+1)*n+(k+1)%n, (q+1)*n+k) for q in range(rows-1) for k in range(n)]+[tuple(range(n))[::-1], tuple(range((rows-1)*n, rows*n))]
    me = bpy.data.meshes.new('torso'); me.from_pydata([tuple(p) for p in v], [], f); me.update(); torso = add(me, J, smooth=True, par=root)
    for m_ in (A, bib, T, G): me.materials.append(m_)
    for i, q in enumerate(me.polygons):  # white above, black towards the hips and the belly, thin stripes on the chest
        if i >= (rows-1)*n: continue
        row, up = i//n, math.sin(2*math.pi*(i % n+.5)/n); edge = 22
        q.material_index = 2 if row < steps*.95 else 3 if row < edge else 1 if row < edge+1 else 1 if 41 <= row < 42 else 3 if 42 <= row < 44 else 4 if 44 <= row < 45 else 3 if row >= 57 else 0
    for s in (-1, 1):
        sh = chest+Vector((-.004, s*.138, .004)); hand = Vector((.566, s*.198, .978)); elbow = joint(sh, hand, .285, .262, (-.3, s*.30, -1)); cuff = sh.lerp(elbow, .80); d = (elbow-sh).normalized()
        limb(sh, cuff, [.056, .0515, .0455, .0405], J, root); limb(sh.lerp(elbow, .74), elbow, [.0385, .0365, .0335], skin, root)
        tube([cuff-d*.060, cuff+d*.004], .0432, T, **K); tube([cuff-d*.072, cuff-d*.061], .0445, A, **K)
        limb(elbow, hand+Vector((-.02, 0, .004)), [.0340, .0365, .0300, .0235, .0205], skin, root)
        ball(hand+Vector((.004, 0, .010)), (.040, .026, .021), T, rot=(0, -.15, 0), **K); ball(hand+Vector((-.002, 0, .021)), (.024, .019, .013), J, **K)  # mitts, with fingers around the hoods
        for k in range(3): x = hand.x+.016+k*.0165; tube([(x-.006, hand.y+s*.012, hand.z+.018-k*.001), (x+.006, hand.y+s*.026, hand.z+.004), (x+.004, hand.y+s*.020, hand.z-.020), (x-.004, hand.y+s*.006, hand.z-.026)], .0078, skin, smooth=True, **K)
        tube([(hand.x-.004, hand.y-s*.014, hand.z+.016), (hand.x+.024, hand.y-s*.026, hand.z+.004), (hand.x+.036, hand.y-s*.020, hand.z-.012)], .0085, skin, smooth=True, **K)
    # head: a face, hair below the helmet, shield glasses
    H_ = bpy.data.objects.new('head', None); col.objects.link(H_); H_.parent = root; H_.location = skull; H_.rotation_euler = (0, .10+.22*tired, 0); Q = dict(par=H_)
    limb(neck+Vector((-.012, 0, -.02)), skull+Vector((-.028, 0, -.055)), [.050, .046, .048], skin, root)
    ball((0, 0, .004), (.088, .069, .098), skin, **Q); ball((.036, 0, -.062), (.050, .046, .046), skin, **Q); ball((.066, 0, -.088), (.024, .026, .020), skin, **Q)
    blade([((.080, 0, -.004), .010, .008), ((.099, 0, -.034), .012, .011), ((.090, 0, -.046), .006, .010)], skin, **Q); ball((.083, 0, -.066), (.012, .020, .005), mat('lips', '#a8604d', .6), seg=14, **Q)
    for s in (-1, 1): ball((-.008, s*.069, -.022), (.017, .008, .027), skin, rot=(0, .2, 0), seg=16, **Q)
    v = []  # one curved shield, from ear to ear
    for z, x in ((.024, .000), (.010, .006), (-.012, .004), (-.030, -.006)): v += [(.094*math.cos(a)+x+.004, .079*math.sin(a), z-.012*abs(math.sin(a))) for a in [math.radians(-78+156*i/20) for i in range(21)]]
    o = mesh(v, [(j*21+i, j*21+i+1, (j+1)*21+i+1, (j+1)*21+i) for j in range(3) for i in range(20)], mat('shield', '#2a1216', .06, .55, coat=1), smooth=True, **Q); k = o.modifiers.new('s', 'SOLIDIFY'); k.thickness = .004
    tube(v[:21], .0032, HM, **Q)
    rnd = random.Random(3)
    for i in range(46):  # hair, out from under the helmet
        s = 1 if i % 2 else -1; a = rnd.uniform(.05, 1); x, y = .035-.125*a, s*.074*math.sqrt(max(.04, 1-((.035-.125*a)/.10)**2)); z = .022-rnd.uniform(0, .02)
        tube([(x, y*.95, z+.012), (x-.012, y*1.05, z-.014), (x-.026-rnd.uniform(0, .012), y*1.10, z-.030-rnd.uniform(0, .014))], [.0065, .0058, .0018], hair, smooth=True, **Q)
    rings = [(.124, .062, .022, .018), (.112, .060, .048, .040), (.080, .058, .072, .064), (.030, .056, .086, .080), (-.030, .054, .089, .083), (-.085, .050, .080, .070), (-.130, .044, .060, .049), (-.160, .037, .034, .028), (-.170, .034, .012, .012)]; v = []; n = 40
    for x, z, w_, t_ in rings:
        for k in range(n): a = 2*math.pi*k/n; q = math.sin(a); v.append((x, w_*math.cos(a), z+(t_*q if q > 0 else (.030+.010*abs(math.cos(a)))*q*min(1, t_/.05))))
    me = bpy.data.meshes.new('helmet'); me.from_pydata(v, [], [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(len(rings)-1) for k in range(n)]+[tuple(range(n))[::-1], tuple(range((len(rings)-1)*n, len(rings)*n))]); me.update()
    o = add(me, HM, smooth=True, par=H_); o.modifiers.new('s', 'SUBSURF').render_levels = 1
    def skinpoint(x, y, lift):  # a place on the helmet
        i = next(i for i in range(len(rings)-1) if rings[i+1][0] <= x); a_, b_ = rings[i], rings[i+1]; t = (a_[0]-x)/(a_[0]-b_[0]); z, w_, t_ = [a_[j]+(b_[j]-a_[j])*t for j in (1, 2, 3)]
        return Vector((x, y*w_, z+t_*math.sqrt(max(0, 1-y*y))+lift))
    for y, x0, x1, wide in ((0, .092, .020, .011), (0, -.010, -.085, .012), (.36, .082, .012, .010), (-.36, .082, .012, .010), (.36, -.018, -.100, .011), (-.36, -.018, -.100, .011), (.68, .055, -.012, .009), (-.68, .055, -.012, .009), (.68, -.035, -.105, .009), (-.68, -.035, -.105, .009)):
        tube([skinpoint(x0+(x1-x0)*t, y, -.004) for t in (0, .2, .5, .8, 1)], [.002, wide*.8, wide, wide*.8, .002], sole, smooth=True, **Q)
    for y in (-.90, .90): tube([skinpoint(x, y, 0) for x in (.085, .045, 0, -.045, -.085, -.120)], .0042, A, smooth=True, **Q)
    for s in (-1, 1): tube([(.028, s*.074, .030), (.012, s*.070, -.030), (.040, s*.040, -.092)], .003, sole, smooth=True, **Q)
    root.location = at; root.scale = (scale,)*3
    root.rotation_euler = (Matrix.Rotation(math.radians(heading), 3, 'Z') @ Matrix.Rotation(-math.radians(pitch), 3, 'Y') @ Matrix.Rotation(-math.radians(lean), 3, 'X')).to_euler()
    return root

def remove(root):
    for o in list(root.children_recursive)+[root]:
        d = o.data; bpy.data.objects.remove(o)
        if d and d.users == 0: (bpy.data.meshes if isinstance(d, bpy.types.Mesh) else bpy.data.curves).remove(d)

# ---- camera, light, render ----

def camera(target, width, px, ratio=.72, el=24, az=0, d=46):
    cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); col.objects.link(cam); S.camera = cam
    T, a, e = Vector(target), math.radians(az), math.radians(el)
    cam.location = T+Vector((math.sin(a)*math.cos(e), -math.cos(a)*math.cos(e), math.sin(e)))*d
    cam.rotation_euler = (T-cam.location).to_track_quat('-Z', 'Y').to_euler(); cd.sensor_width = 36; cd.lens = 36*d/width; cd.clip_end = 300
    S.render.resolution_x = px; S.render.resolution_y = round(px*ratio); S.render.film_transparent = True
    S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; bpy.context.view_layer.update(); return cam

def where(p):
    """A place in the picture, as shares of its width and height from the top left."""
    q = w2c(S, S.camera, Vector(p)); return [round(q.x, 5), round(1-q.y, 5)]

LIGHTS = {}
LAMPS = []  # Points that only shine at dusk and night: add with lamp().
#        world colour, strength, sun energy, colour, direction, softness, fill, lamps, emission, exposure
ST = {'day': ('#cfe0f2', .95, 4.2, '#fff1dc', (.75, 1, -1.25), .035, 500, 0, 0, .12),
      'dusk': ('#9a93b8', .5, 2.8, '#ff9a5c', (1.4, .75, -.5), .05, 320, 1, 12, .25),
      'night': ('#4a6396', .34, .75, '#a9c2ff', (.75, 1, -1.1), .06, 170, 1, 12, .45),
      'grey': ('#c3ccd3', .85, .5, '#e8eef2', (.3, .6, -1.6), .9, 500, .3, 5, -.12)}

def light(kind, e, c, loc=(0,0,0), rot=None, size=1):
    L = bpy.data.lights.new('l', kind); L.color = hexc(c)[:3]; L.energy = e; o = bpy.data.objects.new('l', L); col.objects.link(o); o.location = loc
    if rot: o.rotation_euler = Vector(rot).to_track_quat('-Z', 'Y').to_euler()
    if kind == 'SUN': L.angle = size
    elif kind == 'AREA': L.shape = 'RECTANGLE'; L.size, L.size_y = size
    else: L.shadow_soft_size = size
    return o

def lamp(loc, e=20, c='#ffbf80', size=.06): o = light('POINT', e, c, loc, size=size); o['e'] = e; LAMPS.append(o); return o

def lights():
    LIGHTS['sun'] = light('SUN', 1, '#ffffff', rot=(1, 1, -1), size=.03)
    LIGHTS['fill'] = light('AREA', 1, '#ffffff', (-14, -16, 16), (14, 16, -14), (14, 14))
    w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True

def look(name):
    wc, ws, se, sc, sd, sa, fe, le, em, ex = ST[name]; bg = S.world.node_tree.nodes['Background']
    bg.inputs[0].default_value = hexc(wc); bg.inputs[1].default_value = ws; sun, fill = LIGHTS['sun'], LIGHTS['fill']
    sun.data.energy = se; sun.data.color = hexc(sc)[:3]; sun.data.angle = sa; sun.rotation_euler = Vector(sd).to_track_quat('-Z', 'Y').to_euler()
    fill.data.energy = fe; fill.data.color = hexc(wc)[:3]
    for o in LAMPS: o.data.energy = o['e']*le
    for n, m in M.items():
        if n.startswith('glow'): m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = em
    S.view_settings.exposure = ex

READY = []
def setup():
    """Once for each start(): looking for the graphics card takes longer than a small picture."""
    S.render.engine = 'CYCLES'; C = S.cycles; C.use_denoising = True; C.denoiser = 'OPENIMAGEDENOISE'
    C.max_bounces = 6; C.transparent_max_bounces = 12; C.use_adaptive_sampling = True; C.sample_clamp_indirect = 6
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for q in p.devices: q.use = q.type == 'METAL'
    S.render.use_persistent_data = True; C.device = 'GPU'; S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'

def render(path, samples=48):
    if READY != [S.as_pointer()]: setup(); READY[:] = [S.as_pointer()]
    S.cycles.samples = samples; S.render.filepath = str(path); bpy.ops.render.render(write_still=True)
