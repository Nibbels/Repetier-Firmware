# Task0032 — #1651 linked nonzero Advance lead evidence

2026-12-01 UTC+1. Production PR #117. Tested branch HEAD `a46fbbac784e88257c503da3539a41c6323fcdfc`; exact merge `f2237afcd29b9fc770eb61512a18c7be284f003c`. No firmware source modification relative to the all-green #1648/#84/#604 reference.

- Canonical [#1651](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46538440334) job 142272998756 SUCCESS, all steps including linked production motion and transport.
- Native [#87](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46538440357) job 142270674552 FAILURE at the artifact wait (60 attempts, ten seconds each). All four native builds, CMake selections and recovery checks succeeded; the actual exact-pair comparison did not execute. Do not mark the native gate green. Canonical finished/uploaded after the wait expired. Candidate 2cdde2be extends the bounded wait to 30 minutes and job timeout to 45 minutes, without relaxing SHA/merge or comparison checks.
- Supplemental [#607](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46538440335) SUCCESS.

## Independent archive checks

All four ZIPs downloaded, SHA256 recomputed independently and CRC test clean. All 24 canonical and 16 native ELF/map/image member hashes recomputed and matched to each summary. All eight ELF and all image hashes equal their respective #1648/#84 values in [Task0032-evidence-1648.md](Task0032-evidence-1648.md); all eight map hashes changed. Exact same source images are thus retained; this does not substitute for the failed exact-pair CI invocation.

| Archive | Artifact ID | ZIP SHA256 | Entries |
|---|---:|---|---:|
| Canonical #1651 | 15436956319 | f84e11d080a83655192dfaf533d97e49252610c2af37e247267b3ad51292cbed | 1588 |
| Native #87 | 15435628563 | ecb7aa79b9a494542fafb73f30691ad99cc32ec385d85bf5c97cda95fce7052e | 754 |
| Supplemental linked costs | 15434948085 | b7c3c7300622e1a03fc2d2c5a0a5a0e573a8d4a40a09be96ce710356563ec483 | 4 |
| Supplemental phase clock | 15433539917 | fea59cd6cb9e38215c206ea28ff1bb51f80064ed184d68168d77994ee153c81b | 4 |

Canonical summary SHA256 `5413818e4494526936e4708738edb736fed0fee073a709762ca0fdf1e8333cca`; native summary `b501583f0fc6fe7729ef98585aff7d52045ea661c3d60fc9f3f1c5b5eb7a42cc`. Canonical linked-advance-debt.json `bb2565699f14eb97dfe670106aa4f43cff1faaf28823d3790f112b6bbc3e22b9`. Supplemental checkout SHA file `e5b683f4adfe09f1c46e9211de64d58e0d7d27b3aeb5adb34a6056d7d2975a8b`; linked-cost-sweep.json `e8bebb7bef53d93d0fc5915c34b12147cf4bdcc492f4e151c9776ea08b9d8056`; phase replay.log `4cf9963f04b8a15daa0fc9a151856541a710af51d3a200966105e46b537c9e4e`.

| Board | Canonical map SHA256 | Native map SHA256 |
|---|---|---|
| RF1000 | 93a3e76420c90909553909f8ca7bbd0f03caf1c5fb519274a7c5cd5984e74fcf | 658cb72510114e0e04cc8c8dcb7062fd6e6e09f330c5bfd85e9911c5dfb69e79 |
| RF2000 | e3b81b275edf09849b0c1076baaf2009660b95dd217e648e55303172cb15ee35 | 783f10af7472b356eae92027a09f4e0d5988a47398139f55770628c0bae96b0e |
| RF2000v2 | 9c80c9bc65ee74c5bbebe82bcd58d0c2fe8fc1be72f3697c000696b4e3436fb4 | 670993ae29797be9efe2bdd4e6798ff770dbd05feaa89d1000eb1ca4ee9f99c4 |
| RF2000-X44 | 3d26cec5ae06f99fd3996ffab66f2b72df1df3619861dec90155e378196268e5 | 302720c8b672836a26cfb3e608eafd345a233f087900df8952fe6aa7f94d524d |

## Actual linked new cases

192 debt boundary, 240 physical cases, 64 existing serial joint cases and 24 nonzero-lead serial joint cases pass. New cases explicitly initialize a delivered lead at 1000 primary steps/s, then track signed nominal/ECMP/lead publications, cancellations, actual pulse polarity, reversal alignments and cooldown chronology through 100 actual completed slots. Net ledger: physical E = nominal plus ECMP + final lead - initial delivered lead - pending. Oldest conservative outstanding publication age is tracked; canceled opposite requests are not attributed a fictitious pulse. Serial dispatch only: no concurrent nested IRQ or global service guarantee. No held mismatch singleton observed in these 24 cases; the source can still hold a single opposite debt indefinitely until new publication/drain.

Across four boards (maxima in each column, not necessarily same board), factory E 280 steps/mm except v2 256; period 36 or 40 timer ticks.

| Target primary/s | E/100 | ECMP ratio | Gain Q16 | Extra E lateness cycles | Lead variation | Max single lead jump | Max pending | Max lag cycles |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | 100 | 0 | 1310 | 0 | 19 | 13 | 12 | 32700 |
| 5000 | 100 | 0 | 1310 | 0 | 173 | 13 | 47 | 170724 |
| 5000 | 100 | 1 | 1310 | 0 | 173 | 13 | 96 | 336099 |
| 5000 | 23 | 1 | 301 | 0 | 40 | 3 | 3 | 21148 |
| 5000 | 23 | 1 | 301 | 17000 | 40 | 3 | 29 | 551283 |
| 5000 | 100 | 1 | 16384 | 0 | 2164 | 169 | 976 | 650606 |

The last case starts with 250 physically delivered lead steps, peaks at 1207, releases to zero; net physical E = -50 after 200 nominal+ECMP steps and release of 250 initial lead. v2 pending 976 => 3.8125 mm; its own maximum age 617591 cycles. Across boards max lag 650606 cycles = 40.662875 ms. These are deliberately overloaded/synthetic witnesses, not mechanically valid operating limits or process-quality tolerances. Even nominal 1000/s can be overloaded by the initial acceleration/lead transition. Rate-only limits are insufficient. Lead jumps depend on attained integer rate, not configured nominal endpoint, and geometry/gain changes at joins must be counted separately.

## Next candidate chain (not qualified by #1651)

- 99a0e5a: independent elapsed-time upper compare count, including carry-in and bounded partial chunks/direction/guard.
- cbc1b28: feed the calibrated elapsed bound into finite-window own CPU ledger.
- 100a0be: exact reviewed source fingerprints and direct compare/flag writer checks.
- 991435e: step-domain base/ECMP/lead demand interface, explicit eligible-service residual, no chosen mechanical tolerance.
- 6403371: sum all coincident boundary lead changes, explicit ordinary slots per dispatch.
- b71a44b: signed direction-service envelope rather than charging every same-sign publication as a reversal.
- 2cdde2b: bounded native handoff wait fix.

Remaining: derive actual all-window arrivals from motion cadence/joins/foreground, control and direction counts, close physical tracking delay including mismatched singleton and no-Advance suffix at continuous junctions, integrate qualified E admission. Then measured FastRoot98 disposition, amortized logical profile and automatic smallest sustainable grouping, joint CPU/service and strict Timer0 wrap-to-ack <16384, all four final images, P0 and task completion. No release, no separate PR121 merge, no compiler or hardware change.
