# All In - style frames, direction A (night club) + C peak moments.
# usage: python scene.py <shot|all> <preview|final>
import sys, os, math, random
import bpy, bmesh, addon_utils
from mathutils import Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "tex"); OUT = os.path.join(HERE, "out")
SHOT = sys.argv[1] if len(sys.argv) > 1 else "all"
QUAL = sys.argv[2] if len(sys.argv) > 2 else "preview"

THEME = sys.argv[3] if len(sys.argv) > 3 else "emerald"
THEMES = {
  "emerald":  dict(felt=(0.004,0.032,0.015), leather=(0.016,0.010,0.007), lrough=0.38, lcoat=0.35,
                   wood=((0.035,0.013,0.006),(0.09,0.038,0.017)), metal=(0.95,0.66,0.30), mrough=0.22,
                   carpet=(0.014,0.004,0.005), wall=(0.022,0.006,0.007), lamp=(1.0,0.80,0.60),
                   bokeh=[(1.0,0.62,0.30),(1.0,0.62,0.30),(0.95,0.80,0.45),(1.0,0.18,0.10)],
                   strip=(1.0,0.55,0.15), strip_on=1.2, rim=(1.0,0.72,0.42),
                   back=((84,16,30),(104,26,40),(196,152,78))),
  "midnight": dict(felt=(0.003,0.010,0.045), leather=(0.005,0.007,0.013), lrough=0.32, lcoat=0.45,
                   wood=((0.010,0.009,0.009),(0.028,0.024,0.022)), metal=(0.80,0.82,0.86), mrough=0.16,
                   carpet=(0.003,0.005,0.014), wall=(0.005,0.007,0.018), lamp=(0.86,0.90,1.0),
                   bokeh=[(0.55,0.70,1.0),(0.85,0.90,1.0),(0.30,0.50,1.0),(1.0,0.75,0.5)],
                   strip=(0.30,0.60,1.0), strip_on=2.0, rim=(0.60,0.75,1.0),
                   back=((16,24,56),(28,38,78),(190,196,212))),
  "bordeaux": dict(felt=(0.038,0.003,0.008), leather=(0.11,0.038,0.013), lrough=0.45, lcoat=0.25,
                   wood=((0.05,0.012,0.006),(0.13,0.035,0.016)), metal=(0.95,0.60,0.47), mrough=0.22,
                   carpet=(0.007,0.004,0.003), wall=(0.016,0.009,0.005), lamp=(1.0,0.76,0.55),
                   bokeh=[(1.0,0.55,0.30),(1.0,0.30,0.18),(1.0,0.70,0.45),(1.0,0.15,0.12)],
                   strip=(1.0,0.28,0.20), strip_on=1.2, rim=(1.0,0.60,0.40),
                   back=((20,50,34),(30,66,46),(214,150,120))),
  "onyx":     dict(felt=(0.0055,0.0055,0.006), leather=(0.007,0.007,0.007), lrough=0.30, lcoat=0.5,
                   wood=((0.005,0.005,0.005),(0.012,0.011,0.010)), metal=(0.86,0.60,0.26), mrough=0.30,
                   carpet=(0.006,0.005,0.004), wall=(0.010,0.009,0.008), lamp=(1.0,0.78,0.55),
                   bokeh=[(1.0,0.60,0.25),(1.0,0.70,0.35),(1.0,0.50,0.20),(1.0,0.80,0.50)],
                   strip=(1.0,0.60,0.20), strip_on=1.5, rim=(1.0,0.70,0.38),
                   back=((14,14,16),(26,26,28),(200,150,70))),
  "royal":    dict(felt=(0.004,0.016,0.085), leather=(0.17,0.008,0.012), lrough=0.30, lcoat=0.6,
                   wood=((0.09,0.045,0.018),(0.19,0.10,0.04)), metal=(1.0,0.72,0.28), mrough=0.14,
                   carpet=(0.06,0.004,0.006), wall=(0.018,0.007,0.028), lamp=(1.0,0.86,0.70),
                   bokeh=[(1.0,0.80,0.40),(1.0,0.90,0.70),(1.0,0.70,0.30),(0.9,0.85,1.0)],
                   strip=(1.0,0.75,0.30), strip_on=2.0, rim=(1.0,0.80,0.50),
                   back=((150,18,30),(170,36,46),(230,180,80))),
  "neon":     dict(felt=(0.010,0.002,0.032), trim_emit=(0.1,0.85,1.0), leather=(0.62,0.62,0.66), lrough=0.25, lcoat=0.8,
                   wood=((0.004,0.004,0.005),(0.008,0.008,0.010)), metal=(0.92,0.92,0.95), mrough=0.08,
                   carpet=(0.004,0.003,0.010), wall=(0.006,0.003,0.012), lamp=(0.90,0.86,1.0),
                   bokeh=[(1.0,0.10,0.70),(0.10,0.80,1.0),(0.60,0.20,1.0),(1.0,0.10,0.70)],
                   strip=(1.0,0.08,0.65), strip_on=10.0, rim=(0.25,0.80,1.0),
                   back=((16,10,28),(32,20,54),(60,220,255))),
}
T = THEMES[THEME]
random.seed(7)

