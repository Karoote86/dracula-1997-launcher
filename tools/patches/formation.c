/* Battle formations for Vlad Tepes Dracula (compiled by hires_patch.py into the .hires cave).
 * Freestanding i686 code: no relocations allowed - game data/functions are absolute addresses,
 * cave data comes in as macros (FKIND = per-unit formation kind table, 4096 bytes).
 *
 * form_select(kind): the selected own units keep formation `kind` (1 line, 2 block, 3 wedge, 4 column, 0 none).
 * form_move(x, y):   ground move order to cell (x, y): if the selected units have a formation, every unit gets
 *                    its own slot (melee/knights in front, crossbowmen behind, siege at the back), the front faces
 *                    the march direction; returns 1 if handled, 0 to let the original order run.
 */
#define LP        (*(volatile int *)0x5e87bc)
#define UNITS(p)  (*(volatile int *)(0x5e87c8 + (p) * 4))
#define OWN(p)    (*(volatile int *)(0x5e8730 + (p) * 4))
#define U(i)      ((volatile unsigned char *)(UNITS(LP) + (i) * 400))
#define F(u, o)   (*(volatile int *)((u) + (o)))
#define SEL       0x16c
#define STATE     0x18c
#define TYPE      0x188
#define PX        0x180
#define PY        0x184
#define TX        0x2c
#define TY        0x30

typedef int (__attribute__((thiscall)) *path_fn)(volatile void *unit, int x, int y, int passable, int force);
typedef void (*ack_fn)(void);
#define UnitPathTo ((path_fn)0x4594c0)
#define AckSound   ((ack_fn)0x44b900)

#define fkind ((volatile unsigned char *)FKIND)

#define MAXF 512
static int rank_of(int type)            /* front to back */
{
    if (type == 3) return 0;            /* knights */
    if (type == 0) return 1;            /* swordsmen */
    if (type == 1) return 2;            /* crossbowmen */
    return 3;                           /* juggernauts, catapults, cannons, others */
}

#define FDIR ((volatile int *)FDIRV)     /* last facing (fx, fy) of a formation move, 0,0 = none yet */

static int isqrt(int v) { int r = 0; while ((r + 1) * (r + 1) <= v) r++; return r; }

/* collect the selected living own units -> count; centre in *cx, *cy (not sorted yet) */
static int collect(int *idx, int *cx, int *cy)
{
    int n = OWN(LP), i, cnt = 0, sx = 0, sy = 0;
    for (i = 0; i < n && i < 4096 && cnt < MAXF; i++) {
        volatile unsigned char *u = U(i);
        if (!F(u, SEL) || F(u, STATE) == 5) continue;
        idx[cnt++] = i;
        sx += F(u, PX); sy += F(u, PY);
    }
    if (cnt) { *cx = sx / cnt; *cy = sy / cnt; }
    return cnt;
}

/* sort idx[lo..hi) by key (insertion sort, stable) */
static void sort_by(int *idx, int *key, int lo, int hi)
{
    for (int i = lo + 1; i < hi; i++) {
        int v = idx[i], kv = key[i], j = i - 1;
        while (j >= lo && key[j] > kv) { idx[j + 1] = idx[j]; key[j + 1] = key[j]; j--; }
        idx[j + 1] = v; key[j + 1] = kv;
    }
}

/* send every unit to its slot: front row centred on (x, y), facing (fx, fy). Slots are assigned so that paths
   do not cross: type rank first (knights, swordsmen, crossbowmen, siege), within a rank the units furthest ahead
   take the front rows, and inside a row the columns go left to right by lateral position. */
static void place(int *idx, int cnt, int kind, int x, int y, int fx, int fy)
{
    int key[MAXF];
    int lx = -fy, ly = fx, k = 0, depth = 0;          /* lateral = to the right of the front */
    for (int i = 0; i < cnt; i++) {
        volatile unsigned char *u = U(idx[i]);
        key[i] = rank_of(F(u, TYPE)) * 4096 + 2048 - (F(u, PX) * fx + F(u, PY) * fy);
    }
    sort_by(idx, key, 0, cnt);
    for (int row = 0; k < cnt; row++) {
        int cols, p = 1;
        if (kind == 1) cols = cnt <= 8 ? cnt : (cnt + 2) / 3 < 8 ? 8 : (cnt + 2) / 3;   /* line: 2-3 ranks */
        else if (kind == 2) { int s = isqrt(cnt); cols = s * s < cnt ? s + 1 : s; }       /* block */
        else if (kind == 3) cols = 2 * row + 1;                                           /* wedge */
        else cols = 2;                                                                    /* column */
        if (cols > cnt - k) cols = cnt - k;
        for (int c = 0; c < cols; c++) {
            volatile unsigned char *u = U(idx[k + c]);
            int ty = F(u, TYPE);
            if (ty != 0 && ty != 1) p = 2;              /* a row with a 2x2 unit gets 2-cell spacing */
            key[k + c] = F(u, PX) * lx + F(u, PY) * ly;
        }
        sort_by(idx, key, k, k + cols);
        for (int c = 0; c < cols; c++, k++) {
            volatile unsigned char *u = U(idx[k]);
            int big = F(u, TYPE) != 0 && F(u, TYPE) != 1;
            int lat = ((2 * c - (cols - 1)) * p) / 2;  /* side by side, p cells apart */
            int tx = x + lat * lx - depth * fx, ty = y + lat * ly - depth * fy;
            int lim = big ? 254 : 255;
            if (tx < 0) tx = 0; if (tx > lim) tx = lim;
            if (ty < 0) ty = 0; if (ty > lim) ty = lim;
            F(u, TX) = tx; F(u, TY) = ty;
            UnitPathTo(u, tx, ty, 1, 1);
        }
        depth += p;                                    /* next rank directly behind */
    }
    AckSound();
}

/* formation button: the selected units get the kind and form up at once where they are (front through the
   group centre, facing the last formation march direction, north at first) */
__attribute__((cdecl)) void form_select(int kind)
{
    int idx[MAXF], cx = 0, cy = 0, cnt = collect(idx, &cx, &cy), i;
    for (i = 0; i < cnt; i++) fkind[idx[i]] = (unsigned char)kind;
    if (kind && cnt >= 2) {
        int fx = FDIR[0], fy = FDIR[1];
        if (!fx && !fy) fy = -1;
        place(idx, cnt, kind, cx, cy, fx, fy);
    }
}

/* ground move order to (x, y): 1 if the selected units have a formation (then placed), else 0 */
__attribute__((cdecl)) int form_move(int x, int y)
{
    int idx[MAXF], cx = 0, cy = 0, cnt = collect(idx, &cx, &cy), kind = 0, i;
    for (i = 0; i < cnt && !kind; i++) kind = fkind[idx[i]];
    if (!kind || cnt < 2) return 0;
    {
        int dx = x - cx, dy = y - cy, adx = dx < 0 ? -dx : dx, ady = dy < 0 ? -dy : dy, fx, fy;
        fx = (adx * 2 >= ady) ? (dx > 0) - (dx < 0) : 0;
        fy = (ady * 2 >= adx) ? (dy > 0) - (dy < 0) : 0;
        if (!fx && !fy) { fx = FDIR[0]; fy = FDIR[1]; if (!fx && !fy) fy = -1; }
        FDIR[0] = fx; FDIR[1] = fy;
        for (i = 0; i < cnt; i++) fkind[idx[i]] = (unsigned char)kind;   /* newly selected units join */
        place(idx, cnt, kind, x, y, fx, fy);
    }
    return 1;
}
