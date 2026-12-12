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
updates the saved absolute Z reference only after the same point completion, without changing the measured relative mesh shape.
The previous-point travel reference is an actually observed free position,
never the fitted mark or the raised endpoint. Final mesh-wide pressure checks
retain finite retries at the same position; they may not wait away a drift
error already accumulated in the mesh.

| Caller | Use of the measured point |
| --- | --- |
| HBS, started from the panel | Record each mesh cell under the conditions selected by the operator. |
| ZOS, M3900 | Measure the absolute Z reference using the selected, slightly varied XY anchor and the saved relative mesh shape. |

Repeatability still depends on nozzle residue, surface compliance, filament,
cable load, relaxation and temperature. A valid mathematical curve is not
proof that a polymer layer has been removed. See [filament coupling and drift](filament-coupling-and-drift.md),
[physical observations](empirical-load-observations.md) and
[active caller tests](beta-caller-tests.md).

**Mathematical contact interpretation and research disposition (2026-12-05):**
The shared hinge fit locates the intersection of an unloaded plateau and a
loaded force-versus-Z line; it does not rely on an exact zero-force sample or
a universal bed stiffness. The current model needs two strictly free and three
strictly loaded positions, but the **actual count and span vary by scan**;
the 16 loaded points in the independent 24-position research grid are not a
firmware acquisition guarantee. The owner's proposed two-pass refit after
omitting measurements near the first intersection was evaluated alongside
initial weak-point trimming and moving measurement positions. None justified
replacing the selected all-point fit in the tested synthetic corpora; a
single-point exclusion was sometimes helpful under hypothesized filament
contamination but not generally. The numerical explanation, uncertainty and
mechanical limits are in [contact-curve mathematics](contact-curve-mathematics.md);
the [A–F study and decision](contact-fit-evaluation-2026-12-05.md) include all
refusals and distinguish independent estimators from compiled scan results.
No sampling, force ceiling, travel or firmware behavior changed.

## Shared DMS acquisition