addon_utils.enable("cycles", default_set=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("cycles", default_set=True)
sc = bpy.context.scene
FELT_Z = 0.76

# ---------------------------------------------------------------- helpers
def link(o):
    sc.collection.objects.link(o); return o

def mat(name, base, rough=0.5, metal=0.0, coat=0.0, coat_rough=0.05, sheen=0.0,
        sheen_tint=(1, 1, 1), emit=None, estr=0.0, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Sheen Tint"].default_value = (*sheen_tint, 1)
    b.inputs["Specular IOR Level"].default_value = spec
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = estr
    return m

def add_bump(m, scale, strength, distance=0.001, kind="NOISE", detail=8.0):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "NOISE":
        t = nt.nodes.new("ShaderNodeTexNoise"); t.inputs["Detail"].default_value = detail
        out = t.outputs["Fac"]
    else:
        t = nt.nodes.new("ShaderNodeTexVoronoi"); out = t.outputs["Distance"]
    t.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = distance
    nt.links.new(out, bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

def emission_mat(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*col, 1)
    e.inputs["Strength"].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], o.inputs[0])
    return m

def img_mat(name, path, rough=0.55, coat=0.03):
    m = mat(name, (1, 1, 1), rough=rough, coat=coat, spec=0.18)
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path)
    t.interpolation = "Cubic"
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0; mx.inputs[7].default_value = (0.5, 0.5, 0.5, 1)
    nt.links.new(t.outputs["Color"], mx.inputs[6])
    nt.links.new(mx.outputs[2], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m

def mesh_obj(name, bm, mats=(), smooth=False, angle=None):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    if smooth:
        for p in me.polygons: p.use_smooth = True
        if angle: me.set_sharp_from_angle(angle=angle)
    return link(bpy.data.objects.new(name, me))

def stadium(a, r, n=40, z=0.0):
    pts = []
    for i in range(n + 1):
        t = -math.pi / 2 + math.pi * i / n; pts.append((a + r * math.cos(t), r * math.sin(t), z))
    for i in range(n + 1):
        t = math.pi / 2 + math.pi * i / n; pts.append((-a + r * math.cos(t), r * math.sin(t), z))
    return pts

def tube(name, pts, radius, m, zscale=1.0, loc=(0, 0, 0), res=10):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (*q, 1)
    sp.use_cyclic_u = True; sp.use_smooth = True
    cu.bevel_depth = radius; cu.bevel_resolution = res; cu.fill_mode = "FULL"
    cu.materials.append(m)
    o = link(bpy.data.objects.new(name, cu)); o.location = loc; o.scale = (1, 1, zscale)
    return o

def ring(name, inner, outer, m, smooth=False):
    bm = bmesh.new()
    vi = [bm.verts.new(p) for p in inner]; vo = [bm.verts.new(p) for p in outer]
    n = len(vi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vi[i], vi[j], vo[j], vo[i]))
    bm.normal_update()
    return mesh_obj(name, bm, [m], smooth=smooth)

