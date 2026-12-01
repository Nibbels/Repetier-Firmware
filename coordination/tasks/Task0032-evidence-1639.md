# Task0032/0039 compact 93-byte slot baseline

Head 1e45c835e0200087e75039fca98fce2d63477cb3; tested merge e95b3793c36bd63e1fdcbd0ac6d22cc2b81dd9dd. Canonical #1639 (46507737658), Native #75 (46507737798), Supplemental #595 (46507737891) all SUCCESS. Full canonical linked IRQ ledger, A73, actual-source and linked production motion/transport replays; all four native/CMake builds, image comparisons, native audit. Not release proof; E architecture and global joint-service admission remain open.

All four ZIPs downloaded, independently recomputed SHA256 and checked CRC; all 40 summary ELF/map/image member checksums recomputed and matched.

| Artifact | SHA256 |
| --- | --- |
| 15421936587 canonical | e1daea8abd8c44a16df268c577a2ea0f3a811e0beb52f35fb1628032c4f2bc46 |
| 15422500714 native | 689868f90d761187a76eee02ebb621a86ed82a92ae0c9ea83cde6bca985902b7 |
| 15422220905 linked costs | 010cf290620cd33746cff666cad16b971402c6e8d0c37aee19323a67bbb7276e |
| 15420928398 phase clock | 707b00860de9e125d21f12ff256e2bbcf227f7d48c2cb87c403456261570589e |

Both build families have matching static resources. PrintLine 93 B, MoveQueue 2237 B; total savings 150 B static SRAM and 90 B unpadded flash vs #1635. Additional cadence removal vs #1638 = 50 B SRAM and 22 B unpadded flash on each board. No change in Timer1 96 B stack including PC or acyclic mask bounds. Conditional Timer1 coarse one-slot body cycles (not capacity): 11463/11795/11795/11415. Recovery padding and LTO layout are not counted as code savings.

| Board | Unpadded flash | Padded flash | Static SRAM |
| --- | ---: | ---: | ---: |
| RF1000 | 246818 | 248444 | 5774 |
| RF2000 | 253246 | 253566 | 5738 |
| RF2000v2 | 253250 | 253564 | 5856 |
| RF2000-X44 | 248954 | 249348 | 5753 |

Exact member SHA256 (ELF/map/application HEX/with-bootloader BIN/with-bootloader HEX for canonical; ELF/map/application HEX for native). All eight EEPROM members = 788e5ffc44ae4ee912fe01f495951f96b0accd5705e184dcaea197d8b64856a6.

Canonical:
- RF1000: dc725a8ec11f8ef8fa0c53dd850d462bc989b0a14efbf9eb37fcf41fb6c9177e 13a08571662678c5a81943dec50271274dfc25344e2dc4e75d65d9638a5a4ed4 3c2e4c2d1c896b1508e645b3f6ef2917fcb64b6232f6b59a68b69f54eacdafff 522ead4422d9f1cb3ca99aa666efcf3877bad3bb7f6869ecbb6cb476728e3a3c 50900b7d4b60bffa3baba3043adb344eff75015e8a7cb522a47e6a5d85d19703
- RF2000: ca30580445abf1f2a4fd1d003908a83ba772d25770d4f5825a4a5f431f33df28 f96a728a34e636da1fe1edc763e9934bafb3b88a4fe85be18b67fa2074d8b34f 3543611a3e243fc061b0afd64be8bec0e5e6621bc98e3fcb90190bd822f287a6 a416565224e8cd55f18d11ef8867c3cf29bff1891c2efab9180d0a7646d6cbad 193e96fc3cea5f41fd9c37cdfbf1ba9cafaadf6d7dd2348347482636c2106476
- RF2000v2: 7da56099222fcab0b329a72c3620b2fdf0c0e7c72c4e31128e366dc584347ee8 05db4138509b0a0e9d1c3e1500ad1cfedec9855ccae2f36ba9697a833553b4aa 6911232f26fb8f80f9f981cef150fa7008e457342032b7aee1401f9c1cc5ac5e e1ab67adb2d974694e736dbef32529e6e8e195024daa2e95dbaf68fc6737f92c ab03f30b9ded5a65721710b02c7576e888cdcbb28439be683163293a83f97e10
- RF2000-X44: 58d5eca7f570079beaed2ce662d65751c2a7968481fb2f9912845d5ff051bce1 4ac7635c14449d368cfbadbdbee6d70423e30f560eb334090948acbc129a1020 4cb900e98f651ef2d2f7479c8b821a00515bb000393ad7fb78d3889f03cb4c95 991e9472c81e6ce96fcdb9426c4135575e8c4c09294fb4a8489a3b4c873fa0bb 91b9333a1b3c25210744d22497823d375308fb883006a8c14fc3fa9765975153

Native:
- RF1000: 3d861b10d32c37f9eabc583006448b21a9f0353db34fdee76d736bd02ce67d55 3eb117df579765d3468bf9c0577d01630fd8f59bb111bd3ace8a2cd7e455c960 637a8f67a866147b1f55336d9d140372f9bb0ecee64712705ee3201f3d50630d
- RF2000: a0c47fb1f7082ece96ceae6d5a52690c777a50209bf7611fcfe7d9310c5d813d 6bd239dca1ed38700fa6cb2910bd389243956a4258325958bbc474c24deae537 9f60e8fcd837dd3273da2f377f5f2eca6e80391099de9078071f1c0e2f30e0f5
- RF2000v2: 4b4be8cc7a10d9737cc380d716f4956152e5e3f3c444d6f64e99faf685d66877 18ada4f2dec3c070c967f9a008a5ae0467985c7dac8f77ebddea93586855ea5a c87fc99f63fa2bfac5fa014f670698f49af148b4c9acf866d44d41a6aa6831ae
- RF2000-X44: c7567f2f7121dccf9915135b8ecc8af966c76328afd73ae3e3902b0669b756c5 97575d69203e1e4a7b4724b25407d2636a583b1e66cd99c8ce581b79ec6656e6 372d39d64100c391b994f81c385ac834ad509ac453e4f9536edfca433237f193

No scope expansion: qualified lower rate remains accepted, exact upper service admission not established, no compiler or hardware change.
