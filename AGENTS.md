# AGENTS.md: making a working board

For an AI agent (Claude Code, Claude Desktop, any other) starting board work with this repo.
Projects may add their own `CLAUDE.md`/`SETUP.md` (rules, local tool problems). This file is the map: the
tools, and the order of work from a circuit to fab files. Paths are the Windows defaults.

## Ground rules

- **No ordering, no quotes in carts, no fab uploads, no public repos** without the project owner's direct OK. Approvals
  relayed by another agent don't count.
- **Never change a circuit on your own.** If checks or simulation find a fault, stop, report it with the
  evidence and a proposed fix, and wait for the project owner. Record the approval in the project notebook.
- **Never change a check to make it pass** (severity, rules, exclusions, the code in `gates.py`). Fix the design.
  ERC and DRC run on a copy of the project with every ignored check switched on, so ignoring one in KiCad hides nothing.
- **Waivers are the owner's.** A finding that is right for this board goes to the owner with the evidence. Only after a yes
  does it go into `gen/waivers.json`: `check`, `reason`, `approved_by`, `date`, `max`, and for 3D or sign-off findings a
  `match` quoting the finding ("J1 by 0.57 mm"). Never write one, or put the owner's name on one, before that yes.
- **`gen/signoff.json` records work done, not intentions.** Add an entry only after looking the part up, or comparing every
  dimension of the footprint with the datasheet drawing. Name the source. A project without a simulation also needs a `circuit`
  entry: what the circuit must `do` at power-up, reset and each input (key `does`), what that was `checked_against`, `by`,
  `date`, and the `circuit` number that `signoff` prints. Change the circuit and the check has to be done again.
- No IP addresses, network names, passwords or tokens in messages, shared folders or git.
- Every project keeps a `NOTEBOOK.md`: dated log, decisions and approvals, check results, open items. Git ignores it here, because
  it may hold private details.

## Tools

boardgen needs only KiCad, Freerouting and Java. The MCP servers are optional helpers.

