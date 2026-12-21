/* ============================================================================
 *  ASHGRAVE HOUSE  -  an original fixed-camera survival-horror game for the
 *  Sega Master System. Backgrounds and actors are prerendered 3D (see tools/).
 * ==========================================================================*/
#include "SMSlib.h"
#include "assets.h"
#include "sound.h"

SMS_EMBED_SEGA_ROM_HEADER(9999, 0);
SMS_EMBED_SDSC_HEADER_AUTO_DATE(1, 0, "Claude", "Ashgrave House", "Prerendered survival horror");

/* ------------------------------------------------------------------ state */
#define ST_TITLE 0
#define ST_PLAY  1
#define ST_DEAD  2
#define ST_WIN   3
unsigned char game_state;
unsigned char room_id, view_id;
unsigned int inv;               /* bit n = owns item n (1 poker 3 brass 4 gate 5 revolver 7 green 8 bone) */
unsigned int taken;             /* bit n = item n removed from the house */
unsigned char brandy, ammo, weapon, kills, mo_speed;
static const unsigned int bit16[16] = {1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192,16384,32768};
static const unsigned char item_model[15] = {0,1,2,3,4,5,6,7,8,2,6,9,10,6,2};
#define HAS(it) (inv & bit16[it])
#define TAKEN(it) (taken & bit16[it])
unsigned int unlocked;          /* bit n = room n's locked door was opened */
unsigned char puzzle_ok, lamp_step;
signed char mon_hp[NUM_ROOMS];
unsigned char player_hp;
unsigned char invuln;
unsigned int  keys, pressed;
unsigned char frame_count;
unsigned char disp_on;
unsigned char texts_shown;      /* counter for tests */
unsigned char last_text;

#define MAX_HP 6

/* ------------------------------------------------------------------ view data in RAM */
int  proj[17 * 17 * 2];
unsigned char cell_scale[256];
unsigned char room_grid[256];
unsigned char room_zone[256];
unsigned char n_occ;
unsigned char occ_base[32], occ_bx0[32], occ_by0[32], occ_bx1[32], occ_by1[32];
unsigned int  occ_first[32], occ_count[32];
unsigned char occ_on[32];
#define MAX_OCC_CELLS 420
unsigned int  occ_pos[MAX_OCC_CELLS];
unsigned int  occ_val[MAX_OCC_CELLS];
unsigned char cam_yaw;

/* ------------------------------------------------------------------ actors */
#define A_IDLE 0
#define A_WALK 1
#define A_ATTACK 2
#define A_HURT 3
#define A_DEAD 4

typedef struct {
    unsigned int x, z;          /* 8.8 fixed, integer = 1/32 m */
    unsigned char a;            /* facing, 256 = full turn */
    unsigned char kind;         /* 0 Iris, 1 Hollow */
    unsigned char active;
    unsigned char state, timer;
    unsigned char anim, animt;
    signed char hp;
    int sx, sy;                 /* feet on screen */
    unsigned char scale;
    /* sprite-tile streaming (double buffered) */
    unsigned char buf;          /* buffer currently on screen */
    unsigned int shown, want, pending;
    unsigned char uppos;
    unsigned char visible;
    unsigned char psc, ssc;     /* scale of pending / shown frame */
} Actor;

Actor act[2];
#define PL (act[0])
#define MO (act[1])

static const unsigned char scale_w[3] = { 2, 3, 3 };     /* sprite columns */
static const unsigned char scale_h[3] = { 2, 3, 3 };     /* 8x16 rows */
static const unsigned char scale_tiles[3] = { 8, 18, 18 };
static const unsigned char scale_ppm[3] = { 15, 18, 22 };

#define ACT_TILE(i, b) (SPR_BASE + (i) * 36 + (b) * 18)
#define ITEM_TILE(k)   (436 + (k) * 4)

/* room items currently shown */
unsigned char ritem_n;
unsigned char ritem_id[3];
int ritem_sx[3], ritem_sy[3];

/* ------------------------------------------------------------------ palettes & fades */
unsigned char bgpal[16], sppal[16];

unsigned char dim(unsigned char c, unsigned char s) {
    unsigned char r = c & 3, g = (c >> 2) & 3, b = (c >> 4) & 3;
    r = r > s ? r - s : 0; g = g > s ? g - s : 0; b = b > s ? b - s : 0;
    return r | (g << 2) | (b << 4);
}
void set_pal_level(unsigned char s) {
    unsigned char i;
    for (i = 0; i < 16; i++) { SMS_setBGPaletteColor(i, dim(bgpal[i], s)); SMS_setSpritePaletteColor(i, dim(sppal[i], s)); }
}
void wait_frames(unsigned char n) {
    while (n--) { SMS_waitForVBlank(); sound_tick(); }
}
void fade_out(void) {
    unsigned char s;
    for (s = 1; s <= 3; s++) { SMS_waitForVBlank(); set_pal_level(s); sound_tick(); wait_frames(3); }
}
void fade_in(void) {
    signed char s;
    for (s = 2; s >= 0; s--) { SMS_waitForVBlank(); set_pal_level(s); sound_tick(); wait_frames(3); }
}
void flash_red(void) {
    unsigned char i;
    SMS_waitForVBlank();
    for (i = 0; i < 16; i++) SMS_setBGPaletteColor(i, (bgpal[i] | 3));
}
void display_off(void) { SMS_displayOff(); disp_on = 0; }
void display_on(void)  { SMS_displayOn(); disp_on = 1; }

