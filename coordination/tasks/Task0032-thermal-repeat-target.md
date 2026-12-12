# Task0032 / CU057 — retain thermal supervision on repeated targets

## Current checkpoint — 12 December 2026

**Narrow P0 repair qualified on exact Main `769412d1fc192bc628e712fe0a978bb6aa86c4bd` for the existing development gates.** This fixes an existing thermal-progress bypass without selecting a new temperature, timeout, convergence or host-abort policy. All broader CU057 and Task0032/0036 obligations remain open.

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

## Exact integration acceptance

All three exact push workflows succeeded, Attempt 1: [Canonical #2816](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48911455236), [Native/CMake/pair #1252](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48911455176), [Supplemental #1772](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48911455192). The complete canonical A73, IRQ and linked-motion/transport steps passed, not merely the initial build or an always-upload artifact. Independent final-log review found no unhandled error; Native's two intentional none/multiple-board CMake rejection controls remain successful negative tests.

| Original final archive | Artifact | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical2816 | 16589599564 | 81050186 | `4d5459b14bcddad2ab506979f88d32024d555d91aa1f67bb72e1fe9e254795c2` |
| Native1252 | 16589338750 | 30190685 | `0c0e7f19c17627c0ed21f14716432067fc66d616c6b34742765e8cb7e11ac294` |

Both original archive digests and CRCs were checked. Their manifests bind the exact tested SHA and no build failures. All 40 ELF/map/image hashes match actual members. All 198 complete production headers/translation units match Git on each of four canonical builds (792 comparisons); only the exact first Arduino source-path directive is removed. Four CMake reports match actual native images, toolchain, sections/resources and recovery results. Both recovery margins remain 256 bytes and each board retains its 36 boot-replay cases.

The unchanged maintained build-pair verifier was independently rerun against both final original archive hashes: all four differences fully resolved, with all six intentional corruption controls rejected. Canonical/native images are not declared byte-identical: 625/736/667/754 changed bytes are accounted for on RF1000/RF2000/RF2000v2/X44 respectively. Local compact archive acceptance SHA-256 `3c30950a516abde9887d99042e19ff69752c695bd3cf01b0be780f4671c317c5`; independent final-pair result SHA-256 `fe818ccc9da5dab5fe501d138e103f636dd5463bc0756d58e00fb8484ad4f8f1`. Generated reports remain outside Git.

| Board | Flash bytes | Delta from qualified 7b8ddb51 | Static SRAM bytes | SRAM delta |
|---|---:|---:|---:|---:|
| RF1000 | 242460 | +36 | 4382 | 0 |
| RF2000 | 249718 | +36 | 4523 | 0 |
| RF2000v2 | 249678 | +36 | 4543 | 0 |
| RF2000-X44 | 244766 | +38 | 4391 | 0 |

The comparison used the original qualified Canonical2795 archive (artifact16534401796, SHA-256 `89c02195c2abd5fbe2738bdebd5298652bc071aaae8fec0db596ca8c4c809bce`) with actual summary/image bindings. The actual Canonical2816 thermal log is byte-identical to the repaired complete local replay (`cc8882b54df0a0bade68083c17ab9fcd299d3ba41eec67f23d7e6f1da8f3714c`), including all fifteen new 13.1-second fault cases.

The final A73/IRQ/transport comparison finds unchanged global conditional stack/free-space, continuous masked heater response, lease response and numerical serial-path bounds on all four boards. The shorter X44 Timer1 CFG witness does not increase its cycle bound. The separate actual-image/report review has SHA-256 `9b1460450466859ef75948a730e42f44b0f28005b70acd38e64b2044a3a14c28`; it recomputes every A73 owner fingerprint and all nine IRQ source digests per board. Conditional free-space remains 2032/1801/1781/1938 bytes and the conditional lease-response bounds remain 22868/23725/23725/23112 cycles. Historical owner/progress/release fields that were false in 7b8ddb51 remain false; passing this development gate is not a new full A73/P0 release proof.

Both Supplemental original ZIPs were also downloaded, hash/CRC checked and bound to checkout769 and all fourteen actual tool/source digests. Compare-phase artifact16589130064 SHA-256 `5a2369f8f2590305b1322a4311d3150197d10ab5cd7e23e67470cb6c8bf09989`; cost artifact16588892468 SHA-256 `1d0dfa40f560f129ca93756f57a5bb5a88a6c8dd64d41d5176a29064dffb72d1`. The maintained 3,200,000-operation phase replay reports no premature admission.

These are the existing finite development checks. Conditional IRQ/lease evidence and finite transport/mesh cases do not close general throughput, physical thermal, stack or release obligations. The following CU070 composition is a different image and requires its own exact Main acceptance. This record does not inherit that future result.

## Selective reference retention

Canonical2816 is retained because it is the first actual four-image heterogeneous-cadence reference and the measured pre-cleanup comparator for 5ce, not merely another successful intermediate CI run. The complete independent [four-board capture and consumer](Task0032-heterogeneous-cadence.md) now passes on these exact images. Its versioned producer/oracle sources, fixed inputs and compact result identities support reproduction; generated trace payloads remain outside Git.

- Source artifact 16589599564, 81050186 bytes and original SHA-256 above.
- Retained path: `Repetier-Firmware-Archive/new-evidence/Task0032/main-2816-769412d1-artifact-16589599564.zip`.
- Request commit `7df9b73ebbd8af25eb039aeed17931aa56e9c5ef`; [transfer48917285693](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48917285693) SUCCESS, PUT201 and readback PASS with identical bytes and SHA-256.
- Actual receipt artifact16591710795 was downloaded and CRC/hash checked: 730 bytes, SHA-256 `9fc015ff1ae55633de7a52235f7ce68a0e632fbb120181cb9b267583107645fd`. Its `result.json` confirms both upload and readback against the original final Canonical digest.
- The first request was rejected before transfer because its request_id exceeded the bridge's 64-character bound. The corrected request above succeeded; the validation-only failure has no firmware/image consequence and no retained duplicate payload.

No additional Native reference upload is needed for the planned canonical before/after trace comparison. Original Native acceptance and its final-archive pair identity remain documented above.
