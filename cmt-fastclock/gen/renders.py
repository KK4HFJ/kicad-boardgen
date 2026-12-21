"""Renders for the case design: python gen/renders.py <rev>  ->  out/renders-<rev>/

Run with KiCad's python (it needs pcbnew for the dimensioned drawing):
  - orthographic 3D renders: top, bottom, front, left, plus one iso view (kicad-cli pcb render, 1600 px)
  - <name>-measure.pdf / .png: top view of Edge.Cuts, F.Fab, F.Courtyard and dimensions (User.Drawings),
    drawn on a copy of the board so the real board file is not touched. The PNG is 1:1-scalable:
    its title line gives the pixels per mm.
"""
import os
import shutil
import subprocess
import sys

import pcbnew

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NAME = 'cmt-fastclock'
KICAD = os.environ.get('KICAD_DIR', os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'KiCad', '10.0'))
CLI = os.path.join(KICAD, 'bin', 'kicad-cli.exe')
OX, OY = 50.0, 50.0                      # board origin (top-left corner) in KiCad coordinates


def sh(args):
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'{args[:4]} failed:\n{r.stdout}\n{r.stderr}')


def renders(pcb, out):
    views = [('top', ['--side', 'top'], 1600, 1600), ('bottom', ['--side', 'bottom'], 1600, 1600),
             ('front', ['--side', 'front', '--zoom', '3'], 1600, 500),
             ('left', ['--side', 'left', '--zoom', '3'], 1600, 500),
             ('iso', ['--rotate', '-50,0,-25', '--zoom', '0.9'], 1600, 1200)]
    for v, extra, w, h in views:
        f = os.path.join(out, f'{NAME}-{v}.png')
        sh([CLI, 'pcb', 'render', '-o', f, *extra, '--quality', 'high', '--background', 'opaque',
            '-w', str(w), '-h', str(h), pcb])
        print('render', f)


def P(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))


def dim(b, a, c, height, layer):
    """Aligned dimension from a to c (board mm), its line offset by `height` mm."""
    d = pcbnew.PCB_DIM_ALIGNED(b)
    d.SetLayer(layer)
    d.SetStart(P(*a))
    d.SetEnd(P(*c))
    d.SetHeight(pcbnew.FromMM(height))
    d.SetUnitsMode(pcbnew.DIM_UNITS_MODE_MM)
    d.SetPrecision(pcbnew.DIM_PRECISION_X_X)
    d.SetLineThickness(pcbnew.FromMM(0.12))
    d.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.0), pcbnew.FromMM(1.0)))
    d.Update()
    b.Add(d)


