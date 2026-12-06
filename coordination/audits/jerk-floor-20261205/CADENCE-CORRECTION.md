# Current cadence correction and Task0032 handover

**Question and gate:** Can accelerated M3028 Z retain the existing plateau cadence without issuing a too-early physical STEP after a late predecessor? Pass the reviewer's unmodified `--check-cadence` on all four images, preserve scan cadence, then prove sampled ramps, guards, cancellation and nested service. **Passed for the declared Z cases; not a whole-system integration or release qualification.**

- Current production candidate: [`bf0b3074f0e8a72d1cb7a4775d83d3272c0dce4d`](https://github.com/Nibbels/Repetier-Firmware/commit/bf0b3074f0e8a72d1cb7a4775d83d3272c0dce4d), isolated research branch `research/jerk-energy-20261205`.
- Exact four Arduino/recovery builds and host replays: [run #5](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47581788508), linked job [145867660375](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47581788508/job/145867660375).
- Evidence artifact [15958649104](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47581788508/artifacts/15958649104), SHA256 `52b6998487de72360428c9bc8679463323ad313c53c95bc9a059b7b32e79b03f`, 32989534 bytes. The local downloaded ZIP digest was independently checked. Full replay and selected exact linked inputs are archived alongside this note.
- Reference `157251bf1d01988f58a43f5f9a2b301d6e75ff38`. Independent reviewer [pinned inputs, executable test and findings](https://github.com/Nibbels/Repetier-Firmware/tree/cd2098cb0f2e8718ef82b1f2b50a2c96dea9c331/audits/2026-12-05-m360-jerk). The integration branch had advanced to `0afc391aa42777429463150e60e5a7ded05bd1a3` when last checked, with only PrintPause.cpp and pause tests changed from the reference; still recheck live target and PR #138/#143 before integrating. PR #142 remains separate and unmodified by this work.

## Cause and correction

A normal CTC compare schedules the vector, not the physical STEP. The broken candidate added the current post-edge phase and subtracted only the 51-cycle unconditional entry prefix. This is safe-conservative but adds about 666–687 cycles on every stable M3028 Z plateau. Blindly replacing 51 by a larger measured prefix or returning the nominal period would permit a short following interval after a late predecessor.

The short single-axis guarded Z path instead uses the normal compare-relative period and checks the physical edge deadline against the existing exclusive Timer1 ComparePhaseClock. With IRQs closed, the final low-byte TCNT1 sample, high latch, pending-compare flag, threshold comparison and port store have a fixed instruction sequence. The earliest phase is period minus conservative accumulated age minus the nine-cycle edge lead, clamped to zero. The timestamp is conservatively stored at sampled phase + ten clocks; if a compare is ambiguous, existing pending/skip semantics are used. A rejected edge restores the Z Bresenham subtraction before returning; no pulse, position advance, energy advance or extra STEP is consumed. On long intervals and other direct owners the existing conservative anchor remains. Verify the 9–10 clock instruction/bus bound and the 51-cycle legacy-prefix bound on the final linked images; these are not new empirical universal constants.

The first fix [e91169d9](https://github.com/Nibbels/Repetier-Firmware/commit/e91169d9c2fe42788d38bac57478ac8c0320cafc) passed the independent cadence gate ([run #1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47580370708)), but a 1,000-clock late-entry witness triggered 129 retries over the remaining 129 steps. The negative threshold clamp had a two-cycle phase asymmetry. The branchless clamp at [fcf7ba5a](https://github.com/Nibbels/Repetier-Firmware/commit/fcf7ba5ac35ca714800e3c6052a309f726931683) eliminated the recurring retries. Its warm RF2000v2 case exposed RX loss ID4 ([run #4](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47581358129/job/145866304636)): frame starts 636965 + i*640, completes +616; frame 4 completion 640141, needed read ID2 complete 640181, FIFO2 slack -40, one DOR. The final change moves the deadline calculation into the existing open directional-check window, closes before GPIO/clock/position mutation, and rechecks admission (blockAll, commandsBlocked, homing). Preserve the exact old absolute event schedule, plus the current-image relative plateau, as distinct test inputs. A transient missing qualified symbol in the new test was corrected in d185a84d; not a production failure.

## Measured isolated cadence and resources

The unmodified independent script used the archived baseline and the new exact candidate archive, all four results identical in plateau spacing. Both actual pin rises, not merely the nominal period, are checked.

| Board | baseline / broken / corrected M3028 STEP spacing (clocks) | fixed scan before / corrected | baseline / corrected Flash B | saved B | SRAM B |
|---|---:|---:|---:|---:|---:|
| RF1000 | 3201 / 3888 / 3201 | 3201 / 3201 | 246342 / 218190 | 28152 | 5462 |
| RF2000 | 3201 / 3867 / 3201 | 3201 / 3201 | 253324 / 225150 | 28174 | 5432 |
| RF2000v2 | 3201 / 3867 / 3201 | 3201 / 3201 | 253326 / 225152 | 28174 | 5550 |
| RF2000-X44 | 3201 / 3867 / 3201 | 3201 / 3201 | 248968 / 220814 | 28154 | 5445 |

Global SRAM unchanged. The fixed scan saves 157–158 exclusive CPU clocks per isolated running vector on the corrected images, not the broken candidate's 182–183. Running scan I-clear sample 397 -> 411; M3028 386 -> 401. The M3028 energy computation costs more than the old time ramp:

| Board family | acceleration vector cycles, reference -> corrected | plateau | braking |
|---|---:|---:|---:|
| RF1000 | 1510 -> 2212–2241 | 1301 -> 1407 | 1536 -> 2308–2333 |
| RF2000/v2/X44 | 1486 -> 2190–2219 | 1277 -> 1385 | 1512 -> 2286–2311 |

These are exclusive sampled vectors through RETI with no nesting (review phase indices 2–64, 105–135, 178–234). They are not WCET bounds.

## Extended linked replay

[guarded-linked-followup.py](guarded-linked-followup.py) executes the actual linked planner and Timer1 vectors, with the established instruction interpreter and the warm peripheral model. 28 cases per board, 112 total. All passed.

- Z distance return, jerk 0.4 and 0.05, independently compare each armed integer energy, exact floor root and expected interval, verify actual edge separation at least the armed period, STEP high time >=31, exact motor and direct ledger, unchanged nominal and suspended queue state. Each ordinary return: 240 pulses and 241 vectors, no retries.
- One 1,000-clock delayed entry at pulse 111: one rejected following vector, no ledger/arm advance; 240 pulses and 242 vectors; isolated plateau gaps 3201 except the intended late excursion (4201 clocks and conservative retry); 3201 restored. No permanent retry chain.
- Zero integer start/end, 13 steps/mm, 1300 steps/s², 80 step/s nominal, eight physical pulses in 79 vectors including split waits. Not a proof of the complete 32M-clock domain or all cancellation deadlines during such waits.
- Positive open and negative close guard: contacts at 0,1,119,120 pulses and no contact. Correct status at final allowed step; no extra pulse. Reference-loss and stop publication at 0,1,110,239,240 pulses; exact stop positions and no extra edges. Contact/cancel injected at vector boundaries, not all silicon contact transition phases.
- Warm heater-off PWM/OVF/ADC/RX model: fixed old absolute burst and current-image-relative burst at phase 0/63, 16 finite schedules of 32 frames (512 frames total), all ordered received, no DOR or firmware loss flags. All finite FIFO2 certificates sufficient, worst observed pair slack 51 clocks. The formerly failing RF2000v2 phase-0 absolute witness has 389 clocks observed pair slack. Actual nested RX/PWM/OVF invoked. No powered heater lease, foreground parser, analog UART or global schedulability proof. No E compare debt in this pure Z admission.
- Under warm competition, 94–99 extra Timer1 retries per 240 pulses remain (safety gate delays, not missed steps); plateau gaps 3205–4490 clocks across these schedules. Maximum sampled Timer1 elapsed through RETI 2815 clocks (includes nesting), largest raw I-clear sample 824 clocks across extended cases. The new path is not a general throughput/CPU improvement; do not hide the extra vectors or the increased ramp cost. The next optimization question is whether a small measured-phase correction can avoid predictable retries without repaying lateness, or an equivalent simpler scheduling design. Any optimization needs the same pinned negative controls and linked checks.

## Integration obligations (do not mark complete)

1. Task0032 reviews this exact production delta and coordinates with panel-jog and Z-scan. Preserve the fixed scan precomputation, no global jerk floor, the distanced M3028 ramp and the exact physical deadline/retry semantics. The new exact gate is specifically short accelerated **Z**; M3028 X/Y still use conservative anchor and require their own cadence/guard disposition before claiming all M3028 axes equivalent. Test long-wait transitions, cancellation during split waits, sticky compare and actual entry/tail/edge bounds, including the 32M-cycle rest case if admitted.
2. Migrate remaining stale source-extraction, digest, layout and old elapsed-ramp linked gates with equivalent behavioral assertions; no relaxing existing constraints to green. Remove retired fAcceleration/ComputeV/RampArithmetic only with appropriate layout/domain migration, not here. Run canonical, native/CMake/pair, supplemental and A73/CPU/stack/linked gates on exact latest combined images. Reprove RX/Timer0/thermal/Advance/CMP timing, powered heater lease and actual scan ADC/Timer1 phase. Warm finite pass is not the global worst case.
3. No PR #142 code included; do not mix the separate host-message audit. Integration and release approval stay with Task0032 and owner.

