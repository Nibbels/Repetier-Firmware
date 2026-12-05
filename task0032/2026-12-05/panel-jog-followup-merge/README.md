# Task0032 — staged panel-jog / PID / dual-pause reconciliation

Candidate: 4a9a41a36952a42ec32bea83843ede81739b93d4, tree 4bbb18fc89217698d8ba8e311d48dfcb2f76376b, parents ecdb5d626b788eb7ba4f03f35d65e0d796f661da (#138) and e681625c91b6a2b1fc23987538c69550d19d92d5 (#141 on the merged #144 base). Staged on diagnostic/task0032-panel-jog-latch-20261205, not on main or either PR. No new firmware behavior beyond these previously reviewed changes.

Reconciled the five overlapping files; three remaining followup files retained their exact blobs. The communication string and restoreExtruderTemperatures changes were applied against verified preimages. The temperature fixture retains panel stubs and PID EEPROM replay; the pause fixture combines the actual TemperatureController wait implementation with autotuneActive and retains queued-panel-jog and all three dual thermal scenarios.

Local host diagnostic: PASS, 70/70 scenario invocations (single and dual). Compiler Debian GCC 14.2.0, Python 3.13.5. Input source archive from 2ff5dddc84777f000c53f67881c9d04ff6d5df62, SHA256 adb3ab3729687343fb488f2a41bd5fc0ba2b5f5ec83436e7c590ca9eac326453. Compared candidate delta; all three changed production files and both changed lifecycle replay files were reconstructed and verified against exact candidate Git blobs:
- Repetier/Communication.cpp 1e20d178f4a0bdae7a91f25e77ada98914ed3018
- Repetier/PrintPause.cpp 712eee30a96b4bd02c06b48815b329e113989375
- Repetier/TemperatureControl.cpp dbc4bc72d145c789ec9eb882ad5f79f0776b977d
- tests/pause-sense-offset.cpp d04b9fc8c979765ae9de1018aa9d6a6bb7d9dbec
- tests/pause-sense-offset.py 407b4c1df60232579e70eab7b25f2f387df116b5

Other changed test/tool files are not inputs to this lifecycle replay. Ran tests/pause-sense-offset.py; exit 0. Raw local log SHA256 719e0bb5b0cca6910a77faf4a05528814525aea9b701f1a216e51874fe566f21, Git blob 2582ed1cb1be8cd28babe7d9dc3a83685595d139. The raw local log is retained separately; this record is a result summary, not a byte-identical copy.

Observed new dual scenarios:
- T1 off-hot: 3 ticks, T0=200 T1=85 warm=1 queue=0; PASS.
- Both on: 6 ticks, T0=200 T1=210 warm=1 queue=0; PASS.
- Abort: 2 ticks, T0=100 T1=110 warm=0 queue=1; PASS.
- queued-panel-jog passed both single and dual.

The combined PID/EEPROM replay and canonical AVR/linked/native/pair qualification have NOT been run on this staged candidate. No release/hardware claim. Main 157251bf still under push qualification (#1984/#420/#940); #141 #1986/#422/#942 pending; #138 old-base #1983/#419/#939 not valid for eventual merge against new main. Preserve branches of active workers. If #141 integrates, reconcile the staged candidate with the actual new main ancestry and recheck all current heads before any PR update. Do not start another full workflow solely for this preparation while prerequisites run.
