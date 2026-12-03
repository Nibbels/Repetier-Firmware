# Task0032 continuation after exact integration qualification

## Current authority and exact result

Integration `ai-firmware-review` is at **75b8538e3a94385f75a7a55375e0eec4e54f1fd5** following the normal merge of [PR #129](https://github.com/Nibbels/Repetier-Firmware/pull/129). Its parents are the inspected baseline f132031fb7721a3e4e367095e3a0248ebffcb981 and documentation head49ef4ca40ddc519969908e1ed5a518d45e8cbfff. The merge tree equals the qualified candidate tree plus the recorded documentation updates; actual exact-push workflows are all green:

| Workflow | Run | Result |
| --- | --- | --- |
| Canonical #1825 | [47098355998](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098355998) | Success |
| Native/CMake/pair #261 | [47098356182](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098356182) | Success |
| Supplemental #781 | [47098356029](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098356029) | Success |

Canonical artifact15715439480 has SHA2565190490c51d225e755c59d1ff1fa6d5c6e1d9f99e7a6c6e7566d141e92ff7ec4. Native artifact15715564130 has SHA25622cbd46ee1f9a0974c76ec4b43b9085399095cb5b0e0ab2df4c006f60115136c. Root independently downloaded both, verified SHA256/CRC, all24+16 ELF/MAP/image members, exact summaries, four recovery statuses and native/canonical pair. Every ELF/image is unchanged from #1822/#258 within its build family. This supersedes pending-integration language in the earlier candidate notes; it does not close Task0032/0039 or release obligations.

The existing sole combined owner continues; no additional production worker, hardware experiment, flashing or downstream activation. Keep `releaseProof=false`, GCC7.3/LTO16, physical microsteps, existing safety/recovery margins and all task obligations.

## Important correction to the interpretation of the RX counterexample

**The RF2000 loss is a counterexample under the declared early-DOR event model, not a proven real-hardware loss path.** The data sheet distinguishes first-low detection from start-bit validation but does not bind DOR or FIFO/RXC transfer to a precise CPU cycle. A separately reviewed 32-case sensitivity matrix changes only supplied receiver event times and equality ordering on the unchanged model.

Completion612/616/620 with the early detector retains the old byte74 loss under both equality orders. With absolute completion616 and detector+32, the old phase0 case succeeds but phase32 still loses byte74. With detector+36 both old cases succeed. These detector offsets are hypotheses, not proved bounds of the silicon pipeline. All16 candidate cases retain96/96 bytes. The paired observed receive-latency improvement remains457 cycles in both phases under all three detector hypotheses.

This limits the inference from the loss result. Retain the CMP window for its concrete, owner-safe IRQ-response improvement; do not describe it as a silicon-verified overrun fix. It adds only4 AVR instructions after completed CMP work. The previously documented nonuniform E-age and primary-cadence tradeoffs remain.

[Primary timing review](pr-evidence-1821-1822/receiver-timing-research/usart-dor-timing-primary-review.md) · [32-case report](pr-evidence-1821-1822/receiver-timing-research/rx-timing-sensitivity-1817-1821.md) · [complete raw evidence](pr-evidence-1821-1822/receiver-timing-research/rx-timing-sensitivity-1817-1821.zip).

## Independent PWM research, not a replacement qualification field

A complete product-DAG calculation keeps the four relevant sample bits coherent across nested synchronization calls within one heaterClockSnapshot. It retains an initially set TOV3 and one later wrap. The old critical path could set Previous bits, store them, then incorrectly require them unset at the next call without an intervening writer. Actual branch/skip-edge costs additionally avoid charging every outcome as the longest one.

Conditional PWM-body maxima, excluding entry and post-RETI work:

| Board | Existing combined analysis | Coherent sample state and edge costs |
| --- | ---: | ---: |
| RF1000 | 1221 | 1098 |
| RF2000 | 1391 | 1221 |
| RF2000v2 | 1391 | 1221 |
| RF2000-X44 | 1300 | 1155 |

All four #1821 images were evaluated, with separately verified identity to #1822 and integration images. Independent RF2000 analysis checks98,494 product-edge attempts,84,581 states and2,418 contradictions using a set-of-bit-patterns transfer and backward DP. It also checks42,120 abstract bit operations. The two-call actual helper replay checks1,024 cases/8,192 byte transitions. A separate unrestricted bound establishes the one-wrap premise before refinement. Use the existing ENTRY10 charge in later composition;1221+10+33=1264 is only one isolated PWM carry-in plus RX prefix, not a complete1279-cycle UART proof.

[Research report](pr-evidence-1821-1822/pwm-state-research/pwm-sample-coherence-1821.md) · [Independent graph review](pr-evidence-1821-1822/pwm-state-research/pwm-sample-coherence-independent-review-1821-RF2000.json).

## Concrete continuation

1. Preserve the receiver-event uncertainty explicitly; derive a justified mapping from wire sampling to model events before claiming CPU-exact silicon loss. Do not select+36 merely because it makes the reference pass.
2. Transfer the reviewed PWM state/edge refinement into a small maintainable conditional diagnostic only after checking existing analyzer consumers and preserving unrestricted P0 fields. Avoid the temporary research capture mechanism as permanent architecture.
3. Extend the joint model with actual PWM/OVF/ADC/TX and real foreground completion. Keep sticky flags/coalescing, actual OCR writes, entry acknowledgments, shared prescaler phase and ADC timing; no ideal periodic replacement for a missed rearm.
4. Close independent arrivals, E/ECMP debt/service and mechanical lag, numerical domains and smallest sustainable physical grouping on the same final images. Finite replay maxima and green builds are not general admission or physical tolerance.

The actual nominal5000 fixture region averages about3916–3985 physical primary steps/s; no5000 sustainable-rate claim. Flash244030/250408/250412/246348 B, static SRAM5775/5739/5857/5754 B in RF1000/RF2000/v2/X44 order. Baseline deltas+8/+8/+6/+8 B Flash and0 B SRAM. All previously stated safety, resource, quality and downstream gates remain mandatory.
