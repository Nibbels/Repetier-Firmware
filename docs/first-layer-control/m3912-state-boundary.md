# M3912: implemented pressure-braked priming transaction

The [priming state fix](https://github.com/Nibbels/Repetier-Firmware/commit/5f848c9a5cd0347c6d45fd9d3f13afd7344cb775) and [atomic timer cleanup](https://github.com/Nibbels/Repetier-Firmware/commit/b793cd8203e7ed71154728412a03d4e9f4d7fb67) are historical fixes. Candidate source `0de751f` retains the phase boundary; the current tested merge and scope are [here](../motion-timing.md#performance-measurements-and-acceptance). Physical printer testing is pending.

## Intent: DMS-controlled braking, not insufficient motor power

The operator's **chainsaw-under-load analogy** describes the audible effect: while a chainsaw slows under wood load, here the printer **deliberately applies a simulated, gradually increasing brake** when DMS detects high extrusion force. The motors are not necessarily at their power limit. The firmware primarily slows XY/filament throughput to relieve resistance, and additionally reduces extrusion amount. This is the original intended pressure-response mode for `M3912`; it is fundamentally different from changing permanent or dynamic Z clearance.

Current default thresholds, reduction intensities and options are authoritative in [M3912 options](automatic-start-line.md#g-code-and-generated-moves); factor ordering and slew are in the [factor reference](coordinate-frames-and-extrusion.md#dms-speed-is-orthogonal-to-user-speed-override).

**Preserve the user's M220 speed override** (`Printer::feedrateMultiply`) and M221 flow multiplier (`Printer::flowMultiplier()`). `Printer::digitCompensation` supplies `intervalScale()` to live XY-primary queued target rate and `extrusionFactor()` to E planning.

## Generated priming phase

`M3912` primes at nominal Z=0.35 mm. `Printer::startLine.active()` exposes the phase to the planner and pressure controls.
- During priming, enable DMS feed/E braking **regardless of stale `g_min`** from earlier prints.
- Suppress **new SenseOffset increments**, while preserving the already applied positive correction and the EEPROM-backed manual Z-offset.
- Keep priming movement out of the first-model-layer detector, and clear its pressure sample history.
- Clear the flag on exit after the queue/Z wait; if cancelled, do not restore the old E snapshot. Permit subsequent valid model-layer learning.

The first XY extrusion can establish the model layer at Z=0.35 mm without an intervening Z move. A layer at the former 0.352 mm exclusion height is also eligible. Manual lines use [explicit SenseOffset activation after priming](automatic-start-line.md#manual-start-lines).

The current candidate resets the fade start to calibrated 1 mm both entering and leaving M3912. Skipping Z homing can still retain other stale coordinates or offsets; M3912 does not replace homing. [Z homing lifecycle](../z-offset/lifecycle-homing-fix.md)

## Cache/restore ledger

| State | Action at entry | Action at exit |
| --- | --- | --- |
| Digit Flow profile | Save, override with the [current prime profile](automatic-start-line.md#g-code-and-generated-moves) | Restore |
| M82/M83 E-coordinate mode | Save relative-E override, set false (generated moves use internal coordinates) | Restore |
| Logical slicer E coordinate | Save incoming value, use local E0 for prime | Restore incoming E **and millimetre remainder only if queue/Z wait settled**; otherwise do not overwrite terminal state |
| `extrusionPlanner.stepRemainder()` | Save planner sub-step E remainder | Restore only if wait settled (normal/skip) |
| `extrusionCompensation.remainderUnits()` | Save ECMP fractional E remainder under interrupt protection | Restore on normal/skip completion |
| DMS `feedrateFactor()` and `extrusionFactor()` | Continuously adapt to DMS force | Reset both to 1.0 |
| DMS `intervalScale()` | Computed from the DMS speed factor | Reset to 0 atomically |
| Planned layer tracking and fade start in `Printer::layers` | Reset all three markers and provisional 1 mm start; exclude prime movement from learning | Reset tracking and provisional start |
| `Printer::startLine.active()` | Set before first prime move | Clear after queue/Z wait (including unsuccessful wait) |
| User `feedrateMultiply`, flow multiplier, `Printer::feedrate` | **Never modified** | Unchanged |
| Manual offset, existing SenseOffset, mesh, XY/Z position | **Preserve** | Unchanged by layer reset logic |

**Logical E example:** if the slicer has already reached absolute **E10**, the internal prime can physically push many additional millimetres of filament using its own temporary E0-based coordinates. Afterwards the firmware **restores logical E10**; the next slicer `E11` requests only 1 mm. With conventional entry E0, restoring E0 behaves like the original start code. On cancellation the stop handler's intentional E0 reset is preserved; play-key skip is treated as successful cleanup without extra Y travel.

## Bed compensation and Digit-Z

With the provisional 1 mm start the normal 0.35 mm prime follows the valid scanned mesh fully: geometric fade ECMP is zero at that height. The former instantaneous Digit-Z term is [retired](../z-offset/digit-cmp-flash-reserve.md). The M3912 phase independently enables the retained Digit Flow brake and suspends new SenseOffset increments.

M3912 and Digit Flow are shared by all four candidate variants.

## Tests performed and remaining tests

**Historical verification (original state fix):** preserve all [three-board build conditions, planner cases and arithmetic values](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/first-layer-control/m3912-state-boundary.md#tests-performed-and-remaining-tests), including the temporary RF2000v2 acknowledgement bypass and former 0.10/0.25 targets. Do not mix with the current four-image build.

Current source profile is −83% speed and −70% E; at thresholds 1500/4500 the goal changes from 1.0/1.0 to 0.17/0.30; midpoint nominal goal is 0.585/0.65 before float quantization. The speed factor slews, actual motor output is not this instantaneous goal. These are calculations from source, not a new test result. Existing [pause/sense replay](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/tests/pause-sense-offset.py) exercises the start-line transaction; [current canonical scope](../motion-timing.md#performance-measurements-and-acceptance). Explicit queue/Z wait is not the same as AllOutputs; with Advance, physical E lead/debt settlement is a separate timing obligation. [Wait scopes](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/Commands.cpp#L145-L178).

**Physical tests pending.** Check high- and low-force priming, live M220/M221 overrides, M82/M83 and nonzero absolute E, play-key skip and print cancellation, first model layers at 0.20, 0.35, 0.352 and 0.40 mm, and consecutive prints with and without Z homing. Use the motor sound and DMS logs to check the physical brake response.

## Source

[M3912](../../Repetier/StartLine.cpp) · [Digit Flow controller](../../Repetier/DigitCompensation.h) · [SenseOffset](sense-offset.md) · [first-layer planner](../../Repetier/Motion.cpp) · [coordinate frames and ECMP](coordinate-frames-and-extrusion.md).
