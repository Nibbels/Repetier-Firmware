# Task0039 integration manifest (candidate only)

Snapshot 2026-11-29. Integrated baseline `4395454e328f780531624d73373a21aa2ff81b1f`; candidate source HEAD `e25a217643b93f3d417569eefef96b45b89608aa`; Task0032/#117 observed `3c3c4df2b81e6383ef3cdb564298605c730e7b73` (state open, merged false). Recompute all pins and changed paths at handoff. No merge or write to the Task0032 branch/PR or integration target is authorized by this manifest.

## Ordered history

The following 57 commits are the actual GitHub compare history from the integrated baseline to the candidate source. Keep history and evidence, not the failed intermediate behavior. Prefer one reviewed merge of the final Task0032 target into the isolated candidate after explicit production handoff, rather than blindly cherry-picking every intermediate into production. If separate commits are required, preserve their dependency order and corrected end state. Documentation/checkpoint successors may be appended after this pin.

1. `3a3ddca92dcb7897d520621d964e806b8b3ab002` — Task0039: claim isolated native AVR candidate and pin integrated baseline
2. `99ec35d380134e925102897e526d26439ab5f0ca` — Task0039: capture reproducible source and four-image Arduino dependency inventory
3. `3c1cd3a69283ee176bb7958340afe519baa3e3a0` — Task0039: use native fixed-pin TWI pull-ups and exhaust initial port states
4. `dd7b5c2b3fb5789b057e6db46fa85090e424a6e0` — Task0039: remove unused HAL object lifecycle and deleting destructor dependency
5. `4d692d947ba464d4dd05c789d522b6353bfd80d1` — Task0039: use fixed board enable GPIO and remove dynamic Arduino GPIO wrappers
6. `d20d4bafcdff7d378cbd9ae20cd00dc3585a2865` — Task0039: own scan random range mapping while retaining AVR-libc generator
7. `70b0541bfeffa1f6d8d9bc5f948af5a7afbc139e` — Task0039: own AVR application entry, peripheral startup and Timer0 timebase
8. `4ad32c82ef11672d64d0339df0d8b8cebbd272be` — Task0039: replace transitive Arduino headers with AVR-libc and firmware primitives
9. `f6b3785c3006084e69e471b4254b4235e4c95f20` — Task0039: exercise actual clock rollover, pending flag and enable GPIO arithmetic
10. `24281ebeb6acd89f2ab420a1f2a2aeda5ab0bc52` — Task0039: add native AVR compiler-only recovery build and input provenance gate
11. `5b3a85efb83781da7b972acb2a9532b43cc53520` — Task0039: qualify native builds with Arduino core removed from the runner
12. `8be520b9acc7b249f07b2a9f7b98505a723198cc` — Task0039: route CMake board builds through the checked native AVR path
13. `bb623e6f095dbcc0676412063852cfb9d1b9b766` — Task0039: recognize AVR linker-generated stub record without permitting extra inputs
14. `c30228e90b187d5cf7bb8a25d79a27caf574cb66` — Task0039: retain complete thermal replay extraction after removing unused HAL constructor
15. `6b8245b84a59fcff7884b20bf061478a40073934` — Task0039: include original HAL periodic service accessors in thermal replay
16. `76798bb252607b1797640c84144a59411a58dc18` — Task0039: fail closed on non-core-free links or unexplained Arduino/native image differences
17. `3d08cc4febae11c23cb3077d093049480fb2965e` — Task0039: make IRQ proof reject indirect transfers when legacy GPIO dispatch is absent
18. `9cbe256a9e6211636e92a3c6896235e1cf5652af` — Task0039: assemble micros tick bytes before scaling to eliminate costly shift loop
19. `1ae72c2c8006f464191b9719b8d7c778db9e0d79` — Task0039: replay actual native entry and timer/ADC/UART initialization order
20. `db835faf3ea9b3c80e7930954fcfecb971bb3611` — Task0039: exercise CMake and compare native images with exact canonical CI artifact
21. `1a6135da93c4f5e46dc0a1d879c760c2ebb7fd73` — Task0039: record verified core-free links, resource evidence and pending paired qualification
22. `d79f373ed03b7bf061ed5a14ca4f7b45a56b6912` — Task0039: preload inactive extruder enable latch before DDR and replay both polarities
23. `21caeece0f62e6758c06304df00e2336a7bbe3f4` — Task0039: spread Z scan points using interleaved uptime bits without PRNG state
24. `86eb71ef0897a7c15b78e778e17f3db6babf1ae3` — Task0039: verify scan cadence coverage and reject linked libc PRNG contributions
25. `2c0e8379ddf53bfb307d9ebd1e939aa58686b8e4` — Task0039: spread pure Z-offset scans across real neighboring mesh supports
26. `39ed8d6accea1dae7f6add600cedfde091c40f4a` — Task0039: prove both contiguous AVR CRT .init4 copy and clear orders
27. `ecc9536ab1fb233761e0b955f7e58d11e73ada8e` — Task0039: exclude ambiguous stored edge headers and replay actual interpolation on padded grids
28. `27f5326b9dc274ff7e864e81ebf4cca8524523fb` — Task0039: test single-state clock with foreground microsecond reconstruction
29. `dec9d762cf7405d235ed1149d1135e381b889fa0` — Task0039: record verified scan candidate and remaining standard-library inventory
30. `462bde625500da42ef57de71335a7fcfb1887093` — Task0039: skip redundant matrix offset square roots and validate quantized weights
31. `9093136ecfffca09846c67b85e137b9ea224989d` — Task0039: specialize three-digit heating countdown and test every formatted value
32. `078bf4f6dbed1a9a4d909049eb4b1aa74f0b70c2` — Task0039: research bounded fractional roots and exact positive rounding on pinned AVR
33. `27e30b34362c0b58a30e1251b48c5d31b7c140aa` — Task0039: inventory linked archive sections and actual clock and delay instruction costs
34. `ddc8485d5d8b1731de14783e0e355070173eca7e` — Task0039: include common SRAM allocation in archive inventory
35. `6bb98fc4c48756db5e6f68ce41b74211a2eeb45c` — Task0039: test byte-aligned root interpolation against prior slow candidate
36. `ff3f121398d4e967088528b3857a329fe63b7f7a` — Task0039: restrict native linker inputs and hash actual AVR libraries and CRT
37. `97473082733ec89d78dde02da1eab8e44beaef91` — Task0039: fail-closed mutation tests for native provenance and paired relocation proof
38. `b65d4a3f7e82946dce7a97dd5007d3415d8ded72` — Task0039: restore explicit countdown extraction start in host replay
39. `db2c7cdde9e8d0ad13259935dfb731cc4b4d5f82` — Task0039: prevent provenance test from creating checkout bytecode
40. `ac76f15d03a742b900535602914a1221a7fc029f` — Task0039: record C6-C8 exact evidence, math decisions and integration contract
41. `415967b48b0128a0ded2215725f064eb13a21530` — Task0039: bound scan travel narrowing and exhaust actual neighborhood coverage
42. `2e5bacc55fb6fcf24a9ae71da670505a783f3192` — Task0039: exhaust compiled fast-root bucket endpoints and all normal exponents
43. `f7f8af0065bde81d65307dc84267b710460dc13b` — Task0039: derive exhaustive fixture oracle once per table
44. `fe5c3d4a2542cdeed2126fddbc1814dfeb121217` — Task0039: prove linked cold startup and WDT timing through first IRQ admission
45. `e47b0c0181b211afae453339ac0282b3b577ad84` — Task0039: prove reusable one-sided upper-root margin and reciprocal sensitivity
46. `068542692ac054ab287f5036d20371182e2b7831` — Task0039: qualify all four actual CMake builds and reject ambiguous board selection
47. `f7f5a0328f5009a74aeca930caec92cebd45c722` — Task0039: document actual measured-support scan geometry and limitations
48. `cb4a6ab9fff764def8ca3f002d87dea4035807cc` — Task0039: quantify monotonic root transitions, acceleration sensitivity and integer conversion traps
49. `1a1903ecbe6d397397769cdc8050a219c3c3b200` — Task0039: pin C9 qualification and document owner acceleration and step-count contract
50. `99edae8d7768dfd8b946c821bdc24822b9f8ab7e` — Task0039: qualify shared 98-byte upper and lower root in isolated AVR fixture
51. `9fa58155ea2d085e2184fcc4547c46d4f2694ec9` — Task0039: benchmark isolated decimal G-code numeric candidates against pinned AVR libc
52. `630df601946d7d276a65a1b9e5be91ce147ab70b` — Task0039: pin C10 and C11 verified evidence and directional-root and parser decisions
53. `7a36ac7b4aa26cf0aa48de3716d2a2360ca5dc77` — Task0039: skip exact matrix roots outside the nonzero weighting radius
54. `53414bb41419516a99af59e0cbfb3057891a4be4` — Task0039: measure exact matrix clamp optimization against C10 on AVR
55. `a114caa5d170a1faef798ca018c538001638c90e` — Task0039: pin Timer0 overflow admission inputs and conditional response envelope
56. `996ec59354a0b84d4fcd269ed14aa6df022ce806` — Task0039: pin reusable single-table directional root candidate source and near-Flash gate
57. `e25a217643b93f3d417569eefef96b45b89608aa` — Task0039: capture installed toolchain notice hashes and document distribution boundaries

