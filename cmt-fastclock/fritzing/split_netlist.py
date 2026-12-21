"""Split the cmt-fastclock KiCad netlist into two breadboard sub-netlists joined by a link connector JL.

    python fritzing/split_netlist.py

Reads  cmt-fastclock.net (kicad-cli s-expression netlist; never modified)
Writes fritzing/fastclock_counter.net   U1-U5, U10, U11, their R/C/D, C11-C17, J1-J6, JL
       fritzing/fastclock_display.net   U6-U9, R9-R36, DS1-DS4, D5, D6, R8, C7-C10, JL
       fritzing/split_proof.txt         what was compared and the result

JL is added to BOTH sub-netlists with one pin per net that has pins on both boards (computed, not assumed).
JL pin k carries the same net on both sides, so plugging the two JL headers together (pin k to pin k) must
reproduce the full netlist. The script asserts that, pin for pin, and also checks the full netlist against
gen/design.py (the design's source of truth). Mounting holes H1-H4 have no pads in any net and are left out.
"""
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
FULL = PROJ / 'cmt-fastclock.net'

# ------------------------------------------------------------------ board membership
COUNTER = (['U1', 'U2', 'U3', 'U4', 'U5', 'U10', 'U11'] +
           [f'R{i}' for i in (1, 2, 3, 4, 5, 6, 7, 37)] +
           [f'C{i}' for i in (1, 2, 3, 4, 5, 6, 18)] + [f'C{i}' for i in range(11, 18)] +
           ['D1', 'D2', 'D3', 'D4'] + [f'J{i}' for i in range(1, 7)])
DISPLAY = (['U6', 'U7', 'U8', 'U9'] + [f'R{i}' for i in range(9, 37)] + ['DS1', 'DS2', 'DS3', 'DS4'] +
           ['D5', 'D6', 'R8'] + [f'C{i}' for i in range(7, 11)])
LEFT_OUT = ['H1', 'H2', 'H3', 'H4']          # mounting holes: no electrical pads
LINK = 'JL'


