# Canonical linked qualification of `73423f51`

The exact tested merge is `73423f514c995be735e607614b561d6144ab946b`. All three hosted workflows passed, including CMake and the actual Canonical/Native pair comparison. [Canonical #1883](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47391602581) · [Native/CMake/pair #319](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47391602573) · [Supplemental #839](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47391602883)

- Canonical artifact 15871107918, SHA-256 `c5f27fde91a7955cc19af2f1c2e3b69521eb613d09fc73d4f7a2535de3fa384f`. Its tested SHA and 1594 members were checked before the fresh replay.
- Native artifact 15871382853, SHA-256 `04bd6d67445d6f701d3b363ed4f876cff1e5af6da19d826f25fc39937b9943bd`. Its `summary.json` pins the same tested SHA. The [pair report](native-pair.json) records the verified executable differences across all four board pairs and the checks for compiler and startup inputs. The report's native digest identifies the pair-input ZIP produced before adding the report to the downloadable artifact.

## Last guarded Z move to first fit

The linked Timer1 phase and carry checks cover successful, isolated guarded scan motion from 1 to 5000 steps/s, an empty motion queue, physical E inhibited, cleared compensation and healthy returning IRQ paths. All four boards are in the regular Timer1 idle regime within 74,201 cycles (4.6375625 ms at 16 MHz) after the RETI of final validation. The final pressure window's first eligible conversion begins at least 115 firmware ms after arming. Arming follows guarded move return. [Timer1 composition](timer1-composition.json) · [Timer1 reproduction](timer1-proof.zip)

The full linked fit kernel matches pre-sync Canonical #1878, including the reachable instructions, operands, control destinations and ABI. The 292 numerical case results and four replays of the fixed nine-point trace therefore transfer bit for bit. Fresh bounds are 364,518 own cycles for the first setup and 373,424 for any advance. The direct foreground fit stack is 273 B before interrupt nesting. [Case summary](fit-replay-summary.json) · [Machine-code proof and scripts](fit-proof.zip)

The stationary elapsed bounds are 49.1290625 ms for the first setup and 50.339375 ms for any advance, with a 21.538875 ms first-setup bound at up to nine points. The fixed-point composition includes the linked IRQ and UART costs of this artifact and balances the actual PWM rearm deadline. The prior 67.4291875 ms bound is superseded for the stated stationary fit premises on these images. [Elapsed composition](fit-elapsed.json)

## Thermal stay-alive across the fit

When aged from the prior actual OCR write, the maximum permitted sum of the age at fit entry and the delay from fit return to the next actual write is 150.775625 ms for Timer3 and 150.7859375 ms for Timer5 in the worst board pair. The bounds reserve the worst linked stationary first-fit duration and include the renewal guard, tick quantization and prior commit cost. Each post-fit path must obtain a successful fresh-sample renewal within its remaining budget.

The full-clearance RF2000v2 fixture acquires three eligible pressure conversions. It enters the first fit at 530.404125 ms, runs the observed fit for 2.5221875 ms and renews both thermal leases. Prior grant epoch ages at fit entry are 92.640 and 92.576 ms. The two actual OCR-write intervals crossing the fit are 101.6175625 and 101.616 ms. A second fixture posts the temperature flag during the fit and renews at 100.989625 and 100.978625 ms. Both scoped fixtures use a powered bed, tool targets off, no host bytes, released keys and no LCD redraw. All non-provenance fields match the Native Recovery reports on the same revision. [Full clearance](thermal-full.json) · [Flag during fit](thermal-last-window.json) · [Cross-image reproduction](thermal-cross-image.tar.xz)

The first remaining generalization is a post-fit upper bound to the next successful fresh-sample renewal across other foreground and LCD workloads and thermal states. Whole-program stack including nesting and physical acceptance remain open. No hardware runs were performed.

## Retained inputs

The four compressed ELFs and [image manifest](images/image-manifest.json) retain the original artifact member hashes. The sibling [linked-input reconstruction tool](../../linked-inputs.py) restores the lean ZIP from `images/` and verifies the exact member hashes using the pinned AVR toolchain. The reconstructed ZIP intentionally has a different container digest because unrelated CI reports are omitted. The proof bundles and the [elapsed composition script](../../compose-fit.py) use those members. For the stationary arbitrary-COMPB-phase helper, use `fit-compb-entry.py` from the [prior qualification](https://github.com/Nibbels/Repetier-Firmware/tree/0549b8503c038947ded5abe0a69b9b455216cca5/zscan/2026-12-04/clearance-first-fit-25b5247a).
