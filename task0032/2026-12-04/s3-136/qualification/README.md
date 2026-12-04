# S3.136 qualification and operator-profile follow-up

[08f0646f](08f0646f) contains the exact hosted qualification for Canonical #1885, Native/CMake/pair #321 and Supplemental #841, including lossless return to the original archive bytes. The board images transfer unchanged from #1884.

## Historical RF2000 comparison

Under the same unit-flow and initial E remainder assumption as the linked review trace, 60 consecutive positive-deposition G1s include 19 without a whole E motor step. Firmware 1.45.01 retains material demand and positive Advance gain in all 19 and triggers its extrusion-presence change on zero of the 59 internal pairs. The review firmware schedules zero exit speed on 37 of those pairs. This comparison exercises the old source and the new linked executable at different levels. The physical installation's timing is unmeasured. [Historical-source calculation, original code and reproduction](../historical-14501-planner.tar.xz).

On the review image, 20 and 35 ms give the same first-to-last primary interval (1.562754 s) with 37 zero exits. The larger setting produces 152 forward and 95 reverse E edges, compared with 107 forward and 50 reverse. Advance disabled yields 1.187693 s and 57 forward edges. Each ends at 57 net E steps. An offline gain calculated from requested material gives a positive ceiling pressure target on all 19 integer-zero movements and alters the ceiling target on 59 of the 60. The actual-rate pressure path, motor eligibility, signed debt arithmetic and two resource reserves remain open obligations. [Three-setting control, counterexamples and code](../pressure-density.tar.xz).
