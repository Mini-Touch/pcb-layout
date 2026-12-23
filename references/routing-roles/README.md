# Routing roles

Use stable IDs for shared behavior. Keep the existing Function, Anchor, LocalPad, PlaceRule, ConstraintID and Evidence fields. Use an additional RoutingRole field or a project CSV with Ref,RoutingRole. A reference can have several IDs separated by |. Keep a single source of truth per project.

A component inherits every applicable rule. Resolve each role against the actual pin pair, return and operating mode. If roles need different anchors, spell out their mapping in PlaceRule. If they conflict, record the conflict and resolve it from the circuit and exact part documentation before routing that connection. Record justified exceptions and recheck them after changes. No generic distance threshold applies.

Unknown labels require review. Do not infer a role from a value, designator, shared rail or the word filter alone. A combined timing and filtering function needs evidence of both. Keep the displayed purpose readable. Apply relevant roles before routing and verify them on saved copper regardless of router. These documents guide decisions. The lookup script checks labels only.

## Project maintenance

At each new project, compare the actual functions against the index. Reuse or combine matching roles. For a distinct recurring placement or routing requirement, add a stable ID and a README with scope, Do, Avoid and Verify sections. Link it here and test the resolver on both new and existing mappings. Keep part numbers, pin assignments and board-specific exceptions in project records. Record evidence and unresolved assumptions. At handoff, report additions or note that existing roles covered the project.

For every power branch, also apply the [power trace width rule](../power-width.md) across component roles.

## Library

- [CAP_HF_BYPASS](CAP_HF_BYPASS/README.md) — High-frequency supply bypass at a specific device pin.
- [CAP_INPUT_FILTER](CAP_INPUT_FILTER/README.md) — Shunt capacitor filtering a signal at a receiver.
- [CAP_SOFT_START](CAP_SOFT_START/README.md) — Capacitor on a dedicated soft-start control pin.
- [CAP_RESET_DELAY](CAP_RESET_DELAY/README.md) — Timing capacitor on reset or enable.
- [CAP_ADC_RESERVOIR](CAP_ADC_RESERVOIR/README.md) — Local charge storage for an ADC input.
- [CAP_LOCAL_BULK](CAP_LOCAL_BULK/README.md) — Local energy storage at a load branch.
- [CAP_REG_INPUT](CAP_REG_INPUT/README.md) — Input capacitor for a switching regulator.
- [CAP_REG_OUTPUT](CAP_REG_OUTPUT/README.md) — Output capacitor for a switching regulator.
- [IND_SWITCH](IND_SWITCH/README.md) — Power inductor connected to one or more switching nodes.
- [RES_CONTACT_LIMIT](RES_CONTACT_LIMIT/README.md) — Series resistor limiting current at an external contact.
- [RES_INPUT_BIAS](RES_INPUT_BIAS/README.md) — Bias resistor establishing a defined receiver input.
- [RES_CHARGE_SET](RES_CHARGE_SET/README.md) — Resistor setting a charger programming current.
- [ESD_PORT](ESD_PORT/README.md) — External-port ESD clamp.
- [USB_C_PORT](USB_C_PORT/README.md) — User-accessible USB-C connector.
- [FLEX_CROSSING](FLEX_CROSSING/README.md) — Pins with conductors traversing a flex bend.
- [SWITCH_ACTUATOR](SWITCH_ACTUATOR/README.md) — Switch aligned to an external button, cam or plunger.
- [CAP_LDO_BYPASS](CAP_LDO_BYPASS/README.md) — Input or stability capacitor at a linear regulator.
