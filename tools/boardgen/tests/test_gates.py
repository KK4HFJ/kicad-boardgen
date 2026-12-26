"""python tools/boardgen/tests/test_gates.py   (no KiCad needed)
Each case puts back a mistake from the project history, or a way the old pipeline could pass without checking."""
import datetime, json, os, re, shutil, stat, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, TOOLS)
from boardgen import fpgen
TODAY = datetime.date.today(); fails = 0

NET = '''(export (version "E") (components
 (comp (ref "J1") (value "USB-C") (footprint "own:USBC") (fields (field (name "MPN") "TYPE-C-6P")))
 (comp (ref "R1") (value "1k") (footprint "Resistor_SMD:R_0603") (fields (field (name "MPN") "RES-1K"))))
 (nets (net (code "1") (name "/VBUS") (node (ref "J1") (pin "1")) (node (ref "R1") (pin "1")))))'''

J1 = dict(check='clearance:overhang', match='J1 by 0.57 mm', reason='the USB-C opening sits past the edge on purpose', approved_by='test', date='2026-12-22', max=1)

def project():
    t = tempfile.mkdtemp(); p = os.path.join(t, 'demo'); os.makedirs(p + '/gen')
    w = lambda f, s: open(os.path.join(p, f), 'w').write(s)
    shutil.copy(os.path.join(HERE, 'led', 'demo.kicad_pcb'), p)
    lib = os.path.join(p, 'libraries', '3dmodels', 'JLC-MCP.3dshapes'); os.makedirs(lib); shutil.copy(os.path.join(HERE, 'led', 'TYPE-C_6P.step'), lib)
    w('demo.kicad_sch', 'schematic'); w('gen/net.txt', NET); w('fp-lib-table', '(fp_lib_table (lib (name "own")(type "KiCad")(uri "x")))')
    w('demo.kicad_pro', json.dumps({'board': {'design_settings': {'rule_severities': {'footprint_filters_mismatch': 'ignore'}, 'drc_exclusions': []}}}))
    w('gen/design.py', "class D:\n    parts = [dict(ref='J1', board=True, pins={'1': 'VBUS'}), dict(ref='R1', board=True, pins={'1': 'VBUS'})]\n")
    json.dump([J1], open(p + '/gen/waivers.json', 'w'))
    w('gen/simtest.py', 'print("sim ok")\n')
    w('gen/signoff.json', json.dumps({'parts': {m: {'status': 'active', 'source': 'test', 'date': str(TODAY)} for m in ('TYPE-C-6P', 'RES-1K')},
      'footprints': {'own:USBC': {'checked_against': 'drawing', 'by': 'test', 'date': str(TODAY)}}}))
    for f in ('Resistor_SMD.3dshapes/R_0603_1608Metric', 'LED_SMD.3dshapes/LED_0603_1608Metric'):     # KiCad's own models are not in this repo
        q = os.path.join(t, 'Programs/KiCad/10.0/share/kicad/3dmodels', f + '.step'); os.makedirs(os.path.dirname(q), exist_ok=True); BOX(q)
    return t, p

def BOX(path):
    v = [(x, y, z) for x in (-.8, .8) for y in (-.4, .4) for z in (0, .5)]
    open(path, 'w').write('.MILLI.\n' + ''.join("#%d=CARTESIAN_POINT('',(%g,%g,%g));\n#%d=VERTEX_POINT('',#%d);\n" % (2*i+1, *q, 2*i+2, 2*i+1) for i, q in enumerate(v)))

def model(p, off='0 -1.9 0', rot='0 0 180'):
    f = p + '/demo.kicad_pcb'; s = open(f).read()
    s, n = re.subn(r'(TYPE-C_6P\.step"\s*\(offset\s*\(xyz )[^)]*(\).*?\(rotate\s*\(xyz )[^)]*', r'\g<1>%s\g<2>%s' % (off, rot), s, count=1, flags=re.S); assert n == 1
    open(f, 'w').write(s)

def edit(p, f, a, b, count=1):
    s = open(os.path.join(p, f)).read(); assert a in s, a; open(os.path.join(p, f), 'w').write(s.replace(a, b, count))

