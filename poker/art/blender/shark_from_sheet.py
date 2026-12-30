# All In - character cast v2. Shape language: Shark = triangle, Mama = circle, Rookie = rectangle.
# Bodies are skin-modifier skeletons (posed directly), garments are layered skins with boolean cut-outs.
import sys, os, math
import bpy, bmesh, addon_utils
from mathutils import Matrix, Vector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("cycles", default_set=True)
sc = bpy.context.scene
V = Vector

def link(o, col):
    col.objects.link(o); return o

def mat(name, base, rough=0.5, metal=0.0, coat=0.0, coat_rough=0.1, sheen=0.0, sheen_tint=(1, 1, 1),
        sss=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    for k, v in (("Base Color", (*base, 1)), ("Roughness", rough), ("Metallic", metal), ("Coat Weight", coat),
                 ("Coat Roughness", coat_rough), ("Sheen Weight", sheen), ("Sheen Tint", (*sheen_tint, 1)),
                 ("Subsurface Weight", sss), ("Specular IOR Level", spec)):
        b.inputs[k].default_value = v
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2); b.inputs["Subsurface Scale"].default_value = 0.015
    return m

def smooth(o, sub=2):
    for p in o.data.polygons: p.use_smooth = True
    if sub: o.modifiers.new("sub", "SUBSURF").levels = sub; o.modifiers["sub"].render_levels = sub
    return o

# ---------------------------------------------------------------- building blocks
def skin(name, col, m, nodes, edges, sub=2, smooth_branch=0.6):
    """nodes: {key: (pos, r)} r = float or (rx, ry); edges: list of 'a-b-c' chains"""
    keys = list(nodes); idx = {k: i for i, k in enumerate(keys)}
    E = []
    for ch in edges:
        p = ch.split("-")
        E += [(idx[a], idx[b]) for a, b in zip(p, p[1:])]
    me = bpy.data.meshes.new(name); me.from_pydata([nodes[k][0] for k in keys], E, [])
    me.materials.append(m)
    o = link(bpy.data.objects.new(name, me), col)
    sk = o.modifiers.new("skin", "SKIN"); sk.use_smooth_shade = True; sk.branch_smoothing = smooth_branch
    d = me.skin_vertices[0].data
    for k in keys:
        r = nodes[k][1]; d[idx[k]].radius = (r, r) if isinstance(r, (int, float)) else r
    d[0].use_root = True
    if sub: s = o.modifiers.new("sub", "SUBSURF"); s.levels = s.render_levels = sub
    return o

def ell(name, col, m, c, r, rot=Matrix.Identity(4), seg=40, sub=1):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1,
                              matrix=Matrix.Translation(c) @ rot @ Matrix.Diagonal((*r, 1)))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    return smooth(link(bpy.data.objects.new(name, me), col), sub)

def rbox(name, col, m, c, size, bevel, rot=Matrix.Identity(4), seg=4):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(c) @ rot @ Matrix.Diagonal((*size, 1)))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = link(bpy.data.objects.new(name, me), col)
    for p in o.data.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(50))
    return o

def tube(name, col, m, pts, r0, r1=None, sub=2):
    """tapered strand along pts (hair locks, brows, mouths, chains)"""
    r1 = r0 if r1 is None else r1; n = len(pts)
    nodes = {f"p{i}": (pts[i], r0 + (r1 - r0) * i / (n - 1)) for i in range(n)}
    return skin(name, col, m, nodes, ["-".join(nodes)], sub=sub)

def cutter(name, col, verts):
    """convex cutter mesh from points (hidden), for boolean V-necks"""
    bm = bmesh.new(); vs = [bm.verts.new(v) for v in verts]
    bmesh.ops.convex_hull(bm, input=vs)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me), col); o.hide_render = True; o.display_type = "WIRE"
    return o

def cut(o, c):
    b = o.modifiers.new("cut", "BOOLEAN"); b.object = c; b.operation = "DIFFERENCE"; b.solver = "EXACT"

