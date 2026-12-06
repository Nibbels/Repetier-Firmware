# UI Flash cleanup — 2026-12-04

## Current checkpoint

**Software qualification complete; ready for the designated integration owner.**
The owner-authorized side task is implemented in [PR #131](https://github.com/Nibbels/Repetier-Firmware/pull/131)
on `task/ui-flash-cleanup-20261204`. The qualified code is
`2e3c9b2dc202211f52132e3a39612c922e0d0a3a`, and the exact tested PR merge is
`b9a8832d3b3c13336c20958748b9a6a11ad848a3` against
`58d3cee774b2fbb86f8279124ae70f1d27a68e18`. No integration-target write or
hardware test. Task0032/0039 retains production integration ownership.

## Owner decisions and bounded scope

- Keep the eye animation AND graphical startup logo unchanged (explicit owner
  correction to review item 5.A).
- Support the actually shipped RFx000 templates. Remove unused historical
  custom-template fields and their exclusive text remnants.
- Remove empty/static field mechanisms, literalize Homing status text and
  retire RAM-status template interpretation. Keep dynamic homed menu labels,
  literal M117, bounded Flash message expansion and safe truncation.
- Remove only the 25/50/75-percent fan shortcuts; keep adjustable speed,
  off/full, fan control and persistence.
- Share repeated motor, axis, controller and message renderers while keeping
  their retained outputs, numerical behavior and real hardware special cases.
- Simplify plain menu/page data and the repeated sensor selection cycle.
- Remove automatic horizontal scrolling (subsequent explicit owner decision)
  and size the line buffer to the physical 16/20 columns plus its terminator.
  Reserve the submenu arrow cell safely. Preserve necessary values and units;
  list every shortened visible label as old/new text in the evidence.
  RF1000 positions retain two decimals, lose padding, and put the unit/Cmp on
  available rows. Its fixed Z-Max N/A is removed; actual RF2000 Z-Max remains.
- Keep expert settings, microsteps, currents, WobbleFix, physical outputs,
  5-µm transfer, emergency UI, confirmation/admission, thermal/motion safety,
  EEPROM/protocol and both recovery margins.

Production scope: `Ui*`, exclusive unused panel-message declarations,
Homing status literals only. Preserve the active C1 tool-motion transactions.
Adapt actual-source UI replays to the selected contracts without weakening
behavioral assertions. No workflow replacement or compiler change.

## Qualification and resources

Canonical [#1856](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253283010),
native/CMake/pair [#292](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253283094)
and supplemental [#812](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253282976)
succeeded for the qualified code above. Both active supplemental jobs passed.
Four linked images, actual-source UI replays and the existing linked checks passed.
The unchanged build and test inputs qualify for documentation-only evidence reuse.

Measured against the matching canonical artifact for
`ac939aee967ff36c433a3123f443fc5f7c7930bf` (same firmware as the composed
target; independent microstep persistence fix already present):

| Board | Flash saved (raw and recovery-padded) | Static SRAM saved |
| --- | ---: | ---: |
| RF1000 | 3,366 B | 38 B |
| RF2000 | 3,280 B | 34 B |
| RF2000v2 | 3,282 B | 34 B |
| RF2000-X44 | 3,344 B | 34 B |

The guarded parser has at most two simultaneous frames; this is a contextual
diagnostic, not global stack proof. Both recovery margins and all live
navigation, safety and admission checks remain. No hardware or release
qualification is claimed. Link and measure the combined zScan candidate before
applying the savings to the earlier deficit.

See the [complete report and visible text changes](../../docs/ui-flash-cleanup-20261204.md)
and [the permanent evidence archive](https://github.com/Nibbels/Repetier-Firmware/tree/3bdb52aeddecfae72064bfd1f557406c7b4c5f52/ui-flash-cleanup/2026-12-04-b9a8832d) for artifact IDs, hashes, failures, retained exact
images and the reproducible comparison.
