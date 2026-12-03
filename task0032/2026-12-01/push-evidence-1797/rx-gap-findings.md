# Exact #1797 nested Timer1/RX exclusion diagnostic

Source/tested merge 23ed7e9de6a80fbf839e172bee78b22318f54fb4.
Canonical #1797, Native #233 and Supplemental #753 all green.
Canonical original ZIP SHA256 971b011703fa7faac12e4f2560cb4a74d627d2c42ec9b8f45bb99ccf8a0adca4.
Native original ZIP SHA256 cf1778fe1ab65fc5c1a4564570d1e5a09a2b7cf91124d112874297aa3f5805ad.
Both ZIP CRCs and all 40 summary ELF/map/image member hashes independently checked.
The canonical report task0032/linked-advance-debt.json has 8 ordinary
and 8 stable-CMP nested cases per board, including both SREG models.

| Board | Ordinary max clocks | Stable CMP max clocks |
|---|---:|---:|
| RF1000 | 864 | 1318 |
| RF2000 | 872 | 1088 |
| RF2000v2 | 630 | 1088 |
| RF2000-X44 | 864 | 1322 |

All 64 cases have zero gaps longer than 2048 clocks. The longest
RF1000 and X44 gaps begin at vector entry and occur at 5000 primary/s
with nonzero Advance lead and stable CMP. Both are longer than the
sufficient strict tagged-byte 1280-clock response deadline, even
before charging the read prefix. This is not a DOR witness from an
empty FIFO, or a full-system loss-free or response certificate.
The replay deliberately does not inject lower-priority IRQs or real
foreground work. No firmware changes or release proof. FLASH FORBIDDEN.
