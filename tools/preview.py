import numpy as np, sys
from PIL import Image
def tone(rgb):
    c = 1 - np.exp(-rgb * 1.6)
    return np.clip(c ** (1/1.6), 0, 1)
ims = []
for n in sys.argv[2:]:
    d = np.load('build/render/%s.npz' % n)
    im = (tone(d['rgba'][..., :3]) * 255).astype(np.uint8)
    ims.append(Image.fromarray(im).resize((im.shape[1]*2, im.shape[0]*2), Image.NEAREST))
W = sum(i.width for i in ims[:2]); rows = (len(ims)+1)//2
sheet = Image.new('RGB', (ims[0].width*2, ims[0].height*rows))
for k, i in enumerate(ims): sheet.paste(i, ((k%2)*ims[0].width, (k//2)*ims[0].height))
sheet.save(sys.argv[1])
