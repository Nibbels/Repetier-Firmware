# UI Flash cleanup — 2026-12-04

## Scope and comparison identity

This report records the owner-authorized display cleanup in
[PR #131](https://github.com/Nibbels/Repetier-Firmware/pull/131).
The matching comparison baseline is
[`ac939aee967ff36c433a3123f443fc5f7c7930bf`](https://github.com/Nibbels/Repetier-Firmware/commit/ac939aee967ff36c433a3123f443fc5f7c7930bf),
and the code candidate is
[`2e3c9b2d`](https://github.com/Nibbels/Repetier-Firmware/commit/2e3c9b2dc202211f52132e3a39612c922e0d0a3a).
The independent microstep field-persistence repair in the baseline is retained;
its resource effects must not be attributed to this UI cleanup.
The candidate also incorporates the subsequent proof/test-only target revision
[`58d3cee7`](https://github.com/Nibbels/Repetier-Firmware/commit/58d3cee774b2fbb86f8279124ae70f1d27a68e18).
That target advance changes no firmware input relative to the comparison baseline.

The four configurations are RF1000 (16×4), RF2000 (20×4), RF2000v2 (20×4)
and the X44 retrofit (20×4). The earlier
[zScan UI inventory](https://github.com/Nibbels/Repetier-Firmware/blob/272159530a4e9060f2f0b7e3ae3b37b8f595136c/docs/z-offset/ui-resource-handover.md) identifies historical
opportunities; its older image is not the before-image for this comparison.
This report records the complete successful software checks and measured linked
resource changes below. Source deletion alone is not used as evidence of a saving.
The later report/checkpoint commit changes documentation only; the qualified code
and test inputs remain pinned to the revisions below.

## Implementation rationale

- Share repeated axis, motor-current, manual-position and controller formatting;
  retain the actual hardware distinctions, values, units and selection rules.
- Retire unused historical custom-template fields. The supported contract is
  the templates actually shipped for RFx000, rather than unused extension fields.
- Store status text literally, including M117. Homing uses literal status strings;
  bounded Flash page/message expansion remains available for firmware dialogs.
- Store plain information/action rows as Flash text pointers. Submenu rows retain
  their action, type and visibility metadata. Handle action-page OK before reading
  rows as submenu entries; preserve confirmation and recovery admission.
- Remove automatic horizontal scrolling, its state, periodical advancement,
  length calculations and offset handling. `printCols` is `UI_COLS + 1`, including
  the terminator: 17 bytes for RF1000 and 21 for the 20-column configurations.
- Keep the selector in column 0 and the submenu arrow in `UI_COLS - 1`, with the
  terminator at `UI_COLS`. Simplify `printRow` to the one-text API its callers use.
- Remove only the 25/50/75-percent fan shortcuts; keep adjustable speed, off/full,
  fan operation and persistence. Simplify the existing sensor-selection cycle.

Vertical navigation, active edit markers, filters, expert settings, microsteps,
motor currents, WobbleFix, physical outputs, the 5-µm transfer, emergency UI,
thermal/motion safety and recovery margins remain in scope for preservation.
The source buffer sizes above describe the representation, not a linked SRAM delta.

## Architecture: a built-in menu system

The display code is a small menu/rendering infrastructure embedded in this
Repetier firmware. `UIDisplay`, `UIMenu` and `UIMenuEntry` provide reusable row
rendering, navigation, filtering and action dispatch. `UiMenu.h` declares the
shipped pages, and `%xy` fields connect those templates to `UiFormatting.cpp`.
The actual values and actions directly use RFx000 motion, heaters, sensors,
compensation and settings; they are not an independent hardware-neutral GUI.

This explains why the source contains both general menu machinery and
printer-specific code. The useful menu infrastructure remains. This cleanup
reduces its unused extension contracts and duplicated formatting paths without
introducing a replacement framework or a second production renderer.

## Visible changes shared by the configurations

Tables use the original `%xy` field notation where displayed values vary.
The homed `*` indicator remains in the dynamic **menu** labels; the following
changes apply only to the transient Homing **status** text.

| Status before | Status now |
| --- | --- |
| `Home X %hx` | `Home X` |
| `Home Y %hy` | `Home Y` |
| `Home Z %hz` | `Home Z` |

| Fan shortcut label before, 16 / 20 columns | Now |
| --- | --- |
| `Fan to 25%` / `Fan to     25%` | Removed preset |
| `Fan to 50%` / `Fan to     50%` | Removed preset |
| `Fan to 75%` / `Fan to     75%` | Removed preset |

X/Y position pages no longer show the constant `Max:N/A` field on any board.
For 20-column displays, row 2 changes from `Min:%sx Max:%sX` to `Min:%sx`,
and from `Min:%sy Max:%sY` to `Min:%sy`, retaining its leading row space.
The RF1000 versions additionally receive the unit placement listed below.

## Fixed substitutions with unchanged displayed contents

These substitutions remove special formatting mechanisms, not visible wording.

| Old mechanism | Replacement | Visible result |
| --- | --- | --- |
| `%U1` | Literal `\005` in the shipped main-page templates | Same thermometer glyph |
| `%U2` | Omitted | Same empty content |
| `%Xt`, robust PID confirmation | Literal `Less overshoot` | Same text, starting in column 0 |
| `%Xt`, dynamic PID confirmation | Literal `Faster response` | Same text, starting in column 0 |

Unused sensor/heater error-template remnants and the generic unused extruder-page
template are removed with their exclusive fields. They had no shipped visible row.
The now-unused RF1000 Z-Max N/A renderer and the shared N/A string, plus the old
Yes/No, selection glyph, hotend-version and surface-mode macros, are also removed.

The retired unused custom-template fields are `%Dx`, `%Dy`, `%HO`, `%PN`, `%LL`,
`%Se`, `%Xl`, `%er`, `%la`, `%X0`–`%X9`, `%ew` and `%oC`. Their deletion does not
remove a shipped menu row. Retained actual current, microstep, Advance, sensor,
compensation and output controls use their existing live fields.

## Exact RF1000 label changes

Only the 16-column variants change here. Values, signs and units are retained;
menu selectors and unrelated row-padding spaces are not included in this table.

| Before | Now |
| --- | --- |
| `Kurts Wobblefix` | `Wobblefix` |
| `Preheat profiles` | `Preheat prof.` |
| `Digit Homing:%FH` | `Digit Home:%FH` |
| `Digit CMP:   %FC` | `Digit CMP: %FC` |
| `I_e0: %M0` | `E0:%M0` |
| `E0-Steps/mm:%S0` | `E0 st/mm:%S0` |
| `I-drive min:%Xm` | `I-min:%Xm` |
| `Sens.:%XS` | `S:%XS` |
| `Pos-Feedr.:%sK` | `Pos-Feed:%sK` |
| `Z-Step: %Sz um` | `ZStep:%Sz um` |
| `Bed cutoff: %VcC` | `Bed cutoff:%VcC` |

## RF1000 position pages and numeric spacing

Quotes below delimit the complete row template and expose its leading space;
they are not displayed. The first coordinate row now uses all 16 columns.

| Page / row | Before | Now |
| --- | --- | --- |
| X / 1 | `" X%hX%x0 %x3mm"` | `"X%hX%x0 %x3"` |
| Y / 1 | `" Y%hY%x1 %x4mm"` | `"Y%hY%x1 %x4"` |
| X / 2 | `" Min:%sx Max:%sX"` | `" [mm] Min:%sx"` |
| Y / 2 | `" Min:%sy Max:%sY"` | `" [mm] Min:%sy"` |
| X/Y / 3 | `" F=%sf(%sK)"` | `" F:%sf %sK"` |
| Z / 1 | `" Z%hZ%x2%x5 %sC"` | `"Z%hZ%x2%x5"` |
| Z / 2 | `" Min:%sz Max:%sZ"` | `" mm Min:%sz %sC"` |
| Z / 3 | `" F=%sF(%sK)"` | `" F:%sF %sK"` |

The RF1000 Z page drops its fixed `Max:N/A`: its `%sZ` renderer returned only `N/A`.
Actual RF2000/v2 Z-max state remains unchanged. The full `Cmp` marker moves
to RF1000 row 2; it is not replaced by a new one-letter indicator. Both position
values, real minimum-endstop state, feed value/unit/source and movement mode remain.

| RF1000 formatting before | Now |
| --- | --- |
| Movement-mode suffix ` (Offset)` | ` Offset` |
| Movement-mode suffix ` (GCode)` | ` GCode` |
| Position fields `%x0`–`%x6`: minimum three integer columns | Minimum one integer column |

Position fields retain their sign and **two decimal places**; only minimum padding
changes. This shared formatter also serves existing information pages, whose
layout is otherwise unchanged. The 20-column numeric padding, mode suffixes and
position layout remain unchanged apart from the shared X/Y `Max:N/A` removal.

## Display and navigation verification

`python3 tests/ui-workflows.py` passes RF1000, RF2000, RF2000v2 and X44 with
AddressSanitizer/UndefinedBehaviorSanitizer. It extracts production functions and
menu tables, checking physical clipping, empty/full/overlong rows, buffer guards,
submenu-arrow placement, selectors, edit markers and 16/20-column alignment.
Existing navigation/filter, preheat, recovery and 5-µm assertions remain and pass.
`git diff --check` passes.

The independent preprocessed inventory found 18 representative RF1000 rows that
previously exceeded 16 columns; all 18 fit after these changes. It found no
remaining representative nested-menu/action-page overflow on the four configurations.
Those 18 old RF1000 rows were the 11 labels listed above, the coordinate and
feed/source rows on each of X/Y/Z, and the Z movement-mode row. Overrun depended
on the rendered value (for example a paused extruder or a long sensor name) and
included the selection/arrow columns. The inspected shipped fixed dialog
strings did not require horizontal scroll at their respective display width.
Signed-coordinate boundary examples retain their complete values and both decimals:

| Complete first row | Display cells |
| --- | ---: |
| `X:200.00 -100.00` | 16 |
| `Y:245.00 -200.00` | 16 |
| `Z:195.00 -194.99` | 16 |

This is bounded evidence for the audited fields and representative operating
values, not a promise that arbitrary oversized or invalid numeric values fit.
All row writes remain physically bounded. A future longer supported label/value
needs a suitable layout; silent reliance on horizontal scrolling is no longer valid.

M117 was already literal and clipped to `UI_COLS` by `setStatus`; scrolling could
not recover its discarded suffix. The old automatic advancement ran only for
`menuLevel > 1`: information pages (level 0) and the main menu (level 1) already
had no automatic horizontal scroll. Existing overlong information rows are a
separate layout limitation; for example, the 20-column `eCMP: 100.00%@Z:  0.20`
example contains 22 cells and was already clipped. This cleanup does not claim to
repair every pre-existing information-page layout.

**The boot eye animation and graphical startup logo are explicitly kept.**
The boot/glyph source comparison is identical after excluding only the deleted,
now-unused `shift = -2` initializer. Normal CGRAM restoration is unchanged.
No hardware experiment or flashing was performed for this report.

## Qualification repairs and their limits

The first candidate exposed a variable-index scaling loop inside the atomic
X/Y direct-position getter after LTO. The shared formatter now takes the two
constant-address snapshots before its common conversion/formatting path. The
general interrupt-mask analyzer was not waived to accept that loop.

The smaller `UIDisplay` also requires the AVR replay fixture to follow its real
layout. The fixture uses named member offsets, removes the obsolete `shift`
write, and verifies the entire layout against linked DWARF. Its Direct/C1 and
reset controls retain their original assertions. The incoming target's PID,
DigitCompensation, calibration and motion-E checks are preserved.

The subsequent four-image build exposed two exact-name assumptions in A73:
RF1000 and X44 now label the unchanged heater-clock and watchdog-progress
helpers with a numeric `[clone .lto_priv.N]` suffix. The two analyzers accept only
the exact reviewed name or that suffix, require a unique match, and reject
missing/ambiguous helpers, `constprop`/`isra` variants and malformed names.
All existing source, control-flow, call, I-bit, TOV3, W1C and timing checks remain.

The full local four-image A73 replay with NetworkX 3.4.2 has no lost previously
passing status or new diagnostic error relative to the baseline. Its snapshot,
grant and continuous-mask cycle bounds are identical to the baseline. The
dependent service, joint-chain and overflow gates also pass on the same captured
images with separately documented local report/container provenance. These
diagnostics supported the repair. The fresh CI results are listed below;
whole-firmware release obligations remain separate. The distinct failed original
artifacts are retained as failures, including their empty A73 outputs.

## Linked Flash and SRAM measurements

The comparison uses the matching canonical artifacts, the pinned toolchain and
unchanged build/recovery policy. ELF section sizes, image/map hashes, layout-probe
statistics, A73 provenance, compiler versions and all four board identities were
verified by `ui-resource-compare.py`. Delta is candidate minus baseline.

| Configuration | Baseline raw Flash | Candidate raw Flash | Raw delta | Baseline padded Flash | Candidate padded Flash | Padded delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 244,662 | 241,296 | -3,366 | 244,918 | 241,552 | -3,366 |
| RF2000 | 251,116 | 247,836 | -3,280 | 251,372 | 248,092 | -3,280 |
| RF2000v2 | 251,120 | 247,838 | -3,282 | 251,376 | 248,094 | -3,282 |
| RF2000-X44 | 246,982 | 243,638 | -3,344 | 247,238 | 243,894 | -3,344 |

Layout padding remains **256 bytes per image** in both builds. Both required
256-byte recovery margins and all recovery image checks remain intact. The Flash
gain is therefore a real unpadded-image reduction, not recovered padding.

| Configuration | Baseline static SRAM | Candidate static SRAM | Delta | Free SRAM before stack, now |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 5,779 | 5,741 | -38 | 2,451 |
| RF2000 | 5,743 | 5,709 | -34 | 2,483 |
| RF2000v2 | 5,861 | 5,827 | -34 | 2,365 |
| RF2000-X44 | 5,758 | 5,724 | -34 | 2,468 |

Static SRAM is `.data + .bss + .noinit`. The final column is remaining capacity
before stack, not a claim of globally proven safe stack headroom. The existing
contextual stack/caller and interrupt diagnostics pass on each exact image.

`UIDisplay` shrinks from 117 to 103 bytes on RF1000 and from 121 to 111 bytes on
20-column boards. Its row buffer saves 12/8 bytes and the two retired state bytes
save another two. The remaining **24 bytes of SRAM** are the two old compiler
sensor-switch tables (11 + 13 bytes); the shared cycle uses a four-byte Flash
table. The linked `.data` and `.bss` changes agree with this accounting.

### Where the RF2000v2 reduction appears

The conservative ELF subset named `UIDisplay::`, `UIMenuEntry::`, `ui_*` or `uid`
shows the following changes. Functions and Flash objects are distinguished by ELF
symbol type, and overlapping/aliased storage is counted once.

| Directly named UI subset | Before | After | Delta |
| --- | ---: | ---: | ---: |
| Program code | 30,786 | 28,168 | -2,618 |
| Flash data (text, menus and other named objects) | 6,106 | 5,486 | -620 |

**Within that program-code subtotal, `UIDisplay::parse` falls from 7,636 to
5,412 bytes: 2,224 bytes less.** Shared helpers, unnamed LCD data and code inlined
into other owners lie outside this conservative subset. The whole-image saving
is 3,282 bytes; the named subset is not a second independent measurement to add
on top. LTO can move code between symbols, so these changes do not isolate the
net saving of each individual feature. The primary benefit is reduced program
logic, with a smaller additional benefit from simpler data.

## Other Flash consumers in the qualified RF2000v2 image

The largest linked function symbols give a useful map of where to investigate next.
These are final sizes, not savings achievable by deleting source files: LTO
inlines parts of the call graph into individual symbols. In particular, a
command dispatcher or the entry point covers more than its visible source body.

| Linked function | Bytes | Responsibility |
| --- | ---: | --- |
| `GCodeCommands::dispatchMachine` | 11,816 | M-command dispatch and handling |
| `dispatchScanWork` | 10,706 | Bed-mesh / Z-offset scan state and measurement |
| `TemperatureController::autotunePIDPrepared` | 9,558 | Automatic heater PID calibration |
| `UIDisplay::parse` | 5,412 | Expand LCD templates and format values |
| `Extruder::manageTemperatures` | 4,684 | Temperature acquisition, regulation and fault handling |
| `PrintLine::prepareQueueMove` | 4,488 | Prepare motion for the planner queue |
| `GCodeInput::processFrame` | 3,752 | Serial command parsing and validation |
| `main` | 3,668 | Entry point with inlined startup/runtime work |

Five `HAL::CPUDivU2` timing lookup arrays occupy another 26,624 bytes of Flash
data (15,360 + 6,144 + 2,048 + 2,048 + 1,024). They convert step frequencies to
timer intervals; replacing them trades storage for execution time on a real-time
path. Neither the timing tables nor heater tuning were changed in this UI task.

The 9,558-byte PID autotune routine is a plausible *separate* feature decision
for a constrained build, because it performs calibration independently of
everyday LCD rendering. Actual use frequency is unknown. The shipped sketch has one direct caller
of the public autotune routine: the shared confirmation path for the robust and
dynamic tuning menu choices, which covers both bed and extruder. Retiring the
calibration capability would require an alternative for heater or sensor
replacement, a review of supported workflows and a new linked measurement. There is no removal recommendation
for normal heater regulation or the motion timer on these size figures alone.

Source: canonical final artifact 15803738495, `RF2000v2/symbols-by-size.txt`
(SHA256 `dd1678c00fc949749aa0ee079c541ab716b257339cb4b942cbeb829b050124b6`),
`RF2000v2/build/Repetier.ino.elf` and the matching archived sketch `HAL.cpp`.

## CI, artifact and qualification identities

Qualified PR head: `2e3c9b2dc202211f52132e3a39612c922e0d0a3a`.
GitHub-tested merge: `b9a8832d3b3c13336c20958748b9a6a11ad848a3`.
Composed target: `58d3cee774b2fbb86f8279124ae70f1d27a68e18`.

| Evidence | Exact run / outcome |
| --- | --- |
| Canonical host suite, four AVR recovery images, A73 and linked production replays | [#1856 / 47253283010](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253283010), success |
| Native, CMake and paired Arduino/native checks | [#292 / 47253283094](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253283094), success |
| Supplemental active checks | [#812 / 47253282976](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253282976), success; two active jobs passed, historical guarded jobs skipped |
| Matching baseline | Canonical [#1850](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242433055), Native [#286](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242432919), Supplemental [#806](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242432990), success |

| Original uploaded artifact | Artifact ID | ZIP SHA256 |
| --- | ---: | --- |
| Baseline canonical ac939aee | 15794073293 | `a04f82dc41084aca10bbaaf2ba25d93c6d1a78a746edb7e04c3551e381794589` |
| Candidate canonical b9a8832d | 15803738495 | `b1694474f5b4ed146683f3818b1497d5ddcc25b1243daa7398505ce8c7091cdd` |
| Candidate native b9a8832d | 15802644801 | `116b058deb570d0e227549f14b4be3db696e4789e52d2b86980eac65112026f3` |

All 20 firmware image members (`.elf`, `.hex`, `.bin`, `.eep`) are byte-identical
between the last diagnostic-failure candidate d92034ea and the final qualified
b9a8832d candidate. The last correction changes only the two analyzer files.
The original failed reports remain failures; they are not relabeled as CI passes.

Permanent evidence: [the permanent evidence archive](https://github.com/Nibbels/Repetier-Firmware/tree/3bdb52aeddecfae72064bfd1f557406c7b4c5f52/ui-flash-cleanup/2026-12-04-b9a8832d).
The retained manifest distinguishes original ZIP digests from selected tar.xz
containers and records member hashes, scope and omissions. It includes the
resource comparator and output, exact images, relevant reports, both distinct
failures and the local repair diagnostics. The final native selection retains
all audited object payloads needed by the unchanged pair checker.

### Disposition

The owner-authorized UI cleanup is implemented and passes its existing software
checks. It is ready in PR #131 for composition by the designated Task0032/0039
integration owner. This is not a firmware release or hardware acceptance. The
global release-proof fields and remaining motion/safety obligations are unchanged.

The zScan inventory cited at the top belongs to a different candidate. Its old
6,554-byte deficit cannot be declared closed by this measurement; the combined
zScan/UI image must be linked and measured after composition.

The report/checkpoint follow-up is documentation only and reuses the exact
qualified production/test inputs under the documentation-only rule in
`coordination/TASKS.md`. No production integration is performed by this side task.
