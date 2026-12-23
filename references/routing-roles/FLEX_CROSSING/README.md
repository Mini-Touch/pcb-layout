# FLEX_CROSSING

Applies to component pins whose nets pass between rigid or reinforced regions through a flexible span. Record the affected pins and bend feature in the placement rule. Use one span at a time.

## Do

- Establish the stack, bend axis, static or repeated bending, allowed radius, coverlay openings and stiffener setbacks with the fabricator. Compare the narrowest flat width with the available housing channel. Form the section and verify exit angle, length, support and interference.
- Account for all signals, rails and returns, including debug, DNP lands and shield paths. Derive crossings from the full PCB netlist. Choose width and separation using current, return path, impedance and fabrication limits. Prefer smooth shoulders and straight conductors across the bend, perpendicular to the bend axis. Keep the bend away from pad, via, stiffener and abrupt copper transitions unless specifically qualified.
- For a single parallel row, run the skill's `scripts/flex_span.py` from the layout skill folder. Example with illustrative dimensions in mm

```text
python scripts/flex_span.py net.xml lanes.csv --side U2,SW1,C3 --width 7 --gap 0.25 --edge 0.4
```

Use a KiCad XML export including every footprint. List all references on one side of the cut, including unpopulated positions. The rest are on the opposite side. The CSV requires Net and Width_mm, one row per crossing net. Use exported names including hierarchy. A missing leading slash is accepted only when unambiguous. Optional CenterY_mm is checked when paired with --origin, the lower coordinate of the strip in that same frame. Otherwise the script calculates the best centered margin.

## Avoid

Do not treat example dimensions as process rules. Do not infer the bend radius from a flat outline fillet. The screen assumes one conductor per crossing net with uniform minimum gap and symmetric edge requirements. For multiple paths, parallel returns, planes, differential constraints or stacked layers, review each layer and return path explicitly.

## Verify

Recheck after changes to variants, region membership, stack or outline. Inspect actual saved copper, both edges, reference continuity and coverlay. Inspect assembled clearances and perform the appropriate forming or cycle test. A lane fit does not prove bend reliability, signal integrity or fan-out.