def look(o, target):
    d = Vector(target) - o.location
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

# ---------------------------------------------------------------- materials
M = {}
M["felt"] = add_bump(mat("felt", T["felt"], rough=0.95, sheen=0.0,
                         sheen_tint=(0.2, 0.55, 0.3)), 900, 0.12, 0.0004)
M["leather"] = add_bump(mat("leather", T["leather"], rough=T["lrough"], coat=T["lcoat"],
                            coat_rough=0.18), 260, 0.18, 0.0006, kind="VORONOI")
M["wood"] = mat("wood", (0.07, 0.028, 0.012), rough=0.35, coat=1.0, coat_rough=0.02)
M["gold"] = mat("gold", T["metal"], rough=T["mrough"], metal=1.0, emit=T.get("trim_emit"), estr=12 if T.get("trim_emit") else 0)
M["goldprint"] = mat("goldprint", tuple(c * 0.9 for c in T["metal"]), rough=0.45, metal=0.85)
M["apron"] = mat("apron", (0.012, 0.010, 0.009), rough=0.6)
M["carpet"] = add_bump(mat("carpet", T["carpet"], rough=1.0, sheen=0.4), 120, 0.3, 0.002)
M["hood"] = mat("hood", (0.01, 0.01, 0.012), rough=0.3, metal=0.6, coat=0.6)
M["diffuser"] = emission_mat("diffuser", T["lamp"], 1.5)
M["edge"] = mat("cardedge", (0.85, 0.82, 0.76), rough=0.5)

# wood grain via wave texture
nt = M["wood"].node_tree
w = nt.nodes.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = 40
w.inputs["Distortion"].default_value = 6; w.inputs["Detail"].default_value = 4
cr = nt.nodes.new("ShaderNodeValToRGB")
cr.color_ramp.elements[0].color = (*T["wood"][0], 1)
cr.color_ramp.elements[1].color = (*T["wood"][1], 1)
nt.links.new(w.outputs["Fac"], cr.inputs["Fac"])
nt.links.new(cr.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])

# ---------------------------------------------------------------- table
A = 0.62
felt_pts = stadium(A, 0.56, z=FELT_Z)
bm = bmesh.new(); vs = [bm.verts.new(p) for p in felt_pts]; bm.faces.new(vs)
o = mesh_obj("felt", bm, [M["felt"]])
md = o.modifiers.new("s", "SOLIDIFY"); md.thickness = 0.03

ring("racetrack", stadium(A, 0.56, z=FELT_Z + 0.004), stadium(A, 0.645, z=FELT_Z + 0.004), M["wood"])
ring("racetrack_lip", stadium(A, 0.56, z=FELT_Z), stadium(A, 0.56, z=FELT_Z + 0.004), M["wood"])
tube("trim", stadium(A, 0.648, n=60), 0.0055, M["gold"], loc=(0, 0, FELT_Z + 0.007))
tube("rail", stadium(A, 0.725, n=60), 0.085, M["leather"], zscale=0.52, loc=(0, 0, FELT_Z + 0.03), res=12)
tube("betline", stadium(A, 0.40, n=60), 0.0028, M["goldprint"], zscale=0.15, loc=(0, 0, FELT_Z + 0.0003))
ring("apron", stadium(A, 0.78, z=FELT_Z - 0.02), stadium(A, 0.74, z=FELT_Z - 0.16), M["apron"])
ring("apron_band", stadium(A, 0.74, z=FELT_Z - 0.16), stadium(A, 0.30, z=FELT_Z - 0.16), M["apron"])
for x in (-0.55, 0.55):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=0.16, radius2=0.09, depth=0.6)
    o = mesh_obj("leg", bm, [M["hood"]], smooth=True, angle=0.5); o.location = (x, 0, 0.3)