def run(t, p, *steps, **env):
    if os.name == 'nt': cli = os.path.join(t, 'k.cmd'); open(cli, 'w').write('@"%s" "%s" %%*\n' % (sys.executable, os.path.join(HERE, 'fake_kicad.py')))
    else: cli = os.path.join(t, 'k'); open(cli, 'w').write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, os.path.join(HERE, 'fake_kicad.py'))); os.chmod(cli, 0o755)
    code = "import sys; sys.path.insert(0, %r); from boardgen import kicadpaths; kicadpaths.KICAD_CLI = %r; kicadpaths.KICAD_PY = sys.executable; sys.argv = %r; from boardgen import run; run.main()" % (TOOLS, cli, ['run.py', p, *steps])
    r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, env={**{k: v for k, v in os.environ.items() if k != 'KICAD_DIR'}, 'LOCALAPPDATA': t, **env})
    return r.returncode, r.stdout + r.stderr

ALL = ('erc', 'netlist', 'netcheck', 'sim', 'drc', 'clearance', 'signoff', 'export')
def case(title, stop, setup=None, steps=ALL, first=None, **env):
    """stop: text the pipeline must stop with, or None if it must pass. first: steps to run cleanly beforehand."""
    global fails; t, p = project()
    try:
        if first: rc, o = run(t, p, *first); assert rc == 0, o
        if setup: setup(p)
        rc, o = run(t, p, *steps, **env)
        good = (rc == 0 and '== done' in o) if stop is None else (rc != 0 and stop in o and '== done' not in o)
        if stop and 'export' in steps and os.path.exists(p + '/out/demo-gerbers.zip'): good = False; o += '\nA ZIP WAS LEFT BEHIND'
        print(('ok    ' if good else 'WRONG ') + title); fails += not good
        if not good: print(re.sub('^', '        ', o[-1500:], flags=re.M))
    finally: shutil.rmtree(t)

def waive(check, **k):
    return lambda p: json.dump([J1, {'check': check, 'reason': 'r', 'approved_by': 'Steve', 'date': '2026-12-22', 'max': 1, **k}], open(p + '/gen/waivers.json', 'w'))
def sign(f):
    def g(p): s = json.load(open(p + '/gen/signoff.json')); f(s); json.dump(s, open(p + '/gen/signoff.json', 'w'))
    return g

