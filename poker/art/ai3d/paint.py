# Import Hunyuan mesh, orient it, project front/left/back reference images as vertex colours (with occlusion), render.
# usage: python paint.py <glb> <out_prefix> [flipx]
import sys, os, math, bpy, bmesh, numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
from PIL import Image
D = '/tmp/claude-0/s/137183659740/scratchpad/hyrun/'
GLB, OUTP = sys.argv[1], sys.argv[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
for o in obs: o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]
if len(obs) > 1: bpy.ops.object.join()
o = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = o.data
# drop small loose fragments, then densify for sharper paint
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
seen = set(); parts = []
for v in bm.verts:
    if v.index in seen: continue
    stack = [v]; comp = []; seen.add(v.index)
    while stack:
        x = stack.pop(); comp.append(x)
        for e in x.link_edges:
            y = e.other_vert(x)
            if y.index not in seen: seen.add(y.index); stack.append(y)
    parts.append(comp)
big = max(len(c) for c in parts)
kill = [v for c in parts if len(c) < 0.15 * big for v in c]
bmesh.ops.delete(bm, geom=kill, context='VERTS'); print('parts', len(parts), 'removed', len(kill))
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.to_mesh(me); bm.free(); me.update()
co = np.array([v.co[:] for v in me.vertices])
print('verts', len(co), 'bbox', co.min(0), co.max(0))
# gltf import already converts Y-up to Z-up; height on z. Scale so height = 1.85, feet at 0
h = co[:, 2].max() - co[:, 2].min(); s = 1.85 / h
c = (co.max(0) + co.min(0)) / 2
M = Matrix.Scale(s, 4) @ Matrix.Translation(V((-c[0], -c[1], -co[:, 2].min())))
me.transform(M); me.update()
co = np.array([v.co[:] for v in me.vertices])
bm = bmesh.new(); bm.from_mesh(me); bvh = BVHTree.FromBMesh(bm); bm.free()
me.calc_loop_triangles() if hasattr(me, 'calc_loop_triangles') else None
nrm = np.array([v.normal[:] for v in me.vertices])
# views: name -> (dir to camera, image-x axis in world, image)
FLIP = len(sys.argv) > 3
views = {'front': (V((0, -1, 0)), V((1, 0, 0))), 'left': (V((1, 0, 0)), V((0, 1, 0))), 'back': (V((0, 1, 0)), V((-1, 0, 0)))}
if FLIP:
    views = {'front': (V((0, 1, 0)), V((-1, 0, 0))), 'left': (V((-1, 0, 0)), V((0, -1, 0))), 'back': (V((0, -1, 0)), V((1, 0, 0)))}
acc = np.zeros((len(co), 3)); wsum = np.zeros(len(co))
for name, (dcam, ax) in views.items():
    im = Image.open(D + name + '.png').convert('RGBA'); A = np.asarray(im).astype(np.float32) / 255
    ys, xs = np.nonzero(A[:, :, 3] > 0.5); ib = (xs.min(), xs.max(), ys.min(), ys.max())
    u = co @ np.array(ax[:]); z = co[:, 2]
    # map mesh projected bbox -> image alpha bbox
    px = ib[0] + (u - u.min()) / (u.max() - u.min()) * (ib[1] - ib[0])
    py = ib[3] - (z - z.min()) / (z.max() - z.min()) * (ib[3] - ib[2])
    facing = nrm @ np.array(dcam[:])
    for i in range(len(co)):
        f = facing[i]
        if f <= 0.05: continue
        p = V(co[i]) + dcam * 0.002
        hit = bvh.ray_cast(p, dcam, 5.0)
        if hit[0] is not None: continue
        xi, yi = int(round(px[i])), int(round(py[i]))
        if not (0 <= xi < A.shape[1] and 0 <= yi < A.shape[0]): continue
        col = A[yi, xi]
        if col[3] < 0.5: continue
        w = f ** 4
        acc[i] += w * col[:3]; wsum[i] += w
    print('view', name, flush=True)
miss = wsum == 0
cols = acc / np.maximum(wsum, 1e-6)[:, None]
# fill unseen verts from neighbours
adj = [[] for _ in co]
for e in me.edges: a, b = e.vertices; adj[a].append(b); adj[b].append(a)
for it in range(30):
    todo = np.nonzero(miss)[0]
    if not len(todo): break
    for i in todo:
        nb = [j for j in adj[i] if not miss[j]]
        if nb: cols[i] = cols[nb].mean(0); miss[i] = False
ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
srgb = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
lin = srgb(cols)
for i, v in enumerate(ca.data): v.color = (*lin[i], 1)
for p in me.polygons: p.use_smooth = True
mat = bpy.data.materials.new('vc'); nt = mat.node_tree; b = nt.nodes['Principled BSDF']
a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'Col'; nt.links.new(a.outputs['Color'], b.inputs['Base Color'])
b.inputs['Roughness'].default_value = 0.5; b.inputs['Coat Weight'].default_value = 0.1
me.materials.clear(); me.materials.append(mat)
bpy.ops.wm.save_as_mainfile(filepath=OUTP + '.blend')
# render front / side / 3-4
sc = bpy.context.scene
w = bpy.data.worlds.new('w'); sc.world = w; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.5, 0.5, 0.52, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.5
def area(loc, e, sz=2.5):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = sz; ob = bpy.data.objects.new('l', l); sc.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = (V((0, 0, 1)) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
area((-2, -3, 3), 320); area((2.6, -2.4, 1.4), 90); area((0.5, 3, 2.6), 260)
cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam
r = sc.render; r.engine = 'CYCLES'; sc.cycles.samples = 32; sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'
shots = {'front': ((0, -6, 0.93), 2.0, (500, 560)), 'side': ((6, 0, 0.93), 2.0, (500, 560)), 'q': ((2.2, -4.5, 1.4), None, (600, 760)),
         'face': ((0.5, -2.0, 1.62), None, (600, 600))}
for n, (loc, osz, res) in shots.items():
    cam.location = loc; tgt = V((0, 0, 0.93 if osz else (1.62 if n == 'face' else 1.0)))
    cam.rotation_euler = (tgt - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    if osz: cd.type = 'ORTHO'; cd.ortho_scale = osz
    else: cd.type = 'PERSP'; cd.lens = 50 if n == 'q' else 85
    r.resolution_x, r.resolution_y = res
    r.filepath = f'{OUTP}_{n}.png'; bpy.ops.render.render(write_still=True)
print('DONE', flush=True)