# under-rail light strip (the "C" peak accent)
M["strip"] = emission_mat("strip", T["strip"], 0.0)
ring("strip", stadium(A, 0.79, z=FELT_Z - 0.005), stadium(A, 0.79, z=FELT_Z - 0.02), M["strip"])

# logo
def text(body, size, loc, m, font="LiberationSerif-Bold.ttf", spacing=1.0, extrude=0.0003):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = body
    cu.font = bpy.data.fonts.load("/usr/share/fonts/truetype/liberation/" + font)
    cu.size = size; cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.extrude = extrude
    cu.space_character = spacing; cu.materials.append(m)
    o = link(bpy.data.objects.new("t", cu)); o.location = loc
    return o
text("ALL IN", 0.13, (0, -0.02, FELT_Z + 0.0004), M["goldprint"], spacing=1.25)
text("PRIVATE  CLUB", 0.026, (0, -0.105, FELT_Z + 0.0004), M["goldprint"],
     font="LiberationSerif-Regular.ttf", spacing=1.6)

# floor + room
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=20)
mesh_obj("floor", bm, [M["carpet"]])
M["bokeh_w"] = emission_mat("bw", T["bokeh"][0], 25)
M["bokeh_r"] = emission_mat("br", T["bokeh"][3], 18)
M["bokeh_g"] = emission_mat("bg", T["bokeh"][2], 30)
for i in range(70):
    ang = random.uniform(0, 2 * math.pi); d = random.uniform(13.0, 15.8)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=random.uniform(0.03, 0.07))
    o = mesh_obj("bokeh", bm, [random.choice([M["bokeh_w"], M["bokeh_w"], M["bokeh_g"], M["bokeh_r"]])])
    o.location = (d * math.cos(ang), d * math.sin(ang), random.uniform(1.0, 3.6))
    o.visible_shadow = False


# room shell: dark burgundy wall + ceiling so the club has edges
M["wall"] = add_bump(mat("wall", T["wall"], rough=0.7), 3, 0.4, 0.01)
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=96, radius1=16, radius2=16, depth=5)
for f in bm.faces: f.normal_flip()
o = mesh_obj("wall", bm, [M["wall"]]); o.location = (0, 0, 2.5)
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=20)
o = mesh_obj("ceiling", bm, [mat("ceil", (0.006, 0.005, 0.005), rough=0.8)]); o.location = (0, 0, 4.2)
o.rotation_euler = (math.pi, 0, 0)

# lamp hood above the table
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
o = mesh_obj("hood", bm, [M["hood"]]); o.scale = (2.3, 0.62, 0.16); o.location = (0, 0, 2.0)
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
o = mesh_obj("diffuser", bm, [M["diffuser"]]); o.scale = (2.2, 0.56, 1); o.location = (0, 0, 1.925)
o.rotation_euler = (math.pi, 0, 0); o.visible_shadow = False
tube("hoodtrim", [(-1.15, -0.31, 0), (1.15, -0.31, 0), (1.15, 0.31, 0), (-1.15, 0.31, 0)], 0.006,
     M["gold"], loc=(0, 0, 1.93))

L = bpy.data.lights.new("lamp", "AREA"); L.shape = "RECTANGLE"; L.size = 2.1; L.size_y = 0.5
L.energy = 110; L.color = T["lamp"]
o = link(bpy.data.objects.new("lamp", L)); o.location = (0, 0, 1.90)

def spot(name, loc, target, energy, col, size=35, blend=0.6, radius=0.15):
    l = bpy.data.lights.new(name, "SPOT"); l.energy = energy; l.color = col
    l.spot_size = math.radians(size); l.spot_blend = blend; l.shadow_soft_size = radius
    o = link(bpy.data.objects.new(name, l)); o.location = loc; look(o, target); return o

world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.004, 0.006, 1)

