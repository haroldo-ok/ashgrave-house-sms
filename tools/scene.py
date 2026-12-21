"""Scene description for ASHGRAVE HOUSE (an original survival-horror game).
Geometry helpers, the four rooms (six camera views), the two characters and
the four items. All art is procedural low-poly geometry made here.

World units: metres. x = east, y = up, z = north. A room grid cell is 0.5 m.
Game facing angle a in [0,256): direction (sin, cos) on (x, z); a=0 faces +z.
"""
import math
import numpy as np

# --------------------------------------------------------------------------
# matrices
def T(x, y, z):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m
def S(x, y, z):
    return np.diag([x, y, z, 1.0])
def RX(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.0]])
def RY(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1.0]])
def RZ(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])

def look_at(eye, target, up=(0, 1, 0)):
    eye = np.array(eye, float); target = np.array(target, float); up = np.array(up, float)
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    m = np.eye(4)
    m[0, :3] = r; m[1, :3] = u; m[2, :3] = -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m

def perspective(fovy_deg, aspect, n, f):
    t = 1.0 / math.tan(math.radians(fovy_deg) / 2)
    m = np.zeros((4, 4))
    m[0, 0] = t / aspect; m[1, 1] = t
    m[2, 2] = (f + n) / (n - f); m[2, 3] = 2 * f * n / (n - f); m[3, 2] = -1
    return m

# --------------------------------------------------------------------------
class Mesh:
    def __init__(self):
        self.tris = []  # (v0,v1,v2, color, id, flags)
    def tri(self, a, b, c, col, oid=0, flags=0):
        self.tris.append((a, b, c, col, oid, flags))
    def quad(self, a, b, c, d, col, oid=0, flags=0):
        self.tri(a, b, c, col, oid, flags); self.tri(a, c, d, col, oid, flags)
    def add(self, other):
        self.tris.extend(other.tris)

def _tp(M, p):
    v = M @ np.array([p[0], p[1], p[2], 1.0]); return v[:3]

