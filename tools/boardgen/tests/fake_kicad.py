"""Stand-in for kicad-cli. Like the real one, it leaves out findings whose severity is "ignore" in the project it is given."""
import json, os, sys, zipfile
a = sys.argv[1:]; mode = os.environ.get('FAKE', ''); here = os.path.dirname(os.path.abspath(__file__))
if mode == 'crash': sys.exit('kicad-cli crashed')
out = a[a.index('-o') + 1]; src = a[-1]; cmd = ' '.join(a[:3])
if mode == 'silent': sys.exit(0)
if a[1] in ('erc', 'drc'):
    p = json.load(open(os.path.splitext(src)[0] + '.kicad_pro')); drc = a[1] == 'drc'
    sev = (p['board']['design_settings'] if drc else p.get('erc', {})).get('rule_severities', {})
    dflt = {'footprint_filters_mismatch': 'ignore', 'footprint_filter': 'ignore'}
    hits = [t for t in os.environ.get('FIND_DRC' if drc else 'FIND_ERC', '').split(',') if t]
    v = [{'type': t, 'description': 'made-up finding', 'items': []} for t in hits if sev.get(t, dflt.get(t, 'error')) != 'ignore']
    json.dump({'violations': v, 'unconnected_items': [], 'schematic_parity': []} if drc else {'sheets': [{'violations': v}]}, open(out, 'w'))
elif 'gerbers' in cmd or 'drill' in cmd:
    z = zipfile.ZipFile(os.path.join(here, 'led', 'test-led-gerbers.zip'))
    for n in z.namelist():
        if n.endswith('.drl') == ('drill' in cmd) and not (mode == 'nomask' and n.endswith('.gts')): z.extract(n, out)
elif 'netlist' in cmd: open(out, 'w').write(open(os.path.join(os.path.dirname(src), 'gen', 'net.txt')).read())
elif 'svg' in cmd: open(os.path.join(out, 'demo.svg'), 'w').write('x')
else: open(out, 'w').write('x')
