# Task0043 — actual M3912 motion-context coverage replay

Research only, 2026-12-07. [Roadmap](adaptive-sense-offset-roadmap.md), [combined observation](adaptive-sense-offset-combined-observation.md), [prime geometry](adaptive-sense-offset-prime-stage-geometry.md). Inputs pinned to research HEAD b2a92192057dcf76ccd1fa0f7c7cefa0aa5cfcf7, synchronized production 812a35b0. Production ownership remains Task0032. No hardware, active regulator, raw history or protection changes.

## Decision and observable acceptance

Before designing new per-slot metadata or a continuous-motion owner, measure whether the existing motion path supplies a useful fraction of uninterrupted rate windows at all. The original combined E/ADC replay uses a synthetic demand stream and a supplied context epoch; it cannot establish that the real M3912 planner produces usable plateaus. A mean E count cannot distinguish steady feed from an equally sized stop/burst. Timer0 temporarily stops its compare when the debt is empty even during normal low-rate motion; treating every such stop as a motion fault would discard valid observations. StepExecutor publishes both completed boundary rate and next armed energy, but admission retries return before the new completed-rate publication. A nonzero rate or active queue pointer is therefore not a sufficient continuity witness.

[New replay](../../tests/task0043-motion-context.py) reuses the actual [M3912 motion replay](../../tests/start-line-motion.py) and all its original assertions. A private overlay adds a count of actual lead writes (including nonzero lead cleared by clearSteps) to the extracted E owner. It inspects every ideal Timer1 interval around the actual dispatch and independently checks physical primary XY edges and nominal/motor ledger equality. This is test-only instrumentation, not a chosen shipping field or another step executor.

Compare nested admission counts at 125ms or longer, aligned to ideal Timer1 boundaries, maximum 200ms:
- Mean actual forward physical E pulse count in 1350..1650 um/s at the fixture's 280 E steps/mm, no reverse pulses. Exact integer arithmetic, fixture clock, no ADC jitter.
- All intervals are admitted actual queued positive XY/E (physical primary step, ledger/unchanged Z, no pause/skip/direct/overtravel/inhibit and clean session); completed boundary is not assumed to be the requested feed.
- Strict exact cruise: every interval completed and armed rates equal the actual cadence target and squared armed energy, with a matching Timer1 delay; rate remains equal across the whole window.
- Strict cruise without any lead write, and separately the cost of requiring unchanged queue slot index instead of allowing an uninterrupted join.

Ordinary complete, Play, full-queue pause/park/resume and low-queue pause/park/resume fixtures are executed with all existing geometry, E accounting and next-G1 checks. Preserve equal-count synthetic negative controls for stop/burst, transient lead change and invalidated session, and a positive join across a changed slot. A zero strict yield is a result, not a test failure. The original positive strict-window assumption was disproved by #2531 (see below). Keep the original strict gate as a reported diagnostic, require actual nonzero pulse activity and exact independent E balance, and also report signed net-rate coverage and reverse-containing windows. Report counts for each scenario, no asserted hardware coverage. Exact rate band/window durations are illustrative experimental constants, not selected product settings.

## Limits and next step

The fixture uses ideal compare time, safe temperature, two tools with T1 selected, no changing ECMP/bed correction, no real ADC or DMS process, no actual AVR latency. Before/after snapshots do not prove all context transitions between actual ISR/foreground service; fixture-owned pause/skip flags are a negative-control oracle, not proposed production API. Every individual lead value change is counted at its actual header owner write; independent protection is untouched. The test only measures the existing one-line prime scenario; staged speed-only profile, true acquisition brackets, force settling and continuous context latching are still open. Do not equate exact cruise with material delivery. No new per-slot data or ISR work selected by this experiment. If the strict proof leaves too little useful coverage, compare restricted multi-slot observation and a bounded stationary-rate band before choosing further complexity. Real-source replay needs canonical CI execution; no result claimed until the output is inspected.

## First canonical attempt and narrowly scoped repair (2026-12-07)

