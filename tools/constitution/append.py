"""Texts the Constitution of Grenada names, appended by the constitutions work order.

    python tools/constitution/append.py --src DIR [--commit]

1. constitution/enacting-act/: sections 1 and 2 of the Grenada Constitution Act (Cap. 128A; S.I. 1973 No. 2155), the
   enacting part to which the Constitution is the Schedule, from the official revised edition
   (laws.gov.gd ... /1201-cap128a-grenada-constitution-act/download); the text layer of the PDF is read with the
   stdlib-free extract kept in tools/constitution/sources/cap128a-act.txt (lines as printed).
2. foreign/united-kingdom/1948-british-nationality-act/: the British Nationality Act 1948 (11 & 12 Geo. 6 c. 56) as
   enacted, named by sections 94 and 100 of the Constitution, from legislation.gov.uk (Crown copyright, Open
   Government Licence): https://www.legislation.gov.uk/ukpga/Geo6/11-12/56/enacted/data.xml, one file per section
   (sec-NNN.md) and per Schedule (schedule-N.md), numbering and margin notes as in the XML.
3. With --notes: constitution/notes.json (the edition's source and commencement notes, and the transitional
   provisions it prints as "Omitted as spent") and one line about it in constitution/README.md.
4. foreign/united-kingdom/1889-interpretation-act/: the Interpretation Act 1889 (52 & 53 Vict. c. 63) as enacted, named
   in s. 111(12) and (15). legislation.gov.uk publishes it only as a page scan; the text was transcribed from that scan
   and proof-read, so it is not regenerated here: tools/constitution/ukscan.py checks it word by word against a fresh OCR.
5. constitution/original-1973/: the Grenada Constitution Order 1973 (S.I. 1973/2155) as made (the Order, the
   Constitution as its Schedule 1 and the transitional provisions in its Schedule 2), in force 7 February 1974.
   legislation.gov.uk publishes it only as a page scan (uksi_19732155_en.pdf); the text was transcribed from that scan
   and proof-read, so it is not regenerated here: tools/constitution/ukscan.py order1973 checks it against a fresh OCR.
Standard library only.
"""
import argparse, hashlib, os, re, subprocess, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
NS = '{http://www.legislation.gov.uk/namespaces/legislation}'
BNA = 'https://www.legislation.gov.uk/ukpga/Geo6/11-12/56/enacted/data.xml'
CAP = 'https://laws.gov.gd/index.php/chapters/g-120-132/1201-cap128a-grenada-constitution-act/download'


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def fetch(src, url, name):
    path = os.path.join(src, name)
    if not os.path.exists(path):
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=120) as r:
            open(path, 'wb').write(r.read())
    return open(path, 'rb').read()


def text(e):
    return re.sub(r'\s+', ' ', ''.join(e.itertext())).strip()


def lines(e, out):
    """Paragraph lines of a provision: each Text is a line, prefixed by the Pnumber of the P2/P3/P4 that opens it."""
    tag = e.tag.replace(NS, '')
    if tag in ('P2', 'P3', 'P4', 'P5'):
        num = e.find(NS + 'Pnumber')
        label = '(%s) ' % text(num) if num is not None else ''
        first = True
        for c in e:
            if c.tag == NS + 'Pnumber':
                continue
            n0 = len(out)
            lines(c, out)
            if first and len(out) > n0:
                out[n0] = label + out[n0]; first = False
        return
    if tag in ('Text', 'Title') and tag != 'Title':
        t = text(e)
        if t:
            out.append(t)
        return
    if tag in ('Tabular',):
        out.append(text(e)); return
    if tag == 'ListItem':
        n0 = len(out)
        for c in e:
            lines(c, out)
        return
    for c in e:
        if c.tag in (NS + 'Pnumber', NS + 'Title'):
            continue
        lines(c, out)


