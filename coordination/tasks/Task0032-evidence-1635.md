# Task0032/0039 exact evidence #1635/#71/#591

Head 57ccf9e61a9d546f5ff620661bcde74ba498b99b, tested merge c54808e17de96683a41f477ea06f7de65b57d964. Canonical and supplemental SUCCESS; native FAILURE in final overflow-readiness source inventory, not native/CMake build or binary comparison. All four ZIPs downloaded, independently recomputed SHA256 and checked CRC; all 40 ELF/map/image member checksums recomputed against archive summaries. Both summary failure arrays empty (build stage).

| Run / job | Artifact / entries | SHA256 |
|---|---|---|
| #1635 46502126566 / 142142636285 | 15419733483 / 1582 | 0858086dcd0928d87d0bb976464008987e2a92ecdc7d98361eb3d6cd803f798b |
| #71 46502126470 / 142142635976 | 15417479721 / 753 | 6b9c8831beb6b565376611207344cfb73f2731f5ace1475c355e8804194e8e68 |
| #591 46502126475 / 142142640304 | 15419261332 / 4 | 7b58ff1e038b6573706d519af854698970dfd0dcc0213b720e7aedaed699dc3c |
| #591 / 142142638442 | 15417772662 / 4 | e64ca0d130735ba7d5250baef04002031748ee74ebccf6704db1e1e6bd0389fd |

All eight ELF and all image members identical to [#1634/#70](Task0032-evidence-1634.md); same unpadded/padded Flash and static SRAM. Map members changed (RF1000/RF2000/RF2000v2/X44):
- canonical 5d2e43d400d34fca7c3033ae00da3d7fc05cb77474d2c574a4b433ec4839a710 35b6890e4aed034e6664b7f39ca3b8b9eab654386660f4736737b9e1163b7b1b 2d3fa49a29d50e8e40de6f37abeda09453e41e1e9ab3f2c023eef96a22bf7985 43ea3adb1884d691df7d57802f0188313f891a84548df4d7e8ee26ff34975f0e
- native 7163a1b43fc99f675df584e94bc072e89bcf961f49693cd2061603855b89ed08 2d8fcf031bba833a82e4383ee62777a5706ea0c0da6a053ffc46f82d90544dca bb857b4c65fe622771804ffd430ad4a252883a8d4dd24f6733d3c8a0fdbf240d 261ee742d63303dddd7137e83269fde2fc961e2760e3c650ef88bf93fb51518a

Unpadded/padded/static SRAM: RF1000 246908/248444/5924, RF2000 253336/253618/5888, RF2000v2 253340/253616/6006, X44 249044/249400/5903. No new runtime E code in tested image. #71 log confirms only new token inventory PhysicalEClock.h: TCNT0=1 at line 92; exact source occurrence is in the comment describing caller sampling, not an actual read/write. Header arithmetic has no register access. Existing linked write/value/ownership gates remain required.

Report SHA256:
- canonical summary 184fc3a944bf163af82e134b5979e4525b599af926f23632fcd99bd448793acc
- a73-linked 62d909490ad4ebec324ec85f1c36dc0771d135de86affe48d811a6c39ec4f1c6
- advance-service e3b76978db69ca2910b9115f0fc5b6308234ca7456a68b0799ed5ac90767574e
- compare-tail 761be2b874199f772c6e548bbcaddb85801c13243eab17e3bc7c009fad072193
- finite-window-advance-example fae87b826e3f59588ad1e11d9f0c7dff5859d8fe53ce3b72e65373642d151cc3
- finite-window-demand b21e0df82c587b5f47843a5a0d2ecc0cdb226b7501fa92f4b188aea0ff365856
- irq-cpu cadcfeb8f2e108eb0efcdd2e91c7d9d105dbaec025ae7061bc06f3e62da95eef
- linked-advance-debt 83c356fda282868e4817cc6ea8ff152b9ca842fb602d67ea5717f1f26150fe8b
- linked-cmp 620ec9e0d3ff3256e29eec914f848878d2ebc78fabe71764a3f222ec8b5ef0a9
- linked-decimal32 3a44fb5b1033b5e00164bbfddcb309e95d3c21e28c4f693a5de92883b0e6c57b
- linked-digitflow e09abf462c0570194ac2a6b00834de303dccdbc4e5fd082d7f05632946975428
- linked-energy 58f1dee31cfd93570ed78d7ef261db45c7e0b3c412a65de1d5bfecc26b6f7020
- linked-queue-packs a40355f8ac7de0fcee7dbf3af728b8abd9b3ab110fa9707afeec7a13117f0c06
- linked-ramp 9322fa103960135b20e477ce894e211ffc3f5612c7b12d98f29c5f142550f702
- linked-transport 064f88204a9a624370023774d897c1c08fcebf629c5ae9abce69163fc10b0d16
- linked-z-chain befd19e2356299ceecc53a403822963d88eaaf1a132d650c1e6abac50bb1f305
- planner-window 2b2a5ab1ca8d4aa7171c7309935c5e7a129e0ea8023d8a86a22abc025b33cd4f
- uart-wire-bound 083cd8982b19f0c43db5392584bf412798e3a0ee5330c1f60510be03d98f0667
- native summary c6888d5d4b0ded49c4f87a09e2db258d2976e636bf3efcc709c0273b39370edd
- build-comparison 797b49cc54f190f00d71fa717882ee71ba284c5acb98fbdbe3efdb9deb18786d
- canonical-library-inventory 3b729067fbacd2b56edfa4bc4f5168f7a94950ba327a3d8bbf5276c42daefd63
- native-library-inventory 2b954472215ff0fdf54d881be7e201cb232baeeca425700aeaf5cf913ced6fd9
- overflow-readiness empty (failed audit; SHA256 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855)
- CMake reports RF1000/RF2000/RF2000v2/X44: f7ed74de7e46ce9fd0f2f1f73c662f754cf5ad319dbe2232b0c58cb5733b3d35 9ae77e15f845fdc9b82a6eec02a3ebd64d6c09c18d9504e64a6ef3f427411c56 8e1771b8c48c4bddf27b0b45a5d7ce05d0d6722874c616c20eb3b4bfccb399d9 bf90059ec5eb0d6a96f76c0c58ce8ce9b7e7ede13ae5a84000c24dab7dbd02ad
- supplemental compare replay.log 4cf9963f04b8a15daa0fc9a151856541a710af51d3a200966105e46b537c9e4e
- supplemental linked-cost-sweep e8bebb7bef53d93d0fc5915c34b12147cf4bdcc492f4e151c9776ea08b9d8056

Owner confirmed no repeat of qualified 1-step/s investigation without changed premises. Next eliminate constant warmup field and historical unused cadence storage, migrate actual layouts, then common E owner and joint proof. No release proof or merge.
