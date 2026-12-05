# M3028 and fixed Z-scan timing after removal of the period tables

The research change saves 28,696–28,716 bytes of linked application Flash on each supported board. In a linked Timer1 replay, the fixed Z-scan uses fewer CPU clocks at the same STEP cadence. The M3028 Z return moves more slowly at its 5,000 steps/s plateau on all four boards. Keep the candidate in research until its compare scheduling, response under concurrent load and affected regression checks have been qualified.

## Revisions and scope

- Baseline firmware `157251bf1d01988f58a43f5f9a2b301d6e75ff38`. [CI evidence](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47575478298/artifacts/15957100340)
- Production change `634ef72b839cedd9a568d62b067ae33d468077a1`. The candidate build `8b01f87365c2b37d9066c6abb04047e20365ea2e` and research head `7440610b027789aed8b3724ffe834f0acf19d0a6` share its `Repetier/` tree `02dd753f672ee78695a38baee59d673527102076`. [CI evidence](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47576976945/artifacts/15957265113)
- PR #142 changes M360 capability reporting and M119 cancellation. The ramp and period-table changes are separate. [Host audit](https://github.com/Nibbels/Repetier-Firmware/pull/142)

## What changed on the simulated pin

The replay runs the linked AVR instructions from each archived program with emulated GPIO and Timer1 CTC. The M3028 case calls the linked `PrintLine::prepareDirectMove` for the positive Z distance-return leg. Both planners publish 240 steps, a maximum of 5,000 steps/s, and entry and exit rates of 256 steps/s at the same admissible Z jerk of 0.40 mm/s, 1,280 steps/mm and 100 mm/s². The fixed scan starts with the production-format constant-rate slot. Each case then runs the complete Timer1 compare vectors through RETI and records all 240 rising edges. The tests sample isolated execution without nested IRQs or foreground interference. They do not measure switch contact on approach, ADC phase, UART response or motor behavior.

| Boards | M3028 STEP spacing on plateau, clocks | M3028 vector cost on plateau, clocks | Fixed-scan STEP spacing, clocks | Fixed-scan vector cost on plateau, clocks |
|---|---:|---:|---:|---:|
| RF1000 | 3,201 → 3,888 | 1,301 → 1,242 | 3,201 → 3,201 | 1,269 → 1,086 |
| RF2000, RF2000v2, RF2000-X44 | 3,201 → 3,867 | 1,277 → 1,218 | 3,201 → 3,201 | 1,246 → 1,064 |

Timer1 still receives a nominal period of 3,200 clocks on the M3028 plateau. The new path includes a sample of TCNT1 after the Z edge and its accounting in the returned compare delay, subtracting a fixed 51-clock entry allowance. This raises OCR1A to 3,866 on the RF2000 family and 3,887 on RF1000. CTC gives an edge separation of OCR1A + 1 in these steady cases. On the RF2000 family, the cost of the sampled acceleration vectors also rises from 1,486 to 2,023–2,052 clocks, and braking rises from 1,512 to 2,119–2,144. These samples cover pulse indices 2–64 and 178–234 respectively. [Executor and compare anchor](https://github.com/Nibbels/Repetier-Firmware/blob/634ef72b839cedd9a568d62b067ae33d468077a1/Repetier/StepExecutor.cpp#L958-L1001)

## Why 28 KiB is plausible

Each baseline ELF contains 26,624 bytes in five `HAL::CPUDivU2` period tables. Removing them explains approximately 93% of the gain. Net savings beyond the tables are 2,072 bytes on RF1000/X44 and 2,092 bytes on RF2000/RF2000v2. Global SRAM consumption is unchanged. An independent Arduino rebuild of each of the eight board/revision combinations reproduced the application and recovery HEX hashes. The linked FastRoot98, exact energy-floor and period-hint checks also pass on the four candidate images. [Original table measurements](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0025.md#L61-L76) · [Per-board size comparison and jerk replays](https://github.com/Nibbels/Repetier-Firmware/blob/7440610b027789aed8b3724ffe834f0acf19d0a6/coordination/audits/jerk-floor-20261205/REPORT.md)

## Qualification and reproduction

The candidate passes the 65,536-value period replay and the focused jerk-settings and guarded-drive replays. The standard pause/offset, direct-enable and refill-arrival tests still require migration. The separate Timer1 CPU-budget audit expects the old gain-shift loop and fails before producing a whole-vector budget. A73 itself completes on the four candidate images. Its static `acyclicAdmissionMaskedBodyCycles` for Timer1 rises by four clocks on each board (RF1000 2,054 → 2,058, RF2000 and v2 2,060 → 2,064, X44 2,035 → 2,039). This metric is a conditional body bound. The recorded edge spacings above are sampled instruction-level observations.

The two input ZIPs contain the original build summaries and the exact per-board HEX, symbol table and disassembly required by the replay. The script verifies member digests for the pinned comparison. The source checkout for the interpreter can be the baseline or the tested candidate. Python 3 is sufficient.

| Replay argument | Input |
|---|---|
| `--repo` | Firmware checkout containing the pinned AVR interpreter |
| `--baseline` | `baseline-inputs.zip` |
| `--candidate` | `candidate-inputs.zip` |
| `--output` | Destination for the JSON report |
| `--check-cadence` | Also accepts a replacement build with matching fixture ABI and exits with status 1 if any sampled plateau spacing differs from baseline |

With the archived inputs, reproduction mode exits with status 0. Cadence-check mode reports four slower M3028 plateaus and exits with status 1. All four fixed-scan plateaus match. `timer1-results.json` contains both the planner outputs and the phase samples. `candidate-a73.json.xz` and `candidate-linked-roots.json.xz` retain the corresponding complete diagnostic outputs.
