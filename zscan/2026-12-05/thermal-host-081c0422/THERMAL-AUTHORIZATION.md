# Conditional thermal authorization — exact #1953

Scope: already continuously powered healthy stationary epoch; actual accepted thermal service entry satisfies THERMAL-COMPOSE.md, all snapshots coherent in the modulo clock, stable positive duty demand, valid raw/control samples, no competing owner, previous service completed. This is a numerical certificate of the timing prerequisites, not proof of arbitrary grant success or caller admission, startup/all-off wrap, fault behavior, physical heating, or release.

Canonical archive SHA256 154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0, source acbca7e8a2a9438274995afefa1d8274ec37ad54. Composition and stationary reports pinned by script hashes. Source markers and A73 local guard bounds rechecked. All 256 clock phases and representative modulo stamp positions tested.

| Board | Max sample age through consume (16 us ticks) | Min lease ticks left | Guard headroom ticks | Max diagnostic age (ms) |
|---|---:|---:|---:|---:|
| RF1000 | 2321 | 904 | 900 | 21 |
| RF2000 | 3864 | 1964 | 1960 | 39 |
| RF2000v2 | 3864 | 1964 | 1960 | 39 |
| RF2000-X44 | 3009 | 1396 | 1392 | 30 |

6250 sample-age limit, 12500 lease ticks, four guard ticks. Whole invocation overcharged after reservation for sample age. Renewal separation bounded by period plus latest completion after equality. Diagnostic milliseconds derived independently with bounded overflow service and the actual AvrClock recurrence, not by treating the two clocks as interchangeable. Minimum inter-reservation separation exceeds same-channel valid publication bound by one clock at the limiting entry requirement; this is a strict arithmetic boundary, not measured spare capacity. Local progress-check-to-grant, PWM-high and WDI guard predicates checked. A diagnostic read returning true does not itself establish a reservation or positive grant. The condition of valid continuously available publication and actual reservation/consume must be maintained; no claim that every successful diagnostic read produces a grant.

Local exact report SHA256 0f0ea656fc143cfe08c44d9961c4d0217166eeff75e9f4a4ef7c282988809e66 (6979 bytes). Script SHA256 0c1cd8674a7dc04723dd14b73437660a793dc373f187f0ef91bed7dafb47e490. Hosted reproduction pending.
