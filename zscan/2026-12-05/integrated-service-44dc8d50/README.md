# Integrated Z-scan numerical and conditional stationary service evidence — 2026-12-05

## Resume checkpoint

- Task0032 owns ai-firmware-review. This is read-only qualification on the last fully green integration image selected at start, 44dc8d50902e4fa9a407a44ef7a8fd157806455e, not a change to firmware or approval to flash. Numerical fit decision A is unchanged. No measurement-point redistribution or hardware research was restarted.
- Done: byte-backed relocation-only numerical CFG comparison for all four linked boards; independent recalculation of bounded numerical own cycles; conditional stationary interrupt/ADC/UART arithmetic; exact-image generic stack diagnostics inspected.
- Open: rebind the actual stationary Timer1 path (including initial transition from direct motion and E state) to the current integration image; prove actual IRQ admission and COMPB chronological rearming through fit AND intervening foreground; bound reservation latency and reserve-to-consume latency across consecutive thermal passes, including display, DMS, serial host/EEPROM work; prove loss-free admissible host traffic separately from wire saturation, emergency reaction, and context-specific stack. Do not equate any current conditional number with whole-program qualification. Recheck latest green exact canonical/native/supplemental tuple before carrying bounds forward. At end of this checkpoint target had moved to 2d3b164321a34e41ec2d3a1ee325ec5fda55a82e (canonical #1920 and native #356 running, supplemental #876 successful).
- Next action: specialize linked Timer1 idle paths under actual scan ownership and prove the stationary entry transition; then either discharge the ADC inequalities below or produce a concrete counterexample before proposing a change. Coordinate any production change with Task0032. No branch merge or production writes in this evidence package.

## Pinned inputs and provenance

- Reference canonical #1878, 9c06479511cd13449fba4b359ba7808600c7a7cd: https://github.com/Nibbels/Repetier-Firmware/actions/runs/47385796668 ; artifact 15870990635, SHA256 673989044aa710b73d41ed7e8c2aed7aeb42e4cac2b91fb57f1aa2730adbe270.
- Integrated canonical #1916: https://github.com/Nibbels/Repetier-Firmware/actions/runs/47454472844 ; artifact 15904444277, SHA256 db0d6beb15298dba03227a9035e7d57a1fef13c9da163e17d0bd2f07dac0efc4. Native #352 https://github.com/Nibbels/Repetier-Firmware/actions/runs/47454472650 and supplemental #872 https://github.com/Nibbels/Repetier-Firmware/actions/runs/47454472573 also successful.
- Prior fit bound/loop contracts: tools/scan-beta-fit-bound.py and tools/planner-linked-window.py at the tested integration source; earlier numerical bound at 6964d83c3b29d8cde3d162e96fb970ac22b53113 under zscan/2026-12-04/optimizer-pr133/native-preflight.
- Prior conditional stationary IRQ model: 2cf67b9bca417f9c39b9f0fab0e992d4d03aeb53, zscan/2026-12-04/stationary-fit-service-9c1a9fda. Prior display/ADC/thermal measurements: 557ddc189f167dbdfaf66e8802850a93f44efb7b, zscan/2026-12-04/optimizer-pr133/sync-73423f51/post-fit-service. The earlier display witness is NOT a new measurement on 44dc8d50.

## Results: numerical code

The scripts verify archive SHA identity, application HEX records and bytes, and per-board ELF/HEX/disassembly hashes against the archived canonical summary/A73. Starting at ProbeTrace::beginFit, advanceFit and append they compare every reachable instruction, including direct callees, by a bijective PC graph. Reject mismatched edges, widths and opcodes, indirect control and flash access. Only direct transfer-address relocation and explicitly recognized complete pointer relocations to the same scanPressure symbol + byte offset are accepted. This proves structural equivalence of the numerical subtree under the corresponding valid state/address mapping, not caller equivalence or an independent proof of the mathematical algorithm.

All four boards: 2290 instructions per board (9160 total), 131 relocated CALL and 18 relocated JMP operands each. X44 additionally relocates the named SRAM object by one byte (130 LDS, 57 STS, 6 SUBI, 4 LDI). No other changed operands.

| Board | Mapped CFG digest SHA256 |
| --- | --- |
| RF1000 | b4f9ff339d9fb33f800daab3ca3b7eadab8234b95f58d28b80b9c0943f5dacfa |
| RF2000 | 4d8eaabf0a53c0eceab12d7af059844aacc3767df90d6d30cdf3bda3f986e809 |
| RF2000v2 | 2f3b5bc5efbdb8abcc5a5c05f67d5bc476bc2f2027e259b7ba3b34f2523810f7 |
| RF2000-X44 | 8e07dffff46a615b10089516a8a6ccea418db25ee15fc97cab88a43fb34a99ab |

Recomputed own-cycle ceilings: beginFit 33; advanceFit 373424 (23.339 ms at 16 MHz), identical all boards. SCC cut bounds: two advanceFit source loops, two regression loops, one loss loop (24 iterations), one consider copy loop (16); inherited finite-operand softfloat feedback contracts, exact linked feedback witness addresses. Compiler out-of-line branch is not counted as a separate iteration latch: reviewed loop header cut removes cycles. These bounds require valid sealed count 5..24 and the existing finite-operand contracts. They exclude caller, interrupts, peripherals and live state transitions. No new firmware execution test or CI run was launched.

## Conditional stationary-fit and ADC analysis

Use 16 MHz CPU; T0 COMPB equalities 4096 cycles apart, flag delay at most 64, so require return strictly before 4032 cycles from flag visibility. Current IRQ report's phase-restricted body peaks are 1341/1592/1592/1441 cycles, with the heater-frame/key-scan phase exclusion. Reuse 15 cycles conservative vector admission/return accounting and 5-cycle fit mask bound from the prior analysis. **The 729-cycle idle T1 body cap is an unproved premise on this exact image.** Need actual scan-in-progress, no direct or queued motion, correction/remainder absent, E compare disarmed, healthy no-fault path; steady T1 release separation >=3001 cycles, no unresolved earlier pending work. The exact IRQ report's generic T1 class including correctionService and correctionDeadline is too broad to discharge this premise. Do not transfer a generic path class or empty landmark class to the actual idle path.

Sufficient response check: R1 <= mask + max(lower-priority blocking, COMPB cost incl entry) + T1 cost incl entry < 3001. Rb <= mask + lower-priority blocking + COMPB cost incl entry + 3*(T1 body+15) <4032, where the three T1 jobs cover one carry-in and at most two releases. No extra interrupt sources, nonstationary path, lease expiry, nested E or earlier missed compare admitted. Require current image's phase/event-spacing premises as in its IRQ report. Full fit elapsed conditional fixed point includes carry-in T1, PWM base and event surcharge counts, T0 overflow, worst UART receive arrivals including carry allowance, at most 64 TX delivery/empty interrupts (no new TX publisher in fit). **This is a stationary slice budget, not the actual elapsed measured fit or the enclosing foreground proof.**

| Board | Conditional Rb cycles | Sufficient max idle T1 body cycles | Conditional fit elapsed ms |
| --- | ---: | ---: | ---: |
| RF1000 | 3714 | 834 | 51.0141875 |
| RF2000 | 3969 | 749 | 51.6950625 |
| RF2000v2 | 3969 | 749 | 51.6950625 |
| RF2000-X44 | 3809 | 803 | 51.5726875 |

ADC: source HAL.cpp uses 32 conversions per channel batch; channels 2/4/4/3. Warm ADC conversion including prescaler phase <=1792 CPU cycles. If every COMPB completes before next equality, no lost compares and healthy continuously running ADC, the second subsequent compare's check follows preceding restart by at least 2*4096-4096=4096 cycles. Thus one conversion is processed per <=2 compares. Per-channel publication gap G <=2*4096*32*channels+4096. Age of latest published batch-start timestamp at reservation A <=2*4096*32*(channels+1)+4096. Temperature tick every 391 compares => P=1601536 cycles (100.096 ms). A sufficient distinct-publication condition between consecutive reservations, in worst adversarial phases, is previous reservation lateness D <= P-G-1 cycles relative to its nominal compare equality (not relative to delayed tick consumption); next reservation cannot be early. Ensure previous reservation consumed/released, healthy no rail, intact Timer3 timestamp and fresh valid record. Separate consumption budget: C <= 6250*256-A-256 cycles, including one Timer3 tick quantization margin. Neither inequality alone proves grant renewal: also require actual previous grant/lease state, 4-tick guard, watchdog progress, wrap/clock continuity and foreground latency. A conservative sufficient condition is not a necessary threshold or observed failure.

| Board | Per-channel publication gap ms | Prior reservation lateness max ms | Reserve-to-consume allowance ms |
| --- | ---: | ---: | ---: |
| RF1000 | 33.024 | 67.0719375 | 50.576 |
| RF2000 | 65.792 | 34.3039375 | 17.808 |
| RF2000v2 | 65.792 | 34.3039375 | 17.808 |
| RF2000-X44 | 49.408 | 50.6879375 | 34.192 |

The 51.695 ms conditional fit bound exceeds the 34.304 ms sufficient prior-reservation lateness on the 4-channel boards even before caller and UI composition. Therefore the general fresh-sample claim is not closed. It does NOT prove that this long fit or stale reservation actually occurs.

UART: 250000 baud 8N1 -> 640 cycles per byte. RX ring has 127 usable bytes, empty ring fills in 5.08 ms at continuous line rate (not counting hardware staging). The above elapsed bound permits 1295 arriving bytes incl carry on RF2000/v2, not a loss-free traffic envelope. Need an admitted host burst bound <= remaining RX slots per no-drain interval, plus hardware staging/IRQ service proof and protocol ownership. Do not infer a real overrun merely from an upper duration bound, and do not assume periodic foreground service of the ring inside the numerical subtree. New M112 transport changes are outside this image.

## Exact-image stack diagnostic

Read from this exact canonical A73 report. Not a new context-specific stack proof and not hardware measurements.

| Board | Static free B | Conditional foreground diagnostic B | Interrupt B | Conditional remaining B |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 2159 | 1648 | 129 | 382 |
| RF2000 | 2191 | 1551 | 129 | 511 |
| RF2000v2 | 2073 | 1551 | 129 | 393 |
| RF2000-X44 | 2175 | 1533 | 129 | 513 |

## Reproduce / retain raw results

Use the two original pinned canonical ZIP files, with the SHA256 checks above. Python 3 and networkx required. Run in this order (arguments are input files followed by output file):
- fit_link_equivalence.py reference.zip integrated.zip fit-link-equivalence.json
- fit_cycle_bound.py integrated.zip fit-cycle-bound.json
- conditional_service.py integrated.zip fit-cycle-bound.json conditional-service.json

The complete unabridged results are stored as results.tar.xz.b64 (plain base64; decode then extract tar.xz). The decoded archive SHA256 is f030d588fabc977049413602147ea017d7d3f1317658a3379b4b8f2aee1cd582. All three archived scripts and the compressed results text were verified by Git blob SHA against locally tested bytes. JSON SHA256:
- fit-link-equivalence.json 6b84242bcfabcc442e49b1d5bf681412044863954d60e63e5f1047b4ca6888c1
- fit-cycle-bound.json 42d3ea849ecd84830a0721205a613ecd05126fac05fa4332087954920d8b00d9
- conditional-service.json 4730e4600cacc55b91f87bebc573fa8e2a142bdf00e1e00bf95a87f4c9578f0f

releaseProof: false. Hardware acceptance remains explicitly deferred. No production modification; documentation PR #135 remains separate.
