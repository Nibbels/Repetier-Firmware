# Beta candidate 446bfef8: first hosted failure and repair

## Scope and disposition

Candidate `446bfef860de902b18edaa2c6b241c5e273eb63f`, PR128 tested merge
`5c1f57cff68865950303fcf25c400b493ea4fb40`, has the identical complete tree
`9098a4644fac1870a8ffb58aa1070c586f71a2d2`. This candidate is **not qualified**.
The failure is retained, not counted as a successful firmware build.

- Canonical [1838](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47221689576): failed all four Flash builds, one stale cadence fixture, and checkout-cleanliness gate.
- Native [274](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47221689680): failed all four Flash size guards; CMake and pair qualification did not run.
- Active supplemental [794](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47221689685): passed its two active jobs. This does not override either failure above.

The original canonical and Native artifact ZIPs, all member hashes and exact
source/run identities are retained at [archive commit 4d62a4fa](https://github.com/Nibbels/Repetier-Firmware/tree/4d62a4fac253eca1324a7a07fa16cef8137c5f59/zscan/2026-12-03/beta-446bfef8-failure).
Their SHA256 values are respectively
`d54d4002c0f22e39205d48aed20a37a4efe9546fcc75ec85f4791a9cdda71850` and
`211ee1f2de6ae03dd1f4011e3ea54e53a59ae0b4c3e3f481515a5a9290c8d11a`.
The Git blob identities were checked against locally hashed exact ZIP bytes.

## Resource failure

These are the **hole-free lto16 sizing probes**, not deployable/recovery-qualified
images. The old comparison uses the matching hole-free probe from the qualified
`bc7f925f` candidate / `c6989e52` tested merge, rather than its padded final image.

| Board | Old raw Flash B | New raw Flash B | Growth B | Minimum required saving B | New globals B |
|---|---:|---:|---:|---:|---:|
| RF1000 | 245360 | 255874 | 10514 | 2434 | 6046 |
| RF2000 | 251730 | 262244 | 10514 | 8804 | 6010 |
| RF2000v2 | 251734 | 262248 | 10514 | 8808 | 6128 |
| RF2000-X44 | 247664 | 258198 | 10534 | 4758 | 6025 |

Flash is `.text + .data`; globals are `.data + .bss + .noinit`. The boot boundary
is 253952 B (`0x3e000`). The two mandatory 256 B recovery margins give an
optimistic raw ceiling of 253440 B. Real whole-partition placement can require
more saving. None of these totals establishes a stack reserve. All new global
counts are 265 B above the prior qualified image.

The next implementation step shares repeated arithmetic/checking kernels and
reuses the existing exact per-axis acceleration projection. Compiler flags,
boot boundaries, recovery margins, force gates and contact publication rules
are not budget-adjustment controls. Further resource decisions must use the
next actual four-image result.

## Hosted tests and test-only repairs

The hosted pressure analysis passed all 325 cases: 322 identified and 3 affine
rejections. The new probe protection fixture and complete HBS/ZOS caller
replays passed. The hosted dynamic test produced **46 observation rows and its
summary byte-equivalent in data to the local final dataset**. The manifest
only differs in compiler identity (Ubuntu GCC13.3 vs Debian GCC14.2). This is
useful host evidence, not a passed canonical firmware workflow.

The actual committed cadence fixture retained one assignment to removed
`ScanSettings::slowApproachSteps`. Remove that assignment; the remaining
fixture already checks the selected Beta source, compression direction,
physical clearance and repeated-retreat behavior. The repaired actual local
file passes 144 pairs: 108 faster, 36 equal, 0 candidate age faults, 0–1050 ms gain.
This final-file run supersedes the earlier premature cadence-pass statement.

`tests/pressure-analysis.py` dynamically imports its oracle without disabling
Python bytecode. With the repository's existing ignore policy that creates
an untracked cache and violates checkout cleanliness. Set
`sys.dont_write_bytecode=True` locally in that test, matching the QR test.
A clean temporary minimal source layout then retains exactly its original
four files after the complete 325-case run; no cache is created. No global
ignore or CI policy is changed. Hosted rerun remains required.
