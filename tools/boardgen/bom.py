"""Through-hole BOM from KiCad's netlist, grouped by value + footprint + MPN; off-board (panel) parts included
from the design file. extra: {(value, footprint-or-''): {'Description':..., 'Mouser':..., 'DigiKey':..., 'Manufacturer':...}}."""
import csv, collections
from .sexp import parse, find, find1

def build(netlist_path, design, out_csv, extra=None, title=''):
    root = parse(open(netlist_path, encoding='utf-8').read())[0]
    rows = collections.OrderedDict()
    def add(ref, value, fp, mpn, notes, board=True):
        if ref.startswith(('H', '#')): return
        key = (value, fp, mpn)
        r = rows.setdefault(key, dict(refs=[], value=value, fp=fp, mpn=mpn, notes=notes, board=board))
        r['refs'].append(ref)
    for c in find(find1(root, 'components'), 'comp'):
        flds = {find1(f, 'name')[1]: (f[2] if len(f) > 2 else '') for f in find(find1(c, 'fields') or [], 'field')}
        fp = find1(c, 'footprint')
        add(find1(c, 'ref')[1], find1(c, 'value')[1], fp[1] if fp else '', flds.get('MPN', ''), flds.get('Notes', ''))
    for p in design.parts:
        if not p['board']: add(p['ref'], p['value'], '(panel, wired)', p['mpn'], p['desc'], board=False)
    def nat(r): return (''.join(c for c in r if c.isalpha()), int(''.join(c for c in r if c.isdigit()) or 0))
    extra = extra or {}
    cols = ['Item', 'Qty', 'Designators', 'Value', 'Description', 'Manufacturer', 'Mfr Part #', 'Mouser #', 'DigiKey #', 'Footprint / mounting', 'Type', 'Notes']
    with open(out_csv, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        if title: w.writerow([title])
        w.writerow(cols)
        for i, r in enumerate(sorted(rows.values(), key=lambda r: nat(sorted(r['refs'], key=nat)[0])), 1):
            e = extra.get((r['value'], r['fp'])) or extra.get((r['value'], '')) or {}
            refs = sorted(r['refs'], key=nat)
            w.writerow([i, len(refs), ' '.join(refs), r['value'], e.get('Description', ''), e.get('Manufacturer', ''),
                        e.get('MPN', r['mpn']), e.get('Mouser', ''), e.get('DigiKey', ''), r['fp'],
                        'Thru-hole' if r['board'] else 'Panel (off-board)', e.get('Notes', r['notes'])])
    return rows
