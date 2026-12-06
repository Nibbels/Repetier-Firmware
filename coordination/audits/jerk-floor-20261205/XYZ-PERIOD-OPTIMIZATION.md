# XYZ guard cadence and shared exact reciprocal — focused qualification

## State and next action

Question: can guarded M3028 X/Y/Z use one physical edge gate and avoid unnecessary retries, with a faster exact energy-period calculation? Acceptance: unchanged independent plateau/scan comparisons; same linked energy, pulse counts, physical edge lower bounds, stop/contact results, nominal/queue isolation; no loss in declared warm schedules; faster linked reciprocal. **Focused gate PASS, not qualified integration or release.**

- Production candidate `796f19e9dd886362008e91c0a786f40d0950eee5`; test-only continuation `cb49000fc5f61f3cd48f7ce0e86ce2449c4a9029` verifies identical Repetier tree.
- [Four-board builds, host tests, independent cadence, linked period job #11](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47584395111). Extended linked step initially stopped at RF2000 peripheral fixture assertion; use #12 below, not a claim that #11 is fully green.
- [Full linked XYZ replay #12](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47584769387/job/145877124459): PASS, exact #11 production images reused.
- Intermediate predictor `6b3769357a121fcc7ebc03f4ef89d9e9448f936b`: [#7](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47583408598) four boards / 112 linked Z cases / eight independent comparisons PASS.
- X/Y common gate `f6e0dd98b3bd5cc2122d064fec73fbbe8cf778f7` [#10](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47584166425) is the original fixture witness, not a fully qualified intermediate.
- Archive inputs: #11 artifact 15959379097 SHA256 `638dadc3f785149593fd9cb5cfa217d79ba368fb62831ded100299942ab69507`; #12 artifact 15960265638 SHA256 `582db778e3a075dde4b1cfed5af472b064e86c43042345f25f7c2a3fd338932c`. Both downloads independently SHA256 checked. #10 artifact 15958914368 SHA256 `1bbbb0b09dbb73b574b26e87d59cea88ef42aed98d8f291bd1a835b01642a02f`. #7 artifact 15959721874 SHA256 `bf512e938d09ed5c5ef798dd7c2750043d8c3857b5789d40f7d4507a3373f208`. The current evidence archive preserves full results and selected exact linked inputs; old partial followup is not substituted for the completed #12 result.

## Changes and evidence

1. Learn the smallest measured post-edge phase within the same guarded motion, excluding first pulse and resetting on long periods. Next compare adds only the observed excess. Predictor is an optimization, not admission authority: the physical gate and rollback still enforce the minimum period. Previously 94–99 redundant warm vectors per 240 Z steps. Now zero in all declared schedules, including the 1000-clock delayed-entry cases.
2. Share the actual GPIO gate across X/Y/Z. The same Timer1 ComparePhaseClock tracks the latest physical Z or guarded XY edge; the latter conservatively reduces age relative to Z. Guarded XY exclusively owns one axis, no CMP/queue interleaving, and rechecks the disabled/cleared compensation and admission state. Preserve normal motion and scan ownership; verify those paths on combined images. Independent axis scales X=160, Y=128, Z=1280 steps/mm, acceleration X=240000, Y=192000, Z=128000 steps/s², 5000 step/s plateau. Final switch observation is not another physical pulse.
3. Shared period helper: additional 513 16-bit floor reciprocal knots (1026 B) in ranges [512,1024] stride2, [1024,2048] stride8, [2048,4096] stride32, [4096,8192] stride64. Chord interpolation error is below one, slope <=244. Low 16 bits of residual q*d-32000000 suffice for a signed exact correction for d<8192 (residual lies in [-d,2d-1]). The prior high domain remains unchanged; exact division handles <512. One common direct/queued period owner, no duplicate solver. Host dispatcher exhaustively tested all 65536 denominators, and linked helper tested all 7680 low denominators on each board (30720 comparisons), plus fallback and high-knot neighbors. Low-domain measured cycles 232–256 -> 87–136, mean 244.061 -> 125.628, with 99–169 cycles saved on every sampled low denominator. Helper stack sample 3 -> 7 B, not whole-path stack. These are isolated linked measurements, not IRQ WCET.

## Final measured scope

304 linked cases, 76 per board: 28 Z, 24 X, 24 Y; 37232 physical pulses in total. Every sampled armed energy, expected integer period and rise-to-rise lower bound, high time, direct position/motor ledger, final contact, cancellation, nominal and suspended queue state checked. All 32 warm schedules deliver 1024/1024 frames with no DOR/loss and sufficient finite FIFO2 certificates. All 304 cases zero retries. Additional alternate latch-order executions are not included in 304/1024 counts. Minimum sampled FIFO2 slack across these schedules 474 cycles; maximum sampled Timer1 elapsed 2764, largest sampled I-clear window across all cases 814 cycles. Heater-off finite replay, not powered, not a global timing guarantee.

| Board | Flash before original replacement B | current B | saved B | global SRAM before -> current B |
|---|---:|---:|---:|---:|
| RF1000 | 246342 | 220398 | 25944 | 5462 -> 5464 |
| RF2000 | 253324 | 227352 | 25972 | 5432 -> 5434 |
| RF2000v2 | 253326 | 227354 | 25972 | 5550 -> 5552 |
| RF2000-X44 | 248968 | 223016 | 25952 | 5445 -> 5447 |

RF2000v2 pinned Z warm-0: `bf0b3074` 339 T1 vectors, 98 retries, 587966 exclusive CPU clocks, edge span 1402050 clocks; predictor 241 vectors, 0 retries, 505884 clocks, span 1317609; final 241 vectors, 0 retries, 483838 clocks, same span. 17.71% less exclusive T1 work versus prior cadence correction on this fixed schedule. All three axes recover 3201-clock isolated plateau spacing after the single late-entry witness, without early physical pulses.

## Fixture correction, not a firmware repair

Original #10 RF2000 Y warm phase63 hits TCNT5 read at cycle 512192–512193, linked PC 0x23286 in watchdogProgressLive(), values 2000/2001. Shared fixture assumed all timer16 read ties in T0B were ADC batch stamps. Task-private subclass classifies actual linked read owner, checks both watchdog values live, and replays both latch orders. No shared assertion removed. #12 reproduces on exact old image, then executes all axes on final image (same tie at PC 0xe886); both orders produce identical motion and RX results. The original source/firmware was not changed by this correction.

## Integration obligations

- Integrator Task0032 owns ai-firmware-review; no push there, no merge, PR142 untouched. Latest observed target `e2ee9b51815cfd42c149c4192590a3845c83d50c`; compare actual tree and concurrent PRs again before integration.
- Review cross-axis physical clock ownership (only guarded pure-axis exclusive), compiled 9/10-clock edge/sample bound, long-period transitions, cancellation during split waits and 32M-clock domain, sticky compare handling, endpoint zero, driver wake/limits, scan/retreat ADC phase, queue/direct switching with E debt, powered heater lease and full concurrent IRQ/stack/SRAM budget. Exact periods do not imply unchanged instruction schedule on normal queue path.
- Migrate old time-domain ramp layout/source digest/linked proof gates to equivalent new behavior; preserve historical evidence. No weakening to green. Remove obsolete storage only with layout and proof migration. Run required canonical/native/pair/supplemental on exact combined four images per AGENTS and TASKS before integration. Do not equate finite warm tests with general WCET or physical machine qualification.
- The measured benefit is sufficient to stop adding optimizations before integration; prioritize these open proof obligations over another isolated root/table experiment.
