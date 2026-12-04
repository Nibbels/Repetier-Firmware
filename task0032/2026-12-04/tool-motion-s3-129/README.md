# S3.129 exact tool-motion qualification

Source `46db48fa8dfacd26385158a315ecdb6a93f34361`, compared with qualified S3.128 `18f79ad84a78be750eadb2295366026fb4eeb90d`.

Exact push Canonical [#1846](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699787), Native/CMake/pair [#282](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699930), and Supplemental [#802](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699875) all succeeded on attempt 1. Four canonical and native boards have empty failures and resolved pair differences. The pair names the exact canonical ZIP SHA256 and candidate SHA. Complete canonical and native job logs are retained; the native job wrapper's step list is a stale partial snapshot even though its job state and final full log report success. It must not be interpreted as the final step chronology.

All original canonical/native ZIP members have hashes and sizes in `original-artifact-members.json`. Selected member bytes retain all four ELF/HEX/recovery images, maps, symbol/disassembly files, resource, verification, P0/IRQ/transport/full linked reports, host outputs and CMake/pair results. These selected bytes are byte-identical to their named original ZIP members. Supplemental ZIPs are preserved whole. This is a selected evidence package, not the original canonical/native ZIP container; those container hashes remain recorded.

The 806-file source tree is bound to the exact Git commit and 30 raw tree objects; it includes interpreter, fixtures and assertion dependencies. `verify_retained.py` verifies source and member identities without a compiler. `reproduce_direct.py` rebuilds only local Git metadata and repeats the actual AVR interpreter regression on the archived images. The complete original report was reproduced exactly: ten Direct tool cases and four deterministic-cache/reset controls. The canonical actual-source test passed 174 executed cases plus 34 explicit absent-tool cases. This package preserves the original 46db48fa behavior, before the separate microstep repair.

| Board | Raw Flash before | Raw Flash after | Delta | Static SRAM | Delta | Recovery padding | Boot-boundary free |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 243774 | 244302 | +528 | 5779 | +4 | 256 | 9394 |
| RF2000 | 250152 | 250696 | +544 | 5743 | +4 | 256 | 3000 |
| RF2000v2 | 250156 | 250700 | +544 | 5861 | +4 | 256 | 2996 |
| RF2000-X44 | 246092 | 246622 | +530 | 5758 | +4 | 256 | 7074 |

P0 conditional free bytes are 855/817/699/808 in the same board order, four bytes lower than S3.128. Reviewed global free bytes remain null. `audit.json` retains raw resource, conditional IRQ/P0 and finite timing deltas; the full raw reports are authoritative. This production change is not expected to preserve older image bytes or timing identities. The source regression and finite linked controls do not establish whole-workload admission, general arrivals, service/mechanical lag, global stack or hardware acceptance. `releaseProof=false`; no flashing or release authorization.
