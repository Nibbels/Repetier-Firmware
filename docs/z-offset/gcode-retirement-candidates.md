# G-code retirement assessment after the scan math change

This records earlier firmware revisions. For current homing, print admission, mesh commands and persistence, see the [current operator reference](scans-and-persistence.md#what-changes-a-mesh-or-a-slot).


## Owner decision after the assessment

The zScan branch now drops the M3902 R/E modes and M3941. M3902 Z/S, M105's
X35 field, M360 and M3013 remain available. The [current checkpoint](update-checkpoint.md)
records the measured four-board results after integrating the UI changes.
M3900 and M3901 remain available.

## Cost of the settings-only M3901 command

Both command numbers enter the same handler. M3900 can set X/Y/S and
starts the scan. M3901 lets a host inspect or change those settings without
starting motion, including in preparation for the next panel start.
[Full option and persistence reference](scans-and-persistence.md#z-offset-scan-commands-m3900-and-m3901).

A private RF2000v2 native full-link comparison uses the combined firmware
at `21d33142` and the same build inputs as the [four-board comparison](evidence/beta-ui-retirements-comparison.json).
Both removal variants discard the M3901 dispatch entry and the resulting
redundant M-number check at scan start. They retain M3900's complete
configuration, reporting and scan behavior as well as the panel path.

| RF2000v2 image | Raw Flash B | Difference B | Global SRAM B |
| --- | ---: | ---: | ---: |
| Unchanged control, reproduced by a fresh rebuild | 256574 | 0 | 6142 |
| Remove M3901, retain shared messages verbatim | 256686 | +112 | 6142 |
| Also shorten the four shared M3900/M3901 message prefixes | 256662 | +88 | 6142 |

All three images exceed the existing recovery budget. The observed
differences are whole-image results for this compiler and firmware.
Removing the settings-only command offers no Flash saving in either build.
The [reproduction package](https://github.com/Nibbels/Repetier-Firmware/tree/7948be0fedf2a7b1fa9057c242ac13bbb9dd4354/zscan/2026-12-04/beta-ui-21d33142/m3901-assessment)
contains both private patches, the original link maps and the matching compiler inputs.

The separate [pre-print command assessment](point-command-assessment.md)
tests the actual reduced interface, including M206 or panel defaults and
optional transient X/Y. It also explains the earlier 88-byte increase using
the linked dispatcher instructions and trampoline sizes.

## Original assessment and scope

The historical comparisons below use the earlier `f8487a0b` source.

The owner's request is to identify commands that could be sacrificed. This
assessment does **not** select a production retirement. All removal patches
and their builds are isolated from the task branch; the shipping command
set and UI are unchanged.

The most useful first package is **M360 plus the R/E editing modes of
M3902**, if the owner accepts the host-report and mesh-editing losses below.
Its actual combined RF2000v2 link saves **2308 Flash bytes** with unchanged
global SRAM. M3013 saves another substantial amount in an independent
experiment, but retaining its mesh dump is preferable for the initial beta
hardware diagnosis. Small command wrappers cannot close the remaining gap.

Source reviewed: `f8487a0b397c6981b037661c7bde835914862282`, production tree
`4d56d8d65a72a1adbca0da427ad006708711103b`. All 177 production-file hashes
match the retained clean `7fdea0ae` baseline image. The later target
`6511836` changes EEPROM persistence; `ac939aee` adds only documentation.
Neither changes these command handlers. These measurements do not qualify
an image merged with those later target revisions.

## Actual marginal measurements

All rows use the same pinned native AVR 7.3 toolchain, LTO16, libraries,
linker script and compiler date. These are RF2000v2 local raw probes. The
original Flash guard fails in every case; no gate or reserve was relaxed.

| Isolated candidate | Raw Flash B | Saved B | Global SRAM B | Minimum further saving B |
| --- | ---: | ---: | ---: | ---: |
| Unchanged scan candidate | 260318 | 0 | 6176 | 6878 |
| Remove M360 report | 258746 | 1572 | 6176 | 5306 |
| Remove M3902 R/E modes | 259588 | 730 | 6176 | 6148 |
| Remove M3013 mesh dump | 259334 | 984 | 6176 | 5894 |
| Remove M360 and M3902 R/E together | 258010 | **2308** | 6176 | **4570** |

The last column is raw Flash minus the optimistic 253440-byte ceiling:
253952-byte boot boundary minus two required 256-byte recovery reserves.
Actual whole-partition placement can require more. The combined package
recovers about one third of the current RF2000v2 deficit, but remains
oversized. Its saving differs by six bytes from the sum of the isolated
experiments; the measured combined link, not an additive estimate, is used.
M3013 was not combined with that package, so its independent saving must
not be added as an exact further result. No four-board saving or timing
qualification is inferred from this one-board resource assessment.

The [compact evidence record](evidence/gcode-retirement-local.json) pins
the original images, source manifests, patches and toolchain. Original ELF,
map, source-hash, input-audit and patch records are retained in the
[immutable evidence archive](https://github.com/Nibbels/Repetier-Firmware/tree/10fcfdd8c724f4a680dbcaed48906f9a04136d62/zscan/2026-12-04/gcode-retirement-f8487a0).
ELF files are oversized diagnostics, not installable
firmware.

## Recommended candidates and exact losses

### M360: configuration report — first ordinary candidate

The command owns `Printer::showConfiguration`, the `START_EXTRUDER_CONFIG`
macro, all `Com::config` overloads, the `Config:` prefix and their dedicated
field labels. The active root is `GCodeCommands::reportConfiguration`.
Their complete private removal saves **1572 B** in the measured image.

The lost behavior is the host-facing configuration/capability summary:
dimensions, limits, accelerations and tool parameters. A host that uses
this response loses that automatic information path. The current user's
actual host dependence on it has not been established by a printer test.

M115 firmware identification, M205 EEPROM reporting, the settings themselves
and generic serial/numeric printing remain. M205 is not a protocol-identical
replacement. `Com::tExtrDot` also remains because EEPROM reporting uses it.
This command's deletion removes a reporting subsystem, not motion or
temperature calculations, and requires no new persistent state.

### M3902, R and E only: optional mesh editing

The two modes jointly own `WorkingBedMesh::repairDeepestHole` and
`WorkingBedMesh::flatten`. The private variant saves **730 B**, including
explicit rejection of retired R/E parameters before any Z/S processing.

- R repairs the single deepest mesh outlier from its neighbours. Deleting
  it loses this firmware-side convenience; the scan, interpolation and
  thermal correction do not call the helper.
- E turns the existing raster into a flat zero-height mesh. Deleting it
  loses this editing operation; it does not delete the mesh grid or normal
  compensation enable/disable behavior.

**M3902 remains:** its Z shift and S save path, mesh availability checks,
transfer behavior, extrema and persistence are preserved. The Z/S command
body is byte-identical in the private experiment. An old compound command
containing R/E is rejected as a whole; it cannot silently execute only its
remaining Z/S portion.

These are modes of an existing command, not two additional scans. Their
removal is independent of the already-retired third Z-correction scan.

### M3013: sizeable, but retain during beta diagnosis

The formatted reporter is now reached only through M3013. HBS and ZOS no
longer call it. Removing dispatch, handler, reporter, the unused wrapper,
exclusive text and obsolete test stubs saves **984 B** in the final private
image.

The lost behavior is remote numerical inspection of the active or selected
stored mesh: grid values in steps/mm, orientation, dimensions, offset,
warpage and slot information. That information directly helps diagnose the
first hardware scan. The recommendation is to retain it at this stage.

Mesh acquisition, compensation, EEPROM slots, M3009 selection, M3902
editing/saving and shared field-error reporting remain. The mesh/storage
and HBS replays passed; the final ZOS replay passed after removing only the
obsolete reporter extraction and stub, with all assertions retained. These
focused checks do not replace full retirement qualification.

## Small or low-priority alternatives

The following byte counts are **existing linked attribution, not measured
removal savings**. Shared callees, LTO interactions and dispatch changes
prevent treating those counts as an exact deletion delta.

| Candidate | Current attributed code/text | Loss and limitation |
| --- | ---: | --- |
| M116 | 110 B | Loses the barrier that waits until all active heater targets are simultaneously within tolerance. M109/M190 remain, but sequential waits do not have identical semantics. Heater control and periodic safety services remain shared. |
| M3941 | 33 B | Loses the immediate dedicated optional-temperature report with two decimal places. M105 still reports the X35 measurement with one decimal place and normal throttling; its 332-B sensor helper must remain. Not present on RF1000. |
| M3901 | Not measured | Loses configure/query-without-start behavior. Its handler and scan settings remain required by M3900, so no complete scanner subsystem disappears. |
| M201 and M202 | Not measured | Loses host-controlled print/travel acceleration changes. Panel, EEPROM, settings and planner calculations remain. This is a printing-workflow compatibility loss, not removal of the acceleration implementation. |

M116 and M3941 may be reasonable final simplifications if their interfaces
are unused, but are poor substitutes for addressing kilobytes of missing
space. No removal build was spent on those small candidates.

## Protected functions and already-completed retirements

The current [Task0032 contract](../../coordination/tasks/Task0032.md)
explicitly says **M3028 remains usable**. Its endstop repeatability/hysteresis
diagnostic is technically distinct from normal homing and the bed scan:
`Printer::checkHome` is 808 B and its exclusively called
`PrintLine::runGuardedMoveTo` is 1486 B in the baseline image. Other inline
admission/text costs also exist. These linked sizes are not a measured
retirement delta. Removing it would reverse an existing owner decision;
it is not part of the ordinary proposed package. Shared physical motion,
position accounting and protection would still be needed.

M3912, M3079, pressure protection, scan/compensation, EEPROM recovery and
validated writes, WobbleFix, retrofit outputs and the 5-micrometre live
offset transfer keep their existing contracts. M3950 retains diagnostic
history. Removing an interface cannot justify removing safety checks or
shared implementations still called by the panel or normal workflow.

G2/G3, G20 support, ordinary M111 simulation/debug, M85, M3010, M3029,
M3053–M3055, M3200, M500/M501/M503, M3913/M3914 and M908 are already absent
from active dispatch; old documentation entries do not represent new
Flash savings. Required rejection of unsupported input modes stays.
M303 is also absent from active dispatch, while PID autotuning remains
reachable from the panel; its implementation and sine calculation cannot
be removed by deleting an already-absent G-code interface.

## Integration boundary

This is a concrete assessment package, with reviewable private patches and
measured losses. No feature removal was committed to the task or target
branches. A selected production retirement must update its actual callers,
exclusive helpers, command documentation and relevant behavioral tests,
preserve protocol rejection and surviving workflows, then pass the normal
four-board canonical/native/CMake/pair gates on the integrated source.
The current [hosted scan round](evidence/beta-f8487a0-ci.json) remains failed
on Flash budgets, with successful requested host checks; UI work stays with
its separately assigned worker.
