# Localize intrinsic Timer1 exclusion intervals

Exact #1797/#233/#753 all green at 23ed7e9.
[Durable results and manifest](https://github.com/Nibbels/Repetier-Firmware/tree/ba02e73b710e46c7fe7711fe7dbc41aab249cc6f/task0032/2026-12-01/push-evidence-1797).
64 nested cases, both SREG models, no gap >2048 clocks.
Longest ordinary gaps 864/872/630/864; stable CMP 1318/1088/1088/1322.
RF1000/X44 stable-CMP witnesses begin at vector entry and exceed the
strict sufficient 1280-clock tagged-byte deadline, but do not establish
DOR or full-system behavior.

Use the existing checked connected CFG Plan with a reset before executing
any abstract eligible instruction boundary. Max and reset commute at
merges. Preserve full-vector costs, loop witnesses and exhausted-slot
exit restrictions. The additional scalar pass reports the maximum
intrinsic own fragment and last instruction address. Includes the
instruction after the previous eligible point; entry latency, higher
nested IRQs and post-RETI resumed admission delay remain separate.
An eligible boundary need not admit RX: a higher vector may win.

Add actual longest-gap start/end PC, nested E count/cost, T1 own cycles,
linked work class and reason to the existing nested replay. No large
trace archive or separate interpreter. Check inclusive decomposition
and own-vector containment. An observed inclusive gap can concatenate
multiple intrinsic fragments when E consumes a gate; do not compare
it directly to one static fragment. Localize the concrete CMP path
before choosing an ownership-safe earlier gate or shorter masked
calculation. This diagnostic changes no production code and supplies
no release proof. Exact hosted execution passed #1821/#1822; see the
[paired CMP improvement and limits](Task0032-evidence-1821-1822.md).
FLASH FORBIDDEN.
