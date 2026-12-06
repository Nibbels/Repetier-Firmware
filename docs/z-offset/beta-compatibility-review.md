# Beta scan: existing-test compatibility handoff

## Scope and source identity

All six deliverable changes below are based on `d2b7a81f71cf44fb712005d7d3a83fa607d8b403`, not on the older `7c4f5c6064f1130f30f4ba297d42db8ba93c0558` live target. The earlier live target supplied a read-only inventory of all 119 existing test files; affected files were then reloaded and compared with d2b before editing. The d2b tests directory contains 138 entries. Newly fetched supporting source files are unchanged d2b dependencies, not additional deliverable modifications.

The seven previously released full-caller fixtures remain outside this handoff. Root owns their integration and the later addition of traverse cases to the default HBS runner.

## Six files ready for integration

| File | Change |
| --- | --- |
| `Repetier/CompactEvent.h` | Extend `isScanReason` through `scanFaultCode(ScanAbort::Drift)` (wire code 31). This is the one explicitly authorized production edit. Previously the encoder could store Drift but the decoder excluded it. |
| `tests/pause-sense-offset.cpp` | Match the optional eighth queue-preparation argument; capture its default-zero/500 value; exercise the actual queued/direct Printer ingress and all four scan-extrusion guards before and after waits. |
| `tests/pause-sense-offset.py` | Compile the actual scan-pressure protection helpers and actual Printer ingress functions in the existing replay; extract `FEEDRATE_DIRECTCONFIG` directly from Printer.h; include the new admission scenario. No source-extractor safety assertion was relaxed. |
| `tests/task0034-error-consolidation.py` | Check exact Drift display text, while preserving all previous cases and text expectations. |
| `tests/task0034-event-log.py` | Include the twentieth scan wire code; statically assert enum22/wire31; exhaustively check all 256 candidate bytes; retain catalogue round trips, ordering and torn-write checks. |
| `tests/task0034-event-log-integrated.py` | Persist a real ZOS Drift record, assert committed bytes/context, ordered readback and exact display, then decode it after simulated reboot. |

No workflow or canonical runner change is required: `tools/task0003-baseline.py` discovers `tests/*.py` automatically. No duplicated nested invocation of the new pressure/probe/motion tests was added.

## Integration findings resolved by owners

1. The new XY acceleration limiter originally compared signed `PrintLine::delta` with an unsigned primary-step value; the existing Pause fixture exposed the warning/error that the new isolated unsigned mock hid. The motion owner corrected both production comparison and mock type, rejected malformed negative deltas, and added corresponding cases. Its focused policy gate reports 4,531 passing cases (4,400 accepted, including 900 default-zero cases; 131 refused without mutation).
2. Root found and restored four older scan-extrusion admission guards and setOrigin diagnostics that a Printer.cpp change based on 7c had omitted. The final Pause replay below ran on the corrected shared Printer.cpp. The new scenario compiles its actual function bodies and checks 16 combinations: HBS/ZOS × queued/direct × positive/negative E × scan already active/becoming active during wait. None may modify the E target or prepare a move. Normal queued E remains allowed; XY with cap500 forwards that cap; cap500 combined with Z/E is refused. This checks the restored guards directly rather than relying on a mock of the public Printer method.

## Final diagnostic results

All commands ran from `/workspace/scratch/d2a8ead8d188/zscan`.

| Command | Result |
| --- | --- |
| `python3 tests/pause-sense-offset.py` | PASS after root's Printer.cpp restoration, including the new 16-case actual ingress scenario, normal E/default policy, scan-only XY cap, existing full lifecycle and safety replay, 229,385 lookahead checks, 16,777,216 root equivalences and existing step-domain/cadence cases. |
| `python3 tests/task0034-typed-axis-move.py` | PASS after restoration: 516,096 host cases and 32,256 typed comparisons. |
| `python3 tests/task0034-event-log.py` | PASS: 40 appends, 7,424 torn-byte cuts, wrap/ownership/read ordering, bounded output and scan/thermal arbitration, now including Drift31. |
| `python3 tests/task0034-event-log-integrated.py` | PASS for two- and three-heater variants, including byte-at-a-time persistence, readback and reboot decode of Drift31. |
| `python3 tests/task0034-error-consolidation.py` | PASS: 23 exact scan displays and 32 homing admission/axis cases. |
| `python3 tests/task0034-g28.py` | PASS: 28/30 cases in the two configurations. |
| `python3 tests/thermal-emergency-unwind.py` | PASS: 28 fault injections plus healthy dwell and scan-abort behavior. |
| `python3 tests/sram-event-reason.py` | PASS: 512 native/reordered wire-ID cases. |
| `python3 tests/ui-workflows.py` | PASS: four ASan/UBSan builds (model1/16 columns, model2/20, model3/20, model2X44). Read-only Ui.h/UiMenu.h copies were first restored exactly from d2b. |

The ADC/full-caller reports contain their own diagnostics. These host replays are targeted compatibility and safety evidence; they do not replace AVR linking, complete CI, hardware motion/force measurement, or qualification of actual mechanical accuracy.

## Frozen SHA-256 values

```text
485ace94243a30d33de434fce385be6cee7b1551b97cbacef1bc97c325bf540b  Repetier/CompactEvent.h
ce31dbe23f7b5f89b0d422f4e182939d11e0c10f4198b1460133a1f5150ea695  tests/pause-sense-offset.cpp
a0a673aad184db701c4bf2d512dfc23ae4b1a5107a09705c1d623c574e89d0e0  tests/pause-sense-offset.py
3066f66b8733952d41a2e564eec0244eb7d904877c9a7bdae7a4caa15b7b28f5  tests/task0034-error-consolidation.py
eb975f9028e01264179b37f5bb6648c691e38c2fbf225d2b4e679e5fccd647b5  tests/task0034-event-log.py
427ff04bcb38933842188407c4d28c01d772ca91fc6a27a101e10a7d1a897341  tests/task0034-event-log-integrated.py
```

No GitHub writes, hardware execution, or CI workflow changes were performed by this worker.
