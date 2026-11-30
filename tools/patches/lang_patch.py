"""Game text translation for Vlad Tepes Dracula 1.0 (applied after hires_patch.py, works on any build).

Usage:  py -I lang_patch.py <in.exe> <out.exe> <lang.json> [--mouse=classic]
        py -I lang_patch.py --overlay <lang.json> <out.dlo> [--mouse=classic]   (overlay file for the launcher)
        (all forms: --base=<no-CD Dracula.exe>, default base/Dracula_nocd.exe next to this file)
        py -I lang_patch.py --check <lang.json>        (pixel widths against the English originals)
        ("modern" help lines describe the modern mouse scheme; --mouse=classic leaves them out, like hires_patch)

lang.json (UTF-8, made by lang_build.py):
  {"lang": "de", "codepage": "cp1252", "charset": 0, "font": null, "help_gdi": true,
   "strings": {"6c2f4": "translated text", ...}, "modern": {...}, "cave": {"English": "text", ...}}
  string keys = file offset (hex) of the original English string in the base EXE (same offset in every build:
  .data is never moved). "font": face name instead of "Book Antiqua" ("Palatino Linotype" for Cyrillic / Latin
  Extended, "SimSun" for Chinese), "charset": CreateFontA charset (0 ANSI, 238 EASTEUROPE, 204 RUSSIAN, 134
  GB2312). GDI's ANSI text functions convert with the code page of the selected font's charset, so the strings
  are stored in "codepage". "cave": this project's own panel texts (hires_patch.py gives each one a 64-byte slot,
  translated in place).

How: every string is referenced by absolute pointers (push imm32 in code, pointer tables in .data). The
translations go into a new section ".lang" and every reference is rewritten after checking that it still holds
the original address. The CreateFontA calls (esi = [IAT], loaded once at 0x41db53) are pointed at a small wrapper
in .lang that sets charset and face name on the stack. Council message fragments that are appended at fixed x
positions get new x values for the translated widths (lang_check.message_moves). With "help_gdi" the help
screens are drawn with GDI instead of the bitmap font (which has no accents).

The work is first expressed as a relocatable OVERLAY (independent of the .hires size of the build), then applied;
the launcher applies the same overlay files (data\\gamelang\\*.dlo, see Launcher\\src\\LangPatcher.cs):
  'DRLANG1\\0' | deflate( u32 payload len | payload | u32 n | n x u32 payload offsets of absolute dwords
  (+= section VA) | u32 n ops ... )   ops: 1 PTR  u32 file off, u32 old, u32 payload off -> VA + payload off
                                      2 IMM  u32 file off, u32 old, u32 new
                                      3 REL  u32 file off, u32 next-instr VA, u32 old, u32 payload off
                                      4 BYTES u32 file off, u16 n, 8 bytes SHA-256 of the old bytes, new bytes
                                      5 CAVE u16 n, English bytes, u16 m, new bytes (64-byte slot in .hires)
"""
import hashlib, json, os, struct, sys, re, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BASE_SIZE = 611328
DATA_VA, DATA_RAW, DATA_RAWSZ = 0x46a000, 0x68c00, 0x2b600
IAT_CREATEFONT = 0x7a3324
FONT_SITE = 0x41db53                       # mov esi, [CreateFontA] (both calls use esi)
TEXT_RANGES = ((0x6c2f4, 0x6e6d8), (0x8d798, 0x91514))   # help screens, messages, tooltips, battle UI
CAVE_SLOT = 64                             # hires_patch.py cstr slot size


def sections(d):
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    n = struct.unpack_from('<H', d, pe + 6)[0]
    sec = pe + 24 + struct.unpack_from('<H', d, pe + 20)[0]
    return [struct.unpack_from('<8sIIII', d, sec + i * 40) for i in range(n)]


def translatable(d):
    """{file offset: english bytes} of the pointer-referenced strings in TEXT_RANGES"""
    out = {}
    for a, b in TEXT_RANGES:
        for m in re.finditer(rb'(?<=\x00)[\x20-\x7e]{1,}(?=\x00)', d[a - 1:b]):
            out[m.start() + a - 1] = m.group()
    return out


