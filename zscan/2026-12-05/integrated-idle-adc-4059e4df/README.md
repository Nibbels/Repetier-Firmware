# Z-scan stationary Timer1 / temperature ADC qualification increment

## Resume here

- Production reference: `4059e4dfcd00eac86922dc2ba0a830997c2e0aca` on `ai-firmware-review`. At analysis start the exact push was green: [canonical #1922](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47468501505), [native/CMake #358](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47468501511), [supplemental #878](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47468501500). No production source changed, no merge and no flashing. Task0032 retains sole production write ownership. Carry forward only after rechecking exact linked images.
- Completed: source-reviewed restricted Timer1 idle WCET on all four actual linked binaries, rebind of the numerical fit proof, sharper **conditional** ADC service bound and fit-demand composition.
- OPEN: prove entry into this stationary epoch from the last guarded move (direct-task retirement, residual compare/stepperWait clearance and no missed COMPB equality); prove admission through actual healthy scan foreground, particularly temperature reservation/consumption and watchdog completion; compose all intervening foreground work, including LCD, DMS and host processing, and qualify loss-free UART and context-specific stack. This is not a hardware or full-scan qualification.
- Do not restart the discarded measurement-point/fit-variant search. The selected fit A is unchanged. Earlier numerical proof and coarse ADC composition: [44dc8d50 record](../integrated-service-44dc8d50/README.md).

## Exact inputs and method

Canonical artifact 15911142830 from run 47468501505, archive SHA-256 `64d19d2d8fa2dd410587bf175090a58b172c07d8de7d097f51ac73c5309f8c7f`. Reference archive for 44dc8d50902e4fa9a407a44ef7a8fd157806455e, canonical #1916, SHA-256 `db0d6beb15298dba03227a9035e7d57a1fef13c9da163e17d0bd2f07dac0efc4`. Exact ELF/HEX/disassembly hashes checked against summary.json and a73-linked.json. Scripts also check instruction bytes against Intel HEX. Per-image hashes, entry PCs, path/mapping digests and complete-output digests are retained in [results.json](results.json). The branch decisions, exact costs and path reconstruction algorithm are retained in the scripts; full verbose listings can be regenerated from these hash-pinned canonical artifacts rather than duplicating disassembly in the repository.

Run in this directory (Python 3 standard library only):

    python idle_bound.py CURRENT.zip idle.json
    python adc_cadence.py CURRENT.zip idle.json adc.json
    python fit_equivalence.py REFERENCE.zip CURRENT.zip fit-equivalence.json
    python compose.py CURRENT.zip adc.json fit-equivalence.json composition.json

All four scripts were executed, passed all assertions, and their repository blob hashes were checked against the executed files. The raw report hashes in results.json refer to the unabridged JSON outputs, not to the compact results.json. The complete local scripts/results bundle has SHA-256 26a587d9e704ddddcee865a11303174de6f34326320270bf5e5f18eff44873e0. Keep/recover the original canonical artifacts to reproduce the full raw paths.

### 1. Restricted Timer1 path

Scope: healthy stationary epoch after the physical guarded move has retired. No enabled sticky heater expiry or emergency; no blockAll; no pending direct/queue motion or Advance; COMPA disarmed; correction target and applied correction both zero; remaining=0; stepperWait=0. No other admitted interrupt sources beyond the modeled healthy scope. In particular, `runScanMove` clears `scanInProgress` after the guarded motion. **Do not cut the compensation path merely on the scan flag.** The paths checking zero pending correction, idle queue and direct task are included. The scan's preparation disables extruders after draining outputs and disables compensation; homeAndLiftForScan checks the zero-correction invariant; normal re-enablement excludes active scans. These are source witnesses for the stationary premise, not a proof of every transition and asynchronous foreground operation.

All four images: 438 reachable instructions, 28 reviewed branch cuts, conservative longest path of 394 executed instruction instances, 730 own cycles including RETI (45.625 us at nominal 16 MHz). All non-cut conditionals overapproximated; reachable calls checked; no reachable SEI. Two SREG restores retain I=0 (ISR saved state and queuedMotionMoving saved state); thus no nesting in the admitted healthy idle path. 15 additional cycles are charged conservatively per ISR for entry/recognition accounting in composition.

The nominal idle delay is 3000 timer clocks (minimum equality separation 3001). The steady proof must keep the delayed compare rearm from triggering an earlier/clamped schedule, and must exclude a stale prior event at induction entry. This epoch restriction is essential.

### 2. Numerical fit proof transfer

Reference proof own upper 373424 cycles for advanceFit, 33 for beginFit, subject to valid bounded sealed trace and prior reviewed numerical/library contracts. Compared beginFit, advanceFit and append and all directly reachable calls: exact control-flow bijection, widths, opcodes, matching all other instruction bytes and corresponding complete 16-bit SRAM field-address relocations. All four boards map 2290 instructions; each has the same 130 LDS, 57 STS, 131 CALL, 6 SUBI, 18 JMP, 4 LDI relocated operands. The prepared PressureMeasurement.h is identical (SHA-256 1b6d8e7535f7eeeff2d2d0858d6f40aada4e3141097e7be62f1531cf33a7dcf9). Thus the prior numerical-only bound carries; do not infer a new enclosing service or stack proof.

### 3. ADC service

P=4096 CPU cycles per Timer0 COMPB equality, flag visibility allowance 64, warm ADC bound 14*128=1792 CPU cycles. Minimum linked prefix from COMPB entry to ADCSRA read is 138/144/144/148 cycles (RF1000/RF2000/RF2000v2/X44). Shortest path conservatively ignores callee time. Ordinary successful ADC restarts take place before ISR end; the ordinary end bound omits the ADC publication event but includes every other simultaneously possible event (canonical phased heater-frame/key-scan exclusion). Treat a just-published batch's first conversion separately.

Under the stationary admission and event-spacing premises, the first calculation charges two Timer1 jobs in the COMPB waiting window, 5 cycles of fit-mask delay and the max already-admitted lower-priority ISR. It gives the following conservative envelopes. The independent alternative admission induction below also fits inside these envelopes; hence the numbers need not rely on a 5-cycle interruption of the entire non-fit foreground.

| Board | T1 response | COMPB wait | COMPB response from flag | Ordinary restart to next check >= | Any restart to second check >= |
|---|---:|---:|---:|---:|---:|
| RF1000 | 2106 | 1616 | 2972 | 1828 | 5294 |
| RF2000 | 2357 | 1620 | 3227 | 1814 | 5045 |
| RF2000v2 | 2357 | 1620 | 3227 | 1814 | 5045 |
| RF2000-X44 | 2206 | 1611 | 3067 | 1825 | 5209 |

All compare returns fit within 4032 cycles from flag visibility. Ordinary conversion is ready by next check; a publication can cost at most one extra compare. **32 samples require at most 33 compare intervals instead of 64**, in this conditional uninterrupted stationary epoch. Same-channel publication gap bound = 33*P*channels + latest COMPB completion relative to equality. Maximum batch-start age bound charges one further batch. Heater reservation must observe a fresh publication and consume a sufficiently young sample; diagnostic temperature read success alone is not proof of a new positive heater grant. Timer3 continuity, no rail faults, fresh/reserved/matching state and wrap semantics must remain valid.

| Board | Same-channel gap (cycles) | Prior reservation lateness budget (cycles) | Reserve-to-consume allowance (cycles) |
|---|---:|---:|---:|
| RF1000 | 273372 | 1328163 | 1191204 |
| RF2000 | 543963 | 1057572 | 920613 |
| RF2000v2 | 543963 | 1057572 | 920613 |
| RF2000-X44 | 408635 | 1192900 | 1055941 |

Temperature tick=391*P=1601536 cycles. The sufficient prior reservation lateness budget subtracts publication gap and one cycle from this tick. Consumption allowance subtracts conservative batch-start age and 256-cycle timer quantization from 100 ms. Neither is by itself a proof of actual inter-reservation progress: tick coalescence, intervening foreground, first reservation and inter-channel service require separate closure.

### 4. Alternative admission contract and remaining blocker

Let B bound each outside-ISR delay until highest-priority pending vector admission, including masks, mandatory resumed instruction after RETI, recognition and consecutive masked sections. Treat healthy T1 and COMPB as nonnested. Let C1=730+15, Cb be phase-restricted COMPB body+15, L=max lower ISR body+15. If R1=B+max(Cb,L)+C1 satisfies R1+128+1<3001 and R1+B+1<3001, a pending COMPB can be admitted after one T1 returns before its next release. Charge B separately for both admissions, giving Wb=L+2*B+C1 and Rb=Wb+Cb. Check Rb<4032 and ordinary ADC restart-to-next-check >1792; any restart-to-second-check >1792. This is a sufficient steady-epoch priority induction, not an unconditional claim about arbitrary masking. With B=320 cycles (20 us) on all four boards, checks pass, and Rb/Wb are no larger than the previous conservative envelopes. Max sufficient B for this particular one-T1 model =392/323/323/391 cycles. No claim that these are necessary limits.

**Actual foreground B is not proved <=320.** The same-image canonical A73 conditional whole-foreground response bound is 778/983/983/826 cycles. RF2000v2 largest relevant masked scopes include HAL::HeaterSample::read, HAL::setHeaterDuty and tryThermalWatchdogFeed. These are not fit-only operations and cannot be dropped. A long-mask exception-frequency proof or tighter source/linked healthy-phase bound may be needed. No evidence yet of a deadline violation; this is a conservative proof gap, not an identified firmware bug. Do not prescribe timing changes merely on this basis.

### 5. Fit elapsed-time composition

Fixed-point bound includes 373424 own cycles, T1 min period 3001 with carry, phased COMPB base plus event demand, Timer0 OVF carry, full line-rate RX demand (640 clocks/byte at 250000 baud 8N1), and up to 64 TX IRQs from existing work; no additional TX publisher in fit. Inbound-silent comparison requires no RX carry. Fit-only masks and the exact stationary ISR admission premises apply. Valid event spacing and canonical nonnested/phase restrictions are required.

| Board | Fit elapsed upper, full RX (cycles) | No RX/carry (cycles) | Conditional lateness budget minus full-RX fit (cycles) |
|---|---:|---:|---:|
| RF1000 | 817429 | 624979 | 510734 |
| RF2000 | 827897 | 631509 | 229675 |
| RF2000v2 | 827897 | 631509 | 229675 |
| RF2000-X44 | 826368 | 629629 | 366532 |

RF2000/v2: 51.7435625 ms fit vs 66.09825 ms conditional lateness budget => 14.3546875 ms remaining for the rest of the relevant path; not yet a qualified slack. Full wire demand is not loss-free UART; 127 usable RX ring bytes fill in 5.08 ms at continuous line rate without drain. Need actual host credit/burst/admission contract or bounded in-fit processing, not a saturation-based loss-free conclusion.

Same-image generic A73 conditional stack-free diagnostics 664/794/676/795 bytes, not a context-specific scan-stack proof. No stack margin or release result is certified here. Continue with transition and healthy-foreground mask/exception-frequency proof, then outer thermal-service and host admission composition on a current exact green image.