`Printer::strainGauge` starts individual 16-bit ADS1100 conversions on its foreground schedule. It waits for the busy indication to clear and fetches the result in a separate I²C frame. This covers a conversion completing between the result bytes and the status byte. The maximum start rate defaults to 8 Hz. Firmware code can lower it to 1–7 Hz through `setSampleRateHz()`. TI specifies 6.5 to 11.5 conversions/s at this resolution, with 8 typical. Conversion time and foreground scheduling determine the delivered rate. [ADC settings and timing](https://www.ti.com/lit/ds/symlink/ads1100.pdf) · [Acquisition code](../../Repetier/StrainGauge.cpp)

The AVR TWI peripheral clocks the I²C bytes at 100 kHz. The foreground handles each byte completion as it services the printer and resumes the transfer. It returns while events are pending and leaves the TWI interrupt disabled. The external mesh EEPROM shares the bus and still waits for its own reads and writes. [Bus driver](../../Repetier/TwiTransfer.cpp) · [Foreground schedule](../../Repetier/Commands.cpp) · [Bus and ADC replay](../../tests/twi-transfer.py)

Each new conversion adds its raw digits, sequence number, earliest possible conversion start and read time to an eight-entry ring. A new entry overwrites the oldest when full, and `history(0, sample)` copies the newest without removing it. The bytes of a new entry are written outside the brief publication lock. Foreground modules or an interrupt can copy a published snapshot. The current motion timers use the existing prepared compensation values.

The consumer applies the current Digit Homing offset to the raw sample. Printing controls reuse the latest valid sample between conversions to preserve their service cadence. Reading the cache leaves the print controls untouched. The periodic pressure checks and accepted pressure measurements hand readings to Digit Compensation; automatic filament programs M3913/M3914 and their exclusive state have been removed. The panel displays fresh digits or `-----`. The serial temperature report includes `F:` only while the same cached sample is fresh. Neither read starts a conversion. On bus or converter failure the live result becomes unavailable and the service retries. The last valid value stays in the history. A live result also expires when its age from conversion start exceeds the configured interval plus 200 ms. A stationary scan awaiting a fresh reading may wait instead of aborting if a subsequent conversion is confirmed in flight and has not reached its existing 200 ms timeout. It may not use the expired value or move on that status. The general printing read API, the conversion deadline, actual TWI faults and overload checks retain their original semantics.

Idle references, stability checks and Digit Homing average three fresh conversions by default. Successful complete XYZ homing always attempts the existing validated Digit Homing measurement; the former enable/disable preference is retired. Single-axis homing does not introduce another reference measurement. The former M3053/M3054/M3055 adjustment commands are retired; see current [dispatch](../../Repetier/GCodeCommands.cpp). The old default of fifteen reads 15 ms apart could reread the same conversion several times. The beta uses two fresh conversions per settled point increment, plus independent raw extrema protection; final clearance and local-zero windows still use three. Noise and physical contact/release repeatability still require printer measurements. [Pressure windows](../../Repetier/PressureMeasurement.h)

## Guarded moves on the common motion path

Current implementation: `ScanProbe` calls `PrintLine::runScanMove()` for a bounded machine-space increment, using the common Timer1 `StepExecutor`; no separate pulse generator. The guarded executor checks endstops, direction, cancellation and limits, and returns executed displacement/status. Foreground scan state owns retries, retreat and the fresh settled DMS sample; the probe does not run the DMS bus in an ISR. Its raw corrected-digit backstop is not a smoothed pressure-brake target. G28 uses bounded queue homing moves; M3028 uses `checkHome()` / guarded motion, not independent foreground STEP (a stale comment remains in GCodeMotion.cpp). See [common executor ownership](../motion-timing.md), [scan call](../../Repetier/ScanProbe.cpp#L275-L304), [guarded admission](../../Repetier/Motion.cpp#L213-L365), [homing](../../Repetier/Homing.cpp).

Queued scan X/Y positioning uses a 40 mm/s feed ceiling and a 500 mm/s² cap per moving axis, applied to the unpublished request. Normal motion settings and the constant-rate direct Z executor remain unchanged. See [gentle-motion policy and exact bound tests](beta-motion-policy.md).

**Open design/qualification, not the current stepped probe:**

For a future continuous probe, bound the maximum travel after the trigger by

```text
v_z × T_detection,max + d_stop(v_z) + d_quantization + d_uncertainty ≤ d_budget
```

`T_detection,max` includes ADC integration and phase, filtering, sample age, the longest foreground service gap, I²C and stop publication. `d_stop` includes any planner or step-executor tail after publication. Establish `d_budget` on the actual mount and bed using the smaller of their respective margins after the trigger. The historical calibration gives about 0.05 mm of deflection at 5,500 digits. The retired Digit-Z mapping would have estimated about 0.076 mm at 10000 digits and 0.084 mm at 11000 digits before quantization; those are historical formula values, not a current correction or verified displacement. Use these numbers to size a displacement measurement. The bed force limit and worst measured stopping distance set the usable speed. The [deflection history](thermal-and-force.md#elastic-hotend-deflection-and-digit-z) records the calibration.

At the ADS1100 datasheet minimum of 6.5 conversions/s, one 16-bit conversion takes about 154 ms before bus and software delays. Measure acquisition latency and noise, nozzle deflection, point repeatability and peak bed load at the existing step sizes. Then compare a bounded approach on the shared step executor with that baseline, including abort, stale data and endstop traces. [ADS1100 datasheet](https://www.ti.com/lit/ds/symlink/ads1100.pdf) · [Watchdog and heater service budgets](../heater-safety.md)

## Z-min screw adjustment and scan reach

The Z-min switch establishes physical motor Z zero during homing. Adjust the trigger position to keep clearance at the closest point of the bed under the expected warm conditions and allow the nozzle to touch the deepest point anywhere in the scanned XY area. When all contact points lie past the trigger, the deepest point needs travel equal to the gap at the closest point plus the bed's peak-to-valley variation. Both HBS and ZOS need room to detect DMS contact before the approach limit. HBS measures the grid, and ordinary ZOS updates its reference from one location. [Homing reference](../../Repetier/Homing.cpp) · [Scan approach limits](../../Repetier/ScanProbe.cpp)

The screw adjustment minimizes unnecessary approach distance. An early trigger puts the bed farther from the nozzle at home. Extra travel on approaches from that reference costs additional moves, settling delays and DMS reads. Both scans use the same coarse approach and monotone unloading estimator. The scan uses `Z_ENDSTOP_DRIVE_OVER` to derive the mechanical approach limit. The time spent probing depends on the distance and the sampling delays at each increment. [Scan probe and limits](../../Repetier/ScanProbe.cpp)

After a completed Z-offset scan, the screw assistant captures the fresh fitted contact height and the loaded profile's local relative depth and peak-to-valley variation before the reference is learned or saved. The estimate therefore does not depend on S0, partial learning or a folded manual offset. It becomes a last-scan result only after successful scan completion. The legacy thermal model (20 °C room reference, hotend cutoff, 120 °C bed reference, 150 µm soak allowance in either direction and 50 µm modeled clearance) estimates a lower shift bound. The upper bound uses the deepest known profile point and the smaller of the loaded-contact scan reach (strictly inside the scan limit) and the configured correction reach. The smallest whole-micrometre shift in this model is reported if the model window exists; an empty window or unavailable inputs have no suggested shift. Positive means screw out/counterclockwise (earlier switch trigger, bed down); negative means screw in/clockwise (bed up); zero means no shift in the model. The nominal 0.5 mm/turn assumes the original screw pitch; verify the actual mechanism, including any discrete adjustment restriction. **This is a conditional estimate, not mechanical clearance or scan-reach approval.** Actual heat soak, unsampled bed geometry, tool changes, DMS contact travel and compensation reserves are not established by this model. Verify clearance and reach and repeat the scan after adjustment. The LCD labels the result as a last estimate, not OK; changed slot/tool or an active Z-offset scan suppresses it, but a matching identity does not prove that the profile or screw is unchanged. [Mesh extrema](../../Repetier/BedMesh.cpp) · [Screw-turn advice](../../Repetier/ZScrewAdjustment.cpp) · [Thermal assumptions](thermal-and-force.md#historical-values-found-in-source-advisory-only)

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
can update the absolute reference of an existing measured profile without
changing its relative shape.
[Full bed scan](../../Repetier/HeatBedScan.cpp) ·
[Temperature regulation and fault shutdown](../heater-safety.md).

## Z-offset scan commands M3900 and M3901

Both commands share [one handler](../../Repetier/ZOffsetScan.cpp).
M3901 reports the current settings and applies any supplied changes before
reporting. It makes no probe move. M3900 processes the same settings and
then starts the single-point scan. With no parameters, M3900 uses the current
settings. M3901 with no parameters reads them back. Both require a valid measured profile. An empty or invalid measured slot
is not a flat print reference; select a valid profile or perform a new full
bed scan. M3901 does not start a probe or commission a missing profile.

| Parameter | Meaning and lifetime |
| --- | --- |
| X | One-based mesh column. Factory default 5. Supplying zero selects a clock-derived column for this request. The resolved index is saved in the internal scan settings. |
| Y | One-based mesh row. Factory default 5. Zero selects a clock-derived row independently of X. Only the supplied axes are written to the scan settings. |
| S | Whole learning percentage from 0 to 100. Defaults to 100 at startup and persists in RAM between scans. Readback displays the fraction, e.g. 0.50 for 50 percent. S0 leaves the stored profile unchanged; S100 replaces its absolute reference. |
| R or P | R formerly selected a seven-point scan. P formerly controlled distance weighting. Either parameter rejects the entire request before settings or motion, even when its value is zero. |

Indices address actual measured supports, not synthetic edge cells or
millimetres. Each axis uses the currently admissible measured interval and
mechanical travel margins. Both commands first check every supplied X and Y.
A value must be finite, at least zero and less than 256. An invalid axis
rejects the whole command before settings, EEPROM writes or motion.
Valid fractions truncate toward zero; zero selects an admissible anchor from
clock bits. Positive indices are clamped to the admissible measured interval.
If no admissible support exists the request is rejected.
Other parsed fields such as Z, E and F have no scan option. With no scan
running, an out-of-range S keeps the previous rate and suppresses M3900's
start, while valid accompanying X/Y settings can still be stored.

The scan measures near the selected anchor against the saved profile.
S0 still requires a successful probe and final retreat but makes no stored
calibration change. A successful positive learning rate updates the profile
reference and resets the stored manual offset. A change smaller than one
motor step can still change the saved fine reference or manual offset, even
when the reported correction is zero steps.

While a host-started scan advances, the firmware services the UART and
holds queued commands in order until the scan ends. A queued M3900 can start
a separate scan when its turn comes and start conditions are met, including
after a panel cancellation. During a panel-started scan, the scan handler
rejects M3900 and M3901 without changing settings. A valid serial M112 can
interrupt the scan and reset the printer. [USB command handling](../communication.md#manual-m112-over-usb)

Select **Z-Offset-Scan** again on the printer to request a normal cancellation
of an active Z-offset scan. The panel can cancel even while EEPROM settings
confirmation is pending. New scans from either entry and changes through
M3901 require confirmation. A running bed scan rejects both commands.
Starting also requires an idle print job and admission by the pause and
script states.

### Measurement and absolute reference learning

Both scanners suspend print compensation at admission, drain existing motor
output and establish their own machine reference. Z homing includes the
verified release and slow second switch contact. The motor position and
nominal Z are set at that switch. The first deliberate clearance lift is
counted from this reference. The shared reference operation suspends Z
compensation before moving and reports success. G28 and panel homing use the
same operation followed by a separate activation check. Activation requires
all three references and a verified selected calibration profile. A partial
home can finish the last missing reference. A valid Off profile has no
measured shape; its manual Z offset remains available. The scanners call the reference operation directly and keep
compensation suspended through positioning, contact, retries and retreat.
G92, tool changes, manual Z edits,
the panel start-lift setting and ordinary motor-off requests cannot change the
reference during a scan. Use the scan action to cancel. Emergency stop remains
available.

The full bed scan clears its acquisition grid before the first home. Only
the scanner uses the growing grid. The one-point scan needs the previously
measured grid to locate the requested XY and infer an absolute reference
from the measured contact and the relative shape at that position. It reads
this grid as a reference while compensation is suspended. This uses one
mesh buffer on both paths.

For the one-point scan, clock bits choose a position within ±2 mm of the
anchor support or a permitted adjacent support. The bounded neighborhood
spans at most 40 mm per axis and respects the measured hull and travel
limits. The scanner takes a fresh local DMS reference, qualifies the return
curve and captures the inferred reference at the measured XY before
returning. After the final return, positive learning blends the previous
effective static reference (saved reference plus manual offset) toward the
measured reference by S/100, rounded in profile fine units. It saves the new
reference and clears the manual field without changing the relative mesh
shape. S0 leaves the stored profile intact. An interrupted approach, release
or return does not publish the measurement.

[Scan motion](../../Repetier/ScanProbe.cpp) · [Full scan](../../Repetier/HeatBedScan.cpp) · [One-point scan](../../Repetier/ZOffsetScan.cpp)

## What changes a mesh or a slot

One RAM grid serves nine measured external EEPROM profiles and a separate
flat profile. Format 10 stores real measured X/Y supports and unsigned
relative relief, an absolute reference in 1/128 µm units, and a manual Z
offset in µm. Shape, reference and manual offset are separate. No synthetic
edge cells are stored; interpolation clamps to the measured hull. The RAM
array and profile capacity still bound the admitted scan dimensions.
Select the destination before scanning. The panel displays **Off** beside the
nine measured slots. Off selects a flat profile with its own manual offset
and preserves the measured slots. An empty Off slot can be initialized on deliberate selection; a corrupt
profile is not silently reset. A deliberate manual Z-offset edit on a
selected, unavailable Off profile can recommission that flat profile.
The menu contains no separate **Save Bed Mesh** action or unsaved marker.

New firmware installations require new calibration: format-9 data is not
imported as a valid profile. Select a measured slot and perform a new scan,
or deliberately select Off. Follow the separate settings/EEPROM recovery
procedure if a transfer fault or settings confirmation prevents operation.
A missing or invalid measured profile does not authorize printing as Off.

| Control | Result |
| --- | --- |
| Panel **Scan Bed Mesh** | Measures a complete new grid at the operator's temperatures. Commits the shape and new absolute reference to the selected positive slot after the return and final force check; resets its manual offset. Can populate an empty slot. |
| Panel **Z-Offset-Scan**, `M3900` | Requires a valid measured profile. On successful positive learning, updates its absolute reference and resets the manual offset; S0 leaves its stored calibration unchanged. |
| `M3901` | Reports or configures the one-point scan. Explicit X/Y settings affect scan configuration. Grid heights stay unchanged. |
| `M3902 Z0` | Folds the manual Z offset into the absolute reference in fine units, then clears the manual field without changing the relative mesh shape or the combined static offset. Live SenseOffset remains separate. A same-slot fold with zero manual offset is a no-op. |
| `M3902 Z0 S3` | Saves the normalized measured profile to slot 3 and selects it. If the destination differs from the source, its previous contents are replaced while the source profile remains intact. |
| `M3009`, `M3009 S1` … `S9`, panel slot selection | Reports or selects the active slot. The selector itself is persistent. |
| `M3009 S-1`, panel **Off** | Selects the separate flat profile and preserves the nine measured slots. Select a positive slot before either scan. |
| `M3904 [S1…9] [P0\|1]` | Reports the active or named measured grid. Interior values reconstruct the signed reference minus relative relief in steps (P0/default) or millimetres (P1). X/Y headers are in millimetres; the first cell identifies the format. Reporting another slot leaves the active grid and selector untouched. The command drains motion before output and rechecks the scan guard. A stationary active print can request it. |
| `M3006`, Z-offset buttons, SenseOffset | Manual edits belong to the selected profile; SenseOffset is a separate live component, not stored in the profile. Neither changes the measured relative shape. |

The old M3013 report moved to M3904. The former M3000/M3001 toggles,
standalone M3902 S, nonzero M3902 Z, hole repair and flatten commands have
no role in this interface. Off provides a reversible way to print flat.
There is no operator command to erase one or all slots. Changing the
reference geometry can still invalidate incompatible measured grids.

M3904 services the heaters between rows of the active RAM grid and during
external EEPROM access. If the service latches a machine fault, the grid
report stops. The existing `offset =` line reports the signed reference in
rounded motor steps and its mm equivalent, `Manual Z offset [um]:` reports
the independent manual field, and `warpage =` reports negative relief, not
physical nozzle clearance. Live SenseOffset is not part of this stored
profile report.

### Flat reference after homing

A valid selected measured profile becomes effective once all required axes
are homed. Only the relative shape fades; the saved absolute reference,
manual Z offset and live correction are independent of that shape. A valid
Off profile has no measured shape and no associated geometric extrusion
correction, but retains its own manual offset. Missing, invalid or unreadable
profiles are not valid flat profiles. A flat profile supplies no measured
points for a one-point scan. Loss of an axis reference suspends print
compensation until homing succeeds again.

### Critical transfer operation: M3902 Z0

The format-10 profile contains both the saved absolute reference and the
manual offset in external I²C EEPROM at 0x50. A same-slot fold computes the
combined reference exactly in fine units and clears the manual field in a
verified header update; it does not rewrite the mesh payload. A cross-slot
fold saves the normalized header and unchanged shape in the destination,
verifies the data and selects the destination last. The source slot remains
intact. M3902 reports its existing OK/ERROR result; an ACK alone is not proof
of success.

Full profile writes revoke the previous header before changing payload pages,
read back and compare the payload and commit the CRC-protected header last.
Header-only updates reuse the verified payload CRC; an unchanged header needs
no write. A power interruption can leave an invalid or empty profile, not a
guaranteed recoverable staged copy. Only a verified profile is published.
A selector or profile that is missing or invalid requires deliberate
recommissioning; transport failures keep the existing independent settings
fault and recovery behavior. The old format-9 area is not interpreted as new
calibration. The writer services the foreground and safety services during
EEPROM transfers.

[Command handlers](../../Repetier/BedMeshCommands.h) · [Slot storage](../../Repetier/BedMeshStorage.h) · [Offset persistence](../../Repetier/EepromZoneRuntime.cpp)

## Reliability issues to investigate later

The pressure threshold can be crossed early by sticky extrusion residue, a flexible bed interface, DMS preload from cable/filament, or a baseline changing while thermal expansion settles. A fine scan repeated at several fixed XY sites and stable temperature can help distinguish a global offset from local surface contamination, tilt and sensor drift. Do not silently change contact thresholds to 'fix' this without experiments.

See [retired mesh-shape correction](retired-mesh-tilt.md) for the former workaround, its rationale and restoration criteria.
