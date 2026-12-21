"""Board for cmt-fastclock (KiCad python: gen/board.py place|dsn|route|finish). Engine: tools/boardgen/pcbgen.py."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from boardgen import pcbgen

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
W, H = 130.0, 134.0
P = {}
DCX = {'HT': 21.0, 'HU': 48.0, 'MT': 82.0, 'MU': 109.0}
ORDER = ['HT', 'HU', 'MT', 'MU']
P = {}
for k, d in enumerate(ORDER):
    cx = DCX[d]
    P['DS%d' % (k + 1)] = (cx, 21.0, 0)
    for j in range(7):
        P['R%d' % (9 + 7 * k + j)] = (cx - 11.43 + 3.81 * j, 52.0, 90)
    P['U%d' % (6 + k)] = (cx - 8.89, 67.0, 90)        # 4511: pins 1-8 bottom row, 9-16 top row
    P['U%d' % (2 + k)] = (cx + 8.89, 79.0, 270)       # 40192: pins 1-8 top row (Q outputs up), 9-16 bottom
P['D5'] = (63.73, 14.0, 0)
P['D6'] = (63.73, 26.0, 0)
P['R8'] = (65.0, 42.0, 90)
# decoupling: one per chip, next to its supply pins
for k, d in enumerate(ORDER):
    cx = DCX[d]
    P['C%d' % (7 + k)] = (cx - 12.6, 66.0, 90)        # decoders
    P['C%d' % (11 + k)] = (cx + 12.6, 86.0, 90)       # counters
# logic / time base row
P['U11'] = (8.0, 108.0, 90)      # 40106
P['U10'] = (33.0, 108.0, 90)     # 4081
P['U1'] = (58.0, 108.0, 90)      # 555
P['C15'] = (3.2, 106.0, 90)
P['C16'] = (28.2, 106.0, 90)
P['C17'] = (53.2, 106.0, 90)
P['D2'] = (8.0, 95.0, 0)
P['D3'] = (21.0, 95.0, 0)
P['D4'] = (33.0, 95.0, 0)
P['C5'] = (46.0, 92.0, 0)
P['R7'] = (46.0, 96.0, 0)
P['R1'] = (72.0, 112.0, 90)
P['R2'] = (76.0, 112.0, 90)
P['C3'] = (68.0, 97.0, 0)
P['C1'] = (84.0, 103.0, 0)
P['C2'] = (92.0, 112.0, 90)
P['D1'] = (98.0, 97.0, 0)
P['R5'] = (98.0, 101.0, 0)
P['R3'] = (100.0, 112.0, 90)
P['R6'] = (104.0, 112.0, 90)
P['C4'] = (110.0, 104.0, 0)
P['R4'] = (116.0, 112.0, 90)
P['C6'] = (120.0, 100.0, 0)
# approved change 2026-12-21: START_D delay (R37 100k, C18 0.1u) next to hours-units counter U3
P['R37'] = (55.0, 90.5, 0)
P['C18'] = (66.0, 90.5, 0)
# rev 3: J7 DC jack on the right edge, mouth flush with the outline (footprint front face is 12 mm from pin 1)
JACK_Y = 119.5
P['J7'] = (W - 12.0, JACK_Y, 90)
for i, h in enumerate(['H1', 'H2', 'H3', 'H4']):
    P[h] = [(4.0, 4.0, 0), (W - 4.0, 4.0, 0), (4.0, H - 4.0, 0), (W - 4.0, H - 4.0, 0)][i]

CFG = dict(
    dir=HERE, name='cmt-fastclock', size=(W, H), origin=(50.0, 50.0), corner=3.0, placement=P,
    edge_parts=['J1', 'J2', 'J3', 'J4', 'J5', 'J6'], edge_start=12.0, edge_gap=3.0,
    edge_labels={'J1': ('12V IN', ['+ 12V', '- 0V']), 'J2': ('RUN/STOP', ['RUN', '0V']), 'J3': ('START OF DAY', ['START', '0V']),
                 'J4': ('MINUTE', ['MIN', '0V']), 'J5': ('FAST', ['NC', 'COM', 'NO']), 'J6': ('RATE POT', ['END', 'WIPER', 'END'])},
    ref_above=['C1', 'C4', 'D5', 'D6', 'J7'],
    solid_pads=[('U11', '7'), ('C5', '2'), ('U6', '5'), ('U1', '1'), ('U9', '5')],   # DRC starved thermals after routing
    pour_nets=['GND'],
    texts=[('CHILKOOT MINING & TIMBER  FAST CLOCK', 65.0, 114.4, 1.6, True),
           ('Running the Railroad, Book Six  -  CC BY 4.0  -  rev 3, 2026-12-21', 65.0, 116.6, 1.0, False),
           ('12 V DC', 111.0, JACK_Y - 2.6, 1.3, True), ('-', 106.4, JACK_Y + 1.0, 1.6, True),
           ('+', 115.6, JACK_Y + 1.0, 1.6, True)],
    # centre-positive symbol beside J7: a C (sleeve, -) around a dot (centre pin, +)
    silk_shapes=[('arc', 111.0, JACK_Y + 1.0, 1.4, 45, 315, 0.2), ('dot', 111.0, JACK_Y + 1.0, 0.45),
                 ('line', 107.4, JACK_Y + 1.0, 109.6, JACK_Y + 1.0, 0.2), ('line', 111.0, JACK_Y + 1.0, 114.6, JACK_Y + 1.0, 0.2)],
    fp_libs={'cmt': os.path.join(HERE, 'cmt.pretty')},
)

if __name__ == '__main__':
    pcbgen.main(CFG, sys.argv[1])
