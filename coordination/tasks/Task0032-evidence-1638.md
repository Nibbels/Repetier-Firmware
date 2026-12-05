# Task0032/0039: warmup storage elimination evidence

Canonical #1638 run 46505590802 (job 142155063174), native #74 run 46505590868 (job 142155046925), supplemental #594 run 46505590799. Head c455106d3941ff647c71439be572468d92ba8224; tested merge 6379883c8c3e3b2010dd6a31c0f173a20fae913a. Four canonical and four native builds, native CMake and comparison, A73, actual-source and linked production motion/transport replays PASS. Native #74 full PASS (including source audit); supplemental full PASS. Canonical overall FAIL because independent IRQ conditional path witness still looked for old direct profile absolute offsets, not because of an unresolved raw interrupt-mask cycle: all boards report conditionalOwnCpuBudget.error = AssertionError(('acceleration', set())). Audit source correction 1e45c835e0200087e75039fca98fce2d63477cb3 updates 84/88 to 80/84; exact compact layout witnesses remain mandatory. No change to release gates.

All four ZIPs downloaded and SHA256/CRC independently verified. All 40 embedded summary ELF/map/image member checksums recomputed and matched.

| Artifact ID | SHA256 |
| --- | --- |
| 15421092685 | 17021979bbfb695900c6051b948a66ad87db6ed23381069964d65ee73a979889 |
| 15421915568 | 552097471d209ae37b9d3c3f087dfb532309f82a872e2dd4b025a5e68a018fc4 |
| 15420776228 | ed54133118c7720170aa55812794c9e22a415b2887a848022cc092fd3b5ef922 |
| 15420711292 | 9aa83d7412e50158fa3b7a366c67fb34753d46ccaba74896dbc73ee18b484903 |

All four boards, both build families: PrintLine 99 -> 95 bytes, queue 2381 -> 2285 bytes. SRAM decrease exactly 100 bytes, no union, one constant 100000 ticks. Unpadded flash decreases 68 bytes on each board. Padded sizes differ by linker layout, not actual code savings. Raw linked per-vector stack and acyclic masked body bounds are unchanged for all seven audited vectors on all four boards (compared with #1635); Timer1 stack 96 bytes including PC, masked cycles 2408/2415/2415/2386, respectively. Overall conditional service admission remains open.

| Board | Unpadded flash | Padded flash | Static SRAM |
| --- | ---: | ---: | ---: |
| RF1000 | 246840 | 248444 | 5824 |
| RF2000 | 253268 | 253574 | 5788 |
| RF2000v2 | 253272 | 253572 | 5906 |
| RF2000-X44 | 248976 | 249356 | 5803 |

Exact member SHA256 (ELF, map, application HEX, then with-bootloader BIN/HEX for canonical; native ELF/map/application HEX). All eight EEPROM members = 788e5ffc44ae4ee912fe01f495951f96b0accd5705e184dcaea197d8b64856a6.

Canonical:
- RF1000: 1bcc043a9ff4c55a184ce04105d77db9335fd83583a32cdeeb535793b4185561 2edcbafb1262c852afcd4604726e2f7be05ab0dfcabd2b31d46b79853632c74e 3be3c723f21da50326296a63855116a70ef2f77bed8f8ced5cb4567e97dc30e1 b0180de57dbf1710b1e3404b838103bc4ed509ecba6ceed92cb1379770777d18 e9776af66bf05b00f745c300157ffb47a32ab06f76859f14d1dc70d5ac178792
- RF2000: 3221f65cf88c1e5cd8bd4a6ed0c712057af421581af348322bf62a6d6a4c747a 9d4bff1c6a08f45882fc03651d2b15272aa85d40edf283833bbb2bd13bf80988 4ccd195d21733340e25653b8944a15f8b239bbf5af3d021d8734d443b6be56df 3d15b34324656ce5b926b954234259a1de7f7a0f2c1e3627ec59a658cbbb2bfc f5cda14ee3168f55269a3f3d14e2a3ed46d9f978b44b60d57099e8f72e2d120b
- RF2000v2: 6268e57ebe2204ced34afffa43ec93ec53045b2bb781b4014d4f3f4905fb9792 75dab49c86d44c7b41785031812d60df7fe9c803b826bdded41d3bed5ddf2b17 e6bcbf89049287317a1194a64218205cbc32b4ac17e511a5c69c24df624715bb 12ab256a12b5f948935c78083a2c4488b959bdb807a00f6026e3d274623f21a8 27fef93db94eecff401d9908a4e2675cc599d96bc0239eac86cb77220adc084a
- RF2000-X44: a94df32e5d5fdf5331025a95e636b9893c982320c8fcf2077bd8b35db33b214c b03f3a067dda307c30f33cecd07579800ded8ca266e1ae15f0fedb4ef44fede5 2840c75361acf8791c1108998d229cfa3d57a0302eebd5a4629e4bf1a5e3cbc3 cdb3981ad5c073c3831b5903267f98305ca2869b07ae985532507bb4071cc5ef bd5b0bc86f809b36de90cd8f778e6ba83605610c88257052b7ee93c5082a6ce9

Native:
- RF1000: 54e47fb184705ea42062bab34ba2de3fb58f74555082fe5cbd1af32164a447ae 316541ab161cb85d9efa5251c579e91160cc57f76460b2651c55e4b8918906bb 10e73af58dc07628c65bc7622f5562689de3613cd375660e60e87f457e6fcc0d
- RF2000: 65d788f7fbd9969f1ecbf17579a789c9bc20e3fa96cfd4fbfcf51298b127d7a0 1177977d98ecb15b3fd31976c3b1865874848c8eb7dd8f26bb74253fda371adc c9b62d9bc67ace1e074efcad722f0b828ad6d6d2f73a4d8af27d028f71819448
- RF2000v2: b2dd2e75c8c41bbcf7e7f395ee6703580f27821511e9f2984c10ff0953bae10a 808630be1a187a04155e216a900f1b8212bfd873e8bbbeeb7dba0f754847e052 26dd141956999fd87c90849a2121f8dfbe6fea23564e36225913e0d8713d2df7
- RF2000-X44: ff9d49301d11c9f10eb3a86cc13812d642cb556ae6b50f25da01bfffd146a086 95bcc3e91fd2cab44ecad1f2fb917ff327f225229bd986239fd7a1ba7082772e 6d5b027e8b3fc4dca27f42c9e59e607c522098417a058afeddcb27167329b699

Cadence field: source inventory found only two zero initialization sites and no production reader. Removed field and assignments, migrated live layout to 93-byte PrintLine, 2237-byte MoveQueue (50 additional static SRAM bytes expected). Head 1e45c835e0200087e75039fca98fce2d63477cb3; canonical #1639 run 46507737658, native #75 run 46507737798, supplemental #595 run 46507737891. Do not mark accepted until all checks complete.
