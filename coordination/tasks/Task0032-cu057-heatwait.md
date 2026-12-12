# Task0032 — CU057 latched heat-wait abort

## Current checkpoint — 12 December 2026

The owner selected a full abort that remains latched until deliberate restart. Existing host cancellation messages must be published; continued host traffic cannot resume movement or heating. There is no old-job recovery after reset or power loss. The decision is recorded in documentation commit `865adac0cfdae2b5d4d743224bc26d13fff77716`, whose firmware/build inputs remain identical to accepted Main `4f169e38b874e2671b24fb00a4cdcd653f1f928f`.

**The bounded contract was independently accepted on exact Main 32db2e4a and is preserved in accepted Main 9503685f and now `1ed9569943d63e1a2487bc4e4202c1c1925b1db5`.** The detailed 32db wave and its resources below retain their original scope. The M3904 composition passed #2833/#1269/#1789 and independent final-original/source/pair and resource acceptance; [actual current reference](Task0032-m3904-integration.md). Markdown-only successors preserve tested inputs without claiming new exact builds. Global timing, hardware and release obligations remain open.

## Selected implementation

- M109/M190 interpret the existing `WaitResult`; only `Reached` schedules normal idle. `Cancelled`, `Unmet` and rejected positive target admission enter the common operative-abort adapter. Existing command snapshots, accepted clamping and explicit passive cooling remain.
- M116 observes the complete active heater set using a local byte mask and a common freshness timestamp. Observed participant loss aborts; active retargets and newly active heaters join the common ready pass. Initially ready or empty sets still service once. No global epoch, new deadline or serialized per-heater wait.
- `HeatWait` extends the existing terminal byte. The typed foreground selector retains one cold common cut for transport, diagnostic storage and heat-wait causes. Under the preserved IRQ state it respects existing Stop, terminal, mechanical/settings and heating-inhibit owners before acquiring the terminal state. It revokes heater/E admission, stops and discards queued/direct/pause motion, retains motor holding torque, then clears targets/scans outside the mask. A later real thermal fault may promote the cause.
- The real shared `CancellationCursor` emits `RequestStop:` and `// action:cancel` before diagnosis, accepting complete TX spans and retrying under backpressure. Promotion does not reset cancellation. Serial/LCD identify `HEAT WAIT FAILED` / `CHECK HEATING`; this does not create thermal ledger evidence.
- GCodeInput is unchanged. The nonthermal terminal state blocks further parsing/admission; the outer loop retires old FIFO entries without execution. Normal Stop/Pause remain separate. No extra M105/M115/M3950 rights or M110/M112/M999 release. A hardware restart starts unhomed, without restoring job, targets or position.

## Targeted local diagnostics

All listed runs passed on the candidate before its Main CI submission:

| Existing maintained gate | Result |
|---|---|
| `hotend-tool-selection.py` | 3,276,800 cases per one-/two-hotend build; two narrowly selected non-success-as-success mutants rejected. |
| `temperature-control-replay.py` | 175/181/175 regular cases, existing mixed-cutoff controls; two participant-loss/incomplete-scan mutants rejected. Existing NoRise, repeat-target, pause, freshness, tolerance, cooling, slow-bed and wrap contracts retained. |
| `serial-protocol.py` | Existing wire/UART/prefix gate plus actual M116-triggered HeatWait, both old heating/movement FIFO tails and continuing receive bytes including reset/diagnostic requests; no command effect or release. |
| `cu062-terminal-owner.py` | 5,656 owner cases, existing DMS controls, 60 real cut/cancellation/report/LCD combinations at 16/20 columns; 19 expected negative rejections. |
| `cu062-joint-caller.py` | 80 active terminal visits, 72 late entry pairs, 16 settings boundaries, eight HeatWait lifetime/promotion cases and five negative controls. |
| `task0034-terminal-stop.py`, `thermal-emergency-job.py` | Immediate cut and existing-owner preservation with both IRQ states; 36 phase/time cases and 3,600 later transition attempts without release. |
| `ui-workflows.py`, `cu038-temperature-report.py` | Existing four-board UI and temperature/report contracts passed after narrow new-reason stub bindings. |
| `task0032-overcredit-observer.py` | Actual terminal-owner name binding updated for the typed selector; direct/relative-call authentication and all 21 invalid owner/state controls retained and passed. |

