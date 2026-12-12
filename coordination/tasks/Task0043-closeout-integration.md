# Task0043 closeout — integration with CU057

## Current checkpoint

The complete standard SenseOffset closeout candidate is independently accepted and integrated with the accepted CU057 full-abort baseline in this two-parent Main candidate. **Its own exact Main Canonical, Native/CMake/Pair, Supplemental and final-original-artifact acceptance are pending.** Last accepted exact firmware remains32db2e4a9ff4e5c121923744a79d23cdef7dd381; documentation parent3869865fbb7ecd4bd89e69fff61012db07a2f588 has identical build inputs. No further functional Main integration before these new gates pass.

Selected worker head3341f5094cac3f12da45df8dc6141ac8006f23da, tested PR merge9fc3feb3f0ded022bfcf4e5b9c6982c274610f41; identical full tree21aabea0e98d424c352d4a3daafa1b5025614fec and production tree1c96ed8a0641e74c40cda32fa8a5da11da29a83f. The combined production tree is30860dbc99e51abab73eb59d94f90021da138c90. This is a new image composition, not the old worker testmerge.

## Selected changes and composition review

- Scan cleanup eab86b81859891efca3e82b9cbe19fef08f622f6 removes only the unused stability-result output and receiver storage; numerical drift, idle/abort/protection behavior stays.
- Single complete Digit-CMP removal5d05f4bee60d2d076552289b054efc0cb99b9cfe removes the force-following Z formula, enable bit/API, menu/action/text/formatter, persistence writer and host field. Immediate first-parent child0be64040a63d35f901985bcd12ecc0f3e6e5b803 documents the former behavior and restoration/EEPROM consequences. Both commits and their adjacency are preserved; no squash or second legacy implementation.
- All21 closeout production-file changes were source-reviewed:17 belong to removal, four to preceding scan cleanup. Shared DMS filtering/Flow, M3912 force braking, SenseOffset, BedMesh/fade/ECMP, manual5-µm transfer, Advance and independent protection remain. Reserved0x09C9 is inert for all256 values while valid P/S and block layout stay preserved; restoring the old1/2 validator needs an explicit compatibility decision.
- Actual panel replay verifies normal-status-page Right/Left live P for both LCD widths, including terminal rejection and stale-observation revocation. No new runtime buffer or text. Automatic M3912 force-reference/P recognition remains solely in deferredTask0045.
- Relative to common2f4d74d1, CU05732db and worker3341 have no overlapping changed production/test/tool paths. Their source changes compose without conflict. Only the newer Main TASKS handoff paragraph conflicts; it is reconciled with accepted32db and actual0043 status. Nonconflicting worker updates to the SenseOffset direction and task table are retained.
- Preserve Main's typed `Printer::stopForForegroundFault(Printer::ForegroundFault)` binding and the worker's nine migrated consumers of the23-byte retained DMS object. Main's2/24 planner stays installed;0044's40-slot candidate is separate. Its later joint composition must include the [HeatWait repeat/reserved-next boundary](Task0032-cu057-heatwait.md#incoming-integration-obligations).

## Independent worker-candidate acceptance

| Workflow on3341 /actual merge9fc | Result |
|---|---|
| [Canonical #2826](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48982041995) | SUCCESS, Attempt1 |
| [Native/CMake/Pair #1262](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48982041998) | SUCCESS, Attempt1 |
| [Supplemental #1782](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48982042245) | SUCCESS, Attempt1; complete48-job inventory, actual jobs150656923560/150656923822 on checkout9fc;46 conditional/historical skips are not passes. Actual logs show21+11 check groups,1440 archived cost cases and3200000 phase-clock operations /76836 admitted edges without premature admission. |

| Actual final original ZIP | Artifact | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical | 16622361279 | 84048735 | `ddf8cdadb062008a619a87b394ffbea9b145f8a2551e9dc8522eb32b7c5c7ae7` |
| Native | 16622128317 | 30612343 | `55183080c85764e51e0c9d0f99fd3152a4dfb624ef3605d0a574c8114bc65d39` |

Both archives passed run/attempt/job-time binding, bytes/digest/CRC and unique safe members. Independently checked:199 Git sources per board/796 staged comparisons,204 Native objects,943 raw-Git SHA256 pins,36 strictly bound IRQ staging pins,96 slow-E Git-blob pins,146 sourcebundle files, four CMake summaries and complete host/linked inventories. The artifact has251 host log files for245 Python runners and its additional compilation/command logs; the250 logged commands in the worker handoff are a different count. Actual ELF symbols and archived layout records confirm the retained DMS object is23 bytes; nine migrated tools match the exact sourcebundle.

The unchanged semantic pair tool ran freshly on both final uploaded ZIPs: four boards resolve every image difference, and all six negative controls pass. Final-pair SHA256304c8a7a00af0b09111d5984fc835b5d15436913349d3d66c0f5ad803bb8232b independently matches the owner's result. Acceptance-report SHA2566bfa68a74dcb7314d7129042668e72b34a81b52c5424f0a2190b3c23fdd607df. Private verifier79a0eb91b7738cf28f3ef1d8ff18a23434272cd944ce25fb99b1d2d6c0bca15f differs from reviewed CU057-v2 only in separate PR head/event/branch identity and exact head/testmerge tree equality. Its same strict IRQ staged-source correction was reviewed; the initial private schema failure remains separate, not a firmware CI failure.

## Candidate resources — not the new common images

| Board | Worker Flash | Worker global SRAM | Flash delta vs4f | SRAM delta vs4f | Further growth after both margins |
|---|---:|---:|---:|---:|---:|
| RF1000 | 244300 | 4406 | -388 | -4 | 9396 |
| RF2000 | 251554 | 4549 | -364 | -2 | 2142 |
| RF2000v2 | 251514 | 4569 | -364 | -2 | 2182 |
| RF2000-X44 | 246596 | 4415 | -374 | -4 | 7100 |

These are actual9fc resources, not values arithmetically added to CU057 deltas to predict the final build. All four keep0x20000 recovery entry,256-B lower padding, separate upper256-B minimum and36 boot cases. Maximum conditional foreground/IRQ stacks and continuous mask/lease/UART bounds stay unchanged for this worker candidate. Its recalculateZCompensation local mask changes46→52 and LiveSettings::applyBlock60→61 cycles. Measure the final common images independently and carry CU057's changed cumulative foreground envelope.

## Verified existing reference retention

Reuse the worker's necessary qualified pair; no duplicate upload was performed. Root independently downloaded and checked both small transfer receipts against actual source ZIP hashes/bytes:

| Original reference | Existing file | Successful transfer /actual receipt |
|---|---|---|
| Canonical | `Repetier-Firmware-Archive/new-evidence/Task0043/closeout-2826-3341f509-artifact-16622361279.zip` | [Transfer 48987810349](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48987810349), receipt16621724051, SHA256`621f60ed1f931443144135afdf4b43e8d69a4861b0da11a4f7b243d5fe84b19b` |
| Native | `Repetier-Firmware-Archive/new-evidence/Task0043/closeout-native-1262-3341f509-artifact-16622128317.zip` | [Transfer 48988210511](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48988210511), receipt16621968981, SHA256`cbd7f5fd86406f9ef91e58b1fbaddad132a589efac8b335d378577efbd422856` |

Request commits are c433f3a837889f5347ee1c3d982176e42bf06150 /e509ea17e21b125ee48acc42e929a176f709987e. Both actual JSON receipts require PUT201, status/write_readback PASS, exact artifact/path/request identity and upload/readback equality to the original table. Select the necessary new shared reference after its own qualification; do not copy every intermediate run or put payloads into Git.

## Remaining gates

Close Task0043 and transferred CU065 guidance only after actual common Main gates and final artifacts pass. Keep new heat-wait full-abort behavior, UI/live-P and all retained Flow/filter/force-invariant Z witnesses. Global P0 still has releaseProof=false, physicalAcceptance=false and no full Timer1 invocation WCET;80 unresolved general Timer1 components and RF1000's pre-existing progress-grant limit remain. Hardware, flashing and release remain separately unauthorized. Final0043/0044 architecture and joint E/DMS/activation/throughput/stack/timing qualification precede0038,0036 and independent audit.
