# Task0043 — bounded low/high/low prime schedule: actual producer comparison

Research only, 2026-12-07. [Roadmap](adaptive-sense-offset-roadmap.md), [coverage calculation](adaptive-sense-offset-prime-coverage.md), [combined acquisition](adaptive-sense-offset-combined-observation.md). Current [draft #189](https://github.com/Nibbels/Repetier-Firmware/pull/189) remains at 37676fce while its CI is queued/pending. The fast-forward research successor is `task/Task0043-first-state-next`, not a second production integration stream. Inspected main 8e23e1d650d48b03cf4866cdad4801020b3f16bc; StartLine.cpp blob is identical to the replay source ccd266f8562dda81e9178c51933a471593af587a. No production modification, G-code/settings change, hard-limit change, flash or hardware action.

## Acceptance question

Can a two-distinct-rate/low-anchor experiment be allocated inside the existing start-line footprint, with no change to coordinates, requested material per path, number of submitted moves or original producer control flow? This is a producer-level question; a successful answer does not establish a stationary physical E rate, actual deposited volume, pressure limit or safe printer behavior.

[PrimeSchedule.h](../../research/task0043/PrimeSchedule.h) allocates only two integer counts (4 bytes payload; no linked memory result). At most 400 original segments, one prefix of low/high/anchor at factors 1/2,1,1/2 of requested F, remainder ordinary. For bounded input X span >=1 and <65536mm, F5..50 and illustrative dwell 1..3000ms, use floor(X span) as a conservative horizontal length and compute highCount=ceil(F*T*400/(1000*floor(X)))+1, lowCount=ceil(highCount/2)+1. Require 2*lowCount+highCount<=400; otherwise no experiment. The extra segments cover the nominal float progress grid rounding in the tested geometric cases. They are NOT an allowance proved for the real planner/ramp/pressure process. Integer numerator <=60,000,000, denominator <=65,535,000, both and sum fit uint32; checked before narrowing counts. No allocation proportional to segment count. Rate factors, dwell and conditional first-line/second-line strategy are experimental, not chosen product defaults.

[Generator](../../tests/task0043-prime-schedule.py) extracts the actual Settings declaration and queuePrimeCoordinates/queueLines functions from StartLine.cpp. Only the candidate's schedule selection and feed argument are altered, inside generated host code. Explicit external conditioning input must be true before second-line production; false yields ordinary source behavior. The fixture records submitted draft, feed, XY mask, acceptance, wait/service/activity counters and final target; it does not simulate the real planner, pulse owners, asynchronous timing, pressure, ADC, heater, actual E demand or material. It injects skip/stop at service or queue-space waits and single queue rejection. Both versions use the same fixture. No second shipping motion implementation or new production flag. Existing queue rejection behavior is retained by the test, not independently qualified by it.

## Exact local result

Local run of the committed Python test against the exact four source/test blobs at 1c37534d6ce7d3abb8875de377854a5a4af33868. Verified by Git object hashes before compiling; C++11/O2/Wall/Wextra/Werror/UBSan/no-recover, GCC host compiler. Single/dual tool fixtures:

| Fixture | Cases | Complete scheduled | Complete unchanged | Injection cases | Compared submission records | Feed changes | Min ideal stage s | Max extra ideal s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Single | 325 | 66 | 204 | 55 | 316269 | 6596 | 1.739998 | 2.199966 |
| Dual | 325 | 66 | 204 | 55 | 316269 | 7492 | 1.740542 | 2.200654 |

650 cases, 632538 paired submitted records (not physical motions), 132 complete scheduled cases, 408 unchanged complete cases, 110 cases with a specified fault injection point (including boundary points beyond the last eligible call, so not all necessarily trigger). All assertions passed. The cases cross five length/offset combinations, F5/15/50, E10/20/30, I1/2/5, conditioned/unconditioned, plus injected control-flow boundaries; both include nonfactory length/offset fixtures, not a count of physical board builds. Compare every coordinate and E target exactly, unchanged calls/masks/result and no requested feed increase. No schedule when budget insufficient, no conditioning evidence, or I1. Within these complete cases all scheduled stage geometric dwell >=1.726s; largest added ideal time ~2.201s, computed from unchanged source XY requests and their requested speeds. The local host does not run queue lookahead, actual E/XY steps, protection, ADC or real scheduling; no measured printer time or timing/resource proof.

Exact Git blobs:
- Repetier/StartLine.cpp ccd266f8562dda81e9178c51933a471593af587a (7228 B)
- research/task0043/PrimeSchedule.h 103e0c9a53d578800a0e60e108de28f711d6a934 (2145 B)
- tests/task0043-prime-schedule.cpp af77dd4d13545660c72b2a47f7e8511f41f0abb5 (10152 B)
- tests/task0043-prime-schedule.py a98545b5b76ce6c8a5655711151a88889f10faf4 (2580 B)

Replay stdout:
    Task0043 actual StartLine producer: tools=1 cases=325 scheduled=66 unchanged=204 fault=55 records=316269 changedFeeds=6596 minIdealDwell=1.739998 maxAddedIdealSeconds=2.199966 PASS
    Task0043 actual StartLine producer: tools=2 cases=325 scheduled=66 unchanged=204 fault=55 records=316269 changedFeeds=7492 minIdealDwell=1.740542 maxAddedIdealSeconds=2.200654 PASS

## Remaining integration conditions

Planning a stage is not witnessing its execution. M3912 is a producer with up to 24 queued segments; a stage selected during queueLines does not necessarily begin executing at that moment. The nominal speed and E targets may be modified by planner constraints, live pressure braking, user overrides, ECMP and Advance. Preserve pressure brake; identical requested E targets do NOT establish equal actual planned/emitted E when pressure history/queue timing differs. No deliberately raised force limit or new stationary extrusion. If the conditioning witness has not been established by the time the producer would reserve the second line, retain ordinary prime; do not infer conditioning from completing/planning line 1. If acquisition is interrupted after some stages queued, invalidate the reference, leave already admitted ordinary motion under its current protection/stop ownership, no retroactive feed/queue rewrite to force measurement completion. A rejected queue move, even if later absolute targets catch up, must not create a valid observation.

Next practical question: can a real execution witness distinguish the planned stage interior without adding a byte to every queue entry? Consider the actual nominal XY step ledger in the known second-line coordinate frame, conservative stage interior and explicit continuous-motion/phase invalidation. Do not equate geometric endpoint equality with uninterrupted motion. Exclude transition/ramp, queue underrun, abort/clipping, pause/skip/travel/retract, changing lead/debt, user override, tool/calibration/temperature/offset changes, unsafe pressure and missing/late conversions. Need actual E-rate bands with real fractional calibration and independent stable context, not nominal F. A band must have supported distinct rates and a comparable low anchor; a false or unproven conditioning witness yields no curve. Compare the minimal real-source replay with no staged profile and with the staged profile before choosing implementation. No active SenseOffset, persistent mesh, negative Z or history reduction. Production serialized with Task0032 after the core is qualified.

## CI / resumption

Last fully green research head remains 38496ce5. Active draft 37676fce exact candidate b721bb87; [#2327](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47818963403), [#763](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47818963428), [#1283](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47818963415) still queued/pending when inspected. Do not cancel them again by pushing this independent successor to the active PR. Once the full combined replay result is obtained, resolve any real failure and then advance the PR in a guarded fast-forward. This local successful producer comparator is not qualification of the combined aperture candidate, four AVR images, resource budgets or hardware.

[Executed XY stage geometry follow-up](adaptive-sense-offset-prime-stage-geometry.md) verifies a bounded spatial label against the actual producer and XY ledgers in an ideal raster; later reverse passes require Y discrimination. Continuous motion and real checked boundary publication remain open.
