# Offset ledger: meaning, units, persistence and consumers

## Firmware-level offset accounting

| Term | Unit | Persistence | Writer / update | Consumer / effect |
| --- | --- | --- | --- | --- |
| `Printer::zOffset.manualMicrometers()` | µm, signed `int32_t` | **Internal MCU EEPROM** zone field `F_RF_Z_OFFSET` | EEPROM initialization / admitted field edit, `M3006 S<um>` / `Z<mm>`, Z-offset menu and keys, `M3902 Z0` | Manual portion of the effective offset |
| `Printer::zOffset.senseMicrometers()` | µm, nonnegative `int16_t` | **RAM only**, starts at 0 on boot | Force-based learning, Mod Menu Bed UP, Z homing and compensation-off cleanup | Adds clearance to the manual offset |
| `Printer::zOffset.effectiveSteps()` | Z motor steps | Derived RAM | `ZOffset` computes it from both inputs and the current Z steps/mm | Added to the print Z compensation target |
| `WorkingBedMesh::cells_[x][y]` | signed Z motor steps (header XY in other units) | Working RAM; saved separately to **external I²C EEPROM** mesh sector | Heat-bed scan, Z-offset scan M3900, M3902 mesh manipulation, mesh load | Interpolated bed topography `B(x,y)` |
| `bedMeshHighestZSteps()` | steps | Derived RAM from maximum mesh value, *not* a separate user offset | `WorkingBedMesh::updateExtents()` on mesh load/edit | Baseline `O` at and above fade end |
| `bedMeshLowestZSteps()` | steps | Derived RAM from minimum mesh value | Same mesh-extrema routine | Sets fade span with `bedMeshHighestZSteps()` |
| `Printer::layers.fadeStartSteps()` | nominal Z steps | RAM, calibrated 1 mm until learned from the first near-bed model layer | `PrintLayers` on planning, homing, EEPROM load and microstep changes | Full bed-following limit, SenseOffset low-Z gate, Digit Flow high-Z gate |
| `bedMeshFadeEndSteps()` | nominal Z steps | Derived, not stored: start + 20 × current valid mesh relief | `PrintLayers` formula / `BedMesh` extrema | End of scanned-profile fade and ECMP transition |
| `Printer::digitCompensation.filteredDigits()` | signed force digits | RAM | Foreground DMS filter | Optional additional force-dependent Z target term |
| `ZMotion` correction target and applied correction | Z motor steps | RAM/live stepper state | Bed and DMS calculation publishes the target. `ZMotion` updates the applied correction. | Applied correction can lag behind the target during motion |

### Simplified formula for printing (normal Z >= 0)

Let `z` be the executing nominal Z in motor steps, `B(x,y)` the interpolated mesh value, and `O=bedMeshHighestZSteps()`. The bounds `a` and `b` are `layers.fadeStartSteps()` and the derived `bedMeshFadeEndSteps()`.

```text
BedPart =
  B(x,y)                                    if z <= a
  O + (B(x,y)-O)*(b-z)/(b-a)                if a < z < b
  O                                         if z >= b

EffectiveOffsetSteps =
  trunc((manualMicrometers + senseMicrometers) * Z_steps_per_mm / 1000)

CompensationTarget =
  BedPart + EffectiveOffsetSteps
  + optional Digit-Z correction
  + application-specific bounds/special cases
```

This formula describes the compensation target. Endstop constraints and the executing movement determine the resulting motor position. The implementation handles negative Z, zero-height clearance, and disabled compensation. [Bed correction](../../Repetier/BedCompensation.h) · [Target publication](../../Repetier/BedMesh.cpp)

**Sign:** positive menu Z offset / positive SenseOffset raises nozzle-to-bed clearance by moving the bed away in printing convention. An edit to a mesh shifts the baseline and may change clearance without changing the menu Z-offset.

## Operator's intended live transfer

The authoritative [DOWN→UP transfer procedure, examples and edge cases](history-and-workflows.md#the-buttons-and-their-direction-matter) describe the 5 µm per-pair operation. Ordinary menu editing and `M3006` set the manual value and preserve the live portion.

## Examples of 'same look, different stored state'

- A +50 µm manual offset plus +30 µm SenseOffset produces a nominal **+80 µm derived static correction**.
- `M3902 Z0` can move the +50 µm *manual portion* into the active RAM mesh and set the saved menu offset to zero. If the mesh is then successfully saved in external EEPROM, the effective baseline is approximately unchanged (subject to step rounding and scan limits).
- If the menu offset is zeroed/persisted but the RAM mesh **is not saved**, reboot restores zero manual offset and the old external mesh. The nozzle gap is now missing the transferred +50 µm. This is a **real non-atomic persistence mismatch**, not random mechanical expansion.
- For `M3902 Z0`, the mesh shift uses the manual portion and the +30 µm remains live.

## EEPROM zones and steps/mm

The MCU zone field `F_RF_Z_OFFSET` contains the signed manual micrometre value. `EEPROM::storeManualZOffset()` persists that field. On boot the live offset starts at zero; applying the ZOffset block uses the current Z calibration and recomputes the sum. `M501` and `M500` are retired. `M206` is a validated, whitelisted field edit, **not** a global reload; the address/type must come from the current M205 inventory, not from a legacy address. A manual offset field edit preserves the live component in the setter, but ordinary M206 admission requires idle motion and heaters off. Motion-block edits additionally disable steppers, revoke homed state and finish motion reconfiguration; geometry edits invalidate stored meshes. Full initialization/default restore and the motion reconfiguration path refresh the combined offset and reset tracking and the provisional 1 mm start.

Historical regression: +50 µm manual and +30 µm live at 1,280 steps/mm produce trunc(80 × 1.28) = 102 steps rather than the old erroneous 64. This is a calculation/example, not a new replay or an instruction to reload during printing. The timer consumes the published compensation target.

[Zone runtime](../../Repetier/EepromZoneRuntime.cpp#L247-L295) · [Live zone application](../../Repetier/EepromZoneLive.cpp#L204) · [Motion finalization](../../Repetier/EepromZoneLive.cpp#L282-L294) · [M205/M206 inventory](../../Repetier/EepromZoneHostFields.h#L40-L57) · [Historical reload regression](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/z-offset/offset-ledger.md#eeprom-reload-and-stepsmm) · [Existing host test](../../tests/z-offset.cpp).

## Code paths

- [Mod Menu buttons](../../Repetier/UiActions.cpp) and [M3006](../../Repetier/GCodeMotion.cpp) edit the manual and live values through the owner.
- [M3902 Z0](../../Repetier/BedMeshCommands.h) transfers the manual offset into the mesh. [Mesh extrema](../../Repetier/BedMesh.cpp) determine the baseline for the interpolated correction.
- [Layer detection](../../Repetier/PrintLayers.h) sets the learned fade boundaries.

Related: [lifecycle and findings](lifecycle-and-findings.md).
