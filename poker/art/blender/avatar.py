# All In - character test: one stylized poker player at three proportions.
# usage: python avatar.py <compare|turn_2|turn_3|turn_45|face_3> <preview|mid>
import sys, os, math
import bpy, bmesh, addon_utils
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
SHOT = sys.argv[1] if len(sys.argv) > 1 else "compare"
QUAL = sys.argv[2] if len(sys.argv) > 2 else "preview"
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("cycles", default_set=True)
sc = bpy.context.scene

def link(o, col=None):
    (col or sc.collection).objects.link(o); return o

def mat(name, base, rough=0.5, metal=0.0, coat=0.0, coat_rough=0.1, sheen=0.0, sheen_tint=(1, 1, 1),
        sss=0.0, sss_r=(1.0, 0.4, 0.25), spec=0.5):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Sheen Tint"].default_value = (*sheen_tint, 1)
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = sss_r
    b.inputs["Subsurface Scale"].default_value = 0.02
    b.inputs["Specular IOR Level"].default_value = spec
    return m

MAT = {
    "skin":   mat("skin", (0.56, 0.32, 0.21), rough=0.42, sss=0.35, spec=0.45),
    "jacket": mat("jacket", (0.05, 0.003, 0.010), rough=0.7, sheen=0.3, sheen_tint=(0.6, 0.15, 0.2)),
    "sclera": mat("sclera", (0.82, 0.80, 0.78), rough=0.2, coat=0.6, coat_rough=0.05),
    "iris":   mat("iris", (0.09, 0.04, 0.015), rough=0.15, coat=1.0, coat_rough=0.02),
    "pants":  mat("pants", (0.012, 0.012, 0.014), rough=0.65, sheen=0.4),
    "shoes":  mat("shoes", (0.80, 0.78, 0.74), rough=0.35, coat=0.4),
    "hair":   mat("hair", (0.035, 0.018, 0.010), rough=0.45, coat=0.25, coat_rough=0.3),
    "eye":    mat("eye", (0.004, 0.004, 0.005), rough=0.1, coat=1.0, coat_rough=0.02),
    "shirt":  mat("shirt", (0.78, 0.76, 0.72), rough=0.6),
    "gold":   mat("gold", (0.95, 0.66, 0.30), rough=0.2, metal=1.0),
    "lens":   mat("lens", (0.01, 0.01, 0.012), rough=0.05, coat=1.0, coat_rough=0.0, spec=1.0),
    "mouth":  mat("mouth", (0.08, 0.015, 0.015), rough=0.5),
}

# ---------------------------------------------------------------- primitive helpers (into one bmesh)
def ell(bm, c, r, rot=Matrix.Identity(4), seg=32):
    m = Matrix.Translation(c) @ rot @ Matrix.Diagonal((*r, 1))
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1.0, matrix=m)

def capsule(bm, a, b, ra, rb=None, seg=24):
    rb = ra if rb is None else rb
    a, b = Vector(a), Vector(b); d = b - a
    q = d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    m = Matrix.Translation((a + b) / 2) @ q
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=ra, radius2=rb, depth=d.length, matrix=m)
    ell(bm, a, (ra, ra, ra), seg=seg); ell(bm, b, (rb, rb, rb), seg=seg)

def blob(name, fill, m, col, voxel):
    bm = bmesh.new(); fill(bm)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = link(bpy.data.objects.new(name, me), col)
    r = o.modifiers.new("remesh", "REMESH"); r.mode = "VOXEL"; r.voxel_size = voxel; r.use_smooth_shade = True
    s = o.modifiers.new("smooth", "SMOOTH"); s.factor = 0.9; s.iterations = 10
    o.modifiers.new("sub", "SUBSURF").levels = 1
    return o

def part(name, fill, m, col):
    bm = bmesh.new(); fill(bm)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    return link(bpy.data.objects.new(name, me), col)

def on_ellipsoid(c, r, x, z, sink=0.0):
    """front (-y) surface point of ellipsoid centred c with radii r at given x,z"""
    u = 1 - ((x - c[0]) / r[0]) ** 2 - ((z - c[2]) / r[2]) ** 2
    return Vector((x, c[1] - r[1] * math.sqrt(max(u, 0.0)) + sink, z))