void hide_sprites(void) {
    SMS_initSprites(); SMS_finalizeSprites(); SMS_waitForVBlank(); SMS_copySpritestoSAT();
}

/* ------------------------------------------------------------------ input */
static unsigned int prev_keys;
void read_input(void) {
    keys = SMS_getKeysStatus();
    pressed = keys & ~prev_keys;
    prev_keys = keys;
}
void wait_button(void) {
    for (;;) {
        SMS_waitForVBlank(); sound_tick(); read_input();
        if (pressed & (PORT_A_KEY_1 | PORT_A_KEY_2)) break;
    }
}

/* ------------------------------------------------------------------ math */
static const unsigned char atanq[33] = {
    0,1,3,4,5,6,8,9,10,11,12,13,15,16,17,18,19,20,21,22,23,23,24,25,26,27,27,28,29,29,30,31,32 };

unsigned char atan2_256(int dx, int dz) {
    unsigned int ax = dx < 0 ? -dx : dx, az = dz < 0 ? -dz : dz;
    unsigned char phi;
    if (ax == 0 && az == 0) return 0;
    if (ax <= az) phi = atanq[(ax * 32) / az];
    else phi = 64 - atanq[(az * 32) / ax];
    if (dx >= 0) return dz >= 0 ? phi : 128 - phi;
    return dz >= 0 ? (unsigned char)(0 - phi) : 128 + phi;
}
unsigned int dist_approx(int dx, int dz) {
    unsigned int ax = dx < 0 ? -dx : dx, az = dz < 0 ? -dz : dz;
    return ax > az ? ax + (az >> 1) : az + (ax >> 1);
}
signed char angdiff(unsigned char a, unsigned char b) { return (signed char)(a - b); }

/* ------------------------------------------------------------------ world queries */
unsigned char cell_at(unsigned char ux, unsigned char uz) {
    return room_grid[(uz & 0xF0) | (ux >> 4)];
}
unsigned char blocked_pt(int ux, int uz) {
    if (ux < 0 || uz < 0 || ux > 255 || uz > 255) return 1;
    return cell_at(ux, uz) & 0x80;
}
#define RAD 5
#define HI(v) ((unsigned char)((v) >> 8))
unsigned char blocked(unsigned int x, unsigned int z) {
    unsigned char bx = HI(x), bz = HI(z);
    int ux = bx, uz = bz;
    return blocked_pt(ux - RAD, uz - RAD) || blocked_pt(ux + RAD, uz - RAD) ||
           blocked_pt(ux - RAD, uz + RAD) || blocked_pt(ux + RAD, uz + RAD);
}

/* try to move an actor by (dx,dz) in 8.8 units with wall sliding */
int dbg_dx, dbg_dz; unsigned char dbg_b, dbg_t;
void move_actor(Actor *A, int dx, int dz) {
    unsigned int nx = A->x + dx, nz = A->z + dz;
    dbg_dx = dx; dbg_dz = dz; dbg_b = blocked(nx, nz);
    if (!blocked(nx, nz)) { A->x = nx; A->z = nz; return; }
    if (!blocked(nx, A->z)) { A->x = nx; return; }
    if (!blocked(A->x, nz)) { A->z = nz; return; }
}

void project(unsigned int x, unsigned int z, int *sx, int *sy, unsigned char *sc) {
    unsigned char ux = x >> 8, uz = z >> 8;
    unsigned char ci = ux >> 4, cj = uz >> 4, fx = ux & 15, fz = uz & 15;
    int *p00 = &proj[(cj * 17 + ci) * 2];
    int *p01 = p00 + 34;
    int ax, ay, bx, by;
    ax = p00[0] + (((p00[2] - p00[0]) * fx) >> 4);
    ay = p00[1] + (((p00[3] - p00[1]) * fx) >> 4);
    bx = p01[0] + (((p01[2] - p01[0]) * fx) >> 4);
    by = p01[1] + (((p01[3] - p01[1]) * fx) >> 4);
    *sx = ax + (((bx - ax) * fz) >> 4);
    *sy = ay + (((by - ay) * fz) >> 4);
    *sc = cell_scale[(cj << 4) | ci];
}

/* ------------------------------------------------------------------ view loading */
void load_view(unsigned char v) {
    const ViewDesc *vd = &views[v];
    const unsigned char *d;
    unsigned int i, k;
    display_off();
    SMS_mapROMBank(vd->tbank);
    SMS_loadTiles(vd->tiles, 0, vd->ntiles * 32);
    SMS_mapROMBank(vd->mbank);
    SMS_loadTileMap(0, 0, vd->map, 32 * 24 * 2);
    SMS_mapROMBank(vd->dbank);
    d = vd->data;
    for (i = 0; i < 17 * 17 * 2; i++) { proj[i] = d[0] | (d[1] << 8); d += 2; }
    for (i = 0; i < 256; i++) cell_scale[i] = *d++;
    n_occ = *d++;
    for (i = 0; i < n_occ; i++) {
        occ_base[i] = d[0];
        occ_first[i] = d[1] | (d[2] << 8);
        occ_count[i] = d[3] | (d[4] << 8);
        occ_bx0[i] = d[5]; occ_by0[i] = d[6]; occ_bx1[i] = d[7]; occ_by1[i] = d[8];
        occ_on[i] = 0;
        d += 9;
    }
    k = n_occ ? occ_first[n_occ - 1] + occ_count[n_occ - 1] : 0;
    if (k > MAX_OCC_CELLS) k = MAX_OCC_CELLS;
    for (i = 0; i < k; i++) { occ_pos[i] = d[0] | (d[1] << 8); d += 2; }
    /* base tilemap entries for the occluder cells */
    SMS_mapROMBank(vd->mbank);
    for (i = 0; i < k; i++) {
        const unsigned char *m = vd->map + occ_pos[i] * 2;
        occ_val[i] = m[0] | (m[1] << 8);
    }
    for (i = 0; i < 16; i++) bgpal[i] = vd->pal[i];
    cam_yaw = vd->yaw;
    view_id = v;
    act[0].shown = act[1].shown = 0xFFFF;
}

