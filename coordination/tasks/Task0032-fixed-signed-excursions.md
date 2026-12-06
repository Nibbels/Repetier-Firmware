# Independent signed-direction excursions and E compare arrivals

Follow-on to the stable scale-zero profile and exact post-slot lead
sequence. Same fixed ready X/E Advance scope: initial debt and lead
zero, constant direction policy and calibration, no reset, inhibition,
drain, suspension, refill or foreground owner change. Stable admitted
CMP is permitted. No general mutable-target or release proof.

The E owner changes direction only when the new signed debt has
magnitude at least two (Advance, not draining). Physical service
moves debt toward zero without crossing. Between two successive
alignments, the direction signs alternate. At the previous alignment,
pending had the opposite sign. To reach the new sign with magnitude
>=2, some consecutive interval of atomic additions after the previous
alignment must sum to at least two in the new direction: consider the
suffix after the last nonnegative debt in the negative case, or the
last nonpositive debt in the positive case. Any service in that suffix
can only reduce its magnitude. These witness intervals are disjoint.

From prepared Bresenham geometry, enumerate the ordered nominal base,
optional same-sign ECMP extra, and exact lead delta for each admitted
slot. Every actual optional ECMP choice is dominated for one sign by
including all favorable optional additions and excluding unfavorable
ones. Keep base and extra as separate atomic stores. For each sign
independently, max(0,acc+signed_value) tracks the maximal suffix sum.
When it reaches >=2, greedily take the earliest possible qualifying
end, reset the accumulator, and continue. Earliest-end interval
selection maximizes the count of disjoint excursions; in any contiguous
range, the globally started nonnegative accumulator cannot find fewer
ends than starting at zero at that range's left. Charge the weighted
slot-window maximum of greedy ends. Intersect with half the total
favorable addition magnitude. Let these two counts be P,N. At most
min(P+N+1,2*min(P,N)+2) internal alignments including unknown left carry;
add two intersecting boundary vectors. Whole-chain positive/negative
addition totals independently bound absolute carry (also signed16).
No assumed progress or observed max used as an input.

Use the existing calibrated elapsed/potential service-count upper
with these direction and carry envelopes and atomic publication
bound. Only a store may arm a stopped owner in this scope; allow
one extra boundary cold/guard arm. Compare actual linked per-window
carry, alignment and compare counts. No pulse lower bound for
arbitrary signed debt; a held mismatch singleton remains possible.

Local synthetic random interleaving/optional publication test:
20000 windows passed. 352 direction count comparisons against exact
#1737 archive passed. Dense 3x192 5000 primary/s Advance 10ms:
direction upper 42 (observed 4; not used as a proof input). Mixed
4x96 uses also the sign magnitude cap. Both earlier generic and
continuously eligible fixed-sign service reports remain unchanged.
This is off-device analysis, not a production scheduler or rate
restriction. Full exact-image qualification pending. FLASH FORBIDDEN.