## Shared files and conflict review

Actual changed-path intersection at snapshot (8 files):
- `Repetier/BedMatrix.cpp`
- `Repetier/Extruder.cpp`
- `Repetier/Extruder.h`
- `Repetier/HAL.cpp`
- `Repetier/HAL.h`
- `Repetier/ui.cpp`
- `tests/temperature-control-replay.py`
- `tools/task0034/irq-mask-cfg.py`

* BedMatrix.cpp: Task0032 nominal XY/interpolation path is independent of Task0039 offset weight simplification; preserve both, exercise actual interpolation and matrix flags/quantized offsets.
* Extruder.cpp/.h: both touch aggregate fields, enable helpers and tool selection. Resolve as semantic aggregate layout, not positional initializer patch; retain Task0032 Advance admission and handoff, remove only obsolete dynamic enable fields, preserve inactive latch before DDR and every board pin/polarity.
* HAL.cpp/.h: retain Task0032 exact integer sqrt, reciprocal period/Timer1 and watchdog/thermal ownership, combine removal of unused HAL constructor/dynamic GPIO and explicit AVR headers/clock declarations. Recheck all newly added callsites for Arduino-only symbols and stale macros.
* ui.cpp: combine fixed native integer types/LCD glyph literals and Task0032 changes to emergency UI, all 16x4/20x4 paths.
* tests/temperature-control-replay.py: reconcile actual source extraction anchors and both sets of mocked interfaces; no dropping assertions to make a renamed anchor pass.
* tools/task0034/irq-mask-cfg.py: preserve Task0032's stronger linked timing/stack/control-flow proof and the native optional legacy GPIO dispatcher rule only where no dispatcher exists. Any changed indirect target must still be rejected unless separately proven. Recompute linked proof input fingerprints; never inherit a release verdict across changed ELF.
* Recompute overlap, including workflow/recovery/diagnostic paths, before editing. A path not listed here is not guaranteed conflict-free in future Task0032 heads.

