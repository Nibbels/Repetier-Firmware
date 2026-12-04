# RF2000 Simplify3D sample and motion qualification

The operator supplied one Simplify3D 4.1.2 slice produced with an RF2000 profile. Its SHA-256 is 6b78cdcd48d4af3a3ea9d71225803a91c906d0b6210e2a3584748e5af95fa326. Commands, frames and toolpaths can be regenerated with the private source file. The receiver work uses repository 32208bbfc59bc8bbe969f8cae9f54385cf233ce6. All linked print measurements here use the RF2000 ELF from Canonical #1884. The complete canonical and native evidence and original ZIP digests are in the [qualified S3.135 archive](https://github.com/Nibbels/Repetier-Firmware/tree/57c0879b12e69b90c6328ab8a3c4ade0f0abbafb/task0032/2026-12-04/s3-135-qualified).

| Package | Scope |
|---|---|
| slice-demand.tar.xz | Entire private slice with 98,191 commands, including 92,011 G1. Rolling 100 ms / one second demand at programmed feed and explicit wire models. |
| slice-wire.tar.xz | Production-source native parser and queue. Both encodings accept all commands and 364,430 field values. Acknowledgements, line-number wrap and twelve single-bit corruptions checked. |
| slice-linked.tar.xz | Exact RF2000 32/60-command excerpts on checked ASCII and Binary V2, signed XY/E, complete wire ACKs, powered heat, live queue, 0/20 ms Advance and preceding-motion controls. Auditors accept the actual traces and reject sixteen corrupt controls. |
| x-compare-experiment.tar.xz | Private 256-clock queued plateau experiment on the RF2000v2 X/E benchmark. The plateau increased from 37.94 to 41.11 mm/s. Each board used 60 extra flash bytes. Both RF2000v2 recovery margins reached 256 bytes. The experiment requires new origin/ownership/interference, resource and P0 qualification before consideration for integration. |

The whole-file Binary V2 commanded-time demand reaches 7,761 B/s over 100 ms and 4,246 B/s over one second. The distinct 60-command linked RF2000 comparison reaches 1,544 B/s in Binary V2 through the final received byte. All 60 commands reach execution and the queue retains 24 entries when the last ACK finishes. On this trajectory, 34 boundaries between positive-material commands switch between zero and positive rounded E steps. With 20 ms Advance every such boundary has a planned zero exit. At 0 ms all 34 have positive exits. Both cases end at 57 net E steps and zero debt.

The private source represents this one example. Full-file demand follows commanded feed; two excerpts use the real application on a simulated RF2000. Whole-job mechanical execution, installed machine calibration and representative 20,000 RX B/s release qualification remain open.

## Substep extrusion and interrupt timing

occupancy.tar.xz evaluates the actual-source E quantizer on the full private slice at stock RF2000 calibration and 100% flow. Starting with zero fractional carry, 7,778 of 66,775 physically moving positive-material G1s round to zero E steps. Of 63,690 consecutive positive-deposition pairs, 9,722 switch between zero and positive integral E. The package records the sensitivity to pre-existing fractional carry and its all-carry bounds. The 32/60 linked fixtures confirm that the planner gives zero exit speed to all 16/34 such boundaries with 20 ms Advance. Guarding a junction by zero lead at the prepared maximum speed covers none of those 50 cases.

third-poll.tar.xz verifies the RF2000v2 healthy non-Advance physical E suffix chronology with the specific nested PWM origin, fresh compares, no intervening arm, and scoped foreground and higher-priority assumptions. When the late physical E leaves residual debt, the modeled path reaches OCR0B within 3,898 clocks. When E clears the debt, it reaches OCR0B within 3,767 clocks. The limit for both is 4,031 clocks. This is an exact-image transfer from the byte-identical #1882 ELF and retains all guards in the proof package. ecmp-age.tar.xz follows signed output rank and deadlines under the separately documented eligible-owner service guarantees. Opposite-direction singleton demand can remain held indefinitely pending additional demand or a drain.

poised.tar.xz reconstructs the old lead from physical GPIO and target publications at the mixed boundaries. It also compares source filament density with integer E occupancy and calculates the initial quantizer state inherited from a unit-flow file prefix. slice-carry.tar.xz uses those actual-source remainders on the RF2000 ELF and obtains 16/37 internal stops, with 8/57 net E and zero final debt. v2-comparison.json records the same empty-fraction 20 ms tests on the RF2000v2 at 256 E steps/mm.

## Operator-reported RF2000 settings

tuned-profile.tar.xz and tuned-profile.json reproduce the two review-firmware excerpts with E jerk 12, linear Advance 35 ms, XY jerk 17.7 and requested Z jerk 0.28. The source of historical firmware 1.45.01 is linked in the package. Its own junction policy differs from the development image. The current simulated stock configuration normalizes Z jerk to 0.395285 mm/s. On the 60-G1 excerpt, 37 mixed junctions have zero exits, all 60 frames are acknowledged and physical E ends at 57 net. With Advance set to zero, all 37 exits are positive and the same material total is reached.

deposition-rejected.tar.xz and remainder-candidate.tar.xz retain three private, unintegrated one-way junction experiments. The latter preserves the Prepared layout using a conservative fractional-carry comparison. All three fail one or both required Flash reserves on each dual-extruder board. The source files, sign/geometry controls and exact size measurements permit resumption without changing the configured reserves.
