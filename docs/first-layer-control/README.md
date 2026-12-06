# First-layer pressure, scanned-bed correction and priming

> **Candidate source review, 2026-12-01.** PR #117 at `0de751f`, with owner rules at `2e89bbc`. Shared across RF1000, RF2000, RF2000v2 and RF2000-X44. [Exact tested merge, evidence and open timing obligations](../motion-timing.md#performance-measurements-and-acceptance). Not a firmware/hardware release.

**Related deep dive:** [Z-offset and compensation subsystem](../z-offset/README.md) — manual+dynamic offsets, mesh storage, boot/print lifecycle, scanning and thermal effects.

**Coordinate interpretation:** [nominal G-code Z → planned steps → bed-corrected motor steps, plus E logical timeline](coordinate-frames-and-extrusion.md). In particular, learned `g_min`/`g_max` are nominal planner Z steps, not physically compensated machine positions.

## Problem being solved

A heat-bed scan supplies the bed's geometric shape. It cannot fully predict real nozzle-to-bed clearance at printing temperature: thermal expansion, offsets, nozzle differences and mechanical variability change the true gap. A very narrow first-layer gap creates strong extrusion resistance. DMS strain gauges infer **force** associated with extrusion; this is *not* a direct measurement of melt pressure and cannot uniquely distinguish insufficient gap from a clog, wrong temperature, material viscosity or excessive feed.

## Three different controls — do not conflate them

| System | Input | What it does | Where |
| --- | --- | --- | --- |
| [**SenseOffset**](sense-offset.md), `M3909` | DMS force above limit | Incrementally adds a **positive Z clearance offset**, with a maximum; never drives closer in response to low pressure | Eligible near-bed first-layer Z only, with heat-bed compensation on |
| [**Bed-profile fade / ECMP**](z-compensation-and-ecmp.md) | Scanned XY mesh, detected layer height | Follow measured bed shape on first layer; gradually fade the variable correction to a common offset; compensate E material for layer-thickness changes | First layer through fade-out height |
| [**Adaptive M3912 start line**](automatic-start-line.md) | DMS force during priming | Temporarily reduces **travel speed and E extrusion** | Priming at nominal Z=0.35 mm |

[Digit Flow](coordinate-frames-and-extrusion.md#dms-speed-is-orthogonal-to-user-speed-override) reduces E amount at planning and XY-primary execution rate. [Digit-Z](../z-offset/thermal-and-force.md#elastic-hotend-deflection-and-digit-z) adds a reversible force-dependent Z adjustment when enabled. Emergency pause and stop use separate limits; [physical E inhibit and output ownership](../motion-timing.md#step-and-direction-ownership).

### Intended print sequence

1. Use `G28` to establish the switch references. The selected mesh becomes effective after successful homing.
2. `M3912` primes at nominal Z=0.35 mm using short segments. The prime follows the scanned bed and uses the DMS speed and E brake. The active priming flag suspends layer learning and SenseOffset.
3. Enable SenseOffset with `M3909` after the start line. For a manual line, turn off SenseOffset AutoStart to control when force learning begins.
4. `Printer::layers` learns the first model layer when planned positive extrusion confirms a new Z or when the first XY extrusion begins at the current Z. The first recognized positive model layer below 1 mm replaces the provisional 1 mm fade start. The fixed multiplier 20 and current mesh relief set the fade span.
5. Full scanned-bed tracking and the bounded SenseOffset controller operate near that real layer. Higher up, bed-profile variation fades away while corresponding E-material correction helps maintain suitable deposited volume.

### Important units/state

| Name | Meaning |
| --- | --- |
| Pending layer in `Printer::layers` | Candidate Z layer after a Z move, pending positive extrusion |
| `layers.currentLayerSteps()` / `previousLayerSteps()` | Accepted current and previous planned layers |
| `layers.fadeStartSteps()` | Full bed-profile limit **also used to gate SenseOffset** |
| `bedMeshFadeEndSteps()` | Derived end of fade-out (start + 20 × current valid mesh relief), not independently stored |
| `bedMeshHighestZSteps()` | Mesh-derived baseline |
| `Printer::zOffset.effectiveSteps()` | Manual menu Z offset + SenseOffset (converted from micrometres to steps) |
| `Printer::extrusionCompensation.ratio()` | Geometric extrusion correction from changing layer thickness |
| `digitCompensation.feedrateFactor()` / `extrusionFactor()` | Pressure-dependent feed and extrusion multipliers for Digit Flow |

Positions named *Steps* are integer steps in their named coordinate space, not necessarily actual motor position. Layer bounds are nominal planned Z steps. SenseOffset and manual Z offsets are in **µm**, DMS force in **digits**. See the [coordinate ledger](coordinate-frames-and-extrusion.md) and [offset ledger](../z-offset/offset-ledger.md).

### Priming and consecutive prints

`M3912` identifies the generated prime through its phase flag. The ordinary layer detector can learn a model layer at 0.352 mm or at the priming height of 0.35 mm. [M3912 implementation](m3912-state-boundary.md)

### USB print start

Use `G28` at the start of a USB print to establish a fresh mechanical reference. An ordinary serial move can start the print-job phase with whichever references the machine currently holds. The selected measured mesh or flat fallback becomes active after successful homing. Z homing establishes the unlearned 1 mm fade start in calibrated Z steps; the end is derived from the valid mesh. `currentLayerSteps()` remains zero until a model layer is confirmed. It clears layer tracking, geometric extrusion correction, live SenseOffset and the SenseOffset sample window. SenseOffset can start again through AutoStart at print admission or through `M3909` after priming.

At the end of the print, `M3079` runs the output move and disables the steppers and bed compensation. It is not one of the removed automatic filament programs: **M3913/M3914 are retired in #117**, including their menus and exclusive state. Manual extruder motion and preheat remain. [Owner retirement](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/coordination/tasks/Task0032-filament-retirement.md). The next `G28` initializes the first-layer state even when the previous print ended before reaching `M3079`.

For stop/pause ownership and physical E settlement see [motion timing](../motion-timing.md#step-and-direction-ownership); for consecutive prints without Z homing see [open lifecycle finding](../z-offset/lifecycle-and-findings.md#finding-f3-partially-fixed-consecutive-print-lifecycle). Continue with [SenseOffset](sense-offset.md), [fade-out / ECMP](z-compensation-and-ecmp.md), [M3912](automatic-start-line.md), [test scenarios](test-scenarios.md), [history](history.md).
