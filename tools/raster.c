/* raster.c - tiny offline software rasterizer used to PRERENDER the 3D art of
 * "Ashgrave House" (backgrounds, actor sprites, item pictures).
 * Input : binary scene file (see render.py:write_scene)
 * Output: float32 RGBA image + uint16 object-id buffer, at W x H (supersampled
 *         internally SS x SS and box-filtered).
 * Features: z-buffer, near-plane clipping, flat Lambert shading, point lights
 * with falloff, one shadow-casting light (perspective shadow map, 3x3 PCF),
 * emissive triangles, two-sided lighting.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

typedef struct { float p[3][3]; float c[3]; int id, flags; float n[3]; } Tri;
typedef struct { float pos[3], col[3], range; int shadow; } Light;

static int W, H, SS, RW, RH;
static float M[16], LS[16], campos[3], amb[3];
static int nl, nt;
static Light L[8];
static Tri *T;

#define SMW 1024
static float *smap;

static void xform(const float *m, const float *v, float *o) {
    for (int r = 0; r < 4; r++)
        o[r] = m[r*4+0]*v[0] + m[r*4+1]*v[1] + m[r*4+2]*v[2] + m[r*4+3];
}

typedef struct { float c[4]; float w[3]; } CV; /* clip coords + world pos */

static int clip_near(CV *in, int n, CV *out) {
    const float E = 0.02f; int m = 0;
    for (int i = 0; i < n; i++) {
        CV *a = &in[i], *b = &in[(i+1)%n];
        int ia = a->c[3] >= E, ib = b->c[3] >= E;
        if (ia) out[m++] = *a;
        if (ia != ib) {
            float t = (E - a->c[3]) / (b->c[3] - a->c[3]);
            CV r;
            for (int k = 0; k < 4; k++) r.c[k] = a->c[k] + t*(b->c[k]-a->c[k]);
            for (int k = 0; k < 3; k++) r.w[k] = a->w[k] + t*(b->w[k]-a->w[k]);
            out[m++] = r;
        }
    }
    return m;
}

/* generic triangle rasterizer: callback per covered pixel */
typedef void (*PixFn)(int x, int y, float z, const float *wp, void *u);

static void raster_tri(const float *mat, int w, int h, const Tri *t, PixFn fn, void *u) {
    CV in[3], poly[8];
    for (int i = 0; i < 3; i++) {
        xform(mat, t->p[i], in[i].c);
        memcpy(in[i].w, t->p[i], 12);
    }
    int n = clip_near(in, 3, poly);
    if (n < 3) return;
    float sx[8], sy[8], sz[8], iw[8];
    for (int i = 0; i < n; i++) {
        float ww = poly[i].c[3];
        iw[i] = 1.0f / ww;
        sx[i] = (poly[i].c[0]*iw[i]*0.5f + 0.5f) * w;
        sy[i] = (0.5f - poly[i].c[1]*iw[i]*0.5f) * h;
        sz[i] = poly[i].c[2]*iw[i];
    }
    for (int k = 1; k + 1 < n; k++) {
        int a = 0, b = k, c = k+1;
        float area = (sx[b]-sx[a])*(sy[c]-sy[a]) - (sx[c]-sx[a])*(sy[b]-sy[a]);
        if (fabsf(area) < 1e-9f) continue;
        int x0 = (int)floorf(fminf(sx[a], fminf(sx[b], sx[c])));
        int x1 = (int)ceilf (fmaxf(sx[a], fmaxf(sx[b], sx[c])));
        int y0 = (int)floorf(fminf(sy[a], fminf(sy[b], sy[c])));
        int y1 = (int)ceilf (fmaxf(sy[a], fmaxf(sy[b], sy[c])));
        if (x0 < 0) x0 = 0; if (y0 < 0) y0 = 0;
        if (x1 > w-1) x1 = w-1; if (y1 > h-1) y1 = h-1;
        float ia = 1.0f/area;
        for (int y = y0; y <= y1; y++) {
            float py = y + 0.5f;
            for (int x = x0; x <= x1; x++) {
                float px = x + 0.5f;
                float l0 = ((sx[b]-px)*(sy[c]-py) - (sx[c]-px)*(sy[b]-py)) * ia;
                float l1 = ((sx[c]-px)*(sy[a]-py) - (sx[a]-px)*(sy[c]-py)) * ia;
                float l2 = 1.0f - l0 - l1;
                if (l0 < 0 || l1 < 0 || l2 < 0) continue;
                float z = l0*sz[a] + l1*sz[b] + l2*sz[c];
                float q0 = l0*iw[a], q1 = l1*iw[b], q2 = l2*iw[c], qs = q0+q1+q2;
                float wp[3];
                for (int j = 0; j < 3; j++)
                    wp[j] = (q0*poly[a].w[j] + q1*poly[b].w[j] + q2*poly[c].w[j]) / qs;
                fn(x, y, z, wp, u);
            }
        }
    }
}

