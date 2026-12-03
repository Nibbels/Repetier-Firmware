# Fixed-profile combined Advance transition arrivals

The fixed ready Advance chain has no nominal E retirement suffix. In the
reviewed ordinary nonbraking path, with ready motors, valid reservation,
no overtravel/fault and positive nonfinal attained exit root, every
terminal slot calls finishQueuedSegment and initializes its reserved
successor in the same vector. The final terminal slot retires. Count the
initial activation as one artificial first slot and each terminal as
one marked slot. In a contiguous intersecting range containing the
artificial slot it is always the left boundary, so dropping both boundary
anchors removes its unanchored timestamp. All interior anchor separations
are the existing independently derived fixed integer arm periods. Take
the minimum with the existing generic two-vector boundary cover.
Restrict to the fixed-profile Advance scope with independent no-retry
admission; preserve the generic fallback for NoAdvance and other chains.

Local randomized arbitrary-delay test: 372148 windows. Independently
reconstructed fixed-profile chronology in all 352 appropriate serial,
nested and stable-CMP #1754 windows; every observed transition count
fits the tightened upper. All 352 bounds improve (largest reduction
three vectors). Dense 3x192, 5000 primary slots/s, 10 ms: 2 -> 1
transition vector on each board. No observed count is used as input.
The preceding proof and linked-cost predicates remain unchanged.
Hosted exact-image qualification pending. No firmware changes, no
rate/group selection or release proof. FLASH FORBIDDEN.
