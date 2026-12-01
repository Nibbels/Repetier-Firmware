# Z state lifecycle and source-backed risk register

**Status (2026-12-01, PR #117 `5ab9c6b` (layer lifecycle update; earlier risks retained)):** code-traced observations, not reproduced physical-print failures. These findings are candidate explanations for reports that the effective total Z-offset sometimes changes unexpectedly. Do not casually fix any of them in the motor-control path; see safe validation steps below.

## Lifecycle: where values begin and when they change

| Event | Saved manual Z offset | Live SenseOffset | Learned `g_min` / `g_max` | Bed matrix |
| --- | --- | --- | --- | --- |
| **Power-up / firmware reset** | Restored from MCU EEPROM and converted to steps | RAM initializes **0** | Unlearned 1 mm start in current Z steps; derived matrix end; tracking cleared by EEPROM motion finalization | Selected sector loaded from external I²C EEPROM; extrema recalculated |
| **Admitted M206 ZOffset field edit** | Sets/persists manual value through zone owner | Setter preserves live component | No blanket reload/fade reset | Preserved |
| **Full initialization/default restore or motion-block reconfiguration** | Recomputed at current Z steps/mm | Boot starts at zero; other paths are not a new-print guarantee | Motion finalization resets tracking and calibrated 1 mm start; Z microstep change likewise resets tracking | Geometry changes invalidate stored matrices |
| **Ordinary Z homing (`homeZAxis`)** | Preserved | Cleared with sample history and the active threshold after bed compensation is disabled | Provisional 1 mm start restored and all three layer markers and ECMP cleared | Preserved |
| **Disable Z stepper (`disableZStepper`)** | Preserved | No dedicated reset | Confirmed layers cleared and provisional 1 mm start restored. Pending candidate retained | Preserved |
| **M3001 enable compensation** | Preserved | Auto-enable from EEPROM threshold possible | Preserved | Valid matrix required |
| **M3912 adaptive priming** | Preserved | Applied correction retained and new SenseOffset increments suspended | Phase flag suspends learning; all three markers and the provisional 1 mm start reset at entry/exit | Preserved |
| **First real layer recognized** | Preserved | Potentially increasing, if active and eligible | Newly learned from model first-layer height | Preserved |
| **Normal finish / explicit stop** | Preserved | No unconditional reset at stop request; compensation-off service clears live state | No unconditional fade reset | Preserved |
| **M3000 (compensation disabled)** | Preserved | **FIXED:** remaining SenseOffset cleared regardless of active digits, with pressure history reset | **No boundary reset** | Matrix remains |
| **M3909 P0** | Preserved | Applied positive offset **intentionally remains** while CMP is enabled; pressure-history cleared; CMP disable then removes offset | Preserved | Preserved |
| **M3006 change** | Updates and immediately saves | Variable unchanged | Preserved | Preserved |
| **M3902 Z0 then matrix save** | Sets and saves menu offset to 0 | Variable unchanged | Preserved | Transfers former manual offset to RAM matrix; external save is separate |

`PrintJob::admitPrintMotion()` owns printing admission. Explicit stop enters Braking, cancels direct motion/pause, waits for stationary queued/direct owners and E drain (unless already safety-blocked), then discards the queue and resynchronizes the retained nominal planner coordinates (logical E zero, XY wobble reset). Draining/output and heater shutdown follow through `PrintJob::service()`; thermal emergency is separate and dominates. See [motion timing](../motion-timing.md) and [stop implementation](../../Repetier/Printer.cpp#L793-L849), [job service](../../Repetier/PrintJob.cpp). Z homing establishes a fresh first-layer boundary.

### Finding F1 (FIXED ON REVIEW BRANCH): M3006 must preserve live SenseOffset

**Fixed in [b4ae1dc](https://github.com/Nibbels/Repetier-Firmware/commit/b4ae1dc53a184c7a866db987f4419413912a58d5)** on `ai-firmware-review`. Before this patch, both `M3006 Z<mm>` and `M3006 S<um>` set `g_staticZSteps` from only the requested manual offset even when `g_nSensiblePressureOffset` was nonzero. The dynamic variable remained unchanged, causing the effective Z correction to temporarily omit the accumulated SenseOffset until another update recomputed the full sum.

The original patch added the live value to the manual offset when handling `M3006`. The current firmware performs that calculation in `Printer::zOffset` for `M3006` and application of the manual EEPROM zone field. EEPROM stores the manual portion. [Offset ledger and regression](offset-ledger.md)

**Regression scenarios**

- With 40 µm manual and 100 µm live, `M3006 S50` produces 150 µm of combined correction and saves 50 µm.
- Same initial state, `M3006 Z0.05` → same result, subject to normal micrometre and motor-step truncation.
- With zero live offset, `M3006` applies the requested manual correction.
- The Z-up/down **live transfer** of dynamic offset into EEPROM manual offset remains unchanged.

Sequential prints without Z homing and physical verification remain open.

[M3006](../../Repetier/GCodeMotion.cpp) · [Mod Menu buttons](../../Repetier/UiActions.cpp) · [SenseOffset controller](../../Repetier/PressureFeatures.cpp).

### Finding F2 (FIXED): previously disabled SenseOffset can now be cleaned up

Before [733833a](https://github.com/Nibbels/Repetier-Firmware/commit/733833a7c062b461c9fbb9de8a72ea202a65c812), `M3909 P0` disabled the threshold without clearing the live dynamic offset. Later `M3000` could not clear that offset because the cleanup required a **nonzero** threshold. The periodic handler now clears the live SenseOffset whenever bed CMP is disabled, regardless of whether `M3909 P0` was already issued.

**Intentional safety.** `M3909 P0` stops new corrections and retains the already-applied clearance while CMP is active. Once CMP is off, the handler clears the live portion and calculates the effective steps from the saved manual offset. It clears the pressure average, sample count and previous pressure whenever regulation is inactive.

Tests still required on a physical printer: `M3909 P0` during a first layer, subsequent `M3000`, re-enable with `M3001`/autostart, and cancellation.

[Source](../../Repetier/PressureFeatures.cpp).

### Finding F3 (PARTIALLY FIXED): consecutive-print lifecycle

The standard serial workflow uses `G28` as its start boundary and `M3079` as its end sequence. Output finishes its move and disables the motors and bed compensation. Z homing restores the unlearned 1 mm start and clears tracking before the next prime or model move. The host replay checks homing between different first-layer heights and model extrusion without automatic priming. A workflow that skips every tracking reset can still carry learned layer state into a subsequent print; M3912 and motor disable now reset the start, but neither establishes a homed coordinate reference. [USB print start](../first-layer-control/README.md#usb-print-start)

### Finding F4 (HIGH): matrix-offset transfer is not an atomic persistent transaction

`M3902 Z0` transfers the current manual offset to the **RAM** bed matrix and immediately saves a manual offset of zero in **internal MCU EEPROM**. The matrix remains marked `g_ZMatrixChangedInRam=1` until `M3902 S<sector>` or the Save Matrix UI explicitly writes the **external I²C EEPROM**.

If the printer resets or power is lost before that external write, the persistent pair is inconsistent: old matrix + zero manual offset. If the matrix is deliberately saved to a sector that is **not** the active boot sector, restart can also pick up a different effective baseline. Even a normal ZOS scan can change the RAM matrix without committing it automatically.

No implicit transaction or rollback makes both stores atomic. **Treat an offset transfer as an unsafe two-step operation unless both parts are verified saved.**

[M3902 Z0 and matrix save](../../Repetier/BedMatrixCommands.h) · [External EEPROM transport](../../Repetier/ExternalEeprom.cpp).

### Finding F5 (INTENTIONAL FEATURE, NOT A BUG): repeated Z-up/down transfers transient SenseOffset into saved manual Z-offset

Intentional operator behavior, not a defect. The single authoritative [5 µm DOWN→UP procedure, historical intent, example, clamps and persistence rules](history-and-workflows.md) replaces the duplicate explanation here. F5's original explanation remains [archived](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/z-offset/lifecycle-and-findings.md#finding-f5-intentional-feature-not-a-bug-repeated-z-updown-transfers-transient-senseoffset-into-saved-manual-z-offset). Preserve the durable/manual vs disposable/live distinction in every reset.

### Finding F6 (MEDIUM): Z-offset scan uses volatile RAM matrix state

The point Z-offset scan (`M3900`) updates the current RAM matrix. For a full learning rate, it first reloads the unmodified matrix from external EEPROM; unsaved RAM edits can be discarded on the next scan. After a successful scan, the matrix is marked dirty and must be **explicitly saved**. `g_offsetZCompensationSteps` and `g_ZCompensationMax` are recomputed, affecting the current Z baseline even if menu Z-offset stays constant.

[Z-offset scan](../../Repetier/ZOffsetScan.cpp) · [Matrix edit and pending save](../../Repetier/BedMatrix.cpp).

### Finding F7 (FIXED FOR Z HOME): homing resets all layer markers

The pre-patch `homeZAxis()` did not clear layer markers or learned min/max. **It now does** after disabling CMP, whether or not the stepper was disabled first ([ba93708](https://github.com/Nibbels/Repetier-Firmware/commit/ba93708d41c84fcce16872720b6b954da70ea157)). `disableZStepper()` now also resets the provisional start, but retains the pending candidate; a subsequent Z home clears all three markers. X-only and Y-only homing do not reset Z first-layer state. Current Z home explicitly replaces the reference, including correction that could not unwind at a limit; it does not promise that all correction pulses unwind physically before reference replacement. It publishes the new reference only after the switch, cancellation and enabled-driver checks. [Current path](../../Repetier/Homing.cpp#L213-L282).

[Source: homeZAxis](../../Repetier/Homing.cpp) · [disableZStepper](../../Repetier/Printer.h).

### Finding F8 (DESIGN CONSTRAINT): future lifecycle reset must distinguish durable takeover from disposable correction

Because the operator may transfer dynamic SenseOffset into EEPROM-backed manual Z-offset while printing, Z homing **preserves the manual offset** and discards only the untransferred RAM remainder after disabling CMP. No automatic EEPROM/matrix writes occur. Any future no-homing reset must honor the same physical safety and manual-transfer invariants.

[Documented live transfer](history-and-workflows.md).

## What has *not* been established

- No evidence yet identifies which of F1–F6 caused the user's historical intermittent Z changes.
- No direct runtime instrumentation of the combined Z target, sensor digits, matrix sector, EEPROM offset and active state.
- No hardware verification of the motor's physical clearance after specific transitions.

## Safe diagnostic plan before modifying behavior

Instrument **events**, not high-rate ISR cycles: after boot, after EEPROM/matrix load, after homing, before and after M3001/M3000, before/after M3912, upon M3909/M3006, on ordinary Z homing (with vs. without prior stepper disable), on print stop/finish, after ZOS and matrix save. Report:

Include the offset owner's manual and live values in µm and its effective step count. Record `g_offsetZCompensationSteps`, `g_ZCompensationMax`, `g_min` and `g_max` in steps. Include the active matrix sector and dirty flag, nominal Z, target and applied compensation, enabled CMP and SenseOffset, tool, DMS force, and bed and nozzle temperatures.

A test must not abruptly remove a stored positive clearance correction near the bed. First define the safe new-print boundary and whether controlled Z retraction/homing/compensation-off is needed. Develop isolated commits only after the state transitions are understood.
