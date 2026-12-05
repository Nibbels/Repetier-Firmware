# Z-scan: independent stiffness safety envelope

Reference: `Repetier/ScanApproachBudget.h`, `Repetier/ScanProbe.cpp`, `Repetier/ScanSettings.cpp` inspected on `ai-firmware-review` on 2026-12-05. No production code was changed. The numbers below are an analytical **possible worst-phase counterexample**, not a real-printer force measurement or a linked AVR timing proof.

The production coarse-approach budget converts 7488 available digits (8000 relative guard minus 512 reserve) using the historical 131072 digits/mm design ratio. `ScanSettings.cpp` requests three times a 0.02 mm fast approach; the budget is tighter and controls the step size for all three tested Z calibrations:

| Z steps/mm | Requested steps | Admitted steps | Full-engagement travel | Ideal-elastic stiffness at 8000 digits |
| ---: | ---: | ---: | ---: | ---: |
| 1280 | 75 | 73 | 57.03125 µm | 140.274 digits/µm |
| 8000 | 480 | 457 | 57.12500 µm | 140.044 digits/µm |
| 12000 | 720 | 685 | 57.08333 µm | 140.146 digits/µm |

For a hypothetical surface response of 150 digits/µm, a complete engaged step block gives 8555–8569 relative digits, already beyond 8000. At 200 digits/µm it produces 11406–11425 digits, also above the corrected-ADC magnitude limit 10000 if the unloaded baseline is near zero. In reality, a first contact partway through the block reduces compression; the counterexample concerns a possible phase where contact occurs at its beginning or the nozzle starts at the contact boundary. It identifies the physical stiffness premise missing from the **512-digit reserve**, not that every scan necessarily overloads.

The producer tests the raw/relative load when the ADC result is later available. A post-block abort cannot undo any earlier peak contact. The code itself documents 131072 digits/mm as an **unmeasured historical model**, not a stiffness guarantee. A force-vs-digit (weight) measurement is not a force-vs-displacement stiffness bound. The required missing measurement is the highest point-local digits/µm in the first ~60 µm of compression, across nozzle/bed temperatures, with mechanical and ADC settling. Hysteresis, relaxation, backlash, noise, vibration, soft beds, variable actual sample phase, and printhead inertia remain outside this particular idealized envelope.

**Decision:** Preserve existing 8000/10000 protection and guarded-move code for now; **do not retune constants based on this uncalibrated model**. If the measured effective stiffness can exceed approximately 140 digits/µm, investigate smaller bounded individual Z blocks or a separately qualified stiffness-aware budget. Compare scan completion and fitting support, noise/drift rejection, full 10×10 replays, and four linked AVR images. Any physical limit claim also needs measurements of the actual mount, force conversion and peak transient, not only simulated digits.

The attached `approach_envelope.py` reproduces the integer motor step limits and reports the full sensitivity grid. The prior [dynamic comparison](https://github.com/Nibbels/Repetier-Firmware/blob/ai-firmware-review/docs/z-offset/beta-community-comparison.md) already contains elastic, soft 73/211-ms relaxation, mechanical play and disturbance controls; those remain distinct from this upper-bound example.
