# S3.128 — CI parallel integration retention

Rechecked on 2026-12-04 after the prior checkpoint named an archive path that
was not present. This package repairs that durable-evidence gap. It does not
repeat the merge or change the firmware.

Candidate `18f79ad84a78be750eadb2295366026fb4eeb90d` is qualified by exact push
Canonical #1844 (47230882896), Native/CMake/pair #280 (47230883626), Supplemental
#800 (47230882886), all successful attempt 1. Baseline is S3.127 `2b028d46`,
Canonical #1841, Native #277, Supplemental #797, also successful attempt 1.

The audit reread all four original artifact ZIPs and verified all forty final
image/recovery files by byte comparison: 24 canonical and 16 native. It compared
all four COMPLETE Advance board objects, including all eight planner cases,
without deleting or normalizing fields. All are exactly equal. The raw before
and after reports and before/after image files remain inside this package.

`comparison.json` enumerates every JSON report difference, rather than silently
normalizing it. The differences are candidate/source/archive/map/disassembly
provenance. `original-artifact-members.json` records every original artifact
member identity, retained or otherwise. This selected package is not an
original GitHub artifact ZIP. Whole original ZIPs were read during the audit.

`source/` is the complete exact candidate Git snapshot, bound by raw commit and
tree objects plus every blob SHA-1 and SHA256. `provenance/` preserves completed
run, job, step and artifact metadata. The standalone retained verifier checks
hashes, source identity, complete board equality and all forty image pairs.
The original-ZIP comparator is also preserved for future reruns with those ZIPs.

Observed complete canonical job time was 23:17 to17:29; native23:53 to18:05,
348 seconds less each. These hosted observations are not a controlled benchmark.
Release, global arrival/service/mechanical proofs and hardware acceptance remain
open. `releaseProof=false`; no flashing or release authorization.