/* ------------------------------------------------------------------ text screens */
void clear_map(void) {
    unsigned int i;
    SMS_setNextTileatXY(0, 0);
    for (i = 0; i < 32 * 28; i++) SMS_setTile(0);
}
static unsigned char tx_x, tx_y;
void put_text(const char *s, unsigned char x0, unsigned char y0, unsigned char width) {
    /* word-wrapped print */
    unsigned char x = x0, y = y0;
    while (*s) {
        const char *w = s; unsigned char len = 0;
        while (w[len] && w[len] != ' ') len++;
        if (x != x0 && x + len > x0 + width) { x = x0; y++; }
        SMS_setNextTileatXY(x, y);
        while (len--) { SMS_setTile((unsigned char)(*s - 32)); s++; x++; }
        if (*s == ' ') { if (x != x0) { SMS_setTile(0); x++; } s++; }
    }
    tx_x = x; tx_y = y;
}
void put_str(const char *s, unsigned char x, unsigned char y) {
    SMS_setNextTileatXY(x, y);
    while (*s) { SMS_setTile((unsigned char)(*s - 32)); s++; }
}

static const unsigned char textpal[16] = { 0x00, 0x2F, 0x05, 0x15, 0,0,0,0,0,0,0,0,0,0,0,0 };

void text_mode(void) {
    unsigned char i;
    fade_out();
    hide_sprites();
    display_off();
    SMS_load1bppTiles(font1bpp, 0, 512, 0, 1);
    clear_map();
    for (i = 0; i < 16; i++) bgpal[i] = textpal[i];
}
static const unsigned char * const itemimg_src[8] = {
    itemimg_1, itemimg_2, itemimg_3, itemimg_4, itemimg_5, itemimg_6, itemimg_7, itemimg_8 };
static const unsigned char itemimg_bank[8] = {
    itemimg_1_bank, itemimg_2_bank, itemimg_3_bank, itemimg_4_bank,
    itemimg_5_bank, itemimg_6_bank, itemimg_7_bank, itemimg_8_bank };

/* it = item MODEL number 1..8 */
/* story text lives in a ROM bank: map it, then use the pointer */
const char *text_ptr(unsigned char t) {
    SMS_mapROMBank(textdata_bank);
    return (const char *)(textdata + (textdata[t * 2] | (textdata[t * 2 + 1] << 8)));
}

void show_item_image(unsigned char it) {
    unsigned char x, y;
    if (it < 1 || it > 8) return;
    SMS_mapROMBank(itemimg_bank[it - 1]);
    SMS_loadTiles(itemimg_src[it - 1], 64, 64 * 32);
    for (y = 0; y < 8; y++) {
        SMS_setNextTileatXY(12, 2 + y);
        for (x = 0; x < 8; x++) SMS_setTile((64 + y * 8 + x) | TILE_USE_SPRITE_PALETTE);
    }
}

/* show text (and optional item picture), wait for a button */
void text_screen(unsigned char txt, unsigned char item) {
    text_mode();
    if (item) {
        show_item_image(item);
        put_text(text_ptr(txt), 2, 12, 28);
    } else {
        put_text(text_ptr(txt), 2, 6, 28);
    }
    put_str("- PRESS A BUTTON -", 7, 21);
    last_text = txt; texts_shown++;
    display_on();
    fade_in();
    wait_frames(20);
    wait_button();
    fade_out();
}

/* ------------------------------------------------------------------ room entry */
void place_items(void);

void enter_view(void) {
    load_view(view_id);
    place_items();
}

void load_room(unsigned char r, unsigned int x, unsigned int z, unsigned char a) {
    const RoomDesc *rd = &rooms[r];
    unsigned int i;
    room_id = r;
    SMS_mapROMBank(rd->gzbank);
    for (i = 0; i < 256; i++) { room_grid[i] = rd->gz[i]; room_zone[i] = rd->gz[256 + i]; }
    PL.x = x << 8; PL.z = z << 8; PL.a = a; PL.state = A_IDLE; PL.anim = 0;
    MO.active = 0;
    if (mon_hp[r] > 0) {
        MO.active = 1; MO.kind = rd->mon.kind; MO.x = rd->mon.x << 8; MO.z = rd->mon.z << 8; MO.a = rd->mon.a;
        MO.hp = mon_hp[r]; mo_speed = rd->mon.speed; MO.state = A_IDLE; MO.timer = 90; MO.anim = 0;
    }
    view_id = rd->view0 + room_zone[((z >> 4) << 4) | (x >> 4)];
}

