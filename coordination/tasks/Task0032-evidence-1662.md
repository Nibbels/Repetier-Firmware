# S3.98/C25 — fully green #1662/#98/#618

Head b93c07df3e6599295b75c39cefe6cf9f5b7ae82c; base dee247eba2a46bfd38c6a0bc0634c9024538b786; merge 0c3bfd726073b1f48891c5cb07da70b768a4b3c4. Canonical run 46620559767, Native 46620559766, Supplemental 46620559875: all completed success.

Independently downloaded SHA256/CRC, all 24 canonical and 16 native manifest ELF/map/image hashes verified:
- canonical 15473666047: 6d2bf72ce9d12b5d86f71501d2f57455aa665df156c2e27ee24bf995cb94ad98
- native 15471969161: 51efe88e623e344258b900b0661faa4024d3421645730004bf86e80249d9516b
- supplemental phase 15472262272: e94895faac204b38f775c7560a18cd4530152fefe23f82a77ee7642d4b66c2b3
- supplemental costs 15472227492: fee086f5e4c04afc934c344062d98a725a1d0ee5b383c9b8ada52684c6e183fd

Canonical summary b1d207beaa5f18c05e5d17facb92ecc663b2031dcb1f5d744d6bbb09146e03f9; native summary 97dc587a8938bfe062af438897f52aac0ba808c0528140ddb7e60128c92580a5. Canonical report member hashes:
- a73-linked.json 4f674e232fad0dd826df4260de793b928e343aa7635cfc5ef48dacbfa5098ffe
- task0032/linked-fastroot98.json a27bbf2cd1d958cf308a1da293aa3006ffd2e0b4aa79a73e37b60f5650b94192
- task0032/linked-advance-debt.json e34297c7a0d4d6dbbb06f43a7b9dd0cdd94147378d684402f9b12821274537cb
- task0032/irq-cpu.json 61171c35fd8dab8ef006105ff6f1f09858420ac2bae726e07bad5833b1e80065
- task0032/advance-service.json 8baf58f29a8e4c3c7e0f0a2442773c902d7c674963793007e4061fe026baf1bc
- task0032/planner-window.json 2b2a5ab1ca8d4aa7171c7309935c5e7a129e0ea8023d8a86a22abc025b33cd4f
- task0032/e-demand-window.json 10a5b7848df0f0b0ef9c40a4b0da5f3983702f11a125ca8543ebec7536d860e4
- task0032/e-service-admission.json 90950f75811d7295fec1313193a905981e2dc57aa6765c75b7611bd3de5d0847
- task0032/linked-energy.json 1224a52de13bc3fa8a07d237a0bd8c36c32fd2f2b615ce101de1c448f1bd7e42
- task0032/linked-queue-packs.json 6976ad67f8050bc21be749a1de060c0d56dfb132f8885d45519d8d8f038b61ae

| Board | Raw Flash | Padded Flash | Padding | SRAM | Raw delta vs #1659 |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246898 | 248982 | 2084 | 5779 | -72 |
| RF2000 | 253300 | 253556 | 256 | 5743 | -92 |
| RF2000v2 | 253304 | 253560 | 256 | 5861 | -92 |
| X44 | 248996 | 249636 | 640 | 5758 | -72 |

All four: exact floor integer root 84 B, 1271 linked cases per board, min/median/max 275/293/314 own cycles, stack including entry PC 7 B, no numeric mismatches. Normal positive FastRoot98 three proven paths 141/146/142 cycles and 9 B stack, 622 linked numeric cases/board. Nested RCALL regression 25 cycles, 9 B. All source/linked and recovery checks green, no global release proof.

Exact E comparison-anchor checks: 1716/board, 6864 total, min observed slack 643 cycles on each board (non-nested single segment only, not a generic jitter bound). Overload residual maxima 968/968/975/967 steps; maximum exact lag 3282741/3282742/3282742/3282739 cycles. Same-image RF2000v2 conditional pending-selection 5804 cycles, service own upper 283; this is not yet a sustainable admission or physical tracking tolerance. Keep #1659 historical evidence. No hardware/compiler/setting changes.