# ---------------------------------------------------------------- the character
def build(ratio, name, H=1.0):
    col = bpy.data.collections.new(name)
    hh = H / ratio; hr = hh / 2
    wf = 1.06 if ratio < 2.5 else 1.0
    zc = H - hr
    B = H - hh
    k = 0.8 + (ratio - 2) * 0.36
    sw = hr * wf * k
    sh_z = H - hh - B * 0.05
    tl = B * 0.42
    hip_z = sh_z - tl
    ar = sw * 0.26
    al = B * 0.40
    lr = sw * 0.33
    shoe_h = B * 0.07
    es = max(0.9, 1.0 + (3 - ratio) * 0.28)
    vfine, vbody = 0.0036, 0.0055
    head_c = Vector((0, 0, zc + 0.04 * hr)); head_r = (hr * wf * 0.98, hr * 0.9, hr * 0.96)
    jaw_c = Vector((0, -0.1 * hr, zc - 0.34 * hr)); jaw_r = (0.8 * hr * wf, 0.74 * hr, 0.62 * hr)
    face = lambda x, z, s=0.0: on_ellipsoid(jaw_c if z < zc - 0.25 * hr else head_c,
                                            jaw_r if z < zc - 0.25 * hr else head_r, x, z, s)
    RZ = lambda a: Matrix.Rotation(a, 4, "Z"); RX = lambda a: Matrix.Rotation(a, 4, "X")
    RY = lambda a: Matrix.Rotation(a, 4, "Y")
    sdir = lambda sx: Vector((sx * math.sin(math.radians(11)), 0.04, -math.cos(math.radians(11))))
    sho = lambda sx: Vector((sx * sw * 0.9, 0.01, sh_z - ar * 0.9))

    # skin: cranium + jaw/cheek mass, ears, nose, neck, hands
    def skin(bm):
        ell(bm, head_c, head_r, seg=48)
        ell(bm, jaw_c, jaw_r, seg=40)
        for sx in (-1, 1):
            ell(bm, (sx * hr * wf * 0.93, 0.06 * hr, zc - 0.1 * hr), (0.1 * hr, 0.16 * hr, 0.21 * hr), RY(sx * 0.2))
        ell(bm, face(0, zc - 0.22 * hr, 0.03 * hr), (0.09 * hr, 0.1 * hr, 0.1 * hr))
        ell(bm, face(0, zc - 0.13 * hr, 0.02 * hr), (0.05 * hr, 0.06 * hr, 0.1 * hr))
        capsule(bm, (0, 0.03 * hr, zc - hr * 0.6), (0, 0.03 * hr, sh_z), hh * 0.15)
        for sx in (-1, 1):
            w = sho(sx) + sdir(sx) * al
            hc = w + sdir(sx) * ar * 1.0
            ell(bm, hc, (ar * 0.85, ar * 1.15, ar * 1.3))
            ell(bm, hc + Vector((-sx * ar * 0.25, -ar * 0.85, ar * 0.3)), (ar * 0.36, ar * 0.38, ar * 0.62), RX(0.3))
    blob(name + "_skin", skin, MAT["skin"], col, vfine)

    # jacket: chest + waist masses, soft shoulders, sleeves, collar
    def jacket(bm):
        ell(bm, (0, 0.01, sh_z - tl * 0.3), (sw * 1.0, sw * 0.6, tl * 0.38))
        ell(bm, (0, 0.01, hip_z + tl * 0.32), (sw * 0.9, sw * 0.57, tl * 0.46))
        ell(bm, (0, 0.06 * hr, sh_z + 0.02 * hh), (hh * 0.24, hh * 0.2, hh * 0.09))
        for sx in (-1, 1):
            ell(bm, sho(sx), (ar * 1.35, ar * 1.2, ar * 1.0))
            capsule(bm, sho(sx), sho(sx) + sdir(sx) * al * 0.96, ar * 1.08, ar * 0.95)
            ell(bm, sho(sx) + sdir(sx) * al * 0.96, (ar * 1.12, ar * 1.12, ar * 0.35))
    blob(name + "_jacket", jacket, MAT["jacket"], col, vbody)

    def pants(bm):
        ell(bm, (0, 0.01, hip_z + tl * 0.02), (sw * 0.8, sw * 0.54, tl * 0.24))
        for sx in (-1, 1):
            capsule(bm, (sx * sw * 0.4, 0.01, hip_z), (sx * sw * 0.43, 0.01, shoe_h * 1.3), lr, lr * 0.9)
    blob(name + "_pants", pants, MAT["pants"], col, vbody)

    def shoes(bm):
        for sx in (-1, 1):
            ell(bm, (sx * sw * 0.44, -lr * 0.55, shoe_h * 0.6), (lr * 1.1, lr * 1.8, shoe_h * 0.68))
    blob(name + "_shoes", shoes, MAT["shoes"], col, vbody)
    def soles(bm):
        for sx in (-1, 1):
            ell(bm, (sx * sw * 0.44, -lr * 0.55, shoe_h * 0.22), (lr * 1.16, lr * 1.88, shoe_h * 0.24))
    part(name + "_sole", soles, MAT["pants"], col)

    # hair: snug cap + swept pompadour lobes (front-left to back-right)
    hair_c = head_c + Vector((0, 0.2 * hr, 0.2 * hr))
    hair_r = (head_r[0] * 1.06, head_r[1] * 1.08, head_r[2] * 0.94)
    def hair(bm):
        ell(bm, hair_c, hair_r, seg=48)
        ell(bm, (0, 0.4 * hr, zc - 0.1 * hr), (0.8 * hr * wf, 0.6 * hr, 0.66 * hr))
        lobes = [(-0.32, 0.72, -0.55, 0.38), (-0.05, 0.82, -0.4, 0.42), (0.25, 0.78, -0.2, 0.4),
                 (0.48, 0.62, 0.05, 0.34), (-0.5, 0.55, -0.3, 0.3)]
        for x, z, yaw, s in lobes:
            p = on_ellipsoid(hair_c, hair_r, x * hr * wf, zc + z * hr, 0.16 * hr)
            ell(bm, p, (s * hr * 1.5, s * hr * 0.9, s * hr * 0.6), RZ(yaw) @ RX(-0.5))
    blob(name + "_hair", hair, MAT["hair"], col, vfine)

    # eyes: sclera, iris, pupil, lash line
    for sx in (-1, 1):
        x = sx * 0.31 * hr * wf; z = zc - 0.04 * hr
        p = face(x, z, 0.05 * hr)
        part(name + "_sclera", lambda bm, p=p: ell(bm, p, (0.14 * hr * es, 0.07 * hr, 0.17 * hr * es), RZ(sx * -0.3)),
             MAT["sclera"], col)
        q = p + Vector((-sx * 0.012 * hr, -0.045 * hr, -0.005 * hr))
        part(name + "_iris", lambda bm, q=q: ell(bm, q, (0.095 * hr * es, 0.04 * hr, 0.12 * hr * es), RZ(sx * -0.3)),
             MAT["iris"], col)
        q2 = q + Vector((0, -0.025 * hr, 0))
        part(name + "_pupil", lambda bm, q2=q2: ell(bm, q2, (0.05 * hr * es, 0.02 * hr, 0.065 * hr * es)),
             MAT["eye"], col)
        lash = [face(x + sx * t * 0.15 * hr * es, z + (0.15 - 0.06 * t * t) * hr * es, 0.035 * hr) for t in (-1, 0, 1)]
        part(name + "_lash", lambda bm, l=lash: (capsule(bm, l[0], l[1], 0.022 * hr, seg=10),
             capsule(bm, l[1], l[2], 0.022 * hr, 0.012 * hr, seg=10)), MAT["eye"], col)
        b0 = face(x - sx * 0.12 * hr, z + 0.3 * hr * es, 0.02 * hr)
        b1 = face(x + sx * 0.14 * hr, z + 0.33 * hr * es, 0.02 * hr)
        part(name + "_brow", lambda bm, b0=b0, b1=b1: capsule(bm, b0, b1, 0.04 * hr, 0.03 * hr, seg=12),
             MAT["hair"], col)
    mp = [face(t * 0.17 * hr, zc - 0.43 * hr + 0.035 * hr * t * t + 0.01 * hr * t, 0.012 * hr) for t in (-1, -0.5, 0, 0.5, 1)]
    def mouth(bm):
        for i in range(4):
            capsule(bm, mp[i], mp[i + 1], (0.014 if i in (0, 3) else 0.02) * hr, (0.02 if i in (0, 2) else 0.014) * hr, seg=10)
    part(name + "_mouth", mouth, MAT["mouth"], col)

    # sunglasses pushed up on the hair: lenses + gold rims + bridge
    for sx in (-1, 1):
        p = on_ellipsoid(hair_c, hair_r, sx * 0.3 * hr, zc + 0.7 * hr, -0.14 * hr)
        rot = RZ(sx * -0.3) @ RX(-1.05)
        part(name + "_lens", lambda bm, p=p, rot=rot: ell(bm, p, (0.2 * hr, 0.035 * hr, 0.15 * hr), rot), MAT["lens"], col)
        def rim(bm, p=p, rot=rot):
            for i in range(64):
                t = 2 * math.pi * i / 64
                ell(bm, p + (rot @ Vector((0.21 * hr * math.cos(t), 0, 0.16 * hr * math.sin(t)))),
                    (0.026 * hr,) * 3, seg=8)
        part(name + "_rim", rim, MAT["gold"], col)
    a = on_ellipsoid(hair_c, hair_r, -0.1 * hr, zc + 0.74 * hr, -0.15 * hr)
    b = on_ellipsoid(hair_c, hair_r, 0.1 * hr, zc + 0.74 * hr, -0.15 * hr)
    part(name + "_bridge", lambda bm: capsule(bm, a, b, 0.022 * hr, seg=10), MAT["gold"], col)

    # open collar: white shirt V + lapels, gold chain
    top = sh_z - tl * 0.02; bot = sh_z - tl * 0.5; fy = -sw * 0.55
    def chain(bm):
        for i in range(36):
            t = math.pi * (0.15 + 0.7 * i / 35)
            ell(bm, (sw * 0.24 * math.cos(t), fy - sw * 0.05 + sw * 0.18 * (1 - math.sin(t)), top + sw * 0.05 - sw * 0.32 * math.sin(t)),
                (0.006,) * 3, seg=8)
    part(name + "_chain", chain, MAT["gold"], col)
    return col

