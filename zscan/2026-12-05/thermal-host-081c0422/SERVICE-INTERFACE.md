# Z-scan / Task0032: thermal-service interval interface, #1953

Exact production acbca7e8a2a9438274995afefa1d8274ec37ad54, Repetier subtree 7512d86748562234ac07e8eb643c5f322fee8bad. Last checked main unchanged. No production modification; Task0032 remains sole production writer.

## Source and completed evidence

- [Stationary and re-entry](REENTRY.md): exact-image bound before first DMS start, conditional on successful clean final validation and no new motion, already-positive clearance and valid heater/ADC state. Numerical fit relocation equivalence and own-work bound 282624 clocks. Four #1953 images qualified.
- [Generic report line](M360-CHECKPOINT.md): 53 bytes,32994 own nonpoll clocks per full line, conservative residual 168574 clocks (RF2000/v2). All current IRQ and TX polling charges in that existing conditional ledger retained. The narrower [field-domain certificate](M360-LINE-BOUND.md) is not needed here.
- [Receive preview](PREVIEW-BOUND.md): exact #1953 linked nonterminal own-work bound 142246 clocks per invocation with retained partial prefix, 106744 without. Independently reproduced report [47562680898](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47562680898), raw SHA matches local.

## Service partition requirement

Reviewed Commands.cpp at exact production: commandLoop checks transport, calls readFromSerial and serviceEmergencyInput, checks transport again, may execute a normal command (host scan pending/dispatchDeferred can bypass execution), then checkForPeriodicalActions. That periodic function checks transport, calls serviceEmergencyInput again, services keepalive and compensation before serviceTemperatureTick, and services sensor/UI/features/scan after it. ScanProbe::finishFit calls one advanceFit slice and returns its progress. A new RX byte can change the snapshot between the two preview calls, so same-head suppression is not a sufficient bound on the pair. Fit and both previews can occur in an interval before the next pending thermal tick is taken. Actual parse, caller, all grants and other work are not yet bounded here.

For illustration retain the RF2000/v2 generic line ledger in full (including one report line, one receive visit, initial TX, assumed 64 other TX bytes and all same fixed deadline-window IRQ charges), subtract one or two independently bounded previews, or omit the already-charged full fit only in an interval that demonstrably cannot contain it:

| Interval content | Remaining allowed own/non-IRQ wait clocks | ms at 16MHz |
|---|---:|---:|
| One fit, no preview | 168574 | 10.535875 |
| One fit, one preview | 26328 | 1.645500 |
| One fit, two previews | -115918 | -7.244875 |
| No fit, two previews | 166706 | 10.419125 |

These are sufficient requirements, **not measured margins or evidence of an actual deadline miss**. Removing fit cost from a candidate interval is algebra, not a proof that a new checkpoint isolates it. Cannot infer a bound on the actual tick-to-grant delay from this table; no reset of the thermal deadline at a foreground check. Each candidate must account for arbitrary release phase, both skipped and executed tick checks, the remaining tail of any in-progress thermal service, pre-reservation work and all per-heater grants. Never count an expired grant as renewable.

## Production-owner handoff

The proof-friendly candidate is complete-line thermal-only service within M360 at the report owner, plus a separately justified outer service boundary that prevents one full fit remainder and two full preview calls from accumulating in the same reservation window. Consider an explicit pending-tick check at the bounded scan-slice boundary or between receive/preview and normal command dispatch. Which site is safe and necessary depends on call ownership, actual order of emergency checks, abort/terminal fences, reentrancy, new binary and resources. No silent change to emergency priority, no generic serial-writer callback, no additional queue/menu/scan dispatch, no deadline or protection changes. This note does not authorize or implement a production patch.

Task0032 already owns general ordinary parser/admission, UART and global joint foreground qualification (Task0032.md B/transport and final acceptance). Reuse the Z-scan bounds rather than redo them. Needed shared evidence: exact bound for readFrame, parseAscii/parseBinary (including numeric conversion), receive/admission and actual thermal work, complete service-gap composition including UI/features/other TX, terminal/recovery and linked stack. For any proposed change rerun actual exact ELF and canonical/native/supplemental gates and combined scan/TX/RX/thermal tests. Only close Z-scan-specific composition when the corresponding actual implementation and premises are qualified. Physical sensor behavior and final motion liveness remain separate. releaseProof=false.