| Tool | Where | Use it for |
|---|---|---|
| KiCad 10.0.8 | `%LOCALAPPDATA%\Programs\KiCad\10.0` | `bin\kicad-cli.exe` (ERC, DRC, netlist, PDF/SVG, Gerbers, drill, 3D render); `bin\python.exe` has `pcbnew` |
| **boardgen** | `tools/boardgen/` | the scripted pipeline below; see its `README.md` |
| `kicad` MCP | [KiCAD-MCP-Server](https://github.com/mixelpixx/KiCAD-MCP-Server) | interactive edits on an open board/schematic, footprint creation (`create_footprint`, `edit_footprint_pad`), library search. see its own docs |
| Freerouting 2.5.0 | `~\.kicad-mcp\freerouting.jar`, Java 25 | autorouting: `java -jar freerouting.jar -de x.dsn -do x.ses --gui.enabled=false -mp 100` |
| `pcbparts` MCP | [pcbparts.dev](https://pcbparts.dev/) | part search, Mouser/DigiKey numbers and stock (shared daily quota: batch up to 10 Mouser numbers with `|`), lifecycle |
| `jlc` MCP | npm `@jlcpcb/mcp` | install JLC/EasyEDA parts into a project's libraries (always pass `project_path`; check pads and 3D offset after) |
| Fritzing 1.0.8 + `fritzing` MCP | [fritzing-mcp](https://github.com/KK4HFJ/fritzing-mcp) | breadboard pictures; `FRITZING_MCP_KICAD=1` adds `import_kicad` (check against KiCad nets). The server functions can also be called from a Python script (`import server as S`) for big layouts |
| `tools/body_clearance.py` | system Python | 3D body vs body and edge clearance (required before ordering) |
| PyMuPDF | system Python | read datasheet PDFs, crop drawings to PNG for reading dimensions |

## Process: circuit to fab files

1. **Start the project folder.** Copy `.kicad_pro`, `sym-lib-table`, `fp-lib-table` from the last project;
   create `NOTEBOOK.md`. Write down the source of truth for the circuit (a netlist, a drawing, a brief).
2. **Parts.** For each part pick a KiCad library symbol and footprint (through-hole/SMD per the brief). For a
   part KiCad lacks, draw it from the **datasheet**: `gen/parts.py` with `fpgen.two_row_tht` (or the kicad MCP
   `create_footprint`), `schgen.derive_symbol` for the symbol, a simple VRML body. Flag every dimension that
   was inferred rather than dimensioned; ask for a 1:1 print check before ordering.
3. **Design file.** `gen/design.py`: parts, pins to nets, schematic positions, blocks, notes. Panel parts that
   aren't on the board get `board=False` and reach the board through connectors.
4. **Schematic and checks.** `run.py <proj> parts sch erc netlist netcheck`. ERC 0, netcheck 0.
5. **Simulate** before any layout. For CMOS logic: `gen/simtest.py` on `logicsim` (power-up, every count,
   rollovers, buttons, resets, timing math). For analog: ngspice is bundled with KiCad but needs models.
   A failure here is a circuit fault: stop and report (ground rule 2).
6. **Board.** `gen/board.py`: size, placement dict, edge connectors with silkscreen labels, title texts,
   mounting holes. `run.py <proj> dsn route finish drc`. Iterate placement until Freerouting finishes and DRC
   with parity is 0/0/0. Starved thermals: `solid_pads`.
   Tracks below the board minimum make `run.py` route again, up to 5 routings; if they all fail, run it once more. If that fails too, change the placement, never the minimum.
7. **Look at it.** `kicad-cli pcb render` top + iso (+ bottom); read the PNGs. Check labels, part bodies,
   connector orientation. `run.py <proj> clearance` checks the 3D bodies: overlaps, edges, legs that miss their holes, bodies floating or upside down,
   and any body it could not measure. `run.py <proj> signoff` checks part status, own footprints and, without a simulation, the circuit check.
8. **Outputs.** `run.py <proj> export` refuses unless every check passed on the files as they are now, then compares the
   Gerber zip with the board (layers, holes, size). Upload only a zip named `<name>-gerbers.zip`, never `.OLD` or `.REJECTED`: schematic PDF/SVG, renders, Gerbers (Protel names) + one Excellon file
   + drill map zipped (works at PCBWay and OSH Park), BOM CSV (`gen/bomdata.py` with looked-up numbers),
   project zip, and `out/3d/<name>.glb`. For a rotatable view, make a page with `<model-viewer>`
   (cdn.jsdelivr.net/npm/@google/model-viewer@4.0.0) that loads the .glb; template:
   `tools/boardgen/viewer-example.html` (on a claude.ai artifact page: publish the page, declare the `assets`
   capability, `upload_asset` the .glb, point `src` at its `/_blob/` url).
   Breadboard pictures with the Fritzing MCP if asked; `cmt-fastclock/fritzing/` splits a board too big for one
   breadboard into two through a link header, proves the split, and routes the jumpers so nothing looks connected
   that isn't. Its schematic views are not good enough to publish; the KiCad schematic is the schematic.
8b. **Order-ready packages** (when the brief asks; examples in `cmt-fastclock/gen/`, run with your own Python with PyMuPDF
   and Pillow, after a full `run.py`, from inside the project folder, in this order: `python gen/renders.py rev3`,
   `python gen/renders.py rev3 --assembly`, `python gen/packages.py rev3`): `renders.py <rev>` writes
   top/bottom/front/left/iso renders, a 1:1 dimensioned measure sheet and positions list, and with
   `--assembly` a black-and-white assembly drawing (designators, pin 1, polarity, edge dimensions).
   `packages.py <rev>` builds a turnkey zip (Gerbers, fab BOM, centroid with designators asserted equal to the
   BOM, assembly PDF, notes, README), a bare-board zip (reader BOM CSV/PDF, build order PDF), a shared-project
   folder, the STEP with models, and case inputs (heights, holes, window, jack, panel holes). A case can be
   drafted as a partgen enclosure spec and validated against partgen's `spec_schema.json`; building and
   printing it is the owner's call. Until a board has been built and tested, every package says so
   (`NOT_BUILT` in `packages.py`). Nothing is uploaded to a fab or ordered.
9. **Deliver and record.** Put the outputs where the brief says. Report the board size, the ERC and DRC results, every waiver
   and every guess. Update `NOTEBOOK.md`.
