import sys
from PIL import Image
# crop.py out.png x y file...
out, x, y = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ims = [Image.open(f).crop((x-40, y-56, x+40, y+16)).resize((320, 288), Image.NEAREST) for f in sys.argv[4:]]
s = Image.new('RGB', (320*len(ims), 288))
for k, i in enumerate(ims): s.paste(i, (k*320, 0))
s.save(out)
