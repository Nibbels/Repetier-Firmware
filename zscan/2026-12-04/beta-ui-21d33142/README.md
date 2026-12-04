# zScan with the UI cleanup and two command retirements

This evidence records the first combined CI round on PR #128 at head `21d331423a92ba1138f5a78c5c8dad93dafda684`. GitHub tested merge `08b196fc5eada4ebaf6272c591fcb26ae8c8a075` on target `58d3cee774b2fbb86f8279124ae70f1d27a68e18`. The production tree is `566e8f9714ceae988e14a0b263d9fb6211dae2eb`.

[Canonical #1859](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303139274) reports Flash size failures for RF2000 and RF2000v2 and a source-pin failure in the Task0032 queue refill host test. [Native #295](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303139195) confirms those two size failures. RF1000 and RF2000-X44 passed their builders' verified recovery layout and startup checks. [Supplemental #815](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303139228) passed both active jobs. The canonical scan, UI and mesh reports are preserved. The 46 complete dynamic scan observations reproduce SHA256 `ade5e74558b45a2b0c7e5b4b85ffbded527f778789d63586eaff24e625072e4e`.

| Board | Raw Flash B | Static SRAM B | Recovery result |
| --- | ---: | ---: | --- |
| RF1000 | 250144 | 6056 | Verified, 256 B internal reserve and 3552 B bootloader headroom |
| RF2000 | 256572 | 6024 | At least 3132 B further saving including both reserves |
| RF2000v2 | 256574 | 6142 | At least 3134 B further saving including both reserves |
| RF2000-X44 | 252366 | 6039 | Verified, 256 B internal reserve and 1330 B bootloader headroom |

`ci-evidence.zip` contains the original summary, raw and final map files, fitting-board ELF files, linker/verification information, relevant host output, and the original supplemental ZIPs. `original-members.json` gives the SHA256 and size of every member in the four original GitHub artifacts. `retained-member-paths.json` resolves each retained canonical or native member to its archive path. Members with identical bytes share one stored copy. `package.json` gives the digest of the complete compact ZIP.

`github-bindings.json` gives full original artifact SHA256 digests, sizes and IDs with the precise jobs and event source. `ci-record.json` gives the CI findings and `controlled-native-comparison.json` the same-target local four-stage experiment. Later CI results refer to separate source identities.
