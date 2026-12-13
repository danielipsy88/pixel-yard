import sys
import numpy as np
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32) / 255
h, w, _ = im.shape
y, x = np.mgrid[0:h, 0:w]
d = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2)
vig = 1 - 0.42 * np.clip((d - 0.55) / 0.9, 0, 1) ** 1.6
im = im * vig[..., None]
rng = np.random.default_rng(3)
im = im + rng.normal(0, 0.012, im.shape).astype(np.float32)
Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)).save(dst, quality=92)