def eyelid(name, col, m, c, r, tilt, cover):
    """upper lid: shell of a sphere around the eye, everything below a tilted plane removed"""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=1)
    n = V((0, -math.sin(0.25), math.cos(0.25))); n.rotate(Matrix.Rotation(tilt, 3, "Y"))
    kill = [v for v in bm.verts if v.co.dot(n) < cover]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*r, 1)), verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = link(bpy.data.objects.new(name, me), col)
    s = o.modifiers.new("solid", "SOLIDIFY"); s.thickness = 0.004
    return smooth(o, 1)

# ---------------------------------------------------------------- materials
M = {
    "skin_w": mat("skin_w", (0.60, 0.36, 0.24), rough=0.45, sss=0.25, spec=0.4),
    "skin_m": mat("skin_m", (0.66, 0.44, 0.34), rough=0.5, sss=0.25, spec=0.35),
    "skin_d": mat("skin_d", (0.24, 0.12, 0.07), rough=0.42, sss=0.2, spec=0.45),
    "sclera": mat("sclera", (0.85, 0.84, 0.82), rough=0.25, coat=0.8, coat_rough=0.03),
    "pupil":  mat("pupil", (0.005, 0.005, 0.006), rough=0.1, coat=1, coat_rough=0.01),
    "iris_b": mat("iris_b", (0.10, 0.045, 0.015), rough=0.2, coat=1, coat_rough=0.02),
    "iris_g": mat("iris_g", (0.06, 0.12, 0.05), rough=0.2, coat=1, coat_rough=0.02),
    "mouth":  mat("mouth", (0.10, 0.02, 0.02), rough=0.5),
    "gold":   mat("gold", (0.95, 0.66, 0.30), rough=0.18, metal=1.0),
    "pearl":  mat("pearl", (0.85, 0.82, 0.76), rough=0.15, coat=1.0, coat_rough=0.05),
    "lens":   mat("lens", (0.006, 0.006, 0.01), rough=0.03, coat=1, coat_rough=0.0, spec=1.0),
    "glass":  mat("glass", (0.9, 0.9, 0.9), rough=0.05, coat=1, coat_rough=0.0, spec=0.2),
    # Shark: black slick hair, white suit over black shirt, gold
    "s_suit":  mat("s_suit", (0.72, 0.70, 0.66), rough=0.55, sheen=0.3),
    "s_shirt": mat("s_shirt", (0.012, 0.012, 0.014), rough=0.35, coat=0.3),
    "s_pants": mat("s_pants", (0.014, 0.014, 0.016), rough=0.55),
    "s_hair":  mat("s_hair", (0.012, 0.010, 0.012), rough=0.25, coat=0.8, coat_rough=0.12),
    "s_shoe":  mat("s_shoe", (0.10, 0.02, 0.015), rough=0.2, coat=1.0, coat_rough=0.05),
    # Mama: lilac cardigan, teal dress, silver hair
    "m_card":  mat("m_card", (0.30, 0.16, 0.42), rough=0.85, sheen=0.8, sheen_tint=(0.9, 0.8, 1.0)),
    "m_dress": mat("m_dress", (0.02, 0.20, 0.20), rough=0.7, sheen=0.4),
    "m_hair":  mat("m_hair", (0.62, 0.62, 0.66), rough=0.55, sheen=0.5),
    "m_shoe":  mat("m_shoe", (0.25, 0.04, 0.05), rough=0.4, coat=0.5),
    # Rookie: orange hoodie, denim, cap, headphones
    "r_hood":  mat("r_hood", (0.80, 0.22, 0.03), rough=0.85, sheen=0.5),
    "r_jeans": mat("r_jeans", (0.035, 0.07, 0.16), rough=0.8),
    "r_cap":   mat("r_cap", (0.02, 0.05, 0.12), rough=0.6),
    "r_hair":  mat("r_hair", (0.20, 0.07, 0.02), rough=0.5),
    "r_shoe":  mat("r_shoe", (0.85, 0.85, 0.83), rough=0.4, coat=0.3),
    "r_sole":  mat("r_sole", (0.95, 0.30, 0.05), rough=0.5),
    "r_phone": mat("r_phone", (0.03, 0.03, 0.035), rough=0.3, metal=0.5),
}

