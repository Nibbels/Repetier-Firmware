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

## Published DMS slice — owner release, qualification pending

The owner replied “weiter” to the concrete request to publish the tested DMS package on the existing Task0043 branch. That releases the named two production files and 14 test files, including the shared pause fixture, for this candidate; it is not a broader Motion/settings/Main integration release. [Code commit fd29833a](https://github.com/Nibbels/Repetier-Firmware/commit/fd29833a6e9cf1c2168ce16410ca045efc53bc56), tree `5066975d28b11fe2d6dbba2d858e08ed9056b1dd`, has parents `6e4dc5ad965cc60a9f0a0766f9ee17316c7dac6e` and current Main `4b134fa487b91a573a19bdc4d84b9b2c13b38e96`. The exact local/remote tree and all 17 new blob IDs were checked before publication. Other changed coordination entries are carried from Main without worker edits.

This publishes local drafts `a7c2ec7` / `ca646ed` plus a two-line comment correction in motion-context (actual driver instead of retired generator). The production/test package remains exactly 16 paths. Its full CI, original artifact and linked cost acceptance is now required; the older92cd passivity result is not relabeled as this candidate's result.

1. Promote the already proved Started/Published/Failed event result into the actual `StrainGauge::service` source. Started still means accepted TWI submission, **not** ADC acknowledgement. No acquisition phase, request/poll cadence, timeout, sample identity, published history capacity or protection condition is changed.
2. Delete the private Python generator that previously synthesized this driver API. Maintained Task0043 replays read the actual driver directly and retain independent effect-site counters. Full 60000-visit traces are additionally pinned to the qualified predecessor: initial-sequence SHA-256 `5452e8db87c2783c7f7b56d0c12ea29eb9c2cf6ce3d56a7337a303c65b60e30f`, forced-wrap `4087c4e15f49b30fe49944cbeae9907a415bf466c028b70d20d83148fd5be2b0`.
3. Apply CU070 TS-03: remove the unused `zeroOffset()` alias, migrate its nine host uses to productive `effectiveZeroOffset()`, and collapse only identical alias double checks. Raw history, zero state, successful/failed homing and independent value/read-count assertions remain. No savings claim for this inline alias.

Existing local C++11/UBSan replays `adc-events`, `adc-delivery`, `adc-commit`, `twi-aperture` and `z-settle` all pass and each complete output is byte-identical to original current CI. Their scopes include six 60000-visit event/storage/wrap variants, 60 directed multisample executions, 432000 delivery route attempts, 1620 session cases and 16 terminal cases per capacity, 112 bracketed cases plus 32 old-protocol counterexamples, 1248 supplied-ledger cases and 14 ACK-profile/storage runs. The combined alias/event tree also passes the full shared pause suite, actual homeAxis including both negative controls, 1588 epoch-reopen cases and minimum-reset on all three Z board paths with its negative control.

The original reviewed local diff before the comment-only correction was `task0043-dms-preparation.patch`, SHA-256 `d185c38902f8f200a296be5226b2b341225e9f2b2d01462c0d2872cfceae88ad`. That identifies the reviewed predecessor diff, not the current complete commit tree or external evidence retention. The event API still needs its eventual actual runtime consumer and linked candidate cost qualification; it does not by itself implement fresh-window learning.

## Local settings/selection slice — incomplete composition

Separate local detached commit `3dec632f7745b329f0985fcccea2ef30ee7211ff`, parent92cd, changes 32 paths (349 added/348 removed). The local review diff SHA-256 is `2c72432d02b42659833beb573bc7682abbc4b5eb94d6a56d74175fe423f543de`. It is not published and **must not be treated as a standalone buildable feature candidate**.

It prepares positive writers/factory/load validation, a single saved P/S pair and volatile P, shared cap, no live EEPROM auto-write, sticky observation revocation, actual accepted selection boundaries and complete M3909/AutoStart/activation-task retirement. A state-free settings-domain header allows real EEPROM validation without importing the lock-dependent controller. The retired AutoStart byte at0x09C7 becomes reserved, zero encoded, no internal patch field. Its independent width oracle changes only1→0 there; P7500 is independently checked as literal bytes0x4c/0x1d. The prior P0 factory digest remains a deliberately historical comparison, not active validation.

Focused local checks pass: actual controller over 65536 P inputs, 65536 caps, int32 endpoints and 21002 panel transitions with same-value/ABA revocation; actual M3909 dispatch on five CU034 profiles with131072 routes and72 admission/payload cases each; full-load288+103+6 cases with55 thermal fault sites; EEPROM storage four boards plus four hotend variants; EEPROM protocol four profiles with unchanged report goldens. No whole lifecycle/firmware claim follows from these focused tests.

Open composition is concrete: PressureFeatures still references the removed legacy disable/message; actual minimum beginSelection/reference/reset hooks and context/commit consumers remain to compose. Old selection/preset/epoch/job/CMP/Prime overlays and the shared pause/UI fixtures still need deliberate migration. Cap reductions must not lower already applied S. The new settings slice must therefore join the full executed-minimum/fresh-DMS/safe-Z candidate, not be activated ahead of it. Final four-image resources, recovery and changed IRQ/foreground costs remain required.

## Cleanup disposition, ownership and retention

[CU070 disposition](../../../coordination/tasks/Task0043-integration.md#cu070-disposition--2026-12-11) records deliberate retention of independently used Drift/Fit/ActiveMove observations and optional later scan-output/fixed-homing simplification. No new cleanup prerequisite was added.

The incoming CU070 handover at84a0e997 retains the 0032 serialization boundary. The owner has now released the concrete DMS task-branch package in response to its explicit request. The earlier broader runtime request remains separate, and Main integration remains with 0032. Independent review proves our pause-fixture edits and CU070@e455db’s single obsolete text-declaration deletion commute exactly in both orders (combined blob `97717b59670a6d0ebffd2ceacb7e1364e8c0767a`); this candidate does not include that separate CU070 deletion.

Original downloaded ZIPs and local diagnostic outputs stay outside Git. No new unique raw-image retention dependency is selected: preparation images are identical to the already qualified reference, current source/reproducers remain versioned, and the extra domain result is reproducible. Do not copy all intermediate artifacts into the external archive or any Git ref. No hardware, flash or release qualification is implied.