# ---------------------------------------------------------------- stage
def stage():
    # cyclorama backdrop
    bm = bmesh.new(); prof = []
    R = 2.0
    prof.append((-8, 0)); prof.append((2, 0))
    for i in range(1, 17):
        t = math.pi / 2 * i / 16; prof.append((2 + R * math.sin(t), R - R * math.cos(t)))
    prof.append((4, 8))
    rows = []
    for x in (-12, 12):
        rows.append([bm.verts.new((x, y, z)) for y, z in prof])
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    me = bpy.data.meshes.new("cyc"); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(mat("bg", (0.045, 0.042, 0.04), rough=0.7))
    link(bpy.data.objects.new("cyc", me))

    def area(name, loc, tgt, energy, col, size):
        l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.color = col; l.size = size
        o = link(bpy.data.objects.new(name, l)); o.location = loc
        o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    area("key", (-2.6, -3.2, 3.2), (0, 0, 0.6), 900, (1.0, 0.9, 0.8), 2.2)
    area("fill", (3.2, -3.0, 1.4), (0, 0, 0.6), 160, (0.8, 0.88, 1.0), 3.0)
    area("rimL", (-2.6, 2.4, 2.2), (0, 0, 0.7), 700, (1.0, 0.72, 0.45), 1.2)
    area("rimR", (2.8, 2.2, 2.0), (0, 0, 0.7), 600, (0.7, 0.82, 1.0), 1.2)
    w = bpy.data.worlds.new("w"); sc.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.01, 0.01, 0.011, 1)

