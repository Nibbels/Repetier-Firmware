# Branch retirement — 2026-12-06

Scope: branch cleanup only, no production changes and no release qualification. All exact heads below are retained as additional parents of this archive commit; do not merge their trees into production. Verify unchanged refs before deletion. Keep archive/ci-evidence and ai-firmware-review.

| Branch | Exact head | Disposition |
|---|---|---|
| review/pid-autotune-eeprom-probe-20261205 | `c151236309f35fcb2a613191937216f3786269f3` | DELETE-READY, #144 already integrated |
| research/jerk-floor-audit-20261205 | `6dd5701c2840cf874b01bc2961c95fc5a341b2e1` | DELETE-READY, completed baseline defect diagnostic; replacement remains active |
| diagnostic/task0032-panel-jog-joint-window-20261206 | `90ea391589e1be11bc478d626e9a0063411417ef` | DELETE-READY, exact candidate ancestry already transferred into active #138 |

## PID
PR [#144](https://github.com/Nibbels/Repetier-Firmware/pull/144) merged as 157251bf1d01988f58a43f5f9a2b301d6e75ff38, exact post-merge [Canonical #1984](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47575478298), [Native #420](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47575478241) and [Supplemental #940](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47575478277) all success. Regression blob c3831bb4da296c0edf690d82723b1812cd3f3d0a identical at probe archive head, PR merged head 70826d75 and merge commit. Exact original [report](pid-menu/README.md) and [370-case log](pid-menu/replay.log) copied as original Git blobs; original complete history retained. No hardware acceptance.

## Jerk floor
Completed independent original baseline defect witness [run #2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47575449484/job/145847596892) green, no uploaded artifacts. Exact [replay source](jerk-floor/replay.py) and [full returned job log](jerk-floor/source-witness.log). Active replacement branch research/jerk-energy-20261205 at 154a80e434e675b5c426266750a89d8f0075f725 explicitly cites this baseline in its [report](https://github.com/Nibbels/Repetier-Firmware/blob/154a80e434e675b5c426266750a89d8f0075f725/coordination/audits/jerk-floor-20261205/REPORT.md). Keep the replacement branch and all outstanding integrated motion proof obligations; no floor workflow in production.

## Joint window
Exact diagnostic head 90ea391589e1be11bc478d626e9a0063411417ef is an ancestor of active #138 head 58fa0efd2c215d625dc9e3f53e3a616926abf51d (GitHub compare: 0 ahead, 2 behind). [Task0032 accepted handover](https://github.com/Nibbels/Repetier-Firmware/pull/138#issuecomment-7448239876); [archived #1997 proof](https://github.com/Nibbels/Repetier-Firmware/blob/7739fadbcb5c84315e710c0ead96a066d43e15fc/task0032/2026-12-06/panel-jog-joint-window/README.md). Stage [run 47586305759](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47586305759) succeeded, no uploaded artifact. Earlier reconciliation artifact 15959859972 ([run 47585817324](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47585817324)) SHA256 8e44143c0b3f01884eee93e18b0859489a75356f5b8ccce86c3cc9d00aa94ef3 is still on GitHub Actions; this retirement does not claim that ZIP has been copied. Candidate source/preimages remain in Git and its exact staged history is pinned in this archive. Keep live #138 and its active CI/qualification; no deletion of the active diagnostic runner or latch/RX candidate refs at this point.

No other open PR changes. No branch deleted by this archive operation.
