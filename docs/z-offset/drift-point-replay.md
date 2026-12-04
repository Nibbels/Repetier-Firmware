# Actual acquisition and point-probe replay: continuous additive baseline drift

Research checkpoint, 2026-12-03. Owner: drift may interfere but need not itself be controlled. Keep safety references independent of estimates. This diagnostic reuses the actual StrainGauge and ScanProbe source with a deterministic TWI/step plant in tests/scan-point-reuse.cpp. The tool [scan-drift-replay.py](../../tools/scan-drift-replay.py) invokes that fixture with signed compression-negative loading plus a continuous additive drift starting before local-zero acquisition. The normal canonical 100-point test modes retain drift=0. No new firmware algorithm or alternate production path. This is a point replay, not full HBS retry/defer orchestration, physical creep, or measured hardware drift.

Initial local source-based fixture (same state machines, independent equivalent test wrapper) at d2a7183428bfab16e98f7fe49bbb2cfc777c06b2 used 1280 steps/mm, four linear slopes (32768,65536,98304,131072 digits/mm), ADC intervals 125/154/190 ms, initial clearance 256/512/1024/1280 steps, idle=500, 3-sample zero window with tolerance 15, owner compression-negative polarity, 11 drift rates, no measurement noise. 48 cases per rate and caller, 1056 total. The committed diagnostic wrapper is adapted from the existing 100-point test; exact CI and diagnostic reproduction still to be checked. All baseline preparations completed. Counts below are successful **single point attempts**, not final scan acceptance after recovery. Failures request retry at existing travel bounds; no change to physical safety.

| Drift digits/s | HBS successful/48 | ZOS successful/48 | ZOS accepted error >1 step |
|---:|---:|---:|---:|
| -20 | 0 | 0 | 0 |
| -10 | 0 | 5 | 0 |
| -5 | 0 | 38 | 0 |
| -2 | 1 | 48 | 0 |
| -1 | 24 | 48 | 0 |
| 0 | 48 | 48 | 0 |
| +1 | 22 | 48 | 0 |
| +2 | 0 | 48 | 0 |
| +5 | 0 | 45 | 9 |
| +10 | 0 | 10 | 4 |
| +20 | 0 | 4 | 4 |

The existing HBS release requires the current digit reading strictly inside idle +/-5. Once the unloaded signal has drifted out of that band, withdrawing further cannot restore the original zero even after actual contact loss. This explains why a stable initial zero does not prevent subsequent failures at extremely small rates over a multi-second point. The broader ZOS band (30) tolerates more drift but also accepts a systematic geometry error in some cases. Do not solve this by simply enlarging the pressure band or lowering protection. The independent 8000/10000 protection and travel bounds remain unchanged. A release-transition estimator with observed displacement and force change plus confirmed plateau is a promising alternative; it must distinguish a real loaded branch from a false early contact caused by drift. A static zero cannot determine whether a plateau is geometrically free. The local wrapper is not a hardware validation or claim about the prevalence of drift.

Next: compare candidate release transitions against this actual-source fixture, including noise, low initial contact load and adhesion, rather than only fixed synthetic trajectories. Require finite recovery, unchanged force/travel guards, accurate signed compression, and no new permanent statistics buffer. Preserve exact prior implementation until a replacement is validated on the same fixtures. See [filament coupling and DMS ownership](filament-coupling-and-drift.md).

## Reproduction on the committed wrapper

At research head a520ac6616841815dc84e7c8599f2ed15b1725b6 the unmodified
`tools/scan-drift-replay.py` completed all 1,056 trials locally with the host
C++ compiler. All 1,056 preparations succeeded. Every per-rate success count
and ZOS error-over-one-step count in the table above reproduced. For HBS at
−2 / 0 / +2 digits/s the mean elapsed times over **all attempts** were
31,578 / 5,462 / 32,831 ms. The two drifted sets requested 47 and 48 retries
respectively. This timer ends at measurePoint completion or failure. It
excludes final retreat, revisit, XY motion and storage. The replay therefore
supports the point-level diagnosis but cannot price a whole grid or establish
clearance during a traverse.
