# UI Flash cleanup — 2026-12-04

## Current checkpoint

IN PROGRESS. Owner-authorized UI side task on `task/ui-flash-cleanup-20261204`.
Baseline: `46db48fa8dfacd26385158a315ecdb6a93f34361`; exact push Canonical
[#1846](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699787),
Native/CMake/pair #282 and Supplemental #802 passed. No integration-target
write, hardware experiment, flashing or release authorization. Task0032/0039
retains production integration ownership.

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
- Horizontal scrolling remains enabled pending a separate consumer inventory.
  The owner asks which actual messages need it and notes the possible buffer
  reduction; this is not yet a decision to truncate or remove content.
- Keep expert settings, microsteps, currents, WobbleFix, physical outputs,
  5-µm transfer, emergency UI, confirmation/admission, thermal/motion safety,
  EEPROM/protocol and both recovery margins.

Production scope: `Ui*`, exclusive unused panel-message declarations,
Homing status literals only. Preserve the active C1 tool-motion transactions.
Adapt actual-source UI replays to the selected contracts without weakening
behavioral assertions. No workflow replacement or compiler change.

## Qualification and resources

Pending candidate qualification: affected actual-source UI replays, four AVR
and recovery images, native/CMake/pair and existing supplemental/linked gates.
Record exact candidate/tested merge, runs, artifact hashes and raw versus
recovery-padded Flash separately. Source deletion is not a measured saving.

Baseline artifact: `firmware-evidence-46db48fa8dfacd26385158a315ecdb6a93f34361`,
ID 15789713098, archive SHA256
`77e423b09e34ef1ada4132e605c123cb1e6e6d65208e96d72ff354370a3c1d62`.
The earlier zScan UI inventory remains historical evidence and is not the
current before/after resource comparison.
