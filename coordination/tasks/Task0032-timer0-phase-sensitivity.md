# Distinguish board costs from Timer0 prescaler phase

Owner follow-up: compare X44 with RF2000 without adding a model-specific
timing workaround. Exact #1797 and #1805 nested replay, no extra SREG
delay, stable CMP -32, 5000 primary/s: RF2000 and v2 1088 clocks,
RF1000 1318, X44 1322. At 1000 primary/s RF2000, v2 and X44 all 1088.
These are maxima from different paths and phases, not equivalent
single-path cost measurements. A cheaper E vector can change subsequent
relative compare phases; the extra 234 X44 clocks have not yet been
attributed to a specific nested vector.

Add a bounded targeted phase probe to the existing linked interpreter:
same three 192-slot segments, gain 1310, ratio 419430 Q23, 5000/s,
stable CMP -32, no extra SREG defer, stock 36 or 40 tick E interval.
Vary only the absolute starting clock offset 0,8,...56 clocks relative
to the Timer0 /64 prescaler. Timer1's first release shifts with it, so
initial Timer1 lateness is unchanged. Offset zero reuses the full
baseline. Other seven probes retain all pulse/debt/profile/CMP/stack
and gap-localization assertions; omit only the redundant expensive
finite-window scan for these additional cases. Original suite unchanged.
Report per-phase actual gap decomposition, debt and response. This is
a sensitivity probe, not exhaustive 64-phase coverage, arbitrary
carry-in, real oscillator/host timing, nor a joint workload proof.
If needed, target additional phases or reachable preemption states
after comparing results. No firmware changes or variant-specific
selection. Exact hosted execution passed #1821/#1822. Compare only
after applying the [corrected Timer0/RETI chronology](Task0032-timer0-hardware-chronology.md);
[current paired results](Task0032-evidence-1821-1822.md) retain the
nonuniform throughput and E-age changes. FLASH FORBIDDEN.
