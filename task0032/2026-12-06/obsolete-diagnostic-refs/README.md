# Task0032 — obsolete diagnostic refs: source/history retention (2026-12-06)

This archive-only history anchor retains the exact five branch tips below as additional Git parents of the archive commit. The resulting tree is the existing archive tree plus this ledger only; **no firmware, test, workflow or task checkpoint is integrated into the archive tree or main**. This is a history-retention operation, not a production merge or new qualification.

Inspected integration `1fff23daa204c7f83327a56174c92269fdbd552a` (PR #143 merged; actual push #2037/#473/#993 green). The original branch refs were unchanged, had no open PR depending on them and the last rx diagnostic workflows were completed at inspection. No refs are deleted by this operation.

| Obsolete ref | Exact tip retained | Main-only disposition |
|---|---|---|
| `diagnostic/task0032-host-messages-next-20261206` | [`69eda4e87adb205e69aa5554d999c368ca40fae7`](https://github.com/Nibbels/Repetier-Firmware/commit/69eda4e87adb205e69aa5554d999c368ca40fae7) | One historical staging merge. All 7 production/shared-doc blobs exactly match current main; only the old Task0032 checkpoint differs. |
| `diagnostic/task0032-start-line-next-20261206` | [`4e081d75d4824c4eec9f3c8c4fda13eceea6ae26`](https://github.com/Nibbels/Repetier-Firmware/commit/4e081d75d4824c4eec9f3c8c4fda13eceea6ae26) | One obsolete Task0032 checkpoint, preserved in full; #142/#143 integrated and qualified. |
| `diagnostic/task0032-panel-jog-latch-20261205` | [`5c24bfbb2240a7f35b3a9a88180a2e8957ad00e6`](https://github.com/Nibbels/Repetier-Firmware/commit/5c24bfbb2240a7f35b3a9a88180a2e8957ad00e6) | Two diagnostic commits, old panel-jog timing observer and scan handover; do not merge back into current core. |
| `diagnostic/task0032-panel-jog-rx-20261205` | [`6bb43d80362dc7d69e88c873e12a1fe0431872e5`](https://github.com/Nibbels/Repetier-Firmware/commit/6bb43d80362dc7d69e88c873e12a1fe0431872e5) | Thirteen temporary workflow revisions including later unrelated preflight/migration diagnostics; no production delta; preserve full workflow history. |
| `diagnostic/task0032-panel-jog-rx-candidate-20261205` | [`2dc0edad17fb49fb5fbc48461457b634fde05ddc`](https://github.com/Nibbels/Repetier-Firmware/commit/2dc0edad17fb49fb5fbc48461457b634fde05ddc) | Two earlier test-fixture commits. The actual merged panel-jog proofs supersede their operational use; retain historical source without overwriting newer fixtures. |

## Evidence already retained and disposition

- [RF1000 RX witness](../../2026-12-05/pr138-panel-jog/rx-witness.json): selected byte-level pre-fix/reference/corrected traces and original member hashes.
- [Panel/PID/dual pause staged merge](../../2026-12-05/panel-jog-followup-merge/README.md): exact inputs and 70-scenario local transcript, archived compressed log.
- [Panel/PID recheck](../panel-jog-pid-recheck/README.md), [joint and sustained RX](../panel-jog-pid-recheck/joint-and-sustained.md) and [final joint window](../panel-jog-joint-window/README.md): retained original exact references, measurements and scopes; original red runs are not reclassified.
- [Jerk/Direct/Host qualified comparison](../jerk-direct-host-qualified-comparison/README.md), [M3912 qualified reference](../m3912-qualified-d15be417/README.md): newer accepted proof takes precedence; older diagnostic source remains reproducible as Git history.
- The private rx workflow was reused for several intermediate build/preflight and jerk-migration experiments. Its completed run records are indexed below. Full raw old Actions uploads are **not all copied** by this history anchor. Preserve any distinct still-needed expiring bytes per docs/ci-regression-map.md before disposing of their evidence; never infer that retaining Git history preserves Actions artifacts. The later exact qualified runs and already retained selected records are the operative acceptance evidence.

| Run | Workflow | Result | Exact diagnostic head |
|---|---|---|---|
| [13](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47635095617) | Task0032 archived unified energy proof migration | failure | `6bb43d80362dc7d69e88c873e12a1fe0431872e5` |
| [12](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47634965232) | Task0032 archived unified energy proof migration | failure | `ea153bda516965ffac496c8f5e829c6dd311c2f7` |
| [11](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47590643376) | Task0032 exact combined jerk image preflight | success | `aca7b31fcb3f3a93a11f49f5f2e66c1777575e32` |
| [10](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47588891634) | Task0032 stage reviewed jerk integration | failure | `b72b9c47a8717013d2a9ef14690576212c0824c7` |
| [9](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47587694815) | Task0032 next integration preimages | failure | `8ea1e40eb63426b50bea03a436ea34ab7f16db65` |
| [8](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47586305759) | Task0032 stage reviewed panel and X24 reconciliation | success | `e68697da03be5043de7404e874b6b46c631f3ed2` |
| [7](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47585817324) | Task0032 panel-jog and X24 reconciliation | success | `9cb529b9633f8a1daf08c0c034826c5272c3fc4a` |
| [6](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47581755698) | Task0032 panel-jog PID EEPROM preflight | failure | `dee62721b3bfcd91b5d626d706196c6cc2efcf39` |
| [5](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47570022923) | Task0032 panel-jog checked G1 preflight | failure | `a23b70fc6f8548b9350c0f1e10ec8a53aa64a805` |
| [4](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47569894978) | Task0032 panel-jog linked test preflight | failure | `c9b9055ff875957efbc90e69bdc5bb3c07291815` |
| [3](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47569635942) | Task0032 panel-jog linked test preflight | failure | `61030dee87a23ae2b3015b4f780c4fac691eafd5` |
| [2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47558453692) | Task0032 panel-jog RF1000 RX diagnosis | success | `648a614facec31a76ac2a0525e5482298211557c` |
| [1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47557619101) | Task0032 panel-jog RF1000 RX diagnosis | failure | `496c5620d5552c5e17cbdbbdd36487764f999f8c` |

Deletion of the two historical staging branches is straightforward after verifying this anchor. For the three old panel-jog refs, the active 0032 owner should confirm any required unarchived raw artifact disposition; no old code needs to be merged. Ref deletion must use the exact current tips and never delete active dense-G1, #149 or #148.
