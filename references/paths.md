# Working from the current path

Use the exact device suffix, pinout, land pattern, recommended layout and operating limits. Record the source for geometry and ratings. Establish which recommendations depend on the vendor's stackup. If a design includes hazardous voltages or isolation, obtain the applicable insulation requirements and boundary definitions before selecting clearances.

## Placement examples

| Function | Anchor and check |
|---|---|
| MCU bypass | Find the intended supply pin and its return pin. Check the whole pin–capacitor–return loop, layer changes and plane continuity. A second pin on the same rail can require a different capacitor. |
| Local bulk storage | Identify the load step, source impedance and distribution branch. Keep current delivery clear of sensitive shared copper. Verify effective capacitance with bias, aging and temperature. |
| Soft start | Keep the programmed timing node with its controller pin and specified quiet return. Check leakage and coupling from switched copper. |
| Feedback and compensation | Take the sense point at the specified regulation node. Keep the divider and high impedance pin close, including the reference return. Avoid shared power drops. |
| Multiple functions | List every circuit served. Explain the controlling placement constraint and check secondary roles. If the roles conflict, propose a schematic revision instead of moving a critical bypass away from its pin. |
| Series termination | Identify the actual signal driver, direction and any bus reversal before choosing the source end. |
| ESD clamp | Follow the transient path from connector through the protection pads to the intended return. Avoid routing a long unprotected branch through the board. |

## Power and charging

Draw operating and fault states before placement. Include startup, load changes, shutdown, external supply insertion and removal, weak input, battery-only operation and reverse-current paths where applicable. Trace each conducting loop in the schematic and highlight the segments whose current changes between switch states. Bring the relevant capacitors, switches and returns together. Check both bridges in a buck-boost converter. Check switch-node copper area and separation from feedback, audio, antenna and thermistor wiring.

Use peak, RMS and average currents for the checks they drive. Include connector contacts, fuse, vias, neck-downs, thermal reliefs and return copper. Account for drop, heat, component derating and enclosure temperature. Check package thermal pad access against the chosen process. Kelvin-route sense connections where specified. Keep an electrical return continuous unless the topology or isolation boundary requires separation.

Use the documented pack ratings and charger tolerance. A protection trip level or capacity cannot establish a permissible charge current. Keep pack temperature sensing distinct from board temperature. Include loss of thermal contact with intact wires, pack polarity, strain relief, pouch clearance, heat sources, independent cutoff and service errors in the review. Preserve disabled links and unsupported operating states. Escalate unresolved circuit issues to schematic work. Copper changes alone cannot validate a charging architecture.

## Interfaces and final checks

For controlled pairs, take width and gap from the real dielectric stack and target impedance. Check reference plane changes, return vias, connector pin breakout and stubs before optimizing length. For RF, use the module's actual edge and keepout drawing with the enclosure and battery present. Keep sensor and audio inputs clear of pulsed current loops. Evaluate assembly access on a populated board with the actual cables and soldering tools.

Document exceptions individually. Pad-center distance is a lower bound on a possible path between those centers. It says nothing about a trace detour, plane slot, via inductance, or the area enclosed by its return.
