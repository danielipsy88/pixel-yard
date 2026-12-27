# All In - character cast v2. Shape language: Shark = triangle, Mama = circle, Rookie = rectangle.
# Bodies are skin-modifier skeletons (posed directly), garments are layered skins with boolean cut-outs.
# usage: python cast.py <shot> <preview|mid>   shot: shark | lineup | silhouette | face_shark
import sys, os, math
import bpy, bmesh, addon_utils
from mathutils import Matrix, Vector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
SHOT = sys.argv[1] if len(sys.argv) > 1 else "shark"
QUAL = sys.argv[2] if len(sys.argv) > 2 else "preview"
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

# ================================================================ SHARK (triangle)
def shark(col):
    S = M["skin_w"]
    # head: square jaw, narrow crown -> inverted trapezoid
    skin("sh_head", col, S, {
        "n0": ((0, 0.02, 0.655), 0.05), "n1": ((0, 0.02, 0.70), 0.055),
        "jaw": ((0, -0.008, 0.762), (0.12, 0.098)), "chk": ((0, -0.004, 0.815), (0.118, 0.104)),
        "brw": ((0, 0.004, 0.87), (0.108, 0.1)), "crn": ((0, 0.012, 0.92), (0.09, 0.085)),
        "top": ((0, 0.016, 0.95), (0.04, 0.04))}, ["n0-n1-jaw-chk-brw-crn-top"])
    for sx in (-1, 1):
        ell("sh_ear", col, S, (sx * 0.11, 0.025, 0.82), (0.015, 0.026, 0.032))
    # nose: strong wedge
    skin("sh_nose", col, S, {"a": ((0, -0.098, 0.858), 0.018), "b": ((0, -0.13, 0.806), (0.034, 0.026)),
                             "c": ((0, -0.11, 0.792), 0.024)}, ["a-b-c"])
    # chin cleft hint
    # cool half-lidded eyes behind tinted gold aviators pushed down the nose
    for sx in (-1, 1):
        rbox("sh_lens", col, M["lens"], (sx * 0.05, -0.11, 0.838), (0.06, 0.009, 0.044), 0.014,
             Matrix.Rotation(sx * -0.12, 4, "Z") @ Matrix.Rotation(-0.12, 4, "X"))
        tube("sh_rim", col, M["gold"], [(sx * 0.02, -0.112, 0.852), (sx * 0.074, -0.106, 0.854), (sx * 0.104, -0.06, 0.85), (sx * 0.11, 0.0, 0.84)], 0.0035, sub=1)
    tube("sh_bridge", col, M["gold"], [(-0.02, -0.116, 0.847), (0, -0.12, 0.851), (0.02, -0.116, 0.847)], 0.0032, sub=1)
    # brows: one raised, angular
    tube("sh_brow", col, M["s_hair"], [(-0.075, -0.09, 0.878), (-0.045, -0.103, 0.888), (-0.014, -0.104, 0.878)], 0.009, 0.006)
    tube("sh_brow", col, M["s_hair"], [(0.014, -0.104, 0.886), (0.045, -0.103, 0.902), (0.075, -0.09, 0.896)], 0.006, 0.009)
    # smirk (asymmetric)
    tube("sh_mouth", col, M["mouth"], [(-0.022, -0.1, 0.774), (0.0, -0.103, 0.771), (0.022, -0.101, 0.776), (0.036, -0.096, 0.786)], 0.0028, 0.0042)
    # hair: slick pompadour, locks sweep up and back
    skin("sh_cap", col, M["s_hair"], {"fb": ((0, -0.075, 0.9), (0.092, 0.03)), "q": ((0.01, -0.09, 0.985), (0.088, 0.05)),
         "t": ((0.0, -0.025, 1.015), (0.088, 0.07)), "bk": ((0, 0.055, 0.965), (0.085, 0.06)),
         "nb": ((0, 0.075, 0.86), (0.075, 0.04))}, ["fb-q-t-bk-nb"])
    for sx in (-1, 1):
        skin("sh_side", col, M["s_hair"], {"a": ((sx * 0.088, -0.04, 0.925), (0.012, 0.03)), "b": ((sx * 0.1, 0.0, 0.895), (0.011, 0.04)),
             "c": ((sx * 0.097, 0.045, 0.87), (0.012, 0.035)), "d": ((sx * 0.08, 0.07, 0.84), (0.01, 0.02))}, ["a-b-c-d"])
    for x, h in ((-0.05, 0.0), (-0.015, 0.012), (0.025, 0.008), (0.06, -0.01)):
        tube("sh_lock", col, M["s_hair"], [(x, -0.11, 0.975 + h), (x * 1.05, -0.07, 1.035 + h), (x * 1.1, 0.0, 1.05 + h * 0.5),
             (x * 1.05, 0.06, 1.01)], 0.022, 0.003)
    # body: inverted triangle. shirt (black) under suit (white), suit cut with deep V
    torso = {"pel": ((0, 0.01, 0.345), (0.125, 0.09)), "wst": ((0, 0.01, 0.46), (0.122, 0.086)),
             "chs": ((0, 0.0, 0.565), (0.215, 0.125)), "uch": ((0, 0.01, 0.625), (0.215, 0.115)),
             "col": ((0, 0.02, 0.672), (0.075, 0.065)),
             "shL": ((0.215, 0.02, 0.638), 0.09), "elL": ((0.285, -0.01, 0.50), 0.068), "wrL": ((0.27, -0.07, 0.385), 0.054),
             "shR": ((-0.215, 0.02, 0.638), 0.09), "elR": ((-0.335, 0.03, 0.525), 0.068), "wrR": ((-0.2, 0.03, 0.44), 0.054)}
    skin("sh_suit", col, M["s_suit"], torso, ["pel-wst-chs-uch-col", "uch-shL-elL-wrL", "uch-shR-elR-wrR"])
    bm = bmesh.new(); vs = []
    for (x, y, z) in [(-0.095, -0.1, 0.685), (0.095, -0.1, 0.685), (0, -0.122, 0.555), (0, -0.124, 0.685)]:
        vs.append(bm.verts.new((x, y, z))); vs.append(bm.verts.new((x, y + 0.03, z)))
    bmesh.ops.convex_hull(bm, input=vs)
    me = bpy.data.meshes.new("vplate"); bm.to_mesh(me); bm.free(); me.materials.append(M["s_shirt"])
    o = link(bpy.data.objects.new("vplate", me), col); o.modifiers.new("bev", "BEVEL").width = 0.003
    ell("sh_chest", col, S, (0, -0.105, 0.665), (0.035, 0.03, 0.04))
    # lapels: flat angular wedges along the V
    for sx in (-1, 1):
        rbox("sh_lapel", col, M["s_suit"], (sx * 0.05, -0.122, 0.62), (0.028, 0.012, 0.16), 0.005,
             Matrix.Rotation(sx * 0.55, 4, "Y"))
    # gold chain with pendant chip
    pts = [(math.sin(t) * 0.045, -0.11 + (1 - math.cos(t)) * 0.0, 0.672 - math.cos(t * 0.5) * 0.0 - (1 - abs(t) / 1.4) * 0.07)
           for t in [i / 10 * 2.8 - 1.4 for i in range(11)]]
    tube("sh_chain", col, M["gold"], pts, 0.0035, sub=1)
    ell("sh_pend", col, M["gold"], (0, -0.117, 0.6), (0.014, 0.004, 0.014))
    # sleeve cuffs (black shirt peeking), hands
    for sx, w, d in ((1, V((0.27, -0.07, 0.385)), V((0, -0.3, -1))), (-1, V((-0.2, 0.03, 0.44)), V((1, 0, -0.3)))):
        d.normalize()
        ell("sh_cuff", col, M["s_shirt"], w + d * 0.01, (0.042, 0.042, 0.042))
        ell("sh_hand", col, S, w + d * 0.05, (0.052, 0.062, 0.068), Matrix.Rotation(sx * 0.3, 4, "Y"))
        ell("sh_thumb", col, S, w + d * 0.04 + V((-sx * 0.02, -0.035, 0.01)), (0.018, 0.018, 0.032))
    ell("sh_ring", col, M["gold"], V((0.27, -0.07, 0.385)) + V((0.02, -0.035, -0.07)), (0.012, 0.012, 0.006))
    # pants + pointy loafers: tiny legs
    pants = {"pel": ((0, 0.01, 0.40), (0.08, 0.06)), "hpL": ((0.058, 0.01, 0.37), 0.058), "knL": ((0.066, -0.005, 0.2), 0.044),
             "anL": ((0.07, -0.01, 0.035), 0.04), "hpR": ((-0.058, 0.01, 0.37), 0.058), "knR": ((-0.07, -0.01, 0.2), 0.044),
             "anR": ((-0.085, -0.01, 0.035), 0.04)}
    skin("sh_pants", col, M["s_pants"], pants, ["hpL-pel-hpR", "hpL-knL-anL", "hpR-knR-anR"])
    for x, yaw in ((0.07, 0.1), (-0.085, -0.25)):
        skin("sh_shoe", col, M["s_shoe"], {"h": ((x, 0.02, 0.035), (0.034, 0.03)), "m": ((x, -0.035, 0.03), (0.036, 0.026)),
                                           "t": ((x - yaw * 0.08, -0.095, 0.02), (0.016, 0.014))}, ["h-m-t"])
    # chip in the hanging hand
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=0.028, radius2=0.028, depth=0.007,
                                            matrix=Matrix.Translation((0.255, -0.15, 0.33)) @ Matrix.Rotation(1.2, 4, "X"))
    me = bpy.data.meshes.new("chip"); bm.to_mesh(me); bm.free(); me.materials.append(mat("chip", (0.45, 0.02, 0.03), rough=0.4, coat=0.3))
    smooth(link(bpy.data.objects.new("chip", me), col), 0)