def bna(src):
    raw = fetch(src, BNA, 'bna1948-enacted.xml')
    root = ET.fromstring(raw)
    folder = os.path.join(ROOT, 'foreign', 'united-kingdom', '1948-british-nationality-act')
    body = root.find('.//' + NS + 'Body')
    files = []
    part = None
    for el in body.iter():
        if el.tag == NS + 'Part':
            part = text(el.find(NS + 'Title')) if el.find(NS + 'Title') is not None else None
        if el.tag != NS + 'P1group':
            continue
        title = text(el.find(NS + 'Title')) if el.find(NS + 'Title') is not None else ''
        for p1 in el.findall(NS + 'P1'):
            num = text(p1.find(NS + 'Pnumber'))
            out = []
            for c in p1:
                if c.tag != NS + 'Pnumber':
                    lines(c, out)
            fn = 'sec-%03d%s.md' % (int(re.match(r'\d+', num).group()), re.sub(r'^\d+', '', num).lower())
            write(os.path.join(folder, fn), '# Section %s\n%s\n%s\n' % (num, title, '\n'.join(out)))
            files.append(('Section ' + num, fn, title))
    for i, s in enumerate(root.findall('.//' + NS + 'Schedule'), 1):
        num = text(s.find(NS + 'Number')) if s.find(NS + 'Number') is not None else 'Schedule %d' % i
        ttl = text(s.find(NS + 'TitleBlock')) if s.find(NS + 'TitleBlock') is not None else ''
        out = []
        lines(s.find(NS + 'ScheduleBody'), out)
        fn = 'schedule-%d.md' % i
        write(os.path.join(folder, fn), '# %s\n%s\n%s\n' % (num, ttl, '\n'.join(out)))
        files.append((num, fn, ttl))
    lt = root.find('.//' + NS + 'LongTitle')
    d = root.find('.//' + NS + 'DateOfEnactment')
    write(os.path.join(folder, 'intro.md'), '# British Nationality Act, 1948\n%s\n%s\n%s\n' % (
        text(lt) if lt is not None else '', text(d) if d is not None else '',
        text(root.find('.//' + NS + 'EnactingText')) if root.find('.//' + NS + 'EnactingText') is not None else ''))
    readme = ['# British Nationality Act, 1948 (11 & 12 Geo. 6 c. 56)', '',
              'Reference text: an Act of the Parliament of the United Kingdom named by sections 94 and 100 of the '
              'Constitution of Grenada (citizenship). Text as enacted, from legislation.gov.uk (Crown copyright, Open '
              'Government Licence v3.0). It is not Grenadian law.', '',
              '- Source: <%s> (sha256 `%s`)' % (BNA, hashlib.sha256(raw).hexdigest()),
              '- Royal assent: 30 July 1948; in force 1 January 1949 (s. 34)', '',
              '| Provision | Heading | File |', '| --- | --- | --- |', '| Long title | | [intro.md](intro.md) |']
    readme += ['| %s | %s | [%s](%s) |' % (a, c, b, b) for a, b, c in files]
    write(os.path.join(folder, 'README.md'), '\n'.join(readme) + '\n')
    return folder, len(files)


def act(src):
    raw = fetch(src, CAP, 'cap128a.pdf')
    t = open(os.path.join(ROOT, 'tools', 'constitution', 'sources', 'cap128a-act.txt'), encoding='utf-8').read()
    secs = re.split(r'\n(?=\d+\.\s{2,}\S)', t.strip())
    head, secs = secs[0], secs[1:]
    folder = os.path.join(ROOT, 'constitution', 'enacting-act')
    for s in secs:
        first, rest = s.split('\n', 1)
        n, cap = re.match(r'(\d+)\.\s+(.*)', first).groups()
        paras = re.split(r'\n(?=\(\d+\))', rest.strip())
        body = '\n'.join(re.sub(r'\s*\n\s*', ' ', p).strip() for p in paras)
        write(os.path.join(folder, 'sec-%03d.md' % int(n)), '# Section %s\n%s\n%s\n' % (n, cap.strip(), re.sub(r'\s{2,}', ' ', body)))
    write(os.path.join(folder, 'README.md'),
          '# Grenada Constitution Act (Cap. 128A), sections 1 and 2\n\nThe enacting part of Cap. 128A (S.I. 1973 No. 2155, '
          'the Grenada Constitution Order 1973), to which the Constitution in ../ is the Schedule. Official revised '
          'edition from laws.gov.gd: <%s> (sha256 `%s`). The Order\'s other transitional provisions are held in '
          '../transitional-*.md.\n\n- [sec-001.md](sec-001.md) Short title and commencement\n'
          '- [sec-002.md](sec-002.md) Revocations and establishment of Constitution\n' % (CAP, hashlib.sha256(raw).hexdigest()))
    return folder, len(secs)