def box(mesh, M, sx, sy, sz, col, oid=0, flags=0, faces='all'):
    """Box centred at local origin, size sx,sy,sz, transformed by M."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    P = [_tp(M, (x, y, z)) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    # index = xi*4 + yi*2 + zi
    F = {'-x': (0, 1, 3, 2), '+x': (4, 6, 7, 5), '-y': (0, 4, 5, 1),
         '+y': (2, 3, 7, 6), '-z': (0, 2, 6, 4), '+z': (1, 5, 7, 3)}
    for k, (a, b, c, d) in F.items():
        if faces != 'all' and k not in faces:
            continue
        mesh.quad(P[a], P[b], P[c], P[d], col, oid, flags)

def aabox(mesh, x0, y0, z0, x1, y1, z1, col, oid=0, flags=0, faces='all'):
    box(mesh, T((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), x1 - x0, y1 - y0, z1 - z0, col, oid, flags, faces)

def cylinder(mesh, M, r, h, col, oid=0, n=10, flags=0, r2=None):
    r2 = r if r2 is None else r2
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
        p0 = _tp(M, (r * math.cos(a0), 0, r * math.sin(a0)))
        p1 = _tp(M, (r * math.cos(a1), 0, r * math.sin(a1)))
        q0 = _tp(M, (r2 * math.cos(a0), h, r2 * math.sin(a0)))
        q1 = _tp(M, (r2 * math.cos(a1), h, r2 * math.sin(a1)))
        mesh.quad(p0, p1, q1, q0, col, oid, flags)
        mesh.tri(_tp(M, (0, h, 0)), q0, q1, col, oid, flags)
        mesh.tri(_tp(M, (0, 0, 0)), p1, p0, col, oid, flags)

# --------------------------------------------------------------------------
# colours (linear-ish RGB, 0..1)
C = dict(
    wood=(0.34, 0.15, 0.05), wood_d=(0.18, 0.08, 0.03), wood_l=(0.50, 0.26, 0.08),
    rug=(0.42, 0.06, 0.07), rug_b=(0.60, 0.42, 0.12),
    wall_g=(0.07, 0.26, 0.12), wall_r=(0.42, 0.08, 0.06), wall_b=(0.08, 0.12, 0.34),
    wain=(0.26, 0.14, 0.07), stone=(0.36, 0.31, 0.25), stone_d=(0.22, 0.19, 0.16),
    brass=(0.75, 0.55, 0.15), iron=(0.18, 0.18, 0.20), cloth=(0.20, 0.30, 0.45),
    paper=(0.80, 0.75, 0.60), book1=(0.45, 0.10, 0.08), book2=(0.10, 0.25, 0.15),
    book3=(0.15, 0.15, 0.35), book4=(0.50, 0.38, 0.12), white=(0.85, 0.85, 0.80),
    black=(0.03, 0.03, 0.04), door=(0.22, 0.12, 0.06), fire=(1.0, 0.55, 0.12),
    flame=(1.0, 0.85, 0.40), glass=(0.25, 0.35, 0.55),
)

# --------------------------------------------------------------------------
# rooms
CELL = 0.5
WALL_H = 3.2

class Room:
    def __init__(self, name, cw, ch, wall_col, floor_col):
        self.name = name; self.cw = cw; self.ch = ch
        self.W = cw * CELL; self.D = ch * CELL
        self.mesh = Mesh()
        self.grid = np.zeros((16, 16), np.uint8)   # [j][i]  bit7 = blocked, low = trigger
        self.grid[:, :] = 0x80
        self.grid[:ch, :cw] = 0
        self.wall_col = wall_col; self.floor_col = floor_col
        self.walls = []        # (axis, pos, a0, a1, openings, outward-normal)
        self.lights = []       # (pos, col, range, shadow)
        self.ambient = (0.10, 0.10, 0.13)
        self.occluders = []    # (oid, x0, z0, x1, z1)
        self.triggers = []     # dicts
        self.items = []        # dicts: item, x, z, y
        self.monster = None
        self.views = []
        self.next_oid = 10
        self.zone = np.zeros((16, 16), np.uint8)

    def oid(self):
        self.next_oid += 1; return self.next_oid

    def block(self, x0, z0, x1, z1):
        i0 = max(0, int(math.floor(x0 / CELL + 0.15))); i1 = min(15, int(math.ceil(x1 / CELL - 0.15)) - 1)
        j0 = max(0, int(math.floor(z0 / CELL + 0.15))); j1 = min(15, int(math.ceil(z1 / CELL - 0.15)) - 1)
        self.grid[j0:j1 + 1, i0:i1 + 1] |= 0x80

    def trig_cells(self, tid, cells):
        for (i, j) in cells:
            self.grid[j, i] = (self.grid[j, i] & 0x80) | tid

    def add_trigger(self, **kw):
        self.triggers.append(kw); return len(self.triggers)

    def furniture(self, x0, z0, x1, z1, build, occluder=True, blocks=True, split=1.1):
        """build(mesh, oid) draws it.  Long pieces become several occluder
        segments so the depth test stays local."""
        if blocks:
            self.block(x0, z0, x1, z1)
        if not occluder:
            build(self.mesh, 0); return
        # split along the long axis into segments with own ids
        lx, lz = x1 - x0, z1 - z0
        n = max(1, int(math.ceil(max(lx, lz) / split)))
        m = Mesh(); build(m, 999)
        segs = []
        for k in range(n):
            oid = self.oid()
            if lx >= lz:
                segs.append((oid, x0 + lx * k / n, z0, x0 + lx * (k + 1) / n, z1))
            else:
                segs.append((oid, x0, z0 + lz * k / n, x1, z0 + lz * (k + 1) / n))
        for (a, b, c, col, oid, fl) in m.tris:
            cen = (np.array(a) + b + c) / 3
            best = segs[0][0]
            for (o, sx0, sz0, sx1, sz1) in segs:
                if sx0 - 0.01 <= cen[0] <= sx1 + 0.01 and sz0 - 0.01 <= cen[2] <= sz1 + 0.01:
                    best = o; break
            else:
                # nearest segment centre
                dbest = 1e9
                for (o, sx0, sz0, sx1, sz1) in segs:
                    d = (cen[0] - (sx0 + sx1) / 2) ** 2 + (cen[2] - (sz0 + sz1) / 2) ** 2
                    if d < dbest: dbest, best = d, o
            self.mesh.tri(a, b, c, col, best, fl)
        self.occluders.extend(segs)

    def wall(self, side, openings=()):
        """side in N,S,E,W. openings: list of (a0,a1,height) along the wall."""
        self.walls.append((side, list(openings)))

    def build_shell(self, view_eye):
        m = self.mesh
        W, D = self.W, self.D
        # floor
        m.quad((0, 0, 0), (0, 0, D), (W, 0, D), (W, 0, 0), self.floor_col, 1)
        for side, opens in self.walls:
            if side == 'N':   origin, along, normal, L = np.array([0, 0, D]), np.array([1, 0, 0]), np.array([0, 0, 1]), W
            elif side == 'S': origin, along, normal, L = np.array([0, 0, 0]), np.array([1, 0, 0]), np.array([0, 0, -1]), W
            elif side == 'W': origin, along, normal, L = np.array([0, 0, 0]), np.array([0, 0, 1]), np.array([-1, 0, 0]), D
            else:             origin, along, normal, L = np.array([W, 0, 0]), np.array([0, 0, 1]), np.array([1, 0, 0]), D
            cut = np.dot(np.array(view_eye) - origin, normal) > 0
            h = 0.25 if cut else WALL_H
            # segments between openings
            pts = [0.0]
            for (a0, a1, oh) in sorted(opens):
                pts += [a0, a1]
            pts.append(L)
            th = 0.2
            def seg(a0, a1, y0, y1, col):
                p0 = origin + along * a0; p1 = origin + along * a1
                lo = np.minimum(p0, p1 + normal * th); hi = np.maximum(p0 + normal * th, p1)
                lo = np.minimum(lo, p0 + normal * th); hi = np.maximum(hi, p1)
                aabox(m, lo[0], y0, lo[2], hi[0], y1, hi[2], col, 2)
            for k in range(0, len(pts), 2):
                a0, a1 = pts[k], pts[k + 1]
                if a1 - a0 < 1e-3: continue
                if cut:
                    seg(a0, a1, 0, h, self.wall_col)
                else:
                    seg(a0, a1, 0, 1.0, C['wain'])
                    seg(a0, a1, 1.0, 1.08, C['wood_d'])
                    seg(a0, a1, 1.08, h, self.wall_col)
            for (a0, a1, oh) in opens:
                if not cut:
                    seg(a0, a1, oh, h, self.wall_col)
                    # door panel (closed door, slightly recessed)
                    p0 = origin + along * (a0 + 0.04) + normal * 0.12
                    p1 = origin + along * (a1 - 0.04) + normal * 0.16
                    lo = np.minimum(p0, p1); hi = np.maximum(p0, p1)
                    aabox(m, lo[0], 0, lo[2], hi[0], oh - 0.04, hi[2], C['door'], 3)
                    # frame
                    for a in (a0, a1 - 0.08):
                        q0 = origin + along * a; q1 = origin + along * (a + 0.08) - normal * 0.05
                        lo = np.minimum(q0, q1); hi = np.maximum(q0, q1)
                        aabox(m, lo[0], 0, lo[2], hi[0], oh, hi[2], C['wood_d'], 3)
                    q0 = origin + along * a0; q1 = origin + along * a1 - normal * 0.05
                    lo = np.minimum(q0, q1); hi = np.maximum(q0, q1)
                    aabox(m, lo[0], oh, lo[2], hi[0], oh + 0.1, hi[2], C['wood_d'], 3)
                    # knob
                    kp = origin + along * (a1 - 0.25) + normal * 0.08
                    aabox(m, kp[0] - 0.04, 1.0, kp[2] - 0.04, kp[0] + 0.04, 1.08, kp[2] + 0.04, C['brass'], 3)
                else:
                    seg(a0, a1, 0, 0.05, C['wood_d'])

# --- furniture builders ----------------------------------------------------
def bookshelf(x0, z0, x1, z1, h, rng):
    def b(m, oid):
        aabox(m, x0, 0, z0, x1, h, z1, C['wood_d'], oid)
        # book rows on the two long faces
        lx, lz = x1 - x0, z1 - z0
        rows = int(h / 0.45)
        for r in range(rows):
            y0 = 0.1 + r * 0.45
            if lx >= lz:
                x = x0 + 0.05
                while x < x1 - 0.12:
                    w = rng.uniform(0.06, 0.14); hh = rng.uniform(0.25, 0.36)
                    col = C[rng.choice(['book1', 'book2', 'book3', 'book4'])]
                    aabox(m, x, y0, z0 - 0.03, min(x + w, x1 - 0.05), y0 + hh, z1 + 0.03, col, oid)
                    x += w + 0.01
            else:
                z = z0 + 0.05
                while z < z1 - 0.12:
                    w = rng.uniform(0.06, 0.14); hh = rng.uniform(0.25, 0.36)
                    col = C[rng.choice(['book1', 'book2', 'book3', 'book4'])]
                    aabox(m, x0 - 0.03, y0, z, x1 + 0.03, y0 + hh, min(z + w, z1 - 0.05), col, oid)
                    z += w + 0.01
            aabox(m, x0 - 0.04, y0 - 0.05, z0 - 0.04, x1 + 0.04, y0, z1 + 0.04, C['wood'], oid)
        aabox(m, x0 - 0.05, h, z0 - 0.05, x1 + 0.05, h + 0.08, z1 + 0.05, C['wood'], oid)
    return b

def table(x0, z0, x1, z1, h=0.78, col=None, cloth=None):
    col = col or C['wood']
    def b(m, oid):
        aabox(m, x0, h - 0.06, z0, x1, h, z1, cloth or col, oid)
        for (x, z) in ((x0 + 0.05, z0 + 0.05), (x1 - 0.12, z0 + 0.05), (x0 + 0.05, z1 - 0.12), (x1 - 0.12, z1 - 0.12)):
            aabox(m, x, 0, z, x + 0.07, h - 0.06, z + 0.07, C['wood_d'], oid)
    return b

def candle(m, x, y, z, oid=0):
    aabox(m, x - 0.05, y, z - 0.05, x + 0.05, y + 0.03, z + 0.05, C['brass'], oid)
    aabox(m, x - 0.02, y + 0.03, z - 0.02, x + 0.02, y + 0.20, z + 0.02, C['white'], oid)
    aabox(m, x - 0.015, y + 0.20, z - 0.015, x + 0.015, y + 0.26, z + 0.015, C['flame'], oid, flags=3)

def pillar(x, z, r, h, col):
    def b(m, oid):
        cylinder(m, T(x, 0, z), r * 1.25, 0.25, C['stone_d'], oid, n=12)
        cylinder(m, T(x, 0.25, z), r, h - 0.5, col, oid, n=12)
        cylinder(m, T(x, h - 0.25, z), r * 1.25, 0.25, C['stone_d'], oid, n=12)
    return b

# --------------------------------------------------------------------------
# items (id: 1 poker, 2 brandy, 3 brass key, 4 gate key)
ITEM_NAMES = {1: 'IRON POKER', 2: 'BRANDY FLASK', 3: 'BRASS KEY', 4: 'GATE KEY', 5: 'REVOLVER', 6: 'CARTRIDGES', 7: 'GREENHOUSE KEY', 8: 'BONE KEY', 9: 'NURSERY KEY', 10: 'SIGNET RING'}

def item_mesh(item):
    m = Mesh()
    if item == 1:   # iron poker, lying diagonally
        R = RY(0.6)
        box(m, R @ T(0, 0.02, 0), 0.03, 0.03, 0.75, C['iron'])
        box(m, R @ T(0, 0.02, 0.40), 0.09, 0.04, 0.06, C['brass'])
        box(m, R @ T(0.04, 0.02, -0.36), 0.08, 0.03, 0.03, C['iron'])
        box(m, R @ T(0.07, 0.02, -0.31), 0.03, 0.03, 0.10, C['iron'])
    elif item == 2:  # flask
        box(m, T(0, 0.10, 0), 0.14, 0.20, 0.06, (0.55, 0.32, 0.08))
        box(m, T(0, 0.10, 0), 0.15, 0.06, 0.07, C['brass'])
        box(m, T(0, 0.23, 0), 0.04, 0.06, 0.04, C['brass'])
    elif item == 3:  # brass key (drawn large)
        for k in range(8):
            a = 2 * math.pi * k / 8
            box(m, T(0.08 * math.cos(a), 0.02, 0.18 + 0.08 * math.sin(a)) @ RY(-a), 0.03, 0.03, 0.07, C['brass'])
        box(m, T(0, 0.02, -0.02), 0.035, 0.035, 0.32, C['brass'])
        box(m, T(0.05, 0.02, -0.14), 0.07, 0.035, 0.03, C['brass'])
        box(m, T(0.05, 0.02, -0.08), 0.07, 0.035, 0.03, C['brass'])
    elif item == 4:  # gate key, black iron with a pale tag
        for k in range(8):
            a = 2 * math.pi * k / 8
            box(m, T(0.10 * math.cos(a), 0.02, 0.22 + 0.10 * math.sin(a)) @ RY(-a), 0.04, 0.04, 0.09, (0.35, 0.36, 0.40))
        box(m, T(0, 0.02, -0.04), 0.045, 0.045, 0.40, (0.35, 0.36, 0.40))
        box(m, T(0.07, 0.02, -0.20), 0.10, 0.045, 0.06, (0.35, 0.36, 0.40))
        box(m, T(-0.12, 0.02, 0.36), 0.10, 0.02, 0.07, C['paper'])
    elif item == 5:  # revolver lying on its side
        R = RY(2.1)
        gm = (0.28, 0.28, 0.32)
        box(m, R @ T(0, 0.03, 0.10), 0.04, 0.05, 0.26, gm)            # barrel
        box(m, R @ T(0, 0.04, -0.04), 0.07, 0.08, 0.08, gm)           # cylinder
        box(m, R @ T(0, 0.04, -0.09), 0.05, 0.07, 0.05, gm)           # frame
        box(m, R @ T(0, 0.03, -0.16) @ RY(0.0) @ RX(0.0), 0.05, 0.05, 0.13, (0.35, 0.18, 0.07))  # grip
        box(m, R @ T(0, 0.015, -0.06), 0.02, 0.03, 0.06, gm)          # trigger guard
    elif item == 6:  # box of cartridges
        box(m, T(0, 0.05, 0), 0.20, 0.10, 0.14, (0.62, 0.50, 0.28))
        box(m, T(0, 0.101, 0.0), 0.16, 0.002, 0.06, (0.45, 0.08, 0.06))
        for k in range(4):
            box(m, T(-0.06 + k * 0.04, 0.13, -0.10), 0.025, 0.06, 0.025, C['brass'])
    elif item == 7:  # greenhouse key: dark iron with a green ribbon
        for k in range(8):
            a = 2 * math.pi * k / 8
            box(m, T(0.08 * math.cos(a), 0.02, 0.18 + 0.08 * math.sin(a)) @ RY(-a), 0.03, 0.03, 0.07, (0.30, 0.32, 0.30))
        box(m, T(0, 0.02, -0.02), 0.035, 0.035, 0.32, (0.30, 0.32, 0.30))
        box(m, T(0.05, 0.02, -0.15), 0.07, 0.035, 0.05, (0.30, 0.32, 0.30))
        box(m, T(-0.09, 0.025, 0.30), 0.06, 0.02, 0.16, (0.10, 0.55, 0.20))
        box(m, T(0.07, 0.025, 0.30), 0.06, 0.02, 0.14, (0.10, 0.55, 0.20))
    elif item == 8:  # bone key: carved ivory
        bone = (0.90, 0.86, 0.70)
        box(m, T(0, 0.03, 0.18), 0.16, 0.05, 0.14, bone)
        box(m, T(0, 0.031, 0.18), 0.06, 0.055, 0.05, (0.20, 0.15, 0.10))
        box(m, T(0, 0.03, -0.02), 0.04, 0.04, 0.30, bone)
        box(m, T(0.05, 0.03, -0.14), 0.08, 0.04, 0.04, bone)
        box(m, T(0.04, 0.03, -0.07), 0.05, 0.04, 0.03, bone)
    elif item == 9:  # little nursery key with a blue ribbon bow
        for k in range(8):
            a = 2 * math.pi * k / 8
            box(m, T(0.06 * math.cos(a), 0.02, 0.14 + 0.06 * math.sin(a)) @ RY(-a), 0.025, 0.025, 0.05, C['brass'])
        box(m, T(0, 0.02, 0.0), 0.03, 0.03, 0.22, C['brass'])
        box(m, T(0.035, 0.02, -0.09), 0.05, 0.03, 0.03, C['brass'])
        box(m, T(-0.07, 0.025, 0.22) @ RY(0.6), 0.10, 0.02, 0.06, (0.35, 0.55, 0.95))
        box(m, T(0.07, 0.025, 0.22) @ RY(-0.6), 0.10, 0.02, 0.06, (0.35, 0.55, 0.95))
        box(m, T(0, 0.03, 0.22), 0.04, 0.03, 0.04, (0.25, 0.40, 0.85))
    elif item == 10:  # gold signet ring with a red stone
        for k in range(12):
            a = 2 * math.pi * k / 12
            box(m, T(0.09 * math.cos(a), 0.03, 0.09 * math.sin(a)) @ RY(-a), 0.035, 0.06, 0.05, (0.85, 0.62, 0.15))
        box(m, T(0.10, 0.04, 0), 0.06, 0.08, 0.08, (0.85, 0.62, 0.15))
        box(m, T(0.13, 0.04, 0), 0.02, 0.06, 0.06, (0.80, 0.05, 0.05), flags=1)
    return m

# --------------------------------------------------------------------------
# characters. pose: dict of joint angles (radians)
def human(kind, pose, poker=False, gun=False):
    m = Mesh()
    if kind == 'iris':
        coat = (0.48, 0.10, 0.10); coat_d = (0.30, 0.06, 0.07); skin = (0.85, 0.62, 0.48)
        trous = (0.12, 0.11, 0.14); boot = (0.10, 0.06, 0.04); hair = (0.45, 0.16, 0.06)
        hip_y = 0.92; thigh = 0.44; shin = 0.44; tor_h = 0.56; sh_w = 0.22
        uarm = 0.30; farm = 0.28; lean = 0.0
    elif kind == 'husk':
        coat = (0.30, 0.30, 0.34); coat_d = (0.18, 0.18, 0.21); skin = (0.62, 0.66, 0.70)
        trous = (0.16, 0.16, 0.19); boot = (0.08, 0.06, 0.05); hair = (0.85, 0.85, 0.85)
        hip_y = 1.02; thigh = 0.50; shin = 0.50; tor_h = 0.60; sh_w = 0.24
        uarm = 0.44; farm = 0.44; lean = 0.30
    elif kind == 'warden':
        coat = (0.38, 0.05, 0.06); coat_d = (0.22, 0.03, 0.04); skin = (0.88, 0.84, 0.70)
        trous = coat_d; boot = (0.10, 0.08, 0.07); hair = coat_d
        hip_y = 1.0; thigh = 0.48; shin = 0.48; tor_h = 0.62; sh_w = 0.26
        uarm = 0.42; farm = 0.42; lean = 0.18
    else:
        coat = (0.20, 0.18, 0.16); coat_d = (0.12, 0.11, 0.10); skin = (0.52, 0.58, 0.46)
        trous = (0.20, 0.18, 0.16); boot = skin; hair = (0.30, 0.34, 0.27)
        hip_y = 0.95; thigh = 0.46; shin = 0.46; tor_h = 0.58; sh_w = 0.22
        uarm = 0.40; farm = 0.40; lean = 0.38
    bob = pose.get('bob', 0.0)
    root = T(0, bob, 0)
    # legs
    for side, sx in (('L', -0.10), ('R', 0.10)):
        th = pose.get('thigh' + side, 0.0); kn = pose.get('knee' + side, 0.0)
        Mh = root @ T(sx, hip_y, 0) @ RX(-th)
        box(m, Mh @ T(0, -thigh / 2, 0), 0.15, thigh, 0.16, trous)
        Mk = Mh @ T(0, -thigh, 0) @ RX(kn)
        box(m, Mk @ T(0, -shin / 2, 0), 0.12, shin, 0.13, trous if kind == 'iris' else skin)
        box(m, Mk @ T(0, -shin + 0.04, 0.05), 0.12, 0.08, 0.25, boot)
    # torso (pivots at hip)
    Mt = root @ T(0, hip_y, 0) @ RX(lean)
    if kind == 'iris':
        # coat skirt
        box(m, root @ T(0, hip_y - 0.18, -0.01), 0.40, 0.42, 0.28, coat_d)
    elif kind == 'warden':
        # long robe to the floor, flared
        box(m, root @ T(0, hip_y - 0.30, 0.0), 0.48, 0.62, 0.36, coat_d)
        box(m, root @ T(0, 0.22, 0.0), 0.56, 0.40, 0.42, coat_d)
        box(m, root @ T(0, hip_y - 0.05, 0.0), 0.50, 0.08, 0.36, (0.55, 0.45, 0.20))  # belt
    elif kind == 'husk':
        # the remains of a good suit: waistcoat and torn coat tails
        box(m, root @ T(0, hip_y - 0.12, -0.04), 0.40, 0.30, 0.26, coat_d)
        box(m, root @ T(-0.12, hip_y - 0.38, -0.08), 0.12, 0.26, 0.06, coat_d)
        box(m, root @ T(0.12, hip_y - 0.34, -0.08), 0.12, 0.20, 0.06, coat_d)
    else:
        # tattered robe pieces
        box(m, root @ T(0, hip_y - 0.20, 0.0), 0.36, 0.50, 0.26, coat_d)
        box(m, root @ T(-0.12, hip_y - 0.52, 0.04), 0.10, 0.18, 0.18, coat_d)
        box(m, root @ T(0.10, hip_y - 0.48, -0.05), 0.12, 0.12, 0.18, coat_d)
    box(m, Mt @ T(0, tor_h / 2, 0), 0.38, tor_h, 0.24, coat)
    box(m, Mt @ T(0, tor_h - 0.02, 0.02), 0.42, 0.10, 0.27, coat_d)   # shoulders / collar
    # head
    Mn = Mt @ T(0, tor_h, 0.02 if kind == 'iris' else 0.10) @ RX(-lean * 0.8)
    box(m, Mn @ T(0, 0.05, 0), 0.09, 0.10, 0.09, skin)
    Mhd = Mn @ T(0, 0.17, 0.0)
    box(m, Mhd, 0.20, 0.23, 0.21, skin)
    if kind == 'iris':
        box(m, Mhd @ T(0, 0.06, -0.03), 0.22, 0.14, 0.20, hair)
        box(m, Mhd @ T(0, 0.02, -0.11), 0.21, 0.20, 0.06, hair)
        box(m, Mhd @ T(0, 0.10, -0.15), 0.11, 0.11, 0.10, hair)  # bun
        box(m, Mhd @ T(-0.05, 0.02, 0.105), 0.035, 0.03, 0.01, (0.15, 0.08, 0.05))
        box(m, Mhd @ T(0.05, 0.02, 0.105), 0.035, 0.03, 0.01, (0.15, 0.08, 0.05))
    elif kind == 'husk':
        # white hair, round spectacles over pale blue burning eyes, slack jaw
        box(m, Mhd @ T(0, 0.10, -0.03), 0.22, 0.07, 0.20, hair)
        box(m, Mhd @ T(0, 0.02, -0.10), 0.21, 0.16, 0.04, hair)
        for sx in (-0.05, 0.05):
            box(m, Mhd @ T(sx, 0.02, 0.107), 0.06, 0.05, 0.01, (0.10, 0.10, 0.12))
            box(m, Mhd @ T(sx, 0.02, 0.113), 0.035, 0.03, 0.01, (0.55, 0.85, 1.0), flags=1)
        box(m, Mhd @ T(0, -0.08, 0.107), 0.08, 0.05, 0.01, (0.05, 0.04, 0.05))
        box(m, Mn @ T(0, 0.02, 0.06), 0.10, 0.06, 0.02, (0.85, 0.85, 0.80))   # collar
    elif kind == 'warden':
        # hood and skull face, burning red eyes, a crown of iron nails
        box(m, Mhd @ T(0, 0.04, -0.04), 0.28, 0.30, 0.26, coat)
        box(m, Mhd @ T(0, 0.0, 0.04), 0.18, 0.22, 0.16, skin)
        box(m, Mhd @ T(-0.045, 0.03, 0.121), 0.045, 0.04, 0.01, (1.0, 0.15, 0.05), flags=1)
        box(m, Mhd @ T(0.045, 0.03, 0.121), 0.045, 0.04, 0.01, (1.0, 0.15, 0.05), flags=1)
        box(m, Mhd @ T(0, -0.06, 0.121), 0.10, 0.02, 0.01, (0.10, 0.05, 0.05))
        for k in range(5):
            box(m, Mhd @ T(-0.10 + k * 0.05, 0.22, -0.02), 0.02, 0.10, 0.02, (0.35, 0.35, 0.38))
    else:
        box(m, Mhd @ T(0, 0.10, -0.02), 0.20, 0.06, 0.20, hair)
        box(m, Mhd @ T(-0.05, 0.02, 0.106), 0.05, 0.035, 0.01, (1.0, 0.95, 0.35), flags=1)
        box(m, Mhd @ T(0.05, 0.02, 0.106), 0.05, 0.035, 0.01, (1.0, 0.95, 0.35), flags=1)
        box(m, Mhd @ T(0, -0.07, 0.106), 0.10, 0.03, 0.01, (0.08, 0.05, 0.05))
    # arms
    for side, sx in (('L', -sh_w), ('R', sh_w)):
        sh = pose.get('sh' + side, 0.0); el = pose.get('el' + side, 0.0); spread = pose.get('spread' + side, 0.0)
        Ms = Mt @ T(sx, tor_h - 0.06, 0) @ RZ(spread if side == 'R' else -spread) @ RX(-sh)
        box(m, Ms @ T(0, -uarm / 2, 0), 0.11, uarm, 0.11, coat)
        Me = Ms @ T(0, -uarm, 0) @ RX(-el)
        box(m, Me @ T(0, -farm / 2, 0), 0.10, farm, 0.10, coat if kind == 'iris' else skin)
        box(m, Me @ T(0, -farm - 0.05, 0), 0.08, 0.10, 0.08, skin)
        if kind in ('hollow', 'warden', 'husk'):   # claws
            box(m, Me @ T(0, -farm - 0.13, 0.02), 0.07, 0.10 if kind == 'warden' else 0.08, 0.03, (0.25, 0.22, 0.18))
        if gun and side == 'R':
            Mg = Me @ T(0, -farm - 0.06, 0)
            gm = (0.30, 0.30, 0.34)
            box(m, Mg @ T(0, -0.10, 0.0), 0.04, 0.22, 0.04, gm)
            box(m, Mg @ T(0, -0.02, 0.0), 0.06, 0.07, 0.07, gm)
            box(m, Mg @ T(0, 0.02, -0.05), 0.04, 0.05, 0.10, (0.35, 0.18, 0.07))
        if poker and side == 'R':
            Mp = Me @ T(0, -farm - 0.05, 0) @ RX(-math.pi / 2)
            box(m, Mp @ T(0, -0.36, 0), 0.035, 0.80, 0.035, (0.30, 0.30, 0.34))
            box(m, Mp @ T(0, 0.02, 0), 0.06, 0.12, 0.06, C['brass'])
            box(m, Mp @ T(0.05, -0.74, 0), 0.10, 0.035, 0.035, (0.30, 0.30, 0.34))
    return m

def poses(kind):
    """frames: 0 idle, 1-4 walk cycle, 5-6 attack."""
    out = []
    out.append(dict(shL=0.05, shR=0.05, elL=0.15, elR=0.15) if kind == 'iris' else
               dict(shL=0.3, shR=0.3, elL=0.5, elR=0.5, spreadL=0.15, spreadR=0.15) if kind == 'warden' else
               dict(shL=0.5, shR=0.5, elL=0.4, elR=0.4))
    for k in range(4):
        ph = 2 * math.pi * k / 4 + math.pi / 4
        s = math.sin(ph)
        sw = 0.45 if kind == 'iris' else 0.35
        p = dict(thighL=sw * s, thighR=-sw * s,
                 kneeL=0.5 * max(0, -math.cos(ph)), kneeR=0.5 * max(0, math.cos(ph)),
                 bob=-0.03 * abs(math.cos(ph)))
        if kind == 'iris':
            p.update(shL=-0.4 * s, shR=0.4 * s, elL=0.3, elR=0.3)
        else:
            p.update(shL=0.6 + 0.25 * s, shR=0.6 - 0.25 * s, elL=0.5, elR=0.5)
        out.append(p)
    if kind == 'iris':
        out.append(dict(shL=0.1, elL=0.2, shR=2.6, elR=0.3, thighL=0.25, thighR=-0.15))
        out.append(dict(shL=-0.2, elL=0.2, shR=0.9, elR=0.0, thighL=0.35, thighR=-0.25, kneeR=0.3))
        # 7-8: revolver aim and recoil
        out.append(dict(shL=0.15, elL=0.2, shR=1.55, elR=0.0, thighL=0.15, thighR=-0.1))
        out.append(dict(shL=0.15, elL=0.2, shR=1.95, elR=-0.15, thighL=0.15, thighR=-0.1))
    else:
        out.append(dict(shL=2.4, shR=2.4, elL=0.3, elR=0.3, spreadL=0.3, spreadR=0.3))
        out.append(dict(shL=1.0, shR=1.0, elL=0.2, elR=0.2, thighL=0.3, thighR=-0.2))
    return out
