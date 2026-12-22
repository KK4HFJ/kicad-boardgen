"""Board from KiCad's exported netlist (run in KiCad's Python: KiCad\\10.0\\bin\\python.exe).

A project's gen/board.py defines CFG and calls pcbgen.main(CFG, step):
  place   fresh board: footprints (from the netlist's Footprint fields), nets, symbol links and fields,
          outline with rounded corners, edge connectors, refdes centred on each part
  dsn     place + silkscreen texts, export route/<name>.dsn  (checks the outline first: KiCad's DSN export
          opens a blocking GUI dialog if the outline is malformed)
  route   Freerouting headless on the DSN -> route/<name>.ses
  finish  place + texts again (deterministic), import the SES, pours, solid pads, fill, save
CFG keys: dir, name, size (W, H), origin, corner, placement {ref: (x, y, rot)}, edge_parts [refs],
  edge_start, edge_gap, edge_labels {ref: (heading, [pin names])}, ref_above [refs], solid_pads [(ref, pin)], auto_solid (default True: pads DRC calls starved_thermal get a solid connection after the fill),
  pour_nets ['GND'], texts [(text, x, y, size, bold)], silk_shapes [('line'|'arc'|'dot'|'circle', ...)] (see silk_shape),
  fp_libs {lib: .pretty path}, holes_prefix 'H', edge_keepout (mm of no-track strip along the outline for routing, 0.6).
Coordinates are mm from the board's top-left corner."""
import os, sys, json, subprocess
import pcbnew
from .sexp import parse, find, find1
from . import kicadpaths

mm = pcbnew.FromMM

def _v(cfg, x, y):
    ox, oy = cfg.get('origin', (50.0, 50.0))
    return pcbnew.VECTOR2I(mm(ox + x), mm(oy + y))

def load_netlist(path):
    root = parse(open(path, encoding='utf-8').read())[0]
    comps, nets = {}, {}
    for c in find(find1(root, 'components'), 'comp'):
        fp = find1(c, 'footprint')
        flds = find1(c, 'fields') or []
        comps[find1(c, 'ref')[1]] = dict(
            value=find1(c, 'value')[1], fp=fp[1] if fp else '',
            path=find1(find1(c, 'sheetpath'), 'tstamps')[1] + find1(c, 'tstamps')[1],
            fields={find1(f, 'name')[1]: (f[2] if len(f) > 2 else '') for f in find(flds, 'field')})
    for n in find(find1(root, 'nets'), 'net'):
        for nd in find(n, 'node'):
            nets[(find1(nd, 'ref')[1], find1(nd, 'pin')[1])] = find1(n, 'name')[1]
    return comps, nets

def load_fp(cfg, libref):
    lib, name = libref.split(':')
    d = cfg.get('fp_libs', {}).get(lib) or os.path.join(kicadpaths.FOOTPRINTS, lib + '.pretty')
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None: raise SystemExit('footprint not found: ' + libref)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp

def brd_path(cfg): return os.path.join(cfg['dir'], cfg['name'] + '.kicad_pcb')

