# Refined Z-scan numerical and foreground bounds on the #1939 production tree

## Production identity and disposition

Keep the owner's #1939 four-image baseline: f92f669bb8194ec1ef8c6edde355e3cec989eee9, Repetier subtree 2028146ad51ed09c168a3e4a4c394c0505256ef7. Task0032 retains sole integration ownership. No production modification; selected contact fit A is unchanged. No display work duplicated; no hardware experiment or release authorization.

The exact S3.151 push 7fc490f840bffd36d34bd84129995745a38d63c8 passed [Canonical #1940](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47528238577), [Native #376](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47528238567), [Supplemental #896](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47528238576). Direct archive comparison: all 174 prepared sources, 77 normalized compiler invocations per board, compiler version, normalized build options/link properties match; ELF, application and recovery HEX, EEPROM, generated linker script and symbols are byte-identical on all four. Relevant IRQ and cumulative foreground contracts agree. Disassembly text metadata differs. Last inspected newer HEAD 21d38fb2d2d0ad5dafb5a6c149a1cbba76b25e0b has the same Repetier tree and only proof/coordination changes relative to #1939. No newer artifact identity claimed beyond #1940.

Exact inputs:
- [Canonical #1939](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47524745637), artifact 15935388228, ZIP SHA256 2e02bd5350b560e31efb1cb41bbc6c2f491f5ed4f41b0f22dd36e43be7d4e0e8.
- #1940 artifact 15937227064, ZIP SHA256 c14f8a811f3b78b615eb83b3f156b00c4b7bf7ff275a88ab9b55d21ee803b343.
- Numerical reference #1916, 44dc8d50902e4fa9a407a44ef7a8fd157806455e, ZIP SHA256 db0d6beb15298dba03227a9035e7d57a1fef13c9da163e17d0bd2f07dac0efc4.
- Prior exact-image stationary ADC/transition evidence: [thermal-service-f92f669b](../thermal-service-f92f669b/README.md).

## New numerical certificate

Re-executed on all four #1939 images. Check actual HEX bytes and 2290 reachable instructions against the equivalent #1916 numerical subtree, identical prepared PressureMeasurement.h. Retain the previous conservative 373424-own-cycle bound and inherited loop contracts as an independent cross-check. Compute paths from the actual entry to the actual return, separating connected SCC fragments at the reviewed feedback edge, and conservatively reset nested loop budgets for each outer fragment. 300 independent exhaustive small-graph controls and a nested-loop control pass. Generic entry/return bound 356555 cycles. No arbitrary data-dependent branch exclusions.

Six exact linked calls to __mulsf3 are specialized: ProbeTrace regression offsets 0x106, 0x178, 0x194, 0x1b0, 0x1dc; loss offset 0x68. Validate the call opcode/target and exact image. With a valid sealed trace (5..24 points), integer raw Y and depth bounded in magnitude by 65535, sums bounded by 24*65535 < 2^21, regression count >=3. Nonzero unscaled means >=2^-5, inverse scale >=2^-16. The mean X and integer X values lie on the 2^-28 lattice. Normalized mean Y and raw Y lie on the 2^-44 lattice: nonzero scaled mean magnitude >=2^-21. Rounded subtraction preserves these lattices. Magnitudes |dx|<2^16 and |dy|<2^17. These six products have normal nonzero operands and unbiased exponent sum in [-88,34]; no underflow. The normalized 24-bit significands produce a product >=2^46, so at most one left normalization shift is needed, with positive biased exponent sum >=39. Zero operands take their early exit. Thus the reviewed multiplication left/right normalization backedge budgets can be reduced from 48/24 to 1/0 at these sites only (the bound still permits a final iteration on a zero-backedge path). All other source and library loop contracts retained.

Final own-cycle upper bound: **282624 per advance, 33 for beginFit**, all boards. Pure computation at 16MHz <=17.664 ms, instead of 23.339 ms. This is a more precise certificate, NOT a measured runtime improvement. The finite linked test executes 5380 normal-domain/zero product cases per board (21520 total); result compared to independent exact binary64 multiplication of binary32 inputs rounded to binary32. All pass, observed maximum 143 cycles, left latch <=1, right latch 0. Out-of-domain control 0x00000001 * 0x7b800000 takes 24 left normalization backedges and 418 cycles; confirms specialization must not be global.

## Joint budget sensitivity

Keep the established healthy stationary epoch premises and ADC deadlines from #1939. New finite-window accounting uses T1 flag spacing 2999, COMPB 4032, OVF 16320, including explicit carry-in counts; phase-limited PWM events, finite RX and UDRE job caps. No arbitrary traffic admission proof. Assume one fit slice before next temperature reservation; all foreground work/stalls must be bounded and charged, no motion/COMPA/fault IRQ. Invert the response inequality at the reservation deadline to obtain a bound on permissible other foreground OWN cycles, with all modeled interrupts charged across the entire deadline window.

| Board | Fit-only wall upper, full RX and <=64 existing TX jobs | Reservation deadline | Remaining illustrative wall difference | Permissible other foreground own cycles |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 620051 | 1306776 | 686725 | 321940 |
| RF2000 | 628708 | 1019528 | 390820 | 181924 |
| RF2000v2 | 628708 | 1019528 | 390820 | 181924 |
| RF2000-X44 | 628087 | 1167343 | 539256 | 250305 |

At RF2000/v2, same new demand model gives old fit wall upper 51.539875ms and refined upper 39.29425ms. Remaining illustrative wall difference 24.42625ms; **other foreground own-work requirement <=181924 clocks (11.37025ms)**. Do not equate these two quantities. Finite profile examples for RF2000/v2 (caps include carry):

| RX / UDRE job caps | Fit-only wall upper ms | Other foreground own-work allowance cycles |
| --- | ---: | ---: |
| 0 / 64 | 29.943375 | 328940 |
| 32 / 128 | 30.8821875 | 319916 |
| 64 / 128 | 31.2 | 316972 |
| 127 / 256 | 33.12975 | 299016 |
| Full RX / 64 | 39.29425 | 181924 |
| Both full wire sensitivity | 107.1571875 | -115616 |

These are sufficient requirements, not established UART envelopes or actual observed failures. The full-both sensitivity does not close. The foreground endpoint checks for reservation, consumption and Timer3/5 renewal still need a connected complete actual path bound. ADC freshness, stack and stationary interrupt bounds are not equivalent to whole-scan qualification.

## Newly separated host-dispatch obligation

Source-derived M360 minimum successful report output: 907 bytes (RF1000/X44), 1010 bytes (RF2000/v2), not counting all actual value digits and acknowledgements. With 63 ring slots, two hardware stages and one-character boundary allowance, >=(N-66)*640 clocks of synchronous TX drain (33.64/37.76ms) at configured 250000 baud 8N1. Panel-started HBS can dispatch normal host commands; a pending host-started M3900 defers later normal dispatch. Do not silently include synchronous M360 in a 256-job TX burst assumption. The source wire floor is not a measured actual #1939 path or a deadline counterexample; never add a worst-case fit upper to this lower and assert a real violation. Replay the combined actual path with thermal endpoints and appropriate traffic phases before proposing a coordinated change.

## Resume

Prioritize actual outer thermal service/host path envelopes separately for panel HBS and host ZOS. Targeted linked M360/fit/thermal phase replay on current production, without redoing display work; bound each reservation, consume and successful progress/grant interval, including synchronous output and tick coalescence. The Timer0 chronology through arbitrary preceding moving scan state remains open. Preserve old proofs and fit choice; no safety/rate changes. Check the live production/build identity before reuse. releaseProof=false.

Full new conversation package: zscan-s3151-fit-bound-proof.tar.xz, 34712 bytes, SHA256 e3b777d80ff54d4782601ff3b55944b7774b0616861e6a006eb11199a6a986cb. It contains nine scripts, exact prior stationary/ADC input reports, new raw result JSONs and individual file manifest. The compressed new-script archive here and compact results preserve the exact executed method; full raw result JSON files remain in the downloadable package. Existing dependencies are retained in the earlier #1939 package. Use --help and pinned artifact identity, not a moving branch approximation.

### Exact archived scripts

The three verified parts `executed-scripts.tar.xz.b64.01`, `.02`, `.03` concatenate in order and base64-decode to the 12292-byte tar.xz, SHA256 21e8ef3ff50be7e5f31861e50d1031c2db57c6d44c74d73726bbe56a0f3cc28a. They contain the five new executed scripts and the individual file manifest. All three repository text blob hashes match the local executed-script archive chunks. Raw reports and previous dependencies remain in the full conversation package identified above, not claimed as separate Git blobs.

Final live comparison: ai-firmware-review HEAD 21d38fb2d2d0ad5dafb5a6c149a1cbba76b25e0b, same Repetier subtree 2028146ad51ed09c168a3e4a4c394c0505256ef7. Only seven analysis/coordination files changed since the pinned f92f669b. #1940 exact binary equivalence was checked; no distinct #1941+ binary evidence claimed.
