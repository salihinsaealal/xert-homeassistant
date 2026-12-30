"""A real human body for kit.cyclist: the MakeHuman base mesh (CC0, see body/makehuman), dressed by cutting the skin into kit, and posed on the bike.
Everything is in the bike's metres: x forward, y to the rider's left, z up. rest() is made once, pose() for each picture."""
import bpy, bmesh, json, math, os, numpy as np
from mathutils import Vector, Matrix
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'body', 'makehuman')
SKIN, JERSEY, ACCENT, TRIM, SECOND, BIB, SOCK, GLOVE, HAIR = range(9); TALL = 1.80
MIX = {'caucasian-male-young': .45, 'asian-male-young': .55, 'universal-male-young-averagemuscle-minweight': .5, 'universal-male-young-maxmuscle-minweight': .3, 'universal-male-young-maxmuscle-averageweight': .2, 'male-young-averagemuscle-minweight-idealproportions': .6}
R_ = None
unit = lambda v: v/np.linalg.norm(v)
def rest():
    global R_
    if R_: return R_
    v, faces, group, where_ = [], [], None, {}
    for l in open(HERE+'/base.obj'):
        p = l.split()
        if not p: continue
        if p[0] == 'v': v.append([float(x) for x in p[1:4]])
        elif p[0] == 'g': group = p[1]
        elif p[0] == 'f':
            f = [int(x.split('/')[0])-1 for x in p[1:]]
            if group == 'body': faces.append(f)
            where_.setdefault(group, set()).update(f)
    v = np.array(v)
    for n, w in MIX.items():
        for l in open(f'{HERE}/{n}.target'):
            p = l.split()
            if len(p) == 4 and p[0] != '#': v[int(p[0])] += w*np.array([float(x) for x in p[1:]])
    body = np.array(sorted(where_['body'])); v = v[:, [2, 0, 1]]; low, high = v[body, 2].min(), v[body, 2].max(); v = (v-[0, 0, low])*TALL/(high-low)
    sk = json.load(open(HERE+'/default.mhskel')); bones = sk['bones']; J = {k: v[i].mean(0) for k, i in sk['joints'].items()}
    order = []
    def visit(b):
        if b not in order:
            if bones[b]['parent']: visit(bones[b]['parent'])
            order.append(b)
    for b in bones: visit(b)
    ix = {b: i for i, b in enumerate(order)}; head = np.array([J[bones[b]['head']] for b in order]); tail = np.array([J[bones[b]['tail']] for b in order]); parent = [ix.get(bones[b]['parent'], -1) for b in order]
    W = np.zeros((len(v), len(order)))
    for b, l in json.load(open(HERE+'/default_weights.mhw'))['weights'].items():
        for i, w in l: W[i, ix[b]] = w
    # cloth is smoother than skin: done before any cut, so the edges of the kit stay straight
    near = {}
    for f in faces:
        for a, b in zip(f, f[1:]+f[:1]): near.setdefault(a, set()).add(b); near.setdefault(b, set()).add(a)
    group = lambda names: W[:, [i for b, i in ix.items() if b.startswith(names)]].sum(1); bare = group(('lowerarm', 'wrist', 'metacarpal', 'finger', 'lowerleg', 'foot', 'toe', 'head', 'neck', 'jaw', 'eye', 'special', 'oculi', 'orbicul', 'temporal', 'tongue', 'levator', 'risor', 'oris'))
    soft = [i for i in body if bare[i] < .05]; nb = [list(near[i]) for i in soft]
    for _ in range(9): m_ = np.array([v[n].mean(0) for n in nb]); v[soft] += .5*(m_-v[soft])
    # one mesh with its weights, so that a cut also cuts the weights
    new = {o: i for i, o in enumerate(body)}; bm = bmesh.new(); dv = bm.verts.layers.deform.new(); vs = []
    for o in body:
        x = bm.verts.new(v[o])
        for b in np.nonzero(W[o])[0]: x[dv][int(b)] = W[o, b]
        vs.append(x)
    for f in faces: bm.faces.new([vs[new[i]] for i in f])
    H = lambda b: head[ix[b]]
    def part(names): s = {i for b, i in ix.items() if b.startswith(names)}; return lambda x: sum(w for b, w in x[dv].items() if b in s) > .5
    arm = {s: (lambda x, a=part(('upperarm', 'lowerarm', 'shoulder01', 'wrist', 'metacarpal', 'finger')), s=s: a(x) and x.co.y*s > 0) for s in (1, -1)}
    leg = {s: (lambda x, a=part(('upperleg', 'lowerleg', 'foot', 'toe')), s=s: a(x) and x.co.y*s > 0) for s in (1, -1)}
    limbs = part(('upperarm', 'lowerarm', 'wrist', 'metacarpal', 'finger', 'upperleg', 'lowerleg', 'foot', 'toe')); trunk = lambda x: not limbs(x)
    cuts = []
    def cut(name, p, n, who):
        n = unit(np.array(n, float)); fs = [f for f in bm.faces if all(who(x) for x in f.verts)]; g = set(fs)
        for f in fs: g.update(f.edges); g.update(f.verts)
        bmesh.ops.bisect_plane(bm, geom=list(g), plane_co=Vector(p), plane_no=Vector(n), dist=1e-5); cuts.append((name, np.array(p), n))
    T = {}
    for s, k in ((1, '.L'), (-1, '.R')):
        a, b, c = H('upperarm01'+k), H('lowerarm01'+k), H('wrist'+k); h, kn, an = H('upperleg01'+k), H('lowerleg01'+k), H('foot'+k)
        for t in (.60, .625, .80): cut('arm', a+(b-a)*t, b-a, arm[s])
        cut('glove', c-(c-b)*.06, c-b, arm[s])
        for t in (.665, .69, .80): cut('leg', h+(kn-h)*t, kn-h, leg[s])
        cut('sock', kn+(an-kn)*.60, an-kn, leg[s]); T[s] = (a, b, c, h, kn, an)
    neck, chest = H('neck01'), H('spine02'); hipz = H('upperleg01.L')[2]
    waist = (np.array([0, 0, hipz+.135]), unit(np.array([.10, 0, 1]))); collar = (neck+[0, 0, .022], unit(np.array([.62, 0, 1]))); pit = H('upperarm01.L')[2]-.135
    bands = [(np.array([0, 0, pit+d]), np.array([0, 0, 1.])) for d in (-.075, -.065, -.02, -.01)]
    cut('waist', *waist, trunk); cut('collar', *collar, trunk); cut('collar', collar[0]-collar[1]*.022, collar[1], trunk)
    for b in bands: cut('band', *b, trunk)
    bm.verts.ensure_lookup_table(); bm.normal_update()
    # which cloth is where
    side = lambda c, p, n: float(np.dot(np.array(c)-p, n)); toes = part(('foot', 'toe')); fing = part(tuple(f'finger{i}-{j}' for i in range(1, 6) for j in (2, 3))); hand = part(('wrist', 'metacarpal', 'finger')); headp = part(('head', 'jaw', 'neck03', 'eye', 'special', 'oculi', 'orbicul', 'temporal', 'tongue', 'levator', 'risor', 'oris'))
    top = J['head____tail'] if 'head____tail' in J else tail[ix['head']]; eye = (H('eye.L')+H('eye.R'))/2 if 'eye.L' in ix else J['joint-l-eye']; mats, F, drop = [], [], []
    for f in bm.faces:
        c = np.array(f.calc_center_median()); n = len(f.verts); most = lambda who: sum(who(x) for x in f.verts)*2 >= n; s = 1 if c[1] > 0 else -1; a, b, w, h, kn, an = T[s]; m = JERSEY
        if most(arm[s]) and (np.dot(c-a, b-a)/np.dot(b-a, b-a) > .3):
            t = np.dot(c-a, b-a)/np.dot(b-a, b-a); q = np.dot(c-b, w-b)/np.dot(w-b, w-b); m = JERSEY if t < .60 else ACCENT if t < .625 else TRIM if t < .80 else SKIN
            if t >= .80 and q > .94: m = SKIN if most(fing) else GLOVE
        elif most(leg[s]):
            t = np.dot(c-h, kn-h)/np.dot(kn-h, kn-h); q = np.dot(c-kn, an-kn)/np.dot(an-kn, an-kn); m = BIB if t < .665 else ACCENT if t < .69 else JERSEY if t < .80 else SKIN if q < .60 else SOCK
        elif side(c, *collar) > 0 or most(headp):
            m = SKIN; back = eye[0]-c[0]; up = c[2]-eye[2]
            if (back > .085 and up > -.055+.0*back and most(headp)) or up > .055 or (back > .062 and up > -.005): m = HAIR if abs(c[1]) < .0735 or up > .03 else SKIN
        elif side(c, collar[0]-collar[1]*.022, collar[1]) > 0: m = TRIM
        elif side(c, *waist) < 0: m = BIB
        else:
            z = c[2]-pit; m = ACCENT if -.075 < z < -.065 or -.02 < z < -.01 else TRIM if -.065 < z < -.02 else JERSEY
        F.append([x.index for x in f.verts]); mats.append(m)
    V = np.array([x.co for x in bm.verts]); WW = np.zeros((len(V), len(order)))
    for i, x in enumerate(bm.verts):
        for b, w in x[dv].items(): WW[i, b] = w
    WW /= np.maximum(WW.sum(1, keepdims=True), 1e-9)
    # cloth lies on the skin, hair stands a little off it
    lift = np.zeros(len(V))
    for f, m in zip(F, mats):
        for i in f: lift[i] = max(lift[i], .0035 if m in (JERSEY, ACCENT, TRIM, SECOND, BIB) else .006 if m == HAIR else .002 if m in (SOCK, GLOVE) else 0)
    V += normals(V, F)*lift[:, None]
    R_ = dict(V=V, F=F, M=mats, W=WW, order=order, ix=ix, head=head, tail=tail, parent=parent, eye=eye, top=top, J=J, foot=np.array([toes(x) for x in bm.verts]))
    bm.free(); return R_

