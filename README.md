# Why does one wall get two passes in a row?

I was looking into horizontal lines on multicolour prints on a Bambu Lab H3C. I made this small example to check one thing. If two print orders cost the same number of tool changes, can we make the time between passes over one particular wall more consistent?

**Yes, in this example.** The effect on the printed surface still needs a physical A/B test.

## Three boxes, two different schedules

A is the black box on the left. B is white and C is brown. Each box has its own tool.

| Order | Layer 8 | Layer 9 | Layer 10 | Changes between visits to A |
|---|---|---|---|---|
| Auto | B C **A** | **A** C B | B C **A** | 0, then 4 |
| Priority A | B **A** C | C **A** B | B **A** C | 2, then 2 |

In Auto the printer ends one layer on A and starts the next layer on A. Then it prints C, B, B and C before it gets back to A. In the second project A stays in the middle. Both orders still use the last tool of the previous layer first.

The cost is that **C now gets the uneven intervals**. This option only makes sense if the wall on A matters more. If C also needs protection, keep Auto.

| Bambu Studio 02.09.02.62 | Auto | Priority A |
|---|---:|---:|
| Tool changes on the plate | 100 | 100 |
| Filament, total | 7.28 g | 7.28 g |
| Filament A / B / C | 2.72 / 1.52 / 3.05 g | 3.80 / 1.52 / 1.96 g |
| Estimated total time | 1765.58 s | 1763.85 s |
| XY time between passes at the front of A, layers 8–42 | 3.09–23.05 s | 11.33–14.92 s |

Total times are Studio CLI estimates from the unrounded total_predication field. A difference of 1.73 s is too small to claim a real-world speedup. Tower usage shifts between colours. Per-colour weights are rounded separately. XY times use commanded speeds and travel lengths. They exclude acceleration, tool changes, heating and stationary waits. Counting tool changes between passes is independent of any estimate of seconds per change.

## Reproduce

1. Open [auto.3mf](example/auto.3mf) and [priority-1.3mf](example/priority-1.3mf) separately in Bambu Studio. Keep the saved process, filament IDs and orientation. Slice plate 1. The model and process settings match. Only the Other Layers sequence differs.
2. Compare the preview on layers 8–10 or see [swaps.csv](example/swaps.csv). The two .gcode.3mf files in [example](example/) are the original Studio outputs for inspection. You do not need to print or connect a machine.
3. With Python 3.10+ and no extra packages, run these from the project directory.

```sh
python3 check_example.py
python3 -m unittest -v
python3 wall_order.py new-example.3mf
```

The last command generates a fresh editable candidate from auto.3mf. The destination must be new. It uses Studio's native plate metadata. A fresh slice on the same installation reproduced the included candidate G-code byte for byte. The verifier is deliberately specific to the three supplied boxes, their orientation and their G-code dialect.

## Suggested behaviour in a slicer

- Start from Auto. Consider even-length, repeating three-tool blocks where each layer reverses the order of the preceding one. Keep the entry and exit tools and the end layers of the block. The example changes only layers 2–49.
- For a user-selected priority wall, generate a feasible order with that filament in the middle. Preserve the tool set and the changes on each layer. Respect manual orders, material constraints and support dependencies.
- For each candidate, estimate elapsed time between successive deposits at the same outer-wall point. Score the mean absolute difference between adjacent intervals. Include transitions into and out of the changed range. Use full machine timing when available.
- Reject any increase in tool changes or estimated plate time. Retain Auto if the target fails to improve, another protected wall gets worse or the comparison is incomplete.

[wall_order.py](wall_order.py) provides a small candidate generator and decision function. [check_example.py](check_example.py) reads actual tool order from the two included slices. It checks the interior window with 0, 4 and 9 seconds added per tool change as a sensitivity check, using the original Studio estimates for the time gate. The generator alone does not know the cost of a new slice. This is a reference example for discussion, with no change installed in Bambu Studio.