# ---------------------------------------------------------------- shared face kit
def eyes(col, name, head, sep, z, r, iris, lid_tilt, lid_cover, look=(0, 0), lid_m=None, y_off=0.0):
    hx, hy = head
    for sx in (-1, 1):
        c = V((sx * sep, hy + y_off, z))
        ell(f"{name}_scl", col, M["sclera"], c, (r * 0.9, r * 0.75, r))
        ic = c + V((look[0] * r * 0.3, -r * 0.62, look[1] * r * 0.3))
        ell(f"{name}_iris", col, M[iris], ic, (r * 0.56, r * 0.22, r * 0.62))
        ell(f"{name}_pup", col, M["pupil"], ic + V((0, -r * 0.12, 0)), (r * 0.3, r * 0.14, r * 0.34))
        ell(f"{name}_hl", col, M["sclera"], ic + V((sx * -r * 0.12 + r * 0.14, -r * 0.24, r * 0.2)),
            (r * 0.1, r * 0.05, r * 0.1))
        eyelid(f"{name}_lid", col, lid_m, c, (r * 0.98, r * 0.86, r * 1.06), sx * lid_tilt, lid_cover)


SHOT = sys.argv[1] if len(sys.argv) > 1 else "ortho"
QUAL = sys.argv[2] if len(sys.argv) > 2 else "preview"
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))

def se(t, n):  # superellipse helper
    return math.copysign(abs(t) ** (2.0 / n), t)

def loft(name, col, m, rings, cap0=True, cap1=True, K=32, sub=2, solid=0.0, recalc=True):
    """rings: dicts c, rx, ryf, ryb, n, g (front half-gap in rad; >0 makes an open strip)"""
    bm = bmesh.new(); R = []
    open_ = any(r.get("g", 0) > 0 for r in rings)
    cs = [V(r["c"]) for r in rings]
    for i, r in enumerate(rings):
        t = (cs[min(i + 1, len(cs) - 1)] - cs[max(i - 1, 0)]).normalized()
        ref = Y if abs(t.dot(Y)) < 0.9 else Z
        v = (ref - ref.dot(t) * t).normalized(); u = v.cross(t).normalized()
        if t.z < 0: u = -u
        g = r.get("g", 0.0); n = r.get("n", 2.0)
        ring = []
        for j in range(K + (1 if open_ else 0)):
            th = g + (2 * math.pi - 2 * g) * j / K if open_ else 2 * math.pi * j / K
            s, c = math.sin(th), math.cos(th)
            x = r["rx"] * se(s, n); y = -(r["ryf"] if c > 0 else r["ryb"]) * se(c, n)
            if ref is Z: y = -y
            ring.append(bm.verts.new(cs[i] + u * x + v * y))
        R.append(ring)
    W = len(R[0])
    for i in range(len(R) - 1):
        for j in range(W if not open_ else W - 1):
            a, b = R[i][j], R[i][(j + 1) % W]
            bm.faces.new((a, b, R[i + 1][(j + 1) % W], R[i + 1][j]))
    if not open_:
        for ring, cp, d in ((R[0], cap0, -1), (R[-1], cap1, 1)):
            if not cp: continue
            ctr = sum((p.co for p in ring), V()) / len(ring)
            tt = (cs[-1] - cs[-2] if d > 0 else cs[0] - cs[1]).normalized()
            cv = bm.verts.new(ctr + tt * 0.004)
            for j in range(W): bm.faces.new((ring[j], ring[(j + 1) % W], cv) if d > 0 else (ring[(j + 1) % W], ring[j], cv))
    if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = link(bpy.data.objects.new(name, me), col)
    for p in me.polygons: p.use_smooth = True
    if solid: s = o.modifiers.new("solid", "SOLIDIFY"); s.thickness = solid; s.offset = -1
    if sub: s = o.modifiers.new("sub", "SUBSURF"); s.levels = s.render_levels = sub
    return o

def R_(z, rx, ryf, ryb=None, n=2.0, x=0.0, y=0.0, g=0.0):
    return dict(c=(x, y, z), rx=rx, ryf=ryf, ryb=ryf if ryb is None else ryb, n=n, g=g)

