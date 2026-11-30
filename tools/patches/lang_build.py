"""Builds lang/<xx>.json (offset -> text, no English) from a translation source lang_src/<xx>.txt.

Usage: py -I lang_build.py lang_src/de.txt lang/de.json
Source format: see lang_src/de.txt (=English<TAB>text, @offset<TAB>text, prefix<TAB>English<TAB>text,
key<TAB>value headers). Reports every translatable string without a translation (county names excepted).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lang_patch
from lang_check import COUNTIES, BASE, HELP


def build(src, dst):
    d = open(BASE, 'rb').read()
    t = {o: s.decode('latin1') for o, s in lang_patch.translatable(d).items()}
    head, bytext, byoff, prefix, cave, modern = {}, {}, {}, [], {}, {}
    for ln in open(src, encoding='utf-8'):
        ln = ln.rstrip('\r\n')
        if not ln or ln.startswith('#'): continue
        if ln.startswith('='):
            en, tr = ln[1:].split('\t', 1); bytext[en.strip()] = tr
        elif ln.startswith('@'):
            o, tr = (ln[1:].split('\t', 1) + [''])[:2]; byoff[int(o, 16)] = tr   # no text = empty string
        elif ln.startswith('cave\t'):          # this project's own panel texts (hires_patch.py --lang)
            _, en, tr = ln.split('\t'); cave[en] = tr
        elif ln.startswith('modern\t'):        # help line for the modern mouse scheme (lang_patch --mouse=classic skips)
            _, en, tr = ln.split('\t', 2); modern[en.strip()] = tr
        elif ln.startswith('prefix\t'):
            _, en, tr = ln.split('\t'); prefix.append((en, tr))
        else:
            k, v = ln.split('\t', 1); head[k] = v
    out, missing = {}, []
    for o, en in t.items():
        if o in byoff: out[o] = byoff[o]; continue
        if en.strip() in bytext:
            out[o] = en[:len(en) - len(en.lstrip())] + bytext[en.strip()].rstrip() + en[len(en.rstrip()):]; continue
        p = next(((a, b) for a, b in prefix if en.startswith(a) and en[len(a):] in COUNTIES), None)
        if p: out[o] = p[1].rstrip() + ' ' + en[len(p[0]):].lstrip(); continue   # editors drop trailing spaces
        if en.strip() in COUNTIES or len(en.strip()) <= 1 or (en.startswith('<') and en.endswith('>')): continue
        missing.append((o, en))
    mod = {}
    for o, en in t.items():
        if en.strip() in modern: mod[o] = en[:len(en) - len(en.lstrip())] + modern[en.strip()]
    hm = [] if head.get('help_gdi') else [kv.split('=', 1) for kv in head.get('helpmap', '').split()]
    for o in out:                          # help screens use the bitmap font (see HELP_CHARS in lang_check)
        if HELP[0] <= o < HELP[1]:
            for a, b in hm: out[o] = out[o].replace(a, b)
    for o in mod:
        if HELP[0] <= o < HELP[1]:
            for a, b in hm: mod[o] = mod[o].replace(a, b)
    unknown = [hex(o) for o in byoff if o not in t]
    if unknown: sys.exit(f'offsets not in the text list: {unknown}')
    L = {'lang': head['lang'], 'codepage': head.get('codepage', 'cp1252'), 'charset': int(head.get('charset', 0)),
         'font': head.get('font') or None, 'help_gdi': bool(int(head.get('help_gdi', 0))), 'strings': {'%x' % o: out[o] for o in sorted(out)},
         'modern': {'%x' % o: mod[o] for o in sorted(mod)}, 'cave': cave}
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    json.dump(L, open(dst, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=0)
    for o, en in missing: print(f'untranslated {o:x}: {en}')
    print(f'{dst}: {len(out)} strings, {len(mod)} modern-control help lines, {len(cave)} panel texts, '
          f'{len(missing)} untranslated')


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
