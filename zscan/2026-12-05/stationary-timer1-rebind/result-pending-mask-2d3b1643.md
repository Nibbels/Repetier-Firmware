# Aggregate foreground mask work — exact current image

Successful [run 47468182917](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47468182917),
job 145510057537, artifact 15910516748. Tested image 2d3b164321a34e41ec2d3a1ee325ec5fda55a82e.
Full report pending-mask-work.json.gz.b64, decoded JSON SHA256 9fd5fea417d9ad897314c260ca652ad98f1fccc433da033507b04994759e71d6 (134873 bytes).

The canonical A73 foreground graph already closes masked callees and tracks
saved SREG.I plus delayed interrupt admission. The new analysis allows at
most N admission-eligible instructions to execute while an interrupt is
continuously pending. It charges every masked/delayed instruction and
closed masked callee. I=1 calls follow the callee entry; returns allow every
actual caller continuation, deliberately overapproximating the call stack.
No optional phase/lifetime exclusions. The blocked subgraph is acyclic;
negative controls reject an unbounded masked cycle. Reuses exact Timer3
snapshot wrap-correlation proof, separately retaining unrestricted results.

| Board | Unrestricted N=0,1,2,3,4,5 (cycles) | Wrap-correlated N=0,1,2,3,4,5 |
|---|---|---|
| RF1000 | 919,921,923,925,927,929 | 773,775,777,779,781,783 |
| RF2000 | 1192,1194,1196,1198,1200,1202 | 978,979,980,985,987,989 |
| RF2000v2 | 1192,1194,1196,1198,1200,1202 | 978,979,980,985,987,989 |
| X44 | 993,995,997,999,1001,1003 | 821,823,825,827,829,831 |

This is a useful exact-image *aggregate* foreground upper envelope for
pending IRQ response, not an IRQ arrival or priority proof. In particular
the largest individual blackout does not recur independently after each
of a few resumed instructions. Scope: valid linked ABI/device ownership,
verified terminal heater-off truncation, nonterminal running Timer3 for
the correlated variant. Do not apply it to unrelated event SHA without
recomputing or proving equivalence. No changes to actual firmware.

Next compose with steady idle T1 min-spacing and nonstoppable PWM, including
carry-in from previous COMPB even if it returns after the next equality.
