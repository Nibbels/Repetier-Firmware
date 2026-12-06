# PR #138 final joint-window diagnostic — 2026-12-06

Canonical #1997 (47582018482), PR head 29bf9c773b4878e6fd946488fece9ab3c1afe7d1, tested merge a5c0d84cba9606b902fe80a4399490849a28e5dd. Host/build/A73/IRQ/CPU/direct energy and all four linked motion/transport/debt sweeps passed. Linked debt replay completed in 903.762 seconds. Only the subsequent joint-chain-window.py source identity check failed. Native #433 and Supplemental #953 green.

Authenticated actual canonical artifact 15960131201, archive SHA256 9d3ed1c571b67be14ffcbbe2d7433eb7dceff1f8b77111f44ea2fdf43195f7c2. The summary contains no host/build failures. Retain the original failed run status; no substitution for exact hosted qualification. Its original 340668441-byte linked-advance-debt.json and original IRQ/transport/energy/tail reports are the inputs to the final diagnostic. All source-epoch pins were independently enumerated before changing any. Only these two differed:

| Span | Reviewed prior SHA256 | Actual SHA256 |
|---|---|---|
| HAL.cpp setTimer through PWM marker | 9a25d55d582e3128c7bef506b0abc3b1fa36dcce388341b40f7a0ace3971ac43 | fe25503e8ac1efe85104028a08bf4bb367b639db4fba235198dd17790b2b3a45 |
| ZMotion.h complete | 9bc5984a349e2e19a0bee993ed09f97787190258f5c05c633beaafbe03928faf | 59e8d70c08ee302f16beec83cea2b916c3ed565a84771824b45bc5fd5dda503b |

Removing only the pre-CMP four-NOP admission gate and only the settled direct-to-nominal jog-transfer function respectively reproduces the old hashes exactly. The former retains ordinary queue arming and compare commits; the stable CMP case still charges actual linked work classes. The latter is outside the immutable ordinary queued epoch and changes neither layout, CMP nor queued stepPath. Preserve earlier reviewed variants and all conditional scope exclusions. No firmware or test threshold changed.

Local Python 3.13.5, all six analysis source files verified as Git blobs on 29bf9c77: joint-chain-window.py 72ab6a65a49f5a9ef4fba0f4374d3674a0d3b684 (prior), finite-window-demand.py 05624ff371f84a9d4b120c540eccba7ba7832c6a, advance_service.py 56cfd8600030ca5df87743de47203593c5ce3374, advance_arrival.py 8d137c2c995fded11f9e9b95d83bf3ab8c6a5bdc, irq_response_cover.py 889f32b846b5b43fb4b824a489e31e0b37351527, timer0_compare.py dea855a5b776159e9e5dfd842d2630b0d7035b3e. Corrected joint-chain-window.py blob 42d52d9cc86faf66fafd0ded43fb8885b952822e. Staged commit 06a73af70037747c4a75938bd272211afb9d63d4 on diagnostic/task0032-panel-jog-joint-window-20261206. Parent 3204257d already includes the six independent docs changes; production/test inputs except this analysis file remain identical.

Ran the complete existing joint-chain-window main against the extracted original archive, unmodified summary and linked reports. Exit 0, real 20.03 s. It verifies all four ELF digests and their report provenance, 18 motion-source spans and 13 ACK-source spans per board, 18 continuous + 8 nested + 8 stable-CMP chains per board, 170 observed windows per board (680 total), all arithmetic self-tests. Full derived report SHA256 c32b93bbc6b9549ee613fb47051c2c7540ead06104e9f5b8746e47f213d62073; reproducible with the pinned code and original artifact. Input internal build archive hash 9a79082c21049b699b206f48a3f5ec28d21d236cc493725c78fd3c08aef08356.

| Board | Exact ELF SHA256 | T1 full path upper incl entry | E own upper incl entry | Conditional E selection response |
|---|---|---:|---:|---:|
| RF1000 | 9bd0bd5faf4adffe441837e4fd7c0b61e8c3fa4e393fb9843bd37af396776c26 | 11662 | 265 | 3591 |
| RF2000 | 2201c195df1c2908f47150778e2635c2c78ce4ec7da1d9dc3a54604253844743 | 11986 | 283 | 4147 |
| RF2000v2 | 0d7a4f69ed31c460b6c14275a21666157610045d7e04e160276112192f3c8881 | 11986 | 283 | 4147 |
| RF2000-X44 | 44721fcbfd0a21c36f158d658e778dd070704390f190dec9d2310ba439371c8b | 11616 | 262 | 3748 |

Arithmetic case counts: eligible epoch 5888; prepared queue 12001; rare work 24377 valid + 13 zero target; transition 15003; zero correction 8400 windows + 59593 signed-debt transactions; stable CMP 4406; phase exclusive 25000; fixed profile 20000; signed excursion 20000; fixed phase 389135; fixed transition 372148; ACK span 115200; cumulative joint open 801.

All conditional bounds remain conditional. No all-window motion arrivals, physical E tracking under final admitted workload, all-window foreground completion, Timer0 wrap/RX service certificate or hardware release inferred. releaseProof=false. #140 now owns the next integration window: stage the test-only correction without moving #138 and reconcile on actual fan main with combined EEPROM schema 5 and all source/linked premises. Re-run complete exact-SHA checks. No change to #140, main or live #138.
