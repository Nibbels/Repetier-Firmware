# G1 and PWM on the zScan integration image

The exact push of PR 128 is 25b5247a677c3649e54c19c59614cefd7b705c80. The three push runs passed on attempt 1, Canonical #1875 (47370362981), Native/CMake/pair #311 (47370363017) and Supplemental #831 (47370363050). Original Canonical ZIP ID 15861105541 has SHA-256 339197f33cfa1cbe54f968a8f95465b0ec133742e205a505c0266995e9a0ca7e. The reference PR test image and artifact are identified in the sibling zscan-integration-transfer package at c994711a. The source trees and all 24 ELF/HEX/BIN/EEP files match across the two runs. All four instruction listings match after removing only the build directory from the ELF header line. All 21 Task0032 JSON reports agree on their measured results.

The actual-source 60-segment RF2000v2 case from X20 to X140 at F3000 was repeated on the push ZIP. Across 18,285 primary slots the planner requests 1,020 base E steps. In the continuously eligible epoch the lower bound is 13 physical pulses in 10 ms, with target pending in [-8,11] steps. At 256 steps/mm the largest target lag is 0.04296875 mm. The largest positive base lag is 3 steps or 0.01171875 mm. A minimum of 1,020 emitted pulses over the actual print including refill, communication and all thermal interference remains to be established.

## Return from an older PWM handler nested inside Timer1

The RF2000v2 checker resolves the actual instructions at which the prior PWM can resume Timer1. The CLI following the single E-admission gate cannot have been interrupted by PWM. E was already enabled and pending there, and wins arbitration. The instruction after SEI must execute. Potential earlier E admissions following SREG restore remain possible. The independently established Timer3 wrap prerequisite and sample-state diagnostic bound the previous PWM body at 1,221 cycles, leaving at most 1,107 after the new flag becomes visible. Linked normal foreground closure, including the resumed instruction, is bounded by 988 cycles.

| Conditions from a previously nested PWM | Latest write of OCR0B after the flag, CPU cycles |
| --- | ---: |
| Admitted in the same Timer1 invocation | 2,644 |
| Timer1 returns after serving E and no new Timer1 is selected | 2,994 |
| Timer1 returns after serving E, foreground closes again, next Timer1 reaches the regular queue executor | 3,956 |
| Timer1 returns with potentially pending E, two foreground closures, no new Timer1 | 3,977 |

The allowed maximum is 4,031 cycles. The 3,956 result includes the next Timer1 prefix of at most 952 cycles, with at least 121 cycles before E can reassert. Both assertions are independently checked on the linked paths. Without sample-bit coherence the corresponding bound is 3,988. The cases require an earlier timely PWM rearm, the named X/E zero-CMP scope, fixed E interval 40, normal Timer3, no foreground E restart and continuous PWM enable. The normal foreground heater read can close interrupts for at least 29 cycles. A 15-cycle minimum gap after Timer1 return alone cannot discharge this case.

For unrestricted following dispatch, the same graph admits 1,711 own cycles to return with no PWM opportunity and an E-arm site in the prefix. This is a counterexample to a sufficient proof rule. Physical deadline failure remains unestablished. The remaining obligations include previously unclassified starts and return paths, first service, actual refill and UART/OVF service. No release or hardware approval.

## Reproduction and controls

The adjacent compressed collection contains the executed checkers and JSON results. The G1 probe takes the original ZIP, its checked digest and the exact integration source's tools/task0032 directory. The PWM checker takes that ZIP and the pwm-fresh-admission-s3133 directory from archive c994711a, including graph_adapter.py, run.py and pwm_fresh_admission.py. The foreground checker takes the same ZIP and the exact integration source. Use Python with NetworkX and assertions enabled. The PWM checker includes four rejecting controls and the foreground exercise compares against 500 independent enumerations. The CRC and SHA-256 of the full original ZIP were verified. This collection contains selected inputs and results. The original PR-image archive is zscan/2026-12-04/homing-6e103761 at 6167e36b7b8ee0898efbf83790793b1e151358f2.
