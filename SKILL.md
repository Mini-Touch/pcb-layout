---
name: pcb-layout
description: Create, revise or review KiCad PCB placement and routing from a schematic, component functions and enclosure constraints. Use for power paths, decoupling, connector access, hand soldering, return paths and board verification. Leave system selection and schematic-only design to planning and capture.
---

# PCB layout

## Shared routing roles

Load the relevant role documents before placement, protect critical paths during routing, then repeat their checks on saved copper. Run scripts/resolve_roles.py on the project role CSV to check labels and list applicable documents. Use the [routing role library](references/routing-roles/README.md). Preserve project-specific instructions and flag conflicts. If the sibling library is unavailable, retain explicit pin-level rules and mark unverified roles.

On each new PCB project, review the role library for gaps. Reuse existing roles first and extend the library when a new function needs distinct guidance. Follow the maintenance steps in the library index.

## PCB workflow preferences

Apply these defaults unless the user specifies otherwise.

- At each major milestone, reconcile the active revision, constraints, pin assignments, role mappings, cost assumptions and open decisions with the latest files. Identify superseded records. Check the Git diff and record the scoped checkpoint or explain why none exists. Staged changes alone are not a checkpoint.
- Review what failed or caused rework. Keep product choices in the project. When skill maintenance is authorized, update reusable guidance where a gap was demonstrated, test both a valid case and a counterexample when applicable, and report which installed files changed. Otherwise record proposed improvements in the project. Distinguish installed updates from project copies and report when no update was needed.

- Before schematic capture, confirm availability of the exact part, suffix and package through the intended suppliers. Record evidence, alternatives and unconfirmed items. Continue independent work while a part is pending.
- At kickoff, establish fabrication limits, layer count, assembly tools, smallest practical package, iron access and inspection requirements. Carry these constraints into part and footprint selection.
- Maintain one working KiCad project in Git. Review status and diffs, keep unrelated changes intact and use Git history for checkpoints. Keep generated reports separate from editable sources.
- After minor edits, run targeted checks on affected circuitry and dependencies. At major milestones and before release, run full applicable verification including ERC, DRC, schematic parity, BOM and assembly checks.
- Create ZIP archives only for meaningful releases or requested handoffs.
- Prefer Medium reasoning for routine work and High for electrical design and complex debugging when selectable. Treat this as a preference when the runtime controls reasoning effort.


Work from the user's latest accepted schematic, drawing, project constraints and assembly process. Preserve explicit holds and locked geometry. A schematic approval establishes a circuit baseline. It does not authorize fabrication, external orders or powered tests. Keep routine checks and reversible edits moving within the requested scope. Ask only about a consequential unresolved choice that blocks progress.

## Establish the input

- For a review, keep CAD files unchanged. For edits, inspect existing work and versions first, retain a recoverable baseline, and preserve footprint links, groups, net classes and local libraries. Keep schematic changes separate from board moves.
- Use planning constraints and the schematic placement fields when supplied. Export fresh KiCad XML with the project libraries loaded. Check ERC and compare revisions before accepting an older export. For the [placement checker](references/checker.md), use the XML with an optional constraints JSON and board. Keep the report beside the project. Its status covers only the checks actually run.
- For projects without those fields, infer a provisional table from the circuit and manufacturer drawings. Record function, local pad, intended target, priority, placement reason, evidence and uncertainties for each physical item. Confirm ambiguous intent before making a dependent move. Do not silently add inferred fields to a user's schematic.
- With no board or an active layout hold, a placement table and unresolved mechanical questions can still be useful. Never describe a table as routed hardware.

## Turn component purpose into placement

1. Establish board coordinates from the enclosure, mounting holes and mating faces. Check the full accessory volume when plugged in, the path of insertion, finger reach, cable bend, tool clearance and access after assembly. Place a side-entry USB connector at the intended opening with the drawing's setback. Resolve antenna keepouts and battery clearance on every affected layer. Identify top and bottom viewing directions.
2. Select the fabricator's actual stackup and capability data before specifying trace geometry. Translate sourced clearances, copper, vias and impedance into KiCad rules. Use manual checks for constraints the rule engine cannot cover. Treat estimated sizes as provisional. Do not apply generic distances to every component.
3. Group components by the physical path they serve. Use the [power and signal guide](references/paths.md) when a supply, charger, sensitive input or high-speed interface is involved. Cross-check both endpoints of each placement request against the schematic. A shared rail can make the wrong consumer appear valid.
4. Reserve the tightest current loops and their returns first. Check each group against mechanical access before routing. Use the native editor or supported CAD tooling for real board changes. Keep stable symbol identities when updating from schematic. Verify rotated, mirrored and duplicated pads, copper pours and actual clearance after every major change.
5. On hand-assembled boards, compare extended lands with the part drawing, available iron angles and neighboring bodies. Keep soldering order, inspection and rework practical. Call out hidden joints separately. A hand-solder footprint name alone cannot establish feasibility.

## Flex and moving interfaces

