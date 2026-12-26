"""Renders for the case design and the assembly drawing  ->  out/renders-<rev>/

    python gen/renders.py rev3                        renders, measure sheet and positions list
    python gen/renders.py rev3 --assembly ["title"]   top assembly drawing (PDF)

Run it with your own Python, with PyMuPDF and Pillow installed (pip install pymupdf pillow). It starts KiCad's Python by
itself for the parts that need pcbnew, and comes back to yours for the PNG and the PDF crop. Any step that fails stops it.
  - orthographic 3D renders: top, bottom, front, left, plus one iso view (kicad-cli pcb render, 1600 px)
  - <name>-measure.pdf / .png: top view of Edge.Cuts, F.Fab, F.Courtyard and dimensions (User.Drawings),
    drawn on a copy of the board so the real board file is not touched. The PNG is 1:1-scalable:
    its title line gives the pixels per mm.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NAME = 'cmt-fastclock'
KICAD = os.environ.get('KICAD_DIR', os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'KiCad', '10.0'))
CLI = os.path.join(KICAD, 'bin', 'kicad-cli.exe')
OX, OY = 50.0, 50.0                      # board origin (top-left corner) in KiCad coordinates

try:
    import pcbnew
except ImportError:                      # your own Python: check it, then run this file again in KiCad's
    if __name__ != '__main__':
        raise
    try:
        import pymupdf, PIL              # noqa: F401  (used later, by own_python)
    except ImportError as e:
        raise SystemExit(f'{e}. Install both with: python -m pip install pymupdf pillow')
    kpy = os.path.join(KICAD, 'bin', 'python.exe')
    if not os.path.exists(kpy):
        raise SystemExit(f"KiCad's Python isn't at {kpy}. Set KICAD_DIR to the KiCad 10 folder.")
    sys.exit(subprocess.run([kpy, os.path.abspath(__file__), *sys.argv[1:]],
                            env={**os.environ, 'SYS_PYTHON': sys.executable}).returncode)


def own_python(code, *args):
    """Run a snippet in the Python that has PyMuPDF and Pillow, not in KiCad's. KiCad's Python sets PYTHON* variables
    that would hide the other one's packages, so they are dropped."""
    exe = os.environ.get('SYS_PYTHON')
    if not exe:
        raise SystemExit("Run this with your own Python, not KiCad's: python gen/renders.py rev3")
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH', 'PYTHONUSERBASE', 'PYTHONNOUSERSITE')}
    r = subprocess.run([exe, '-c', code, *args], capture_output=True, text=True, env=env)
    if r.returncode:
        raise SystemExit(f'{exe} failed:\n{r.stderr.strip()[-600:]}')
    return r.stdout.strip()


def sh(args):
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'{args[:4]} failed:\n{r.stdout}\n{r.stderr}')


