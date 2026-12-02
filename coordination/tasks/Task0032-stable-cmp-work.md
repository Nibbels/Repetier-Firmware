# Stable admitted CMP in ready X/E chains

Prior exact green integration `ed4a2e1ce7ae43756b14155571831900f9514895`:
[Canonical #1728](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46868105040),
[Native #164](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46868105032),
[Supplemental #684](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46868105184).
Canonical original artifact 15598331677 SHA256
`335a714075a30dd2142bc4157028208e606e1ea0a6a5530b176284847353448a`,
native 15597927525 SHA256
`221a0509b46f4fc6238b0c0feeb03e46c3bfa38c075d6125f77a27f29e8fef51`.
Verified original ZIP CRCs/digests, 24+16 member hashes, exact pair
canonical digest and SHA, all differences resolved, zero Arduino core
members. #1728 confirms 15003 transition arithmetic windows, 8400
remaining-work windows and 59593 signed-debt transactions.

Dense prepared Advance 5000 primary/s, 10ms window:
RF1000/RF2000/RF2000v2/X44 plan+transition upper
359338/377246/377246/356746 clocks. Other classes add worst-case
long and idle costs (6+55 vectors), giving 494758/513032/513032/491007.
These are conditional conservative bounds, NOT measured simultaneous
work or proof of overload. Phase-sensitive idle accounting is still
needed; CFG cost also combines mutually incompatible data states.

## Next linked regression (no production change)

Extend only the existing nested T0A/T1 ready-chain interpreter.
Add both signs of a fixed 32-step correction, 1000 and 5000 primary/s,
both interrupt admission models, nonzero Advance lead, diagnostic
419430 Q23 ECMP. Require initialized Z ledger, enabled compensation,
target inside queue wait envelope, ready motor and unclipped travel.
No target, limits or owner changes injected after setup.

A service-only compare with preceding TOP below 32768 (no stale flag,
no wrap, no cancellation) must have been chosen by correctionRetryAt,
not the long-chunk path. Between selection and this service there is
no intervening Z pulse or other Timer1 vector. Same cadence state and
pending target, conservative clock increases by TOP+1. If elapsed
crosses idleResetTicks the slower interval is still below the elapsed
age. Thus the short continuation emits exactly one physical CMP pulse.
Check this in every actual short vector, separately from long chunks
which need not emit. Min physical rise distance 6002; count upper
min(abs(target),ceil(W/6002)+2), including both intersecting edge
vectors. Stable sign-specific target starts from zero applied and moves
monotonically, cannot emit more than abs(target) physical rises.
No E admission retry in this first extension by the previous signed-q
proof. A split idle period still consumes its full nominal wait before
the next ordinary idle tick; subevents do not tick relaxation.
Retain existing zero-CMP cases. Verify exact physical Z ledger, pulse
HIGH/LOW and rise spacing, signed final target, unchanged nominal Z,
all prior E/XYZ conservation and anchor checks. Source gates include
CmpCadence and ComparePhaseClock. Stable CMP is a separate conditional
report scope, not a general mutable-target bound. No selected grouping,
rate change, foreground/OVF/UART certificate or hardware authorization.
