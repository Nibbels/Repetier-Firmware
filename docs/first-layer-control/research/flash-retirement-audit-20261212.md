# Task0043 — takeover, retired code and actual Flash cost, 12 December 2026

**Owner follow-up, 12 December: Digit CMP stays installed.** A subsequent isolated full-removal comparison established a potential362/358/358/338-B Flash reserve; the owner then explicitly selected documentation and retention, before any firmware publication. [Digit CMP Flash-reserve study](../../z-offset/digit-cmp-flash-reserve.md) records the experiment and limits. It does not change this audit's original runtime sizes, existing default/state, source or qualification outcome.

## Result and inspected state

The owner assigned Task0043 to this successor chat and requested an activity/retirement/Flash audit. The installed standard SenseOffset runtime replaces the old service; there are not two complete production controllers. Its net cost above the qualified DMS reference is nevertheless 3512–3602 Flash bytes and 28–30 global SRAM bytes. RF2000 has only 514 bytes of nominal growth left after preserving the upper 256-byte recovery margin. Further movement work must use an actually linked combined image, not arithmetic addition of independent LTO deltas.

Inspected task head: [`1e2388c5d84c6b9524d6d6d27b2fe2c64904a855`](https://github.com/Nibbels/Repetier-Firmware/commit/1e2388c5d84c6b9524d6d6d27b2fe2c64904a855), production tree `56ed565c6975903f911e6dd72ad226958990baca`, [draft PR #259](https://github.com/Nibbels/Repetier-Firmware/pull/259). Inspected Main: `48ecaa87baaece0993b8f18b1390ae9154ce965f`. Main production integration remains with the serialized Task0032/0039 owner. This audit changes documentation only; no new firmware, test, tool, workflow or hardware execution is claimed.

## Old-chat activity and preserved work

All user-facing times in this section are Europe/Berlin (MEZ, UTC+1). At the 12 December takeover:

- Last published task commit: 11 December **23:41:18**, `1e2388c5`; PR last updated **23:43:43**. The head remained unchanged on repeated live reads.
- All three latest task workflows are completed; no queued/running taskbranch workflow was found. The last completion is 12 December **00:32:42**.
- The old PR still said “running”, and the task checkpoint still asked to publish a fixture correction which had already been published. There was no later published response to the completed failure.
- The old local worktree contains a later documentation-only commit `7b4f959289de23d34cc6d58202f3feeb4f54981e` at 11 December **23:56:12**, plus a four-line uncommitted refinement in `sense-offset.md` last written at **23:56:24**. Both have exactly the published production tree. The successor preserves those four updated first-layer guides and the uncommitted refinement, correcting their now-stale CI wording. The old worktree remains untouched.

These observations support taking over the secured branch, as explicitly requested by the owner. They do not prove that the previous ChatGPT process is terminated; no direct chat execution-state API was available.

## Current qualification state

Exact tested merge for published head `1e2388c5`: `15f08f5da181864da6f5ea64f5ff6c83b3bdef12`, actual Main parent `de05cafd8ebd027636b58f34dd9d47d58209cdf0`. The branch record verifies that its only difference from the task head is coordination documentation; do not substitute the older PR snapshot base.

| Workflow | Result | Completed MEZ |
| --- | --- | --- |
| [Canonical #2815](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48891299445) | FAILURE | 12 December 00:32:08 |
| [Native/CMake/Pair #1251](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48891299431) | SUCCESS | 12 December 00:32:42 |
| [Supplemental #1771](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48891299400) | SUCCESS | 11 December 23:41:51 |

Canonical host and all four AVR/recovery builds succeeded. Its job `150358244894` exposes two concrete remaining failures:

1. `tools/task0032/advance_service.py::review_elapsed_arrival_source`: the pinned complete `ExtrusionOutput` class differs. Actual selected-span SHA-256 is `8f52820c9e9e527eb1ad53f8810b56dffce95331eea5b443fad30cf7273f8eb5`. Review the actual behavioral delta and arrival/supply premises before rebinding it; replacing the hash alone is not proof.
2. `tools/task0032/mesh_live_linked.py`, RF2000 live case `credit=63`, early control order: `no actual ingress during live storage`. The log reports 200 wire frames, 200 UDR reads/retired bytes and no RX drops, but lacks the required actual ingress/storage overlap. Investigate the chronology and retain a real overlapping-load witness. This observation neither proves a UART loss nor satisfies the failed overlap requirement.

Overall qualification remains open. Workflow success is distinguished from independent original-artifact acceptance. No skipped or failed gate is relabelled as passed. The previous fully accepted DMS-only reference remains `a988c0d3` (#2806/#1242/#1762).

## Original resource comparison

The independent original-artifact comparison uses qualified DMS merge `a988c0d3bbae777e7769291fd529a361a10688bb`, [Canonical #2806](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48858959001), and runtime merge `4e18ffdfc5dd9142450d6cda48db9963d210f6d3`, [Canonical #2814](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48887418388). The latter round failed its selection fixture, but successfully built actual firmware images. Its production tree is the same `56ed565c` as the latest task head. The latest #2815 hosted build log independently confirms all four resource totals below. Latest #2815 ELF byte identity is not inferred merely from these equal totals.

Both already available original ZIP digests were recomputed during this audit:

| Original | Artifact | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| DMS #2806 | 16565335964 | 81938577 | `d12613f251ebcc653b8230ea06da6ea9ef5d2fadefcb1415fbb48cce8833c7a7` |
| Runtime #2814 | 16575169845 | 37273742 | `26eff9faba4271ef772ad02ad239c7e0d451953f6041362bf93072e2d3b1f7b3` |

| Board | DMS Flash | Runtime Flash | Net increase | Global SRAM before → after | Gap before bootloader | Growth left after upper reserve |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 242412 | 246014 | +3602 | 4382 → 4410 (+28) | 7938 | 7682 |
| RF2000 | 249670 | 253182 | +3512 | 4523 → 4553 (+30) | 770 | 514 |
| RF2000v2 | 249630 | 253142 | +3512 | 4543 → 4573 (+30) | 810 | 554 |
| RF2000-X44 | 244716 | 248232 | +3516 | 4391 → 4419 (+28) | 5720 | 5464 |

All numbers are bytes. Every compared image contains exactly 256 bytes of padding before the fixed recovery entry at `0x20000`. That padding is already included in Flash use. Independently, the image must end at least 256 bytes before bootloader start `0x3e000` (253952 bytes). Thus RF2000's 770-byte gap leaves only 514 nominal bytes for growth. Preserve both margins; a future LTO/block layout still requires an actual link.

This is actual code/data growth, not a padding effect: RF1000 `.text +3588`, `.data +14`; RF2000/v2 `.text +3496`, `.data +16`; X44 `.text +3502`, `.data +14`. Remaining SRAM before stack is 3782/3639/3619/3773 bytes respectively; it is not a completely available queue allocation budget. The raw `StrainGauge` object remains 143 bytes. The new minimum owner occupies 10 bytes and the controller grows 21→26 bytes.

## Retired production behavior and linked symbols

| Responsibility | Actual disposition |
| --- | --- |
| Old `serviceSenseOffset(bool, short, PrintPause::SenseOffsetSample const&)` | Removed from source and all four runtime ELFs; the old symbol occupied **1148 bytes** on every board. |
| M3909 | Handler/declaration/dispatch and exclusive messages removed. Ordinary unknown-M handling applies. |
| Queued activation | `QueueTask::EnableSenseOffset`, executor case and `Printer::enableSenseOffsetnow()` removed. |
| AutoStart | State/getter/setter/print-admission activation removed. Only the deliberately reserved, zero-written EEPROM byte remains. |
| P0/off and second cap | Disable/wrap-to-off paths and private volatile cap removed; positive P and one saved P/S pair remain. |
| Old pause/sample authority | `SenseOffsetSample`, `beginSenseOffsetSample`, `allowsSenseOffsetLearning` and `pauseSinceSenseSample_` removed. |
| Old sample cadence | `takeSampleSlot`, `lastSampleAt_`, `sampleIntervalMs`, `leaveLearningRange` removed. Existing 50-ms sampling belongs to independent pressure/Digit-Flow behavior. |
| Duplicate zero getter | `StrainGauge::zeroOffset()` removed in the earlier DMS slice; productive `effectiveZeroOffset()` retained. No separate linked saving is assigned to an inline alias. |

Other predecessor symbols absent from runtime inventories include `activateStoredLimits` (96 bytes), `queueTask` (54), the seven old M3909 string objects (125 bytes combined), `tSenseOffsetDisabled` (21), and the previous out-of-line `storeSenseOffsetSettings` (214). Some responsibility is now inline or moved, so absence is not an independently additive net saving. In particular persistent settings still work; the EEPROM storage function's semantics were not deleted.

The numerical pressure law in `SenseOffsetControl::observe()` is deliberately reused **once**. Ten initial/five subsequent fresh samples, pressure excess and cap-dependent damping are not a second legacy controller. Completed zero decisions now also retire their evidence. Optional automatic M3912 force-reference/P recognition is not installed yet. Tests/research sources are outside the firmware build, and the old generated controller overlays have already been retired from current test execution; see [retired overlays](../../../research/task0043/retired-overlays.md).

## Where the growth is linked

These are symbol sizes from the two actual RF2000 `symbols-by-size.txt` inventories (the service/old-regulator result holds on all four boards). They describe linked responsibility, not isolated optimizations or savings:

| Symbol | Before | After | Change |
| --- | ---: | ---: | ---: |
| `Commands::serviceStrainGauge()` | 984 | 3464 | +2480 |
| Old `serviceSenseOffset(...)` | 1148 | absent | -1148 |
| `PrintLine::prepareQueueMove(...)` | 2752 | 3240 | +488 |
| `StepExecutor::initializeQueuedPath(...)` | 154 | 420 | +266 |
| `TemperatureController::sampleForControl(...)` | 1004 | 1402 | +398 |
| `senseContextLocked(...)` | absent | 314 | +314 |
| `senseThermalReady(...)` | absent | 254 | +254 |
| `UIDisplay::changePressureSetting(...)` | 688 | 968 | +280 |

LTO embeds the new begin/finish services in DMS acquisition and can move code between symbols. Do not sum these rows into a complete module budget. The new responsibilities are actual conversion identity/freshness, executed positive nominal extrusion, executed minimum height, sticky context revocation, actual Z settlement and bounded final offset publication. Their necessity follows the selected behavior; whether their implementation can be smaller still requires a candidate and measurement.

## Remaining authorized cleanup and open owner decision

The [existing CU070 disposition](../../../coordination/tasks/Task0043-integration.md#cu070-disposition--2026-12-11) permits concrete retention for independent tests or a planned consumer. This audit does not reopen a general cleanup search.

| Remaining surface | Concrete next disposition | Resource claim |
| --- | --- | --- |
| `waitForStability(short&)`, discarded HBS/ZOffset output and `baselineDigits_` | Strongest small removal candidate: three production callers need only `PressureResult`; no standard-runtime consumer needs the exported mean. Preserve the local mean across `resetStability()`/union reuse and every live gate. | Not yet measured. |
| Fixed Z `anyHomeDir` / `nHomeDir` | Single production caller, constant -1. Simplify only with retained homing/reference contract; LTO may already fold it. | Not yet measured. |
| `Drift::slope_` diagnostic | Retained for two independent saturated-result assertions; live unrounded drift gate remains necessary. An export-only change needs equivalent proof. | Whole Drift code is not removable. |
| Six `ProbeTrace::Fit` exports | Retained by numerical/dynamic tests and actual linked 22-byte-layout proof. Review exports separately from the required fit algorithm. | Whole 1964-byte RF2000 fit symbol is not removable. |
| `ActiveMove::source` | Independent owner-choice assertions retain purpose; productive axis snapshot and pressure protection remain. Coordinate with0032. | No isolated measured saving. |

The scan stability, Drift evaluate/record and fit symbols have identical sizes in the DMS/runtime RF2000 images (374, 790, 858 and1964 bytes respectively). They are not the cause of the new +3512-byte delta, although export-only simplification may recover some space. An uncalled inline helper such as `limitsMatch` has no demonstrated linked cost merely because its definition remains for tests.

**Previously selected Digit CMP factory Off remains unimplemented.** The current task and inspected Main/CU070 default still use `F_RF_DIGIT_CMP_STATE=1`; the codec defines1=On and2=Off, and `digitZEnabled_` initializes true. The independent factory oracle still expects a final1 byte. Commit18c8f3b5 removed the adjacent Digit-Homing switch without changing this value. This is an existing owner decision to finish in the next production correction: factory2 and consistent initial state, while retaining saved-user1/2 semantics. No default was changed in this audit and no Flash benefit is claimed from it.

Next work is bounded: resolve the two concrete hosted proof failures and the existing default obligation, then measure the explicitly identified cleanup/new-runtime cost reductions on all four boards before composition with movement work. Preserve the selected physical/measurement contracts and both recovery margins. No result here claims full qualification, hardware acceptance or a new main integration.

