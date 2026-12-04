# Z-offset scan EEPROM admission and host cancellation

[PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133) head `131174d2629bb9d12f0c0329805f72060fced446` includes `ai-firmware-review` through `d0110003d92a298bbbdb5f8224eb3ed8267e145c`. Firmware source tree `931ad267e6b581ba6d54db7869317d562e67777b`.

The hosted test merge is `2da7c351a8083f369cab6716c7fd55712218174d`. [Canonical #1896](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47423218083) · [Native/CMake/pair #332](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47423218190) · [Supplemental #852](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47423218068)

[Hosted qualification after synchronization](hosted-qualification.md) tracks the later head and its exact test merge.

## Behavior and regression

- The menu and M3900 enter the same Z-offset owner. When settings confirmation is pending, neither can admit a new scan. M3901 cannot change the probe point or learning rate.
- A valid mesh is present in the replay. Each rejected route stays inactive for 100 service visits, with unchanged zCMP and E motor state, zero homing attempts and Z steps, and zero scan-settings writes. The production EEPROM recovery replay tests rejected and accepted confirmation on all four profiles.
- Menu and valid M3900 can request abort for an active scan after loss of EEPROM readiness. R, P and out-of-range S cannot request abort. The Z-offset and bed scans exclude each other in both directions. The normal abort retreat remains owned by the scanner.
- A host-started scan advances in the main loop, with ordinary commands held in FIFO. A repeated M3900 at the head can cancel. A repeat behind a held ordinary command waits for that command. The wire replay uses the real parser and command loop, covers the invalid then valid repeat and verifies both FIFO retention and terminal retirement.

The [pre-fix witness](https://github.com/Nibbels/Repetier-Firmware/blob/2722a51a8/task0032/2026-12-04/state-ownership-audit-b168c1a5/witness/scan_admission.py) reproduced 99 refused homing attempts in 100 service visits, with the E motor disabled. The new route replay failed against the pre-fix code. A second negative control kept the old outer EEPROM gate and failed to dispatch cancellation. Removing the host barrier failed the ordinary-command FIFO assertion.

Host replays cover Z-offset scan, serial protocol, EEPROM storage and recovery, EEPROM protocol, and the AVR foreground fixture. The linked main-loop check follows the queue stride through a call-saved register and requires both multiply sites to use the queue read index.

## RF2000v2 warm linked witness

The local native build used the same tree as the PR head, with local commit `925f5556e7c1164f0da8666ca7f8c82093364f41`. A representative fitted trace begins in `ClearanceEnd`, with Timer1 on its normal idle schedule, the earlier settled reads in prehistory, and the host wait admitted. Five wire bytes for M114 arrive during the first fit. All five reach the receiver, the queue retains an actual M114 at the same read index, and the command dispatcher has zero entries.

| Event | Elapsed time at 16 MHz |
| --- | ---: |
| Prior successful bed grant to fit entry | 95.661875 ms |
| First fit advance | 2.5349375 ms |
| Fit return to the next successful bed grant | 2.8373125 ms |
| Successful bed grant to next successful bed grant | 101.034125 ms |
| Watchdog progress grant to grant | 101.069 ms |

These are finite observations for the declared ADC, Timer1 and wire phases. A universal allowance for arbitrary traffic and starting phases requires composition with their linked foreground bounds. The earlier exact [Timer1 handoff and post-fit qualification](https://github.com/Nibbels/Repetier-Firmware/tree/5ace29ce24da17e14a7bb6b2a60785f5b642545a/zscan/2026-12-04/optimizer-pr133/lcd-thermal-b1397c4d) retains its own image and premises.

For reproduction, use the Native Recovery tool with the RF2000v2 profile, pinned AVR compiler and Mega2560 bootloader fixture. [prepare-host-image.py](prepare-host-image.py) packages the verified linked members and analyzes the actual USART vectors. [host-loop-witness.py](host-loop-witness.py) accepts that ZIP, the matching ELF, the generated transport report, and the [pinned force trace](https://github.com/Nibbels/Repetier-Firmware/blob/5ace29ce24da17e14a7bb6b2a60785f5b642545a/zscan/2026-12-04/optimizer-pr133/lcd-thermal-b1397c4d/capture.json). Default timing parameters reproduce the retained report. [Trace](host-loop-native.json) · [Local native resources](native-resources.json)

[The separate display audit and preflight](display/README.md) records the display owner investigation.