/* item sprites: load tiles for up to two untaken items */
void place_items(void) {
    const RoomDesc *rd = &rooms[room_id];
    const unsigned char *p = rd->items;
    ritem_n = 0;
    while (*p && ritem_n < 3) {
        unsigned char it = p[0];
        if (!TAKEN(it)) {
            int sx, sy; unsigned char sc;
            project((unsigned int)p[1] << 8, (unsigned int)p[2] << 8, &sx, &sy, &sc);
            sy -= (p[3] * scale_ppm[sc]) >> 5;
            ritem_id[ritem_n] = it; ritem_sx[ritem_n] = sx; ritem_sy[ritem_n] = sy;
            SMS_loadTiles(item_sprite_tiles + (item_model[it] - 1) * 128, ITEM_TILE(ritem_n), 128);
            ritem_n++;
        }
        p += 4;
    }
}

/* ------------------------------------------------------------------ sprite streaming */
unsigned int frame_id(Actor *A) {
    unsigned char d = ((unsigned char)(A->a - cam_yaw + 16)) >> 5;
    unsigned char nf = actor_nframes[A->kind];
    return kind_base[A->kind] + (A->scale * 8 + d) * nf + A->anim;
}

static unsigned char upload_budget;
void stream_actor(unsigned char i) {
    Actor *A = &act[i];
    unsigned char n, total, sc;
    unsigned int id;
    if (!A->active || A->want == A->shown) return;
    if (A->pending != A->want) { A->pending = A->want; A->uppos = 0; A->psc = A->scale; }
    id = A->pending;
    sc = A->psc;
    total = scale_tiles[sc];
    n = total - A->uppos;
    if (n > upload_budget) n = upload_budget;
    if (!n) return;
    SMS_mapROMBank(frame_bank[id]);
    SMS_loadTiles(frame_ptr[id] + A->uppos * 32, ACT_TILE(i, A->buf ^ 1) + A->uppos, n * 32);
    A->uppos += n; upload_budget -= n;
    if (A->uppos >= total) { A->buf ^= 1; A->shown = A->pending; A->ssc = A->psc; A->pending = 0xFFFF; }
}

void draw_actor(unsigned char i) {
    Actor *A = &act[i];
    unsigned char sc, cols, rows, r, c, tile;
    unsigned int id, mask;
    int x0, y0, x;
    if (!A->active || A->shown == 0xFFFF || !A->visible) return;
    if (A->state == A_DEAD && (frame_count & 2)) return;
    if (i == 0 && invuln && (frame_count & 4)) return;
    id = A->shown;
    sc = A->ssc;
    cols = scale_w[sc]; rows = scale_h[sc];
    mask = frame_mask[id];
    x0 = A->sx - cols * 4;
    y0 = A->sy - rows * 16 + 2;
    tile = (unsigned char)(ACT_TILE(i, A->buf) - 256);
    for (r = 0; r < rows; r++) {
        x = x0;
        for (c = 0; c < cols; c++) {
            if (mask & 1) SMS_addSpriteClipping(x, y0, tile);
            mask >>= 1; tile += 2; x += 8;
        }
        y0 += 16;
    }
}

/* ------------------------------------------------------------------ occlusion (BG priority) */
static unsigned char occ_cursor;
unsigned char clamp8(int v) { return v < 0 ? 0 : (v > 255 ? 255 : (unsigned char)v); }
void update_occluders(void) {
    /* toggle at most one occluder per frame (VRAM writes after VBlank) */
    unsigned char n, o, want, i, na = 0;
    unsigned char rx0[2], rx1[2], ry0[2], ry1[2];
    unsigned int k, end;
    for (i = 0; i < 2; i++) {
        Actor *A = &act[i];
        unsigned char w;
        if (!A->active || !A->visible) continue;
        w = scale_w[A->scale] * 4;
        rx0[na] = clamp8(A->sx - w); rx1[na] = clamp8(A->sx + w);
        ry0[na] = clamp8(A->sy - scale_h[A->scale] * 16); ry1[na] = clamp8(A->sy);
        na++;
    }
    for (n = 0; n < n_occ; n++) {
        o = occ_cursor++; if (occ_cursor >= n_occ) occ_cursor = 0;
        want = 0;
        for (i = 0; i < na; i++) {
            if (ry1[i] < occ_base[o] && rx1[i] > occ_bx0[o] && rx0[i] < occ_bx1[o] &&
                ry1[i] > occ_by0[o] && ry0[i] < occ_by1[o]) want = 1;
        }
        if (want != occ_on[o]) {
            occ_on[o] = want;
            end = occ_first[o] + occ_count[o];
            for (k = occ_first[o]; k < end; k++) {
                unsigned int p = occ_pos[k];
                SMS_setNextTileatLoc(p);
                SMS_setTile(want ? (occ_val[k] | TILE_PRIORITY) : occ_val[k]);
            }
            return;
        }
    }
}

/* ------------------------------------------------------------------ gameplay */
unsigned char pl_cell, pl_prev_cell;
unsigned char gun_flash;
unsigned int pl_safe_x, pl_safe_z;

void hurt_player(unsigned char from_a) {
    if (invuln || player_hp == 0) return;
    player_hp--;
    invuln = 60;
    sfx_play(SFX_HURT);
    flash_red();
    PL.state = A_HURT; PL.timer = 16;
    move_actor(&PL, sintab[from_a] >> 1 << 1, sintab[(unsigned char)(from_a + 64)] >> 1 << 1);
}


