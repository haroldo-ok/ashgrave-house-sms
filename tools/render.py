"""Drive the C rasterizer to prerender every piece of 3D art.
Outputs out/*.npz (rgba float + id) and out/meta.json."""
import json, math, os, struct, subprocess, sys
import numpy as np
from scene import *
from scene import _tp
from rooms import make_rooms, TEXTS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'build', 'render')
os.makedirs(OUT, exist_ok=True)
RASTER = os.path.join(HERE, 'raster')

SCALES = [(15.5, 16, 32), (18.5, 24, 48), (22, 24, 48)]   # ppm, canvas w, h
SPRITE_PITCH = 38
KINDS = ('iris', 'hollow', 'warden', 'husk')

def write_scene(path, W, H, SS, M, campos, amb, lights, LS, mesh):
    with open(path, 'wb') as f:
        f.write(struct.pack('<3i', W, H, SS))
        f.write(np.asarray(M, '<f4').tobytes())
        f.write(np.asarray(campos, '<f4').tobytes())
        f.write(np.asarray(amb, '<f4').tobytes())
        f.write(struct.pack('<i', len(lights)))
        for (p, c, rng, sh) in lights:
            f.write(np.asarray(p, '<f4').tobytes()); f.write(np.asarray(c, '<f4').tobytes())
            f.write(struct.pack('<fi', rng, sh))
        f.write(np.asarray(LS, '<f4').tobytes())
        f.write(struct.pack('<i', len(mesh.tris)))
        buf = bytearray()
        for (a, b, c, col, oid, fl) in mesh.tris:
            buf += np.asarray(list(a) + list(b) + list(c) + list(col), '<f4').tobytes()
            buf += struct.pack('<ii', oid, fl)
        f.write(buf)

def run(name, W, H, SS, M, campos, amb, lights, LS, mesh):
    sp = os.path.join(OUT, name + '.scene')
    write_scene(sp, W, H, SS, M, campos, amb, lights, LS, mesh)
    subprocess.run([RASTER, sp, os.path.join(OUT, name)], check=True)
    rgba = np.fromfile(os.path.join(OUT, name + '.rgba'), '<f4').reshape(H, W, 4)
    ids = np.fromfile(os.path.join(OUT, name + '.id'), '<u2').reshape(H, W)
    for e in ('.scene', '.rgba', '.id'):
        os.remove(os.path.join(OUT, name + e))
    np.savez_compressed(os.path.join(OUT, name + '.npz'), rgba=rgba, ids=ids)
    return rgba, ids

