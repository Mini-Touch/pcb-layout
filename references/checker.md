# Placement checker

Run [check_layout.py](../scripts/check_layout.py) with Python 3 from the skill directory. It only reads the design and creates a new report directory. Use a fresh directory per run. Example commands use placeholder file names.

    kicad-cli sch export netlist --format kicadxml -o design.xml design.kicad_sch
    python -B scripts/check_layout.py design.xml report --constraints design-constraints.json

When comparing a board, use the KiCad Python distribution providing pcbnew. Tested with KiCad 9.0.4. If that binding is unavailable run the XML mode and inspect the board separately.

    python -B scripts/check_layout.py design.xml board-report --board design.kicad_pcb --constraints design-constraints.json --routing-roles planning/routing-roles.csv [--waivers waivers.json]

The optional JSON has a constraints array of objects with unique id, block and an optional test. The XML must carry Function, Block, Anchor, LocalPad, Priority, PlaceRule, ConstraintID and Evidence, and may also carry optional `RoutingRole`, `MaxDist_mm`, and `PlacementWaiver`. Priority is critical, high, normal or low. Pair each Anchor with its LocalPad by position. For instance U1.2|U1.1|@access pairs with 1|2|-. An electrical pair must share a net. A mechanical feature starts with @ and pairs with a dash. Use a genuine reference and pad on the same side of any series device. Retain the footprints of unpopulated options.

Read summary.json first. Exit zero means all structural and strict placement gates passed with zero unwaived errors. A nonzero result needs diagnosis. In placement-tasks.csv each row corresponds to one requested relationship, including `Center_mm`, `Limit_mm`, `LimitSource`, and `Status` (`PASS`, `FAIL`, `WARN`, `WAIVED`, or `-`). Start with mechanical checks and critical pairs. Retain every placement rule for the same part. If errors are present, reconcile them before trusting the queue. An export can be stale even with a valid hash.

Board mode checks symbol linkage, fields, footprint, value, DNP, net grouping, paired pad center distances, and tiered hard-failing layout gates (disable only for legacy structural-only audits with `--no-strict-gates`):

1. **Routing-role parity (`--routing-roles`):** Hard-fails if any XML `RoutingRole` is missing from, extra in, or mismatched against `routing-roles.csv`.
2. **Tiered distance limits:** Precedence is explicit `MaxDist_mm` (supports single float or pipe-delimited per-anchor list using `-` to exempt an anchor) > numeric `<X mm` / `<= X mm` parsed from `PlaceRule` > built-in physics defaults (`CAP_HF_BYPASS`, `CAP_REG_INPUT`/`CAP_BUCK_INPUT`/`CAP_BOOST_INPUT`, `CAP_ADC_RESERVOIR` to `U*`, `CAP_RESET_DELAY` to `U*`, `ESD_CLAMP` to `J*`, `XTAL`, `RES_FB_DIVIDER`, `RES_SENSE_KELVIN`). Mechanical `@feature` anchors and wide multi-pin connectors (`J*` with `>= 20` pads) are not false-failed unless an explicit `MaxDist_mm` is set.
3. **Bypass capacitor ordering:** On any IC power pin (`U*.<pin>`, non-GND) anchored by both an HF bypass cap (`CAP_HF_BYPASS` or `<= 220 nF`) and a local bulk cap (`CAP_LOCAL_BULK`/`CAP_BULK`/`CAP_REG_OUTPUT` or `>= 4.7 µF`), hard-fails if `dist_hf > dist_bulk + 0.5 mm` (configurable via `--bypass-order-tol`).
4. **`.kicad_pro` DRC rule integrity & board silkscreen:** Hard-fails if critical DRC rules (`clearance`, `shorting_items`, `unconnected_items`, `copper_edge_clearance`, `annular_width`, `hole_clearance`, `courtyards_overlap`, `tracks_crossing`, `invalid_outline`, `track_dangling`, `via_dangling`, `silk_overlap`, `silk_over_copper`, `silk_edge_clearance`) are silenced to `"ignore"` in sibling `.kicad_pro`, or if the board has zero board-level silkscreen text (`PCB_TEXT` on `F.SilkS`/`B.SilkS`; waive with `--allow-no-board-silk`).
5. **4+ layer critical-net reference plane & 0-via gate:** On 4+ layer boards with a filled `In1.Cu` GND plane, samples `F.Cu` high-speed diff pairs and DC-DC switch nodes (plus `--critical-nets`) at `0.1 mm` pitch and hard-fails if `In1.Cu` GND coverage `< 100.0%` (`--min-plane-pct`) or via count `> 0` (disable with `--no-plane-check`).
6. **Explicit signed waivers (`--waivers waivers.json` or `PlacementWaiver` field):** Pass `{"waivers": [{"key": "REF:TARGET", "reason": "..."}]}` (or keys `BYPASS_ORDER:U1.2`, `PLANE:<net>`, `VIAS:<net>`, `SILK:BOARD`) so every accepted exception is recorded transparently in `summary.json` rather than hidden.

Board-only items, intentional no-connects and repeated pad numbers may still require manual reconciliation. Independently run native KiCad DRC (`--severity-all --schematic-parity`). The tool does not move components or modify design files.

For multiple physical pads of one number, Center_mm reports the shortest center pair. All_centers_mm records every distance. Establish internal connectivity and inspect each endpoint before routing. Missing geometry and net mismatches remain errors.

### Board-only mounting holes

Optional mechanical.mounts maps mechanical references to [x, y] in mm relative to mechanical.pcb_origin_mm. Specify mechanical.mount_drill_mm. The board check requires a single centered NPTH per declared reference with no net, a lock and exclusion from BOM and position files. Geometry and assembly access still need an independent review. Other board-only parts remain errors.
