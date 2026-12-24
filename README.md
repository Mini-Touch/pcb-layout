# pcb-layout

Agent skill (`SKILL.md`) for creating, revising, or reviewing KiCad PCB placement and routing from a schematic, component functions, and enclosure constraints.

Use this skill for power paths, decoupling, connector access, hand soldering, return paths, and board verification. Leave system selection to [`pcb-planning`](https://github.com/Mini-Touch/pcb-planning) and schematic-only design to [`pcb-schematic`](https://github.com/Mini-Touch/pcb-schematic).

Install the three skills side by side so `pcb-planning` and `pcb-schematic` can load `references/routing-roles/`.

## What It Checks Automatically

Beyond standard KiCad ERC/DRC, the built-in layout gate enforces tiered electrical-engineering checks directly against your saved `.kicad_pcb` and `.kicad_pro`:

- **Tiered placement distance limits:** Hard-fails when physics-critical components drift too far from their target pins — including high-frequency bypass caps (`CAP_HF_BYPASS`), regulator/buck/boost input caps, SAR ADC reservoir caps (checked against the MCU ADC pin, not the resistor divider), reset/EN RC caps, ESD clamps at connectors, crystals, and feedback/Kelvin resistors. Mechanical `@edge` parts and wide multi-pin connectors (≥ 20 pins, e.g., 50-pin FPCs) are excluded from blind distance fails unless an explicit limit is set.
- **Bypass capacitor ordering:** Hard-fails when a small high-frequency decoupling cap (e.g., `0.1 µF`) sits farther from an IC power pin than a local bulk cap (e.g., `22 µF`).
- **Functional label sync (`routing-roles.csv`):** Enforces 1:1 parity between schematic `RoutingRole` labels and the project's routing-role table so parts cannot be dropped or misclassified.
- **Anti-silent-DRC guard:** Inspects `.kicad_pro` and hard-fails if critical DRC or silkscreen checks (`silk_overlap`, `silk_over_copper`, `silk_edge_clearance`, `clearance`, `unconnected_items`, `track_dangling`, `via_dangling`, etc.) were silenced to `ignore`.
- **Board silkscreen completeness:** Fails if the board has zero board-level silkscreen text (no board name/revision, polarity, or switch labels).
- **4+ layer return-plane & zero-via guard:** Automatically checks high-speed differential pairs (such as USB) and DC-DC switching nodes on 4+ layer boards for `100%` unbroken `In1.Cu` ground plane coverage (`0.1 mm` sample pitch) and `0` vias.
- **Explicit signed waivers:** Legitimate geometric exceptions (such as shared bulk capacitors feeding separated inductors) can be approved via a JSON waiver file or symbol field and are logged visibly in the report rather than hidden.
- **Power width & return-path audits:** Checks power-branch width consistency, 2-layer opposite-side return fill, flex-crossing spans, and staged open-net progress.

## Install

```bash
npx skills add Mini-Touch/pcb-layout
```

Or clone into your agent skills folder:

```bash
git clone https://github.com/Mini-Touch/pcb-layout.git ~/.cursor/skills/pcb-layout
git clone https://github.com/Mini-Touch/pcb-layout.git ~/.codex/skills/pcb-layout
```

## Quick Verification Command

Run with KiCad's bundled Python (provides `pcbnew`):

```bash
python -B scripts/check_layout.py design.xml board-report \
  --board design.kicad_pcb \
  --constraints design-constraints.json \
  --routing-roles planning/routing-roles.csv
```

## Contents

- `SKILL.md` — agent instructions
- `references/` — placement checker guide, power paths, power width, and shared `routing-roles/` library
- `scripts/` — tiered layout/DRC/plane gate (`check_layout.py`), role resolver, width & return-path checkers, and unit tests
