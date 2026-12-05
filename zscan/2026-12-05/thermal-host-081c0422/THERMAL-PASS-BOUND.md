# Exact #1953 conditional regular thermal pass cost

Production acbca7e8a2a9438274995afefa1d8274ec37ad54, Repetier subtree 7512d86748562234ac07e8eb643c5f322fee8bad. Canonical #1953, Native #389, Supplemental #909 green. Artifact 15947925526 ZIP SHA256 154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0. No production modification; sole integration writer Task0032.

Recovered the interrupted locally executed certificate from the previous work session. Re-executed on exact archive; raw report byte-identical. [thermal_bound.py.xz](thermal_bound.py.xz) SHA256 compressed 0b4cdb1358ea3243b730f2555a1ac00930671ae68b8be6d68a8d71ec62687dfe, expanded b5163cbc7c7311765ac2648b5220fe0de9eca6423a784a9811b49b8aaa1c1f84. Local report SHA256 307b964cf625d17093883475a4bfd2d1adb61b1df9ab37c17217210195db4f55. Python 3.13.5, networkx 3.6.1. Independent hosted reproduction pending.

## Own CPU work

Conditional regular nonterminal thermal service, no latched lease failure, no sensor-defect/terminal shutdown, no active thermal ledger or nonthermal emergency output, defined finite arithmetic and valid ABI/object accesses. These exclusions are actual branch choices at the four verified board-relative landmarks in manageTemperatures; terminal-confirming call sinks are explicitly identified and their discarded paths must reach those sinks. The analysis retains other normal-return branches (including conservative combinations of transient invalid reads, PID states and no-grant returns). This is not a fault-response bound and does not assume each invocation yields a positive grant.

Checks 10 prepared source hashes, canonical ELF/HEX/A73 identity, actual instruction bytes/control targets. All reachable loops in the admitted graph need reviewed feedback contracts. Inherited finite-operand AVR softfloat/library loop budgets from the earlier numeric fit proof; actual sensor table lengths/pointers and monotone raw values verified directly in application HEX. Up to 103 entries, at most 102 search-loop backedges; nonzero table intervals. Up to six calibration points, at most five backedges conservatively; two eight-iteration shifts in sensor dispatch. Controller loop bounded by compiled two or three controller array entries. New SCC solver splits on an explicit feedback edge and computes actual reachable entry/exit fragments, including nested loop budget reset per outer iteration. 80 small random single-latch and 16 nested-loop exhaustive integer controls pass. Per-call bounds charged in the caller, including AVR call/return, no interrupt costs in own work.

Last reservation upper: maximum prefix to any sampleForControl call within the bounded controller loop, maximum prefix to any linked HAL::HeaterSample::read call, then its complete bound; add serviceTemperatureTick entry prefix. Includes reservation publication and subsequent read return, safely overcharges the actual reservation clock. All earlier controller iterations charged fully. No inference of actual ticket availability from a read return.

| Board | Last reserve own | Whole pass own | Last reserve wall (coarse) | Whole pass wall (coarse) |
|---|---:|---:|---:|---:|
| RF1000 | 38122 | 74545 | 152936 | 241797 |
| RF2000 | 92981 | 138148 | 341136 | 470207 |
| RF2000v2 | 92981 | 138148 | 341136 | 470207 |
| RF2000-X44 | 46488 | 91443 | 185354 | 301968 |

Wall bounds conditional on the previous exact healthy stationary nonnested epoch (no COMPA/other extra IRQs, no rearm coalescence). Charge 3 carry/boundary jobs per timer, visible minimum spacings 2999/4032/16320, phase-restricted worst PWM body on every invocation, 129 RX jobs (no foreground consumption, healthy ring conservation), 66 UDRE jobs including initial existing publications and empty allowance, and conservative 15-entry cycle cost. No ordinary parser, serial publication or other foreground producer in this path. Coarse wall pass <= consume allowance on all four. This is a conditional duration bound, not a proof of successful lease continuation, freshness at entry, arbitrary phase or physical heating behavior.

Next refine the event-sparse interrupt demand using the existing source- and image-qualified PWM event count contracts, then compose tick-to-reserve, reserve-to-consume and tick-to-completed-progress endpoints separately. Preserve prior tick phase and previous grant state; no renewed deadline at mere foreground check. No production patch or safety deadline modification. releaseProof=false.
