# #1647 / #83 / #603 common physical E linked chronology

HEAD fb8949e93d4ff8aa48ff82c1c96dcaf088f2d2dd, tested merge bd6bfbd7d03d160d1df11ad1f8970ae54893e856. Canonical all four recovery builds, regular host, actual-source queue/direct and entire linked production motion/transport replay PASS. A73 and independent IRQ ledger fail at same shared decoder assertion. Native all four builds and CMake PASS; final comparison fails at identical shared decoder assertion. Supplemental PASS. Not full qualification.

| Run | Artifact | SHA256 |
| --- | --- | --- |
| [Canonical #1647](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46525709900) | 15430292637 | 3deb356a822c3c9fcbb54bf684849581cbfb35790f1d07b95db4aaa455e1ce2b |
| [Native #83](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46525709890) | 15429812904 | 25c5a403a9c6b77cd912518fa6de92b642cf0375c0b009cccf20c3ddf61ca81d |
| [Supplemental #603](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46525710376) | 15429485959 | f6f2d74c3c80026a856e5d75c9fedb2af97a1709d7d525ec5dd6aff7e372edce |
| #603 | 15428747784 | 2528bb89d89cabfa5fe657dba4bead77312ba1ec01be9f47de4020adf7809290 |

All four downloaded, independently verified SHA256, ZIP CRC (1584/755/4/4 entries), all 40 summary ELF/map/image member checksums recomputed and matched. Exact summary digests canonical dbc4560fe9491b5c83b8dd9bd28088eae0f08af08b2ab92defd04f3238323e4f, native 42e7286a45b6ddf84704152a8be972db8548395637319d9a6574a011fb99cfc9. Linked E report 1fe85e89436386df4f2b8a9f7037ef2d6c9d6b3d00eccc9d553485194f2d9341, linked energy 9c0c80ab8bfa996cb0124b6171cb90726205423b45f6fdebcb68dd550e7c9af7, linked Z chain 8101cf2d0624707f7c1fc1160e416d3576dd2b0ed0a33916a296d1d35947976f, IRQ inventory fb2ccca515f7c53888830f528444dff749829054c3f9a5a6706919965d22b6a7. A73 JSON empty because decoder aborted; no new conditional free/lease claims.

## Actual linked E results

Per board 48 debt-boundary/retry cases and 16 joint serial cases (1600 logical slots/2384 physical E pulses). Physical two-pulse selected-tool tests 40/80/80/40 cases, both signs/modes, interval 1/36/254/255/100000, delay 0/17000. Across all boards: 192 debt cases, 240 isolated physical cases (480 pulses), 64 joint chains (6400 slots, 9536 E pulses). Minimum observed high 31 clocks, direction setup 2690 clocks, calibrated rise-gap margin >=192 clocks, sampled physical test W1C max 6 clocks (not full static WCET). Final cooldown, no pulse on wrong tool, exact counts, retirement barrier pass. Joint model retains actual absolute compare releases and both linked handlers on same memory, serial nonnested dispatch only, no simultaneous competing IRQ proof. E gain zero in joint cases; Advance-enabled stress does not claim nonzero lead transient qualification.

| Advance | Primary rate target | ECMP ratio | Nominal E/100 | Artificial late cycles | Max pending | Max publication-to-rise cycles | Max retry count | Max sparse overlap slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No | 1000 | 1 | 100 | 0 | 2 | 7592 | 0 | 0 |
| No | 5000 | 0 | 100 | 0 | 1 | 5113 | 0 | 0 |
| No | 10000 | 1 | 100 | 0 | 2 | 7592 | 66 | 0 |
| No | 5000 | 1 | 100 | 17000 | 2 | 59119 | 5619 | 0 |
| Yes | 10000 | 1 | 100 | 0 | 47 | 145259 | 0 | 0 |
| Yes | 10000 | 1 | 100 | 17000 | 169 | 3282674 | 0 | 0 |
| No | 5000 | 1 | 23 | 0 | 2 | 7592 | 0 | 10 |
| No | 5000 | 1 | 23 | 17000 | 2 | 58880 | 576 | 75 |

Maxima over boards and both signs. The deliberately overloaded runs are counterexamples to using signed representability as physical lag allowance. NoAdvance sparse overlap retains debt <=2, and no-progress retries preserve energy/phase; local actual-source UBSan on all four board definitions also passed new two-sign sparse case (3 unchanged retries each and suffix held), commit ebb426b. These are not a safe service admission envelope. Must enforce finite-window arrival/service bounds before selecting final rates; no new factor/microstep policy.

## Resources

| Board | Raw | Padded | Padding | SRAM | Raw delta vs #1644 |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 246908 | 248980 | 2072 | 5779 | -58 |
| RF2000 | 253400 | 253656 | 256 | 5743 | -18 |
| RF2000v2 | 253404 | 253660 | 256 | 5861 | -18 |
| X44 | 249056 | 249634 | 578 | 5758 | -58 |

Net SRAM +5 vs compact pre-E #1639; two bytes recovered on each board. No change to recovery floor. Full independent stack/lease audit pending. Exact member SHA256 (ELF/map/HEX, canonical also BIN/with-bootloader HEX):
- RF1000 canonical f696f34909fb6b14122833fff4205fa57ad3a67242ef8dc3a00d7cf9fdb6b333 eef6929214a579320e10e778534d484b4fa55cf5719019a30ccad08dc5fa5a0b 6ab1bd2c94d8c1242a33aa9a7f0da034463972fc6e4f5d94eead576778052f29 6ecda2ec592a00f37e0cf199bdab45561bf0e34c773e4b6d90adfb566ef5b84c d08beb819100d0073a151f3bd0faf734e669b1149551e466e889624edb17fd7d
- RF2000 canonical a0ede8e4cf884a91b29c8e5e80f921d196a5207e96ef9137c47c7dafcd2a1ffc b3677b04dad29f5fd19be879e38574b3e6aba5bd53b3e45f596591a1608858a8 200fca6c3b4604d59178c2ae29d3495422bd9b76742b7bcf4468a1602acc6030 90c62e685535a6d1fbe1acc66aa788d9bb9f661feedd3210997aaa1f3e25baa0 9a49579805ae796fdcab54a7a3823b8dac170ff4d5985f96dbc1af5648c14abb
- RF2000v2 canonical ea723f85dd403445df2276dd1e2aeed57eca2dc55148c5fbe1d541be4a419b29 43767f02a5b4bdf8e050e9f4cc7930b6a74bedc2944dd9c5bf6ae6f7fd2dec78 36560f91ffc10456625620076237a2d8e56b94a6aa35689caec38577c5a905ad 99310de5b739e15b417d86b9a4f76a6ac9b0849defb5cd36a901d1bc2e725ae9 961d7fb0b74ac7c675b0eb781f2a7561abdaa2b8bc722b730ab97a488bb10915
- X44 canonical 76737a7aa395c3903581b144dd04de75655ef35471cbb419217fcbeb1f837bc3 2688234ef8255361411fa19bbd5cd5a42ec409c2284ac3020954828ffae61bea 66fe7c6f9ab6d18739b8988667088f3cbd412f7f9cb34183fd9018488bd10d51 0c14d3aed80c46658d3541a5d1a5b14f64c56eca742857cdf8213c61a669a70e 4310e20d805e9bce6294560c10eeb32ad0fc5cce08d40c0a10c5b62ed2d1ffd4
- RF1000 native 20f0cb92030b203829329f213131bb4bdbca1ee128339238adf9016571436d81 909808a050af93970511e086909eecfd0d6814bafd1f40a99467582d074135a0 6af2bb629fd22fea66d9c720f6c2ff496c5b135ae738f3467adc7fb95f9f5389
- RF2000 native 241e280d28d02add14390246ec0cccf870e99b429201051925d324df1012c088 be2c1d0c86c64e3c83b8ecba3edc5fadcad38e2e104b040c354556017cf4a531 c5ee26c4aea6a8cfbcb9f2c923898324299c71f9c51506a999c955d749e94f8f
- RF2000v2 native cd9c274cce664e5105c4a052ca879d6ad4aae35a1764d89b5bc70c61160a97e7 e0d7b84be1f32f06405cfed1351f1d893e8b5ebfbdde8810e3de6314f61ccea6 3f640cfd102e818da71dbd7834e250cb1331fb6c924ae6895a110a75ff7e31dc
- X44 native 801031d61c145340c16e6f5b9d7ec175d7e1ee2447d97ce267f13991ebd76ffe 9e1467cbd37c158540b39ff1cf81ba6f176bc84072be584273d7c2aa864b8b98 7409decb19c22932ab8bc69d0035cb7227c1d549722a6bc9ad81cb2fb9055ef8
- all EEP 788e5ffc44ae4ee912fe01f495951f96b0accd5705e184dcaea197d8b64856a6

## Decoder correction

All three failed audit consumers reach foreground-stack-depth.py:63 on RF2000v2 end=0x118fe word=0x9210. Actual switch guard at 118ce CPI 13; base 118e4, 13 two-byte table entries. Final table word at 118fc (943e) is misread by linear objdump as CALL consuming 0x9210; 11900 then falsely decoded as SUB. True instruction 118fe = STS 0x186d,r1 (9210 186d), next 11902 LDI. 34e7ecd decodes complete verified STS (mask 0xfe0f, exact 4-byte boundary and SRAM range only), removes bogus operand-as-instruction entry, keeps existing LDI case and strict range/control-flow proof. No instruction or safety gate waived. New HEAD 34e7ecd, #1648/#84 in progress, #604 PASS. No final release/merge.
