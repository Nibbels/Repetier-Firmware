# RF2000v2 end-to-end 60-G1 replay on S3.134

Both runs start with an empty 24-slot planner queue and a warm, movement-enabled RF2000v2, calibrated heaters, no ECMP after fade and 20 ms Advance. Real Binary V2 frame, ACK, G1 admission, planner lookahead, Timer1 output, Timer0 E/thermal work, DMS and LCD foreground share one emulated AVR. The actual clocks are 16 MHz and UART 250000 baud. Each of 60 commands supplies explicit absolute X/E and F3000. Their 22-byte frames start 525000 clocks apart; wire byte starts within a burst are 640 clocks apart. The frame-start cadence corresponds to 670.48 offered bytes/s. All 1320 input bytes were read. All 60 ACK lines (411 bytes) and the normal busy and idle messages reached the wire. The motion queue reaches all 24 slots, wraps and drains once.

| RF2000v2 trace | Zero heat demand | 130 °C hotend target |
| --- | ---: | ---: |
| Simulation CPU clocks to completion | 52,743,690 | 52,778,066 |
| Planner X / nominal E steps | 18,285 / 1,020 | 18,285 / 1,020 |
| Physical E forward / reverse / net | 1,029 / 9 / 1,020 | 1,029 / 9 / 1,020 |
| Base minus physical position, steps | −8 to +1 | −8 to +1 |
| Base plus Advance minus physical position, steps | −2 to +2 | −2 to +2 |
| Maximum observed PWM rearm, cycles | 599 | 599 |
| Maximum observed Timer0 overflow acknowledgement, cycles | 832 | 863 |
| Thermal passes / powered hotend grants | 32 / 0 | 32 / 32 |
| Maximum observed RX completion to UDR read, cycles | 1,046 | 1,046 |

In the powered run actual thermal management sets nonzero duty and renews 32 Timer3 grants. The simulated hotend rises once, at cycle 2101556, and remains powered under the actual recurring grants. The model rejects an expired enabled lease or a powered edge without a live deadline. This trajectory is a fixed ADC-input software experiment with a previously admitted 130 °C target. It does not test actual heating or reset-fault trajectories. Base lag is measured at the nominal publication and the physical STEP rising edge. The greatest positive lag is 1/256 mm (0.00390625 mm) for base position and 2/256 mm (0.0078125 mm) for the Advance target. The independent analytical 11-step upper bound and remaining premises are in the sibling S3.134 qualification. The two finite runs do not establish a uniform bound over all possible timer phases.

For reproduction, use the S3.134 source and exact Canonical #1876 ZIP SHA-256 a54610846f3c6150d2771aa126c3d82a5367370a0bd48a16a306517ef4d30d31, retained at archive commit 77a0673045cb6f600ad5affab93087cb1e228021. Apply heat-observer.patch only to the replay source: it exposes the expected Boolean heat-demand input of the existing watchdog observer. No firmware source change is needed. With Python assertions enabled, refill.py accepts the source checkout, Canonical ZIP and a new output JSON as positional arguments. Supply --count 60, adding --powered for the second run. The retained verify_trace.py independently decodes all packets, reconstructs the ordered signed publication/physical trajectories, checks the queue and tests the reported extrema. Sensitive event orders and warm preconditions are set explicitly in refill.py. No mechanical tolerance or hardware release is inferred.