/* ---- shadow pass ---- */
static void sm_pix(int x, int y, float z, const float *wp, void *u) {
    (void)wp; (void)u;
    if (z < smap[y*SMW+x]) smap[y*SMW+x] = z;
}

static float shadow_at(const float *wp) {
    float c[4];
    xform(LS, wp, c);
    if (c[3] <= 0.01f) return 1.0f;
    float sx = (c[0]/c[3]*0.5f + 0.5f) * SMW;
    float sy = (0.5f - c[1]/c[3]*0.5f) * SMW;
    float z = c[2]/c[3];
    int ix = (int)sx, iy = (int)sy; float lit = 0; int cnt = 0;
    for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
        int X = ix+dx, Y = iy+dy; cnt++;
        if (X < 0 || Y < 0 || X >= SMW || Y >= SMW) { lit += 1; continue; }
        if (z <= smap[Y*SMW+X] + 0.0015f) lit += 1;
    }
    return lit / cnt;
}

/* ---- main pass ---- */
static float *zb, *col; static int *idb; static const Tri *cur;
static void main_pix(int x, int y, float z, const float *wp, void *u) {
    (void)u;
    int i = y*RW + x;
    if (z < -1.0f || z >= zb[i]) return;
    zb[i] = z; idb[i] = cur->id;
    float r, g, b;
    if (cur->flags & 1) { r = cur->c[0]; g = cur->c[1]; b = cur->c[2]; }
    else {
        float n[3] = { cur->n[0], cur->n[1], cur->n[2] };
        float v[3] = { campos[0]-wp[0], campos[1]-wp[1], campos[2]-wp[2] };
        if (n[0]*v[0]+n[1]*v[1]+n[2]*v[2] < 0) { n[0]=-n[0]; n[1]=-n[1]; n[2]=-n[2]; }
        float acc[3] = { amb[0], amb[1], amb[2] };
        for (int k = 0; k < nl; k++) {
            float d[3] = { L[k].pos[0]-wp[0], L[k].pos[1]-wp[1], L[k].pos[2]-wp[2] };
            float dl = sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]) + 1e-6f;
            float nd = (n[0]*d[0]+n[1]*d[1]+n[2]*d[2]) / dl;
            if (nd <= 0) continue;
            float q = dl / L[k].range;
            float att = 1.0f / (1.0f + q*q*2.0f);
            float s = L[k].shadow ? shadow_at(wp) : 1.0f;
            for (int j = 0; j < 3; j++) acc[j] += L[k].col[j] * nd * att * s;
        }
        r = cur->c[0]*acc[0]; g = cur->c[1]*acc[1]; b = cur->c[2]*acc[2];
    }
    col[i*3+0] = r; col[i*3+1] = g; col[i*3+2] = b;
}

