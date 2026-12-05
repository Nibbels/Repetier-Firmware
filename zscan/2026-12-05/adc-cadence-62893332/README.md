# Z-scan ADC cadence refinement — 2026-12-05

## Resume / ownership

Exact linked evidence production SHA: `62893332cb7c67c4d8d454f84419ef7ac48544f0` (Task0032 S3.143). Canonical #1926, Native #362, Supplemental #882 all successful. Latest integration HEAD at final check: `6777a02205dc4cdf0fde2efeea83deda0c2b92cd` (S3.144). Direct compare from 62893332 lists only coordination/tasks/Task0032.md, tools/task0032/slow-e-overflow.py and tools/task0034/irq-mask-cfg.py; no production sources or build configuration changed. Its canonical #1929 and native #365 were still running, supplemental #885 successful. Do not claim exact 6777 binaries have been inspected yet.

Task0032 remains sole production integrator. Owner explicitly assigned display fixes to the parallel Astra worker: **no display changes or independent display qualification by this zScan worker**. The ADC proof stops at the ADCSRA restart; it inherits the existing full COMPB bounds, including key service, without reopening display implementation. Any subsequent display patch must rebind the combined exact-image timing proof. Do not create a competing display patch or duplicate Astra's work. No firmware changes, hardware experiment, flashing or release authorization.

Completed: sharpened warm internal temperature-ADC cadence for the healthy stationary epoch; now at most 141 COMPB checks for 128 conversions across four channels, instead of 256. The old 320-cycle whole-foreground admission assumption is not needed for this conditional lemma. Remaining: actual entry into stationary epoch from guarded movement, enclosing scan foreground timing and inter-reservation/consume/grant/watchdog continuity, UART loss-free admission and scan-specific stack. Use Astra's completed display evidence for the joint outer-path budget, not an independent LCD reimplementation. No reopening selected fit A.

## Exact images / reproducibility

