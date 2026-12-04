# RF2000v2 software RX storage experiment

Both sides use the same bounded leading-NUL parser change over 943a7625. The B-side AVR build expands the RX array from 128 to 256 bytes, preserves the uint8_t head and tail, and keeps the parser's original limit of 127 bytes per visit. This isolates storage from the amount of foreground work per visit. The TX ring, line rate, 60 binary commands, fragment spacing, positive hotend target, starting state and clock model are common. No production branch uses the wider ring.

## Outcome

| Usable receive bytes | G1 records published by first failure | First failed byte (zero based) | First software-full store, clocks | Last released ring slot, clocks | Unserviced interval, clocks | Foreground cycles in interval |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 127 | 9 | 5,397 | 4,408,060 | 4,246,488 | 161,572 | 40,286 |
| 255 | 19 | 12,085 | 9,737,503 | 9,487,832 | 249,671 | 59,503 |

Each interval starts with an empty software ring. All 128 or 256 subsequently offered bytes in that interval were actually read from UDR. The last could not be published in the software ring. No hardware DOR occurred before the first software loss. The 255-byte run had produced 2,734 physical X pulses and 161 net E pulses when it stopped. Its G1 dispatch finished at 9,641,266. Periodic service began 24 clocks later, the heater pass began at 9,647,044 and was still active at the software loss. The input stream at the MCU places 656 bytes in a 524,800-clock period, with a 104,960-clock idle after the G1 data followed by 640-clock interbyte starts. Only NUL padding is added. There are 22 data bytes per complete command.

The 255-byte trace needs at least 256 usable slots for the one observed gap. Neither an upper bound on required storage nor a sustained aggregate CPU-capacity deficit follows from stopping this trace at its first loss. A separate sensitivity with uniformly spaced byte starts at 800-cycle intervals also fails on the 255-byte variant. It starts the critical gap with nine bytes already present, takes another 247 UDR reads, and fails on ID 3,557.

## Four-board cost

| Board | Static SRAM before | With 255-byte usable ring | Prior conditional reserve | New conditional reserve |
|---|---:|---:|---:|---:|
| RF1000 | 6,050 | 6,178 | 464 | 336 |
| RF2000 | 6,018 | 6,146 | 498 | 370 |
| RF2000v2 | 6,136 | 6,264 | 380 | 252 |
| RF2000-X44 | 6,033 | 6,161 | 489 | 361 |

All four native builds used the existing pinned AVR compiler. Foreground context and nested ISR stack diagnostics were rerun on the B-side disassembly for every board. Both match the compared #1876 diagnostics in bytes. These are conditional stack budgets.

## Reproduction dependencies

Start with the 943a7625 source, apply the included bounded-NUL patch to both A and B and apply ring255-production.patch to B only. Local B-side builds are pinned by ELF, map and application/recovery image hashes in native-identities.json. native_diagnostic.py repackages the selected board and independently regenerates its linked USART IRQ timing bounds. The private harness uses the retained foreground-heating.patch plus adapt.py to identify the RX symbol as a 130- or 258-byte linked object with payload, head and tail. The dynamic check preserves ownership, byte identity, sequential slot writes and capacity accounting. The powered stress runner's mode parameters are documented in the hosted parent G1 package. Input and ELF hashes are recorded in both JSONs. The B-side RF2000v2 self-contained native disassembly/ELF package is buffer255.zip, available separately. These runs use local native candidates.