def cam_from(v):
    yaw = math.radians(v['yaw']); pitch = math.radians(v['pitch'])
    fwd = np.array([math.sin(yaw) * math.cos(pitch), -math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
    tgt = np.array(v['target'], float)
    eye = tgt - fwd * v['dist']
    V = look_at(eye, tgt)
    P = perspective(v['fov'], 256 / 192, 0.5, 40)
    return eye, P @ V

def project(VP, p):
    c = VP @ np.array([p[0], p[1], p[2], 1.0])
    return np.array([(c[0] / c[3] * 0.5 + 0.5) * 256, (0.5 - c[1] / c[3] * 0.5) * 192]), c[3]

def light_matrix(lp):
    V = look_at(lp, (lp[0], lp[1] - 1, lp[2]), up=(0, 0, 1))
    P = perspective(155, 1.0, 0.05, 30)
    return P @ V

def render_rooms(meta):
    rooms = make_rooms()
    meta['rooms'] = []
    for ri, r in enumerate(rooms):
        rm = dict(name=r.name, grid=r.grid.tolist(), zone=r.zone.tolist(), triggers=r.triggers,
                  items=r.items, monster=r.monster, start=r.start, views=[])
        for vi, v in enumerate(r.views):
            eye, VP = cam_from(v)
            mesh = Mesh(); mesh.add(r.mesh); r.build_shell(eye)
            shell = Mesh(); shell.tris = r.mesh.tris[len(mesh.tris):]
            r.mesh.tris = r.mesh.tris[:len(mesh.tris)]
            mesh.add(shell)
            sl = [l for l in r.lights if l[3]]
            LS = light_matrix(sl[0][0]) if sl else np.eye(4)
            name = 'view_%d_%d' % (ri, vi)
            print('render', name, len(mesh.tris), 'tris')
            run(name, 256, 192, 3, VP, eye, r.ambient, r.lights, LS, mesh)
            # projection grid of floor corners, per-cell sprite scale
            grid = []
            for j in range(17):
                row = []
                for i in range(17):
                    s, w = project(VP, (i * CELL, 0, j * CELL))
                    row.append([int(round(s[0])), int(round(s[1]))])
                grid.append(row)
            scale = np.zeros((16, 16), int); ppms = []; offs = []
            for j in range(16):
                for i in range(16):
                    p = ((i + 0.5) * CELL, 0, (j + 0.5) * CELL)
                    a, _ = project(VP, p); b, _ = project(VP, (p[0], 1.0, p[2]))
                    ppm = np.linalg.norm(a - b)
                    best = min(range(3), key=lambda k: abs(math.log(SCALES[k][0] / ppm)))
                    scale[j, i] = best
                    if (r.grid[j, i] & 0x80) == 0 and (r.zone[j, i] == vi):
                        ppms.append(ppm)
                        if not (4 <= a[0] < 252 and 8 <= a[1] < 190):
                            offs.append((i, j))
            print('  ppm range %.1f .. %.1f' % (min(ppms), max(ppms)), 'offscreen', offs)
            # occluders: baseline = max screen y of footprint corners
            occ = []
            for (oid, x0, z0, x1, z1) in r.occluders:
                ys = [project(VP, (x, 0, z))[0][1] for x in (x0, x1) for z in (z0, z1)]
                occ.append(dict(oid=oid, base=int(round(max(ys)))))
            yaw256 = int(round(v['yaw'] / 360 * 256)) & 255
            rm['views'].append(dict(name=name, grid=grid, scale=scale.tolist(), occ=occ, yaw=yaw256))
        meta['rooms'].append(rm)

def sprite_matrix(W, H, ppm, pitch=SPRITE_PITCH, yaw=0.0):
    p = math.radians(pitch)
    fwd = np.array([math.sin(yaw) * math.cos(p), -math.sin(p), math.cos(yaw) * math.cos(p)])
    eye = -fwd * 10
    V = look_at(eye, (0, 0, 0))
    O = np.zeros((4, 4))
    O[0, 0] = ppm * 2 / W
    O[1, 1] = ppm * 2 / H; O[1, 3] = -1 + 4.0 / H
    O[2, 2] = -1 / 20.0; O[2, 3] = -0.5
    O[3, 3] = 1
    return eye * 10, O @ V

SPRITE_LIGHTS = [((-6, 9, -8), (1.25, 1.1, 0.95), 40, 0), ((7, 3, 2), (0.35, 0.38, 0.55), 40, 0)]
SPRITE_AMB = (0.28, 0.27, 0.30)

def render_sprites(meta):
    meta['actors'] = {}
    for kind in KINDS:
        P = poses(kind)
        for si, (ppm, W, H) in enumerate(SCALES):
            for d in range(8):
                for fi, pose in enumerate(P):
                    m = Mesh()
                    hm = human(kind, pose, poker=(kind == 'iris' and fi in (5, 6)), gun=(kind == 'iris' and fi in (7, 8)))
                    R = RY(d * math.pi / 4)  # facing angle d*45deg relative to camera
                    for (a, b, c, col, oid, fl) in hm.tris:
                        m.tri(_tp(R, a), _tp(R, b), _tp(R, c), col, 5, fl)
                    eye, M = sprite_matrix(W, H, ppm)
                    run('spr_%s_%d_%d_%d' % (kind, si, d, fi), W, H, 4, M, eye, SPRITE_AMB, SPRITE_LIGHTS, np.eye(4), m)
        meta['actors'][kind] = len(P)
        print('sprites', kind, 'done')

def fit_matrix(mesh, W, H, pitch, yaw, margin=0.9):
    """orthographic camera fitted to the mesh bounds"""
    pts = np.array([v for t in mesh.tris for v in t[:3]])
    cen = (pts.min(0) + pts.max(0)) / 2
    eye, M = sprite_matrix(W, H, 1.0, pitch, yaw)
    hp = np.c_[pts - cen, np.ones(len(pts))]
    c = (M @ hp.T).T
    sx = np.ptp(c[:, 0]) * W / 2; sy = np.ptp(c[:, 1]) * H / 2
    ppm = margin * min(W / sx, H / sy)
    eye, M = sprite_matrix(W, H, ppm, pitch, yaw)
    c = (M @ hp.T).T
    # centre
    cx = (c[:, 0].min() + c[:, 0].max()) / 2; cy = (c[:, 1].min() + c[:, 1].max()) / 2
    Tm = np.eye(4); Tm[0, 3] = -cx; Tm[1, 3] = -cy
    return eye, Tm @ M @ T(*(-cen))

def render_items(meta):
    for it in range(1, 11):
        m0 = item_mesh(it)
        m = Mesh(); [m.tri(*t[:3], t[3], 5, t[5]) for t in m0.tris]
        eye, M = fit_matrix(m, 16, 16, 50, 0.3, 0.95)
        run('item_%d_s' % it, 16, 16, 4, M, eye, SPRITE_AMB, SPRITE_LIGHTS, np.eye(4), m)
        eye, M = fit_matrix(m, 64, 64, 35, 0.5, 0.92)
        run('item_%d_b' % it, 64, 64, 4, M, eye, SPRITE_AMB, SPRITE_LIGHTS, np.eye(4), m)

def render_title():
    rng = np.random.default_rng(3)
    m = Mesh()
    # ground
    m.quad((-30, 0, -10), (-30, 0, 40), (30, 0, 40), (30, 0, -10), (0.10, 0.14, 0.10), 1)
    # path
    m.quad((-0.8, 0.01, -10), (-0.8, 0.01, 8), (0.8, 0.01, 8), (0.8, 0.01, -10), (0.28, 0.25, 0.22), 1)
    # house body
    hw, hd = 7.0, 6.0
    aabox(m, -hw, 0, 8, hw, 7.5, 8 + hd * 2, (0.30, 0.28, 0.30), 2)
    # tower
    aabox(m, 3.5, 0, 6.5, 6.5, 10.5, 9.5, (0.28, 0.26, 0.29), 2)
    # roofs
    def roof(x0, x1, z0, z1, y0, h, col):
        cz = (z0 + z1) / 2
        m.quad((x0, y0, z0), (x1, y0, z0), (x1, y0 + h, cz), (x0, y0 + h, cz), col, 3)
        m.quad((x0, y0, z1), (x0, y0 + h, cz), (x1, y0 + h, cz), (x1, y0, z1), col, 3)
        m.tri((x0, y0, z0), (x0, y0 + h, cz), (x0, y0, z1), col, 3)
        m.tri((x1, y0, z0), (x1, y0, z1), (x1, y0 + h, cz), col, 3)
    roof(-hw - 0.4, hw + 0.4, 7.6, 8.4 + hd * 2, 7.5, 3.5, (0.12, 0.11, 0.15))
    # tower spire (pyramid)
    top = (5.0, 14.5, 8.0)
    for (a, b) in (((3.3, 10.5, 6.3), (6.7, 10.5, 6.3)), ((6.7, 10.5, 6.3), (6.7, 10.5, 9.7)),
                   ((6.7, 10.5, 9.7), (3.3, 10.5, 9.7)), ((3.3, 10.5, 9.7), (3.3, 10.5, 6.3))):
        m.tri(a, b, top, (0.12, 0.11, 0.15), 3)
    # windows (lit and dark)
    for (x, y, lit) in ((-5, 1.5, 0), (-2.5, 1.5, 1), (2.0, 1.5, 0), (-5, 4.8, 1), (-2.5, 4.8, 0), (2.0, 4.8, 0), (5, 8.0, 1)):
        z = 7.98 if x < 3 else 6.48
        col = (1.0, 0.75, 0.3) if lit else (0.05, 0.06, 0.09)
        aabox(m, x - 0.6, y, z - 0.02, x + 0.6, y + 1.8, z, col, 4, flags=1 if lit else 0)
        aabox(m, x - 0.05, y, z - 0.04, x + 0.05, y + 1.8, z - 0.02, (0.08, 0.06, 0.05), 4)
        aabox(m, x - 0.6, y + 0.85, z - 0.04, x + 0.6, y + 0.95, z - 0.02, (0.08, 0.06, 0.05), 4)
    # door + porch
    aabox(m, -0.9, 0, 7.9, 0.9, 2.6, 8.0, (0.18, 0.09, 0.05), 4)
    aabox(m, -1.6, 0, 7.0, 1.6, 0.3, 8.0, (0.35, 0.33, 0.33), 4)
    for x in (-1.5, 1.3):
        aabox(m, x, 0.3, 7.0, x + 0.2, 3.0, 7.2, (0.40, 0.38, 0.38), 4)
    aabox(m, -1.7, 3.0, 6.9, 1.7, 3.2, 8.0, (0.25, 0.23, 0.25), 4)
    # dead trees
    def tree(x, z, h):
        def br(M, L, w, depth):
            box(m, M @ T(0, L / 2, 0), w, L, w, (0.07, 0.06, 0.06), 6)
            if depth == 0: return
            for k in range(2 + (depth > 1)):
                a = rng.uniform(0.4, 0.9) * (1 if k % 2 else -1)
                b = rng.uniform(0, 6.28)
                br(M @ T(0, L * rng.uniform(0.6, 1.0), 0) @ RY(b) @ RZ(a), L * 0.65, w * 0.6, depth - 1)
        br(T(x, 0, z), h, 0.35, 3)
    tree(-9, 4, 4.0); tree(10, 6, 4.5); tree(-12, 12, 5.0)
    # fence
    for k in range(-14, 15):
        if abs(k) <= 1: continue
        x = k * 0.7
        aabox(m, x - 0.05, 0, 0, x + 0.05, 1.3, 0.1, (0.05, 0.05, 0.06), 6)
        aabox(m, x - 0.03, 1.3, 0.02, x + 0.03, 1.45, 0.08, (0.05, 0.05, 0.06), 6)
    aabox(m, -10, 1.0, 0.02, -0.9, 1.08, 0.08, (0.05, 0.05, 0.06), 6)
    aabox(m, 0.9, 1.0, 0.02, 10, 1.08, 0.08, (0.05, 0.05, 0.06), 6)
    # moon
    cylinder(m, T(-9, 15, 30) @ RX(math.pi / 2), 2.0, 0.1, (0.95, 0.95, 0.85), 7, n=20, flags=3)
    eye = np.array([0, 1.6, -9.0]); tgt = (0, 5.5, 10)
    VP = perspective(55, 256 / 192, 0.5, 80) @ look_at(eye, tgt)
    lights = [((-6, 12, -4), (0.45, 0.55, 0.85), 40, 1), ((0, 2.0, 6.8), (1.0, 0.65, 0.3), 4.0, 0)]
    LS = perspective(60, 1, 1, 80) @ look_at((-6, 12, -4), (0, 3, 12))
    run('title', 256, 192, 3, VP, eye, (0.05, 0.06, 0.10), lights, LS, m)

if __name__ == '__main__':
    meta = {}
    what = sys.argv[1:] or ['rooms', 'sprites', 'items', 'title']
    mp = os.path.join(OUT, 'meta.json')
    if os.path.exists(mp):
        meta = json.load(open(mp))
    if 'rooms' in what: render_rooms(meta)
    if 'sprites' in what: render_sprites(meta)
    if 'items' in what: render_items(meta)
    if 'title' in what: render_title()
    if 'kinds' in what:
        for k in sys.argv[2:]: pass
    meta['texts'] = TEXTS
    json.dump(meta, open(mp, 'w'), indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else int(o))
