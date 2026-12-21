"""Logic-level simulation of CMOS (CD4000) boards, driven by KiCad's exported netlist.

Why: a SPICE run of a dozen 4000-series chips over hours of clock is slow and KiCad ships no CD4000 models.
Most board bugs are wiring bugs (wrong pin, swapped segment, carry to the wrong chip) or load/reset timing
races. This models each chip by its datasheet pin numbers, written independently of the design file, so it
checks the netlist you will fabricate, not your intent.

Modelled: CD40192 (BCD up/down counter: async MR, async level-sensitive PL, TCU/TCD), CD4511 (BCD->7seg, LT/BI;
LE must be low), CD4081/4071/4011/4001/4070/4077 (quad 2-input gates), CD40106/4069 (inverters), 1N4148-style
diode-OR nodes with a pull-down, 7-segment common-cathode displays read through series resistors.
Not modelled: analog timing (555, RC values: compute those), supply ramps, propagation-delay races shorter than a
counter's own reset loop. Timing-dependent nodes are declared:
  stretch  nets held high by an RC after their drivers fall (e.g. a 1 nF / 1 M load stretcher)
  delayed  {net: source}: an RC copy of source that is slower than every stretch
Harness nets (switches, RC inputs, the 555 output) are forced with sim.ext[net] = 0/1, then sim.step().

To add a chip: write a function (sim, ref) -> None that reads pins with sim.get(ref, pin) and drives with
sim.put(net, value), and register it in CHIPS under the part's value stem (e.g. '4029')."""
from .sexp import parse, find, find1

class Netlist:
    def __init__(self, path):
        root = parse(open(path, encoding='utf-8').read())[0]
        self.val, self.pin_net, self.net_pins = {}, {}, {}
        for c in find(find1(root, 'components'), 'comp'):
            self.val[find1(c, 'ref')[1]] = find1(c, 'value')[1]
        for n in find(find1(root, 'nets'), 'net'):
            name = find1(n, 'name')[1].lstrip('/')
            for nd in find(n, 'node'):
                r, p = find1(nd, 'ref')[1], find1(nd, 'pin')[1]
                self.pin_net[(r, p)] = name; self.net_pins.setdefault(name, []).append((r, p))
    def refs(self, stem):
        return sorted(r for r, v in self.val.items() if stem_of(v) == stem)

def stem_of(value):
    v = value.upper().split()[0]
    for pre in ('CD', 'HEF', 'MC1'):
        if v.startswith(pre): v = v[len(pre):]
    while v and v[-1].isalpha(): v = v[:-1]
    return v

# ---- datasheet pinouts ----
C192 = dict(P0='15', P1='1', P2='10', P3='9', Q0='3', Q1='2', Q2='6', Q3='7', CPD='4', CPU='5', PL='11', MR='14', TCU='12', TCD='13')
C511 = dict(A='7', B='1', C='2', D='6', LT='3', BI='4', LE='5', a='13', b='12', c='11', d='10', e='9', f='15', g='14')
QUAD_2IN = [('1', '2', '3'), ('5', '6', '4'), ('8', '9', '10'), ('12', '13', '11')]     # 4001 4011 4070 4071 4077 4081
HEX_INV = [('1', '2'), ('3', '4'), ('5', '6'), ('9', '8'), ('11', '10'), ('13', '12')]  # 4069 40106
SEG7_4511 = {0: 'abcdef', 1: 'bc', 2: 'abdeg', 3: 'abcdg', 4: 'bcfg', 5: 'acdfg', 6: 'cdefg', 7: 'abc', 8: 'abcdefg', 9: 'abcfg'}
SEG7_ANY = dict(SEG7_4511); SEG7_ANY.update({6: 'acdefg', 9: 'abcdfg'})                    # tails accepted on read-back

def gate(fn):
    def model(sim, r):
        for a, b, o in QUAD_2IN: sim.put(sim.n(r, o), fn(sim.get(r, a), sim.get(r, b)))
    return model
def inverters(sim, r):
    for i, o in HEX_INV: sim.put(sim.n(r, o), 1 - sim.get(r, i))
