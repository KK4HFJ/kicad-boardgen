"""boardgen pipeline: python tools/boardgen/run.py <project dir> [step ...]
Steps (default: all, in order) - stops at the first failure:
  parts    gen/parts.py (project symbols/footprints/3D), if present
  sch      gen/design.py -> <name>.kicad_sch
  erc      kicad-cli ERC, all severities: must be 0
  netlist  kicad-cli netlist export -> <name>.net
  netcheck KiCad netlist vs design, pin by pin: must be 0 errors
  sim      gen/simtest.py (logic simulation), if present: must exit 0
  dsn      gen/board.py dsn (KiCad python): place + texts + DSN (outline checked first)
  route    Freerouting headless
  finish   import SES, pours, fill
  drc      kicad-cli DRC with --schematic-parity, all severities: must be 0 / 0 / 0
  export   schematic PDF+SVG, 3D renders, GLB 3D model, Gerbers + Excellon + map and the fab zip, BOM (gen/bomdata.py), project zip
The project name is the folder name. Outputs go to <project>/out/."""
import os, sys, subprocess, json, glob, zipfile, importlib.util
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from boardgen import kicadpaths, netcheck

def sh(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    out = '\n'.join(l for l in (r.stdout + r.stderr).splitlines() if 'memory leak' not in l and 'image handler' not in l)
    return r.returncode, out

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path)); spec.loader.exec_module(m); return m

def main():
    proj = os.path.abspath(sys.argv[1]); name = os.path.basename(proj)
    steps = sys.argv[2:] or ['parts', 'sch', 'erc', 'netlist', 'netcheck', 'sim', 'dsn', 'route', 'finish', 'drc', 'export']
    g = lambda f: os.path.join(proj, 'gen', f)
    sch, pcb, net = (os.path.join(proj, name + e) for e in ('.kicad_sch', '.kicad_pcb', '.net'))
    cli, kpy = kicadpaths.KICAD_CLI, kicadpaths.KICAD_PY
    out = os.path.join(proj, 'out'); os.makedirs(out, exist_ok=True)
    for st in steps:
        print('== ' + st)
        if st == 'parts':
            if os.path.exists(g('parts.py')):
                rc, o = sh([sys.executable, g('parts.py')], cwd=proj); print(o); assert rc == 0
        elif st == 'sch':
            rc, o = sh([sys.executable, g('design.py')], cwd=proj); print(o); assert rc == 0
        elif st == 'erc':
            rc, o = sh([cli, 'sch', 'erc', '--severity-all', '--format', 'json', '-o', os.path.join(proj, 'erc.json'), sch])
            d = json.load(open(os.path.join(proj, 'erc.json')))
            n = sum(len(s['violations']) for s in d['sheets']); print('ERC violations:', n)
            assert n == 0, 'ERC: see erc.json'
        elif st == 'netlist':
            rc, o = sh([cli, 'sch', 'export', 'netlist', '-o', net, sch]); assert rc == 0, o
        elif st == 'netcheck':
            D = load(g('design.py'), 'design').D
            assert not netcheck.check(D, net)
        elif st == 'sim':
            if os.path.exists(g('simtest.py')):
                rc, o = sh([sys.executable, g('simtest.py')], cwd=proj); print(o); assert rc == 0, 'simulation failed'
        elif st in ('dsn', 'route', 'finish'):
            rc, o = sh([kpy, g('board.py'), st], cwd=proj); print(o); assert rc == 0
            if st == 'route': assert '0 unrouted and 0 violations' in o, 'Freerouting left work: route/freerouting.log'
        elif st == 'drc':
            rc, o = sh([cli, 'pcb', 'drc', '--schematic-parity', '--severity-all', '--format', 'json', '-o', os.path.join(proj, 'drc.json'), pcb])
            d = json.load(open(os.path.join(proj, 'drc.json')))
            v, u, p = len(d['violations']), len(d['unconnected_items']), len(d['schematic_parity'])
            print('DRC violations %d, unconnected %d, parity %d' % (v, u, p))
            for x in d['violations'] + d['schematic_parity']: print('  ', x['type'], x['description'][:90], [i['description'][:50] for i in x['items']])
            assert v == u == p == 0, 'DRC: see drc.json'
        elif st == 'export':
            export(proj, name, sch, pcb, net, out, cli)
    print('== done')

