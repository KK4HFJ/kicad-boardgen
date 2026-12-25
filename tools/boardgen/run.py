"""boardgen pipeline: python tools/boardgen/run.py <project dir> [step ...]
Steps (default: all, in order) - stops at the first failure:
  parts    gen/parts.py (project symbols/footprints/3D), if present
  sch      gen/design.py -> <name>.kicad_sch
  erc      kicad-cli ERC, all severities plus the checks KiCad ignores by default: must be 0, or waived
  netlist  kicad-cli netlist export -> <name>.net
  netcheck KiCad netlist vs design, pin by pin: must be 0 errors
  sim      gen/simtest.py (logic simulation), if present: must exit 0
  dsn      gen/board.py dsn (KiCad python): place + texts + DSN (outline checked first)
  route    Freerouting headless
  finish   import SES, pours, fill; tracks below the board minimum: dsn, route and finish again, up to 5 routings
  drc      kicad-cli DRC with --schematic-parity, all severities plus ignored checks: must be 0 / 0 / 0, or waived
  clearance  tools/body_clearance.py: no overlaps, overhangs, misplaced or unmeasured 3D bodies, or waived
  signoff  gen/signoff.json: part status looked up, own footprints checked against the datasheet, and the circuit checked if there is no simulation
  export   schematic PDF+SVG, 3D renders, GLB 3D model, Gerbers + Excellon + map and the fab zip, BOM (gen/bomdata.py), project zip.
           Refuses unless every check above passed on the current files, then compares the Gerber zip with the board
Waivers live in gen/waivers.json and need the project owner's approval (see gates.py).
The project name is the folder name. Outputs go to <project>/out/."""
import os, sys, subprocess, json, glob, zipfile, tempfile, re, importlib.util
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from boardgen import kicadpaths, netcheck, gates
from boardgen.gates import Gate, kicad

ROUTINGS = 5      # most times to route one board when tracks come out below the minimum
CHECKS = ['erc', 'netcheck', 'sim', 'drc', 'clearance', 'signoff']

def sh(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    out = '\n'.join(l for l in (r.stdout + r.stderr).splitlines() if 'memory leak' not in l and 'image handler' not in l)
    return r.returncode, out

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path)); spec.loader.exec_module(m); return m

class ThinTracks(Gate): pass

def layout(st, proj, name, kpy):
    """One of dsn, route, finish."""
    pcb = os.path.join(proj, name + '.kicad_pcb'); r = lambda e: os.path.join(proj, 'route', name + e)
    for old in {'dsn': [r('.dsn')], 'route': [r('.ses')]}.get(st, []):
        if os.path.exists(old): os.remove(old)      # never route or import last time's file
    rc, o = sh([kpy, os.path.join(proj, 'gen', 'board.py'), st], cwd=proj); print(o)
    if rc: raise Gate(st + ' failed')
    made = {'dsn': r('.dsn'), 'route': r('.ses'), 'finish': pcb}[st]
    if not os.path.exists(made): raise Gate('%s wrote no %s' % (st, os.path.basename(made)))
    if st == 'route' and not re.search(r'(?<!\d)0 unrouted and 0 violations', o): raise Gate('Freerouting left work: route/freerouting.log')
    if st == 'finish':
        if 'SES import True' not in o: raise Gate('the routed tracks were not imported')
        thin, narrow = gates.track_widths(proj, name)
        for l in narrow: print('NARROWED BY FREEROUTING  ' + l)
        if thin: raise ThinTracks('TRACKS BELOW THE BOARD MINIMUM:\n  ' + '\n  '.join(thin))

