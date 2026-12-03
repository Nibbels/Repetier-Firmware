# Task0032 — valid mesh and calibration ownership for automatic ECMP fade

## Scope and result

Reviewed production source: `932c8e20076d0e23095c01db708e154d7a0383e1`.
The S3.125 increment changes no production firmware. This owner argument
supplies the geometry premises of the [actual AVR arithmetic proof](Task0032-ecmp-rounding.md).
Together they bound valid automatic-fade Q23 publication to 0..419430.
They do not close E service, tracking lag, workload admission or release.

The complete calibration transactions revoke the working mesh before a
later foreground consumer can use changed XY/Z scale. An isolated raw-setter
counterexample bypassed the mandatory UI persistence tail and is not a
reachable firmware defect. No new clamp, restriction or invalidation hook
is justified. The test below preserves the full caller/owner sequence.

## Complete writer inventory

| Entry | Actual XYZ calibration mutation | Mesh/owner invariant |
| --- | --- | --- |
| Cold boot | Static `Printer::axisStepsPerMM_` initializer, then `EEPROM::init()` / `LiveSettings::applyBlock(Geometry)` | Working mesh is initially zero/unavailable; `RF.cpp::setupForPrinting` restores it only after EEPROM geometry load. Loader validates current coordinates and Z depth conversion before publishing format. |
| UI XY/Z microsteps | `UiSettings.cpp::UIDisplay::changeMicrostepSetting`, `Printer::setStepsPerMm` | Full affected pair validated before mutation; panel exclusion and idle/drain/recheck; all steppers disabled, homing/CMP revoked before scale change; mandatory persistence tail clears RAM mesh for any XYZ mask. |
| M206 XYZ steps/mm or Geometry field | `EepromZoneRuntime.cpp::EEPROM::update` -> `Session::hostEdit` -> `LiveSettings::applyBlock(Geometry)` | Unchanged host echo does nothing. Changed complete block is validated; admission invalidates meshes before publication and disables steppers; verified durable commit/readback precedes live setters. |
| Runtime full restore M502/UI defaults | `loadFull(true,false)` -> `LiveSettings::applyBlock(Geometry)` | Revokes outputs and disables steppers first. `Session::restore(fullReset=true)` initializes `AllAlerts` including Geometry; `loadFull` invalidates meshes before applying loaded blocks. This is the only nonstartup full-load call. |
| Derived parameter refresh | `Printer::updateDerivedParameter` | Does not write XYZ steps/mm. Other callers are M201/M202/menu acceleration edits or the boot/configuration paths above. |
| Tool settings | `Printer::applyToolMotionSettings`, UI extruder settings, `Extruder::applyCurrentSettings` | Writes only E calibration, not XY/Z mesh geometry. |

The private XYZ array has no other production writers. The public raw setter
has exactly two call sites: UI transaction and `LiveSettings::applyBlock`.
The latter has exactly two production callers: full load and M206 publish.
`Drv8711::setPairedMicrostepMode` has no callers; `setMicrostepMode` is reached
only by those configuration transactions. `drv8711Init` programs cold-boot
defaults before settings load.

There is no foreground dispatch between UI scale publication and the mandatory
persistence tail. DRV programming is synchronous GPIO shifting;
`updateDerivedParameter` may print, but `UsbSerial::write` only bounded-spins
and publishes the TX ring. ISR consumers do not read mesh geometry.
EEPROM progress can recalculate compensation, but only after the actual
`invalidateAllStored` has revoked CMP and cleared RAM. Host-edit progress
before admission sees the old valid geometry; after admission it sees no mesh.

## Complete transaction regression

`tests/task0032-mesh-calibration.py` extracts the actual UI helper,
`storeMicrostepConfiguration`, `invalidateMeshes`, and actual bed-mesh
storage/interpolation code. Low-level device and disabled-output adapters are
host fixtures, so this is not a linked-hardware qualification.

The mesh has X headers 0 and 32767 mm. Both 40000 and 80000 steps/mm pass the
actual general motion admission. The first header conversion is representable;
the latter would overflow signed32 if a caller bypassed mesh invalidation.

