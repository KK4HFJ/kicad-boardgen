"""Build the PCBWay packages, the shared-project folder and case-inputs.md. Needs PyMuPDF (pip install pymupdf).
Run from cmt-fastclock/, after a full `run.py cmt-fastclock`:
    python gen/renders.py rev3
    python gen/renders.py rev3 --assembly
    python gen/packages.py rev3
Writes out/packages/: cmt-fastclock_PCBWay_assembled.zip (A), cmt-fastclock_bare-board_DIY.zip (B),
shared-project/, cmt-fastclock.step, case-inputs.md, partgen-case-draft.json. Nothing is uploaded anywhere."""
import os, re, sys, csv, json, shutil, subprocess, zipfile, importlib.util, html, glob

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NAME = 'cmt-fastclock'
REV = sys.argv[1] if len(sys.argv) > 1 else 'rev3'
OUT = os.path.join(HERE, 'out')
PK = os.path.join(OUT, 'packages')
CLI = os.path.join(os.environ.get('KICAD_DIR', os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'KiCad', '10.0')), 'bin', 'kicad-cli.exe')
DATE = '2026-12-21'
# Goes into every package. Set it to '' once a board has been built and tested.
NOT_BUILT = ('> **NOT BUILT YET.** This design has passed every check, but nobody has made one and powered it up. '
             'Please do not order it until the project page says that a board has been built and tested.\n\n')
NOT_BUILT_HTML = '<p><b>NOT BUILT YET.</b> Nobody has made this board and powered it up. Please do not order it yet.</p>' if NOT_BUILT else ''
W, H = 130.0, 134.0
spec = importlib.util.spec_from_file_location('bomdata', os.path.join(HERE, 'gen', 'bomdata.py'))
bd = importlib.util.module_from_spec(spec); spec.loader.exec_module(bd)
import pymupdf

REND = os.path.join(OUT, f'renders-{REV}')
GERBERS = os.path.join(OUT, f'{NAME}-gerbers.zip')
ASSY = os.path.join(REND, f'{NAME}-assembly-top.pdf')
for p, how in ((GERBERS, f'python tools/boardgen/run.py {NAME}   (the full run, from the main folder: running a single check retires the zip)'),
               (os.path.join(REND, f'{NAME}-top.png'), f'python gen/renders.py {REV}'),
               (ASSY, f'python gen/renders.py {REV} --assembly')):
    if not os.path.exists(p):
        raise SystemExit(f'No current {os.path.basename(p)}. First run: {how}')


def nat(r):
    return (''.join(c for c in r if c.isalpha()), int(''.join(c for c in r if c.isdigit()) or 0))


def board_rows():
    """BOM rows from the BOM run.py wrote (grouped from KiCad's netlist): board parts and panel parts."""
    rows = list(csv.reader(open(os.path.join(OUT, f'{NAME}-bom.csv'), encoding='utf-8')))
    hdr = rows[1]; out = []
    for r in rows[2:]:
        d = dict(zip(hdr, r))
        d['refs'] = d['Designators'].split()
        d['x'] = bd.EXTRA.get((d['Value'], d['Footprint / mounting'])) or bd.EXTRA.get((d['Value'], '')) or {}
        out.append(d)
    return out


def centroid(path):
    """KiCad position file, all footprints (THT included), origin = board lower-left corner, y up, mm."""
    tmp = os.path.join(OUT, 'pkgtmp'); os.makedirs(tmp, exist_ok=True)
    s = open(os.path.join(HERE, f'{NAME}.kicad_pcb'), encoding='utf-8').read()
    i = s.index('(setup') + len('(setup')
    s = s[:i] + '\n\t\t(aux_axis_origin 50 %g)' % (50 + H) + s[i:]          # board lower-left corner
    open(os.path.join(tmp, 'c.kicad_pcb'), 'w', encoding='utf-8').write(s)
    raw = os.path.join(tmp, 'pos.csv')
    subprocess.run([CLI, 'pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--use-drill-file-origin',
                    '-o', raw, os.path.join(tmp, 'c.kicad_pcb')], capture_output=True, check=True)
    rows = list(csv.reader(open(raw, encoding='utf-8')))
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Val', 'Package', 'Mid X', 'Mid Y', 'Rotation', 'Layer'])
        for r in sorted(rows[1:], key=lambda r: nat(r[0])):
            w.writerow([r[0], r[1], r[2], '%.3f' % float(r[3]), '%.3f' % float(r[4]), '%g' % float(r[5]), 'Top'])
    shutil.rmtree(tmp)
    return [r[0] for r in rows[1:]]


