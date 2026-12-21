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
# orientation mark for assembly: 'DP' outside the body at the decimal-point corner (bottom right, face view);
# pin 1 already has the bar under it
fpp = os.path.join(HERE, 'cmt.pretty', 'Kingbright_SC10-21.kicad_mod')
t = open(fpp, encoding='utf-8').read()
if '"DP"' not in t:
    t = t.replace('\t(fp_text user "${REFERENCE}"',
                  '\t(fp_text user "DP" (at 9.5 18.6 0) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.15))))\n'
                  '\t(fp_text user "${REFERENCE}"', 1)
    open(fpp, 'w', encoding='utf-8', newline='\n').write(t)
fpgen.seven_segment_vrml(os.path.join(HERE, 'cmt.3dshapes', 'Kingbright_SC10-21.wrl'), (24.0, 34.0, 10.5), pads,
                         comment='Kingbright SC10-21 (1.0 in 7-segment), simple body from the datasheet dimensions')
# J7: stock CUI PJ-063AH footprint, copied for edge mounting. The front face (local y = 12) sits on the board
# edge, so the silk that runs to y = 12.11 would cross the outline: stop it at 11.8 and drop the front line.
from boardgen import kicadpaths
import re as _re
src = open(os.path.join(kicadpaths.FOOTPRINTS, 'Connector_BarrelJack.pretty', 'BarrelJack_CUI_PJ-063AH_Horizontal.kicad_mod'),
           encoding='utf-8').read()
blocks = _re.split(r'(?=\n\t\(fp_line)', src)
out = []
for blk in blocks:
    if blk.startswith('\n\t(fp_line') and '"F.SilkS"' in blk:
        if '(start -5.11 12.11)' in blk and '(end 5.11 12.11)' in blk or '(start 5.11 12.11)' in blk and '(end -5.11 12.11)' in blk:
            continue                                     # the front edge line
        blk = blk.replace(' 12.11)', ' 11.8)')
    out.append(blk)
src = ''.join(out).replace('(footprint "BarrelJack_CUI_PJ-063AH_Horizontal"', '(footprint "BarrelJack_CUI_PJ-063AH_Horizontal_Edge"', 1)
src = src.replace('(descr "', '(descr "Edge-mount copy (front silk stops 0.2 mm inside the mouth): ', 1)
open(os.path.join(HERE, 'cmt.pretty', 'BarrelJack_CUI_PJ-063AH_Horizontal_Edge.kicad_mod'), 'w', encoding='utf-8', newline='\n').write(src)
# STEP body for the STEP export (kicad-cli --subst-models picks it up in place of the .wrl): body 24 x 34 x 10.5,
# pins 0.5 x 0.5, 4 mm below the seat (model frame: y up = footprint -y)
fpgen.box_step(os.path.join(HERE, 'cmt.3dshapes', 'Kingbright_SC10-21.step'),
               [(-12.0, -17.0, 0.0, 12.0, 17.0, 10.5)] +
               [(x - 0.25, -y - 0.25, -4.0, x + 0.25, -y + 0.25, 0.0) for (x, y) in pads.values()],
               name='Kingbright_SC10-21')
print('cmt.kicad_sym, cmt.pretty/Kingbright_SC10-21, cmt.3dshapes/Kingbright_SC10-21.wrl written')