M.update({
    "j_suit":  mat("j_suit", (0.60, 0.55, 0.45), rough=0.38, coat=0.35, coat_rough=0.25, sss=0.05),
    "j_shirt": mat("j_shirt", (0.018, 0.018, 0.02), rough=0.32, coat=0.4, coat_rough=0.2),
    "j_pants": mat("j_pants", (0.02, 0.02, 0.022), rough=0.45, coat=0.2),
    "j_shoe":  mat("j_shoe", (0.012, 0.012, 0.012), rough=0.15, coat=1.0, coat_rough=0.03),
    "j_skin":  mat("j_skin", (0.46, 0.22, 0.13), rough=0.42, sss=0.2, spec=0.4),
    "j_hair":  mat("j_hair", (0.01, 0.01, 0.012), rough=0.18, coat=1.0, coat_rough=0.06),
    "j_lens":  mat("j_lens", (0.12, 0.06, 0.03), rough=0.05, coat=1.0, coat_rough=0.0, spec=0.8),
    "j_btn":   mat("j_btn", (0.55, 0.50, 0.42), rough=0.3, coat=0.6),
})

b = M["j_lens"].node_tree.nodes["Principled BSDF"]; b.inputs["Transmission Weight"].default_value = 0.75
HEAD_S, HAND_S = 1.12, 1.22

def jacket(col):
    gaps = {0.76: 0.12, 0.86: 0.03, 0.97: 0.01, 1.08: 0.02, 1.20: 0.035, 1.30: 0.05, 1.38: 0.07, 1.44: 0.12, 1.49: 0.35}
    rings = [R_(0.76, .215, .148, .158, 2.6), R_(0.86, .205, .140, .150, 2.6), R_(0.97, .198, .136, .146, 2.6),
             R_(1.08, .232, .146, .152, 2.7), R_(1.20, .268, .172, .162, 2.9), R_(1.30, .288, .17, .166, 3.1),
             R_(1.38, .288, .142, .152, 3.4), R_(1.44, .235, .112, .122, 3.2), R_(1.49, .105, .085, .09, 2.4)]
    for r in rings: r["g"] = gaps[r["c"][2]]
    loft("jacket", col, M["j_suit"], rings, solid=0.014)
    # lapels: strips lying on the chest, from the button up to the collar
    bm = bmesh.new()
    for sx in (-1, 1):
        rows = []
        for r in rings[2:]:
            z = r["c"][2]; g = r["g"]; w = 0.06 + 0.55 * (z - 0.97)  # angular width of lapel
            row = []
            for th in (g, g + min(w, 0.32)):
                s, c = math.sin(th), math.cos(th)
                p = V((sx * r["rx"] * se(s, r["n"]), -r["ryf"] * se(c, r["n"]), z))
                nrm = V((p.x / r["rx"] ** 2, p.y / r["ryf"] ** 2, 0)).normalized()
                row.append(bm.verts.new(p + nrm * 0.016))
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            f = (a[0], a[1], b[1], b[0]) if sx > 0 else (a[1], a[0], b[0], b[1])
            bm.faces.new(f)
    me = bpy.data.meshes.new("lapel"); bm.to_mesh(me); bm.free(); me.materials.append(M["j_suit"])
    o = link(bpy.data.objects.new("lapel", me), col); smooth(o, 0)
    s = o.modifiers.new("solid", "SOLIDIFY"); s.thickness = 0.01
    s = o.modifiers.new("sub", "SUBSURF"); s.levels = s.render_levels = 2
    ell("button", col, M["j_btn"], (0, -0.150, 0.965), (0.013, 0.006, 0.013))
    for sx in (-1, 1):  # pocket flaps
        rbox("pocket", col, M["j_suit"], (sx * 0.13, -0.150, 0.86), (0.10, 0.012, 0.028), 0.006,
             rot=Matrix.Rotation(sx * -0.28, 4, "Z"))

def shirt(col):
    loft("shirt", col, M["j_shirt"], [R_(0.90, .19, .13, .14, 2.4), R_(1.05, .22, .138, .145, 2.5),
         R_(1.22, .255, .145, .155, 2.6), R_(1.36, .26, .13, .14, 2.8), R_(1.44, .17, .10, .11, 2.6),
         R_(1.50, .075, .07, .07, 2.2, y=0.005)], cap0=False)
    for sx in (-1, 1):  # open collar points
        tube("collar", col, M["j_shirt"], [V((sx * 0.07, -0.02, 1.50)), V((sx * 0.08, -0.075, 1.47)), V((sx * 0.05, -0.105, 1.40))], 0.016, 0.006)
    # V of skin at the open collar
    loft("chest", col, M["j_skin"], [R_(1.36, .045, .132, .132, 2), R_(1.42, .065, .102, .102, 2), R_(1.49, .07, .075, .075, 2)], sub=2)
    tube("chain", col, M["gold"], [V((-0.075, -0.03, 1.47)), V((-0.06, -0.10, 1.42)), V((0, -0.125, 1.385)),
         V((0.06, -0.10, 1.42)), V((0.075, -0.03, 1.47))], 0.0045)