For an FPC, use [FLEX_CROSSING](references/routing-roles/FLEX_CROSSING/README.md) to compare the flat outline, formed section and actual nets between reinforced regions. For a switch, use [SWITCH_ACTUATOR](references/routing-roles/SWITCH_ACTUATOR/README.md) to check force direction and backing. For regulator capacitor placement distinguish [linear regulators](references/routing-roles/CAP_LDO_BYPASS/README.md) from switching loops. Apply only relevant roles.

Keep a spacing study separate from the schematic-linked board. Report missing models, footprint proxies, parity differences, unconnected items and physical trials separately from placement clearance. A clean unrouted board cannot establish routability.

## Power trace width consistency

Before routing power, apply the [width consistency guide](references/power-width.md). Compare whole branches and reroute around obstructions before accepting a neck. Run scripts/power_width.py with project-specific limits on the saved copper.

## Verify the result

Refill zones on the working copy. Never leave critical DRC or silkscreen severities (`silk_overlap`, `silk_over_copper`, `silk_edge_clearance`, `track_dangling`, `via_dangling`, `clearance`, `unconnected_items`) set to `"ignore"` in `.kicad_pro`, and include board-level silkscreen text (PN/Rev, connector pinouts, switch labels). Run native DRC with `--severity-all --schematic-parity`, inspect unconnected items and review exclusions. Run `scripts/check_layout.py` in board mode with `--routing-roles` (and signed `--waivers` only for physically constrained exceptions such as wide connectors or shared bulk reservoirs) to enforce 1:1 `RoutingRole` parity, tiered physics-critical placement limits (`MaxDist_mm`, numeric `PlaceRule`, and role defaults), HF-before-bulk bypass ordering, `.kicad_pro` rule integrity, board silkscreen markings, and 4+ layer `In1.Cu` GND reference-plane / 0-via continuity under diff pairs and switching nodes. Check layer views, high-current bottlenecks, return paths, board edges, orientation marks, visible references and 3D fit. Review the intended enclosure and actual plug outlines even if a model is missing. Keep a clean copy of source files.

Report the revision, changes, evidence, remaining risks and precise files. For an issue give the reference, pad or location, relevant requirement, effect, proposed fix and recheck. Distinguish structural checks, measured geometry, estimates and bench evidence. State which tools were unavailable. Do not infer safety, manufacturability or product performance from clean ERC or DRC.

## Audit partial routing

On KiCad 9 pcbnew, distinguish PCB_VIA before reading a track width. Use via.GetWidth(layer) with a copper layer the via spans. Use track.GetWidth() for ordinary segments. Check each relevant layer for a nonuniform padstack and report drill diameter separately. Test the reader on a board containing both tracks and vias.

Report unconnected items by net separately from DRC violations and schematic parity. For reversible connectors, measure the primary paths and alternate-pin branches separately. Record layer changes and where the measurement starts and ends. After refill, inspect reference copper under both traces, pad clearances, plane splits and the return around transitions. A centreline projection can find gaps but cannot verify impedance or establish a continuous return. Recheck after power routing or any footprint move.

## Replacing packages in a partly routed board

Compare copper geometry and net names before and after the edit, including vias. Recheck the side, pin numbering, ground pins and each local return using pad centres after rotation. Treat each ground lead used for heat spreading as a routing requirement. Reserve access for a tip and wick, and check tall components and opposite-side tails. Remap the unpowered practice coupon by exact footprint IDs. New pitches and underside joints need physical trials even when courtyard, parity and coupon DRC pass. Report open connections and heat spreading separately.

## Review a reduced parts list

Before merging bypass parts, check each remaining capacitor against effective capacitance, temperature, bias and ESL requirements. Measure the new pad-to-pin distances and both returns. Keep series loss and heat sources away from the sensor and cell. When a status output is retired, check the manufacturer’s unused-pin rule and update any repurposed probe in the schematic, layout, test plan and fixture. Compare copper, footprint IDs and actual pad geometry against the revised unpowered practice boards.

## Automatic charging adjustments

Route voltage detection from the exact node used by the control model. Separate the sense return from charging pulses. Locate any switched programming resistors at the charger, check power-off leakage and keep gate tracks away from the sense taps.

## Revising input loss

Budget total input-path loss before routing. Subtract switch, reverse blocker and series part drops first. Record the resistance left for the shared connector, copper, vias and return at the actual branch currents. Measure the loaded voltages at both ends.

## Closing a power revision

For each local power edit, measure both active and return pad distances. Check the routed length separately. A short straight line may cross another pin. Demonstrate feasible paths in a working copy, inspect branch junctions, preserve prior copper geometry and net assignments, refill zones and repeat parity and DRC. Track both the sensor-to-heat-source separation and the routing cost back to its comparator. Never count a local return island as a completed ground connection.

## Checking a partial routing handoff

For a routing milestone, save prior per-net open counts and the exact nets to close in JSON keys `before` and `close`. Run `python scripts/stage.py current-drc.json limits.json stage.csv` after KiCad schematic parity DRC with filled zones. Inspect endpoints as well as counts. Compare old and new segments, layer-specific via diameters, drills and net names after reloading the saved board. Document displaced routes, solid pad overrides and narrow escapes. Sample opposite-layer fill under differential pairs before and after the edit. Treat gaps as follow-up even when ground is connected. A partial pass never releases a board.

