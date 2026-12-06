# Ready-chain phase-exclusive budget refinement

The ready immutable queue fixture has a unique terminal retirement.
There is no initial idle wait (ready motors, admitted CMP target inside
the queue wait envelope, no blocked or special entry) and no refill
after retirement. The other-work classification identifies idleTail
by zero count on entry. Check that no subsequent plan, transition or
queue retry occurs. A long or short-CMP continuation may occur in
either phase and remains fully charged.

Partition any half-open window W at the end of the terminal retirement
vector. The active prefix length A and idle suffix length I sum to W
(or less if the window includes unmodeled pre/post trace time).
Plan-only intersections <=ceil(A/P)+2, idle intersections
<=ceil(I/3001)+1. Neither vector category crosses the phase boundary.
With nonnegative linked base costs C and D, the charge for these two
classes is <=ceil(W*max(C/P,D/3001))+3C+2D.
The extra C and D are ceiling rounding; retain the earlier carry
allowances. Intersect this with the previous independent sum. Keep
recompute, transition, rare, long, E-wait and CMP extras unchanged.
Both exclusive own and admission-blocked costs use the same partition.
No observed phase durations or replay maxima as future arrival inputs.

Independent local arithmetic model: 25000 seeded windows passed.
Add the same regression in the report generator; check the new charge
covers every existing observed linked CFG window maximum.
This is a narrower conditional budget, not production admission.
No rate/group changes or flash authorization. General refill, mutable
CMP, data-state-specific CFG tightening, foreground and response
proof remain open.
