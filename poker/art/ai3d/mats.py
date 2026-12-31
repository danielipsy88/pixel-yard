# Segment the painted mesh into real materials (jacket, shirt, pants, skin, hair, gold, lens, shoes) and render in Cycles.
# usage: python mats.py <painted.blend> <out_prefix>
import sys, math, colorsys, bpy, numpy as np
from mathutils import Vector as V
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); OUT = sys.argv[2]
sc = bpy.context.scene
o = [x for x in bpy.data.objects if x.type == 'MESH'][0]; me = o.data
co = np.array([v.co[:] for v in me.vertices])
col = np.array([c.color[:3] for c in me.color_attributes['Col'].data])
srgb = np.where(col <= 0.0031308, col * 12.92, 1.055 * np.power(np.clip(col, 0, 1), 1 / 2.4) - 0.055)
hsv = np.array([colorsys.rgb_to_hsv(*c) for c in srgb]); H, S, Vv = hsv[:, 0] * 360, hsv[:, 1], hsv[:, 2]
x, y, z = co[:, 0], co[:, 1], co[:, 2]
NAMES = ['jacket', 'shirt', 'pants', 'skin', 'hair', 'gold', 'lens', 'shoe']
lab = np.zeros(len(co), int)  # default jacket
dark = Vv < 0.30
skin = (H > 5) & (H < 40) & (S > 0.2) & (Vv > 0.3)
face = (z > 1.5) & (z < 1.78) & (y < -0.02) & (np.abs(x) < 0.12)
lab[dark & (z > 0.95)] = 1                      # shirt (torso)
lab[skin] = 3
lab[(z > 1.52) & ~skin] = 4                     # head: anything not skin is hair
lab[face & skin] = 3
lab[face & dark] = 4                            # brows, mustache
lens = face & dark & (z > 1.628) & (z < 1.688) & (np.abs(x) > 0.012)
lab[(z <= 0.95) & dark] = 2
lab[(z < 0.76) & ~((np.abs(x) > 0.22) & skin)] = 2
lab[(z < 0.11) & dark] = 7
gold = (H > 28) & (H < 55) & (S > 0.35) & (Vv > 0.45) & (z > 1.3) & (z < 1.5)
lab[gold] = 5
# polygon majority + neighbourhood smoothing
F = [list(p.vertices) for p in me.polygons]
fl = np.array([np.bincount(lab[f], minlength=8).argmax() for f in F])
v2f = [[] for _ in co]
for i, f in enumerate(F):
    for v in f: v2f[v].append(i)
nb = [set() for _ in F]
for fs in v2f:
    for a in fs: nb[a].update(fs)
for it in range(6):
    new = fl.copy()
    for i in range(len(F)):
        cnt = np.bincount(fl[list(nb[i])], minlength=8)
        if cnt[fl[i]] < 0.35 * cnt.sum(): new[i] = cnt.argmax()
    fl = new
print({n: int((fl == k).sum()) for k, n in enumerate(NAMES)})
def M(name, base, rough, metal=0, coat=0, sss=0, trans=0, sheen=0):
    m = bpy.data.materials.new(name); b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal; b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = 0.08
    b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Radius'].default_value = (1, .35, .2); b.inputs['Subsurface Scale'].default_value = 0.01
    b.inputs['Transmission Weight'].default_value = trans; b.inputs['Sheen Weight'].default_value = sheen
    return m
mats = [M('jacket', (0.62, 0.57, 0.48), 0.42, coat=0.35, sheen=0.2), M('shirt', (0.012, 0.012, 0.014), 0.3, coat=0.4),
        M('pants', (0.016, 0.016, 0.018), 0.5, coat=0.15), M('skin', (0.50, 0.25, 0.15), 0.45, sss=0.25),
        M('hair', (0.008, 0.008, 0.01), 0.2, coat=1.0), M('gold', (0.95, 0.68, 0.32), 0.2, metal=1),
        M('lens', (0.20, 0.08, 0.03), 0.04, coat=1, trans=0.4), M('shoe', (0.01, 0.01, 0.01), 0.15, coat=1)]
