"""Check the transcription of a United Kingdom instrument that legislation.gov.uk publishes only as a page scan.

Held (see the folder's README.md):
  foreign/united-kingdom/1889-interpretation-act/   Interpretation Act 1889 (52 & 53 Vict. c. 63), named in s. 111(12), (15).
The text was transcribed from the official scan (legislation.gov.uk, The National Archives) and is checked here
against a fresh OCR of that scan, word by word (letters and digits, lower case; added '#' heading lines skipped).
The differences printed should be OCR misreadings only.

Run from the repository root:
  python -X utf8 tools/constitution/ukscan.py [ia1889]
Needs Python 3.10+, pypdfium2 and Tesseract (set TESSERACT to its path, TESSDATA_PREFIX for its data, if not on PATH).
"""
import csv
import difflib
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

SCANS = {
    'ia1889': {'url': 'https://www.legislation.gov.uk/ukpga/Vict/52-53/63/pdfs/ukpga_18890063_en.pdf',
               'dir': 'foreign/united-kingdom/1889-interpretation-act', 'pages': (1, 13), 'margin': 'outer'},
    'order1973': {'url': 'https://www.legislation.gov.uk/uksi/1973/2155/pdfs/uksi_19732155_en.pdf',
                  'dir': 'constitution/original-1973', 'pages': (1, 73), 'margin': 'column',
                  'files': ['order-preamble', 'order-sec-001', 'order-sec-002', 'preamble']
                  + ['sec-%03d' % i for i in range(1, 112)] + ['schedule-1', 'schedule-2', 'schedule-3']
                  + ['transitional-%d' % i for i in range(1, 6)]},
}
TESS = os.environ.get('TESSERACT', 'tesseract')


def ocr_page(pdf_path, i, scale):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(pdf_path)
    bm = doc[i].render(scale=scale, grayscale=True)
    w, h, stride, buf = bm.width, bm.height, bm.stride, bytes(bm.buffer)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'p.pgm')
        with open(p, 'wb') as fh:
            fh.write(b'P5\n%d %d\n255\n' % (w, h) + b''.join(buf[y * stride:y * stride + w] for y in range(h)))
        subprocess.run([TESS, p, os.path.join(d, 'p'), '-l', 'eng', '--psm', '4', '-c', 'tessedit_create_tsv=1',
                        '-c', 'tessedit_create_txt=0'], capture_output=True, env=dict(os.environ, OMP_THREAD_LIMIT='1'))
        rows = list(csv.DictReader(io.open(os.path.join(d, 'p.tsv'), encoding='utf8'), delimiter='\t',
                                   quoting=csv.QUOTE_NONE))
    return w, [r for r in rows if (r.get('text') or '').strip()]


def body_words(rows, width, margin, odd):
    """The body column's words in reading order. Old Acts print the section headings in the outer margin (right on
    odd pages, left on even ones): words wholly in the outer fifth of the page are dropped."""
    lines = {}
    if margin == 'column':
        # margin notes sit just outside a justified column: find the column edge from the lines' ends
        grp = {}
        for r in rows:
            if r.get('level') == '5':
                grp.setdefault((r['block_num'], r['par_num'], r['line_num']), []).append(r)
        st = sorted(min(int(r['left']) for r in g) for g in grp.values() if len(g) > 4) or [0]
        en = sorted(max(int(r['left']) + int(r['width']) for r in g) for g in grp.values() if len(g) > 4) or [width]
        lm, rm = st[int(len(st) * 0.3)], en[int(len(en) * 0.7)]
        span = int(width * 0.525)
        lm, rm = (lm, min(rm, lm + span)) if odd else (max(lm, rm - span), rm)
    for r in rows:
        l, w = int(r['left']), int(r['width'])
        if margin == 'column' and ((odd and l > rm + 5) or (not odd and l + w < lm - 5)):
            continue
        if margin == 'outer' and ((odd and l >= width * 0.80) or (not odd and l + w <= width * 0.20)):
            continue
        key = (int(r['block_num']), int(r['par_num']), int(r['line_num']))
        lines.setdefault(key, []).append((int(r['top']), l, r['text']))
    out = sorted((min(t for t, _, _ in ws), ' '.join(x for _, _, x in sorted(ws, key=lambda z: z[1])))
                 for ws in lines.values())
    return '\n'.join(t for _, t in out)


def words(t):
    return re.findall(r'[a-z0-9]+', re.sub(r'-\s*\n\s*', '', t).lower())


def main():
    names = sys.argv[1:] or list(SCANS)
    for name in names:
        s = SCANS[name]
        raw = urllib.request.urlopen(urllib.request.Request(s['url'], headers={'User-Agent': 'Mozilla/5.0'}),
                                     timeout=300).read()
        print(name, 'sha256', hashlib.sha256(raw).hexdigest())
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as fh:
            fh.write(raw)
        import pypdfium2 as pdfium
        n = len(pdfium.PdfDocument(fh.name))
        a, b = s['pages'] or (1, n)
        text = []
        for i in range(a - 1, b):
            w, rows = ocr_page(fh.name, i, 3.0)
            text.append(body_words(rows, w, s['margin'], (i + 1) % 2 == 1))
        os.unlink(fh.name)
        tr = []
        for f in [x + '.md' for x in s['files']] if 'files' in s else sorted(os.listdir(s['dir'])):
            if f.endswith('.md') and f != 'README.md':
                t = open(os.path.join(s['dir'], f), encoding='utf8').read()
                tr += words('\n'.join(l for l in t.split('\n') if not l.startswith('#')))
        ocr = words('\n'.join(text))
        sm = difflib.SequenceMatcher(None, ocr, tr, autojunk=False)
        # the scan holds more than the transcription (page headers):
        # report how much of the transcription the scan matches, and the differences inside the matched stretch
        blocks = [m for m in sm.get_matching_blocks() if m.size]
        matched = sum(m.size for m in blocks)
        print(f'{name}: transcription {len(tr)} words, {matched} matched in order with the scan '
              f'({matched / max(len(tr), 1):.4f})')
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op != 'equal' and j2 > j1:
                print(' ', op, ' '.join(ocr[i1:i2])[:70], '->', ' '.join(tr[j1:j2])[:70])


if __name__ == '__main__':
    main()
