# Task0032 — Task0044 development integration, 12 December 2026

## Current state

The owner forwarded Task0044's completed handoff and authorized continuation in 0032. [PR #265](https://github.com/Nibbels/Repetier-Firmware/pull/265) is now merged/closed on Main `64c42da17c0ee4893487846a4f9d5a4b33d03969`. This is a **development integration with exact Main qualification pending**, not the final joint motion/thermal acceptance. No hardware run or release authorization. No additional Worker A/B or Task0043/0044 owner work is requested; 0032/0039 now owns the common integration and remaining path-quality disposition. The old 2/24 accepted reference remains `1ed9569943d63e1a2487bc4e4202c1c1925b1db5`.

The selected PR head is `bcda509fb1a0c2bea6519609fa77994c6673d065`. Exact tested merge `60292491d83c243159b6455267f09cd6c3eaddea` has parents e2a1b75b and bcda509f. Its production tree `2c8d81ba85ad017dccd5681a2e47e45c3c6e51f6` is unchanged by the integration. A complete recursive file/mode/blob union check constructed tree `b5d56a6abd9e7ce7426007d49c6dcd42a598c5b7`: 111 changes versus the incoming Main1290586f, exactly six additional thermal-measurement/evidence paths versus the qualified tested merge, zero overlapping changes. Both parent histories and all six new evidence files remain. The guarded fast-forward update preserved the Main parent; PR265 was verified merged, not merely closed.

## Incoming exact PR qualification and independent archive audit