def c40192(sim, r):
    q = sim.state.setdefault(r, 0)
    up, dn = sim.get(r, C192['CPU']), sim.get(r, C192['CPD'])
    pu, pd = sim.state.get((r, 'up'), up), sim.state.get((r, 'dn'), dn)
    if sim.get(r, C192['MR']): q = 0
    elif not sim.get(r, C192['PL']): q = sum(sim.get(r, C192['P%d' % i]) << i for i in range(4))
    elif up and not pu and dn: q = (q + 1) % 10 if q < 10 else 0
    elif dn and not pd and up: q = (q - 1) % 10 if q < 10 else 9
    sim.state[(r, 'up')], sim.state[(r, 'dn')] = up, dn
    if q != sim.state[r]: sim.state[r] = q; sim.changed = True
    for i in range(4): sim.put(sim.n(r, C192['Q%d' % i]), (q >> i) & 1)
    sim.put(sim.n(r, C192['TCU']), 0 if (q == 9 and not up) else 1)
    sim.put(sim.n(r, C192['TCD']), 0 if (q == 0 and not dn) else 1)
CHIPS = {'40192': c40192, '4081': gate(lambda a, b: a & b), '4071': gate(lambda a, b: a | b),
         '4011': gate(lambda a, b: 1 - (a & b)), '4001': gate(lambda a, b: 1 - (a | b)),
         '4070': gate(lambda a, b: a ^ b), '4077': gate(lambda a, b: 1 - (a ^ b)),
         '40106': inverters, '4069': inverters}

class Sim:
    def __init__(self, nl, stretch=(), delayed=None, diodes=('1N4148', '1N914'), power={'+12V': 1, '+5V': 1, 'GND': 0}):
        self.nl, self.stretch, self.delayed = nl, set(stretch), dict(delayed or {})
        self.v = {n: 0 for n in nl.net_pins}; self.v.update({k: v for k, v in power.items() if k in self.v})
        self.power = power; self.state = {}; self.ext = {}; self.hold = False
        self.ors = {}
        for d, val in nl.val.items():
            if val.split()[0] in diodes:          # KiCad Device:D: pin 1 = K, pin 2 = A
                self.ors.setdefault(nl.pin_net[(d, '1')], []).append(nl.pin_net[(d, '2')])
        self.chips = [(CHIPS[stem_of(v)], r) for r, v in sorted(nl.val.items()) if stem_of(v) in CHIPS]
    def n(self, ref, pin): return self.nl.pin_net[(ref, pin)]
    def get(self, ref, pin): return self.v[self.n(ref, pin)]
    def put(self, net, x):
        if net.startswith('unconnected') or net in self.power or net in self.ext or net in self.delayed: return
        if self.v[net] != x: self.v[net] = x; self.changed = True
    def settle(self):
        for _ in range(500):
            self.changed = False
            for net, x in self.ext.items(): self.v[net] = x
            for fn, r in self.chips: fn(self, r)
            for k, anodes in self.ors.items():
                self.put(k, 1 if (k in self.stretch and self.hold) else max(self.v[a] for a in anodes))
            if not self.hold:
                for net, src in self.delayed.items():
                    if self.v[net] != self.v[src]: self.v[net] = self.v[src]; self.changed = True
            if not self.changed: return
        raise RuntimeError('logic did not settle (oscillation?)')
    def step(self):
        """Settle; if a stretch node is high, hold it (and every delayed copy) through one more settle, then release."""
        self.settle()
        if any(self.v[s] for s in self.stretch):
            self.hold = True; self.settle(); self.hold = False; self.settle()

    def read_7seg(self, ref, pinmap):
        """Digit shown by a common-cathode display: pinmap {segment: pin}. Follows each segment pin through its
        series resistor to the driving CD4511 output. Returns '0'-'9', ' ' (blank) or '?'."""
        lit = ''
        for seg in 'abcdefg':
            dnet = self.n(ref, pinmap[seg])
            res = [r for (r, p) in self.nl.net_pins[dnet] if r.startswith('R')]
            if len(res) != 1: return '?'
            src = [self.nl.pin_net[(res[0], p)] for p in ('1', '2') if self.nl.pin_net[(res[0], p)] != dnet][0]
            drv = [(r, p) for (r, p) in self.nl.net_pins[src] if stem_of(self.nl.val[r]) == '4511']
            if len(drv) != 1: return '?'
            dr, dp = drv[0]
            if self.get(dr, C511['LE']): return '?'                       # latch mode not modelled
            if not self.get(dr, C511['LT']): on = True
            elif not self.get(dr, C511['BI']): on = False
            else:
                bcd = sum(self.get(dr, C511[k]) << i for i, k in enumerate('ABCD'))
                name = [k for k, v in C511.items() if v == dp][0]
                on = bcd <= 9 and name in SEG7_4511[bcd]
            if on: lit += seg
        if not lit: return ' '
        hit = [str(d) for d, s in SEG7_4511.items() if s == lit] or [str(d) for d, s in SEG7_ANY.items() if s == lit]
        return hit[0] if hit else '?'
