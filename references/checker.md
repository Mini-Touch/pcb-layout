# Placement checker

Run [check_layout.py](../scripts/check_layout.py) with Python 3 from the skill directory. It only reads the design and creates a new report directory. Use a fresh directory per run. Example commands use placeholder file names.

    kicad-cli sch export netlist --format kicadxml -o design.xml design.kicad_sch
    python -B scripts/check_layout.py design.xml report --constraints design-constraints.json

When comparing a board, use the KiCad Python distribution providing pcbnew. Tested with KiCad 9.0.4. If that binding is unavailable run the XML mode and inspect the board separately.

    python -B scripts/check_layout.py design.xml board-report --board design.kicad_pcb --constraints design-constraints.json

The optional JSON has a constraints array of objects with unique id, block and an optional test. The XML must carry Function, Block, Anchor, LocalPad, Priority, PlaceRule, ConstraintID and Evidence. Priority is critical, high, normal or low. Pair each Anchor with its LocalPad by position. For instance U1.2|U1.1|@access pairs with 1|2|-. An electrical pair must share a net. A mechanical feature starts with @ and pairs with a dash. Use a genuine reference and pad on the same side of any series device. Retain the footprints of unpopulated options.

Read summary.json first. Exit zero means the structural checks run found no errors. A nonzero result needs diagnosis. In placement-tasks.csv each row corresponds to one requested relationship. Start with mechanical checks and critical pairs. Retain every placement rule for the same part. If errors are present, reconcile them before trusting the queue. An export can be stale even with a valid hash.

Board mode checks symbol linkage, fields, footprint, value, DNP, net grouping and paired pad center distances. Board-only items, intentional no-connects and repeated pad numbers may require manual reconciliation. It compares net membership, not routed copper or net names. Independently run native parity checks. Inspect feature locations and determine if each target is the right consumer for the function. There are no automatic pass distances. The tool does not move components, modify design files or approve a layout.

For multiple physical pads of one number, Center_mm reports the shortest center pair. All_centers_mm records every distance. Establish internal connectivity and inspect each endpoint before routing. Missing geometry and net mismatches remain errors.

### Board-only mounting holes

Optional mechanical.mounts maps mechanical references to [x, y] in mm relative to mechanical.pcb_origin_mm. Specify mechanical.mount_drill_mm. The board check requires a single centered NPTH per declared reference with no net, a lock and exclusion from BOM and position files. Geometry and assembly access still need an independent review. Other board-only parts remain errors.