def normals(V, F):
    N = np.zeros_like(V)
    for f in F:
        n = np.cross(V[f[2]]-V[f[0]], V[f[-1]]-V[f[1]])
        for i in f: N[i] += n
    return N/np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
def ry(d): a = math.radians(d); c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def about(ax, d): return np.array(Matrix.Rotation(math.radians(d), 3, Vector(ax)))
def frame(d, side): d = unit(d); s = unit(side-d*np.dot(side, d)); return np.stack([d, s, np.cross(d, s)], 1)
def two(a, b, la, lb, way):
    d = b-a; L = min(np.linalg.norm(d), la+lb-.002); u = unit(d); x = (la*la-lb*lb+L*L)/(2*L); return a+u*x+unit(way-u*np.dot(way, u))*math.sqrt(max(0, la*la-x*x))

def skinned(R, P, r):
    """Half linear, half dual quaternion: no thin joints and no swollen ones."""
    H, W, V = r['head'], r['W'], r['V']; t = P-np.einsum('bij,bj->bi', R, H)
    lin = np.einsum('vb,bij,vj->vi', W, R, V, optimize=True)+W@t
    q = np.array([list(Matrix(m).to_quaternion()) for m in R]); mul = lambda a, b: np.stack([a[..., 0]*b[..., 0]-(a[..., 1:]*b[..., 1:]).sum(-1), *(a[..., :1]*b[..., 1:]+b[..., :1]*a[..., 1:]+np.cross(a[..., 1:], b[..., 1:])).T]).T
    e = .5*mul(np.c_[np.zeros(len(t)), t], q); m = W.argmax(1); sg = np.where(q[m]@q.T < 0, -1, 1)*W; Q, E = sg@q, sg@e; n = np.linalg.norm(Q, axis=1, keepdims=True); Q /= n; E /= n
    u = Q[:, 1:]; c = V+2*np.cross(u, np.cross(u, V)+Q[:, :1]*V); tr = 2*mul(E, Q*[1, -1, -1, -1])[:, 1:]
    return .5*lin+.5*(c+tr)

