"""Pixel-width check of a translation (lang.json, see lang_patch.py) against the English originals.

Message box lines are built from fragments (FUN_0041b750 / FUN_0041b640 return the end x, the next fragment is
drawn there; county names and numbers are appended at runtime). A line starts with a call whose x is a constant.
The limit of a line is the widest English line of the same box (same function, same start x), for strings outside
such boxes the widest English string of the same category. County names are measured as the longest one
("Tirgoviste"), numbers as "9999".
"""
import json, re, sys, os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
# the no-CD EXE (patch_nocd.py output; make_patchset.py passes its own copy with --base=...)
BASE = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--base=')),
            os.path.join(HERE, 'base', 'Dracula_nocd.exe'))
OBJDUMP = os.path.join(os.environ.get('W64DEVKIT_BIN', r'C:\Dracula\Tools\w64devkit\bin'), 'objdump.exe')
FONTS = {None: r'C:\Dracula\Dracula\Art\Antqua.ttf'}
CATS = [('help_battle', 0x6c2f4, 0x6d23c), ('help_council', 0x6d23c, 0x6e6d8), ('messages', 0x8d798, 0x8fd7c),
        ('council_tips', 0x8fd7c, 0x90db0), ('battle_ui', 0x90e9c, 0x91514)]
DATA_VA, DATA_RAW = 0x46a000, 0x68c00


class Font:
    """real GDI metrics: same CreateFontA call as the game (height 15, weight 400, quality 3, pitch 2)"""
    def __init__(self, face=None, charset=0, codepage='cp1252', height=15):
        import ctypes as C, ctypes.wintypes as W
        self.C, self.W, self.g = C, W, C.windll.gdi32
        self.g.AddFontResourceExW(FONTS[None], 0x10, None)          # FR_PRIVATE, like the game's Art\Antqua.ttf
        self.dc = self.g.CreateCompatibleDC(None)
        f = self.g.CreateFontA(height, 0, 0, 0, 400, 0, 0, 0, charset, 0, 0, 3, 2, (face or 'Book Antiqua').encode())
        self.g.SelectObject(self.dc, f)
        self.cp = codepage

    def width(self, s):
        C, W = self.C, self.W
        b = s.encode(self.cp)
        sz = W.SIZE()
        self.g.GetTextExtentPoint32A(self.dc, b, len(b), C.byref(sz))
        idx = (C.c_ushort * max(1, len(s)))()
        self.g.GetGlyphIndicesW(self.dc, s, len(s), idx, 1)              # GGI_MARK_NONEXISTING_GLYPHS
        miss = ''.join(ch for ch, i in zip(s, idx) if i == 0xffff and ch != ' ')
        return sz.cx, miss


HELP = (0x6c2f4, 0x6e6d8)                 # help screens: drawn with the bitmap font of Art, FUN_0041a99c maps
HELP_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 !\"'()*+,-./:=" + 'ÄÅÖäåö')
MSG_FUNC = (0x42720f, 0x42ea8d)           # council message renderer (switch over all messages)
COUNTIES = ('Braila', 'Brasov', 'Cuerta', 'Fagaras', 'Giurgiu', 'Hirsova', 'Pitesti', 'Rasova', 'Sibiu', 'Snagov',
            'Tirgoviste', 'Ostrov')


def layout(exe):
    """text draw calls in code order: dict(addr, fn, x=('imm', C, imm_va) | ('add', C, imm_va) | ('reg',),
    y, s = string file offset | None (number or computed))"""
    dis = subprocess.run([OBJDUMP, '-d', '-M', 'intel', exe], capture_output=True, text=True).stdout.splitlines()
    calls, win = [], []
    for ln in dis:
        m = re.match(r'\s+([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*(.*)', ln)
        if not m: continue
        addr, raw, ins = int(m.group(1), 16), bytes.fromhex(m.group(2).replace(' ', '')), m.group(3).strip()
        mm = re.match(r'call\s+0x41b(750|640|830|870)$', ins)
        if mm:
            fn = mm.group(1)
            pu = [w for w in win if w[2].startswith('push')]
            k = {'750': 3, '640': 3, '830': 3, '870': 3}[fn]
            if len(pu) >= k:
                xa, xr, xp = pu[-1]
                ya, yr, yp = pu[-2]
                sa, sr, sp = pu[-3]
                imm = lambda p: int(p.split()[-1], 16) if re.match(r'push\s+0x[0-9a-f]+$', p) else None
                x = ('reg',)
                if imm(xp) is not None and xr[0] == 0x68: x = ('imm', imm(xp), xa + 1)
                elif imm(xp) is None:
                    reg = xp.split()[-1]
                    ad = [w for w in win if w[0] < xa and re.match(r'add\s+%s,0x[0-9a-f]+$' % reg, w[2])]
                    if ad and any('ds:0x751fa4' in w[2] for w in win if w[0] < ad[-1][0]):
                        a2, r2, p2 = ad[-1]
                        if r2[0] == 0x81 or r2[0] == 0x05:
                            x = ('add', int(p2.split(',')[-1], 16), a2 + len(r2) - 4)
                s = imm(sp) if fn in ('750', '640') else None
                so = s - DATA_VA + DATA_RAW if s and DATA_VA <= s < DATA_VA + 0x2b600 else None
                calls.append(dict(addr=addr, fn=fn, x=x, y=imm(yp), s=so))
            win = []
        else:
            win.append((addr, raw, ins)); win = win[-16:]
    return calls


