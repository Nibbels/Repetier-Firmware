# Task0032 — isolated linked AVR G1 preparation

PASS, all four boards, 200 decoded G1 dispatches, including eight zero-step commands. Exact executable source: qualified merge d15be417; diagnostic eeef8e35. [Run 2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47660786250), [original full artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47660786250/artifacts/15991684894). The retained compressed JSON contains selected columns of all 200 cases, including exact Binary V2 bytes, independent deltas/remainder, occupancy, linked cycle counts, stack and profile. See manifest for verified identities and raw artifact digests.

## Scope and acceptance
Actual linked Commands::executeGCode, fed already-decoded commands in a stationary empty-queue fixture with initialized calibration. No parser, ACK, ISR, physical movement, queue consumption or full-run refill. Checks exact independent XY/E quantization, E residual, queue publication and pointer movement, preservation of earlier slots except permitted tail update, zero pending E and no output/pulses. Covers occupancy 0–23. The two sequences are synthetic 8/6/2 step targets and 0.625/0.375/0.125 step-unit increments. Each command is 26 bytes. The mean is not a WCET or a sustained transport measurement.

## Cycle totals

| board | sequence | dispatches | bytes | dispatch cycles | CPU-equivalent B/s |
|---|---|---:|---:|---:|---:|
| RF1000 | 8-step | 24 | 624 | 820024 | 12175 |
| RF1000 | substep | 26 | 676 | 769443 | 14057 |
| RF2000 | 8-step | 24 | 624 | 823864 | 12119 |
| RF2000 | substep | 26 | 676 | 773601 | 13981 |
| RF2000v2 | 8-step | 24 | 624 | 816642 | 12226 |
| RF2000v2 | substep | 26 | 676 | 771133 | 14026 |
| RF2000-X44 | 8-step | 24 | 624 | 817744 | 12209 |
| RF2000-X44 | substep | 26 | 676 | 766973 | 14102 |

CPU-equivalent rate = 16 MHz * bytes / measured dispatch cycles, assuming no other CPU work. Not an achieved wire rate or universal bound. At 20 kB/s, 26 bytes provide 20800 total cycles. RF2000 dense occupancy >=3 averages 35325 cycles: checked move 11664, lookahead 8875, other preparation 10562, outer dispatch 4224 (rounded). At low occupancy lookahead is 204 cycles. Substep RF2000 mean 29754; the two zero-step commands average 12882. No change to production code.

## Next acceptance
Use a physically feasible repeated short-target sequence with actual parser, UART pacing/ACK, queue refill, motion and E output plus required service load. Record executed geometry, nominal and measured step rate, per-command cycle demand, queue reserve and occupancy, exact E residual/output and all service deadlines. Establish achievable refill throughput and compare candidates under identical semantics before choosing an optimization. Do not select motion grouping/speed limits from this isolated diagnostic. Preserve the existing full functional/safety CI.

The independent preparation diagnostic avoids conflicts with the active production integrator. Initial diagnostic failed solely at ambiguous symbol lookup; corrected exact function selection and reran successfully. Neither this workflow nor the measurement fixture is intended for integration into production workflows.