case('a clean board passes and exports', None)
case('KiCad crashes, old clean reports are present', 'KICAD FAILED', first=ALL, FAKE='crash')
case('KiCad exits normally but writes nothing', 'KICAD WROTE NOTHING', first=ALL, FAKE='silent')
case('KiCad crashes during export, an old zip is present', 'KICAD FAILED', first=ALL, steps=('export',), FAKE='crash')
case('DRC finding on a check the project ignores', 'DRC: see drc.json', FIND_DRC='footprint_filters_mismatch')
case('ERC finding on a check KiCad ignores by default', 'ERC: see erc.json', FIND_ERC='footprint_filter')
case('the same ERC finding with an approved waiver', None, waive('erc:footprint_filter'), FIND_ERC='footprint_filter')
case('two findings, waiver for one', 'ERC: see erc.json', waive('erc:footprint_filter'), FIND_ERC='footprint_filter,footprint_filter')
case('a waiver nobody approved', 'has no approved_by', waive('erc:footprint_filter', approved_by=''), FIND_ERC='footprint_filter')
case('LED board, as it happened: USB-C model 0.8 mm off and 1 mm high', 'clearance:legs: J1', lambda p: model(p, '0 -1.1 1'))
case('the same model only 0.8 mm off, height right', 'clearance:legs: J1', lambda p: model(p, '0 -1.1 0'))
case('a surface part floating 1 mm', 'clearance:floating: R1', lambda p: edit(p, 'demo.kicad_pcb', '(xyz 0 0 0)', '(xyz 0 0 1)'))
case('USB board, as it happened: connector model upside down', 'clearance:', lambda p: model(p, '0 -1.9 0', '180 0 180'))
case('the connector model turned end for end', 'clearance:', lambda p: model(p, rot='0 0 0'))
case('LED board: a 3.57 mm overhang under a 0.57 mm waiver', 'FOUND   clearance:overhang: J1 by 3.57', lambda p: model(p, '0 -4.9 0'))
case('a clearance waiver that does not say which part', 'has no match', waive('clearance:overhang'))
case('clock: a body the clearance check cannot measure', 'clearance:unmeasured: J1', lambda p: os.remove(p + '/libraries/3dmodels/JLC-MCP.3dshapes/TYPE-C_6P.step'))
case('clock: obsolete part', "lifecycle status is 'obsolete'", sign(lambda s: s['parts']['RES-1K'].update(status='obsolete')))
case('part status 45 days old', 'look it up again', sign(lambda s: s['parts']['RES-1K'].update(date=str(TODAY - datetime.timedelta(45)))))
case('part never looked up', 'needs "active"', sign(lambda s: s['parts'].pop('RES-1K')))
case('converted footprint never checked against its drawing', 'not checked against its datasheet', sign(lambda s: s['footprints'].clear()))
case('board edited after its checks, then exported', 'drc passed on older files', lambda p: model(p, '0 -1.90 0'), first=ALL, steps=('export',))
case('export asked for with no checks run', 'erc has not passed', steps=('export',))
case('Gerbers missing the top mask', 'top mask: expected one', FAKE='nomask')
case('a via on the board that is not in the drill file', 'holes, the board has', lambda p: edit(p, 'demo.kicad_pcb', '\t(via\n', '\t(via\n\t\t(at 5 5)\n\t\t(net 1)\n\t)\n\t(via\n'))
case('board outline 1 mm longer than the Gerbers', 'the board is', lambda p: edit(p, 'demo.kicad_pcb', '(end 20 0)', '(end 21 0)'))
case('netlist differs from the design', 'netlist does not match', lambda p: edit(p, 'gen/net.txt', '/VBUS', '/GND'))
LEDCHECK = {'does': 'R1 feeds J1', 'checked_against': 'USB-C spec', 'by': 'test', 'date': '2026-12-22'}
def nosim(p, **k):
    os.remove(p + '/gen/simtest.py')
    if k: sign(lambda s: s.update(circuit={x: y for x, y in {**LEDCHECK, 'circuit': gates.circuit_id(p + '/gen/net.txt'), **k}.items() if y}))(p)
from boardgen import gates
case('LED board, as it happened: ERC passes, nothing checked the circuit', 'signoff:circuit: no simulation and no written check', nosim)
case('no simulation, but a written check of this circuit', None, lambda p: nosim(p, by='test'))
case('a circuit check that does not say what it was checked against', 'has no checked_against', lambda p: nosim(p, checked_against=''))
case('a circuit check without its circuit number', 'circuit has changed since', lambda p: nosim(p, circuit=''))
def rewire(p): nosim(p, by='test'); edit(p, 'gen/net.txt', '(value "1k")', '(value "5.1k")')
case('a part value changed after the circuit was checked', 'circuit has changed since', rewire)
def redate(p): nosim(p, by='test'); edit(p, 'gen/net.txt', '(export (version "E")', '(export (version "E") (design (date "2027-01-01"))')
case('a new export date alone does not void the circuit check', None, redate)
case('simulation removed after the checks, then exported', 'sim passed on older files', lambda p: os.remove(p + '/gen/simtest.py'), first=ALL, steps=('export',))
case('simulation fails', 'simulation failed', lambda p: open(p + '/gen/simtest.py', 'w').write('raise SystemExit(1)'))

def check(title, good, info=''):
    global fails; print(('ok    ' if good else 'WRONG ') + title); fails += not good
    if not good: print('        %s' % (info,))
from boardgen import gates
t, p = project()
rc, o = run(t, p, *ALL); names = zipfile.ZipFile(p + '/out/demo-kicad-project.zip').namelist()
check('clock: the project zip holds the 3D models, sign-offs and waivers', all('demo/' + n in names for n in
      ('libraries/3dmodels/JLC-MCP.3dshapes/TYPE-C_6P.step', 'gen/signoff.json', 'gen/waivers.json')) and 'demo/erc.json' not in names, names)