me.materials.clear()
for m in mats: me.materials.append(m)
for p, k in zip(me.polygons, fl): p.material_index = int(k)
import bmesh
from mathutils import Matrix
def rbox(name, m, c, size, bev):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*size, 1)))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=4, affect='EDGES', profile=0.5)
    mm = bpy.data.meshes.new(name); bm.to_mesh(mm); bm.free(); mm.materials.append(m)
    ob = bpy.data.objects.new(name, mm); sc.collection.objects.link(ob)
    for p in mm.polygons: p.use_smooth = True
    return ob
def tube(name, m, pts, r):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 4
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (*q, 1)
    ob = bpy.data.objects.new(name, cu); sc.collection.objects.link(ob); cu.materials.append(m); return ob
cen = {}; dims = []
for sx in (-1, 1):
    sel = lens & (np.sign(x) == sx)
    if sel.sum() < 20: continue
    P = co[sel]; lo, hi = np.percentile(P, 10, 0), np.percentile(P, 90, 0)
    cen[sx] = V(((lo[0] + hi[0]) / 2, P[:, 1].min(), (lo[2] + hi[2]) / 2)); dims.append((hi[0] - lo[0], hi[2] - lo[2]))
if len(cen) == 2:
    ax = (abs(cen[-1].x) + abs(cen[1].x)) / 2; az = (cen[-1].z + cen[1].z) / 2; ay = min(cen[-1].y, cen[1].y) - 0.004
    w_ = min(max(np.mean([d[0] for d in dims]), 0.042), 0.054); h_ = min(max(np.mean([d[1] for d in dims]), 0.026), 0.034)
    for sx in (-1, 1):
        cc = V((sx * ax, ay, az)); cen[sx] = cc
        rbox('rim', mats[5], cc + V((0, 0.002, 0)), (w_ + 0.007, 0.004, h_ + 0.006), 0.006)
        rbox('lens', mats[6], cc - V((0, 0.001, 0)), (w_, 0.003, h_), 0.006)
        tube('temple', mats[5], [cc + V((sx * (w_ / 2 + 0.003), 0.002, 0.008)), V((sx * (ax + 0.05), ay + 0.05, az + 0.01)), V((sx * (ax + 0.055), ay + 0.14, az))], 0.002)
    tube('bridge', mats[5], [cen[-1] + V((w_ / 2, 0, 0.008)), V((0, ay - 0.004, az + 0.012)), cen[1] + V((-w_ / 2, 0, 0.008))], 0.0022)
print('glasses', {k: tuple(round(t, 3) for t in v) for k, v in cen.items()})
sm = o.modifiers.new('smooth', 'SMOOTH'); sm.factor = 0.5; sm.iterations = 3
bpy.ops.wm.save_as_mainfile(filepath=OUT + '.blend')
# nightclub studio render
for ob in [ob for ob in bpy.data.objects if ob.type in ('LIGHT',)]: bpy.data.objects.remove(ob)
w = sc.world or bpy.data.worlds.new('w'); sc.world = w; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.02, 0.018, 0.016, 1)
def area(loc, e, c, sz):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = sz; l.color = c; ob = bpy.data.objects.new('l', l); sc.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = (V((0, 0, 1.1)) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
area((-1.8, -2.6, 2.8), 650, (1, .93, .85), 2.0); area((2.4, -2.2, 1.3), 160, (.85, .9, 1), 2.5)
area((-1.6, 2.2, 2.2), 700, (1, .72, .42), 1.2); area((1.8, 2.0, 2.0), 500, (.6, .75, 1), 1.2)
if not sc.camera:
    cdat = bpy.data.cameras.new('c'); sc.camera = bpy.data.objects.new('c', cdat); sc.collection.objects.link(sc.camera)
cam = sc.camera; cd = cam.data; r = sc.render; r.engine = 'CYCLES'; sc.cycles.use_denoising = True; sc.cycles.samples = 64; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'
for n, loc, tgt, lens, res in (('q', (1.7, -3.9, 1.45), 1.0, 50, (700, 900)), ('face', (0.45, -1.35, 1.66), 1.63, 85, (700, 700)),
                               ('front', (0, -4.6, 1.05), 0.95, 50, (700, 900))):
    cam.location = loc; cam.rotation_euler = (V((0, 0, tgt)) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.type = 'PERSP'; cd.lens = lens; r.resolution_x, r.resolution_y = res
    r.filepath = f'{OUT}_{n}.png'; bpy.ops.render.render(write_still=True)
print('DONE', flush=True)
