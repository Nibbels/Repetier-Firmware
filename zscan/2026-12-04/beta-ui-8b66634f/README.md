# zScan with updated HAL and queue-refill source evidence

PR #128 head `8b66634f025ccbed24d06c5cc232ced3f728a360` was tested as merge `c820f2138b564dd638f7ee93a41441128ca66ad3` on integration target `765e372b7e4d699956ec37718c4291a026a23518`. The tested production tree is `11718c9d89a3db96457a11d95b988a43bc0fc0ce`.

[Canonical #1861](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47304709856) completed all requested host checks successfully, including the queue-refill source guard, UI workflows, mesh commands and scan simulations. The 46 dynamic scan observation rows retain the reference SHA256. [Native #297](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47304709881) and Canonical #1861 agree on the raw maps and both fitting recovery images. RF2000 and RF2000v2 failed their size checks. [Supplemental #817](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47304709835) succeeded.

| Board | Raw Flash B | Static SRAM B | Recovery result |
| --- | ---: | ---: | --- |
| RF1000 | 250156 | 6056 | Verified, 256 B internal reserve and 3540 B bootloader headroom |
| RF2000 | 256584 | 6024 | At least 3144 B further saving including both reserves |
| RF2000v2 | 256586 | 6142 | At least 3146 B further saving including both reserves |
| RF2000-X44 | 252378 | 6039 | Verified, 256 B internal reserve and 1318 B bootloader headroom |

`ci-record.json` binds the source, tested tree, runs, original artifact IDs, sizes, SHA256 digests and per-board measured result. `ci-evidence.zip` preserves original fitting-board ELF and map members, four-board probe maps, successful queue-refill, scan and UI output, both supplemental ZIPs and the original summaries.

`original-members.json` inside the compact archive records every member size and SHA256 from all four original artifacts. `retained-member-paths.json` maps each retained canonical or native member to its unique stored copy. The compact artifact SHA256 is recorded in `package.json`.