void monster_update(void) {
    int dx, dz; unsigned int d; unsigned char ta; signed char df;
    if (!MO.active) return;
    MO.animt++;
    if (MO.state == A_DEAD) {
        if (--MO.timer == 0) { MO.active = 0; mon_hp[room_id] = 0; kills++; music_play(SONG_HOUSE); }
        return;
    }
    dx = (int)HI(PL.x) - (int)HI(MO.x);
    dz = (int)HI(PL.z) - (int)HI(MO.z);
    d = dist_approx(dx, dz);
    switch (MO.state) {
    case A_IDLE:
        MO.anim = 0;
        if (MO.timer) MO.timer--;
        if (!MO.timer || d < 70) { MO.state = A_WALK; music_play(SONG_DANGER); }
        break;
    case A_WALK:
        ta = atan2_256(dx, dz);
        df = angdiff(ta, MO.a);
        if (df > 2) MO.a += 2; else if (df < -2) MO.a -= 2; else MO.a = ta;
        if (d < 22 && df > -24 && df < 24) { MO.state = A_ATTACK; MO.timer = 0; break; }
        if (df > -40 && df < 40) {
            move_actor(&MO, (sintab[MO.a] * mo_speed) >> 7, (sintab[(unsigned char)(MO.a + 64)] * mo_speed) >> 7);
            if ((MO.animt & 7) == 0) MO.anim = (MO.anim >= 4 || MO.anim < 1) ? 1 : MO.anim + 1;
        }
        break;
    case A_ATTACK:
        MO.timer++;
        if (MO.timer < 22) MO.anim = 5;
        else MO.anim = 6;
        if (MO.timer == 22) {
            if (d < 28 && angdiff(atan2_256(dx, dz), MO.a) > -32 && angdiff(atan2_256(dx, dz), MO.a) < 32) {
                hurt_player(MO.a);
                if (MO.kind >= 2 && player_hp) { invuln = 0; hurt_player(MO.a); }
            }
            sfx_play(SFX_SWING);
        }
        if (MO.timer > 44) { MO.state = A_WALK; MO.anim = 1; }
        break;
    case A_HURT:
        MO.anim = 0;
        if (--MO.timer == 0) MO.state = A_WALK;
        break;
    }
}

unsigned char front_trigger(void) {
    unsigned int fx = PL.x + (sintab[PL.a] * 16) * 2, fz = PL.z + (sintab[(unsigned char)(PL.a + 64)] * 16) * 2;
    unsigned char t;
    int ux, uz;
    ux = (int)(fx - PL.x) / 256 + HI(PL.x); uz = (int)(fz - PL.z) / 256 + HI(PL.z);
    t = cell_at(PL.x >> 8, PL.z >> 8) & 0x7F;
    if (t) return t;
    if (ux < 0 || uz < 0 || ux > 255 || uz > 255) return 0;
    return cell_at(ux, uz) & 0x7F;
}

void refresh_after_text(void) {
    enter_view();
    display_on();
    fade_in();
}

void save_game(void);
unsigned char text_choice(unsigned char txt);
void do_trigger_action(unsigned char t) {
    const unsigned char *tr = rooms[room_id].trig + (t - 1) * 8;
    if (tr[0] == 2) {               /* item */
        unsigned char it = tr[1];
        if (TAKEN(it)) return;
        taken |= bit16[it];
        if (it == 2 || it == 9 || it == 14) brandy++;
        else if (it == 6 || it == 10 || it == 13) ammo += 6;
        else {
            inv |= bit16[it];
            if (it == 5) { ammo += 3; if (weapon == 0) weapon = 5; }
            if (it == 1 && weapon == 0) weapon = 1;
        }
        sfx_play(SFX_PICKUP);
        text_screen(tr[6], item_model[it]);
        refresh_after_text();
    } else if (tr[0] == 3) {        /* examine */
        text_screen(tr[6], 0);
        refresh_after_text();
    } else if (tr[0] == 4) {        /* guest book: save */
        if (text_choice(tr[6]) == 1) { save_game(); text_screen(TXT_SAVED, 0); }
        else text_screen(TXT_NOSAVE, 0);
        refresh_after_text();
    } else if (tr[0] == 5) {        /* gallery lamps: moon, sea, crown */
        static const unsigned char lamp_order[3] = { 1, 2, 0 };
        unsigned char n = tr[1];
        sfx_play(SFX_CLICK);
        text_screen(tr[6], 0);
        if (!puzzle_ok) {
            if (n == lamp_order[lamp_step]) lamp_step++;
            else {
                lamp_step = (n == lamp_order[0]) ? 1 : 0;
                if (!lamp_step) text_screen(TXT_LAMPS_RESET, 0);
            }
            if (lamp_step == 3) {
                puzzle_ok = 1; unlocked |= bit16[room_id];
                sfx_play(SFX_DOOR);
                text_screen(TXT_UNLOCK_ATTIC, 0);
            }
        }
        refresh_after_text();
    }
}

unsigned char shots_fired, hits_landed;
void attack_check(unsigned char range, signed char cone, unsigned char dmg) {
    int dx, dz; unsigned int d; signed char df;
    if (!MO.active || MO.state == A_DEAD) return;
    dx = (int)HI(MO.x) - (int)HI(PL.x);
    dz = (int)HI(MO.z) - (int)HI(PL.z);
    d = dist_approx(dx, dz);
    df = angdiff(atan2_256(dx, dz), PL.a);
    if (d < range && df > -cone && df < cone) {
        sfx_play(SFX_HIT);
        hits_landed++;
        MO.hp -= dmg;
        mon_hp[room_id] = MO.hp;
        move_actor(&MO, sintab[PL.a] * 3, sintab[(unsigned char)(PL.a + 64)] * 3);
        if (MO.hp <= 0) { MO.state = A_DEAD; MO.timer = 60; MO.anim = 0; }
        else { MO.state = A_HURT; MO.timer = 24; }
    }
}

