# S3.125 — retained linked TX and automatic-fade arithmetic evidence

Source: `7c4f5c6064f1130f30f4ba297d42db8ba93c0558` on `ai-firmware-review`.
Qualified predecessor: `932c8e20076d0e23095c01db708e154d7a0383e1` (S3.124).
Production firmware and the selected instruction interpreter are unchanged.
This is a reconstruction package of original CI evidence and captured source,
not an original GitHub artifact ZIP. `releaseProof=false`; no flashing or release.

## Published package

The complete reconstruction ZIP is retained as three ordered binary parts.
`reassemble.py` checks every part and the final ZIP before creating the output;
`package-parts.json` records each part's SHA256 and Git blob identity.
The resulting ZIP has **19,223,365 bytes**, SHA256
`19aef3e5d864e02ea0aa91eb06c33082e52f27d017d213278e152660a657f893`.
The final offline check passed **979 member hashes**, **734 captured source
files**, **eight complete TX reproductions**, **four complete arithmetic
reproductions** and **40 actually read reference image/recovery files**.
The independently readable comparison, verification and reproduction records
are also present beside the package parts. No owner action is required.

## Exact qualification and provenance

| Family | Run | Attempt | Role |
| --- | --- | --- | --- |
| [Canonical](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47207576588) | #1836 | 1 | Host tests and four canonical AVR images with linked replays |
| [Native](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47207576583) | #272 | 2 | Four native images, four CMake builds and exact canonical/native pair |
| [Supplemental](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47207576624) | #792 | 1 | Active linked-cost and phase-clock checks |

Finalization requires successful exact-source push runs, every required job
and step, original artifact sizes/digests, and the source tree and parent.
`provenance/ci.json` contains the provider response objects; successful job
logs, artifact metadata and the failed first native attempt are retained.
Native attempt 1 stopped during provisioning with `connection reset by peer`
before firmware builds. Attempt 2 reran the same source; the failed attempt
is neither a successful build nor evidence of a source defect.

The full comparison reads 24 canonical and 16 native image/recovery files
from both original old/new artifact sets and the immutable #1825/#261
reference ZIPs. All 40 bytestrings must match. Resources and recovery margins
remain unchanged within each build family. Original artifact digests, sizes,
selected member hashes, and retained image mappings are in the manifest.

The complete old Advance board objects must remain identical after removing
only `jointTxCases` and `ecmpRoundingProof`. This includes all 32 foreground,
16 peripheral and 20 DMS case objects and every other earlier field. IRQ,
transport, A73/P0, native pair and inventories are compared separately;
individually checked provenance and declared temporary build paths are the
only permitted differences. Timings and case observations are not normalized.

## Closed finite TX result

Two actual linked cases on each of four images exercise vector 26 using the
existing interpreter: a 63-byte seeded ring wrap and an empty-enabled control.
The holding buffer and shifter are separate, UDRE is level-sensitive, TXC is
sticky, and hardware progresses while CPU interrupts are masked. Actual UDR
acceptance, software tail retirement, individual wire frames and final mask
disarm are independently recorded and audited. The seed represents previously
published bytes; it does not execute a foreground ACK publisher.

The early drain lasts from cycle 512 through 40832. It overlaps RX and Timer1
startup, but ends before the first physical primary/E STEP and later DMS work.
The empty direct pulse-intersection lists and later first rises are retained.
A whole shared trace is not evidence of simultaneous TX and physical pulses.
Every case preserves its 96 received comment bytes, 432 primary slots, 640 E
rises, thermal pass and DMS consumer. These finite observations establish no
sustained throughput, global latency or mechanical tracking tolerance.

## Closed conditional arithmetic premise

The captured mesh/calibration owner argument and actual AVR helper proof
establish automatic-fade Q23 publication in **0..419430** for the stated valid
geometry domain. The exact upper envelope is
`281475010265089/671088600 < 419430.5`. Seven linked helper blocks, reachable
entry targets, all 261120 guard/sticky classes and 256 division-byte encodings
are checked. Independent review additionally reads the actual ELF helper bytes
and verifies its own entry pins. The existing sampled helper regressions remain
unchanged and are distinguished from the full-input argument.

An earlier raw-setter overflow hypothesis bypassed the actual UI/persistence
mesh invalidation transaction. The captured source proof and sanitizer
regression cover the real owners, including persistence failure. No reachable
production defect was established and no firmware behavior was changed.
This arithmetic bound does not supply E-arrival, service, backlog or lag bounds,
and does not authorize a general ratio clamp outside automatic fade.

## Reproduction and offline verification

`replay_retained.py` uses only captured exact-source modules and the pinned,
byte-identical canonical #1825 image ZIP. Its `--case-set` choice selects either
all eight complete TX case objects or all four complete arithmetic proof objects.
All fields must equal the original #1836 objects. Source files and the pin file
are checked before and after execution; image, report and driver hashes are
recorded. The final package retains both successful reproduction records.

`verify_retained.py` checks package membership and hashes, Git object identity,
source inventory, CI provenance, independent observations and the complete
reproduction records. Supplying the S3.124 package to `--predecessor` also
rechecks old full board equality. Supplying the canonical/native reference ZIPs
to the corresponding image arguments makes it read all 40 reference files.
This offline verification performs no new CPU replay or hardware qualification.

The required immutable references are described in `manifest.json`:

- [S3.124 retained predecessor](https://github.com/Nibbels/Repetier-Firmware/blob/1701ca2e7034e21a749a28bf5e7242c908a631e6/task0032/2026-12-03/linked-dms-s3-124/README.md), reconstructed ZIP SHA256 `e1aedf9ae0a84d8ab64061a37024eca6626a96882f546b81a688f8c9c7b7fe38`.
- [Canonical #1825 selected images](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip), SHA256 `220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`.
- [Native #261 selected images](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/push-evidence-1825/native-261/selected.zip), SHA256 `e6977ffb0e3604945596b7d84c930a965038f216ba020eb0ab1040762d86563a`.

Unique local diagnostics and independent reviews are marked separately from
exact-source CI and retained-source replay. Identical old local DMS/foreground
objects are referenced by their original file hashes and exact equality record;
the complete objects remain in the original retained CI report.

## Next obligations

Actual checked command/ACK publication, Binary V2 and real planner admission
belong to subsequent increments on the same chronology. Independent FIFO/E
arrival/service and mechanical lag, sustained representative 20000 RX B/s,
2000-ms policies, backpressure/fault recovery, active compensation, final rates
and physical groups, and all Task0032 C–H obligations remain open. Downstream
Tasks0038/0040/0036 retain their existing order and waiting status.
