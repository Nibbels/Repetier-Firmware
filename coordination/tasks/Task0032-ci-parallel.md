# Task0032 — complete board replay parallelization (S3.128)

## Qualified inputs and merged scope

[PR #130](https://github.com/Nibbels/Repetier-Firmware/pull/130) contributes
both commits `29729da12b7fad919cd7736d6a123152ce108a0b` and
`e861a9b03fcd073aa808401460c5a64cd6d6cb3a`, based on `54202ab9`.
The latter fixes fresh Python test subprocesses with `-B`, preventing bytecode
from invalidating the clean source capture. Its tested PR merge `70f12dc4`
passed Canonical #1840, Native/CMake/pair #276 and Supplemental #796.
Their full measurements and retained input identities remain in the PR.

The integration parent `2b028d46959d7bb91225b1bfb8d568a9c2476af3` adds the
qualified real G1 planner cases (S3.127, #1841/#277/#797). The merge retains
the complete PR netdiff and both PR commits as ancestry. It preserves:

- `replay_joint_planner` import;
- `planner_layout` import inside `replay_board`;
- `planner_layout()` in the combined DWARF gate;
- the entire `jointPlannerCases` result in its original field order.

The resolved driver is 35,605 bytes, SHA256
`9b75e31475b071da91c0aa6255d5a0f10da1e0d6ebedfe9f5b0ae29d3fd42450`.
Independent comparison confirms it is exactly the qualified PR driver plus
these four changes. All six preexisting helpers and the complete 15-statement
board body are AST-identical to the integration parent after wrapper-only
context substitution. Workflow and new test match the PR bytes exactly.

Each spawned process owns one board's interpreter, hooks and mutable layouts.
The validated input archive is read-only. Parent validation, per-board
hash/layout gates, every case and assertion, deterministic board/result order,
and the complete report schema remain. The default CLI is serial; only the
canonical workflow requests `--jobs 4`, capped by available CPUs and boards.
Only the parent atomically publishes a complete report after all workers pass.
A failed rerun removes a stale result and propagates worker errors.

## Validation and precise limits

The actual process test passes locally: fresh-process isolation, forced
out-of-order completion with ordered output, serial compatibility, exception
and process-exit propagation, atomic publication/cleanup, invalid counts and
stale-output removal. Canonical host discovery includes this test automatically.
No firmware, interpreter, fixtures, case assertions or workflow triggers change.

Exact integration SHA `18f79ad84a78be750eadb2295366026fb4eeb90d` passed
[Canonical #1844](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47230882896),
[Native/CMake/pair #280](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47230883626)
and [Supplemental #800](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47230882886),
all attempt1. All40 final image/recovery files are byte-identical to S3.127.
All four COMPLETE board objects are exactly equal, including all eight
`jointPlannerCases`: no board fields were removed or normalized. The independent
raw planner audit passes again. A73/P0, IRQ, transport, resource and native/CMake
comparison results also retain their non-provenance contents. Candidate SHA and
the four known temporary disassembly paths differ only at explicit provenance
locations. The complete comparison and byte-retained inputs are recorded under
the [immutable S3.128 package](https://github.com/Nibbels/Repetier-Firmware/blob/9436d1a14f8945ed1bfce6667856c09220a84606/task0032/2026-12-04/ci-parallel-s3-128/README.md).
Its1002 checked members and802 Git-bound source files preserve the full inputs;
retention verification independently repeats all40 image and complete-board comparisons.

The PR's hosted observations were 25:35 to 16:57 canonical and 26:06 to 17:22
native overall; its controlled serial/parallel replay was 19:09.785 to 5:21.308.
Those measurements belong to the PR input without the newer planner cases.
The newer integration's observed complete jobs are23:17 to17:29 canonical and
23:53 to18:05 native:348 seconds less each. These hosted observations are not a
controlled benchmark. This changes qualification execution cost, not the
supported firmware domain or admission policy.

All Task0032 C–H requirements remain. `releaseProof=false`; FLASH FORBIDDEN.
