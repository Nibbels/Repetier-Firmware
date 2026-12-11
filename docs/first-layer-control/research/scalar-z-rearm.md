# Scalar SenseOffset rearm after executed Z correction — Task0043 (2026-12-10)

## Question and acceptance

After a scalar time-window request is published, can the existing real Z/CMP owner and ADC replay prove that another decision requires the new correction target to be published and applied, followed by four new contiguous conversion apertures? Compare 16ms and deliberately delayed 350ms target publication, a correction clipped after the first actual logical increment, and force equal to the selected threshold. Preserve manual offset and cap, including a logical increment that rounds to the same motor step. No hardware authorization or selection of shipping timings.

Reuse the previously qualified task0043-z-settle.py / task0043-z-adc.inc fixture, actual ZOffset / BedMesh recalculateZCompensation / ZMotion / StepExecutor stepSlowedZCompensation / StrainGauge, existing SettleFence, and the same FreshBlock comparator. Only Collector::observe receives an optional adaptive argument (default true preserves earlier tests exactly); new test uses false for the single scalar P. Do not add a second numerical law. In this fixed Off-profile host fixture, initial +5um manual and +8um live give one whole step at 100 steps/mm; two positive requests produce +12 and +15um live, the latter clamped and rounded to the same two-step target. Third positive numeric request at the cap is not published. Experimental P=1500, +4um, 500ms, 15um cap and 100 steps/mm are fixture values, not shipping calibration or the owner-selected 7500 factory default. Real driver simulated conversion aperture is 129ms (125ms device conversion plus bus visits).

## Local scoped result

New exact source blob `72c8f736e36f1ced549f5af5e03d26bddff5929c`, modified shared collector `3bf603aeae10aca4bf8cc03c74df50904291244c`. Locally compiled the two maintained includes in a reduced host fixture with the actual extracted ZMotion.cpp (66f6b1643be1272f5a653f62624acc8f9008b921), ZMotion.h (91f4c0de9b66f4ec79de14f6138c4014ca11b875), StepExecutor.cpp (d2dd1c6cae975f7d9a34a52d1660d198d8929f1d), BedMesh.cpp (0d6746637d6ec70bd2d33e2d4a3588ff5bb78102), ZOffset.h (af4c71bcfff0aee20eb7c569dccf244453dd9e7b), StrainGauge.h (bac2f7b9eedc87e5085f299b9f2e35a3e3d9646e), StrainGauge.cpp (74945b8841736179a3ae230373711f8ff57ca84b) from CRC/SHA-clean canonical #2723 16395258595. Existing event-candidate and device, FreshBlock and SettleFence bodies reused; actual publication hook and correction-settled accessor are private overlays as in the maintained runner. Local reduced fixture excludes unrelated original Z-motion/mesh tests; their hosted run remains required. C++11/O2/Wall/Wextra/Werror/UBSan/no-recover: 24 cases (4 scenarios x 2 clock origins x 3 boards) PASS. Output SHA256 `e5187a668dc8f5d927ebcf1ca2c7044feac3d28bc03f7264aadc058f69bb2e08`.

| Supplied case | First / last decision (publication number) | Logical writes | Settlement-only skipped publications |
| --- | --- | ---: | ---: |
| 16ms target delay | 4 / 14 | 2 | 0 |
| 350ms target delay | 4 / 18 | 2 | 4 |
| Clipped following first increment | 4 / 4 | 1 | 26 |
| Force exactly P | 4 / 14 | 0 | 0 |

All configurations reproduce the same results. Independent oracle compares actual target publication after each logical write, motor position and executed pulse ledger, strictly newer conversion start, four consecutive 129ms apertures. The actual ADC has already submitted the next conversion when the old completed block is prepared; it is not reused as fresh post-correction evidence. Both positive ordinary cases include one rounded-same-step write (still require new publication), cap prevents third write, manual +5um unchanged. Clipped case demonstrates needCmpWait false despite unsettled target and no further decision for the entire supplied horizon. Three individually compiled local negative variants rejected: mark Apply on logical arm (old equality), accept equal timestamp as fresh, replace actual target/applied equality by !needCmpWait. No generated logs/source snapshots committed.

## Limits

Real Z owner and actual host-executed GPIO effect ledger, simulated device/clock/context, fixed geometry; not linked AVR timing, actual sensor/actuator response, or full captured XY/rate/thermal/mesh composition. The prior moving-mesh tracking and stale context experiments remain independently required and unchanged. Service-internal interruption proof remains separate; no claim that supplied coherent service boundaries prove actual IRQ hook completeness. New 24-case hosted integration not executed yet; active weighted-window CI remains untouched until qualified. No DMS history reduction, hardware work, production modification, generated artifact write or external archive transfer.