# ---------------------------------------------------------------- chips
CH_R, CH_H = 0.0195, 0.0034
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=72, radius1=CH_R, radius2=CH_R, depth=CH_H)
edges = [e for e in bm.edges if len(e.link_faces) == 2 and
         abs(e.link_faces[0].normal.z - e.link_faces[1].normal.z) > 0.5]
bmesh.ops.bevel(bm, geom=edges, offset=0.00055, segments=3, affect="EDGES", profile=0.6)
CHIP_ME = bpy.data.meshes.new("chip"); bm.to_mesh(CHIP_ME); bm.free()
for p in CHIP_ME.polygons: p.use_smooth = True
CHIP_ME.set_sharp_from_angle(angle=math.radians(40))

def chip_mat(name, base, stripe, inlay, n=8):
    m = mat(name, base, rough=0.42, coat=0.25, coat_rough=0.25)
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    N = lambda t: nt.nodes.new(t)
    def mth(op, a, bb=None, v=None):
        x = N("ShaderNodeMath"); x.operation = op
        nt.links.new(a, x.inputs[0])
        if bb is not None: nt.links.new(bb, x.inputs[1])
        if v is not None: x.inputs[1].default_value = v
        return x.outputs[0]
    tc = N("ShaderNodeTexCoord"); sep = N("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    x, y = sep.outputs[0], sep.outputs[1]
    r = mth("SQRT", mth("ADD", mth("MULTIPLY", x, x), mth("MULTIPLY", y, y)))
    ang = mth("ARCTAN2", y, x)
    s = mth("FRACT", mth("MULTIPLY", ang, v=n / (2 * math.pi)))
    stripe_m = mth("MULTIPLY", mth("LESS_THAN", s, v=0.38), mth("GREATER_THAN", r, v=0.0158))
    inlay_m = mth("LESS_THAN", r, v=0.0122)
    ring_m = mth("MULTIPLY", mth("GREATER_THAN", r, v=0.0122), mth("LESS_THAN", r, v=0.0132))
    def mix(fac, c1, c2):
        mx = N("ShaderNodeMix"); mx.data_type = "RGBA"
        nt.links.new(fac, mx.inputs["Factor"])
        if isinstance(c1, tuple): mx.inputs[6].default_value = (*c1, 1)
        else: nt.links.new(c1, mx.inputs[6])
        mx.inputs[7].default_value = (*c2, 1)
        return mx.outputs[2]
    c = mix(stripe_m, base, stripe)
    c = mix(inlay_m, c, inlay)
    c = mix(ring_m, c, (0.95, 0.66, 0.30))
    nt.links.new(c, b.inputs["Base Color"])
    nt.links.new(ring_m, b.inputs["Metallic"])
    return m

CHIPS = {
    "red":   chip_mat("c_red", (0.42, 0.018, 0.025), (0.85, 0.82, 0.76), (0.60, 0.08, 0.08)),
    "black": chip_mat("c_blk", (0.012, 0.012, 0.014), (0.80, 0.58, 0.28), (0.05, 0.05, 0.055)),
    "ivory": chip_mat("c_ivo", (0.72, 0.66, 0.55), (0.42, 0.02, 0.03), (0.80, 0.75, 0.64)),
    "green": chip_mat("c_grn", (0.015, 0.16, 0.08), (0.85, 0.82, 0.76), (0.05, 0.25, 0.13)),
    "gold":  chip_mat("c_gld", (0.62, 0.36, 0.015), (0.02, 0.015, 0.012), (0.80, 0.52, 0.08)),
}

def chip(col, loc, rot=(0, 0, None)):
    o = bpy.data.objects.new("chip", CHIP_ME); link(o)
    o.material_slots[0].link = "OBJECT" if CHIP_ME.materials else "DATA"
    return o

CHIP_ME.materials.append(CHIPS["red"])
def chip(col, loc, rot=None):
    o = link(bpy.data.objects.new("chip", CHIP_ME))
    o.material_slots[0].link = "OBJECT"; o.material_slots[0].material = CHIPS[col]
    o.location = loc
    o.rotation_euler = rot if rot else (0, 0, random.uniform(0, 6.28))
    return o

def stack(x, y, n, col, z0=FELT_Z, jitter=0.0006):
    for k in range(n):
        chip(col, (x + random.uniform(-jitter, jitter), y + random.uniform(-jitter, jitter),
                   z0 + CH_H / 2 + k * CH_H))

def player_stack(cx, cy, cols, heights):
    # cluster of columns, front row first
    offs = [(-0.021, 0), (0.021, 0), (0, 0.036), (-0.042, 0.036), (0.042, 0.036)]
    for (dx, dy), col, h in zip(offs, cols, heights):
        stack(cx + dx, cy + dy, h, col)

# ---------------------------------------------------------------- cards
def card(code, loc, rz=0.0, up=True, tilt=0.0):
    w, h, rad, seg = 0.063, 0.088, 0.005, 6
    poly = []
    for cx, cy, a0 in [(w/2-rad, h/2-rad, 0), (-w/2+rad, h/2-rad, 90), (-w/2+rad, -h/2+rad, 180), (w/2-rad, -h/2+rad, 270)]:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg); poly.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    th = 0.00035
    bm = bmesh.new(); uv = bm.loops.layers.uv.new()
    top = [bm.verts.new((x, y, th)) for x, y in poly]
    bot = [bm.verts.new((x, y, 0)) for x, y in poly]
    f = bm.faces.new(top); f.material_index = 0
    for l in f.loops: l[uv].uv = (l.vert.co.x / w + 0.5, l.vert.co.y / h + 0.5)
    f = bm.faces.new(list(reversed(bot))); f.material_index = 1
    for l in f.loops: l[uv].uv = (1 - (l.vert.co.x / w + 0.5), l.vert.co.y / h + 0.5)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n; f = bm.faces.new((bot[i], bot[j], top[j], top[i])); f.material_index = 2
    key = "card_" + code
    if key not in M: M[key] = img_mat(key, os.path.join(TEX, key + ".png"))
    if "back" not in M: M["back"] = img_mat("back", os.path.join(TEX, f"back_{THEME}.png"), rough=0.3, coat=0.3)
    o = mesh_obj("card", bm, [M[key], M["back"], M["edge"]])
    o.location = loc
    o.rotation_euler = Euler((tilt, 0 if up else math.pi, rz), "XYZ")
    return o

