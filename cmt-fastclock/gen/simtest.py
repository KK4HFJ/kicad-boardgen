"""Logic simulation of the fast clock on KiCad's exported netlist (python gen/simtest.py).
Checks: power-up and Start of Day show 7:00; 1440 fast minutes step one minute at a time through 720 distinct
readings (1:00-12:59, 9:59->10:00, 12:59->1:00, hours tens blank); Minute button; Run/Stop, FAST, RATE wiring;
555 timing from the netlist values. Also re-runs power-up with START_D treated as a plain wire, to show the fault
the RC fixes."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from boardgen.logicsim import Netlist, Sim

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
nl = Netlist(os.path.join(HERE, 'cmt-fastclock.net'))
DISP = dict(a='7', b='6', c='4', d='2', e='1', f='9', g='10')        # Kingbright SC10-21
DIGITS = sorted(r for r, v in nl.val.items() if v == 'SC10-21EWA')   # DS1..DS4 left to right
errors = []
def check(ok, msg):
    if not ok: errors.append(msg)

def make(delay=True):
    s = Sim(nl, stretch={'H_RQ'}, delayed={'START_D': 'START'} if delay else {})
    s.ext = {'START_RC': 0, 'MIN_RC': 1, 'OUT555': 0, 'RUN': 1}     # power-up: 10u holds START_RC low
    s.step(); s.ext['START_RC'] = 1; s.step()
    return s
def show(s):
    t = ''.join(s.read_7seg(d, DISP) for d in DIGITS); return t[:2] + ':' + t[2:]
def minutes(t): return ((int(t[:2]) - 1) % 12) * 60 + int(t[3:])
def pulse(s, net, active=1):
    s.ext[net] = active; s.step(); s.ext[net] = 1 - active; s.step()

# supplies
for r, v in nl.val.items():
    if v.startswith(('CD40192', 'CD4511')): check(nl.pin_net[(r, '16')] == '+12V' and nl.pin_net[(r, '8')] == 'GND', r + ' supply')
    if v.startswith(('CD4081', 'CD40106')): check(nl.pin_net[(r, '14')] == '+12V' and nl.pin_net[(r, '7')] == 'GND', r + ' supply')
    if v == 'SC10-21EWA': check(nl.pin_net[(r, '3')] == nl.pin_net[(r, '8')] == 'GND', r + ' cathodes')

s = make()
t0 = show(s); print('power-up:', repr(t0)); check(t0 == ' 7:00', 'power-up shows %r' % t0)
seen, prev = [t0], t0
for i in range(1440):
    pulse(s, 'OUT555')
    t = show(s)
    if '?' in t or minutes(t) != (minutes(prev) + 1) % 720:
        errors.append('step %d: %s -> %s' % (i, prev, t)); break
    seen.append(t); prev = t
print('1440 fast minutes: %d distinct of first 720, ends %r' % (len(set(seen[:720])), prev))
check(len(set(seen[:720])) == 720, 'not 720 distinct readings')
check('12:59' in seen and seen[seen.index('12:59') + 1] == ' 1:00' and '10:00' in seen, 'rollovers')
check(all(x[0] in ' 1' for x in seen), 'hours tens')
b = show(s); pulse(s, 'MIN_RC', active=0); a = show(s)
print('Minute button:', b, '->', a); check(minutes(a) == (minutes(b) + 1) % 720, 'minute button')
for _ in range(123): pulse(s, 'OUT555')
m = show(s); pulse(s, 'START_RC', active=0)
print('Start of Day:', m, '->', show(s)); check(show(s) == ' 7:00', 'start of day')
check(nl.pin_net[('U1', '4')] == 'RUN' and {nl.pin_net[('J2', '1')], nl.pin_net[('J2', '2')]} == {'RUN', 'GND'}, 'run/stop wiring')
check(nl.pin_net[('J5', '2')] == nl.pin_net[('U1', '6')] == nl.pin_net[('U1', '2')] == 'TH', 'FAST COM')
cap = {nl.pin_net[(c, '1')]: nl.val[c] for c in nl.val if c.startswith('C')}
print('FAST: NC ->', cap.get(nl.pin_net[('J5', '1')]), '| NO ->', cap.get(nl.pin_net[('J5', '3')]))
ohm = lambda v: float(v.replace('k', 'e3').replace('M', 'e6'))
dis = nl.pin_net[('U1', '7')]
R1 = [ohm(nl.val[r]) for r in nl.val if r.startswith('R') and {nl.pin_net[(r, '1')], nl.pin_net[(r, '2')]} == {'+12V', dis}][0]
R2 = [ohm(nl.val[r]) for r in nl.val if r.startswith('R') and dis in (nl.pin_net[(r, '1')], nl.pin_net[(r, '2')]) and '+12V' not in (nl.pin_net[(r, '1')], nl.pin_net[(r, '2')])][0]
for pot in (0, 41.2e3, 100e3):
    T = 0.693 * (R1 + 2 * (R2 + pot)) * 100e-6
    print('  RV1 %5.1fk: %5.2f s per fast minute = %.2f:1' % (pot / 1e3, T, 60 / T))
# START_D timing: LOAD_H releases when H_RQ (1 nF / 1M from ~11.3 V) falls to the 40106 lower threshold (~4.5 V at 12 V)
import math
t_rel = 1e-9 * 1e6 * math.log(11.3 / 4.5)
v_d = 12 * math.exp(-t_rel / (100e3 * 0.1e-6))
print('START_D at LOAD_H release: %.2f V after %.2f ms (CD40192 VIH = 8.4 V at 12 V)' % (v_d, t_rel * 1e3))
check(v_d > 8.4, 'START_D below VIH at release')
nofix = show(make(delay=False))
print('without the RC delay power-up would show %r (the fault the fix removes)' % nofix)
print('ERRORS:', errors or 'none')
sys.exit(1 if errors else 0)
