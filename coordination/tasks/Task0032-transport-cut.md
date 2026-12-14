# Task0032 — bounded transport loss-to-cut continuation

## PR #280 paired loss observation

[The RF2000v2 powered replay](Task0032-mesh-transport.md#fehlerreaktion-auf-dem-rf2000v2) now stops between EEPROM transactions. Sticky FE to terminal fell from 145,184 to 2,191 cycles. Hotend 0 reached LOW after another 230 cycles. The overcredit response increased from 3,314 to 3,618 cycles. In both tests the observation continues through the next Timer1 return. Per-phase bounds, other live bus traffic and physical validation remain open.

## PR #279 paired loss observation

[RF2000v2 schedules, bus phases and timing](Task0032-lcd-service.md#fehlerreaktion-auf-dem-rf2000v2) compare #278 and #279. Overcredit loss to terminal fell from 21,143 to 3,314 cycles. Powered FE to terminal rose from 138,244 to 145,184 cycles. Hotend 0 reached LOW 230 cycles later in both traces. The first mesh service return after the flag was between EEPROM readiness probes at +2,042 cycles on #279. The first later M112 preview was 75 cycles before STOP completed. Verify the return boundary, terminal ownership and already submitted offset before any change. These observations give no universal timing bound.

## PR #278 paired loss observation

[Four retained RF2000v2 schedules and timing breakdown](Task0032-rx-service.md#fehlerreaktion-und-lcd) compare #277 and #278. At overcredit the second ACK shifts the first ring loss into the last LCD byte wait. The observed loss-to-terminal time increases from 95 to 21,143 cycles. No additional RX tail was committed after loss. The separate powered FE path took 138,474 cycles through Hotend 0 LOW. Both paths remain bounded observations only.

## Accepted CU062 and CU070 comparisons on RF2000v2

[Separate R05 and R03 replays](Task0032-cu070-closeout.md) used the same two observer files on the actual images of both test merges and Main pushes. Each pair reproduced its observations including post-terminal retirement.

[Separate observer source 10c18f3f](https://github.com/Nibbels/Repetier-Firmware/commit/10c18f3f8038e35f4018f61921bc87c60920c323) applies the two files from [#276](https://github.com/Nibbels/Repetier-Firmware/pull/276) to 91a0961b. Patch SHA-256 `cf1449e80ac7dff3bdb504a105e8dde7dc6463267e8517b632371c1087aee1df`. The observer checks the linked branch for the six terminal causes, the store of Transport in byte five of the six-byte PrintJob, the prior Settings comparison, the movement lock and the absence of the old latch. See [tested revisions and archives](Task0032-cu062-stack.md).

| Main | Case | RX flag | Terminal | Δ | Hotend 0 Low | I restored | OCIE1A clear | T1 return | Rising X / E0 before terminal |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [8d8683e7](https://github.com/Nibbels/Repetier-Firmware/commit/8d8683e7e962cebcfc627b4ab8adea984144ff2e) | Ring überfüllt | 1947552 | 1961691 | 14139 | bereits Low | 1962408 | 1963232 | 1963297 | 3 / 5 |
| [8d8683e7](https://github.com/Nibbels/Repetier-Firmware/commit/8d8683e7e962cebcfc627b4ab8adea984144ff2e) | FE unter Heizlast | 1712880 | 1851126 | 138246 | 1851356 | 1851855 | 1851939 | 1852004 | 34 / 47 |
| [f1895773](https://github.com/Nibbels/Repetier-Firmware/commit/f1895773b9d61255afc4535dc4945d5165905d59) | Ring überfüllt | 1947552 | 1961691 | 14139 | bereits Low | 1962408 | 1963232 | 1963297 | 3 / 5 |
| [f1895773](https://github.com/Nibbels/Repetier-Firmware/commit/f1895773b9d61255afc4535dc4945d5165905d59) | FE unter Heizlast | 1712880 | 1851126 | 138246 | 1851356 | 1851855 | 1851939 | 1852004 | 34 / 47 |
| [53204221](https://github.com/Nibbels/Repetier-Firmware/commit/53204221f047af16338098559c0cd809fd2bece2) | Ring überfüllt | 1947552 | 1961691 | 14139 | bereits Low | 1962408 | 1963232 | 1963297 | 3 / 5 |
| [53204221](https://github.com/Nibbels/Repetier-Firmware/commit/53204221f047af16338098559c0cd809fd2bece2) | FE unter Heizlast | 1712880 | 1851126 | 138246 | 1851356 | 1851855 | 1851939 | 1852004 | 34 / 47 |
| [33548cc5](https://github.com/Nibbels/Repetier-Firmware/commit/33548cc5aaf08be3882e8217510e077a3ce61707) | Ring überfüllt | 1947552 | 1961691 | 14139 | bereits Low | 1962408 | 1963232 | 1963297 | 3 / 5 |
| [33548cc5](https://github.com/Nibbels/Repetier-Firmware/commit/33548cc5aaf08be3882e8217510e077a3ce61707) | FE unter Heizlast | 1712880 | 1851126 | 138246 | 1851356 | 1851855 | 1851939 | 1852004 | 34 / 47 |

Cycles at 16 MHz. The full admission prefix matched each original replay. Each test merge agreed with its Main push. After the terminal store no further STEP edges appeared through the observed Timer1 return. Each schedule rejected 20 model, 17 observer and 8 timer mutations. The powered case also rejected 15 lease mutations. Against the previous baseline the two flag-to-terminal intervals changed from 18127 and 145370 to 14139 and 138246 cycles with CU062. Terminal to heater Low changed from 228 to 230 cycles. The TIMSK0 and TIMSK3 assumptions below still apply. The finite schedules give no general latency bound.

## CU062 baseline with X45 on 13 December 2026

0032 ran the unchanged [two-file observer](https://github.com/Nibbels/Repetier-Firmware/commit/91a0961bcac8a32b1210d21d9665769ae79f497a) against the original Canonical archives in the [integration record](Task0032-cu057-x45.md). Each case ran in a separate process. The admission prefix matched the archived replay byte for byte. The synchronized PR274 and Main274 measurements agree.

| Tested commit | Case | Sticky flag | Terminal | Hotend 0 Low | I restored | OCIE1A clear | T1 return | Rising X / E0 before terminal |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| [87ed4c4d](https://github.com/Nibbels/Repetier-Firmware/commit/87ed4c4d3e32201f1f6f76f0e1105916d403bb04) | Ring overcredit | 1944428 | 1965772 | Already low | 1966490 | 1967306 | 1967371 | 5 / 7 |
| [87ed4c4d](https://github.com/Nibbels/Repetier-Firmware/commit/87ed4c4d3e32201f1f6f76f0e1105916d403bb04) | Powered FE | 1712868 | 1858230 | 1858458 | 1858960 | 1860067 | 1860132 | 36 / 50 |
| [1b272ba1](https://github.com/Nibbels/Repetier-Firmware/commit/1b272ba1bdf786ce62d47cdfbaac97ddd0170a89) | Ring overcredit | 1944352 | 1962479 | Already low | 1963197 | 1963280 | 1963345 | 4 / 6 |
| [1b272ba1](https://github.com/Nibbels/Repetier-Firmware/commit/1b272ba1bdf786ce62d47cdfbaac97ddd0170a89) | Powered FE | 1712868 | 1858238 | 1858466 | 1858968 | 1860003 | 1860068 | 36 / 50 |
| [a94360eb](https://github.com/Nibbels/Repetier-Firmware/commit/a94360eb8dba6958116c4516c1cb53ec85e8d73e) | Ring overcredit | 1944352 | 1962479 | Already low | 1963197 | 1963280 | 1963345 | 4 / 6 |
| [a94360eb](https://github.com/Nibbels/Repetier-Firmware/commit/a94360eb8dba6958116c4516c1cb53ec85e8d73e) | Powered FE | 1712868 | 1858238 | 1858466 | 1858968 | 1860003 | 1860068 | 36 / 50 |

All values are cycles at 16 MHz except the edge counts. Both Main274 traces had zero further STEP transitions after the terminal store through the observed Timer1 return. Each rejected 20 model, 15 oracle and 8 timer mutations. The powered case also rejected 15 lease-release mutations. The TIMSK0 and TIMSK3 extensions and limits below still apply. These are finite linked observations. The CU062 comparison above rechecks the terminal, motion and layout assumptions on the new images.

## RF2000v2 before the CU062 migration — 13 December 2026

[Replay source 91a0961b](https://github.com/Nibbels/Repetier-Firmware/commit/91a0961bcac8a32b1210d21d9665769ae79f497a) is a separate two-file test checkpoint based on bbf6d699. It adds no production or workflow change. Both original cases were replayed from [PR269 and Main inputs](Task0032-0044-integration.md#g1-main-acceptance-and-compact-geometry-merge--13-december-2026) with RF2000v2 ELF SHA-256 `9626a42358a2f602ca5a1708ffec9f213531b4a8dc1ff073f88d6d89b570f1f4`. The two runs on each image agree on the original admission bytes, instruction trace, protected stores and return through Timer1 for the corresponding case.

| Case at 16 MHz | Sticky RX flag | Transport terminal | Hotend 0 pin low | Saved I restored | OCIE1A cleared | Timer1 return |
|---|---:|---:|---:|---:|---:|---:|
| Ring overcredit, zero duty | 1944428 | 1965772 | Already low | 1966490 | 1967306 | 1967371 |
| Sticky FE during external EEPROM transaction, hotend 0 high | 1712868 | 1858230 | 1858458 | 1858960 | 1860067 | 1860132 |

The distinction between detection and takeover matters. In the first interval the linked GPIO trace contains **5 X and 7 E0 rising edges** after the sticky flag and before the terminal store. In the powered case it contains **36 X and 50 E0 rising edges** with matching falls. No further STEP transition occurred between the terminal store and the observed Timer1 return in either run. The cut clears E pending/lead of 25/95 and 0/99 respectively, empties queues of 1 and 2, and preserves the motor-enable pin states. Direct was inactive.

In the powered case the wire fault completed at 1712616. The external EEPROM readback completed at 1837691, before the foreground took ownership. The linked code disabled the Timer3 lease at 1858441, zeroed duty at 1858452 and cleared the pin via `CBI` at `0x27e86`. The time from sticky flag to pin low was 145590 cycles (9.099375 ms), of which 228 cycles (14.25 µs) followed the terminal store. The later protected return at `0x11d08` took 146092 cycles from the sticky flag in this case and 22062 in the zero-duty case. These are two observations from conditional warm states. They establish no worst-case latency, hardware behavior or general safety sign-off.

**After I restore.** The controlled continuation follows vectors 22/23/25/25/17 and 22/17 respectively, including 12 and 417 foreground boundaries. In both traces the first scheduled Timer1 service actually cleared OCIE1A at `0x2879c`. The observer checks stores and boundaries through that interrupt's return. It does not assume an earlier mask or follow subsequent interrupts. Neither trace permits inferring what happens to an active Direct move, a mechanical retreat, another board or a simultaneous Thermal fault.

**Reproduction.** Use the two test files together. The launcher `tests/task0032-transport-cut.py` takes the original trusted Canonical ZIP, independently checked SHA-256 and tested merge via `--archive`, `--sha256` and `--tested-sha`. Run each `--case` (`overcredit` or `powered`) in an isolated process with a fresh `--out` directory. It loads the authenticated source pack, checks all 148 files before and after, and runs the existing stimulus and ELF. The original admission serializer reproduced 43481 bytes (SHA-256 `44ec071c237992bab89d5ecbc8424a86fb9bb410877383a92e074056faf4d3b7`) and 15631 bytes (`32651f065b36e7b5855f44f2913ede79acc94f8aeaf8118ec7274c5e1179fd0f`). A JSON tuple/list representation difference was normalized for structural comparison. Exact serialized bytes remain required.

**Model limits.** The original guard rejected real foreground TIMSK0 clears. The powered fixture additionally rejected the real TIMSK3 disable because it models lease grants. This diagnostic permits only two authenticated TIMSK0 clears and, in the powered case, the first authenticated unexpired TIMSK3 transition from 2 to 0. After the verified terminal discard the successful-print debt equation no longer applies. The continuation uses the same foreground and IRQ dispatchers under terminal invariants, with unchanged input, CPU and clock. No blanket MMIO permission. Each case rejected 20 invalid TIMSK0 contexts, 15 cut-state mutations and eight Timer1 mutations. The powered case rejected another 15 invalid release contexts. Incorrect archive digest, wrong tested commit, disabled assertions and a reused output path all failed closed in launcher tests.

**Next.** Preserve these traces and migrate the observer's `blockAll`, terminal-byte, symbol and layout bindings with [CU062](../cleanup/CU-062-window.md). Check the loss-to-takeover interval separately from the GPIO shutdown and later cleanup. A changed layout requires fresh source and linked review before interpreting a rejection as a behavioral regression.

## Earlier result — 2026-12-12

The missing protected suffix has now executed on two explicitly identified RF2000v2 reference images. These are isolated diagnostic runs using a narrow authenticated MMIO-model extension, not a firmware repair or a new general safety deadline. The original canonical Overcredit admission report remains byte-identical on each image. Exact Main `4f169e38` qualification is now complete. Its actual Canonical RF2000v2 ELF is byte-identical to the accepted 0b9 ELF, with the same production/model sources; [fresh Main acceptance and separate image comparison](Task0043-main-integration.md). The timed candidate run below remains **0b9**, not a relabelled or newly executed Main run.

| Actual image | Sticky RX loss | Transport terminal | Protected cut complete | Loss → terminal | Terminal → cut | Loss → cut at 16 MHz |
|---|---:|---:|---:|---:|---:|---:|
| Main `7b7110fd` | 1954426 | 2006659 | 2007299 | 52233 cycles | 640 cycles / 40 µs | 52873 cycles / 3.3045625 ms |
| Task0043 PR merge `0b9b059b` | 1954184 | 1957879 | 1958603 | 3695 cycles | 724 cycles / 45.25 µs | 4419 cycles / 0.2761875 ms |

The observed intervals are phase-sensitive frozen cases. The shorter 0b9 admission interval is not a general speedup or a proven worst-case bound. Its protected suffix is 84 cycles longer in this case and executes the three new SenseOffset observation-revocation calls. No attribution of that entire delta to one source change is required for the result.

## Exact boundary and state

The endpoint is the first actual instruction boundary after the original protected `Printer::stopForForegroundFault(false)` transaction restores its saved I state. All three authenticated calls have returned in order: `revokeHeaterOutputsLocked`, `stopTerminalMotionLocked`, `discardTerminalMotionLocked`. The observer verifies real linked instructions, caller/return stacks, saved SREG, register and stack state, uninterrupted I-clear ownership and actual state stores. It does not stop midway through a multi-byte store callback.

On 7b the restoring instruction is `0x10694` and the endpoint `0x10696`. On 0b9 they are independently derived as `0x24b1c` / `0x24b1e`; the latter image has its own 52-byte PrintPause layout rather than the old 53-byte layout. Old addresses and runtime verdicts are not transferred.

| Actual state | 7b terminal → cut | 0b9 terminal → cut |
|---|---|---|
| E pending / lead | 24 / 99 → 0 / 0 | 23 / 92 → 0 / 0 |
| Active queue slots | 1 → 0, active pointer cleared | 1 → 0, active pointer cleared |
| E inhibit | 0 → SafetyLock + Emergency (18) | 0 → SafetyLock + Emergency (18) |
| TIMSK0 | 7 → 5; OCIE0A cleared, other bits retained | 7 → 5; same contract |
| Heater duty, pins and leases | Zero; real revoke/Low stores observed | Zero; real revoke/Low stores observed |
| Direct / pause / idle | Direct Idle, pause/idle cancelled | Same bounded endpoint checks |
| Motor enables | Actual original bits preserved | Actual original bits preserved |
| TIMSK1 | Remains 2, permitted until its next terminal-guarded ISR | Remains 2 under the same contract |
| STEP | All observed pins Low; no post-terminal edge before endpoint | Same bounded result |

Heaters and Direct were already inactive in both frozen fixtures. This therefore demonstrates real queue/E cancellation and execution of heater-revoke instructions, **not an active heater High→Low or active Direct cancellation witness**. SenseOffset evidence was already invalid in the candidate fixture; the actual new revocation calls are observed, not a separate active-learning-to-invalid proof. On 7b, the retained loss-to-terminal interval contains 13 X and 18 E0 pulses; it is not treated as motion-free.

## Why a declared model extension was necessary

The first strict observing-only 7b continuation stopped at cycle 2006725, PC `0x33c10`: the original `WarmPeripherals.write` permits normal foreground MMIO but rejects the authentic foreground TIMSK0 clear. This is a simulator ownership limit, not evidence that the actual firmware failed to clear E. The failed strict run remains retained. One earlier observer initialization assertion failed before any timed replay instruction because the existing engine shallow-copies its Image; only that Python identity assumption was corrected.

A separate subclass then permits only the two actual OCIE0A-clear stores after the independently verified Transport admission. It requires the exact linked LDS/ANDI/STS sequence, authentic SafetyLock then Emergency call chains, foreground ownership with no active ISR, I clear, terminal value 3, sticky loss 1, preserved non-E mask bits, no pending masked-start alternative and already-cleared E debt/drain. It applies the existing TIMSK0 semantics: advance to the same current cycle, write the mask, append existing timer-write bookkeeping. It does not impersonate an ISR/foreground owner, change CPU registers, input stimuli or time, or alter timer flags/counter/OCR/events.

The candidate port uses its own original source bundle, DWARF, caller/return addresses, admission reference and timer-store site `0x348a2`. No further model relaxation was necessary. The 7b sources/results remain byte-intact. A separate read-only review of the candidate port accepted its own DWARF/callsite bindings, actual three SenseOffset revocations and 724-cycle boundary; it performed no additional timed run. Twenty invalid model contexts reject on both versions. Fourteen invalid cut-state predicates reject for 7b and fifteen for 0b9, the extra one covering forbidden SenseOffset counting at the endpoint. These are focused oracle controls, not additional linked firmware executions.

## Inputs and compact reproducibility records

- 7b actual ELF SHA256 `ea1649aa0dca123d8500a0586c02b950e0e84a6e23cca6ef038ff609e4c77b18`; 145 archived source pins match before/after. Admission projection: 57084 B, SHA256 `eab4fa496f6bcfd96f1f6bdea147828293606a660d271c47bf5976f37cafe75a`. Full result: 142510 B, SHA256 `606e751443959816989a21f23a34f662c22250d583cd8f40138e9739db933e99`.
- 0b9 actual ELF SHA256 `b215e160fccdf59cebc7ad253442481011ca7bcd8a3b95d6102562431bb9b3b4`; 146 source pins match before/after. Admission projection: 42113 B, SHA256 `f744c853517f9dd6933c7c32c5474dd653843d5b99b4f433a6ea410b484eb976`. Full result: 134619 B, SHA256 `73fc9c92c4cc2b85acbb66dfe022d9e7b1dfff8f286c0f46b496682306ca1606`.
- 7b had one strict timed continuation and one separately labelled model-extended continuation. Candidate 0b9 had exactly one separately labelled timed continuation. No favourable input/phase selection or old baseline rerun.
- Original source/image inputs remain in the already verified retained [7b canonical reference](Task0032-cu070-selective-integration.md) and [0b9 Canonical #2824 reference](Task0043-main-integration.md). Raw diagnostics are outside Git. The new user checkpoint `transport-cut-7b7110fd-RF2000v2-handoff.zip` retains both scripts, the strict failure, labelled result, unchanged admission projections and setup-failure record: 97068 B, SHA256 `982cc7e7bc876d7dcb4e9c555ecc6d663ef4cbe14452b0f7ec0de30deac166b9`, 20 members. This is a diagnostic handoff, not a hosted CI artifact or new Main gate. The separately saved candidate checkpoint is `transport-cut-0b9-RF2000v2-handoff.zip`, 63578 B, SHA256 `3279e9825052c680cfaf151bc9645e4825d773681a5d7560d1437907b88f07dc`, 16 members; it retains its own scripts, linked/layout preflights, admission reference and fresh result without claiming Main equivalence.

## Scope of the 12 December examples

The two earlier examples did not exercise an active heater or service after I restore. The 13 December measurements above narrow these gaps for two schedules. General arrival bounds, other phases, Direct, retreat, other heater channels, continued non-rearming and a justified response requirement remain open. Preserve holding torque and deferred Timer1 masking.
