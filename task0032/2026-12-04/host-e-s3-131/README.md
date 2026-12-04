# Task0032 S3.131 — qualified host-G1 extrusion replays

Exact candidate: `58d3cee774b2fbb86f8279124ae70f1d27a68e18`, parent
`ac939aee967ff36c433a3123f443fc5f7c7930bf`, tree
`e49fbaa2a660426ac52bc3291a7752678db26632`. The 15 changed paths contain only
tests, observer tools and Task0032 documentation. Firmware sources are unchanged.
The package retains all 809 exact Git source files and 30 raw Git tree objects.
`releaseProof=false`.

## Exact push qualification

| Gate | Run | Attempt | Outcome |
| --- | --- | --- | --- |
| Canonical #1853 | [47246711800](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47246711800) | 1 | success |
| Native/CMake/pair #289 | [47246711822](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47246711822) | 1 | success |
| Supplemental #809 | [47246711766](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47246711766) | 1 | success |

Original Canonical artifact `15800690527`: 57752368 bytes,
SHA256 `82472f2015514be41fe0b898fbbc77903ddfd0d44393d56e239184eeb9a9bae5`.
Original Native artifact `15800430714`: 26924605 bytes,
SHA256 `6fab197ac25bb015f3705589a7df0a2061b8546ef93a6a7c20cbcfc3a83c6648`.
Both complete downloads match GitHub's artifact size and digest. Final run/job/
artifact records and full Canonical/Native logs are retained. Supplemental has
two successful jobs and 28 workflow-selected skipped jobs; both original small
ZIPs and the two successful job logs are retained. The step-summary endpoint
continued to expose stale pending/in-progress rows even after completion; these
observations are retained and are not treated as final failures. Final run/job
conclusions, completed logs and artifact results establish the gates. Build summaries have no
failures, all four Native pair results resolve, and the pair binds the exact
Canonical ZIP digest.

## Complete comparison

All 24 Canonical and 16 Native ELF/EEP/HEX/bootloader/recovery files are byte-equal
to exact ac; ac was already byte-equal to qualified 651. Both sides of all 40
comparisons were read. Each complete previous Advance board object is unchanged
after removing only the new `jointPlannerExtrusionCases` field from the candidate
object. No previous field was dropped, rounded or normalized. All eight previous
G1 planner cases remain in those unchanged objects.

The new field contains four cases per board, 16 in total. Every complete hosted
case object equals its pre-integration run on the exact #1849/651 images. All 114
observer source hashes in each of those four pre-integration reports match the
published S3.131 source snapshot. The comparison procedure and full report
difference inventory are retained as `compare_s131.py` and
`comparison-s131-to-ac.json`.

The remaining report changes are classified in
`report-difference-classification.json`. Every numerical, P0 or release-flag
change is checked explicitly. The 119 remaining JSON changes are 31 candidate SHAs, 80 recorded artifact/input digests and eight observer source hashes verified against both exact source snapshots. There are no unclassified, numerical, P0 or release-flag changes. Eleven changed host members comprise six exact temporary-directory substitutions, one candidate SHA, one measured test wall-time value (0.069 to 0.072 seconds), the added refill command/report, and 32768 added old-equality outcomes. The new finite refill report records 160 manifest, 20480 subwindow, 20480 terminal-prefix and three counterexample controls, with its admission/service/hardware/release scope flags explicitly false.
The exact hosted suite again passes the 306 actual-source microstep cases
and 38 explicit absent-tool cases. Its linked check retains ten Direct plus four
cache-reset cases in total across all four boards. The new host-test output is retained in full.

## Firmware resources and limits

| Board | Raw Flash | Padded Flash | Static SRAM | Boot-boundary free |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 244662 | 244918 | 5779 | 9034 |
| RF2000 | 251116 | 251372 | 5743 | 2580 |
| RF2000v2 | 251120 | 251376 | 5861 | 2576 |
| RF2000-X44 | 246982 | 247238 | 5758 | 6714 |

All values are bytes and unchanged from 651/ac. Recovery padding is 256 bytes on
each board. The existing conditional IRQ/P0/foreground diagnostics are unchanged.
`audit.json` additionally preserves the explicit S3.130 deltas versus 46db48fa;
it does not convert finite local frame measurements into a whole-system stack
guarantee. The Task0032 `releaseProof` flag remains false.

## Exact-byte retention and replay inputs

