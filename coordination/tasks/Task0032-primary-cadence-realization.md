# Physical primary edge cadence realization

## Current checkpoint — 2026-12-11

1. **Goal / remaining question:** bind nominal slot periods to actual physical primary edge spacing, next for the declared heterogeneous64/128/256-step chain. No production compare-chronology change is part of this proof.
2. **Qualified existing scope:** exact Main `1418a5f907adb07aa5b5a83716f653d4d9579b04`, Canonical #2778, already supplies317 hosted fixed-profile timing records. The actual retained archive and all four dense nested Advance rows were inspected; exact pins and finite measured values are below. Existing no-shortening assertions remain intact.
3. **Since that baseline:** this update corrects the stale pending sentence using those original reports; it executes no firmware or new measurement. The separate Main6745 timer-consumer repair remains in qualification. [Prepared heterogeneous tools at ead7f571](https://github.com/Nibbels/Repetier-Firmware/blob/ead7f5711f9923610057de86862d9048a3663508/coordination/tasks/Task0032-heterogeneous-cadence.md) are saved separately and are not a linked heterogeneous acceptance.
4. **Next:** complete the shared logical-slot/Timer1 consumer, then qualify all448 independently declared slots and447 target X gaps with real F commands, cruise reuse and unequal admitted transitions. Preserve E/CMP, arrival/deadline, thermal/stack, sustained20k, minimum-group, hardware and release obligations. FLASH FORBIDDEN.

## Original measurement question

The nominal integer arm periods are not the achieved physical rate.
Current Timer1 anchors the next full period after the old primary edge,
without repaying the next vector's prefix. This is safe against early
edges but may be unnecessarily slow. Quantify before considering a
different compare chronology. The existing serial and nested X/E
fixtures already observe each linked X rise; retain those timestamps
and compare each destination slot's armed period with the actual
consecutive edge gap. In this fixed X-primary scope the prior anchor
follows the prior rise and the next compare cannot precede its full
period, so assert no shortening. Report aggregate actual and requested
cycles, min/max excess and mean rate separately for all gaps and for
nominal maximum-period gaps. Exclude initial activation and all final E
settlement/idle. No observed gap becomes a future arrival bound.

Prior #1754 dense nested Advance test (3x192, 5000 primary slots/s,
419430 Q23, deferSregRestore=false): independently calculated sum of
all 576 arm periods 2641706 clocks. Reported complete-chain elapsed
3152593/3144011/3119440/3151505 clocks (RF1000/RF2000/RF2000v2/X44).
Ratio of nominal sum to whole-chain elapsed 83.79/84.02/84.69/83.82%;
not physical plateau speed or isolated prefix cost because these
elapsed times include initial activation, retries and final E tail.
The new diagnostic separates the relevant physical edge intervals.

Preserve no-early-edge, compare-tail, long-wait, CMP, direct/guarded,
stop, heater and E service contracts. No repayment, production change,
new speed tolerance, rate/group selection or release proof in this
commit. Hosted fixed-profile measurements are now available as recorded below. FLASH FORBIDDEN.

## Existing hosted evidence and remaining cadence question

The former sentence “Hosted exact-image measurements pending” is historical. Exact Main `1418a5f907adb07aa5b5a83716f653d4d9579b04`, Canonical #2778/run48722765330, already includes `observedPrimaryEdgeTiming` in `task0032/linked-advance-debt.json` and its joint-window consumer. The actual retained canonical artifact is16491769990/SHA256 `7062e44a75d2e559903bd7b0f49e23c79053014b9ab4d2a6e7fbaf7d1dac59e4`; the linked report SHA256 is `750b5a69468f3713173bf52efd1fdbb93066d85e32b0365dc346dd92914f85c6`. It contains79 fixed-scope physical timing records for each of RF1000/RF2000/v2 and80 for X44. These are existing hosted observations, not a new capture or a heterogeneous-profile certificate.

For the directly identified nested Advance reference `boards/<board>/nestedChainCases/1`: three192-slot segments, maximum5000/s, ratioUnits419430, Advance true, deferSregRestore false. Initial activation and final E cooldown are excluded from the edge-gap metric. There are575 consecutive gaps, of which254 use the nominal maximum-period3200 ticks; those254 requested gaps total812800 ticks on each board.

| Board | Actual ticks over254 maximum-period gaps | Mean physical steps/s | Minimum / maximum extra ticks per gap |
|---|---:|---:|---:|
| RF1000 | 1021915 | 3976.85 | 673 /1212 |
| RF2000 | 1025762 | 3961.93 | 673 /1274 |
| RF2000v2 | 1005050 | 4043.58 | 673 /959 |
| RF2000-X44 | 1021915 | 3976.85 | 673 /1212 |

All selected gap assertions preserve no shortening. Mean physical shortfall in these nominal-maximum intervals is19.128–20.761%; this is a finite observed result with its stated E/IRQ workload, not an accepted new speed tolerance, arbitrary-path limit or future arrival bound. The earlier whole-chain totals remain historical and must not be treated as isolated plateau measurements. Private extraction summary `d039bc8c6e7a867510c4e6342cca23ddf47e6b8711db9fde72ea81f297100ed3` records exact case pointers and inputs; no firmware was rerun.

The next unresolved composition is heterogeneous multi-step cadence: bind each declared logical slot independently through ramp/cruise/braking energy, actual period use, Timer1 commit and physical X edge, including cruise reuse without a fresh period store and an unequal permitted transition. Existing fixed-profile oracles and physical-edge observations remain reusable within their present assumptions. The current36 one-step timer proof does not silently extend those assumptions. Feed changes must arrive as real protocol F fields rather than fixture SRAM edits. Preserve separate positive-CMP/pending/wrap, E, joint-service, sustained20k, minimum-group and release obligations. No new lookahead or period repayment is authorized by this documentary correction.
