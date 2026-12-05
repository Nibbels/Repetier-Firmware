# Task0032 — #138 combined PID preflight and dual-pause integration

Current main 0afc391aa42777429463150e60e5a7ded05bd1a3: #141 merged with exact test tree 608ab5778e3e6cd1a4de9f06f40b2a28461fba58; PR checks #1986/#422/#942 green, actual push #1995/#431/#951 pending. Previous PID main 157251bf exact push green #1984/#420/#940.

Combined #138 #1994, test merge 66c08497b9eb89eba44e7a355392a884e2a7934c, all four builds passed; host temperature-control-replay failed compilation, sole summary failure. Artifact 15958527386 SHA256 2d15c26097dc90a658e8bddbb8145cf33051afd7ba8317f7c74c8663eb9cc452. First test fix 24b7f93d updates three FactoryDefaults calls; its targeted preflight run 47581755698 exposed missing closeMaintenance and the wrapper constructor signature. Exact source from artifact 15958209453 (SHA256 72f9ff5002acdf478b1ad8f717762a21fea8886dc24fb277055acd7ad24f538c), inner source.zip SHA256 02cc6650990591ebb0c9dd37beca5e940e8c570f15117e22d0733fad287fc0b9. Execute actual closeMaintenance with default-inactive PanelJogKeys, reject unrelated release, align the constructor wrapper. Verified local edited blobs match the pushed commit 29bf9c773b4878e6fd946488fece9ab3c1afe7d1:
- tests/pid-autotune-eeprom-device.cpp 4ec29c7c7b0bc23e0bed0da9b3c0fed586da38cc
- tests/pid-autotune-eeprom-fixture.h 7039f118476bfe0628970cca3e63ee56b2f6efec
- tests/temperature-control-replay.py 0422ba0dd968977522ac1457413fb0b403c430b6
Production tree unchanged c9fed7fc0024361e75b9c4b4f8ead06a9b454917.
Local diagnostic Python 3.13.5, GCC 14.2.0: 370/370 cases passed, all nine actual menu/PID persistence cases and both fault paths unchanged. Raw log SHA256 5750e20cfbcfcd438b3b12fdec19a4fe5d8cedcd0b342d0bf849071dba857fb2. Compressed raw log included (SHA256 44a584b45fd75176496d1946af780bb706b0b06e0cb3f43e69d106cdc9e115aa).
PR #138 synchronized with actual #141 merge ancestry, new head 29bf9c77, base 0afc391a, GitHub test merge a5c0d84cba9606b902fe80a4399490849a28e5dd; required checks #1997/#433/#953 started. Finite diagnostic only, full exact-image qualification required. No hardware experiments.