def message_moves(d, tr, fe, ft):
    """new x immediates for the message box fragments so that they follow the translated widths.
    returns ([(imm_va, old, new)], [line overflow texts])"""
    en = lambda o: d[o:d.index(b'\0', o)].decode('latin1')
    calls = [c for c in layout(BASE) if MSG_FUNC[0] <= c['addr'] < MSG_FUNC[1]]
    runs, cur = [], None
    for c in calls:
        if cur is None or c['y'] != cur[0]['y']: cur = []; runs.append(cur)
        cur.append(c)
    moves, lines = [], []
    for run in runs:
        parts = []                       # (en_start, new_start, en_end, new_end or None (variable))
        for c in run:
            kind = c['x'][0]
            if kind == 'reg': continue
            C = c['x'][1]
            if kind == 'imm':
                prev = [p for p in parts if p[0] < C]
                sh = max([p[3] - p[2] for p in prev if p[3] is not None] +
                         [p[1] - p[0] for p in prev], default=0)
                start_en = C
            else:                        # x = width of the last variable part + C (C = its start + gap)
                prev = [p for p in parts if p[0] <= C]
                v = max(prev, key=lambda p: p[0]) if prev else None
                sh = (v[1] - v[0]) if v else 0
                start_en = C + 40        # unknown runtime offset: somewhere after the variable part
            new = C + sh
            if new != C: moves.append((c['x'][2], C, new))
            s = c['s']
            if s is None or en(s) in COUNTIES:
                parts.append((start_en, start_en + sh, None, None))
            else:
                ew, tw = fe.width(en(s))[0], ft.width(tr.get(s, en(s)))[0]
                parts.append((start_en, start_en + sh, start_en + ew, start_en + sh + tw))
        lines.append(run)
    return moves, runs


def line_widths(d, run, tr, font, use_tr):
    """approx. pixel end of a message line (counties as 'Tirgoviste', numbers as '9999')"""
    en = lambda o: d[o:d.index(b'\0', o)].decode('latin1')
    x0 = min(c['x'][1] for c in run if c['x'][0] == 'imm')
    w, seen = 0, set()
    for c in run:
        s = c['s']
        if c['x'][0] == 'imm' and c['x'][1] in seen: continue      # alternative (switch case) at the same x
        if c['x'][0] == 'imm': seen.add(c['x'][1])
        if s is None: w += font.width('9999 ')[0]
        elif en(s) in COUNTIES: w += font.width('Tirgoviste ')[0]
        else: w += font.width((tr.get(s, en(s)) if use_tr else en(s)) + ' ')[0]
    return x0, w


def main(path):
    L = json.load(open(path, encoding='utf-8'))
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    L['strings'].update(L.get('modern', {}))          # check the modern-control help lines too
    tr = {int(k, 16): v for k, v in L['strings'].items()}
    d = open(BASE, 'rb').read()
    en = lambda o: d[o:d.index(b'\0', o)].decode('latin1')
    fe, ft = Font(), Font(L.get('font'), L.get('charset', 0), L.get('codepage', 'cp1252'))
    bad = 0
    moves, runs = message_moves(d, tr, fe, ft)
    inline = {c['s'] for r in runs for c in r if c['s'] is not None}
    lim = {}
    for r in runs:
        x0, w = line_widths(d, r, tr, fe, False)
        lim[x0] = max(lim.get(x0, 0), w)
    for r in runs:
        if not any(c['s'] in tr for c in r): continue
        x0, w = line_widths(d, r, tr, ft, True)
        if w > lim[x0] + 4:
            bad += 1
            print(f'LINE {w}>{lim[x0]}px: ' + ' | '.join(tr.get(c['s'], en(c['s'])) if c['s'] is not None else '#'
                                                         for c in r))
    for c, a, b in CATS:
        allen = [m.start() + a - 1 for m in re.finditer(rb'(?<=\0)[ -~]+(?=\0)', d[a - 1:b])]
        lm = max(fe.width(en(o))[0] for o in allen)
        for o in allen:
            if o not in tr: continue
            w, miss = ft.width(tr[o])
            if HELP[0] <= o < HELP[1] and not L.get('help_gdi'):
                miss = ''.join(sorted(set(ch for ch in tr[o] if ch not in HELP_CHARS)))
            if miss: print(f'GLYPH {o:x}: missing {miss!r}: {tr[o]}'); bad += 1
            if o not in inline and w > lm:
                bad += 1; print(f'{c} {o:x} {w}>{lm}px: {tr[o]}')
    cave = L.get('cave', {})                          # panel button texts: within the widest English one
    if cave:
        lm = max(fe.width(e)[0] for e in cave)
        for e, t in cave.items():
            w, miss = ft.width(t)
            if miss or w > lm + 4: bad += 1; print(f'PANEL {w}>{lm}px {miss!r}: {t}')
    print(f'{len(tr)} strings checked, {len(moves)} fragment positions moved, {bad} problems')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1]) else 0)
