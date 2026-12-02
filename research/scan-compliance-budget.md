# Scan approach: compliance and fresh-conversion timing (2026-12-02)

Owner explicitly notes that bed and DMS/nozzle mounting both flex. Keep this in the approach model; do not model rigid instantaneous contact. No hardware experiments or flashing are authorized.

## Evidence and bounds

Historical measured hotend displacement approximately 50 um at 5500 digits (see docs/z-offset/thermal-and-force.md at ed4a2e1c; original implementation used 10 um/1000 digits). Equivalent static slope about 110 digits/um. Digit-Z implementation 7.63 um/1000 digits is a compensation estimate, NOT a qualified contact stiffness or lower bound on compliance. Additional series compliance of the bed and its support reduces the static slope: if the bed flexes as much as the hotend, total compliance doubles, equivalent slope 55 digits/um. No quantitative bed stiffness, transient overshoot, force-in-newtons calibration, hysteresis or repeatability bound across variants/surfaces is established. Static estimates do not guarantee dynamic peaks.

Current common ScanProbe: coarse nominal 20 um, fine 4 um, coarse settle 1 ms, fine 100 ms. ZOS contact delta 33, HBS default 10, corrected-digit absolute backstop 10000. Idle baseline admission up to +/-7500 digits. At historical 110 digits/um, coarse increment can add roughly 2200 digits, fine 440. At 7500 baseline only 2500 digits remain to the absolute backstop in worst polarity. Therefore no arbitrary coarse-step multiplier, and 10000 is NOT a normal operating target. A bed with additional compliance may be safer statically but this cannot substitute for a conservative bound on the stiffest supported configuration and local loading.

## Candidate and measured replay

PR #126, 46ebd52ccaaebc88e2b3b47c8c97473b2c77f16b: synchronize coarse single-shot ADC starts to completed guarded Z increments, hold at most 20 ms after publication, keep existing fresh-sample admission, bus timeout, sample-age limit, 8 Hz cap, fine settling, increments and force limits. Exact previous code 38682e84 run #1726 artifact 15596851845 SHA256 48d4bc5169e683efc1c00b500a9339b7fd9da5550f021ac9153e26bc1a28be32; verified retained log via diagnostics run 46868113902. One-point ZOS timing fixture (10 ms service step, 125 ms simulated ADC):
- free-running 1773 ticks = 17.73 s, 137 conversions;
- synchronized 1160 ticks = 11.60 s, 81 conversions;
- 34.57% elapsed reduction, 40.88% fewer conversion starts.
Simulation only, same fixture and probe contact steps, fresh-sample assertions still active. #1726 failed unrelated interface fixtures (long wait and dependent timer wait, temperature); adapted in 46ebd52c, #1727/#163/#683 not yet all green. Do not treat this as full qualification. Bounded trigger deferral adds up to 20 ms to sampling start latency; check fault/overload service and cache age, do not claim identical all-state response. Keep it inactive outside synchronized coarse measurement.

## Next candidate decisions

For a faster bounded contact approach use a proven worst-case digit/displacement slope K_max, a safe operating force/digit ceiling below the damage backstop, observed baseline and noise margin. Remaining travel budget = (ceiling - abs(baseline) - contact delta - digit uncertainty)/K_max, further reduce by displacement uncertainty. Bound v*T_detection,max + stopping tail + quantization <= remaining travel. T includes worst conversion (datasheet min rate 6.5 Hz, about 154 ms), integration response, status polling, bus, foreground, and scheduling delay. A continuous probe may require more than one conversion to detect a newly occurring contact; do not equate conversion time with complete detection latency. Include delayed / lost conversion and motion cancellation. A verified noncontact region could permit a longer move, but the old mesh alone is not a trusted clearance bound after mechanical tilt. Keep existing stepped approach until independent upper bounds exist.

Do not infer a maximum safe velocity from historical compliance alone. No hardware measurement authorized. Faster fine/idle modes need quantified settling/ring-down and sensor repeatability, no automatic shorter 100 ms settle solely because ADC is ready. Consider removing legacy 8 Hz start cap only in a separately qualified mode after verifying fastest actual ADS1100 conversion, TWI/CPU service bounds and protection timing; do not change normal print acquisition. First establish full CI of sync candidate and tilt candidate independently and then requalify combined actual production image. Production integration remains sole Task0032/0039 worker.

The accompanying Python model reports illustrative static sensitivity and nominal increment throughput; no result is an admitted speed or safe force limit.