# ------------------------------------------------------------------ s-expressions that round-trip
def parse(text):
    """Tokens keep their kind: ('s', str) quoted string, ('a', str) bare atom; lists are Python lists."""
    stack, cur, i, n = [], [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '(':
            stack.append(cur)
            cur = []
            i += 1
        elif c == ')':
            done, cur = cur, stack.pop()
            cur.append(done)
            i += 1
        elif c == '"':
            j, buf = i + 1, []
            while text[j] != '"':
                if text[j] == '\\':
                    j += 1
                buf.append(text[j])
                j += 1
            cur.append(('s', ''.join(buf)))
            i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in '()"':
                j += 1
            cur.append(('a', text[i:j]))
            i = j
    assert not stack and len(cur) == 1
    return cur[0]


def emit(node, depth=0):
    tab = '\t' * depth
    head = []
    rest = []
    for k in node:
        (rest if isinstance(k, list) or rest else head).append(k)

    def atom(t):
        if t[0] == 'a':
            return t[1]
        return '"' + t[1].replace('\\', '\\\\').replace('"', '\\"') + '"'
    line = tab + '(' + ' '.join(atom(t) for t in head)
    if not rest:
        return line + ')'
    out = [line]
    tail = []
    for k in rest:
        if isinstance(k, list):
            if tail:
                out[-1] += ' ' + ' '.join(atom(t) for t in tail)
                tail = []
            out.append(emit(k, depth + 1))
        else:                       # a string after a sub-list, e.g. (field (name "Footprint") "value")
            out[-1] += ' ' + atom(k)
    return '\n'.join(out) + ')'


def kids(node, name):
    return [k for k in node[1:] if isinstance(k, list) and k and k[0] == ('a', name)]


def kid(node, name):
    k = kids(node, name)
    return k[0] if k else None


def val(node, name):
    k = kid(node, name)
    return k[1][1] if k is not None and len(k) > 1 and not isinstance(k[1], list) else ''


def S(s):
    return ('s', s)


def A(s):
    return ('a', s)


# ------------------------------------------------------------------ connectivity helpers
def nets_of(root):
    """{net name: set((ref, pin))} for every net, single-pin ones included."""
    out = {}
    for net in kids(kid(root, 'nets'), 'net'):
        out[val(net, 'name')] = {(val(nd, 'ref'), val(nd, 'pin')) for nd in kids(net, 'node')}
    return out


def refs_of(root):
    return [val(c, 'ref') for c in kids(kid(root, 'components'), 'comp')]


def short(net):
    return net[1:] if net.startswith('/') else net


# ------------------------------------------------------------------ split
def split():
    full = parse(FULL.read_text(encoding='utf-8'))
    comps = {val(c, 'ref'): c for c in kids(kid(full, 'components'), 'comp')}
    fnets = nets_of(full)
    every = set(comps)
    assert set(COUNTER).isdisjoint(DISPLAY), set(COUNTER) & set(DISPLAY)
    assert set(COUNTER) | set(DISPLAY) | set(LEFT_OUT) == every, \
        f'unassigned: {sorted(every - set(COUNTER) - set(DISPLAY) - set(LEFT_OUT))}, ' \
        f'unknown: {sorted((set(COUNTER) | set(DISPLAY) | set(LEFT_OUT)) - every)}'
    for net, nodes in fnets.items():
        assert not any(r in LEFT_OUT for r, _ in nodes), f'{net} touches a left-out part'
    side = {r: 'counter' for r in COUNTER}
    side.update({r: 'display' for r in DISPLAY})

    # nets that have pins on both boards -> link pins; power first, then by name
    crossing = [n for n, nodes in fnets.items() if {side[r] for r, _ in nodes} == {'counter', 'display'}]

    # pin order only (the set is computed): power first, then digit by digit (HT, HU, MT, MU) in the order the
    # CD40192 puts its outputs along its pin-1 row (Q1 pin 2, Q0 pin 3, Q2 pin 6, Q3 pin 7), so the counter
    # board's jumpers to the link header don't cross; anything else that crosses goes last, by name
    digit = {'HT': 0, 'HU': 1, 'MT': 2, 'MU': 3}
    qpos = {'Q1': 0, 'Q0': 1, 'Q2': 2, 'Q3': 3}

    def order(n):
        s = short(n)
        if s in ('GND', '+12V'):
            return (0 if s == 'GND' else 1, 0, 0, s)
        m = re.fullmatch(r'(HT|HU|MT|MU)_(Q[0-3])', s)
        if m:
            return (2, digit[m.group(1)], qpos[m.group(2)], s)
        return (3, 0, 0, s)
    crossing.sort(key=order)
    link_pin = {n: str(k + 1) for k, n in enumerate(crossing)}

    subs = {}
    for board, members in (('counter', COUNTER), ('display', DISPLAY)):
        root = [A('export')]
        for item in full[1:]:
            if not isinstance(item, list):
                root.append(item)
                continue
            name = item[0][1]
            if name == 'components':
                sec = [A("components")] + [c for r, c in comps.items() if r in members]
                sec.append(link_comp(len(crossing), board))
                root.append(sec)
            elif name == 'nets':
                sec = [A('nets')]
                code = 0
                for net in kids(item, 'net'):
                    nm = val(net, 'name')
                    nodes = [nd for nd in kids(net, 'node') if side.get(val(nd, 'ref')) == board]
                    if not nodes:
                        continue
                    code += 1
                    new = [A('net'), [A('code'), S(str(code))]]
                    new += [k for k in net[1:] if isinstance(k, list) and k[0] in (A('name'), A('class'))]
                    if nm in link_pin:
                        nodes = nodes + [[A('node'), [A('ref'), S(LINK)], [A('pin'), S(link_pin[nm])],
                                          [A('pinfunction'), S(short(nm))], [A('pintype'), S('passive')]]]
                        nodes.sort(key=lambda nd: (val(nd, 'ref'), val(nd, 'pin')))
                    new += nodes
                    sec.append(new)
                root.append(sec)
            elif name == 'design':
                d = [k for k in item]
                root.append(d)
            else:
                root.append(item)
        subs[board] = root
    return full, subs, crossing, link_pin




def link_comp(npins, board):
    other = 'display' if board == 'counter' else 'counter'
    return [A('comp'), [A('ref'), S(LINK)], [A('value'), S(f'LINK to {other} board')],
            [A('footprint'), S(f'Connector_PinHeader_2.54mm:PinHeader_1x{npins:02d}_P2.54mm_Vertical')],
            [A('fields'), [A('field'), [A('name'), S('Description')],
                           S('breadboard split: link header, pin k = same net on both boards')]],
            [A('libsource'), [A('lib'), S('Connector_Generic')], [A('part'), S(f'Conn_01x{npins:02d}')],
             [A('description'), S('breadboard link header (not on the PCB)')]]]


# ------------------------------------------------------------------ proof
def prove(full, subs_files, link_pin):
    """Re-read the written sub-netlists, join them through JL pin k = JL pin k, drop JL, and compare with the
    full netlist pin for pin (every net, including single-pin ones, and its name)."""
    fnets = nets_of(full)
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)
    names = {}
    for board, path in subs_files.items():
        sub = parse(Path(path).read_text(encoding='utf-8'))
        for nm, nodes in nets_of(sub).items():
            key = ('net', board, nm)
            find(key)
            names[key] = nm
            for r, p in nodes:
                node = ('link', p) if r == LINK else ('pin', r, p)
                union(node, key)
    groups = {}
    for x in list(parent):
        groups.setdefault(find(x), set()).add(x)
    rebuilt = {}
    for g in groups.values():
        pins = frozenset((x[1], x[2]) for x in g if x[0] == 'pin')
        nms = {names[x] for x in g if x[0] == 'net'}
        assert len(nms) == 1, f'one joined net carries two names: {nms}'
        rebuilt[nms.pop()] = pins
    want = {n: frozenset(p) for n, p in fnets.items()}
    assert set(rebuilt) == set(want), f'net names differ: extra {set(rebuilt) - set(want)}, ' \
                                      f'missing {set(want) - set(rebuilt)}'
    for n in want:
        assert rebuilt[n] == want[n], f'{n}: extra {rebuilt[n] - want[n]}, missing {want[n] - rebuilt[n]}'
    allpins = [p for ps in want.values() for p in ps]
    assert len(allpins) == len(set(allpins)), 'a pin sits in two nets'
    # each link pin joins exactly one net on each board
    for nm, k in link_pin.items():
        on = [b for b, path in subs_files.items()
              if (LINK, k) in nets_of(parse(Path(path).read_text(encoding='utf-8'))).get(nm, set())]
        assert sorted(on) == ['counter', 'display'], (nm, k, on)
    return len(want), len(allpins)


