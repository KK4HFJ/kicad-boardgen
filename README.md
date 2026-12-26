# kicad-boardgen

Scripted KiCad 10 boards, from a parts-and-nets file to fab outputs, with a check at every step:

```
design.py -> schematic -> ERC -> netlist check -> logic simulation -> placement -> Freerouting
          -> GND pours -> DRC with schematic parity -> 3D body clearance -> part and circuit sign-off
          -> PDF/SVG, 3D renders, Gerbers + drill zip, BOM, project zip
```

> **Early days.** One full design has been through this pipeline, the fast clock example, and that board has not been built yet.
> Check every design yourself before you order.

The pipeline stops at the first failed check, and at any check that did not run. A failure is fixed in the design, never by
loosening the check. `python tools/boardgen/tests/test_gates.py` puts back past mistakes one at a time and proves each is stopped.

- **Package:** [`tools/boardgen/`](tools/boardgen/README.md). What each module does, and the KiCad 10 problems it works around.
- **For AI agents:** [`AGENTS.md`](AGENTS.md). The tools and the step-by-step process from a circuit to fab files.
- **Worked example:** [`cmt-fastclock/`](cmt-fastclock/). A 12 V CMOS fast clock: 555, 4 × CD40192, 4 × CD4511, CD4081, CD40106, four 1-inch displays, through-hole. Its logic simulation found a real load-timing fault in the original circuit (a level-sensitive CD40192 preset), which ERC and DRC can't see.

## Requirements

- Windows. The paths assume it, and nothing has been tried on Linux or macOS except `test_gates.py`, which also runs on Linux.
- KiCad 10 (tested with 10.0.8). `kicad-cli` plus KiCad's bundled Python, which provides `pcbnew`.
- Freerouting 2.5 and Java 25, for autorouting.
- Python 3.12. The package itself needs nothing outside the standard library. The fast clock's picture and order-package scripts also need PyMuPDF and Pillow.
- Paths come from `tools/boardgen/kicadpaths.py`. Defaults are the per-user Windows KiCad install and `~/.kicad-mcp/freerouting.jar`. Override them with `KICAD_DIR` (for example `C:\Program Files\KiCad\10.0`), `FREEROUTING_JAR` and `JAVA`.

## Setting up the tools

Install steps for KiCad 10, Freerouting with Java 25, and the KiCad, pcbparts and jlc MCP servers are in
[`ai-pcb-pipeline-instructions.md`](https://github.com/KK4HFJ/claude-kicad-test-led/blob/main/ai-pcb-pipeline-instructions.md)
in claude-kicad-test-led, the first board made this way. This repo adds the scripted pipeline and
`tools/body_clearance.py`, the 3D-body clearance check (a newer version of the one in that repo).

## Quick start

Check that the gates hold. This needs no KiCad:

```
python tools/boardgen/tests/test_gates.py
```

Draw the fast clock's schematic and check the circuit, without a board layout:

```
python tools/boardgen/run.py cmt-fastclock parts sch erc netlist netcheck sim
```

Run every step, from the schematic to the Gerber zip:

```
python tools/boardgen/run.py cmt-fastclock
```

Running a check again retires the last Gerber zip on purpose (it gets `.OLD` on the end of its name), because the zip may no
longer match the files. The next full run makes a new one.

Outputs go to `cmt-fastclock/out/`. Generated files (schematic, board, netlist, outputs) are not tracked here; the pipeline rebuilds them.

The example's part statuses go stale after 30 days. `signoff` then stops, and so does `export`, until someone looks the parts up
again and updates `gen/signoff.json`. That is the check working, not a fault.

## Breadboard pictures

For a Fritzing breadboard drawing that matches the board, use
[fritzing-mcp](https://github.com/KK4HFJ/fritzing-mcp) with `FRITZING_MCP_KICAD=1`. Its `import_kicad` reads the netlist boardgen exports, and it checks every breadboard edit against the KiCad nets.

## License

- **Code:** [MIT](LICENSE).
- **The fast clock design** in `cmt-fastclock/` (circuit, layout, drawings and text):
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The scripts in that folder are MIT.
- **Test board** in `tools/boardgen/tests/led/`: from
  [claude-kicad-test-led](https://github.com/KK4HFJ/claude-kicad-test-led), CC BY 4.0. Its USB-C footprint and the points in
  `TYPE-C_6P.step` were converted from the LCSC/EasyEDA library and keep that library's terms.
- KiCad, Freerouting and the MCP servers are separate projects with their own licenses. None of them is included here.

No warranty. You are responsible for reviewing every design before you order it.
