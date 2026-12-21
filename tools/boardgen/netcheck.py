"""Compare KiCad's exported netlist with the design, pin by pin.
Catches a symbol whose pin numbers differ from what the design assumed, a label typo that splits a net,
two nets merged, or a pin left out. Off-board symbols (on_board no) are not in KiCad's netlist: listed, not errors."""
from .sexp import parse, find, find1
import collections

def check(design, netlist_path, verbose=True):
    net = parse(open(netlist_path, encoding='utf-8').read())[0]
    kicad = {}
    for n in find(find1(net, 'nets'), 'net'):
        name = find1(n, 'name')[1]
        for nd in find(n, 'node'):
            kicad[(find1(nd, 'ref')[1], find1(nd, 'pin')[1])] = name
    norm = lambda s: s.lstrip('/')
    d2k, k2d = collections.defaultdict(set), collections.defaultdict(set)
    errs, offboard = [], []
    for p in design.parts:
        for pn, n in p['pins'].items():
            k = kicad.get((p['ref'], pn))
            if k is None:
                (offboard if not p['board'] else errs).append('%s.%s not in KiCad netlist' % (p['ref'], pn)); continue
            if n == 'NC':
                if not k.startswith('unconnected-'): errs.append('NC pin %s.%s is on %s' % (p['ref'], pn, k))
                continue
            d2k[n].add(norm(k)); k2d[norm(k)].add(n)
            if norm(k) != n: errs.append('%s.%s: design %s, KiCad %s' % (p['ref'], pn, n, k))
    errs += ['design net %s split into %s' % (n, ks) for n, ks in d2k.items() if len(ks) != 1]
    errs += ['KiCad net %s merges %s' % (k, ds) for k, ds in k2d.items() if len(ds) != 1]
    extra = set(kicad) - {(p['ref'], pn) for p in design.parts for pn in p['pins']}
    if extra: errs.append('pins in KiCad but not in the design: %s' % sorted(extra))
    if verbose:
        for e in errs: print('NETCHECK:', e)
        print('netcheck: %d nets, %d pins, %d errors, %d off-board pins skipped' %
              (len(d2k), sum(len(p['pins']) for p in design.parts), len(errs), len(offboard)))
    return errs