def references(d, offs):
    """{offset: [file positions of dwords == string VA]} scanned over .text and .data"""
    want = {o - DATA_RAW + DATA_VA: o for o in offs}
    refs = {o: [] for o in offs}
    end = DATA_RAW + DATA_RAWSZ
    for i in range(0x400, end - 3):
        v = struct.unpack_from('<I', d, i)[0]
        if v not in want: continue
        if i < 0x67c00 and not (d[i - 1] == 0x68 or 0xb8 <= d[i - 1] <= 0xbf):
            continue                       # in code only push imm32 / mov r32, imm32 (else a chance match, e.g. a call)
        refs[want[v]].append(i)
    return refs


def add_section(data, name, payload, chars=0xE0000020):
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    nsec = struct.unpack_from('<H', data, pe + 6)[0]
    opt = pe + 24
    salign, falign = struct.unpack_from('<II', data, opt + 32)
    sec = opt + struct.unpack_from('<H', data, pe + 20)[0]
    last = sec + (nsec - 1) * 40
    lvs, lva = struct.unpack_from('<II', data, last + 8)
    up = lambda v, al: (v + al - 1) // al * al
    va = up(lva + lvs, salign)
    raw = up(len(data), falign)
    hdr = sec + nsec * 40
    assert hdr + 40 <= struct.unpack_from('<I', data, opt + 60)[0], 'no room for a section header'
    struct.pack_into('<8sIIIIIIHHI', data, hdr, name.encode().ljust(8, b'\0'), len(payload), va,
                     up(len(payload), falign), raw, 0, 0, 0, 0, chars)
    struct.pack_into('<H', data, pe + 6, nsec + 1)
    struct.pack_into('<I', data, opt + 56, up(va + len(payload), salign))
    data += b'\0' * (raw - len(data))
    data += payload + b'\0' * (up(len(payload), falign) - len(payload))
    return 0x400000 + va


def next_section_va(data):
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    salign = struct.unpack_from('<I', data, pe + 24 + 32)[0]
    s = sections(data)[-1]
    return 0x400000 + (s[2] + s[1] + salign - 1) // salign * salign


def text_off(va): return va - 0x401000 + 0x400


def load_lang(path, modern=True):
    L = json.load(open(path, encoding='utf-8'))
    if modern: L['strings'].update(L.get('modern', {}))   # help lines for the modern mouse scheme
    cp = L.get('codepage', 'cp1252')
    enc = {}
    for k, s in L['strings'].items():
        try:
            enc[int(k, 16)] = s.encode(cp)
        except UnicodeEncodeError as e:
            sys.exit(f'{path}: string {k} cannot be stored in {cp}: {e}')
    return L, enc


