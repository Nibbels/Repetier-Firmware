# S3.154 prepared scoped complete-vector graph and material PWM induction

Prepared on S3.153 0578ee568b9e703b6b61ca631d08ba12ba8b66aa. Exact live production subtree 2028146ad51ed09c168a3e4a4c394c0505256ef7. No production changes. Do not integrate until S3.153 hosted checks finish green and same-image numerical comparison passes. The three staged source files in this directory are exact replacement blobs for the paths below.

| Staged file | Integration path |
|---|---|
| foreground_open_budget.py | tools/task0034/foreground_open_budget.py |
| irq-mask-cfg.py | tools/task0034/irq-mask-cfg.py |
| slow-e-overflow.py | tools/task0032/slow-e-overflow.py |

## Proof and scope

The existing S3.144 stable X/XY positive-material epoch already independently excludes certain linked work classes: no nominal Z, direct owner, motor wake, correctionPending, activation/retirement or recomputation (stable cache outside stopping horizon), no terminal or owner/setting/scale changes, fixed attained pressure lead and settled E at each normal release. Retain the same exact source pins and all old class cost caps. The former cumulative response charged an arbitrary fragment of the entire Timer1 graph, even if it passed forbidden landmarks. For this explicitly restricted epoch only, remove all states at forbidden landmark PCs, retaining the already classified blocked status from the original graph. Trim to the intersection of nodes reachable from actual vector entry and nodes able to reach an actual original RETI. Keep every surviving edge and loop; a removed successor is never treated as a successful return. Every complete invocation satisfying the independently reviewed landmark exclusion necessarily lies in the resulting graph, as do all its fragments. Run the existing four D/P/S/C recurrences on this graph, with same at-most credits, entry and total blocked/own caps. Do not use these curves for arbitrary T1 or if a previously forbidden owner intervenes. Assert every scoped curve <= original unrestricted curve. Add independent randomized transitive-closure controls and explicit cut-created-sink control.

Compose with S3.153 busy-chain induction using old normal vector H and E tail after anchor T. From S3.144: group releases at R, samples primary anchor A>=R, group finishes by A+M (M=max(H,T)), next release >=A+P. P>=M+4032 ensures gap between groups >4031, so at most one group intersects the fresh-flag response. P>=16384 and strict settlement before next release imply at most two consecutive groups intersect each longer 8127/12223/16383 clock response window; to intersect three would require traversing a full intervening release-to-release separation >=P. Retain P>=H+129 and P<=65279-H to preserve old TOP proof. For regular positive fade at most one extra in two consecutive groups, COMPA count bound 2g+extra (g=1/2, extra=0/1). Apply the three PWM cases with (g,COMPA)=(1,2+extra),(2,4+extra),(2,4+extra). Start at correctly phased PWM flag without older PWM carry, then prove previous rearm by induction. Wrap cover uses two consecutive groups and prior rearm, TOV0 initially clear/enabled, no other pending source changes. All existing E lag, normal and wrap certificates retained independently. Not a general admission rate or actual UART/foreground guarantee; no hardware experiment.

## Independent #1941 probe

Downloaded exact canonical #1941 artifact 15938059632; verified sha256 d1c1c3be3215924147735b96973dfbd9b89690ff053688a7709df166559d1816. Independent reconstruction uses the original S3.151 offline full-path-curves.py, extends it with a restricted subgraph and checks all 4 x 4 x 64 unrestricted curve values against the actual hosted report; then recomputes 12 restricted scopes (E, X, XY; E is research only, not staged into production analyzer). Local restricted.json SHA256 6d172b131556d8a1eb4f18a382f104aad94c36563fb232107e4f509292c2d938. Local material.json SHA256 fca2884d09ca5359f0d32f89074f07dddf6c3bbd344d1ca47e722535d30f7d85; all 16 X/XY material modes pass the conditional three busy-window and wrap inequalities. Script and exact outputs to be archived with follow-up. Selected XY regularFade values:

| Board | Unrestricted D1(0) | Scoped D1(0) | Period range | PWM visible-to-write | Wrap-to-ack |
|---|---:|---:|---|---:|---:|
| RF1000 | 2054 | 1366 | 22979..46332 | 3445 | 8626 |
| RF2000 | 2060 | 1386 | 25110..44201 | 3813 | 9375 |
| RF2000v2 | 2060 | 1386 | 25110..44201 | 3813 | 9375 |
| X44 | 2035 | 1361 | 23218..46093 | 3492 | 8811 |

No actual speed selection; proof applies only within maintained plateau, not all printing. Compare all actual hosted restricted curves and new case charges with independent reference after qualification. Maintain same production code for ZScan. releaseProof=false.