## Candidate policy after handoff

1. Preserve the final Task0032 motion/transport/thermal implementation and exact physical step count. Establish a clean combined baseline before optional optimizations. Keep Task0039's independent native startup/GPIO/clock/build, scan spread, exact matrix algebra and fixed countdown.
2. The reusable `research/task0039/FastRoot98.h` is research-only, compiled by the actual AVR fixture. Use one implementation TU if adopted; direction-named public wrappers should share one body/table. Verify the table end <= 0x10000 for near LPM on every image, and actual stack/CPU/code-size gain. Standard fallback for zero/subnormal/exceptional inputs is not a general directional guarantee. Lower root appropriate only for a proven lower bound, upper root only for a proven upper bound. Avoid unconditional substitution.
3. Planner four lookahead roots: qualify monotone conservative reachability and actual speed/period bounds after composed float and integer rounding. Distance: upper root prevents an isolated positive denominator undershoot, but distance also enters fullSpeed and accelerationDistance2. Consider retaining the already computed squared distance as a transient parameter (max XYZ squared distance and E squared distance when valid), avoiding square of approximated root; do not add persistent per-slot storage without benefit. Check finite/range admission before mutation, directional rounding of each composed quantity, queue joins, phase transitions, physical step ledger and stop tails.
4. Minimum speed XYZ/E: real identity `a*sqrt(2/(s*a)) = sqrt(2*a/s)` for positive finite a,s, then existing scale factor; saves a multiply outside the root, but different float rounding, zero/overflow cases and minimum guard direction must be proven. Rare settings path, lower priority. Keep exact integer Direct-Energy roots; E=81 and E=8192²-1 conversion counterexamples invalidate naive float mapping. A 1% speed quality allowance does not cover changed step count, XY geometry, excessive acceleration, reduced pulse widths, missed deadlines or broken brake/stop bounds. Measure finite differences of successive rates and actual pulse gaps, not just individual relative root error. Upper table saturation is monotone but has a seam jump at powers of four: do not infer smooth derivative.
5. ASCII decimalLong is an isolated candidate only; preserve legacy numeric return, saturating boundaries, existing outer scanner behavior, narrow command/checksum fields, strict M206 validation, line/resend protocol and binary V2. Full actual-source and linked ASCII replay before adoption; measure combined marginal resources and cycle budgets. Reject float fast path with observed 43 binary32 mismatches, retain strtod and lroundf. WobbleFix sin/cos share a phase but affect physical XY corrections, not just feed rate; retain exact trig and PID autotune, proven Flash/EEPROM device primitives and compiler/CRT helpers.
6. No compiler upgrade. Preserve existing source licenses and exact toolchain/bootloader notices; native notice hash manifest is evidence, not a legal audit.

