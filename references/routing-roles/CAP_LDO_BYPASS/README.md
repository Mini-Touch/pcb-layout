# CAP_LDO_BYPASS

Applies to a linear regulator's local input or output capacitor. Record which side and the associated supply and return pins.

## Do

Use the exact regulator variant's required effective capacitance and ESR range. Check bias, tolerance, temperature, aging and permitted capacitor type. Place at the relevant pin with a short local ground return. Keep noisy load currents away from analog references.

## Avoid

Do not transfer switching-regulator loop guidance or assume the nominal capacitor marking guarantees stability. A remote bulk capacitor may not meet the local requirement.

## Verify

Trace each pin-to-capacitor loop and ground return on saved copper. Check startup, dropout and load-step behavior at voltage and load extremes. Mark any unverified stability margin.
