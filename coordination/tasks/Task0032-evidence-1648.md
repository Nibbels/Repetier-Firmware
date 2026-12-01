# #1648 / #84 / #604 — qualified common E baseline

HEAD 34e7ecd10b9ba44afcfe17326b5393d6c6983448; tested merge 2aabf97005115ea54d9b13c534fdd0d78215d16d. All three GitHub Actions runs completed SUCCESS. Canonical host, all four recovery AVR images, A73 diagnostic, independent linked IRQ, actual-source queue/direct and entire linked motion/transport pass; native builds/CMake/pair comparison and supplemental pass. Not P0 release proof.

| Run | Artifact | ZIP SHA256 (independently recomputed) | Entries |
|---|---:|---|---:|
| [Canonical #1648](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46527692719) | 15430648241 | 5ee38e7cca49799c56a4363d2d089314b49163bcf26023c22524d506cf255104 | 1588 |
| [Native #84](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46527692738) | 15431002726 | f2a4d5c09acbf1237aae67fa834068ea0976520c4e566f8988ceaba3ef660c37 | 758 |
| [Supplemental #604](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46527692676) linked costs | 15430811081 | 4d0c6befd6d3455c67ef83dff1c8ad8e93cff1b89d0b0c52d6239cb9083d030e | 4 |
| #604 phase | 15430791126 | a0c83895fe9cc01953fc23d2e0f0df4d5412c4c583e13765699c4c78b4549850 | 4 |

All ZIP CRC pass. All 40 summary ELF/map/image member checksums recomputed and match, canonical 24/native 16. Compared to the independently verified #1647/#83 record, all eight ELF and all image hashes identical within each build family; all eight maps differ (build provenance/layout listing, not evidence of code difference). Exact summary SHA256 canonical ff6fa2071fa6e2177c7798fdecda6c8147fb88f5b40b2deae578537c28952fab; native c68bb62fa05f57cba02b92e02bc3ad5f8abfe6a5098df30ba2708f3ebe0a9471.

## Exact member SHA256

Order ELF / map / application HEX / canonical with-bootloader BIN / canonical with-bootloader HEX. EEP identical on all eight: 788e5ffc44ae4ee912fe01f495951f96b0accd5705e184dcaea197d8b64856a6.

- RF1000 canonical f696f34909fb6b14122833fff4205fa57ad3a67242ef8dc3a00d7cf9fdb6b333 d820a4a98754f26633a74d38e7f251133ab6164bffbf2d4eb388721ac07ccb7b 6ab1bd2c94d8c1242a33aa9a7f0da034463972fc6e4f5d94eead576778052f29 6ecda2ec592a00f37e0cf199bdab45561bf0e34c773e4b6d90adfb566ef5b84c d08beb819100d0073a151f3bd0faf734e669b1149551e466e889624edb17fd7d
- RF2000 canonical a0ede8e4cf884a91b29c8e5e80f921d196a5207e96ef9137c47c7dafcd2a1ffc 5a2c8d17c7bc7bbad105e095623c060369ecf022dae366d8ce1f22302efe5393 200fca6c3b4604d59178c2ae29d3495422bd9b76742b7bcf4468a1602acc6030 90c62e685535a6d1fbe1acc66aa788d9bb9f661feedd3210997aaa1f3e25baa0 9a49579805ae796fdcab54a7a3823b8dac170ff4d5985f96dbc1af5648c14abb
- RF2000v2 canonical ea723f85dd403445df2276dd1e2aeed57eca2dc55148c5fbe1d541be4a419b29 1faa6cdf6e42fa3b557aaf09815ed2c8c7687d3742bdc27fb077fa48bbd22424 36560f91ffc10456625620076237a2d8e56b94a6aa35689caec38577c5a905ad 99310de5b739e15b417d86b9a4f76a6ac9b0849defb5cd36a901d1bc2e725ae9 961d7fb0b74ac7c675b0eb781f2a7561abdaa2b8bc722b730ab97a488bb10915
- X44 canonical 76737a7aa395c3903581b144dd04de75655ef35471cbb419217fcbeb1f837bc3 774ee5a4a721776baa352cae76dd39190aefceed398a0933dc6b9d7046854353 66fe7c6f9ab6d18739b8988667088f3cbd412f7f9cb34183fd9018488bd10d51 0c14d3aed80c46658d3541a5d1a5b14f64c56eca742857cdf8213c61a669a70e 4310e20d805e9bce6294560c10eeb32ad0fc5cce08d40c0a10c5b62ed2d1ffd4
- RF1000 native 20f0cb92030b203829329f213131bb4bdbca1ee128339238adf9016571436d81 0bbba33e2eac37156afcc223863c8b6ac8d10f5660a88ee3d49d8f543250428d 6af2bb629fd22fea66d9c720f6c2ff496c5b135ae738f3467adc7fb95f9f5389
- RF2000 native 241e280d28d02add14390246ec0cccf870e99b429201051925d324df1012c088 3256b7f10bbb6b255e2f59257978bd6676add88cc02b475b7e6db9652196c7bd c5ee26c4aea6a8cfbcb9f2c923898324299c71f9c51506a999c955d749e94f8f
- RF2000v2 native cd9c274cce664e5105c4a052ca879d6ad4aae35a1764d89b5bc70c61160a97e7 df4dd0518514ffe4f0eeb823bb498e6b21846d8b6f96710b18798ab8cb51df63 3f640cfd102e818da71dbd7834e250cb1331fb6c924ae6895a110a75ff7e31dc
- X44 native 801031d61c145340c16e6f5b9d7ec175d7e1ee2447d97ce267f13991ebd76ffe 3984790fc767a7e3d43edc80a76a711a6b9eaba22c0fd71052db7b4ca2e34d77 7409decb19c22932ab8bc69d0035cb7227c1d549722a6bc9ad81cb2fb9055ef8

## Exact reports (canonical)

| Report | SHA256 |
|---|---|
| a73-linked.json | 89523442c58ccd5d2d5d254f9ecf1a6f7a1d353c851c2a0e92d441f0650855b1 |
| task0032/irq-cpu.json | bf08d5a91c6bb868b1f15fefd152ce2120ed916ecd8c7e79450daa70c3b10b07 |
| task0032/linked-advance-debt.json | fba8eabeff78a6146a0dfe2a8e925b7da91fecb615548f33dcfce29e8bfe1a35 |
| task0032/linked-energy.json | 5348fa5204388dd80f0b6f845f1de860ac0485d9618e1be58be4f81e65ffba4c |
| task0032/linked-z-chain.json | 53468ccd7cf3d1d9261a2541a983f1ff87c1137422e91cf8b43e481b6591a9ea |
| task0032/advance-service.json | a69506f5f2c8bf260d93db2f4e2f32f8af2d574de0e9f80bffabe33c03d3dab4 |
| task0032/finite-window-demand.json | 284aec147e277f83d4b4069ae04493fbf450d38e9be89ffcf81c387520ee925b |

| Board | Raw flash | Padded flash | Padding | SRAM | Conditional residual SRAM | Conditional heater cut (clocks) | COMPA own incl. entry | Conditional COMPA pending-to-selection |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 246908 | 248980 | 2072 | 5779 | 679 | 23245 | 265 | 5243 |
| RF2000 | 253400 | 253656 | 256 | 5743 | 758 | 24085 | 283 | 5804 |
| RF2000v2 | 253404 | 253660 | 256 | 5861 | 640 | 24085 | 283 | 5804 |
| X44 | 249056 | 249634 | 578 | 5758 | 748 | 23472 | 262 | 5380 |

A73 archiveFailures empty; progressGrantDiagnostic verified on all boards. Reviewed conditional SRAM remains null; P0 releaseProof false, full Timer1 invocation WCET not yet closed; physical acceptance false. All foreground/IRQ admission components reported closed conditionally, not final reviewed image identity. Static read-through-W1C max seven cycles, earliest compare 65, phase replay 4,161,536 cases. COMPA pending response conditional on normal eligible Timer1 entries, continuously visible enabled OCF0A, reviewed IRQ source set, nonnesting other handlers, resumed instructions and intact clocks; not joint schedulability. E linked cases reproduce #1647 (192 debt cases, 240 selected-tool physical cases, 64 joint serial cases / 6400 slots / 9536 actual pulses). Zero-lead overload witnesses remain counterexamples, not admissible operating points. No new runtime or safety gate change.

The existing finite-window example is not an admission result: unconstrained long cooldown chunk count produces billions of conditional calls and motion/foreground remain unallocated. Must couple actual calibrated period, demand, carry-in, sign changes and elapsed-time service. No P0 release, hardware, compiler switch or separate #121 merge.