def build_overlay(path, modern=True):
    """-> (payload, abs_fixups, ops) relative to section VA 0; see the module docstring"""
    import lang_check
    base = open(lang_check.BASE, 'rb').read()
    L, enc = load_lang(path, modern)
    orig = translatable(base)
    bad = [hex(o) for o in enc if o not in orig]
    if bad: sys.exit(f'unknown string offsets: {bad[:10]}')
    refs = references(base, list(enc))
    face, charset = L.get('font'), int(L.get('charset', 0))
    CODE = 192                             # wrapper code, then data (font name, font handle, strings)
    pool = bytearray((face or 'Book Antiqua').encode('ascii') + b'\0')
    while len(pool) % 4: pool += b'\0'
    face_off, hfont_off = CODE, CODE + len(pool); pool += b'\0' * 4
    code, fix, ops = bytearray(), [], []
    def absd(off):                         # absolute dword (payload offset) in code
        code.extend(struct.pack('<I', off)); fix.append(len(code) - 4)
    code += b'\xc7\x44\x24\x24' + struct.pack('<I', charset)                    # mov [esp+0x24], charset
    if face: code += b'\xc7\x44\x24\x38'; absd(face_off)                       # mov [esp+0x38], face
    code += b'\xff\x25' + struct.pack('<I', IAT_CREATEFONT)                      # jmp [CreateFontA]
    if L.get('help_gdi'):
        # help screens: lines via GDI (FUN_0041b640: shadowed white text) instead of the bitmap font
        # FUN_0041af04(x, y, str); top clip [0x5ea2a8] by skipping lines above it; font 22 px (= line pitch)
        help_off = len(code)
        code += b'\x8b\x44\x24\x08'                                               # mov eax, [esp+8]   (y)
        code += b'\x3b\x05' + struct.pack('<I', 0x5ea2a8)                         # cmp eax, [clip top]
        code += b'\x7c\x00'; jl = len(code) - 1                                   # jl skip
        code += b'\xa1'; absd(hfont_off)                                          # mov eax, [hfont]
        code += b'\x85\xc0\x75\x00'; jnz = len(code) - 1                          # test eax,eax / jnz have
        code += b'\x68'; absd(face_off); code += b'\x6a\x02\x6a\x03\x6a\x00\x6a\x00'
        code += b'\x68' + struct.pack('<I', charset) + b'\x6a\x00\x6a\x00\x6a\x00'
        code += b'\x68\x90\x01\x00\x00\x6a\x00\x6a\x00\x6a\x00\x6a\x16'             # weight 400, height 22
        code += b'\xff\x15' + struct.pack('<I', IAT_CREATEFONT)                   # call [CreateFontA]
        code += b'\xa3'; absd(hfont_off)                                          # mov [hfont], eax
        code[jnz] = len(code) - jnz - 1
        code += b'\xff\x35' + struct.pack('<I', 0x5ea754)                         # push [surface]
        code += b'\x50'                                                           # push eax (font)
        code += b'\xff\x74\x24\x14' * 3                                           # push str, y, x
        code += b'\xe8'; call_at = len(code); code += b'\0\0\0\0'                 # call 0x41b640 (rel, fixed below)
        code += b'\x83\xc4\x14'                                                   # add esp, 0x14
        code[jl] = len(code) - jl - 1
        code += b'\xc3'                                                           # skip: ret
        rel_fix = (call_at, 0x41b640)
    else:
        rel_fix = None
    assert len(code) <= CODE, len(code)
    stroff = {}
    for o, bb in enc.items():
        stroff[o] = CODE + len(pool)
        pool += bb + b'\0'
    payload = bytearray(code.ljust(CODE, b'\xcc')) + pool
    for o, poss in sorted(refs.items()):
        old = o - DATA_RAW + DATA_VA
        if not poss: sys.exit(f'string {o:x} has no reference')
        for p in poss: ops.append((1, p, old, stroff[o]))
    import lang_check                      # message box fragments follow the translated widths
    fe = lang_check.Font()
    ft = lang_check.Font(face, charset, L.get('codepage', 'cp1252'))
    moves, _ = lang_check.message_moves(base, {o: L['strings']['%x' % o] for o in enc}, fe, ft)
    for imm_va, old, new in moves: ops.append((2, text_off(imm_va), old, new))
    if L.get('help_gdi'):
        for site in (0x41b39d, 0x41b4b8):  # battle / council help: call FUN_0041af04 -> GDI lines
            ops.append((3, text_off(site) + 1, site + 5, (0x41af04 - (site + 5)) & 0xffffffff, help_off))
        for site in (0x41e2d0, 0x41e2eb):  # startup: no bitmap-font conversion of the two help tables
            old = b'\xe8' + struct.pack('<i', 0x41a99c - (site + 5))
            ops.append((4, text_off(site), old, b'\x90' * 5))
    fs = text_off(FONT_SITE)               # mov esi, [CreateFontA] -> mov esi, wrapper
    ops.append((4, fs, b'\x8b\x35' + struct.pack('<I', IAT_CREATEFONT), b'\xbe\0\0\0\0\x90'))
    ops.append((1, fs + 1, 0, 0))
    for en, tr in L.get('cave', {}).items():
        b = tr.encode(L.get('codepage', 'cp1252'))
        assert len(b) < CAVE_SLOT, f'panel text too long: {tr}'
        ops.append((5, en.encode('ascii'), b))
    if rel_fix: ops.append(('relfix',) + rel_fix)
    return bytes(payload), fix, ops


def serialize(payload, fix, ops):
    b = bytearray(struct.pack('<I', len(payload)) + payload + struct.pack('<I', len(fix)))
    for f in fix: b += struct.pack('<I', f)
    real = [o for o in ops if o[0] != 'relfix']
    rf = [o for o in ops if o[0] == 'relfix']
    b += struct.pack('<I', len(real) + len(rf))
    for o in real:
        if o[0] == 1: b += struct.pack('<BIII', 1, o[1], o[2], o[3])
        elif o[0] == 2: b += struct.pack('<BIII', 2, o[1], o[2], o[3])
        elif o[0] == 3: b += struct.pack('<BIIII', 3, o[1], o[2], o[3], o[4])
        elif o[0] == 4:                    # old bytes only as a SHA-256 prefix (no game bytes in the file)
            b += struct.pack('<BIH', 4, o[1], len(o[2])) + hashlib.sha256(o[2]).digest()[:8] + o[3]
        elif o[0] == 5: b += struct.pack('<BH', 5, len(o[1])) + o[1] + struct.pack('<H', len(o[2])) + o[2]
    for o in rf: b += struct.pack('<BII', 6, o[1], o[2])   # 6 RELIN u32 payload off of rel32, u32 target VA
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    return b'DRLANG1\0' + co.compress(bytes(b)) + co.flush()


