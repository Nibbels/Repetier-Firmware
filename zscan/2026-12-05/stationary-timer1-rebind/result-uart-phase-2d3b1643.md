# Targeted UART arrival-phase witness — RF2000v2, 2d3b1643

[Successful archive-only run 47469789177](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47469789177).
Canonical 2d3b164321a34e41ec2d3a1ee325ec5fda55a82e (#1920).
Reproducible script host-phase.py reuses the already bound warm host fixture
and the production AVR instruction interpreter and USART FIFO/shift model.

Survey with no incoming UART: first linked fit call spans wall cycles
2104681..2145523 (40842 cycles, 2.552625ms). Longest observed candidate
high-priority interrupt cluster inside this particular fit: 943 cycles
(58.9375us), including 17/22 and intervening resumed foreground instruction.
This is an observed gap, not an upper bound.

Offer the ordinary 21-byte M117 ASCII line at four selected adverse phases;
250000 baud 8N1, 640 CPU cycles per byte. Re-execute the exact image from
the same warm initial state for each probe. The probes end inside the first
fit after all bytes have been consumed by the actual RX ISR (not necessarily
dispatched by foreground). No invented parser effects.

| Wire start cycle | Baseline cluster start/end | Vectors | Modeled DOR / actual lossFlags |
|---:|---|---|---|
| 2125070 | 2125708 / 2126649 | 17,22 | 0 / 0 |
| 2112896 | 2113534 / 2114441 | 23,22,17 | 0 / 0 |
| 2104682 | 2104701 / 2105259 | 17 | 0 / 0 |
| 2107065 | 2107703 / 2108261 | 17 | 0 / 0 |

All four probes retained all 21 bytes and zero loss flags, no dropped
frames. Six complete reports in uart-phase-2d3b1643; verify decoded
lengths and hashes from manifest. This adds finite high-contention
evidence to earlier full foreground-dispatch M117/M360 replays. No
full-rate loss-free guarantee across all numeric operands/phases,
mask contexts, scan movement, or arbitrary host credit follows. The
warm fixture does not establish mechanical prehistory or actual hardware
USART sampling/oscillator tolerances. No production modification.
