# zScan / Task0032 production synchronization — 2026-12-05

## Exact identities and ownership

Selected production source: `d9424b515673128d2348cba3c93a5c1f74cc2044` (Task0032 S3.141).
Last completely qualified canonical binary inputs to this investigation:
`33788c6916c447844ebb0a6ed55d0420b091f9e3` (69-byte slots).
Previous zScan baseline: `4059e4dfcd00eac86922dc2ba0a830997c2e0aca` (85-byte slots).
Task0032 remains sole production integrator. No production edits or merges by this worker. No hardware experiments or flashing. The separate docs PR #135 was not merged.

The complete repository comparisons and workflow diff are in [source-alignment.json](source-alignment.json).
4059→33788 changes only Motion.h and MotionPlanner.cpp among production files, with no build-policy change.
33788→d9424 changes five proof/documentation files, including one additional post-build audit invocation in firmware-check.yml; production sources and compiler/linker settings do not change. The full trees are NOT identical.
Canonical #1924 and native #360 were running when the selected d9424 source was checked; supplemental #880 passed. Until the actual new artifacts have been compared, do not claim that d9424's exact linked binaries have been tested. Source/build-policy equivalence is not a binary identity assertion.

## Canonical evidence

All three 33788 CI workflows passed: [canonical #1923](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47506854311), [native/CMake #359](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47506854315), [supplemental #879](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47506854313).
Canonical artifact 15927483822, SHA256 042b43e50d66724116c1af217af30ba7ccaf8dfbe74bd20241197acdb27ac7b9.
The new [build-input comparator](compare_build_inputs.py) was executed on canonical #1922 and #1923. It checks expected full commit IDs, ELF/HEX/disassembly hashes against the linked A73 report, per-board source manifests, compiler versions/options, compiler command databases, link configuration and raw generated linker/binary members. Only known temporary directories, build timestamps and compile-database list order are normalized. 173 prepared source files and 77 compile units per board; precisely the two Motion files changed. All normalized config comparisons passed. Generated linker layouts and binaries differ, so numerical/IRQ proofs were actually rerun, not transferred by source comparison alone.
Comparator blob: 6bb9b2da1845eead27a03a129b056f000e35db08. Full comparison JSON SHA256 0b089e6890a5bbac31351625793bb995b6cee7b5eb7a1e8ec8670ccc0f5589ed.

## Executed linked analyses

The [compact linked results](linked-results-33788.json) record exact image hashes, four-board results, scopes and raw-report hashes.
All five analyses were successfully executed against #1923:
- idle_bound: 28 reviewed branch cuts per board, identical cut-site instruction bytes to #1922, 438 reachable instructions; 730 own cycles.
- adc_cadence: 33 comparisons per 32-sample batch under the explicitly conditional stationary interrupt-admission premise.
- fit_equivalence: 2290 reachable instructions per board compared against the 44dc8d50 numerical reference, exact control flow and operands modulo accepted relocation; carried own fit limit 373424 cycles.
- compose: repeated the finite-window service-demand calculation for the new exact IRQ report. RF2000v2 full-wire-load fit bound 827897 cycles, ADC reservation lateness budget 1057572 cycles, conditional remaining budget 229675 cycles. Full-wire demand is not a loss-free UART guarantee.
- thermal_masks: additional local conservative masked-own-cycle bounds, including nested callees and all branch outcomes except explicitly excluded Timer3-overflow tests in the no-wrap scenario.

Static SRAM / conditional generic A73 free bytes (not a scan-specific stack proof):
RF1000 5435/1064, RF2000 5401/1194, RF2000v2 5519/1076, X44 5419/1195. All four gain 400 bytes over the 85-byte layout.

### New thermal mask results

| Board | HeaterSample::read no-wrap / unrestricted | setHeaterDuty | tryThermalWatchdogFeed |
|---|---:|---:|---:|
| RF1000 | 304 / 680 | 423 / 799 | 316 / 316 |
| RF2000 | 299 / 861 | 458 / 1020 | 344 / 344 |
| RF2000v2 | 299 / 861 | 458 / 1020 | 344 / 344 |
| X44 | 299 / 738 | 420 / 859 | 308 / 308 |

Units: conservative own CPU clocks in the local masked section, not measured actual execution times, not complete scheduler admission bounds. Unrestricted traversal may overcount independent Timer3 wrap-test outcomes. The A73 conditional foreground maximum of 983 cycles and these local unrestricted bounds use different scopes and cost models. Do not equate them. Even the no-wrap path does not close the prior sufficient 320-cycle admission premise; a bound exceeding the premise is not evidence of an actual deadline miss.

## Reproduction / retained scripts

The original four scripts are pinned at [a50d68bf2235ba5d8695caf077fff5a983f36644](https://github.com/Nibbels/Repetier-Firmware/tree/a50d68bf2235ba5d8695caf077fff5a983f36644/zscan/2026-12-05/integrated-idle-adc-4059e4df).
For the rerun only the SHA constant in idle_bound.py changed from 4059e4dfcd00eac86922dc2ba0a830997c2e0aca to 33788c6916c447844ebb0a6ed55d0420b091f9e3 (Git blob 2adaa3c7915b2a84f0ae72c3b995ab7bea922b29). Other three scripts are unmodified. The exact numerical reference artifact from 44dc8d50 has SHA256 db0d6beb15298dba03227a9035e7d57a1fef13c9da163e17d0bd2f07dac0efc4.
The new thermal_masks.py and predecessor raw report are stored as [thermal-mask-preparation-4059.tar.xz.b64](thermal-mask-preparation-4059.tar.xz.b64); decoded archive SHA256 0f472e76fafa5d780bff92e857519ee21624c388a6567d1a093056658801885d; script SHA256 e01e1372a7294318dfb39d224109e0e7d760783a45cdd45d7d01ab857ac83fd8. The rerun script accepts the exact expected canonical SHA as input.
Raw #1923 report files and all five scripts were packaged as conversation artifact zscan-exact-33788-proof.tar.xz (SHA256 169ddadfe2cbc4629713e40e9e78530f8b065f1737dbdb199d4139faef0f145d). The entire raw rerun tar is not duplicated here; the repository contains the reproducible scripts, inputs and compact outputs.

## Next qualification step

Recheck HEAD before any further proof transfer. Compare exact canonical #1924 artifacts using the comparator once available. Task0032's new foreground_open_budget.py and cumulativeForeground.maxForegroundClocksByOpenInstructionCount are relevant shared machinery for the outstanding ADC/thermal foreground bound: compose cumulative masked charge rather than repeating an independent maximal blackout on every resume. Do not apply S3.141's isolated pure-E motion cover directly to stationary scanning. Establish actual stationary-entry transition, healthy foreground and IRQ-admission contracts, ADC publication and heater consumption/grant liveness, LCD/DMS/UART work and context-specific stack. This does not close the whole scan or whole-firmware release proof. No scan-fit variant investigation is restarted.

releaseProof=false.
