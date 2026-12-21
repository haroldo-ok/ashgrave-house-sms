"""The eight rooms of Ashgrave House and their gameplay data."""
import math
import numpy as np
from scene import *
from scene import _tp

TEXTS = {}
def text(key, s):
    TEXTS[key] = s
    return key

# trigger kinds
DOOR, ITEM, EXAMINE, SAVE, SWITCH = 1, 2, 3, 4, 5
PUZZLE_LOCK = 15
# room ids
FOYER, STUDY, LIBRARY, CELLAR, DINING, KITCHEN, CONSERV, CRYPT, GALLERY, BEDROOM, NURSERY, ATTIC = range(12)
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
    r.wall('N', [(0.6, 1.6, 2.3), (6.6, 7.6, 2.2)])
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
    t_din = r.add_trigger(kind=DOOR, room=DINING, x=1.1, z=0.7, a=ang(0), lock=0)
    r.trig_cells(t_din, cells(1, 15, 2, 15))
    r.trig_cells(t_lib, cells(0, 6, 0, 8))
    r.trig_cells(t_std, cells(15, 6, 15, 8))
    r.trig_cells(t_cel, cells(13, 15, 14, 15))
    r.trig_cells(t_out, cells(7, 0, 8, 0))
    r.trig_cells(t_st, cells(5, 9, 10, 9))
    r.trig_cells(t_ck, cells(1, 11, 1, 12))
    t_gb = r.add_trigger(kind=SAVE, text=text('guestbook', 'A GUEST BOOK LIES OPEN BY THE LAMP. THE LAST NAME IN IT IS EDMUND VALE. SIGN YOUR NAME BELOW HIS?'))
    r.trig_cells(t_gb, cells(14, 11, 14, 14))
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
    t_dk = r.add_trigger(kind=EXAMINE, text=text('desk', 'A JOURNAL LIES OPEN: ...THE HOLLOW ONES KEEP THE KEYS NOW. BRASS AMONG THE BOOKS. GREEN WHERE WE DINE. BONE WITH THE STONE LADY. AND THE GATE KEY WITH HER, BELOW. GOD FORGIVE ME. - E.V.'))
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
    r.wall('N', [(5.4, 6.4, 2.3)]); r.wall('S', []); r.wall('W', [])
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
    t_cv = r.add_trigger(kind=DOOR, room=CONSERV, x=4.0, z=0.7, a=ang(0), lock=7,
                         text=text('locked_cons', 'A GLASS-PANED DOOR. BEYOND IT, MOONLIGHT AND DEAD LEAVES. IT IS LOCKED, AND THE LOCK IS FLAKED WITH GREEN PAINT.'),
                         utext=text('unlock_cons', 'THE GREENHOUSE KEY FITS. THE DOOR SWINGS OPEN ON A BREATH OF ROT AND COLD EARTH.'))
    r.trig_cells(t_cv, cells(11, 15, 12, 15))
    r.trig_cells(t_d, cells(15, 6, 15, 8))
    r.trig_cells(t_k, cells(5, 12, 9, 14))
    r.trig_cells(t_bk, cells(2, 3, 2, 8) + cells(6, 3, 6, 8) + cells(10, 3, 10, 8))
    r.items = [dict(item=3, x=3.9, z=6.75, y=0.8)]
    r.monster = dict(x=4.5, z=2.0, a=ang(90), hp=3, kind=1, speed=90)
    r.views = [dict(target=(3.9, 0.8, 2.8), yaw=12, pitch=36, dist=8.6, fov=50),
               dict(target=(3.9, 0.8, 6.0), yaw=235, pitch=36, dist=8.6, fov=50)]
    r.zone[:, :] = 0
    r.zone[10:, :] = 1
    r.start = (7.35, 3.75, ang(270))
    rooms.append(r)

    # ======================= CELLAR =======================
    r = Room('CELLAR', 14, 14, C['stone'], C['stone_d'])
    r.wall('S', [(3.0, 4.0, 2.2)])
    r.wall('N', []); r.wall('W', [(5.0, 6.0, 2.1)]); r.wall('E', [])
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
    t_cr = r.add_trigger(kind=DOOR, room=CRYPT, x=6.3, z=3.0, a=ang(270), lock=8,
                         text=text('locked_crypt', 'A LOW IRON DOOR, COLD AS A GRAVE. ITS KEYHOLE IS RINGED WITH CARVED BONE.'),
                         utext=text('unlock_crypt', 'THE BONE KEY TURNS WITHOUT A SOUND. SOMETHING BELOW HAS BEEN WAITING.'))
    t_al = r.add_trigger(kind=EXAMINE, text=text('altar', 'A STONE ALTAR. THE CLOTH IS STIFF WITH SOMETHING DARK. A GROOVE IN THE STONE LEADS WEST, TO THE IRON DOOR.'))
    r.trig_cells(t_d, cells(6, 0, 7, 0))
    r.trig_cells(t_al, cells(5, 11, 8, 11))
    r.trig_cells(t_cr, cells(0, 10, 0, 11))
    t_am = r.add_trigger(kind=ITEM, item=10, text=text('get_ammo2', 'WEDGED BETWEEN THE BARRELS: A SECOND BOX OF CARTRIDGES. SIX ROUNDS.'))
    r.trig_cells(t_am, cells(11, 3, 11, 4))
    r.items = [dict(item=10, x=6.5, z=2.0, y=0.95)]
    r.monster = dict(x=3.5, z=4.0, a=ang(180), hp=4, kind=1, speed=95)
    r.views = [dict(target=(3.5, 0.8, 3.4), yaw=-22, pitch=38, dist=9.0, fov=50)]
    r.start = (3.5, 0.7, ang(0))
    rooms.append(r)


    # ======================= DINING ROOM =======================
    r = Room('DINING', 16, 12, (0.30, 0.20, 0.08), C['wood'])
    r.wall('S', [(0.6, 1.6, 2.3)]); r.wall('E', [(2.0, 3.0, 2.3)])
    r.wall('N', []); r.wall('W', [])
    m = r.mesh
    aabox(m, 1.6, 0, 1.6, 6.6, 0.012, 4.4, (0.20, 0.06, 0.20), 4)        # purple rug
    def dtable(m, oid):
        table(2.0, 2.4, 6.2, 3.6, 0.78, cloth=(0.78, 0.74, 0.62))(m, oid)
        for k in range(6):   # plates
            x = 2.4 + k * 0.65
            aabox(m, x, 0.78, 2.55, x + 0.22, 0.80, 2.77, C['white'], oid)
            aabox(m, x, 0.78, 3.23, x + 0.22, 0.80, 3.45, C['white'], oid)
        for x in (3.1, 5.1):  # candelabra
            aabox(m, x - 0.03, 0.78, 2.97, x + 0.03, 1.15, 3.03, C['brass'], oid)
            aabox(m, x - 0.22, 1.12, 2.97, x + 0.22, 1.16, 3.03, C['brass'], oid)
            for dx in (-0.2, 0.0, 0.2):
                candle(m, x + dx, 1.16, 3.0, oid)
        for k in range(6):   # chairs
            x = 2.35 + k * 0.65
            for (z0, back) in ((1.95, 1.95), (3.7, 4.12)):
                aabox(m, x, 0, z0, x + 0.4, 0.45, z0 + 0.4, C['wood_d'], oid)
                aabox(m, x, 0.45, back, x + 0.4, 1.15, back + 0.08, C['wood_d'], oid)
    r.furniture(1.9, 1.9, 6.4, 4.2, dtable, split=1.2)
    def sideboard(m, oid):
        aabox(m, 2.6, 0, 5.45, 5.4, 0.9, 6.0, C['wood_d'], oid)
        aabox(m, 2.55, 0.9, 5.4, 5.45, 0.95, 6.0, C['wood'], oid)
        aabox(m, 3.0, 0.95, 5.75, 3.2, 1.35, 5.85, C['glass'], oid)
        aabox(m, 4.8, 0.95, 5.7, 5.1, 1.2, 5.9, C['white'], oid)
        aabox(m, 3.2, 1.6, 5.95, 4.8, 2.6, 6.0, C['wood_d'], oid)       # portrait
        aabox(m, 3.3, 1.7, 5.93, 4.7, 2.5, 5.95, (0.30, 0.22, 0.18), oid)
    r.furniture(2.55, 5.4, 5.45, 6.0, sideboard)
    def cabinet(m, oid):
        aabox(m, 0.0, 0, 4.0, 0.5, 2.0, 5.2, C['wood_d'], oid)
        aabox(m, 0.5, 0.9, 4.1, 0.52, 1.9, 5.1, C['glass'], oid)
    r.furniture(0.0, 4.0, 0.5, 5.2, cabinet)
    r.lights = [((4.1, 1.4, 3.0), (1.25, 0.85, 0.45), 5.0, 1),
                ((4.0, 2.5, 5.6), (0.35, 0.28, 0.20), 3.5, 0)]
    r.ambient = (0.09, 0.08, 0.10)
    t_d = r.add_trigger(kind=DOOR, room=FOYER, x=1.1, z=7.3, a=ang(180), lock=0)
    t_k = r.add_trigger(kind=DOOR, room=KITCHEN, x=0.65, z=2.5, a=ang(90), lock=0)
    t_gk = r.add_trigger(kind=ITEM, item=7, text=text('get_green', 'A KEY TIED WITH A FADED GREEN RIBBON. THE LABEL READS: GLASSHOUSE.'))
    t_tb = r.add_trigger(kind=EXAMINE, text=text('table', 'THE TABLE IS SET FOR THIRTEEN. THE FOOD ROTTED LONG AGO, BUT THE CANDLES ARE NEW.'))
    t_pt = r.add_trigger(kind=EXAMINE, text=text('portrait', 'A PORTRAIT OF A STERN WOMAN IN RED. A BRASS PLATE: CORDELIA ASHGRAVE, WARDEN OF THE HOUSE.'))
    r.trig_cells(t_d, cells(1, 0, 2, 0))
    r.trig_cells(t_k, cells(15, 4, 15, 5))
    r.trig_cells(t_tb, cells(4, 4, 12, 4))
    r.trig_cells(t_pt, cells(5, 10, 6, 10))
    r.trig_cells(t_gk, cells(7, 10, 9, 10))
    r.items = [dict(item=7, x=4.0, z=5.7, y=0.95)]
    r.monster = dict(x=7.0, z=4.6, a=ang(225), hp=3, kind=1, speed=95)
    r.views = [dict(target=(3.0, 0.8, 2.9), yaw=22, pitch=36, dist=8.6, fov=50),
               dict(target=(4.8, 0.8, 3.0), yaw=-38, pitch=36, dist=8.6, fov=50)]
    r.zone[:, :] = 0
    r.zone[:, 9:] = 1
    r.start = (1.1, 0.7, ang(0))
    rooms.append(r)

    # ======================= KITCHEN =======================
    r = Room('KITCHEN', 12, 12, (0.40, 0.26, 0.12), (0.36, 0.14, 0.07))
    r.wall('W', [(2.0, 3.0, 2.3)])
    r.wall('N', []); r.wall('S', [(3.6, 4.6, 2.2)]); r.wall('E', [])
    m = r.mesh
    def stove(m, oid):
        aabox(m, 1.0, 0, 5.3, 2.6, 0.9, 6.0, (0.10, 0.10, 0.11), oid)
        aabox(m, 1.1, 0.15, 5.28, 1.7, 0.55, 5.3, (1.0, 0.35, 0.08), oid, flags=3)
        aabox(m, 1.0, 0.9, 5.3, 2.6, 0.95, 6.0, (0.20, 0.20, 0.22), oid)
        aabox(m, 2.1, 0.9, 5.7, 2.3, 3.2, 5.9, (0.10, 0.10, 0.11), oid)   # flue
        cylinder(m, T(1.4, 0.95, 5.6), 0.15, 0.2, (0.30, 0.30, 0.32), oid, n=8)
    r.furniture(1.0, 5.3, 2.6, 6.0, stove)
    def counter(m, oid):
        aabox(m, 5.3, 0, 0.8, 6.0, 0.9, 5.2, (0.40, 0.30, 0.20), oid)
        aabox(m, 5.25, 0.9, 0.75, 6.0, 0.96, 5.25, (0.60, 0.58, 0.52), oid)
        aabox(m, 5.5, 1.5, 1.0, 6.0, 1.55, 5.0, C['wood'], oid)              # shelf
        for k in range(8):
            z = 1.1 + k * 0.48
            aabox(m, 5.6, 1.55, z, 5.8, 1.75 + 0.05 * (k % 3), z + 0.2,
                  [C['glass'], (0.6, 0.4, 0.2), C['white']][k % 3], oid)
    r.furniture(5.25, 0.75, 6.0, 5.25, counter, split=1.2)
    def worktable(m, oid):
        table(2.4, 2.2, 3.8, 3.4, 0.85, col=C['wood_l'])(m, oid)
        aabox(m, 2.6, 0.85, 2.5, 3.0, 0.88, 2.8, (0.55, 0.40, 0.22), oid)
    r.furniture(2.4, 2.2, 3.8, 3.4, worktable)
    def pots(m, oid):
        for k in range(3):
            cylinder(m, T(0.45, 0, 0.75 + k * 0.48), 0.2, 0.7, C['wood'] if k != 1 else (0.30, 0.30, 0.32), oid, n=8)
    r.furniture(0.25, 0.55, 0.65, 1.9, pots, occluder=False)
    r.lights = [((1.8, 0.6, 5.0), (1.3, 0.55, 0.20), 4.0, 1),
                ((3.0, 2.8, 2.8), (0.45, 0.42, 0.40), 5.0, 0)]
    r.ambient = (0.10, 0.10, 0.10)
    t_d = r.add_trigger(kind=DOOR, room=DINING, x=7.35, z=2.5, a=ang(270), lock=0)
    t_rv = r.add_trigger(kind=ITEM, item=5, text=text('get_gun', 'AN OLD SERVICE REVOLVER, THREE ROUNDS IN THE CYLINDER. EQUIP IT FROM THE INVENTORY.'))
    t_am = r.add_trigger(kind=ITEM, item=6, text=text('get_ammo', 'A BOX OF REVOLVER CARTRIDGES. SIX ROUNDS.'))
    t_b2 = r.add_trigger(kind=ITEM, item=9, text=text('get_brandy2', 'ANOTHER FLASK OF BRANDY, HIDDEN BEHIND THE FLOUR SACKS.'))
    t_st = r.add_trigger(kind=EXAMINE, text=text('stove', 'THE STOVE IS STILL WARM. A POT OF SOMETHING GREY HAS BOILED DRY.'))
    r.trig_cells(t_d, cells(0, 4, 0, 5))
    r.trig_cells(t_st, cells(2, 9, 4, 9))
    t_ss = r.add_trigger(kind=DOOR, room=GALLERY, x=1.5, z=0.7, a=ang(0), lock=1,
                         text=text('nailed', 'THE DOOR TO THE SERVANTS\' STAIR HAS BEEN NAILED SHUT FROM THIS SIDE. YOU WOULD NEED SOMETHING TO PRY IT WITH.'),
                         utext=text('pry', 'YOU WORK THE POKER UNDER THE BOARDS. THE NAILS SHRIEK OUT ONE BY ONE. A NARROW STAIR CLIMBS INTO THE DARK.'))
    r.trig_cells(t_ss, cells(7, 0, 8, 0))
    r.trig_cells(t_rv, cells(4, 3, 7, 6))
    r.trig_cells(t_am, cells(9, 6, 10, 7))
    r.trig_cells(t_b2, cells(9, 2, 10, 3))
    r.items = [dict(item=5, x=3.1, z=2.8, y=0.85), dict(item=6, x=5.6, z=3.4, y=0.96), dict(item=9, x=5.6, z=1.4, y=0.96)]
    r.views = [dict(target=(3.0, 0.8, 3.1), yaw=200, pitch=38, dist=8.6, fov=50)]
    r.start = (0.65, 2.5, ang(90))
    rooms.append(r)

    # ======================= CONSERVATORY =======================
    r = Room('CONSERVATORY', 16, 16, (0.18, 0.26, 0.24), (0.30, 0.28, 0.26))
    r.wall('S', [(3.5, 4.5, 2.3)])
    r.wall('N', []); r.wall('W', []); r.wall('E', [])
    m = r.mesh
    # moonlit window panes on N, W and E walls
    for k in range(5):
        x = 0.4 + k * 1.5
        aabox(m, x, 0.9, 7.96, x + 1.2, 3.0, 7.98, (0.40, 0.55, 0.80), 4, flags=1)
        aabox(m, x + 0.57, 0.9, 7.95, x + 0.63, 3.0, 7.96, C['black'], 4)
    for k in range(4):
        z = 0.6 + k * 1.8
        aabox(m, 0.02, 0.9, z, 0.04, 3.0, z + 1.4, (0.40, 0.55, 0.80), 4, flags=1)
        aabox(m, 7.96, 0.9, z, 7.98, 3.0, z + 1.4, (0.40, 0.55, 0.80), 4, flags=1)
    def planter(x0, z0):
        def b(m, oid):
            aabox(m, x0, 0, z0, x0 + 1.5, 0.6, z0 + 1.5, (0.40, 0.25, 0.15), oid)
            aabox(m, x0 + 0.05, 0.6, z0 + 0.05, x0 + 1.45, 0.62, z0 + 1.45, (0.15, 0.10, 0.06), oid)
            lr = np.random.default_rng(int(x0 * 10 + z0))
            for k in range(5):
                px = x0 + 0.2 + lr.uniform(0, 1.1); pz = z0 + 0.2 + lr.uniform(0, 1.1)
                h = lr.uniform(0.5, 1.4)
                box(m, T(px, 0.62 + h / 2, pz) @ RZ(lr.uniform(-0.3, 0.3)), 0.05, h, 0.05, (0.25, 0.22, 0.12), oid)
                box(m, T(px, 0.62 + h, pz), 0.3, 0.12, 0.3, (0.30, 0.32, 0.12), oid)
        return b
    for (x0, z0) in ((1.0, 1.5), (5.5, 1.5), (1.0, 5.0), (5.5, 5.0)):
        r.furniture(x0, z0, x0 + 1.5, z0 + 1.5, planter(x0, z0))
    def statue(m, oid):
        aabox(m, 3.5, 0, 3.6, 4.5, 0.9, 4.6, C['stone'], oid)
        pose = dict(shL=1.2, shR=1.2, elL=1.6, elR=1.6)
        hm = human('iris', pose)
        stone = (0.62, 0.62, 0.58)
        Mx = T(4.0, 0.9, 4.2) @ RY(math.pi) @ S(0.8, 0.8, 0.8)
        for (a, b2, c, col, o, fl) in hm.tris:
            m.tri(_tp(Mx, a), _tp(Mx, b2), _tp(Mx, c), stone, oid, 0)
    r.furniture(3.5, 3.6, 4.5, 4.6, statue)
    r.lights = [((4.0, 3.5, 9.0), (0.55, 0.70, 1.05), 10.0, 1),
                ((4.0, 1.2, 0.5), (0.80, 0.55, 0.30), 3.0, 0)]
    r.ambient = (0.10, 0.12, 0.16)
    t_d = r.add_trigger(kind=DOOR, room=LIBRARY, x=5.9, z=7.3, a=ang(180), lock=0)
    t_bk = r.add_trigger(kind=ITEM, item=8, text=text('get_bone', 'A KEY CARVED FROM BONE, LEFT IN THE HANDS OF THE STATUE LIKE AN OFFERING.'))
    t_sa = r.add_trigger(kind=EXAMINE, text=text('statue', 'A STONE WOMAN WITH HER HANDS RAISED. HER FACE HAS BEEN CHISELLED AWAY.'))
    t_pl = r.add_trigger(kind=EXAMINE, text=text('plants', 'EVERYTHING HERE DIED AT ONCE, MID-BLOOM. THE SOIL SMELLS OF IRON.'))
    r.trig_cells(t_d, cells(7, 0, 8, 0))
    r.trig_cells(t_sa, cells(6, 7, 6, 9) + cells(9, 7, 9, 9) + cells(7, 10, 8, 10))
    r.trig_cells(t_bk, cells(7, 6, 8, 6))
    r.trig_cells(t_pl, cells(2, 4, 4, 4) + cells(11, 4, 13, 4))
    r.items = [dict(item=8, x=4.0, z=3.8, y=0.95)]
    r.monster = dict(x=6.4, z=4.0, a=ang(270), hp=3, kind=1, speed=125)
    r.views = [dict(target=(4.0, 0.8, 3.8), yaw=-12, pitch=38, dist=9.0, fov=50)]
    r.start = (4.0, 0.7, ang(0))
    rooms.append(r)

    # ======================= CRYPT =======================
    r = Room('CRYPT', 14, 14, (0.26, 0.24, 0.22), (0.18, 0.16, 0.14))
    r.wall('E', [(2.5, 3.5, 2.1)])
    r.wall('N', []); r.wall('S', []); r.wall('W', [])
    m = r.mesh
    def sarco(x0, z0, x1, z1, lid=(0.42, 0.40, 0.36)):
        def b(m, oid):
            aabox(m, x0, 0, z0, x1, 0.75, z1, (0.32, 0.30, 0.27), oid)
            aabox(m, x0 - 0.05, 0.75, z0 - 0.05, x1 + 0.05, 0.9, z1 + 0.05, lid, oid)
            cx = (x0 + x1) / 2
            aabox(m, cx - 0.12, 0.9, z0 + 0.3, cx + 0.12, 0.98, z1 - 0.3, lid, oid)
        return b
    r.furniture(0.8, 1.0, 1.7, 3.0, sarco(0.8, 1.0, 1.7, 3.0))
    r.furniture(0.8, 4.0, 1.7, 6.0, sarco(0.8, 4.0, 1.7, 6.0))
    r.furniture(4.4, 5.0, 6.4, 5.9, sarco(4.4, 5.0, 6.4, 5.9))
    r.furniture(2.9, 2.6, 4.1, 4.6, sarco(2.9, 2.6, 4.1, 4.6, lid=(0.30, 0.10, 0.08)))
    def braziers(m, oid):
        for (x, z) in ((2.2, 6.4), (5.0, 1.2)):
            cylinder(m, T(x, 0, z), 0.06, 0.9, C['iron'], oid, n=6)
            cylinder(m, T(x, 0.9, z), 0.25, 0.15, C['iron'], oid, n=8, r2=0.3)
            aabox(m, x - 0.15, 1.02, z - 0.15, x + 0.15, 1.15, z + 0.15, (1.0, 0.25, 0.05), oid, flags=3)
    braziers(m, 4)
    r.block(2.0, 6.2, 2.4, 6.6); r.block(4.8, 1.0, 5.2, 1.4)
    for k in range(10):
        x = 2.0 + rng.uniform(0, 4); z = 0.6 + rng.uniform(0, 6)
        box(m, T(x, 0.02, z) @ RY(rng.uniform(0, 3)), 0.25, 0.04, 0.04, (0.75, 0.72, 0.62), 4)
    r.lights = [((2.2, 1.3, 6.4), (1.2, 0.35, 0.12), 4.0, 1),
                ((5.0, 1.3, 1.2), (1.0, 0.30, 0.10), 3.5, 0)]
    r.ambient = (0.05, 0.04, 0.05)
    t_d = r.add_trigger(kind=DOOR, room=CELLAR, x=0.7, z=5.5, a=ang(90), lock=0)
    t_k = r.add_trigger(kind=ITEM, item=4, text=text('get_gate', 'THE GATE KEY, ON THE TOMB OF THE WARDEN. HEAVY BLACK IRON, WITH A PAPER TAG: FRONT DOOR. ASHGRAVE.'))
    t_tb = r.add_trigger(kind=EXAMINE, text=text('tombs', 'THE NAMES ARE ALL ASHGRAVES. THE NEWEST, STILL UNCARVED, IS OPEN AND EMPTY.'))
    r.trig_cells(t_d, cells(13, 5, 13, 6))
    r.trig_cells(t_tb, cells(1, 7, 3, 7) + cells(9, 9, 12, 9))
    r.trig_cells(t_k, cells(6, 4, 7, 4) + cells(9, 6, 9, 8))
    r.items = [dict(item=4, x=3.5, z=3.6, y=0.98)]
    r.monster = dict(x=3.5, z=1.4, a=ang(0), hp=6, kind=2, speed=110)
    r.views = [dict(target=(3.3, 0.8, 3.4), yaw=-30, pitch=40, dist=8.8, fov=50)]
    r.start = (6.3, 3.0, ang(270))
    rooms.append(r)


    # ======================= UPPER GALLERY =======================
    r = Room('GALLERY', 16, 12, (0.30, 0.10, 0.14), C['wood'])
    r.wall('S', [(1.0, 2.0, 2.2)]); r.wall('E', [(2.5, 3.5, 2.3)]); r.wall('W', [(2.5, 3.5, 2.3)])
    r.wall('N', [(6.4, 7.4, 2.4)])
    m = r.mesh
    aabox(m, 0.6, 0, 2.3, 7.4, 0.012, 3.7, (0.12, 0.20, 0.10), 4)          # green runner
    aabox(m, 0.6, 0.012, 2.4, 7.4, 0.016, 2.5, C['rug_b'], 4)
    aabox(m, 0.6, 0.012, 3.5, 7.4, 0.016, 3.6, C['rug_b'], 4)
    # three paintings with lamps: crown, moon, sea (left to right as x grows)
    pics = [(0.8, 'crown'), (2.6, 'moon'), (4.4, 'sea')]
    for (x0, kind) in pics:
        aabox(m, x0, 1.3, 5.94, x0 + 1.4, 2.7, 6.0, C['brass'], 4)
        if kind == 'crown':
            aabox(m, x0 + 0.1, 1.4, 5.93, x0 + 1.3, 2.6, 5.94, (0.40, 0.05, 0.05), 4)
            aabox(m, x0 + 0.35, 1.75, 5.92, x0 + 1.05, 2.0, 5.93, (0.95, 0.75, 0.15), 4)
            for k in range(3):
                aabox(m, x0 + 0.38 + k * 0.27, 2.0, 5.92, x0 + 0.48 + k * 0.27, 2.2, 5.93, (0.95, 0.75, 0.15), 4)
        elif kind == 'moon':
            aabox(m, x0 + 0.1, 1.4, 5.93, x0 + 1.3, 2.6, 5.94, (0.05, 0.08, 0.25), 4)
            cylinder(m, T(x0 + 0.7, 2.0, 5.93) @ RX(-math.pi / 2), 0.3, 0.01, (0.95, 0.95, 0.85), 4, n=12)
        else:
            aabox(m, x0 + 0.1, 1.4, 5.93, x0 + 1.3, 2.6, 5.94, (0.35, 0.55, 0.75), 4)
            for k in range(3):
                aabox(m, x0 + 0.1, 1.45 + k * 0.18, 5.92, x0 + 1.3, 1.55 + k * 0.18, 5.93, (0.05, 0.25, 0.45), 4)
        # wall lamp under each picture
        aabox(m, x0 + 0.6, 1.0, 5.85, x0 + 0.8, 1.15, 6.0, C['brass'], 4)
        aabox(m, x0 + 0.62, 1.15, 5.88, x0 + 0.78, 1.25, 5.97, C['flame'], 4, flags=3)
    # marble busts on plinths
    def bust(x, z):
        def b(m, oid):
            aabox(m, x - 0.2, 0, z - 0.2, x + 0.2, 1.1, z + 0.2, C['white'], oid)
            aabox(m, x - 0.15, 1.1, z - 0.1, x + 0.15, 1.35, z + 0.1, (0.80, 0.80, 0.76), oid)
            aabox(m, x - 0.09, 1.35, z - 0.09, x + 0.09, 1.6, z + 0.09, (0.80, 0.80, 0.76), oid)
        return b
    r.furniture(0.6, 0.6, 1.0, 1.0, bust(0.8, 0.8))
    r.furniture(7.0, 4.6, 7.4, 5.0, bust(7.2, 4.8))
    def bench(m, oid):
        aabox(m, 3.0, 0, 0.5, 5.0, 0.45, 0.9, (0.25, 0.08, 0.10), oid)
    r.furniture(3.0, 0.5, 5.0, 0.9, bench)
    r.lights = [((3.5, 1.3, 5.6), (1.15, 0.80, 0.45), 5.0, 1),
                ((7.0, 2.6, 1.0), (0.30, 0.35, 0.55), 5.0, 0)]
    r.ambient = (0.09, 0.08, 0.10)
    t_d = r.add_trigger(kind=DOOR, room=KITCHEN, x=4.1, z=0.7, a=ang(0), lock=0)
    t_b = r.add_trigger(kind=DOOR, room=BEDROOM, x=0.65, z=3.0, a=ang(90), lock=0)
    t_n = r.add_trigger(kind=DOOR, room=NURSERY, x=5.35, z=3.0, a=ang(270), lock=11,
                        text=text('locked_nurs', 'A SMALL WHITE DOOR, PAINTED WITH STARS. IT IS LOCKED. THE KEYHOLE IS TINY.'),
                        utext=text('unlock_nurs', 'THE LITTLE KEY TURNS. SOMEWHERE INSIDE, A MUSIC BOX PLAYS THREE NOTES AND STOPS.'))
    t_a = r.add_trigger(kind=DOOR, room=ATTIC, x=3.5, z=0.8, a=ang(0), lock=PUZZLE_LOCK,
                        text=text('locked_attic', 'A LADDER CLIMBS TO A HATCH IN THE CEILING. IT IS BOLTED FROM ABOVE BY SOME MECHANISM. THE THREE LAMPS ALONG THIS WALL ARE WIRED TO IT.'),
                        utext=text('unlock_attic', 'WITH THE LAST LAMP, SOMETHING IN THE CEILING CLUNKS. THE HATCH DROPS OPEN. THE AIR ABOVE SMELLS OF DUST AND PIPE SMOKE.'))
    t_l0 = r.add_trigger(kind=SWITCH, n=0, text=text('lamp_crown', 'YOU TURN THE LAMP BENEATH THE CROWN.'))
    t_l1 = r.add_trigger(kind=SWITCH, n=1, text=text('lamp_moon', 'YOU TURN THE LAMP BENEATH THE MOON.'))
    t_l2 = r.add_trigger(kind=SWITCH, n=2, text=text('lamp_sea', 'YOU TURN THE LAMP BENEATH THE SEA.'))
    r.trig_cells(t_d, cells(2, 0, 3, 0))
    r.trig_cells(t_b, cells(15, 5, 15, 6))
    r.trig_cells(t_n, cells(0, 5, 0, 6))
    r.trig_cells(t_a, cells(13, 11, 14, 11))
    r.trig_cells(t_l0, cells(2, 11, 3, 11))
    r.trig_cells(t_l1, cells(6, 11, 7, 11))
    r.trig_cells(t_l2, cells(9, 11, 10, 11))
    r.monster = dict(x=6.0, z=1.6, a=ang(270), hp=3, kind=1, speed=100)
    r.views = [dict(target=(2.8, 0.8, 3.0), yaw=20, pitch=36, dist=8.4, fov=50),
               dict(target=(5.0, 0.8, 3.0), yaw=-24, pitch=36, dist=8.4, fov=50)]
    r.zone[:, :] = 0
    r.zone[:, 8:] = 1
    r.start = (1.5, 0.7, ang(0))
    rooms.append(r)

    # ======================= EDMUND'S BEDROOM =======================
    r = Room('BEDROOM', 12, 12, (0.12, 0.18, 0.30), C['wood_d'])
    r.wall('W', [(2.5, 3.5, 2.3)])
    r.wall('N', []); r.wall('S', []); r.wall('E', [])
    m = r.mesh
    aabox(m, 1.2, 0, 1.0, 4.6, 0.012, 3.6, (0.30, 0.18, 0.08), 4)
    def bed(m, oid):
        aabox(m, 3.4, 0, 3.4, 5.4, 0.55, 5.9, C['wood_d'], oid)
        aabox(m, 3.45, 0.55, 3.45, 5.35, 0.7, 5.85, (0.75, 0.72, 0.65), oid)        # sheets
        aabox(m, 3.45, 0.62, 3.45, 5.35, 0.74, 4.6, (0.15, 0.20, 0.40), oid)        # blanket
        aabox(m, 3.7, 0.7, 5.3, 5.1, 0.85, 5.7, C['white'], oid)                   # pillows
        for (x, z) in ((3.4, 3.4), (5.25, 3.4), (3.4, 5.75), (5.25, 5.75)):
            aabox(m, x, 0, z, x + 0.15, 2.3, z + 0.15, C['wood_d'], oid)
        aabox(m, 3.4, 2.3, 3.4, 5.4, 2.4, 5.9, (0.25, 0.05, 0.08), oid)            # canopy
        aabox(m, 3.4, 1.6, 5.85, 5.4, 2.3, 5.9, (0.25, 0.05, 0.08), oid)
    r.furniture(3.4, 3.4, 5.4, 5.9, bed)
    def wardrobe(m, oid):
        aabox(m, 0.0, 0, 4.2, 0.6, 2.2, 5.6, C['wood'], oid)
        aabox(m, 0.6, 0.2, 4.3, 0.62, 2.0, 4.88, C['wood_d'], oid)
        aabox(m, 0.6, 0.2, 4.92, 0.62, 2.0, 5.5, C['wood_d'], oid)
    r.furniture(0.0, 4.2, 0.6, 5.6, wardrobe)
    def dresser(m, oid):
        aabox(m, 5.4, 0, 0.8, 6.0, 0.9, 2.4, C['wood'], oid)
        aabox(m, 5.85, 0.9, 1.0, 5.95, 1.9, 2.2, C['wood_d'], oid)
        aabox(m, 5.83, 1.0, 1.1, 5.85, 1.8, 2.1, (0.55, 0.65, 0.75), oid, flags=1)  # mirror
        aabox(m, 5.5, 0.9, 1.9, 5.7, 1.0, 2.1, C['paper'], oid)
    r.furniture(5.4, 0.8, 6.0, 2.4, dresser)
    def wdesk(m, oid):
        table(1.0, 0.0, 2.6, 0.7, 0.78)(m, oid)
        aabox(m, 1.3, 0.78, 0.2, 1.7, 0.8, 0.5, C['paper'], oid)
        candle(m, 2.3, 0.78, 0.35, oid)
        aabox(m, 1.6, 0, 0.75, 2.0, 0.45, 1.15, C['wood_l'], oid)
    r.furniture(1.0, 0.0, 2.6, 1.15, wdesk)
    aabox(m, 5.95, 1.0, 3.0, 6.0, 2.6, 4.2, (0.30, 0.40, 0.65), 4, flags=1)          # window
    r.lights = [((2.3, 1.2, 0.5), (1.1, 0.75, 0.40), 4.5, 1),
                ((5.6, 2.0, 3.6), (0.30, 0.38, 0.65), 4.0, 0)]
    r.ambient = (0.07, 0.08, 0.11)
    t_d = r.add_trigger(kind=DOOR, room=GALLERY, x=7.35, z=3.0, a=ang(270), lock=0)
    t_nk = r.add_trigger(kind=ITEM, item=11, text=text('get_nurs', 'A LITTLE BRASS KEY WITH A BLUE BOW, IN A DISH ON THE DRESSER. THE TAG SAYS: NURSERY. FOR WHEN SHE COMES BACK.'))
    t_am = r.add_trigger(kind=ITEM, item=13, text=text('get_ammo3', 'UNDER THE PILLOW, A HANDFUL OF CARTRIDGES. SIX ROUNDS. EDMUND SLEPT ARMED.'))
    t_lt = r.add_trigger(kind=EXAMINE, text=text('letter', 'A LETTER IN EDMUND\'S HAND: IRIS, IF YOU ARE READING THIS I HAVE GONE UP TO STOP IT MYSELF. THE LAMPS OPEN THE WAY. MOON, SEA, CROWN. DO NOT FOLLOW ME.'))
    t_mr = r.add_trigger(kind=EXAMINE, text=text('mirror', 'YOUR REFLECTION LOOKS TIRED AND FRIGHTENED. FOR A MOMENT SOMETHING TALL STANDS BEHIND IT.'))
    r.trig_cells(t_d, cells(0, 5, 0, 6))
    r.trig_cells(t_lt, cells(2, 2, 4, 2))
    r.trig_cells(t_nk, cells(9, 2, 9, 4))
    r.trig_cells(t_mr, cells(9, 1, 9, 1))
    r.trig_cells(t_am, cells(6, 9, 6, 10))
    r.items = [dict(item=11, x=5.6, z=2.0, y=0.95), dict(item=13, x=4.4, z=5.4, y=0.8)]
    r.monster = dict(x=2.0, z=4.4, a=ang(90), hp=3, kind=1, speed=105)
    r.views = [dict(target=(3.0, 0.8, 3.0), yaw=210, pitch=38, dist=8.6, fov=50)]
    r.start = (0.65, 3.0, ang(90))
    rooms.append(r)

    # ======================= NURSERY =======================
    r = Room('NURSERY', 12, 12, (0.45, 0.55, 0.70), (0.45, 0.32, 0.18))
    r.wall('E', [(2.5, 3.5, 2.3)])
    r.wall('N', []); r.wall('S', []); r.wall('W', [])
    m = r.mesh
    aabox(m, 1.5, 0, 1.5, 4.5, 0.012, 4.5, (0.60, 0.40, 0.50), 4)
    def crib(m, oid):
        aabox(m, 0.4, 0.35, 4.6, 1.6, 0.45, 5.6, C['white'], oid)
        aabox(m, 0.45, 0.45, 4.65, 1.55, 0.55, 5.55, (0.85, 0.75, 0.80), oid)
        for k in range(7):
            x = 0.4 + k * 0.19
            aabox(m, x, 0, 4.6, x + 0.04, 1.0, 4.64, C['white'], oid)
            aabox(m, x, 0, 5.56, x + 0.04, 1.0, 5.6, C['white'], oid)
        aabox(m, 0.4, 0.98, 4.6, 1.6, 1.04, 4.66, C['white'], oid)
        aabox(m, 0.4, 0.98, 5.54, 1.6, 1.04, 5.6, C['white'], oid)
    r.furniture(0.4, 4.6, 1.6, 5.6, crib)
    def horse(m, oid):
        aabox(m, 3.0, 0, 4.6, 3.1, 0.15, 5.6, C['wood_d'], oid)
        aabox(m, 3.5, 0, 4.6, 3.6, 0.15, 5.6, C['wood_d'], oid)
        aabox(m, 3.1, 0.35, 4.8, 3.5, 0.7, 5.4, (0.90, 0.88, 0.82), oid)
        aabox(m, 3.15, 0.6, 5.3, 3.45, 1.05, 5.55, (0.90, 0.88, 0.82), oid)
        aabox(m, 3.2, 0.85, 5.5, 3.4, 1.0, 5.75, (0.90, 0.88, 0.82), oid)
        aabox(m, 3.22, 0.7, 5.25, 3.38, 1.1, 5.32, (0.60, 0.20, 0.10), oid)   # mane
        for (x, z) in ((3.1, 4.8), (3.4, 4.8), (3.1, 5.3), (3.4, 5.3)):
            aabox(m, x, 0.12, z, x + 0.08, 0.38, z + 0.08, (0.90, 0.88, 0.82), oid)
    r.furniture(3.0, 4.6, 3.6, 5.75, horse)
    def mbtable(m, oid):
        table(4.3, 1.4, 5.1, 2.2, 0.6, col=C['white'])(m, oid)
        aabox(m, 4.5, 0.6, 1.6, 4.9, 0.8, 1.95, (0.55, 0.30, 0.45), oid)
        aabox(m, 4.48, 0.8, 1.58, 4.92, 0.83, 1.97, C['brass'], oid)
    r.furniture(4.3, 1.4, 5.1, 2.2, mbtable)
    for (x, z, c) in ((2.2, 2.0, (0.8, 0.2, 0.2)), (2.4, 2.1, (0.2, 0.5, 0.8)), (2.3, 2.3, (0.9, 0.8, 0.2)), (2.32, 2.1, (0.3, 0.7, 0.3))):
        aabox(m, x, 0 if c[0] != 0.3 else 0.15, z, x + 0.15, 0.15 if c[0] != 0.3 else 0.3, z + 0.15, c, 4)
    def shelf(m, oid):
        aabox(m, 0.0, 0, 1.0, 0.4, 1.6, 2.6, C['white'], oid)
        for k in range(4):
            aabox(m, 0.4, 0.4 + k * 0.35, 1.2 + k * 0.3, 0.42, 0.6 + k * 0.35, 1.4 + k * 0.3, [C['book1'], C['book3'], (0.9, 0.7, 0.8), C['book2']][k], oid)
    r.furniture(0.0, 1.0, 0.4, 2.6, shelf)
    r.lights = [((3.0, 2.8, 3.0), (0.60, 0.65, 0.90), 6.0, 1),
                ((4.7, 0.9, 1.8), (0.70, 0.45, 0.35), 2.5, 0)]
    r.ambient = (0.12, 0.12, 0.16)
    t_d = r.add_trigger(kind=DOOR, room=GALLERY, x=0.65, z=3.0, a=ang(90), lock=0)
    t_mb = r.add_trigger(kind=EXAMINE, text=text('musicbox', 'A MUSIC BOX. A CARD INSIDE THE LID, IN A CHILD\'S HAND: FIRST THE MOON THAT WATCHES, THEN THE SEA THAT TAKES, LAST THE CROWN THAT KEEPS THE HOUSE.'))
    t_cb = r.add_trigger(kind=EXAMINE, text=text('crib', 'THE CRIB IS MADE UP FRESH. THE BLANKET IS STILL WARM.'))
    t_b3 = r.add_trigger(kind=ITEM, item=14, text=text('get_brandy3', 'A FLASK OF BRANDY BEHIND THE ROCKING HORSE. SOMEONE HID IT FROM THE CHILDREN, LONG AGO.'))
    r.trig_cells(t_d, cells(11, 5, 11, 6))
    r.trig_cells(t_mb, cells(8, 2, 10, 2) + cells(8, 5, 10, 5))
    r.trig_cells(t_cb, cells(1, 8, 3, 8))
    r.trig_cells(t_b3, cells(5, 8, 7, 8))
    r.items = [dict(item=14, x=3.75, z=4.4, y=0.0)]
    r.views = [dict(target=(3.0, 0.8, 3.0), yaw=150, pitch=38, dist=8.6, fov=50)]
    r.start = (5.35, 3.0, ang(270))
    rooms.append(r)

    # ======================= ATTIC =======================
    r = Room('ATTIC', 14, 14, (0.26, 0.18, 0.10), (0.30, 0.20, 0.10))
    r.wall('S', [(3.0, 4.0, 1.6)])
    r.wall('N', []); r.wall('W', []); r.wall('E', [])
    m = r.mesh
    # rafters along the side walls only (beams across the room would hide it from the camera)
    for x in (0.05, 6.8):
        aabox(m, x, 2.4, 0.0, x + 0.15, 2.55, 7.0, C['wood_d'], 4)
        for k in range(4):
            z = 0.6 + k * 1.9
            aabox(m, x, 0, z, x + 0.15, 2.4, z + 0.15, C['wood_d'], 4)
    def trunks(m, oid):
        for (x, z, c) in ((0.3, 5.6, (0.35, 0.15, 0.08)), (1.2, 6.0, (0.18, 0.22, 0.30))):
            aabox(m, x, 0, z, x + 0.8, 0.55, z + 0.5, c, oid)
            aabox(m, x - 0.02, 0.5, z - 0.02, x + 0.82, 0.6, z + 0.52, C['brass'], oid)
    r.furniture(0.3, 5.6, 2.0, 6.5, trunks)
    def dummy(x, z):
        def b(m, oid):
            cylinder(m, T(x, 0, z), 0.03, 0.9, C['wood_d'], oid, n=5)
            cylinder(m, T(x, 0.9, z), 0.18, 0.7, (0.80, 0.75, 0.65), oid, n=8, r2=0.14)
            aabox(m, x - 0.05, 1.6, z - 0.05, x + 0.05, 1.7, z + 0.05, C['wood_d'], oid)
        return b
    r.furniture(4.8, 1.0, 5.2, 1.4, dummy(5.0, 1.2))
    r.furniture(5.6, 1.8, 6.0, 2.2, dummy(5.8, 2.0))
    def chair(m, oid):
        aabox(m, 3.1, 0, 5.6, 3.9, 0.45, 6.3, (0.30, 0.10, 0.25), oid)
        aabox(m, 3.1, 0.45, 6.2, 3.9, 1.2, 6.35, (0.30, 0.10, 0.25), oid)
        aabox(m, 3.7, 0.45, 5.75, 3.78, 0.5, 5.8, (0.10, 0.06, 0.04), oid)    # pipe
    r.furniture(3.1, 5.6, 3.9, 6.35, chair)
    def window(m, oid):
        aabox(m, 3.0, 1.2, 6.96, 4.0, 2.1, 7.0, (0.55, 0.65, 0.95), oid, flags=1)
    window(m, 4)
    r.lights = [((3.5, 1.8, 6.6), (0.55, 0.65, 1.0), 6.0, 1),
                ((3.5, 0.6, 0.4), (0.70, 0.45, 0.25), 3.0, 0)]
    r.ambient = (0.06, 0.06, 0.08)
    t_d = r.add_trigger(kind=DOOR, room=GALLERY, x=6.9, z=5.0, a=ang(180), lock=0)
    t_rg = r.add_trigger(kind=ITEM, item=12, text=text('get_ring', 'ON THE ARM OF THE CHAIR: EDMUND\'S SIGNET RING, WARM AS IF JUST TAKEN OFF. IT IS ALL THAT IS LEFT OF HIM.'))
    t_ch = r.add_trigger(kind=EXAMINE, text=text('chair', 'HIS CHAIR, FACING THE MOON. HIS PIPE IS STILL WARM.'))
    r.trig_cells(t_d, cells(6, 0, 7, 0))
    r.trig_cells(t_ch, cells(5, 10, 5, 12) + cells(8, 10, 8, 12))
    r.trig_cells(t_rg, cells(6, 10, 7, 10))
    r.items = [dict(item=12, x=3.5, z=5.95, y=0.5)]
    r.monster = dict(x=3.5, z=4.2, a=ang(180), hp=7, kind=3, speed=120)
    r.views = [dict(target=(3.5, 0.8, 3.4), yaw=14, pitch=38, dist=8.8, fov=50)]
    r.start = (3.5, 0.8, ang(0))
    rooms.append(r)

    # stock texts
    text('intro', 'NOVEMBER, 1924. A TELEGRAM BROUGHT YOU HERE: YOUR UNCLE EDMUND VALE HAS NOT BEEN SEEN FOR A MONTH. THE DOOR OF ASHGRAVE HOUSE WAS OPEN. NOW IT IS NOT.')
    text('intro2', 'THEY SAY THE HOUSE KEEPS A WARDEN BELOW, AND THE WARDEN KEEPS THE WAY OUT. FIND A WEAPON. FIND THE KEYS. DO NOT LET THE HOLLOW ONES CORNER YOU.')
    text('dead', 'THE DARK OF ASHGRAVE HOUSE CLOSES OVER YOU. ANOTHER NAME FOR THE CLOCK CASE.')
    text('win', 'THE GATE KEY TURNS. YOU STUMBLE OUT INTO THE GREY DAWN, AND BEHIND YOU THE HOUSE IS SILENT. YOU NEVER FIND EDMUND. BUT YOU LIVE.')
    text('win_true', 'THE GATE KEY TURNS. DAWN COMES UP GREY OVER THE MOOR. EDMUND\'S RING IS HEAVY IN YOUR HAND. YOU WILL BURY IT IN THE VILLAGE CHURCHYARD, UNDER HIS OWN NAME, WHERE NO HOUSE CAN KEEP HIM.')
    text('saved', 'YOU SIGN YOUR NAME BENEATH EDMUND S. THE INK DRIES AT ONCE. YOUR PROGRESS IS RECORDED.')
    text('nosave', 'YOU DECIDE NOT TO SIGN. NOT YET.')
    text('lamps_reset', 'ALL THREE LAMPS GUTTER AND DIE BACK TO THEIR FIRST SETTING. THE ORDER WAS WRONG.')
    text('reload', 'YOU LOAD THE CARTRIDGES INTO THE REVOLVER.')
    text('equip_gun', 'YOU READY THE REVOLVER. BUTTON 1 FIRES. MAKE EVERY SHOT COUNT.')
    text('equip_poker', 'YOU GRIP THE IRON POKER. BUTTON 1 SWINGS IT.')
    text('no_brandy', 'THE FLASK IS EMPTY.')
    text('drink', 'YOU DRINK THE BRANDY. WARMTH SPREADS THROUGH YOU.')
    text('nothing', 'NOTHING OF INTEREST.')
    return rooms
