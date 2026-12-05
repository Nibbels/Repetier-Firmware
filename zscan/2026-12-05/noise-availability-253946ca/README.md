# Z-scan availability under bounded sensor noise

The historical single false contact at +116.796875 µm belonged to the pre-beta point kernel. The beta diagnostic on source `253946cad3ac1bcfe1149e3fa0440342307dfd32` couples the shared point code to a known flat elastic surface. The fourteen input files also match Z-scan merge head `72ecd72aa6961f769008e7bd2d8e948f6bfe55c2` byte for byte. The separate five-millimetre withdrawal in the HBS/ZOS callers is outside this experiment. [Historical comparison](https://github.com/Nibbels/Repetier-Firmware/blob/253946cad3ac1bcfe1149e3fa0440342307dfd32/docs/z-offset/beta-community-comparison.md) · [Canonical #1912](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47447241607)

## Contact and availability

For the historical **noise-only** model, the unforced signal is 500 digits plus a disturbance bounded by ±8. Averaging a bounded signal over the ADC aperture, quantizing to whole digits and forming the local integer mean leaves each free reading and the local reference in [492,508]. Their difference can be at most 16 digits. The beta approach accepts compression only when the reading is strictly below the local reference minus at least 1024 digits. With no true load, this transition cannot happen at any sampling phase in this model. A moving baseline, external force, ADC fault or different physical disturbance requires its own analysis. [Plant](https://github.com/Nibbels/Repetier-Firmware/blob/253946cad3ac1bcfe1149e3fa0440342307dfd32/tests/scan-dynamic-plant.h) · [Approach and transition](https://github.com/Nibbels/Repetier-Firmware/blob/253946cad3ac1bcfe1149e3fa0440342307dfd32/Repetier/ScanProbe.cpp#L398)

The new sweep uses four deterministic seeds (7, 11, 23, 47), eight amplitudes, and the usual preflight plus a separate diagnostic bypass. The parameter values are those of the bed mesh point test. The M3900 caller supplies its own release band. Every run requests 100 consecutive measurements of the same fixed position. Stiffness is 65.536 model digits/µm, Z calibration is 1280 steps/mm, the ADC aperture is 125 ms, and one hash-derived noise value holds for each 73 ms bin. Series end at the first retry request. The HBS caller's local retry, later visit, XY travel, EEPROM write and physical first-layer error are outside this point test.

| Input amplitude (±digits) | Preflight time for four seeds (s) | Points published with preflight, by seed (of 100 each) | Points in the diagnostic bypass, by seed |
| ---: | ---: | --- | --- |
| 1 | 10.33 | 100, 100, 100, 100 | 100, 100, 100, 100 |
| 2 | 10.33 | 100, 100, 100, 100 | 100, 100, 100, 100 |
| 3 | 10.33 | 100, 100, 100, 100 | 100, 100, 100, 100 |
| 4 | 10.33 | 100, 100, 100, 88 | 100, 100, 15, 100 |
| 5 | 10.33–29.93 | 32, 62, 20, 25 | 61, 14, 15, 41 |
| 6 | 205.37–265.23 | 0, 2, 12, 28 | 16, 5, 15, 40 |
| 7 | 600 (timeout for all four) | 0, 0, 0, 0 | 1, 9, 0, 4 |
| 8 | 600 (timeout for all four) | 0, 0, 0, 0 | 1, 9, 7, 3 |

Across 64 runs, all 3525 published points had positive peak contact force and absolute rounded error at most 0.390625 µm. This particular flat height is halfway between two Z steps. Contact evidence and the quantized height error are distinct observations. Across the eight gated amplitude groups 1769 points were published out of 3200 requested. These deliberately selected seeds and noise amplitudes are sensitivity controls. They establish neither a frequency of failure on printers nor a generally acceptable hardware noise amplitude.

## Exact stop for historical seed 7 at ±8

With preflight enabled the input has constant underlying baseline. All 574 evaluated windows exceed the 8-digit span limit (measured spans 10–15). The slope is within its limit in 573 windows. Both checks fail in the remaining window. At 600 s the scanner reports drift and has requested zero moves. The span condition alone suffices to explain the rejection in this case.

With the preflight bypassed, the first published point is −0.390625 µm from the model surface. For point two the local mean is 497 digits and the release band is strictly between 492 and 502. The measured mean at the middle of the clearance lift is exactly 502. The plateau check requests a retry before fitting that point. Trace instrumentation gives byte-identical normal output to the original executable in both cases. Changing equality or widening this band would require its own evaluation of release evidence, drift and actual mesh completion. [Predicate results](causes.json)

## Reproduction and continuation

[amplitude.py](amplitude.py) takes a firmware source directory at the pinned commit and an output directory. It runs the stock plant unit checks, compares three unmodified-driver controls to the parameterized host driver, reuses the repository's independent contact and height assertions, and writes [all point rows](observations.jsonl.xz) and [the grouped results and source hashes](summary.json). The unmodified local suite also reproduced all 46 observation rows and the summary from the [original Canonical #1912 host artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47447241607/artifacts/15901312786) byte for byte. The ordered observations JSONL has SHA-256 `ade5e74558b45a2b0c7e5b4b85ffbded527f778789d63586eaff24e625072e4e`. Only the compiler field differs in the manifest. The amplitude change is confined to the host driver. The scan and dynamic plant sources used by the sweep are unchanged. [diagnose.py](diagnose.py) takes the same firmware directory and a diagnostic JSON output path. It instruments scratch copies only, and verifies the original and traced normal output byte for byte.

The [full 10×10 bed scan](full-grid/README.md) exercises recovery and actual publication of original mesh cells for the same noise law. Four meshes out of four were saved at each of ±1, ±4, ±5 and ±6 digits. No mesh was saved at ±7 or ±8. Linked binary qualification and the physical printer have separate evidence requirements.
