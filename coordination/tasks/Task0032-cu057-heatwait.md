# Task0032 — CU057 latched heat-wait abort

## Current checkpoint — 12 December 2026

The owner selected a full abort that remains latched until deliberate restart. Existing host cancellation messages must be published; continued host traffic cannot resume movement or heating. There is no old-job recovery after reset or power loss. The decision is recorded in documentation commit `865adac0cfdae2b5d4d743224bc26d13fff77716`, whose firmware/build inputs remain identical to accepted Main `4f169e38b874e2671b24fb00a4cdcd653f1f928f`.

The current production candidate implements that bounded contract. **Exact new Main Canonical, Native/CMake/pair and Supplemental qualification is pending.** Local diagnostics below are not a substitute for those gates or linked resource/timing acceptance. No hardware experiment, flashing or release authorization.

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

New exact Canonical/Native/Supplemental runs are required on the repaired commit. The failed fixture logs are reproducible from the two Git revisions; no redundant raw failure archive is retained as a qualification reference.

## Incoming integration obligations

The inspected Task0043 PR263 head `3341f5094cac3f12da45df8dc6141ac8006f23da` and Task0044 head `307c6639615d22852d6ab1f0bfdd76cd75e2aba8` have no changed-file overlap with the CU057 production/test/tool step relative to their common Main base `2f4d74d1`. This is a source-composition observation, not combined-image acceptance. Preserve the Main typed foreground-cut binding in `mesh_live_linked.py` together with 0043's separate 23-byte retained DMS-object consumers; neither branch may replace the newer Main tree wholesale.

For the later 0044 composition, the actual-source grid/repeat fixture at the inspected head stubs `emergencyLocked()` to false. It therefore does not prove a HeatWait cut at the first/second-copy or reserved-next boundary. Add the actual terminal-boundary case when composing: no second copy or successor activation, no E tail and no stale DMS regrant after the cut. This is a concrete joint-test obligation, not a second production abort policy. The inspected 0044 branch selects 2 decoded commands /40 physical moves only in its candidate; Main keeps its 2/24 control. Its reported RF2000/v2 Flash deficits of 2,236/2,196 bytes exclude this CU057 change and are not an additive measurement of the eventual composition.

## Remaining boundaries

An off/on cycle entirely hidden within one nested service pass is outside the observed M116 participant contract. General Full/Hold phase gaps, plausible plateau and cooling convergence remain CU057 obligations; this cut introduces no new time limit. TX publication is not proof of receipt or interpretation by an actual external host. Exact linked Flash/SRAM/stack, continuous masks and required recovery margins must come from the new four images, not the preceding 4f values. Joint Task0032/0039 and Task0036 obligations remain open, following the [approved work order](../TASKS.md#owner-approved-work-order--2026-12-12).
