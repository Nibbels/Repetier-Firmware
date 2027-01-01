# Coordinate frames, bed-profile fade-out and the extrusion timeline

> Candidate source `0de751f`, 2026-12-01; [evidence scope](../motion-timing.md#performance-measurements-and-acceptance). The numeric drift tables below are historical host replays with binary32 floats and simulated motors, not remeasured hardware position. [Archived original context](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/first-layer-control/coordinate-frames-and-extrusion.md).

## Z: four different layers of meaning

1. **Theoretical slicer G-code**: `G1 Z0.20` requests a nominal layer height in the G-code's current work origin and G90/G91 mode, in millimetres (G20 retired/rejected). This number is not necessarily physical Z motor steps.
2. **Uncompensated planned firmware position.** `Printer::queueGCodeCoordinates()` converts units and subtracts the work-origin offset in absolute mode. The planner rounds the float target with `prepareDestinationSteps(Z_AXIS)` and records the resulting integer in `CartesianPlanner`. `Printer::zMotion.nominalSteps()` tracks execution. The learned `g_min` and `g_max` use the nominal planned steps.
3. **Compensation and motor position.** `BedCompensation` uses executing nominal Z and planned layer bounds to determine the bed correction and ECMP. `recalculateZCompensation()` adds `Printer::zOffset.effectiveSteps()`, then publishes the Z target and ECMP ratio together. The former force-dependent Digit-Z addition is retired. `ZMotion` accounts for the applied correction and actual motor pulses while enforcing the travel rules. [current Z step execution](../motion-timing.md#planner-and-executor-boundary)
4. **Real nozzle-to-bed clearance and printed geometry** combine nominal Z motion, actual compensation motor steps, direct Z moves, physical thermal drift and the real bed surface.

The layer detector and fade calculation use nominal Z. Manual direct moves can change nozzle clearance independently of that value.

## Why segment rounding cannot accumulate in XYZ

For a fixed calibration, define `P(i)` as the rounded integer endpoint of segment `i`. The planner queues `P(i) - P(i-1)`. Adding those deltas cancels the intermediate endpoints and leaves `P(last) - P(start)`. Returning to the same represented target therefore returns to the same nominal step, regardless of segment size and direction. Homing and print cancellation set the queued endpoint and executing position together. [Planner](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/motion.cpp#L117-L210) · [coordinate and stop publication](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/Printer.cpp)

The previous planner repeatedly added step-sized distances to an XYZ float. The float could drift relative to the integer pulse total. A half-step target could also shift on a later move that left the target unchanged.

| Host replay | Previous planner | Integer endpoints |
| --- | --- | --- |
| Z0 to Z200 in 0.001 mm targets, then one move to Z0, at 1,280 steps/mm | 459 steps from zero | 0 steps from zero |
| Z at 2.5 steps, followed by Y moves | Z shifted from step 3 to step 2 | Z stayed at step 3 |

Relative moves keep the rounding remainder from each float addition and fold it into later updates. Absolute axis targets clear that axis's remainder. The XYZ planner still rounds the float target once per endpoint. E uses the difference between both parts of its logical target before applying flow. [Coordinate update](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/Printer.cpp) · [Planner](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/motion.cpp#L117-L210)

| Relative G-code replay | Previous accumulation | With the remainder |
| --- | --- | --- |
| 200,000 × Z0.0005, then Z−100 at 1,280 steps/mm | +0.2253 mm in the target, 288 steps from zero | About +0.00000475 mm in the target, 0 steps from zero |
| 100,000 × E0.008 at 280 steps/mm and 100% flow | 223,903 base steps | 224,000 base steps |

The Z residual reflects the precision of each parsed binary32 input. Actual motor position also depends on the configured limits, direct moves, compensation and the motor following its pulses.

`WobbleCorrection` owns the profile and the XY correction applied at the step endpoint. Omitted axes and relative moves use the retained target in millimetres. E-only moves reuse the queued XY correction, and homing or setting an explicit machine X/Y target clears the correction on that axis. The software limit constrains the retained target and the corrected endpoint independently. [WobbleFix](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/WobbleCorrection.h). Retain its intentional 5 mm Z-period correction of lateral displacement; zero amplitudes disable it. See [owner policy](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/AGENTS.md#3-engineering-and-resource-policy). Hardware phase/amplitude benefit and surface quality are open.

## What `g_min` and `g_max` really mean

`PrintLine::prepareQueueMove()` reports the planned move to `Printer::layers`. Positive extrusion along an XY path confirms a candidate created by a Z move. Pressure recovery without XY leaves the candidate pending. With no tracked layer, an XY extrusion move can also establish the first layer at the same nominal Z. The first confirmed model layer below 1 mm defines the learned fade start (also renewed on a descent in that region); it is not the current layer at all subsequent heights. The equations call the two boundaries `g_min` and `g_max`. [Layer state](../../Repetier/PrintLayers.h)

```text
g_min = layers.fadeStartSteps()
g_max = g_min + (bedMeshHighestZSteps() - bedMeshLowestZSteps()) * 20
```

- **`g_min` = provisional calibrated 1 mm, then the recognized near-bed first model layer's nominal planned Z** (not the distance from the *physically uneven* bed at every XY point). Full bed-shape following extends through that nominal layer.
- **`g_max` = the nominal Z at which XY-dependent bed-shape variation has completely faded**. It depends on mesh relief, not a fixed number of model layers.
- These are **boundaries in the *input* nominal Z frame**, not Z corrections themselves or already-compensated physical positions. They are expressed in motor **steps**, not mm or raw G-code strings. Only the fade start is stored; the end is derived.
- Before layer learning, the provisional start is `int32_t(Z_steps_per_mm)` and the confirmed layer is zero. The same fixed factor 20 sets the span before and after learning. See [the authoritative fade rule and proof status](z-compensation-and-ecmp.md#why-g_min-and-g_max-are-dynamic).
- The `M3912` phase flag suspends learning while generated prime moves are queued. The model can establish a first layer at the same height as the prime.

### Why the model can become physically higher in bed valleys

Let `B(x,y)` be the interpolated mesh correction and `O = bedMeshHighestZSteps() = max(mesh values)`. The code also stores `bedMeshLowestZSteps() = min(mesh values)`. Because `B <= O`, fading from `B` to `O` makes the correction at local bed valleys increase toward the common flat plane:

```text
C(x,y,z) =
  B(x,y)                                          z <= g_min
  O + (B(x,y)-O)*(g_max-z)/(g_max-g_min)           g_min < z < g_max
  O                                               z >= g_max
```

Example with 2560 Z steps/mm, first layer 0.20 mm, mesh minimum −100 steps and maximum +100 steps:
- `g_min=512 steps` (=0.20 mm).
- `g_max=512+(100-(-100))*20=4512 steps` (1.7625 mm), so fade span is 1.5625 mm.
- At a bed location `B=-100`, the correction progresses from −100 at first layer through 0 halfway to +100 above max. **The top above this local bed point is lifted by 200 steps ≈0.0781 mm relative to the original local bed-following plane.**
- At `B=O=+100`, no such extra local lift is needed. The resulting upper print surface is level relative to the chosen common mesh reference.

This validates the user's qualitative point: **printing flat layers over a locally depressed bed area can require additional deposited material and extra height relative to the local bed**. It does *not* mean that every dimension or every XY location universally grows by the same absolute amount: it depends on how the mesh is referenced, Z-offsets, and the local bed relief.

### Why ECMP exists

As `C(x,y,z)` changes during fade-out, the true vertical separation between successive deposited layers is not always just the slicer's nominal layer height. The firmware's *geometric E material compensation* (`Printer::extrusionCompensation.ratio()`) inserts extra E stepping so that these stretched layers are filled instead of under-extruded. In the example the nominal fade slope is 200 / 4000 = **0.05 (5%)**. This is why the original `*20` factor was chosen. The actual code includes special handling at the first and last fade boundaries.

**Important:** ECMP is geometric and independent of **Digit Flow**, which adjusts E volume in response to extrusion force. Keep ECMP and live SenseOffset separate when changing the fade equation; the retired Digit-Z term is no longer an input.

## E: logical coordinate is not physical filament pushed

For absolute-E G-code, the slicer's **logical E timeline** gives a requested change in filament length. `ExtrusionPlanner` compares the requested position with its last queued logical E, applies the flow multipliers and computes base E steps with fractional carry in `[-0.5, 0.5)`. The motion planner initializes each segment's pulse accumulator, including reused queue slots. Motion direction and distance use the resulting integer step count. ECMP can add forward demand for [positive queued XY deposition](z-compensation-and-ecmp.md#geometric-material-compensation-ecmp) in Timer1 and Advance changes the pressure lead. Neither changes the slicer's logical E timeline. Both Advance modes emit physical E through the same ExtrusionOutput / Timer0 COMPA writer; see [physical E ownership](../motion-timing.md#step-and-direction-ownership). [Extrusion quantization](../../Repetier/ExtrusionPlanner.h)

`G92 E` sets both the destination and queued logical E coordinates and clears their millimetre remainders. The fractional motor-step carry survives, so setting a fractional E origin followed by a move to the same E value produces zero new base pulses. A push followed by an equal undo at an exact half-step also returns to the same count with constant flow. [G92 dispatch](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/GCodeCommands.cpp#L36) · [logical position](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/GCodeMotion.cpp#L90-L110)

### Arithmetic test: restore the logical timeline

Suppose the slicer is at absolute `E10`, then calls `M3912`, whose internal priming commands end near logical `E50`. The slicer's next move is `E11`.

| End of M3912 | Next slicer E11 interpreted as | Result |
| --- | --- | --- |
| Old implementation before 5f848c9: force logical E0 | +11 E units | **Wrong if M3912 was called after E10** |
| Patched M3912: restore entry logical E10 | +1 E unit | **Correct** |
| Conventional start script: entry E0, next slicer command E1 | +1 E unit | Both reset-to-E0 and restore-entry-E0 produce the correct result |

At entry, M3912 waits for queue and Z compensation (not necessarily full physical E drain with Advance), saves the incoming logical E and its millimetre remainder, and primes on its own E0 timeline. After a settled queue/Z wait it restores logical E with its remainder and fractional step accounting; E mode is restored on exit. On an unsettled/cancelled wait the snapshot is not restored over the stop handler's E0. See the [transaction ledger](m3912-state-boundary.md#cacherestore-ledger). [Save and restore](../../Repetier/StartLine.cpp)

In relative E mode, firmware-generated absolute E coordinates remain internal to the masked prime-coordinate helper in `StartLine.cpp`; restoring logical E is still harmless and preserves later G-code interpretation. Retracts cause occasional decreases in the logical E timeline, but do not invalidate this model.

## DMS speed is orthogonal to user speed override

This is the authoritative factor-ordering reference. DMS force is not a direct melt-pressure measurement. The foreground DigitCompensation filter uses a first-order recurrence (1/4 new sample, 3/4 previous state), with carried remainder, and publishes two reduction-only factors when bed compensation is active and executing nominal Z is above the first-layer fade-start boundary, or the M3912 phase is active.

| Factor | Range / placement |
| --- | --- |
| M220 speed override | 25..500%; incorporated in ordinary-host modal feed before nominal rate admission, not applied again at execution. |
| M221 user flow | 33..300%; multiplies E geometry before quantization and primary-axis selection. |
| DigitFlow E amount | 30..100%; M3911 E setting is -70..0 percent change. Applied to newly planned E with M221. |
| DigitFlow path speed | 5..100%; M3911 F setting is at most -95..0 percent change and coupled to E amount. XY-primary queued executor consumes reciprocal Q10 interval scale S=1024..20480, zero sentinel neutral; target integer rate floor(f_nominal*1024/S). Speed factor slews by at most 0.01 per accepted update. |

For a configured minimum amount A=100+E (integer percent), minimum speed percentage is ceil(500/A). Example A=30 requires speed >=17%, not 5%; DMS-only nominal steady E-throughput >=5%. This is a configuration bound, not a lower bound during ramps, pressure inhibit, stops, quantization or starvation, and not a rule to accelerate a safety-limited move. The factors never increase motion or E beyond the user's unregulated request. ECMP and Advance remain separate geometric and lead-demand mechanisms. M3912's explicit internal feed is not necessarily scaled by M220 like host G1; see [priming options](automatic-start-line.md#how-pressure-changes-flow-vs-speed).

[DigitCompensation](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/DigitCompensation.h) · [M3911 handler](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/GCodeMotion.cpp#L379-L417) · [M221 ingress](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/Commands.cpp#L260-L266) · [E geometry](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/motion.cpp#L149-L184) · [queued reduction](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/StepExecutor.cpp#L638-L669) · [numeric contract](../motion-timing.md#operating-domain).

## Two fractional E-step accumulators also cross the priming boundary

- `Printer::extrusionPlanner.stepRemainder()` is the **sub-step remainder** from mapping logical E movement (with menu flow and dynamic DMS flow multipliers) into integer motor steps during queue planning.
- `Printer::extrusionCompensation.remainderUnits()` is the **sub-step remainder** from adding geometric ECMP extrusion during step execution.

Both remainders are saved and restored on settled M3912 completion; authoritative [transaction ledger](m3912-state-boundary.md#cacherestore-ledger). Hardware validation remains necessary.

## Full bed following during the normal priming line

M3912 resets layer tracking and the provisional fade start to calibrated 1 mm at entry and exit. At its nominal 0.35 mm priming height the valid mesh is followed fully, and geometric fade ECMP is zero. The separate DMS speed/E brake remains active; the retired Digit-Z term contributes no force-following Z demand. This statement concerns the normal priming height, not arbitrary approach/output moves. Physical first-layer quality remains unverified.

[ECMP percent during fade](../../Repetier/BedCompensation.h) · [additional E-step admission](../../Repetier/StepExecutor.cpp) · [fractional E rounding](../../Repetier/ExtrusionPlanner.h).

## Elastic Digit-Z correction during priming

Digit-Z is retired on all four builds. It formerly added a bounded elastic-deflection estimate during priming, following filtered force as load rose and fell; the complete formula, dynamic-response doubts and restoration state are in the [feature record](../z-offset/digit-cmp-flash-reserve.md). M3912 still enables its independent Digit Flow brake and suspends new SenseOffset accumulation. No automatic force reference is selected by the current start line.

## Sources

- [G-code transform and origin handling](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/Printer.cpp)
- [Nominal position](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/ZMotion.h) · [layer recognition](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/motion.cpp#L190-L210)
- [Fade and ECMP](../../Repetier/BedCompensation.h) · [Mesh interpolation and extrema](../../Repetier/BedMesh.cpp)
- [Actual E-step multiplier](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/motion.cpp#L149-L168) · [ECMP admission](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/StepExecutor.cpp#L867-L903)
- [Logical E reset](../../Repetier/Printer.h), [M3912 entry and exit](../../Repetier/StartLine.cpp)
- [User speed/flow overrides](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/Commands.cpp) · [runtime XY timing](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/StepExecutor.cpp#L638-L669)
- [Retained filter and Digit Flow state](../../Repetier/DigitCompensation.h), [current Z correction publication](../../Repetier/BedMesh.cpp), [retired Digit-Z](../z-offset/digit-cmp-flash-reserve.md)
