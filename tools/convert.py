"""Turn prerendered art into Master System data: palettes, deduplicated and
reduced tiles, tilemaps, sprite frames, banked C sources and gameplay tables."""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, '..', 'build', 'render')
GEN = os.path.join(HERE, '..', 'gen')
PREV = os.path.join(HERE, '..', 'build', 'preview')
os.makedirs(GEN, exist_ok=True); os.makedirs(PREV, exist_ok=True)
meta = json.load(open(os.path.join(R, 'meta.json')))
KINDS = ('iris', 'hollow', 'warden', 'husk')

BG_BUDGET = 364          # BG tiles 0..363; sprite tiles 364..447
SPR_BASE = 364
LEVELS = np.array([0, 85, 170, 255]) / 255.0
SMS64 = np.array([[LEVELS[r], LEVELS[g], LEVELS[b]] for b in range(4) for g in range(4) for r in range(4)])
def sms_byte(c):
    q = [int(np.argmin(abs(LEVELS - v))) for v in c]
    return q[0] | (q[1] << 2) | (q[2] << 4)

SAT = 1.25
def tone(rgb, exposure=1.8):
    c = np.clip((1 - np.exp(-rgb * exposure)) ** (1 / 1.45), 0, 1)
    l = c.mean(-1, keepdims=True)
    return np.clip(l + (c - l) * SAT, 0, 1)