static void rd(void *p, size_t n, FILE *f) { if (fread(p, 1, n, f) != n) { fprintf(stderr, "short read\n"); exit(1); } }

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: raster scene.bin out_prefix\n"); return 1; }
    FILE *f = fopen(argv[1], "rb"); if (!f) return 1;
    rd(&W,4,f); rd(&H,4,f); rd(&SS,4,f);
    rd(M,64,f); rd(campos,12,f); rd(amb,12,f);
    rd(&nl,4,f);
    for (int i = 0; i < nl; i++) { rd(L[i].pos,12,f); rd(L[i].col,12,f); rd(&L[i].range,4,f); rd(&L[i].shadow,4,f); }
    rd(LS,64,f);
    rd(&nt,4,f);
    T = malloc(sizeof(Tri)*nt);
    for (int i = 0; i < nt; i++) {
        rd(T[i].p,36,f); rd(T[i].c,12,f); rd(&T[i].id,4,f); rd(&T[i].flags,4,f);
        float a[3], b[3];
        for (int k = 0; k < 3; k++) { a[k] = T[i].p[1][k]-T[i].p[0][k]; b[k] = T[i].p[2][k]-T[i].p[0][k]; }
        float n[3] = { a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0] };
        float l = sqrtf(n[0]*n[0]+n[1]*n[1]+n[2]*n[2]) + 1e-12f;
        for (int k = 0; k < 3; k++) T[i].n[k] = n[k]/l;
    }
    fclose(f);

    int anyshadow = 0; for (int i = 0; i < nl; i++) anyshadow |= L[i].shadow;
    if (anyshadow) {
        smap = malloc(sizeof(float)*SMW*SMW);
        for (int i = 0; i < SMW*SMW; i++) smap[i] = 1e9f;
        for (int i = 0; i < nt; i++) if (!(T[i].flags & 2)) raster_tri(LS, SMW, SMW, &T[i], sm_pix, 0);
    }
    RW = W*SS; RH = H*SS;
    zb = malloc(sizeof(float)*RW*RH); col = calloc(RW*RH*3, sizeof(float)); idb = calloc(RW*RH, sizeof(int));
    for (int i = 0; i < RW*RH; i++) zb[i] = 1e9f;
    for (int i = 0; i < nt; i++) { cur = &T[i]; raster_tri(M, RW, RH, &T[i], main_pix, 0); }

    /* downsample: RGBA (alpha = coverage), color averaged over covered samples */
    float *out = malloc(sizeof(float)*W*H*4); unsigned short *oid = malloc(2*W*H);
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        float s[3] = {0,0,0}; int cov = 0;
        int best = 0, bestc = 0; int ids[64]; int nid = 0;
        for (int dy = 0; dy < SS; dy++) for (int dx = 0; dx < SS; dx++) {
            int i = (y*SS+dy)*RW + x*SS+dx;
            if (zb[i] < 1e8f) { cov++; for (int k = 0; k < 3; k++) s[k] += col[i*3+k]; }
            ids[nid++] = idb[i];
        }
        for (int a = 0; a < nid; a++) { int c = 0; for (int b = 0; b < nid; b++) c += ids[b]==ids[a]; if (c > bestc) { bestc = c; best = ids[a]; } }
        float *o = &out[(y*W+x)*4];
        if (cov) { o[0]=s[0]/cov; o[1]=s[1]/cov; o[2]=s[2]/cov; } else o[0]=o[1]=o[2]=0;
        o[3] = (float)cov/(SS*SS);
        oid[y*W+x] = (unsigned short)best;
    }
    char fn[512];
    snprintf(fn, sizeof fn, "%s.rgba", argv[2]); f = fopen(fn, "wb"); fwrite(out, 4, W*H*4, f); fclose(f);
    snprintf(fn, sizeof fn, "%s.id", argv[2]); f = fopen(fn, "wb"); fwrite(oid, 2, W*H, f); fclose(f);
    return 0;
}
