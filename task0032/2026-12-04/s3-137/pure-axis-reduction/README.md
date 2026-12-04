# Stock pure-axis execution under the DigitFlow speed reduction

Source `d0110003d92a298bbbdb5f8224eb3ed8267e145c`, canonical [#1895](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47422999795). The four linked images and ELF identities are recorded separately from the workflow's two failed test stages. Firmware sources and every output are bound to the original ZIP. This test executed the stock EEPROM/tool setup and per-axis motion preparation, then exercised the actual queued-energy arm function. The table covers all 46 combinations of board, individual motor/tool and selectable microstep setting. Coincident calibration rows share the same displayed values. RF1000, RF2000 and X44 use the 140/280/560 E calibration. RF2000v2 uses 128/256/512.

At the maximum speed reduction (scale 20,480, or 5%), X/Y-primary targets are floored to integer steps/s. A nominal 1 step/s produces zero boundary energy and a 640,000,000-clock rest-to-rest slot. One physical step per armed slot would correspond to 0.025 steps/s. Z-primary and E-only moves keep their nominal target. The separate E-geometry multipliers and the physical E-owner cooldown still apply.

| Motor | Microsteps | Steps/mm | Stock nominal maximum (steps/s) | Target at 5% (steps/s) | Target (mm/s) | At nominal 1 step/s, matched slot (clocks) | Corresponding slot distance/time (mm/s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| X or Y | 16 | 76.1900 | 11428 | 571 | 7.494422 | 640000000 | 0.00032813 |
| X or Y | 32 | 152.3800 | 22857 | 1142 | 7.494422 | 640000000 | 0.00016406 |
| X or Y | 64 | 304.7600 | 31250 | 1562 | 5.125344 | 640000000 | 0.00008203 |
| Z | 16 | 1280.0000 | 11527 | 11527 | 9.005469 | 16000000 | 0.00078125 |
| E | 16 | 140.0000 | 3472 | 3472 | 24.800000 | 16000000 | 0.00714286 |
| E | 32 | 280.0000 | 6947 | 6947 | 24.810714 | 16000000 | 0.00357143 |
| E | 64 | 560.0000 | 13900 | 13900 | 24.821429 | 16000000 | 0.00178571 |
| E | 16 | 128.0000 | 3164 | 3164 | 24.718750 | 16000000 | 0.00781250 |
| E | 32 | 256.0000 | 6252 | 6252 | 24.421875 | 16000000 | 0.00390625 |
| E | 64 | 512.0000 | 12509 | 12509 | 24.431641 | 16000000 | 0.00195312 |

All 46 rows, including the 100% and 50% settings, both extrema, and stationary/established target entry states, are available in `reduced.json`. The extrema use the previous full-significand enumeration's integer test counts as inputs. Every current configured cap, current float32 model, linked profile and integer interval is independently checked on these four images. There were 506 linked pure-axis geometry witnesses and 552 logical arm cases including shared configurations. The target column describes prepared boundary rates. The slot column describes an armed Timer1 interval before interrupt response or split-wait overhead. Electrical pulse spacing and service admission remain separate.

Use `calibration_with_vmax.py` on the unmodified original firmware ZIP and a checkout at its exact SHA, with `--points` set to `verified-mantissa.json` from S3.135 `domain-vmax.tar.xz`. Run `mantissa.py current.json current-maxima.json` and then `rates.py CHECKOUT ZIP current.json current-maxima.json reduced.json`.