def choose_palette(pix, k, fixed=()):
    """greedy pick k of the 64 SMS colours minimising squared error"""
    q = np.round(pix * 31).astype(int)
    keys, counts = np.unique(q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2], return_counts=True)
    cols = np.stack([keys // 1024, (keys // 32) % 32, keys % 32], 1) / 31.0
    d = ((cols[:, None, :] - SMS64[None]) ** 2).sum(-1)      # N x 64
    # luminance-aware weighting: errors in dark tones matter a lot here
    chosen = list(fixed)
    best = np.full(len(cols), 1e9) if not chosen else d[:, chosen].min(1)
    while len(chosen) < k:
        gains = (counts[:, None] * np.maximum(0, best[:, None] - d)).sum(0)
        gains[chosen] = -1
        c = int(np.argmax(gains))
        if gains[c] <= 0: break
        chosen.append(c); best = np.minimum(best, d[:, c])
    while len(chosen) < k: chosen.append(0)
    return chosen

MIXPEN = 0.06
MIXMAX = 0.40
MIXCHROMA = 0.04
def chroma2(d):
    m = d.mean(-1, keepdims=True)
    return ((d - m) ** 2).sum(-1)
def choose_palette_mix(pix, k):
    """greedy palette choice where a pixel may also be a 2x2 checker mix of two entries"""
    q = np.round(pix * 31).astype(int)
    keys, counts = np.unique(q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2], return_counts=True)
    cols = np.stack([keys // 1024, (keys // 32) % 32, keys % 32], 1) / 31.0
    dpure = ((cols[:, None, :] - SMS64[None]) ** 2).sum(-1)            # N x 64
    chosen = []; best = np.full(len(cols), 1e9)
    while len(chosen) < k:
        cand = dpure.copy()
        for j in chosen:
            mid = (SMS64 + SMS64[j]) / 2                                 # 64 x 3
            dd2 = ((SMS64 - SMS64[j]) ** 2).sum(-1)
            pen = MIXPEN * dd2 + np.where(dd2 > MIXMAX, 9.0, 0.0) + MIXCHROMA * chroma2(SMS64 - SMS64[j])
            dm = ((cols[:, None, :] - mid[None]) ** 2).sum(-1) + pen[None]
            cand = np.minimum(cand, dm)
        gains = (counts[:, None] * np.maximum(0, best[:, None] - cand)).sum(0)
        gains[chosen] = -1
        c = int(np.argmax(gains))
        if gains[c] <= 0: break
        chosen.append(c); best = np.minimum(best, cand[:, c])
    while len(chosen) < k: chosen.append(0)
    return chosen

def quantize_mix(img, palidx):
    pal = SMS64[palidx]; n = len(pal)
    a, b = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    a = a.reshape(-1); b = b.reshape(-1)
    keep = a <= b; a = a[keep]; b = b[keep]
    mid = (pal[a] + pal[b]) / 2
    dd2 = ((pal[a] - pal[b]) ** 2).sum(-1)
    pen = MIXPEN * dd2 + np.where(dd2 > MIXMAX, 9.0, 0.0) + MIXCHROMA * chroma2(pal[a] - pal[b])
    H, W, _ = img.shape
    flat = img.reshape(-1, 3)
    d = ((flat[:, None, :] - mid[None]) ** 2).sum(-1) + pen[None]
    k = np.argmin(d, 1)
    yy, xx = np.mgrid[0:H, 0:W]
    par = ((xx + yy) & 1).reshape(-1)
    out = np.where(par == 0, a[k], b[k])
    return out.reshape(H, W).astype(np.uint8)

def quantize(img, palidx):
    pal = SMS64[palidx]
    d = ((img[..., None, :] - pal[None, None]) ** 2).sum(-1)
    return np.argmin(d, -1).astype(np.uint8)

def tiles_of(ind):
    H, W = ind.shape
    return ind.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)

def encode_tile(t):
    """8x8 indices -> 32 bytes SMS planar"""
    out = bytearray()
    for y in range(8):
        for p in range(4):
            b = 0
            for x in range(8):
                if (t[y, x] >> p) & 1: b |= 0x80 >> x
            out.append(b)
    return bytes(out)

def reduce_tiles(ind, pal_rgb, budget, weights=None):
    """Deduplicate (with flips) and, if needed, cluster tiles down to budget.
    Returns (tiles list of 8x8, map list of (index, hflip, vflip))."""
    T = tiles_of(ind)
    n = len(T)
    # first pass: exact dedupe with flips
    uniq = {}; reps = []; counts = []; cell_u = []
    for t in T:
        variants = [(t, 0, 0), (t[:, ::-1], 1, 0), (t[::-1, :], 0, 1), (t[::-1, ::-1], 1, 1)]
        found = None
        for (v, hf, vf) in variants:
            key = v.tobytes()
            if key in uniq: found = (uniq[key], hf, vf); break
        if found is None:
            uniq[t.tobytes()] = len(reps); reps.append(t.copy()); counts.append(0); found = (len(reps) - 1, 0, 0)
        counts[found[0]] += 1; cell_u.append(found)
    print('   unique tiles', len(reps), end='')
    if len(reps) <= budget:
        print()
        return reps, cell_u
    # cluster (k-means in colour space, medoid representatives)
    X = np.stack([pal_rgb[r].reshape(-1) for r in reps])            # U x 192
    w = np.array(counts, float)
    rng = np.random.default_rng(1)
    U = len(reps); k = budget
    # init: k-means++ weighted
    cen = [int(np.argmax(w))]
    dmin = ((X - X[cen[0]]) ** 2).sum(1)
    for _ in range(k - 1):
        p = dmin * w; p = p / p.sum() if p.sum() > 0 else np.ones(U) / U
        c = int(rng.choice(U, p=p)); cen.append(c)
        dmin = np.minimum(dmin, ((X - X[c]) ** 2).sum(1))
    C = X[cen].copy()
    for it in range(12):
        d = (X ** 2).sum(1)[:, None] - 2 * X @ C.T + (C ** 2).sum(1)[None]
        a = np.argmin(d, 1)
        for j in range(k):
            m = a == j
            if m.any(): C[j] = (X[m] * w[m, None]).sum(0) / w[m].sum()
    d = (X ** 2).sum(1)[:, None] - 2 * X @ C.T + (C ** 2).sum(1)[None]
    a = np.argmin(d, 1)
    newreps = []; remap = {}
    for j in range(k):
        m = np.where(a == j)[0]
        if len(m) == 0: continue
        # medoid: member minimising weighted distance to the others
        sub = X[m]
        dd = ((sub[:, None] - sub[None]) ** 2).sum(-1) @ w[m]
        med = m[int(np.argmin(dd))]
        for u in m: remap[u] = len(newreps)
        newreps.append(reps[med])
    print(' -> clustered to', len(newreps))
    cell = [(remap[u], hf, vf) for (u, hf, vf) in cell_u]
    return newreps, cell

def recon(tiles, cell, W, H):
    out = np.zeros((H, W), np.uint8)
    for k, (u, hf, vf) in enumerate(cell):
        t = tiles[u]
        if hf: t = t[:, ::-1]
        if vf: t = t[::-1, :]
        y, x = (k // (W // 8)) * 8, (k % (W // 8)) * 8
        out[y:y + 8, x:x + 8] = t
    return out

# ---------------------------------------------------------------- banking
class Packer:
    def __init__(self, first_bank=2):
        self.blobs = []; self.first = first_bank
    def add(self, name, data, ctype='unsigned char'):
        self.blobs.append((name, bytes(data)))
    def pack(self):
        CAP = 16300
        banks = []
        order = sorted(range(len(self.blobs)), key=lambda i: -len(self.blobs[i][1]))
        where = {}
        for i in order:
            n, d = self.blobs[i]
            for b, (used, items) in enumerate(banks):
                if used + len(d) <= CAP:
                    banks[b] = (used + len(d), items + [i]); where[n] = self.first + b; break
            else:
                banks.append((len(d), [i])); where[n] = self.first + len(banks) - 1
        self.banks = banks; self.where = where
        return where
    def write(self):
        hdr = []
        for b, (used, items) in enumerate(self.banks):
            bn = self.first + b
            with open(os.path.join(GEN, 'bank%d.c' % bn), 'w') as f:
                for i in items:
                    n, d = self.blobs[i]
                    f.write('const unsigned char %s[%d] = {\n' % (n, len(d)))
                    for k in range(0, len(d), 24):
                        f.write(','.join(str(x) for x in d[k:k + 24]) + ',\n')
                    f.write('};\n')
            for i in items:
                n, d = self.blobs[i]
                hdr.append('extern const unsigned char %s[%d];\n#define %s_bank %d\n' % (n, len(d), n, bn))
        return hdr, [self.first + b for b in range(len(self.banks))]

P = Packer()
fixed = []   # lines of fixed-ROM C data
def carr(name, data, ctype='unsigned char'):
    vals = ','.join(str(int(x)) for x in data)
    fixed.append('const %s %s[%d] = {%s};\n' % (ctype, name, len(data), vals))

# ---------------------------------------------------------------- sprite palette
print('sprite palette')
spr_pix = []
def spr_load(name):
    d = np.load(os.path.join(R, name + '.npz'))
    a = d['rgba']; rgb = tone(a[..., :3]); m = a[..., 3] >= 0.5
    return rgb, m
names = []
for kind in KINDS:
    for s in range(3):
        for dd in range(8):
            for f in range(meta['actors'][kind]):
                names.append('spr_%s_%d_%d_%d' % (kind, s, dd, f))
items_n = ['item_%d_%s' % (i, z) for i in range(1, 11) for z in ('s', 'b')]
for n in names[::3] + items_n:
    rgb, m = spr_load(n); spr_pix.append(rgb[m])
spr_pix = np.concatenate(spr_pix)
spal = choose_palette(spr_pix, 15)
SPAL = [0] + spal            # entry 0: transparent / black
SPAL_RGB = SMS64[SPAL]
carr('spr_palette', [sms_byte(SMS64[i]) for i in SPAL])

def spr_quant(n):
    rgb, m = spr_load(n)
    d = ((rgb[..., None, :] - SPAL_RGB[None, None, 1:]) ** 2).sum(-1)
    ind = (np.argmin(d, -1) + 1).astype(np.uint8)
    ind[~m] = 0
    return ind

# ---------------------------------------------------------------- actor frames
SCALES = [(16, 32), (24, 48), (24, 48)]
print('actor frames')
frame_tab = []   # bank, lo, hi, mask lo, mask hi
sheet = []
for ki, kind in enumerate(KINDS):
    for s in range(3):
        W, H = SCALES[s]
        for dd in range(8):
            for f in range(meta['actors'][kind]):
                n = 'spr_%s_%d_%d_%d' % (kind, s, dd, f)
                ind = spr_quant(n)
                if s == 2 and dd == 0 and ki == 0: sheet.append(ind)
                data = bytearray(); mask = 0; k = 0
                for r in range(H // 16):
                    for c in range(W // 8):
                        blk = ind[r * 16:(r + 1) * 16, c * 8:(c + 1) * 8]
                        if blk.any(): mask |= 1 << k
                        data += encode_tile(blk[:8]) + encode_tile(blk[8:])
                        k += 1
                P.add('fr_%d_%d_%d_%d' % (ki, s, dd, f), data)
                frame_tab.append(('fr_%d_%d_%d_%d' % (ki, s, dd, f), mask))

# ---------------------------------------------------------------- items
item_s = []
for it in range(1, 11):
    ind = spr_quant('item_%d_s' % it)
    item_s += list(encode_tile(ind[:8, :8]) + encode_tile(ind[8:, :8]) + encode_tile(ind[:8, 8:]) + encode_tile(ind[8:, 8:]))
carr('item_sprite_tiles', item_s)
for it in range(1, 11):
    ind = spr_quant('item_%d_b' % it)
    data = bytearray()
    for ty in range(8):
        for tx in range(8):
            data += encode_tile(ind[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8])
    P.add('itemimg_%d' % it, data)

# ---------------------------------------------------------------- backgrounds
def bg_image(name, budget, exposure=1.6, overlay=None):
    d = np.load(os.path.join(R, name + '.npz'))
    rgb = tone(d['rgba'][..., :3], exposure)
    if overlay is not None:
        rgb = overlay(rgb)
    pal = choose_palette_mix(rgb.reshape(-1, 3), 16)
    ind = quantize_mix(rgb, pal)
    tiles, cell = reduce_tiles(ind, SMS64[pal], budget)
    rec = recon(tiles, cell, 256, 192)
    Image.fromarray((SMS64[pal][rec] * 255).astype(np.uint8)).resize((512, 384), Image.NEAREST).save(os.path.join(PREV, name + '.png'))
    tb = bytearray(); [tb.extend(encode_tile(t)) for t in tiles]
    mp = []
    for (u, hf, vf) in cell:
        mp.append(u | (0x200 if hf else 0) | (0x400 if vf else 0))
    return pal, tb, mp, d['ids'], len(tiles)

def u16le(vals):
    out = bytearray()
    for v in vals: out += int(v & 0xFFFF).to_bytes(2, 'little')
    return out

view_desc = []
room_c = []
for ri, room in enumerate(meta['rooms']):
    for vi, v in enumerate(room['views']):
        print('view', v['name'])
        pal, tb, mp, ids, nt = bg_image(v['name'], BG_BUDGET)
        # occluders -> tile cells
        occ = v['occ']
        oids = [o['oid'] for o in occ]
        idt = ids.reshape(24, 8, 32, 8).transpose(0, 2, 1, 3).reshape(24, 32, 64)
        owner = {}
        for ty in range(24):
            for tx in range(32):
                vals, cnt = np.unique(idt[ty, tx], return_counts=True)
                best = None; bc = 0
                for vv, cc in zip(vals, cnt):
                    if vv in oids and cc > bc: best, bc = vv, cc
                if best is not None and bc >= 22:
                    owner.setdefault(best, []).append((tx, ty))
        occ_tab = []; occ_cells = []
        for o in occ:
            cl = owner.get(o['oid'], [])
            if not cl: continue
            xs = [c[0] for c in cl]; ys = [c[1] for c in cl]
            occ_tab.append([min(255, max(0, o['base'])), len(occ_cells), len(cl), min(xs) * 8, min(ys) * 8, max(xs) * 8 + 7, max(ys) * 8 + 7])
            occ_cells += [ty * 32 + tx for (tx, ty) in cl]
        assert len(occ_tab) <= 32 and len(occ_cells) <= 400, (len(occ_tab), len(occ_cells))
        nm = 'v%d_%d' % (ri, vi)
        P.add(nm + '_tiles', tb)
        P.add(nm + '_map', u16le(mp))
        grid = [c for row in v['grid'] for p in row for c in p]
        extra = bytearray()
        extra += u16le(grid)                                    # 17*17*2 int16  (1156 B)
        extra += bytes(np.array(v['scale'], np.uint8).reshape(-1))  # 256
        extra += bytes([len(occ_tab)])
        for o in occ_tab:
            extra += bytes([o[0]]) + u16le([o[1], o[2]]) + bytes(o[3:7])
        extra += u16le(occ_cells)
        P.add(nm + '_data', extra)
        carr(nm + '_pal', [sms_byte(SMS64[i]) for i in pal])
        view_desc.append((nm, nt, v['yaw']))
        print('   occluders', len(occ_tab), 'cells', len(occ_cells))

# title
print('title')
def title_overlay(rgb):
    im = Image.fromarray((rgb * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', 21)
    f2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 9)
    t = 'ASHGRAVE HOUSE'
    w = d.textlength(t, font=f)
    d.text(((256 - w) / 2 + 2, 10), t, font=f, fill=(60, 0, 0))
    d.text(((256 - w) / 2, 8), t, font=f, fill=(225, 220, 200))
    t2 = '1  NEW GAME      2  CONTINUE'
    w2 = d.textlength(t2, font=f2)
    d.rectangle(((256 - w2) / 2 - 6, 172, (256 + w2) / 2 + 6, 186), fill=(0, 0, 0))
    d.text(((256 - w2) / 2, 174), t2, font=f2, fill=(225, 220, 200))
    return np.array(im) / 255.0
pal, tb, mp, ids, nt = bg_image('title', 448, 1.8, title_overlay)
P.add('title_tiles', tb); P.add('title_map', u16le(mp))
carr('title_pal', [sms_byte(SMS64[i]) for i in pal])
fixed.append('const unsigned int title_ntiles = %d;\n' % nt)

# ---------------------------------------------------------------- font (1bpp, ASCII 32..95)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 8)
font = bytearray()
for k in range(64):
    im = Image.new('L', (8, 8)); d = ImageDraw.Draw(im)
    ch = chr(32 + k)
    w = d.textlength(ch, font=f)
    d.text(((8 - w) / 2, -1), ch, font=f, fill=255)
    a = np.array(im) > 110
    for y in range(8):
        b = 0
        for x in range(8):
            if a[y, x]: b |= 0x80 >> x
        font.append(b)
carr('font1bpp', font)

# ---------------------------------------------------------------- pack & write (deferred)

fixed.append('const unsigned char * const frame_ptr[%d] = {%s};\n' % (len(frame_tab), ','.join(n for n, _ in frame_tab)))
fixed.append('const unsigned int frame_mask[%d] = {%s};\n' % (len(frame_tab), ','.join(str(m) for _, m in frame_tab)))
nfs = [meta['actors'][k] for k in KINDS]
fixed.append('const unsigned char actor_nframes[%d] = {%s};\n' % (len(nfs), ','.join(map(str, nfs))))
bases = [sum(24 * n for n in nfs[:i]) for i in range(len(nfs))]
fixed.append('const unsigned int kind_base[%d] = {%s};\n' % (len(nfs), ','.join(map(str, bases))))

# views
vd = []
for (nm, nt, yaw) in view_desc:
    vd.append('{%s_tiles_bank,%s_tiles,%d,%s_map_bank,%s_map,%s_data_bank,%s_data,%s_pal,%d}' % (nm, nm, nt, nm, nm, nm, nm, nm, yaw))
fixed.append('const ViewDesc views[%d] = {%s};\n' % (len(vd), ',\n'.join(vd)))

# rooms
texts = meta['texts']; tkeys = list(texts.keys())
def tid(k): return tkeys.index(k) if k else 0xFF
roomdesc = []; vbase = 0
for ri, room in enumerate(meta['rooms']):
    g = np.array(room['grid'], np.uint8).reshape(-1)
    z = np.array(room['zone'], np.uint8).reshape(-1)
    P.add('r%d_gz' % ri, bytes(g) + bytes(z))
    tr = []
    for t in room['triggers']:
        kind = t['kind']
        if kind == 1:
            tr.append([1, t['room'], int(round(t['x'] * 32)), int(round(t['z'] * 32)), t['a'], t['lock'], tid(t.get('text')), tid(t.get('utext'))])
        elif kind == 2:
            tr.append([2, t['item'], 0, 0, 0, 0, tid(t.get('text')), 0xFF])
        elif kind == 5:
            tr.append([5, t['n'], 0, 0, 0, 0, tid(t.get('text')), 0xFF])
        else:
            tr.append([kind, 0, 0, 0, 0, 0, tid(t.get('text')), 0xFF])
    carr('r%d_trig' % ri, [x for t in tr for x in t])
    its = []
    for it in room['items']:
        its += [it['item'], int(round(it['x'] * 32)), int(round(it['z'] * 32)), int(round(it['y'] * 32))]
    carr('r%d_items' % ri, its + [0])
    mo = room['monster']
    mon = '{%d,%d,%d,%d,%d,%d}' % (int(mo['x'] * 32), int(mo['z'] * 32), mo['a'], mo['hp'], mo['kind'], mo['speed']) if mo else '{0,0,0,0,0,0}'
    st = room['start']
    roomdesc.append('{r%d_gz_bank,r%d_gz,r%d_trig,r%d_items,%d,%d,%s,%d,%d}' % (ri, ri, ri, ri, vbase, len(room['views']), mon, int(st[0] * 32), int(st[1] * 32)))
    vbase += len(room['views'])
fixed.append('const RoomDesc rooms[%d] = {%s};\n' % (len(roomdesc), ',\n'.join(roomdesc)))

# texts
tblob = bytearray(); offs = []
base = 2 * len(tkeys)
for k in tkeys:
    offs.append(base + len(tblob)); tblob += texts[k].encode('ascii') + b'\0'
P.add('textdata', u16le(offs) + tblob)
tenum = ''.join('#define TXT_%s %d\n' % (k.upper(), i) for i, k in enumerate(tkeys))

where = P.pack()
hdr, banks = P.write()
ft = []
for (n, mask) in frame_tab:
    ft += [where[n]]
fixed.append('const unsigned char frame_bank[%d] = {%s};\n' % (len(ft), ','.join(map(str, ft))))
# sin table (cos via +64): int8 * 127
fixed.append('const signed char sintab[256] = {%s};\n' % ','.join(str(int(round(127 * math.sin(2 * math.pi * i / 256)))) for i in range(256)))

with open(os.path.join(GEN, 'assets.h'), 'w') as f:
    f.write('#ifndef ASSETS_H\n#define ASSETS_H\n')
    f.write('typedef struct { unsigned char tbank; const unsigned char *tiles; unsigned int ntiles; unsigned char mbank; const unsigned char *map; unsigned char dbank; const unsigned char *data; const unsigned char *pal; unsigned char yaw; } ViewDesc;\n')
    f.write('typedef struct { int x, z; unsigned char a, hp, kind, speed; } MonDesc;\n')
    f.write('typedef struct { unsigned char gzbank; const unsigned char *gz, *trig, *items; unsigned char view0, nviews; MonDesc mon; int sx, sz; } RoomDesc;\n')
    f.write(''.join(hdr))
    f.write('extern const unsigned char spr_palette[16];\nextern const unsigned char item_sprite_tiles[1280];\n')
    f.write('extern const unsigned char title_pal[16]; extern const unsigned int title_ntiles;\n')
    f.write('extern const unsigned char font1bpp[512];\n')
    f.write('extern const unsigned char frame_bank[]; extern const unsigned char * const frame_ptr[]; extern const unsigned int frame_mask[];\n')
    f.write('extern const unsigned char actor_nframes[]; extern const unsigned int kind_base[];\n')
    f.write('extern const ViewDesc views[]; extern const RoomDesc rooms[];\n')
    f.write('extern const signed char sintab[256];\n')
    f.write('#define NUM_ROOMS %d\n#define SPR_BASE %d\n#define NUM_MONSTERS %d\n' % (len(meta['rooms']), SPR_BASE, sum(1 for r in meta['rooms'] if r['monster'])))
    f.write(tenum)
    f.write('#endif\n')
with open(os.path.join(GEN, 'fixed.c'), 'w') as f:
    f.write('#include "assets.h"\n')
    f.write(''.join(fixed))
with open(os.path.join(GEN, 'banks.mk'), 'w') as f:
    f.write('BANKS := %s\n' % ' '.join(map(str, banks)))
    f.write('BANKFLAGS := %s\n' % ' '.join('-Wl-b_BANK%d=0x%x' % (b, b * 0x10000 + 0x8000) for b in banks))
print('banks', banks, 'fill', [u for u, _ in P.banks])
Image.fromarray((SPAL_RGB[np.concatenate(sheet[:7], 1)] * 255).astype(np.uint8)).resize((24 * 7 * 3, 48 * 3), Image.NEAREST).save(os.path.join(PREV, 'iris_q.png'))
