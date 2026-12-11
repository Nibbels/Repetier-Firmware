# Settled-home geometric epoch — Task0043 (2026-12-10)

## Question and acceptance

Can the earlier first-layer tag policy reopen after a successful explicit all-axis home without admitting old queued deposition, and without treating DMS zeroing or a geometric reference change as proof of a new print job?

The new source-backed replay uses the actual `homeAxis`, `homeAxesAndEnableCompensation`, `homeDigits`, `enableCMPnow`, CU057 wait-owner and `waitForMotion`, MoveQueue class and ExtrusionOutput drain. The experimental insertion exists only in the extracted wrapper; production sources remain unchanged. Axis switch outcomes, step completion, direct motion, CMP, ADC zero result, UI exclusion and adversarial late contexts are supplied by the fixture. The previous epoch-owners replay separately tests actual reference-loss retirement. No physical homing, ISR execution, calibrated clearance, production state size or linked timing claim.

## Result

Locally compiled C++11 with warnings as errors and UBSan against original canonical artifact 16373332649 (tested merge ab8deaaf36297980d3193b169070a8d74217a5aa, source pins checked against the prepared successor). Test files: tests/task0043-epoch-reopen.py (5aea0df5f573c8f5432bdf7dd3f0abc2690820ae), tests/task0043-epoch-reopen.cpp (d7483607203db6b06b07f7b534bf72dff039a06e), existing tag policy 959abf4115159deea3f7de6ea09e250c9a4dec1c.

- 1588 matrix cases, 4 valid openings. Each admitted case actually drains three published old tagged slots, one direct-motion and one CMP fixture obligation, and a two-step negative E drain (seven supplied periodic visits); queue count and active slot are empty, and old tagged storage is not eligible. Slot reuse then exercises a full ring wrap with travel and deposition. Three of the four admissions have disabled or failed DMS zeroing; a geometric epoch must not itself grant fresh-ADC validity.
- Three directed identity controls pass: internal scan dispatch full home succeeds without reopening, scan outside dispatch is rejected, and explicit full home while PrintJob remains Printing still opens the *geometric* candidate. The last is a counterexample to identifying a new print job from this boundary alone.
- Ten individually compiled local guard-removal mutants (reference, movement permission, completion, pause, scan, prime, old queue/active, direct, CMP, E debt) all fail the admission assertion; no generated mutant files retained. Terminal/Stop/block checks also exercise the upstream wrapper's existing rejection, not independent proof of each redundant guard's necessity.
- Late cases deliberately inject state changes at printCurrentPosition; this tests defensive admission, not physical reachability of each injection under the UI exclusion.

Production policy is NOT selected by this result. A full host or panel home is not a host job ID; the user contract requires a new job default, not any transient Idle or home. Retain the distinction between geometric epoch, volatile P selection, calibrated compensation and valid/fresh DMS aperture. Next compose explicit job/selection ownership with full load/single-P and the actual fresh-ADC locked commit. Compare simpler guards at the real serialized owner and prove them before considering production. No hardware authorization. No artifact or generated evidence write.