/* returns 1 if the room changed or the game ended */
unsigned char door_trigger(unsigned char t) {
    const unsigned char *tr = rooms[room_id].trig + (t - 1) * 8;
    unsigned char lock = tr[5];
    if (lock && (lock == 15 ? !puzzle_ok : !HAS(lock))) {
        text_screen(tr[6], 0);
        PL.x = pl_safe_x; PL.z = pl_safe_z; PL.a += 128;
        refresh_after_text();
        return 0;
    }
    if (tr[1] == 0xFF) { game_state = ST_WIN; return 1; }
    if (lock && !(unlocked & bit16[room_id]) && tr[7] != 0xFF) {
        unlocked |= bit16[room_id];
        text_screen(tr[7], 0);
    } else {
        fade_out();
    }
    sfx_play(SFX_DOOR);
    if (MO.active) mon_hp[room_id] = MO.hp;
    load_room(tr[1], tr[2], tr[3], tr[4]);
    if (!MO.active) music_play(SONG_HOUSE);
    hide_sprites();
    enter_view();
    display_on();
    fade_in();
    return 1;
}

void put_num(unsigned char v, unsigned char x, unsigned char y) {
    SMS_setNextTileatXY(x, y);
    if (v >= 10) SMS_setTile((unsigned char)('0' - 32 + v / 10));
    SMS_setTile((unsigned char)('0' - 32 + v % 10));
}

static const char * const item_nm[13] = { "", "IRON POKER", "BRANDY FLASK", "BRASS KEY", "GATE KEY",
    "REVOLVER", "", "GREENHOUSE KEY", "BONE KEY", "", "", "NURSERY KEY", "SIGNET RING" };
static const unsigned char item_txt[13] = { 0, TXT_GET_POKER, 0, TXT_GET_BRASS, TXT_GET_GATE,
    TXT_GET_GUN, 0, TXT_GET_GREEN, TXT_GET_BONE, 0, 0, TXT_GET_NURS, TXT_GET_RING };
static const unsigned char inv_order[9] = { 1, 5, 2, 3, 7, 8, 11, 4, 12 };

void inventory_screen(void) {
    unsigned char sel = 0, n, i, it, list[9], hpx, y;
    for (;;) {
        text_mode();
        put_str("INVENTORY", 11, 1);
        put_str("HEALTH", 3, 4);
        for (hpx = 0; hpx < MAX_HP; hpx++) put_str(hpx < player_hp ? "#" : "-", 11 + hpx * 2, 4);
        put_str("ROUNDS", 3, 6); put_num(ammo, 11, 6);
        n = 0;
        for (i = 0; i < 9; i++) {
            it = inv_order[i];
            if (it == 2 ? brandy == 0 : !HAS(it)) continue;
            y = 8 + n * 2;
            put_str(item_nm[it], 7, y);
            if (it == 2) { put_str("X", 21, y); put_num(brandy, 23, y); }
            if (it == weapon) put_str("(HELD)", 21, y);
            list[n++] = it;
        }
        if (!n) put_str("(NOTHING)", 7, 8);
        put_str("1: USE   2: BACK", 8, 23);
        if (sel >= n) sel = 0;
        display_on();
        fade_in();
        for (;;) {
            for (i = 0; i < n; i++) put_str(i == sel ? ">" : " ", 5, 8 + i * 2);
            SMS_waitForVBlank(); sound_tick(); read_input();
            if ((pressed & PORT_A_KEY_DOWN) && n) sel = (sel + 1) % n;
            if ((pressed & PORT_A_KEY_UP) && n) sel = (sel + n - 1) % n;
            if (pressed & PORT_A_KEY_2) { fade_out(); refresh_after_text(); return; }
            if ((pressed & PORT_A_KEY_1) && n) {
                it = list[sel];
                if (it == 2) {
                    brandy--; player_hp = MAX_HP;
                    sfx_play(SFX_PICKUP);
                    text_screen(TXT_DRINK, 0);
                } else if (it == 1 || it == 5) {
                    weapon = it;
                    text_screen(it == 1 ? TXT_EQUIP_POKER : TXT_EQUIP_GUN, it);
                } else {
                    text_screen(item_txt[it], item_model[it]);
                }
                break;   /* redraw inventory */
            }
        }
    }
}