def export(proj, name, sch, pcb, net, out, cli):
    sh([cli, 'sch', 'export', 'pdf', '-o', os.path.join(out, name + '-schematic.pdf'), sch])
    sh([cli, 'sch', 'export', 'svg', '-o', out, sch])
    rd = os.path.join(out, 'render'); os.makedirs(rd, exist_ok=True)
    sh([cli, 'pcb', 'render', '-o', os.path.join(rd, name + '-top.png'), '--side', 'top', '--quality', 'high', '-w', '1904', '-h', '1904', pcb])
    sh([cli, 'pcb', 'render', '-o', os.path.join(rd, name + '-iso.png'), '--rotate', '-50,0,-25', '--quality', 'high', '-w', '1904', '-h', '1400', pcb])
    sh([cli, 'pcb', 'render', '-o', os.path.join(rd, name + '-bottom.png'), '--side', 'bottom', '--quality', 'high', '-w', '1904', '-h', '1904', pcb])
    # interactive 3D: GLB without pours and pad copper (26 MB -> ~8 MB on the fast clock); view it in a
    # <model-viewer> page (artifact pages take .glb only as an uploaded asset, see AGENTS.md)
    td = os.path.join(out, '3d'); os.makedirs(td, exist_ok=True)
    sh([cli, 'pcb', 'export', 'glb', '-f', '--include-tracks', '--include-silkscreen', '--include-soldermask',
        '-o', os.path.join(td, name + '.glb'), pcb])
    print('3D model:', os.path.join(td, name + '.glb'))
    gd = os.path.join(out, 'gerbers')
    for f in glob.glob(os.path.join(gd, '*')): os.remove(f)
    os.makedirs(gd, exist_ok=True)
    # Protel extensions; one merged Excellon (mm, decimal) - OSH Park wants PTH+NPTH together, PCBWay accepts it
    sh([cli, 'pcb', 'export', 'gerbers', '--layers', 'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts',
        '--subtract-soldermask', '--no-x2', '--precision', '6', '-o', gd, pcb])
    sh([cli, 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-units', 'mm', '--excellon-zeros-format', 'decimal',
        '--generate-map', '--map-format', 'pdf', '-o', gd + os.sep, pcb])
    z = os.path.join(out, name + '-gerbers.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(glob.glob(os.path.join(gd, '*'))):
            if not f.endswith('.gbrjob'): zf.write(f, os.path.basename(f))
    print('fab zip:', z, sorted(zipfile.ZipFile(z).namelist()))
    if os.path.exists(os.path.join(proj, 'gen', 'bomdata.py')):
        bd = load(os.path.join(proj, 'gen', 'bomdata.py'), 'bomdata')
        from boardgen import bom
        D = load(os.path.join(proj, 'gen', 'design.py'), 'design').D
        bom.build(net, D, os.path.join(out, name + '-bom.csv'), extra=bd.EXTRA, title=getattr(bd, 'TITLE', ''))
        print('BOM:', os.path.join(out, name + '-bom.csv'))
    pz = os.path.join(out, name + '-kicad-project.zip')
    keep = ('.kicad_pro', '.kicad_sch', '.kicad_pcb', '.kicad_sym', '.kicad_mod', '.wrl', '.net', '.py', '.md', 'sym-lib-table', 'fp-lib-table')
    with zipfile.ZipFile(pz, 'w', zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(proj):
            dirs[:] = [d for d in dirs if d not in ('out', 'snapshots', '__pycache__', 'route', '.history')]
            for f in files:
                if f.endswith(keep) or f in keep:
                    p = os.path.join(base, f); zf.write(p, os.path.join(name, os.path.relpath(p, proj)))
    print('project zip:', pz)

if __name__ == '__main__':
    main()
