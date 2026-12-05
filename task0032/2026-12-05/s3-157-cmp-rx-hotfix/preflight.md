# S3.157 qualification repair and independent build-only graph comparison

Owner on 2026-12-05 explicitly assigns Task0032 continuation, with separate concurrent fan and manual-motion workers. Do not edit their production responsibilities or overwrite shared HAL portions; read/test combined images, coordinate integration using exact head and source tree. No further functional change until prior hotfix qualification.

62e8ba25 canonical #1952 failed only the shared host long-wait extraction test (literal still expected two NOPs) and task0027-timer-wait that invokes it. Supplemental #908 green. Native #388 pair correctly rejects canonical summary.failures. Source-only test repair acbca7e8a2a9438274995afefa1d8274ec37ad54 changes the exact literal to three NOPs, preserving all other assertions and production tree 7512d86748562234ac07e8eb643c5f322fee8bad. #1953/#389 pending, #909 green; verify targeted RX regression before declaring hotfix successful.

Downloaded #1952 build-only artifact 15945123183, SHA256 8d547b50c6c19e72bafe5e9625609dc42a800c45864d8af1bfcb4e5b24f47146. Rebuilt independent saved-SREG/return-stack Timer1 graphs from #1951 and #1952 actual ELF disassemblies. First match all old hosted D/P/S/C values, then compare every reachable PC and context (including saved return addresses, register I facts, stack, branches/calls and ordinary instruction operands) under symbol-relative relocation. Contract only the extra NOP state; all original edges and blocked states match exactly, no alternate entrance. Recompute new full and E/X/XY restricted curves using relocated verified landmarks.

| Board | Old/new reachable PCs | Added graph states | Old/new unrestricted D(0) | Old/new XY D(0) | Flash delta | Static SRAM delta |
|---|---|---:|---|---|---:|---:|
| RF1000 | 6570/6571 | 1 | 2054/2054 | 1366/1366 | +2 | 0 |
| RF2000 | 6560/6561 | 1 | 2060/2060 | 1386/1386 | +2 | 0 |
| RF2000v2 | 6560/6561 | 1 | 2060/2060 | 1386/1386 | +2 | 0 |
| X44 | 6515/6516 | 1 | 2035/2035 | 1361/1361 | +2 | 0 |

All 4096 curve values (4 boards x 4 scopes x 4 curves x 64 values) identical. Scoped E is research only. This is graph and own-clock equivalence, NOT elapsed execution, stack, actual RX, other owner, general service or qualified new source evidence. Third nested handler may change chronology and response. For reproducibility, extract preflight.tar.xz (SHA256 c84e05f7b9f1f75c85c71a1eea1cc27c10ff6df9c3b86afc5b48c943e297da6a); use the exact restricted-curves.py in archived S3.154 local-evidence.tar.xz alongside preflight.py and run with #1951 ZIP, #1952 ZIP, output path. Script SHA256 44143281b51447389f03d8cff70c3f44cbff1ab679ff1d366cf58d01f894d9b6, full result SHA256 cc5b993da2a56f3ad5c0c5051600cdcc3c154aeb28a53bd74660a8b8a422ff0c. Recheck exact new #1953 images and actual hosted costs after CI. releaseProof=false.
