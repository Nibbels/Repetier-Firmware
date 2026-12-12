# Task0032 — M3904 retirement integration

## Current checkpoint — 12 December 2026

The final PR #264 candidate is independently accepted. This ordinary two-parent integration takes head `8af539a1d55981679b23f716200e94f68a56a31e` into Main `9336c501483ef8df0f20262f273c358f27703a8a`. The new exact Main push still requires all three workflows and original-archive/source/final-pair acceptance. Until that finishes, the last fully qualified Main firmware remains [9503685f](Task0043-closeout-integration.md); 9336c501 is its proven input-equivalent documentation successor. No candidate report is relabelled as a new Main run.

## Selected scope and preserved history

- [Removal 8319c42c](https://github.com/Nibbels/Repetier-Firmware/commit/8319c42cf54256410dc09adc7f3a5d2d8350d894) remains one commit, followed immediately by [documentation 8af539a1](https://github.com/Nibbels/Repetier-Firmware/commit/8af539a1d55981679b23f716200e94f68a56a31e). The latter changes six Markdown files after omitting the optional overlapping index edit. There is no squash or restoration of retired code.
- The nine production and seven test changes remove the complete M3904 grid dump and exclusive report helpers/text. Correctly framed requests follow ordinary unknown-M handling with the regular ACK, without mesh access, motion wait or inactivity renewal. ASCII and Binary V2 tests retain framing/admission rules and the following M112 emergency behind a full queue.
- M3009/M3902 validation, mesh persistence, scans, geometric compensation, standard SenseOffset, Digit Flow and pressure protection remain. The six CU057 production files are byte-identical to accepted Main 9503685f. GCodeInput changes only its retired M3904-specific validation. Both existing host cancellation messages and the boot-latched motion/heating lock remain; no reset/power-loss print recovery is added.
- The actual mesh-service terminal test now uses the retained reload path. Existing storage/field-validation assertions are preserved. No planner, UI patch, M360 change, workflow or build method is included.

The [retirement and restoration record](../../docs/z-offset/m3904-retirement.md) describes the former wire format and exact source. The optional LCD tilt display remains deferred.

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

## Incoming Task0044 state

B2 is complete: replay a75ca611 precedes the selected mixed-supply change [1c82cd33](https://github.com/Nibbels/Repetier-Firmware/commit/1c82cd330a14cc721a2c1ed2e9fe4b280a35be4f), followed by documentation 0a930baa. The owner has since merged accepted Main 9336c501 into the task branch at `27c172ed51cadb55588386fe504c3a831613d0cd`. This is separate task development, not a second Main integration stream. The former four test/tool conflicts are resolved in 27c172ed with both EEPROM replays, both supported Flow layouts and exact CU057/planner source pins retained. Its eight selected planner production files are unchanged from 0a930baa. A fresh merge-tree with PR264 is conflict-free and reproduces the reported no-UI production tree `707bc1957b18e090e0448b1386553ee295f4a954`; this source check is not a new build or joint acceptance.

The 2-command / 40-move / L20 candidate's local combined RF2000/v2 reserves are 58/98 bytes without the two UI patches and 832/872 bytes with both. All include the M3904 retirement. The older 822/862 and 852/892 figures describe earlier compositions; they do not conflict. The measured mixed reversal count fell from 118 to 25, while raw STEP turns and some peak excursions increased. Assess actual refill, STEP/E timing and DMS service on the selected common composition before closing that trade-off.

Preserve both EEPROM tests, both supported DMS layouts in tools, source-derived pins and all real terminal oracles when reconciling Main and the planner. The joint actual HeatWait repeat/reserved-next boundary must prevent a second copy, successor activation, residual E tail and stale DMS regrant after a cut. No second abort policy is implied. Planner design stays with 0044; 0032 serializes integration and shared qualification. Final joint 0032/0039 qualification precedes 0038, mandatory 0036 and independent audit. Hardware acceptance remains separately authorized.

## Retention disposition

The already retained Canonical 9503685f reference remains the pre-planner control. Do not duplicate every PR ZIP. Select a new Main original only if a concrete pending planner/linked comparison requires its exact bytes; record the actual transfer/readback when selected. The candidate's exact identities and compact acceptance remain above. No generated payload enters Git.