def check_design_py(full):
    """The full netlist against gen/design.py (board parts; NC pins are KiCad 'unconnected-' nets)."""
    sys.path.insert(0, str(PROJ / 'gen'))
    cwd = os.getcwd()
    try:
        os.chdir(PROJ / 'gen')
        import design                                    # noqa: E402  (defines D; writes nothing on import)
    finally:
        os.chdir(cwd)
    want = {}
    for p in design.D.parts:
        if not p['board']:
            continue
        for pin, net in p['pins'].items():
            want[(p['ref'], pin)] = None if net == 'NC' else net
    got = {}
    for n, nodes in nets_of(full).items():
        for rp in nodes:
            got[rp] = None if n.startswith('unconnected-') else short(n)
    assert set(got) == set(want), f'pins differ: {sorted(set(got) ^ set(want))[:10]}'
    # same partition: map design net names to KiCad names one to one
    pairs = {}
    for rp, n in want.items():
        if n is not None:
            pairs.setdefault(n, set()).add(got[rp])
    bad = {n: s for n, s in pairs.items() if len(s) != 1}
    assert not bad, f'design.py nets split in KiCad: {bad}'
    assert all(got[rp] is None for rp, n in want.items() if n is None), 'an NC pin is connected in KiCad'
    return len(pairs), len(want)


def main():
    full, subs, crossing, link_pin = split()
    files = {}
    for board, root in subs.items():
        path = HERE / f'fastclock_{board}.net'
        path.write_text(emit(root) + '\n', encoding='utf-8')
        files[board] = path
    nnets, npins = prove(full, files, link_pin)
    dnets, dpins = check_design_py(full)
    # the fritzing-mcp reader must read both files (as import_kicad will)
    sys.path.insert(0, str(PROJ.parent / 'fritzing-mcp-repo' / 'fritzing-mcp'))
    from kicad_addon import reader
    lines = ['Split proof (fritzing/split_netlist.py)', '',
             f'Full netlist: {FULL.name}: {len(refs_of(full))} components, {nnets} nets '
             f'(single-pin "unconnected-" nets included), {npins} pins.',
             f'Counter board: {len(COUNTER)} parts + JL; display board: {len(DISPLAY)} parts + JL; '
             f'left out: {", ".join(LEFT_OUT)} (mounting holes, no pads in any net).',
             f'Link header JL: {len(crossing)} pins (nets with pins on both boards):']
    lines += [f'  JL.{link_pin[n]:>2} = {short(n)}' for n in crossing]
    lines += ['', 'Check 1: counter.net + display.net, joined JL pin k to JL pin k, JL removed, == full netlist: '
              f'PASS ({nnets} nets, {npins} pins, names and members identical).',
              f'Check 2: full netlist == gen/design.py board parts: PASS ({dnets} named nets, {dpins} pins; '
              'NC pins unconnected in both).']
    for board, path in files.items():
        d = reader.load(path)
        lines.append(f'Check 3: fritzing-mcp reader reads {path.name}: {len(d["components"])} parts, '
                     f'{len(d["nets"])} nets of 2+ pins.')
    text = '\n'.join(lines) + '\n'
    (HERE / 'split_proof.txt').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