def drop(out, *names, prefix=None):
    """Delete these outputs, or everything that starts with prefix, so a failed run never leaves an old or half-made file."""
    for f in os.listdir(out):
        if f in names or (prefix and f.startswith(prefix)):
            p = os.path.join(out, f)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)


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
    lines += ['', 'Displays and colon LEDs (centers):']
    lines += [f'  {r} {fps[r].GetValue()}: ({pos[r][0]:.2f}, {pos[r][1]:.2f})'
              for r in sorted(fps) if r.startswith('DS') or r in ('D5', 'D6')]
    b.Save(tmp)
    svg = os.path.join(out, f'{NAME}-measure.svg')
    sh([CLI, 'pcb', 'export', 'svg', '-o', svg, '--layers', 'Edge.Cuts,F.Fab,F.Courtyard,User.Drawings',
        '--page-size-mode', '1', '--exclude-drawing-sheet', '--mode-single', '--black-and-white', tmp])
    # SVG -> PNG with PyMuPDF (KiCad's Python doesn't have it), on white
    png = os.path.join(out, f'{NAME}-measure.png')
    code = ("import pymupdf,sys,io; from PIL import Image, ImageOps; d=pymupdf.open(sys.argv[1]); p=d[0]; "
            "z=15/(72/25.4); x=p.get_pixmap(matrix=pymupdf.Matrix(z,z), alpha=False); "
            "im=Image.open(io.BytesIO(x.tobytes('png'))).convert('RGB'); "
            "bb=ImageOps.invert(im).getbbox(); m=40; "
            "im=im.crop((max(0,bb[0]-m),max(0,bb[1]-m),min(im.width,bb[2]+m),min(im.height,bb[3]+m))); "
            "im.save(sys.argv[2]); print(im.width, im.height, '15 px/mm')")
    size = own_python(code, svg, png)
    lines.insert(1, f'Drawing: {os.path.basename(png)} ({size}), '
                    f'{os.path.basename(svg)} (vector, 1:1 mm).')
    with open(os.path.join(out, f'{NAME}-positions.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('measure', svg, png, size)
    return lines


JACK_CENTER_H, JACK_TOP_H = 5.0, 9.0      # Same Sky PJ-063AH drawing: pin center and body top above the board


def jack_dims(b, fps, W, H, layer):
    """J7 (DC jack on the right edge): dimension from the bottom-right corner to the jack centerline, and a note."""
    if 'J7' not in fps:
        return ''
    pads = {p.GetNumber(): p for p in fps['J7'].Pads()}
    jy = mm(pads['1'].GetPosition().y) - OY
    dim(b, (W, H), (W, jy), 6, layer)
    txt = (f'J7 DC jack (2.1 mm plug, center +): right edge, mouth flush with the outline at x = {W:.1f}; '
           f'centerline {H - jy:.1f} mm above the bottom-right corner (y = {jy:.1f}); '
           f'plug center {JACK_CENTER_H:.1f} mm above the board top, body 10 mm wide x {JACK_TOP_H:.1f} mm tall.')
    note(b, f'J7 jack: center {H - jy:.1f} mm from bottom-right corner,', W + 9, jy - 1.5, 1.2, layer)
    note(b, f'{JACK_CENTER_H:.1f} mm above board (body {JACK_TOP_H:.1f} mm tall), mouth flush', W + 9, jy + 0.5, 1.2, layer)
    return txt


def crop_pdf(pdf, margin=24):
    """Crop the page to its drawn content. An uncropped PDF is not left behind."""
    code = ("import pymupdf,sys; d=pymupdf.open(sys.argv[1]); p=d[0]; r=pymupdf.Rect(); "
            "[r.include_rect(b['rect']) for b in p.get_drawings()]; "
            "[r.include_rect(b[:4]) for b in p.get_text('blocks')]; "
            "m=float(sys.argv[2]); p.set_cropbox((r+(-m,-m,m,m)) & p.rect); d.saveIncr(); print('cropped', p.cropbox)")
    try:
        print(own_python(code, pdf, str(margin)))
    except SystemExit:
        os.remove(pdf)
        raise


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
    print('assembly', pdf)
    return pdf


if __name__ == '__main__':
    args = sys.argv[1:]
    rev = args.pop(0) if args and not args[0].startswith('-') else 'rev3'
    pcb = os.path.join(HERE, NAME + '.kicad_pcb')
    out = os.path.join(HERE, 'out', f'renders-{rev}')
    os.makedirs(out, exist_ok=True)
    if args[:1] == ['--assembly']:
        drop(out, f'{NAME}-assembly-top.pdf')
        try:
            assembly(pcb, out, rev, ' '.join(args[1:]) or f'Chilkoot fast clock {rev}: top assembly drawing')
        finally:
            drop(out, prefix='_assy')                     # the temporary board and its project files
        sys.exit(0)
    if args:
        raise SystemExit(f'What is {args[0]}? Usage: python gen/renders.py rev3 [--assembly ["title"]]')
    drop(out, *(f'{NAME}-{v}.png' for v in ('top', 'bottom', 'front', 'left', 'iso')),
         f'{NAME}-measure.svg', f'{NAME}-measure.png', f'{NAME}-positions.txt')
    try:
        renders(pcb, out)
        for line in measure(pcb, out, rev):
            print(' ', line)
    finally:
        drop(out, prefix='_measure')