def pants(col):
    loft("pelvis", col, M["j_pants"], [R_(0.78, .19, .125, .14, 2.4), R_(0.90, .195, .128, .142, 2.4), R_(0.97, .193, .13, .14, 2.4)])
    loft("belt", col, M["j_shirt"], [R_(0.935, .197, .133, .143, 2.4), R_(0.965, .197, .133, .143, 2.4)], sub=1)
    rbox("buckle", col, M["gold"], (0, -0.136, 0.95), (0.035, 0.008, 0.026), 0.004)
    for sx in (-1, 1):
        loft("leg", col, M["j_pants"], [R_(0.86, .098, .1, x=sx * .095), R_(0.62, .086, .09, x=sx * .108),
             R_(0.42, .078, .082, x=sx * .116), R_(0.10, .076, .082, x=sx * .124), R_(0.07, .078, .084, x=sx * .124)], cap1=False)
        ell("shoe", col, M["j_shoe"], (sx * 0.124, -0.05, 0.05), (0.058, 0.15, 0.05))
        ell("toe", col, M["j_shoe"], (sx * 0.124, -0.15, 0.036), (0.045, 0.07, 0.034))
        rbox("sole", col, M["j_shoe"], (sx * 0.124, -0.05, 0.008), (0.11, 0.29, 0.016), 0.008)

def arms(col):
    for sx in (-1, 1):
        sh, el, wr = V((sx * .25, 0.005, 1.33)), V((sx * .325, 0.015, 1.09)), V((sx * .352, -0.005, 0.86))
        rings = [R_(0, .078, .088), R_(0, .08, .086), R_(0, .072, .078), R_(0, .066, .07), R_(0, .066, .07)]
        pts = [sh - V((sx * 0.01, 0, 0.0)), sh.lerp(el, 0.3), el, el.lerp(wr, 0.6), wr]
        for r, p in zip(rings, pts): r["c"] = tuple(p)
        loft("sleeve", col, M["j_suit"], rings, cap1=False)
        loft("cuff", col, M["j_shirt"], [dict(c=tuple(wr + V((sx * .002, 0, .02))), rx=.058, ryf=.062, ryb=.062, n=2),
             dict(c=tuple(wr + V((sx * .004, 0, -.02))), rx=.052, ryf=.056, ryb=.056, n=2)], sub=1)
        for k in range(3):
            ell("sbtn", col, M["j_btn"], wr + V((sx * 0.058, 0.03 - k * 0.0, 0.05 + k * 0.022)), (0.004, 0.007, 0.007))
        hand(col, sx, wr + V((sx * 0.006, -0.005, -0.03)))

def hand(col, sx, w):
    hc = bpy.data.collections.new("hand"); col.children.link(hc)
    loft("wrist", hc, M["j_skin"], [R_(w.z, .03, .036, x=w.x, y=w.y), R_(w.z - .03, .028, .04, x=w.x, y=w.y)], sub=2)
    ell("palm", hc, M["j_skin"], w + V((0, 0, -0.068)), (0.03, 0.052, 0.056))
    for k, (fy, L) in enumerate(((-0.032, .062), (-0.011, .07), (0.011, .066), (0.03, .054))):
        b = w + V((sx * -0.002, fy, -0.11))
        pts = [b, b + V((sx * -0.004, -0.004, -L * 0.5)), b + V((sx * -0.016, -0.012, -L))]
        tube("finger", hc, M["j_skin"], pts, 0.0145, 0.0125)
    tube("thumb", hc, M["j_skin"], [w + V((sx * -0.012, -0.04, -0.05)), w + V((sx * -0.022, -0.068, -0.075)), w + V((sx * -0.03, -0.075, -0.1))], 0.014, 0.011)
    if sx > 0: tube("ring", hc, M["gold"], [w + V((sx * 0.0, 0.03, -0.135)) + V((math.cos(a) * 0.013 * 0, math.sin(a) * 0.012, math.cos(a) * 0.004)) for a in [i * math.pi / 4 for i in range(9)]], 0.003)
    piv = w + V((0, 0, -0.02))
    for o in hc.objects:
        o.matrix_world = Matrix.Translation(piv) @ Matrix.Scale(HAND_S, 4) @ Matrix.Translation(-piv) @ o.matrix_world

