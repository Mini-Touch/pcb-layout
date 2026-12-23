# CAP_RESET_DELAY

Timing capacitor on reset or enable.

## Do

Anchor to the reset or enable input and its reference. Group with the bias network and keep the high-impedance node short.

## Avoid

Avoid sharing the timing path with fast digital returns or assuming the same behavior as an SS pin.

## Verify

Check power-up, brownout, discharge and manual reset against input thresholds.
