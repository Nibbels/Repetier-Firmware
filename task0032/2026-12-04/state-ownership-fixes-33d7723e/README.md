# Live state ownership qualification, 4 December 2026

[PR #134](https://github.com/Nibbels/Repetier-Firmware/pull/134) resolves the findings for XY foreground reads, PID cap edits, physical cooler ownership, acceleration writes and T1 offsets from the [original audit](https://github.com/Nibbels/Repetier-Firmware/tree/2722a51a8fbddf269c06bf0d01051566a6f3f73a/task0032/2026-12-04/state-ownership-audit-b168c1a5). Integration base `8856e0c0a04dd9232a4519c90f4b56cef8be0269`, PR head `834ff89790b600183cd8b8bc505aa9f42b1461be`, tested merge `be22972f9c5eeaece40bc720081f188066b914b9`. The local combined checkout and GitHub merge have the identical tree `9d6ddb4b04a3c31a84c4ee5756c538020add4299`.

Native recovery images with Arduino AVR core 1.8.6, avr-gcc 7.3.0 and LTO-16. Flash includes recovery layout padding. Deltas compare the two trees with the same toolchain, build recipe and timestamp.

| Profile | Base flash | Candidate flash | Flash delta | Base global SRAM | Candidate global SRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 246826 | 246384 | −442 | 6050 | 6050 |
| RF2000 | 253472 | 253232 | −240 | 6018 | 6016 |
| RF2000v2 | 253476 | 253236 | −240 | 6136 | 6134 |
| RF2000-X44 | 249336 | 249012 | −324 | 6033 | 6034 |

- The full host suite and native recovery builds passed on this candidate tree. Foreground 32-bit XY scalar copies occupy 11 cycles with interrupts masked. M114's eight-byte pair occupies 20 cycles. Serial formatting runs after the saved interrupt state is restored.
- Seven hotend-cooler wiring cases exercise the 256 PWM phases, including T1-only, shared and independent outputs. The linked foreground replay on X44 verified full duty after a fault. No physical cooler-duty symbol is allocated on the three factory profiles without an assigned pin.
- A73 first exposed index/stride calculation inside two masked four-byte direct-position reads on the dual boards. The shared address selection now occurs before masking. The full foreground interrupt-mask analysis of the four linked images has zero unresolved contexts, zero changed return interrupt-state contexts, and closes every masked callee. The continuous foreground heater-response bounds are 924, 1197, 1197 and 998 cycles in table order.
- T1 offset calibration checks completed physical displacement. A refusal keeps the prior offset. A partial correction revokes the axis reference and locks movement. An EEPROM failure following a completed correction uses the existing terminal fault path. The power-cut EEPROM and panel fixtures exercise the split between passive restore and physical correction.
- M201/M202 validate the full command before applying any requested axis. 160 dispatch regression cases and 5376 comparative cases passed. The additional XYZ clipping consolidation left the linked execution path for normal G-code unchanged against the preceding candidate.
- [PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133) separately implemented EEPROM-ready admission for both Z-offset start routes in commit `774e889`. On head `634c08dd` the independent run of `tests/z-offset-scan.py` passed, including inhibited starts, recovery, cancellation and bed-scan exclusion.
- Dry integration with ZScan head `92a7f27` had two test-file conflicts. In `tests/ui-workflows.py` retain the T1 fixture's idle, blocked and pause state plus ZScan's terminal flag. Map terminal to both the emergency lock and blocked commands. For the Advance source span in `tools/task0032/joint-chain-window.py`, use main's review from `8856e0c0`. A local combined preview passed all four panel profiles, the Z-offset replay and the joint-source review. Each PR remains independently owned.
- Separate pre-existing observation for the 0032 integrator: the manual X-axis millimetre jog computes its physical move using the Y steps/mm at [PanelMotion.cpp line 125](https://github.com/Nibbels/Repetier-Firmware/blob/834ff89790b600183cd8b8bc505aa9f42b1461be/Repetier/PanelMotion.cpp#L125). X=80 and Y=100 steps/mm would turn 10 mm into 12.5 mm on this direct-move branch. This PR changes coordinate snapshots.

These results describe host simulation and linked firmware images. Physical commissioning is separate.

The preceding ownership candidate passed [canonical #1890](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47420343666), [native/CMake/binary pair #326](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47420343623) and [supplemental #846](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47420343632) against base `0e1a0365`. On the subsequent base, the refill proof now includes both the fractional pressure planning review and the state ownership review. The integration retains the strict upstream replay in `277378fc`: an independent comparison checks accepted pre-rounding pressure intent, and a fourth sentinel checks the destination on rejected input. The full actual-source CI replay step passed locally, including 200,000 extrusion previews and 29,680,777 direct motion compare boundaries.

Exact CI results: [canonical #1904](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47427886088), [native/CMake/binary pair #340](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47427886093), [supplemental #860](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47427886158).
