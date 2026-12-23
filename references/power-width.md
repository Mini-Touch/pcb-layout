# Power trace width consistency

Apply to each current-carrying supply branch, regardless of component role or router. Split trunks at taps. Keep Kelvin, controlled impedance, fuse and deliberate thermal constrictions under their own rules.

## Do

- Identify endpoints, actual branch loads by mode, peak and RMS current, finished copper, layer, via construction, return, allowable drop and temperature rise. Document preferred width, a hard minimum, allowed total length below preferred and transition budget per path. Label provisional targets. A fabrication minimum alone cannot qualify a power rail.
- Start at the preferred width. Try moving bends or shortening the path before narrowing. At a real obstacle, use one continuous short neck with adequate clearance and restore the preferred width promptly. Preserve placement, pad access, loops and adjacent returns.
- Reject any candidate that violates clearance, electrical or manufacturing limits. For feasible alternatives count width transitions after merging consecutive equal widths, including collinear joins. Penalize repeated changes, excessive length below preferred, detours and extra vias. Compare total resistance and return geometry before selecting. Record the reason for each remaining neck.

## Avoid

Do not widen each grid segment independently. Avoid short wide islands between two restrictions and decorative stair steps. Do not solve transition count by thinning an entire route. Never assign a current rating from width or DRC alone.

## Verify

Use KiCad Python with [power_width.py](../scripts/power_width.py) on the saved board. Supply the board file, exact net and copper layer followed by these flags in mm.

    --start X Y --end X Y --preferred W --minimum W --max-changes N --max-neck-mm L

Choose distinct track endpoints on one straight-segment chain with no forks or intermediate vias. Either endpoint may be a junction. The checker requires exactly one chain between the endpoints without an intermediate fork or via. The script follows exact endpoint matches. Split the check at junctions, pads, arcs and vias. Inspect mid-segment taps, overlapping copper, pads and zones manually. Account for transitions across adjacent checks. Exit 0 means the supplied geometry budgets pass, 1 flags a budget and 2 indicates invalid arguments or an unresolved chain.

Review every run and compare the baseline. The squares estimate sums centreline length divided by width. Multiply by sheet resistance at the intended temperature for a first-order track estimate. Check loaded voltage drop and heating along complete supply and return paths, accounting for shared branches, contacts, vias and constrictions. Document missing data and bench checks. Refill, run native DRC with parity, check opens and recheck adjacent return paths before accepting the change.

## Whole-board width audit

Choose width by branch function and expected current. Classify a low-current resistor tap separately from the supply trunk on the same net. Check shared segments and bypass paths first. For a point-to-point feed, try one suitable width before adding transitions. Record the tightest obstacle and trial clearance. Keep any trial on a copy during a review.

Run [audit_widths.py](../scripts/audit_widths.py) in two steps. The first uses KiCad Python and the second uses Python with Shapely 2. Supply the project's review threshold in mm.

    <KiCad Python> audit_widths.py export board.kicad_pcb geometry.json
    python audit_widths.py audit geometry.json report_dir threshold_mm

Verify the board hash, track count and coverage. Review runs.csv alongside pieces.csv for coordinates, UUIDs and the width sequence. Inspect repeated transitions early. The threshold is a reporting filter. Neither a low count nor a short neck proves electrical adequacy.

The script splits straight tracks at same-net centreline intersections and pad or via contacts. A pass through a pad may be split into several runs. Inspect off-centre connections, near-parallel copper overlaps, ground pours and pad entries manually. An end marker can lie in a zone. Recheck native DRC, parity and opens. Use a separate geometry check for arcs.

## Editing a low-current tap

Confirm the actual downstream loads by following pads and vias and checking their schematic functions. A logic strap, a bias resistor, a local bypass and a shared feed can all have the same net name. Treat unclassified loads and ambiguous parallel paths as unresolved. Keep the current-bearing path intact.

Map each audited piece back to its KiCad UUID before changing widths. A single physical track may pass through a mid-segment tap. If a target shares a UUID with a protected path, split at the exact junction and retain the original width on the protected side. Preserve locks, pad entry, via annuli, ground ties and the return around sensor and interface routes. Try a small bend adjustment for clearance before accepting a tighter width. Merge redundant collinear segments only when their original connection points remain valid.

Before removing same-net overlaps, map attached pads, vias and taps on both paths. Preserve their connections. Choose a replacement width using the combined copper shape and available clearance. Count overlapping area only once when estimating conductance. A shortest path can miss parallel conduction and a shared patch of copper cannot carry current as two independent tracks. Compare the union of the old and new copper in sensitive areas and recheck adjacent return paths. Write a fresh overlap report even when no pairs remain.

Check hole clearance separately from copper clearance at connector mounts. When a branch lands mid-track, preserve every tap and split the trunk at the new centerline contact if needed. Inspect dangling-end warnings even when the open count is zero.

After refilling both layers, compare ground coverage at the same sample coordinates along unchanged interface traces. A wider rail can move the pour edge under a data pair while passing DRC. Look for lost samples even when the total increases. Review nearby power and thermal returns separately. Sampling alone cannot establish electrical performance.

Re-export and re-audit the saved board. Run IDs can change, so compare endpoints, layer, net, pad function and actual copper. Confirm protected paths, layer crossings, branch drops, neighboring return samples and the actual fanout. A move onto a via annulus on the same layer does not count as a layer crossing. Keep a revision-specific report with unresolved electrical checks.
