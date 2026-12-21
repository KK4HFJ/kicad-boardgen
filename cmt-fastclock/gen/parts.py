"""Project library parts (python gen/parts.py): the Kingbright SC10-21 1.0 in display.
Datasheet DSAM9670 V.2A (SC10-21EWA): body 24.0 x 34.0 x 10.5 mm; 10 pins 0.5 mm, 2.54 mm pitch, rows 30.4 mm
apart; recommended hole 1.0 mm; pinout a7 b6 c4 d2 e1 f9 g10 DP5, CC 3 and 8.
Inferred (drawn, not dimensioned): pin rows centred on the body. Pins 1-5 along the bottom (face view, left to right),
10-6 along the top (left to right)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from boardgen.schgen import derive_symbol
from boardgen import fpgen

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DS = 'https://www.kingbrightusa.com/images/catalog/SPEC/SC10-21EWA.pdf'
derive_symbol('Display_Character:SC39-11EWA', 'SC10-21EWA',
              renumber={'A': '7', 'B': '6', 'C': '4', 'D': '2', 'E': '1', 'F': '9', 'G': '10', 'DP': '5'},
              props={'Value': 'SC10-21EWA', 'Footprint': 'cmt:Kingbright_SC10-21', 'Datasheet': DS,
                     'Description': '1.0 in single digit 7-segment display, common cathode, right-hand DP (Kingbright SC10-21 family)',
                     'ki_fp_filters': 'Kingbright*SC10?21*'},
              out_path=os.path.join(HERE, 'cmt.kicad_sym'), pin_type='passive')
pads = {}
for i in range(5):
    pads[str(i + 1)] = (-5.08 + 2.54 * i, 15.2)
    pads[str(10 - i)] = (-5.08 + 2.54 * i, -15.2)
os.makedirs(os.path.join(HERE, 'cmt.pretty'), exist_ok=True); os.makedirs(os.path.join(HERE, 'cmt.3dshapes'), exist_ok=True)
fpgen.two_row_tht(os.path.join(HERE, 'cmt.pretty', 'Kingbright_SC10-21.kicad_mod'), 'Kingbright_SC10-21', pads, (24.0, 34.0),
                  descr='Kingbright SC10-21xxxx 1.0 inch single digit 7-segment, 10 pins, rows 30.4 mm, ' + DS,
                  tags='7 segment display 1 inch Kingbright SC10-21', drill=1.0, pad=1.9,
                  model='${KIPRJMOD}/cmt.3dshapes/Kingbright_SC10-21.wrl')
fpgen.seven_segment_vrml(os.path.join(HERE, 'cmt.3dshapes', 'Kingbright_SC10-21.wrl'), (24.0, 34.0, 10.5), pads,
                         comment='Kingbright SC10-21 (1.0 in 7-segment), simple body from the datasheet dimensions')
print('cmt.kicad_sym, cmt.pretty/Kingbright_SC10-21, cmt.3dshapes/Kingbright_SC10-21.wrl written')
