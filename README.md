# pcb-layout

Agent skill (`SKILL.md`) for creating, revising, or reviewing KiCad PCB placement and routing from a schematic, component functions, and enclosure constraints.

Use this skill for power paths, decoupling, connector access, hand soldering, return paths, and board verification. Leave system selection to `pcb-planning` and schematic-only design to `pcb-schematic`.

Install the three skills side by side so `pcb-planning` and `pcb-schematic` can load `references/routing-roles/`.

## Install

```bash
npx skills add Mini-Touch/pcb-layout
```

Or clone into your agent skills folder:

```bash
git clone https://github.com/Mini-Touch/pcb-layout.git ~/.cursor/skills/pcb-layout
git clone https://github.com/Mini-Touch/pcb-layout.git ~/.codex/skills/pcb-layout
```

## Contents

- `SKILL.md` — agent instructions
- `references/` — placement checker, power paths, power width, and routing roles
- `scripts/` — layout gate (`check_layout.py`: structural + tiered EE placement distances, HF-before-bulk bypass ordering, `RoutingRole` parity, `.kicad_pro` DRC rule-integrity & silkscreen checks, 4+ layer critical-net reference planes/0-via checks, and signed waivers), role resolver, width consistency, return-path, and unit test scripts
