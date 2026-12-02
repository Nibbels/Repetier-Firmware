# Task0032/0039 — exact nested E and BedMesh checkpoint #1706

Development evidence only. FLASH FORBIDDEN. Tested push source and checkout:
`a3d97e9288bb135379e21138494a646b9f0ca816` (BedMesh integrated).
[Canonical #1706](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46773842034),
[Native #142](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46773842039),
[Supplemental #662](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46773842020)
all success. Predecessor `063f5cfc8f929236aa6b7ac4fbc4fa8d6b9f55f8`
(#1705/#141/#661) fully green; #1704 failed only the stale Z-offset replay extraction, repaired without changing assertions.

Original canonical artifact 15555000873 SHA256
`c0c37ff868416cae8b4900424eb05b4dd0f0ce92341a24508a6d1d5b058e3503`.
Original native artifact 15554931058 SHA256
`9234cbe650eaa7208c930e46b529d415747e29b6b76aa4e5952c69b125ddb776`.
Both original ZIP digests and CRCs checked, exact summary SHA and empty failures,
all 24+16 ELF/MAP/image member hashes and verification status checked. Native
pair binds this exact source and canonical digest, all four board comparisons
resolved and zero extracted Arduino core members. Member hashes from the
canonical ZIP:

| Report | SHA256 |
| --- | --- |
| task0032/linked-advance-debt.json | b1964d7302307cde8a5fd39b2e23818eab38d80baf00f2a2c062d9a00afc2601 |
| task0032/joint-chain-window.json | 85140749bbd4b0567d00fb5b80ebf9e993b7e43f0ce6b597745132636e289cd0 |
| task0032/advance-service.json | 7313c03f518c2dcb7fa533f204460ecd167f23518759f841e3678165533205df |
| task0032/irq-cpu.json | 19f948a17bce21b676fbe14f44fc7d4e09929012f327efb7f74b36ccfb2b2af8 |
| a73-linked.json | 9de3e8a8ee3f2902f7c8c0d38138f3309f78e6bb0f981ecfccb98a57a98aa1f0 |

The predecessor #1705 canonical ZIP (15552928304, SHA256
`986b67e3858cf809c71e68ab6dd39e5190b18b69e999a7363babb6bffede7978`)
was independently downloaded, SHA256/CRC checked; all nestedChainCases,
including their observedWindows, are identical board-by-board between #1705
and #1706. The current report's linked ELF hash was checked against summary,
advance-debt metadata and joint-chain-window for each board.

## Same prepared-chain serial versus actual nested execution

Eight cases per board (four chains × two SREG restore-deferral assumptions);
both assumptions produce identical results within each board. Below each chain
is counted once. All clocks at 16 MHz, debt in physical E steps. "Age" is the
maximum outstanding request age including a held singleton, not solely delivered
age. Serial and nested have identical prepared segment input, maximum, ECMP
ratio, Advance mode and no extra lateness, scale or ratio publication.
All comparisons are observations, not WCET/arrival envelopes.

| Board | Chain | Compare wait serial → nested (cycles) | Max abs pending serial → nested | Max outstanding age serial → nested (cycles) | Nested gross rises | Signed base / physical / pending at end |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| RF1000 | dense noAdvance | 2338 → 174 | 2 → 2 | 5269 → 5273 | 604 | 604 / 604 / 0 |
| RF1000 | dense Advance+lead | 2426 → 479 | 52 → 21 | 203451 → 52529 | 812 | 604 / 604 / 0 |
| RF1000 | mixed Advance+lead | 2416 → 475 | 42 → 23 | 140509 → 55765 | 429 | -33 / -33 / 0 |
| RF1000 | held singleton | 3218 → 11 | 2 → 2 | 1605942 → 1605942 | 32 | 31 / 32 / -1 |
| RF2000 | dense noAdvance | 2331 → 133 | 2 → 2 | 5278 → 5282 | 604 | 604 / 604 / 0 |
| RF2000 | dense Advance+lead | 2425 → 478 | 54 → 23 | 211241 → 59293 | 812 | 604 / 604 / 0 |
| RF2000 | mixed Advance+lead | 2422 → 453 | 44 → 23 | 149477 → 56659 | 429 | -33 / -33 / 0 |
| RF2000 | held singleton | 3221 → 11 | 2 → 2 | 1605939 → 1605939 | 32 | 31 / 32 / -1 |
| RF2000v2 | dense noAdvance | 2326 → 130 | 2 → 2 | 5534 → 5538 | 604 | 604 / 604 / 0 |
| RF2000v2 | dense Advance+lead | 2459 → 249 | 64 → 36 | 254906 → 99980 | 812 | 604 / 604 / 0 |
| RF2000v2 | mixed Advance+lead | 2474 → 263 | 54 → 33 | 190688 → 91432 | 425 | -33 / -33 / 0 |
| RF2000v2 | held singleton | 3221 → 11 | 2 → 2 | 1605939 → 1605939 | 32 | 31 / 32 / -1 |
| RF2000-X44 | dense noAdvance | 2335 → 174 | 2 → 2 | 5269 → 5273 | 604 | 604 / 604 / 0 |
| RF2000-X44 | dense Advance+lead | 2423 → 476 | 52 → 21 | 203448 → 52532 | 812 | 604 / 604 / 0 |
| RF2000-X44 | mixed Advance+lead | 2428 → 472 | 42 → 23 | 140512 → 55768 | 429 | -33 / -33 / 0 |
| RF2000-X44 | held singleton | 3215 → 11 | 2 → 2 | 1605939 → 1605939 | 32 | 31 / 32 / -1 |

Actual linked fixture asserts nominal Bresenham counts, Q23 remainder, signed
pulse conservation (netBase + lead - netPhysical = pending), terminal lead zero,
direction, minimum 31-clock high/low widths, calibrated rise spacing, setup
after real alignment, exact register/stack restoration and unchanged XYZ
positions. Total across all 32 cases: 13312 logical slots, 15008 E rises,
9322 genuinely nested vector21 invocations. Minimum observed direction setup
2708 clocks, peak observed nested stack 109 B (not full application stack).
NoAdvance retries 22/22/24/22 → zero, but dense noAdvance total elapsed
increases from 3072657/3072208/3070864/3072657 to
3207953/3212304/3206608/3207953 clocks. Nesting changes anchor chronology;
do not infer increased whole-chain throughput merely from shorter compare wait.
A held reverse singleton persists approximately 100 ms through the finite E-free
suffix and is still pending at chain end; no wall-age bound. Dense lead gross
812 includes 708 forward and 104 reverse; mixed gross 429 includes 198 forward
and 231 reverse (v2: 196 forward, 229 reverse). Signed counts, not gross pulse
counts, implement material conservation.

## 160000-clock windows and remaining coverage

Dense Advance+lead case, one SREG variant; the other is identical. Pending wait
is the observed maximum sum of compare-due-to-selection intervals clipped to
a 10 ms window. Joint own CPU excludes nested double charging. The residual
uses independently maximized full-wire lower IRQ demand, not actual concurrent
execution; negative means this proposed cover does not prove capacity, not
that a deadline is physically missed.

| Board | Serial → nested pending wait | Nested joint own CPU | Lower IRQ conditional own CPU | Residual | Nested CFG admission-blocked charge |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 64307 → 2749 | 91355 | 85924 | -17279 | 169945 |
| RF2000 | 63909 → 3363 | 91542 | 87100 | -18642 | 187950 |
| RF2000v2 | 57191 → 1519 | 90083 | 87100 | -17183 | 187950 |
| RF2000-X44 | 64269 → 2721 | 91247 | 86829 | -18076 | 167977 |

The prepared-chain envelope remains conditional: dense nominal <=50 and
base <=55; mixed nominal <=48, absolute base <=54 and signed net <=53 with
419430 Q23. Minimum slot periods used there come from the fixed prepared
test, not a proof over all future queue/refill or owner states. Neither the
nested replay nor its serial reference executes real foreground, lower IRQ,
lease, DMS, UART or ADC demand together. No production grouping or rate
selection from observed maxima.

The linked ECMP float-helper regression passed on each exact canonical
image: 701 conversion inputs, 637 geometric ratio pairs and 4241 helper
invocations per board. Observed maximum 419430 Q23; conditional exact
rounding upper fraction 281475010265089/671088600 < 419430.5. This
corroborates normal-positive arithmetic only. Geometry, ownership and
full helper-rounding premises are not closed; 419430 remains diagnostic.

## Next independent window diagnostic (source in this checkpoint)

The existing compare elapsed bound is factored from signed-debt mutation
potential; derive upper counts inside a continuously armed fixed-sign,
eligible E epoch. Each complete cooldown starts after a pulse, one direction
alignment at most, no new guard arms or reset, arbitrary initial cooldown and
left/right partial service. No observed Timer1 or E count enters this calculation.
The linked normal pending gate's per-release proof allows one foreground
blackout per visible pending episode. Multiply by the independent count,
charge lower IRQ carry-in by the smaller of one per pending episode and the
full wire/PWM/overflow/lease work envelope, and reuse the per-release Timer1
blackout/prefix and resumed instruction bounds. E-own carry is already charged
by the service curve. Both service-lower calculations remain conditional.
The whole-window foreground mask/CPU workload remains open, especially for
Timer0 OVF and UART, whose priority is lower than Timer1 and E.

Predicted arithmetic on #1706 input (not a run of the new source):

| Board | 160000 cycles: compare entries upper (incl. carry) | Pending episodes upper | Foreground blocked DURING pending upper | Eligible pulses lower via per-pending response |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 71 | 73 | 67452 | 17 |
| RF2000 | 71 | 73 | 87381 | 15 |
| RF2000v2 | 64 | 66 | 79002 | 15 |
| RF2000-X44 | 71 | 73 | 72854 | 16 |

These independent bounds are very conservative; the per-release Timer1
charge still saturates the window. No complete scheduling certificate.
Next derive independently bounded Timer1 work-class arrivals, including
CMP-only/retry/segment transition paths, then aggregate actual masked cost
instead of charging the same worst path independently at every E release.
The all-window foreground completion/mask envelope and overflow/UART
deadline proof remain required. Do not equate this scoped E-pending
foreground bound with a global foreground budget. No LTO, BedMesh or
doHeatBedZCompensation source edits in this work.
