# CU-022 — linked reference and actual-source CU-037 preflight (2026-12-08)

Preparation only. No firmware source change in Git, no new CI, no candidate AVR image or release claim. Reuse an existing canonical artifact rather than launching a baseline build.

## Exact canonical input and independent linked inspection

- Tested integration SHA [98c703abef532b3957deaf9ccadba04dffd9ee06](https://github.com/Nibbels/Repetier-Firmware/commit/98c703abef532b3957deaf9ccadba04dffd9ee06). Exact push [Canonical #2585](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48007805547), [Native #1021](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48007805681), [Supplemental #1541](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48007805674), [0032 acceptance](https://github.com/Nibbels/Repetier-Firmware/pull/235#issuecomment-7510065119).
- Downloaded original canonical ZIP artifact 16145398506 (64135402 B; GitHub digest and local SHA256 `fab484ea34956fbd0995a5814e4a6451df0ad383dfaefa1fa9dd05452e9352ad`). All 1722 members CRC verified, no duplicate names; summary.sha and a73-linked.merge exact, both failure lists empty, exact four-board set. A73 report is diagnostic (`releaseProof=false`), not final Task0036 or physical proof.
- [Comparison tool c93a9e69](https://github.com/Nibbels/Repetier-Firmware/blob/c93a9e69222e83bf20f92c3281b1b9d66ec59dba/tools/cu022-autotune-evidence.py) verified stored ELF and disassembly SHA256 against original summary and A73 per-image hashes. Read actual ELF symbol and section tables with readelf, decode the 48-byte PROGMEM rules directly from ELF .text, inventory direct linked Prepared entry sites and recognized entry prologue. Local tool SHA256 `7619c506f89e27ca052a36b78ec4b8f1539dd211dd3424f51fb049bbf3622052`, Git blob `a6afcf63a3a20943376c91edc3aec6ccc3f9bcff`; connector-fetched blob matches. Full report reproducible with the pinned artifact and tool. Self-comparison of original ZIP with itself: 56/56 numeric deltas zero, JSON SHA256 `786a924a43b6152fdeb650cac271db5d4b0869d24b8cc2deed6a5b592a4948e9` (37273 B). Four negative controls rejected: wrong external ZIP digest, wrong tested SHA, one flipped rule byte, omitted sole Prepared direct entry instruction. The last two test the parser independently of the archive hash binding. No candidate-image deltas claimed.

| Board | Flash B | Global SRAM B | Prepared linked B | finishAction linked B | Prepared entry stack B | Direct CALL site -> Prepared start |
|---|---:|---:|---:|---:|---:|---|
| RF1000 | 219390 | 4274 | 9318 | 624 | 281 | 0x339d0 -> 0x31324 |
| RF2000 | 226430 | 4384 | 9298 | 624 | 281 | 0x34f84 -> 0x328ec |
| RF2000v2 | 226420 | 4404 | 9298 | 624 | 281 | 0x34f7e -> 0x328e6 |
| RF2000-X44 | 221994 | 4279 | 9312 | 624 | 281 | 0x34512 -> 0x31e6c |

All four: one Prepared FUNC symbol (.constprop), direct entry from UIDisplay::finishAction only; no separate linked autotunePID wrapper FUNC symbol (inlined admission already visible in finishAction). Prepared entry is 18 register pushes + 260 B local frame + 3 B return PC = 281 B; verified actual AVR prologue and agrees with A73 foreground witness at its relevant call site on each image. Entry frame is not a new whole-function peak or global stack bound. 13 B named static autotune symbols; actual rules reside in .text, 48 B. All twelve linked binary32 values exact independent literals `3ee66666 3fcccccd 3da3d70a 3ee8ba2e 400ccccd 3e228a28 3f266666 3fcccccd 3e23d70a 3ee66666 40400000 3da3d70a`; rule bytes SHA256 `036c205408e5ae3794adc3e4ec65e755c2db478262c1fe458b60ef920fb4a2f3` on all boards. Allocated .text+.data contains one saved-success literal, zero report-only-success literals on every image. This is actual linked corroboration of LTO specialization in the shipping menu path, not a proof of every branch being dead nor permission to remove the source report-only path. No speculative Flash/SRAM/timing gain for removing the source ID/Store argument: select the simpler proven interface, not a claimed size optimization.

| Board | ELF SHA256 |
|---|---|
| RF1000 | a65d6323b824c1d439042332c564dd1725b6eac49b903bb196d7342fd892e5fe |
| RF2000 | af353a235b992e05c793a8f5884b6219ed56f90811a7f605a86f0475d9a3d0f7 |
| RF2000v2 | 4682a52c837fdc74037efc172a851d11ba86ac8dca29f6b9042dfb03be237c3a |
| RF2000-X44 | 4eecea715290d434fa9b00477adbe8e0e59eb277e402161237f859bfbc0c2db3 |

Existing A73 diagnostic baseline in board order above: foreground diagnostic 1613/1503/1503/1612 B; conditional free 2171/2168/2148/2164 B; conditional lease-response 22865/23722/23722/23109 CPU cycles (same original semantic premises, NOT physical/global WCET). Renewal Timer3 230/245/245/230, Timer5 80 each, leaf 135/150/150/135, guard 1024 cycles. Recovery padding 256 B each per summary. No new acceptance threshold inferred. Comparison tool outputs both exact-image inventories and numeric deltas; compare on the corresponding qualified baseline with actual build/test mode/source diff checked, inspect changed direct callers and unknown entry prologues explicitly, do not misattribute Mesh/0032/other CUs' deltas. Existing complete canonical/native/CMake/pair/supplemental/IRQ/stack/recovery gates remain mandatory. No new automatic CI invocation of this inspection utility.

## Execute the existing CU-037 replay on full verified sources

From the same canonical ZIP, locally materialized RF1000/build/sketch sources, removed exactly the generated leading `#line 1 "..."` directive. All 188 versioned .h/.cpp/.c/.hpp files match the Git tree blob identities of 98c703ab as verified over the sorted path+Git-blob-SHA manifest (12379 ASCII B, FNV64 `9c7d6e0ca2c6d88d`; local manifest SHA256 `526ad0e6358b314e901444812ab24ea338e7f2114d8bc5d01e50238f080e98d7`). Generated Repetier.ino.cpp excluded from that identity proof. Not a complete repository checkout, but complete versioned C/C++ sketch inputs for the host source-extraction replay. No production modification in Git.

Reconstructed local full candidate on a separate copy using the six production hunks of [ff340351 Preview](https://github.com/Nibbels/Repetier-Firmware/blob/ff340351e4bfb8a8656eade1537638c26d193256/coordination/cleanup/CU-022-preview.patch). Exact old Git blobs checked; full new bytes independently matched the pinned GitHub source plus preview contexts by byte length/FNV64, not just partial snippets:

| File | Old Git blob | Preview Git blob | Preview length/FNV64 |
|---|---|---|---|
| Extruder.h | 99964105da71738345471e34d2c5e42058ad0b3b | b55436f36bf001f6467b17c352fa4518d955650e | 17099/0843db15b43ff727 |
| TemperatureControl.cpp | 01476d98f79382dccb63bb2a84c343723536193c | f874bac03615fde5ac2d014e5b9d23dacfbed459 | 46167/3d51b3edf00ddf3f |
| UiSettings.cpp | 1f3beaca65524783ee60d52b803663df8a956764 | c7fff80012b051f7c706c9a508b27640023e61a8 | 32647/36595f01feb417ca |

Re-ran exact [20169e88 CU-022 Contract](https://github.com/Nibbels/Repetier-Firmware/blob/20169e883e923cc6f39f72c063669f9316a066d2/tests/cu022-autotune-contract.py) (local Git blob c05525ad457479f647d32fef472f5157b27d3576) on these full-source copies: four local C++11/UBSan runs PASS (reference 1/2 tools 6910/9853 Admission cases, preview 6400/9088, 16777216 profile/channel and 131072 menu cases per run; 508/762 invalid-style cases in preview). Actual-source fragment harness, not full thermal loop.

Retrieved and reconstructed exact existing `tests/cu037-bed-temperature-domain.py` from Git: old local Git blob `6dd9d0e8718387c4b19d75029426a45c9684477a` confirmed against exact base; SHA256 `7c35e35428cd395a780c87b207a7afbcaf96c49482b56deca3683e26296a4203`. Applied only the three CU-037 migration hunks from preview. New local blob `21a2191aaf52d817bae2a56db2571957688d3a82`, 15186 B/FNV64 `424147603055304e` matches exact GitHub-preview reconstruction, SHA256 `c4385e940be55bb0eccc1104bf0ea6ef00f5cf2193d21a45c176a66110d4d2fc`.

**All four actual-source CU-037 C++11/UBSan runs passed** (reference/preview each one and two hotends). Exact output counts per run unchanged, matching qualified canonical host log:

- 65536 commissioned-limit transitions, 540160 target and 540160 tune cases, 67837 panel cases, 98304 stored-domain cases.
- Historical lower-cap difference witnesses target/tune/UI/stored remain 14760/3662/13905/60.
- Both replay variants reported no retired production cap references. Local inventory 189 instead of canonical 644 source/tool/test text files: full C/C++ sketch plus generated .ino.cpp, not the complete tests/tools tree. Do not claim a fresh whole-repository audit from this local run.
- Existing CU-037 regression assertions untouched; old numeric controller argument in the extraction replaced by derived field inside the actual Prepared body. No algorithm/limit/EEPROM changes. Full temperature-control-replay including actual relay/EEPROM/lease/watchdog and candidate AVR qualification still open after explicit Hunk release; no claim that these are passed on preview.

## Current integration notes for 0032

Preview's all 16 complete old contexts additionally matched the updated Mesh #176 head `46625c7c4d66c1960efdc03b91c6b07d1bdc2927` uniquely (no application, no claim of merged qualification); preserve its UiSettings offset and ui-workflows changes. CU-051 detached `10d0706a` ownership/Script/Completion constraints from prior checkpoint remain; do not revert those guards or copy the preview over another worker. CU-036's planned PID return-page index replacement is adjacent context (`menuPos[0] = 3`) of the CU-022 PID call hunk; CU-022 does not change that assignment. If CU-036 lands first, adapt the patch context and independent menu oracle to the same temperature-page identity rather than undoing CU-036. No new work in CU-028/036/051/056/057. Explicit 0032 production and shared-fixture Hunk release still required.