void player_update(void) {
    unsigned char moving = 0;
    if (invuln) invuln--;
    PL.animt++;
    pl_safe_x = PL.x; pl_safe_z = PL.z;
    switch (PL.state) {
    case A_IDLE: case A_WALK:
        if (keys & PORT_A_KEY_LEFT)  PL.a += 3;
        if (keys & PORT_A_KEY_RIGHT) PL.a -= 3;
        if (keys & PORT_A_KEY_UP) {
            move_actor(&PL, (sintab[PL.a] * 150) >> 7, (sintab[(unsigned char)(PL.a + 64)] * 150) >> 7);
            moving = 1;
        } else if (keys & PORT_A_KEY_DOWN) {
            move_actor(&PL, -((sintab[PL.a] * 70) >> 7), -((sintab[(unsigned char)(PL.a + 64)] * 70) >> 7));
            moving = 1;
        }
        if (moving || (keys & (PORT_A_KEY_LEFT | PORT_A_KEY_RIGHT))) {
            PL.state = A_WALK;
            if ((PL.animt & 7) == 0) PL.anim = (PL.anim >= 4 || PL.anim < 1) ? 1 : PL.anim + 1;
        } else { PL.state = A_IDLE; PL.anim = 0; }
        if (pressed & PORT_A_KEY_1) {
            unsigned char t = front_trigger();
            dbg_t = t;
            const unsigned char *tr = t ? rooms[room_id].trig + (t - 1) * 8 : 0;
            if (tr && tr[0] >= 2 && !(tr[0] == 2 && TAKEN(tr[1]))) {
                do_trigger_action(t);
            } else if (weapon == 1) {
                PL.state = A_ATTACK; PL.timer = 0; sfx_play(SFX_SWING);
            } else if (weapon == 5) {
                PL.state = A_ATTACK; PL.timer = 100;   /* timers >= 100: revolver */
            }
        }
        break;
    case A_ATTACK:
        PL.timer++;
        if (PL.timer >= 100) {               /* revolver: aim, fire, recover */
            PL.anim = PL.timer < 112 ? 7 : (PL.timer < 120 ? 8 : 7);
            if (PL.timer == 112) {
                if (ammo) {
                    ammo--; shots_fired++;
                    sfx_play(SFX_GUN);
                    gun_flash = 2;
                    attack_check(150, 14, 2);
                } else sfx_play(SFX_CLICK);
            }
            if (PL.timer > 134) { PL.state = A_IDLE; PL.anim = 0; }
        } else {
            PL.anim = PL.timer < 10 ? 5 : 6;
            if (PL.timer == 10) attack_check(34, 40, 1);
            if (PL.timer > 26) { PL.state = A_IDLE; PL.anim = 0; }
        }
        break;
    case A_HURT:
        PL.anim = 0;
        if (--PL.timer == 0) PL.state = A_IDLE;
        break;
    }
}

void update_actor_screen(Actor *A) {
    unsigned char sc;
    if (!A->active) return;
    project(A->x, A->z, &A->sx, &A->sy, &sc);
    A->scale = sc;
    A->visible = 1;
    A->want = frame_id(A);
}

/* ------------------------------------------------------------------ main loop pieces */
void play_loop(void) {
    unsigned char c, z, i, first;
    for (;;) {
        read_input();
        frame_count++;
        player_update();
        monster_update();
        if (player_hp == 0) { game_state = ST_DEAD; return; }

        /* triggers on entering a new cell */
        c = ((PL.z >> 8) & 0xF0) | ((PL.x >> 8) >> 4);
        if (c != pl_cell) {
            unsigned char t = room_grid[c] & 0x7F;
            pl_prev_cell = pl_cell; pl_cell = c;
            if (t && rooms[room_id].trig[(t - 1) * 8] == 1) {
                if (door_trigger(t)) {
                    if (game_state != ST_PLAY) return;
                    pl_cell = ((PL.z >> 8) & 0xF0) | ((PL.x >> 8) >> 4);
                    continue;
                }
            }
        }
        /* camera zone */
        z = rooms[room_id].view0 + room_zone[pl_cell];
        if (z != view_id) {
            hide_sprites();
            view_id = z;
            enter_view();
            set_pal_level(0);
            display_on();
        }
        if (pressed & PORT_A_KEY_2) { inventory_screen(); continue; }

        update_actor_screen(&PL);
        update_actor_screen(&MO);

        SMS_initSprites();
        /* nearer actor first = drawn on top */
        first = (MO.active && MO.sy > PL.sy) ? 1 : 0;
        draw_actor(first); draw_actor(first ^ 1);
        for (i = 0; i < ritem_n; i++) {
            if (TAKEN(ritem_id[i])) continue;
            SMS_addSpriteClipping(ritem_sx[i] - 8, ritem_sy[i] - 12, ITEM_TILE(i) - 256);
            SMS_addSpriteClipping(ritem_sx[i], ritem_sy[i] - 12, ITEM_TILE(i) - 256 + 2);
        }
        SMS_finalizeSprites();
        SMS_waitForVBlank();
        SMS_copySpritestoSAT();
        if (gun_flash) {
            if (--gun_flash) { unsigned char q; for (q = 0; q < 16; q++) SMS_setBGPaletteColor(q, bgpal[q] | 0x15); }
            else set_pal_level(0);
        }
        update_occluders();
        upload_budget = 10;
        stream_actor(0); stream_actor(1);
        sound_tick();
    }
}

/* ---------------------------------------------------------------- battery save */
#define SAVE_LEN 40
unsigned char save_buf[SAVE_LEN];
unsigned char has_save;
static const unsigned char save_magic[4] = { 'A', 'S', 'H', '2' };