def pcbway_bom(path, cent):
    rows = []
    for r in board_rows():                   # one line per MPN (the terminal blocks have different values)
        if r['Type'] != 'Thru-hole':
            continue
        same = [q for q in rows if q['x'].get('MPN') and q['x'].get('MPN') == r['x'].get('MPN')]
        if same:
            same[0]['refs'] = sorted(same[0]['refs'] + r['refs'], key=nat)
        else:
            rows.append(r)
    sock = {ref: s for s in bd.SOCKETS for ref in s[1]}
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Item', 'Designator', 'Qty', 'Manufacturer', 'MPN', 'Description', 'Package', 'Type'])
        n = 0
        for r in rows:
            x = r['x']; n += 1
            desc = x.get('Description', r['Value'])
            if r['refs'][0] in sock:
                desc += '. Insert into the IC socket after soldering (socket line below); pin 1 to the notch'
            w.writerow([n, ','.join(r['refs']), len(r['refs']), x.get('Manufacturer', ''), x.get('MPN', ''),
                        desc, x.get('Package', ''), 'THT'])
        for pins, refs, mpn, mou, dk, jam in bd.SOCKETS:
            n += 1
            w.writerow([n, ','.join(refs), len(refs), 'TE Connectivity', mpn,
                        'IC socket DIP-%d 0.3 in, open frame, tin. Solder at the IC position (same designator), '
                        'notch to the silkscreen notch; the IC goes in after' % pins, 'DIP-%d socket' % pins, 'THT'])
    placed = sorted({ref for r in rows for ref in r['refs']}, key=nat)
    assert placed == sorted(cent, key=nat), ('BOM / centroid designators differ',
                                             set(placed) ^ set(cent))
    return rows


def reader_bom(csv_path, pdf_path):
    rows = sorted(board_rows(), key=lambda r: r['Type'] != 'Thru-hole')          # board parts first, then the panel's
    cols = ['Item', 'Qty', 'Designators', 'Value', 'Description', 'Manufacturer', 'MPN', 'Mouser #', 'DigiKey #',
            'Jameco # (check)', 'Notes']
    out = []
    for r in rows:
        x = r['x']; board = r['Type'] == 'Thru-hole'
        note = x.get('Notes', '') if board else (x.get('Notes') or r['Notes'])
        if r['Value'] == '12V DC jack':
            note = 'OPTIONAL. ' + note
        out.append([r['Qty'], ' '.join(r['refs']), r['Value'], x.get('Description', r['Description']),
                    x.get('Manufacturer', ''), x.get('MPN', ''), x.get('Mouser', ''), x.get('DigiKey', ''),
                    '' if not board else bd.JAMECO.get(r['Value'], 'not stocked' if r['Value'] in ('CD40192BE', 'SC10-21EWA') else ''),
                    ('' if board else 'PANEL PART: ') + note])
    for pins, refs, mpn, mou, dk, jam in bd.SOCKETS:
        out.append([len(refs), ' '.join(refs) + ' (sockets)', 'DIP-%d socket' % pins,
                    'IC socket DIP-%d, 0.3 in, open frame' % pins, 'TE Connectivity', mpn, mou, dk, jam,
                    'solder the socket, then plug the IC in'])
    a = bd.ADAPTER
    out.append([1, '(off-board)', '12 V 1 A adapter', a['Description'], a['Manufacturer'], a['MPN'], a['Mouser'],
                a['DigiKey'], a['Jameco'], 'OPTIONAL, for J7: ' + a['Notes']])
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow([bd.TITLE + ' Distributor numbers looked up ' + DATE + '; Jameco numbers from jameco.com search results, check each.'])
        w.writerow(cols)
        for i, r in enumerate(out, 1):
            w.writerow([i] + r)
    # PDF
    th = ''.join('<th>%s</th>' % html.escape(c) for c in cols)
    trs = ['<tr>' + ''.join('<td>%s</td>' % html.escape(str(c)) for c in [i] + r) + '</tr>' for i, r in enumerate(out, 1)]
    nb = sum(r['Type'] == 'Thru-hole' for r in rows)
    nr = next(i for i, r in enumerate(rows) if r['refs'][0].startswith('R'))      # page 2 starts at the resistors
    table = lambda title, part: f'<h2>{title}</h2><table><tr>{th}</tr>{"".join(part)}</table>'
    body = (f'<h1>Chilkoot fast clock, {REV}: parts list</h1>'
            f'{NOT_BUILT_HTML}<p>Running the Railroad, Book Six. Board parts are through-hole. Panel parts (pot and switches) are wired '
            f'to the screw terminals J2-J6. Mouser and DigiKey numbers looked up {DATE}; Jameco numbers come from '
            f'jameco.com search results, so check each on its page (Jameco has no CD40192 or SC10-21EWA: get those from '
            f'Mouser). J7 and the wall adapter are optional: power the clock from J1 or from J7.</p>'
            + table('On the board: capacitors, diodes, displays and connectors', trs[:nr]))
    body2 = (NOT_BUILT_HTML + table('On the board: resistors and chips', trs[nr:nb])
             + table('Panel parts, IC sockets and wall adapter', trs[nb:]))
    pages = pdf_html(pdf_path, body, body2, landscape=True, font=6.2)
    assert pages == 2, 'parts list runs to %d pages' % pages
    return out


