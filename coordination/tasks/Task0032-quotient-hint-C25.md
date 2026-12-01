# S3.98/C25 — exact quotient hint flash disposition

Candidate d7bf7bd, tested merge c26d58b434526662ea71aa424457741991398b8b, Canonical #1663 run46625032680 and Native #99 run46625032690 failed the existing recovery margin on both dual-extruder boards. Supplemental #619 succeeded. Independently downloaded SHA256/CRC: canonical artifact15473953654 554edb474804939a85d60adff0564e6e854e17eb23f2a5c0e903bac65724e833; native artifact15474717906 4d9c1d7120f0f8d2864b79446e6de732759161e30378be7be66f7dd5c0256948. RF1000/X44 raw 247098/249196 (+200 each), wrapper 178 B, original divider 114 B. Dual lto16 sizing probe raw253500/253504, exceeding 253440 raw maximum with both required 256 B margins by 60/64 B even before layout granularity. Do not waive. Full linked hint measurements did not run.

Compact candidate: arbitrary uint16 hint H; divisor D>=489 (fast-path predicate only). N=32000000, 0<=H*D<=65535², and H*D-N+D<2^32 for all positive cases. Unsigned residual R=H*D-(N-D) can wrap only for negative values; successive subtracts of D compare three disjoint intervals [-D,-1], [0,D-1], [D,2D-1] of the original delta H*D-N. The corresponding exact ceil quotients are H+1,H,H-1. For negative intermediate values the modulo result cannot be <D (magnitude <=N+2D <<2^32); no false acceptance. D>=489 ensures the actual quotient is nonzero and fits uint16. A stale/truncated hint never changes correctness. Unmatched values fall back to the original full exact division.

Host UBSan diagnostic: 236403360 pairs (234881024 exhaustive D8192..65535 H1..4096, 172032 accepted in that block, plus all denominator endpoints/quotient neighbours and 1m random); zero mismatch. At synthetic a=228570 steps/s² ramp, hit counts for D<8192 /8192..16383/16384..32767/32768..49151/49152+ are 0/37,0/110,182/440,734/734,816/816; no claim of actual trajectory distribution. Measure exact linked costs including fallback, whole-image flash and representative full ramp before retaining. No SRAM addition, no new setting restriction or rate policy.

78f19a6 bounds lead variation across fixed-target nonincreasing-cap runs: once energy decreases, no later increase is possible until a target/cap-domain change. Peak energy upper from both endpoint reach inequalities, allowing unknown residual below next integer square. 16000 independent synthetic recurrence checks added; not yet CI-qualified. a4c19f9 adds 6 linked multi-segment serial replay cases per board (nominal/ECMP, E-free, reversal and gain release), including exact atomic signed publication and cross-join compare-anchor gap accounting. No production fence removed. Both are pending actual CI; not a global concurrent or release proof.


## Actual compact candidate disposition (owner discussion, 2026-12-01)

#1664 (46626529350), #100 (46626529557), tested merge a32df0e2577623ef25d19d883d45fdd013eb3996: both failed required 256 B whole-partition recovery layout on RF2000 and RF2000v2. Supplemental #620 (46626529489) green. Downloaded CRC and SHA256 verified:
- canonical artifact 15476610023 029e36302255ac5abeb582938a3f5c3d998928699d5e0e597391ef367ea39399
- native artifact 15476855834 6e7ec35f8c018344cd97d71cc9a02b50bca5bde601e3a316722785492ae094ae

Exact unpadded Flash sizing probes (lto16 on dual variants; standard on RF1000/X44):
| Board | #1662 green divider | #1663 wide hint | #1664 adjacent hint |
|---|---:|---:|---:|
| RF1000 | 246898 | 247098 | 247072 |
| RF2000 | 253300 | 253500 | 253474 |
| RF2000v2 | 253304 | 253504 | 253478 |
| X44 | 248996 | 249196 | 249170 |

The compact hint saves only 26 whole-image bytes. The RF1000 linked wrapper is 152 B vs 178 B; full divider 114 B in both. More importantly the compiler reassociated H*D-(N-D) into (H+1)*D-N, selecting __mulsi3 plus nested multiply calls instead of __umulhisi3. Wrapper saves six registers rather than two. The adjacent hint is not a suitable default simply because its source is shorter.

Independent local instruction-level diagnostic of actual RF1000 disassembly, entry through RET including nested library calls, AVR 22-bit PC timing, no caller CALL/nested IRQ. Every output checked against integer ceil(32000000/D), r1, callee-saved registers and stack balance. Synthetic constant energy ramps up to historical 31250 steps/s, each slot's exact roots summed for D, previous exact ceil period truncated to uint16 supplied as H (initial zero). Mean own cycles:
| acceleration steps/s² | full divider | wide hint | adjacent hint |
|---|---:|---:|---:|
| 100000 | 230.25 | 111.40 | 179.52 |
| 228570 | 230.16 | 130.45 | 199.52 |
| 512000 | 230.20 | 198.93 | 232.46 |
| 1500000 | 230.10 | 292.18 | 310.54 |

Sampled accepted-path range across these four ramps: wide 99..115 cycles, adjacent 151..163 cycles; peak stack including entry PC 8 vs 20 bytes. Rejected paths incur additional work (sampled wide 19..69 cycles above full, adjacent 35..153 above full); full low-D fallback uses 32-bit division. These are isolated diagnostic measurements, not linked WCET or production workload admission. At high acceleration the full divider can be cheaper overall. Preserve wide candidate d7bf7bd and compare a product-preserving compact implementation (explicit 16x16 operation, no reassociation) before selecting. No arbitrary acceleration cap. More representative actual trajectory and worst-case path qualification remains necessary.

Owner reiterates runtime/quality over diagnostic verbosity. The raw dual ceiling is 253440 B before layout granularity, so wide candidate lacks at least 64 B on v2, adjacent 38 B. A targeted 150..300 B linked saving is reasonable, not a reason to remove functionality or reduce safety reserves. Discuss concise informational M3902/Z-screw output, G20/M111 explanatory wording (keep reject/stop/restart), filament readiness and diagnostic headings (keep all values, conditions, units, warnings, host protocol). Do not assume deleting inactive compile-time language definitions saves linked Flash. No new text edits in this checkpoint; compare exact old/new literals and retain restoration notes if proceeding. Keep #1659/#1662 green references, both candidates and the full division fallback; no merge.
