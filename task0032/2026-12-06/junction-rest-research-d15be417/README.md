# Task0032 — exact rest-junction specialization (independent research)

## Current resumption
1. Goal: reduce junction preparation cost without changing any selected endpoint rate or motion admission. This independent research scope does not include integration or coordinate/geometry work owned by #149.
2. Qualified experiment: exact pinned d15be417, [run #5](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47665639933), diagnostic head c96b4ab2113a9ad081b341801cf8d73780733315; 337627 valid host cases and 168 real prepared junction pairs pass exact equivalence. Artifact identities and full retained inputs/costs in manifest and cases.json.xz.
3. Secured: candidate and reproducer preserved here. Wide-product variant preferred based on measured paired gain; no production edits. Its isolated max stack is 15 B higher than reference. Whole-firmware linked resource and timing effect not yet measured.
4. Next: sole 0032 integrator decides adoption, integrates rest-only implementation with current source, qualifies entire image and task-specific tests; independent follow-up should target mixed/dense input and remaining largest cost, not duplicate #149.

## Measured result
The actual linked d15be417 fill exercise runs 200 decoded G1 commands on all four boards (eight zero-step cases). For each compatible tail junction at occupancy 3–23 the passive observer retains both complete 69-byte prepared slot snapshots, settings, actual selected exit/entry rates, and call intervals. RF2000 dense pattern: actual updateLookahead mean 8874.52 clocks; its two limitProfileSpeed invocations mean 4628.86 clocks. Six calls of quantizedProfileRate per junction, including two at zero. This is measured in the original full firmware, without ISR/parser work in the isolated fill fixture.

Three separately linked standalone AVR arithmetic programs use the same actual extracted jerk-limit body, same pinned GCC 7.3.0/Os/LTO and same original HAL exact floor root. Candidate variants replace only the two rest caps and final rate conversion. All 168 input pairs produce the exact reference rates and leave all other slot bytes unchanged. The standalone reference also matches the actual full firmware rate witness.

| workload (84 pairs each) | reference mean | specialized division mean | specialized wide product mean | wide mean saving |
|---|---:|---:|---:|---:|
| dense 8/6/2 step pattern | 8523.13 | 6944.85 | 6319.04 | 2204.10 |
| substep pattern | 7474.67 | 5994.43 | 5755.48 | 1719.19 |
| all 168 | 7998.90 | 6469.64 | 6037.26 | 1961.64 |

Wide variant faster on all pairs, min 1013 and max 2638 clocks saved. Division variant faster on all pairs, min 225 and max 2000, mean 1529.26. Standalone .text sizes 4408/4374/4424 B, max observed stack including entry PC 98/112/113 B, same .data/.bss. These are isolated linked measurements, not firmware resource deltas, global WCET or achieved serial throughput. Applying 2204 clocks to the earlier 35325-clock dense dispatch is a sensitivity of 6.24%, not a measured new end-to-end rate.

## Equivalence argument
All production callers of limitProfileSpeed in the pinned archived firmware pass anchor exactly 0. For finite positive inverse and positive maximum, quantizedProfileRate(0,inverse,maximum) is 0. The old gap is target^2, drop=2*a, and the admitted domain has steps >= 1. Old early return (drop>=gap or steps>(gap-1)/drop) is equivalent to exact drop*steps>=gap. A 64-bit product is safe: a<1024000000 and steps<=INT32_MAX give 2*a*steps<2^62. If energy<gap, it narrows safely to uint32_t and is the identical input to floorEnergyRoot. Keep the two binary32 products, same estimated probe, same exact plateau search and root. If no cap is needed, the target integer rate is already available. On a constrained cap compute the exact returned rate once. After the second cap, if its selected speed bits are unchanged, reuse the first rate; otherwise recompute it. The original if either rate is zero then both are zero remains unchanged. No altered jerk, acceleration, numeric, pacing or representation limit; no new per-slot state.

The sanitizer host experiment compares both candidate cap bit patterns to the old cap and quantized rate, and independently checks the allowed energy and the next representable speed for restricted cases (337627 valid tested samples, 96476 restricted, 241151 unchanged). This finite host sweep complements the mathematical equivalence and exact AVR pairs; it does not exhaust the input domain.

## Integration handoff to 0032
- Use [junction-rest-research.h](junction-rest-research.h), wide specialization, as implementation reference. Replace obsolete general production cap rather than retain two parallel runtime implementations. Before retiring a general anchored test, verify all actual current callers; keep historical oracle/coverage in tests or archive. Copy only the needed production specialization and two-cap rate reuse; templates exist solely to compare alternatives in this experiment.
- [junction-rest-bench.py](junction-rest-bench.py) constructs exact-source baseline and both variants, verifies the source archive, and measures the paired arithmetic. [dense-g1-prepare-linked.py](dense-g1-prepare-linked.py) captures inputs. They require the original pinned checkout and toolchain (see preserved workflow); do not merge the private workflow. [cases.json.xz](cases.json.xz) retains every selected pair and observed result for re-evaluation even after Actions expiry.
- Reconcile against current MotionNumericDomain.h, MotionPlanner.cpp and the source-pin/replay contract; verify the full linked firmware change on all four boards, including all rate boundary tests, actual planner/queue/E replay, stack/P0/IRQ and native/pair checks. In particular evaluate +15 B isolated stack in final-image context. No claim of production qualification, no parallel merge, no flashing.

## Fixture corrections
#3 passed capture but correctly rejected Arduino #line marker before benchmarking. #4 passed host checks and reference compile but the empty .data standalone program lacked normal CRT symbols. #5 adds an initialized byte outside the measured function, uses the unchanged interpreter, and passes. No assertion weakened.
