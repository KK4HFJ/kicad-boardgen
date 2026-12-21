# Chilkoot fast clock rev 3: case inputs

Design input for a case only. Nothing here has been built, sliced or printed.
Units are mm. Board coordinates run from the top-left corner of the outline, x to the right and y down, with the
component side up (the same as `renders-rev3/cmt-fastclock-positions.txt`, `cmt-fastclock-measure.png` and
`.svg`, which is 1:1 mm). The 3D model is `cmt-fastclock.step` (full board with DIP sockets, displays, terminals
and jack; the display body is a 24 x 34 x 10.5 mm block taken from the Kingbright drawing).

A **draft partgen spec** is in `partgen-case-draft.json`. It validates against partgen's `spec_schema.json`
(enclosure family, plug lid). It has not been through partgen's geometry checks. See the end of this file.

## Board

| Item | Value |
|---|---|
| Outline | 130.0 x 134.0, 1.6 thick, 3.0 corner radius |
| Mounting holes | 3.2 (M3) at (4, 4), (126, 4), (4, 130), (126, 130): 4.0 in from each edge. Keep about 6 mm dia clear for screw heads / standoffs |
| Component side | top: everything is on the top side, THT |

## Heights

Heights are measured from the 3D export. They run from the board top face, or from the board bottom face for the
bottom side.

| Part | Height above the board top |
|---|---|
| Screw terminals J1-J6 (Phoenix MKDS 1,5, wire entry toward the bottom edge) | **13.8** (tallest) |
| C1 100 uF (8 x 11.5 can) | 13.0 max seated (DigiKey figure) |
| C4 10 uF (5 x 11 can) | 12.5 max seated |
| Colon LEDs D5 D6 | 8.6 for the LED itself. Mount them to about 10.5 so they are level with the digit faces (11.6 in the KiCad model) |
| Displays DS1-DS4 | 10.5 body (Kingbright). Digit face at 10.5 |
| J7 DC jack | 9.0 body; plug centre 5.0 above the board |
| DIP sockets with chips | about 5.6 |
| Bottom side | trimmed leads and solder: allow **3.0** below the board's bottom face. Untrimmed display pins would stick out 2.4. Standoffs of 5 or more clear everything |

## Display window

Each digit is a 24 x 34 body; the digit itself is 25.4 tall and about 14 wide, slanted 10 degrees, with the DP
at the bottom right. The colon LEDs are 5 mm round.

| Item | Centre (x, y) | Extent |
|---|---|---|
| DS1 hours tens | (21.0, 21.0) | x 9-33, y 4-38 |
| DS2 hours units | (48.0, 21.0) | x 36-60, y 4-38 |
| D5 colon top | (63.73, 14.0) | 5 dia |
| D6 colon bottom | (63.73, 26.0) | 5 dia |
| DS3 minutes tens | (82.0, 21.0) | x 70-94, y 4-38 |
| DS4 minutes units | (109.0, 21.0) | x 97-121, y 4-38 |

One window covering all of it: **x 9-121, y 4-38 (112 x 34)**, centred at (65, 21). Back it with red or smoked
acrylic. Per-digit windows of about 18 x 28 centred on each display also work, plus two 5 mm holes for the colon.

## Power jack J7

- Right edge. The mouth is flush with the outline at x = 130.0.
- Centreline at y = 119.5: **14.5 above the bottom-right corner**.
- Plug centre **5.0 above the board top**. Body 10 wide x 9.0 tall x 13 deep.
- Same Sky PJ-063AH, for 2.1 x 5.5 mm plugs, centre positive. Insertion depth 8.3.
- Wall hole: 7 dia (the plug barrel is 5.5 OD).
- If the board sits so the jack face touches the inside of the wall, a 2-3 mm wall still lets a standard 11 mm
  barrel reach full depth.

## Screw terminals and the panel controls

The terminals are along the bottom edge. The wire entries face the bottom edge (-y) and the screws are on top.
Leave about 15 mm between the board's bottom edge and the case wall for wires and a screwdriver.

| Terminal | Pads x (y = 128.31) | Wired to (panel part) | Suggested hole |
|---|---|---|---|
| J1 12V IN (+ 12V, - 0V) | 15.06, 20.14 | 12 V lead, if J7 isn't used | 6 grommet |
| J2 RUN/STOP | 29.28, 34.36 | SPST toggle | 6.5 (1/4 in bushing mini toggle) |
| J3 START OF DAY | 43.50, 48.58 | push button, NO | 7 (7 mm button), or 12 for a 12 mm button |
| J4 MINUTE | 57.72, 62.81 | push button, NO | 7, or 12 |
| J5 FAST (NC, COM, NO) | 71.94, 77.03, 82.10 | SPDT momentary (on)-on toggle | 6.5 (1/4 in bushing) |
| J6 RATE POT (end, wiper, end) | 91.25, 96.32, 101.41 | 100k linear pot | 9.5 (3/8 in bushing, 1/4 in shaft); add a 3 mm hole for the anti-turn tab if the pot has one |

Spacing: put 14 mm or more between the switch centres and 18 mm or more around the pot for nuts, knob and fingers.
Putting each control right above its terminal keeps the wires short (the draft spec does this).

## Draft partgen spec (partgen-case-draft.json)

- Enclosure, plug lid (no corner screw posts, so the board's right edge and the jack can meet the right wall).
- Inside: 130.4 x 164.4 x 23. Wall 2.5. Outside: about 135.4 x 169.4 x 30 with the lid. This fits the MK3S+ bed;
  the slicer adds the brim.
- The board sits on four M3 standoffs 5 high, 0.2 from the left, right and back walls. In front of it is a 30 mm
  strip for the panel controls.
- Lid: the display window, plus the five controls in a row 12 in from the front wall, each over its terminal
  (u = 32.0, 46.2, 60.5, 77.2, 96.5).
- Right wall: 7 mm jack hole at u 44.7, v 11.6. Left wall: optional 6 mm grommet hole for a J1 lead.

To check in partgen before anything is printed:
- that the pot and switch bodies under the lid clear the terminal wires;
- the plug-lid fit on a 135 mm lid. A screwed lid (on_top) needs corner posts, which would mean a few mm more
  inside around the board.