def button(loc):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=0.022, radius2=0.022, depth=0.007)
    o = mesh_obj("btn", bm, [mat("btn", (0.82, 0.80, 0.75), rough=0.3, coat=0.4)], smooth=True,
                 angle=math.radians(40))
    o.location = (loc[0], loc[1], FELT_Z + 0.0035)
    bm = bmesh.new(); uv = bm.loops.layers.uv.new()
    vs = [bm.verts.new((0.0205 * math.cos(a), 0.0205 * math.sin(a), 0))
          for a in [2 * math.pi * i / 64 for i in range(64)]]
    f = bm.faces.new(vs)
    for l in f.loops: l[uv].uv = (l.vert.co.x / 0.044 + 0.5, l.vert.co.y / 0.044 + 0.5)
    t = mesh_obj("btntop", bm, [img_mat("btnimg", os.path.join(TEX, "button.png"), rough=0.3, coat=0.4)])
    t.location = (loc[0], loc[1], FELT_Z + 0.0071); t.rotation_euler = (0, 0, loc[2])

# ---------------------------------------------------------------- layout
SEATS = []  # (x, y, angle toward center)
for t in (-40, 40):
    a = math.radians(t); SEATS.append((A + 0.43 * math.cos(a), 0.43 * math.sin(a)))
    SEATS.append((-A - 0.43 * math.cos(a), 0.43 * math.sin(a)))
SEATS += [(0.36, 0.44), (-0.36, 0.44), (0.46, -0.44), (-0.46, -0.44)]
HERO = (0.0, -0.45)

