# CAP_INPUT_FILTER

Shunt capacitor filtering a signal at a receiver.

## Do

Keep the filtered node short at the receiving pin. Route the source through the intended series element before the clean node. Return to the specified signal reference.

## Avoid

Avoid running the filtered trace alongside the noisy input or switching nodes. Do not treat this as connector-side EMI suppression.

## Verify

Check resistor order, threshold crossing, settling time and reference continuity.