def note(b, text, x, y, size, layer):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(text)
    t.SetLayer(layer)
    t.SetPosition(P(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    t.SetTextThickness(pcbnew.FromMM(size * 0.12))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    b.Add(t)


def mm(v):
    return pcbnew.ToMM(v)


def outline_size(b):
    """Board outline width/height in mm, without the edge line's thickness."""
    bb = b.GetBoardEdgesBoundingBox()
    lw = max((mm(d.GetWidth()) for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts), default=0)
    return round(mm(bb.GetWidth()) - lw, 2), round(mm(bb.GetHeight()) - lw, 2)


def measure(pcb, out, rev):
    """Dimensioned top view (board area only) + a text file of every position a case needs."""
    tmp = os.path.join(out, '_measure.kicad_pcb')
    shutil.copy2(pcb, tmp)
    b = pcbnew.LoadBoard(tmp)
    L = pcbnew.Dwgs_User
    W, H = outline_size(b)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    pos = {r: (mm(f.GetPosition().x) - OX, mm(f.GetPosition().y) - OY) for r, f in fps.items()}
    dim(b, (0, 0), (W, 0), -7, L)                         # width, above the board
    dim(b, (0, H), (0, 0), -7, L)                         # height, left of the board
    hx, hy = pos['H3']                                    # bottom-left hole: offsets from the left and bottom edges
    dim(b, (0, hy), (hx, hy), (H - hy) + 4, L)
    hx2, hy2 = pos['H2']                                  # top-right hole: from the top and right edges
    dim(b, (hx2, 0), (W, 0), -3, L)
    dim(b, (W, 0), (W, hy2), -3, L)
    jack = jack_dims(b, fps, W, H, L)
    lines = [f'{NAME} {rev}: board outline {W:.1f} x {H:.1f} mm, 1.6 mm thick, corner radius 3 mm.',
             'Coordinates: mm from the top-left corner of the outline, x to the right, y down (component side up).', '',
             'Mounting holes, 3.2 mm (M3):']
    lines += [f'  {h}: ({pos[h][0]:.2f}, {pos[h][1]:.2f})' for h in sorted(r for r in fps if r.startswith('H'))]
    lines += ['', 'Edge parts (pad 1 first; pads in a row along x):']
    for r in sorted(r for r in fps if r.startswith('J')):
        pads = sorted((p for p in fps[r].Pads() if p.GetNumber().isdigit()), key=lambda p: int(p.GetNumber()))
        xs = [mm(p.GetPosition().x) - OX for p in pads]
        y = mm(pads[0].GetPosition().y) - OY
        bb = fps[r].GetCourtyard(pcbnew.F_CrtYd).BBox() if hasattr(fps[r], 'GetCourtyard') else fps[r].GetBoundingBox(False)
        lines.append(f'  {r} {fps[r].GetValue()}: pads at x ' + ', '.join(f'{x:.2f}' for x in xs) + f', y {y:.2f}; '
                     f'courtyard x {mm(bb.GetLeft()) - OX:.2f}..{mm(bb.GetRight()) - OX:.2f}, '
                     f'y {mm(bb.GetTop()) - OY:.2f}..{mm(bb.GetBottom()) - OY:.2f}')
    if jack:
        lines += ['', jack]
    lines += ['', 'Displays and colon LEDs (centres):']
    lines += [f'  {r} {fps[r].GetValue()}: ({pos[r][0]:.2f}, {pos[r][1]:.2f})'
              for r in sorted(fps) if r.startswith('DS') or r in ('D5', 'D6')]
    b.Save(tmp)
    svg = os.path.join(out, f'{NAME}-measure.svg')
    sh([CLI, 'pcb', 'export', 'svg', '-o', svg, '--layers', 'Edge.Cuts,F.Fab,F.Courtyard,User.Drawings',
        '--page-size-mode', '1', '--exclude-drawing-sheet', '--mode-single', '--black-and-white', tmp])
    for f in os.listdir(out):                             # the temporary board and its project files
        if f.startswith('_measure'):
            p = os.path.join(out, f)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    # SVG -> PNG with the system python's pymupdf (KiCad's python doesn't have it), on white
    png = os.path.join(out, f'{NAME}-measure.png')
    code = ("import pymupdf,sys,io; from PIL import Image, ImageOps; d=pymupdf.open(sys.argv[1]); p=d[0]; "
            "z=15/(72/25.4); x=p.get_pixmap(matrix=pymupdf.Matrix(z,z), alpha=False); "
            "im=Image.open(io.BytesIO(x.tobytes('png'))).convert('RGB'); "
            "bb=ImageOps.invert(im).getbbox(); m=40; "
            "im=im.crop((max(0,bb[0]-m),max(0,bb[1]-m),min(im.width,bb[2]+m),min(im.height,bb[3]+m))); "
            "im.save(sys.argv[2]); print(im.width, im.height, '15 px/mm')")
    r = subprocess.run([os.environ.get('SYS_PYTHON', 'python'), '-c', code, svg, png], capture_output=True, text=True)
    lines.insert(1, f'Drawing: {os.path.basename(png)} ({r.stdout.strip() or r.stderr.strip()[-200:]}), '
                    f'{os.path.basename(svg)} (vector, 1:1 mm).')
    with open(os.path.join(out, f'{NAME}-positions.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('measure', svg, png, r.stdout.strip() or r.stderr.strip()[-300:])
    return lines


JACK_CENTRE_H, JACK_TOP_H = 5.0, 9.0      # Same Sky PJ-063AH drawing: pin centre and body top above the board


def jack_dims(b, fps, W, H, layer):
    """J7 (DC jack on the right edge): dimension from the bottom-right corner to the jack centreline, and a note."""
    if 'J7' not in fps:
        return ''
    pads = {p.GetNumber(): p for p in fps['J7'].Pads()}
    jy = mm(pads['1'].GetPosition().y) - OY
    dim(b, (W, H), (W, jy), 6, layer)
    txt = (f'J7 DC jack (2.1 mm plug, centre +): right edge, mouth flush with the outline at x = {W:.1f}; '
           f'centreline {H - jy:.1f} mm above the bottom-right corner (y = {jy:.1f}); '
           f'plug centre {JACK_CENTRE_H:.1f} mm above the board top, body 10 mm wide x {JACK_TOP_H:.1f} mm tall.')
    note(b, f'J7 jack: centre {H - jy:.1f} mm from bottom-right corner,', W + 9, jy - 1.5, 1.2, layer)
    note(b, f'{JACK_CENTRE_H:.1f} mm above board (body {JACK_TOP_H:.1f} mm tall), mouth flush', W + 9, jy + 0.5, 1.2, layer)
    return txt


def crop_pdf(pdf, margin=24):
    """Crop the page to its drawn content (system python, pymupdf)."""
    code = ("import pymupdf,sys; d=pymupdf.open(sys.argv[1]); p=d[0]; r=pymupdf.Rect(); "
            "[r.include_rect(b['rect']) for b in p.get_drawings()]; "
            "[r.include_rect(b[:4]) for b in p.get_text('blocks')]; "
            "m=float(sys.argv[2]); p.set_cropbox((r+(-m,-m,m,m)) & p.rect); d.saveIncr(); print('cropped', p.cropbox)")
    r = subprocess.run([os.environ.get('SYS_PYTHON', 'python'), '-c', code, pdf, str(margin)], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip()[-300:])


def assembly(pcb, out, rev, title):
    """Top assembly drawing PDF: fab outlines + designators, silkscreen marks (pin 1, +, LED flats, DP), outline,
    J7 edge position. One page, no title block."""
    tmp = os.path.join(out, '_assy.kicad_pcb')
    shutil.copy2(pcb, tmp)
    b = pcbnew.LoadBoard(tmp)
    L = pcbnew.Dwgs_User
    W, H = outline_size(b)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    for f in fps.values():                                 # designators on the fab layer: make them readable
        for t in f.GraphicalItems():
            if isinstance(t, pcbnew.PCB_TEXT) and t.GetLayer() == pcbnew.F_Fab and '${REFERENCE}' in t.GetText():
                sz = 2.0 if f.GetReference().startswith(('U', 'DS')) else 1.0
                t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(sz), pcbnew.FromMM(sz)))
                t.SetTextThickness(pcbnew.FromMM(sz * 0.15))
    dim(b, (0, 0), (W, 0), -5, L)
    dim(b, (0, H), (0, 0), -5, L)
    jack_dims(b, fps, W, H, L)
    note(b, title, 0, -12, 2.0, L)
    note(b, 'Top view, component side. Square pad / bar = pin 1. "+" = electrolytic positive lead. '
            'LED flat = cathode. Display: "DP" corner at the bottom (pin 1 bottom-left).', 0, -9, 1.2, L)
    b.Save(tmp)
    pdf = os.path.join(out, f'{NAME}-assembly-top.pdf')
    sh([CLI, 'pcb', 'export', 'pdf', '-o', pdf, '--layers', 'F.Fab,F.Silkscreen,Edge.Cuts,User.Drawings',
        '--mode-single', '--ev', '--drill-shape-opt', '2', '--sp', '--black-and-white', tmp])
    crop_pdf(pdf)
    for f in os.listdir(out):
        if f.startswith('_assy'):
            p = os.path.join(out, f)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    print('assembly', pdf)
    return pdf


if __name__ == '__main__':
    rev = sys.argv[1] if len(sys.argv) > 1 else 'rev2'
    pcb = os.path.join(HERE, NAME + '.kicad_pcb')
    out = os.path.join(HERE, 'out', f'renders-{rev}')
    os.makedirs(out, exist_ok=True)
    if '--assembly' in sys.argv:
        assembly(pcb, out, rev, sys.argv[sys.argv.index('--assembly') + 1])
        sys.exit(0)
    renders(pcb, out)
    for line in measure(pcb, out, rev):
        print(' ', line)
