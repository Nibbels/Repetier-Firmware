# Task0032/0039 — exact archived evidence #1621/#57/#577

Head 4a8771eb5591fe3bb32180bb664e5444cac663cf, tested merge 019e6515d83924d16b5b2cdf3217d779f591b1d1. Collected after completion. All four ZIPs independently downloaded, complete SHA256 and ZIP CRC checked; 24 canonical and 16 native ELF/map/image member hashes recomputed against the archived summaries.

| Run / job | Result | Artifact ID / entries | ZIP SHA256 |
|---|---|---|---|
| [Canonical #1621](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46479602580), 142063008706 | success | 15407168835 / 1587 | 4a4d24efa26e65ad4c4d105f12176aa8ebef6d0663121d9fa850d28edc92dfc4 |
| [Native #57](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46479602768), 142063009447 | failure at overflow-readiness, after native/CMake and pair comparison | 15408775557 / 763 | ce811de58d53aa620ebb458f417468d9dae54546976cf694b5813cfbb4c0a807 |
| [Supplemental #577](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46479602867), 142063011492 | success, archived linked costs | 15406264208 / 4 | 63b1517ff9603d67ac26b4bc5453ff8384289280afb737fec5d824fd46805174 |
| Supplemental #577, 142063013352 | success, compare phase | 15406067814 / 4 | 91d86c4b67c40ab49132e89464c614c02b0dfff1ffc00acefa122e05bb0752b3 |

Other supplemental jobs skipped as configured; no claim that skipped jobs ran. Both summaries have the exact merge and empty build failures. Canonical full host, four recovery builds, A73 diagnostic, independent IRQ, linked replays PASS. Native comparison resolves 782/763/648/829 changed bytes (board order below), 232 stubs and 14 switch tables each, all six negative cases pass, zero Arduino-core archive member extraction. Native outer evidence ZIP differs from the temporary pair ZIP e041ea58c1d640799a7af4a59d6c338c7869544e1b6fe91e0ca3fd48b8509cc7; these are distinct archives. Native overflow-readiness.json is empty due to assertion, not a proof.

| Board | Unpadded/padded/pad/static SRAM | Conditional free bytes / lease cycles |
|---|---|---|
| RF1000 | 246840/248432/1592/5924 | 534/23224 |
| RF2000 | 253268/253524/256/5888 | 611/24068 |
| RF2000v2 | 253272/253528/256/6006 | 493/24068 |
| X44 | 248976/249370/394/5903 | 603/23451 |

Canonical ELF / map / application HEX (same order):
- RF1000: 1687f27b500f953187a035191c2675d4b7e4db57a8496a0b30363ff8b7a0f1db 16c5a63647d6dbb7b9e209902bbc6449a13cd23fc9713ad9890538f470a95a4a 84809c13578283803933154d358907e26c91cd95d9d28bda5472111f9f8278fd
- RF2000: 30aecdd511a8231e7beb59651a4ccd1e17f4474f7999a18d8b165f49316292c2 c32ad37f72318a867193a055e8d548bd4b06585ffe86bcc6c926bbecd47658a9 89b24e98426c06958032d7e2ab1469568c49692b00a6ad8201509cb60dd50d2b
- RF2000v2: 8fe5d7ea42fa66d2a7ce580e5b6ebb544d8ea9f8419852c520945a027a1f496c 03515f2409ac59a49b785470efaf609f9ee364d43629b2160d496f70a1454d40 32b46489224af0847dc460ac2011fea6744f9fdc5715ceec8a6e12b68188d0e8
- X44: c8d00f884c37c82279442abc9cd6db07a28267c6cb3d7a19c5345c436524f2fd 6a6dac7e396cf72691593d667bdbb50e037de3e93f1dad2ea5c883463f6b67ae 3a30e28bc1340deb3bcd6e5e06ce31c2f347e113669adce3eb658a92b51e301c

Native ELF / archived map / application HEX:
- RF1000: 80c47cdc9d07aba186d60b5b2ad8618fcea32ef2e0cb7489aef42c31398ac34e 02c997aa0f5c96c5860a257909069ce0ed3ab4bbe36a20255aca2f37e09ca6bf ad3c6e1d105338a37f230079de78038ea31ca9c4369a3404d99d5c39f897b775
- RF2000: 074ec7e77dc3bd228bbd62ed04bf14ca9135dcdc1865f8761bb3278c2f0424dd 3c011ef964d4ff887705b4c235e9ba28e63c308d3ea9940e22cc189b5a2aaf1c b2f8f2a3f5c6054f8a4a17e32c2cf375cde096aba0bfb5b41d64c3cd5b36af04
- RF2000v2: ca4dc190d2c87bf3e6528ef0861b93232328b5d0c0260e60f4502b6843253079 93827ac9786d6b78df5558dbe65ae6a68c83159d61f55a7af26c11c1ee1d1a75 913b2f5f377e0d32e8c4ae7f98dc4193ac5f6f09469e8e60f7867489e9dcd39c
- X44: 6d2b1fa3eeea523242061568b3fac3d0c80e642bfae6329add9e7ab104d236b6 12c34362ff362339f428fa77922cabf2c2b3a50656142a44ddd4cdd935ae3347 7d0a9e54d8042c1bc008a9dca72920b2abe567dc9874fee86c4b18485c6e4e70

All eight EEPROM images: 788e5ffc44ae4ee912fe01f495951f96b0accd5705e184dcaea197d8b64856a6. Canonical full bootloader bin/hex pairs:
- RF1000 dba6b4b8dc8f1d038ccea4ba21df665e48471b003b6542295e10e7d3f1028c97 2f4d646d22e2465f16393c265b739c68d07c47776683bdb909d7934961175d13
- RF2000 32c4f7a09f9336572b81258ff5f1f7c808446af6b7dbce748c7da1dcb0789f93 2b52ceae905c19ce4bf820eea7b1da71170c81c025ff7e6e088c465b4b07b234
- RF2000v2 07c45e3a59b3b45128c3c5bbccfa7adc5994c262f1303528580fc0199f0cc40f dc8f447fc3a2c777e141050422d20774aabad9dce97cf1cf5752e337d2ad1cfc
- X44 093c66ca26ec12a61328209a4b7b8415e3d2fb943f012554584399b39c1874a1 f4292772b918f783f7a1803667d1b70782f955caada952d86e08865b5fd44f46

Report SHA256:
- canonical summary 5846fdc6546f599912280d0294b640b352eae8f415a82960c58182753175c699
- a73-linked 6078a45ed4cad11fdce06fb45b2f5f59e2f57e99189ad01ab2dc653ea77cf4af
- advance-service f39770ecff5be4f3e23b53f7f4b752411af8ca13fc7f08109e57a7e7bbf38f2b
- compare-tail ef598225468fb8ff19d5a0dfb5c6c98313dfc2ce0e5a91df09e9c2ef49c078ff
- finite-window-advance-example ff7fa7c8912903816af0c03d03e7702d35332ec1929acf2876a34f724e9416eb
- finite-window-demand 851d9dde012f77df10e34ddab1ca2910736ac66089ece4f4762caac58101a52c
- irq-cpu af8b0fe8a912fae15c43db65befb37fcbfb78bdba7888bd9eec16f67ffd28e20
- linked-advance-debt d1d6451aea4ac8f4f17f3595f4ce9207ca726e217742a8c3960610bb88b74207
- linked-cmp 47bf3151c6d8ef87183a497d64fefe5aa9a5e65876ffd5c2c43d896d85f85423
- linked-decimal32 56fce57584cd99c8d0532a798cd45b39c5983b48e7e32aafe31bdf87f95eb6e5
- linked-digitflow b0209eab248e3aea28a955ba7bb1939bc4d1d09e18344a5cc466f1f8138e506c
- linked-energy fb12c6397631a557a27c5c6da1166c723d6a718eb89d402de565e7105e3a0ce5
- linked-queue-packs 892e1a8f3a20f63d664e7c2b3bfd2d46e835c9a7dca9c7fdda13e7586f030452
- linked-ramp 80a7a4782ee3df1dee4e5ad4a5e5466d2126fcf0694e6ee2a1db6a11fb6f3add
- linked-transport 98cd6e7959ac00c3fdf1f1ac5dd2ea9bf28df19abb631367d484b3102d2a5a41
- linked-z-chain 530fe9fc63daeec3f3315f11f0970bbfe3771ad2260ba85b125c3c87f4f85ba9
- planner-window 2b2a5ab1ca8d4aa7171c7309935c5e7a129e0ea8023d8a86a22abc025b33cd4f
- uart-wire-bound 2821e41fd1da3d0a3bc0dc00c8cc436d6162210aa4356a133f3c33ee217724c2
- native summary 79a1f658353b07c4e0037f0f6199431b8a98073d9755390cc6dbc1364af7e119
- build-comparison 29b4a45ed432e465fa9d733d92debaf362942ee2756e30d51ea7e58f5abaa111
- canonical-library-inventory fb5061938ff57db2214fbfc58928b0729bd8489874122dc7854ebef0bfd099cf
- native-library-inventory 5d8c4c1955f85ffc34f0f69207d15cf506bb9e32439c6954947982538d063064
- overflow-readiness EMPTY e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
- supplemental linked-cost-sweep e8bebb7bef53d93d0fc5915c34b12147cf4bdcc492f4e151c9776ea08b9d8056
- supplemental compare replay.log 4cf9963f04b8a15daa0fc9a151856541a710af51d3a200966105e46b537c9e4e

## Timer0 audit failure

Canonical RF2000v2 address 0x134ec is raw word 0x9aa9, decoded linearly as SBI 0x15,1. If executable this would be unacceptable for W1C TIFR0; however it is the second word of a 13-entry switch table, not a write. In dispatchScanWork(bool) [clone .lto_priv.582], ZOffsetScan::tick loads phase at 0x134ce, subtracts 1, CPI 13 at 0x134d4, BRCS to 0x134dc, out-of-range JMP to 0x1206c. Index extension and negative 24-bit base 0xff658b establish table start 0x134ea; JMP 0x134e6 -> __tablejump2__ at 0x3d880. Range [0x134ea,0x13504), second word resolves to word-address 0x9aa9 = byte address 0x13552. A73 verified 14 guarded tables in this image. Actual W1C compare A instructions are at 0x1e1c0 (ExtrusionOutput::startTimer clone) and 0x2b232 (__vector_21), both OUT 0x15,r24 after LDI r24,0x02; cold initialization at 0x37e7a writes 0x07 under CLI. No symbol exemption for dispatchScanWork. Commit 41c3dd4218609bcff0215182187b60b4a6da8451 recomputes the A73 switch-table proof before filtering only verified table-data ranges, records excluded lookalikes, preserves the existing runtime write counts, register-value and startTimer caller checks. CI qualification pending; no same-image wrap-to-ack or release proof claimed. Conditional lease/stack diagnostics are NOT final P0 closure; dual-board progress-grant diagnostic remains unresolved.
