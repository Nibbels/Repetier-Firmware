# Stable-profile signed Advance publication windows

Follow-on to the fixed-energy profile oracle and scoped linked cost
classification. Requires stable zero scale, immutable ready chain,
no suspend/refill/brake/owner change, initial lead zero, no inhibition
or terminal stop, Advance enabled throughout. No hardware authorization.

The prepared profile yields each completed slot's exact integer root.
On ordinary completion updateAdvanceSteps publishes floor(root*gain/65536).
Advance's nominalDebtLocked is false, so terminal completion retires
in the same vector. A reserved continuous join uses the attained exit
root, transferred into the successor's equal nominal join rate, and
the successor's Q16 gain. Final normal retirement publishes zero.
Initial activation publishes zero. Non-admitted vectors cannot change
lead. These are source premises, not a reconstruction from the trace.

Record each modeled post-slot lead. The per-vector absolute change
and nonzero-change indicator are nonnegative weights. Use the same
independently derived slot-anchor window bound as the fixed profile
work proof. Intersect with the previous conservative magnitude and
publication-count bounds. No separate extra initial/join/release
charge is needed under these premises, since all nonzero changes
belong to completed-slot vectors. Each actual fixture asserts the
exact post-slot sequence and absence of extra changes; existing
per-window checks cover signed conservation and atomic additions.
Keep the generic compressed/dynamic-scale fallback.

Independent local validation on exact #1735 canonical archive:
704 archived comparisons of observed lead variation and atomic
addition count covered by the new bound (not an independent arrival
proof). 20000 synthetic weighted windows passed, with arbitrary
nonnegative 14-bit weights and delayed nonoverlapping vectors.
Dense 3x192, 5000 primary/s, acceleration 228570, gain 1310:
160000-clock lead variation 594 -> 64, lead publications 40,
total base+lead addition upper 649 -> 119, atomic additions
109 -> 95. Mixed 4x96, same maximum: variation <=71,
lead publications <=44. These are input-derived conditional bounds,
not physical delivery or tracking-lag guarantees. Actual nested
E/CMP qualification pending; no selected rate or group. FLASH FORBIDDEN.
