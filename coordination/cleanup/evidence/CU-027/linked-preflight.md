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


## Q30 failure and narrow helper repair

Completed exact b825ce9f/e40b304c Canonical #2648 and Native #1084 both FAILURE; Supplemental #1604 SUCCESS. Actual canonical log (job 147865067261) and Native log (147862080375), original artifacts downloaded and independently checked:
- Canonical ZIP 16226701191, SHA256 98bc979f31f6586cf2f2c045e58869257d1c628d6694a6cb5a05ef45579dfa2e; Native ZIP 16227770470, SHA256 677989f278241c54b108c6c82b420601b2eb00c0fcac6779e4b2b2101000bdfc. Both CRC clean, summaries exact e40b304c and empty build/replay failures, all 24 canonical and 16 Native ELF/map/exported-image manifest hashes independently recomputed. Native/CMake build steps passed, **canonical/native pair did not**.
- Host artifact `host/cu027-z-screw-window.txt` SHA256 7f5664aaa3746da59f2d2ad0d4e141e12bedd5423012180fa22bd02762f668f5: four × 124950 pointwise windows, four × 57344 fractional windows, 3 old counterexamples, all three negative controls PASS; `host/ui-formatter-fields.txt` 621207ac75b64c815f403054f97ac1851072da9d46a746f92bf4aa264a2731b9, 2397/3062/3062/2397 output fixtures PASS; `host/z-offset-scan.txt` da09884f24d6959aa9f8c84d079b2544d9358aff33dc139450b8e4a45e02e083, full successful/aborted/persistence/no-op/physical cases PASS. This verifies the Q30 arithmetic and fixture results, not full linked acceptance.

| Board | baseline Flash | Q30 Flash | vs baseline | vs first candidate | Q30 SRAM | recovery padding |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 229044 | 231940 | +2896 | +2028 | 4178 | 256 |
| RF2000 | 235914 | 238746 | +2832 | +2028 | 4320 | 256 |
| RF2000v2 | 235918 | 238710 | +2792 | +2028 | 4340 | 256 |
| X44 | 231386 | 234218 | +2832 | +2028 | 4187 | 256 |

Exact failure attribution (RF1000 disassembly from actual archives; addresses byte addresses):
1. A73 global-a73-evidence.py -> contextual-stack-diagnostic.py:540 assertion: [('__divdi3','0x38638','unknown SP',15),('__moddi3','0x38638','unknown SP',15)]. Both new entries (0x384c8/0x384c4), absent in baseline/first Native symbols, share libgcc prologue-save path; 0x38638 out SPL, then eijmp. Do not waive frame errors or claim an actual measured stack violation from an unknown-SP audit.
2. Independent IRQ CPU inventory and UART report were produced; task0032/irq-cpu.json 7348695 bytes, SHA256 9b106a4a9a1520de871877a218a4189197c6f7935d9d0b7c52d315c57e3e939e. A73 and dependent advance-service JSON are empty. The later advance_service.py:558 JSONDecodeError is a dependent failure, not independent evidence of IRQ timing violation.
3. advance-debt-linked.py -> ecmp_rounding_proof.py:119 fails ('RF1000','division','reviewed helper changed'). The pinned block is __divsf3 through __fixsfsi. Baseline 0x373b8..0x3749c (228 bytes), first 0x376be..0x377a2 (228), Q30 0x37d54..0x37eb0 (348). New 120-byte __fixsfdi at 0x37e38 and __fixunssfdi at 0x37e42 inserted exactly between division and __fixsfsi. Do not repin the reviewed ECMP proof or assume the code changed semantically merely because the reviewed span expanded.
4. Native compare-builds.py:386 fails unclassified application bytes 0x384d8/0x384d9. Actual RF1000 canonical ldi r30,0xed vs native ldi r30,0xd5 in new signed-division prologue path, followed by ldi r31,0x01 and jmp __prologue_saves__+0xc. This identifies the changed bytes; no claim that relaxing pair classification is justified. No audit changes.

Smallest coherent repair in ZScrewAdjustment.cpp only, retaining the exact Q30 model and input domain. A signed binary32 value v is separated into exactly representable integral part w (int32) and exact fraction v-w (if w=0 trivial; else Sterbenz's lemma). Scaling only the fraction by 2^30 fits int32, preserves all finite binary32 fractions in the admitted range; compare round trip and enclose if fractional sub-Q30. Assemble signed64 w*2^30+fraction without wide float-to-int conversion. Same routine gives exact Q30 scale (existing scale domain >=1000/65536); no new physical limits. For numerator n, |n|<2^61, D=20*2^30=5*2^32. Let magnitude=H*2^32+L. Quotient floor(magnitude/D)=H/5, residual nonzero iff H!=5*quotient or L!=0. Use only uint32 division by 5 and signed direction from sign/up; quotient fits int32, no signed64 division/remainder. Existing exact 64-bit accumulation unchanged. This removes source uses that pulled in both problematic helper families; absence and unchanged shared helper proof must still be verified in actual linked images. No safety/audit changes.

Local actual-source verification: production blob bd38307a2c932420e28aad0d5c235757fdbe875a verified with git hash-object; original header 3b8e3770254f9c09b3b5c8e3de305bdcac0e82f1 unchanged. C++11 -O2 -Wall -Wextra -Werror -fsanitize=undefined,float-cast-overflow -fno-sanitize-recover=all, same modeled HW/serial seams as previous witness: 57344 fractional windows and directed/extreme cases PASS; 704 independent host-wide quotient/remainder boundary checks and 2004 binary64 reference Q30 enclosures PASS. Mutation omitting low-word remainder rejected at helper equality assertion. Maintained replay retains all prior independent tests and adds these new controls; full hosted and linked results pending. Actual cost of narrowed helpers unknown, no AVR timing estimate asserted.

Latest Main be115b73 inspected before repair; exact production baseline f8c3d981; reconcile current Main and active shared worker hunks before handover. Preserve original red artifacts and do not weaken tests. Next: new exact PR qualification; inspect disassembly for absence of __fixsfdi/__divdi3/__moddi3 and full reviewed ECMP and Native pair, linked resource/service/stack differences, then 0032 handover.
