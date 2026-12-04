# Full bed scan, one-point Z-offset scan and mesh persistence

## One point probe for both scan jobs

The full bed scan (HBS) and the one-point Z-offset scan (ZOS) use the same point probe. Its result is a fitted machine-Z contact mark, rounded to
the nearest motor step. The actual motor position remains separate throughout.
The [beta checkpoint](beta-scan-implementation.md) owns current qualification;
the [previous implementation](https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/ScanProbe.cpp)
is retained in Git, with no second shipping executor.

Both callers first drain admitted motion and Advance output, then disable
every fitted E motor through `Extruder::disableAllExtruders()`. Manual relative
extrusion and direct E displacement are rejected while a scan owns the machine,
including after nested motion waits. Heaters and XYZ enables remain independent.
Motor-off removes holding torque; it cannot remove passive filament tension or
modification-dependent feeder contact. Prepare a mechanically free hotend.

Before the initial approach and after full recovery,
`ScanPressure::waitForStability()` observes unloaded force at established
clearance. Eight approximately one-second bins retain their means and raw
extrema. A span of at least 6.5 s, range at most 8 digits and slope magnitude at
most 0.5 digit/s must pass three consecutive full rolling evaluations.
Typical quiet admission takes about ten seconds. These are beta observation
limits, not proven geometric tolerances. The wait remains asynchronous,
displays "Checking DMS" or "Relax or wait", preserves the point retry budget,
and aborts with the specific drift reason after ten minutes. Raw overload,
sensor failure and cancellation remain immediate independent reasons to stop.
A stable force trace does not establish thermal equilibrium or mechanical
freedom.

At each XY point, `preparePoint()` takes its own fresh stable three-conversion
local-zero window and freezes that baseline. Ordinary mesh cells do not repeat
the ten-second trend gate. Unstable unloaded windows use the existing finite
point/deferred-cell recovery. At caller-established clearance only, a DMS
availability failure may consume one retry and wait up to 500 ms for the
acquisition service; the interrupted window is discarded. No approach is
admitted during recovery, and a contact force is never zeroed away.

The point sequence is:

1. One guarded coarse approach to a minimum compressive signal of 1024 digits
   relative to the local zero, or a larger configured contact delta.
   Compression means decreasing digits; tensile crossings do not qualify.
   This acquisition target supplies spatial support that the old 10/33-digit
   first crossing frequently lacked. It is not a calibrated physical force.
2. A newly slow-settled observation at the reversal, followed by one monotone
   upward withdrawal. Two fresh post-settle conversions supply each decision.
   At most one existing loaded upward segment is split to add a coordinate;
   no fine reapproach remains.
3. Observe the idle band at release and at the middle and end of the complete
   configured positive clearance. All three observed plateaus must agree.
   The final endpoint uses the ordinary three-conversion average. Every
   position/window is checked by a finite, twenty-four-coordinate trace.
4. Fit `digits = baseline - k * max(0, contactZ - actualZ)` with positive k,
   at least three strictly loaded and two strictly free positions, and no
   equally good no-kink/affine competitor or ambiguous knot. The fit advances
   one candidate per normal foreground visit, with raw protection and cancellation
   retained. Only the completed, admitted fit returns Done. A subsequent caller `retreat()` adds no duplicate lift.

Every available raw reading is checked before averaging or freshness-window
admission. Absolute corrected magnitude at or above 10000 and local change
magnitude at or above 8000 abort. Rejected averaging attempts retain their
raw extrema for the next conservative movement budget. The approach uses
the smaller absolute/relative remaining headroom, less 512 digits, converted
with the historical 131072 digits/mm design bound and rounded down; existing
travel/start-height/previous-point limits remain. Coarse release keeps a
separate 128-digit reserve before small upward increments. Neither assumed
stiffness nor these digit limits establishes a measured bed-force guarantee.

All movements require a new conversion whose start is after the applicable
settling delay. Only the motion-free handoff immediately after preparation may
reuse the latest actual reading: both baseline consumption and publication
must be within 20 ms, and the normal age check still applies. Coarse moves arm
their measurement immediately; the elapsed coarse-settle time counts toward
the subsequent slow-settle interval. The ADC's trigger deferral, timeout and
age protections are unchanged.