def main():
    proj = os.path.abspath(sys.argv[1]); name = os.path.basename(proj)
    steps = sys.argv[2:] or ['parts', 'sch', 'erc', 'netlist', 'netcheck', 'sim', 'dsn', 'route', 'finish', 'drc', 'clearance', 'signoff', 'export']
    g = lambda f: os.path.join(proj, 'gen', f)
    sch, pcb, net = (os.path.join(proj, name + e) for e in ('.kicad_sch', '.kicad_pcb', '.net'))
    cli, kpy = kicadpaths.KICAD_CLI, kicadpaths.KICAD_PY
    out = os.path.join(proj, 'out'); os.makedirs(out, exist_ok=True)
    pro = os.path.join(proj, name + '.kicad_pro')
    extra = lambda: load(g('bomdata.py'), 'bomdata').EXTRA if os.path.exists(g('bomdata.py')) else {}
    for st in steps:
        print('== ' + st)
        if st in CHECKS: gates.begin(proj, st)
        if st == 'parts':
            if os.path.exists(g('parts.py')):
                rc, o = sh([sys.executable, g('parts.py')], cwd=proj); print(o)
                if rc: raise Gate(st + ' failed')
        elif st == 'sch':
            rc, o = sh([sys.executable, g('design.py')], cwd=proj); print(o)
            if rc: raise Gate(st + ' failed')
        elif st == 'erc':
            rep = os.path.join(proj, 'erc.json')
            with tempfile.TemporaryDirectory() as t:
                c = gates.strict_copy(proj, name, t)
                kicad([cli, 'sch', 'erc', '--severity-all', '--format', 'json', '-o', rep, os.path.join(c, name + '.kicad_sch')], [rep])
            d = gates.report(rep, ['sheets'])
            found = [(v['type'], v['description'][:90] + ' ' + str([i['description'][:50] for i in v['items']])) for s in d['sheets'] for v in s['violations']]
            left = gates.waived(proj, found, 'erc:'); print('ERC violations: %d (%d waived)' % (len(left), len(found) - len(left)))
            if left: raise Gate('ERC: see erc.json')
            gates.record(proj, 'erc', sch, pro)
        elif st == 'netlist':
            kicad([cli, 'sch', 'export', 'netlist', '-o', net, sch], [net])
        elif st == 'netcheck':
            D = load(g('design.py'), 'design').D
            if netcheck.check(D, net): raise Gate('netlist does not match the design')
            gates.record(proj, 'netcheck', sch, net)
        elif st == 'sim':
            if os.path.exists(g('simtest.py')):
                rc, o = sh([sys.executable, g('simtest.py')], cwd=proj); print(o)
                if rc: raise Gate('simulation failed')
            else: print('NO SIMULATION: this project has no gen/simtest.py, so export will need a written check of the circuit in gen/signoff.json')
            gates.record(proj, 'sim', net, g('simtest.py'))
        elif st in ('dsn', 'route', 'finish'):
            # Freerouting gives a different routing each time, and some have thin tracks. Route again for that and nothing
            # else, and only if this run was asked to do all three steps.
            again = st == 'finish' and {'dsn', 'route'} <= set(steps[:steps.index(st)])
            for n in range(1, ROUTINGS + 1):
                try:
                    layout(st, proj, name, kpy)
                    if n > 1: print('ROUTED %d TIMES: %d stopped on thin tracks' % (n, n - 1))
                    break
                except ThinTracks as e:
                    if not again: raise
                    if n == ROUTINGS: raise Gate('%s\nROUTED %d TIMES, thin tracks every time: run it once more; if it fails again, change the placement or the board size' % (e, n))
                    print('%s\nROUTING AGAIN (%d of %d)' % (e, n + 1, ROUTINGS))
                    layout('dsn', proj, name, kpy); layout('route', proj, name, kpy)
        elif st == 'drc':
            rep = os.path.join(proj, 'drc.json')
            with tempfile.TemporaryDirectory() as t:
                c = gates.strict_copy(proj, name, t)
                kicad([cli, 'pcb', 'drc', '--schematic-parity', '--severity-all', '--format', 'json', '-o', rep, os.path.join(c, name + '.kicad_pcb')], [rep])
            d = gates.report(rep, ['violations', 'unconnected_items', 'schematic_parity'])
            found = [(x['type'], x['description'][:90] + ' ' + str([i['description'][:50] for i in x['items']])) for x in d['violations'] + d['schematic_parity']]
            left = gates.waived(proj, found, 'drc:'); u = len(d['unconnected_items'])      # an unconnected pad cannot be waived
            print('DRC violations %d, unconnected %d, parity %d (%d waived)' % (len(d['violations']), u, len(d['schematic_parity']), len(found) - len(left)))
            if left or u: raise Gate('DRC: see drc.json')
            gates.record(proj, 'drc', sch, pcb, pro)
        elif st == 'clearance':
            bc = load(os.path.join(kicadpaths.TOOLS, 'body_clearance.py'), 'body_clearance')
            if gates.waived(proj, bc.main(pcb), 'clearance:'): raise Gate('3D bodies: see above')
            gates.record(proj, 'clearance', pcb)
        elif st == 'signoff':
            if gates.waived(proj, gates.signoff(proj, net, extra()), 'signoff:'): raise Gate('needs signing off in gen/signoff.json: see the findings above')
            gates.record(proj, 'signoff', net, g('signoff.json'), g('bomdata.py'), g('simtest.py'))
        elif st == 'export':
            gates.need(proj, CHECKS)
            export(proj, name, sch, pcb, net, out, cli)
    print('== done')

