# Task0043 runtime preparation — exact checkpoint and CU070 follow-up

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

### Local fresh runtime and fixture migration

Combined local `c9d098ff5e1d8775791dd100ec21d4cbe9d73de6` includes actual driver `Confirmed=8` after successful trigger-write completion (Started remains submission), the controller/hooks from `a0a886d16e4a3ff5d7ae5170a0fb7d5442845ce1` and follow-up `51983d6ee375191a4578d5db4b7f950cb9c9317f`. It is not a published or four-image-qualified candidate. Counting is frozen during actual ADC service calls; confirmed apertures accumulate bounded actual positive queued base steps, with signed pending-minus-lead endpoints. Completed zero decisions retire demand too. The retained gain uses ten initial/five subsequent unique conversions; offset/context/gap changes invalidate the old history. Logical offset edits require actual coupled Z publication, physical settlement and a strictly later conversion, including same-rounded-step edits.

The actual driver/controller/E-base/minimum/physical-Z/thermal host fixture passes twelve rate/mode/duration profiles, wrapping time, two successful positive S commits, zero decision/no-demand, deferred/reverse/old debt, one-step same-minimum joins, higher/same ABA, prepared revocation, Lower and lifecycle, and thermal admission. Seven compiled negatives are rejected: demand reuse after zero, treating Started as confirmation, pre-driver debt endpoint, a retained-zero half-window across a gap, erased Lower during reset, skipped Z publication and overwritten old thermal age. An independent reviewer repeated the same gate. A reproduced Free-mode Published|Started poisoning loop is fixed; a rejected old aperture no longer marks a clean successor call interrupted. Final ADC/thermal age is checked at the commit lock.

Local ADC-event/delivery/TWI/commit/positive/prime suites pass with the fourth event bit and independent actual-effect oracle. Shared Z settlement and joint minimum-reset still pass all three board paths after exact function extraction; the latter still compiles actual lifecycle types and checks the physical nine-pulse/manual/reference and stale-observation assertions. Actual selection-epoch now checks twenty read/rejected/equal-value/ABA/context writer cases, sixteen PrintJob/explicit-boundary cases and a rejected revoked-owner-reopening mutant. Its optional successful-once recognition prototype is retained at `d7716e3` as a future installation obligation, not copied into the active controller.

**Next concrete feature gate:** migrate the remaining old cached-learning and optional-preset source overlays to this actual runtime, preserving physical/safety/selection assertions. Shared pause, complete homing/presentation and delivery consumers remain under migration; their older intermediate PASS results do not qualify the new source. Do not retain a duplicate legacy controller merely to make them compile. The old 500-ms/+4-micrometer/P1500 comparison constants are fixture values, not shipping calibration. Final four-image resources, recovery and changed ISR/foreground/mask costs remain required.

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

## Cleanup disposition, ownership and retention

[CU070 disposition](../../../coordination/tasks/Task0043-integration.md#cu070-disposition--2026-12-11) records deliberate retention of independently used Drift/Fit/ActiveMove observations and optional later scan-output/fixed-homing simplification. No new cleanup prerequisite was added.

The incoming CU070 handover at84a0e997 retains the 0032 serialization boundary. The owner has now released the concrete DMS task-branch package in response to its explicit request. The earlier broader runtime request remains separate, and Main integration remains with 0032. Independent review proves our pause-fixture edits and CU070@e455db’s single obsolete text-declaration deletion commute exactly in both orders (combined blob `97717b59670a6d0ebffd2ceacb7e1364e8c0767a`); this candidate does not include that separate CU070 deletion.

Original downloaded ZIPs and local diagnostic outputs stay outside Git. The passive preparation still needs no duplicate raw reference; the changed and now qualified DMS image has the selected comparison dependency stated above. Preserve the exact current canonical reference only, not every intermediate attempt. No hardware, flash or release qualification is implied.
