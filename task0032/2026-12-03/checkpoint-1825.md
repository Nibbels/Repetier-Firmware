# Task0032 continuation after exact integration qualification

## Current authority and exact result

Integration `ai-firmware-review` is at **75b8538e3a94385f75a7a55375e0eec4e54f1fd5** following the normal merge of [PR #129](https://github.com/Nibbels/Repetier-Firmware/pull/129). Its parents are the inspected baseline `f132031fb7721a3e4e367095e3a0248ebffcb981` and documentation head `49ef4ca40ddc519969908e1ed5a518d45e8cbfff`. The integration tree equals that final documentation head. Code/model revision `9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22` is unchanged by the later task-documentation commit. All three exact integration-push workflows are green:

| Workflow | Run | Result |
| --- | --- | --- |
| Canonical #1825 | [47098355998](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098355998) | Success |
| Native/CMake/pair #261 | [47098356182](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098356182) | Success |
| Supplemental #781 | [47098356029](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098356029) | Success |

Canonical artifact `15715439480` has SHA256 `5190490c51d225e755c59d1ff1fa6d5c6e1d9f99e7a6c6e7566d141e92ff7ec4`. Native artifact `15715564130` has SHA256 `22cbd46ee1f9a0974c76ec4b43b9085399095cb5b0e0ab2df4c006f60115136c`. Root independently downloaded both, verified SHA256/CRC, all 24 + 16 ELF/MAP/image members, exact summaries, four recovery statuses and the exact native/canonical pair. Every ELF/image is unchanged from #1822/#258 within its build family. This supersedes pending-integration language in earlier candidate notes; it does not close Task0032/0039 or release obligations.

The existing sole combined owner continues; no additional production worker, hardware experiment, flashing or downstream activation. Keep `releaseProof=false`, the pinned compiler/LTO configuration, physical microsteps, existing safety/recovery margins and all task obligations.

## Model corrections and narrowly scoped firmware change

The Timer0 normal-mode compare flag is modeled one prescaled timer tick after equality. With the declared /64 prescaler this is 64 CPU cycles. OCR/write-one-to-clear transactions still have to complete before equality, not merely before the later flag. Timer1 CTC does not receive another extra tick. Top-level RETI resumes one declared ideal foreground instruction; that cycle is outside ISR body/wall cost. The dedicated Timer0 helper was independently checked over 4,161,536 counter/offset/phase combinations. The corrected chronology changes phases and nesting; the earlier chronology was not uniformly conservative.

USART RX now executes the actual linked handler on the same simulated CPU, SRAM and event clock as Timer1/E. The two-byte receive FIFO, a completed character held in the shift register, status/payload pairing, the actual UDR read and software-ring publication are explicit. Both orders of simultaneous FIFO-read and receiver events are covered. Register, stack, timer and movement assertions remain enabled. This is still a declared receiver-event model, not an analog wire/silicon-pipeline validation.

The production change is only `sei; nop; nop; cli` after completed CMP work when more primary slots remain. The Z step is low and applied position/clock are published; Timer1 is self-masked and temporary TOP 61000 is committed. The review found no half-published TCNT/OCR/E state at this point. The subsequent compare computation observes elapsed time and rereads relevant state. The window can service up to two sequential lower handlers without adding a nesting level. Existing terminal foreground cleanup is still required; no immediate global XYZ-stop claim follows from this window.

The PWM deadline-origin cleanup is numerically equivalent to the prior constraint: 4031 body/work cycles after visible OCF and `64 + work <= 4095` express the same limit. It does not expose a newly unsafe 64-cycle gap. Initial stale OCF on enable remains a separate premise, and analyzer composition retains ENTRY = 10.

## Important correction to the interpretation of the RX counterexample

**The RF2000 loss is a counterexample under the declared early-DOR event model, not a proven real-hardware loss path.** The data sheet distinguishes first-low detection from start-bit validation but does not bind DOR or FIFO/RXC transfer to a precise CPU cycle. A separately reviewed 32-case sensitivity matrix changes only supplied receiver event times and equality ordering on the unchanged model.

Completion at 612/616/620 cycles with the early detector retains the old byte-74 loss under both equality orders. With absolute completion at 616 and detector +32, the old phase-0 case succeeds but phase 32 still loses byte 74. With detector +36 both old cases succeed. These detector offsets are hypotheses, not proved bounds of the silicon pipeline. All 16 candidate cases retain 96/96 bytes. The paired observed receive-latency improvement remains 457 cycles in both phases under all three detector hypotheses.

This limits the inference from the loss result. Retain the CMP window for its concrete, owner-safe IRQ-response improvement; do not describe it as a silicon-verified overrun fix. Do not select +36 merely because it makes the reference pass. The previously documented nonuniform E-age and primary-cadence tradeoffs remain.

[Primary timing review](pr-evidence-1821-1822/receiver-timing-research/usart-dor-timing-primary-review.md) · [32-case report](pr-evidence-1821-1822/receiver-timing-research/rx-timing-sensitivity-1817-1821.md) · [Complete raw evidence](pr-evidence-1821-1822/receiver-timing-research/rx-timing-sensitivity-1817-1821.zip).

## Measured effects in the declared finite fixtures

The following maxima compare the original receiver schedule on #1817 against the candidate images, which are byte-identical through #1821/#1822/#1825 within the canonical build family. All values are CPU cycles except debt and stack. They are finite-fixture measurements, not universal bounds.

| Board | RX completion to UDR | E compare response | Maximum E debt | Peak replay stack |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 1231 -> 658 | 794 -> 524 | 25 -> 25 | 103 -> 103 |
| RF2000 | 1338 -> 881 | 829 -> 442 | 28 -> 28 | 101 -> 101 |
| RF2000v2 | 1228 -> 675 | 879 -> 448 | 38 -> 38 | 106 -> 101 |
| RF2000-X44 | 1216 -> 663 | 779 -> 442 | 25 -> 25 | 109 -> 109 |

Maximum delivered E age is not uniformly better: 63476 -> 64906, 73832 -> 73510, 112554 -> 112749, and 63642 -> 64823 in the same board order. Mechanical tolerances and a global stack bound remain open. The actual nominal-5000 fixture region averages about 3916-3985 physical primary steps/s; this is not a sustainable-5000-rate result.

Flash is 244030/250408/250412/246348 B and static SRAM is 5775/5739/5857/5754 B in RF1000/RF2000/v2/X44 order. Baseline deltas are +8/+8/+6/+8 B Flash and 0 B SRAM. Both existing 256-byte reserves remain required. The conditional Timer3 snapshot refinement is an analytical tightening, not a runtime improvement; unrestricted P0 fields and release gating remain unchanged.

## Independent PWM research, not a replacement qualification field

A complete product-DAG calculation keeps the four relevant sample bits coherent across nested synchronization calls within one `heaterClockSnapshot`. It retains an initially set TOV3 and one later wrap. The old critical path could set Previous bits, store them, then incorrectly require them unset at the next call without an intervening writer. Actual branch/skip-edge costs additionally avoid charging every outcome as the longest one.

Conditional PWM-body maxima, excluding entry and post-RETI work:

| Board | Existing combined analysis | Coherent sample state and edge costs |
| --- | ---: | ---: |
| RF1000 | 1221 | 1098 |
| RF2000 | 1391 | 1221 |
| RF2000v2 | 1391 | 1221 |
| RF2000-X44 | 1300 | 1155 |

All four #1821 images were evaluated, with separately verified identity to #1822 and integration images. Independent RF2000 analysis checks 98,494 product-edge attempts, 84,581 states and 2,418 contradictions using a set-of-bit-patterns transfer and backward DP. It also checks 42,120 abstract bit operations. The two-call actual helper replay checks 1,024 cases / 8,192 byte transitions. A separate unrestricted bound establishes the one-wrap premise before refinement. Use the existing ENTRY = 10 charge in later composition; `1221 + 10 + 33 = 1264` is only one isolated PWM carry-in plus RX prefix, not a complete 1279-cycle UART proof.

[Research report](pr-evidence-1821-1822/pwm-state-research/pwm-sample-coherence-1821.md) · [Independent graph review](pr-evidence-1821-1822/pwm-state-research/pwm-sample-coherence-independent-review-1821-RF2000.json).

## Retention and independent final integration comparison

One-shot archive workflow [#32 / 47101555289](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47101555289) succeeded and created archive commit `1198ec953adf6b727069a74c35d11fe4f2767e85`. The retained [integration manifest](push-evidence-1825/manifest.json) pins the original artifact hashes, selected ZIPs and every selected member. Root matched all 819 canonical and 110 native selected-member hashes to the original downloads. The final archive-only commit retains the verification reports and removes the one-shot trigger; it does not change the qualified integration tree.

An independent comparator checked all 24 hosted `nestedRxCases` and 12 `rxControlCases` as complete objects, without omitted fields or tolerances. It also checked all four canonical ELFs, 16 application/EEPROM/bootloader images and four recovery payloads byte for byte between #1822 and #1825. All match. Across the 24 movement cases there are 2304 offered frames, 2304 UDR reads, 2304 software bytes and zero modeled loss; the intentional-overrun controls retain their expected loss behavior.

The comparator passes both with original CI ZIPs and in an isolated retained-archive run containing only two manifests, two selected ZIPs and the script. It verifies all 1638 canonical member hashes and exact member sets in the latter mode, so it remains usable after original CI artifacts expire. The 32 receiver-timing sensitivity cases are separate research and are not silently included in these hosted case counts.

- [Root integration-artifact verification](push-evidence-1825/root-artifact-verification-1825.json).
- [Root raw-research retention verification](push-evidence-1825/root-research-retention-verification.json): 13 retained files match the pinned local bytes, including all ten sensitivity ZIP members, the primary review and two independent PWM review files.
- [Portable comparison script](push-evidence-1825/rx-hosted-1825-vs-1822.py), [original-input result](push-evidence-1825/rx-hosted-1825-vs-1822.json), and [retained-input result](push-evidence-1825/rx-hosted-1825-vs-1822.selected.json).

## Concrete continuation

1. Preserve receiver-event uncertainty explicitly. Prefer a proof based on independently bounded completed-character arrivals and per-byte response that ensures FIFO capacity is available before a third completed character needs it. Include initial occupancy/carry-in, actual slot-release timing and the required bounds of the wire-to-event mapping. Such a proof would avoid relying on completed-shift buffering or an exact DOR-start detector cycle. The current finite candidate traces do not require completed-shift waiting, but this is not yet a proof for all arrivals or workloads. An early-model failure alone does not establish hardware loss.
2. Transfer the reviewed PWM state/edge refinement into a small maintainable conditional diagnostic only after checking existing analyzer consumers and preserving unrestricted P0 fields. Avoid the temporary research capture mechanism as permanent architecture.
3. Extend the joint model with actual PWM/OVF/ADC/TX and real foreground completion. Keep sticky flags/coalescing, actual OCR writes, entry acknowledgments, shared prescaler phase and ADC timing; no ideal periodic replacement for a missed rearm. Resolve the receiver-event mapping where a claim still depends on it.
4. Close independent arrivals, E/ECMP debt/service and mechanical lag, numerical domains and smallest sustainable physical grouping on the same final images. Finite replay maxima and green builds are not general admission or physical tolerance.

All previously stated safety, resource, quality and downstream gates remain mandatory. Task0032 and Task0039 remain open.
