"""Schematic generator: every pin gets a short wire and a net label (or a power symbol / no-connect),
so the netlist is exactly what the design file says. Output: <project>.kicad_sch (KiCad 10 format).

    from boardgen.schgen import Design
    d = Design('my-board', paper='A3')
    d.part('U1', 'Timer:NE555P', 'NE555P', 'Package_DIP:DIP-8_W7.62mm_Socket_LongPads',
           {'1': 'GND', '2': 'TH', ...}, at=(60.96, 76.2), mpn='NE555P')
    d.block('TIME BASE', x0, y0, x1, y1); d.note('text'); d.write(out_dir)

Rules: every pin of every unit must be listed ('NC' = no connection). Nets named in `power_nets`
get power symbols; other nets get local labels (KiCad names them '/NAME' in the netlist).
Coordinates in mm on a 1.27 mm grid; symbols are placed unrotated.
"""
import copy, math, uuid, os
from .sexp import parse, dump, find, find1, Sym
from . import kicadpaths

S = Sym
NC = 'NC'

def r2(v): return round(v * 100) / 100

class Design:
    def __init__(self, project, paper='A3', power_nets=None, uuid_ns=None, extra_libs=None):
        self.project = project
        self.paper = paper
        # net -> power symbol lib_id; symbols pointing "up" for supplies, "down" for grounds
        self.power_nets = power_nets or {'+12V': 'power:+12V', 'GND': 'power:GND'}
        self.ground_nets = {n for n, s in self.power_nets.items() if 'GND' in s.upper()}
        self.ns = uuid.UUID(uuid_ns) if uuid_ns else uuid.uuid5(uuid.NAMESPACE_URL, 'boardgen/' + project)
        self.extra_libs = dict(extra_libs or {})      # libname -> path to .kicad_sym (project libraries)
        self.parts, self.blocks, self.notes = [], [], []
        self.notes_at = (15.24, 386.08)
        self.flags_at = None                         # (x, y) for PWR_FLAGs; default: top right
        self.title = dict(title=project, date='', rev='1', company='', comments=[])
        self._libs = {}

    # ---------------- design entry ----------------
    def part(self, ref, lib, value, fp, pins, at=None, board=True, units=None, mpn='', desc=''):
        self.parts.append(dict(ref=ref, lib=lib, value=value, fp=fp or '', pins=pins,
                               units=units or {1: at}, board=board, mpn=mpn, desc=desc))
    def block(self, title, x0, y0, x1, y1): self.blocks.append((title, x0, y0, x1, y1))
    def note(self, text): self.notes.append(text)

    # ---------------- library access ----------------
    def uid(self, *k): return str(uuid.uuid5(self.ns, '/'.join(map(str, k))))
    def libsyms(self, lib):
        if lib not in self._libs:
            path = self.extra_libs.get(lib) or os.path.join(kicadpaths.SYMBOLS, lib + '.kicad_sym')
            root = parse(open(path, encoding='utf-8').read())[0]
            self._libs[lib] = {s[1]: s for s in find(root, 'symbol')}
        return self._libs[lib]
    def flatten(self, lib, name):
        """Symbol definition with 'extends' resolved (schematics embed flattened symbols)."""
        syms = self.libsyms(lib)
        s = copy.deepcopy(syms[name])
        ext = find1(s, 'extends')
        if not ext: return s
        parent = copy.deepcopy(syms[ext[1]])
        props = {p[1]: p for p in find(s, 'property')}
        out = [S('symbol'), name]
        for e in parent[2:]:
            if isinstance(e, list) and e[0] == 'property' and e[1] in props: out.append(props.pop(e[1]))
            elif isinstance(e, list) and e[0] == 'symbol': e[1] = e[1].replace(ext[1], name, 1); out.append(e)
            else: out.append(e)
        idx = max(i for i, e in enumerate(out) if isinstance(e, list) and e[0] == 'property') + 1
        for p in props.values(): out.insert(idx, p)
        return out

    # ---------------- writing ----------------
    def write(self, out_dir):
        self.items, self.lib_used, self.pwr_n = [], {}, 0
        nets_seen = {}
        for p in self.parts:
            lib, name = p['lib'].split(':')
            sd = self.flatten(lib, name)
            self.lib_used[p['lib']] = sd
            allpins = set()
            for unit, (x, y) in p['units'].items():
                lp = lib_pins(sd, unit); allpins |= set(lp)
                self._place_unit(p, sd, unit, x, y, lp, nets_seen)
            missing = set(p['pins']) - allpins
            if missing: raise SystemExit('%s: pins %s not on symbol' % (p['ref'], sorted(missing)))
        self._flags()
        singles = {n: v for n, v in nets_seen.items() if len(v) < 2 and n not in self.power_nets and n != NC}
        if singles: print('WARNING single-pin nets:', singles)
        self._graphics()
        libs = []
        for lid in sorted(self.lib_used):
            lib, name = lid.split(':')
            sd = copy.deepcopy(self.lib_used[lid] or self.flatten(lib, name)); sd[1] = lid; libs.append(sd)
        t = self.title
        tb = [S('title_block'), [S('title'), t['title']], [S('date'), t['date']], [S('rev'), t['rev']], [S('company'), t['company']]]
        for i, c in enumerate(t['comments']): tb.append([S('comment'), i + 1, c])
        root = self.uid('root')
        doc = [S('kicad_sch'), [S('version'), 20260101], [S('generator'), 'eeschema'], [S('generator_version'), '10.0'],
               [S('uuid'), root], [S('paper'), self.paper], tb, [S('lib_symbols')] + libs] + self.items + \
              [[S('sheet_instances'), [S('path'), '/', [S('page'), '1']]], [S('embedded_fonts'), S('no')]]
        path = os.path.join(out_dir, self.project + '.kicad_sch')
        open(path, 'w', encoding='utf-8', newline='\n').write(dump(doc) + '\n')
        print('schematic: %d parts, %d nets -> %s' % (len(self.parts), len([n for n in nets_seen if n != NC]), path))
        return root

    def _place_unit(self, p, sd, unit, x, y, lp, nets_seen):
        extra = {}
        if p['mpn']: extra['MPN'] = p['mpn']
        if p['desc']: extra['Notes'] = p['desc']
        ys = [-py for (_, py, _) in lp.values()] or [0]
        if p['lib'] in ('Device:R', 'Device:C', 'Device:C_Polarized', 'Device:L'):
            ref_at, val_at = (x + 2.54, y - 1.27), (x + 2.54, y + 1.27)
        elif p['ref'].startswith('U') and len(lp) > 3:
            ref_at, val_at = (x + 10.16, y + min(ys) - 1.27), (x + 10.16, y + max(ys) + 1.27)
        elif p['lib'] == 'Device:R_Potentiometer':
            ref_at, val_at = (x - 6.35, y - 1.27), (x - 6.35, y + 1.27)
        elif p['lib'] in ('Device:D', 'Device:LED'):
            ref_at, val_at = (x, y - 3.81), (x, y + 3.81)
        else:
            ref_at, val_at = (x, y + min(ys) - 5.08), (x, y + max(ys) + 5.08)
        ds = ([q[2] for q in find(sd, 'property') if q[1] == 'Datasheet'] + [''])[0]
        if ds == '~': ds = ''
        self._symbol(p['lib'], p['ref'], p['value'], x, y, 0, unit, p['fp'], sorted(lp), board=p['board'],
                     extra=extra, ref_at=ref_at, val_at=val_at, ds=ds)
        side, occupied = {}, {}
        for pn, (px, py, pa) in lp.items():
            if pn not in p['pins']:
                raise SystemExit('pin %s of %s unit %d has no net in the design' % (pn, p['ref'], unit))
            net = p['pins'][pn]
            sx, sy = x + px, y - py
            ox, oy = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[int(pa)]
            nets_seen.setdefault(net, []).append(p['ref'] + '.' + pn)
            if ox: occupied.setdefault(ox, []).append(sy)
            if net == NC: self._noconn(sx, sy); continue
            ex, ey = sx + ox * 2.54, sy + oy * 2.54
            self._wire(sx, sy, ex, ey)
            if net in self.power_nets and ox:
                side.setdefault((ox, net), []).append((sy, ex))
            elif net in self.power_nets:
                self._power(net, ex, ey, (ox, oy))
            else:
                self._label(net, ex, ey, {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[(ox, oy)])
        # side pins on a power net: contiguous runs share one bus and one symbol
        groups = []
        for (ox, net), pts in side.items():
            pts.sort(); run = [pts[0]]
            for q in pts[1:]:
                if any(run[-1][0] < v < q[0] for v in occupied.get(ox, [])): groups.append(((ox, net), run)); run = [q]
                else: run.append(q)
            groups.append(((ox, net), run))
        for (ox, net), pts in groups:
            bx = pts[0][1]; ys_ = [q[0] for q in pts]
            others = [v for v in occupied.get(ox, []) if v not in ys_]
            room = 5.08 + 0.01               # rounding: a pin exactly 5.08 away must count as in the way
            down_free = not any(ys_[-1] < v <= ys_[-1] + room for v in others)
            up_free = not any(ys_[0] - room <= v < ys_[0] for v in others)
            want_down = net in self.ground_nets
            if want_down and down_free: go = 1
            elif not want_down and up_free: go = -1
            elif len(pts) > 1 and down_free: go = 1
            elif len(pts) > 1 and up_free: go = -1
            else: go = 0                     # boxed in, or a single pin: the symbol goes sideways, off the bus
            mid = ys_[len(ys_) // 2]
            chain = ys_ if go == 0 else ys_ + [ys_[-1] + 2.54] if go == 1 else [ys_[0] - 2.54] + ys_
            for a, b in zip(chain, chain[1:]): self._wire(bx, a, bx, b)
            for v in ys_:
                if (v != chain[0] and v != chain[-1]) or (go == 0 and len(pts) > 1 and v == mid):
                    self.items.append([S('junction'), [S('at'), r2(bx), r2(v)], [S('diameter'), 0], [S('color'), 0, 0, 0, 0], [S('uuid'), self.uid('j', r2(bx), r2(v))]])
            if go == 0: self._power(net, bx, mid, (ox, 0))
            else: self._power(net, bx, chain[-1] if go == 1 else chain[0], (0, go))

    def _flags(self):
        """PWR_FLAG on every power net (the supply comes in on a connector)."""
        fx, fy = self.flags_at or (20.0, 20.0)
        for i, net in enumerate(sorted(self.power_nets, key=lambda n: n in self.ground_nets)):
            x, y = fx + 12.7 * i, fy
            self.lib_used['power:PWR_FLAG'] = None
            self._symbol('power:PWR_FLAG', '#FLG%02d' % (i + 1), 'PWR_FLAG', x, y, 0, 1, '', ['1'], ref_at=(x, y - 6), val_at=(x, y - 3.81))
            self._wire(x, y, x, y + 2.54)
            self._power(net, x, y + 2.54, (0, 1))

    def _graphics(self):
        for t, x0, y0, x1, y1 in self.blocks:
            self.items.append([S('rectangle'), [S('start'), x0, y0], [S('end'), x1, y1],
                               [S('stroke'), [S('width'), 0.254], [S('type'), S('dash')]], [S('fill'), [S('type'), S('none')]], [S('uuid'), self.uid('rect', t)]])
            self.items.append([S('text'), t, [S('exclude_from_sim'), S('no')], [S('at'), x0 + 1.27, y0 + 3.81, 0],
                               [S('effects'), [S('font'), [S('size'), 2.54, 2.54], [S('bold'), S('yes')]], [S('justify'), S('left'), S('bottom')]],
                               [S('uuid'), self.uid('txt', t)]])
        nx, ny = self.notes_at
        for i, n in enumerate(self.notes):
            self.items.append([S('text'), n, [S('exclude_from_sim'), S('no')], [S('at'), nx, ny + 3.81 * i, 0],
                               [S('effects'), [S('font'), [S('size'), 1.8, 1.8]], [S('justify'), S('left'), S('bottom')]], [S('uuid'), self.uid('note', i)]])

    # ---------------- primitives ----------------
    def _prop(self, name, val, x, y, hide=False):
        p = [S('property'), name, val, [S('at'), r2(x), r2(y), 0]]
        if hide: p.append([S('hide'), S('yes')])
        p.append([S('effects'), [S('font'), [S('size'), 1.27, 1.27]]])
        return p
    def _symbol(self, lib_id, ref, value, x, y, rot, unit, fp, pins, board=True, extra=None, ref_at=None, val_at=None, hide_ref=False, ds=''):
        k = ('sym', ref, unit)
        e = [S('symbol'), [S('lib_id'), lib_id], [S('at'), r2(x), r2(y), rot], [S('unit'), unit], [S('body_style'), 1],
             [S('exclude_from_sim'), S('no')], [S('in_bom'), S('no' if ref.startswith(('#', 'H')) else 'yes')],
             [S('on_board'), S('yes' if board else 'no')], [S('in_pos_files'), S('yes' if board else 'no')], [S('dnp'), S('no')],
             [S('uuid'), self.uid(*k)]]
        rx, ry = ref_at or (x, y - 5); vx, vy = val_at or (x, y + 5)
        e.append(self._prop('Reference', ref, rx, ry, hide=hide_ref))
        e.append(self._prop('Value', value, vx, vy))
        e.append(self._prop('Footprint', fp, x, y, hide=True))
        e.append(self._prop('Datasheet', ds, x, y, hide=True))
        for kk, vv in (extra or {}).items(): e.append(self._prop(kk, vv, x, y, hide=True))
        for pn in pins: e.append([S('pin'), pn, [S('uuid'), self.uid(*k, 'pin', pn)]])
        e.append([S('instances'), [S('project'), self.project, [S('path'), '/' + self.uid('root'), [S('reference'), ref], [S('unit'), unit]]]])
        self.items.append(e)
    def _wire(self, x1, y1, x2, y2):
        self.items.append([S('wire'), [S('pts'), [S('xy'), r2(x1), r2(y1)], [S('xy'), r2(x2), r2(y2)]],
                           [S('stroke'), [S('width'), 0], [S('type'), S('default')]], [S('uuid'), self.uid('w', r2(x1), r2(y1), r2(x2), r2(y2))]])
    def _label(self, name, x, y, ang):
        just = {0: ['left', 'bottom'], 180: ['right', 'bottom'], 90: ['left', 'bottom'], 270: ['right', 'bottom']}[ang]
        self.items.append([S('label'), name, [S('at'), r2(x), r2(y), ang],
                           [S('effects'), [S('font'), [S('size'), 1.27, 1.27]], [S('justify')] + [S(j) for j in just]],
                           [S('uuid'), self.uid('l', name, r2(x), r2(y))]])
    def _noconn(self, x, y):
        self.items.append([S('no_connect'), [S('at'), r2(x), r2(y)], [S('uuid'), self.uid('nc', r2(x), r2(y))]])
    def _power(self, net, x, y, outward):
        self.pwr_n += 1
        ref = '#PWR%03d' % self.pwr_n
        lib_id = self.power_nets[net]
        if net in self.ground_nets: rot = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[outward]
        else: rot = {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[outward]
        self.lib_used[lib_id] = None
        ox, oy = outward
        self._symbol(lib_id, ref, net, x, y, rot, 1, '', ['1'], ref_at=(x, y), hide_ref=True,
                     val_at=(x + ox * 5.08, y + oy * 5.08 + (0 if oy else -1.27)))

def lib_pins(symdef, unit):
    """{pin number: (x, y, angle)} for one unit of a flattened symbol (library coords, y up)."""
    out = {}
    for u in find(symdef, 'symbol'):
        _, un, st = u[1].rsplit('_', 2)
        if int(st) not in (0, 1) or int(un) not in (0, unit): continue
        for p in find(u, 'pin'):
            at = find1(p, 'at')
            out[find1(p, 'number')[1]] = (float(at[1]), float(at[2]), float(at[3]))
    return out

def show_pins(lib_id, extra_libs=None):
    """Print every unit's pins of a library symbol: use before writing a part's pin map."""
    d = Design('peek', extra_libs=extra_libs)
    lib, name = lib_id.split(':')
    sd = d.flatten(lib, name)
    units = sorted({int(u[1].rsplit('_', 2)[1]) for u in find(sd, 'symbol')} - {0}) or [1]
    for un in units:
        pins = []
        for u in find(sd, 'symbol'):
            _, uu, st = u[1].rsplit('_', 2)
            if int(uu) in (0, un) and int(st) in (0, 1):
                for p in find(u, 'pin'):
                    pins.append('%s:%s(%s)' % (find1(p, 'number')[1], find1(p, 'name')[1], p[1]))
        print('%s unit %d: %s' % (lib_id, un, ' '.join(pins)))

def derive_symbol(base_lib_id, new_name, renumber=None, props=None, out_path=None, extra_libs=None, pin_type=None):
    """Make a project-library symbol from a stock one: rename, renumber pins by name, override properties.
    Writes (or appends to) out_path (.kicad_sym)."""
    d = Design('derive', extra_libs=extra_libs)
    lib, name = base_lib_id.split(':')
    s = copy.deepcopy(d.flatten(lib, name)); s[1] = new_name
    for u in find(s, 'symbol'):
        u[1] = u[1].replace(name, new_name, 1)
        for p in find(u, 'pin'):
            nm = find1(p, 'name')[1]
            if renumber and nm in renumber: find1(p, 'number')[1] = renumber[nm]
            if pin_type: p[1] = S(pin_type)
    for p in find(s, 'property'):
        if props and p[1] in props: p[2] = props[p[1]]
    syms = []
    if out_path and os.path.exists(out_path):
        syms = [x for x in find(parse(open(out_path, encoding='utf-8').read())[0], 'symbol') if x[1] != new_name]
    lib_doc = [S('kicad_symbol_lib'), [S('version'), 20251024], [S('generator'), 'boardgen'], [S('generator_version'), '10.0']] + syms + [s]
    if out_path: open(out_path, 'w', encoding='utf-8', newline='\n').write(dump(lib_doc) + '\n')
    return s