Canonical [#1926](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47513660453), artifact 15930372994, ZIP SHA256 `9c8d4acfe8306295510cb1318a54a8b3afe1d827fb7d431f3af5a29a9c2dec25`. [Native #362](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47513660450), [Supplemental #882](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47513660371).

Compare to [the previous exact a1cc5d08 checkpoint](../stationary-service-d9424b51/README.md): all 173 prepared source files and 77 normalized compiler invocations per board agree; compiler version/options, normalized properties, generated recovery linker script, ELF, application/recovery HEX, EEPROM, symbols identical. Disassembly text metadata differs. Executed eight prior analyses again on 62893332 (including comparison), checking summary and actual ELF/HEX/A73 hashes; relevant board outputs equal, cumulative foreground F now length 64 instead of 16 with first 16 entries identical. Stationary T1/COMPB/OVF/fit claims retained under their prior premises. The new two ADC analyses also executed on all four images.

The two `proof.tar.xz.b64.01` and `.02` files concatenate in numerical order, then base64-decode to the exact 8808-byte tar.xz (SHA256 `f003f8b4ae7a6381246dcc09255368a8fc608a14e1edb57693a1f7355df16147`). Git blob hashes checked against the executed local package: dbada2c6ef438699ae1d757fcd3369cc977bb585 and 7f1fb0bc05ecf1fd18097fd942f9c32e29f79362. Archive contains adc_restart_prefix.py, adc_skip_bound.py, full prefix.json, skip.json and compare.json. Dependencies and previously executed script versions are in the predecessor proof bundle (see its README). Change only the idle_bound.py pinned SHA to the production SHA above and rerun the previous analyses against the current canonical artifact. New scripts accept the canonical archive, actual preceding reports and output filenames; see --help. Both scripts validate matching exact artifact SHA/commit and relevant image pins. The new count-bound helper independently checks the descending recurrence against exhaustive integer frontiers for 1..5 batches and every starting phase for 32/62/128-handler spacing. These are arithmetic/linked-CFG certificates, not new hardware observations.

New report/script SHA256:
- adc_restart_prefix.py ca2eebdc73f3e0649f5569509b09fe68d1d0159d54659aa7cd2fb1738a49ffb3
- adc_skip_bound.py 3403327711404555d749a0d94a3eee08a055f2a77ce18d2eed4f7a054632ad7e
- prefix.json 3098188d9439a68c0c5dbb03832fce345f02a3798980fedb0696a48e676767d6
- skip.json d2688c564e3eddf7916800abba48f0d92b6b71d9de97ed41002f86a1dd20a3ab
- compare.json 4cae2c5172c81c7a9fe630f2920ac93f28b65f5b048d830c85f2667f4e98535f

Reproduced prior raw report SHA256 (exact 62893332 input):
- idle.json 4aa5957d361b650f3bde22cee40de1091ecd77a1ef1b605a9dc1e089df22d9bb
- rearm.json 9a9f7410f43e669f7e26bd2a242bbb1592969aeab99670151d6e86b91364d93f
- adc.json c907b49a3dffd512f0c8eb4426d64f528dfe79cda38f409abb45be9ff0bc10b9
- fit-equivalence.json d8fd320d3741b3f119a3dbdc83e24b82710ace19a5d7b9d740c8db38631472a3
- composition.json c0ecd4c2a59d89b6ca171d1da4a4be717c4aefa1157a9c0791958847648f2c4d
- thermal-masks.json 51e7fdd36b6c7b5f45bc05adb30fc3f5b5177f73f6ed9d29bc10b36605295c40
- stationary.json 3ad5029fec0e9d22e51af4961e9307013385d04bea60bebcfaf0b3827182dbfc

## New lemma: bound the actual ADC restart, not whole handler return

Source HAL.cpp Git blob da87bd6b226033171fbba75962454c90f49a630e. Internal temperature ADC (not ADS1100 DMS) is kept warm/enabled, ready gate uses ADEN/ADSC/ADIF, 32 conversions per batch and restart occurs before key scan. Count>=32 branch is verified in machine instructions and excluded only for ordinary nonpublication prefixes. Longest CFG path includes all other branches and every reachable direct callee before the restart; rejects cycles/unknown control. A reverse local reachability pass keeps only paths that reach ADCSRA restart; key-handler code is not recursively analyzed. For lower control-read prefix, use local exact edge timings with conservative lower call/return costs and no callee work. Instructions bound to actual HEX.

| Board | Earliest check prefix | Ordinary restart prefix with neither frame nor compensation event | With frame | With compensation | Both |
|---|---:|---:|---:|---:|---:|
| RF1000 | 148 | 293 | 472 | 361 | 540 |
| RF2000 | 155 | 307 | 519 | 375 | 587 |
| RF2000v2 | 155 | 307 | 519 | 375 | 587 |
| X44 | 160 | 306 | 471 | 374 | 539 |

All numbers CPU clocks. The frame/compensation event sites come from the exact canonical IRQ event inventory.

## New lemma: at most one intervening T1 except after ADC publication

Inherit the clean healthy stationary epoch: no direct/queue/E work, COMPA disabled, no pending Z compensation, no old unresolved event, nonnested T1/COMPB/other vectors, intact clocks and valid nonterminal A73 graph. T1 equality spacing >=3001, visible-flag spacing >=2999; own body including RETI <=730, charge C1=745 including conservative entry. COMPB P=4096, flag visibility allowance64. Prior proof establishes no lost compare and ordinary COMPB returns before its next equality even if preceded by a publication. The generic warm ADC finishes by the second check. All physical and arithmetic assumptions of the predecessor apply.

Consider COMPB pending at b. If a first relevant T1 flag t is earlier and its service is unfinished at b, count from t, not from b. There is at most one already-selected lower ISR at t. No new lower ISR may enter until pending T1 is admitted. After T1 returns, COMPB is pending; only one resumed admissible instruction and associated masks can delay selection. Across the two possible RETIs the foreground own-work charge is the **same contiguous** F(2) from the canonical A73 cumulative graph, not separate worst masks. If the preceding COMPB was ordinary, the lower carry is at most max(ordinary COMPB body+entry, other lower ISR L). An older publication cannot still be the lower carry if an intervening ordinary COMPB has already been selected: T1's visible pending flag would have had priority. If the first T1 returned before b, it does not block COMPB. If first T1 arrives after b, begin the analogous charge at b and use the minimum spacing from that release. Thus a sufficient horizon to exclude a second T1 before selection, when the preceding COMPB is not publication, is

    W = max(C_ordinary+15,L) + C1 + F(2) + I + 15 < 2999,

where I<=5 is the initial in-flight allowance. For the actual wait from b the preceding ordinary COMPB is already returned, so use

    W_b = L + C1 + F(2) + I + 15.

| Board | W | W_b | Minimum restart-to-next-check for ordinary no-special-event |
|---|---:|---:|---:|
| RF1000 | 2414 | 1809 | 2078 |
| RF2000 | 2703 | 2086 | 1794 |
| RF2000v2 | 2703 | 2086 | 1794 |
| X44 | 2506 | 1878 | 2008 |

Minimum restart-to-next-check = P + minimum next control-read prefix - (64 + W_b + ordinary no-special-event restart prefix). Warm conversion and clock-phase upper =1792 (14*128). All four pass, **only 2 clocks margin on RF2000/v2**. Do not transfer without exact proof rebind; even a tiny changed prefix or event/admission cost can invalidate this sharper lemma. The prior generic 64/32 fallback remains valid only under its own verified premises.

## Sparse exceptional checks and finite rotation count

Every ordinary restart with no frame/compensation event and ordinary predecessor has next check ready. Any missed check must follow a restart at one of:
- ADC publication;
- immediately after an ADC publication (possible double T1 blocker);
- heater frame or compensation event.

The generic prior second-check lemma limits each restart to at most one missed check. Publications reset the counter and occur every 32 successful samples; they cannot be adjacent. Heater frame every128 serviced COMPB; compensation gaps62/63. HAL.cpp source pin and exact canonical event spacing checked. For the half-open consecutive served-handler range from publication p to p+k (include p, exclude p+k), there are exactly 32*k successful checks and k publications; at most k immediately-after-publication handlers, no initial predecessor-publication exception because the first is itself a publication. If N is the number of serviced handlers in that range:

    N <= 32*k + 2*k + ceil(N/128) + ceil(N/62).

Start from proven coarse N<=64*k and monotonically tighten until fixed point. Exhaustive integer frontier and phase counts independently checked. Thus k=2,3,4,5 yield N=71,105,141,175 respectively. Overlaps among exception categories are conservatively counted multiple times.

Per-channel gap uses k=channels plus worst publication-end jitter from predecessor exact stationary proof. Batch-start-to-latest-valid-reservation age uses k=channels+1 because the stamp belongs to the previous channel publication, before the next batch conversion begins. Nominal temperature tick =391*4096; sufficient distinct-sample prior reservation lateness subtracts per-channel publication gap and one cycle. The 100ms sample age allowance subtracts maximal batch-start age and 256-cycle timer quantization. Does not itself prove a reservation or positive grant succeeds; physical sensor validity, matching reservation state, Timer3 continuity and completed thermal service remain necessary.

| Board | N per channel rotation | Possible missed checks | Gap upper clocks | Prior reservation lateness upper budget | Reserve-to-consume allowance |
|---|---:|---:|---:|---:|---:|
| RF1000 | 71 | 7 | 294777 | 1306758 | 1165703 |
| RF2000 | 141 | 13 | 582025 | 1019510 | 878455 |
| RF2000v2 | 141 | 13 | 582025 | 1019510 | 878455 |
| X44 | 105 | 9 | 434210 | 1167325 | 1018078 |

## Interface for remaining scan/thermal qualification

RF2000/v2 limiting board: gap36.3765625ms; sufficient prior reservation lateness63.719375ms. Reserve-to-consume allowance54.9034375ms. Prior full-wire-demand numerical-fit elapsed bound 827897 cycles (51.7435625ms, NOT loss-free host); leaves 191613 cycles (11.9758125ms) of the reservation-lateness budget for all remaining intervening work. With inbound-silent/no carry bound631509 clocks, remaining388001 clocks (24.2500625ms). These are required *joint path* budgets, not proven residual time or LCD allowances alone. For lease continuity also bound grant and completed watchdog renewal from actual previous successful grant/progress epoch; the existing 200ms/guard values remain unchanged. The reservation and consumption budgets cannot simply be summed to infer lease renewal. Do not assume ticks cannot coalesce until the outer path proves that.

Next: prove last guarded Z move to clean stationary entry and per-channel thermal reservation/consumption/commit timing using actual linked code. Obtain Astra's qualified display contribution once available, and compose with DMS/host/thermal work and finite loss-free UART envelope. Recheck exact live production/build identity before reusing this fragile 2-clock certificate. releaseProof=false.
