# Full bed scan, one-point Z-offset scan and mesh persistence

## One point probe for both scan jobs

`ScanProbe` returns a measured machine Z position. The shared sequence starts at verified mechanical clearance: `ScanProbe::preparePoint` obtains a fresh stable window at every new XY point and after any full retry, checks the idle range, and freezes that local reference. A failed unloaded window consumes the finite point retry budget and repeats in place without homing or disturbing completed cells. At caller-established clearance only, a DMS read fault may consume one retry and wait up to 500 ms for the acquisition service to recover. Discard the interrupted window, require a new full post-settle window, and never permit approach while recovering. Persistent unavailability, overload, cancellation and faults during contact retain their abort paths. The 500 ms is a bounded candidate recovery budget, not a modified ADC timeout. Only successful preparation admits a coarse approach. If the first approach follows within 20 ms without intervening movement, reuse the latest actual DMS reading (not the averaged zero), provided the normal acquisition age check still accepts it. Check the independent absolute and relative overload thresholds and the travel budget before motion. After a delayed handoff or unavailable reading, require the ordinary fresh post-settle conversion instead. Subsequent movements always require a new conversion. The 20 ms handoff limit is a conservative candidate policy, not an extension of the ADC age limit. It then approaches in coarse increments until it sees contact, backs off into the idle-force band, then measures and releases contact with the configured fine increments. Do not re-zero in contact or assume that the release band alone proves zero physical force. The next point requires new preparation. If the stable-window check following a successful retreat is noisy, retry that window at the same Z without another movement. The mesh-wide final stability check also has a finite retry budget; do not discard a complete matrix merely because its first final window is noisy. Neither path retries a sensor or overload fault. Both mesh and Z-offset callers use the same local reference procedure (existing configured contact deltas retained). The initial mesh-wide stability check remains separate. Slow filament/cable relaxation between points is not a reason to compare against the original point's idle zero. The result is the position after fine release. After each actual point movement, the probe requires a fresh conversion that started after the applicable settling delay. Slow-settled samples are reused across motion-free phase transitions; coarse contact requires a new slow-settled conversion. The elapsed time since the last completed coarse movement counts toward the slow settling interval. Coarse moves arm the next conversion immediately on completion. Local-zero averaging uses the same bounded ADC trigger alignment; all configured readings, settling deadlines, stability thresholds and retry budgets remain unchanged. Other pressure averages keep their established cadence. The ADC's bounded trigger deferral, timeout and sample-age limit remain unchanged. The scan keeps the travel limit, retry budget and cancel state active.

| Caller | Use of the measured point |
| --- | --- |
| Heat-bed scan, HBS panel actions (standard/PLA/ABS; `M3010` retired) | Fill a mesh cell. The hot-nozzle calibration uses the same probe to measure the change in nozzle length. |
| Z-offset scan, `M3900` | Adjust an existing mesh using the measured Z and the interpolated Z at the chosen XY. The correction is a uniform vertical shift; it does not change the mesh shape. |

The current contact deltas are 10 digits by default for the mesh and 33 for Z-offset, relative to the measured idle value. The probe uses the same configured fine increment for both. A lost DMS read or a sample at or beyond ±10,000 corrected digits aborts the scan, permits retreat and prevents automatic homing in the abort path. The independent 10,000 corrected-digit backstop remains in place. A point-local idle reference defines the additional ±8,000-digit contact overload threshold. For approach increments, use the smaller relative and corrected-digit headroom, less 512 digits of provisional uncertainty reserve; convert to displacement using the historical 131,072 digits/mm model, round down to whole steps, and retain the configured fine step cap and all travel guards. The coarse release estimates loaded displacement using the same model but a separate 128-digit reserve, because this move withdraws from contact. It retains the original travel guards, absolute and relative overload thresholds, settling and fine release resolution. The 512-digit approach reserve is unchanged. The smaller release reserve is selected from a 96 × 100-point source-based comparison with different simulated stiffnesses, polarities, retreat distances and settling intervals; it is not a measured physical stiffness guarantee. These are software design assumptions, not a measured stiffness or permissible bed-force guarantee. Bed contact uses the much smaller deltas above. Establish the bed's permissible contact force for each mounted surface.