def place(cfg):
    comps, nets = load_netlist(os.path.join(cfg['dir'], cfg['name'] + '.net'))
    path = brd_path(cfg)
    # always start from an empty file: KiCad 10's SWIG GetDrawings() is broken, so nothing can be cleared in place
    open(path, 'w').write('(kicad_pcb (version 20260101) (generator "pcbnew") (generator_version "10.0"))\n')
    b = pcbnew.LoadBoard(path)          # loads <name>.kicad_pro: net classes, design rules
    b.SetCopperLayerCount(2)
    netinfo = {}
    for name in sorted(set(nets.values())):
        ni = pcbnew.NETINFO_ITEM(b, name); b.Add(ni); netinfo[name] = ni
    W, H = cfg['size']
    P = dict(cfg['placement'])
    tx = cfg.get('edge_start', 12.0)
    for ref, c in sorted(comps.items()):
        if not c['fp']: continue
        fp = load_fp(cfg, c['fp'])
        fp.SetReference(ref); fp.SetValue(c['value'])
        fp.SetPath(pcbnew.KIID_PATH(c['path']))
        b.Add(fp)
        for fname, fval in c['fields'].items():       # DRC schematic parity compares these
            if fname in ('Footprint', 'Description', 'Reference', 'Value'): continue
            fp.SetField(fname, fval); fp.GetField(fname).SetVisible(False)
        for pad in fp.Pads():
            n = nets.get((ref, pad.GetNumber()))
            if n: pad.SetNet(netinfo[n])
        if ref in cfg.get('edge_parts', []):            # along the bottom edge, left to right
            fp.SetOrientationDegrees(0); fp.SetPosition(pcbnew.VECTOR2I(0, 0))
            bb = fp.GetBoundingBox(False)
            ox, oy = cfg.get('origin', (50.0, 50.0))
            fp.SetPosition(pcbnew.VECTOR2I(mm(ox + tx) - bb.GetLeft(), mm(oy + H - 0.3) - bb.GetBottom()))
            tx += pcbnew.ToMM(bb.GetWidth()) + cfg.get('edge_gap', 3.0)
            continue
        if ref not in P: raise SystemExit('no placement for ' + ref)
        x, y, r = P[ref]
        fp.SetPosition(_v(cfg, x, y)); fp.SetOrientationDegrees(r)
    hp = cfg.get('holes_prefix', 'H')
    for fp in b.GetFootprints():
        r = fp.GetReference(); ref = fp.Reference()
        if r.startswith(hp) and r[len(hp):].isdigit():
            ref.SetVisible(False); fp.Value().SetVisible(False); continue
        if r in cfg.get('edge_parts', []): continue
        bb = fp.GetBoundingBox(False)
        ref.SetPosition(bb.GetCenter())
        sz = 1.6 if r.startswith(('U', 'DS')) else 0.9
        ref.SetTextSize(pcbnew.VECTOR2I(mm(sz), mm(sz))); ref.SetTextThickness(mm(sz * 0.15))
        ref.SetTextAngleDegrees(0 if r.startswith(('U', 'DS')) else fp.GetOrientationDegrees())
        if r in cfg.get('ref_above', []):
            ref.SetPosition(pcbnew.VECTOR2I(bb.GetCenter().x, bb.GetTop() - mm(0.9)))
    # outline: straight edges + three-point arcs (start, mid, end) so the outline always closes
    rr = cfg.get('corner', 3.0); k = rr * (1 - 0.70710678)
    for (a, c) in [((rr, 0), (W - rr, 0)), ((W, rr), (W, H - rr)), ((W - rr, H), (rr, H)), ((0, H - rr), (0, rr))]:
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(_v(cfg, *a)); s.SetEnd(_v(cfg, *c))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
    if rr > 0:
        for (st, md, en) in [((0, rr), (k, k), (rr, 0)), ((W - rr, 0), (W - k, k), (W, rr)),
                             ((W, H - rr), (W - k, H - k), (W - rr, H)), ((rr, H), (k, H - k), (0, H - rr))]:
            s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_ARC); s.SetArcGeometry(_v(cfg, *st), _v(cfg, *md), _v(cfg, *en))
            s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
    b.Save(path)
    print('placed %d footprints, %d nets' % (len(b.GetFootprints()), len(netinfo)))

def add_text(cfg, b, s, x, y, size=1.5, bold=False):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s); t.SetPosition(_v(cfg, x, y)); t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * (0.2 if bold else 0.15)))
    b.Add(t)