An independent read-only review found no production blocker in the selected contract. Initial test-harness declaration/const binding errors were corrected before the final successful runs; they were not firmware defects or waived gates.

## Initial full-wave finding and bounded repair

Production commit `08ff517a07988bf64e8bf43f8aa715bfc77298ff` entered Canonical [#2827](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48984138892), Native [#1263](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48984138855) and Supplemental [#1783](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48984138878). Canonical built all four AVR/recovery images but failed four additional host gates; this wave is **not accepted** and its skipped linked stages are not passes. Its diagnostic artifact is `16621715937`, 37,126,163 bytes, SHA-256 `2591f0694004658edeb785c71a4bfd42d51ca89eaa11b4bcd8126f7443778fe3`. Supplemental passed; successful Native/CMake image construction cannot override the failed Canonical gate.

The follow-up changes only maintained test/tool bindings and this record, preserving the production tree `7ed274c3734758fdad1ea99c22b43b56fd195ee8`:

- `pause-menu-modes`: add HeatWait to the explicitly exhaustive terminal matrix. Keep its completeness assertion and independent menu oracle. Local repair passes 1,470 state combinations / 5,880 mode checks / 238,140 actual menu-filter checks per one-/two-tool build.
- `x45-cooldown`: extract the actual M104 tool/activity helper spans separately, excluding the new unused blocking-wait adapter. No dummy wait API or weakened warning policy. All 13 existing cases pass.
- `task0032-refill-arrival`: review the only changed one of 15 inputs, Printer.cpp, and update its exact SHA-256. The full terminal cut ends the manifest epoch and cannot resume it; ordinary geometry, maximum endpoint rate, E publication and normal Stop are unchanged. Existing 160 manifests, 20,480 subwindows, 20,480 terminal-prefix windows and three counterexamples pass.
- `task0032-source-spans`: its test source remains unchanged. Review the only changed one of 24 slow-E inputs, PrintJob.h, and migrate the exact Git-blob pin in `slow-e-overflow.py`; healthy phases, existing enum values and generic terminal gates remain unchanged. All existing source/owner/PWM negative controls pass. No linked timing, mask cost or post-restart epoch is inherited by either pin migration.

The repaired commit `32db2e4a` completed the new exact Canonical/Native/Supplemental wave below. The failed fixture logs are reproducible from the two Git revisions; no redundant raw failure archive is retained as a qualification reference.

## Exact Main acceptance

Source/tested commit `32db2e4a9ff4e5c121923744a79d23cdef7dd381`, full tree `3d784eae7681cf55f53b2056ba641bce89d9b20c`, production tree `7ed274c3734758fdad1ea99c22b43b56fd195ee8`.

| Required workflow | Exact result |
|---|---|
| [Canonical #2828](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48985881559) | SUCCESS, Attempt1; job150669105995, complete host/four-AVR/recovery, A73/IRQ and actual-image motion/transport campaign. |
| [Native/CMake/Pair #1264](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48985881566) | SUCCESS, Attempt1; job150669105911, all four Native/CMake builds and semantic image pairs. |
| [Supplemental #1784](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48985881557) | SUCCESS, Attempt1; complete48-job metadata, two executed jobs150669106572/150669106758 and46 historical/conditional skips. Both actual checkout logs identify32db. Skips are not passes. |

| Final original artifact | ID | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical | 16623668630 | 84177632 | `893b067538a19db9c815383fef87134a4b3a557678bdf7763552b8b35d37f70d` |
| Native | 16623763559 | 30704993 | `1038b9f11e314eb6828d995ae784e89d3f08cfd9227eece1793d97ef45d65b87` |

Both archives passed original byte count/digest/CRC, unique safe members and exact run/attempt/job-time binding. Independently checked:199 production files per board/796 staged-source comparisons,40 actual Canonical/Native image/map hashes,204 Native objects,943 raw-Git source pins,36 strictly bound IRQ staging pins,96 separate slow-E Git-blob pins,172 report/image pins,250 host logs containing244 discovered Python runners,22 linked JSON reports plus18 logs and146 mesh-source-bundle files. All four CMake image/ELF hashes match Native; map hashes remain separate. Separate CMake object/image files are absent from the final ZIP, so their independently reread raw bytes are not claimed.

The unchanged semantic pair tool ran freshly on both **final uploaded ZIPs**, resolved all four image differences and rejected all six negative controls. Its report SHA-256 is `cf5310538afd86f65e0dc139ad66fe43997854bf4bab41c596da590fb2ec6226`. Only `nativeSha256` differs from the internal CI pair because CI packaged that earlier Native ZIP before adding its later reports. The independent acceptance report is `7747fe0110cb1d2aed1a1fa3b594bc6c8a58b83e9ef0c92882b5e25af096c569`.

The first private acceptance attempt correctly stopped at a verifier schema mismatch: IRQ `conditionalOwnCpuBudget.sourceSha256` hashes whole Arduino-staged files, whereas the other159-source map hashes raw Git files. The reviewed narrow correction requires all36 exact staging hashes, a strictly matching first `#line` and remaining bytes identical to exact Git; it does not accept alternative hashes or weaken any other binding. The first failed verifier/request/output remain distinct. Executed verifier V2 SHA-256: `09e06b61b6440ea02c65c06f3d13c316b211f3be86f35c1e1f64f165021dd2d6`. This was a private acceptance-method correction, not another firmware change or failed CI wave.

## Actual resources and bounded timing

All byte figures below come from the original32db and4f reports. Stack/free figures remain conditional A73 diagnostics.

| Board | Flash | Delta vs4f | Global SRAM | FG /IRQ stack | Conditional free | Further Flash growth after both margins |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 245006 | +318 | 4410 | 1704 / 136 | 1942 | 8690 |
| RF2000 | 252176 | +258 | 4551 | 1679 / 137 | 1825 | 1520 |
| RF2000v2 | 252136 | +258 | 4571 | 1679 / 137 | 1805 | 1560 |
| RF2000-X44 | 247282 | +312 | 4419 | 1678 / 137 | 1958 | 6414 |

Recovery entry remains0x20000, lower padding256 B and36 boot cases per board. Flash already includes that padding; additional growth is correctly `0x3e000 - flash - 256`, retaining the separate upper256-B minimum. Both margins pass. Static SRAM and all listed stack/free values are unchanged from4f.

The typed foreground-abort local mask increases by75 cycles on every board:835→910 /1106→1181 /1106→1181 /819→894 (4.6875 microseconds at16MHz). `setHeaterDuty` remains the larger mask, only9/11/11/99 cycles above the new abort row. Largest closed foreground masks remain919/1192/1192/993; continuous foreground heater responses924/1197/1197/998; conditional Timer1 blackouts2169/2175/2175/2150; conditional lease responses22932/23789/23789/23176. UART body costs remain77 RX /80 TX cycles. These are bounded report values, not newly measured HeatWait-trigger-to-output or general service-latency guarantees.

**Cumulative foreground demand is not unchanged.** The maximum change in `maxForegroundClocksByOpenInstructionCount` over k0..63 is +201/+648/+648/+118 cycles. RF2000/v2 at k40 changes1796→2444; k41/42 each +514. This is the conservative graph-based work envelope, not a measured extra single-cut latency. Carry it into the later joint load composition; Timer1 cumulative/endpoint curves remain identical. Zero unresolved foreground mask contexts and zero changed-return-I contexts remain, but the general Timer1 own-work analysis still has80 unresolved components. RF1000's pre-existing progress-grant diagnostic remains unverified. `releaseProof=false`, `physicalAcceptance=false` and full Timer1 invocation WCET unset remain binding.

## Selective evidence disposition

The32db originals were the authenticated immediate before-closeout inputs. The completed0043 composition now has its own accepted950 originals; its necessary common Canonical reference is retained for pending0044/joint comparisons with actual transfer/readback verification in the [shared acceptance record](Task0043-closeout-integration.md#selected-new-shared-reference). No duplicate32db copy is selected without another raw-byte dependency. Previous4f/predecessor and0043 worker references are reused. No failed fixture wave, repeated supplemental archive or bulk generated output enters Git; the compact identities and failed-case history remain above.

## Incoming integration obligations

**Latest 0044 disposition:** PR265 is integrated/closed at Main64c42da1; final qualified incoming Native archive includes the real three HeatWait boundary cuts. Exact new Main acceptance and separate UI candidate remain pending. [Current 0044 integration record](Task0032-0044-integration.md). Earlier PR snapshots below retain their original scope. The latched abort contract and thermal physical evidence remain unchanged.

Task0043 head3341f509 is now merged and independently qualified with CU057 as Main950. Its source changes and the six CU057 production files compose without overlap; the typed foreground-cut binding in mesh_live_linked.py and all23-byte retained DMS-object consumers are preserved. [Exact950 acceptance](Task0043-closeout-integration.md). Neither future branch may replace the newer Main tree wholesale.

The former 698af387/3607421a snapshots are superseded by completed B2, selected high-fill correction and draft PR265 head0299d786. Its linked RF1000 witness enters the real foreground HeatWait owner between IRQs during an ordinary reserved successor and both halves of a shared slot, with nonzero lead; it checks actual X/E edges, transient rearming, DMS authority revocation and no restart from a parked G1. All three cuts actually ran within the eleven successful Native1270 component cases on tested94c1e805. The same wave failed two Canonical fixtures, now repaired without production changes; fresh exact-wave acceptance is pending. The old host-versus-linked wiring gap is corrected, not an outstanding instruction. [Current source, CI and boundaries](Task0032-m3904-integration.md#incoming-task0044-state). This witness starts after wait failure and excludes heater detection, host delivery and real DMS sampling; it adds no second abort policy or general trigger-to-output deadline. Candidate2/40/L20, separate UI patches, actual E/DMS service and joint stack/timing obligations remain distinct.

## Bounded next CU057 scope

The owner-requested [Repetier/Marlin/Klipper comparison](Task0032-cu057-heater-comparison.md) is complete as a pinned source review on 12 December. Their ordinary thermal guards use separately configured progress/time/corridor rules, not PID-derived limits. Marlin's common handoff boundary and Klipper's accumulated deficit are useful candidates; neither alone guarantees completion of the narrower heat wait. RFx000's existing equal-target observation, typed result and latched abort must remain. No firmware, deadline or physical threshold was selected or tested by that research.

A read-only source check on exact `32db2e4a` confirms that the terminal adapter does not add convergence detection. The existing [actual-source witness](../../tests/cu057-heater-wait-witness.inc) retains the pre-cut observations: None with positive duty at +19.5 C target error has neither Full nor Hold until the existing hotend timeout; a +12 C plateau can remain in Hold; the active-cooling +35 C plateau has duty zero and neither relative phase. The bed/pause/M116 plateau witnesses explicitly observe continued waiting at 300.1 s and inject cancellation at 300.2 s. They do not prove an independent plateau detector. The synthetic healthy slow-bed control must still succeed after more than 300 s. No extra replay or physical measurement was performed for this source follow-up.

The smallest next investigation is the existing 19/20 C phase boundary: None/Full/Hold, positive/zero duty, constant versus slowly converging fresh input, real retarget and wrap. Evaluate whether None with positive heating duty outside the existing Hold-entry boundary can enter Full while retaining Hold hysteresis and fault confirmation. This is a proposed isolated analysis/test cut, not a selected firmware change or new deadline. Near-target Hold plateaus and active cooling separately need a justified minimum-progress policy; do not infer one from the historical hotend timeout or break healthy slow heating/cooling. Passive cooling to at most33 C with a warmer ambient environment retains its explicitly open-wait contract.

## Remaining boundaries

An off/on cycle entirely hidden within one nested service pass is outside the observed M116 participant contract. General Full/Hold phase gaps, plausible plateau and cooling convergence remain CU057 obligations; this cut introduces no new time limit. TX publication is not proof of receipt or interpretation by an actual external host. The new exact-image resource/mask review is recorded above; its cumulative foreground change and conditional/global limits remain open obligations. The older7b/0b9 transport traces are not relabelled as32db measurements. Joint Task0032/0039 and Task0036 obligations remain open, following the [approved work order](../TASKS.md#owner-approved-work-order--2026-12-12).
