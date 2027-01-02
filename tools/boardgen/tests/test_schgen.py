"""Does the schematic generator draw what the design says? Reads the wires back out of the drawing and compares.
No KiCad needed: it makes its own small symbols. Run: python tools/boardgen/tests/test_schgen.py
Exit code 1 if any two nets touch, or any pin does not reach its own net."""
import contextlib, io, os, random, sys, tempfile
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from boardgen.schgen import Design, lib_pins
from boardgen.sexp import find, find1

NC, fails = 'NC', 0
POWER = {'+3V3': 'power:+3V3', 'GND': 'power:GND'}
ANGLE = {'L': 0, 'R': 180, 'B': 90, 'T': 270}


def symbol(name, pins):
    """pins: [(number, side, x, y)], library coordinates (y up)"""
    return '(symbol "%s" (property "Reference" "U" (at 0 0 0)) (property "Value" "%s" (at 0 0 0)) (symbol "%s_1_1" %s))' % (
        name, name, name, ' '.join('(pin passive line (at %g %g %d) (length 2.54) (name "~") (number "%s"))' % (x, y, ANGLE[s], n)
                                   for n, s, x, y in pins))

def library(path, symbols):
    open(path, 'w', encoding='utf-8').write('(kicad_symbol_lib (version 20251024) (generator "test") %s)' % ' '.join(symbols))


def on(p, a, b):
    """Is point p on the wire a-b? Wires here are only vertical or horizontal."""
    return min(a[0], b[0]) - .01 <= p[0] <= max(a[0], b[0]) + .01 and min(a[1], b[1]) - .01 <= p[1] <= max(a[1], b[1]) + .01


def same(p, q): return abs(p[0] - q[0]) + abs(p[1] - q[1]) < .02


def trace(d):
    """-> problems found in what Design d drew"""
    wires, dots, names, pins, bad = [], [], [], [], []
    for e in d.items:
        at = find1(e, 'at')
        if e[0] == 'wire': wires.append([(float(q[1]), float(q[2])) for q in find(find1(e, 'pts'), 'xy')])
        elif e[0] == 'junction': dots.append((float(at[1]), float(at[2])))
        elif e[0] == 'label': names.append((e[1], (float(at[1]), float(at[2]))))
        elif e[0] == 'symbol' and find1(e, 'lib_id')[1] in POWER.values():
            names.append((find1(e, 'lib_id')[1].split(':')[1], (float(at[1]), float(at[2]))))
    for p in d.parts:
        for unit, (x, y) in p['units'].items():
            for n, (px, py, _) in lib_pins(d.flatten(*p['lib'].split(':')), unit).items():
                pins.append((p['ref'] + '.' + n, p['pins'][n], (x + px, y - py)))

    def grow(start, loose):
        """Every wire reached from a point. loose: any touch counts. Strict: only wire ends and junction dots join."""
        seen, todo = set(), [start]
        while todo:
            p = todo.pop()
            for i, (a, b) in enumerate(wires):
                if i in seen or not on(p, a, b): continue
                if not loose and not any(same(p, q) for q in [a, b] + dots): continue
                seen.add(i); todo += [a, b]
                if loose: todo += [q for w in wires for q in w if on(q, a, b)]
        return seen
    for who, net, at in pins:
        near = lambda seen: {n for n, q in names if any(on(q, *wires[i]) for i in seen)}
        touch = near(grow(at, True))
        if net == NC:
            if touch: bad.append('%s is not connected, but touches %s' % (who, sorted(touch)))
            continue
        if touch - {net}: bad.append('%s (%s) is shorted to %s' % (who, net, sorted(touch - {net})))
        if net not in near(grow(at, False)): bad.append('%s does not reach its net %s' % (who, net))
    return bad


def draw(tmp, pins, nets):
    library(os.path.join(tmp, 't.kicad_sym'), [symbol('PART', pins)])
    d = Design('t', power_nets=POWER, extra_libs={'t': os.path.join(tmp, 't.kicad_sym'), 'power': os.path.join(tmp, 'power.kicad_sym')})
    d.part('U1', 't:PART', 'PART', '', nets, (100.33, 100.33))
    with contextlib.redirect_stdout(io.StringIO()): d.write(tmp)        # the single-pin net warnings are expected here
    return trace(d)


def check(title, bad):
    global fails
    print(('ok    ' if not bad else 'WRONG ') + title)
    for b in bad[:4]: print('        ' + b)
    fails += bool(bad)


def left(*nets):
    """Pins down the left side, 2.54 mm apart, like a small IC"""
    return [(str(i + 1), 'L', -10.16, 7.62 - 2.54 * i) for i in range(len(nets))], {str(i + 1): n for i, n in enumerate(nets)}


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        library(os.path.join(tmp, 'power.kicad_sym'), [symbol(n, [('1', 'T', 0, 0)]) for n in ('+3V3', 'GND', 'PWR_FLAG')])
        # found 2027-01-02 on a MAX3485: RO on a signal, RE and DE on GND, DI on +3V3
        check('two GND pins boxed in by a signal above and +3V3 below', draw(tmp, *left('SIG', 'GND', 'GND', '+3V3')))
        check('two supply pins boxed in by signals', draw(tmp, *left('A', '+3V3', '+3V3', 'B')))
        check('four GND pins boxed in by signals', draw(tmp, *left('A', 'GND', 'GND', 'GND', 'GND', 'B')))
        check('two GND pins boxed in by unconnected pins', draw(tmp, *left(NC, 'GND', 'GND', NC)))
        check('one GND pin boxed in by signals', draw(tmp, *left('A', 'GND', 'B')))
        check('GND pair with room below', draw(tmp, *left('A', 'GND', 'GND')))
        check('GND pair with room above only', draw(tmp, *left('GND', 'GND', 'B')))
        # rounding: at some heights two pins exactly 5.08 mm apart looked further apart, and GND met +3V3 halfway
        bad = []
        for i in range(40):
            y = 25.4 - 1.27 * i
            bad += draw(tmp, [('1', 'L', -10.16, y), ('2', 'L', -10.16, y - 5.08)], {'1': 'GND', '2': '+3V3'})
        check('GND pin with a supply pin 5.08 mm below it, at 40 heights', bad)
        rng, bad, n = random.Random(1), [], 3000
        for _ in range(n):
            pins, nets, k = [], {}, 0
            for s in 'LRTB':
                for i in range(rng.randint(0, 9 if s in 'LR' else 4)):
                    if rng.random() < .2: continue                      # gaps between pins
                    k += 1
                    pins.append((str(k), s, -12.7, 10.16 - 2.54 * i) if s == 'L' else (str(k), s, 12.7, 10.16 - 2.54 * i) if s == 'R'
                                else (str(k), s, -5.08 + 2.54 * i, 15.24) if s == 'T' else (str(k), s, -5.08 + 2.54 * i, -15.24))
                    nets[str(k)] = rng.choice(['GND', 'GND', '+3V3', '+3V3', NC, 'N%d' % k, 'N%d' % k])
            if pins:
                b = draw(tmp, pins, nets)
                if b: bad.append(b[0])
        check('%d random parts%s' % (n, ': %d drawn wrong' % len(bad) if bad else ''), bad)
    print('\n%s' % ('DRAWINGS MATCH THE DESIGN' if not fails else '%d WRONG' % fails)); sys.exit(bool(fails))
