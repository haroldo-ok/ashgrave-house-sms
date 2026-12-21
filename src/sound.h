#ifndef SOUND_H
#define SOUND_H
#define SONG_TITLE 0
#define SONG_HOUSE 1
#define SONG_DANGER 2
#define SFX_HIT 1
#define SFX_HURT 2
#define SFX_PICKUP 3
#define SFX_DOOR 4
#define SFX_SWING 5
#define SFX_GUN 6
#define SFX_CLICK 7
void sound_init(void);
void music_play(unsigned char song);
void music_stop(void);
void sfx_play(unsigned char k);
void sound_tick(void);
extern unsigned char cur_song;
#endif
