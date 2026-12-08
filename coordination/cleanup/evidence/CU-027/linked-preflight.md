# CU-027 Native-linked preflight and current qualification fault

## Exact identities and independently read archive bytes

Comparison is the last fully push-qualified Main f8c3d98183cc5b30d313f427f906509e84c6bc05, Native #1074, vs the **superseded first** candidate dbca438dca563f8be63deb35855307c4080752eb, testmerge 7e087aae376e37b3dff4844caafda3b6ff5a0de5, Native #1082. Downloaded these original ZIPs, recomputed SHA256 and all CRCs:
- 16204861478: 22e0cc89777a7d7a82eee1a54c5fba091a652f6a146e7e414429d1d30dac0fda (exact qualified baseline).
- 16224501058: d0cdfc1c9df0c7d305aedb91878a437e367fcf7f7b63978df7a7f81fe0d42969 (first-candidate Native archive, pair step cancelled; preserve unique negative/superseded evidence).
Both summaries have expected SHA and empty failures. For each of 8 images independently recomputed ELF/map/hex/eep SHA256 (32 file matches); CMake reports have expected SHA, empty failures, identical ELF and image hash dictionaries. This verifies reported CMake pairing, not additional downloaded independent CMake images, and does NOT establish an exact canonical/native pair for the cancelled first candidate.

| Board | baseline native Flash | first native Flash | delta | baseline SRAM | first SRAM | delta | first pre-stack SRAM | recovery padding |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 229044 | 229912 | +868 | 4175 | 4178 | +3 | 4014 | 256 |
| RF2000 | 235914 | 236718 | +804 | 4317 | 4320 | +3 | 3872 | 256 |
| RF2000v2 | 235918 | 236682 | +764 | 4337 | 4340 | +3 | 3852 | 256 |
| RF2000-X44 | 231386 | 232190 | +804 | 4184 | 4187 | +3 | 4005 | 256 |

Actual symbol inventory, all four: old advice 9 B; new estimate 9 B plus measuredSlot/measuredTool/published 1 B each (12 B). This explains +3 B global SRAM; one canonical displacement and upper bound replace redundant mm/turns; no SRAM reduction claim. Screw-report literal symbol bytes old/new (board order) 295/405, 341/437, 341/405, 341/437; excludes dedicated formatter literals, merged/shared literals, inlined code and linker layout. Do not equate these with total Flash delta. Old native ELF hashes (same board order): 3b6c7958d5902bcb91458bc43fd427f8cc086672a06578d9a5d956c5eae5c096, 510ba72e4120ac34966b65b9fb94209dfca4fae2b23a4770245bb79515e1c470, 780daa816b4a7447fed703ba3bd36cf2995d9fcb7857e8bae23d344696977441, 1adf9cc59b1d78d4a961b5ad7df2be9c1ea653c5273e968f5e1bf46046b2f7fd. First candidate ELF hashes: a3423bd3382039a525e8075ab3d070578cde9b3f03668084ad0e7325870f28f6, d998f5d6f189b3c91476f0f44c1f16e7c523dbbbfda352395eedcbd2b4ffa7f1, 8ef2009e13174893b37550fbfdc98657c0f0fc9f8f49ef2f00fcd327c60158bb, ec76f4c3d9803f2edfaecebd3e819356d7b451705adde73b52e689a216ab4515.

## Repaired candidate — status, not qualification

Exact #243 head b825ce9f3cdd72ce897ee72ad37b4e603ce6b315, testmerge e40b304c5cc6f8b89f7319c6bebe72a58e066908. Recursively compared all 1226 tracked non-tree path/mode/blob identities on both trees; only coordination/CLEANUP_TASKS.md and coordination/tasks/Task0032.md differ. Main b04be3e4129403c1ecab60b3020ef3379008f4b0 vs exact baseline f8c3d981 changes only those same two prose documents. No changed actual build/test inputs due to that drift. No reuse of first-image timing or resource numbers as repaired-image qualification.

- Supplemental [#1604](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48174805598) SUCCESS.
- Native [#1084](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48174806456), job 147862080375: four Native recovery builds and four CMake builds SUCCESS; exact canonical-pair step running.
- Canonical [#2648](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48174805614), job 147865067261: checkout, Verify event candidate (host replays and four AVR builds) SUCCESS; **A73 linked diagnostic FAILURE**; independent linked IRQ/CPU step running. No root cause established. Job log endpoint 404 BlobNotFound while job still running, no canonical ZIP yet; do not infer failed A73 semantics or weaken gate from this. Inspect completed log and actual archive before changing code or evidence checks. First candidate #2646/#1082 cancelled after new head, first passed A73/IRQ/CPU; prior result not a substitute. Retain all original results.
- New Q30 linked cost and actual A73/IRQ/CPU/stack/service impact still unknown. No production modification or restart of qualification this checkpoint.

## Cross-CU integration fixture

Compared actual #232 CU-065 head 4c11ab4b68bf1bea2f9259c9aa41ebac08fe0717 against #243 b825ce9f. Shared production ZOffsetScan.cpp hunks disjoint: CU-065 changes only human PSTRs, CU-027 fresh measurement/call. Shared tests/z-offset-scan.cpp line edits are disjoint but semantically intersect at the new half-learning scenario: CU-065 transcript oracle would expect full -23 steps, while S50 with old -100 and fresh -123 learns -112, delta -12. Preserve CU-027's separate fresh measuredTop=-123 assertion and storedMesh=-112, and CU-065 4-digit correction assertion. Combined fixture oracle must expect -12 for halfLearning, not -23. [Specific coordination comment](https://github.com/Nibbels/Repetier-Firmware/pull/232#issuecomment-7533263628); 0032 should adapt on eventual serialized combination, not invalidate either independent candidate. No shared production writes or extra CI.

Next: keep current PR head until red step's exact failure is inspectable; then repair only demonstrated causes in scope (or explicitly coordinate any necessary audit hunk with 0032), qualify and compare all four final images, hand over only after full acceptance. Physical bounds remain unverified, FLASH FORBIDDEN.