palette = ["black", "red", "ivory", "green", "gold"]
for (x, y) in SEATS:
    cols = random.sample(palette, 4); hs = [random.randint(6, 19) for _ in range(4)]
    ang = math.atan2(-y, -x)
    player_stack(x, y, cols, hs)
    # face-down hole cards, inward from the stack
    cx, cy = x + 0.11 * math.cos(ang), y + 0.11 * math.sin(ang)
    rz = ang - math.pi / 2
    card("As", (cx - 0.012, cy, FELT_Z + 0.0004), rz + 0.12, up=False)
    card("As", (cx + 0.012, cy + 0.003, FELT_Z + 0.0008), rz - 0.08, up=False)

button((0.30, -0.36, 0.4))

# community cards (turn)
board = ["Qs", "Js", "4d", "9h"]
for i, c in enumerate(board):
    card(c, (-0.105 + i * 0.07, 0.17, FELT_Z + 0.0004), random.uniform(-0.02, 0.02))
card("Th", (-0.105 + 4 * 0.07, 0.17, FELT_Z + 0.0004), 0.015, up=False)  # river not dealt: burn stub

# pot
for (dx, dy, col, n) in [(0, 0, "black", 14), (0.04, 0.005, "red", 11), (-0.04, 0.0, "gold", 9),
                         (0.02, 0.036, "ivory", 7), (-0.02, 0.036, "green", 12), (0.06, 0.04, "red", 5)]:
    stack(0.0 + dx, -0.20 + dy, n, col)
for i in range(9):  # loose chips
    a = random.uniform(0, 6.28); d = random.uniform(0.07, 0.11)
    chip(random.choice(palette), (d * math.cos(a), -0.20 + d * 0.6 * math.sin(a), FELT_Z + CH_H / 2 + 0.0002),
         (random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), random.uniform(0, 6.28)))

# hero
if SHOT in ("allin",):
    # stack pushed in, mid-motion: chips sliding + flying
    for i in range(34):
        t = i / 25
        x = random.uniform(-0.06, 0.06); y = -0.40 + 0.17 * t + random.uniform(-0.02, 0.02)
        z = FELT_Z + CH_H / 2 + max(0, math.sin(t * math.pi)) * random.uniform(0.02, 0.20)
        chip(random.choice(["black", "gold", "red"]), (x, y, z),
             (random.uniform(-0.9, 0.9), random.uniform(-0.9, 0.9), random.uniform(0, 6.28)))
    M["spark"] = emission_mat("spark", (1.0, 0.7, 0.3), 40)
    for i in range(40):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=6, v_segments=4, radius=random.uniform(0.0008, 0.002))
        o = mesh_obj("spark", bm, [M["spark"]]); o.visible_shadow = False
        o.location = (random.uniform(-0.12, 0.12), random.uniform(-0.42, -0.15), FELT_Z + random.uniform(0.02, 0.25))
    for (dx, col, n) in [(-0.03, "black", 16), (0.015, "gold", 13), (0.055, "red", 9)]:
        stack(dx, -0.32, n, col)
else:
    player_stack(HERO[0] + 0.10, HERO[1] - 0.02, ["black", "gold", "red", "ivory"], [17, 12, 15, 8])

hero_cards_up = SHOT in ("seat", "allin", "hero")
card("As", (-0.035, -0.47, FELT_Z + 0.0004), 0.10, up=hero_cards_up)
card("Ks", (-0.010, -0.475, FELT_Z + 0.004), -0.14, up=hero_cards_up, tilt=math.radians(-6))


# ---------------------------------------------------------------- background tables (club depth)
col = bpy.data.collections.new("TABLE")
for o in list(sc.collection.objects):
    if o.name.startswith(("floor", "bokeh", "wall", "ceiling")): continue
    col.objects.link(o)
for (bx, by, rz) in [(-4.6, 3.6, 0.3), (4.8, 4.2, -0.2), (0.4, 6.8, 0.05), (-5.8, -1.6, 1.3), (5.6, -0.8, 1.6)]:
    e = link(bpy.data.objects.new("bgtable", None))
    e.instance_type = "COLLECTION"; e.instance_collection = col
    e.location = (bx, by, 0); e.rotation_euler = (0, 0, rz)