def export(proj, name, sch, pcb, net, out, cli):
    z = os.path.join(out, name + '-gerbers.zip')
    if os.path.exists(z): os.remove(z)               # a failed export must not leave last time's zip behind
    f = os.path.join(out, name + '-schematic.pdf'); kicad([cli, 'sch', 'export', 'pdf', '-o', f, sch], [f])
    kicad([cli, 'sch', 'export', 'svg', '-o', out, sch], [os.path.join(out, name + '.svg')])
    rd = os.path.join(out, 'render'); os.makedirs(rd, exist_ok=True)
    f = os.path.join(rd, name + '-top.png'); kicad([cli, 'pcb', 'render', '-o', f, '--side', 'top', '--quality', 'high', '-w', '1904', '-h', '1904', pcb], [f])
    f = os.path.join(rd, name + '-iso.png'); kicad([cli, 'pcb', 'render', '-o', f, '--rotate', '-50,0,-25', '--quality', 'high', '-w', '1904', '-h', '1400', pcb], [f])
    f = os.path.join(rd, name + '-bottom.png'); kicad([cli, 'pcb', 'render', '-o', f, '--side', 'bottom', '--quality', 'high', '-w', '1904', '-h', '1904', pcb], [f])
    # interactive 3D: GLB without pours and pad copper (26 MB -> ~8 MB on the fast clock); view it in a
    # <model-viewer> page (artifact pages take .glb only as an uploaded asset, see AGENTS.md)
    td = os.path.join(out, '3d'); os.makedirs(td, exist_ok=True)
    glb = os.path.join(td, name + '.glb')
    kicad([cli, 'pcb', 'export', 'glb', '-f', '--include-tracks', '--include-silkscreen', '--include-soldermask',
        '-o', glb, pcb], [glb])
    print('3D model:', glb)
    gd = os.path.join(out, 'gerbers')
    for f in glob.glob(os.path.join(gd, '*')): os.remove(f)
    os.makedirs(gd, exist_ok=True)
    # Protel extensions; one merged Excellon (mm, decimal) - OSH Park wants PTH+NPTH together, PCBWay accepts it
    kicad([cli, 'pcb', 'export', 'gerbers', '--layers', 'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts',
        '--subtract-soldermask', '--no-x2', '--precision', '6', '-o', gd, pcb], [])
    kicad([cli, 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-units', 'mm', '--excellon-zeros-format', 'decimal',
        '--generate-map', '--map-format', 'pdf', '-o', gd + os.sep, pcb], [])
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(glob.glob(os.path.join(gd, '*'))):
            if not f.endswith('.gbrjob'): zf.write(f, os.path.basename(f))
    bad = gates.fab_check(z, pcb)
    if bad:
        os.rename(z, z + '.REJECTED'); raise Gate('GERBERS DO NOT MATCH THE BOARD:\n  ' + '\n  '.join(bad))
    print('fab zip:', z, sorted(zipfile.ZipFile(z).namelist()))
    if os.path.exists(os.path.join(proj, 'gen', 'bomdata.py')):
        bd = load(os.path.join(proj, 'gen', 'bomdata.py'), 'bomdata')
        from boardgen import bom
        D = load(os.path.join(proj, 'gen', 'design.py'), 'design').D
        bom.build(net, D, os.path.join(out, name + '-bom.csv'), extra=bd.EXTRA, title=getattr(bd, 'TITLE', ''))
        print('BOM:', os.path.join(out, name + '-bom.csv'))
    pz = os.path.join(out, name + '-kicad-project.zip')
    keep = ('.kicad_pro', '.kicad_sch', '.kicad_pcb', '.kicad_sym', '.kicad_mod', '.wrl', '.step', '.stp', '.json', '.net', '.py', '.md', 'sym-lib-table', 'fp-lib-table')
    with zipfile.ZipFile(pz, 'w', zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(proj):
            dirs[:] = [d for d in dirs if d not in ('out', 'snapshots', '__pycache__', 'route', '.history')]
            for f in files:
                if (f.endswith(keep) or f in keep) and f not in ('erc.json', 'drc.json'):
                    p = os.path.join(base, f); zf.write(p, os.path.join(name, os.path.relpath(p, proj)))
    lost = gates.zip_check(pz, proj, name)
    if lost: os.remove(pz); raise Gate('PROJECT ZIP IS INCOMPLETE: ' + ', '.join(lost))
    print('project zip:', pz)

if __name__ == '__main__':
    main()
