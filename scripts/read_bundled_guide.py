"""Extract text from this pinned PDF using only the standard library.

This is a narrowly scoped reader for the supplied FlateDecode/ToUnicode PDF,
not a general PDF implementation. Output stays in ignored data/work/.
"""
from pathlib import Path
import re
import zlib


def extract(path):
    objects = {int(m[1]): m[2] for m in re.finditer(
        rb'(\d+)\s+\d+\s+obj\b(.*?)endobj', path.read_bytes(), re.S)}

    def stream(v):
        h, s = v.split(b'stream', 1)
        s = s.lstrip(b'\r\n').rsplit(b'endstream', 1)[0].rstrip(b'\r\n')
        return zlib.decompress(s) if b'/FlateDecode' in h else s

    for v in list(objects.values()):
        if b'/ObjStm' not in v:
            continue
        d = stream(v)
        first = int(re.search(rb'/First\s+(\d+)', v)[1])
        h = list(map(int, d[:first].split()))
        for i in range(0, len(h), 2):
            end = first + h[i + 3] if i + 3 < len(h) else None
            objects[h[i]] = d[first + h[i + 1]:end]

    def font_map(n):
        font = objects[n]
        ref = re.search(rb'/ToUnicode\s+(\d+)\s+0\s+R', font)
        mapping = {}
        if ref:
            cmap = stream(objects[int(ref[1])])
            for section in re.findall(rb'beginbfchar(.*?)endbfchar', cmap, re.S):
                for a, b in re.findall(rb'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>', section):
                    mapping[int(a, 16)] = bytes.fromhex(b.decode()).decode('utf-16-be')
            for section in re.findall(rb'beginbfrange(.*?)endbfrange', cmap, re.S):
                for a, b, c in re.findall(rb'<(\w+)>\s*<(\w+)>\s*<(\w+)>', section):
                    for x in range(int(a, 16), int(b, 16) + 1):
                        mapping[x] = chr(int(c, 16) + x - int(a, 16))
        return mapping, (2 if b'/Identity-H' in font else 1)

    def unescape(s):
        def sub(m):
            t = m[1]
            if re.fullmatch(rb'[0-7]{1,3}', t):
                return bytes([int(t, 8)])
            return {b'n': b'\n', b'r': b'\r', b't': b'\t', b'b': b'\b',
                    b'f': b'\f', b'\r\n': b'', b'\r': b'', b'\n': b''}.get(t, t)
        return re.sub(rb'\\([0-7]{1,3}|\r\n|.)', sub, s, flags=re.S)

    pages = next(v for v in objects.values() if re.search(rb'/Type\s*/Pages\b', v))
    kids = re.search(rb'/Kids\[(.*?)\]', pages, re.S)[1]
    output = []
    for page_no, page_ref in enumerate(re.findall(rb'(\d+)\s+0\s+R', kids), 1):
        page = objects[int(page_ref)]
        font_section = re.search(rb'/Font\s*<<(.*?)>>', page, re.S)[1]
        fonts = {name: font_map(int(ref)) for name, ref in re.findall(
            rb'/(\w+)\s+(\d+)\s+0\s+R', font_section)}
        contents = int(re.search(rb'/Contents\s+(\d+)\s+0\s+R', page)[1])
        texts = []
        active = b'TT0'
        for block in re.findall(rb'\bBT\b(.*?)\bET\b', stream(objects[contents]), re.S):
            # PDF text state (including the font) persists across BT/ET.
            block = re.sub(rb'/Span\s*<<.*?>>\s*BDC', b'', block, flags=re.S)
            for t in re.finditer(
                rb'/(?P<font>\w+)\s+[.\d]+\s+Tf|\((?P<lit>(?:\\.|[^\\()])*)\)|'
                rb'<(?P<hex>[0-9A-Fa-f]+)>|(?P<nl>\bTD\b|\bTd\b|T\*|\bTm\b)', block, re.S):
                if t['font']:
                    active = t['font']
                elif t['nl']:
                    texts.append('\n')
                else:
                    b = unescape(t['lit']) if t['lit'] is not None else bytes.fromhex(t['hex'].decode())
                    mapping, width = fonts[active]
                    texts.append(''.join(mapping.get(int.from_bytes(b[i:i+width], 'big'),
                                                   b[i:i+width].decode('cp1252', errors='replace'))
                                         for i in range(0, len(b), width)))
            texts.append('\n')
        output.append(f'\n===== PDF PAGE {page_no} =====\n' + ''.join(texts))
    return ''.join(output)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    path = next((root / 'data/extracted').glob('*.pdf'))
    target = root / 'data/work/guide.txt'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(extract(path), encoding='utf-8')
    print(target.relative_to(root))