| Run | Result |
|---|---|
| [Canonical #2840](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49022448425) | SUCCESS, complete job150787070616, actual linked motion/transport included |
| [Native #1276](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49022448471) | SUCCESS, job150787070783, all native/CMake/linked 0044 checks and pair |
| [Supplemental #1796](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49022448359) | SUCCESS, two executed jobs150787070403/150787070928, 28 skips are not passes |

| Original final archive | Artifact ID | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical | 16639317011 | 83352547 | `9639662997fe1540c745f12c4ff2c4c1fc6c673128d50e056067e50e223796b0` |
| Native | 16639715820 | 30837677 | `6f6fa512aff2be2f288cf49db9c3fd8d7ee27981ef88984ac137c45f84941ee0` |

Both actual downloaded ZIPs matched size and SHA-256, CRC of every member, and had no duplicate member names. Both summaries bind 60292491 and report no failures. Independently reconstructed the entire Git Repetier subtree on each board from 199 actual Arduino-staged sources: strictly checked first #line naming, removed Arduino's generated include and one appended newline for the .ino wrapper, combined with four exact non-staged Git entries, recomputed all Git blob and tree hashes. All four reconstructed tree hashes are 2c8d81ba (796 staged source checks). Independently checked all 40 actual image/ELF/map SHA-256s, both 256-B recovery margins, four CMake report image/ELF hashes against Native and 13 actual linked logs binding exact tested SHA and native ELF digest. The archived pair report binds 60292491, actual Canonical archive digest, four resolved pairs and six negative controls; it refers to the earlier internal Native package before the final archive. The worker's final-original rerun is recorded in PR265; 0032 did not independently rerun the pair executable in this checkpoint. The three HeatWait cuts after detected failure are present in the exact Native log (phase0/32/96, queue depths13/6/6). This does not constitute a physical heater failure or full UART/DMS service proof.

| Board | Flash (B) | Global SRAM (B) | Extra Flash after both recovery margins (B) | Conditional SRAM remainder reported by 0044 (B) |
|---|---:|---:|---:|---:|
| RF1000 | 246312 | 5457 | 7384 | 886 |
| RF2000 | 253646 | 5600 | 50 | 767 |
| RF2000v2 | 253606 | 5620 | 90 | 747 |
| RF2000-X44 | 248810 | 5466 | 4886 | 869 |

First three numerical columns checked from both original final archive summaries. Conditional remainder is the worker's bounded A73 result, not a global stack guarantee. Static SRAM grows by 1051 B versus 2/24, mostly 16 additional 65-B slots. Neither 50/90 B remaining Flash nor the current timing diagnosis authorizes additional features without fresh resource/qualification evidence.

The selected 2/40 queue, L20 default, multi-segment reservation rules and improved Advance rounding are preserved. [Path and E evidence](../../docs/task0044-reservations.md#qualifizierter-pr-kandidat), [independent path reference](../../docs/task0044-reference.md), [final PR handoff](https://github.com/Nibbels/Repetier-Firmware/pull/265). RF1000 mixed short-segment nominal rate span 4.40–54.88 → 11.73–19.49 mm/s in the specified limited test; L30/L40 diagonal reverse pulses 513→7 / 423→10 with correct net E. Do not equate this with a general physical print-quality improvement. Shallow primary-axis swaps and diagonal speed ripple remain open; the rejected diagonal projection must not be reintroduced based only on aligned paths.

## Exact Main qualification started

| Run | State when checkpoint recorded |
|---|---|
| [Canonical #2842](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785714) | in progress |
| [Native #1278](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785691) | in progress |
| [Supplemental #1798](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785722) | SUCCESS |

All bind exact Main64c42da1. The preceding Main1290586f evidence-only wave #2841/#1277/#1797 is not automatically cancelled (SHA-specific push concurrency); #1797 succeeded, the other two were still running at the check. No CI result is inferred from elapsed time. The 0032 accepted exact development reference remains 1ed95699 until the relevant new waves are fully accepted. Markdown-only successor records do not claim new exact builds.

## Separate UI composition

The already merged Task0044 branch is reused under 0032 ownership for [Draft PR #266](https://github.com/Nibbels/Repetier-Firmware/pull/266). No new branch or worker. Recovered original Worker A library package Task0044-Worker-A.zip; authenticated 01-02-ui.patch SHA-256 `440bea7db6991310d2952e78b4a41e0a15e232d496bed91f13219084db5408bc`; exactly re-applied all old-side hunks, checked all three postimage Git blob prefixes and full resulting Repetier subtree. Two small commits:

- `48d2f694b0fa2e4bd9a024e88d4734361b743377`: share cold setting increment arithmetic (original detached 3895962b).
- `e580a1f8af469cb635e65391b7626175a8f7f12c`: share LCD conversions and retain expanded formatter fixture (original detached 59ff7e04 / d542f9b6).

Full postimage blobs: UiSettingIncrement.h 23f46ca6c2da03a9810cbdbc42b4ade94f15e8fe, UiFormatting.cpp e8d8f2b11d1780ed40c2667ead6dcbda63e64c76, tests/ui-formatter-fields.py 279f11cdc94e597c367aac61feaf1cb3446a8876. Resulting Repetier tree `eb7a3d47370931a9e9ffc13a4f0f727d5b486509` is **identical** to 0044's locally built two-UI-patch composition. Exactly two production files and one extended test change; M360 probe excluded. Local expected remaining Flash RF2000/v2 824/864 B is not an accepted new image measurement.

Initial PR266 tested merge ab77093f31a032b7bbc7819ddf53c77b18a0158e; [Canonical #2843](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005253) and [Native #1279](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005258) in progress, [Supplemental #1799](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005296) SUCCESS at checkpoint. Recheck exact current head/base/tested merge and complete all gates before merging. Main64c and the UI candidate remain distinct; no UI production changes merged yet.

## G1 observer source review — takeover, 12 December 2026

Source review at `eaf0ebb3a2a445822c2c000f70eb012a206cc496` while the four Canonical/Native jobs above are still running. No new linked execution or production change in this checkpoint.

- Preserve the existing two decoded count-3 guards and exact three-byte pair endpoint transaction in [g1_queue_witness.py](../../tools/task0032/g1_queue_witness.py). Its current `_old_tail_store` accepts only the previous published tail during the pair call. Do not widen this generic write permission.
- [MoveQueue::extendLookahead](../../Repetier/MoveQueue.cpp) is a distinct post-publication (or post-repeat) backward pass. Its first edge updates successor gain, exit energy and the grid flag; subsequent edges update exit energy and the grid flag only. Bind to the actual linked call/PC, one coherent masked transaction per edge, occupancy at least 4+depth, exact current generation, and the active/reserved prefix exclusion. Reuse the independent all-downstream minimum from [GridWrites](../../tools/task0044/task0044-timed-admission.py), not stored grid energies as the oracle. The previous RF1000 G1-6 counterexample and nine negative store controls remain the first target; add multi-edge, wrap, stale-generation and complete-transaction checks.
- [MoveQueue::storeRepeat](../../Repetier/MoveQueue.cpp) is a third transaction, with a final count-3 guard, an open outer endpoint and FLAG_REPEAT. The current G1 witness assumes a count increment, one generation per physical slot, one activation/retirement and one total step budget. Distinguish logical command identity from physical slot incarnation and first/second repetition; count and write index do not advance for a successful repeat. Verify exact eligibility, protected slots, count, actual consumption and both logical step/E balances. No relaxation to arbitrary shared-slot mutations.
- The current snapshot treats bytes 40..47 (the lookahead float/grid overlay) as immutable and the energy consumer [g1_energy_witness.py](../../tools/task0032/g1_energy_witness.py) equates exit energy to the squared pair endpoint. Keep geometry, gain and untouched bytes immutable, but model the grid-tagged overlay separately. Prove the executed grid energy and quantized period against independent bounds, including the existing mixed XE and heterogeneous 448-step reference; do not relabel old captures.

Implementation order: separate passive transaction accounting, shared-slot logical ownership, then independent executed-energy consumer and actual-image reruns. This is a source-backed design checkpoint, not a new qualified test. No test assertions have been removed or changed.

### Detached implementation checkpoint

Two small source commits are saved, not merged and not yet qualified by hosted CI. Base is Main `2eb00c0d8be2657209b3f360f1535267970c0e17`; no new worker/branch, no production or active CI-input change.

- [6e1d0541](https://github.com/Nibbels/Repetier-Firmware/commit/6e1d05418f31c3638a058b45bec8449fac345936): extract the existing independent all-downstream byte oracle into `tools/task0032/grid_publication.py`, use it in 0044 rather than maintaining a second implementation, and bind optional live-slot identities within and between edges.
- [58f69cf6](https://github.com/Nibbels/Repetier-Firmware/commit/58f69cf6b0bb8945d7593d8b3f57b2f90bf39282): adapt the actual joint G1 post-store hook to an exact read-only pre-store view, bind ordinary backward publications to the linked `extendLookahead` call/PC, protected ring and generation, byte values and continuous I-clear interval. Record a separate grid transaction ledger. Pair guards remain unchanged. The G1 observer still deliberately fails closed on a successful repeat; no shared-slot execution or grid-energy consumer qualification yet.

Local Python host fixture passes all four positive cases and 18 negative controls, including the original G1-6/nine failures, multi-edge wrap, repeated-tail gain, retirement between edges, stale/reused/duplicate generations, partial stores, post-store reconstruction and interrupted mask without an actual IRQ. All three locally executed source files match the remote Git blob identities at 58f: grid_publication.py `2c5d7faad3ed48144122f97b406c787c62e50222`, test `dba632741e4520cb2b8cef3d20e56b4cc36e2e4e`, layout `60c7b80fdd8e1ef3aa8f26268bd8b5f8d5f36d62`. This is a byte-oracle/adapter unit test, not a linked G1 replay. The full linked observer integration and independent consumers have not been executed; the old heterogeneous producer-source set/period assertions must be explicitly updated before accepting new captures. Do not merge this intermediate as a completed witness.

Resume from detached58f: implement separately guarded repeat transactions and two logical generations per physical slot (including first/second activation and retirement/step and E accounting), finish grid-energy and provenance consumers, then rerun the documented failing preimage and full mixed XE/heterogeneous witnesses on exact images. Existing Main64c and PR266 exact CI are still in progress at this checkpoint, both Canonical waves reached linked production motion/transport replays, both Native waves reached the exact canonical/native comparison. Do not restart them or trigger another integration wave solely for this unfinished test change.

## Next bounded work

1. Finish actual original/archive and final-pair acceptance of exact Main64c. Review any failure before further functional Main integration. Qualify PR266 and then its actual Main composition, preserving recovery margins, exact UI fields, stack and IRQ bounds. No speculative removal of warnings/features to recover Flash.
2. Extend the existing G1 linked observer without weakening the two pre-publication pair guards. The documented `x-quarter-96` counterexample at G1 6 (slot3 generation2 after publication to slot4, active0/reserved1) is a new legal backward-lookahead transaction, not arbitrary writable tail. Reuse 0044's independent byte/energy reconstruction and protected-slot checks; bind every write to live generation/ring wrap, publication phase, occupancy and geometry; reject active/reserved/reused slots, stale generations, partial publication, excess energy and unrecognized stores. Preserve shared-slot repetition ownership and existing independent mixed XE/heterogeneous tests. No blanket relaxation of old G1 checker; re-run actual baseline failing case and negative controls on exact images.
3. Joint E/DMS executed-activation, actual E advance/mesh debt/arrival/service, UART underflow/overcredit, heater/service progress, workload, IRQ/CPU response, stack, timing, numeric domain and path quality closure on final selected composition; 0038 compiler comparison, mandatory0036, independent final audit. Mechanical testing remains separately authorized.
4. CU057 research is [archived physical evidence](../../docs/thermal-evidence/2026-12-12-aqua-vulcano/README.md), no firmware change. Keep existing conservative protection numbers as comparison baseline; qualify the narrow 19/20-C phase admission correction on the selected combination after resource impact is known. Do not import more complex PID model or new blanket wait deadline. Preserve latched abort, host notifications, leases, actual heater cut obligations and CU062 contract. No physical Part-Fan load case, v2 bed measurement or weaker-cartridge verification claimed.

No original CI ZIP, generated artifact or source snapshot is added to Git by this record. The selected pre-planner archive remains retained through the previous external reference. Decide new archive retention after exact combined Main acceptance per existing policy.