During a full mesh's first traversal, an unstable unloaded baseline may defer that cell after at most two complete averaging attempts (five windows each; fewer if another retry already consumed budget) (not a sensor fault, overload, invalid stable idle range or a failed motion). Store INT16_MAX as a raw-grid-only missing marker in the existing matrix; restore scan start clearance before moving on. After the first traversal, revisit only missing cells at their original step coordinates, with a new point budget and fresh local zero. Restore clearance before each revisit. A persistent failure on the revisit aborts and reloads the stored mesh; the raw grid is never published with missing markers. Preparation checks for markers before padding. No extra matrix or EEPROM format is introduced. This is bounded within the same scan, not persistence across resets or user cancellation.

The active scan uses one `ScanSession` for aborts and retries. A detected DMS fault takes precedence over another cancel request. `ScanProbe` owns the pressure bands and the preceding Z position. A stop during a nested homing or move wait defers cleanup until the scan phase returns. Discarding an unfinished mesh invalidates its working copy, so compensation can reload the saved sector. `ZOffsetScan` owns its selected point and uniform learning rate. EEPROM restores the saved point through the scan interface.

Repeatability depends on nozzle cleanliness, surface compliance, filament, cable load and thermal state. Compare repeated measurements at the same XY across both callers on the intended bed and hotend. [Probe implementation](../../Repetier/ScanProbe.cpp) · [Mesh replay](../../tests/heat-bed-scan.py) · [Point scan replay](../../tests/z-offset-scan.py)

## Shared DMS acquisition

