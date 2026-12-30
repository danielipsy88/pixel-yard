import sys; sys.path.insert(0, '/tmp/claude-0/s/137183659740/scratchpad/hy3d')
from PIL import Image
from rembg import remove, new_session
src = Image.open('/home/user/pixel-yard/poker/art/concepts/05-shark-turnaround.jpg').convert('RGB')
S = new_session("isnet-general-use"); rb = lambda im: remove(im, session=S)
for n, (a, b) in {'front': (30, 355), 'left': (735, 945), 'back': (995, 1305)}.items():
    im = rb(src.crop((a, 45, b, 712)))
    bb = im.getbbox(); im = im.crop(bb)
    s = int(max(im.size) * 1.15); c = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    c.paste(im, ((s - im.width) // 2, (s - im.height) // 2)); c.resize((512, 512)).save(f'/tmp/claude-0/s/137183659740/scratchpad/hyrun/{n}.png')
print('ok')
