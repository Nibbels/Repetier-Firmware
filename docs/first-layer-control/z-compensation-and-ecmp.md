# Bed-profile following, dynamic fade-out, ECMP and layer tracking

**Coordinate frames and physical geometry:** [how nominal slicer coordinates become the compensated Z surface, why valleys require additional height/material](coordinate-frames-and-extrusion.md).

After successful homing all axes use the selected bed reference. Off and
unmeasured slots have zero geometric correction at every Z, including Z0,
and zero geometric E correction. The fade end equals the fade start.
During either scan, homing and all scan-owned moves run with compensation
suspended. [Mesh lifecycle and operator commands](../z-offset/scans-and-persistence.md#flat-reference-after-homing)

## Bed-scan profile vs absolute offset

`BedCompensation::calculate()` takes the executing nominal Z, the planned layer and fade bounds, the mesh maximum and a reader for the local XY bed depth. It returns a Z correction in steps and the geometric extra extrusion per queued E step. Define `B(x,y)` as the local mesh correction and `O=bedMeshHighestZSteps()` as the common bed-profile offset.

| Height | Bed-profile behavior |
| --- | --- |
| `0 <= Z <= fadeStartSteps()` | Full XY-dependent scanned-bed correction to preserve nozzle gap |
| `fadeStartSteps() < Z < fadeEndSteps()` | Linearly fade XY-dependent variation toward baseline |
| `Z >= fadeEndSteps()` | Common bed-profile offset |

In the middle region the conceptual calculation from source is:

```text
C(x,y,Z) = O + (B(x,y)-O) * (Zmax-Z)/(Zmax-Zmin)
```

The mesh reader runs within the bed-profile region and during the last ECMP crossing. Later layers use the common offset. At `Z = 0` the full-profile region adds a 13-step clearance. Negative nominal Z uses the common offset plus that clearance. `recalculateZCompensation()` adds the effective Z offset to the result and publishes the Z target and ECMP ratio together under interrupt protection. [Digit-Z](../z-offset/digit-cmp-flash-reserve.md), the former extra force-dependent term, is retired. Physical endstop limits apply to the resulting motion.

## Why g_min and g_max are dynamic

**Integrated development behavior, not release-qualified.** The old independent 0.33–10 mm defaults are removed by [3234051](https://github.com/Nibbels/Repetier-Firmware/commit/3234051d96261c4084d6dc721015c37b85ea9c21). At construction and tracking reset the provisional start is one calibrated millimetre (`int32_t(Z_steps_per_mm)`); the confirmed layer is still zero. The valid mesh supplies the end on demand, including before the first recognized layer. `BedMesh.cpp` does not apply mesh correction/ECMP to an unavailable mesh. The LCD accessor returns the start as the end when no mesh is available. See the [actual CI and resource evidence](../../coordination/tasks/Task0032.md#b-latest-verified-ci-checkpoint--2026-12-01).

`PrintLayers` detects model layers as the planner queues moves.

1. A Z change proposes a candidate. Returning to the current layer clears the candidate.
2. A positive planned E step count together with X or Y motion confirms the candidate and shifts the former current layer to the previous layer. A stationary unretract or a Z/E move without XY leaves the proposed height unconfirmed. This lets a return from a Z hop cancel the candidate even when pressure was restored at the top. The first XY extrusion at a positive Z can also establish a layer, including at the height of its `M3912` prime.
3. A descent within the first millimetre clears the previous layer. The first confirmed layer below 1 mm defines the fade start and the mesh relief defines its span.

```text
fade start = calibrated 1mm in steps until recognized first near-bed model layer
fade end = fade start + (maximum mesh value - minimum mesh value) * 20
```

The multiplier **20 is a fixed design constant**, not a runtime, EEPROM, menu or G-code setting ([owner clarification](https://github.com/Nibbels/Repetier-Firmware/pull/117#issuecomment-7316482737); [current PrintLayers source](../../Repetier/PrintLayers.h)). Keep 20 unless a separately measured improvement justifies a deliberate fixed replacement. For a valid mesh of nonzero relief R, ordered representable coordinates and interpolated depth within its extrema, both the provisional and learned fade span are 20R. Exact ECMP is `(O-B)/(20R)` times a fraction in [0,1] at a layer crossing; hence nominally at most +5%. A flat mesh has zero geometric ECMP. The widened integer products and calibrated coordinate admission are integrated and qualified on the development branch (see [Task0032 checkpoint](../../coordination/tasks/Task0032.md)). Manual mesh shifts must fit the signed 16-bit cell range. The full bed scan saves its measured grid directly. The separate Z-offset scan checks the shifted mesh bounds and reloads the stored mesh if its shift overflows. **The numerical admission proof is not yet closed:** host arithmetic indicates maximum 419430 Q23 units, subject to linked AVR rounding and all geometry/calibration premises. Do not use this as a certified admission bound yet. The general ECMP owner still permits a 100% stress ratio. The stress case does not justify blanket-halving E feed. Preserve boundary and abnormal-case behavior.

**Crucial:** this detector runs during **queue planning**. The pressure controller uses **current executed Z steps**. Resetting/changing shared boundaries at an inappropriate time can affect already executing segments.

## Geometric material compensation (ECMP)

Following an uneven first-layer surface then gradually printing flat upper layers alters the *physical layer thickness* at a given XY location. To maintain material deposition, the firmware computes an extra extrusion ratio from the interpolated mesh, `g_min`, `g_max` and the accepted current and previous layer heights. First and last layers crossing a fade boundary have special interpolation.

The foreground rounds the ratio to units of 2⁻²³ and caps it at one extra pulse per base step. [Timer1](../../Repetier/StepExecutor.cpp) applies ECMP to **positive queued E steps on a segment with X or Y motion**. The check is per segment, so an E slot between two XY edges still contributes. A simultaneous Z move does not disable compensation. Pure E moves, Z/E moves without XY, negative E even during a wipe, and direct moves leave the [fractional carry](../../Repetier/ExtrusionCompensation.h) unchanged.

A slicer retract relieves nozzle pressure during a travel move. Its stationary reprime can occur at a different mesh depth. Applying the two local ratios to these moves would change the material balance on each repetition. The slicer's base amounts, flow factors and Advance retain their separate roles. Positive E while moving in XY is treated as deposition because a G1 carries no independent signal for the end of a reprime.

For each eligible step the executor adds the published ratio to the carry under the existing lock. If the sum reaches a whole step, it subtracts one unit step and books one extra forward step. The carry stays in [0, 1). The joint admission still reserves up to two pulses. Both Advance modes use the [same physical E writer](../motion-timing.md#step-and-direction-ownership) in Timer0 COMPA.

[Digit Flow](coordinate-frames-and-extrusion.md#dms-speed-is-orthogonal-to-user-speed-override) reacts to force; it is not ECMP and does not change the mesh geometry.

## Planning past the last fade layer

For ascending layers the planner remembers the two confirmed Z heights that straddle the upper boundary, including an exact landing. Later planning can advance the live layer pair while the previous XY path is still running. At each compensation update the executing nominal Z selects the saved pair from the boundary through the upper height of that crossing. Above that height the last surcharge ends. The overlap calculation still uses both heights, including for a partial crossing. Below the boundary the ordinary fade calculation is unchanged.

This uses eight bytes per printer. A confirmed descent, a tracking reset or clearing the confirmed layers invalidates the pair. A hop with pressure restoration alone leaves it intact. The rule assumes a stable mesh and an ascending print through the fade. It cannot replay an earlier object's geometry after a queued descending deposition has reset the pair. The periodic refresh can still lag a change of position. This mechanism neither synchronizes refresh with every E step nor changes the planned layer values used by the display and Digit Flow.

## Interaction with M3912 and lifecycle

`M3912` resets layer tracking at entry and exit. Its phase flag bypasses the layer detector while queuing generated priming moves. Z homing also resets the provisional start and tracking after disabling bed compensation. EEPROM motion finalization resets tracking using the loaded Z calibration. Disabling the Z stepper clears the confirmed current and previous layers and restores the provisional start, but retains the pending candidate.

An untested fork's RF2000v2-only reset-after-M3912 is not backed by model-specific differences in this shared algorithm. The *when* of resetting boundaries (particularly **before** priming) matters more than the model name.

## Source

- [Layer detector and dynamic boundaries](../../Repetier/PrintLayers.h)
- [Fade interpolation and material correction](../../Repetier/BedCompensation.h)
- [Offset composition and publication](../../Repetier/BedMesh.cpp)
- [Stepper E compensation](../../Repetier/StepExecutor.cpp)
- [M3912 reset](../../Repetier/StartLine.cpp)
- [Z-stepper and position owner](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/ZMotion.h) · [Z homing](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/Homing.cpp#L213-L288)
- [RF1000](../../Repetier/RF1000.h) · [RF2000 family](../../Repetier/RF2000.h)
