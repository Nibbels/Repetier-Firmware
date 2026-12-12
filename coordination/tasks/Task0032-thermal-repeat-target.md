# Task0032 / CU057 — retain thermal supervision on repeated targets

## Current checkpoint — 12 December 2026

**Narrow P0 repair integrated as Main `769412d1fc192bc628e712fe0a978bb6aa86c4bd` and independently reviewed; exact integration qualification pending.** This fixes an existing thermal-progress bypass without selecting a new temperature, timeout, convergence or host-abort policy. All broader CU057 and Task0032/0036 obligations remain open.

## Defect and independent expectation

At Main `48ecaa87baaece0993b8f18b1390ae9154ce965f`, `TemperatureController::setTargetTemperature()` calls `stopDecouple()` for every active accepted request, even when its effective target is unchanged. The actual hotend wrapper invokes it on each M104/M109 request. Repeating the same request therefore restarts Full/NoRise observation and erases an established Hold phase. The bed wrapper already leaves an unchanged active target alone.

An identical active target represents the same heating demand. Repeating it must not buy another thermal observation window. A genuine changed target retains the existing fresh-window behavior; passive, invalid and forced-off requests retain immediate revocation. Independent leases, watchdog progress, sensor plausibility and absolute cutoff remain separate defenses.

The actual-source characterization uses the existing ADC converter, PID, setters, Full/Hold logic, fault confirmation, ledger and shutdown. Scheduler/ADC inputs and external owners are the existing host fixture, not a physical thermal plant.

| Original source case | Observed result in the finite fixture |
|---|---|
| Stalled hotend, one accepted 100 C request | NoRise at 13.1 s after Full phase start; targets and requested duties zero. |
| Same request repeated each second | Still 100 C target, duty 255 and no fault at 30 s; observation repeatedly restarted. |
| Established Hold, subsequent temperature drop beyond the existing hold limit | HoldFailure at 13.1 s after phase start. |
| Same Hold case with repeated identical requests | Hold erased, replaced by Full; still duty 255 and no fault at 30 s. |
| Corresponding repeated bed requests | Existing fault still fires because the active equal-target bed path is already idempotent. |

All six characterizations ran on RF1000/one hotend, RF2000/two hotends and RF2000/one hotend: 18 cases. The precise 13.1 s is derived from this fixture's 100 ms cadence, existing strict `>12000 ms` observation and original confirmation count. It is not a hardware response bound or global WCET statement.

## Selected repair

Inside the existing active-target branch, compare the effective validated target with the prior target before assignment. Call the existing `stopDecouple()` only when they differ. No new stored state or API is introduced.

All guards run before this comparison. ForcedOff, invalid/nonfinite targets, heating inhibition, completion ownership, autotune and invalid PID calibration retain their prior output/target behavior. Passive/off requests still run `clearTargetTemperatureState()`. A genuinely lower active target still revokes current duty before assignment. Hotend-cooler refresh, return value and pause notifications retain their order and occur even for identical accepted active targets. A genuinely changed target still resets its observation.

The final two-path source patch was independently reviewed against these branches. It does not repair broader CU057 host-result handling, M116 cancellation membership, the Full/Hold phase-start gap, or convergence policy. Those remain explicit separate obligations.

## Maintained regression

`tests/temperature-control-replay.py` adds five scenarios to the existing complete replay: repeated target during Full and Hold, both again across clock rollover, and a genuine retarget followed by repeated requests. The latter must receive its own complete fresh window, rejecting a repair that simply removes every phase reset.

The new maintained regression was run first against unchanged production source. It fails at `cu057-target-repeat-full`: after 15 s, target 100 C, duty 255 and cause None. With the repair, the complete maintained replay passes: RF1000/one hotend 167 cases, RF2000/two hotends 173, RF2000/one hotend 167, both existing mixed CU056 profiles and shared-cooler controls. All 15 new profile/scenario combinations reach the expected NoRise/HoldFailure at the independently derived 13.1 s, with all targets/duties cleared. No existing assertion or threshold was weakened.

Local diagnostic logs: failing baseline SHA-256 `858a7ecd638d8ff733d630f45e9d0736cc6220322f7a047086313ef690cff53a`; passing complete replay `cc8882b54df0a0bade68083c17ab9fcd299d3ba41eec67f23d7e6f1da8f3714c`. Maintained source and regression are the reproducer; generated logs stay outside Git. No additional raw archive is needed solely for reproducible local logs.

## Integration gate

Exact push runs: [Canonical #2816](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48911455236), [Native/CMake/pair #1252](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48911455176), [Supplemental #1772](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48911455192). At this checkpoint, Canonical has passed host/four-AVR, A73 and IRQ stages and is running its linked replays; Native has passed its four builds/CMake and awaits the final canonical pair; Supplemental is successful. Neither unfinished workflow is recorded as accepted.

The exact Main push must pass canonical four-board recovery/host/linked checks, Native/CMake/pair and Supplemental. Inspect its actual artifacts and record source identity, Flash/SRAM/recovery deltas and any affected timing evidence before acceptance. A local host pass or prior green CU070 candidate is not this image's qualification. No further functional integration while that gate is pending or failing.
