# Task0032 S3.135 linked evidence

Tested commit `b168c1a5604b3b05fe3c98d2b9ed087341d03975`. [Canonical #1882](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47390188188) completed the four builds and failed during the linked debt replay. [Native/pair #318](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47390188258) and [supplemental #838](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47390188115) passed. The original canonical ZIP, artifact 15871366892, has SHA-256 `4b699e78d6396391b9af2d83507c46ca32c2907da279e9f8fb2f950232f5218f`.

| Package | Evidence |
| --- | --- |
| paced-g1.tar.xz | RF2000v2, 60 numbered 2 mm G1 segments, heater off/on and a separate powered run ending in a wire M400. Original raw results, both drivers, independent per-event auditors, complete ramp-cost partition and powered observer patch. |
| checked-g1.tar.xz | RF2000v2, 60 numbered 0.05 mm segments, powered, 127 bytes of credit against completed ordered wire ACKs. Binary V2 and checked ASCII, exact workload, profiler, auditors and negative controls. |
| timing.tar.xz | Four-board cold-start and RF2000v2 warm PWM, foreground and poll checks, including comparison of all changed application bytes to S3.134. |

For the paced replay use a checkout at the tested SHA with the included powered-foreground.patch. Both refill drivers take the fixture checkout, canonical ZIP and output path as positional arguments, then the segment count (60) and optional powered flag. The M400 driver uses powered operation. The two independent auditors and ramp_cost consume the raw reports without a compiler. The short-segment and timing packages include their own reproduction details. The earlier exact-source dual-order [G21 failure diagnostic](https://github.com/Nibbels/Repetier-Firmware/tree/386f0541011d944983b712ccebe83fe808a3fdba/zscan/2026-12-04/optimizer-pr133/sync-73423f51/upstream-1882) records the RX/TX status overlap. All timings are emulated CPU clocks at nominal 16 MHz. Qualified scope is the stated finite input and initial state. Joint release proof remains open.