# ---------------------------------------------------------------- stage
def stage(silhouette=False):
    bm = bmesh.new(); prof = [(-8, 0), (1.5, 0)]
    for i in range(1, 17):
        t = math.pi / 2 * i / 16; prof.append((1.5 + 1.5 * math.sin(t), 1.5 - 1.5 * math.cos(t)))
    prof.append((3, 8))
    rows = [[bm.verts.new((x, y, z)) for y, z in prof] for x in (-12, 12)]
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    me = bpy.data.meshes.new("cyc"); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(mat("bg", (0.9, 0.9, 0.9) if silhouette else (0.05, 0.046, 0.044), rough=0.8))
    sc.collection.objects.link(bpy.data.objects.new("cyc", me))
    def area(name, loc, tgt, energy, colr, size):
        l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.color = colr; l.size = size
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        o.rotation_euler = (V(tgt) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    area("key", (-1.8, -2.4, 2.6), (0, 0, 0.6), 520, (1.0, 0.9, 0.8), 1.6)
    area("fill", (2.4, -2.2, 1.0), (0, 0, 0.6), 90, (0.8, 0.88, 1.0), 2.5)
    area("rimL", (-1.8, 1.8, 1.8), (0, 0, 0.7), 520, (1.0, 0.7, 0.42), 1.0)
    area("rimR", (2.0, 1.6, 1.6), (0, 0, 0.7), 460, (0.6, 0.78, 1.0), 1.0)
    w = bpy.data.worlds.new("w"); sc.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.01, 0.01, 0.011, 1)

