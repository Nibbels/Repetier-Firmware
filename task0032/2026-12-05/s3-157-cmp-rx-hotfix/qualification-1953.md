# Exact hotfix qualification

Push acbca7e8a2a9438274995afefa1d8274ec37ad54 (production tree 7512d86748562234ac07e8eb643c5f322fee8bad) passed all three:
- Canonical #1953: 47553268142, artifact 15947925526 SHA256 154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0.
- Native/CMake/pair #389: 47553268155, artifact 15947552188 SHA256 dd15e9bbf35e8b6f5a9ba4c99d66b87dbe40a6ca3794d747c0e46ce612aec6fa.
- Supplemental #909: 47553268149.

Independent check: all 24 binary members equal #1952 build-only output; exact new ELF hashes and all 3072 hosted full/X/XY endpoint-curve values match preflight. Preflight also covers 1024 E-only values. Every late case's Timer1 timeline and nested service list independently partitions its own+children clocks. FIFO2 sufficient; 96 ordered UDR reads, no lost ID, no firmware loss flags in every case. Ten complete cases (2/4/2/2; conditional TCNT16 tie reruns can differ between images).

| Board | Old max RX delay | New max RX delay | New tagged ID14 delay | New FIFO2 minimum pair slack |
|---|---:|---:|---:|---:|
| RF1000 | 1472 | 1012 | 1012 | 268 |
| RF2000 | 868 | 868 | 34 | 412 |
| RF2000v2 | 1345 | 949 | 887 | 331 |
| RF2000-X44 | 991 | 991 | 33 | 289 |

The RF1000 ID14 delay partitions into T1 own 460, E 232, PWM 287, RX prefix 33 clocks. RF2000v2: 347+240+267+33. No ADC or heater owner change. These are exact finite witnesses, not general receive guarantees. The former modeled DOR is repaired without relaxing the regression. No general throughput, arbitrary-phase mixed-IRQ bound or physical release proof.

qualification-1953.tar.xz SHA256 6f63e1bd82fe8692817854b5db5b49f6ee2b1f94e22a2010e78b2dfc9e5d739e contains the independent checker and all detailed new witnesses. Checker reuses the archived S3.156 chronology functions and preflight.json, with local artifact paths explicit. Raw JSON SHA256 b6ce75086a0643800d8cd5fbc4957eb1403275e828ff89df02642e1768109869.

Next: separately quantify longer 20k B/s transport under real foreground/motion/ADC/DMS, then realistic consecutive G1 demand and remaining CPU/E/packing bounds. Concurrent fan and manual-movement workers own those code areas. Do not copy stale shared HAL or Motion files over their work; transfer qualified timing only with new exact-image verification.
