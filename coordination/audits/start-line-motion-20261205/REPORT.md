# M3912 — first model move functional evidence (2026-12-05)

## Current continuation (2026-12-06)

- Extended M3912 goal: qualify central Play, normal pause/park/return, retained prime queue, E ledger, serial ACK/FIFO and all exact-image gates.
- Last complete original proof: `536c4cbf` / `90008d9a`, [Canonical 47571348088](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47571348088). Extended functional tests, four AVR builds, native/pair and supplemental passed at `c93a21cb` / `7fe9ed0b9e467c2c58c0e18666dc75a1918f9fc2`; A73 and IRQ ledger now pass. [Canonical #1992 / artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47578788814/artifacts/15957844299), SHA256 `9d529538cf229e606b6f5ee4e04e993c4ea867d6adbafbe5b57fabe48907a64d`.
- #1992 failed in RF2000v2 reset_replay.py:128 at the fixed initial OCR/enable-counter equality assertion. Both full reset case executions completed and previous wake/pulse/cooldown assertions held until that exact check. The original seed OCR237/phase32 from base `157251bf` produced enable at 47906 with counter 237, first wake 48058 without a pulse, four pulses from 48732 and 15 signed publications / 11 pending. [Base artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47575478298/artifacts/15957100340). Do not infer the failed run's actual enable counter from the bare assertion.
- Sync with merged #141 at `0afc391aa42777429463150e60e5a7ded05bd1a3` (merge parent `e416d76b34ddd32659bed2729b4f5bb69c1cc723`), preserving its temperature fixture. Test-only reset replay change: disposable probe reads actual initial arm sample, reruns independent fixtures at both old OCR distances 0/1 and both old-match modes, requires exact equality at enable for one of them, validates unchanged OCR, complete initial cooldown, exact compare due, signed E publications and pulse minimum. Move this small check before the expensive debt matrix. The historical fixed OCR input is retained as the alignment probe, not asserted to be the same timing on a different binary. No production timer or guard change.
- Next: verify current PR CI on exact new merge, then hand over to sole integration owner Task0032. Keep draft until gates pass. Parallel #138 also modifies shared test and PWM audit files; resolve via serialized integration, preserve #141 thermal coverage. No hardware run/release permission.

## Historical original two-path qualification

Status: both commissioned cases PASS on the exact production tree below; no firmware correction justified. Integration owner: Task0032. No hardware run or release authorization. PR [#143](https://github.com/Nibbels/Repetier-Firmware/pull/143).

## Qualified inputs and provenance

- Base `acbca7e8a2a9438274995afefa1d8274ec37ad54`.
- Test HEAD `536c4cbf412cf5cd978320c94d6ba45981e33eaa`, GitHub test merge `90008d9ad5933ab5cc3bf82a0ec68e897ca03c38` (confirmed by downloaded summary.json).
- Identical Repetier subtree `7512d86748562234ac07e8eb643c5f322fee8bad`.
- [Canonical run 47571348088](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47571348088), [Native 47571348121](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47571348121), [Supplemental 47571348083](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47571348083): all SUCCESS.
- [Candidate artifact 15954614852](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47571348088/artifacts/15954614852), SHA256 `cbc5c274edcbd3c4023156d9f4e08a57dd0a91ce4b4cbf5d6ce7708c34fa5a43`.
- [Target Canonical #1953 / artifact 15947925526](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47553268142/artifacts/15947925526), SHA256 `154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0`.
- Both archive SHA256 values independently recomputed; both summaries show no failures.

## Reproduction and independent ledger

Run the repository's existing canonical host discovery (tests/start-line-motion.py invokes the shared source extraction with a private overlay and runs both complete and Play scenarios). Actual tool selection, StartLine, Printer queue functions, planner, StepExecutor, ZMotion and ExtrusionOutput/Timer0 compare. The fixture declares homed references, calibrated motors and temperature, neutral DMS/ECMP, ideal compare delivery, and samples the actual STEP/DIR output. No injected saved E remainder or forced debt settlement between M3912 and first G1. The prehistory produces +4 physical E and +0.375 fractional step using the real planner before rebasing logical E to 10 mm.

T1 offset (+34,-1) mm, XY 160 steps/mm, E 280 steps/mm, Advance L=100. Nominal start line (15,24) mm, length 106 mm; Y rises 5 mm. Normal completion includes final 2.5 mm spacing; Play stops after 80/400 extrusion segments. Same model G1 fields X80 Y60 E11.0078125 F1200. Tool selection changes Direct XY by (-5440,+160) steps; after the T0 homing clearance the remaining physical offset is (0,+160) steps.

Expected model E: (11.0078125-10)*280 + 0.375 = 282.5625 => 283 base steps with remainder -0.4375. No pressure/ECMP extras. At a stopped queue boundary the pressure lead is zero; physical E + signed pending debt conserves the base total. After the model's real AllOutputs drain, net E since M3912 exit minus the signed incoming prime debt must equal 283.

| Measure (steps) | Complete | Play |
|---|---:|---:|
| Nominal prime-end XY | 19360,5040 | 5792,4000 |
| Physical prime-end XY | 19360,5200 | 5792,4160 |
| Model XY expected / actual | -6560,+4560 / -6560,+4560 | +7008,+5600 / +7008,+5600 |
| Final motor XY expected / actual | 12800,9760 / 12800,9760 | 12800,9760 / 12800,9760 |
| Prime base expected | 2968 | 594 |
| Prime delivered at boundary | 2968 | 601 |
| Signed prime debt | 0 | -7 |
| Model forward / reverse incl. drain | 293 / 10 | 292 / 16 |
| Model raw physical net | 283 | 276 |
| Model net corrected for prime debt | 283 | 283 |
| Prime + model, settled | 3251 | 877 |
| T0 E pulses | 0 | 0 |
| Peak lead during prime / model | 45 / 11 | 45 / 10 |

The final one-step reverse debt is retained at the QueueAndZ boundary in both cases and emitted by the actual drain owner. Assertions include exact signed XY, rise/fall counts, E conservation, T0 exclusion, active positive Advance gain/lead, no fault, and settled remainder.

## Raw canonical log (verbatim)

```text
M3912 COMPLETE: prime moves=402 start motor XY=19360,5200 prime E expected=2968 delivered=2968 debt=0 peakLead=45
first G1 XY expected=-6560,4560 actual=-6560,4560 final motor XY=12800,9760; E base expected=283 actual=283 forward=293 reverse=10 primeDebt=0 beforeDrain=284 debtBeforeDrain=-1 netAfterDrain=283 peakLead=11 gain=281 T0=0 timer1=38341 timer0=8582 PASS
M3912 PLAY: prime moves=81 start motor XY=5792,4160 prime E expected=594 delivered=601 debt=-7 peakLead=45
first G1 XY expected=7008,5600 actual=7008,5600 final motor XY=12800,9760; E base expected=283 actual=283 forward=292 reverse=16 primeDebt=-7 beforeDrain=277 debtBeforeDrain=-1 netAfterDrain=276 peakLead=10 gain=263 T0=0 timer1=24820 timer0=2370 PASS
```

Source: host/start-line-motion.txt, SHA256 `a392a2279762cabeb918a06e8443030617da3261d0ad073089b77d27617e235b`.

## Resource and exact image comparison

Independent comparison of the two downloaded summaries and their image SHA256 fields. All four ELFs and all 16 image members (EEP, HEX, with-bootloader BIN and HEX) match, not only their sizes.

| Board | Flash before / after | Global SRAM before / after | ELF SHA256 |
|---|---:|---:|---|
| RF1000 | 246282 / 246282 | 5462 / 5462 | b35aa687c6c232d896545a683b67c2c7d968d5045bfc40d1d741f3978a748503 |
| RF2000 | 253266 / 253266 | 5432 / 5432 | 51267a201712fb95970d05a948aa7a45647913c1ee2f2b6b12c1c2e5f5103db6 |
| RF2000v2 | 253268 / 253268 | 5550 / 5550 | fda9e8624d86306eba7d56733e14ef2625ed710426168b0b08c9fe24f5c1458d |
| RF2000-X44 | 248908 / 248908 | 5445 / 5445 | fef47a37985a21c4fa382f8d43c7c21617e5c5a171663c690eea23b8cc383346 |

## Coordination and limitations

Only task-private test files and this evidence record; no shared fixture or firmware edits. The initial incomplete fixture failed compilation (missing directStopping) in run 47570854449; corrected using the production predicate in the qualified HEAD. The panel-jog PR #138 changes the shared test fixture and Play input signature; the follow-up private overlay supports the new return-value key interface and included fixture fragments, with new CI required. PR #141 also edits the shared lifecycle fixture. Recheck the exact combined tree after those changes integrate; the archived log is evidence for the pinned original production tree, not a claim for a later candidate. No AVR wall-time, interrupt latency, mechanical, thermal or general print-release proof is inferred from this host replay.
