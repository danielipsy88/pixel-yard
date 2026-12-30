import sys, time, torch; sys.path.insert(0, '/tmp/claude-0/s/137183659740/scratchpad/hy3d')
from PIL import Image
from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
D = '/tmp/claude-0/s/137183659740/scratchpad/hyrun/'
imgs = {k: Image.open(D + k + '.png').convert('RGBA') for k in ('front', 'left', 'back')}
p = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained('tencent/Hunyuan3D-2mv', subfolder='hunyuan3d-dit-v2-mv-turbo',
        variant='fp16', device='cpu', dtype=torch.bfloat16)
p.enable_flashvdm() if hasattr(p, 'enable_flashvdm') else None
p.vae.to(torch.float32); t = time.time(); print('loaded', flush=True)
mesh = p(image=imgs, num_inference_steps=10, octree_resolution=320, num_chunks=20000,
         generator=torch.manual_seed(7), output_type='trimesh')[0]
print('secs', time.time() - t, flush=True)
mesh.export(D + 'shark_hy.glb'); print('saved', flush=True)