void pack_save(void) {
    unsigned char *p = save_buf, i, sum = 0;
    for (i = 0; i < 4; i++) *p++ = save_magic[i];
    *p++ = room_id;
    *p++ = HI(PL.x); *p++ = HI(PL.z); *p++ = PL.a;
    *p++ = inv & 0xFF; *p++ = inv >> 8;
    *p++ = taken & 0xFF; *p++ = taken >> 8;
    *p++ = unlocked & 0xFF; *p++ = unlocked >> 8;
    for (i = 0; i < NUM_ROOMS; i++) *p++ = (unsigned char)mon_hp[i];
    *p++ = player_hp; *p++ = brandy; *p++ = ammo; *p++ = weapon;
    *p++ = kills; *p++ = shots_fired; *p++ = hits_landed; *p++ = puzzle_ok;
    for (i = 0; i < SAVE_LEN - 1; i++) sum += save_buf[i] ^ i;
    save_buf[SAVE_LEN - 1] = sum;
}
void save_game(void) {
    unsigned char i;
    pack_save();
    SMS_enableSRAM();
    for (i = 0; i < SAVE_LEN; i++) SMS_SRAM[i] = save_buf[i];
    SMS_disableSRAM();
    has_save = 1;
}
unsigned char check_save(void) {
    unsigned char i, sum = 0;
    SMS_enableSRAM();
    for (i = 0; i < SAVE_LEN; i++) save_buf[i] = SMS_SRAM[i];
    SMS_disableSRAM();
    for (i = 0; i < 4; i++) if (save_buf[i] != save_magic[i]) return 0;
    for (i = 0; i < SAVE_LEN - 1; i++) sum += save_buf[i] ^ i;
    return sum == save_buf[SAVE_LEN - 1];
}
void load_saved(void) {          /* save_buf already holds a verified save */
    const unsigned char *p = save_buf + 4;
    unsigned char r, x, z, a, i;
    r = *p++; x = *p++; z = *p++; a = *p++;
    inv = p[0] | (p[1] << 8); p += 2;
    taken = p[0] | (p[1] << 8); p += 2;
    unlocked = p[0] | (p[1] << 8); p += 2;
    for (i = 0; i < NUM_ROOMS; i++) mon_hp[i] = (signed char)*p++;
    player_hp = *p++; brandy = *p++; ammo = *p++; weapon = *p++;
    kills = *p++; shots_fired = *p++; hits_landed = *p++; puzzle_ok = *p++;
    load_room(r, x, z, a);
    pl_cell = 0xFF;
}

/* text with a 1/2 choice; returns 1 or 2 */
unsigned char text_choice(unsigned char txt) {
    text_mode();
    put_text(text_ptr(txt), 2, 6, 28);
    put_str("1: SIGN     2: LEAVE IT", 4, 20);
    last_text = txt; texts_shown++;
    display_on(); fade_in(); wait_frames(20);
    for (;;) {
        SMS_waitForVBlank(); sound_tick(); read_input();
        if (pressed & PORT_A_KEY_1) { fade_out(); return 1; }
        if (pressed & PORT_A_KEY_2) { fade_out(); return 2; }
    }
}

unsigned char title_choice;
void title_screen(void) {
    unsigned char i;
    game_state = ST_TITLE;
    hide_sprites();
    display_off();
    SMS_mapROMBank(title_tiles_bank);
    SMS_loadTiles(title_tiles, 0, title_ntiles * 32);
    SMS_mapROMBank(title_map_bank);
    SMS_loadTileMap(0, 0, title_map, 32 * 24 * 2);
    for (i = 0; i < 16; i++) bgpal[i] = title_pal[i];
    set_pal_level(3);
    display_on();
    music_play(SONG_TITLE);
    fade_in();
    has_save = check_save();
    for (;;) {
        SMS_waitForVBlank(); sound_tick(); read_input();
        if (pressed & PORT_A_KEY_1) { title_choice = 1; break; }
        if ((pressed & PORT_A_KEY_2) && has_save) { title_choice = 2; break; }
    }
    fade_out();
}

void new_game(void) {
    unsigned char r;
    inv = 0; taken = 0; unlocked = 0; player_hp = MAX_HP; invuln = 0; puzzle_ok = 0; lamp_step = 0;
    brandy = 0; ammo = 0; weapon = 0; kills = 0; shots_fired = 0; hits_landed = 0;
    for (r = 0; r < NUM_ROOMS; r++) mon_hp[r] = rooms[r].mon.hp;
    act[0].kind = 0; act[0].active = 1; act[0].buf = 0; act[0].shown = act[0].pending = 0xFFFF;
    act[1].kind = 1; act[1].buf = 0; act[1].shown = act[1].pending = 0xFFFF;
    load_room(0, rooms[0].sx, rooms[0].sz, 0);
    pl_cell = 0xFF;
}

void main(void) {
    unsigned char i;
    SMS_setSpriteMode(SPRITEMODE_TALL);
    SMS_useFirstHalfTilesforSprites(0);
    SMS_setClippingWindow(0, 0, 255, 191);
    SMS_setBackdropColor(0);
    for (i = 0; i < 16; i++) sppal[i] = spr_palette[i];
    sound_init();
    for (;;) {
        title_screen();
        new_game();
        if (title_choice == 2) {
            check_save();
            load_saved();
        } else {
            text_screen(TXT_INTRO, 0);
            text_screen(TXT_INTRO2, 0);
        }
        music_play(SONG_HOUSE);
        game_state = ST_PLAY;
        enter_view();
        display_on();
        fade_in();
        play_loop();
        if (game_state == ST_DEAD) {
            music_stop();
            text_screen(TXT_DEAD, 0);
        } else if (game_state == ST_WIN) {
            music_play(SONG_TITLE);
            text_screen(HAS(12) ? TXT_WIN_TRUE : TXT_WIN, 0);
            text_mode();
            put_str("ASHGRAVE HOUSE", 9, 3);
            put_str(HAS(12) ? "ENDING: LAID TO REST" : "ENDING: SURVIVOR", 4, 6);
            put_str("HOLLOW ONES LAID TO REST", 4, 9); put_num(kills, 6, 11); put_str("OF", 9, 11); put_num(NUM_MONSTERS, 12, 11);
            put_str("SHOTS FIRED", 4, 14); put_num(shots_fired, 6, 16);
            put_str("BLOWS THAT LANDED", 4, 19); put_num(hits_landed, 6, 21);
            display_on(); fade_in(); wait_frames(30); wait_button(); fade_out();
        }
    }
}
