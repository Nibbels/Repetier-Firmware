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

## Incoming Task0044 state — refreshed at 17:22 UTC

Latest inspected head is [3607421a](https://github.com/Nibbels/Repetier-Firmware/commit/3607421a749d1f18471d694dd61636c3f0544f2e). It includes Main 9336c501 at 27c172ed and the new M3904 Main 1ed95699 at e7022bd1. Both upstream merges preserve the selected eight planner production files; the production tree remains `707bc1957b18e090e0448b1386553ee295f4a954`, exactly matching the documented no-UI composition. The former four test/tool conflicts are resolved with both EEPROM replays, both supported Flow layouts and exact CU057/planner source pins retained. This is separate task development; Main remains serialized under 0032/0039.

B2 is complete: replay a75ca611 precedes selected mixed-supply change 1c82cd33 and documentation 0a930baa. The 2-command / 40-move / L20 candidate's local RF2000/v2 reserves are 58/98 bytes without the two UI patches and 832/872 bytes with both. All include M3904 retirement. Older 822/862 and 852/892 figures refer to earlier compositions. These are local builds, not a hosted joint qualification.

The [new linked component witnesses](https://github.com/Nibbels/Repetier-Firmware/blob/3607421a749d1f18471d694dd61636c3f0544f2e/docs/task0044-reservations.md) replace the earlier missing-HeatWait-witness statement. Commit 255f0713 enters the actual linked foreground HeatWait fault owner during an ordinary reserved successor, the first half of a shared slot and the second half. It requires real lead, observes X/E STEP edges and transient queue/E/timer rearming, injects stale prepared DMS authority and verifies its revocation. A parked decoded G1 and 10 ms further simulated timer time must not restart output. The owner reports three passing cuts on the local RF1000 images with and without UI patches. The fixture begins after a failed wait and excludes heater/host-wire/DMS sampling; it is a component proof awaiting the selected common-image acceptance, not a general abort deadline or another production abort policy.

Commit c0bbb9de attributes many additional small STEP extrema to Timer1 entry differences; the large speed excursions remain associated with the 32-slot release of supply pacing. The current 0044 task explicitly owns fixing that release while preserving steady-supply behavior, then rechecking straight/mixed linked paths, timing, Flash and terminal cuts. Do not duplicate its planner design work or call that trade-off closed. Shared E/DMS service, stack, reference comparison and complete exact qualification remain open before Task0038.

## Incoming CI admission gap — inspected 3607421a

The existing canonical `tools/task0003-baseline.py` calls every `tests/*.py` with no arguments during the host phase, before it builds AVR images. The baseline and all workflows are byte-identical between Main 1ed95699 and inspected 0044 head 3607421a. This source-defined dispatch does not yet accommodate the following new linked entry points, each of which requires `--artifacts`:

- `tests/task0044-admission.py`
- `tests/task0044-advance-attribution.py`
- `tests/task0044-heatwait.py`
- `tests/task0044-linked.py`
- `tests/task0044-step-variation.py`
- `tests/task0044-timed-admission.py`

The shared `tests/task0044_admission_timer.py` also imports three modules from `tools/task0032` before setting its own extra path; it is a library loaded through initialized callers, not an independent zero-argument host test. Its direct host-glob execution has an unresolved import path. The four ordinary host entry points `task0044-advance.py`, `task0044-chords.py`, `task0044-depth.py` and `task0044-grid.py` remain proper zero-argument tests. The 126-case `research/task0044-lookahead/mixed_refill.py` regression is outside that glob and currently has no explicit CI caller.

Before a common candidate is called qualification-ready, classify library, host and linked entry points explicitly and execute the selected linked tests against the newly built, exact-source images after the AVR phase. Preserve the existing automatic host inventory, all behavioral assertions and meaningful negative controls; no blanket skip or no-argument success may substitute for those executions. Retain the mixed-supply regression as an actual maintained gate. The source inspection establishes an incoming test-wiring defect; it is not a failure of the currently running Main 1ed95699 wave, which does not include 0044. Refresh the branch before editing because its owner is active.

Planner design stays with 0044; 0032 owns serialized Main integration and shared acceptance. Final joint 0032/0039 qualification precedes 0038, mandatory 0036 and independent audit. Hardware acceptance remains separately authorized.

## Retention disposition

The already retained Canonical 9503685f reference remains the pre-planner control. Do not duplicate every PR ZIP. Select a new Main original only if a concrete pending planner/linked comparison requires its exact bytes; record the actual transfer/readback when selected. The candidate's exact identities and compact acceptance remain above. No generated payload enters Git.
