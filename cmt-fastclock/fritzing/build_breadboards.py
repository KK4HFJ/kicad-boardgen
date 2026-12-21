"""Build the Fritzing breadboard pictures of the cmt-fastclock board, checked against the KiCad nets.

    python fritzing/build_breadboards.py [counter|display ...] [--no-render]

1. Runs split_netlist.py: the KiCad netlist -> fastclock_counter.net + fastclock_display.net, joined by the link
   header JL, with the proof that the two plus the link reproduce the full netlist pin for pin.
2. Imports each sub-netlist into its own sketch on a full breadboard (breadboard2.fzp) with the fritzing-mcp
   KiCad add-on, places every part and wire, and prints the KiCad check and the layout notes.
3. Renders breadboard and schematic PNGs and copies .fzz, PNGs and these scripts to ../out/fritzing/.
   (The schematic render routes every net's wires: about half an hour for the counter board.)

Never changes the KiCad project. Re-running rebuilds both sketches from scratch (overwrite).

Breadboard coordinates (breadboard2.fzp, 0.1 in grid units from the board's top-left corner, as fritzing-mcp's
`via` and `place_offboard` use them): hole column c sits at x = c + 0.52; rows Z 1, Y 2 (top rails), J 5 ... F 9,
E 12 ... A 16, X 19, W 20 (bottom rails). Integer x lies between hole columns, so wires routed along integer x
pass between holes. Rails: red Y (top) and W (bottom) = +12V, blue Z (top) and X (bottom) = GND.
Rail holes exist at columns 3-61 except every column = 2 (mod 6).
"""
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
OUT = PROJ / 'out' / 'fritzing'
MCP = PROJ.parent / 'fritzing-mcp-repo' / 'fritzing-mcp'
os.environ['FRITZING_MCP_KICAD'] = '1'
sys.path.insert(0, str(MCP))
sys.path.insert(0, str(HERE))
import server as S                     # noqa: E402  (fritzing-mcp, driven in-process)
import split_netlist                   # noqa: E402

BB = 'breadboard2.fzp'
ROWY = {'Z': 1, 'Y': 2, 'J': 5, 'I': 6, 'H': 7, 'G': 8, 'F': 9, 'E': 12, 'D': 13, 'C': 14, 'B': 15, 'A': 16,
        'X': 19, 'W': 20}


_REAL = (S._nets, S._summary)


def batch(on):
    """While building, the tools (add_part, add_wire, place_offboard) still check names, pins and holes and write
    the same specs, but skip rebuilding the whole sketch after every edit (minutes for ~200 edits). report()
    switches it off and show_sketch then checks everything at once (nets, layout, KiCad check)."""
    if on:
        S._nets = lambda design: ([], [], {})
        S._summary = lambda name, design: f'Sketch {name} (batched edit)'
    else:
        S._nets, S._summary = _REAL


def rail_ok(col):
    return 3 <= col <= 61 and col % 6 != 2


class Board:
    """Collects parts and wires for one sketch, then writes them through the fritzing-mcp tools."""

    def __init__(self, name, net):
        self.name = name
        out = S._kicad().import_kicad(name, str(net), breadboard=BB, overwrite=True,
                                      overrides=self.overrides())
        assert out.startswith('Created'), out
        self.log = [out.split('KiCad nets:')[0]]
        batch(True)

    def overrides(self):
        return {}

    # -- custom parts: a generated header whose pins are in the order the layout wants; KiCad pads mapped by name
    def header_part(self, ref, labels, title, module, pad_to_label, pins_edge='bottom'):
        fzp = S.make_header(labels, title, module, pins_edge).split(':', 1)[0]
        d = S._load(self.name)
        kp = d['kicad']['parts'][ref]
        kp['fzp'] = fzp
        kp['pins'] = {pad: f'connector{labels.index(lab)}' for pad, lab in pad_to_label.items()}
        kp['how'] = f'generated header, pins {", ".join(labels)} (KiCad pads mapped by net)'
        S._save(self.name, d)
        return fzp

    def swap_pads(self, ref):
        """Non-polar two-leg part: KiCad pad 1 on the Fritzing part's second leg (orientation only)."""
        d = S._load(self.name)
        kp = d['kicad']['parts'][ref]
        assert sorted(kp['pins']) == ['1', '2'] and 'ceramic' in kp['fzp'], kp
        kp['pins'] = {'1': kp['pins']['2'], '2': kp['pins']['1']}
        S._save(self.name, d)

    def part(self, ref, pad, hole, rotate=0):
        out = S.add_part(self.name, ref, '', pad, hole, rotate=rotate)
        assert out.startswith('Sketch'), f'{ref}: {out}'

    def offboard(self, ref, pin, x, y, rotate=0):
        out = S.place_offboard(self.name, ref, '', pin, x, y, rotate=rotate)
        assert out.startswith('Sketch'), f'{ref}: {out}'

    def wire(self, a, b, color, via=None):
        out = S.add_wire(self.name, a, b, color, via)
        assert out.startswith('Sketch'), f'{a}->{b}: {out}'

    def report(self):
        batch(False)
        text = S.show_sketch(self.name)
        warn = re.findall(r'^WARNINGS:\n((?:  .*\n?)*)', text, re.M)
        tidy = re.findall(r'^TIDINESS.*\n((?:  .*\n?)*)', text, re.M)
        check = text[text.index('KiCad check'):]
        return text, (warn[0].splitlines() if warn else []), (tidy[0].splitlines() if tidy else []), check