def head(col):
    hc = bpy.data.collections.new("head"); col.children.link(hc)
    sk = M["j_skin"]
    loft("neck", hc, sk, [R_(1.42, .07, .066, x=0, y=.02), R_(1.56, .066, .062, x=0, y=.025)])
    loft("head", hc, sk, [R_(1.493, .045, .03, .03, 2.2, y=-.088), R_(1.505, .068, .05, .045, 2.6, y=-.075),
         R_(1.53, .09, .07, .07, 3.2, y=-.045), R_(1.565, .1, .088, .1, 3.6, y=-.018), R_(1.61, .1, .1, .115, 3.3, y=-.008),
         R_(1.68, .1, .108, .12, 2.8, y=.0), R_(1.745, .094, .1, .122, 2.4, y=.008), R_(1.79, .072, .076, .1, 2.2, y=.014),
         R_(1.815, .036, .036, .05, 2.0, y=.02)])
    for sx in (-1, 1):
        ell("ear", hc, sk, (sx * 0.1, 0.012, 1.645), (0.015, 0.026, 0.036), rot=Matrix.Rotation(sx * 0.25, 4, "Z"))
    # long wedge nose
    skin("nose", hc, sk, {"r": ((0, -0.108, 1.675), (0.016, 0.014)), "m": ((0, -0.135, 1.635), (0.019, 0.02)),
         "t": ((0, -0.162, 1.605), (0.022, 0.02)), "b": ((0, -0.142, 1.592), (0.026, 0.014))}, ["r-m-t-b"], sub=2)
    # chin
    ell("chin", hc, sk, (0, -0.112, 1.515), (0.042, 0.022, 0.026))
    # mustache: pencil, curled ends
    tube("stache", hc, M["j_hair"], [V((-0.05, -0.112, 1.592)), V((-0.032, -0.128, 1.584)), V((-0.012, -0.141, 1.583)), V((0, -0.143, 1.584))], 0.0035, 0.0075)
    tube("stache2", hc, M["j_hair"], [V((0.05, -0.112, 1.592)), V((0.032, -0.128, 1.584)), V((0.012, -0.141, 1.583)), V((0, -0.143, 1.584))], 0.0035, 0.0075)
    tube("smirk", hc, M["mouth"], [V((-0.03, -0.124, 1.562)), V((0, -0.131, 1.558)), V((0.03, -0.126, 1.567)), V((0.045, -0.115, 1.578))], 0.0035, 0.003)
    # brows: heavy, one raised
    tube("browR", hc, M["j_hair"], [V((-0.085, -0.1, 1.70)), V((-0.055, -0.118, 1.716)), V((-0.018, -0.122, 1.705))], 0.006, 0.011)
    tube("browL", hc, M["j_hair"], [V((0.085, -0.098, 1.718)), V((0.055, -0.116, 1.736)), V((0.018, -0.121, 1.712))], 0.006, 0.011)
    # glasses
    for sx in (-1, 1):
        c = V((sx * 0.046, -0.127, 1.66))
        rbox("rim", hc, M["gold"], c + V((0, 0.003, 0)), (0.062, 0.006, 0.040), 0.012, rot=Matrix.Rotation(sx * -0.12, 4, "Z"))
        rbox("lens", hc, M["j_lens"], c + V((0, -0.0015, 0)), (0.054, 0.004, 0.032), 0.010, rot=Matrix.Rotation(sx * -0.12, 4, "Z"))
        tube("temple", hc, M["gold"], [c + V((sx * 0.03, 0.004, 0.006)), V((sx * 0.1, -0.04, 1.672)), V((sx * 0.104, 0.02, 1.665))], 0.0025)
    tube("bridge", hc, M["gold"], [V((-0.016, -0.129, 1.672)), V((0, -0.133, 1.676)), V((0.016, -0.129, 1.672))], 0.0028)
    # hair: slick shell + tall glossy pompadour
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=1)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.3 - 0.75 * v.co.y], context="VERTS")
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0.012, 1.70)) @ Matrix.Diagonal((0.104, 0.126, 0.117, 1)), verts=bm.verts)
    me = bpy.data.meshes.new("hair"); bm.to_mesh(me); bm.free(); me.materials.append(M["j_hair"])
    o = link(bpy.data.objects.new("hair", me), hc); s = o.modifiers.new("solid", "SOLIDIFY"); s.thickness = 0.012; s.offset = 1; smooth(o, 2)
    ell("pomp", hc, M["j_hair"], (0, 0.0, 1.808), (0.1, 0.12, 0.04), rot=Matrix.Rotation(-0.12, 4, "X"))
    ell("pomp2", hc, M["j_hair"], (0.006, -0.06, 1.81), (0.094, 0.07, 0.045), rot=Matrix.Rotation(-0.55, 4, "X"))
    eyes(hc, "eye", (0, -0.104), 0.044, 1.66, 0.017, "iris_b", 0.12, -0.08, look=(0, 0), lid_m=sk)
    for sx in (-1, 1):
        ell("burn", hc, M["j_hair"], (sx * 0.099, -0.012, 1.665), (0.008, 0.016, 0.034))
    piv = V((0, 0, 1.46))
    for o in hc.objects:
        o.matrix_world = Matrix.Translation(piv) @ Matrix.Scale(HEAD_S, 4) @ Matrix.Translation(-piv) @ o.matrix_world