def place(col, loc, rz):
    e = link(bpy.data.objects.new("inst", None))
    e.instance_type = "COLLECTION"; e.instance_collection = col
    e.location = loc; e.rotation_euler = (0, 0, rz)

def camera(loc, tgt, lens, fstop=11, focus=None):
    cd = bpy.data.cameras.new("cam"); cd.lens = lens
    cam = link(bpy.data.objects.new("cam", cd)); cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    cd.dof.focus_distance = (Vector(focus or tgt) - Vector(loc)).length
    sc.camera = cam

stage()
VAR = {"2": 2.0, "3": 3.0, "45": 4.5}
if SHOT == "compare":
    for i, (k, r) in enumerate(VAR.items()):
        place(build(r, "v" + k), ((i - 1) * 0.95, 0, 0), math.radians(-28))
    camera((0, -6.2, 0.75), (0, 0, 0.5), 60)
elif SHOT.startswith("turn_"):
    col = build(VAR[SHOT[5:]], "v")
    for i, rz in enumerate((0, -45, -90, 180)):
        place(col, ((i - 1.5) * 0.78, 0, 0), math.radians(rz))
    camera((0, -6.6, 0.7), (0, 0, 0.5), 60)
elif SHOT.startswith("face_"):
    r = VAR[SHOT[5:]]
    place(build(r, "v"), (0, 0, 0), math.radians(-22))
    hh = 1.0 / r
    camera((0.25, -1.9, 1.0 - hh * 0.45), (0, 0, 1.0 - hh * 0.62), 85, fstop=2.8)

r = sc.render; r.engine = "CYCLES"
sc.cycles.device = "CPU"; sc.cycles.use_denoising = True
if QUAL == "mid":
    r.resolution_x, r.resolution_y = 1600, 900; sc.cycles.samples = 128
else:
    r.resolution_x, r.resolution_y = 960, 540; sc.cycles.samples = 40
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
r.filepath = os.path.join(OUT, f"av_{SHOT}_{QUAL}.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", SHOT, flush=True)