def pose(hip, feet, hands, tired=0, roll=0):
    """hip: middle of the hip joints. feet: for .L and .R (ankle, tilt in degrees, toe turn). hands: for .L and .R the middle of the palm."""
    r = rest(); ix, H = r['ix'], r['head']; n = len(H); R = [None]*n; P = np.zeros((n, 3)); fixed = {}
    lean = dict(root=36, spine05=42, spine04=49, spine03=56, spine02=62, spine01=64, neck01=50, neck02=38, neck03=28, head=17)
    for k, a in lean.items(): fixed[k] = about((0, 0, 1), roll*30 if k[0] == 's' else 0)@ry(a+tired*(3 if k[0] in 'rs' else 16))
    def run(only=None):
        for i, b in enumerate(r['order']):
            p = r['parent'][i]; R[i] = fixed.get(b, R[p] if p >= 0 else np.eye(3)); P[i] = start if p < 0 else P[p]+R[p]@(H[i]-H[p])
    start = np.zeros(3); run(); mid = (P[ix['upperleg01.L']]+P[ix['upperleg01.R']])/2; start = np.array(hip)-mid
    for s, k in ((1, '.L'), (-1, '.R')):  # shoulders come forward and a little up
        fixed['clavicle'+k] = about((0, 0, 1), 0)@fixed['spine01']@about((0, 0, 1), -s*17)@about((1, 0, 0), s*4)
    run(); out = {}
    for s, k in ((1, '.L'), (-1, '.R')):
        side = np.array([0, 1., 0])
        h, kn, an = H[ix['upperleg01'+k]], H[ix['lowerleg01'+k]], H[ix['foot'+k]]; a = P[ix['upperleg01'+k]]; ank, tilt, turn = feet[k]; ank = np.array(ank)
        K = two(a, ank, np.linalg.norm(kn-h), np.linalg.norm(an-kn), np.array([1, s*.05, .2])); fixed['upperleg01'+k] = fixed['upperleg02'+k] = frame(K-a, side)@frame(kn-h, side).T; fixed['lowerleg01'+k] = fixed['lowerleg02'+k] = frame(ank-K, side)@frame(an-kn, side).T
        fixed['foot'+k] = about((0, 0, 1), turn)@ry(tilt); out['knee'+k] = K
        u, e, w = H[ix['upperarm01'+k]], H[ix['lowerarm01'+k]], H[ix['wrist'+k]]; kn1, kn4 = H[ix['finger2-1'+k]], H[ix['finger5-1'+k]]; mid = (H[ix['finger3-1'+k]]+H[ix['finger4-1'+k]])/2
        fd = np.array([.985, -s*.10, -.13]); up = np.array([.10, -s*.50, .86])  # fingers forward, index finger up, palms towards each other and down
        hr = frame(fd, up)@frame(mid-w, kn1-kn4).T; wrist = np.array(hands[k])-hr@((mid-w)*.62); a = P[ix['upperarm01'+k]]
        E = two(a, wrist, np.linalg.norm(e-u), np.linalg.norm(w-e), np.array([-.35, s*.42, -1])); h0 = np.cross(e-u, w-e); h1 = np.cross(E-a, wrist-E); fixed['upperarm01'+k] = fixed['upperarm02'+k] = frame(E-a, h1)@frame(e-u, h0).T
        fore = frame(wrist-E, h1)@frame(w-e, h0).T; ax = unit(wrist-E); rel = Matrix(hr@fore.T).to_quaternion(); tw = 2*math.degrees(math.atan2(np.dot(rel[1:], ax), rel[0])); tw = (tw+180) % 360-180
        fixed['lowerarm01'+k] = about(ax, tw*.25)@fore; fixed['lowerarm02'+k] = about(ax, tw*.7)@fore; fixed['wrist'+k] = hr; out['elbow'+k] = E; out['twist'+k] = tw
        ax = unit(hr@(kn4-kn1)); test = np.cross(ax, hr@(mid-w)); pn = np.cross(fd, up)*s; g = 1 if np.dot(test, [0, -s, -.4]) > 0 else -1
        for i in range(2, 6):
            c = 0
            for j, d in ((1, 22+4*i), (2, 48), (3, 30)):
                c += d; fixed[f'finger{i}-{j}{k}'] = about(ax, g*c)@hr
        for j, d in ((1, 8), (2, 22), (3, 34)): fixed[f'finger1-{j}{k}'] = about(ax, g*d)@about((1, 0, 0), s*18)@hr
    run(); R = np.array(R); V = skinned(R, P, r); i = ix['head']; out.update(head=(R[i], P[i], H[i]), P=P, ix=ix, V=V); return out

