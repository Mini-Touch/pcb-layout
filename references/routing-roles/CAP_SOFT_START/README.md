# CAP_SOFT_START

Capacitor on a dedicated soft-start control pin.

## Do

Place next to SS and return to the controller reference specified in its data sheet. Keep this node quiet and clean.

## Avoid

Avoid switch copper, gate-drive traces and leakage paths. Never infer soft start from a capacitor on an enable pin.

## Verify

Check SS pin identity, capacitor tolerance, leakage, ramp and restart behavior.
