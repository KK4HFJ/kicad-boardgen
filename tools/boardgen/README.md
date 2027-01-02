# boardgen: a board from a parts-and-nets file, checked at every step

Python package, tested on Windows with KiCad 10.0.8, Freerouting 2.5.0 and Java 25. It turns a netlist written as Python
(parts, pins, nets, schematic positions) into a KiCad 10 schematic, board, routed copper, checks and fab
outputs, without the GUI. First used on `cmt-fastclock` (2026-12-21); that project is the worked example.

## Files

| File | Runs in | What |
|---|---|---|
| `kicadpaths.py` | any | KiCad, kicad-cli, KiCad's Python, library folders, Freerouting jar, Java |
| `sexp.py` | any | minimal S-expression parse/dump (`Sym` for bare atoms) |
| `schgen.py` | system Python | `Design`: parts + nets -> `.kicad_sch` (KiCad 10 format). Every pin gets a 2.54 mm stub and a local label; power pins get power symbols (side-by-side pins on one net share a bus). PWR_FLAGs added. `derive_symbol()` makes a project symbol from a library one with renumbered pins. `show_pins(lib_id)` lists a library symbol's pins. |
| `netcheck.py` | system Python | KiCad's exported netlist vs the design, pin by pin |
| `fpgen.py` | system Python | two-row through-hole footprints from datasheet numbers (`two_row_tht`), simple VRML bodies (`vrml_box`, `seven_segment_vrml`), STEP box bodies (`box_step`) so `pcb export step` includes parts that only have a VRML model |
| `pcbgen.py` | **KiCad's Python** | `place` (fresh board from the netlist, outline with 3-point arcs, edge connectors, refdes), `dsn` (+ silkscreen texts and `silk_shapes` (line/arc/dot/circle, e.g. a center-positive symbol), outline check, `edge_keepout` strips, Specctra export), `route` (Freerouting headless), `finish` (SES import, GND pours, solid pads, fill) |
| `logicsim.py` | system Python | logic-level simulation of CD4000 boards on the exported netlist (40192, 4511, quad gates, inverters, diode-OR, 7-segment read-back) |
| `bom.py` | system Python | grouped through-hole BOM CSV with manufacturer and distributor numbers, panel parts included |
| `gates.py` | system Python | what makes a check count: old reports deleted first, ignored checks on, waivers, sign-offs, results tied to the files checked, Gerber zip compared with the board |
| `tests/test_gates.py` | system Python | past mistakes put back one at a time; no KiCad needed |
| `tests/test_schgen.py` | system Python | reads the wires back out of generated schematics and compares them with the design: boxed-in power pins, rounding, 3,000 random parts; no KiCad needed |
| `run.py` | system Python | the whole pipeline, stopping at the first failure |

## A project using it

```
<project>/
  <project>.kicad_pro           copy from a previous project (net classes and rules live here)
  sym-lib-table, fp-lib-table   project libraries via ${KIPRJMOD} (if any)
  gen/parts.py                  optional: project symbols/footprints/3D from datasheets (fpgen, derive_symbol)
  gen/design.py                 D = schgen.Design(...); D.part(...); D.block(...); D.note(...); D.write(HERE)
  gen/simtest.py                optional: logicsim harness, exits 1 on any failure
  gen/signoff.json              part status lookups, datasheet checks of own footprints, and the circuit check if there is no simulation
  gen/waivers.json              findings the owner accepted, if any
  gen/board.py                  CFG dict + pcbgen.main(CFG, sys.argv[1])
  gen/bomdata.py                EXTRA {(value, footprint-or-''): {...}} and TITLE for the BOM
```

Run everything: `python tools/boardgen/run.py <project>`; or steps:
`python tools/boardgen/run.py <project> sch erc netlist netcheck sim`.
Steps: parts, sch, erc, netlist, netcheck, sim, dsn, route, finish, drc, clearance, signoff, export. Outputs go to `<project>/out/`.

## Rules it enforces (don't weaken a check to make it pass)

- ERC 0 at all severities; netcheck 0 errors (parts marked `board=False` are reported as skipped: the
  netlist export leaves out symbols with `on_board no`).
- Simulation exits 0 (if `gen/simtest.py` exists).
- Freerouting: "0 unrouted and 0 violations".
- DRC with `--schematic-parity --severity-all`: 0 violations, 0 unconnected, 0 parity.

## Things learned the hard way (KiCad 10.0.8)

- `pcbnew.ExportSpecctraDSN` opens a **blocking GUI dialog** ("Board outline is malformed. Run DRC") if the
  outline isn't closed, even from a headless script. pcbgen runs a CLI DRC first and refuses to export.
  Corner arcs drawn with center+angle came out open; `SetArcGeometry(start, mid, end)` closes exactly.
- `board.GetDrawings()` fails through SWIG ("SwigPyObject is not iterable"), so a board can't be cleared in
  place. pcbgen always writes a fresh file and rebuilds deterministically (place is re-run by finish).
- SWIG "memory leak of type ..." messages on exit are harmless.
- Parity needs the symbol fields (MPN, Datasheet...) copied onto footprints, and `in_bom no` on mounting holes.
- Pads in a pour with starved thermals (DRC `starved_thermal`): `finish` finds them with a DRC run and gives
  them a solid connection (`auto_solid`, default on); which pads depends on the route, because Freerouting isn't
  deterministic. `CFG['solid_pads']` forces pads solid up front.
- A footprint's bounding box depends on its position: zero it (`SetPosition(0,0)`) before measuring.
- Local-label nets appear in the netlist as `/NAME`.
- **Freerouting ignores KiCad's copper-to-edge clearance** (the DSN doesn't carry it). A track landed 0.39 mm
  from the edge against a 0.5 mm rule. `dsn` adds no-track, no-via rule areas `edge_keepout` mm wide
  (default 0.6) inside the outline in the routing copy only; `finish` rebuilds the board, so the DRC rule
  itself is untouched.
- Edge-mounted parts (a barrel jack flush with the outline): stock footprint silk often runs past the edge
  (`silk_edge_clearance`). Make a project copy of the footprint with the silk trimmed, rather than ignoring
  the check.

## What the logic simulation catches (and doesn't)

It found a real fault in the fast clock: a CD40192 parallel load is asynchronous and **level-sensitive**, so a
load pulse stretched past its preset inputs loads the wrong value (1:00 instead of 7:00). Any 4000-series
design with RC-stretched load/reset pulses deserves this test. It doesn't do analog timing: compute RC and 555
timing in the harness from the netlist values, as `cmt-fastclock/gen/simtest.py` does.
