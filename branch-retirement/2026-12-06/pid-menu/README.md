# Task0032 — PID menu / EEPROM persistence replay

## Current handoff (2026-12-05)

- Base: acbca7e8a2a9438274995afefa1d8274ec37ad54.
- Production review branch: review/pid-autotune-eeprom-20261205, [PR #144](https://github.com/Nibbels/Repetier-Firmware/pull/144), head 70826d7570c20157ee1f685233bffecefd914850.
- Focused probe b07e7734cbca2497d9eff97a3e33a23299450c84, [run 47571334392](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47571334392), job 145834639975: success. Identical Repetier tree aee9f376760b8545cdc574a6c92d1a64b9d8b249 and tests tree 32edd2942ba017c65ea2cd887744d7d6fa3fba05 on PR and probe. This additional diagnostic does not replace canonical qualification. Full run log: [replay.log](replay.log).
- Canonical PR runs 47571332587 (firmware), 47571332568 (native), 47571332592 (simulation, success); firmware/native still in progress at archival. Integrator must verify exact tested merge and required AVR/linked gates before merging. No direct integration write, no printer experiment.

## Results (P/I/D, all three host profiles)

Old persisted T0 = 77 / 7 / 111. Actual confirmed robust menu choice, 210 C, simulated ADC relay cycles. Real PID code, actual menu confirmation/status setter, thermal LiveSettings encode/decode, production runtime save/boot loadFull, checked Session / Storage / validation / FactoryDefaults / repair. Simulated byte device, unrelated board/motion outputs and LCD transport; not full linked AVR or physical LCD capture. Existing thermal-only cases retain their counted save seam; the new menu cases require real byte storage.

| Case | target/duty | RAM P/I/D, calibration | status | restart P/I/D, calibration | alerts |
|---|---|---|---|---|---|
| Save verified | 0/0 | 9.44512/1.07331/5.9969, valid | PID saved | same, valid | 0 |
| First changed PID payload byte write timeout | 0/0 | same, invalid | EEPROM fault | 12.5/3.2/18, invalid | 0x101 |
| First changed PID payload byte wrong verify readback | 0/0 | same, invalid | EEPROM fault | 12.5/3.2/18, invalid | 0x101 |

Fault injection happens after Writing is durable: TransportFault vs NeedsRecovery. Both retain terminal EEPROM admission lock before reboot, then repair only Hotend0, request ordinary recovery acknowledgement (EEPROM check/OK, Verify defaults / OK to confirm), and do not authorize heating. The calibrated identity is still invalid even though factory gains are valid numeric settings. These results are for the specified fault points, not a rollback guarantee for every fault timing.

Regression counts: RF1000 122, RF2000 dual 124, RF2000 single 122, plus 2 shared-cooler cases = 370 passed. Both saved and no-store completion paths checked. M303 was explicitly retired in 2b0ac3aca2a7; do not restore it or tell users to use X. Non-saving internal call prints values not saved, leaves live gains untouched. No production edits in UI or EEPROM owner files. The temporary probe's workflow is removed at this archival commit, not part of PR. First probe run 47571262493 failed compilation because newly captured heater status macros were missing; corrected before green run.

Remaining: canonical full AVR/replay and native comparison on actual integration candidate; exact current target may move under 0032. No claim of release/hardware qualification.
