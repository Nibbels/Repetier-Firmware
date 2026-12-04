# S3.139 PID build and ADS status-read replay

Push e8d5f4d65f8536201630191dd2701c8bb6e4417d passed [Native/CMake/pair #343](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47442916990) and [Supplemental #863](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47442916969). [Canonical #1907](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47442916855) built the four boards and failed in the RF2000 Binary V2 planner/extrusion replay. The aggregate linked Advance/joint report was not produced. The attempt record reports measured images and both 256-byte recovery margins.

The firmware PID predicate saves 142 unpadded Flash bytes on each board, with unchanged static SRAM. In the recovery image RF2000v2 reuses two bytes as padding. The data byte at time 2,080,000 in the status read has no single modeled value. The separate repair witness proves the output byte is unread until the result frame overwrites it. It checks both Timer0 equality orderings for Binary V2 and ASCII, rejects an injected premature read in the real linked binary case and records the ELF and archive hashes. The observer-only source and host regression were pushed at 3ad81bd882bd82740c5161e6fe2ee7cb18bc4041.

The two families use their respective original S3.138 #1906/#342 ZIPs as bases. Concatenate each family's numbered parts in ascending order and unpack the resulting tar.xz. The included restore.py takes output ZIP followed by the exact base ZIP. Both reconstructions matched the original SHA-256 and byte count. The supplemental ZIPs are the original downloads.

| Family | Delta bytes | SHA-256 |
|---|---:|---|
| canonical | 10319400 | `8f81a133cc4b1754ede14099119259876003466811598f42aae11da1a175a99d` |
| native | 7869248 | `0d6cae57e772a3b2c34033d8c3b1bf4ab40f8b2c84c84cb226b0dfcfa80cec8c` |
