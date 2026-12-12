# Task0032 — selective CU070 progress, 12 December 2026

## Current checkpoint

Prepared by the sole Task0032/0039 integrator on `ai-firmware-review`, following the owner's request to bring in individual ready CU070 cleanups/commits while the broader planner project continues. The preceding qualified firmware is `5ce2dcd4bb47d3b40bd28add8c94e05725445b3d`; the reviewed documentation-only base is `9f3c5423ca211d2cc5f78f8028928042228e3cdd`. The new exact integration is **not yet qualified**. Repair any failed gate before further functional integration.

## Selected source and scope

| Source | Disposition |
| --- | --- |
| CU070 `60232eb5c3197d85974d5314ce7b214894c65c26` / PR260 | Already a Main ancestor; no missing commits to merge. |
| CU070 `85b1cafb1624dc10bb0184b59482cc177ff94013` / PR261 | Already a Main ancestor; no missing commits to merge. |
| TS-03 disposition `6e4dc5ad965cc60a9f0a0766f9ee17316c7dac6e`, implemented in `fd29833a6e9cf1c2168ce16410ca045efc53bc56` | Remove only the redundant `StrainGauge::zeroOffset()` alias and migrate its nine test calls in three existing fixtures. `effectiveZeroOffset()` already returns the same field and remains the one API. The DMS event/runtime changes in that merge are excluded. |
| Task0044 `251ec7194510c10d44b9be3fdd94fefb33d5b437` | Select only MotionPlanner.cpp/.h: snapshot the mutable previous length under a first occupancy guard, compute the pair without blocking the published tail, then recheck occupancy and publish its endpoint under a second guard. The two-file diff against current Task0044 head `fe564f6ec5e4d9ab8485a0d8e36f1644fe5f2fe4` is identical. |

Only three production files change. No GRID/REPEAT, slot layout/capacity, extended braking suffix, executor change, DMS event delivery or Task0043 controller installation is included. The planner part is a functional concurrency change, not a pure cleanup. No Flash/SRAM saving is attributed to the unused inline DMS alias. The larger Task0044 runtime still needs its own complete qualification and intended Task0043 composition.

## Pair-planner review

The foreground is the sole slot producer. `updateLookahead` and the numerical helper do not invoke foreground service callbacks. During their calculation Timer1 can only shorten the published queue; it cannot refill or reuse a slot. The inspected Task0043 head `2a40acc0221a3737e62698d74b36235c8340bffd` adds no writer to the pair planner's immutable geometry fields.

The previous `stepsRemaining` is the mutable multi-byte exception and is copied under the first IRQ mask. The other multi-byte inputs (`fullSpeed`, axis speeds, inverse speed, acceleration and maximum rate) remain unchanged until foreground reuse. Byte changes to the active move cannot authorize a stale result: if the previous tail has entered either reserved position, the second `count >= 3` check fails. The new start is reset to zero and the old tail's exit is not written. If the second count still passes, the same tail is outside the active front and reserved successor.

Timer1 motion-fault latching inhibits output; queue discard is deferred to the foreground. Thermal/transport/Stop/DMS queue discard is likewise foreground-only. PWM panel fast action affects the separate direct owner. Reset does not return to the interrupted planner. No callback or asynchronous queue refill invalidating the count argument was found in the reviewed composition.

The existing executor still requires an actual published suitable successor before using a positive exit. A successful planner commit followed by delayed successor publication therefore retains the existing stop-only fallback. Numerical jerk/braking formulas and the queue's 24 physical slots are unchanged.

## Regression and linked evidence

Existing DMS regressions on the new sources: `pause-sense-offset.py`, `task0043-cmp-homeaxis.py` and `task0043-epoch-reopen.py` PASS. Homing failure/zero values, reading counts, pressure and independent expected offset checks remain; redundant checks of the identical alias are removed.

The actual-source pair oracle passes 20,000 pairs, including 14,306 positive joins and 5,714 primary-axis swaps. Its independent numerical reference is unchanged. The existing wrap/barrier coverage is supplemented by 192 retirement interleavings: all 24 ring positions, interruption after the first snapshot or during actual pair arithmetic, and counts 3→2, 4→3, 3→1 and 3→0. Active/retired cases also alter direction and remaining steps. Source-level monitors require both protected count reads and publication only after the second admission. Three compiled negative controls reject a missing second count, missing second mask and missing discarded-entry reset.

The bound G1 observation now uses the explicit `pair-snapshot-commit-v1` schema. It distinguishes the first protected selection from the second protected publication decision and records justified early-return barriers. Both actual endpoint bytes and END_FIXED must share the second continuous IRQ mask; C++ source order alone is insufficient. A current report cannot omit or downgrade its schema: known historical observer hashes require the old MotionPlanner source, while the current observer requires the reviewed new source. Original CPU reads are forwarded exactly once, with extra observations taken only from the emulator's existing state.

Targeted local diagnostics pass: 77 queue ownership/lifecycle and 20 count-gate negative controls, 7,168 heterogeneous slot goldens plus 27 negative cases, timer-commit checks with 35 raw negative cases and two reader-composition controls, 10 pacing/source-schema controls, and the arrival envelope over 160 manifests/40,960 windows with three counterexamples. A separate read-only review found no remaining blocker in the two-guard protocol; it caught a long-gate function-end boundary that is now fixed and negatively tested. Exact-image execution below remains necessary.

Independent consumer review found one additional current source pin in `task0032-refill-arrival.py`. Only its MotionPlanner.cpp hash changes. The conservative arrival lemma already allows any rate in [0, vMax] and nonnegative delay, while geometry, nominal Bresenham/ECMP stores and the energy-period floor remain unchanged. This narrowly justifies that lemma's rebinding; it does not transfer queue phase, actual join admission, profile timing or service bounds. The archived #1436 `planner-linked-window.py` source/topology pins remain untouched. Existing scan-motion-policy (4,665 cases), step-errors, epoch-owners and first-layer-tag (60 streams and boundary cases) replays also pass.

Exact Canonical, Native/CMake/final-pair and Supplemental evidence, actual source/image identities, resource differences and any justified retained reference will be added after the integration run. Existing P0/global IRQ, stack, sustained throughput, E and physical/release obligations remain open.
