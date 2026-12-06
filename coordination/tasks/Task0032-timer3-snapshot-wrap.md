# Timer3 snapshot: narrow wrap-correlated cost diagnostic

Independent local disassembly traversal on exact canonical #1772
(c595a2f) and #1782 (e9a7204). Analyze only the fully masked
heaterClockSnapshot(unsigned int&) routine and its reachable callees.
Arbitrary TOV3 tests reproduce the existing unrestricted A73 callee
upper bound. Refine the sticky flag by allowing an arbitrary initial
state plus at most one new wrap; acknowledge only the witnessed
TIFR3 W1C bit zero. Direct calls and branch/skip successors retained.

| Board | Unrestricted cycles | One new wrap cycles | Reduction |
|---|---:|---:|---:|
| RF1000 | 479 | 333 | 146 |
| RF2000 | 710 | 487 | 223 |
| RF2000v2 | 710 | 487 | 223 |
| RF2000-X44 | 557 | 385 | 172 |

Both exact-image comparisons agree. No-new-wrap results are not selected.
The unrestricted bound is shorter than even a full 65536-clock wrap
at prescale 1; runtime lease clock actually uses /256. Required premises:
normal running Timer3 after initialization, I=0 throughout, valid
object/MMIO ownership, no counter/clock modifications in the callee,
only the witnessed bit-zero acknowledgement. No arbitrary indirect
alias exclusion is established by this local traversal. Source slice
synchronizeHeaterSamples through immediately before heaterAgeLive:
SHA256 b52e502385bd078633a270fb62397a404c5ca4587df3106f516372cdb6271683.

This is a local diagnostic, NOT a new global foreground mask or heater
response bound. Reuse the existing foreground CFG and fully masked
callee closure to implement an independently checked sticky-flag
state refinement, preserving unrestricted P0 results. Recompose all
caller paths before taking credit for any savings. No production change,
no release proof, no hardware experiment. FLASH FORBIDDEN.