# ---- what the rider wears ----
def loft(rows, m, kit, **k):
    n = len(rows[0]); v = [p for r in rows for p in r]
    f = [(i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j) for i in range(len(rows)-1) for j in range(n)]+[tuple(range(n))[::-1], tuple(range((len(rows)-1)*n, len(rows)*n))]
    o = kit.mesh(v, f, m, smooth=True, **k); s = o.modifiers.new('s', 'SUBSURF'); s.levels = s.render_levels = 1; return o
def shoe(kit, par, s, up, sole, dial):
    """Around a foot at rest whose ankle is at the origin; its sole is 0.074 below."""
    S = [(-.066, .010, .052, .022), (-.058, .025, .078, .006), (-.030, .0335, .092, .001), (.005, .0355, .096, 0), (.040, .0365, .084, .001), (.080, .041, .064, .001), (.120, .0465, .052, 0), (.158, .0455, .043, .002), (.188, .036, .034, .006), (.206, .020, .025, .011)]
    def ring(x, w, t, b, lo=0, hi=1, grow=0):
        out = []
        for i in range(24):
            a = 2*math.pi*i/24; c, q = math.cos(a), math.sin(a); p = .62 if q < 0 else .95; y = math.copysign(abs(c)**p, c)*(w+grow); z = (t+b)/2+math.copysign(abs(q)**(.55 if q < 0 else 1), q)*(t-b)/2; out.append((x, y+s*.010*max(0, x)/.12-s*.004, z-.074))
        return out
    loft([ring(*r) for r in S], up, kit, par=par); loft([[(x*1.01+.001, y, z) for x, y, z in ring(x, w, b+.007, b-.007, grow=.0015)] for x, w, t, b in S], sole, kit, par=par)
    for x, z in ((.052, .062), (.092, .050)): kit.cyl((x, s*.0385, z-.074), .0085, .008, dial, axis='Y', seg=20, bev=.002, par=par)
