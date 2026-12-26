# Fast clock: the worked example

> **Not built yet.** This board has passed every check in the pipeline, but nobody has made one and powered it up.
> Use it to see how the pipeline works. Please don't order it until this note is gone.

A 12 V model railroad fast clock with no microcontroller: a 555, CD40192 counters, CD4511 display drivers and four
1-inch digits, all through-hole, on a 130 x 134 mm two-layer board. It is the clock from *Running the Railroad*, Book Six
of the Chilkoot Mining & Timber series ([kk4hfj.com/?p=chilkoot](https://kk4hfj.com/?p=chilkoot)).

| File | What |
|---|---|
| `gen/design.py` | parts, pins, nets and schematic positions |
| `gen/board.py` | board size, placement, labels and routing settings |
| `gen/parts.py` | the display and DC jack, drawn from their datasheets |
| `gen/simtest.py` | the logic simulation: power-up, counting, rollovers, buttons and timing |
| `gen/signoff.json`, `gen/waivers.json` | part and footprint checks, and the two findings the owner accepted |
| `gen/bomdata.py`, `gen/packages.py`, `gen/renders.py` | parts numbers, order packages and pictures |
| `fritzing/` | the same circuit as two breadboards |
| `case/` | measurements for a case, and a draft that has not been built |

The part statuses in `signoff.json` go stale after 30 days, on purpose. `signoff` then stops until they are looked up again.

The design is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The scripts are MIT. See the main README.
