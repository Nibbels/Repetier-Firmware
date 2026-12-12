# Task0032 — CU070 composition and surrounding corrections

## Current checkpoint — 12 December 2026

**Combined Main `5ce2dcd4bb47d3b40bd28add8c94e05725445b3d` is qualified within the existing development gates.** [Canonical #2817](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48916200425), [Native #1253](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48916201329) and [Supplemental #1773](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48916200447) completed SUCCESS/Attempt1. The actual final archives, source/image/CMake/recovery bindings and independently rerun final-archive pair passed. The preceding identical-target repair at `769412d1fc192bc628e712fe0a978bb6aa86c4bd` had completed its own exact qualification before this functional push. This is authorized development work, not a release or hardware approval.

The owner asks 0032 to continue around the separately active Task0044 planner rewrite. This composition integrates the qualified incoming cleanup work and two narrow surrounding corrections. It preserves the thermal repair and leaves `MotionPlanner.cpp` and `StepExecutor.cpp` byte-identical to the preceding Main. Existing source-bound measurements are re-established on the new images, not silently carried forward.

## Selected inputs and review

| Input | Exact source and existing qualification | Composition decision |
|---|---|---|
| Safety repair | Main `769412d1fc192bc628e712fe0a978bb6aa86c4bd`; [thermal supervision record](Task0032-thermal-repeat-target.md) | Preserve the setter and all new thermal scenarios exactly. Its separate exact-image gate is accepted before this push. |
| CU070 #260 | Head `60232eb5c3197d85974d5314ce7b214894c65c26`; tested merge `031d82498b21bafd6777e8da529f2ce523862abb`; Canonical2811 / Native1247 / Supplemental1767 SUCCESS | Include the exact documentation-only child `a30b93e69bad71570aa54d814d392e8e5ee0a560`. Preserve persistent X45 Auto/Off, all other connector roles, thermal override and existing volatile host controls. |
| CU070 #261 | Head `85b1cafb1624dc10bb0184b59482cc177ff94013`; tested merge `05773c4dfff7ae2aa51d8941bf1f4a47482df3f1`; Canonical2813 / Native1249 / Supplemental1769 SUCCESS | Include the eight reviewed groups, narrow live EEPROM writer, real warning lifecycle and actual-source regressions. The worker's measured Flash savings are reference deltas, not an estimate of combined Main savings. |
| Narrow CU062 display repair | Reviewed actual renderer and maintained terminal suite | Both motion terminal states display `CHECK MOTION`; transport remains `CHECK SERIAL`, storage remains `CHECK STORAGE`. No fault, actuator, recovery or reset transition changes. |
| CU070 U1/U6 | Local reviewed source `ef7054837e41a5adf9b2b8553ace339280728b45`; [producer, observer and regression evidence](Task0032-cu070-transport.md) | Retire the unreachable decoded format-status chain and the binary branch of the ASCII-only corrupt-frame report. Preserve malformed-bit rejection, recovery boundaries and byte-exact wire output. Qualify the smaller actual receive-session layout. |

The first four inputs were saved as detached remote preparation `b2603fe28e7972f5a9e72f82e2553feb9e55eda9`, tree `e457068d7350cfeab50191a400f78473f599c96e`, without changing Main or triggering a new integration. Its parents bind the actual safety Main, #260 documentation child and #261 head. The subsequent detached checkpoint `34372f448e4068163dabbb8a28c7d4c33b34a1a4`, tree `8793280425bfbe6a745371c10558e16806dfbf92`, adds the reviewed U1/U6 change and this record. Both snapshots are source provenance, not CI acceptance of their composition.

The sole integrator read the production diffs and the detailed [X45 acceptance](../cleanup/CU-070-x45-qualification.md) and [eight-group follow-up](../cleanup/CU-070-followup.md). Independent review checked #261's immediate IRQ constructor use, narrow writer and complete decoder, preserved warmup/protocol domains, lifecycle controls and source pins. Independent review of U1/U6 checked every legitimate producer and the retained wire/recovery gates; its initially stale independent test pin was corrected without dropping assertions.

## Two real composition conflicts

`Repetier/EepromZoneLive.cpp` keeps the narrow production writer from #261 and the X45 include/readback behavior from #260. The complete decoder suffix remains present. No broad production encoder is reintroduced to satisfy a test.

`tests/eeprom-storage.cpp` keeps #261's independent, test-only `projectRestored` projection and adds the actual X45 CaseFan interpretation to its Lighting case. `verifyCaseFanLive` uses that projection. All 256 field-byte cases, persistence/defaults and neighboring-M206 isolation checks remain; only the retired production bulk-writer-mask assertion is removed. Alternative FET3 accessory encoding remains distinct.

All other incoming changes composed without production conflict. Current pacing/refill, slow-E and Timer1 source contracts were reviewed after composition; their 13, 22 and 6 exact inputs respectively match the maintained accepted pins. U1's changed parser/field spans are reviewed separately and intentionally re-bound; unchanged planner/executor premises remain pinned.

## Local integration evidence

Before adding U1/U6, the combined source passed the existing EEPROM storage and protocol suites, UI workflows, full thermal replay, accessory-role contract, status-page role/lifecycle suite and CU062 terminal suite. The thermal log is byte-identical to the repaired safety replay (`cc8882b54df0a0bade68083c17ab9fcd299d3ba41eec67f23d7e6f1da8f3714c`). These are targeted composition diagnostics, not a substitute for four linked images.

The CU062 correction has a demonstrated failing preimage: the new independent motion-label expectation fails on the old renderer. The repaired suite retains 2,016 owner checks, 224 DMS boundaries, both motion terminal phases at both supported display widths and twelve negative controls. A dedicated wrong-motion-hint mutation is rejected. The final combined local log has SHA-256 `52212ed16ddaae5157dbd2dd620436e5107d424e0434a8c4182de1777e261aff`.

The complete U1/U6 serial replay, with its new independent wire assertions, passes on both the old production sources and the candidate. Both 7,561-byte logs are identical, SHA-256 `0fcc3895de6b02f9414d6ce0c57be7b364697782ce3dc62666635e30ddad233f`. Current manifest, overcredit, heterogeneous-kernel, formatter, dispatch, UART-capacity and source-span controls also pass. The old observer fails specifically on its obsolete read of the adjacent owner's nonzero byte. The final local composition changes no source relative to that tested transport candidate; its extra file is this documentation record, so those diagnostics are not redundantly rerun.

Original #260 archive identities were independently rechecked before composition: Canonical artifact16573157440, SHA-256 `783a6f85e34c6581def29692c9c26b9b23faf3f81f27419337a517aea94140bd`; Native artifact16574765962, SHA-256 `9db2db2bf298c188b3abde4625e78fc41be9b89c332e65149c9edf3b80583215`; both original ZIPs pass CRC. Their selective external retention is already documented in the worker record and is not duplicated. For #261, exact successful job logs and artifact metadata were checked; its worker source/image acceptance remains identified as worker evidence, not a new download by the integrator.

## Actual final archive and image acceptance

| Original artifact | ID | Bytes | SHA256 |
|---|---:|---:|---|
| Canonical #2817 | 16592956939 | 80475171 | `62542d68eea5e71785bc489c44fdfe5fff1c11c1c2c54175f4cc15a9f873fe70` |
| Native #1253 | 16593122171 | 30004376 | `8598c5810749fba36bf6cca57d7113d37117ff27437aa22a59991669af7050c3` |
| Supplemental linked-cost reference | 16591535234 | 43435 | `904dcbd39937c4a15fcfe0f7b1f0bff2032ab67aefda44158033b850cc412ed4` |
| Supplemental ComparePhase | 16590754499 | 10548 | `0e65c229af64b0635159042dc00cd77f13fc9f226210d821b6b5397f33b7917f` |

All original ZIP hashes and CRCs were checked. The two final build archives bind 40 actual ELF/map/image members. Each Canonical board contains exactly the 197 complete current production `.cpp`/`.h` sources, compared against Git5ce after removing only the expected Arduino path directive: 788 comparisons. Four actual CMake reports match their Native images, sections, toolchain and recovery reports. Both build families retain the recovery entry at 0x20000 and 36 boot-replay cases per board; padding is 258 B on RF1000 and 256 B on the other boards. The compact source/image/CMake acceptance record is 7955 B, SHA256 `fb0a077db823a48dc08301f4ae036a83371f26e260cacb6cf280c06f36476c3d`.

The unchanged pair verifier was rerun against the two **final outer ZIP digests**, separately from the archived comparison. All four link differences are resolved and all six negative controls pass. Actual changed application bytes are 589/507/512/381 for RF1000/RF2000/RF2000v2/X44: the binaries are not byte-identical. The final-pair report is 8347 B, SHA256 `d4c047e5bf30e63b9d722d16e8c0bed08864928c03a617ee6ccc4c41ba6fc2ce`.

The actual thermal log remains byte-identical to the repaired safety log, with all 15 repeated-target fault cases; the 7561-byte actual serial log is byte-identical to the before/after U1/U6 reference above. All 14 Supplemental source hashes match Git5ce and both recorded checkouts are exact. ComparePhase covers 3,200,000 operations without premature admission. The linked-cost Supplemental remains its declared historical isolated model; its current source checkout does not turn it into a new 5ce WCET or sustained-rate proof.

### Actual resource balance

| Board | Flash B | Δ vs769 safety | Δ vs7b8ddb51 | Static SRAM B | SRAM Δ vs both | Recovery padding B |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 240918 | −1542 | −1506 | 4380 | −2 | 258 |
| RF2000 | 248480 | −1238 | −1202 | 4523 | 0 | 256 |
| RF2000v2 | 248440 | −1238 | −1202 | 4543 | 0 | 256 |
| RF2000-X44 | 243548 | −1218 | −1180 | 4389 | −2 | 256 |

These are measured combined-Main deltas including the safety repair, X45 addition and all selected cleanup groups. They are not an attribution of the whole saving to U1/U6 or a sum of separately linked worker estimates. The new ReceiveSession is independently 18 B in all four actual DWARF definitions and actual ELF objects, with exactly the six retained members at offsets 0/4/8/12/16/17. Global SRAM and stack are separate quantities.

### Actual A73, IRQ and stack comparison

The final Canonical archives for 5ce, 769 and 7b were checked against their outer digests. On each board the actual A73 file hashes, ELF and disassembly identities, nine IRQ source hashes and recomputed full A73 source fingerprint match the report bindings. The current shared source fingerprint is `d1bcc00d2685e5c6fc288c525dcb213a59100758fb8c717a9d7fc47997e1d80b`. The compact static acceptance has SHA256 `da2e9fb5bceb1bf6d1f3ca8253d959f6bdd74fcae6e9d317c8de4368077daa27`.

| Board | Foreground stack diagnostic, 769→5ce B | Conditional free, 769→5ce B | Conditional IRQ stack B |
|---|---:|---:|---:|
| RF1000 | 1642→1670 | 2032→2006 | 136 |
| RF2000 | 1731→1680 | 1801→1852 | 137 |
| RF2000v2 | 1731→1680 | 1781→1832 | 137 |
| RF2000-X44 | 1726→1679 | 1938→1987 | 137 |

The reference 7b has the same previous stack/reserve values as 769. RF1000's real +28 B diagnostic change is retained: the maximum witness changes from a StartLine entry to a PrintJob-completion entry; its initial block grows 292→315 B and `UIDisplay::executeAction` 11→16 B. Other exchanged witness blocks cancel numerically. This is a combined-image path difference, not an isolated U1/U6 cost or a new proven global stack maximum.

Actual ELF and linker-map inspection explains the static SRAM balance separately. ReceiveSession shrinks 19→18 B everywhere. RF1000 `.data` 662→660 and X44 666→664 also lose the old end-padding byte at the two-byte alignment; RF2000/v2 `.data` 762→762 gain a padding byte instead. `.bss` and `.noinit` are unchanged; after matching existing LTO-private symbol names, ReceiveSession is the only changed RAM object size.

The reviewed mask, foreground-response, conditional lease, renewal, terminal-cut and IRQ/transport time bounds remain unchanged. RX/UDRE stay 83/84 cycles and their stack values 12/11 B. X44's Timer1 CFG witness returns from 1191 to 1203 states, with its 2071-cycle bound unchanged. These static bounds do not imply that every finite phasing-dependent trace latency is unchanged.

The existing `p0SoftwareGate` remains identical and incomplete: `releaseProof=false`, `physicalAcceptance=false`, `timer1FullInvocationWcet=null`, `reviewedConditionalFreeBytes=null`; the existing unconfirmed progress/grant review remains open. No new global P0, nested-IRQ WCET, stack or release closure follows from these conditional diagnostics.

### Completed linked gates

The complete Canonical job 150443706063 and Native job 150443709499 logs were read independently. All required active steps completed successfully, including A73, IRQ inventory, same-image linked motion/transport and the Native pair. The presence of `summary.json` or an `always()` upload was not used as a substitute for these outcomes.

The unchanged finite base motion families retain their recorded results: both Compare tails take 115 cycles; queue packing has 224 cases, DigitFlow 1944 cases and debt 48 cases per board, alongside CMP/Z coverage. The actual finite live-storage ingress cases retain DOR 0 and their asserted thermal overlap. In the declared seven-segment reserve case, all four boards now prove sufficient; conservative residuals are 2865/3041/1931/4985 cycles. X44 at 769 had seven unproved (−739) and required eight. The adaptive current matrix therefore does not execute eight on X44. This finite difference is reported explicitly; no general queue-reserve, throughput or powered-heater bound is inferred.

### Counterexample retained: RF2000v2 Overcredit admission latency

The unchanged negative `replay_mesh_case(..., credit=None, control_order='early')` scenario remains semantically successful but shows a real measured increase. It sends the same fixed 24 binary G21 frames of 10 bytes in two windows, without ACK-driven admission; wire arrivals, initial phases, movement and warm-Off/EEPROM setup are unchanged. Both archives contain one selected negative row and no TWI-control tie alternatives. The first 130 actual RX byte identities, values, offered times and status values match. The firmware has nevertheless reached different consumer states at the first loss.

| Actual observation | 769 | 5ce |
|---|---:|---:|
| Completed frames and ACKs at first loss | 0 / 0 | 2 / 2 |
| Ordinary bytes removed from RX ring at loss | 2 | 20 |
| First actual sticky-loss store, cycles | 1942780 | 1954426 |
| Lost byte, zero-based ID | 129 | 147 |
| Actual transport-terminal store, cycles | 1943004 | 2006659 |
| Sticky loss → terminal admission | 224 cycles / 14 µs | 52233 cycles / 3264.5625 µs |

The start is the USART RX interrupt's actual `lossFlags_=1` store after the 127-byte software ring becomes full; it is neither the first credit violation nor hardware DOR. The end is the actual `Printer::printJob.terminal_=Transport` value 3 store in `stopForForegroundFault(false)`, called from `serviceTransportFailure()` in the foreground with interrupts masked. `OvercreditTerminal` deliberately ends the negative run at this store, **before** `revokeHeaterOutputsLocked()`, `stopTerminalMotionLocked()` and `discardTerminalMotionLocked()`. Therefore 52233 cycles are not a measurement to actual output shutoff. An older separately bound sticky-terminal-tail report does not fill this current-image gap.

The archived negative fixture checks real credit violation, software loss, ring inventory, RX accounting, no DOR, the authentic terminal owner, ACK-prefix and EEPROM/RAM outcomes. It has no numerical `stickyToTerminalCycles` cap or non-regression assertion. Its general run window of less than 200 ms begins at fixture start; it is not a loss-response promise. **Its PASS does not establish that this measured degradation is harmless.**

The current EEPROM readback and RAM publication finish earlier (1772535/1781193 versus 1852946/1864098 cycles), allowing two frames and ACKs before loss. This demonstrates different foreground positions at loss; it does not itself explain the later admission interval. Between the 5ce loss and terminal there are 82 more actual RX reads, IDs 148–229. Their unchanged sticky-state 1/status 0 path takes 66 cycles including entry/JMP/RETI, accounting for 5412 cycles. The remaining 46821 cycles cannot be attributed to particular foreground or other IRQ work from the archived negative report: it records neither the interrupted foreground PC/stack nor a complete chronological span trace. This archival gap prompted the narrowly instrumented diagnosis below. A justified general response bound and the actual output-cut suffix remain separate obligations; no old suffix or invented bound is substituted.

#### Additional transparent diagnosis: the one current trace is now explained

After the original archive review, exactly **one new observing-only execution** of this same RF2000v2 early Overcredit case was performed on the existing 5ce ELF. A temporary separate driver recorded interrupted foreground state, executed instruction intervals and exclusive interrupt spans. No production or maintained tool source changed; all 145 sources in the archived Mesh source manifest matched before and after. A guard prohibited additional tie-case executions. The entire original negative result is structurally identical and, with the same JSON formatting, byte-identical: 62868 B, SHA256 `af59d8bf5a5baa2ff6f13d6a5b158f7b04e698dcb36c094a5dc6e2551fd3613e`. This includes original input, ACK/RX/EEPROM/RAM results and exactly the same loss/terminal timestamps. This is a new narrowly instrumented diagnosis, not a claim that the old report already contained the missing chronology.

The loss-setting RX interrupt entered at 1954371 and interrupted `delayMicroseconds` at PC 0x96ea. Its recorded call path is `main → Commands::checkForPeriodicalActions → UIDisplay::serviceDisplay → lcdWriteByte → delayMicroseconds`. After the loss store at 1954426, 25 cycles remain until that RX interrupt returns. LCD output then continues, with the actually observed interrupts interleaved. In the production source `lcdWriteByte` waits through `HAL::delayMicroseconds(320)` before each byte; the selected continuation contains the remainder of the interrupted delay and two further calls. The display returns at 2006528. The immediately following transport-failure check reaches the unchanged terminal store at 2006659 after 131 more cycles, without another interrupt.

| Exclusive work within loss→terminal | Cycles |
|---|---:|
| Foreground | 15575 |
| Timer1, vector 17 | 22774 |
| RX, vector 25 | 5437 |
| E-Compare, vector 21 | 4320 |
| PWM, vector 22 | 3887 |
| Overflow, vector 23 | 240 |
| **Total** | **52233** |

Foreground comprises 14840 cycles in `delayMicroseconds`, 604 in the remaining LCD continuation and 131 in the following failure check. RX includes the previously established 5412 cycles plus the 25-cycle tail of the initial loss interrupt. The previously unexplained subset is therefore exactly **46821 = 15575 foreground + 31221 non-RX interrupts + 25 initial-ISR tail**. The rest of the display consumes 52102 wall-clock cycles after loss; this is distinct from its own CPU work.

An independent reviewer did not execute another firmware run. It rebuilt the saved half-open instruction and exclusive top-level/nested-IRQ intervals and verified complete coverage of [1954426,2006659) with zero gaps or overlaps: 15575 foreground + 36658 IRQ = 52233. All observed foreground PCs are inside the actual start/size ranges of the corresponding ELF symbols. The RF2000v2 ELF SHA256 is `5b1687b0626b254c53d245ee4502a187889b24b1339553938de912b1f0205f13`.

The new observer is 11346 B, SHA256 `6f4b01eb9cf7d69a72e74bedec4364084d9869b1e9464dbdb8608b84f81943a0`; compact summary 4184 B, SHA256 `a9f67aed617535b39cf4803b5aa76e14f343ec0cf4fc2819dd339c22cbf39e0d`; reproduction binding 2557 B, SHA256 `5d98e64247436c2cd28e0bd89938c2d4bdf4239595a9c0747a3054f5c56f04f0`. The local raw chronology is 620712 B, SHA256 `99b409010356ad285eb9ec3ca7670dbe441e51b4ffd9925e12abcaba28453546`. The three small exclusive inputs are retained separately below; no raw-trace or production-source copy is added to Git.

Reproduction uses Python 3.12.16, the hashed observer with no CLI parameters, `readelf`, a clean exact 5ce root and its already retained Canonical archive/evidence extraction. The original comparison list is independently recoverable from `task0032/linked-advance-debt.json → boards → RF2000v2 → meshOvercreditCases`, serialized with indent 2 and a final newline. Exact paths and argument sequence are in the small reproduction binding. The source/image identity and complete-result transparency checks must remain active.

**Closed:** attribution of this particular current-image loss→admission interval. **Still open:** a justified general response bound, the actual current output-cut suffix, other phases/inputs and physical behavior. No repair, threshold change or new safety approval is implied. The observed latency increase is explained, not waived by the fixture's PASS.

### Selective reference retention

The original final Canonical archive is the new exact reference for the fresh four-board heterogeneous captures and incoming 0043/0044 image comparisons. Of the build archives, only this necessary Canonical reference was retained; worker references already retained elsewhere were not duplicated. Approved private request `task0032-main2817-5ce2dcd4-16592956939`, commit `c85204311a20abecc6ede7e8532c3154eee3152c`, [transfer 48920013638](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48920013638) SUCCESS. Path: `Repetier-Firmware-Archive/new-evidence/Task0032/main-2817-5ce2dcd4-artifact-16592956939.zip`.

The actual receipt artifact 16592508371 was downloaded and SHA/CRC checked: 730 B, SHA256 `ea7bffec08e7ab1f5c3abe8c82573ce5f735d6943bb7754b892eb8a775a39bfc`. Its payload reports PUT 201, upload and readback both 80475171 B with the exact Canonical digest above, `write_readback=PASS` and `status=PASS`. No generated payloads were added to Git.

The new Overcredit observer, compact result and reproduction binding are exclusive small diagnostic inputs needed to reproduce the newly attributed interval. They were retained together as a 19793-byte UTF-8 JSON bundle, SHA256 `6634e9f6002c2a0e1bb464491e79304bd18c3f1d081e61e8c14fa8218043dc0f`; decoding each named content string recovers its exact file bytes and listed hash. Path: `Repetier-Firmware-Archive/new-evidence/Task0032/overcredit-observer-5ce2dcd4-20261212.json`. The large raw chronology was not duplicated; the original Canonical image already exists above.

Approved inline-text request `task0032-5ce-overcredit-observer-20261212`, commit `5c5b4db569a0d7cde3ce9981d6522245353746de`, [transfer 48922161513](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48922161513) SUCCESS. Actual receipt artifact 16594291835 was downloaded, 637 B, SHA256 `a34adf3b2d388fdc2bd167a1453c7a1fc46e5a6283688e77c01a3b1dcd0b9a68`, CRC PASS. Its payload confirms PUT 201 and exact 19793-byte/digest equality for upload and readback, with both status fields PASS. This retains the minimal new proof input rather than a new firmware build, CI exception or copied production tree.

## Remaining scope

Broader CU057 convergence/host-abort behavior, the full CU062 machine-fault owner and the joint-service/thermal/stack/release obligations remain open. The separate [heterogeneous record](Task0032-heterogeneous-cadence.md) binds its own actual captures and finite limits. Task0043 keeps its current runtime and CU065 ownership. Task0044 keeps queue capacity, lookahead and arithmetic selection. No new planner policy, SenseOffset controller or general safety ownership migration is introduced here.
