# Task0043 runtime preparation — exact checkpoint and CU070 follow-up

**Current successor entry, 12 December2026:** the two failed proof gates of runtime merge `15f08f5d` / Canonical #2815 are repaired and pass targeted complete diagnostics on all four original images. The original hosted round remains failed; Native #1251 / Supplemental #1771 passed. The [repair and current-Main composition](qualification-repair-20261212.md) preserves strict acceptance and records the new required image qualification. The [task checkpoint](../../../coordination/tasks/Task0043.md) owns the live next step; the [takeover audit](flash-retirement-audit-20261212.md) retains the prior Flash/legacy/activity findings. Historical rounds below retain their exact outcome.


## Full runtime UART regression and final authority repair

### Hosted selection fixture correction after the budget repair

Published head `3849127615beddde70454586a41c23d840bb1b3a`, tested merge `4e18ffdfc5dd9142450d6cda48db9963d210f6d3`, fails Canonical [#2814](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48887418388) only at `host/task0043-sense-selection`, `lateTransition(): assert(!admitted)`. All four firmware images build. Native [#1250](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48887418411) builds all four native/CMake/recovery images but correctly rejects the failed canonical summary before pairing; no pair success is claimed. Supplemental [#1770](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48887418415) and its originals pass. Canonical A73/IRQ/Linked gates are skipped after the host failure, so this round remains unqualified.

The actual merge parents are `a29474404572a85da133ff1d3bdafb4e3b506fb5` and3849127; the PR snapshot still reported the olderda643 base. Direct tree comparison finds only `coordination/CLEANUP_TASKS.md` between the published head and tested merge. All production/test/tool/workflow inputs match. Canonical artifact16575169845:37,273,742 bytes, SHA-256 `26eff9faba4271ef772ad02ad239c7e0d451953f6041362bf93072e2d3b1f7b3`,1813 CRC members. Native16575083737:30,645,233 bytes, SHA-256 `ff7b26f83dc2152824ab922afc85b4db979bdb80d9db7153dff90c51dc9d362c`,727 members. Forty image/map hashes,804 staged source identities,204 objects/788 dependencies over198 source paths, four CMake reports and all eight independent image/recovery checks pass. The actual resource values equal the local budget-image table below. This deterministic fixture failure is reproducible from Git; no additional external raw archive is selected.

The old fixture injected bare Stop, Presentation and Prime foreground writes through the supplied `stepsPerMm` callback during numeric preparation. The actual getter only reads `axisStepsPerMM_[axis]`; the numerical/TTL path has no foreground callout. Production Prime revokes before publishing Running under the same lock, and regular completion uses its complete selection owner. The old two failing hooks fabricated reentry while bypassing those owners. Independent call-site review confirms all three phase publishers are foreground-only; Timer1's separate MotionEmergency is the legal asynchronous terminal publisher.

Local test-only correction `5b57b4a73679104d211e09de81e938fcb40beade` keeps112 independent context cases, all four late transitions and270900 cap assertions. Each foreground case now starts with exactly nine accepted samples, active numerical history/observation and no decision, then changes its supplied context between service calls. Further real driver publications continue, but no tenth valid sample/decision/S commit is admitted and old history is retired; P1000 and manual−10 remain unchanged. The MotionEmergency case stays inside preparation with ten consumed samples and must still leave S0. These isolated admission contexts do not substitute for the separate complete Stop/completion selection-lifetime tests. The corrected test passes under its unchanged UBSan build; production tree `56ed565c6975903f911e6dd72ad226958990baca`, tools and workflows remain unchanged. Fresh complete CI remains required.

### Earlier full-runtime qualification round

Published head `ac98584c58f01c7ca5dfd781bad63c51c4f6c9dc`, tested merge `7576ab5accfd3335efd79a96b9f4062ae0fcf7d5`, compiles the complete controller on all four boards. Canonical [#2810](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48873540277) and Native [#1246](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48873540292) remain failed; Supplemental [#1766](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48873540654) passes. The A73 completion-owner source guard still expects the former one-argument call; the current-direct-energy host fixture lacks the installed controller/minimum declarations; the active DMS interpreter still assumes one millisecond-clock call instead of six. Missing A73 JSON causes the later IRQ/overflow-readiness failures. These are concrete qualification-tool defects, not successful gates. Actual four-board Native/CMake/paired images and all six pair negatives pass.

The original canonical artifact16569884524 is39,470,678 bytes, SHA-256 `4a081e39faf2c7ba753cc17ae734ab96d12f79b75286a1906643e3b57dbdf4c3`; Native16570775386 is30,820,413 bytes, SHA-256 `4502cb917fe373751e18e33927c2d993311a6c390cd9cf308be0f061d37c81f2`. All1,851/730 CRC entries,40 image/map identities,804 staged source identities and204 native objects with788 dependencies are accepted. These byte/provenance checks do not override the failed semantic/timing gates.

| Board, canonical and native | Flash bytes | Global SRAM bytes |
| --- | ---: | ---: |
| RF1000 | 245862 | 4410 |
| RF2000 | 253030 | 4553 |
| RF2000v2 | 252992 | 4573 |
| X44 | 248080 | 4419 |

### Reproduced actual-CPU failure

The original canonical RF1000 ELF `7609784d134412754205f1a1e2dd838bef6a0b1b345b3a25d60c466601f85f2c` from production tree `1a4ecc9f8b4d325a351749fa86926063508791f2` has an observed792-cycle final commit mask. The actual shared Timer1/E/PWM/T0/RX scheduler receives a four-byte250000-baud burst: four offered, three actual UDR reads, byte2 lost, DOR1 and firmware loss flags8, while the real controller commits S=13 and six physical X/E pairs execute. The preserved burst starts at19609 cycles, with first completion at20225. The final mask20224..21016 is followed by pending Timer1; first UDR read21894 has1669-cycle latency and FIFO2 deadline slack−389. The same timings were first obtained from the independently built local ELF `1a7142c3ff907951c2428d3f0555cd47dc7dfc0cff19d900a547112da8ea44a9`, then reproduced on the exact CI original. This is a finite reproduced regression, not an inference from mask duration alone.

`12e9bf3` adds `StrainGauge::currentAndFresh` using the captured sequence/start identity and the exact shared latest-age rule. It avoids copying the12-byte sample under the final lock, without changing history capacity, trigger delivery or acceptance age. Production `2921803e25e550245726379060e8f094fa9bc913`, ELF `83f40b861ce46a634fa92aee71adc3ebd8eafc3f3220b221a981d34c35b83ba0`, closes the formerly unbounded copy SCC in the foreground proof. However, its667-cycle final mask still loses the same byte in both the preserved old phase and the newly derived critical phase. Four other positive-service masks of365..369 cycles pass all16 targeted RX variants. The metadata change alone is explicitly insufficient.

### Short final authority check

Local `03429fb5dd1d6ef23b1dfe8e988e10ac226490b5`, production `eeae83f203c5a3f3ecd08cb372d986bb5a459219`, removes the second complete context walk from the final commit lock. The full context is already checked immediately before numerical consumption. Numerical gain/conversion and thermal validation have no foreground service/UI/parser callout. Actual ISR owners revoke Prepared before invalidating minimum/geometry, queued ownership, XY skipped-step accounting, pause/direct authority or output admission; no ISR can clear that sticky revocation. Z correction only changes applied/motor position, which intentionally does not close an already opened one-shot settlement gate.

Two non-notifying ISR conditions remain direct final guards: an expired heater lease and `queuedMotionMoving()`. The latter covers both completed-segment E suffixes and an ordinary energy cadence that quantizes to zero before retirement. Terminal/blockAll/heating-inhibit guards remain, as do ADC identity/age, thermal reading age, selected limits, clean service and offset readiness, all in the same lock as S publication. A new host case preserves clean authority while setting zero queued rate with pending E immediately before that lock; omitting the rate guard is independently rejected. All twelve compiled Fresh negatives and576 actual ADC/context cuts pass. The RF1000 diagnostic image builds with245976 Flash/4410 SRAM and both required recovery checks; its new concurrent/linked qualification remains open at this checkpoint.

Maintained linked tests preserve the original fixed burst, derive the actual final S/steps-publication mask, and stress the other material service masks under both hardware-tie and SREG-admission conventions. Acceptance requires a real positive S commit, physical X/E work, four actual reads, DOR0 and no firmware loss flag; no load reduction or veto-only PASS. Eleven actual wrapper cases and thirteen ISR cases retain the independent owner/value/GPIO witnesses and negative controls. Original payloads stay outside Git; reproducible proof source and compact exact identities are versioned here. The next fresh hosted round is mandatory before qualification.

### Second-mask failure and bounded final age budget

The subsequent authority reduction is limited to this valid-observation path: after its complete initial context check, Prepared implies unchanged clean evidence, selected limits and open offset authority. All invalidating writers revoke Prepared first. This is not a universal invariant of the public helpers. The independent equal-endpoint/ABA limit tests still use `limitsMatch`; it is retained for that real consumer. Terminal, lease and queued-rate checks remain direct final guards.

Production `ac880458` reduces the observed final mask to388 cycles on RF1000. All26 RF1000 concurrent rows then pass, but its smallest FIFO2 slack is only14 cycles. Dual still loses a byte: final mask20355..20743 is followed by E144 cycles, PWM271 cycles and a second396-cycle foreground footer mask, before Timer1/T0/RX can finish. X44 has a1281-cycle UDR latency, one cycle beyond its hard FIFO2 bound even when the particular schedule sets no DOR. Neither image is accepted.

Local `941390ac147b27324f0f348ba5f51fcd4e804237`, production `765fe5f867df5d0eb574074e697912a5a07c1968`, shortens a dirty service footer to revoke-and-return. Revocation is required: CallInterrupted can survive a begin-service numeric-reset cut while a new Fresh-Z settlement has already been observed. The new supplied-event regression preserves that seam, requires fresh settlement at the next clean begin, rejects same-tick Started, and verifies later Started/Confirmed recovery; omitting the footer revoke fails independently. The linked dirty footer is34 cycles. Four images,44 isolated service cases, RF1000 IRQ/foreground13/39 witnesses and all20 existing joint DMS schedules pass. The dual fixed-phase positive-commit stress still reads only three of four bytes (1309-cycle latency, slack−29); X44 remains at1281/slack−1. This correction alone is insufficient.

Local `36e26a9033aac5ed37cad4b90eaf0f0d9cd26fb0`, production `56ed565c6975903f911e6dd72ad226958990baca`, therefore moves current-sample identity and converted-temperature age preparation outside the final lock. Both helpers use the same `checkedAt`, return0 for invalid metadata, otherwise `maxAge - age + 1`. The DMS maximum age remains325..1200ms and the converted-temperature maximum remains150ms. The final lock admits only when unsigned `commitAt - checkedAt` is smaller than the minimum of both budgets, in addition to the retained Prepared/demand/thermal/terminal/lease/rate guards. The last previously valid tick has budget1 and remains valid only without another tick; a zero budget cannot admit a commit. Ordinary32-bit clock wrap preserves the same inclusive boundary.

DMS cache identity/interval and converted-temperature metadata are foreground-owned, with no foreground callout between this snapshot and publication. Interrupt time increases the final elapsed value; ISR context writers still revoke authority. The thermal helper first runs unchanged `cachedReadingFresh`, retaining its Control/DisplayOnly/Invalid maintenance and the old-conversion-before-overwrite check. A required memory operand forces the complete minimum-budget calculation before CLI; actual-image placement and mask costs remain a linked gate. No persistent state, retry loop, same-millisecond veto or relaxed age limit is added.

Targeted host results: thirteen compiled Fresh negatives and576 ADC/context cuts, actual StrainGauge/TWI tests, thermal576 cadence plus22 existing controls,24 new endpoint/state cases and3672 elapsed/wrap comparisons all pass. Six shared Pause/DRV/minimum/prime/motion/startline runners also pass after adapting the fixture to the same TTL API. The existing supplied `duringSenseCommit` hook stays before `checkedAt`, not after the metadata snapshot. Four native diagnostic/recovery images build successfully:

| Board | Flash bytes | Global SRAM bytes | Recovery padding | Gap before bootloader |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 246014 | 4410 | 256 | 7938 |
| RF2000 | 253182 | 4553 | 256 | 770 |
| RF2000v2 | 253142 | 4573 | 256 | 810 |
| RF2000-X44 | 248232 | 4419 | 256 | 5720 |

The audited diagnostic view verifies197 production inputs per board against the Native input manifest. All116 concurrent rows pass (26/30/30/30 including eight no-RX baselines): every offered RX byte is actually read into the firmware ring, DOR/loss flags are0, S really rises to13, and all old failure phases plus the actual final/material/footer phases retain both hardware-tie and SREG-admission conventions. The final observed publication mask is235 cycles on every board; the dirty footer is34. An independent reader rechecks the six S/effective stores, actual UDR accesses, complete phase matrix and FIFO2 inequalities.

| Board | Largest observed completion-to-UDR latency, cycles | Smallest finite FIFO2 pair slack, cycles |
| --- | ---: | ---: |
| RF1000 | 1111 | 169 |
| RF2000 | 577 | 703 |
| RF2000v2 | 577 | 703 |
| RF2000-X44 | 548 | 819 |

These are separate finite-trace aggregates, not a global UART service bound. In X44 the548-cycle maximum is the last byte of the current final phase; the819-cycle minimum pair slack belongs to the second byte of the old20225 phase (read21326, next-but-one completion22145). No future arrival after the finite four-byte burst is invented. RF1000's thirteen new ISR witnesses and39 maintained motion witnesses also pass with unchanged own/raw-I0 costs,18049 vectors and0 short STEP gaps. The unrestricted foreground analysis closes all contexts/masked callees with0 unresolved/return-I changes; its919 local/924 continuous cycle hull and the service-wrapper CFG hull642 are derived bounds, not the measured235-cycle final mask.

All44 isolated service cases and20 unchanged joint DMS schedules also pass. The existing final-age case now binds its cut to the actual positive publication mask: executed unmasked TTL stores contain budget1 and checkedAt325; a legal Timer0 overflow before the final CLI changes the clock to326 while preserving budget1. The actual elapsed subtraction and CP/CPC/BRCC compare1 against1, take the rejection path and perform no S/effective store. This is verified on all four boards; it does not merely start with an already invalid budget. The independent RF1000 reader reconstructs the spill/load/register/branch contract from disassembly and rejects missing or false budget/carry evidence. The number of cases and every old UART/neutral load remain unchanged.

These remain local diagnostic values, not fresh hosted acceptance. Fresh Canonical/Native/CMake/Pair/Supplemental original acceptance is still required on the published candidate. This coherent PR has202 changed paths and exceeds the routine200-path threshold; explicitly verify all three full workflows and their tested merge rather than relying on path-filter inference.

### Selected failure original retained externally

The exact canonical #2810 artifact16569884524 is selected because it reproduces the unresolved positive-S UART regression on the original tested merge7576ab5a. The existing private bridge retained it create-only at `Repetier-Firmware-Archive/new-evidence/Task0043/runtime-2810-7576ab5a-artifact-16569884524.zip`. Request commit `4ea34162132f4f36b2b218126a9b061a9f31abf6`, [transfer run48882665695](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48882665695), attempt1, completed successfully with HTTP201. Both upload and independent full readback are39,470,678 bytes with SHA-256 `4a081e39faf2c7ba753cc17ae734ab96d12f79b75286a1906643e3b57dbdf4c3`. The retained selected original and maintained reproducer preserve the failure; no collection of intermediate diagnostic images is selected for external retention. Compact local transfer acceptance SHA-256 is `8613decdc028152ea417ff03e565e45998efe941e149548e6c439cbb5f7d08d0`.

## Full runtime publication and first compile correction — 11December2026

The owner released the complete candidate and its necessary qualification corrections. Code `d0d8c0ad35e06fcdfeb8cc32ab061d1646da510e` and neutral linked-layout head `ecbde91e561487fc01bdcf5ccdf6bf24b3dba2ac` publish the coherent runtime, exact tree `5a2e44fe30595cb6d6b88e47c8b4f6e176a7ca14`, production `e7152bdb5dda96cef288163ee587de6b3cc67bd5`. PR#259 tests merge `f01d688350f2addee3fca2241a19a7f45fcc0538` against Main `da643a555e496a18c63710b15b657df278cd1513`. The earlier passive-preparation sections below are historical reference, not the current publication state.

First round: Canonical [#2809](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48872138305) was running when the correction was prepared; Native [#1245](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48872138312), job150291349816, fails at step6 before linking; Supplemental [#1765](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48872138470) succeeds, with both original ZIPs/eight CRC entries,14 source pins and unchanged numerical result bytes independently checked. This round is **not qualified** and has no new accepted AVR images.

All four native targets fail compiling `PressureFeatures.cpp`. The preserved partial native artifact16568220886 is22954 bytes, SHA256 `3183459a859323f501682e18420348e94034b42d1b1214e8432f860cdf3fa79a`,10 valid CRC entries and an empty targets table. Its wrapper does not retain compiler stderr. A single-TU AVR7.3 diagnostic against the exact published production source reproduces the concrete error at both service predicates: direct access to private `PrintLine::queue`. The Fresh fixture's public substitute queue had hidden the access-control error; the required real builds caught it.

Correction at local `8bbec6fa3d05eb00b1d047a4044029aecac78a23` puts the active-slot minimum query in the existing friend `FirstModelLayer`, preserving the same continues/executed predicates without exposing a mutable queue. The Fresh fixture now keeps its queue private and supplies only a harness-selection seam, so the former forbidden service access also fails host compilation. Both complete-header dependency pins are rebound to this reviewed declaration change; all fixed admission/numerical premises remain. All four corrected single-TU AVR compiles pass. Nine relevant host runners pass: Fresh (including11 compiled negatives),576 actual ADC cuts and their independent early-readmission negative, selection, minimum, full home, pause, thermal cadence, source spans and refill. These are targeted diagnostics, not replacement four-image qualification. Corrected production tree: `1a4ecc9f8b4d325a351749fa86926063508791f2`.

The neutral verifier repair additionally recognizes the actual26-byte SenseOffsetControl and51/52-byte PrintPause owners, with complete hard DWARF field/size validation. Existing20 DMS schedules, terminal-disposal/RX invariants and energy/join geometries remain unchanged. The second copied PrintPause block in `current-direct-energy-linked.py` is corrected at local `a00b1ea`; its original a988 layout remains explicitly supported and checked. Fresh candidate DWARF, positive/zero/invalidated controller calls, new minimum/counting/revocation paths, mask/service costs and all normal image/resource/recovery gates remain open.

## Scope and acceptance

The preparation at head `92cd92a1ec29e8de649e7c5989da5779d5b212e6` is qualified. The new standard SenseOffset runtime is **not installed**. This record replaces the former pending-CI status, identifies the locally tested next changes and preserves the remaining actual-owner, shared-scope and linked-image obligations.

Question for the qualified preparation: do the shared positive P-domain and executed-minimum policy preserve all existing independent source replays and leave the current firmware passive? Observable criterion: all existing Task0043 outputs retained, only the explicitly added domain result, and unchanged allocated/image bytes on all supported boards.

## Exact hosted evidence

All three original runs are `pull_request`, attempt 1, SUCCESS. PR head is `92cd92a1ec29e8de649e7c5989da5779d5b212e6`, actual tested merge is `7957d6493d4e0d855a57f99992d84fc79cb82978`, and their recorded base is `361996e67039d643043e096ae084330efe0bc5a3`.

| Workflow | Run | Jobs |
| --- | --- | --- |
| Canonical #2799 | [48813509951](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48813509951) | 150083076354 |
| Native/CMake/Pair #1235 | [48813510375](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48813510375) | 150083117778 |
| Supplemental #1755 | [48813510007](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48813510007) | 150082900242, 150082900789 |

| Original artifact | ID | Bytes | Verified SHA-256 |
| --- | --- | ---: | --- |
| Canonical | 16538348678 | 81057810 | `7c50887a9356eb7f011c4610fa44911a56585104b640cb272edf70dfe62ffca3` |
| Native | 16540383156 | 30189163 | `0e29c980a37c77ab6caefb4bddb4a3c1f539db9254c42b4787971e8f874715ca` |
| Supplemental costs | 16536733443 | 43437 | `6aba9353aed96ee59e0423109506b013f565486b15c9b596266275d2cf38bcc6` |
| Supplemental phase | 16536454482 | 10549 | `157db3931bc5626e49daa0c9f32bcf2baf5577dcc08aabf5ea75250fd8bc6de3` |

All 1859 canonical, 730 native and eight supplemental ZIP member CRCs pass. Both build summaries, all four CMake summaries, pairing report and both supplemental checkouts identify the tested merge. The pair names the exact canonical ZIP digest above and reports all differences resolved on all four boards, with its six negative controls present.

Independent checks verified 40 actual ELF/map/image member hashes, 204 native object hashes and 780 native repository dependency hashes across the boards against pinned head92cd (196 unique repository paths). All 14 Supplemental source hashes match. CMake ELF, image, resource and recovery dictionaries equal Native on all four boards; independent-build map/audit hashes are not claimed identical. The phase replay reports 3200000 operations, 76836 admitted edges, 991480 deferred, 336149 coalescence cases and 465151 ambiguous samples, with no premature admission. These remain their declared finite tests, not global feature WCET.

### Comparison with qualified Main7b8

The reference is actual push `7b8ddb5144220c13cfeeff3155acb191a4aacbfc`, with the complete earlier acceptance in [checkpoint-integration](checkpoint-integration.md). Its original build ZIPs were downloaded and reverified:

- Canonical 16534401796: `89c02195c2abd5fbe2738bdebd5298652bc071aaae8fec0db596ca8c4c809bce`.
- Native 16533812060: `93a53bec00fd4918965a0c76c096076e195c5497ee4481821e148b81660df5e7`.

All 16 canonical HEX/EEP/bootloader image members and all eight Native HEX/EEP image members are byte-identical. All eight complete ELFs differ only in `.debug_info` and `.debug_line`; every allocated ELF section has the same address, size and bytes. Firmware resource/recovery values are unchanged:

| Board | Flash bytes | Global SRAM bytes | SRAM before stack | Recovery entry padding | Gap before bootloader |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 242424 | 4382 | 3810 | 256 | 11528 |
| RF2000 | 249682 | 4523 | 3669 | 256 | 4270 |
| RF2000v2 | 249642 | 4543 | 3649 | 256 | 4310 |
| RF2000-X44 | 244728 | 4391 | 3801 | 256 | 9224 |

These are linked preparation-image totals. They are **not** the cost of the new controller or a global stack bound. Of the 796 preexisting staged compiler source members, 792 are unchanged; the four changes are SenseOffsetControl.h, one per board. Four SenseOffsetMinimum.h members are added. After accounting for the single expected Arduino `#line` prefix, they match the pinned Git blobs `f98d5b8ac1e60d2f00b26bb76c6a22fee6d6f813` and `687cb0efa75a861ef1d5b60640910c365748962c`.

### Task0043 host acceptance

All 53 expected outputs exist. Fifty-two are byte-identical to Main7b8. The only change is the intended first line of standard-selection: actual owner P-domain verification of 65536 signed inputs, two int32 endpoints and 21002 panel transitions. Removing that line recovers the complete predecessor output. Current file length is 432 bytes, SHA-256 `3eb95905dc39b4971f1c85235a4e8818b526af83a6aaa37e495a6aa2fde31c59`.

The shared minimum source preserves the first-model output and all ten negative controls, the 12 full/partial/failed/paused/tool homing cases and the minimum-reset suite on three Z board paths, including the notification-removal negative control. No actual runtime activation is inferred from these source-policy results.

## Published DMS slice — owner release and qualification

The owner replied “weiter” to the concrete request to publish the tested DMS package on the existing Task0043 branch. That releases the named two production files and 14 test files, including the shared pause fixture, for this candidate; it is not a broader Motion/settings/Main integration release. [Code commit fd29833a](https://github.com/Nibbels/Repetier-Firmware/commit/fd29833a6e9cf1c2168ce16410ca045efc53bc56), tree `5066975d28b11fe2d6dbba2d858e08ed9056b1dd`, has parents `6e4dc5ad965cc60a9f0a0766f9ee17316c7dac6e` and current Main `4b134fa487b91a573a19bdc4d84b9b2c13b38e96`. The exact local/remote tree and all 17 new blob IDs were checked before publication. Other changed coordination entries are carried from Main without worker edits.

This publishes local drafts `a7c2ec7` / `ca646ed` plus a two-line comment correction in motion-context (actual driver instead of retired generator). The production/test package remains exactly 16 paths. Its complete successor qualification is recorded below; the older92cd passivity result is not relabeled as this candidate's result.

1. Promote the already proved Started/Published/Failed event result into the actual `StrainGauge::service` source. Started still means accepted TWI submission, **not** ADC acknowledgement. No acquisition phase, request/poll cadence, timeout, sample identity, published history capacity or protection condition is changed.
2. Delete the private Python generator that previously synthesized this driver API. Maintained Task0043 replays read the actual driver directly and retain independent effect-site counters. Full 60000-visit traces are additionally pinned to the qualified predecessor: initial-sequence SHA-256 `5452e8db87c2783c7f7b56d0c12ea29eb9c2cf6ce3d56a7337a303c65b60e30f`, forced-wrap `4087c4e15f49b30fe49944cbeae9907a415bf466c028b70d20d83148fd5be2b0`.
3. Apply CU070 TS-03: remove the unused `zeroOffset()` alias, migrate its nine host uses to productive `effectiveZeroOffset()`, and collapse only identical alias double checks. Raw history, zero state, successful/failed homing and independent value/read-count assertions remain. No savings claim for this inline alias.

Existing local C++11/UBSan replays `adc-events`, `adc-delivery`, `adc-commit`, `twi-aperture` and `z-settle` all pass and each complete output is byte-identical to original current CI. Their scopes include six 60000-visit event/storage/wrap variants, 60 directed multisample executions, 432000 delivery route attempts, 1620 session cases and 16 terminal cases per capacity, 112 bracketed cases plus 32 old-protocol counterexamples, 1248 supplied-ledger cases and 14 ACK-profile/storage runs. The combined alias/event tree also passes the full shared pause suite, actual homeAxis including both negative controls, 1588 epoch-reopen cases and minimum-reset on all three Z board paths with its negative control.

The original reviewed local diff before the comment-only correction was `task0043-dms-preparation.patch`, SHA-256 `d185c38902f8f200a296be5226b2b341225e9f2b2d01462c0d2872cfceae88ad`. That identifies the reviewed predecessor diff, not the current complete commit tree or external evidence retention. The event API still needs its eventual actual runtime consumer and linked candidate cost qualification; it does not by itself implement fresh-window learning.

## Local settings/selection slice — incomplete composition

Separate local detached commit `3dec632f7745b329f0985fcccea2ef30ee7211ff`, parent92cd, changes 32 paths (349 added/348 removed). The local review diff SHA-256 is `2c72432d02b42659833beb573bc7682abbc4b5eb94d6a56d74175fe423f543de`. It is not published and **must not be treated as a standalone buildable feature candidate**.

It prepares positive writers/factory/load validation, a single saved P/S pair and volatile P, shared cap, no live EEPROM auto-write, sticky observation revocation, actual accepted selection boundaries and complete M3909/AutoStart/activation-task retirement. A state-free settings-domain header allows real EEPROM validation without importing the lock-dependent controller. The retired AutoStart byte at0x09C7 becomes reserved, zero encoded, no internal patch field. Its independent width oracle changes only1→0 there; P7500 is independently checked as literal bytes0x4c/0x1d. The prior P0 factory digest remains a deliberately historical comparison, not active validation.

Focused local checks pass: actual controller over 65536 P inputs, 65536 caps, int32 endpoints and 21002 panel transitions with same-value/ABA revocation; actual M3909 dispatch on five CU034 profiles with131072 routes and72 admission/payload cases each; full-load288+103+6 cases with55 thermal fault sites; EEPROM storage four boards plus four hotend variants; EEPROM protocol four profiles with unchanged report goldens. No whole lifecycle/firmware claim follows from these focused tests.

The following local continuation supersedes those original composition gaps where explicitly listed. The complete feature still requires the actual fresh measurement/context/Z-commit owner and remaining fixture migration; settings and minimum preparation must not be activated ahead of that coherent controller. Final four-image resources, recovery and changed IRQ/foreground costs remain required.

### Local combined minimum, lifecycle and actual-owner tests — 2026-12-11

Local head `05af4063ccf9964096b406edf501b8eb7b31e830`, tree `a45ff742d6481893c8a9c607b4ecac19f48d3083`, composes the published DMS source, settings preparation, actual executed minimum/lifecycle, monotone cap fix and migrated actual-owner fixtures. Independent worker head `417cbf19721874ed7e1c1a06550b4eb5a2ded21f` has exactly the same tree. Both are local preparatory commits, not remote qualified feature heads. No dormant optional-recognition state was added.

The actual planner marks provenance after all rejection/NoMotion boundaries and before warmup visibility. Calibrated 1-mm conversion is materialized before the short lock, skipped for non-model moves, and cached as an integer for activation. Actual initial/seamless segment activation records even one-step lower minima and immediately revokes the old observation. The actual minimum owns one sticky reset bit; foreground must take it at the start of reset, not clear it afterwards. Pending denies learning and survives reference/selection boundaries until consumed. Accepted Stop, regular completion and successful final full-load use one grouped selection helper. Reference loss preserves P and consumed opening while revoking measurement authority.

Two concrete regressions were reproduced before correction. First, an already applied S=180 could be lowered by the next request after selecting a smaller cap; the real ZOffset now preserves the existing clearance when the cap is already reached or the increment is zero. Its retained test covers all 46,080 smaller-cap/request combinations, subsequent cap increases, saturation and unchanged reference/manual components. Second, the retained paused-home assertion failed when CMP loss had no later DMS callback: that intermediate reference helper reset the numerical window immediately. The later coherent fresh-runtime checkpoint supersedes this with immediate byte-sized revocation/hidden learning and a foreground numeric reset, avoiding asynchronous multi-byte writes. Neither fix changes physical pressure protection.

| Local actual-source check | Observed result / retained scope |
| --- | --- |
| First-model planner/executor/lifecycle | PASS: 96 publications, 36 candidates, 174 retirements, 94 activations, 22 first/5 lower minima; ten compiled regression controls rejected. Original motion, queue, Advance-drain and nested Stop assertions remain. |
| First-model-home | PASS: all twelve unused/consumed-opening physical-home cases and G28-rearm negative control. |
| Minimum/reset | PASS: RF1000/RF2000/RF2000v2 paths, original nine physical Z-reset pulses, reference/manual 5-µm transfer, old ADC/prepared-result rejection and notification negative control. Added pending preservation across lifecycle and Lower during foreground reset. |
| Direct minimum caller replay | PASS: 1,024 support contexts, twelve intent/geometry rows, 28 calibrated boundaries and six compiled mutants. Actual publication, activation, CMP and selection helpers execute. |
| Shared pause fixture | PASS: complete default, alternate zero and dual-extruder suites on the composed DMS tree. Retired activation/P0 assertions migrate to the selected positive-domain contract. |
| Actual limits/menu/store wrappers | PASS: 131,328 stored inputs/Digit-CMP checks, 968 persistence outcomes/field masks, 21,002 live panel transitions and 250 persistent-menu edits. Failed storage preserves selected/saved values and prepared authority; live panel never persists. |
| Actual standard selection/record codec | PASS: existing exhaustive domain/fence cases plus 648 valid and 45 rejected record cases; reserved bytes ignored on decode/zeroed on encode, active override retained, numeric window reset only on admitted changes. |
| Actual job boundary callers | PASS: 192 distinct G28/idle cases, 96 completion-tail/admission/Stop/terminal cases with the original 18 resets, eight Stop/drain/outer-release/wrap cases, eight idle-panel cases. The former duplicate full-home policy and simulated optional-recognition state are retired; physical/caller assertions remain. |

These host results are finite source/fixture evidence, not AVR costs, hardware response or an installed fresh controller. Original full-load, EEPROM protocol/storage and dispatch results remain as above. Full standalone Z-home/homeAxis and their negative controls passed before the final DMS composition; the complete composed first-model-home and shared pause runs cover the successor inputs. Reuse only results whose relevant source/test inputs match.

## Coherent local host checkpoint

Exact local tested source `419f7c8e32ee1d8e574a56d9596727715ce3b3f6`, tree `017d9c2fb7a6583e10888a9b6a5a94d52dfb92c4`, has production tree `e7152bdb5dda96cef288163ee587de6b3cc67bd5`, tests `7806b0a4bb2c3b938f0191c15255e0d7d59e1a12`, tools `e1f96e06b759acbf94fd0245e3f962fc6f19d4a1` and research `f8b0c23f7296617025cd2e5551a2cd537a6d03a3`. A complete isolated run executes every244 `tests/*.py` runner and compiles/runs the maintained `machine-inactivity.cpp` and `z-offset.cpp` with C++11/O2/Wall/Wextra/Werror: **246/246 PASS**. The host inventory took195.53s with at most four parallel processes. This is local source/behavior evidence, not AVR qualification.

The local environment runs CU031 with `ASAN_OPTIONS=detect_leaks=0` because LeakSanitizer cannot run under its ptrace environment; the maintained test and AddressSanitizer/UBSan checks are unchanged. This local exception does not modify or waive the canonical CI command. All other runners use their maintained commands/options. The preceding composed run at92d53427 had240/246 PASS and six fixture-composition errors, all repaired: duplicate shared ZOffset/controller definitions, the already-instrumented ADC confirmation anchor, and three shared Prime dependencies on the actual E-position/remainder owner. No assertion was removed to close those failures.

The production tree is unchanged since the reviewed fresh-controller checkpoint:41 production paths relative to qualified DMS,571 added/258 removed lines. Actual `Confirmed=8` follows successful trigger-write completion, while Started remains submission. The installed begin/driver/finish bracket freezes counting during the driver, counts only positive queued base steps, and reads the final signed pending-minus-lead endpoint after driver return. Ten initial/five subsequent unique conversions produce bounded decisions; completed zero decisions also retire demand. Context, offset, selection and gap changes invalidate old evidence. Logical offset edits require coupled CMP publication, actual physical settlement and a strictly later conversion, including same-rounded-step edits.

| Preserved actual-source responsibility | Completed host evidence |
| --- | --- |
| Fresh numerical/demand/offset behavior | Twelve rate/mode/duration profiles, clock wrap, two positive S commits, zero/no-demand/old/reverse debt, one-step continuity, Lower/reset races, final ADC/thermal/lease/terminal/selection cuts and actual manual5µm/profile I/O. Eleven targeted compiled negatives rejected. |
| Interrupted ADC acquisition | 576 actual six-site driver/caller interruptions across Free/Ready/Hold, clock/sequence wrap, four context writers and history8/1 plus spare. Each consumed sample has an independent trigger/publication/sequence/time/break witness. A numeric-reset-only mutant passes the old144 numeric cases but fails the retained independent witness. Production history remains eight. |
| Selection and current owners | 112 physical contexts, four late cuts,270900 cap combinations;644 actual-writer cases including260 relevant equal-endpoint writes;1296 reference-owner cases; retained1588 home/queue/Advance/zero cases; accepted/rejected stop/completion,288+103+6 full-load cases and55 thermal fault sites. |
| Thermal and pause | Both tool configurations retain320 request and320 separate cancel cases;1544/2316 actual heater cases. Cadence576+22, thermal70+32 compositions and four negatives. Full temperature replay508 scenarios plus six initialization profiles, also checked with UBSan. |
| Executed minimum and physical Z | Actual activation/provenance, one-step Lower, pending-reset survival, nine physical reset pulses, manual/reference preservation and notification-removal negative on all three Z paths. Complete captured-motion/Z aggregates and late-CMP controls retained. |
| StartLine and logical E restoration | Actual producer16052 cases per one-/two-tool profile, including9640 settled and6412 unsettled zero previews with unchanged planner/remainder/ECMP. Missing-logical-restore mutant rejected. All ADC/session/collector consumers preserved; optional numerical recognition remains research. |
| Conditional queue proofs | Prepared-source24 pins, ACK21 unchanged; four new activation/callee/bit-alias mutation controls. Refill160 manifests,20480 windows and20480 terminal-prefix windows with three counterexamples; four-board pacing and six controls. These transfer only conditional numerical/source lemmas, not new linked costs. |

The old generated cached commit fence, deposition context and optional prime-owned writer/context compositions are retired from current execution. Their complete source remains at79e4a98a; current actual-owner replacements and the carried zero-preview oracle are recorded in the candidate's `research/task0043/retired-overlays.md`. Eight historical links are pinned to that revision; historical counts and obligations remain unchanged. The maintained `adc-commit` entry runs the actual Fresh harness, not another controller. Pure supplied-data numerical comparators retain that explicit scope.

Independent focused review binds the same production tree and finds no remaining call to retired M3909/AutoStart/private-cap/pause-sample APIs and no concrete new untested safety/liveness defect in the reviewed paths. Its finite review includes slot reuse/provenance, Lower before first pulse, sticky observation and final commit, actual settings writers and manual I/O reentrancy. It does not replace actual-image qualification.

**Next gate — now owner-released:** the explicit11December response “ja, mach das” authorizes publication of this coherent candidate on the existing Task0043 branch and its complete AVR/CI qualification, including necessary corrections. Obtain all four actual AVR images and Native/CMake/Pair/Supplemental originals. Requalify resources/recovery and new costs in begin/finish, Minimum First/Lower/Continues activation, base counting (off/on/saturation), queued/XY/direct revocations, foreground provenance and actual Z commit. The DMS-only444-cycle result below does not measure these new paths. Main integration remains serialized with0032; no hardware or release acceptance is implied.

## Bounded DMS qualification failure and repair

The published production candidate is `fd29833a`/checkpoint `79e4a98a`, tested PR merge `2f329733c195dc021a856d0a6ef0cf49a0dded29`. Canonical [#2805](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48849308522), job150213375734, failed in the final linked replay; Native [#1241](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48849308589) and Supplemental [#1761](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48849308574) succeeded. The failure is not a stale hash: RF2000 first DMS hardware interval 2006956..2039701 cycles follows the last of the offered 96 foreground RX reads at2003569. Motion continues and all bytes are consumed, but the required concurrent RX witness is absent.

[Repair6aa6b6f6](https://github.com/Nibbels/Repetier-Firmware/commit/6aa6b6f6bff039d9fad9803adf531d44e220ee72), exact tree `3181198577f9aaca73a41d5c5d930f275a13512c`, changes only `tools/task0032/nested_e_linked.py` and `dms_foreground.py`, plus current Main coordination. It doubles the common fixed burst to192 bytes, still starting at1936000 cycles with640-cycle frames and616-cycle completion. No board-specific phase, firmware-dependent RX injection, overlap removal or relaxed byte/fault/motion predicate.

The longer load exposes RF1000 STOP-timeout after an ambiguous status byte. A normal result overwrite cannot exist after that terminal fault. The new separate proof authenticates the data-independent register overwrite at the following instruction boundary, retains the actual read/write guard through the terminal observation, and requires real cancel-before-Fault-before-return, inactive transfer, Configure/Fault, empty history and no publication/consumer. It does not label the byte overwritten. On the reproduced RF1000 case: load2084581, store2084591, register overwrite complete2084593, cancel2133164, Fault2133204, return2133272, guard maintained through2559714 cycles.

All twenty same-image cases (five per board) pass; all192 bytes are read/consumed. First-transaction real foreground reads: RF2000=65, others127..192. Eleven independently exercised proof failures are rejected: missing register-kill completion, lost read/write guard, wrong/missing Fault, wrong final phase, unexpected history, invalid cancellation/Fault order, kill after cancel, forbidden protected-buffer read and forbidden write. The positive captured object passes again after every negative. The normal RF1000 case still proves an actual result overwrite. This repairs a concrete finite qualification premise; it is not a post-hoc PASS for #2805 and fresh full CI is required.

### Original artifacts and measured scope

| Original | Artifact / bytes | Verified SHA-256 |
| --- | --- | --- |
| Canonical failure | 16560148874 / 38989072 | `71ad7471b0116b6b8d03df5a91e011dc639a0f3702c1c60f737b0d5febd37688` |
| Native success | 16560456485 / 30192659 | `447b7eeb58061956cac342c5994e430fbe762f67c3747a9caa285e1ad4f4b240` |
| Supplemental costs | 16557965375 / 43438 | `b36beccde9186a46d5af148170de822c4b1e8e2e92a8b25003e45fb23417d291` |
| Supplemental phase | 16556179431 / 10550 | `3f3cd0ef2095978255de918e4271de05ef0185ad7de8dc2c757064dfa3bf746f` |

All1857 canonical,730 native and8 supplemental file CRCs pass. Forty image/ELF/map manifest values,204 native object hashes,780 source dependencies, exact summaries/CMake/pair identities and all six pair negative controls are accepted. Of800 staged production files, exactly the eight StrainGauge.cpp/.h copies change. All53 Task0043 outputs and shared pause output are byte-identical to prior qualified7957; the twelve remaining host differences are only authenticated source/checkout hashes, temporary paths, shifted source lines or inventory counts, with unchanged numerical scan trajectories. Both Supplemental results are unchanged.

| Board, canonical and native | Flash bytes | SRAM bytes | Delta from7957 |
| --- | ---: | ---: | --- |
| RF1000 | 242412 | 4382 | Flash-12, SRAM0 |
| RF2000 | 249670 | 4523 | Flash-12, SRAM0 |
| RF2000v2 | 249630 | 4543 | Flash-12, SRAM0 |
| X44 | 244716 | 4391 | Flash-12, SRAM0 |

All recovery margins remain valid; minimum bootloader gap4282 bytes onRF2000. All eight images change `.text`: `Commands::serviceStrainGauge()` shrinks996→984 bytes, so prior byte-passive timing cannot be reused. Across8278 actual calls in the repaired twenty finite traces, maximum observed own service cost is444 cycles (publication+next trigger, formerly434; +0.625 microseconds at16MHz). Waiting111→112, submission203→204, status-to-result315→318, confirmed-trigger209→215; observed fault paths are six cycles cheaper, busy-transfer paths unchanged. Maximum within-service mask remains11 cycles; the whole trace maximum remains626. These are same-image observed paths with explicit finite loads, not a global WCET/response bound. Different receive load/IRQ phase changes total calls, wall time and global stack; those differences are not isolated API costs.

Original ZIPs, the reproduced failure and full local diagnostics remain outside Git. Source/proof repairs are versioned; any later reference retention uses the existing selective archive process. No new full-controller, Main, hardware or release acceptance follows from this bounded DMS evidence.


## Successful DMS repair qualification — exact merge a988c0d3

Published head `2cfe8913c18bd335dfbf2f3ac448e5eab276afe9`, tested merge `a988c0d3bbae777e7769291fd529a361a10688bb`, tree `41bc7a0e6527436ddbbf983a27b2f524a96ff2e9`: all three attempt1 workflows succeeded and their original artifacts were downloaded and independently accepted. This qualifies the bounded DMS change and its repaired linked fixture. The coherent new SenseOffset controller remains local and needs its own actual-image qualification.

| Gate / original | Run | Artifact / bytes | Verified SHA-256 |
| --- | --- | --- | --- |
| Canonical four AVR, host, recovery and linked | [#2806](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48858959001) | 16565335964 / 81938577 | `d12613f251ebcc653b8230ea06da6ea9ef5d2fadefcb1415fbb48cce8833c7a7` |
| Native, CMake and paired images | [#1242](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48858959040) | 16563469169 / 30192796 | `56218527bd4c35a10c6c88d8e84454965b9da201c10d0091a8f2aeb1e5416676` |
| Supplemental costs | [#1762](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48858959142) | 16561028193 / 43438 | `fd2fe2715199b00c467a538ed0c260a43b8bff6c6e96441d53d7e9565e1cb32d` |
| Supplemental phase | Same run | 16562277749 / 10550 | `f8b5dd2907b56e2cbf82a8899ce3ab812df3e74743bfd410ee5f11966d537383` |

Acceptance covers 1859 canonical, 730 native and 8 supplemental CRCs; 40 ELF/map/image manifest values, 204 native objects and 780 source dependencies; four CMake/pair results and all six pair negative controls; recovery bytes; and 22 linked reports with the exact tested merge, 156 image pins and 158 source pins. The 53 Task0043 outputs and shared pause output are unchanged. Both supplemental result payloads match their predecessors.

All eight complete firmware ELFs and image dictionaries are byte-identical to the failed2f329 attempt. All twenty original CI DMS rows exactly match the repaired local rows, including the 8278 actual calls, maximum observed444 own cycles and11 masked cycles described above. This establishes the new fixture on fresh CI without changing firmware or relabeling #2805 as successful. The finite costs retain their stated load/path limits; they are not the cost of the forthcoming controller or a global response proof.

The current canonical original is selected as the concrete reference for the forthcoming full-runtime linked/resource comparison. No duplicate failed images or unchanged supplemental payloads are selected for retention. The original from `Nibbels/Repetier-Firmware`, run48858959001/artifact16565335964, exact tested merge a988c0d3 and source tree41bc7a0e, was retained create-only at `Repetier-Firmware-Archive/new-evidence/Task0043/dms-2806-a988c0d3-artifact-16565335964.zip`. Bridge [run48866142426](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48866142426), request commit4e87e80f, confirms upload and independent readback of81938577 bytes with the exact canonical SHA-256 above, statusPASS. The native pair was fully checked above; its raw payload is not an additional selected reference dependency.

## Owner-supplied historical bed and hotend measurements

The seven temperature meshes and their repeated CSV uploads are byte-identical between the first and expanded folder. The additional `hbsall.xlsx` (SHA-256 `8c9f306dd4ab008280d773155d7836159e4b3cf0e3cde49a0f32f6a92fd523b0`) preserves the explicit note **“Aufwärmphase bei 100°C war noch nicht super perfekt!”**. On11December the owner confirms the same bed body/geometry and unchanged silicone-heater wattage; a surface glued onto the glass remains possible. Thus a different bed construction or heater rating is not a supported explanation. This does not establish identical surface material or identical thermal equilibration for every scan. The first50 in the filenames remains unexplained.

The stored130-node arithmetic mean changes from−0.6900769mm at24°C to−0.5073846mm at140°C, a182.69µm shift. Pointwise differences span130..230µm; removing the mean shift leaves23.79µm RMS and100µm peak-to-peak spatial change. This distinguishes common measured Z drift from a change in relative measured mesh shape; it does not isolate a material expansion coefficient. The repeated outer Y rows remain included to reproduce the workbook's arithmetic, not treated as independent measurements or an area-weighted average.

The workbook's fit is reproduced at0.00148057mm/°C (displayed as0.0015), R²0.934. A separately labelled fit excluding the documented incompletely warmed100°C point gives0.00153529mm/°C, R²0.98464. `MITTELABW` is mean absolute deviation (`AVEDEV`), not standard deviation or a repeatability estimate. File properties date `bed.xlsx` to7December2016, `hbsall.xlsx` to16January2017 and `v2.xlsx` to20January2017 UTC; these are workbook properties, not proven measurement dates or evidence that the owner's remembered2019 archive date is wrong.

The separate RF2000 V2 hotend record names230°C hotend,20°C bed, water cooling off and bed heater off. Its rounded three-point traces drift by approximately50/60/70µm over the recorded interval. One explicit missing entry and the final millimetre-only entries must remain distinct from complete raw-step triplets. No steps/mm calibration is inferred from rounding. The record supports slow mechanical/reference drift under those recorded conditions, without proving which component causes it. These historical inputs do not change the selected S cap, introduce an automatic temperature offset, replace a current scan or qualify hardware behavior.

## Cleanup disposition, ownership and retention

[CU070 disposition](../../../coordination/tasks/Task0043-integration.md#cu070-disposition--2026-12-11) records deliberate retention of independently used Drift/Fit/ActiveMove observations and optional later scan-output/fixed-homing simplification. No new cleanup prerequisite was added.

The incoming CU070 handover at84a0e997 retains the 0032 serialization boundary. The owner has now released the concrete DMS task-branch package in response to its explicit request. The later explicit11December release now covers the coherent runtime on the existing task branch; Main integration remains with0032. Independent review proves our pause-fixture edits and CU070@e455db’s single obsolete text-declaration deletion commute exactly in both orders (combined blob `97717b59670a6d0ebffd2ceacb7e1364e8c0767a`); this candidate does not include that separate CU070 deletion.

Original downloaded ZIPs and local diagnostic outputs stay outside Git. The passive preparation still needs no duplicate raw reference; the changed and now qualified DMS image has the selected comparison dependency stated above. Preserve the exact current canonical reference only, not every intermediate attempt. No hardware, flash or release qualification is implied.
