# Beta trace capacity: 16 to 24 positions

This is a local controlled host diagnosis. It is not AVR resource evidence or a hardware accuracy qualification. The scan implementation selects capacity 24 after inspecting this result; the pressure service applies the sole production constant and updates its bounds/oracle checks.

## Controlled change

The only algorithmic difference was `PressureMeasurement::ProbeTrace::capacity`: 16 to 24 distinct motor-Z/window-mean pairs. Each pair is two int16 values, so the point array grows by 32 bytes. Physics, ADC aperture, stepping, all force/raw/travel guards, fit tests and drift thresholds were identical. The full fixed 45-case corpus ran against both private header copies.

A nonvirtual read-only `ScanPressure::tracePointCount()` getter and output-only fixture instrumentation recorded exact usage. For capacity 16, removing these two additional output fields reproduced every canonical local observation row exactly. Thus the instrumentation itself changed neither acquisition nor outcomes. Production ScanProbe/header and physics were not edited by this diagnostic.

## Results

| Case | Capacity 16 | Capacity 24 | Relevant difference |
|---|---:|---:|---|
| `soft-relax73`: K=32.768 digits/µm, relaxed fraction 0.5, tau=73ms | 0/12 points; overflow at 16 positions | 12/12 points; 21–22 positions | Bias −0.390625 µm, within-run PTV 0; peak unchanged at 2207.312148689 digit-equivalent |
| `kernel-drift-`: −4 digits/s, no preflight in this conditional diagnostic | 0/12; overflow after 16 positions | 0/12; overflow after 24 positions | 8 extra upward moves, 40 motor steps =31.25µm; +3272ms; peak and ADC maximum unchanged |
| Remaining 43 complete observation rows | Reference | Bit-for-bit equal | No accepted height, trajectory, force or timing difference |

Totals: 585/1336 requested points and 13 complete runs with capacity16; 597/1336 points and 14 complete runs with capacity24. Both have zero accepted points without physical contact. These deliberately chosen test counts are not an estimated probability distribution of real printers.

The 16-position soft SLS refusal occurred at actual −510.15625µm with 172.561153787 digit-equivalent residual compression; no mesh point was published. The caller must perform its usual bounded recovery. Capacity24 lets the same single unloading path finish: 12 points take 154479.4ms including 10330ms initial drift preflight. The unrounded fit bias is −0.1148462296µm; its within-run PTV is 0.0014305117µm in this deterministic massless model. Those sub-step figures are model/numerical diagnostics, not printer precision claims.

The larger trace does not repair the separate late-relaxation or noise cases. tau211 refusals, ±8-digit noise refusals, ±12-digit wave refusals and all overload/ADC fault outcomes remain unchanged. The ungated negative-drift control still terminates without a height. Real callers retain the preflight, which stops that continuing drift before an approach.

## Reproduction and immutable records

`capacity-diagnosis.py` is a private one-time comparison script, not a maintained production selector or alternative scan. It extracts the actual source unchanged, modifies only the capacity in private copies, and applies the read-only counting instrumentation. Both builds use the independent Plant header with SHA256 `a7f8d27d9d9dec4df876abeb8687dd9771c15be58cf7cb2ba92bc345765c1827`.

`capacity-16-24-comparison.json` contains the exact source hashes, private source-copy hashes, artifact hashes, summary pairs and the complete two changed observations. Full rows and per-build sources remain in `capacity-diagnosis/16` and `/24`. This counterexample remains part of the design history after production24 is selected. Canonical CI must rerun the active source and record its actual linked-resource totals.

The complete retained local diagnostic bundle is [scan-beta-capacity-evidence.zip](../../research/scan-beta-capacity-evidence.zip) (83,738 bytes; SHA256 `c43f89b0d362dcda32b53973d06e27d22a9697c76b5817ac09a1103688cca269`). The [comparison manifest](evidence/beta-capacity-comparison.json) records both exact inputs and the two changed rows. This archive is local host evidence, not a GitHub Actions artifact.