def helmet(kit, par, r, shell, dark, strip):
    ex, _, ez = r['eye']; cx, cz = ex-.090, ez+.043; grid = {}; v = []; f = []; A = [6+i*4 for i in range(43)]; B = [-96+i*4 for i in range(49)]
    def at(a, b, k=1):
        a, b = math.radians(a), math.radians(b); L = .131 if a < math.pi/2 else .168; sa = math.sin(a)**.86; z = .110*sa*math.cos(b); return ((cx+L*math.cos(a)*k), 0.099*sa*math.sin(b)*k*(1-.05*math.cos(a)), cz+z*k-(.030*(1-math.cos(a))/2)-.012*max(0, math.cos(a))*abs(math.sin(b)))
    hole = lambda a, b: any(b0 < abs(b) < b1 and a0 < a < a1 for b0, b1, spans in ((-1, 6, ((26, 74), (86, 146))), (14, 28, ((26, 58), (70, 110), (122, 152))), (36, 50, ((34, 86), (98, 150))), (58, 70, ((46, 82), (94, 138)))) for a0, a1 in spans)
    for a in A:
        for b in B: grid[a, b] = len(v); v.append(at(a, b))
    for a in A[:-1]:
        for b in B[:-1]:
            if not hole(a+2, b+2): f.append((grid[a, b], grid[a, b+4], grid[a+4, b+4], grid[a+4, b]))
    for e, flip in ((A[0], 1), (A[-1], -1)):  # close the front and the back
        f.append(tuple(grid[e, b] for b in B)[::flip])
    o = kit.mesh(v, f, shell, smooth=True, par=par); m = o.modifiers.new('t', 'SOLIDIFY'); m.thickness = .013; m.offset = -1; m = o.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = 1
    v = [at(a, b, .925) for a in A for b in B]; n = len(B); kit.mesh(v, [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j) for i in range(len(A)-1) for j in range(n-1)], dark, smooth=True, par=par)
    rim = lambda s: [at(a, s*93, .985) for a in A]; kit.tube([*rim(1), *rim(-1)[::-1]], .0065, dark, cyclic=True, par=par)
    for s in (-1, 1): kit.tube([at(a, s*84, 1.004) for a in range(34, 140, 4)], .0028, strip, par=par)
    return at
def shield(kit, par, r, lens, frame_):
    ex, _, ez = r['eye']; v = []; rows = 7; cols = 33
    for j in range(rows):
        t = j/(rows-1)
        for i in range(cols):
            a = math.radians(-82+164*i/(cols-1)); y = .0775*math.sin(a); side = abs(math.sin(a)); low = -.035+.021*math.exp(-(y/.013)**2)+.012*side**4; high = .023-.006*side**3; z = high+(low-high)*t; v.append((ex-.078+.108*math.cos(a)**.72-.006*abs(z*20)**2-.10*max(0, -z)*.35, y, ez+z))
    o = kit.mesh(v, [(j*cols+i, j*cols+i+1, (j+1)*cols+i+1, (j+1)*cols+i) for j in range(rows-1) for i in range(cols-1)], lens, smooth=True, par=par); o.modifiers.new('s', 'SOLIDIFY').thickness = .0025
    kit.tube(v[:cols], .0026, frame_, par=par)
    for s, e in ((-1, 0), (1, cols-1)): p = v[2*cols+e]; kit.tube([v[e], p, (p[0]-.040, s*.0785, p[2]+.004), (p[0]-.078, s*.077, p[2]-.004)], .0026, frame_, par=par)