with zipfile.ZipFile(p + '/short.zip', 'w') as z: z.writestr('demo/gen/signoff.json', '{}')
lost = gates.zip_check(p + '/short.zip', p, 'demo')
check('a project zip with files missing is named', len(lost) == 2 and 'gen/waivers.json' in lost, lost)
pro = json.load(open(p + '/demo.kicad_pro')); pro['board']['design_settings']['rules'] = {'min_track_width': 0.2}
pro['net_settings'] = {'classes': [{'name': 'Default', 'track_width': 0.35}, {'name': 'Power', 'track_width': 0.8}], 'netclass_patterns': [{'netclass': 'Power', 'pattern': 'GND'}]}
json.dump(pro, open(p + '/demo.kicad_pro', 'w')); f = p + '/demo.kicad_pcb'; s0 = open(f).read()
seg = lambda w, net: open(f, 'w').write('(kicad_pcb\n' + ''.join('(segment (start 0 0) (end 3 4) (width %s) (layer "F.Cu") (net "%s"))\n' % x for x in zip(w, net)) + ')')
seg([0.35, 0.8], ['/A', 'GND']); r = gates.track_widths(p, 'demo'); check('tracks at full width raise nothing', r == ([], []), r)
seg([0.175], ['/HT_Q0']); r = gates.track_widths(p, 'demo'); check('clock: a track narrowed to 0.175 mm is stopped', len(r[0]) == 1 and '0.175' in r[0][0], r)
seg([0.21, 0.35], ['/A', 'GND']); r = gates.track_widths(p, 'demo'); check('clock: 0.21 mm, and power narrowed to signal width, are reported', r[0] == [] and len(r[1]) == 2, r)
shutil.rmtree(t)

# routing again: a stand-in board.py whose Nth routing has the Nth width
BOARD = """import os, sys
st = sys.argv[1]; h = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); r = os.path.join(h, 'route'); os.makedirs(r, exist_ok=True)
log = os.path.join(h, 'log.txt'); open(log, 'a').write(st + ' '); n = open(log).read().split().count('route')
widths = %r; bad = %r
if st == bad and n >= 2: sys.exit('board.py broke')
if st == 'dsn': open(os.path.join(r, 'demo.dsn'), 'w').write('x')
if st == 'route': open(os.path.join(r, 'demo.ses'), 'w').write('x'); print('1 unrouted and 0 violations' if bad == 'unrouted' else '0 unrouted and 0 violations')
if st == 'finish':
    print('SES import True')
    open(os.path.join(h, 'demo.kicad_pcb'), 'w').write('(kicad_pcb (segment (start 0 0) (end 3 4) (width %%s) (layer "F.Cu") (net "/A")))' %% widths[max(n, 1) - 1])
"""
def routing(title, widths, bad, steps, want_rc, want_text, want_log):
    t, p = project(); pro = json.load(open(p + '/demo.kicad_pro')); pro['board']['design_settings']['rules'] = {'min_track_width': 0.25}
    pro['net_settings'] = {'classes': [{'name': 'Default', 'track_width': 0.35}]}; json.dump(pro, open(p + '/demo.kicad_pro', 'w'))
    open(p + '/gen/board.py', 'w').write(BOARD % (widths, bad))
    rc, o = run(t, p, *steps); log = open(p + '/log.txt').read().split(); shutil.rmtree(t)
    check(title, (rc == 0) == want_rc and want_text in o and log == want_log, (rc, log, o[-900:]))
L3 = ['dsn', 'route', 'finish']
routing('good routing first time: routed once', [.35], '', L3, True, '== done', L3)
routing('thin twice, then good: routed three times, and says so', [.21, .175, .262], '', L3, True, 'ROUTED 3 TIMES: 2 stopped', L3 * 3)
routing('thin every time: stops after five', [.21] * 9, '', L3, False, 'ROUTED 5 TIMES, thin tracks every time', L3 * 5)
routing('thin every time: says to run it once more first', [.21] * 9, '', L3, False, 'run it once more; if it fails again', L3 * 5)
routing('finish by itself never routes again', [.21, .35], '', ['finish'], False, 'TRACKS BELOW THE BOARD MINIMUM', ['finish'])
routing('unfinished routing is not tried again', [.35], 'unrouted', L3, False, 'Freerouting left work', ['dsn', 'route'])
routing('a failure during the second routing stops at once', [.21, .35], 'route', L3, False, 'route failed', L3 + ['dsn', 'route'])
print('\n%s' % ('ALL GATES HOLD' if not fails else '%d WRONG' % fails)); sys.exit(bool(fails))
