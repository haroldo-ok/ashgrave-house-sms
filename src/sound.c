/* sound.c - tiny PSG music + SFX driver for ASHGRAVE HOUSE (original tunes) */
#include "sound.h"

__sfr __at 0x7F psg_port;
#include "notes.inc"

#define REST 0xFF
#define END  0xFE
/* note numbers are MIDI - 36 */
#define N(m) ((m) - 36)

/* --- title theme: a slow A-minor lament --- */
static const unsigned char title_mel[] = {
    N(69),24, N(72),24, N(71),24, N(64),48, REST,24,
    N(69),24, N(74),24, N(72),24, N(71),48, N(68),24, N(69),72, REST,48,
    N(76),24, N(74),24, N(72),24, N(71),24, N(72),48, N(69),48,
    N(65),24, N(64),24, N(62),24, N(64),72, REST,72, END };
static const unsigned char title_bass[] = {
    N(57),96, N(53),96, N(50),96, N(52),96,
    N(57),96, N(53),96, N(52),96, N(45),96, END };
/* --- house ambience: sparse and uneasy --- */
static const unsigned char amb_mel[] = {
    N(76),30, REST,90, N(77),30, REST,150, N(71),40, REST,120,
    N(72),20, N(75),20, REST,200, N(64),60, REST,140, END };
static const unsigned char amb_bass[] = {
    N(45),240, N(44),240, N(45),240, N(41),240, END };
/* --- danger: a pulsing figure when a Hollow is near --- */
static const unsigned char dng_mel[] = {
    N(69),8, REST,8, N(70),8, REST,8, N(69),8, REST,8, N(75),8, REST,24, END };
static const unsigned char dng_bass[] = {
    N(45),16, N(46),16, N(45),16, N(46),16, END };

static const unsigned char * const songs[3][2] = {
    { title_mel, title_bass }, { amb_mel, amb_bass }, { dng_mel, dng_bass } };
static const unsigned char song_vol[3][2] = { {4, 6}, {8, 7}, {6, 5} };

static const unsigned char *mp[2], *mstart[2];
static unsigned char mt[2], mvol[2], mcur[2];
unsigned char cur_song = 0xFF;

static unsigned char sfx_kind, sfx_t;

static void tone(unsigned char ch, unsigned int per) {
    psg_port = 0x80 | (ch << 5) | (per & 0x0F);
    psg_port = (per >> 4) & 0x3F;
}
static void vol(unsigned char ch, unsigned char att) {
    psg_port = 0x90 | (ch << 5) | (att & 0x0F);
}

void sound_init(void) {
    unsigned char c;
    for (c = 0; c < 4; c++) vol(c, 15);
    cur_song = 0xFF; sfx_t = 0;
}

void music_play(unsigned char song) {
    unsigned char k;
    if (song == cur_song) return;
    cur_song = song;
    for (k = 0; k < 2; k++) {
        mp[k] = mstart[k] = songs[song][k];
        mt[k] = 1; mvol[k] = song_vol[song][k];
    }
}

void music_stop(void) {
    cur_song = 0xFF; vol(0, 15); vol(2, 15);
}

void sfx_play(unsigned char k) { sfx_kind = k; sfx_t = 0; if (k) sfx_t = 1; }

static const unsigned char chan_of[2] = { 0, 2 };

void sound_tick(void) {
    unsigned char k, n;
    if (cur_song != 0xFF) {
        for (k = 0; k < 2; k++) {
            if (--mt[k] == 0) {
                n = *mp[k]++;
                if (n == END) { mp[k] = mstart[k]; n = *mp[k]++; }
                mt[k] = *mp[k]++;
                if (n == REST) vol(chan_of[k], 15);
                else { tone(chan_of[k], note_period[n]); vol(chan_of[k], mvol[k]); }
                mcur[k] = n;
            } else if (mcur[k] != REST && (mt[k] & 7) == 0 && k == 0 && cur_song != 2) {
                /* slow decay on the melody */
                if (mvol[k] < 14) vol(0, mvol[k] + ((mcur[k] ^ mt[k]) & 3));
            }
        }
    }
    /* sfx */
    if (sfx_t) {
        unsigned char t = sfx_t++;
        switch (sfx_kind) {
        case SFX_HIT:      /* noise burst */
            if (t == 1) psg_port = 0xE0 | 0x04 | 0x02;
            vol(3, t >> 1);
            if (t > 24) { vol(3, 15); sfx_t = 0; }
            break;
        case SFX_HURT:     /* falling tone */
            tone(1, 200 + t * 18); vol(1, t >> 2);
            if (t > 40) { vol(1, 15); sfx_t = 0; }
            break;
        case SFX_PICKUP:   /* rising arpeggio */
            tone(1, note_period[N(72) + ((t >> 2) & 3) * 4 + (t >> 4) * 12 > 59 ? 59 : N(72) + ((t >> 2) & 3) * 4 + (t >> 4) * 12]);
            vol(1, 3 + (t >> 3));
            if (t > 32) { vol(1, 15); sfx_t = 0; }
            break;
        case SFX_DOOR:     /* low creak */
            if (t == 1) psg_port = 0xE0 | 0x00 | 0x02;
            tone(1, 900 - t * 4); vol(1, 6 + (t >> 4));
            vol(3, 4 + (t >> 3));
            if (t > 60) { vol(1, 15); vol(3, 15); sfx_t = 0; }
            break;
        case SFX_SWING:
            if (t == 1) psg_port = 0xE0 | 0x04 | 0x01;
            vol(3, 6 + (t >> 1));
            if (t > 16) { vol(3, 15); sfx_t = 0; }
            break;
        case SFX_GUN:      /* sharp crack */
            if (t == 1) psg_port = 0xE0 | 0x04 | 0x00;
            vol(3, t < 3 ? 0 : t >> 2);
            tone(1, 60 + t * 40); vol(1, t >> 1);
            if (t > 40) { vol(3, 15); vol(1, 15); sfx_t = 0; }
            break;
        case SFX_CLICK:
            if (t == 1) psg_port = 0xE0 | 0x04 | 0x00;
            vol(3, t < 3 ? 6 : 15);
            if (t > 3) sfx_t = 0;
            break;
        default: sfx_t = 0;
        }
    }
}