CSS = """
body {font-family: sans-serif; font-size: %(f)spt;}
h1 {font-size: 13pt; margin: 0 0 4pt 0;} h2 {font-size: 10pt; margin: 8pt 0 2pt 0;}
p, li {margin: 2pt 0;}
table {border-collapse: collapse;} td, th {border: 0.5pt solid #888; padding: 1.5pt 2.5pt; vertical-align: top;}
th {background-color: #e8e8e8;}
"""


def pdf_html(path, *bodies, landscape=False, font=9.0):
    """Each body starts on a new page."""
    r = pymupdf.paper_rect('letter-l' if landscape else 'letter')
    where = r + (28, 28, -28, -28)
    wr = pymupdf.DocumentWriter(path)
    pages = 0
    for body in bodies:
        story = pymupdf.Story(html=body, user_css=CSS % {'f': font})
        more = True
        while more:
            dev = wr.begin_page(r)
            more, _ = story.place(where)
            story.draw(dev)
            wr.end_page(); pages += 1
    wr.close()
    return pages


BUILD_ORDER = """<h1>Chilkoot fast clock, {rev}: build order</h1>
{warn_html}
<p>One page. Low parts first so the board lies flat while you solder; displays last. Check each part against the
assembly drawing (designators, pin 1, polarity) before you solder it.</p>
<ol>
<li><b>IC sockets</b> (U1-U11): 8 x 16-pin, 2 x 14-pin, 1 x 8-pin. Notch to the silkscreen notch. Solder two corner
pins, check the socket is flat, then the rest. Do not plug the ICs in yet.</li>
<li><b>Resistors</b>: R9-R36 1k (28, segment resistors), R8 1.5k, R1 R3 R4 10k, R2 62k, R5 R6 R37 100k, R7 1M.
Not polarized.</li>
<li><b>Diodes</b> D1-D4 1N4148: band to the silkscreen bar (K).</li>
<li><b>Ceramic capacitors</b>: C6-C18 0.1 uF, C3 0.01 uF, C5 1 nF. Not polarized. Then the film capacitor
C2 0.1 uF.</li>
<li><b>Electrolytics</b>: C4 10 uF, C1 100 uF. Long lead (+) to the "+" pad; the stripe on the can is minus.</li>
<li><b>Screw terminals</b> J1-J6, wire entries facing the board edge. Optional: <b>J7</b> DC jack, mouth flush with
the right edge.</li>
<li><b>Colon LEDs</b> D5 D6 (red 5 mm): flat side / short lead to the flat on the silkscreen. Stand them so their
tops are level with the display faces (about 10.5 mm above the board) if the case has a window over the digits.</li>
<li><b>Power check, no chips</b>: 12 V on J1 (+ and -) or J7. Measure 12 V between pin 16 and pin 8 of a 16-pin
socket, pin 14 and pin 7 of a 14-pin socket, pin 8 and pin 1 of U1. Power off.</li>
<li><b>Chips</b> (CMOS: touch ground first): U1 NE555P, U10 CD4081BE, U11 CD40106BE, U2-U5 CD40192BE, U6-U9
CD4511BE. Pin 1 (dot or notch) to the socket notch.</li>
<li><b>Displays last</b> DS1-DS4 (SC10-21EWA): "DP" corner to the bottom edge, pin 1 bottom left. Press flat on
the board, solder.</li>
<li><b>Panel parts</b>, wired to the terminals: RUN/STOP toggle to J2, START OF DAY button to J3, MINUTE button to J4,
FAST momentary SPDT to J5 (NC / COM / NO), 100k RATE pot to J6 (end / wiper / end; the wiper and one end are tied
on the board).</li>
<li><b>Test</b>: power up. It shows 7:00. START OF DAY loads 7:00, MINUTE adds a minute, RUN/STOP stops and starts
it, FAST runs it fast while held. Set the rate with the pot (about 4:1 near the middle).</li>
</ol>
<p>No conformal coating. Board design CC BY 4.0. Running the Railroad, Book Six: kk4hfj.com/?p=chilkoot</p>
"""


