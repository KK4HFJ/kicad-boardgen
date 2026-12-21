"""Chilkoot fast clock: parts and nets exactly as in the book note (2026-12-21), plus the approved
START_D change (Steve, 2026-12-21): hours-units P1/P2 from START through 100k with 0.1u to 0V, so the
level-sensitive CD40192 load still sees 0111 when the stretched LOAD_H releases.
Rev 3 (Steve, 2026-12-21): J7, a 2.1 mm DC barrel jack (centre +) in parallel with J1. Board-only addition: the
circuit and the book's schematic and parts list are unchanged.
Run: python gen/design.py  -> cmt-fastclock.kicad_sch"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from boardgen.schgen import Design

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
D = Design('cmt-fastclock', paper='A2', uuid_ns='6f1c2b4e-1f6a-4c55-9d8e-3c2f0a7b9e11',
           extra_libs={'cmt': os.path.join(HERE, 'cmt.kicad_sym')})
D.flags_at = (551.18, 63.5)
P12, GND, NC = '+12V', 'GND', 'NC'

FP = {
    'DIP8':  'Package_DIP:DIP-8_W7.62mm_Socket_LongPads',
    'DIP14': 'Package_DIP:DIP-14_W7.62mm_Socket_LongPads',
    'DIP16': 'Package_DIP:DIP-16_W7.62mm_Socket_LongPads',
    'R':     'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal',
    'CDISC': 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm',
    'CFILM': 'Capacitor_THT:C_Rect_L7.2mm_W2.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2',
    'CP100': 'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm',
    'CP10':  'Capacitor_THT:CP_Radial_D5.0mm_P2.00mm',
    'D':     'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal',
    'LED':   'LED_THT:LED_D5.0mm',
    'DISP':  'cmt:Kingbright_SC10-21',
    'T2':    'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal',
    'T3':    'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal',
    'HOLE':  'MountingHole:MountingHole_3.2mm_M3',
    'JACK':  'cmt:BarrelJack_CUI_PJ-063AH_Horizontal_Edge',   # stock PJ-063AH, silk trimmed at the mouth
}


def part(ref, lib, value, fp, pins, at, board=True, units=None, mpn='', desc=''):
    D.part(ref, lib, value, FP.get(fp, fp) if fp else '', pins, at, board=board, units=units, mpn=mpn, desc=desc)

def R(ref, value, a, b, at, mpn=''):
    part(ref, 'Device:R', value, 'R', {'1': a, '2': b}, at, mpn=mpn)

def C(ref, value, a, b, at, fp='CDISC', lib='Device:C', mpn=''):
    part(ref, lib, value, fp, {'1': a, '2': b}, at, mpn=mpn)

# ---------------- time base (555) ----------------
part('U1', 'Timer:NE555P', 'NE555P', 'DIP8',
     {'1': GND, '2': 'TH', '3': 'OUT555', '4': 'RUN', '5': 'CV', '6': 'TH', '7': 'DIS', '8': P12},
     (60.96, 76.2), mpn='NE555P')
R('R1', '10k', P12, 'DIS', (30.48, 60.96))
R('R2', '62k', 'DIS', 'POT_A', (30.48, 91.44))
C('C1', '100u', 'TC_SLOW', GND, (91.44, 106.68), fp='CP100', lib='Device:C_Polarized')
C('C2', '0.1u film', 'TC_FAST', GND, (106.68, 106.68), fp='CFILM')
C('C3', '0.01u', 'CV', GND, (60.96, 106.68))
part('D1', 'Device:D', '1N4148', 'D', {'1': 'CLK_MU', '2': 'OUT555'}, (104.14, 66.04), mpn='1N4148')
R('R5', '100k', 'CLK_MU', GND, (121.92, 81.28))
R('R3', '10k', P12, 'RUN', (15.24, 60.96))

# ---------------- controls (panel parts, wired to terminals) ----------------
part('RV1', 'Device:R_Potentiometer', '100k RATE', None, {'1': 'POT_A', '2': 'TH', '3': 'TH'},
     (162.56, 71.12), board=False, desc='panel pot with knob, wired as rheostat')
part('SW1', 'Switch:SW_SPST', 'RUN/STOP toggle', None, {'1': 'RUN', '2': GND}, (162.56, 96.52), board=False)
part('SW2', 'Switch:SW_Push', 'START OF DAY', None, {'1': 'START_RC', '2': GND}, (198.12, 96.52), board=False)
part('SW3', 'Switch:SW_Push', 'MINUTE', None, {'1': 'MIN_RC', '2': GND}, (233.68, 96.52), board=False)
part('SW4', 'Switch:SW_SPDT', 'FAST momentary', None, {'1': 'TC_SLOW', '2': 'TH', '3': 'TC_FAST'},
     (198.12, 71.12), board=False, desc='momentary SPDT: A = NC (100u), C = NO (0.1u)')
part('J2', 'Connector:Screw_Terminal_01x02', 'RUN/STOP', 'T2', {'1': 'RUN', '2': GND}, (162.56, 116.84))
part('J3', 'Connector:Screw_Terminal_01x02', 'START', 'T2', {'1': 'START_RC', '2': GND}, (198.12, 116.84))
part('J4', 'Connector:Screw_Terminal_01x02', 'MINUTE', 'T2', {'1': 'MIN_RC', '2': GND}, (233.68, 116.84))
part('J5', 'Connector:Screw_Terminal_01x03', 'FAST', 'T3', {'1': 'TC_SLOW', '2': 'TH', '3': 'TC_FAST'}, (233.68, 71.12))
part('J6', 'Connector:Screw_Terminal_01x03', 'RATE', 'T3', {'1': 'POT_A', '2': 'TH', '3': 'TH'}, (269.24, 71.12))
R('R6', '100k', P12, 'START_RC', (256.54, 96.52))
C('C4', '10u', 'START_RC', GND, (264.16, 111.76), fp='CP10', lib='Device:C_Polarized')
R('R4', '10k', P12, 'MIN_RC', (281.94, 96.52))
C('C6', '0.1u', 'MIN_RC', GND, (289.56, 111.76))

# ---------------- logic: CD4081, CD40106, hours-load stretcher ----------------
part('U10', '4xxx:4081', 'CD4081BE', 'DIP14',
     {'1': 'MT_Q1', '2': 'MT_Q2', '3': 'MT_MR', '5': 'HU_Q0', '6': 'HU_Q1', '4': 'G2',
      '8': 'G2', '9': 'HT_Q0', '10': 'AND13', '12': GND, '13': GND, '11': NC, '14': P12, '7': GND},
     None, units={1: (340.36, 60.96), 2: (340.36, 81.28), 3: (340.36, 101.6), 4: (340.36, 121.92), 5: (368.3, 121.92)},
     mpn='CD4081BE')
part('U11', '4xxx:40106', 'CD40106BE', 'DIP14',
     {'1': 'START_RC', '2': 'START', '3': 'START', '4': 'LOAD_M', '5': 'H_RQ', '6': 'LOAD_H',
      '9': 'MT_Q2', '8': 'HCLK', '11': 'MIN_RC', '10': 'MIN_P', '13': GND, '12': NC, '14': P12, '7': GND},
     None, units={1: (403.86, 55.88), 2: (403.86, 71.12), 3: (403.86, 86.36), 4: (403.86, 101.6),
                  5: (403.86, 116.84), 6: (403.86, 132.08), 7: (434.34, 121.92)}, mpn='CD40106BE')
part('D2', 'Device:D', '1N4148', 'D', {'1': 'CLK_MU', '2': 'MIN_P'}, (459.74, 60.96), mpn='1N4148')
part('D3', 'Device:D', '1N4148', 'D', {'1': 'H_RQ', '2': 'START'}, (459.74, 81.28), mpn='1N4148')
part('D4', 'Device:D', '1N4148', 'D', {'1': 'H_RQ', '2': 'AND13'}, (459.74, 101.6), mpn='1N4148')
C('C5', '1n', 'H_RQ', GND, (480.06, 116.84))
# approved change 2026-12-21: delayed START for the hours-units preset inputs
R('R37', '100k', 'START', 'START_D', (447.04, 127.0))
C('C18', '0.1u', 'START_D', GND, (462.28, 132.08))
R('R7', '1M', 'H_RQ', GND, (492.76, 116.84))

# ---------------- power in, flags, decoupling ----------------
part('J1', 'Connector:Screw_Terminal_01x02', '12V IN', 'T2', {'1': P12, '2': GND}, (523.24, 60.96))
# rev 3: DC barrel jack in parallel with J1 (pin 1 = centre pin = +12V, pin 2 = sleeve = 0V); not in the book
part('J7', 'Connector:Barrel_Jack', '12V DC jack', 'JACK', {'1': P12, '2': GND}, (548.64, 76.2), mpn='PJ-063AH',
     desc='2.1 mm DC power jack, right angle, centre positive (Same Sky PJ-063AH); parallel with J1')
for i in range(11):
    C('C%d' % (7 + i), '0.1u', P12, GND, (513.08 + 7.62 * (i % 6), 96.52 + 25.4 * (i // 6)))
for i, (x, y) in enumerate([(523.24, 142.24), (535.94, 142.24), (548.64, 142.24), (561.34, 142.24)]):
    part('H%d' % (i + 1), 'Mechanical:MountingHole', 'M3', 'HOLE', {}, (x, y))

# ---------------- counters ----------------
CX = {'HT': 60.96, 'HU': 182.88, 'MT': 304.8, 'MU': 426.72}
def counter(ref, d, up, mr, load, p0, p1, p2, p3, co):
    part(ref, '4xxx_IEEE:40192', 'CD40192BE', 'DIP16',
         {'1': p1, '2': d + '_Q1', '3': d + '_Q0', '4': P12, '5': up, '6': d + '_Q2', '7': d + '_Q3', '8': GND,
          '9': p3, '10': p2, '11': load, '12': co, '13': NC, '14': mr, '15': p0, '16': P12},
         (CX[d], 190.5), mpn='CD40192BE')
counter('U2', 'HT', 'HU_TC', GND, 'LOAD_H', GND, GND, GND, GND, NC)
counter('U3', 'HU', 'HCLK', GND, 'LOAD_H', P12, 'START_D', 'START_D', GND, 'HU_TC')
counter('U4', 'MT', 'MU_TC', 'MT_MR', 'LOAD_M', GND, GND, GND, GND, NC)
counter('U5', 'MU', 'CLK_MU', GND, 'LOAD_M', GND, GND, GND, GND, 'MU_TC')

# ---------------- decoders, segment resistors, displays ----------------
SEG_DEC = {'a': '13', 'b': '12', 'c': '11', 'd': '10', 'e': '9', 'f': '15', 'g': '14'}
SEG_DISP = {'a': '7', 'b': '6', 'c': '4', 'd': '2', 'e': '1', 'f': '9', 'g': '10'}   # Kingbright SC10-21
rn = 9
for k, d in enumerate(['HT', 'HU', 'MT', 'MU']):
    x = CX[d]
    pins = {'7': d + '_Q0', '1': d + '_Q1', '2': d + '_Q2', '6': d + '_Q3', '3': P12,
            '4': 'HT_Q0' if d == 'HT' else P12, '5': GND, '8': GND, '16': P12}
    for s, pn in SEG_DEC.items():
        pins[pn] = d + '_' + s
    part('U%d' % (6 + k), '4xxx_IEEE:4511', 'CD4511BE', 'DIP16', pins, (x - 20.32, 264.16), mpn='CD4511BE')
    for j, s in enumerate('abcdefg'):
        R('R%d' % rn, '1k', d + '_' + s, d + '_' + s + '_LED', (x + 20.32 + 7.62 * j, 264.16))
        rn += 1
    dp = {SEG_DISP[s]: d + '_' + s + '_LED' for s in 'abcdefg'}
    dp.update({'5': NC, '3': GND, '8': GND})
    part('DS%d' % (k + 1), 'cmt:SC10-21EWA', 'SC10-21EWA', 'DISP', dp, (x + 25.4, 330.2), mpn='SC10-21EWA',
         desc='1.0 in 7-segment, common cathode (book example SC10-21SRWA is obsolete; same package and pinout)')

# colon
R('R8', '1.5k', P12, 'COL', (243.84, 320.04))
part('D5', 'Device:LED', 'red 5mm', 'LED', {'1': 'COL2', '2': 'COL'}, (243.84, 337.82))
part('D6', 'Device:LED', 'red 5mm', 'LED', {'1': GND, '2': 'COL2'}, (243.84, 350.52))

for b in [  # title, x0, y0, x1, y1
    ('TIME BASE  (555, one pulse per fast minute)', 7.62, 40.64, 132.08, 129.54),
    ('CONTROLS  (panel parts, wired to the screw terminals)', 139.7, 40.64, 304.8, 129.54),
    ('LOGIC  (6-detect, 13-detect, loads, Start of Day, Minute)', 312.42, 40.64, 500.38, 144.78),
    ('POWER  (12 V in, 0.1u per chip)', 505.46, 40.64, 581.66, 152.4),
    ('COUNTERS  (CD40192: hours tens, hours units, minutes tens, minutes units)', 7.62, 157.48, 500.38, 233.68),
    ('DECODERS, SEGMENT RESISTORS  (CD4511, 1k per segment)', 7.62, 241.3, 500.38, 297.18),
    ('DISPLAYS  (four 1 in common-cathode digits, colon)', 7.62, 304.8, 500.38, 375.92),
]:
    D.block(*b)
for n in [
    'Chilkoot Mining & Timber fast clock (Running the Railroad, Book Six, addendum "A Fast Clock Without a Computer").',
    'Shows 1:00-12:59, powers up at 7:00. Start of Day reloads 7:00. Run/Stop grounds 555 pin 4. Minute = +1 fast minute per press.',
    'T = 0.693 x (R1 + 2 x (R2 + RV1)) x C1: 15 s per fast minute at 4:1 (RV1 about 41k); RV1 0..100k gives 6.5:1..2.6:1.',
    'FAST swaps C1 (100u) for C2 (0.1u). Hours units presets: START_D high loads 0111 = 7, low loads 0001 = 1 (13-detect).',
    'START_D (R37 100k, C18 0.1u) stays high past the 1 ms LOAD_H stretch, so power-up/Start of Day keep 7 (CD40192 PL is level-sensitive).',
    'Panel parts RV1, SW1-SW4 are wired to J2-J6; they are not on the board. 12 V regulated supply on J1 or J7.',
    'J7 (rev 3, board only): 2.1 mm DC jack, centre +, in parallel with J1. Use one or the other; the book circuit is unchanged.',
    'Every CD40192: CPD (4) +12 V, TCD (13) open. CD4511: LT +12 V, LE 0 V, BI +12 V except hours tens (BI = its own Q0).',
    'Design CC BY 4.0. Generated from the book netlist (gen/design.py, tools/boardgen); KiCad 10.',
]:
    D.note(n)
D.notes_at = (15.24, 386.08)
D.title.update(title='Chilkoot fast clock (CD40192 / CD4511, no microcontroller)', date='2026-12-21', rev='3',
               company='Chilkoot Mining & Timber',
               comments=['Running the Railroad, Book Six: A Fast Clock Without a Computer', 'License: CC BY 4.0',
                         'rev 2: START_D delay on hours-units P1/P2 (approved 2026-12-21); rev 3: J7 DC jack parallel with J1'])

if __name__ == '__main__':
    D.write(HERE)