`Printer::strainGauge` starts individual 16-bit ADS1100 conversions on its foreground schedule. It waits for the busy indication to clear and fetches the result in a separate I²C frame. This covers a conversion completing between the result bytes and the status byte. The maximum start rate defaults to 8 Hz. Firmware code can lower it to 1–7 Hz through `setSampleRateHz()`. TI specifies 6.5 to 11.5 conversions/s at this resolution, with 8 typical. Conversion time and foreground scheduling determine the delivered rate. [ADC settings and timing](https://www.ti.com/lit/ds/symlink/ads1100.pdf) · [Acquisition code](../../Repetier/StrainGauge.cpp)

The AVR TWI peripheral clocks the I²C bytes at 100 kHz. The foreground handles each byte completion as it services the printer and resumes the transfer. It returns while events are pending and leaves the TWI interrupt disabled. The external mesh EEPROM shares the bus and still waits for its own reads and writes. [Bus driver](../../Repetier/TwiTransfer.cpp) · [Foreground schedule](../../Repetier/Commands.cpp) · [Bus and ADC replay](../../tests/twi-transfer.py)

Each new conversion adds its raw digits, sequence number, earliest possible conversion start and read time to an eight-entry ring. A new entry overwrites the oldest when full, and `history(0, sample)` copies the newest without removing it. The bytes of a new entry are written outside the brief publication lock. Foreground modules or an interrupt can copy a published snapshot. The current motion timers use the existing prepared compensation values.

The consumer applies the current Digit Homing offset to the raw sample. Printing controls reuse the latest valid sample between conversions to preserve their service cadence. Reading the cache leaves the print controls untouched. The periodic pressure checks and accepted pressure measurements hand readings to Digit Compensation; automatic filament programs M3913/M3914 and their exclusive state have been removed. The panel and serial `F:` field display the last known value. On bus or converter failure the live result becomes unavailable and the service retries. The last valid value stays in the history. A live result also expires when its age from conversion start exceeds the configured interval plus 200 ms. A stationary scan awaiting a fresh reading may wait instead of aborting if a subsequent conversion is confirmed in flight and has not reached its existing 200 ms timeout. It may not use the expired value or move on that status. The general printing read API, the conversion deadline, actual TWI faults and overload checks retain their original semantics.

Idle references, stability checks and Digit Homing average three fresh conversions by default. The former M3053/M3054/M3055 adjustment commands are retired; see current [dispatch](../../Repetier/GCodeCommands.cpp). The old default of fifteen reads 15 ms apart could reread the same conversion several times. One fresh conversion per settled probe increment keeps the measurement count separate from the stability windows. The new per-step decision and the effect of force noise on contact and release need repeatability measurements on the printer. [Pressure windows](../../Repetier/PressureMeasurement.h)

## Guarded moves on the common motion path

Current implementation: `ScanProbe` calls `PrintLine::runScanMove()` for a bounded machine-space increment, using the common Timer1 `StepExecutor`; no separate pulse generator. The guarded executor checks endstops, direction, cancellation and limits, and returns executed displacement/status. Foreground scan state owns retries, retreat and the fresh settled DMS sample; the probe does not run the DMS bus in an ISR. Its raw corrected-digit backstop is not a smoothed pressure-brake target. G28 uses bounded queue homing moves; M3028 uses `checkHome()` / guarded motion, not independent foreground STEP (a stale comment remains in GCodeMotion.cpp). See [common executor ownership](../motion-timing.md), [scan call](../../Repetier/ScanProbe.cpp#L275-L304), [guarded admission](../../Repetier/Motion.cpp#L213-L365), [homing](../../Repetier/Homing.cpp).

**Open design/qualification, not the current stepped probe:**

For a future continuous probe, bound the maximum travel after the trigger by

```text
v_z × T_detection,max + d_stop(v_z) + d_quantization + d_uncertainty ≤ d_budget
```

`T_detection,max` includes ADC integration and phase, filtering, sample age, the longest foreground service gap, I²C and stop publication. `d_stop` includes any planner or step-executor tail after publication. Establish `d_budget` on the actual mount and bed using the smaller of their respective margins after the trigger. The historical calibration gives about 0.05 mm of deflection at 5,500 digits. The firmware's Digit-Z estimate is about 0.076 mm at 10,000 digits and 0.084 mm at 11,000 digits before quantization. Use these numbers to size a displacement measurement. The bed force limit and worst measured stopping distance set the usable speed. The [deflection history](thermal-and-force.md#elastic-hotend-deflection-and-digit-z) records the calibration.

At the ADS1100 datasheet minimum of 6.5 conversions/s, one 16-bit conversion takes about 154 ms before bus and software delays. Measure acquisition latency and noise, nozzle deflection, point repeatability and peak bed load at the existing step sizes. Then compare a bounded approach on the shared step executor with that baseline, including abort, stale data and endstop traces. [ADS1100 datasheet](https://www.ti.com/lit/ds/symlink/ads1100.pdf) · [Watchdog and heater service budgets](../heater-safety.md)

## Z-min screw adjustment and scan reach

The Z-min switch establishes physical motor Z zero during homing. Adjust the trigger position to keep clearance at the closest point of the bed under the expected warm conditions and allow the nozzle to touch the deepest point anywhere in the scanned XY area. When all contact points lie past the trigger, the deepest point needs travel equal to the gap at the closest point plus the bed's peak-to-valley variation. Both HBS and ZOS need room to detect DMS contact before the approach limit. HBS measures the grid, and ordinary ZOS updates its reference from one location. [Homing reference](../../Repetier/Homing.cpp) · [Scan approach limits](../../Repetier/ScanProbe.cpp)

The screw adjustment minimizes unnecessary approach distance. An early trigger puts the bed farther from the nozzle at home. Extra travel on approaches from that reference costs additional moves, settling delays and DMS reads. Both scans use the same coarse and fine approach. The scan uses `Z_ENDSTOP_DRIVE_OVER` to derive the mechanical approach limit. The time spent probing depends on the distance and the sampling delays at each increment. [Scan probe and limits](../../Repetier/ScanProbe.cpp)

After ZOS updates the mesh, `ZScrewAdjustment::calculate()` uses its largest signed contact value, `bedMeshHighestZSteps()`, which represents the closest point to the nozzle at Z zero. It estimates further thermal expansion and aims for about 50 µm of clearance there under the projected warm conditions. It converts the suggested shift to screw turns assuming 0.5 mm per turn. Full-bed reach still depends on the most negative contact value and the switch assembly's configured overtravel. Both extrema matter when evaluating the adjustment. [Mesh extrema](../../Repetier/BedMesh.cpp) · [Screw-turn advice](../../Repetier/ZScrewAdjustment.cpp) · [Thermal assumptions](thermal-and-force.md#historical-values-found-in-source-advisory-only)

## The HBS heating sequence

In heated scan modes, the firmware sets scan bed targets around **60 °C PLA** or **100 °C ABS** and initially brings the nozzle to a lower **100 °C** scanning temperature; a later step heats the nozzle to **210 °C PLA** or **240 °C ABS** and corrects the mesh for the hot nozzle's changed length (`BedMesh::applyThermalOffset()`). It waits for temperature tolerance, not an independently validated **10+ minute heat-soak** of the entire mechanism. These setpoints and temperature behavior are code defaults, not a general prescription for other hotends/filaments.

For repeatability, record bed and nozzle temperature, heating duration, material in the nozzle, sensor idle force and the mesh slot. A cold-state scan can be repeatable, as can a properly heat-soaked scan, but don't blend drifting mechanical states unknowingly. Heating conditions depend on machine build and the intended printing process.

[Scan heating stages and temperature checks](../../Repetier/HeatBedScan.cpp) · [Mesh shift](../../Repetier/BedMesh.cpp).

## ZOS (M3900) details

The firmware:
1. Disables bed Z compensation for calibration and loads the active mesh from external EEPROM if the current mesh is not valid **or the learning rate is 1.0** (default).
2. Uses the selected mesh point as anchor. In the spread path, `ScanPointSpread::fromMillis()` deterministically mixes clock bits, selecting nearby real interior supports with ±2 mm jitter, clipping to the measured hull and current travel margins; neighbor selection does not persist as a new anchor. The envelope is at most 40 mm per axis, not the historical ±3 mm jitter. Invalid support aborts; repeated timing may repeat locations. This is wear spreading, not a PRNG or a security source. [Spread rules](../../Repetier/ScanRandom.h) · [Caller](../../Repetier/ZOffsetScan.cpp#L285-L315).
3. Acquires a stable DMS idle reference and uses the shared point probe. Force must return to the idle band during release.
4. Estimates an offset `dZ=measuredZ - getZMeshDepth_CurrentXY()`. In ordinary mode, applies `learningRate*dZ` uniformly to mesh elements. The optional learning rate changes only the uniform shift magnitude. R and P parameters are no longer supported and are rejected before any scan or settings change.
5. Recalculates mesh extrema, marks the working mesh as unsaved, finishes, and prints Z-screw adjustment advice. **The normal ZOS completion does not save the mesh to external EEPROM**.

The measurement requires a bounded spread within each sample window. Slow baseline drift remains possible even when each window is stable.

[Z-offset scan implementation](../../Repetier/ZOffsetScan.cpp) · [Offset scan replay](../../tests/z-offset-scan.py)

## Two separate nonvolatile stores: DO NOT CONFUSE THEM

| Item | Nonvolatile storage | How it is written |
| --- | --- | --- |
| Manual Z offset, `Printer::zOffset.manualMicrometers()` | **Internal MCU EEPROM** zone `F_RF_Z_OFFSET` | M3006 and UI changes normally request a checksummed zone write immediately. A pending mesh transfer defers this write until the mesh is saved. |
| Bed mesh (multiple slots and chosen active slot) | **External I²C EEPROM** | HBS saves on completion; `M3902 S<n>` or UI ‘Save Bed Mesh’ for RAM modifications; mesh selection in M3009 / menu |

Stored dimensions are inclusive last indices. Loading checks both indices, the microstep count and the format markers before activating the payload. A failed I²C byte read leaves the mesh unavailable. Mesh preparation checks that its padding fits before writing another row or column. Interpolation uses the nearest edge for XY positions outside the sampled rectangle.

External mesh availability is board/hardware dependent; do not infer a physically fitted 0x51 EEPROM from a successful build (in particular RF1000). A save invalidates the destination sector first and reinstates the format marker after the payload has been written. A failed write leaves the working mesh in RAM and reports an error. An interrupted write can leave the destination sector unavailable on reboot. Saving to a different slot leaves the active slot marked as pending in RAM.

### Critical transfer operation: M3902 Z0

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
