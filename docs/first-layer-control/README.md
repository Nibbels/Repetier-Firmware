# First-layer pressure, scanned-bed correction and priming

> **Task0043 branch guide, 2026-12-12.** This page describes the installed candidate in [PR #259](https://github.com/Nibbels/Repetier-Firmware/pull/259), shared across RF1000, RF2000, RF2000v2 and RF2000-X44. Its previous Canonical #2815 round failed; both concrete proof defects are repaired and locally verified on the original images. The current Main cleanup composition still needs fresh full qualification. Main does not yet include this runtime. The [Task0043 checkpoint](../../coordination/tasks/Task0043.md) owns current acceptance status; this is not a hardware/firmware release. Earlier #117 evidence at `0de751f` / `2e89bbc` remains historical; its M3909/AutoStart procedure does not apply to this candidate.

**Related deep dive:** [Z-offset and compensation subsystem](../z-offset/README.md) — manual+dynamic offsets, mesh storage, boot/print lifecycle, scanning and thermal effects.

**Coordinate interpretation:** [nominal G-code Z → planned steps → bed-corrected motor steps, plus E logical timeline](coordinate-frames-and-extrusion.md). Bed-profile layer bounds and SenseOffset's executed-height minimum use nominal machine Z steps, not physically compensated motor positions.

## Problem being solved

A heat-bed scan supplies the bed's geometric shape. It cannot fully predict real nozzle-to-bed clearance at printing temperature: thermal expansion, offsets, nozzle differences and mechanical variability change the true gap. A very narrow first-layer gap creates strong extrusion resistance. DMS strain gauges infer **force** associated with extrusion; this is *not* a direct measurement of melt pressure and cannot uniquely distinguish insufficient gap from a clog, wrong temperature, material viscosity or excessive feed.

## Three different controls — do not conflate them

| System | Input | What it does | Where |
| --- | --- | --- | --- |
| [**SenseOffset**](sense-offset.md) | Fresh DMS force above selected P, with positive deposition evidence | Incrementally adds a **positive Z clearance offset**, with a maximum; never drives closer in response to low pressure | Current minimum of eligible executed model heights, with heat-bed compensation on |
| [**Bed-profile fade / ECMP**](z-compensation-and-ecmp.md) | Scanned XY mesh, detected layer height | Follow measured bed shape on first layer; gradually fade the variable correction to a common offset; compensate E material for layer-thickness changes | First layer through fade-out height |
| [**Adaptive M3912 start line**](automatic-start-line.md) | DMS force during priming | Temporarily reduces **travel speed and E extrusion** | Priming at nominal Z=0.35 mm |

[Digit Flow](coordinate-frames-and-extrusion.md#dms-speed-is-orthogonal-to-user-speed-override) reduces E amount at planning and XY-primary execution rate. [Digit-Z](../z-offset/thermal-and-force.md#elastic-hotend-deflection-and-digit-z) adds a reversible force-dependent Z adjustment when enabled. Emergency pause and stop use separate limits; [physical E inhibit and output ownership](../motion-timing.md#step-and-direction-ownership).

### Intended print sequence

1. Homing establishes the switch references. The selected mesh becomes effective after successful homing; homing preserves selected P.
2. The intended `M3912` prime runs at nominal Z=0.35 mm using short segments. It follows the scanned bed and uses the DMS speed and E brake. Its phase flag excludes the generated line from model-height learning and SenseOffset.
3. SenseOffset is a standard feature with a positive selected threshold, factory P7500 and legal range P500..11000. There is no AutoStart choice or M3909 activation command. The saved P/S pair and live P have distinct [settings and lifetime rules](sense-offset.md#settings-and-lifetime).
4. Actual execution of eligible ordinary flat XY/E deposition establishes SenseOffset's minimum within **0 < nominal Z < calibrated 1 mm**. Equal-height deposition may learn; higher deposition retains the minimum and live clearance without learning; a later lower eligible segment lowers the minimum and resets only transient clearance. Generated priming is excluded; [manual-line consequences](automatic-start-line.md#manual-start-lines) remain explicit.
5. Bed-profile fade and ECMP keep their own planned-layer policy in `Printer::layers`. Its provisional 1 mm fade start, learned layer and relief-derived fade span do not gate SenseOffset. Fresh force/deposition evidence and settled Z compensation independently govern any new clearance increment.

### Important units/state

| Name | Meaning |
| --- | --- |
| Pending layer in `Printer::layers` | Candidate Z layer after a Z move, pending positive extrusion |
| `layers.currentLayerSteps()` / `previousLayerSteps()` | Accepted current and previous planned layers |
| `layers.fadeStartSteps()` | Full bed-profile limit for fade / ECMP; independent of SenseOffset eligibility |
| `senseOffsetMinimum.minimumHeight()` | Lowest eligible ordinary model height actually activated by the executor; a lower activation requests transient SenseOffset reset |
| `bedMeshFadeEndSteps()` | Derived end of fade-out (start + 20 × current valid mesh relief), not independently stored |
| `bedMeshHighestZSteps()` | Mesh-derived baseline |
| `Printer::zOffset.effectiveSteps()` | Calibrated reference + manual menu Z adjustment + live SenseOffset, converted to whole steps |
| `Printer::extrusionCompensation.ratio()` | Geometric extrusion correction from changing layer thickness |
| `digitCompensation.feedrateFactor()` / `extrusionFactor()` | Pressure-dependent feed and extrusion multipliers for Digit Flow |

Positions named *Steps* are integer steps in their named coordinate space, not necessarily actual motor position. Layer bounds are nominal planned Z steps. SenseOffset and manual Z offsets are in **µm**, DMS force in **digits**. See the [coordinate ledger](coordinate-frames-and-extrusion.md) and [offset ledger](../z-offset/offset-ledger.md).

### Priming and consecutive prints

`M3912` identifies the generated prime through its phase flag. The ordinary layer detector can learn a model layer at 0.352 mm or at the priming height of 0.35 mm. [M3912 implementation](m3912-state-boundary.md)

### USB print start

An ordinary serial move can start the print-job phase with whichever references the machine currently holds. Homing establishes a fresh mechanical reference; the selected measured mesh or flat fallback becomes active after successful homing. Z homing retains its bed-profile layer/ECMP reset and provisional 1 mm fade start. It retires old SenseOffset height/evidence and transient clearance, while preserving selected P. Neither print admission nor an idle gap selects P again. Accepted Stop, regular completion and a fully successful settings load restore selection from the saved default; pause/resume and G28 preserve it. Any subsequent learning must satisfy the current minimum, context, fresh-evidence and settled-Z conditions.

At the end of the print, `M3079` runs the output move and disables the steppers and bed compensation. It is not one of the removed automatic filament programs: **M3913/M3914 are retired in #117**, including their menus and exclusive state. Manual extruder motion and preheat remain. [Owner retirement](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/coordination/tasks/Task0032-filament-retirement.md). A later `G28` reinitializes the bed-profile layer state, but does not itself begin a new P selection.

For stop/pause ownership and physical E settlement see [motion timing](../motion-timing.md#step-and-direction-ownership); the earlier consecutive-print analysis remains a [historical lifecycle finding](../z-offset/lifecycle-and-findings.md#finding-f3-partially-fixed-consecutive-print-lifecycle). Continue with [SenseOffset](sense-offset.md), [fade-out / ECMP](z-compensation-and-ecmp.md), [M3912](automatic-start-line.md), [test scenarios](test-scenarios.md), [history](history.md).