def dress(kit, root, bb, w, fresh, resting, J, A, T, G, HM, bib, skin, shoe_, sole, sock, lens, metal, hub=None):
    """The rider on the bike. The cranks and pedals come too."""
    r = rest(); K = dict(par=root); tired = 1-fresh; feet = {}
    for s, off, k in ((-1, 0, '.R'), (1, math.pi, '.L')):
        t = -w+off; pedal = np.array([.17*math.cos(t), s*.118, bb.z+.17*math.sin(t)]); tilt = 11-9*math.cos(t)
        if resting and s == -1: pedal = np.array([.0, -.235, .020]); tilt = 20
        else: kit.tube([bb+Vector((0, s*.075, 0)), Vector((pedal[0], s*.085, pedal[2]))], .012, metal, **K); kit.box(pedal[0]-.035, pedal[0]+.035, pedal[1]-.04, pedal[1]+.04, pedal[2]-.010, pedal[2]+.006, bib, .004, par=root)
        R = about((0, 0, 1), -s*2)@ry(tilt); feet[k] = (pedal+R@np.array([-.128, 0, .074+.018]), tilt, -s*2)
    bob, roll = math.sin(w*2)*.003*(1+tired), math.sin(w)*.05*(1+tired); side = 0 if not resting else -.055
    o = pose((-.150, side+math.sin(w)*.004, 1.050+bob-(.045 if resting else 0)), feet, {'.L': (.570, .199, .984), '.R': (.570, -.199, .984)}, tired, roll)
    keep = [i for i, f in enumerate(r['F']) if not (all(r['foot'][j] for j in f) and max(r['V'][j][2] for j in f) < .088)]
    me = bpy.data.meshes.new('rider'); me.from_pydata([tuple(p) for p in o['V']], [], [r['F'][i] for i in keep]); me.update()
    for m in (skin, J, A, T, G, bib, sock, T, kit.mat('hair2', '#2b211a', .75)): me.materials.append(m)
    me.polygons.foreach_set('material_index', [r['M'][i] for i in keep]); body = kit.add(me, None, smooth=True, par=root)
    seam = {}
    for f in me.polygons:
        for e in f.edge_keys: seam.setdefault(e, set()).add(f.material_index)
    cr = me.attributes.new('crease_edge', 'FLOAT', 'EDGE')
    for e in me.edges: cr.data[e.index].value = float(len(seam[e.key]) > 1)  # straight edges between the cloths
    q = body.modifiers.new('s', 'SUBSURF'); q.levels = q.render_levels = 1
    def place(name, R, P, H):
        e = bpy.data.objects.new(name, None); kit.col.objects.link(e); e.parent = root; e.matrix_local = Matrix([[*R[i], (P-R@H)[i]] for i in range(3)]+[[0, 0, 0, 1]]); return e
    for s, k in ((-1, '.R'), (1, '.L')): a, tilt, turn = feet[k]; shoe(kit, place('foot', about((0, 0, 1), turn)@ry(tilt), np.array(a), np.zeros(3)), s, shoe_, sole, metal)
    h = place('head', *o['head']); at = helmet(kit, h, r, HM, bib, A); shield(kit, h, r, lens, sole)
    from mathutils.bvhtree import BVHTree
    if 'tree' not in r: r['tree'] = BVHTree.FromPolygons([tuple(p) for p in r['V']], r['F'])
    ex, _, ez = r['eye']; c = Vector((ex-.062, 0, ez-.045)); pts = []
    for i in range(33):  # the strap, around the jaw and just before the ears
        a = math.radians(-205+230*i/32); d = Vector((-.14*abs(math.cos(a))+.42*max(0, -math.sin(a)), math.cos(a), math.sin(a))).normalized(); hit = r['tree'].ray_cast(c+d*.112, -d)
        if hit[0]: pts.append(tuple(hit[0]+d*.002))
    kit.tube(pts, .0034, sole, par=h); return o
