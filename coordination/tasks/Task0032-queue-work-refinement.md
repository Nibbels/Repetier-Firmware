# Conditional queue work and lead-variation refinement (after #1713)

No production limit. All premises of PreparedQueueEnvelope remain required.
The whole prepared chain starts at DigitFlow scale zero, and external scale
publications are bounded independently (the fixture uses the injected list;
not observed per-window maxima). An ordinary segment uses a fixed gain.
On a fixed target epoch, min(target energy, stopping cap) is nonincreasing
as remaining distance decreases. Energy can rise toward that value then
fall, but cannot rise again once falling. Floor-root/Q16 multiplication
preserve monotonicity. Extend each lead run with a virtual zero at either
end; the triangle inequality covers all inter-run jumps, initial zero and
normal final zero. Hence total chain lead variation <=
2*(sum of per-segment maximum lead + scale publication count * maximum lead).
Intersect with the existing local slot bound. For the dense 5000 fixture,
594 steps instead of 1322 in 160000 cycles (still a conservative upper).

With positive target, the nonbinding horizon H=ceil(vMax²/(2*a)) covers
all energy changes toward target; at most H+2 recomputations until cache
stabilizes after each target epoch, plus H final arms per segment. If a
target can round to zero (vMax<20 and external changes allowed), fall back
to all arms: the cache requires nonzero target. With positive target the
rest-triangle arm can occur at most once per segment (both roots zero
requires remainingAfter=0); scale divide requires a changed nonzero
sample, at most Nsegments+S, or zero when no scale publication.
Count exact linked class tags, verify per-class covering costs and retain
other Timer1 arrivals as unknown. Do not equate any diagnostic with
the complete workload budget or a selected grouping.

Independent local arithmetic model found the zero-target counterexample
to using the positive-target cache bound without a guard. Corrected model:
24374 valid random chains, including 13 zero-target chains, pass. The new
repository regression and full linked checks remain to be executed by CI.
No production E rate, ECMP policy, group or hardware authorization.
