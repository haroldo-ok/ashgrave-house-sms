"""The four rooms of Ashgrave House and their gameplay data."""
import math
import numpy as np
from scene import *

TEXTS = {}
def text(key, s):
    TEXTS[key] = s
    return key

# trigger kinds
DOOR, ITEM, EXAMINE = 1, 2, 3
# room ids
FOYER, STUDY, LIBRARY, CELLAR = 0, 1, 2, 3
EXIT = 0xFF  # target room meaning "leave the house" (win)

def ang(deg):
    return int(round(deg / 360 * 256)) & 255

def cells(i0, j0, i1, j1):
    return [(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]

def make_rooms():
    rng = np.random.default_rng(7)
    rooms = []

    # ======================= FOYER =======================
    r = Room('FOYER', 16, 16, C['wall_g'], C['wood'])
    r.wall('N', [(6.6, 7.6, 2.2)])
    r.wall('S', [(3.2, 4.8, 2.6)])
    r.wall('W', [(3.0, 4.5, 2.3)])
    r.wall('E', [(3.0, 4.5, 2.3)])
    m = r.mesh
    # rug
    aabox(m, 2.0, 0, 1.4, 6.0, 0.012, 5.0, C['rug_b'], 4)
    aabox(m, 2.2, 0, 1.6, 5.8, 0.02, 4.8, C['rug'], 4)
    # grand staircase (rises to the north)
    def stairs(m, oid):
        for k in range(9):
            z0 = 5.3 + k * 0.30
            aabox(m, 2.2, 0, z0, 5.8, 0.33 * (k + 1), 8.0, C['wood_l'] if k % 2 == 0 else C['wood'], oid)
        # runner carpet
        for k in range(9):
            z0 = 5.3 + k * 0.30
            aabox(m, 3.2, 0.33 * (k + 1), z0, 4.8, 0.33 * (k + 1) + 0.015, z0 + 0.30, C['rug'], oid)
        for x in (2.2, 5.65):
            for k in range(0, 9, 2):
                z0 = 5.3 + k * 0.30
                aabox(m, x, 0.33 * (k + 1), z0 + 0.1, x + 0.15, 0.33 * (k + 1) + 0.9, z0 + 0.22, C['wood_d'], oid)
            aabox(m, x - 0.02, 0.9, 5.3, x + 0.17, 0.98, 5.42, C['wood_d'], oid)
            aabox(m, x, 0, 5.25, x + 0.15, 1.1, 5.45, C['wood_d'], oid)
    r.furniture(2.2, 5.3, 5.8, 8.0, stairs, split=1.0)
    r.furniture(2.0, 1.6, 2.6, 2.2, pillar(2.3, 1.9, 0.22, WALL_H, C['stone']))
    r.furniture(5.4, 1.6, 6.0, 2.2, pillar(5.7, 1.9, 0.22, WALL_H, C['stone']))
    # grandfather clock (west wall)
    def clock(m, oid):
        aabox(m, 0.0, 0, 6.0, 0.45, 2.2, 6.6, C['wood_d'], oid)
        aabox(m, 0.45, 1.55, 6.08, 0.48, 1.95, 6.52, C['paper'], oid)
        aabox(m, 0.45, 0.4, 6.2, 0.47, 1.3, 6.4, C['brass'], oid)
        aabox(m, -0.02, 2.2, 5.95, 0.5, 2.32, 6.65, C['wood'], oid)
    r.furniture(0.0, 6.0, 0.5, 6.6, clock)
    # side table with oil lamp (east wall)
    def sidetable(m, oid):
        table(7.4, 6.0, 8.0, 7.0, 0.8)(m, oid)
        candle(m, 7.7, 0.8, 6.5, oid)
    r.furniture(7.4, 6.0, 8.0, 7.0, sidetable)
    # framed paintings
    aabox(m, 0.0, 1.5, 1.2, 0.05, 2.4, 2.4, C['wood_d'], 4)
    aabox(m, 0.05, 1.6, 1.3, 0.07, 2.3, 2.3, (0.25, 0.20, 0.12), 4)
    r.lights = [((4.0, 3.0, 3.5), (1.25, 0.95, 0.65), 5.5, 1),
                ((7.7, 1.1, 6.5), (0.9, 0.55, 0.25), 2.0, 0)]
    r.ambient = (0.12, 0.13, 0.17)
    t_lib = r.add_trigger(kind=DOOR, room=LIBRARY, x=7.35, z=3.75, a=ang(270), lock=0)
    t_std = r.add_trigger(kind=DOOR, room=STUDY, x=0.65, z=3.25, a=ang(90), lock=0)
    t_cel = r.add_trigger(kind=DOOR, room=CELLAR, x=3.5, z=0.7, a=ang(0), lock=3,
                          text=text('locked_cellar', 'THE CELLAR DOOR IS LOCKED. THE KEYHOLE IS SMALL AND RIMMED WITH BRASS.'),
                          utext=text('unlock_cellar', 'THE BRASS KEY TURNS WITH A GRINDING CLICK. COLD AIR RISES FROM BELOW.'))
    t_out = r.add_trigger(kind=DOOR, room=EXIT, x=0, z=0, a=0, lock=4,
                          text=text('locked_front', 'THE FRONT DOOR SLAMMED SHUT BEHIND YOU. AN IRON GATE LOCK HOLDS IT FAST.'))
    t_st = r.add_trigger(kind=EXAMINE, text=text('stairs', 'THE UPPER FLOOR IS DARK. HALFWAY UP, THE STEPS HAVE ROTTED THROUGH. THERE IS NO WAY UP.'))
    t_ck = r.add_trigger(kind=EXAMINE, text=text('clock', 'THE CLOCK STOPPED AT THIRTEEN MINUTES PAST THREE. SOMEONE SCRATCHED A NAME INSIDE THE CASE: EDMUND VALE.'))
    r.trig_cells(t_lib, cells(0, 6, 0, 8))
    r.trig_cells(t_std, cells(15, 6, 15, 8))
    r.trig_cells(t_cel, cells(13, 15, 14, 15))
    r.trig_cells(t_out, cells(7, 0, 8, 0))
    r.trig_cells(t_st, cells(5, 9, 10, 9))
    r.trig_cells(t_ck, cells(1, 11, 1, 13))
    r.views = [dict(target=(4.0, 0.9, 5.2), yaw=0, pitch=36, dist=9.0, fov=50),
               dict(target=(3.8, 0.9, 2.0), yaw=245, pitch=36, dist=9.0, fov=50)]
    r.zone[:, :] = 1
    r.zone[7:, :] = 0
    r.start = (4.0, 1.0, ang(0))
    rooms.append(r)

    # ======================= STUDY =======================
    r = Room('STUDY', 12, 12, C['wall_r'], C['wood_d'])
    r.wall('W', [(2.5, 4.0, 2.3)])
    r.wall('N', []); r.wall('S', []); r.wall('E', [])
    m = r.mesh
    aabox(m, 1.0, 0, 1.0, 4.5, 0.015, 4.0, (0.15, 0.20, 0.32), 4)   # blue rug
    def fireplace(m, oid):
        aabox(m, 1.9, 0, 5.5, 2.4, 1.4, 6.0, C['stone'], oid)
        aabox(m, 3.6, 0, 5.5, 4.1, 1.4, 6.0, C['stone'], oid)
        aabox(m, 1.8, 1.4, 5.45, 4.2, 1.55, 6.0, C['wood_d'], oid)
        aabox(m, 2.4, 1.1, 5.55, 3.6, 1.4, 6.0, C['stone'], oid)
        aabox(m, 2.4, 0, 5.75, 3.6, 1.1, 6.0, C['black'], oid)
        for k in range(5):  # flames
            x = 2.6 + k * 0.2
            aabox(m, x, 0.05, 5.8, x + 0.12, 0.25 + 0.15 * ((k * 7) % 3), 5.9, C['fire'] if k % 2 else C['flame'], oid, flags=3)
        aabox(m, 2.5, 0, 5.65, 3.5, 0.1, 5.85, C['wood_d'], oid)
        candle(m, 2.0, 1.55, 5.7, oid); candle(m, 4.0, 1.55, 5.7, oid)
        aabox(m, 2.3, 1.9, 5.95, 3.7, 2.7, 6.0, C['wood_d'], oid)          # painting over mantel
        aabox(m, 2.4, 2.0, 5.93, 3.6, 2.6, 5.95, (0.30, 0.25, 0.15), oid)
    r.furniture(1.8, 5.45, 4.2, 6.0, fireplace)
    def desk(m, oid):
        aabox(m, 4.6, 0.72, 1.6, 5.6, 0.8, 3.2, C['wood'], oid)
        aabox(m, 4.65, 0, 1.65, 5.55, 0.72, 2.1, C['wood_d'], oid)
        aabox(m, 4.65, 0, 2.7, 5.55, 0.72, 3.15, C['wood_d'], oid)
        aabox(m, 4.9, 0.8, 2.0, 5.2, 0.82, 2.4, C['paper'], oid)
        candle(m, 5.3, 0.8, 2.9, oid)
        aabox(m, 3.9, 0, 2.2, 4.3, 0.45, 2.6, C['wood_l'], oid)       # chair
        aabox(m, 3.9, 0.45, 2.2, 3.98, 1.0, 2.6, C['wood_l'], oid)
    r.furniture(3.9, 1.6, 5.6, 3.2, desk)
    r.furniture(0.0, 4.2, 0.45, 5.9, bookshelf(0.0, 4.2, 0.45, 5.9, 2.4, rng))
    def armchair(m, oid):
        aabox(m, 1.0, 0, 1.2, 1.8, 0.45, 2.0, (0.30, 0.10, 0.25), oid)
        aabox(m, 1.0, 0.45, 1.2, 1.8, 1.1, 1.4, (0.30, 0.10, 0.25), oid)
        aabox(m, 1.0, 0.45, 1.2, 1.15, 0.7, 2.0, (0.25, 0.08, 0.20), oid)
        aabox(m, 1.65, 0.45, 1.2, 1.8, 0.7, 2.0, (0.25, 0.08, 0.20), oid)
    r.furniture(1.0, 1.2, 1.8, 2.0, armchair)
    def sidet(m, oid):
        table(2.2, 1.2, 2.7, 1.7, 0.6)(m, oid)
    r.furniture(2.2, 1.2, 2.7, 1.7, sidet)
    # window on east wall (moonlight)
    aabox(m, 5.95, 1.0, 3.6, 6.0, 2.6, 5.0, C['wood_d'], 4)
    aabox(m, 5.93, 1.1, 3.7, 5.95, 2.5, 4.9, (0.35, 0.45, 0.65), 4, flags=1)
    aabox(m, 5.91, 1.75, 3.7, 5.93, 1.85, 4.9, C['wood_d'], 4)
    aabox(m, 5.91, 1.1, 4.25, 5.93, 2.5, 4.35, C['wood_d'], 4)
    r.lights = [((3.0, 0.6, 5.3), (1.6, 0.75, 0.25), 4.5, 1),
                ((5.3, 1.2, 2.9), (0.7, 0.5, 0.25), 2.0, 0),
                ((5.5, 2.0, 4.3), (0.25, 0.32, 0.55), 4.0, 0)]
    r.ambient = (0.10, 0.09, 0.11)
    t_d = r.add_trigger(kind=DOOR, room=FOYER, x=7.35, z=3.75, a=ang(270), lock=0)
    t_pk = r.add_trigger(kind=ITEM, item=1, text=text('get_poker', 'YOU TAKE THE IRON POKER. IT IS HEAVY, AND STILL WARM FROM THE FIRE. PRESS BUTTON 1 TO SWING IT.'))
    t_br = r.add_trigger(kind=ITEM, item=2, text=text('get_brandy', 'A FLASK OF BRANDY. DRINK IT FROM THE INVENTORY TO STEADY YOUR NERVES.'))
    t_dk = r.add_trigger(kind=EXAMINE, text=text('desk', 'A JOURNAL LIES OPEN: ...THE HOLLOW ONES KEEP THE KEYS NOW. THE BRASS ONE AMONG THE BOOKS, THE GATE KEY BELOW, ON THE STONE. GOD FORGIVE ME. - E.V.'))
    t_fp = r.add_trigger(kind=EXAMINE, text=text('fire', 'THE FIRE IS FRESHLY LIT. SOMEONE, OR SOMETHING, TENDS IT.'))
    r.trig_cells(t_d, cells(0, 5, 0, 7))
    r.trig_cells(t_pk, cells(8, 10, 9, 10))
    r.trig_cells(t_br, cells(4, 2, 5, 3))
    r.trig_cells(t_dk, cells(7, 3, 7, 6))
    r.trig_cells(t_fp, cells(4, 10, 7, 10))
    r.items = [dict(item=1, x=4.45, z=5.25, y=0.0), dict(item=2, x=2.45, z=1.45, y=0.6)]
    r.trig_cells(t_br, cells(4, 2, 5, 4))
    r.views = [dict(target=(3.0, 0.8, 3.1), yaw=28, pitch=38, dist=8.6, fov=50)]
    r.start = (1.0, 3.25, ang(90))
    rooms.append(r)

    # ======================= LIBRARY =======================
    r = Room('LIBRARY', 16, 16, C['wall_b'], C['wood'])
    r.wall('E', [(3.0, 4.5, 2.3)])
    r.wall('N', []); r.wall('S', []); r.wall('W', [])
    m = r.mesh
    for x in (1.5, 3.5, 5.5):
        r.furniture(x, 1.0, x + 0.5, 4.8, bookshelf(x, 1.0, x + 0.5, 4.8, 2.5, rng), split=1.0)
    r.furniture(0.0, 5.6, 0.45, 7.6, bookshelf(0.0, 5.6, 0.45, 7.6, 2.5, rng))
    def rtable(m, oid):
        table(2.6, 6.3, 5.0, 7.2, 0.8, cloth=(0.14, 0.24, 0.16))(m, oid)
        for k, x in enumerate((2.9, 3.3, 4.4)):
            aabox(m, x, 0.8, 6.5, x + 0.25, 0.86 + 0.04 * k, 6.85, C['book' + str(k + 1)], oid)
        candle(m, 4.7, 0.8, 7.0, oid)
        for x in (3.0, 4.3):
            aabox(m, x, 0, 5.8, x + 0.4, 0.45, 6.15, C['wood_l'], oid)
            aabox(m, x, 0.45, 5.75, x + 0.4, 1.0, 5.83, C['wood_l'], oid)
    r.furniture(2.6, 6.3, 5.0, 7.2, rtable)
    r.block(3.0, 5.8, 4.7, 6.15)
    # globe
    def globe(m, oid):
        cylinder(m, T(6.8, 0, 6.8), 0.08, 0.7, C['wood_d'], oid, n=6)
        cylinder(m, T(6.8, 0.7, 6.8), 0.25, 0.4, (0.35, 0.30, 0.15), oid, n=10, r2=0.25)
        cylinder(m, T(6.8, 1.1, 6.8), 0.25, 0.1, (0.35, 0.30, 0.15), oid, n=10, r2=0.0)
        cylinder(m, T(6.8, 0.7, 6.8), 0.01, 0.0, (0.35, 0.30, 0.15), oid, n=10, r2=0.25)
    r.furniture(6.5, 6.5, 7.1, 7.1, globe)
    r.lights = [((3.8, 1.3, 7.0), (1.1, 0.75, 0.35), 4.5, 1),
                ((4.0, 3.0, 2.5), (0.35, 0.40, 0.60), 6.0, 0)]
    r.ambient = (0.08, 0.09, 0.13)
    t_d = r.add_trigger(kind=DOOR, room=FOYER, x=0.65, z=3.75, a=ang(90), lock=0)
    t_k = r.add_trigger(kind=ITEM, item=3, text=text('get_brass', 'A SMALL BRASS KEY, TUCKED BETWEEN TWO BOOKS ON THE READING TABLE.'))
    t_bk = r.add_trigger(kind=EXAMINE, text=text('books', 'TITLES ON BURIAL RITES, HOLLOW BONES AND THE KEEPING OF DOORS. MANY PAGES ARE TORN OUT.'))
    r.trig_cells(t_d, cells(15, 6, 15, 8))
    r.trig_cells(t_k, cells(5, 12, 9, 14))
    r.trig_cells(t_bk, cells(2, 3, 2, 8) + cells(6, 3, 6, 8) + cells(10, 3, 10, 8))
    r.items = [dict(item=3, x=3.9, z=6.75, y=0.8)]
    r.monster = dict(x=4.5, z=2.0, a=ang(90), hp=3)
    r.views = [dict(target=(3.9, 0.8, 2.8), yaw=12, pitch=36, dist=8.6, fov=50),
               dict(target=(3.9, 0.8, 6.0), yaw=235, pitch=36, dist=8.6, fov=50)]
    r.zone[:, :] = 0
    r.zone[10:, :] = 1
    r.start = (7.35, 3.75, ang(270))
    rooms.append(r)

    # ======================= CELLAR =======================
    r = Room('CELLAR', 14, 14, C['stone'], C['stone_d'])
    r.wall('S', [(3.0, 4.0, 2.2)])
    r.wall('N', []); r.wall('W', []); r.wall('E', [])
    m = r.mesh
    for (x, z) in ((1.8, 2.0), (4.8, 2.0), (1.8, 4.6), (4.8, 4.6)):
        def sq(m, oid, x=x, z=z):
            aabox(m, x, 0, z, x + 0.45, WALL_H, z + 0.45, C['stone'], oid)
            aabox(m, x - 0.05, 0, z - 0.05, x + 0.5, 0.3, z + 0.5, C['stone_d'], oid)
        r.furniture(x, z, x + 0.45, z + 0.45, sq)
    def altar(m, oid):
        aabox(m, 2.6, 0, 6.0, 4.4, 0.9, 6.7, (0.40, 0.38, 0.36), oid)
        aabox(m, 2.5, 0.9, 5.95, 4.5, 1.0, 6.75, (0.45, 0.43, 0.40), oid)
        aabox(m, 2.5, 1.0, 6.4, 4.5, 1.02, 6.6, (0.35, 0.05, 0.05), oid)
        for x in (2.7, 4.3):
            candle(m, x, 1.0, 6.2, oid)
    r.furniture(2.5, 5.95, 4.5, 6.75, altar)
    def barrels(m, oid):
        for (x, z) in ((6.4, 1.2), (6.4, 2.0), (6.4, 2.8)):
            cylinder(m, T(x, 0, z), 0.35, 0.95, C['wood'], oid, n=10)
            cylinder(m, T(x, 0.25, z), 0.37, 0.06, C['iron'], oid, n=10)
            cylinder(m, T(x, 0.7, z), 0.37, 0.06, C['iron'], oid, n=10)
    r.furniture(6.05, 0.85, 7.0, 3.15, barrels)
    # bones on the floor
    for k in range(6):
        x = 1.0 + rng.uniform(0, 5); z = 3.0 + rng.uniform(0, 2.5)
        box(m, T(x, 0.02, z) @ RY(rng.uniform(0, 3)), 0.25, 0.04, 0.04, (0.75, 0.72, 0.62), 4)
    r.lights = [((3.5, 1.5, 6.0), (1.2, 0.55, 0.30), 5.0, 1),
                ((3.5, 2.6, 0.5), (0.25, 0.28, 0.40), 5.0, 0)]
    r.ambient = (0.06, 0.06, 0.08)
    t_d = r.add_trigger(kind=DOOR, room=FOYER, x=7.1, z=7.25, a=ang(180), lock=0)
    t_k = r.add_trigger(kind=ITEM, item=4, text=text('get_gate', 'THE GATE KEY. HEAVY BLACK IRON, WITH A PAPER TAG: FRONT DOOR. ASHGRAVE.'))
    t_al = r.add_trigger(kind=EXAMINE, text=text('altar', 'A STONE ALTAR. THE CLOTH IS STIFF WITH SOMETHING DARK. YOU DO NOT LOOK CLOSER.'))
    r.trig_cells(t_d, cells(6, 0, 7, 0))
    r.trig_cells(t_al, cells(5, 11, 8, 11))
    r.trig_cells(t_k, cells(6, 11, 7, 11))
    r.items = [dict(item=4, x=3.5, z=6.35, y=1.0)]
    r.monster = dict(x=3.5, z=4.0, a=ang(180), hp=4)
    r.views = [dict(target=(3.5, 0.8, 3.4), yaw=-22, pitch=38, dist=9.0, fov=50)]
    r.start = (3.5, 0.7, ang(0))
    rooms.append(r)

    # stock texts
    text('intro', 'NOVEMBER, 1924. A TELEGRAM BROUGHT YOU HERE: YOUR UNCLE EDMUND VALE HAS NOT BEEN SEEN FOR A MONTH. THE DOOR OF ASHGRAVE HOUSE WAS OPEN. NOW IT IS NOT.')
    text('dead', 'THE DARK OF ASHGRAVE HOUSE CLOSES OVER YOU. ANOTHER NAME FOR THE CLOCK CASE.')
    text('win', 'THE GATE KEY TURNS. YOU STUMBLE OUT INTO THE GREY DAWN, AND BEHIND YOU THE HOUSE IS SILENT. YOU NEVER FIND EDMUND. BUT YOU LIVE.')
    text('drink', 'YOU DRINK THE BRANDY. WARMTH SPREADS THROUGH YOU.')
    text('nothing', 'NOTHING OF INTEREST.')
    return rooms