def build_order_parts():
    """Every designator the build order names, with ranges such as C6-C18 written out."""
    refs = set()
    for a, m, b, n in re.findall(r'\b([A-Z]+)(\d+)(?:-([A-Z]+)(\d+))?\b', re.sub(r'<[^>]+>', ' ', BUILD_ORDER)):
        refs |= {f'{a}{i}' for i in range(int(m), int(n or m) + 1)} if b in ('', a) else set()
    return refs


README_A = """# cmt-fastclock_PCBWay_assembled ({rev}, {date})

{warn}Turnkey through-hole assembly package for the Chilkoot fast clock (Running the Railroad, Book Six).
Board: 130 x 134 mm, 2 layers.

## Where to upload on pcbway.com

**PCB Assembly** (not the plain PCB order), **Turnkey** (PCBWay buys the parts):

1. Board file: upload `{name}-gerbers.zip` (Gerber RS-274X + Excellon drill).
2. Board settings: **2 layers, 1.6 mm, HASL lead-free, green solder mask, white silkscreen**, 1 oz copper,
   130 x 134 mm.
3. Assembly: **Turnkey**, **top side**, **through-hole only** (no SMD parts on this board). Number of unique parts
   and of THT pins: see the BOM.
4. BOM: `{name}_PCBWay_BOM.csv`. Centroid / pick-and-place: `{name}_centroid.csv`.
5. Attach `{name}-assembly-top.pdf` and `ASSEMBLY-NOTES.txt` in the order remarks.

## Files

| File | What it is |
|---|---|
| `{name}-gerbers.zip` | Gerbers (F/B copper, mask, silkscreen, outline) + drill file + drill map |
| `{name}_PCBWay_BOM.csv` | Item, Designator, Qty, Manufacturer, MPN, Description, Package, Type. All THT. Designators match the centroid. IC sockets are listed with the IC designators they go under. |
| `{name}_centroid.csv` | KiCad position file, every footprint (THT included, mounting holes excluded). Origin: the board's lower-left corner, x right, y up, mm. Positions are KiCad footprint origins: for DIP sockets, terminal blocks, LEDs and J7 that is pin 1, not the body center. |
| `{name}-assembly-top.pdf` | Top assembly drawing: designators, pin-1 marks, electrolytic +, LED flats, display orientation (DP corner down), J7 edge position. The same marks are on the silkscreen. |
| `ASSEMBLY-NOTES.txt` | Sockets, off-board panel parts, no conformal coat |

Not in this package: the panel pot and switches (wired to the terminals by the builder, see ASSEMBLY-NOTES).

Shared project: these files are laid out for a PCBWay Shared Project, but no shared project has been created.
Design CC BY 4.0.
"""

README_B = """# cmt-fastclock_bare-board_DIY ({rev}, {date})

{warn}Bare boards plus everything a reader needs to build the Chilkoot fast clock (Running the Railroad, Book Six).
Board: 130 x 134 mm, 2 layers, all parts through-hole.

## Where to upload on pcbway.com

**PCB order** (the standard PCB prototype page, not PCB Assembly):

1. Upload `{name}-gerbers.zip` (Gerber RS-274X + Excellon drill).
2. Settings: **2 layers, 1.6 mm, HASL lead-free, green solder mask, white silkscreen**, 1 oz copper,
   130 x 134 mm. Quantity 5 is the usual minimum.
3. Buy the parts from the reader BOM (Mouser or DigiKey; Jameco where it stocks them).

## Files

| File | What it is |
|---|---|
| `{name}-gerbers.zip` | The same Gerbers and drill file as the assembled package |
| `{name}_reader-BOM.csv`, `.pdf` | Parts with Mouser, DigiKey and (where stocked) Jameco numbers, IC sockets, panel parts, the optional DC jack and 12 V adapter |
| `{name}-assembly-top.pdf` | Assembly drawing: designators, pin 1, +, LED flats, display orientation, J7 position |
| `BUILD-ORDER.pdf` | One page: sockets and resistors first, displays last, power checks, test |

Power: 12 V DC regulated, about 0.3 A, on J1 (screw terminal, + and -) **or** J7 (2.1 mm jack, center
positive). They are in parallel: use one.

Shared project: these files are laid out for a PCBWay Shared Project, but no shared project has been created.
Design CC BY 4.0.
"""

