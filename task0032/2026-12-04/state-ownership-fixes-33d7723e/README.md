# Live state ownership qualification, 4 December 2026

[PR #134](https://github.com/Nibbels/Repetier-Firmware/pull/134) addresses XY foreground reads, PID cap edits, physical cooler ownership, acceleration writes and T1 offsets from the [original audit](https://github.com/Nibbels/Repetier-Firmware/tree/2722a51a8fbddf269c06bf0d01051566a6f3f73a/task0032/2026-12-04/state-ownership-audit-b168c1a5). Integration base `0e1a03652da9dbe7bb32b25b1279633965450bc7`, PR head `33d7723eeed553f18dbba4936789cebb4b23d0b2`, tested merge `a7371a777fbf2d53971c323a5703a88819eea964`. The local combined checkout and GitHub merge have the identical tree `85170fbf10a7e467d23d1da3d4694b62049a05be`.

Native recovery images with Arduino AVR core 1.8.6, avr-gcc 7.3.0 and LTO-16. Flash includes the recovery layout. Deltas compare the two trees with the same toolchain, build recipe and timestamp.

| Profile | Base flash | Candidate flash | Flash delta | Base global SRAM | Candidate global SRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 246802 | 246360 | −442 | 6050 | 6050 |
| RF2000 | 253446 | 253206 | −240 | 6018 | 6016 |
| RF2000v2 | 253450 | 253210 | −240 | 6136 | 6134 |
| RF2000-X44 | 249310 | 248988 | −322 | 6033 | 6034 |

- The full host suite and native recovery builds passed on this candidate tree. Foreground 32-bit XY scalar copies occupy 11 cycles with interrupts masked. M114's eight-byte pair occupies 20 cycles. Serial formatting runs after the saved interrupt state is restored.
- Seven hotend-cooler wiring cases exercise the 256 PWM phases, including T1-only, shared and independent outputs. The linked foreground replay on X44 verified full duty after a fault. No physical cooler-duty symbol is allocated on the three factory profiles without an assigned pin.
- A73 first exposed index/stride calculation inside two masked four-byte direct-position reads on the dual boards. The shared address selection now occurs before masking. The full foreground interrupt-mask analysis of the four linked images has zero unresolved contexts, zero changed return interrupt-state contexts, and closes every masked callee. The continuous foreground heater-response bounds are 924, 1197, 1197 and 998 cycles in table order.
- T1 offset calibration checks completed physical displacement. A refusal keeps the prior offset. A partial correction revokes the axis reference and locks movement. An EEPROM failure following a completed correction uses the existing terminal fault path. The power-cut EEPROM and panel fixtures exercise the split between passive restore and physical correction.
- M201/M202 validate the full command before applying any requested axis. 160 dispatch regression cases and 5376 comparative cases passed. The additional XYZ clipping consolidation left the linked execution path for normal G-code unchanged against the preceding candidate.
- Follow-up for ZScan in [PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133): panel and M3900 require a common EEPROM-ready admission check for **new** Z-offset scans. Preserve cancellation and reject M3901 edits when admission is closed. Reproducer and conditions are in the original audit.
- Separate pre-existing observation for the 0032 integrator: the manual X-axis millimetre jog computes its physical move using the Y steps/mm at [PanelMotion.cpp line 125](https://github.com/Nibbels/Repetier-Firmware/blob/33d7723eeed553f18dbba4936789cebb4b23d0b2/Repetier/PanelMotion.cpp#L125). X=80 and Y=100 steps/mm would turn 10 mm into 12.5 mm on this direct-move branch. This PR changes coordinate snapshots.

These results describe host simulation and linked firmware images. Physical commissioning is separate.

GitHub qualification of the exact PR merge is tracked in [canonical #1890](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47420343666), [native/CMake/binary pairing #326](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47420343623) and [supplemental #846](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47420343632). The earlier [#1888](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47416164832) records the dual-board direct-position issue addressed by the final commit.
