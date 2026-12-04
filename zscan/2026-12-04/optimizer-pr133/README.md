# Z-scan optimization and first-fit handover

[PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133) head `f72c25a01b1796a133551e95a2610c224cdf0f83`, base `943a7625fef6fa1ccc6c2e1f0250bd2369956d7d`, tested merge `9c06479511cd13449fba4b359ba7808600c7a7cd`. Task0032/0039 owns the integration branch. [Canonical #1878](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47385796668) · [Native/CMake/pair #314](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47385796620) · [Supplemental #834](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47385796623)

All three hosted checks are green for the tested merge. The verified Canonical ZIP was artifact 15870990635, SHA-256 `673989044aa710b73d41ed7e8c2aed7aeb42e4cac2b91fb57f1aa2730adbe270`.

## Production changes

- Both scan owners refresh the grid and guarded Z travel from live calibration at scan entry. The current steps per millimetre also set the approach allowance when folding manual Z offset into a mesh. Z overtravel is stored unsigned within the validated geometry range. Probe contact coordinates remain within the signed mesh domain.
- Digit Homing uses the same statically initialized DMS values before the first scan. The settings replay exercises an actual start of the pressure averaging service before geometry refresh, halved and doubled XY resolution, Z overtravel above 32767 and retained manual lift.
- The active raster keeps its step stride and position limits. The unused stride and margin copies, four overwritten timestamps, the redundant raw extrema pass and the redundant release-start marker are gone. The validated padded grid computes its extents before publication.
- The affine regression also accumulates the constant-model residuals from the same centered force values. It accumulates their squares in sample order. The contact criterion, candidate order, stored mesh layout and motion contracts are preserved.

The resource comparison uses clean pinned native builds at the exact base and tested merge. All four recovery layouts and both 256-byte margins pass. Eleven focused host replays pass on the test merge. [Resources and host replay inventory](resources-native.json)

| Board | Raw Flash change (B) | Global SRAM change (B) | External gap after recovery padding (B) |
| --- | ---: | ---: | ---: |
| RF1000 | -366 | -17 | 7330 |
| RF2000 | -358 | -17 | 678 |
| RF2000v2 | -358 | -17 | 674 |
| RF2000-X44 | -366 | -17 | 4822 |

## Fit work

All 292 Canonical cases match the previous results bit for bit, including the published float fields and phase sequence. The largest observed slice drops from 100,224 to 77,254 own cycles and the fixed nine-point first slice from 37,997 to 29,460. The conditional own-cycle bound is 364,518 for setup and 373,424 for any advance across all boards. The baseline for both bounds is 490,494. The worst elapsed bounds at 16 MHz are 49.1290625 ms for setup and 50.339375 ms for any advance. For at most nine points, the first-setup bound is 21.538875 ms. Maximum fresh visible COMPB flag to OCR0B write is 3872 cycles within the 4031-cycle deadline. The direct foreground stack bound increases from 264 to 273 B. Maximum measured fit-only stack is 133 B. [Elapsed composition](fit-elapsed-1878.json) · [Canonical case summary](replay-summary-1878.json)

The linked first-fit cost binds the sealed capture to the setup phase. The any-advance bound covers all admitted phases including publication. The elapsed bounds apply under the stated healthy stationary Timer1, Timer0 compare and interrupt-demand premises. The resulting free stack budget depends on the rest of the firmware and interrupt nesting. [Prior exact-image evidence](https://github.com/Nibbels/Repetier-Firmware/tree/0549b8503c038947ded5abe0a69b9b455216cca5/zscan/2026-12-04/clearance-first-fit-25b5247a)

## Last guarded move and thermal service

For a successful guarded scan at an admitted rate of 1–5000 steps/s, linked Timer1 reaches its regular idle regime within 74,201 cycles (4.6375625 ms) of final validation RETI. This covers the slow split countdown and the possible sticky compare before the normal TOP 3000 regime. The first eligible conversion for the final clearance window starts at least 115 firmware ms after arming. The analysed case uses drained queue and direct output, inhibited physical E, cleared correction and healthy returning IRQ paths. [Timer1 composition](timer1-composition-1878.json)

The Canonical RF2000v2 full-clearance replay starts with an empty final pressure window after modeled move return and regular Timer1. Three eligible conversions are acquired and the first fit begins 530.404125 ms after origin. Its observed elapsed duration is 2.5221875 ms. Timer3 and Timer5 ages at fit entry are 92.640 and 92.576 ms from their previous timer snapshots. The next actual grant intervals are 101.6175625 and 101.616 ms. A separate last-window replay posts the temperature flag during the fit and renews both grants at 100.989625 and 100.978625 ms. Both cases run with a powered bed, tool targets off, no host bytes, released keys and no LCD redraw. For the general setup bound, fit-entry age plus the time from the fit return to the next actual commit has 150.775625 ms for Timer3 and 150.7859375 ms for Timer5 when aged from the prior OCR write. [Full thermal replay](thermal-full-1878.json) · [During-fit flag replay](thermal-last-window-1878.json)

The AVR interrupt admission, flag and RETI premises use the ATmega2560 datasheet. The replay uses a simulated plant and modeled AVR peripherals. Whole-program joint timing across other user input, LCD and thermal states, final stack qualification and hardware acceptance remain open. [Microchip DS40002211A](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf)

## Reproduction

The retained image manifest records the original Canonical artifact digest and the exact binary and report member hashes. `linked-inputs.py` reconstructs a smaller ZIP with those members from the four compressed ELFs and `ci-inputs.tar.xz`. Use the pinned AVR toolchain and the firmware checkout at the tested merge. The listing reconstruction reapplies the archived source annotations and checks exact hashes for every board.

The [reproduction bundle](reproduction.tar.xz) retains the proof scripts and executed results. It records the tested image SHA, ABI, fit oracle, short-compare phase controls and heater commit times. The fit composition also takes the previous immutable arbitrary-COMPB-phase composition from the linked prior evidence. The software verification is scoped to the stated fixtures and conditional linked bounds.