## Verifying the first complete route

After the first complete route, demand zero opens, zero DRC violations and zero parity discrepancies on the reloaded board. Keep via drills and annular rings separate from trace widths. Sample selected nets with KiCad Python using `scripts/return_fill.py board.kicad_pcb samples.csv GND NET1 NET2` after filling both outer layers. Inspect gaps by location against the prior revision. This two-layer screen only measures zone polygons at trace midpoints spaced at most 0.1 mm apart. A hit can still sit on a disconnected sliver and a miss can contain a ground trace. Inspect the complete return and pair geometry before claiming performance. Try a stitching via near a starved thermal's isolated copper before switching the pad to solid contact.

## Charger assembly variants

For a population-only revision, check footprint positions, copper, vias, fills and net assignments against the baseline. Verify omitted connector status in the board file independently of pad continuity. Inspect the remaining exposed live pads for fixture isolation. Carry forward narrow routes and reference-plane gaps even after a clean DRC.

## Charger substitution review

On a pin reuse, check the exported netlist and reloaded PCB separately. Remove old copper crossing the full pad area, refill zones and verify ground connectivity. Check connector numbering and ensure only one sensor is populated on any shared probe net.

## Prototype adjustments

Audit both connector pads after repinning. Check the saved board, ground fill, vias, silkscreen and adjacent masks. Export front and mirrored back component locations and flag map-only references for crowded rework sites.

## Thermal and limit review

Compare the saved local ground fill and number of connected thermal vias before and after a copper edit. Record the sampling window and pitch. Check each USB section separately and preserve known-good pair geometry. Never infer board thermal resistance from zone area.

## Default assembly and service configurations

Check the removable cap and header as one assembly kit. Keep shunt access clear. For population-only changes compare saved pads, track geometry, vias and filled copper against the prior revision.

## Two-layer routing review

Check local necks and total length by net, then inspect current-bearing branches. Preserve matched bends and layer changes. Report the denominator and gaps for opposite-layer samples because changing segment lengths changes the sampling grid. Check added stitches against both refilled pours. Reopen the saved board, check RF exclusions and record the regulator loop and heat-spreading geometry.

## Assembly access and identification

After every move, recheck pads, traces, exposed holes and filled zones on both sides. Measure the closest pad envelopes between footprints, separating that screen from actual tip and joint access. Use minimum readable text and inspect front and mirrored back plots. Cross-check assembly labels against saved footprint visibility. Regenerate interactive maps and test part selection, side changes and search after saving.

## Mechanical handoff

Use the actual outline and fitted mesh instances. Count omitted meshes and document proxies. Check radial margins at corners, post envelopes and backside lead clearance. Keep an unfolded FPC separate from the mounted envelope. Export a scale gauge and record which dimensions remain provisional.

## Pre-release review

Repeat ERC, full DRC with parity, rule exclusion review, native refill, and separate nominal via and plated-hole ring checks. Include unpopulated sites and shield slots. Compare original and candidate geometry, landed joints and fills. Check practice boards and update coordinate maps and buying notes after a footprint revision.

## Manufacturing package handoff

Generate a separate CAM job per outline. Verify file functions, coordinates, units, polarity, closed contours, plated versus non-plated holes and routed slot dimensions. Check land and mask flashes, trace coordinates and widths, and IPC test locations against saved geometry. Document blank layers and omit them only from the matching archive. Compare counts and file hashes inside each final ZIP. Keep assembly aids separate from bare-board files.

## Cross-check the plotted board

Keep the package ID separate from the revision printed on the PCB. Pin the source hash and generate a clean job per board. If a refill flag is unavailable, refill a disposable copy with native KiCad, rerun DRC and parity, and compare the copper plots after removing only known volatile metadata. Preserve the original gate result and record any independent verification.

When the plot format permits it, reconstruct both copper layers with valid polarity, regions, holes and aperture shapes. Inspect plated connections and clearance around slots. Match connected components to the full hierarchical pad netlist. Compare mask spacing between distinct windows after checking every merged opening for intended sharing. Distinguish same-net separation from different-net clearance. Measure edge spacing against the actual profile arcs. Flag unsupported geometry and keep supplier tolerances separate from nominal CAD measurements.

Resolve placement flags using the actual profile, board side, courtyard, mating direction and pad function. Reconcile aliases and single-pin warnings against the hierarchical netlist. Record unresolved assembly checks. Reopen each archive and verify member names, byte content, CRC and source hashes before handing it off.

## Charger ground and thermal vias

Compare local contiguous copper after refill on each layer and subtract actual holes. Verify the proposed holes reach the intended ground plane, are clear of exposed solder lands and do not cut adjacent return paths. A wider track inside a pour may add no planar area. Count interlayer paths separately and require temperature measurements before claiming a thermal improvement. Recompute drill and IPC test counts after via changes.