# ===================================================================================== display board
class Display(Board):
    """U6-U9 (CD4511) with their 1k segment resistors, the four displays above the board, colon, link below.
    Each digit takes 15 columns plus one spare: resistors f, g, a turn left into columns c-3..c-1, b, c, d, e turn
    right into c+8..c+11 (rows J/I/H/G so no two bodies overlap); the display wires leave those strips from row J
    straight up, except b, whose J hole is under a resistor: it leaves from F along the centre channel and goes up
    beside column c+12 (between holes)."""
    DIGITS = [('HT', 'U6', 'DS1', 4, 'hours tens'), ('HU', 'U7', 'DS2', 20, 'hours units'),
              ('MT', 'U8', 'DS3', 36, 'minutes tens'), ('MU', 'U9', 'DS4', 52, 'minutes units')]
    SEG_PIN = {'a': 13, 'b': 12, 'c': 11, 'd': 10, 'e': 9, 'f': 15, 'g': 14}         # CD4511 outputs
    DISP_PAD = {'a': '7', 'b': '6', 'c': '4', 'd': '2', 'e': '1', 'f': '9', 'g': '10'}   # SC10-21
    DECAP = {'U6': 'C7', 'U7': 'C8', 'U8': 'C9', 'U9': 'C10'}
    HDR = ['f', 'g', 'a', 'CC', 'c', 'd', 'e', 'b']               # display header pin order, left to right
    SEG_COLOR = 'green'
    Q_COLOR = {'HT': 'yellow', 'HU': 'orange', 'MT': 'white', 'MU': 'blue'}

    def build(self):
        link_labels = self.link_labels()
        # link header below the board on the left, pins on its top edge, pin k at x = -16 + k
        self.header_part('JL', link_labels, 'JL link to counter board',
                         'JL: link to the counter board (pin k = counter JL pin k)',
                         {str(k + 1): lab for k, lab in enumerate(link_labels)}, pins_edge='top')
        self.jl_x = {lab: -15 + k for k, lab in enumerate(link_labels)}
        self.jl_y = 40
        self.offboard('JL', 'connector0', self.jl_x[link_labels[0]], self.jl_y)
        rail_used = set()
        qsrc = []
        for k, (dg, u, ds, c, what) in enumerate(self.DIGITS):
            rail_used |= self.digit(k, dg, u, ds, c, what, qsrc)
        self.link_wires(qsrc)
        self.power(rail_used)
        self.colon()

    def link_labels(self):
        from kicad_addon import reader
        d = reader.load(HERE / 'fastclock_display.net')
        pads = d['components']['JL']['pads']
        return [reader.short_label(pads[str(k)], 10) for k in range(1, len(pads) + 1)]

    def digit(self, k, dg, u, ds, c, what, qsrc):
        """Place one CD4511, its seven resistors, its display; wire power, segments; collect its BCD inputs."""
        self.part(u, 'pad:1', f'{c}E')                     # pin 1 at E c, pin 16 at F c
        used = set()
        rnum = {s: 9 + 7 * k + j for j, s in enumerate('abcdefg')}
        top = {}                                           # segment -> (strip column, hole the display wire uses)
        for s, pin in self.SEG_PIN.items():
            kk = 16 - pin                                  # column offset of the output: f 1, g 2, a 3, b 4 ... e 7
            ref = f'R{rnum[s]}'
            if kk <= 3:                                    # f, g, a: turn left, rows G, H, I
                row = 'GHI'[kk - 1]
                self.part(ref, 'pad:1', f'{c + kk}{row}', rotate=180)
                top[s] = c + kk - 4
            else:                                          # b, c, d, e: turn right, rows J, I, H, G
                row = 'JIHG'[kk - 4]
                self.part(ref, 'pad:1', f'{c + kk}{row}')
                top[s] = c + kk + 4
        # display above: a labelled header in strip order (b last: its wire comes up beside column c+12)
        pad_to_label = {self.DISP_PAD[s]: s for s in 'abcdefg'}
        pad_to_label.update({'3': 'CC', '8': 'CC'})
        self.header_part(ds, self.HDR, f'{ds} SC10-21EWA {what}',
                         f'{ds} SC10-21EWA {what} (a7 b6 c4 d2 e1 f9 g10, CC 3+8)', pad_to_label)
        hx = {lab: c + 1 + i for i, lab in enumerate(self.HDR)}
        hy = -5
        self.offboard(ds, 'connector0', hx['f'], hy)
        for s in 'fgacde':
            col = top[s]
            vx = col + 1 if s in 'fga' else col          # between holes, on the side away from the chip
            self.wire(f'{col}J', f'{ds}.connector{self.HDR.index(s)}', self.SEG_COLOR, [[vx, -1]])
            used |= {('Y', col), ('Z', col)}
        cb = top['b']                                      # c+8: rows G-J are under resistors; leave from F
        self.wire(f'{cb}F', f'{ds}.connector{self.HDR.index("b")}', self.SEG_COLOR,
                  [[cb + 1, 10], [c + 12, 10], [c + 12, -1]])
        # supply: VDD (pin 16, F c) -> Y
        yc = next(x for x in (c, c + 1, c + 2) if rail_ok(x))
        self.wire(f'{c}J', f'{yc}Y', 'red')
        used.add(('Y', yc))
        # common cathode -> top GND rail Z at column c+1
        zc = c + 1
        self.wire(f'{ds}.connector{self.HDR.index("CC")}', f'{zc}Z', 'black', [[c + 2, -1]])
        used |= {('Z', zc), ('Y', zc)}
        # decoupling cap standing across Y/Z; turned 90 deg its body lies over the rail holes 2-4 columns to the
        # right of its legs (chip columns, nothing else uses those rail holes). Ceramic, so its legs are swapped
        # in the KiCad pad map to put pad 1 (+12V) in Y and pad 2 (0 V) in Z.
        dc = next(x for x in (c + 2, c + 3) if rail_ok(x))
        self.swap_pads(self.DECAP[u])
        self.part(self.DECAP[u], 'pad:2', f'{dc}Z', rotate=90)
        used |= {('Y', dc), ('Z', dc)}
        # bottom row: pin 1 DB(Q1) c, 2 DC(Q2) c+1, 3 LT c+2, 4 BI c+3, 5 LE c+4, 6 DD(Q3) c+5, 7 DA(Q0) c+6, 8 VSS
        self.wire(f'{c + 4}C', f'{c + 7}C', 'black')       # LE -> VSS strip (both 0 V)
        gx = next(x for x in (c + 7, c + 4) if rail_ok(x))
        self.wire(f'{gx}A', f'{gx}X', 'black')
        used.add(('X', gx))
        if dg == 'HT':                                     # hours tens: BI = its own Q0 (blanks a leading 0)
            self.wire(f'{c + 3}B', f'{c + 6}B', self.Q_COLOR[dg])
            px = c + 2
        else:
            self.wire(f'{c + 2}D', f'{c + 3}D', 'red')    # LT, BI -> +12V
            px = next(x for x in (c + 2, c + 3) if rail_ok(x))
        self.wire(f'{px}A', f'{px}W', 'red')
        used |= {('W', px), ('X', px)}
        for q, off in (('Q1', 0), ('Q0', 6), ('Q2', 1), ('Q3', 5)):
            qsrc.append((f'{dg}_{q}', c + off))
        return used

    def link_wires(self, qsrc):
        """BCD lines down to the link header: down from row A, along their own track, down to the pin. All
        sources lie right of all pins, so the source further right takes the deeper track."""
        order = sorted(qsrc, key=lambda t: t[1])
        for depth, (net, col) in enumerate(order):
            ty = self.FAN_Y + depth
            px = self.jl_x[net]
            dg = net[:2]
            self.wire(f'{col}A', f'JL.{net}', self.Q_COLOR[dg], [[col + 1, ty], [px, ty]])

    def power(self, rail_used):
        # link header GND -> bottom GND rail X, +12V -> bottom +12V rail W, along the left of the board
        self.wire('JL.GND', '3X', 'black', [[self.jl_x['GND'], 19]])
        self.wire('JL.+12V', '3W', 'red', [[self.jl_x['+12V'], 20]])
        # bottom rails up to the top rails, straight across the spare columns 16 (GND) and 48 (+12V)
        self.wire('16X', '16Z', 'black')
        self.wire('48W', '48Y', 'red')

    def colon(self):
        """+12V -> R8 -> D5 -> D6 -> 0 V. R8 stands from the bottom +12V rail into column 60 (free bottom strip);
        the two colon LEDs sit beside the board on the right, like the displays they belong with."""
        self.part('R8', 'pad:1', '60W', rotate=270)        # pad 1 in W60 (+12V), pad 2 in A60 (COL)
        # LEDs turned 180 deg: legs up, bodies hanging below; anode left, cathode right
        self.offboard('D5', 'pad:2', 66, 14, rotate=180)    # anode 66, cathode 67
        self.offboard('D6', 'pad:2', 69, 14, rotate=180)    # anode 69, cathode 70
        self.wire('60B', 'D5.pad:2', 'purple', [[66, 13]])
        self.wire('D5.pad:1', 'D6.pad:2', 'purple', [[67, 12], [69, 12]])
        self.wire('D6.pad:1', '61X', 'black', [[72, 14], [72, 23], [62, 23]])