def texts(cfg, b):
    oy = cfg.get('origin', (50.0, 50.0))[1]; ox = cfg.get('origin', (50.0, 50.0))[0]
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    for ref, (head, names) in cfg.get('edge_labels', {}).items():
        top = pcbnew.ToMM(fps[ref].GetBoundingBox(False).GetTop()) - oy
        xs = []
        for i, n in enumerate(names):
            p = [q for q in fps[ref].Pads() if q.GetNumber() == str(i + 1)][0].GetPosition()
            x = pcbnew.ToMM(p.x) - ox; xs.append(x)
            add_text(cfg, b, n, x, top - 1.1, size=1.0)
        add_text(cfg, b, head, sum(xs) / len(xs), top - 2.9, size=1.3, bold=True)
        fps[ref].Reference().SetVisible(False)
    for (s, x, y, size, bold) in cfg.get('texts', []):
        add_text(cfg, b, s, x, y, size, bold)
    for sh in cfg.get('silk_shapes', []):
        silk_shape(cfg, b, sh)

def silk_shape(cfg, b, sh):
    """('line', x1, y1, x2, y2, w) | ('arc', cx, cy, r, a0, a1, w) degrees, 0 = +x, clockwise on screen |
    ('dot', cx, cy, r) filled circle | ('circle', cx, cy, r, w). Board coordinates, F.SilkS."""
    import math
    s = pcbnew.PCB_SHAPE(b); s.SetLayer(pcbnew.F_SilkS); k = sh[0]
    if k == 'line':
        s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(_v(cfg, sh[1], sh[2])); s.SetEnd(_v(cfg, sh[3], sh[4])); s.SetWidth(mm(sh[5]))
    elif k == 'arc':
        cx, cy, r, a0, a1, w = sh[1:]
        pt = lambda a: _v(cfg, cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
        s.SetShape(pcbnew.SHAPE_T_ARC); s.SetArcGeometry(pt(a0), pt((a0 + a1) / 2.0), pt(a1)); s.SetWidth(mm(w))
    elif k in ('dot', 'circle'):
        s.SetShape(pcbnew.SHAPE_T_CIRCLE); s.SetCenter(_v(cfg, sh[1], sh[2])); s.SetEnd(_v(cfg, sh[1] + sh[3], sh[2]))
        if k == 'dot': s.SetFilled(True); s.SetWidth(mm(0.1))
        else: s.SetWidth(mm(sh[4]))
    else:
        raise SystemExit('unknown silk shape ' + k)
    b.Add(s)

def outline_ok(cfg):
    """kicad-cli DRC never opens a dialog; use it to catch a malformed outline before the DSN export."""
    out = os.path.join(cfg['dir'], 'route', 'outline-check.json')
    if os.path.exists(out): os.remove(out)     # if KiCad fails, stop on the missing file instead of reading last time's
    subprocess.run([kicadpaths.KICAD_CLI, 'pcb', 'drc', '--format', 'json', '-o', out, brd_path(cfg)], capture_output=True)
    d = json.load(open(out))
    bad = [v for v in d['violations'] if 'outline' in v['type'] or 'edge' in v['description'].lower() and 'malformed' in v['description'].lower()]
    return not bad, bad

def dsn(cfg):
    place(cfg)
    b = pcbnew.LoadBoard(brd_path(cfg)); texts(cfg, b); b.Save(brd_path(cfg))
    os.makedirs(os.path.join(cfg['dir'], 'route'), exist_ok=True)
    ok, bad = outline_ok(cfg)
    if not ok: raise SystemExit('board outline problem, not exporting DSN: %s' % bad)
    b = pcbnew.LoadBoard(brd_path(cfg))
    edge_keepout(cfg, b)     # in the routing copy only: finish() places the board again without it
    print('DSN', pcbnew.ExportSpecctraDSN(b, os.path.join(cfg['dir'], 'route', cfg['name'] + '.dsn')))

def edge_keepout(cfg, b, w=None):
    """The DSN export does not carry KiCad's board-edge clearance, so Freerouting may run a track along the
    outline. Add no-track/no-via strips just inside the edge (edge_keepout mm, default 0.6) before exporting."""
    W, H = cfg['size']; w = cfg.get('edge_keepout', 0.6) if w is None else w
    for (x0, y0, x1, y1) in [(0, 0, W, w), (0, H - w, W, H), (0, 0, w, H), (W - w, 0, W, H)]:
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
        ol = z.Outline(); ol.NewOutline()
        for (x, y) in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
            ol.Append(_v(cfg, x, y).x, _v(cfg, x, y).y)
        b.Add(z)

def route(cfg, passes=100):
    r = os.path.join(cfg['dir'], 'route')
    cmd = [kicadpaths.JAVA, '-jar', kicadpaths.FREEROUTING, '-de', os.path.join(r, cfg['name'] + '.dsn'),
           '-do', os.path.join(r, cfg['name'] + '.ses'), '--gui.enabled=false', '-mp', str(passes)]
    with open(os.path.join(r, 'freerouting.log'), 'w') as log:
        rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
    tail = open(os.path.join(r, 'freerouting.log')).read().splitlines()
    summ = [l for l in tail if 'unrouted' in l and 'violations' in l]
    print('freerouting exit', rc, '|', (summ[-1].split('INFO')[-1].strip() if summ else 'see route/freerouting.log'))

def finish(cfg):
    place(cfg)
    b = pcbnew.LoadBoard(brd_path(cfg)); texts(cfg, b)
    ok = pcbnew.ImportSpecctraSES(b, os.path.join(cfg['dir'], 'route', cfg['name'] + '.ses'))
    print('SES import', ok, '| tracks+vias', len(b.GetTracks()))
    W, H = cfg['size']; ox, oy = cfg.get('origin', (50.0, 50.0))
    for net in cfg.get('pour_nets', ['GND']):
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(b.FindNet(net))
            z.SetLocalClearance(mm(0.4)); z.SetMinThickness(mm(0.3))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(mm(0.5)); z.SetThermalReliefSpokeWidth(mm(0.5))
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            ol = z.Outline(); ol.NewOutline()
            for (x, y) in [(0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)]:
                ol.Append(mm(ox + x), mm(oy + y))
            z.SetZoneName('%s_%s' % (net, 'F' if layer == pcbnew.F_Cu else 'B'))
            b.Add(z)
    solid = set(map(tuple, cfg.get('solid_pads', [])))
    for f in b.GetFootprints():
        for pad in f.Pads():
            if (f.GetReference(), pad.GetNumber()) in solid:
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(brd_path(cfg))
    print('pours filled, saved', brd_path(cfg))
    if cfg.get('auto_solid', True):
        fix_starved(cfg)

def starved_pads(cfg):
    """Pads DRC reports as starved_thermal (route-dependent: Freerouting isn't deterministic)."""
    import re
    out = os.path.join(cfg['dir'], 'route', 'thermal-check.json')
    if os.path.exists(out): os.remove(out)     # if KiCad fails, stop on the missing file instead of reading last time's
    subprocess.run([kicadpaths.KICAD_CLI, 'pcb', 'drc', '--format', 'json', '-o', out, brd_path(cfg)], capture_output=True)
    pads = set()
    for v in json.load(open(out))['violations']:
        if v['type'] != 'starved_thermal': continue
        for it in v['items']:
            m = re.match(r'PTH pad (\S+) \[.*\] of (\S+)', it['description'])
            if m: pads.add((m.group(2), m.group(1)))
    return pads

def fix_starved(cfg, rounds=3):
    """Give pads with starved thermal reliefs a solid connection, refill, repeat. This changes the copper
    (the design), not the DRC rule: the final DRC still runs at full severity."""
    for _ in range(rounds):
        pads = starved_pads(cfg)
        if not pads: return
        print('solid zone connection for starved pads:', ', '.join('%s.%s' % p for p in sorted(pads)))
        b = pcbnew.LoadBoard(brd_path(cfg))
        for f in b.GetFootprints():
            for pad in f.Pads():
                if (f.GetReference(), pad.GetNumber()) in pads:
                    pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(brd_path(cfg))

def main(cfg, step):
    {'place': place, 'dsn': dsn, 'route': route, 'finish': finish}[step](cfg)
