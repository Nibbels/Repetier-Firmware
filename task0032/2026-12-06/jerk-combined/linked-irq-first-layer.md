# Combined jerk — first linked IRQ/Timer1 migration

The exact combined production stage is da00316de7a3939bd844d49fec83db337ccce3ef, tree 34e0decd9719ac405118cc33f2d63f5d6de2b8a1. Its standard build/host preflight [run 47590643376](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47590643376) passed, artifact 15962542564, archive SHA256 d66b99b5304973f3f3e7ef265fd1070a4714b061f07128891839da3dc7505b00. Previous host-only attempt failed at event-log AVR compilation because it did not install the AVR toolchain; the repeated run installed it and passed. No claim that canonical/native/pair/supplemental qualification has passed.

## Measured resource changes on actual combined builds

Compare original combined panel/X24 merge b4bb7f0e9149d5e1ca56dc92e85f212a9b5bdffa (artifact 15961887495).

| Board | Old flash B | New flash B | Saved B | Static SRAM delta |
|---|---:|---:|---:|---:|
| RF1000 | 245664 | 219720 | 25944 | +2 |
| RF2000 | 252488 | 226516 | 25972 | +2 |
| RF2000v2 | 252490 | 226518 | 25972 | +2 |
| RF2000-X44 | 248206 | 222236 | 25970 | +2 |

## First linked proof layer

The unmodified Timer1 diagnostic first failed at the required obsolete gainShift6 witness, not a measured hardware deadline. After removing that obsolete requirement only on the unified-energy architecture, the graph rejected an unclassified loop in queuedEnergyPeriod (RF2000v2 0x25ea2..0x25ea8). The three actual new interpolation index shifts are ASR/ROR/DEC/BRNE with immediate fixed counts 3, 5, 6, consecutive value registers and separate counter. Require exact entry and branch topology, and reuse existing counter-write and context checks. Require absence of both retired ramp/gain owners in the source/linked program; no source/linked work is dropped from the graph. The direct-energy entry remains tagged. All unknown cycles still fail closed.

Test-only blob identities: timer1_own_budget.py 9e149d0c793cf90491ef58c9d43bd1524dd92f7e; timer1_path_budget.py cffa9cc3a79d4c07f65f1344b35fc2b137b3d69e. Original source blobs f3059408d0634bb968e5cd3b633ca5f54cdf08d7 and 57f73ba5cacc98679d06218c7d12ce4e4e750d2b.

Run irq-mask-cfg.inventory(zipfile, board, True, timer1_budget=True) on the exact new ZIP and old #2002 ZIP. All 4 new graphs pass (2910 connected work classes each; one completed nominal slot maximum); on all 4 original images, entire vector 17 report equals the original #2002 canonical irq-cpu.json vector 17 entry, including conditional work classes, costs, and cumulative curves. The new PWM-sample-state extension and all downstream joined timing proofs remain to be checked; the complete CLI run was stopped at a local timeout, not marked passed.

| Board | Connected own body old/new clocks | Intrinsic admission gap old/new clocks | Vector 17 own stack incl PC old/new B |
|---|---:|---:|---:|
| RF1000 | 11652/11688 | 2054/2058 | 93/94 |
| RF2000 | 11976/12012 | 2060/2064 | 95/96 |
| RF2000v2 | 11976/12012 | 2060/2064 | 95/96 |
| RF2000-X44 | 11606/11642 | 2035/2039 | 95/96 |

Conditional CFG bounds, not measured operation WCET, no nested IRQ time; +36 clocks own connected upper bound is not a new speed/throughput or release claim. Full same-image joint IRQ/foreground/thermal/Advance/CMP/service proofs open.

| Board | Exact new ELF SHA256 | SHA256 of local board inventory JSON indent=2 |
|---|---|---|
| RF1000 | 447e91a42047ad255c3530b2ddd7c3ec7626160c3e9ad1c1511756790a37da5f | f8aa1f4059de2147e7868d72a4f1c0e5d38aaec817269487c1ec7a3733578e82 |
| RF2000 | f776b7c0bf815dbf6541292673da2023df5f226f9125025ea17bf9f5aecd6069 | 0bf45f611620def1b54e6063179a0bcafba91aa4bbdae5c7028565e14602cda7 |
| RF2000v2 | 27fab3530ea2d8a5765bc117d7d4665b736970d8dbddd7e5159bcddc595487d5 | 7846e980bfd2f813fd7d4ca92e74ef4f0b4269b2a2955fb96340d3f25d1d5d9f |
| RF2000-X44 | 8bf2bb91b769a17c803f1232724823f18efd39e537efea547eb640838159345d | df067febf10c95e5a7fcd35a0e5414c172dab725bb53884040c26c0c46cbe9a7 |

Reproduce via importlib loading tools/task0034/irq-mask-cfg.py with tools/task0034 on sys.path; verify original ZIP hash; call inventory for each board with constant_pwm=True, timer1_budget=True, save json.dumps(out,indent=2). Compare old vector 17 report to old archive task0032/irq-cpu.json. Full bulky local reports are identified by hashes rather than copied here.

## Separate X45 finding

Audit source [original regression](https://github.com/Nibbels/Repetier-Firmware/blob/dbdba930bb3e32fce13ead117f89f8cd68076deb/audits/2026-12-06-merged-followup/x45-cooldown.py). Original 5/11 failures reproduced on 57af7862. Repair [6ed7fa0f](https://github.com/Nibbels/Repetier-Firmware/commit/6ed7fa0f87b915ab2abdd14a226afb87bfb605e4) stages CaseFan.cpp only if !offPending before automatic requestOff(false), preserves explicit request reschedule and thermal precedence; new discovered tests/x45-cooldown.py and extended tests/case-fan.cpp. 11/11 pass and case-fan regression passes. Baseline stdout SHA256 59d17ce56b30a3fd79ffdfcb29900cdd48f30d303cf53cea8700f818c657c880; fixed stdout SHA256 0d5356239dded74156b848da6ac8f7bb541b1730fa5a30459047be3afc664bdd. Separate unmerged stage; rebind and qualify after current #138. No physical fan acceptance or release claim.
