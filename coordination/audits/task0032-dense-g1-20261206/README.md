# Task0032 independent G1/Junction research

## Current resumption

1. **Question / acceptance:** how much of the real junction cost can be removed with an exact rest-only limiter? Compare reference, division and wide-product research variants on actual prepared pairs, independently check exact float boundary/rates across broad and short-segment host samples. Capture actual firmware call costs and all before/after fields. No production writes or merge by this diagnostic.
2. **Last qualified measurement:** exact d15be417 image, [diagnostic #2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47660786250), 200 G1, eight zero-step, [archive 454c3d0a](https://github.com/Nibbels/Repetier-Firmware/tree/454c3d0a9e346fcde7a33fba516302744a2c8757/task0032/2026-12-06/dense-g1-preparation-d15be417). 0032 #149 owns coordinate/geometry profiling; avoid duplicating its work. Main and PR143 are integration owner's responsibility.
3. **Secured since:** isolated junction capture + rest-only alternatives. No changed Repetier/ source. The rest constraint always uses anchor 0 in the pinned production calls. Candidate reuses computed endpoint rates and checks the identical binary32 plateau, with either the original divide gate or exact 64-bit product. Same actual jerk-limit source in all isolated builds. All benchmark results are pending.
4. **Next:** inspect CI, fix fixture errors without reducing correctness assertions, compare timings/stack/code size and transfer only a demonstrably worthwhile candidate to 0032. Keep full transport/service qualification separate. No hardware/flash/release authorization.

# Task0032 private dense G1 preparation diagnostic

Pinned exact already qualified PR143 tested merge d15be417fe098cf3af739abcb4bed963478029b9, canonical #2032 artifact 15991670595, independently verified ZIP SHA256 26a4df1a39555fae2d8cef5e16a38233d3dc64874c396a88e3060f16a09cece7. Source branch base 09de75ee has identical tree. No production changes, no rebuild of known images, no parallel production owner. The two ongoing main/PR qualifications are independent.

Question: how much own linked CPU does the real decoded G1 dispatch require at each warm queue occupancy, including actual tail lookahead and no-motion fractional target commits? Acceptance: all 24 occupancy classes, real queue publications, independently derived XY/E counts and E carry; no output, old slot overwrites or physical pulses in the isolated preparation run. Two declared synthetic geometries, one with eight X / six Y / two E steps and one with fractional step targets; explicit Binary V2 frames retained for follow-up. At this stage no simulated concurrent IRQ or serial parser and no physical motion, no claim of actual sustained wire throughput or release. The existing linked warm one-command and older dense credited evidence are complementary; a later coupled actual RX/ACK/pulse replay remains necessary. This task-private workflow is only for the otherwise unsupported diagnostic and will not be merged into the production workflows. Keep failures and fix fixture assumptions rather than weakening checks.

M3912 and host qualification proof: https://github.com/Nibbels/Repetier-Firmware/tree/459734d4642042869498a7c3f4e35d544fc9db12/task0032/2026-12-06/m3912-qualified-d15be417

Main 91957a22 (#142) actual push #2034/#470/#990 and refreshed M3912 8bf2566a #2035/#471/#991 are the active integration owner's lanes. No writes to those refs in this diagnostic.

Diagnostic #1 (47660650587) downloaded and verified the pinned ZIP and reached RF1000 measurement initialization. The substring symbol lookup found both the exact callable symbol and its ::__c flash-string label; switch to exact name and verify code membership. No actual G1 result yet; no weakened assertion.

Diagnostic #3 (47665243008) passed the actual-image preparation capture and AVR toolchain installation, but stopped before the comparison on the extra Arduino #line marker. Retain the exact archived SHA256 for all four sources; require precisely the generated first line and byte identity of the remaining checked-out source. No candidate result yet.

Diagnostic #4 (47665452267): exact source verification passed. Host sanitizer/reference/adjacent-float check passed 337627 valid cases (96476 limited, 241151 unchanged). Reference isolated AVR build succeeded; common Image loader stopped on __data_start absent for a wholly zero-initialized .bss benchmark. Force one initialized byte used outside benchmark, so the standard CRT emits the normal .data symbols. No interpreter change and no weakened correctness assertion.