NOTES_A = """ASSEMBLY NOTES - Chilkoot fast clock {rev} ({date})

1. IC SOCKETS: YES. Solder the DIP sockets (TE 1-2199298-4 16-pin x8, -3 14-pin x2, -2 8-pin x1, see the
   BOM) at U1-U11, notch to the silkscreen notch, then insert the ICs (pin 1 to the notch). Do not solder
   the ICs directly. The CMOS chips are static sensitive: handle with ESD precautions.
2. PANEL PARTS ARE OFF-BOARD. The rate pot and the four switches (Run/Stop, Start of Day, Minute, Fast) are
   not on this board and not in the BOM: the builder mounts them in the case and wires them to the screw
   terminals J2-J6. Nothing to mount flush for them. J1-J6 terminal blocks: wire entries facing the board edge.
3. J7 (DC jack, PJ-063AH): mouth flush with the board's right edge, body flat on the board.
4. Displays DS1-DS4: seated flat on the board, decimal point ("DP" on the silkscreen) toward the bottom edge.
5. Colon LEDs D5 D6: flat (cathode) to the silkscreen flat; leave about 2 mm of lead under the LED body.
6. Electrolytics C1 C4: + lead to the "+" pad.
7. NO CONFORMAL COATING. No washing agents that could get into the sockets or terminal blocks.
8. Lead-free solder, leads trimmed to 2 mm or less on the bottom.
"""

DESC = """# Chilkoot Mining & Timber fast clock (no microcontroller)

{warn}A four-digit model railroad fast clock built from plain CMOS logic: a 555 sets the pace, four CD40192 counters
count the minutes and hours, and four CD4511 drivers light 1-inch red LED digits with a blinking-free colon.
It runs from **12 V DC**, shows **1:00 to 12:59**, and **comes up at 7:00** on power-up, so an operating
session starts at seven in the morning. A Start of Day button sends it back to 7:00, Minute adds one minute,
Run/Stop pauses it, and Fast runs it quickly to set the time. A panel pot sets the rate (about 2.6:1 to 6.5:1,
4:1 near the middle).

From **Running the Railroad, Book Six**, the addendum "A Fast Clock Without a Computer". The book points to
**kk4hfj.com/?p=chilkoot** for these files.

All parts are through-hole on a 130 x 134 mm two-layer board, with DIP sockets for every chip. The pot and
switches mount in your case and wire to screw terminals. Power comes in on a screw terminal or a 2.1 mm DC jack
(center positive).

A photo of a built clock will be added here.

License: CC BY 4.0.
"""


