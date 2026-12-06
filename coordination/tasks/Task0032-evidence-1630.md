# Task0032/0039 — exact archived evidence #1630/#66/#586

Head a00a661817ca024af1c444abcb58458247a30f83, tested merge 95735e1b1ed8696820dd8055505eeb7ca3aa3cd5. All three workflows completed successfully. Independently downloaded all four ZIPs, recomputed complete SHA256 and checked ZIP CRC. Recomputed all 40 ELF/map/image member hashes against their summaries.

| Run / job | Artifact ID / entries | SHA256 |
|---|---|---|
| [Canonical #1630](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46495478426), 142119297996 | 15414587117 / 1587 | 2cc991c1b8fb287b9bfc3daa7d9ed31b8d0e8d4f6e2429f0a872e65e751a4473 |
| [Native #66](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46495478315), 142119284798 | 15414506808 / 763 | cc63a038cbf4013eccde5715d80f91912e030a6ea49be05679af08391d35892a |
| [Supplemental #586](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46495478379), 142119101663 | 15414505656 / 4 | 8509fee697fbc3796902bc1481f269b9a61c38921e3870c9d2d0d8162639113b |
| Supplemental #586, 142119100280 | 15414471706 / 4 | 44ebeda5c8d0babaebd7ad6fd8a7ed31e73782c6f60f53e32b320882c2c8f1dd |

All four recovery builds, canonical host and linked replays, A73 diagnostic, independent IRQ analysis, native/CMake and exact build comparison successful. Other supplemental jobs skipped as configured. Native temporary pair ZIP hash 3219373f902f6a914e3c1269cc9108cb833f6426b63b079713f785c72b14d3ec differs from uploaded outer ZIP.

| Board | Unpadded/padded/static SRAM | Delta unpadded vs #1628 | Conditional free bytes / lease cycles |
|---|---|---:|---|
| RF1000 | 246926/248444/5924 | +86 | 534/23224 |
| RF2000 | 253354/253610/5888 | +86 | 611/24068 |
| RF2000v2 | 253358/253614/6006 | +86 | 493/24068 |
| X44 | 249062/249468/5903 | +86 | 603/23451 |

Canonical ELF / map / application HEX / combined bootloader BIN / combined bootloader HEX:
- RF1000 3191193c42759a09d22126056257a9296ec87171fe9be822c19799425f02c878 88deb1868a79be537d401da36eb5b5c7a2b27961765193ec39f9529452ee7a48 b0ef77af60682e9597a073791b887ae813e55067bad0231aee7fa8ae15cd63ed 17ec2163c936a637f61408564176cba34931807ccc6892a73c23ecf72505ed80 5fdca4c6dc9b840132e49a9258e5db058c62d62c485de073ea3626eefbb957a9
- RF2000 d401dfc44107f644ad22912c76385d00395d55392dc2f2b4de69d2b77b2e9912 d43a361c1ecc58ce37090f31fe71f548bc54f4aa96977b7e5580b5105ca8fd51 211ae8c210c9a70d418f7721c13024522016429cbc534269ccd696ad1ec29655 f91ce6f8e624fd916627be1451061ec6e5c87407c0191a41fbd5a323db3f57e8 1e9530304c6f00b3b32b237a2f8057989c33454b8f16317b8f322e3ecd149a90
- RF2000v2 502891a8eb8ba56ea8725e43361acafcb5c6e3e943f4556150b318c77601e2d2 669013c11b1ef588679adba2a7a30dda194c3cbd35c326429b167fe9612a1b37 f21297b64a28fe76fa7d2b9fac6bf355c0998edae4465db476f35cccd6f826a1 6ba5e9d707ab428f43826b1eb4ffdfca4132fecd4adfd20d6d6963335000a556 f1865c16f098e2ce99de0c82a61c5e718080891616987c15c4be1e7b42825961
- X44 484434f10aa1755cee80cf2371857ca761cf4ac274ece281e90b9c307fe99e62 200018957199557e78bfc15bc1a06c505d13ca683a9e944bda1b56f2f7d1db6d 2d8953a8ba319c5a33b358f39a399a73a355155d7f1742685876a312e909810a adc4c07d7e766f12c4d487494da76d603ac54391a09dbd78b5a069c51f882ab9 9b80f1f1e55762bee53bfac6fe82cf2b243c6a8ac92dc76698e82793df2fbc14

Native ELF / archived map / application HEX:
- RF1000 622ef797d46cf8a3466c64e1bf28a6728bb395792437e1dc493c50b274cd1555 92ab27c89657d4374e637b406103634bf26f3039cea9c6825380fff5f377ac08 5dd5d0746783904d0fa082c55960fd50b014845e032845ace1455bbb42856071
- RF2000 5ba1fac676df109d3dd86ef38b1eb7a5c3869be09897e670512352edda132239 8ab43fbb74c07aa61ec6afd120f469f7eebbc141d8b94db14f6d9925912936ac 27858c6e82dad45e13755b4496fa8dde23f244a3c1a9eb858ccb47ad9993a43f
- RF2000v2 e90070a71a26bf57c1ebc59e7ddfb0b10d83994f6a51cb344cd3aed3620646ec 619ff6068119d3a89c359381c30719552acbef947fb9a2e87dd4a25b9b637a0f ca4b1c8105b4525caf2fbf3d988369f6383da2aa123cdbcefae739261af223ef
- X44 583081548e35d25b053befbb0cc0f0bdcd4bc7f50c03eec2d6f312b9e86ecdb7 edbb0413f1dfde7ac67e0bf13ec35a23fa83f2d7251188c0eb80bd33df8604e3 5d0a2430d428b0390e5af3fb6c1b417b848235b45f4897ce7ebfaa292c58ef76

All eight EEPROM images: 788e5ffc44ae4ee912fe01f495951f96b0accd5705e184dcaea197d8b64856a6.

Report SHA256:
- canonical summary 285abcc324d3737a3559d93acc6628f2d625054bfde46aef8e291aa864ad1206
- a73-linked 3653d6a21d15fee0a978922a6b57fbb059cb4caadf067ac2c24326bb2715190a
- advance-service 237c13f0dc5e2b62e72ccd0bedd225ef8de8e31fd68422cc233aab4d94bef9a9
- compare-tail c3c189d2042a9ede70df5d36e88b2617beb90554f1e9299b85780b0f3346ea98
- finite-window-advance-example a3f84a3e61c82b2d65c7bf01344547e715c4bd4f59219dfa284be301e879fcd3
- finite-window-demand 462cba70da48a1d119f296843580fad571c6fc55b4097a1bdfed1fc175e285a7
- irq-cpu f8850b38af4dd3975747d471889637afc384f3c5c25401d64d9026f937f018ff
- linked-advance-debt 749875c920eca9cb5a06d37030ef643618e7623677dc25356fccc1fe4f7c6b87
- linked-cmp eb468bf7cbf8dbfd0523a32d954db50493ec042d54d8736bf9fde63524dd6d8d
- linked-decimal32 5d063f83457f62ee9c7eda261893bf40895c91951fc791daac9b69919f1e5ce3
- linked-digitflow e40b97df04fdb4d98f7743f869c4d0ddd450860889e3850b9334fed58d14c5b0
- linked-energy 2809c5901384215912e63da76e5a21b9a01b78d46851cb0da3763d6b84c35bdb
- linked-queue-packs 55054dd2e2c804888ec4b6c54223e25876392c66634a2706b6ad41ee8a68c2c5
- linked-ramp 217212840bf0e0d086128b74f5fbba6e8e30f711330cdcfeb214d13a4150af9c
- linked-transport 42a9555c6996b55a78b6bde90fe6ce7a74f9508f21fc62ba7802cfb7238b6a05
- linked-z-chain 3a1a526a09ab44a4413006c5c7c7fabf6032e4e9777c28415894ffc21daf4b40
- planner-window 2b2a5ab1ca8d4aa7171c7309935c5e7a129e0ea8023d8a86a22abc025b33cd4f
- uart-wire-bound 79db7a98e3fec1653a0f12089952598fb67d9f66e595f31b642620b133b61aee
- native summary 680e7c9bd39a3a9b5308e638446a2a1b5b1606bfdc684dc6daaf96cf5abd1feb
- build-comparison 484128a975a5db0ef22362bfd5a8c5a33f4fd4c85dcc67322ee3348b81e0b9e9
- canonical-library-inventory 6cf217424717d09f5403259114f9f267d942341290230f26cc25420007c908f5
- native-library-inventory c545fbf2d558afc299a57a946a3b2aa9cc133058d08e96bba5501487c976c7a0
- overflow-readiness 999fe4814c7e964346829c62c66c3fa67b36023a373fcdc51465fb6346ff0398
- CMake reports RF1000/RF2000/RF2000v2/X44: 19c3ff528a8f0591cde34d2dd171707540276097de20148c35426783fbd9378f 02f1687d3760d7ac2e57f4a6a82e6a0e2cdd1ab39c44daf39ea449d80cfa0ef6 3ef86e9ce9ceabf09374d8c8e3b5fd87ac3f0c5e2ddf950286382ec40e95656a 0a4f1a75915a094e335efcd6087bafd6197fc0d87ee339c6f4d579178acefcb7
- supplemental linked-cost-sweep e8bebb7bef53d93d0fc5915c34b12147cf4bdcc492f4e151c9776ea08b9d8056
- supplemental compare replay.log 4cf9963f04b8a15daa0fc9a151856541a710af51d3a200966105e46b537c9e4e

Actual-source host step domain 864 floor/adjacent/long-duration cases PASS, internal and safety exemptions PASS. FastRoot98 positive witnesses unchanged from #1628. No new factor/calibration restrictions. The nominal planner change is accepted as baseline for continued development, not as complete physical timing qualification. Native conditionalAckUpperCycles null all four, releaseProof false. A73 progress diagnostic unresolved on both dual boards; conditional lease and stack unchanged.

Owner reconfirmed: retain 1 step/s host floor and signed duration decoupling; qualify long physical waits; investigate SRAM without unnecessary union; no premature upper cap; accept tiny pacing quality deviations, preserve hard bounds, no forced pacing rewrite. Targeted noncritical text shortening authorized if needed after physical E consolidation, exact original/replacement documentation for Task0040; no warnings/protocol/reserve reductions. #117 sole production owner; #121 frozen; no merge until final gates.
