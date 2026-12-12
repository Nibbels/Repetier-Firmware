# Task0032 — M3904 retirement integration

## Current checkpoint — 12 December 2026

**The M3904 integration is accepted on exact Main `1ed9569943d63e1a2487bc4e4202c1c1925b1db5`.** Canonical #2833, Native/CMake/Pair #1269 and Supplemental #1789 are SUCCESS/Attempt1. Both final originals, exact source/image bindings and a fresh final-ZIP pair are independently accepted. PR #264 is merged/closed, preserving its removal and immediate documentation child. The accepted CU057 abort and Task0043 runtime remain installed. This is the new development reference before planner integration; Markdown-only successors preserve its inputs without claiming a fresh exact build. Global 0032/0036 and hardware/release obligations remain open.

## Selected scope and preserved history

- [Removal 8319c42c](https://github.com/Nibbels/Repetier-Firmware/commit/8319c42cf54256410dc09adc7f3a5d2d8350d894) remains one commit, followed immediately by [documentation 8af539a1](https://github.com/Nibbels/Repetier-Firmware/commit/8af539a1d55981679b23f716200e94f68a56a31e). The latter changes six Markdown files after omitting the optional overlapping index edit. There is no squash or restoration of retired code.
- The nine production and seven test changes remove the complete M3904 grid dump and exclusive report helpers/text. Correctly framed requests follow ordinary unknown-M handling with the regular ACK, without mesh access, motion wait or inactivity renewal. ASCII and Binary V2 tests retain framing/admission rules and the following M112 emergency behind a full queue.
- M3009/M3902 validation, mesh persistence, scans, geometric compensation, standard SenseOffset, Digit Flow and pressure protection remain. The six CU057 production files are byte-identical to accepted Main 9503685f. GCodeInput changes only its retired M3904-specific validation. Both existing host cancellation messages and the boot-latched motion/heating lock remain; no reset/power-loss print recovery is added.
- The actual mesh-service terminal test now uses the retained reload path. Existing storage/field-validation assertions are preserved. No planner, UI patch, M360 change, workflow or build method is included.

The [retirement and restoration record](../../docs/z-offset/m3904-retirement.md) describes the former wire format and exact source. The optional LCD tilt display remains deferred.

## Exact Main acceptance

Source/tested commit `1ed9569943d63e1a2487bc4e4202c1c1925b1db5`, push on `ai-firmware-review`, ordered parents 9336c501483ef8df0f20262f273c358f27703a8a and 8af539a1d55981679b23f716200e94f68a56a31e. Full tree `0e8c6c5fffa24093b2b5e7f6271f05fd1d45744d`, production tree `46c292b8aba5a529a720868d4c270dbadc8dfe40`. All runs are attempt 1.

| Workflow | Actual result |
|---|---|
| [Canonical #2833](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49002538995) | SUCCESS; job 150722434632; complete host/four-AVR/recovery, A73/IRQ and linked production campaign. |
| [Native/CMake/Pair #1269](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49002538996) | SUCCESS; job 150722434753; all four Native/CMake images and semantic pair. |
| [Supplemental #1789](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49002539058) | SUCCESS; two actual jobs 150722435065/150722435539 on checkout 1ed, 46 conditional skips. Actual 21+11 check groups, 1,440 cost cases and 3,200,000 phase-clock operations / 76,836 admitted edges with no premature admission. |

| Final original | Artifact | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical | 16630312825 | 84415059 | `40fc9babfe16a95c6252b7f9cc1ef7567f4eca78ed2fea474b2cb9642eae071c` |
| Native | 16630611257 | 30473496 | `dcbbc02bc94e5076040b1675cc506bad431595370a828acddbebc71e4a536be9` |

Both actual originals pass size/digest/CRC, unique safe members and exact run/attempt/job-time binding. The unchanged reviewed Main verifier `09e06b61b6440ea02c65c06f3d13c316b211f3be86f35c1e1f64f165021dd2d6` checks 198 production files per board / 792 staging comparisons; 24 Canonical and 16 Native file hashes; 208 Canonical object provenance hashes and 204 actual Native object hashes; 939 raw Git pins, 36 strict staged IRQ pins, 96 separate Git blob pins and 172 report/image bindings. The required host and linked inventory is authenticated against exact source. CMake image/ELF hashes match Native on all four boards; map hashes remain separate and separate raw CMake objects/images are absent from the final archive.

The pair tool freshly checked the final uploaded ZIPs and resolved every difference on all four boards; all six negative controls pass. Final-pair SHA-256 `43c7c80587b7fa8ed9c4bc3e0db5c8f8849c8b238e3929b8434d8e1ca15d587c`; acceptance-report SHA-256 `06172ab5471e019f2fea33c18304ad43c2b1a458c3591abb97c49d69a3363832`. The internal Native ZIP digest was `a5b6278f0cc0c4b5702cf0c534aaa271eaa971a441b4ac04d7006162ce32bf0b`; only that packaging digest differs from the internal CI pair report. These results belong to Main 1ed, separately from the PR evidence below.

### Actual Main resources versus 9503685f

Values below are independently reread from the new actual originals. Flash includes lower recovery padding; the final column also subtracts the upper 256-byte minimum. Stack/free remain conditional A73 diagnostics.

| Board | Main Flash | Delta vs 950 | Static SRAM | FG / IRQ stack | Conditional free | Further Flash growth after both margins |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 241920 | -2698 | 4406 | 1710 / 134 | 1942 | 11776 |
| RF2000 | 249256 | -2556 | 4549 | 1685 / 135 | 1823 | 4440 |
| RF2000v2 | 249216 | -2556 | 4569 | 1685 / 135 | 1803 | 4480 |
| RF2000-X44 | 244418 | -2490 | 4415 | 1717 / 135 | 1925 | 9278 |

The actual Main values equal the independently reread PR3efd values. Against 950, foreground stack changes +6/+6/+6/+39 B and the IRQ composition -2 B per board, leaving 4/4/4/37 B less conditional free SRAM. The actual maximum call paths show dispatchScanWork 130 to 136 B; X44 additionally has dispatchMachine 107 to 140 B. This is a linked diagnostic change, not a measured physical stack maximum. Recovery entry stays 0x20000, lower padding 256 B and 36 boot cases per board.

Complete foreground and all Timer1 cumulative/endpoint curves match both actual references. Common local masks, typed abort 910/1181/1181/894 cycles, foreground heater responses 924/1197/1197/998, lease responses 22932/23789/23789/23176 and UART bodies 77 RX / 80 TX remain unchanged. Timer1 masked body 2154/2160/2160/2135 excludes additional vector/resume overhead; full conditional blackouts remain 2169/2175/2175/2150. Conditional group-1 budgets are 12355/12677/12677/12307, two cycles lower than 950. No complete invocation WCET follows: all boards retain 80 unresolved own-work components, releaseProof/physicalAcceptance/reviewedOwners false and the existing RF1000 progress diagnostic gap.

Actual ELF/DWARF definitions on all four boards preserve complete layouts: DMS 23 B, ExtrusionOutput 17 B, ExtrusionPlanner 12 B, ECMP 8 B, StepProfile 8 B, PrintLine 65 B and MoveQueue 1565 B with 24 physical slots. The removed report symbols and seven exclusive report literals are absent. No planner, UI or M360 implementation has been imported in this wave.

Independent actual-image resource/layout review SHA-256 `b8fd8b535ef85693851ee1862d1a34b3820bd5a21a7e2491b6dc72f373dbef98`. These development checks preserve the open global E/service, P0, stack/nesting, Task0036 and hardware/release obligations. No general HeatWait-trigger-to-output deadline is inferred.

## Independent PR evidence

PR head `8af539a1d55981679b23f716200e94f68a56a31e` was tested as merge `3efd46e95d5872b0ccf9a4acc10fb5a6ffa4c1f4`, with ordered parents `9503685fa0ab5c8ca794728fe45bb4b612193819` and the PR head. Its full tree is `834d45b64863d4bef1afeb346456cd2a1a556b4a`, production tree `46c292b8aba5a529a720868d4c270dbadc8dfe40`. The head and tested merge are not tree-equal. The merge onto documentation Main 9336c501 differs from that tested merge only in nine already accepted coordination Markdown files before this checkpoint is added; actual firmware/tests/tools/research/workflow inputs match.

| Workflow | Exact PR result, attempt 1 |
|---|---|
| [Canonical #2832](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48995186341) | SUCCESS, job 150698580527; host, four AVR/recovery, A73/IRQ and linked production checks. |
| [Native/CMake/Pair #1268](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48995186400) | SUCCESS, job 150698581349; all four boards and semantic pair. |
| [Supplemental #1788](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48995186350) | SUCCESS; 48-job inventory, two actual jobs 150698581476/150698581889 and 46 conditional skips. Exact tested-merge checkout, 21+11 check groups, 1,440 cost cases and 3,200,000 phase-clock operations / 76,836 admitted edges with no premature admission. |

| Final original | Artifact | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical | 16627098764 | 84415223 | `b987347de96363ad482a2b6be1bbee3d279c9e53079c020dad70933a4b03de6a` |
| Native | 16627520541 | 30473465 | `30f47026a343465cbcb18304049b0ea870e397fdf34d4f9cf49aac35ddf7536e` |

Both actual originals passed size/digest/CRC, unique safe members and run/attempt/job-time binding. The independent check covers 198 production files per board / 792 staged-source comparisons, 24 Canonical and 16 Native file hashes, 208 Canonical object provenance hashes and 204 actual Native object hashes, 939 raw Git SHA-256 pins, 36 strict staged IRQ source pins, 96 separate Git blob pins and 172 report/image bindings. It authenticates 245 Python replay executions in 251 host logs, 22 linked JSON reports plus 18 logs, and 146 mesh source-bundle pins. Four CMake image/ELF hashes match Native; map hashes remain separate and separate CMake raw objects/images are absent from the final ZIP.

The pinned pair tool freshly compared the two final uploaded ZIPs: all differences resolve on all four boards, with 525/427/665/678 changed application bytes and all six negative controls passing. Final pair SHA-256 `780a472c649aad0f44662e83660d72bbb11ef265a011ba6c00565e6c01a41d62`; independent report `d27d6caffc050ab501085d5445ad8ad0937e82ab03ec878aab72d987ce298a2d`. The reviewed verifier `b879ac86fbca1e76c90f1b04e663dbafb912dd1d9f5ef93ba8b1c4e797f70ff4` changes only exact PR/run/merge identity from the accepted Main method. The CI-internal Native ZIP digest was `0f0ec3613ca20a960f43d226cb200656f722de7b5a1c4bfdbb78fb066b8b4f4e`; only that packaging digest differs from the internal pair report.

## Candidate resources versus accepted Main 9503685f

These are actual PR-original measurements, not predictions for a later image. Both 256-byte recovery margins pass. Flash includes the lower padding; further growth subtracts the separate upper 256-byte minimum from the gap to 0x3e000. Stack/free numbers remain conditional A73 diagnostics.

| Board | Flash | Flash delta | Static SRAM | FG / IRQ stack | Conditional free | Further Flash growth after both margins |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 241920 | -2698 | 4406 | 1710 / 134 | 1942 | 11776 |
| RF2000 | 249256 | -2556 | 4549 | 1685 / 135 | 1823 | 4440 |
| RF2000v2 | 249216 | -2556 | 4569 | 1685 / 135 | 1803 | 4480 |
| RF2000-X44 | 244418 | -2490 | 4415 | 1717 / 135 | 1925 | 9278 |

Static SRAM is unchanged. Conditional foreground stack increases by 6/6/6/39 bytes and IRQ stack decreases by two bytes on each board, leaving 4/4/4/37 fewer conditional free bytes. Do not carry the preceding stack-equality claim forward. The largest closed foreground mask, conditional heater response, lease response and UART bodies match 9503685f. Full timing, stack/nesting, E/DMS service, P0 and physical/release obligations remain open; this candidate acceptance supplies no new general HeatWait-trigger-to-output deadline.

## Incoming Task0044 state (historical snapshot — superseded)

**Current disposition:** PR265 is now merged at Main64c42da1, exact Main acceptance pending; separate UI candidate PR266 is prepared. See [current 0044 integration record](Task0032-0044-integration.md). The detailed earlier snapshot below remains historical evidence and is not an outstanding merge instruction.

Snapshot: 12 December 2026, 17:55 UTC / 18:55 Europe/Berlin. [PR #265](https://github.com/Nibbels/Repetier-Firmware/pull/265) is OPEN/DRAFT at [0299d786531ccca224ce1de7034e20b68ef7c2d4](https://github.com/Nibbels/Repetier-Firmware/commit/0299d786531ccca224ce1de7034e20b68ef7c2d4). Tested merge `b1420075c96548c85183ae23d24fe59ef1832392` has Main 7daea9f0 and that head as parents. Production tree `bc9325fb73b4125ba378a9064aeb37f8b92c5846` is unchanged by the latest fixture repair. Main 1ed is now accepted; planner design stays with 0044 and its eventual Main integration remains serialized under 0032/0039. Worker A/B are complete; no new worker assignment.

### Completed owner work and current CI

B2 is complete and adopted. Selected candidate remains 2 decoded commands / 40 moves / factory L20; saved L0 remains supported. The four former test/tool conflicts have been resolved while preserving both EEPROM replays, both supported Flow layouts and exact CU057/planner source pins. [2e4c6417](https://github.com/Nibbels/Repetier-Firmware/commit/2e4c641782d711b914c9d39f40cd0cdeed4b55af) now carries an established supply shortage into the last eight free slots with at most +1/8 allowance, rejecting fresh/incomplete high-fill windows and releasing the estimate when supply meets the actual ceiling. Foreground-only correction; it does not change ISR execution or Advance strength. New boundary tests cover capacities 24/32/40/48.

The earlier 3607421a test-phase gap is **resolved in source** by [cc61a6c3](https://github.com/Nibbels/Repetier-Firmware/commit/cc61a6c36cde17a1808ad4dc1f6af8f1500b705c): six image consumers and their timer helper now live under tools/task0044; the unchanged Canonical host discovery includes the new 42+126 refill matrices. Native runs all eleven required linked cases after four builds/CMake and before the unchanged exact pair. The dispatcher checks exact HEAD/profile/four-board identity; consumers check ELF/HEX hashes. No no-argument pass, blanket exclusion or weakened gate.

The first [Canonical #2834](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49004375395), tested merge `94c1e8059065934ee97a5f94eec175af01a64e63`, failed two existing host fixtures. Its actual original artifact 16630131814 (37274780 B, SHA-256 `4738159fe40e61bd5964db8c48728a04fd90b24f922bf4a8b33e5392d07bbd0c`) was authenticated and both logs read: host-messages expected PrintlineCache=24 while firmware correctly reported 40; the DRV8711 pause overlay omitted task0044-stream.inc. Head 0299 repairs exactly these bindings, retaining full transcript comparison and both motor variants. No production fix or skipped case is implied.

All eleven new linked cases **actually passed** in [Native #1270](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49004375498), job150728353716, in about 247 seconds. Its later pair correctly rejected the failed Canonical summary; this first wave is not accepted. Replacement [Canonical #2835](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49006052208) and [Native #1271](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49006052207) remain in progress at the snapshot; [Supplemental #1791](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49006052223) is green. Refresh exact head, tested merge, completed runs and actual originals before integration; source repair or eleven successful component probes cannot replace full qualification.

### Measured components and open quality disposition

The [owner's local 32-slot comparison](https://github.com/Nibbels/Repetier-Firmware/blob/0299d786531ccca224ce1de7034e20b68ef7c2d4/docs/task0044-reservations.md) reports mixed E reversals 25 to 7, nominal variation 758.10 to 256.14 mm/s and unchanged 9935 X / 668 net E. Raw small STEP extrema still increase; their count alone is not physical smoothness. These are owner-local observations, not newly executed 0032 measurements or a complete UART/DMS workload.

The new [independent path-envelope comparison](https://github.com/Nibbels/Repetier-Firmware/blob/0299d786531ccca224ce1de7034e20b68ef7c2d4/docs/task0044-reference.md) makes another boundary explicit: shallow primary-axis changes terminate extended lookahead. The reported single-swap rate is about 12.96 versus the ideal host model's 52.95 mm/s; alternating shallow chords take 181.793 versus 88.237 ms. No external firmware or physical quality was executed by that comparison. Assessment and disposition stay with 0044; reference/quality closure is still open.

The linked HeatWait witness enters the real foreground owner between IRQs during an ordinary reserved successor and both halves of a shared slot, with nonzero lead. It observes actual X/E STEP edges and transient queue/E/timer rearming, revokes stale DMS observation authority, rejects a parked G1 and continues for 10 ms. Its three cuts ran in the eleven-case Native stage. It starts after failed wait detection; heater detection, host delivery and real DMS sampling remain outside this component. Preserve Main's wait-to-owner/host-cancellation/terminal regressions and the eventual combined E/DMS/stack/service proof.

### Separate UI input and actual resource boundary

[Current local resources](https://github.com/Nibbels/Repetier-Firmware/blob/0299d786531ccca224ce1de7034e20b68ef7c2d4/docs/task0044-reservations.md), after both required margins:

| Local selected composition | RF2000 | RF2000v2 |
|---|---:|---:|
| PR265 production without UI patches | 6 B | 46 B |
| Separate composition with both UI patches | 780 B | 820 B |

The second row belongs to production tree `26a56d1183e35a8b5d71b63f227db39b6b36fd1b`; the UI patches are absent from PR265. The older 832/872 B belongs to the preceding B2 selection. Never add separate patch savings as an accepted combined-image result.

0032 recovered the original Worker A package and authenticated `01-02-ui.patch`, SHA-256 `440bea7db6991310d2952e78b4a41e0a15e232d496bed91f13219084db5408bc`. It contains the two production edits (shared cold setting arithmetic and formatting) plus the maintained formatter test extension. Read-only private-index applicability passes on Main1ed, Main7da and PR265a82; all three input blobs are identical. Source review preserves all 25 integer/10 real manual call sites, arithmetic guards, formatting fields/widths, constant-axis locked getters, 16x4/20x4 and one-/two-tool coverage. No source blocker found. No patch was applied here and no fresh UI build is claimed; current linked mask/stack/call costs and the selected combined images must still qualify. The separate M360 probe is excluded.

Remaining integration gates are the fresh exact candidate wave, explicit selected path-quality disposition, selected UI composition and actual four-image Flash/SRAM/recovery/layout/activation/E/DMS/stack/timing checks. Then final joint0032/0039,0038,0036 and independent audit in the approved order. No hardware run or release conclusion follows.

## Selected current reference and retention

The actual Canonical Main 1ed original is retained as the exact 2-command / 24-move control after M3904 retirement for the pending 0044 and joint linked comparisons. This avoids inferring the new planner cost by subtracting an obsolete report implementation. Source repository Nibbels/Repetier-Firmware, run 49002538995, artifact 16630312825, tested/source 1ed95699, 84415059 bytes, SHA-256 `40fc9babfe16a95c6252b7f9cc1ef7567f4eca78ed2fea474b2cb9642eae071c`. Durable file:

`Repetier-Firmware-Archive/new-evidence/Task0032/main-2833-1ed95699-artifact-16630312825.zip`

[Transfer #47 / 49006675717](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49006675717), exact request commit `f4899719804ce7318b8967c14e868f06a64d15e6`, push/Attempt1 SUCCESS. The actual receipt artifact 16630302534 (739 bytes, SHA-256 `41e753c6d182a64390c80fd0a715426505a1ba021e99991de191400759ae4f36`) was independently downloaded, CRC/member identity checked, and required the exact request/path/source ID, create-only PUT201, status/write_readback PASS, and equal upload/readback/original bytes and digest.

The already retained 950 and older worker references are reused. No duplicate PR264 pair, Native1ed or Supplemental raw archive is selected without another identified byte-level dependency. Compact exact identities and acceptance remain above; no generated payload enters Git.