## Required combined qualification

- Verify final target HEAD, actual qualified Task0032 merge, explicit exclusive handoff and all required reviews. Record exact candidate head and tested merge SHA, all actual CI run/job/archive hashes and per-image manifest hashes.
- Build standard Arduino CLI and direct native recovery images on all four boards with unchanged GCC7.3.0/16 MHz, all four CMake build invocations, exact pair comparison, negative mutation/input gate, library/CRT/header/notice provenance. Recompute actual layout, near/far Flash, startup/recovery, constructor and linked stack/IRQ masks; no extracted Arduino core members. IDE sketch compatibility is not a GUI/physical upload test.
- Re-run all canonical and active supplemental actual-source/linked motion/transport/thermal/calibration/pressure/UI/EEPROM/stop replays; preserve 24-slot queue, 250000 baud, step pulses and physical microsteps, Advance, ECMP, CMP, direct/queue owner handoff, pause/stop/endstop/thermal behavior. No weakening the gates; no stale proofs or test fixtures.
- Recalculate final own-CPU, arrival and service envelopes; prove Timer0 wrap-to-ack strictly <16384 clocks under every admitted workload including carry-in, higher-priority service, lower-priority carry-in, mandatory resume instructions and any ensuing masks. Inspect actual Timer0 MMIO direct/indirect ownership and W1C semantics, clock continuity and no TOIE0 removal during active operation. Use `tools/task0039-overflow-readiness.py` as evidence preparation only; final independently reviewed interval proof required. Repeat atomic clock/rollover/delay and cold startup proof. Re-establish A73/P0 response, stack reserve, watchdog progress lease and physical output prerequisites, then mandatory Task0038/Task0036/final audit sequence.
- Only after handoff, make the native workflow a maintained CI gate for appropriate future PRs rather than a worker-only job. Keep canonical workflow as authoritative standard artifact; native gate reuses it, no duplicate Arduino build. Retire task-only expensive research runs when appropriate while retaining reproducible opt-in research and immutable evidence.
- No physical tests, flashing, owner-executable commands or production merge until the corresponding explicit authorization. A green isolated CI does not authorize combined release.
