# Task0032 — verified detailed G1 costs and obsolete Q18 retirement

## Exact evidence

[#2036](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47660655036), tested merge `6b94be422e3e922e3e1fdd0ab95865434218e68f`, #149 head `1f223c7cd3e4a3521239146d08cf49f756d048eb`. Canonical/native/supplemental #2036/#472/#992 green. Downloaded [artifact 15994260680](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47660655036/artifacts/15994260680), size 63814631 B, verified SHA256 292b66ef725e6f89c2da355ffe92b0bf11e44a12aeae5be91eb4e21749961289, all 1644 ZIP members CRC-valid, summary and linked report exact SHA, empty failures, four actual ELF digests matched. Linked advance-debt report SHA256 918ba55f04ca2805233f6fddbbe24de815efa4ab12560a35a77a76aba2b25702. The production tree 1261422c76f02e39e7665ab3adb0710fa94f3424 is identical on d15be417, #2036 and actual qualified main 1fff23da.

The [reproducer](verify-2036.py) checks identities, all 32 disjoint call partitions against actual foreground slices, inventories Q18 references in all four archived production source sets, and compiles/runs the [boundary control](q18-retirement.cpp) against the original archived header under host UB/float-cast-overflow sanitizers. Executed locally, PASS. Archive expiry does not invalidate retained measurements or arithmetic reasoning; retain source/artifact identities.

## Measured foreground cost

18-byte Binary V2 G1, 8 X / 4 E steps, occupancy 1 before publication. Both old-OCR-equality variants agree. Counts in CPU clocks, no double-counted inclusive children.

| Board | Selected disjoint total | CheckedMove | XYZ prepare | E prepare | Queue residual | Stage modal | Geometry | Lookahead |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 26527 | 11300 | 4338 | 1883 | 3400 | 494 | 1081 | 204 |
| RF2000 | 26687 | 11300 | 4342 | 1883 | 3429 | 494 | 1081 | 204 |
| RF2000v2 | 26421 | 11258 | 4338 | 1672 | 3429 | 494 | 1081 | 204 |
| X44 | 26431 | 11300 | 4338 | 1883 | 3400 | 494 | 1081 | 204 |

CheckedMove is 42–43% of selected disjoint cost; XYZ preparation 16–17%. RF1000 actual per-axis calls 1527/1539/1272 clocks. 20000 RX B/s permits only 14400 total clocks for an 18-byte G1. The selected cost is already larger even excluding earlier byte receives, IRQs, physical motion and other foreground. Occupancy 1 is NOT dense lookahead; the independent junction experiment has a separate dense-fill witness.

Same finite RX witnesses maximum atomic pending 22/25/37/23 steps, oldest outstanding age 56374/67223/106455/58291 clocks respectively. These are observed signed pending/age metrics, not mechanical tracking tolerance or a global bound. Comment-heavy 20k offered RX is not dense G1 acceptance.

## Q18 acceleration retirement — source and arithmetic proof, not integrated

All four actual compiled source sets have exactly three fAcceleration occurrences: declaration in Motion.h, assignment in MotionPlanner.cpp::prepareAcceleration, zeroing in Motion.cpp direct scan setup. No production reader. HAL.h::ComputeV is defined but never invoked. The linked symbols do not contain ComputeV or scaledAcceleration (latter inlined into prepareCheckedMove). The energy architecture uses lookahead.accelerationPrim and exact energy periods; no alternative executor to preserve.

The obsolete scaledAcceleration predicate does still restrict integer input: old binary32 float(steps), multiplication by 2^18 and division by positive 16000000 are monotone. Old Q18 gain must be >=1 and <2^24. At 61 it is below 1; at 62 it is >=1. High threshold occurs at the first integer that rounds to the exactly represented 1024000000. Adjacent lower binary32 value is 1023999936, spacing 64; midpoint 1023999968 ties to the even upper value. Thus exact old valid integer interval is 62 <= steps < 1023999968. At 1023999967 old q=16777215, at 1023999968 it rejects. Earlier ingress float ceiling remains 1024000000; do not silently substitute that for the integer predicate. Host executed binary search plus 1000 small integers, 131072 upper neighbors and 2000000 seeded full-width values, all exact agreement. The proof uses monotonic binary32 operations; the finite test is not a brute-force 2^32 sweep. Keep original expression as test oracle for future compiler task.

Removing the dead uint32 field would reduce AVR slot size 69->65 and StepProfile 12->8; 24 queued slots plus one direct slot imply 100 B theoretical global SRAM reduction. #2036 linked symbols show queue 1661 B (24*69+5), direct 69 B. Actual new image savings, cycles and stack remain to measure. Removing the old Q18 conversion also avoids a float conversion/product/division in each prepared move, but no linked cycle delta is claimed.

Do not simply change slot width while current linked fixtures assume 69 bytes. Central tools/task0032/printline_layout.py defines metadata/profile/member offsets. Several linked readers still use old 103-byte-relative offsets and fixed fields. tests/pause-sense-offset.cpp explicitly tests the retired Q18 storage and old timed profile estimates; preserve exact ingress and actual energy behavior, archive genuinely retired legacy oracle, do not relax current physical assertions. Audit every active layout consumer and source-extraction fixture before selecting production retirement. Leave #149/#150 CI unchanged; stage coherent layout migration after their exact results. No hardware/release authorization.
