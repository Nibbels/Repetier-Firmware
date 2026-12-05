# S3.142 — pending E interrupt selection by interrupted context

Prepared proof-only transfer on d9424b515673128d2348cba3c93a5c1f74cc2044; no new production firmware, rate or release proof. The previous prototype and proof input are archived at task0032/2026-12-04/s3-138/e-service/reversal/linked. The current candidate uses the exact normal Timer1 gate, preserves the original coarse upper bound, and recomputes context-specific maxima instead of summing mutually exclusive worst paths.

For an already-visible enabled OCF0A, a new lower-priority vector cannot win at an admissible boundary. In normal motion Timer1 is the only higher-priority vector, self-excluded once entered. The verified pending-E gate admits E before proceeding. After the gate, distinguish paths ending at an admission point from paths returning first; only the second can incur the subsequent foreground blackout and another normal Timer1 prefix. A lower or equal nonnested carry-in handler is charged in full, including selection entry. Its RETI requires the resumed instruction before arbitration; the endpoint calculation includes that instruction. All I=1 graph states are conservatively included as possible resume sites. The sole special CLI site following the checked E-only gate can only follow E admission; exact predecessor/operand/priority assertions justify excluding it from lower-priority resume sites. Other openings are unrestricted. A masked-only cycle invalidates the calculation.

The existing PWM-phase diagnostic may sharpen a separate sensitivity result. The general upper bound uses the unrestricted PWM own-body maximum, not the phase assumption. Preserve the prior coarse charge fields because the joint-window ledger also consumes them. Select the minimum of the two independently conservative upper bounds. Existing normal/nonterminal, sticky-flag, enabled source, valid ABI and timer/owner premises are unchanged. No general E age/lag, actual whole-print workload or release certificate follows just from tighter response.

Prepared file versions:
- irq-mask-cfg.py -> tools/task0034/irq-mask-cfg.py
- advance_service.py -> tools/task0032/advance_service.py
- test-timer1-exclusion.py -> tools/task0034/test-timer1-exclusion.py

Small independent endpoint fixture on the equivalent archived prototype locally confirmed afterE.toReti=8, afterLower.toReti=7, afterLower.toOpen=1; injected masked cycle rejected. Exact new files still require hosted qualification. Apply only after S3.141 exact push qualification succeeds; recompute linked reports on all four images, compare binaries to #1923, evaluate dense service and overflow consequences, and archive actual report values. releaseProof=false.
