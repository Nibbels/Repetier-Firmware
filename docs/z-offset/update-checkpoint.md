# Z-scan update — current checkpoint (2026-12-03)

Single integration candidate: `update/zscan` (HBS, ZOS, shared scan probe and associated host research). It supersedes the development role of [#127](https://github.com/Nibbels/Repetier-Firmware/pull/127); all its commits through `2df23282cb187f66c70b699a827de23a7bcf3142` are ancestors. No direct writes or merge to ai-firmware-review by this worker: Task0032/0039 owns production integration. No hardware runs, flashing, or relaxed force/clearance/settling protection.

Use small, short-lived `research/zscan-*` branches for one coherent experiment. Integrate selected changes and reproducible negative evidence into update/zscan, preferably by guarded fast-forward. Retain one selected production implementation; no shipping experimental selectors. Retire experimental branches only after their exact head is contained or uniquely preserved and the disposition is recorded. Keep the final PR draft until authorized production handoff and all relevant exact-image gates pass.

## Current evidence

- [Joint contact interval research](joint-contact-interval-research.md): retained shadow estimation, not production logic. Repeat witnesses reject tested transient false contacts; accuracy/availability trade-off, root shift, repeatable disturbances and physical calibration remain open.
- [Contact and traverse](scan-contact-and-traverse.md), [release and grid](scan-release-and-grid-results.md), [ambiguous contact](ambiguous-contact-stops.md): no authorization to shorten clearance.
- [Retired mesh tilt](retired-mesh-tilt.md): no restoration of P/R or dormant tilt alternative.
- Historical scan compliance [note](../../research/scan-compliance-budget.md) and [script](../../research/scan-compliance-budget.py) recovered exactly from scan-ci-diagnostics. Their provisional absolute 8000-digit convention was superseded by the later relative 8000 / independent absolute 10000 protection; read as historical evidence, not current requirements. The obsolete retained-log workflow is not carried into the working tree.
- Synchronized target `23ed7e9de6a80fbf839e172bee78b22318f54fb4` in `d2983e2f`: twelve nonoverlapping target paths copied at exact blob SHA, no scan source changes. The history-preserving merge `3dec5f53` includes the old diagnostic and tilt heads as parents, retaining only the two independent historical compliance files, not retired source or workflow. Previous #127 canonical #1802 and native #238 were cancelled; supplemental #758 passed. Requalification required on the new draft, not a release.
- Research CI runs the joint interval and root-shift sweeps on the consolidated or short-lived experiment refs. Both passed [run #6](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47006377267), reproducing the documented root-shift results. This does not substitute for canonical/native/supplemental CI.
- [Bounded coarse recovery](bounded-recovery-research.md): research run #9 ([CSV artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47006806428/artifacts/15673715027)) green at 7a5ab52b; update/zscan fast-forwarded through 5e9ce497, research run #10 also green. Local 16-step request cap reduced modeled peak 7360 -> 1216 digits and mean attempt time 8578 -> 5425 ms in matched +/-10 cohort, but repeat-qualified 2 um yield fell 91 -> 60/1068. No shipping change. No physical load/time guarantee.
- [Fine-floor experiment](fine-floor-research.md): [run #12](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47007403025) at 83ae5a9c passed all four sweeps; [CSV artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47007403025/artifacts/15671648389). Host-only five-step allowance preserved nominal aggregate outcomes across 3264 traces per policy and limited false-pulse additional fine descent 1240 -> 5 steps, mean 13914 -> 4497 ms. Still not contact proof; repeat witness remains necessary in tested disturbances. Integrated evidence through fde005c7. No shipping change or full caller retry qualification.

- [Full caller retry](caller-retry-research.md): research #17 green at a5a118a7, integrated through 3d21db5. One-shot HBS and thermal +630 simulated ms before physical homing; ZOS physical profile -5360 ms. Persistent HBS/ZOS terminate after 6/21 vetoes with no mesh/offset publication. Previous update head af16f5b / merge cea86b75 Canonical #1808, Native #244, Supplemental #764 fully green; latest draft requires requalification. No firmware change.

- [Same-XY HBS recovery](local-retry-research.md): research #20 green at bba8883, integrated through 82495d1. Same exact quiet/100-cell mesh; one-shot local +650 ms compared to fine veto+homing, eliminates one homing pair; thermal local +25850 ms due high starting clearance. Persistent faults bounded; shifted reference falls back, real partial lift/ADC/relative overload abort with no extra XY. No selected firmware change.

- [Predicted landing grid](predicted-grid-research.md): research #23 at f859f6f fully green, 960 nominal 100-point grids, all height sequences identical; landing16 mean -20.316 s, maximum sampled compression 6554 vs 7168 digits; landing32 mean -7.909 s, peak 5735, 68 faster/32 equal/20 slower, all regressions on checkerboard. Hidden ridge counterexample unchanged. Full CSV retained in Git. Integrated through 2f6357e. No selected production code.
- Synchronized integration target 15881e46e751ba50418fb6ab8f011dffbcec97a4 in e5174aa: five nonoverlapping print-core proof paths copied at exact target blobs; no scan production edit. New exact PR checks required.

## Branch disposition / deletion list

These are candidates for removal after rechecking exact refs and reachability; no deletion command is authorized by this list. #125/#126/#127 were closed as superseded without production merge; #128 is the single draft.

| Branch | Pinned head | Disposition |
|---|---|---|
| research/scan-approach-budget | 2df23282cb187f66c70b699a827de23a7bcf3142 | All history carried into update/zscan; #127 replaced by new draft. |
| research/scan-conversion-sync | 46ebd52ccaaebc88e2b3b47c8c97473b2c77f16b | Ancestor of #127; #126 superseded, already incorporated. |
| research/bed-tilt-plane | a8b26c8476d0a2466933456d41ee66981ad871ac | History explicitly preserved, implementation superseded by owner's tilt retirement; #125 obsolete. |
| research/scan-ci-diagnostics | 8673a3e98dea1940d8f0daf5c66de0da339935bd | History explicitly preserved; unique compliance files recovered, one-shot diagnostic workflow retired. |
| research/zscan-contact-recovery | 5e9ce4972bc5a6508c9670638dfd28d5016ccac3 | Host experiment and results fast-forwarded; candidate retired, evidence retained. |
| research/zscan-fine-floor | fde005c7f500d9966698590792b6fe601a592f9f | Host experiment and results fast-forwarded; candidate retired, evidence retained. |

| research/zscan-caller-retry | 3d21db5f4d2c4f90b28aa0d1b6d3cab1ccf5e2f3 | Full caller experiment and evidence fast-forwarded. |

| research/zscan-local-retry | 82495d11b84e30f1f54abaa7596a08fd2ed48f90 | Same-XY recovery experiment and tradeoffs fast-forwarded. |

| research/zscan-predicted-grid | 2f6357e30533565b99381c41f61008fa62275cda | Complete predicted-grid experiment and raw CSV fast-forwarded. |

Separate ownership review (NOT eligible for removal on this scan-only assessment): research/bedmesh-evidence-compare (a018a9f19387ea4c2a04ac67d622dae9b921e1ce), research/bedmesh-linker-handover (d624813217faf1085e98e9f5213ab9aed7954960), research/bedmesh-lto16-candidate (e3b541ce7be896e6ba7ca469c4c8e86e79db94b9), research/operator-output-cleanup (#124). These include linker/print-core or operator changes and evidence; the active production worker must confirm disposition before retirement. Preserve archive/ci-evidence, ai-firmware-review, community_development, RF1000-Dual-DGLASS-Mod.

## Next experiment

Challenge the single predicted landing candidate (32 steps at 1280 steps/mm, physically scaled through existing scan step settings; compare 16-step alternative) with actual full HBS callers, within-point bounded noise/drift, false stops, reversal/relaxation and lost sensor. Reuse lastProbeZ_ only when the previous validated point is in the same frame; no new state or stiffness selector without measured need. Quantify worst-case timing and peak load, not only mean. All requests remain capped by the existing independent load/travel/motion admission; no reduced XY clearance. Do not select fixed narrow windows or universal same-XY thermal return. If the single candidate survives, qualify smallest production diff on a separate short-lived branch, then integrate only after full required host/AVR checks. Retire/restrict branch-private research CI as experiments close to avoid rerunning unrelated sweeps. Physical compliance, thermal/backlash and swept-path qualification remain open.
