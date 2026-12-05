# Z-scan exact-image continuation — transition, ADC, LCD

On exact Canonical `2d3b164321a34e41ec2d3a1ee325ec5fda55a82e` (#1920),
artifact 15908960699, SHA256 69049d27e2d053f6418c48c578d7f27b36601dfcb3b8b6f695f0a2e0d77369e6.

[Task-private run 47466922795](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47466922795):
transition and foreground both successful, artifact IDs 15910103207 and
15909948387. Full seven reports are retained as gzip/base64 under
transition-and-lcd-2d3b1643; verify decoded byte count and hash in manifest.json.

| Board | Conditional final validation flag -> temporary TOP (cycles) | Conditional clean idle prefix (cycles) | Conditional idle recovery after validation (ms) |
|---|---:|---:|---:|
| RF1000 | 2447 | 2464 | 4.556375 |
| RF2000 | 2971 | 2988 | 4.6375625 |
| RF2000v2 | 2971 | 2988 | 4.6375625 |
| X44 | 2621 | 2638 | 4.584375 |

All 5000 admitted guarded integer rates per board checked against actual linked
divider. Minimum TOP 3200; linked final counted pulse, separate validation,
slow splits, delayed first idle and one sticky continuation witnesses pass.
The archived symbolic transition path still specializes raw TIFR3=0;
the previously rebound *steady idle* handles all 108 disjoint healthy
flag patterns. Healthy no-expiry transition branch and source invariants must
be retained; this does not prove arbitrary expiry/fault/recovery or all
motion before clearance. Clean idle prefix 2988 is close to 3001 on 4-channel
boards and must be rebound after motion layout changes.

## Stronger conditional ADC bound

During a continuously stationary numerical interval with <=5 cycle foreground
mask, no extra vector, established Timer1/COMPB chronology and healthy leases,
one Timer1 invocation at most can precede continuously pending COMPB.
The stricter derivation overcounts three mask/admission episodes. Whole
foreground A73 mask is 924/1197/1197/998 cycles, not 5: **do not claim the
tight cadence across arbitrary foreground.** Nonpublication COMPB returns
before the next ADC restart-to-check minimum 1792 cycles; at most one skipped
check can follow each publication. A channel batch of 32 successful conversions
then needs <=33 compares. Full publication window requires mask <=142/125/125/141
cycles under this sufficient inequality.

| Board | COMPB equality-to-return upper (cycles) | ADC ready slack after nonpublication (cycles) | Publication gap upper (ms) | Prior reservation lateness allowance (ms) | Consume allowance (ms) |
|---|---:|---:|---:|---:|---:|
| RF1000 | 2345 | 412 | 17.152 | 82.944 | 74.384 |
| RF2000 | 2600 | 362 | 34.048 | 66.048 | 57.488 |
| RF2000v2 | 2600 | 362 | 34.048 | 66.048 | 57.488 |
| X44 | 2440 | 409 | 25.600 | 74.496 | 65.936 |

These publication and reservation bounds require the strengthened lemma
through the entire relevant interval, not just the numerical subtree.
A73 general mask exceeds that condition. Next analyze actual healthy
mask contexts/finite-window recurrence, not merely average utilization.

## Exact warm LCD and thermal witness (RF2000v2)

Both scan owners on current canonical image complete the same preserved
natural LCD redraw cases. Bed mesh / Z offset respectively: actual heater
grant interval 1746307/1742345 clocks (109.1441875/108.8965625 ms);
fit return to grant 286953/265115 (17.9345625/16.5696875 ms);
progress grant interval 1746574/1743250 (109.160875/108.953125 ms).
168 LCD strobes each; observed longest foreground mask 558 clocks (not WCET).
Actual linked ADC, heater and watchdog paths executed in warm fixture, no
physical test. Does not close arbitrary phases or other host traffic.

Next: exact contextual stack and serial witness, bound reachable foreground
masks, preserve healthy host admission and M112 semantics. Task0032 owns
the integration branch; no production writes or flashing.