Synchronized PR head [382323d2](https://github.com/Nibbels/Repetier-Firmware/commit/382323d2b90c28ce8f5c1a09af0784cf2fdd8fdb), tested merge 74894da0c6d160db199a7f29cb1db67596f7ae5a: [canonical #2515](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47884820238) failed only host/task0043-motion-context. Downloaded evidence [artifact 16088344728](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47884820238/artifacts/16088344728), archive SHA256 5865e7fa8c4eb8601a332fe1b126ee5e129b2407b4e185c40224db08932900aa as logged by Actions; summary.json identifies that exact merge and single failing host test. Diagnostic in host/task0043-motion-context.txt: capturePrimeContext() called the actual extracted non-const PrintLine::isBlocked() via const PrintLine*. Retain the real accessor and all motion-context predicates, change only that test pointer to auto*. No production API or assertion changed. The new yield measurements are still pending. All six earlier Task0043 host logs in the same artifact passed, including ADC event oracle (60000 identical service visits), physical E pulse/interval tests, 4000 fractional E exact-oracle comparisons per fixture, three-knot/anchor and aperture rejection cases, prime geometry/producer (325 cases each for one and two tools), FWS1 and settings boundaries. The standard M3912 full, Play and two pause cases also passed. All four AVR target records are present; later linked checks were skipped by the failed host gate. Supplemental #1471 succeeded; native #951 was not yet completed when inspected. These are partial results, not full candidate qualification.

The previous test-only successor 044901de is reachable through 382323d2. The owner deleted its temporary branch; no work is lost. For the next actual-source replay, retain the original independent physical E/XY checks and evaluate the window yield before selecting the runtime witness. See [parallel source audit](https://github.com/Nibbels/Repetier-Firmware/pull/189#issuecomment-7491217002) on legitimate Timer1 CMP continuations, the destructive pause latch, E debt and applied-Z excursion.

## Second canonical attempt: zero strict windows is a real observation

[Canonical #2531](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47888210800), research head 8ace4a41c4d98236efdb726d0ff75afe901e6ea8, tested merge 9fa76b85742e486c22e7b816329666322c0c387c, [artifact 16091179232](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47888210800/artifacts/16091179232), archive digest ffe78d1e055d5bfcc310029ab47409530c9869b414576782b0fb6641ef035490 as reported by Actions. The const repair compiled; host/task0043-motion-context alone failed at reportPrimeContext(): assertion totals.mean for prime-motion-complete. The strict predicate required duration 125–200ms, no reverse pulses and physical rate 1350..1650um/s. This establishes zero windows satisfying that conjunction, NOT by itself the reason. The existing independent host/start-line-motion log passed: complete prime expected=2968, delivered=2968, debt=0, peakLead=45; Play and both real pause scenarios passed, including first G1. The four AVR records exist but later linked gates skipped. Do not equate this new test's false positive-coverage assumption with a production motion fault.

### Independent conditional constant-speed diagnostic

[Previous cold source-derived gain/lead calculation](https://github.com/Nibbels/Repetier-Firmware/pull/189#issuecomment-7491807301) shows 232 segments of 7 E steps and 168 of 8, 2968 total at the 106mm F15/E20 dual-tool fixture with .375 E remainder, XY=160 and E=280 steps/mm. At F15/A100, ideal lead 38..45 steps, 383 changed joins, longest fixed lead 35.044ms. The stricter no-lead-write gate cannot have 125ms coverage in that conditional full-speed case.

Extend the same actual source extraction with StepErrors::advanceQueued, ExtrusionOutput, physical E compare owner from HAL.cpp, and Extruder::timedStep; ideal exact Timer0 compare equality, E cap 25mm/s, all motors warm, no inhibit or changing ECMP/temperature, fixed full-speed XY primary cadence. No actual Timer1 planner, ramps, IRQ latency, DMS, ADC or material plant. Check exact conservation at every actual E compare and every admitted base/lead change, and drain to zero; all 12 cases deliver exactly 2968 net steps including lead unwind. C++11/O2 GCC 14.2.0 Wall/Wextra/Werror UBSan no-recover local PASS. Use the actual source from the tested artifact (Arduino first #line removed, Git blob hashes checked), and the [reproduction script](research/advance-pulse-quantization.py).

| F | Advance | Windows | Net rate in band | Strict no reverse | Reverse-containing | Max reverse/window | Total F/R incl. drain |
|---:|---:|---:|---:|---:|---:|---:|---|
|5|0|169|169|169|0|0|2968/0|
|5|35|169|168|168|0|0|2972/4|
|5|100|169|128|64|92|6|3237/269|
|5|250|169|101|0|155|12|3833/865|
|15|0|56|56|56|0|0|2968/0|
|15|35|56|55|0|56|8|3317/349|
|15|100|56|48|0|56|18|3839/871|
|15|250|56|45|0|56|51|5367/2399|
|50|0|16|16|16|0|0|2968/0|
|50|35|16|15|0|16|56|3840/872|
|50|100|16|15|0|16|182|5695/2727|
|50|250|16|11|0|16|253|7186/4218|

The table is a conditional ideal-motion counterexample, not the actual four-scenario M3912 replay yield. A100/F15: all 56 windows contain ordinary reverse edges despite no commanded retract; 48 remain in the illustrative signed rate band. A0 supplies an independent actual E-owner positive strict control at all three feeds. Reverse counts and bounded lead/debt disturbances are informative, but motor-coordinate displacement and mechanical reversal do not determine nozzle delivery or pressure settling. Do not disable Advance or authorize pressure samples based on a signed mean. Large oscillations at high A/F deserve investigation, not an automatic change to print-core policy.

Source Git blobs: StartLine.cpp ccd266f8562dda81e9178c51933a471593af587a; MotionPlanner.cpp 5bc332334fef4aeaefd0f3c936c9f3668f454003; StepExecutor.cpp d2dd1c6cae975f7d9a34a52d1660d198d8929f1d; ExtrusionPlanner.h f7b284ef6aed202c71d6ad13ed7949d158afabff; MotionNumericDomain.h 3240c66693606e7f815d75bd0b7f0b57ff43e773; HAL.cpp 925143c304f6fdae5b2f20a70bed79878818026b; Extruder.h 99964105da71738345471e34d2c5e42058ad0b3b; ExtrusionOutput.h 5cba82402763782639e5650346aacc4126f6c80e; PhysicalEClock.h 019e23630b036222c94c7871bf7ef2d587018693; StepExecutor.h df24310352dec5d850a6b1b61b4be51a906ab03c. The reproduction uses source and scratch output directories as arguments, generates the test-only C++ and runs it. It is not a new shipping executor or an additional mandatory CI workflow.

### Repair and new acceptance

Keep all original strict window metrics and the shared M3912 geometry/debt/first G1/pause checks. Separately count signed net-in-band, reverse windows, their intersection, and continuous/cruise/lead/queue-join yield with the net predicate. Add independent exact signed pin vs addSteps/clearSteps/pending ledger balance at every active ideal Timer1 interval and across the full prime session; assert observed pulse activity and complete ordinary-session pulse coverage. New synthetic reversal and stop/burst controls preserve strict rejection and continuous-context rejection even with an equal signed mean. Do not require a guessed nonzero strict (or signed) window count on a research trace; the independent positive actual-owner case and original positive/negative controls replace that unsupported assumption. No change to production source, actual aperture admission, ISR instrumentation, pause/stop, heater/DMS or history contract. The new actual-motion results are pending canonical replay. Next choose a bounded lead/debt/physical-direction witness only after examining those counts.

## Advance balance envelope: independent conditional experiment, 2026-12-07

**Question:** Can we bound the entire physical E-drive displacement excursion relative to admitted base/ECMP demand without recording every physical E pulse? Not the same question as material delivery, pressure stationarity or a suitable ADC acceptance limit.

In an uninterrupted accounting epoch (no debt discard, tool or calibration change), define q=pendingSteps-leadSteps, B=accumulated admitted base/ECMP steps and P=accumulated signed physical E edges (forward minus reverse). A completed lead publication changes pending and lead equally; admitted base increments q; an actual signed pulse reduces q by its signed direction. Thus for any subinterval a..b, P(b)-P(a) = B(b)-B(a) - (q(b)-q(a)), and the absolute deviation over every subinterval of an aperture is bounded by max(q)-min(q) over that aperture. Equality of endpoint q proves only endpoint balance. This identity does not require the physical pulses to be unidirectional. Do not equate signed E displacement to deposited material, or derive the physical force envelope from this kinematic bound alone.

Between demand transactions, with fixed lead and no reset/discard, the real Timer0 E owner can move pending only toward zero (or leave it unchanged), including a permitted reverse and a direction-change delay. Therefore q is monotone between those transactions. Sample q at both completed sides of admitted base/lead changes and at aperture endpoints: under these conditions those samples suffice to reconstruct the exact extrema, without a new observation call at every Timer0 compare. A lead publication must be treated as one coherent transaction: sampling between its lead store and matching pending publication is incorrect. A real firmware implementation must establish masking/ownership and all effect sites including direct motion, discard, inhibit, ECMP, pause, nested interrupts and session invalidation; the host experiment does not authorize or cost an ISR change. A scalar q envelope alone does not bound reverse pulse frequency or local nozzle pressure.

### Reproduction and local results

[advance-balance-envelope.py](research/advance-balance-envelope.py) reuses the already archived exact generator (Git blob d6e6b305c31da4ca31d668aec742ff70b1abeb5b). The new script is Git blob a8bf7e070e5a3bd7a26fbb9c1d0249572d4b0095, verified byte-identical to the local executed file. Same pinned firmware blobs as above; source recovered from #2515/#2531 evidence with generated first #line removed. GCC 14.2.0, C++11/O2, Wall/Wextra/Werror, UBSan/no-recover. All 12 actual E-owner conditional constant-cadence cases passed; 964 full windows plus 12 residual line intervals. The independent every-transaction oracle asserts q=B-P after every admitted base/lead change and Timer0 compare, then checks the window endpoint identity. A second observer samples only demand boundaries and window endpoints; its min/max agrees **exactly** with the independent oracle in every full and residual window. All existing direction, debt, admission and final 2968 net-step assertions retained. Reproducible complete stdout: 998 lines, SHA256 54b2bfb91418b8389760d6f5fb69788c76264efe8739042b7d8275e2916afd82 (same source/compiler/output buffering). The number of snapshots is a diagnostic operation count, not a measured runtime.

| F | Advance | Windows | Base band | Signed pulse band | Max q span after first window (steps) | Equal q endpoints but nonzero excursion, after first |
|---:|---:|---:|---:|---:|---:|---:|
|5|0|169|169|169|1|129|
|5|35|169|169|168|2|97|
|5|100|169|169|128|5|48|
|5|250|169|169|101|8|41|
|15|0|56|56|56|1|39|
|15|35|56|56|55|4|30|
|15|100|56|56|48|9|16|
|15|250|56|56|45|19|13|
|50|0|16|16|16|1|13|
|50|35|16|16|15|10|1|
|50|100|16|16|15|25|1|
|50|250|16|16|11|38|0|

For example, F15/A100 window index 8: 31293 ideal 4us ticks, admitted base 52 steps, physical forward=69 reverse=17 (net=52), qStart=qEnd=-38, qMin=-45, qMax=-36. The 9-step internal excursion is 9/280 mm = 0.03214mm in the extruder motor's filament coordinate, not nozzle Z or delivered filament. For F15/A100, first-window-inclusive max q span is 46 steps; after excluding only the first window (not a proof of settled material), max 9, min 7, and endpoint delta magnitude <=8. At F15/A100, 6793 demand-boundary samples versus 11174 every-effect oracle visits over the whole modeled line; exact extrema agreement. At F50/A250, 6753 versus 15500. Demand observation can still touch a hot path; no AVR cost or suitability claim.

**Decision:** retain the strict and signed physical-pulse diagnostics; do not infer usable DMS windows merely from equal net/base rates. The conditional all-event result supports evaluating a compact owner-level signed E accounting/envelope witness, not another runtime accumulator in the Timer0 pulse service. First obtain the actual four-scenario M3912 replay outputs from canonical #2540: its host/AVR candidate and A73 steps passed, native builds and CMake passed, supplemental #1496 completed success, but full linked qualification/artifact not yet complete when inspected. Then test actual slot joins, nested E service and discarded debt against the candidate envelope, evaluate demand-admission and real elapsed-rate evidence, and decide whether the simpler aperture evidence is useful. If bounds are too large, prefer no-reference fallback rather than alter Advance or accept unsupported force values. No runtime patch, no new limit or chosen tolerance, no DMS history reduction/hardware authorization.
