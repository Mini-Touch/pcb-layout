# CAP_ADC_RESERVOIR

Local charge storage for an ADC input.

## Do

Place at the sampling pin with the intended analog return. Keep the final filter resistor and sampling node together.

## Avoid

Avoid coupling from digital edges and sharing a noisy reference path.

## Verify

Check acquisition settling, source impedance and filter response at the intended sample rate.
