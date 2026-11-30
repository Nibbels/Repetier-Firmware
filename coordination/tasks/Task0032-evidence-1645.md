# #1645 / #81 / #601 and subsequent compile diagnosis

Head c6e39eb7048f271f885031bf9af527e79f9091ed, merge c6c258674aceb81b957654a57628020b6a664007. Native #81 and supplemental #601 successful. Canonical #1645 unsuccessful only at subsequent linked E-debt replay's old Layout10 validation; the two reported #1644 failures are now resolved. Actual source host energy logs show six lease-expiry/normal E publication interleavings passed on every board, plus all direct and queued energy cases. Linked Z chain reports 66 complete profiles, 29946 vector invocations, zero slot retries and minimum Z gap 2897 clocks per board in its isolated serial model. No conclusion of joint service admission.

| Run | Artifact | SHA256 |
| --- | --- | --- |
| [Canonical #1645](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46523146969) | 15429545364 | 27f39fcb869a5d021cfae072c220164e62f8fffed547e5d34111b181d8c2bf3f |
| [Native #81](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46523146910) | 15429515531 | 0c2901623c6675d1137ffc35e2cb2f1bff76e5eda27697abc31388bdcb84ea69 |
| [Supplemental #601](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46523146956) | 15428123023 | 5c55f48434f27b29017ff41842b80db26920e64c56ac2c2ae6cac5b1cfa46cbf |
| Supplemental #601 | 15427748310 | fd5dbcbaf80aa468c38f20d982560883dec19d04aa19a0dec2f7027f1b7a8a83 |

All archives downloaded, independent SHA256 and ZIP CRC validated (1587, 758, 4, 4 entries). All 40 summary ELF/map/image member checksums recomputed and matched. All ELF/HEX/BIN/EEP identities equal #1644 within each build family; resource numbers unchanged. Map checksums changed:

| Board | Canonical map SHA256 | Native map SHA256 |
| --- | --- | --- |
| RF1000 | d4a5693b052506b28cca1e0a588a03cc36571e1a581aa9f4e451726dd1d8fc81 | 0f18ec9abb6975eddd07d494bd1dbb6135f9886380b2ae1028fe44850ed55367 |
| RF2000 | ca9cf088d191a660f246889e1facc9b434b6842cee56d3f875c41abca36e5581 | 8c060314d90d7ab065cb45fb690f8037cf83a26d0a1ac48039e35a415d182ca0 |
| RF2000v2 | 6bc9163a9b83339634db505224333b78669a6adbe4bb5b978144709523546400 | 7e2b03510219a6639ba346ab6d9515ed4ef62bf112734419480ad09bd8f891d7 |
| X44 | 16ca942b05bcdffd85e012791c1944c674b73760ef60edca1cf9515fcc23c0f7 | 5cb123abf7223006893e371019f2b06fd2584cf15855bbe84e1ff9eabffe2716 |

Selected report digests (all additional reports preserved in archive):
- advance-service 4794acf8640cf226316f2d9e74dc69c3d0db972e4a9b7d7d9c99e62db32f7d6c
- IRQ 8d29bc4b05b4075b87446088324980312d0ab06e67ee79d42fba89793de2fdf3
- linked-z-chain ad14b354c1c9d4ef4f0857f09c8146413dca4cb04d58f7fd790b4520001dfb75
- linked-energy 8b1927e2f10ecdad29af3c441cff27cfe7ec19edc0a938ddb9c6c8284070a26b
- finite-window-demand 472fd14cfdd6ddc41aa77127d0e7b1762a493e842ff29d4265850ccc0e075a75

#1644 A73 conditional free 677/756/638/746 bytes, board order as above. These are conditional and not final globally proven reserve.

## #1646 / #82

Head 80d922181eeaec9cc8f7e4709338bcda77c0a781; merge b78f80370ac7ad05063d995e8c84d37d0687200b. Both build families failed at Extruder aggregate initialization after retiring obsolete direction cache e781a55. Native #82 run 46525048148, artifact 15429905203, SHA256 16823fad4596e22702d780f0f3b51a6260de8b9a0302aca382acded525a8741d. Canonical #1646 run 46525047927, artifact 15429516057, SHA256 164c2e9a3ba46eca9b10a11732a71f23ed00dfcc555c758fec78a5080e75c7dc. Downloaded, hashes/CRC verified; no linked target in either summary. All four canonical compile.txt files identify Extruder.cpp:293 braces around scalar initializer. Fixed both positional aggregate initializers in fb8949e93d4ff8aa48ff82c1c96dcaf088f2d2dd, published with sparse E test cdc75b8 and bounded same-segment XYZ overlap cbe2477. Current #1647 / #83 pending. No qualification claim for this production change.
