# Task0032 — disjoint actual G1 foreground costs (2026-12-06)

Historical qualified #143 test merge d15be417fe098cf3af739abcb4bed963478029b9, canonical [#2032](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47656220252), ZIP 15991670595, SHA256 26a4df1a39555fae2d8cef5e16a38233d3dc64874c396a88e3060f16a09cece7. Independently downloaded, size 63785557 bytes, 1644 CRC-valid members, exact summary SHA and empty failures. Local g1_cost_partition.py historical mode PASS all 32 cases, including exact summary/ELF hashes. Existing linked replay supplies real instruction chronology, disjoint foreground slices and actual call intervals. The new detailed observer is a staged test-only extension, not yet qualified.

For the binary-v2 18-byte G1 (8 primary X, 4 nominal E, maximumRate 384, queue count before publish 1) inside the finite comment-heavy 20k offered RX scenario, both old-equality variants agree on each board:

| Board | Frame | ACK | Execute residual | Extrusion calibration | Queue preparation residual | prepareCheckedMove | updateLookahead | Total | Hypothetical identical-charge B/s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 1270 | 131 | 2498 | 422 | 10702 | 11300 | 204 | 26527 | 10856.9 |
| RF2000 | 1270 | 131 | 2429 | 618 | 10735 | 11300 | 204 | 26687 | 10791.8 |
| RF2000v2 | 1270 | 131 | 2420 | 618 | 10520 | 11258 | 204 | 26421 | 10900.4 |
| X44 | 1269 | 131 | 2403 | 422 | 10702 | 11300 | 204 | 26431 | 10896.3 |

Cycles at 16 MHz. Complete-frame and ACK publication intervals are disjoint from G1 execute. The execute call tree partitions foreground slices without double counting. Residual includes work not assigned to observed children. Earlier per-byte receive visits, IRQ execution, physical motion, remaining foreground, and service demand are not charged here. Target 20000 B/s leaves 14400 CPU clocks per 18-byte frame including everything; even these selected intervals need 1.83–1.85 times that budget. Repeating the measured charge would cap foreground-only capacity at about 10.8–10.9 kB/s. This is not a universal bound: dense geometry/occupancy and path costs differ; this particular short low-occupancy move cannot represent sustainable printing. No positive heater load or global admission claim.

Next measurement: require actual separate stageModalCoordinate, three prepareDestinationSteps calls, one ExtrusionPlanner::prepareSteps and one setSegmentGeometry in each finite G1, with exact restored caller contexts and disjoint cycle accounting. Preserve existing admitted geometry, E/Advance, queue and physical-step assertions. All four symbols inspected in the exact #2032 disassembly. No firmware changes in this candidate.

Source review identifies two follow-up opportunities, not yet performance claims:
- Queue preparation validates/quantizes all three XYZ axes per G1 even if only X changes; any fast path must retain clipping, WobbleFix, exact jog bias, fractional carry, changed calibration and invalid-value semantics. Measure individually before designing a replacement.
- fAcceleration is written by MotionPlanner::prepareAcceleration and fixed scan setup, but no production reader remains after unified energy. Its old scaledAcceleration predicate still defines an ingress domain; preserve exact binary32 boundary admission, and review all layout and linked ABI consumers before removing the obsolete field/ComputeV. Potential 4 B per slot including direct (100 B total), not measured savings. Do not retain a parallel executor or loosen the valid acceleration domain.

The next actual multi-G1 test must vary geometry/occupancy and distinguish offered wire bytes, command admission and physical completion; include queue wrapping and pacing/host credit, all-window nominal/lead/ECMP arrivals, actual E delivery and thermal service. No rate claim from this report alone. No hardware run or flashing.