# ---------------------------------------------------------------- shots
SH = {
    "test":  ((0.0, 0.05, 1.25), (0.0, 0.17, FELT_Z), 50, 16, (0.0, 0.17, FELT_Z)),
    # name: cam loc, target, lens, fstop, focus point, lights tweak
    "seat":  ((0.05, -0.88, 0.99), (-0.02, 0.05, 0.75), 28, 3.5, (-0.02, -0.47, FELT_Z)),
    "allin": ((0.72, -0.98, 0.97), (-0.02, -0.28, 0.85), 50, 2.2, (0.0, -0.29, FELT_Z + 0.06)),
    "pot":   ((0.16, -0.48, 0.815), (0.0, -0.18, 0.775), 65, 1.6, (0.0, -0.215, FELT_Z + 0.02)),
    "hero":  ((1.55, -1.95, 1.62), (0.0, 0.04, 0.70), 29, 5.6, (0.0, -0.1, FELT_Z)),
    "wide":  ((-2.4, -2.7, 1.62), (0.0, 0.0, 0.95), 30, 4.0, (0.0, 0.0, FELT_Z)),
}

def setup(name):
    loc, tgt, lens, fs, focus = SH[name]
    for o in [o for o in sc.objects if o.type == "CAMERA" or o.name.startswith("fx_")]:
        bpy.data.objects.remove(o)
    cd = bpy.data.cameras.new("cam"); cd.lens = lens; cd.clip_start = 0.01
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fs; cd.dof.aperture_blades = 7
    cam = link(bpy.data.objects.new("cam", cd)); cam.location = loc; look(cam, tgt)
    cd.dof.focus_distance = (Vector(focus) - Vector(loc)).length
    sc.camera = cam
    # rim / back lights relative to camera
    cx, cy = loc[0], loc[1]
    back = (-cx * 1.4, -cy * 1.8 + 0.2, 1.55)
    if name == "allin":
        bpy.data.materials["strip"].node_tree.nodes["Emission"].inputs["Strength"].default_value = 30
        o = spot("fx_rim", back, (0, -0.25, 0.85), 1600, (1.0, 0.55, 0.18), size=30, radius=0.25)
        o = spot("fx_key", (0.4, -0.9, 1.6), (0, -0.28, 0.78), 260, (1.0, 0.86, 0.7), size=22, radius=0.3)
    else:
        bpy.data.materials["strip"].node_tree.nodes["Emission"].inputs["Strength"].default_value = T["strip_on"]
        spot("fx_rim", back, (0, 0, 0.8), 260, T["rim"], size=35, radius=0.3)

r = sc.render; r.engine = "CYCLES"
cy_ = sc.cycles; cy_.device = "CPU"
cy_.use_denoising = True
try: cy_.denoiser = "OPENIMAGEDENOISE"
except Exception: pass
cy_.max_bounces = 6; cy_.glossy_bounces = 3; cy_.transparent_max_bounces = 4
cy_.sample_clamp_indirect = 6
if QUAL == "mid":
    r.resolution_x, r.resolution_y = 1600, 900; cy_.samples = 128
elif QUAL == "final":
    r.resolution_x, r.resolution_y = 1920, 1080; cy_.samples = 160
else:
    r.resolution_x, r.resolution_y = 960, 540; cy_.samples = 48
cy_.use_adaptive_sampling = True
sc.view_settings.view_transform = "AgX"
for lk in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast", "None"):
    try: sc.view_settings.look = lk; break
    except Exception: continue
sc.view_settings.exposure = -0.2
r.image_settings.file_format = "PNG"

shots = list(SH) if SHOT == "all" else [SHOT]
for s in shots:
    setup(s)
    r.filepath = os.path.join(OUT, f"{s}_{THEME}_{QUAL}.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", s, flush=True)
if QUAL == "final" or SHOT == "seat":
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"table_{SHOT}.blend"))