# ===================================================================================== counter board
Y2ROW = {v: k for k, v in ROWY.items()}
TOPR, BOTR = 'JIHGF', 'EDCBA'
POWER = ('GND', '+12V')
M = 2 / 9 - 0.01                       # fritzing-mcp's layout check margin (2 px), a hair stricter


def hxy(h):
    """'12G' -> hole centre (x, y) in grid units."""
    return int(h[:-1]) + 0.52, ROWY[h[-1]]


def hexists(col, row):
    return rail_ok(col) if row in 'ZYXW' else 1 <= col <= 63


def half(row):
    return 'T' if row in TOPR else 'B' if row in BOTR else None


def _pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return ((p[0] - a[0] - t * dx) ** 2 + (p[1] - a[1] - t * dy) ** 2) ** 0.5, t


def _cross(a, b, c, d):
    def o(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def _near(p, q):
    return abs(p[0] - q[0]) < 0.3 and abs(p[1] - q[1]) < 0.3


def seg_clash(a, b, c, d):
    """Cost of two wire segments of different nets: 10 if they cross, 200 if they run closer than ~4 px (they
    look connected), 0 otherwise. Wires of different nets never share an end, so touching ends count too."""
    if any(_near(x, y) for x in (a, b) for y in (c, d)):
        return 200
    if _cross(a, b, c, d):
        return 10
    return 200 if min(_pt_seg(a, c, d)[0], _pt_seg(b, c, d)[0], _pt_seg(c, a, b)[0], _pt_seg(d, a, b)[0]) < 0.45 else 0


def seg_box(a, b, box, m=0.22):
    for t in range(1, 40):
        x, y = a[0] + (b[0] - a[0]) * t / 40, a[1] + (b[1] - a[1]) * t / 40
        if box[0] + m < x < box[2] - m and box[1] + m < y < box[3] - m:
            return True
    return False


class Counter(Board):
    """The counter board on one full breadboard: U2 (hours tens) at column 1, U3 (hours units) 10, U11 (40106,
    turned 180 deg so the lines it shares with U3 stay in the same half) 20, U10 (4081) 31, U4 (minutes tens) 39,
    U5 (minutes units) 48, U1 (555) 58. The BCD lines go down to the link header JL exactly as on the display
    board; the supply reaches the top rails from JL (and J1) and the bottom rails through columns 57 (+12V) and
    62 (0 V). The passives and the channel crossings are placed by hand (pinned()), the decoupling caps on the
    rails by a search (auto_place()); every other wire is routed by a small search (route(), terminals()).
    Everything goes through a strip/hole book that keeps one net per strip and never puts a body over a hole in
    use or a hole into use under a body (so no layout WARNING but the circuit's own tied pins); the router
    prefers wires that cross nothing, pass over no hole of another net and stay off part bodies.
    The geometry of the two-leg parts (geom()) was measured from fritzing-mcp's own body boxes."""
    CHIPS = [('U2', 1, 16, 0), ('U3', 10, 16, 0), ('U11', 20, 14, 180), ('U10', 31, 14, 0), ('U4', 39, 16, 0),
             ('U5', 48, 16, 0), ('U1', 58, 8, 0)]
    Q_COLOR = Display.Q_COLOR
    PURPLE = {'HCLK', 'CLK_MU', 'OUT555', 'MIN_P', 'HU_TC', 'MU_TC', 'LOAD_H', 'LOAD_M'}
    # terminals above the board: label order left to right, connector0 x
    TERMS = [('J1', ['GND', '+12V'], 'J1 12V in', 4),
             ('J4', ['MIN_RC', 'GND'], 'J4 MIN', 39),
             ('J3', ['START_RC', 'GND'], 'J3 START', 26),
             ('J5', ['TC_SLOW', 'TH', 'TC_FAST'], 'J5 SPEED', 52),
             ('J6', ['TH', 'POT_A'], 'J6 RV1', 59),
             ('J2', ['RUN', 'GND'], 'J2 RUN', 66)]
    TERM_Y = -6

    # ---------------------------------------------------------------- state
    def build(self):
        from kicad_addon import reader
        nl = reader.load(HERE / 'fastclock_counter.net')
        self.reader = reader
        self.pads = {r: dict(c['pads']) for r, c in nl['components'].items()}
        self.kparts = S._load(self.name)['kicad']['parts']
        self.strip, self.used, self.cover, self.reserved = {}, {}, set(), set()
        self.boxes, self.segs, self.actions, self.pinpos, self.nw = {}, [], [], {}, 0
        self.uf = {}
        self.rboxes = {}
        self.routed = []
        self.chips()
        self.link()
        self.pinned()
        self.headers()
        self.chx = self.channel_x()
        self.power()
        self.auto_place()
        self.route(['HT_Q0'])          # the one line that runs round the top of the board goes first
        self.terminals()
        self.route()
        self.repair()
        self.flush()

    def flush(self):
        for act in self.actions:
            if act:
                kind, args, kw = act
                getattr(self, kind)(*args, **kw)

    def hole_net(self, h):
        row = h[-1]
        if row in 'ZX':
            return 'GND'
        if row in 'YW':
            return '+12V'
        return self.strip.get((int(h[:-1]), half(row)))

    def net_ok(self, h, net):
        col, row = int(h[:-1]), h[-1]
        if not hexists(col, row) or h in self.used or h in self.cover or h in self.reserved:
            return False
        if row in 'ZYXW':
            return net == ('GND' if row in 'ZX' else '+12V')
        return self.strip.get((col, half(row)), net) == net

    def claim(self, h, net, who):
        assert self.net_ok(h, net), f'{who}: {h} for {net} (strip {self.hole_net(h)}, used by {self.used.get(h)}, ' \
                                    f'covered {h in self.cover}, reserved {h in self.reserved})'
        if h[-1] not in 'ZYXW':
            self.strip[(int(h[:-1]), half(h[-1]))] = net
        self.used[h] = who

    def own(self, col, hf, net):
        assert self.strip.get((col, hf), net) == net
        self.strip[(col, hf)] = net

    def free_holes(self, col, hf, net=None):
        rows = TOPR if hf == 'T' else BOTR
        return [f'{col}{r}' for r in rows if self.net_ok(f'{col}{r}', net or self.strip.get((col, hf)))]

    def strips_of(self, net):
        return sorted(k for k, n in self.strip.items() if n == net)

    def color(self, net):
        if net == 'GND':
            return 'black'
        if net == '+12V':
            return 'red'
        if re.fullmatch(r'(HT|HU|MT|MU)_Q\d', net):
            return self.Q_COLOR[net[:2]]
        return 'purple' if net in self.PURPLE else 'green'

    # ---------------------------------------------------------------- two-leg parts
    def kind(self, ref):
        f = self.kparts[ref]['fzp']
        return 'cer' if 'ceramic' in f else 'elec' if 'electrolytic' in f else 'long'

    @staticmethod
    def geom(kind, col, y, rot):
        """connector0 at (col, y) -> (connector1 (col, y), body box in grid units)."""
        if kind == 'long':
            d = {0: (4, 0), 180: (-4, 0), 90: (0, 4), 270: (0, -4)}[rot]
            box = {0: (col + 0.37, y - 0.5, col + 4.67, y + 0.5), 180: (col - 3.63, y - 0.5, col + 0.67, y + 0.5),
                   90: (col + 0.02, y - 0.15, col + 1.03, y + 4.15),
                   270: (col + 0.02, y - 4.15, col + 1.03, y + 0.15)}[rot]
        elif kind == 'cer':
            d = {0: (1, 0), 180: (-1, 0), 90: (0, 1), 270: (0, -1)}[rot]
            box = {0: (col + 0.08, y - 4.48, col + 1.96, y - 2.0), 180: (col - 0.92, y + 2.0, col + 0.96, y + 4.48),
                   90: (col + 2.48, y - 0.44, col + 4.96, y + 1.44),
                   270: (col - 3.96, y - 1.44, col - 1.48, y + 0.44)}[rot]
        else:
            d = {0: (1, 0), 180: (-1, 0)}[rot]
            box = {0: (col + 0.03, y - 6.23, col + 2.0, y - 1.4), 180: (col - 0.96, y + 1.4, col + 1.01, y + 6.23)}[rot]
        return (col + d[0], y + d[1]), box

    def conn0_pad(self, ref):
        return next(p for p, c in self.kparts[ref]['pins'].items() if c == 'connector0')

    def legs(self, ref, h0, rot):
        """connector0 of `ref` in hole h0 -> ({pad: hole}, box) or None if the other leg misses the board."""
        (c1, y1), box = self.geom(self.kind(ref), int(h0[:-1]), ROWY[h0[-1]], rot)
        if y1 not in Y2ROW or not hexists(c1, Y2ROW[y1]):
            return None
        p0 = self.conn0_pad(ref)
        p1 = next(p for p in self.pads[ref] if p != p0)
        return {p0: h0, p1: f'{c1}{Y2ROW[y1]}'}, box

    def covered_by(self, box):
        out = []
        for col in range(max(1, int(box[0]) - 1), min(63, int(box[2]) + 1) + 1):
            x = col + 0.52
            if not box[0] + M < x < box[2] - M:
                continue
            for row, y in ROWY.items():
                if box[1] + M < y < box[3] - M and hexists(col, row):
                    out.append(f'{col}{row}')
        return out

    def overlaps(self, box):
        return [r for r, b in self.boxes.items()
                if min(b[2], box[2]) - max(b[0], box[0]) > 0.22 and min(b[3], box[3]) - max(b[1], box[1]) > 0.22]

    def check_place(self, ref, h0, rot, overlap_ok=False):
        got = self.legs(ref, h0, rot)
        if not got:
            return None
        where, box = got
        hs = list(where.values())
        k = [(int(h[:-1]), half(h[-1])) for h in hs]
        if k[0] == k[1] and k[0][1]:
            return None                                       # both legs in one strip
        for p, h in where.items():
            if not self.net_ok(h, self.pads[ref][p]):
                return None
        cov = [h for h in self.covered_by(box) if h not in hs]
        if any(h in self.used or h in self.reserved for h in cov):
            return None
        if not overlap_ok and self.overlaps(box):
            return None
        return where, box, cov

    def put(self, ref, net, hole, rot):
        """Place two-leg part `ref` with its `net` leg in `hole`."""
        for h0 in self.all_holes():
            got = self.legs(ref, h0, rot)
            if got and any(h == hole and self.pads[ref][p] == net for p, h in got[0].items()):
                r = self.check_place(ref, h0, rot, overlap_ok=True)
                assert r, f'{ref} {net}@{hole} rot {rot}: {got} blocked ' \
                          f'(over {[self.overlaps(got[1])]}, covers {self.covered_by(got[1])})'
                return self.commit(ref, h0, rot, *r)
        raise AssertionError(f'{ref}: no placement with {net} in {hole} at {rot}')

    def put_clear(self, ref, net, tries, fallback):
        """Like put(), but takes the first (hole, rotation) whose body overlaps no other part."""
        for hole, rot in tries:
            for h0 in self.all_holes():
                got = self.legs(ref, h0, rot)
                if got and any(h == hole and self.pads[ref][p] == net for p, h in got[0].items()):
                    r = self.check_place(ref, h0, rot)
                    if r:
                        print(f'  {ref}: {net} in {hole}, rotated {rot}')
                        return self.commit(ref, h0, rot, *r)
        return self.put(ref, net, *fallback)

    def commit(self, ref, h0, rot, where, box, cov):
        for p, h in where.items():
            self.claim(h, self.pads[ref][p], ref)
        self.cover |= set(cov)
        self.boxes[ref] = box
        xs = [box[0], box[2]] + [hxy(h)[0] for h in where.values()]
        ys = [box[1], box[3]] + [hxy(h)[1] for h in where.values()]
        self.rboxes[ref] = (min(xs) - 0.1, min(ys) - 0.1, max(xs) + 0.1, max(ys) + 0.1)
        self.actions.append(('part', (ref, f'pad:{self.conn0_pad(ref)}', h0), {'rotate': rot}))
        return where

    @staticmethod
    def all_holes():
        return [f'{c}{r}' for c in range(1, 64) for r in ROWY if hexists(c, r)]

    # ---------------------------------------------------------------- chips and the link header
    def chips(self):
        for ref, c, n, rot in self.CHIPS:
            h = f'{c + n // 2 - 1}F' if rot else f'{c}E'
            self.actions.append(('part', (ref, 'pad:1', h), {'rotate': rot}))
            self.boxes[ref] = self.rboxes[ref] = (c + 0.02, 8.5, c + n // 2 + 0.02, 12.5)
            for p in range(1, n + 1):
                if not rot:
                    col, row = (c + p - 1, 'E') if p <= n // 2 else (c + n - p, 'F')
                else:
                    col, row = (c + n // 2 - p, 'F') if p <= n // 2 else (c + p - n // 2 - 1, 'E')
                net = self.pads[ref].get(str(p)) or f'NC:{ref}.{p}'
                if net.lower().startswith('unconnected'):
                    net = f'NC:{ref}.{p}'
                self.claim(f'{col}{row}', net, ref)

    def link(self):
        pads = self.pads['JL']
        labels = [self.reader.short_label(pads[str(k)], 10) for k in range(1, len(pads) + 1)]
        self.header_part('JL', labels, 'JL link to display board',
                         'JL: link to the display board (pin k = display JL pin k)',
                         {str(k + 1): lab for k, lab in enumerate(labels)}, pins_edge='top')
        jx = {lab: -15 + k for k, lab in enumerate(labels)}
        for lab, x in jx.items():
            self.pinpos[f'JL.{lab}'] = (x, 40)
        self.actions.append(('offboard', ('JL', 'connector0', jx[labels[0]], 40), {}))
        chipq = {'U2', 'U3', 'U4', 'U5'}
        q = []
        for ref in chipq:
            for p, net in self.pads[ref].items():
                if re.fullmatch(r'(HT|HU|MT|MU)_Q\d', net):
                    col = next(c for (c, hf), n in self.strip.items() if n == net and hf == 'B'
                               and self.used.get(f'{c}E') == ref)
                    q.append((col, net))
        q.sort()
        for col, _ in q:
            self.reserved |= {f'{col}X', f'{col}W'}
        for depth, (col, net) in enumerate(q):
            ty = self.FAN_Y + depth
            self.w(f'{col}A', f'JL.{net}', net, [[col + 1, ty], [jx[net], ty]])
        # supply from the link header to the top rails, round the left of the board
        self.w('JL.GND', '3Z', 'GND', [[jx['GND'], 1]])
        self.w('JL.+12V', '3Y', '+12V', [[jx['+12V'], 2]])

    # ---------------------------------------------------------------- hand placement
    def pinned(self):
        # the 555 corner
        self.put('R1', '+12V', '59Y', 90)          # +12V -> DIS (59 top)
        self.put('R2', 'DIS', '59G', 0)            # DIS -> POT_A (63 top)
        # C3 keeps Fritzing's own leg order (no swap_pads): turned 0 deg its disc then stands in the top half
        self.kparts = S._load(self.name)['kicad']['parts']
        self.put_clear('C3', 'CV', [('61G', 0), ('61H', 0), ('61I', 0), ('61F', 0)], fallback=('61H', 180))   # CV (61 top) - 0 V (62 top), clear of U1
        self.put('R3', '+12V', '57B', 0)           # +12V (57 bottom) -> RUN (61 bottom)
        self.put('C1', 'GND', '55J', 0)            # - in U5's 0 V strip, + TC_SLOW (56 top), body over the rails
        self.put('C2', 'TC_FAST', '63A', 180)      # TC_FAST (63 bottom), - 0 V (62 bottom), body below the board
        self.put('D1', 'CLK_MU', '56C', 0)         # K CLK_MU (56 bottom), A OUT555 (U1 pin 3)
        self.put('R5', 'CLK_MU', '52C', 180)       # CLK_MU (U5 pin 5) -> 0 V (U5 pin 1)
        # columns 57 (+12V) and 62 (0 V) join the top and bottom rails
        self.own(57, 'T', '+12V')
        self.own(62, 'B', 'GND')
        self.w('57F', '57E', '+12V')
        self.w('62F', '62E', 'GND')
        # channel crossings in the free columns
        for col, net in ((9, 'HU_TC'), (18, 'START_D')):
            self.own(col, 'T', net)
            self.own(col, 'B', net)
            self.w(f'{col}F', f'{col}E', net)
        self.put('R37', 'START', '19G', 90)        # START (19 top) -> START_D (19 bottom), across the channel
        self.put('C18', 'START_D', '18C', 180)     # START_D (18 bottom) - 0 V (U3 pin 8)
        # right of U11 (columns 27-30): the start and minute-pulse network
        self.put('R6', '+12V', '31J', 180)         # START_RC (27 top, joined to U11 pin 1) -> +12V (U10 pin 14)
        self.put('C4', 'GND', '28H', 180)          # START_RC + (27 top), - 0 V (28 top); body over the channel
        self.put('R7', 'H_RQ', '22J', 270)         # H_RQ (U11 pin 5) -> top 0 V rail
        self.put('R4', '+12V', '23W', 270)         # bottom +12V rail -> MIN_RC (U11 pin 11)
        self.put('D3', 'H_RQ', '29G', 180)         # K H_RQ (29 top), A START (U11 pin 2)
        self.own(29, 'B', 'H_RQ')
        self.w('29F', '29E', 'H_RQ')
        self.put('D4', 'H_RQ', '30E', 270)         # K H_RQ (30 bottom), A AND13 (30 top, joined to U10 pin 10)
        self.put('C5', 'H_RQ', '29C', 180)         # H_RQ (29 bottom) - 0 V (28 bottom)
        self.put('C6', 'MIN_RC', '38C', 180)       # MIN_RC (38 bottom) - 0 V (U10 pin 7)
        self.put('D2', 'CLK_MU', '47G', 90)        # K CLK_MU (47 top), A MIN_P (47 bottom)

    # ---------------------------------------------------------------- automatic placement
    AUTO = ['C11', 'C12', 'C13', 'C14', 'C15', 'C16', 'C17']
    DECAP = {'C11': 58, 'C12': 1, 'C13': 10, 'C14': 39, 'C15': 48, 'C16': 31, 'C17': 26}

    def nearest(self, net, col, hf):
        best = 99
        for (c, h), n in self.strip.items():
            if n == net:
                best = min(best, abs(c - col) + (4 if h != hf else 0))
        return best

    def auto_place(self):
        for ref in self.AUTO:
            best = None
            for h0 in self.all_holes():
                for rot in ((0, 180) if self.kind(ref) == 'elec' else (0, 90, 180, 270)):
                    r = self.check_place(ref, h0, rot)
                    if not r:
                        continue
                    cost = self.place_cost(ref, *r)
                    if cost is not None and (best is None or cost < best[0]):
                        best = (cost, h0, rot, r)
            assert best, f'{ref}: nowhere to go; free strips ' + str(sorted(
                (c, h) for c in range(1, 64) for h in 'TB' if (c, h) not in self.strip))
            print(f'  auto {ref}: {best[3][0]} rot {best[2]} cost {best[0]:.1f}')
            self.commit(ref, best[1], best[2], *best[3])

    def place_cost(self, ref, where, box, cov):
        if ref in self.DECAP and any(h[-1] not in 'ZYXW' for h in where.values()):
            return None                                       # decoupling caps stand on the rails
        cost = 0.0
        newstrips = {}
        for p, h in where.items():
            net = self.pads[ref][p]
            col, row = int(h[:-1]), h[-1]
            if row in 'ZYXW':
                cost += 0.5
                continue
            hf = half(row)
            if self.strip.get((col, hf)) == net:
                continue
            if net in POWER:
                cost += 4
            else:
                cost += 4 + 0.5 * self.nearest(net, col, hf)
            newstrips[(col, hf)] = net
        if ref in self.DECAP:
            cost += 0.3 * abs(int(where[self.conn0_pad(ref)][:-1]) - self.DECAP[ref])
        # every strip in use keeps a free hole for its wires
        taken = set(where.values()) | set(cov)
        for (col, hf) in {(int(h[:-1]), half(h[-1])) for h in taken if half(h[-1])}:
            net = self.strip.get((col, hf)) or newstrips.get((col, hf))
            if not net or net.startswith('NC:'):
                continue
            free = [h for h in self.free_holes(col, hf, net) if h not in taken]
            need = 2 if net not in POWER and len(self.strips_of(net)) >= 2 else 1
            if len(free) < need:
                return None
            cost += 1.0 / len(free)
        if any(h[-1] in 'ZYXW' for h in cov):
            cost += 2                                         # one layout note: covers rail holes
        for h in cov:
            cost += 0.1 if h[-1] in 'ZYXW' else (0.4 if self.hole_net(h) else 0.15)
        return cost

    # ---------------------------------------------------------------- wires
    def pt(self, end):
        return self.pinpos[end] if end in self.pinpos else hxy(end)

    def ctx(self, net):
        """What a new wire of `net` must keep clear of: holes and wires of other nets, part bodies and leads."""
        holes = [hxy(h) + (h,) for h in self.used if self.hole_net(h) != net]
        segs = [(c, d) for c, d, n in self.segs if n != net]
        free = [hxy(h) for h in self.all_holes() if h not in self.used and h not in self.cover]
        return holes, segs, list(self.rboxes.values()), free

    @staticmethod
    def route_cost(pts, ends, ctx):
        holes, segs, boxes, free = ctx
        endxy = [hxy(e) for e in ends if e[-1].isalpha() and e[:-1].isdigit()]
        cost = 0.0
        for a, b in zip(pts, pts[1:]):
            x0, x1 = min(a[0], b[0]) - 0.5, max(a[0], b[0]) + 0.5
            y0, y1 = min(a[1], b[1]) - 0.5, max(a[1], b[1]) + 0.5
            for x, y, h in holes:
                if x0 < x < x1 and y0 < y < y1 and _pt_seg((x, y), a, b)[0] < 0.42:
                    cost += 200                               # looks connected: a last resort
            for x, y in free:                                 # a wire over a free hole blocks it for later wires
                if x0 < x < x1 and y0 < y < y1 and _pt_seg((x, y), a, b)[0] < 0.42:
                    cost += 6
            for c, d in segs:
                if max(c[0], d[0]) < x0 or min(c[0], d[0]) > x1 or max(c[1], d[1]) < y0 or min(c[1], d[1]) > y1:
                    continue
                cost += seg_clash(a, b, c, d)
            for box in boxes:
                if box[2] < x0 or box[0] > x1 or box[3] < y0 or box[1] > y1:
                    continue
                if seg_box(a, b, box):
                    cost += 15
            dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
            if dx > 0.6 and dy > 0.6 and dx + dy > 2.5:
                cost += 2                                     # long slants read badly
            cost += 0.03 * (dx * dx + dy * dy) ** 0.5 + 0.05
        return cost

    def misleading(self, r):
        """What makes wire r look connected to another net: a hole of another net under it, another net's wire
        closer than ~4 px, or one of its own ends in a hole that another net's wire crosses."""
        holes, segs, _, _ = self.ctx(r['net'])
        n = 0
        for a, b, _ in r['segs']:
            n += sum(1 for x, y, h in holes if _pt_seg((x, y), a, b)[0] < 0.42)
            n += sum(1 for c, d in segs if seg_clash(a, b, c, d) == 200)
        for e in (r['a'], r['b']):
            if e not in self.pinpos:
                n += sum(1 for c, d in segs if _pt_seg(hxy(e), c, d)[0] < 0.42)
        return n

    def repair(self, passes=6):
        """Rip-up and reroute: a wire routed early can't see holes and wires added after it. Each pass takes every
        wire that now looks connected to another net, pulls it out and routes it again against the finished board."""
        self.quiet = True
        for k in range(passes):
            bad = sorted(((self.misleading(r), i) for i, r in enumerate(self.routed)), reverse=True)
            bad = [(n, i) for n, i in bad if n]
            print(f'  repair pass {k + 1}: {len(bad)} wire(s) look connected to another net')
            if not bad:
                break
            for n, i in bad:
                r = self.routed[i]
                if r is None or not self.misleading(r):
                    continue
                self.actions[r['act']] = None
                ids = {id(x) for x in r['segs']}
                self.segs = [x for x in self.segs if id(x) not in ids]
                for e in (r['a'], r['b']):
                    if e not in self.pinpos:
                        del self.used[e]
                self.routed[i] = None
                r['redo']()
            self.routed = [r for r in self.routed if r]
        for r in self.routed:
            if self.misleading(r):
                print(f"  still looks connected: {r['net']} {r['a']}-{r['b']} via {[ (round(a[0],1),a[1]) for a,b,_ in r['segs']][1:]}")
        self.quiet = False

    @staticmethod
    def node(h):
        return h[-1] if h[-1] in 'ZYXW' else (int(h[:-1]), half(h[-1]))

    def find(self, n):
        while self.uf.get(n, n) != n:
            n = self.uf[n]
        return n

    def w(self, a, b, net, via=None):
        for e in (a, b):
            if e not in self.pinpos:
                self.claim(e, net, f'wire {net}')
        if a not in self.pinpos and b not in self.pinpos:
            self.uf[self.find(self.node(a))] = self.find(self.node(b))
        pts = [self.pt(a)] + [tuple(v) for v in (via or [])] + [self.pt(b)]
        new = [(p, q, net) for p, q in zip(pts, pts[1:])]
        self.segs += new
        self.nw += 1
        self.actions.append(('wire', (a, b, self.color(net), via), {}))
        return new

    def best_wire(self, net, starts, ends, templates, redo=None):
        best = None
        ctx = self.ctx(net)
        for a in starts:
            for b in ends:
                for via in templates(a, b):
                    pts = [self.pt(a)] + [tuple(v) for v in via] + [self.pt(b)]
                    c = self.route_cost(pts, {a, b}, ctx)
                    if best is None or c < best[0]:
                        best = (c, a, b, via)
        assert best, f'{net}: no holes for {starts} -> {ends}'
        new = self.w(best[1], best[2], net, best[3] or None)
        if redo:
            self.routed.append({'net': net, 'a': best[1], 'b': best[2], 'segs': new, 'act': len(self.actions) - 1,
                                'redo': redo})
        if best[0] >= 5 and not getattr(self, 'quiet', False):
            print(f'  wire {net} {best[1]}-{best[2]} via {best[3]}: cost {best[0]:.0f}')
        return best[0]

    def channel_x(self):
        """Integer x where a wire can cross the centre channel without passing over a part."""
        return [x for x in range(1, 65) if not any(b[0] + 0.22 < x < b[2] - 0.22 and b[1] < 11.5 and b[3] > 9.5
                                                    for b in self.boxes.values())]

    # horizontal lanes (whole grid units: fritzing-mcp rounds bend points): between the top rails and row J, above
    # the board, between row A and the bottom rails, and three just under the board's edge, above the JL fan
    TLANES = (3, 4, -1)
    BLANES = (17, 18, 21, 22, 23)
    FAN_Y = 24                       # first lane of the BCD fan down to JL (one lane per line: 24 ... 39)

    def templates(self, a, b):
        out = [[]]
        (ca, ra), (cb, rb) = (int(a[:-1]), a[-1]), (int(b[:-1]), b[-1])
        ha, hb = half(ra), half(rb)
        xa = ca + 1 if cb > ca else ca
        xb = cb if cb > ca else cb + 1
        if abs(ca - cb) < 2:
            return out
        if ha == hb == 'B':
            for ly in self.BLANES:
                out.append([[xa, ly], [xb, ly]])
        if ha == hb == 'T':
            for ly in self.TLANES:
                out.append([[xa, ly], [xb, ly]])
        if ha != hb:
            (ct, xt), (cbm, xbm) = ((ca, xa), (cb, xb)) if ha == 'T' else ((cb, xb), (ca, xa))
            lo, hi = min(ca, cb) - 3, max(ca, cb) + 4
            for xf in self.chx:
                if not lo <= xf <= hi:
                    continue
                for lt in self.TLANES:
                    for lb in self.BLANES:
                        v = [[xt, lt], [xf, lt], [xf, lb], [xbm, lb]]
                        v = [p for i, p in enumerate(v) if i == 0 or p != v[i - 1]]
                        out.append(v if ha == 'T' else v[::-1])
        return out

    def to_rail(self, col, hf, net):
        rail = {('T', 'GND'): 'Z', ('T', '+12V'): 'Y', ('B', 'GND'): 'X', ('B', '+12V'): 'W'}[(hf, net)]
        rails = [f'{col + d}{rail}' for d in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5) if self.net_ok(f'{col + d}{rail}', net)]
        return self.best_wire(net, self.free_holes(col, hf, net), rails, lambda a, b: [[]],
                              redo=lambda: self.to_rail(col, hf, net))

    def power(self):
        """Each strip on GND / +12V gets a wire to its nearest rail."""
        for (col, hf), net in sorted(self.strip.items()):
            if net in POWER:
                self.to_rail(col, hf, net)

    def route(self, only=None):
        """Signals: a minimum spanning tree over each net's strips, longest nets first."""
        nets = sorted({n for n in self.strip.values() if n not in POWER and not n.startswith('NC:')},
                      key=lambda n: -max(c for (c, h) in self.strips_of(n)) + min(c for (c, h) in self.strips_of(n)))
        nets = [n for n in nets if not only or n in only]
        for net in nets:
            st = self.strips_of(net)
            while len({self.find(s) for s in st}) > 1:
                d, s, t = min((abs(s[0] - t[0]) + (4 if s[1] != t[1] else 0), s, t) for s in st for t in st
                              if self.find(s) != self.find(t))
                self.link_strips(net, s, t)

    def link_strips(self, net, s, t):
        return self.best_wire(net, self.free_holes(*s), self.free_holes(*t), self.templates,
                              redo=lambda: self.link_strips(net, s, t))

    # ---------------------------------------------------------------- terminals above the board
    # the 555 corner's terminal wires, by hand (nested so they don't cross): (header, pin) -> (via, holes to try)
    TERM_ROUTES = {('J5', 'TC_SLOW'): ([[52, -1], [57, -1], [57, 4]], ['56I', '56H', '56G']),
                   ('J5', 'TH'): ([[53, -2], [60, -2], [60, 4]], ['60J', '60I']),
                   ('J5', 'TC_FAST'): ([[54, -3], [64, -3], [64, 13]], ['63D', '63C', '63B']),
                   ('J6', 'TH'): ([[59, -4], [61, -4], [61, 4]], ['60I', '60J']),
                   ('J6', 'POT_A'): ([[60, -5], [63, -5], [63, 4]], ['63J', '63I', '63H']),
                   ('J2', 'RUN'): ([[66, 14]], ['61C', '61D']),
                   ('J2', 'GND'): ([[67, 15]], ['62B', '62C', '62D'])}

    def headers(self):
        for ref, labels, title, x0 in self.TERMS:
            pads = self.pads[ref]
            p2l = {p: self.reader.short_label(n, 10) for p, n in pads.items()}
            assert set(p2l.values()) == set(labels), (ref, p2l, labels)
            self.header_part(ref, labels, title, title, p2l)
            self.actions.append(('offboard', (ref, 'connector0', x0, self.TERM_Y), {}))
            for k, lab in enumerate(labels):
                self.pinpos[f'{ref}.{lab}'] = (x0 + k, self.TERM_Y)
        for (ref, lab), (via, holes) in self.TERM_ROUTES.items():
            net = next(n for n in self.pads[ref].values() if self.reader.short_label(n, 10) == lab)
            h = next(h for h in holes if self.net_ok(h, net))
            self.w(f'{ref}.{lab}', h, net, via)

    def terminals(self):
        for ref, labels, title, x0 in self.TERMS:
            for k, lab in enumerate(labels):
                if (ref, lab) in self.TERM_ROUTES:
                    continue
                self.term_wire(ref, lab, x0 + k)

    def term_wire(self, ref, lab, px):
        """One terminal pin's wire, to the nearest free hole of its net (repair() may route it again)."""
        net = next(n for n in self.pads[ref].values() if self.reader.short_label(n, 10) == lab)
        end = f'{ref}.{lab}'
        holes = [h for s in self.strips_of(net) for h in self.free_holes(*s) if h[-1] in TOPR]
        if net in POWER:
            holes += [f'{c}{rail}' for c in range(3, 62) for rail in ('ZX' if net == 'GND' else 'YW')
                      if self.net_ok(f'{c}{rail}', net) and (rail in 'ZY' or c >= 55)]
        else:
            holes += [h for s in self.strips_of(net) for h in self.free_holes(*s) if h[-1] in BOTR]
        holes = [h for h in holes if abs(int(h[:-1]) - px) < 14]
        self.best_wire(net, [end], holes, lambda a, b: self.term_templates(px, b),
                       redo=lambda: self.term_wire(ref, lab, px))

    def term_templates(self, px, h):
        c, row = int(h[:-1]), h[-1]
        out = []
        low = row in BOTR or row in 'XW'
        for vx in sorted({c, c + 1, 64, 65, 66, 67} if low else {c, c + 1}):
            if low and c + 1 < vx < 64:
                continue
            for yb, L in [(yb, L) for yb in ([0] if row in 'ZY' else [4, 3] if row in TOPR else [ROWY[row]])
                          for L in (-1, -2, -3, -4, -5)]:
                v = [[px, L], [vx, L], [vx, yb]]
                v = [p for i, p in enumerate(v) if i == 0 or p != v[i - 1]]
                if v[0] == [px, L] and px == vx:
                    v = [[vx, yb]]
                out.append(v)
        return out


def publish(name, render):
    """Render (Fritzing exports the PNGs) and copy the .fzz and PNGs to ../out/fritzing/."""
    OUT.mkdir(parents=True, exist_ok=True)
    if render:
        got = S.render(name, ['breadboard', 'schematic'])
        msgs = [g for g in got if isinstance(g, str)]
        print('\n'.join(msgs))
        assert any('exit code 0' in m for m in msgs), msgs
    d = S._sk_dir(name)
    for f in [d / f'{name}.fzz', d / f'{name}_breadboard.png', d / f'{name}_schematic.png']:
        if f.exists():
            shutil.copy2(f, OUT / f.name)


def main(argv):
    split_netlist.main()
    which = [a for a in argv if not a.startswith('-')] or ['counter', 'display']
    render = '--no-render' not in argv
    summary = []
    for b in which:
        cls = {'display': Display, 'counter': Counter}[b]
        brd = cls(f'fastclock_{b}', HERE / f'fastclock_{b}.net')
        brd.build()
        text, warn, tidy, check = brd.report()
        (HERE / f'fastclock_{b}_check.txt').write_text(text, encoding='utf-8')
        print(f'===== {brd.name}: {len(warn)} WARNINGS, {len(tidy)} TIDINESS notes')
        print('\n'.join(warn))
        print('\n'.join(tidy))
        print(check)
        summary.append(f'{brd.name}: {check.splitlines()[-1].strip()} | {len(warn)} WARNINGS, {len(tidy)} TIDINESS')
        publish(brd.name, render)
    for f in ['split_netlist.py', 'build_breadboards.py', 'split_proof.txt', 'fastclock_counter.net',
              'fastclock_display.net', 'fastclock_counter_check.txt', 'fastclock_display_check.txt']:
        if (HERE / f).exists():
            shutil.copy2(HERE / f, OUT / f)
    print('\n'.join(summary))


if __name__ == '__main__':
    main(sys.argv[1:])
