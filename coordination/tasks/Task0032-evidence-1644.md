# Task0032/0039 exact integrated E candidate #1644/#80/#600

Head 6591175b9cd98019d5b8896b999696a6e9e1f5b0, tested merge 8c119b1984ada6ae62100c512e3d2b8d7f77b5b0. All four ZIPs downloaded, independently recomputed SHA256 and checked ZIP CRC. All 40 summary ELF/map/image member checksums recomputed and matched.

| Run | Job | Artifact / entries | SHA256 |
| --- | --- | --- | --- |
| [Canonical #1644](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46519784814) | 142205143192 | 15427856582 / 1581 | 790511de33bce9f05afee8c90daf54a740e4a40afb199277167b8c6dfa1ad7d9 |
| [Native #80](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46519784714) | 142205104463 | 15425259994 / 758 | d097f1af2f569c71f2ceaa5d66ec88bbfe9ba8a6d66e5275886c548a9d79e624 |
| [Supplemental #600](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46519784803) | 142205110749 / 142205111201 | 15427335508 / 4 | 4dbb973499d22572a6f84ee12ce08c34f16548d60080c5b60ba552b5f1bcef83 |
| Supplemental #600 | same two applicable jobs | 15426049932 / 4 | 794a310128b96de2a1050b495b6a878b0c498fc26fb5676272e82fbc6adeac8f |

Native #80 complete SUCCESS including native/CMake recovery builds, pair comparison and revised exact overflow audit. Supplemental applicable jobs SUCCESS. Canonical overall FAILURE: all four builds, regular host, A73, independent IRQ ledger PASS; actual-source energy replay fails literal escaped newline in HAL binding; linked Z chain fails old immediate E0-edge assertion. Other linked reports present in archive. Not full qualification.

| Board | Raw flash | Padded flash | Recovery padding | Static SRAM | T1 stack incl. PC | E ISR own body / stack | Conditional free bytes* | Conditional heater response |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: |
| RF1000 | 246966 | 248982 | 2016 | 5781 | 96 | 255 / 19 | see A73 | 23245 |
| RF2000 | 253418 | 253674 | 256 | 5745 | 94 | 273 / 19 | see A73 | 24085 |
| RF2000v2 | 253422 | 253678 | 256 | 5863 | 94 | 273 / 19 | see A73 | 24085 |
| X44 | 249114 | 249636 | 522 | 5760 | 96 | 252 / 19 | see A73 | 23472 |

*Conditional diagnostics, not release proof. Raw flash delta vs #1639 +148/+172/+172/+160 bytes; SRAM +7 all. Both dual variants exactly at 256 recovery padding; do not lower. All boards progressGrantDiagnostic.verified true and guardSatisfied true (coarse grants 806/1051/1051/890, actual progress-check-to-grant 660/828/828/718 cycles, guard 1024). Linked E sample-to-clear upper 7 cycles, earliest compare 65, phase replay 4161536, arithmetic cases 37800. Native conditionalAckUpperCycles null on all four; global wrap-to-ack not closed. A73 conditional heater response is not a final global proof.

Exact SHA256 member hashes (canonical ELF/map/application HEX/combined BIN/combined HEX; native ELF/map/application HEX). All eight EEPROM members = 788e5ffc44ae4ee912fe01f495951f96b0accd5705e184dcaea197d8b64856a6.

Canonical:
- RF1000 a2ce0c058461001168d78e0eee616978bd5d19c76463e0914a93442214814031 e36b0fb8c4f92f924c080b110eda34bceb8ba6183655dcc73c677f1c8e318866 b714caccf2d74ff5e2ae17d753d15768db5542fb7f2fbf29e4ffb0356a44c8c5 3fd38024a7f93184603c50a40e5bec37b960c20ce35f02b4a01e177fd8585dfe 52baaf6f42f83361046478ee2c808e11cea3c4be3d96e9cd2f89602122bb15c5
- RF2000 6289a132e42677af5b70f980bb37fac6273a1a9735398b91641a15316a716f43 d96a08fb1883769e765ea003719101b429d7f75135af6aa24e5533386165de93 b03f57da2b082b57f203a51582d2ab5ead09ac2e475e2102ddfaffda6e9825e5 d8bc3ae486e5cdcb58b9753d906184aae2fc5c096973c16bdc8a580199250421 f2ec43aa528968efb512c1fc03a5f63f55702dac03df8cea5ff8353f900eac03
- RF2000v2 03f9c89e4f24fc167bf4d0162b20ad76b9a3e977fa699693759461a73ad4d9dc b1ce54d396082499d77a431d7e6f1a7615bacda4354b949c0735d605128a24cd 052d65407a71145eb48f9ef9e6cefe716d72486489e5097715a4f94ace52bbbd 98cb7c1073046bec9280bbb58a9bb4fbcd7d20824bbaab067d682632571ca7fa b05ec2f713cc1cee2abf512ef7d44fe425d82fa5ceb8e85fca07d35364a321e2
- X44 97ab20edf50da6e5b7a22f8be30c9ff471a5f7463bde0448737f8777744c24de 48e46244f1ae401ce318941e21746020167b7ca1329ca29139d1782d274ffb5d 01ad500ff6ba29a0614f129680084f8623b964fc006485a465959c42174da7ab 5cfd6aa29a34d90b69fe3fa4348a79f0871f2432204ff94545d6b7d02766c329 567899c0ed954495f00ab7e1716d0fdb099541159f1c498b663924df8f4f12f0

Native:
- RF1000 f36ad9aaebe6e76ab85781208c993922af801db20f1ba189da2b7df5cca9f23d 2518956334206ecbd2e29f4958cddacffab45ef1bc296fd9d46b416cd9e4877e 820d5bf4ea1f1b85fc6a6b7b4c188d65a635569a3b43343b179cfe61bdc754ae
- RF2000 b49c2430ba754c68a084c4b6e9731c9a6d7c97187b77c4d67ecfb16842cc3b44 c501476344e38d8c25d17c3fbb6bbedbf606babb3436ca4bf06285e19cdb3ae6 5b98204cd86cacc737237efa74ed3f88c33fd6ccd36ead051fac0a3973a7715a
- RF2000v2 bcaa57055def50b570e95c14a6099e719a190e35253e0126dfba4e587fe533f4 f0531088972699a68b2f1fb167b864abfbf3e125ddb57dc845fd78f03fcf62b9 6a28407e5bdbf7ad39f18f33dbb0308e253969f76e1a3eb2b33173bcef19ec6c
- X44 09cc1220fdfb2ffbefe2bb926b7e7584ae8fa400da9d75407925a396af26f2b1 401331cf9b9f3fe6cb2c424a51ed698a08637845e4ceaeb686f65f062c8eec9b 847320b4136580c0da74a984dfe6a6f5727ff3c8df9aa57ecefc05878a90c682

Report SHA256:
- canonical summary 32ff970a136e253bceccc6a94f058e46c4ebe0dd4d22686f3bec77f8aada4090
- a73-linked c5f8622c020699535fcec86fbdaf77211a627c8a4694ae5748ce3aa960d321e4
- advance-service 62b73c2fe8f93052c70aa918c2a68db024aa41e077884b442e019e0736accd76
- compare-tail 83ed98f0345541e227f517e945a08471808f756088419069dab4531828f94173
- finite-window-advance-example a5edbd5b05490d7620939bfc46b5795110d1aaf7ced9d25535779c2f4104de46
- finite-window-demand 2381aeef4adee97d6fc3273730adbfb40b210e65ebee5796c23be365a79c5a34
- irq-cpu ee72efc171c7a3913cd748aca24f7445717a9eaa9943473a371c6c887b69b2f6
- linked-cmp ea547b916ec2ee1239f5c3642174b4c051ebe2a2d8fa5c37abc2034347eb790e
- linked-decimal32 a69080e8c6f15893547b9ef97c886449a26b7df24df08eef8e1a83e7bd217ace
- linked-digitflow 5890c071215d22f3538aa7cef4a52aaa589ed0ba8d00db1ec189855066509663
- linked-energy 26ca9bac22eb867d043e8b3657bd6bcd7d6c32a4fb9d9318a2ffac9f0ebce326
- linked-queue-packs bf2d85c06c6af337058be68718f647ef59ff2392421154fe15a170bebbef2c36
- linked-ramp 3a758a33fa9e1f0ac43574f8ee070d08b89115b15e24bc00044c60b58fff5f87
- linked-transport 3d89bcd8b53ad91e80cf311ac74df9a866138afec85fdc67546e0e68859e7023
- planner-window 2b2a5ab1ca8d4aa7171c7309935c5e7a129e0ea8023d8a86a22abc025b33cd4f
- uart-wire-bound 905346d97a4d93f1fb39b3a95a8d7e9a7de291c16ed3bfbcdb5a949a2cee13c2
- native summary fcb7c0a7271bae987ce921439df796e29aba31d6ef9b3c7941f67704341c98c4
- overflow-readiness babd880b2ee30d98ea7459d0b4b5ba6f3d16348e252bbc85e9ea2738f5617ae4

Descendant c6e39eb corrects literal newline and models lease expiry at first or second IRQ-open point of actual queued E publication, normal plus both signed directions, asserts no nominal/ECMP request after fault. 7606f71 and b28334f add actual linked physical E edge chronology and serial drain (not nested real-time proof). New tests unqualified pending CI. No production source changed after #1644 in these commits.