HBS publishes a raw cell only after successful full clearance and the fitted
mark; incomplete cells remain missing until a complete revisit succeeds. ZOS
applies a uniform mesh correction only after the same point completion.
The previous-point travel reference is an actually observed free position,
never the fitted mark or the raised endpoint. Final mesh-wide pressure checks
retain finite retries at the same position; they may not wait away a drift
error already accumulated in the mesh.

| Caller | Use of the measured point |
| --- | --- |
| HBS, started from the panel | Record each mesh cell under the conditions selected by the operator. |
| ZOS, M3900 | Shift an existing mesh uniformly relative to the selected, slightly varied XY anchor. |

Repeatability still depends on nozzle residue, surface compliance, filament,
cable load, relaxation and temperature. A valid mathematical curve is not
proof that a polymer layer has been removed. See [filament coupling and drift](filament-coupling-and-drift.md),
[physical observations](empirical-load-observations.md) and
[active caller tests](beta-caller-tests.md).

## Shared DMS acquisition

`Printer::strainGauge` starts individual 16-bit ADS1100 conversions on its foreground schedule. It waits for the busy indication to clear and fetches the result in a separate I²C frame. This covers a conversion completing between the result bytes and the status byte. The maximum start rate defaults to 8 Hz. Firmware code can lower it to 1–7 Hz through `setSampleRateHz()`. TI specifies 6.5 to 11.5 conversions/s at this resolution, with 8 typical. Conversion time and foreground scheduling determine the delivered rate. [ADC settings and timing](https://www.ti.com/lit/ds/symlink/ads1100.pdf) · [Acquisition code](../../Repetier/StrainGauge.cpp)

The AVR TWI peripheral clocks the I²C bytes at 100 kHz. The foreground handles each byte completion as it services the printer and resumes the transfer. It returns while events are pending and leaves the TWI interrupt disabled. The external mesh EEPROM shares the bus and still waits for its own reads and writes. [Bus driver](../../Repetier/TwiTransfer.cpp) · [Foreground schedule](../../Repetier/Commands.cpp) · [Bus and ADC replay](../../tests/twi-transfer.py)

Each new conversion adds its raw digits, sequence number, earliest possible conversion start and read time to an eight-entry ring. A new entry overwrites the oldest when full, and `history(0, sample)` copies the newest without removing it. The bytes of a new entry are written outside the brief publication lock. Foreground modules or an interrupt can copy a published snapshot. The current motion timers use the existing prepared compensation values.

The consumer applies the current Digit Homing offset to the raw sample. Printing controls reuse the latest valid sample between conversions to preserve their service cadence. Reading the cache leaves the print controls untouched. The periodic pressure checks and accepted pressure measurements hand readings to Digit Compensation; automatic filament programs M3913/M3914 and their exclusive state have been removed. The panel and serial `F:` field display the last known value. On bus or converter failure the live result becomes unavailable and the service retries. The last valid value stays in the history. A live result also expires when its age from conversion start exceeds the configured interval plus 200 ms. A stationary scan awaiting a fresh reading may wait instead of aborting if a subsequent conversion is confirmed in flight and has not reached its existing 200 ms timeout. It may not use the expired value or move on that status. The general printing read API, the conversion deadline, actual TWI faults and overload checks retain their original semantics.

Idle references, stability checks and Digit Homing average three fresh conversions by default. The former M3053/M3054/M3055 adjustment commands are retired; see current [dispatch](../../Repetier/GCodeCommands.cpp). The old default of fifteen reads 15 ms apart could reread the same conversion several times. The beta uses two fresh conversions per settled point increment, plus independent raw extrema protection; final clearance and local-zero windows still use three. Noise and physical contact/release repeatability still require printer measurements. [Pressure windows](../../Repetier/PressureMeasurement.h)

## Guarded moves on the common motion path

Current implementation: `ScanProbe` calls `PrintLine::runScanMove()` for a bounded machine-space increment, using the common Timer1 `StepExecutor`; no separate pulse generator. The guarded executor checks endstops, direction, cancellation and limits, and returns executed displacement/status. Foreground scan state owns retries, retreat and the fresh settled DMS sample; the probe does not run the DMS bus in an ISR. Its raw corrected-digit backstop is not a smoothed pressure-brake target. G28 uses bounded queue homing moves; M3028 uses `checkHome()` / guarded motion, not independent foreground STEP (a stale comment remains in GCodeMotion.cpp). See [common executor ownership](../motion-timing.md), [scan call](../../Repetier/ScanProbe.cpp#L275-L304), [guarded admission](../../Repetier/Motion.cpp#L213-L365), [homing](../../Repetier/Homing.cpp).

Queued scan X/Y positioning uses a 40 mm/s feed ceiling and a 500 mm/s² cap per moving axis, applied to the unpublished request. Normal motion settings and the constant-rate direct Z executor remain unchanged. See [gentle-motion policy and exact bound tests](beta-motion-policy.md).

**Open design/qualification, not the current stepped probe:**

For a future continuous probe, bound the maximum travel after the trigger by

```text
v_z × T_detection,max + d_stop(v_z) + d_quantization + d_uncertainty ≤ d_budget
```

`T_detection,max` includes ADC integration and phase, filtering, sample age, the longest foreground service gap, I²C and stop publication. `d_stop` includes any planner or step-executor tail after publication. Establish `d_budget` on the actual mount and bed using the smaller of their respective margins after the trigger. The historical calibration gives about 0.05 mm of deflection at 5,500 digits. The firmware's Digit-Z estimate is about 0.076 mm at 10,000 digits and 0.084 mm at 11,000 digits before quantization. Use these numbers to size a displacement measurement. The bed force limit and worst measured stopping distance set the usable speed. The [deflection history](thermal-and-force.md#elastic-hotend-deflection-and-digit-z) records the calibration.

At the ADS1100 datasheet minimum of 6.5 conversions/s, one 16-bit conversion takes about 154 ms before bus and software delays. Measure acquisition latency and noise, nozzle deflection, point repeatability and peak bed load at the existing step sizes. Then compare a bounded approach on the shared step executor with that baseline, including abort, stale data and endstop traces. [ADS1100 datasheet](https://www.ti.com/lit/ds/symlink/ads1100.pdf) · [Watchdog and heater service budgets](../heater-safety.md)

## Z-min screw adjustment and scan reach

The Z-min switch establishes physical motor Z zero during homing. Adjust the trigger position to keep clearance at the closest point of the bed under the expected warm conditions and allow the nozzle to touch the deepest point anywhere in the scanned XY area. When all contact points lie past the trigger, the deepest point needs travel equal to the gap at the closest point plus the bed's peak-to-valley variation. Both HBS and ZOS need room to detect DMS contact before the approach limit. HBS measures the grid, and ordinary ZOS updates its reference from one location. [Homing reference](../../Repetier/Homing.cpp) · [Scan approach limits](../../Repetier/ScanProbe.cpp)

The screw adjustment minimizes unnecessary approach distance. An early trigger puts the bed farther from the nozzle at home. Extra travel on approaches from that reference costs additional moves, settling delays and DMS reads. Both scans use the same coarse approach and monotone unloading estimator. The scan uses `Z_ENDSTOP_DRIVE_OVER` to derive the mechanical approach limit. The time spent probing depends on the distance and the sampling delays at each increment. [Scan probe and limits](../../Repetier/ScanProbe.cpp)

After ZOS updates the mesh, `ZScrewAdjustment::calculate()` uses its largest signed contact value, `bedMeshHighestZSteps()`, which represents the closest point to the nozzle at Z zero. It estimates further thermal expansion and aims for about 50 µm of clearance there under the projected warm conditions. It converts the suggested shift to screw turns assuming 0.5 mm per turn. Full-bed reach still depends on the most negative contact value and the switch assembly's configured overtravel. Both extrema matter when evaluating the adjustment. [Mesh extrema](../../Repetier/BedMesh.cpp) · [Screw-turn advice](../../Repetier/ZScrewAdjustment.cpp) · [Thermal assumptions](thermal-and-force.md#historical-values-found-in-source-advisory-only)

## Running the full bed scan

Set the bed and nozzle temperatures for the intended measurement and allow
the machine to settle as needed. A cold scan is supported. On dual-tool
printers select T0, the reference nozzle, before starting. Select **Scan Bed Mesh** in the Z menu. Selecting it again during the scan requests cancellation.

The scan starts the mechanical sequence at the current temperatures. It
checks DMS stability before probing, measures the grid and saves the
completed mesh to its active slot. The operator controls the heater targets
throughout, including after completion or ordinary cancellation. Heater
regulation and independent fault shutdown stay active. Thermal stability
is the operator's decision. There is no automatic material profile, thermal
soak or second measurement after changing the nozzle temperature.

For repeatability record bed and nozzle temperatures, heating duration,
filament condition and mesh slot. The separate one-point Z-offset scan
can shift an existing mesh when the operator requests it.
[Full bed scan](../../Repetier/HeatBedScan.cpp) ·
[Temperature regulation and fault shutdown](../heater-safety.md).

## Z-offset scan commands M3900 and M3901

Both commands share [one handler](../../Repetier/ZOffsetScan.cpp#L432-L524).
M3901 reports the current settings and applies any supplied changes before
reporting. It makes no probe move. M3900 processes the same settings and
then starts the single-point scan. With no parameters, M3900 uses the current
settings. M3901 with no parameters reads them back. Both require a usable
mesh, which the handler first tries to load if needed.

| Parameter | Meaning and lifetime |
| --- | --- |
| X | One-based mesh column. Factory default 5. Supplying zero selects a clock-derived column for this request. The resolved index is saved in the internal scan settings. |
| Y | One-based mesh row. Factory default 5. Zero selects a clock-derived row independently of X. Only the supplied axes are written to the scan settings. |
| S | Whole percent of the measured height difference to apply, from 0 to 100. Defaults to 100 at startup and persists in RAM between scans. Readback displays the fraction, e.g. 0.50 for 50 percent. |
| R or P | R formerly selected a seven-point scan. P formerly controlled distance weighting. Either parameter rejects the entire request before settings or motion, even when its value is zero. |

The highest accepted index on each axis is its last mesh index minus one.
The minimum requested X index is 1 with two configured extruders and 2
with one. The minimum Y index is 2. Use whole indices. The handler narrows
X and Y to a byte before clamping. In-range positive fractions truncate,
so a value between zero and one invokes the zero-index selection.
Other parsed fields such as Z, E and F have no scan option. An out-of-range
S keeps the previous rate and suppresses M3900's start, but any valid
accompanying X/Y settings can still be stored.

The [historical RF2000 right-extruder start code](../../GCode%20Samples/StartCode%20for%20RF2000%20ExtruderRightOnlyT1.txt#L38)
requests the retired R1 mode. That line is rejected on this branch.

The actual measurement uses a bounded neighborhood of the chosen anchor
as described below. With S at 100, the scan reloads the active stored mesh
even when RAM has unsaved edits. Lower rates use the working mesh when
available. Zero still performs the contact measurement and on success marks
the working mesh dirty with a zero applied shift. The reported correction
is the applied shift. The resulting mesh is saved separately.

The host M3900 call waits while periodic firmware services advance the scan.
Calling the start action when a Z-offset scan is already running requests
cancellation. An ordinary later command in the same host queue has to wait
for the current foreground command to return. A running bed scan rejects
both commands. Starting also requires an idle print job and admission by
the pause and script states.

### Measurement and uniform shift

The firmware:
1. Disables bed Z compensation for calibration and loads the active mesh from external EEPROM if the current mesh is not valid **or the learning rate is 1.0** (default).
2. Uses the selected mesh point as anchor. Clock bits select a location within ±2 mm of the anchor support or a permitted adjacent support on each axis. Selection respects the measured hull and current travel margins. The neighbor does not become the next anchor. The full envelope spans at most 40 mm per axis. Invalid support aborts. Repeated timing may repeat locations. [Spread rules](../../Repetier/ScanRandom.h) · [Caller](../../Repetier/ZOffsetScan.cpp#L212-L240).
3. Waits for the unloaded trend gate, acquires a fresh local DMS reference and uses the shared beta point probe. The return curve and full clearance must qualify before applying a correction.
4. Estimates an offset `dZ=measuredZ - getZMeshDepth_CurrentXY()`. In ordinary mode, applies `learningRate*dZ` uniformly to mesh elements. The optional learning rate changes only the uniform shift magnitude. R and P parameters are no longer supported and are rejected before any scan or settings change.
5. Recalculates mesh extrema, marks the working mesh as unsaved, finishes, and prints Z-screw adjustment advice. **The normal ZOS completion does not save the mesh to external EEPROM**.

The long initial gate and short point windows reject different disturbances. Force can become stable before thermal geometry does, and a new disturbance can begin after admission; neither observation window predicts future stability.

[Z-offset scan implementation](../../Repetier/ZOffsetScan.cpp) · [Offset scan replay](../../tests/z-offset-scan.py)

## What changes a mesh or a slot

There are nine external mesh slots and one working grid in RAM. The following
behaviors are those of the fixed-Z16 integration at `e95a625a`.

| Control | Changes mesh heights in RAM | External EEPROM effect |
| --- | --- | --- |
| Panel **Scan Bed Mesh** | Measures and prepares a complete new grid | Saves once to the selected slot after the final force check. A write failure is reported separately from success. |
| Panel **Z-Offset-Scan**, M3900 | Corrects all heights by a uniform offset, scaled by the selected percentage | No automatic mesh save. At 100 percent the scan first reloads the stored mesh. At zero percent it still measures and marks the mesh pending, despite leaving heights unchanged. |
| M3901 | None. Reads or configures the one-point scan. | No mesh write. Explicit X/Y changes can update the internal scan settings. |
| M3902 with nonzero Z | Shifts all heights, clamping the request to ±0.2 mm and checking the resulting range and height | No mesh write without S. With S, it writes the resulting grid to the specified slot. |
| M3902 with Z0 | Folds the manual offset into the mesh and clears the manual component in RAM | Finalizing the transfer requires saving to the active slot. See the two-store failure behavior below. |
| M3902 with S only | None | Writes the current working grid to slot 1–9. A different destination makes a copy and leaves the active selector unchanged. The destination is overwritten. A pending manual-offset transfer must be committed to the active slot first. |
| Panel **Save Bed Mesh** | None | Saves a pending grid to the active slot. The asterisk indicates an unsaved change. |
| M3009 with S or panel slot selector | Loads the selected slot | Stores the selected slot number. It does not copy heights between slots. Slot changes require compensation off. |
| M3013, optional S and P | Reports the grid in steps or millimetres | For a different S, the handler temporarily selects and loads that slot, then tries to reselect and reload the original. This can discard RAM-only edits and disables compensation. It does not copy or write grid heights. |
| M3000 / M3001, M3006, SenseOffset and bed buttons | None | Compensation, the manual Z offset and live corrections have separate owners. They do not edit stored mesh heights. |

There is no public single-slot erase command. The retired M3902 R/E options
reject the entire command. An accepted geometry edit or recovery can instead
invalidate **all** stored meshes whose reference geometry is no longer valid.
In this revision M3013 can also interfere with a running panel scan. Asking
for the active slot while its grid is incomplete can reload the previously
stored grid into the scan buffer. A read-only report must preserve both the
in-progress grid and the selected slot. The
[actual-source reproduction](https://github.com/Nibbels/Repetier-Firmware/tree/399f895a47415b2b0ba4255f51bf0e99e2eb3901/zscan/2026-12-04/m3013-working-mesh-e95a625a)
covers the current slot, a foreign slot and an in-progress grid.

An automatic-save design can write once after a successful final retreat,
skip unchanged step values and report success only after the slot is
committed. Writing a full grid for every nonzero pre-print correction needs
a foreground service budget. The existing writer sends each 16-bit entry
as two byte writes with a configured 10 ms delay before each byte, plus
headers and the marker checks. Its per-column host keepalive only services
the serial busy indication. M3902 Z0 also needs a reset-safe order across
the external grid and internal manual offset, described below.
[Command dispatch](../../Repetier/GCodeCommands.cpp) · [Mesh commands](../../Repetier/BedMeshCommands.h) · [Slot storage](../../Repetier/BedMeshStorage.h) · [External EEPROM byte access](../../Repetier/ExternalEeprom.cpp).

## Two separate nonvolatile stores: DO NOT CONFUSE THEM

| Item | Nonvolatile storage | How it is written |
| --- | --- | --- |
| Manual Z offset, `Printer::zOffset.manualMicrometers()` | **Internal MCU EEPROM** zone `F_RF_Z_OFFSET` | M3006 and UI changes normally request a checksummed zone write immediately. A pending mesh transfer defers this write until the mesh is saved. |
| Bed mesh (multiple slots and chosen active slot) | **External I²C EEPROM** | HBS saves on completion; `M3902 S<n>` or UI ‘Save Bed Mesh’ for RAM modifications; mesh selection in M3009 / menu |

Stored dimensions are inclusive last indices. External mesh format 9 stores signed 16-bit depths at the fixed Z resolution. The loader checks the global, slot and payload format markers and dimensions before publishing the mesh. Older slots remain unavailable even after saving another slot in format 9. A fresh scan replaces a slot in an older format. A failed I²C byte read leaves the mesh unavailable. Mesh preparation checks that its padding fits before writing another row or column. Interpolation uses the nearest edge for XY positions outside the sampled rectangle.

The mesh EEPROM uses I²C address 0x50. The optional board-type EEPROM at 0x51 is a separate device. A save invalidates the destination sector first and reinstates the format marker after the payload has been written. A failed write leaves the working mesh in RAM and reports an error. An interrupted write can leave the destination sector unavailable on reboot. Saving to a different slot leaves the active slot marked as pending in RAM.

### Critical transfer operation: M3902 Z0

M3902 accepts Z to shift the working mesh and S to save it. The former R (hole repair) and E (flatten) parameters reject the entire command, including any accompanying Z or S operation.

`M3902 Z0` folds the manual offset in steps into the working mesh and zeroes the manual offset in RAM. The live SenseOffset contribution stays separate. The stored offset stays paired with the previously saved mesh until the transfer is saved.

Both the G-code and menu save paths write and verify the **active boot slot** first, then persist the resulting manual offset. A transfer pending in RAM requires a save to the active slot. Manual offset adjustments during that time remain in RAM, and direct host EEPROM edits of that field are rejected. Reloading or replacing the working mesh before saving restores the original manual offset.

A restart before saving retains the previously saved pair. An interruption during the external write can leave the destination sector unavailable. If it occurs after the external write succeeds and before the internal offset is durable, the new mesh can be paired with the old offset on restart.

**M3902 Z<nonzero>** shifts the mesh without changing the stored manual menu offset. `M3902 S<n>` writes the working RAM mesh into slot `n`. `M3009 S<n>` selects the active slot but refuses changes while Z compensation is active. A different selected slot can make the whole correction appear shifted.

### Safe operator practices (not firmware guarantees)

- Prefer clean and stable thermal conditions, a clean nozzle, tautness-free cables and filament path, and a known mesh slot for comparison.
- Inspect the mesh's effective offset / warpage and ZOS dZ before committing; large unexpected dZ is a reason to investigate contamination or sensor drift, not to blindly accept.
- Save after modifying RAM mesh and verify the active slot. Reboot/reload verification can reveal RAM-vs-EEPROM divergence, but never do so while the nozzle is very near the bed.
- Avoid transferring the manual offset into the mesh while printing or when uncertain about which store will be committed.

[Mesh operations](../../Repetier/BedMesh.cpp) · [G-code handlers](../../Repetier/BedMeshCommands.h) · [EEPROM transfers](../../Repetier/ExternalEeprom.cpp).

## Reliability issues to investigate later

The pressure threshold can be crossed early by sticky extrusion residue, a flexible bed interface, DMS preload from cable/filament, or a baseline changing while thermal expansion settles. A fine scan repeated at several fixed XY sites and stable temperature can help distinguish a global offset from local surface contamination, tilt and sensor drift. Do not silently change contact thresholds to 'fix' this without experiments.

See [retired mesh-shape correction](retired-mesh-tilt.md) for the former workaround, its rationale and restoration criteria.