def camera(loc, tgt, lens, fstop=16):
    cd = bpy.data.cameras.new("cam"); cd.lens = lens
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); cam.location = loc
    cam.rotation_euler = (V(tgt) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop; cd.dof.focus_distance = (V(tgt) - V(loc)).length
    sc.camera = cam

def group(name, fn, loc=(0, 0, 0), rz=0.0):
    col = bpy.data.collections.new(name); fn(col)
    e = bpy.data.objects.new(name + "_i", None); sc.collection.objects.link(e)
    e.instance_type = "COLLECTION"; e.instance_collection = col; e.location = loc; e.rotation_euler = (0, 0, rz)
    return col

stage(silhouette=(SHOT == "silhouette"))
if SHOT in ("shark", "silhouette"):
    for i, rz in enumerate((-20, -60, 160)):
        pass
    col = bpy.data.collections.new("shark"); shark(col)
    for i, rz in enumerate((0, -35, -90, 180)):
        e = bpy.data.objects.new("i", None); sc.collection.objects.link(e)
        e.instance_type = "COLLECTION"; e.instance_collection = col; e.location = ((i - 1.5) * 0.78, 0, 0)
        e.rotation_euler = (0, 0, math.radians(rz))
    camera((0, -6.0, 0.62), (0, 0, 0.5), 60)
elif SHOT == "face_shark":
    group("shark", shark, rz=math.radians(-25))
    camera((0.12, -1.25, 0.86), (0, 0, 0.83), 85, fstop=4)

if SHOT == "silhouette":
    bpy.data.objects["cyc"].hide_render = True
    for n in ("key", "fill", "rimL", "rimR"): bpy.data.objects[n].hide_render = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    blk = bpy.data.materials.new("blk"); nt = blk.node_tree; nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Strength"].default_value = 0
    o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], o.inputs[0])
    sc.view_layers[0].material_override = blk
    sc.view_settings.view_transform = "Standard"
r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.use_denoising = True
if QUAL == "mid":
    r.resolution_x, r.resolution_y = 1600, 900; sc.cycles.samples = 128
else:
    r.resolution_x, r.resolution_y = 960, 540; sc.cycles.samples = 32
if SHOT != "silhouette": sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
r.filepath = os.path.join(OUT, f"{SHOT}_{QUAL}.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", SHOT, flush=True)
