# Recompose the foreground blackout with the Timer3 snapshot correlation

The existing A73 foreground graph already closes the fully masked
heaterClockSnapshot callee and its synchronization clone. Reuse that
graph, not a second disassembler or hand-coded cycle count. Bind the
reviewed source slice, five linked TOV3 skip sites, three calls of
the same closed synchronization clone, and the sole direct W1C
with exact immediate value 1 dominating all returns. Snapshot and
clone are fully masked. Track initially arbitrary TOV3 and one
possible new wrap through the snapshot DAG. At synchronization
return allow a new wrap before or after W1C. Preserve the full
callee cost and all unrelated branches. The original upper bound is
less than a full 16-bit wrap even at prescale 1.

Recompose all closed callers child-before-parent, then every
foreground continuous-mask context. Keep the existing P0 fields
unchanged; report a separate conditional bound only. In particular
this diagnostic does not establish a running-clock premise in
arbitrary recovery/terminal contexts, indirect alias freedom, or
an all-window aggregate mask budget. No actual firmware change.

The exact #1790 report has original continuous foreground bounds
924/1197/1197/998 clocks and heaterClockSnapshot closed costs
479/710/710/557. The prior independent local snapshot traversal
found 333/487/487/385. Recomputed caller maxima must be checked
by the actual hosted A73 run; do not assume the same reduction
in the global maximum. No release proof. FLASH FORBIDDEN.