def main():
    if os.path.exists(PK):
        shutil.rmtree(PK)
    A = os.path.join(PK, f'{NAME}_PCBWay_assembled'); B = os.path.join(PK, f'{NAME}_bare-board_DIY')
    S = os.path.join(PK, 'shared-project')
    for d in (A, B, S, os.path.join(S, 'images')):
        os.makedirs(d)
    fmt = dict(rev=REV, date=DATE, name=NAME, warn=NOT_BUILT, warn_html=NOT_BUILT_HTML)
    if NOT_BUILT:
        for d in (A, B, S):
            open(os.path.join(d, 'NOT-BUILT-YET.txt'), 'w', encoding='utf-8', newline='\n').write(NOT_BUILT.strip('> \n').replace('*', '') + '\n')
    # A
    shutil.copy2(GERBERS, A); shutil.copy2(ASSY, A)
    cent = centroid(os.path.join(A, f'{NAME}_centroid.csv'))
    pcbway_bom(os.path.join(A, f'{NAME}_PCBWay_BOM.csv'), cent)
    open(os.path.join(A, 'ASSEMBLY-NOTES.txt'), 'w', encoding='utf-8', newline='\n').write(NOTES_A.format(**fmt))
    open(os.path.join(A, 'README.md'), 'w', encoding='utf-8', newline='\n').write(README_A.format(**fmt))
    # B
    shutil.copy2(GERBERS, B); shutil.copy2(ASSY, B)
    reader_bom(os.path.join(B, f'{NAME}_reader-BOM.csv'), os.path.join(B, f'{NAME}_reader-BOM.pdf'))
    left_out = set(cent) - build_order_parts()
    assert not left_out, f'the build order leaves out {sorted(left_out, key=nat)}'
    pages = pdf_html(os.path.join(B, 'BUILD-ORDER.pdf'), BUILD_ORDER.format(**fmt), font=8.6)
    assert pages == 1, 'build order runs to %d pages' % pages
    open(os.path.join(B, 'README.md'), 'w', encoding='utf-8', newline='\n').write(README_B.format(**fmt))
    # shared project
    for f in (f'{NAME}-gerbers.zip',):
        shutil.copy2(os.path.join(A, f), S)
    for f in (f'{NAME}_PCBWay_BOM.csv', f'{NAME}_centroid.csv', 'ASSEMBLY-NOTES.txt', f'{NAME}-assembly-top.pdf'):
        shutil.copy2(os.path.join(A, f), S)
    for f in (f'{NAME}_reader-BOM.csv', f'{NAME}_reader-BOM.pdf', 'BUILD-ORDER.pdf'):
        shutil.copy2(os.path.join(B, f), S)
    open(os.path.join(S, 'DESCRIPTION.md'), 'w', encoding='utf-8', newline='\n').write(DESC.format(**fmt))
    open(os.path.join(S, 'TITLE.txt'), 'w', encoding='utf-8', newline='\n').write(
        ('NOT BUILT YET - ' if NOT_BUILT else '') + 'Chilkoot fast clock: a 1-inch LED model railroad fast clock with no microcontroller (12 V, CD40192/CD4511)\n')
    open(os.path.join(S, 'LICENSE.txt'), 'w', encoding='utf-8', newline='\n').write(
        'Chilkoot Mining & Timber fast clock, board design and documentation\n'
        'Running the Railroad, Book Six - kk4hfj.com/?p=chilkoot\n\n'
        'Licensed under the Creative Commons Attribution 4.0 International License (CC BY 4.0).\n'
        'You may share and adapt it for any purpose, including commercially, if you give appropriate credit,\n'
        'link to the license, and say whether you made changes.\n'
        'License text: https://creativecommons.org/licenses/by/4.0/legalcode\n')
    for v in ('top', 'iso'):
        shutil.copy2(os.path.join(REND, f'{NAME}-{v}.png'), os.path.join(S, 'images', f'{NAME}-render-{v}.png'))
    d = pymupdf.open(os.path.join(OUT, f'{NAME}-schematic.pdf'))           # KiCad schematic -> PNG
    pg = d[0]; z = 2400 / max(pg.rect.width, pg.rect.height) * 1.6
    pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False).save(os.path.join(S, 'images', f'{NAME}-schematic.png'))
    for f in glob.glob(os.path.join(OUT, 'fritzing', '*_breadboard.png')):
        shutil.copy2(f, os.path.join(S, 'images', 'fritzing-' + os.path.basename(f)))
    # STEP (full board with models) and the case inputs, beside the packages and in the shared project
    step = os.path.join(OUT, 'step', f'{NAME}.step')
    subprocess.run([CLI, 'pcb', 'export', 'step', '-f', '--subst-models', '-o', step,
                    os.path.join(HERE, f'{NAME}.kicad_pcb')], capture_output=True, check=True)
    for d in (PK, S):
        shutil.copy2(step, d)
        for f in ('case-inputs.md', 'partgen-case-draft.json'):
            shutil.copy2(os.path.join(HERE, 'case', f), d)
    # zips (one top folder each)
    for d in (A, B):
        z = d + '.zip'
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(os.listdir(d)):
                zf.write(os.path.join(d, f), os.path.join(os.path.basename(d), f))
        print('zip', z, sorted(os.listdir(d)))
    print('shared-project', sorted(os.listdir(S)), sorted(os.listdir(os.path.join(S, 'images'))))


if __name__ == '__main__':
    main()