This compact transfer depends on the immutable [full S3.130 package](https://github.com/Nibbels/Repetier-Firmware/blob/4861e527f547f2e55dc9365494bd97a593c53d76/task0032/2026-12-04/microstep-s3-130/README.md).
That reconstructed ZIP has SHA256
`171c859bc6d0cd21890c5c0e42259d02f10ecae6dae238a162f4e4451c2573e2`.
The separate [exact ac transfer](https://github.com/Nibbels/Repetier-Firmware/blob/9b6e530a73270cec28e0cf4e4ed99abeebd8ea22/task0032/2026-12-04/microstep-s3-130-ac/README.md)
records its own completed runs and byte comparisons; it is not required by this
package's materializer.

After running the two packages' `reassemble.py` scripts and extracting their ZIPs:

```sh
python3 -B host-e-s3-131/materialize_transfer.py \
  --base microstep-s3-130 \
  --transfer host-e-s3-131 \
  --out materialized-s131
```

The materializer verifies the immutable base manifest, every reused input, and
the SHA256 and byte length of every output. It produces 1437
members. 1276 are reused unchanged, 160 are stored
as candidate bytes, and one complete Advance report is reconstructed by adding
the exact 16 new cases and its separately retained top-level provenance.
The report's original key order and the original writer's JSON layout are
preserved. Before publication the complete reconstruction was run and compared
byte-for-byte/hash-for-hash with the original report: 305286616 bytes,
SHA256 `5b67fd03179ee1b807f37d2c1aa9ea4914ff24874db6123af00846664dc709fe`. This storage technique does not remove fields from
the archived report or weaken the separate complete-object comparisons.

The result includes selected original CI members, all image/disassembly/map/
configuration inputs needed by the linked drivers, all raw reports, full
artifact-member inventories and the complete exact source snapshot. It contains
the source and input data needed to repeat the hosted linked replays; no firmware
was rebuilt to create this archive. The retained comparison constructor uses
explicit original-ZIP paths, which may be adjusted if those original ZIPs are
available. Materialization itself requires no Actions service or unexpired URL.

## Additional narrowly scoped 651 evidence

The four complete pre-integration reports and their dataset auditor are retained
under `preflight/`. `preflight/witness651/` retains the passive old-match context,
the actually executed instrumentation, a portable form, complete case, log and
receipt. Replacing the measured case in the original RF2000v2 report leaves the
complete report byte-identical, SHA256
`85083b61a7c1106f4a7e4804abf2c120bd5450d315c1c4e837ba59b49728e6a6`.
This is a natural idle rearm through `startTimer`, with zero cooldown already
before the zero branch and positive direction. It does not settle initial
arming/reset safety.

`linked-followups/` retains the exact 651 arm/reset/release source-state table
and the narrow instruction-prefix/second-match analysis. The RF2000v2 Tool0 own
prefix records rise 116, fall 147, TCNT store 185, OCR store 189, W1C 191 and RETI
232 cycles from the first vector instruction. The H1/H2 conditions are explicitly
conditional; jointly reachable masking, predecessor-edge spacing and hardware
semantics remain open. These files are local static/finite evidence, not extra
hosted gate results. No new firmware-defect, all-state service, initial-arm/reset,
global arrival or final release claim is made. `releaseProof=false`.

## Continuation handover

The current qualified code HEAD is
`58d3cee774b2fbb86f8279124ae70f1d27a68e18`. PR #130 / S3.128 parallel replay
integration is already complete and qualified; do not integrate it again.
The S3.130 microstep persistence correction at 651 and its exact ac documentation
follow-up are also complete, with immutable archive receipts linked above.
This S3.131 package adds the completed 16-case qualification and preserves the
full existing comparisons, source snapshots and narrowly scoped follow-ups.
The final archive receipt together with the exact live CI runs is the binding
continuation record. No additional main-branch documentation commit is needed
merely to restate those CI statuses.

The next concrete proof question is Timer0 initial arming, reset and reactivation:
use `linked-followups/start-timer-states-651.{md,json}` to establish the actually
admissible entry states and the relation to the previous physical E edge. Then
resolve whether the coupled masking conditions in
`linked-followups/start-retained-second-match-651.md` can occur on one real
execution path. The own-instruction prefix supplies conditional timing operands;
it does not establish simultaneous H1/H2 reachability. Do not substitute the
already closed fresh-epoch induction step or the passive idle-rearm example for
this missing initial/reset/reactivation argument. Task0032 obligations C–H remain
open and `releaseProof=false` remains in force.
