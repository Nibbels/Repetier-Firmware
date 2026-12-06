# Unified-energy integration — archived image IRQ, DWARF and arithmetic rebind

Actual main: 91675a6b71a4c746289a41e73dea398570307511; #138 merged after exact #2003/#439/#959 green, actual tree 2d95a856ebd36f6860beec37939930cb187d823f equals test merge 75be7485. Actual push #2004/#440/#960 pending at this checkpoint. #139 rebased without changing any original assertion at ef7f03850d238f2f4fb5c72d4b5da30d16c7674b, new #2005/#441/#961. No production changes in either proof migration below.

Unified energy stage ancestry eb70119f7db13ad872944985385cc5eb180f4442 includes actual #138 merge. Original combined diagnostic build da00316de7a3939bd844d49fec83db337ccce3ef; artifact 15962542564, archive SHA256 d66b99b5304973f3f3e7ef265fd1070a4714b061f07128891839da3dc7505b00. The hosted replay validates all four ELF SHA256 values and compares each archived production source member against the staged checkout. Generated sketch comparison includes the exact Arduino.h/#line prefix and one optional trailing newline. First diagnostic attempt failed because it looked for Repetier.ino rather than Repetier.ino.cpp; corrected the provenance test, not the source.

## Full existing archived-image IRQ/PWM and A73 diagnostics

[Run 47635095617](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47635095617): IRQ and A73 jobs succeeded. Original full archive retained unchanged; reports identify da00316d, not later staged commit.

- IRQ artifact 15981965178, SHA256 578a3d9911f9fb4291c4787f4923ae7f2010a2b398fb8e90151a3d10fe827d4c, inner irq-cpu.json SHA256 1250d222eebc2f33ff66b3f6863c8a800af00ad44bc0a433cef222cadee0c7d4. Four closed Timer1 conditional graphs; complete PWM-sample-state product reports and Timer3 prerequisites present.
- A73 artifact 15981735814, SHA256 113c8d98b679b550315f57f61b27ced70e869c48609c259dc7031552a91a1de2, inner a73-linked.json SHA256 c212c457ca3703237e135b940d5994c9f5df3f8b7ecc85dad38b26b812ce7f15. All foreground/IRQ admission components closed, but reviewed inventory, composed response and other P0 release obligations remain false. releaseProof=false, physicalAcceptance=false, timer1FullInvocationWcet=null.

| Board | PWM unrestricted own body cycles | Conditional sample-coherent PWM body | PWM stack including PC B |
|---|---:|---:|---:|
| RF1000 | 1512 | 1209 | 40 |
| RF2000 | 1795 | 1371 | 40 |
| RF2000v2 | 1795 | 1371 | 40 |
| RF2000-X44 | 1604 | 1284 | 40 |

These are separate conditional/overapproximating graph quantities, not joint service or global latency certificates.

Source replay job failed (artifact 15980728759, SHA256 97f9c67aef33e146ed6f312cf42f413d32d7e6d1ec81a94734ca37335d70349f): advance-potential, packing-domain, direct-energy-host, compare-tail and transport PASS. queued-period-replay still extracts retired ramp/table code. linked-ramp and linked-energy first rejected missing historical GuardedRamp DWARF. tool-motion rejected current checkout SHA != original image SHA as designed; do not weaken that exact-event requirement.

## Migrated DWARF and linked arithmetic

[e35311fb](https://github.com/Nibbels/Repetier-Firmware/commit/e35311fbb2e2876a5a6fbc3fe66c61e27612a7fc) updates current-direct-energy-linked.py (blob 482482a8a2aa8a8db64d62d6e81a1a67536c8710). New union chosen only by actual archived Motion.h/StepExecutor.cpp and exact retained union references; require GuardedRamp absent, preserve old validation. Local checked_layout on all four da00316d ELFs and four #2002 b4bb7f0e ELFs passes. Slot 69 B, Limits 25 B. New complete referenced PrintLine types 25/24/24/25; old 25/25/25/29. No ABI/offset relaxation or physical motion claim.

[932c46ba](https://github.com/Nibbels/Repetier-Firmware/commit/932c46baed1eb881a5868d801eb5c4e2c81bc73e) updates current-ramp-linked.py (blob ce198b2900ebcc6017109a1652743fa0c43b7f45). Retains entire legacy path, all distinct old endpoint inputs and the existing cap oracle. Unified mode rejects actual linked legacy owners, checks both full table byte arrays/near-Flash ranges and real quotient+ABI. Full local run on original archive passed per board: 64 endpoint, 134 cap, 8991 period cases. Total 256 endpoints, 536 caps, 35964 periods. Full report SHA256 026daa100a75be4efbae820699fc48a2e7ae45c0e4fbf32117c41e18c429e022. Reproduce: extract verified original artifact, checkout 932c46ba, python tools/task0032/current-ramp-linked.py --evidence /path/extracted --out linked-ramp-migrated.json.

All four boards identical sampled period cost:
| Denominator domain | Cases per board | Min / mean / max cycles | Max stack B including entry PC |
|---|---:|---|---:|
| 0..511 | 512 | 47 / 639.363 / 674 | 10 |
| 512..8191 | 7680 | 87 / 125.628 / 136 | 7 |
| high knots/neighbors + seeded probes | 799 | 78 / 79.962 / 86 | 7 |

The exact arithmetic/ABI result confirms the isolated reciprocal measurements on actual combined images. No all-denominator linked high-domain exhaust claim (full 65536 host oracle separate). No physical trajectory, guard cadence, 32M long-wait, powered lease, full joint demand, or release claim. Next: migrate queued-period host witness to new precomputed scan + shared energy owners, actual full direct/guarded XYZ/queue/Advance replays, conditional source-epoch pins and joint budgets; run exact tool-motion on new event SHA rather than weakening provenance. X45, #142 and #143 remain staged/awaiting integration. No flashing.