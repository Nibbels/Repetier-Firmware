# Archived-image Timer0 phase experiment, 2026-12-03

Exact source image da0e29e638a9ce7083bc99d806a31870acbc1fb2 (#1805), probe source 14b6c358d05db36b90c81de48a4099c2b5e2862e, [run #1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47080941165) success. Original artifact 15705849619 SHA256 fb6ef31e0069f647707b3eb74462313e6330b85a9da926545186df39cce15875. Exact ZIP and member hash independently checked (phase-probe-results.json SHA256 fe443b7c5167c305f0f0c76114f67e91f25568d32c7aca4eb909c2f0de40a6c9). Reuses qualified images, not a new-image qualification.

| Board | Phases 0,8,16,24,32,40,48,56 clocks | Maximum split T1 + E |
|---|---|---|
| RF1000 | 1318,1318,1318,1318,1318,1318,1318,1318 | 1086+232 |
| RF2000 | 1088,1088,1088,1088,1316,1316,1088,1088 | 1076+240 |
| RF2000v2 | 1088,1088,1088,1088,1088,1088,1088,1088 | 1088+0 |
| RF2000-X44 | 1322,1322,1322,1322,1308,1308,1308,1322 | 1090+232 |

All longest gaps are cmpShort continuation vectors (correctionService, correctionDeadline, cmpPendingWork) from vector entry to return. The X44 difference is phase sensitivity, not a materially slower CMP implementation. RF2000 reaches 1316 when the initial phase moves by 32/40 clocks. E nesting consumes the entry gate and the resumed CLI prevents another admission. Optimize the shared continuation transaction, not variant-specific settings. A candidate admission boundary after completed CMP pulse and ledger, before compare calculation, is subject to independent review of nested ownership, pending higher IRQs, heater fail-off, compare chronology and full four-image CI. The eight sampled phases are not exhaustive and no lower IRQs/foreground are injected. No RX-loss, full admission or release proof. FLASH FORBIDDEN.
