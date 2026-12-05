# Task0032 evidence — canonical #1652, native #88, supplemental #608

All three completed successfully for task head `a9bc52aabe6ec7704141b89dbd0ed8c192595fd3`, tested merge `2b7a8e27ce65596033d7d06c871c6753026777bf`.
 
| Run | Artifact ID | ZIP SHA256 |
| --- | ---: | --- |
| [Canonical #1652](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46541920889) | 15438065528 | 9727ec7d0073809f63dcd45a10c77f589616fdc7e0966445035c75b72f925d3a |
| [Native #88](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46541920967) | 15437088496 | a9773277ef9fa134754e237ad86a2146c7577c1cb11d1e069f7a517155afe804 |
| [Supplemental #608 phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46541920839) | 15436193605 | f993c53b3846ad0f4bcc57e90d52a439d0595ebbd4bfb2b3de9be8d389231651 |
| Supplemental #608 costs | 15435759230 | 9155da8f0b86f479cb2859a82572de69c6ff37fd99174e80194b0d564c52f859 |

Independent archive CRC and all 40 summary ELF/map/image hashes verified. Canonical combined binary differs from #1648 in exactly five bytes per board, all in the embedded build date (Nov 30 -> Dec 1 2026); no other combined binary differences. Native #88 exact same-merge canonical/native comparison successful. #87 was artifact-wait timeout, not a successful comparison. No relaxed comparison gate.

The exact-image conditional E-demand report contains 227634 arithmetic cases; elapsed-window report 15092. At 160000 cycles, synthetic carry 4 / additions 100 / mutations 50 / stable interval 36: upper 120 services (potential 258, universal 2463), not a physical pulse supply or motion admission. Remaining CPU after known conditional upper demand is not certified capacity. Motion and foreground remain unknown; no P0 release proof. Sparse no-Advance example 10 additions, max 44 compare services; dense example 40 additions, max 110 compares; direction budget 2 in each. Complete eligible supply and residual bounds are conditional and distinct from singleton age or physical tolerance.

Subsequent candidate chain: 81a3e1e no-Advance exact E slot geometry and busy-window service interface, 1a0fb59 CI integration; 933e850/e202264 upper-only geometry candidate with +6 baked into the 98-byte Q14 table, no bool selector, exact historical upper result (planned exhaustive normal mantissa/parity host replay); 79ac300/fd324d5 linked four-board numeric/cycle/near-flash check with exact integer floor table oracle. These subsequent changes are not covered by #1652/#88/#608. Current candidate is not yet a qualified production baseline. Keep integer-energy roots exact. Do not select motion rate or merge before new exact CI and remaining admission criteria pass.

Open: no-Advance actual continuous-segment publication jitter, eligible signed residual tolerance, indefinite mismatched singleton age under existing direction hysteresis, shared per-window motion/foreground service, profile amortization, auto smallest feasible grouping, all-window overflow ack and UART sustained wire gate, final exact P0 and numeric tables. No hardware, compiler switch, or independent PR121 merge.
