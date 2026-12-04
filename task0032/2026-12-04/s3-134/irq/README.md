# RF2000v2 nested PWM and queue transitions

Canonical #1876, source 943a7625fef6fa1ccc6c2e1f0250bd2369956d7d, archive SHA256 a54610846f3c6150d2771aa126c3d82a5367370a0bd48a16a306517ef4d30d31. The RF2000v2 ELF is 1a2d7bab3750966343c9cd4cd5fede4b0f92d4fedbada3d3537c2e1ac975d7c3. The matching listing is 9e219ce378b72d478bfc8dc28373563ad79fb8e2d5cd33875e546d0eb0490e52. The previous 3956-cycle proof was rerun before applying the refinements below.

## From a PWM flag to the OCR0B write

The new flag becomes visible inside an older Timer0 COMPB handler which interrupted Timer1. If PWM wins inside the resumed first Timer1, the established bound is 2644 cycles. If that Timer1 returns, the interrupted foreground may disable interrupts again. If a second Timer1 then wins the first reopened arbitration, the following linked bounds apply. Both availability states of the higher-priority E compare are included.

| Path reached by the second Timer1 | Prior E fresh | Prior E possibly pending | Margin to 4031 |
|---|---:|---:|---:|
| Queue activation, warmup, motor readiness, finish or restart at one of the three public openings in performQueueMove | 3810 | 3807 | 221 |
| An admitted queued E-axis Bresenham update, including slots which emit no E step | 3792 | 3927 | 104 |
| The remaining-time service opening | 3554 | 3551 | 477 |

Worst union result 3927 cycles, or 3959 using the less refined PWM body. Following the last E RETI, fresh natural E cannot be selected for 2576 cycles at stable I=40 unless the owner arms E again. The E-only gate is explicitly recognized. A new arm, a non-admitting exit, or a public opening with an eligible higher-priority E is represented in the Timer1 product. No branch receives credit for a future landmark unless that same complete execution actually visits it. The unrestricted executor control can return without admitting PWM.

The 558 foreground function/I-state contexts and 45 fully masked callees give at most 920, 921 and 923 foreground CPU cycles through one, two and three consecutive interrupt returns. Each return runs its mandatory resumed instruction. A closed callee is charged at its caller. Open calls enter their callee and open returns use the set of compatible caller continuations. An optional earlier admission after SREG restore is included. The running Timer3 snapshot prerequisite and the prior valid-object, stack and nonterminal assumptions apply. Controls include 500 masked-callee DAGs, 200 multi-resume DAGs and one explicitly inlined CALL/RET oracle.

## Queue front released for a 2000-cycle retry

The second Timer1 may return from a lookahead-blocked queue front without ever admitting the pending PWM. The code verifies the two pointer stores, the 2000-cycle return and the linked short TOP commit. This case requires fresh normal Timer1 final TOPs: the earlier compare selecting this retry follows the first RETI, and the retry's final TOP has no stale compare flag. Timer1 runs in CTC at the CPU clock. The short compare commits at least 2000. The sum of foreground progress and second interrupt work bounds the age of the latest selecting match before arbitration; include E service in Timer1 or after RETI where applicable.

| Prior return and retry path | Latest OCR0B write | Maximum match age at final arbitration |
|---|---:|---:|
| Fresh E at the previous Timer1 return, scoped 2000-cycle retry | 3888 | 1905 |
| E potentially pending, retry visits neither ensureMotorsReady nor failHeaterLease | 3678 | 1983 |

These match ages exclude another Timer1 compare before the required selection. The broader possibly-pending retry fails this age certificate and remains open. The fresh-TOP conditions do not follow from these latest ages.

## Reproduction

Use Python 3 with assertions enabled and NetworkX 3.6.1. The script reproduce.py takes the exact canonical ZIP, source checkout and an output directory. It compares both regenerated JSON reports with the retained reports. The previous directory contains the existing S3.133 graph helpers. The sources use the firmware's canonical foreground decoder, terminal classification, masked-callee and conditional Timer3 bounds, and taken/skip instruction edge costs. The exact final sources and reports are in this package.

The proof is scoped to the RF2000v2 positive X/E G1 case with zero CMP work, reviewed enabled vectors, stable Timer0 /64, stable E interval and valid nonterminal state. The earlier PWM wrote its target on time. PWM remains continuously enabled and pending, with no incompatible clock or owner writes by foreground. The package does not close the initial induction for every possible interrupt origin, inactive/empty queue and 1000-cycle polling paths, UART reception, all planner/thermal latency, other boards or release. Actual mechanical and heater acceptance require their respective gates.