NOTES = {
    "status": [
        {"provision": "Transitional provision 1(3)", "state": "spent", "by": "Revised edition (Cap. 128A): \"Omitted as spent\"", "date": "", "source": CAP},
        {"provision": "Transitional provision 2 (Parliament)", "state": "spent", "by": "Revised edition (Cap. 128A): \"Omitted as spent\"", "date": "", "source": CAP},
        {"provision": "Transitional provision 3 (First Cabinet)", "state": "spent", "by": "Revised edition (Cap. 128A): \"Omitted as spent\"", "date": "", "source": CAP},
    ],
    "notes": [
        {"provision": "Grenada Constitution Act (whole)", "note": "[S.I. 2155 of 1973.] [7th February, 1974.]", "source": CAP},
        {"provision": "Section 1(2) of the Act; section 2(2) of the Act", "note": "This Act came into force on 7th February, 1974; the Constitution set out in the Schedule comes into force on the 7th day of February, 1974.", "source": CAP},
    ],
}
NOTES_LINE = ('Notes from the revised edition (source and commencement notes; transitional provisions omitted as spent): '
              '[notes.json](notes.json). Enacting sections 1-2 of Cap. 128A: [enacting-act/](enacting-act/README.md).')


def notes():
    import json
    write(os.path.join(ROOT, 'constitution', 'notes.json'), json.dumps(NOTES, ensure_ascii=False, indent=2) + '\n')
    r = os.path.join(ROOT, 'constitution', 'README.md')
    t = open(r, encoding='utf-8').read()
    if NOTES_LINE not in t:
        write(r, t.rstrip('\n') + '\n\n' + NOTES_LINE + '\n')


def commit(paths, author, date, msg):
    name, mail = author[:-1].split(' <')
    env = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=mail, GIT_AUTHOR_DATE=date,
               GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='grenada-law@lexifina.com')
    env.pop('GIT_COMMITTER_DATE', None)
    git = ['git', '-C', ROOT, '-c', 'user.name=Lexifina', '-c', 'user.email=grenada-law@lexifina.com']
    subprocess.run(git + ['add', '--sparse'] + paths + ['tools/constitution'], check=True)
    subprocess.run(git + ['commit', '-q', '-m', msg], check=True, env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--commit', action='store_true')
    ap.add_argument('--notes', action='store_true', help='only constitution/notes.json and its README line')
    a = ap.parse_args()
    os.makedirs(a.src, exist_ok=True)
    if a.notes:
        notes()
        if a.commit:
            commit(['constitution/notes.json', 'constitution/README.md'], 'Laws of Grenada revised edition <cap-128a-notes@laws.gov.gd.invalid>',
                   '1974-02-07T12:00:00-0400', 'Constitution: revised-edition notes (notes.json)\n\nSource and commencement notes '
                   'of Cap. 128A and the transitional provisions the edition omits as spent.\n\nIn-force: 1974-02-07\n'
                   'Source: %s\nKind: documentation\n' % CAP)
        return
    f, n = act(a.src); print('act', n)
    if a.commit:
        commit(['constitution/enacting-act'], 'Grenada Constitution Order 1973 <si-1973-2155@laws.gov.gd.invalid>',
               '1974-02-07T12:00:00-0400', 'Grenada Constitution Act (Cap. 128A): enacting sections 1 and 2\n\n'
               'The two sections to which the Constitution is the Schedule, from the official revised edition.\n\n'
               'In-force: 1974-02-07\nSource: %s\nKind: constitution\n' % CAP)
    f, n = bna(a.src); print('bna', n)
    if a.commit:
        commit(['foreign/united-kingdom/1948-british-nationality-act'], 'British Nationality Act 1948 <ukpga-1948-56@legislation.gov.uk.invalid>',
               '1970-01-01T12:00:00+0000', 'British Nationality Act 1948 (reference text named by the Constitution)\n\n'
               'As enacted, %d sections and schedules, from legislation.gov.uk; named by ss. 94 and 100 of the '
               'Constitution of Grenada.\n\nIn-force: 1949-01-01\nSource: %s\nKind: reference\n'
               'Date-note: author date clamped to 1970-01-01; true date 1949-01-01\n' % (n, BNA))


if __name__ == '__main__':
    main()