def apply_overlay(data, blob):
    """data: bytearray of a hires_patch.py build; blob: overlay file bytes. Returns the number of edits."""
    assert blob[:8] == b'DRLANG1\0', 'not a language overlay'
    assert not any(s[0].rstrip(b'\0') == b'.lang' for s in sections(data)), 'already translated'
    b = zlib.decompress(blob[8:], -15)
    n = struct.unpack_from('<I', b, 0)[0]; p = 4
    payload = bytearray(b[p:p + n]); p += n
    nf = struct.unpack_from('<I', b, p)[0]; p += 4
    va = next_section_va(data)
    for _ in range(nf):
        f = struct.unpack_from('<I', b, p)[0]; p += 4
        struct.pack_into('<I', payload, f, struct.unpack_from('<I', payload, f)[0] + va)
    nops = struct.unpack_from('<I', b, p)[0]; p += 4
    hs = [s for s in sections(data) if s[0].rstrip(b'\0') == b'.hires']
    cnt = 0
    def u32(at, old):
        assert struct.unpack_from('<I', data, at)[0] == old, f'unexpected value at file 0x{at:x}'
    for _ in range(nops):
        op = b[p]; p += 1
        if op == 1:
            at, old, off = struct.unpack_from('<III', b, p); p += 12
            u32(at, old); struct.pack_into('<I', data, at, va + off)
        elif op == 2:
            at, old, new = struct.unpack_from('<III', b, p); p += 12
            u32(at, old); struct.pack_into('<I', data, at, new)
        elif op == 3:
            at, nxt, old, off = struct.unpack_from('<IIII', b, p); p += 16
            u32(at, old & 0xffffffff); struct.pack_into('<i', data, at, va + off - nxt)
        elif op == 4:
            at, k = struct.unpack_from('<IH', b, p); p += 6
            h, new = b[p:p + 8], b[p + 8:p + 8 + k]; p += 8 + k
            assert hashlib.sha256(bytes(data[at:at + k])).digest()[:8] == h, f'unexpected bytes at file 0x{at:x}'
            data[at:at + k] = new
        elif op == 5:
            k = struct.unpack_from('<H', b, p)[0]; p += 2
            en = b[p:p + k]; p += k
            m = struct.unpack_from('<H', b, p)[0]; p += 2
            new = b[p:p + m]; p += m
            assert hs, 'no .hires section'
            lo, hi = hs[0][4], hs[0][4] + hs[0][3]
            slot = en + b'\0' * (CAVE_SLOT - len(en))
            at = data.find(slot, lo, hi)
            assert at >= 0 and data.find(slot, at + 1, hi) < 0, f'panel text slot not found once: {en!r}'
            data[at:at + CAVE_SLOT] = new + b'\0' * (CAVE_SLOT - len(new))
        elif op == 6:
            off, tgt = struct.unpack_from('<II', b, p); p += 8
            struct.pack_into('<i', payload, off, tgt - (va + off + 4))
            continue
        else:
            raise ValueError('bad overlay op')
        cnt += 1
    got = add_section(data, '.lang', bytes(payload), 0xE0000020)   # writable (help texts are rewritten in place)
    assert got == va
    return cnt


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    modern = '--mouse=classic' not in sys.argv
    if '--check' in sys.argv:
        import lang_check
        sys.exit(1 if lang_check.main(a[0]) else 0)
    elif '--overlay' in sys.argv:
        blob = serialize(*build_overlay(a[0], modern))
        open(a[1], 'wb').write(blob)
        print(f'{a[1]}: {len(blob)} bytes')
    else:
        src, dst, path = a[:3]
        data = bytearray(open(src, 'rb').read())
        assert len(data) >= BASE_SIZE, 'not a Dracula.exe'
        n = apply_overlay(data, serialize(*build_overlay(path, modern)))
        open(dst, 'wb').write(data)
        print(f'{os.path.basename(path)}: {n} edits -> {dst}')