Running the complete UI transaction with UBSan and float-cast-overflow checks:

- XY success: scale changes, RAM mesh is cleared before save, later enable/load
  cannot reuse the invalid-coordinate mesh.
- External marker write/readback failure: scale has changed but CMP and working
  mesh remain revoked; settings save does not run.
- Clamped no-change action: no geometry invalidation or save; valid mesh remains.
- Z change: calibrated first-millimeter layer reset remains correct; RAM mesh
  is invalidated through the existing sequence.

Result: `Complete UI + EEPROM persistence + actual mesh: XY success/failure/no-change and Z reset PASS`.

The existing canonical host runner discovers `tests/*.py`, so this
regression is required by S3.125 exact-push CI. All generated C++ and the
executable live in a temporary directory. The lower-level host adapters
prove call ordering and fail-closed invalidation; they do not model hardware
interrupt timing or replace the linked image evidence.

## Fixed-fade geometry and Q23 bound

`PrintLayers::fadeMultiplier` is exactly 20. Admitted Z calibration satisfies
1 <= steps/mm < 65536. All reset owners convert this validated value; learned
fade start is a positive nominal layer strictly below one calibrated mm.
Hence 1 <= fadeStart <= 65535. Signed16 mesh extrema give relief R in [0,65535].
The current relief is read directly: fadeEnd = fadeStart + 20R <= 1376235.

`WorkingBedMesh::loadSector` and `prepareGrid` admit strictly increasing,
representable int32 coordinates before publishing availability. Depth cells
are signed16; `scaledDelta` uses exact unsigned32/64 multiplication and
truncation toward zero with 0 <= distance <= width, so each interpolation stays
inside its endpoint interval, including the second interpolation dimension.
Thus local depth stays within current mesh extrema and rise is in [0,R].

Depth mutations preserve these premises: uniform shifts validate extrema
before mutation and update both extrema; hole repair and flatten update extrema
before any foreground reentry; offset scans have compensation disabled and
either finish extrema or reload on failed correction. No ISR reads the mesh or
writes its geometry. All recalculation callers are foreground (`Commands` and
EEPROM service). The complete calibration transactions above preserve the
coordinate premise; a raw setter is not an admitted independent operation.

For `BedCompensation::calculate`, ordinary ratio is rise/(20R). Crossing
predicates imply 0 <= overlap <= layerSpan, with differences safely formed as
uint32 even across opposite int32 endpoints. Crossing ratio is
`(rise*overlap)/((20R)*layerSpan)` with exact uint64 products. Flat R=0 returns
zero. The exact real ratio is therefore at most 1/20.

Maximum product: `20*65535*(2^32-1) = 5629413633556500 < 2^53`.
Positive operands and quotients stay in binary32 normal range.
The [complete linked helper proof](Task0032-ecmp-rounding.md) establishes
correctly rounded binary32 conversion/division on this exact domain. With
u=2^-24:

`2^23/20 * (1+u)^2/(1-u) = 281475010265089/671088600 = 419430.475000006... < 419430.5`.

Scaling by 2^23 is exact. Positive `lround` consequently yields at most 419430.
The general `ExtrusionCompensation` owner must retain its admitted [0,2^23]
domain and 100% synthetic stress cases; this geometric premise is not a reason
to insert a new general-owner clamp.

## Change and qualification boundary

The owner inventory covers all current private XYZ-array writers and all
current foreground reentry points in those transactions. Source changes to
those owners, interpolation, extrema publication, fade selection or layer
adoption require this argument to be reviewed again. The helper fingerprint
gate detects arithmetic image changes; it cannot detect every possible
future caller/ownership change by itself. Retain both source and image
identities in the checkpoint evidence.

The full owner argument is a reviewed source proof corroborated by the
complete transaction sanitizer test, not a claim of machine-checked formal
verification. Exact S3.125 CI and immutable evidence retention are required
before carrying its new host checks into the next increment.

**`releaseProof=false`; FLASH FORBIDDEN.**
