# Arduino numeric macro cleanup — owner-requested candidate

## Current resumption

1. Goal: remove the firmware-defined abs/constrain macros, single-evaluate arithmetic operands, preserve all defined arithmetic conversions, bounds and float behavior. No competing direct writes to the integration branch.
2. Inspected base: 098b95d1238919071d9abb8734904c4ddfa607c9. Combined Task0032/0039 owns integration; #157–#161 are independently prepared shared-file candidates. No claim that this base or candidate is fully qualified.
3. Production change: RMath namespace retains existing min/max/sqr overloads; RMathBounds.h supplies constexpr absolute and clamp, used at all 21 and 21 textual invocations in 14 production translation units. Dedicated header lets extracted replays consume the actual numeric functions without replacing unrelated RMath test doubles. Unused PACK, bit_set and bit_clear definitions removed after inventory of all Repetier C/C++/ino files; AVR register macros and prog_char are outside this isolated numeric change (the latter overlaps the menu PR). No new runtime modes or changed numeric limits. Signed minimum negation is a pre-existing out-of-domain operation; current ingress narrowing is not silently redesigned by this cleanup.
4. Next: adapt existing extraction replays to the real header, add an independent macro-equivalence and once-evaluation regression, verify source pins and CI, then hand over to Task0032. No hardware, flash or release authorization.

The source review was on the exact base above, not the default branch. The candidate must receive fresh four-image resource/timing and native/pair checks; changing source pins does not qualify prior linked timings.