def shark2(col):
    jacket(col); shirt(col); pants(col); arms(col); head(col)

# ---------------------------------------------------------------- scene
col = bpy.data.collections.new("shark"); sc.collection.children.link(col); shark2(col)
w = bpy.data.worlds.new("w"); sc.world = w
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.55, 0.56, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.25
def area(name, loc, tgt, energy, colr, size):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.color = colr; l.size = size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (V(tgt) - V(loc)).to_track_quat("-Z", "Y").to_euler()
area("key", (-2.0, -3.0, 3.0), (0, 0, 1.0), 380, (1.0, 0.96, 0.9), 2.5)
area("fill", (2.6, -2.4, 1.4), (0, 0, 1.0), 110, (0.9, 0.95, 1.0), 3.0)
area("rim", (0.5, 3.0, 2.6), (0, 0, 1.2), 300, (1.0, 0.95, 0.9), 2.0)
r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.use_denoising = True
sc.cycles.samples = 24 if QUAL == "preview" else 96
sc.view_settings.view_transform = "AgX"
def cam(loc, tgt, ortho=None, lens=50):
    cd = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", cd); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (V(tgt) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    if ortho: cd.type = "ORTHO"; cd.ortho_scale = ortho
    cd.lens = lens; sc.camera = o
S = 0.00289
views = {"front": ((0, -6, 0.939), (0, 0, 0.939), 305), "side": ((-6, 0, 0.939), (0, 0, 0.939), 200)}
if SHOT == "head":
    for n, (loc, tgt) in {"hfront": ((0, -6, 1.66), (0, 0, 1.66)), "hside": ((-6, 0, 1.66), (0, 0, 1.66))}.items():
        cam(loc, tgt, ortho=160 * S); r.resolution_x = r.resolution_y = 480
        r.filepath = os.path.join(OUT, f"s2_{n}.png"); bpy.ops.render.render(write_still=True)
elif SHOT == "ortho":
    for n, (loc, tgt, wpx) in views.items():
        cam(loc, tgt, ortho=680 * S)
        r.resolution_x, r.resolution_y = wpx, 680
        r.filepath = os.path.join(OUT, f"s2_{n}.png"); bpy.ops.render.render(write_still=True)
else:
    cam((1.6, -3.4, 1.5), (0, 0, 1.15), lens=55)
    r.resolution_x, r.resolution_y = (800, 1000) if QUAL == "preview" else (1200, 1500)
    r.filepath = os.path.join(OUT, f"s2_beauty_{QUAL}.png"); bpy.ops.render.render(write_still=True)
print("DONE", flush=True)
