# Task0032 S3.130 — exact documentation follow-up qualification

Candidate: `ac939aee967ff36c433a3123f443fc5f7c7930bf`, parent
`651183640c70504711ed20f7461d340f3c19f332`. The sole source-tree change is
`coordination/tasks/Task0032-tool-motion.md`; all firmware, tools, tests and workflows
are byte-identical. This package records the candidate's own completed push runs.
It does not relabel the parent's runs as candidate runs. `releaseProof=false`.

## Exact gates and original artifacts

| Gate | Run | Attempt | Outcome |
| --- | --- | --- | --- |
| Canonical #1850 | [47242433055](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242433055) | 1 | success |
| Native/CMake/pair #286 | [47242432919](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242432919) | 1 | success |
| Supplemental #806 | [47242432990](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242432990) | 1 | success |

Original Canonical artifact `15794073293`: 52,756,617 bytes, SHA256
`a04f82dc41084aca10bbaaf2ba25d93c6d1a78a746edb7e04c3551e381794589`.
Original Native artifact `15793102203`: 26,924,435 bytes, SHA256
`09273dc1b813dedbea3fded61add560a953e5e9aa12c5d0830f681ce48cc9d12`.
Sizes and digests were verified against GitHub metadata and downloaded bytes.
Complete final job logs, run/job/artifact metadata, and the two small Supplemental
original ZIPs are retained. Build summaries have no failures. All four Native pair
results are resolved and bind the exact Canonical artifact digest.

## Verified transfer

All 24 Canonical and 16 Native ELF/EEP/HEX/bootloader/recovery image files are
byte-identical to the parent's original artifacts. Both sides were read and
compared directly. All four complete Advance board objects, including the eight
existing G1 planner cases, are exactly equal, without removing any field or
normalizing any value. Every top-level report difference is enumerated in
`comparison-ac-to-651.json`. The full Advance report differs in exactly five
string values: candidate SHA and four disassembly-file hashes. The disassembly
and map files themselves contain build-directory provenance changes and are
retained as candidate bytes, not claimed identical.

The 306 actual-source host cases and 38 explicit absent-tool cases pass again.
The ten Direct and four cache-reset cases are totals across the four boards.
Their exact sources and firmware images match the parent's complete retained
reproduction. Raw Flash remains 244662 / 251116 / 251120 / 246982 bytes, and
static SRAM remains 5779 / 5743 / 5861 / 5758 bytes in RF1000 / RF2000 /
RF2000v2 / RF2000-X44 order. Padding remains 256 bytes per board. Resource and
conditional stack fields are recorded in `audit.json`; no additional global
stack, cooldown, service or hardware conclusion is made.

## Permanent dependency and reconstruction

This is a compact exact-byte transfer, not another full copy of identical images.
It depends only on the immutable [S3.130 parent package](https://github.com/Nibbels/Repetier-Firmware/blob/4861e527f547f2e55dc9365494bd97a593c53d76/task0032/2026-12-04/microstep-s3-130/README.md).
Its reconstructed ZIP SHA256 is
`171c859bc6d0cd21890c5c0e42259d02f10ecae6dae238a162f4e4451c2573e2`.

1. Obtain and run each package's `reassemble.py`, checking its part hashes.
2. Extract the parent ZIP to a directory called `microstep-s3-130`, and this
   transfer ZIP to `microstep-s3-130-ac`.
3. Run:

```sh
python3 -B microstep-s3-130-ac/materialize_transfer.py \
  --base microstep-s3-130 \
  --transfer microstep-s3-130-ac \
  --out materialized-ac
```

The materializer verifies the immutable parent manifest and every input/output
member's SHA256 and byte length. Its 1,410 materialized members comprise 1,294
unchanged members reused from the parent, 115 newly retained members, and one
full Advance report reconstructed by exactly five recorded literal byte
substitutions. Each substitution must occur exactly once; the resulting complete
report must equal the original candidate report's hash and length. No JSON
serialization or normalization is involved. The result includes all 807 exact
Git source files, raw Git commit/tree objects, selected original CI members,
complete artifact inventories, and provenance. The materialization was executed
successfully before publication; its compact result is retained.

`build_ac_transfer.py` and `compare_ac.py` record the construction and independent
comparison procedures. Their original scratch paths may be adjusted for local
reproduction. The optional original-ZIP comparison requires the four separately
identified Actions ZIPs; the retained materializer has no Actions dependency.

## Scope

The initial Actions start delay and official incident context are recorded in
`ci-delay-0117.json`. The public incident is context, not proof that it caused
these specific delays. Final exact-SHA gates subsequently completed successfully.
The original S3.130 narrow E lemmas remain available in the parent package. Initial
E arming, reset/reactivation, complete arrival/service closure, and hardware
validation are not established here. `releaseProof=false` remains unchanged.
