# CU-027 independent investigation and evidence

## Scope and pins

Owner: CU-027 in CLEANUP_TASKS.md, including the minimum sufficient safe distance objective, both adjustment directions, unknown deeper locations, scan failure, time benefit separately, and no new protective limits. Basis 485720bf6abea2ecd42e1e19aab5feabe1345b26 after #176. Claim 62ef1ce992911e8fd9eaf7b3238d5e79891cddd4. Source inspected: BedMeshProfile.h, BedMeshState.h, BedMeshStorage.h, ZOffsetScan.cpp, ZScrewAdjustment.h/.cpp, HeatBedScan.cpp, ScanSettings.cpp, ScanProbe.cpp, ScanApproachBudget.h, ZMotion.cpp, Homing.cpp, UiFormatting.cpp, UiLang.h, Communication.cpp, DecimalDigits.h, RF1000.h, RF2000.h, RFx000Defaults.h. Exact formatter/assistant blob pins recorded in replay.

No production modifications, no hardware action, no proposed increase of travel or pressure limits. Synthetic oracle inputs are not operating settings.

## 1. Physical reference versus printing reference

Format 10 stores unsigned normalized relative depths and a fine signed reference (1/128 um) plus manual offset; SenseOffset is not serialized. BedMeshProfile::Offset::normalize folds manual into reference; learn(pct) is a no-op at 0, replaces reference at 100, learns from the combined reference at intermediate rates. M3902 therefore changes the reference even without a new physical measurement. The rounded highestZSteps() is the stored reference, not a certificate of a contact measured at the current switch/temperature/tool. lowestZSteps() = referenceZSteps_ - relief. The relative shape is invariant under a uniform reference edit. HBS saveScannedGrid stores a measured top and resets manual offset; after later edits that fact is not persistent provenance.

The fresh ZOS fit in measureSurface produces a local contact coordinate and adds highestZSteps() - getZMeshDepth_CurrentXY() (local depth). This is a fresh *estimated* top conditional on validity of the loaded shape. The stored reference cancels algebraically. It is not a measurement of every point. commitMeshCorrection currently calls ZScrewAdjustment::calculate() after persistence/enable, but calculate reads the stored top instead of that fresh estimate. With S0, applyZOffset returns before updating reference, so the assistant can ignore the new measurement altogether. At intermediate rates and after M3902 the same physical-reference ambiguity exists. S0 persistence/no-op semantics must remain unchanged, including existing result contract; the advisory itself must independently reject inadequate observation. No new EEPROM field is justified.

Use explicit current measurement context from a successful fit, not a profile-derived absolute coordinate alone. Temperature must be captured at the relevant measurement (valid readings, known temporal relationship), not blindly resampled after a later operation and treated as the earlier temperature. Completed HBS provides fresh raw top/bottom before normalization, but ZOS presently requires a loaded measured profile; no pre-mesh ZOS path exists. No extra measurement/travel is authorized. A first incomplete mesh or a MaxCompensation abort cannot certify any unknown deeper location; report missing evidence / exhausted reach, not a successful full measurement. Do not silently use older persisted geometry after a failure.

Profile header does not encode measurement temperature, tool provenance or time. HBS requires T0 on dual-tool machines; ZOS need not. A current fit cannot establish the height of another nozzle or verify that the old relative profile still describes a thermally warped or changed bed. Bilinear interpolation/clamping is bounded by the stored nodes, not by unsampled physical terrain. A full grid alone is not a bound on real peaks/valleys between or outside sampled nodes.

## 2. Independent geometry

Use positive motor coordinates away from the bed. The released/retested switch is zero (Homing). Let s be a positive mechanical shift that increases nozzle clearance at that zero, screw out/CCW, earlier trigger, bed down (verify hardware pitch separately). Negative s means screw in/CW, later trigger, bed up. At each point and relevant tool, let h_i be the signed contact motor coordinate before adjustment. Gap after shift is g_i = s - h_i. Let [lo_i, hi_i] enclose the contact positions over the whole selected physical domain including thermal/geometry/reference uncertainty. Let c be required noncontact clearance, p_i be additional approach needed to obtain a valid probe sample, k_i be additional required compensation reach, R_p the actual admissible loaded sample reach, R_k the actual correction reach. These are bounded-domain inputs, not invented new firmware constants.

All points must satisfy:

    s - hi_i >= c
    s - lo_i + p_i <= R_p
    s - lo_i + k_i <= R_k

Hence L = max_i(hi_i+c), U = min_i(lo_i+R_p-p_i, lo_i+R_k-k_i). No window if L>U. Minimum model-sufficient shift s=L otherwise (not midpoint, not maximum). At actionable quantization q, choose ceil(L/q)*q and check <=U. For current s=0 distinguish too close (0<L), too far (0>U), current within conditional model; within does not imply it is minimal. If required bounds are unknown, distinguish unknown from proven empty. No unconditional OK or positive safety guarantee from assumed inputs. Zero direction is neutral. One canonical signed displacement can derive mm, turns and angle consistently; avoiding the duplicate float has nominal 4 B static saving, not linked measurement.

At a fixed temperature/domain, write H = estimated highest contact, D_i >= 0 relative depth. h_i=H-D_i. If a valid uniform top reference and bounded shape hold, the deepest contact is H-max(D_i); in general use individual interval endpoints. Explicitly include both extremes: top-only advice cannot determine reach. Any unknown point/tool or missing uncertainty bound prevents certifying full physical sufficiency. Use conservative directional rounding on the actionable recommendation, not an independently rounded turns string. No change to generic formatter or unrelated motion constraints.

## 3. Actual limits (unchanged)

ScanSettings::maxTravelSteps and ZMotion::minOvertravel are derived from Z_ENDSTOP_DRIVE_OVER and actual steps/mm; never hard-code stock steps for a changed calibration. ScanProbe approachLimit rejects at currentZ <= max(-maxTravelSteps,-32768), before successful contact recognition. The last permissible loaded sample is one whole step short of that boundary. ZMotion stops further negative correction pulses at the configured physical boundary, so probe and correction reach are distinct. Signed mesh domain and the reserved 32767 missing sentinel, initial lift, release/fit, maximumHeight for ZOS persistence (lift + fastApproach), previous-point, guarded execution and DMS constraints remain separate conditions.

Stock scale 1280 steps/mm:
| Board | Configured overtravel | Loaded-sample max steps | Physical max steps |
|---|---:|---:|---:|
| RF1000 | 0.8 mm | 1023 | 1024 |
| RF2000 | 1.3 mm | 1663 | 1664 |
| RF2000v2 | 3.0 mm | 3839 | 3840 |
| X44 | 1.3 mm | 1663 | 1664 |

p_i is not derivable as a guaranteed travel from the 512-digit pressure reserve. Existing approach budget relative 8000, absolute 10000, reserve 512, historical 131072 digits/mm and fast approach cap remain force/motion guards. Actual pressure slope, compression, overshoot, fit and homing uncertainty need bounded evidence. k_i likewise must cover the selected operational compensation domain; arbitrary manual offset, SenseOffset, Digit-Z and nominal Z cannot be certified from bed shape alone. Geometry feasibility is necessary, not sufficient for successful probe/print.

## 4. Thermal model and uncertainty

Historic ZScrewAdjustment computes using 0.95 um/K hotend, 1.5 um/K bed, 150 um extra through-heating, 50 um clearance. It is not an empirically validated bound over all machines, tools, warmup trajectories or locations. Heater cutoff is not an operating temperature; bed reference 120 C is not a universal commissioned maximum. Subtracting a negative expansion term when actual exceeds reference is not safe evidence for maximum expansion over a domain that includes the current state. Bound maximum approach to bed and maximum separation separately, include cold contraction and nonuniform shape changes. Fresh sensor data does not prove steady state. No new numerical mechanical/thermal threshold is selected here. The old 0.5 mm/turn conversion and RF2000-family -0.5 turn/40 um presentation thresholds must be characterized separately from physical protection or absolute screw position; RF2000v2 physical pitch remains unverified.

Illustrative legacy arithmetic only: 20 C initial, 260 C hotend and 120 C bed reference; 228 + 150 + 150 = 528 um assumed expansion; plus old 50 um clearance -> 578 um cold gap at highest point. Optimistic loaded reach left before relief/probe reserve/other uncertainty: RF1000 221.21875 um, RF2000/X44 721.21875 um, RF2000v2 2421.21875 um. These are not recommended settings or a proof of safety, even for known nodes.

## 5. Status / formatting characterization

baseline-status-replay.js extracts actual pinned ZScrewAdjustment, UI fields and numeric/serial formatting from the base; uses stubs for hardware/temp/motion and generated C++ unit. Generated source Git blob e8edb5bc44719e28aae353fd122769d8598ce9a0, local copy hash verified. Compiled and executed C++11 -O1 -Wall -Wextra -Werror with UBSan for board/tool/columns (1/1/16, 2/2/20, 3/2/20, 2/1/20), all PASS (characterization, not corrected behavior). No AVR linked timing/resources measured.

| Model correction | LCD status | LCD mm | LCD turns | LCD direction | Host observation |
|---:|---|---|---|---|---|
| -251 um | Ok | -0.251 | -0.5 | Down | RF2000-family lacks both explicit OK and high warning |
| -250/-249 um | Ok | -0.250/-0.249 | -0.5 | Down | RF2000-family explicit OK |
| 0 um | Ok | 0.000 | 0.0 | Down | (- in/CW, bed up) even though zero |
| 39 um | Ok | 0.039 | 0.1 | Up | RF2000-family OK |
| 40/41 um | Z-Screw too low | 0.040/0.041 | 0.1 | Up | too high warning |
| stock one step near zero | Ok | -0.001/0.001 | -0.0/0.0 | Down/Up | nonzero direction with rounded zero turns |

RF1000 does not emit explicit host OK even in the acceptable old range. Nonstock 1000 steps/mm yields raw 39.9999847 um at one constructed case, displayed 0.040 while internal status is Ok; do not infer a comparison from rounded decimal output. Missing fresh nozzle/bed reading resets advice Unmeasured, LCD Fail and ? fields. Replay exercises each missing flag; add independently reseeded prior-valid cases with candidate. Historical LCD Up/Down refers to screw direction while host mentions bed motion; make the object of direction explicit. Preserve existing status and numeric placeholders until coordinated CU-065 change; preserve live printSharpLine. Keep one result/status owner, distinguish unavailable, no feasible window, outside and within model, and distinguish zero from nonzero displacement. Do not attach stale numeric recommendation to abort/failure. Test zero, both directions, near-step quantization, boundary -0.5 turns/40 um, invalid provenance, tool change and thermal stale transitions on 16x4 and 20x4.

## 6. Independent oracle and existing coverage

geometry-oracle.js was executed as its exact run function. PASS 592704 exhaustive two-point interval and reserve combinations against a separate pointwise integer enumerator, 576 reference learning/fold variants, 1230 rounding cases, plus directed cases. Covers single/flat and multiple points, impossible interval, exact endpoints, unknown geometry/temperature/tool/measurement, deeper unseen point, thermal interval and translation invariance, signed-domain limits and all stock overtravel values. All test distances and uncertainties except existing configured limits are synthetic test inputs. Not a physical or linked proof.

Existing tests/z-offset-scan.cpp stubs calculate(), checks ledger zero and has zero-learning cases; tests/ui-formatter-fields.py stubs Advice and tests unavailable numeric display. Existing heat-bed-scan, bed-mesh, z-motion, scan-beta-dynamics/probe, scan-motion-policy and mesh-calibration linked tests remain required as applicable. CU-029 replay covers wrapper equivalence, not new status behavior. Future patch must exercise actual ZOS S0 and intermediate learning with deliberately differing stored/manual/physical references, unchanged persistence result, invalid/stale context, abort, success and all board/UI variants; demonstrate no changes to motion, protection and public profile contracts. The isolated actual-source measurement/persistence seam and probe predicates have now been replayed (section 9); the full integrated scan replay is still outstanding for the candidate.

## 7. Time benefit separately

Smaller s reduces the gap to a contact at fixed absolute approach lift by the same amount. At 1280 steps/mm, fastApproach = trunc(-0.02*1280) = -25 steps and -3*fastApproach permits at most 75 steps (58.59375 um) per requested fast approach, further bounded by live pressure. In an ideal fixed-cap approach the count depends on ceil(distance / step cap); reduced distance may save approach iterations and post-settle conversion windows. Relative lifts from previous measured contact can cancel a uniform shift; no guaranteed all-points saving or timing in seconds, no linked runtime measured. Collision/force/reach constraints take precedence over this secondary objective. No scan cadence change proposed.

## 8. Proposed isolated implementation after explicit 0032 permission

ZScrewAdjustment.h/.cpp result/calculation and one canonical displacement; ZOffsetScan::measureSurface and commitMeshCorrection fresh context handoff, only advisory and without changes to applyZOffset, scan admission, pressure/approach/fit, homing, EEPROM, CMP, or success/abort contracts; UI z-assistant formatting fields only, shared UiLang strings with CU-065 consent; own new tests and minimal existing ZOS/UI test adaptation. HBS advice/capture integration if subsequently required needs separate review/permission; do not add a new measurement path. Task0043 no DMS algorithm or SenseOffset changes; CU-056 no thermal cutoff changes. Need owner-supported decision if new physical inputs/bounds are needed. A mathematical conditional result may be displayed as such; if bounds insufficient, no claimed safe recommendation.

Remaining acceptance: explicit hunk release, review live shared changes, select representation/conditional diagnostics against owner policy, actual-source candidate replay with negative controls and existing regression preservation; four-board link/resources, ISR/CPU/stack/recovery/native/UART and any required motion/service checks under CI contract; sole 0032 integration, exact postmerge qualification. No production qualification currently claimed.


## 9. Additional actual-source evidence (2026-12-08)

### Measurement versus learned reference

[measurement-handoff-replay.js](measurement-handoff-replay.js), commit 9e5c43b79a7073cb89e56e6168cd37fe0fd111ac. Extracts pinned original BedMeshProfile::Offset, result/referenceFits/applyZOffset and ZOffsetScan::measureSurface/commitMeshCorrection; hardware, save seam, local interpolation result and assistant observer modeled. Generated C++ Git blob 2158a7fbdc4c1668aecc3de447342dda7ac2a2f4 matched local source hash. Compiled C++11 -O1 -Wall -Wextra -Werror -fsanitize=undefined,float-cast-overflow -fno-sanitize-recover=all and executed successfully.

18180 cases (101 learning rates x 5 stored tops x 3 manual offsets x 4 local depths x 3 measured samples): PASS. Old reported/learned top differs from fresh top in 17683 of these deliberately constructed cases (not an estimate of field incidence). Directed S0 case: stored top -640 steps (-500 um), local fit plus relative depth +64 steps (+50 um), historical thermal terms at reference temperatures 200 um; old suggested shift -300 um versus fresh-top arithmetic +250 um. Opposite directions. Neither value is an operating recommendation. Save API calls and no-op contract preserved; count does not measure EEPROM writes. S0 intentionally returns without applying/persistence-validating the fresh estimate. Directed inferred top 1990 steps with 2000-step modeled relief: S100 rejects above maximumHeight, S0 remains no-op and invokes old adviser. Do not change S0 or infer physical permission from a successful no-op. Independent advisor provenance/window admission is required. Additional controls cover representation limit 32767, pending/failed probe, lost homing, failed write and lock during write. Full motion/EEPROM/UI integration still untested for future candidate.

### Probe reach and completed-fit envelope

[probe-reach-replay.js](probe-reach-replay.js), commit 69f23e21539d06cb602d7df26be5f30d3593467a. Pinned original ScanProbe::setPressureLimits, approachLimit, approach, admitRelease, ScanApproachBudget and ScanSettings derivation; modeled pressure/motion/ADC, no AVR or real DMS. Generated C++ Git blob f9725dcdfed4e64322c679f31c2446099e24d65a matched local source hash. Same C++11 warning/sanitizer options as above. 24 runs PASS: three board branches and shared RF2000 branch repeated for X44, each with 640/1280/1600/3200/12000/21000 steps/mm. High scales are domain stress inputs, not recommended calibrations.

With reach=min(configured travel steps,32768), loaded reading -1025 at baseline zero is accepted at Z=-reach+1 but at Z=-reach the reach predicate is checked first. At that boundary 0, -500 and -1025 all request MaxCompensation. Equality at -1024 at -reach+1 is not an accepted contact, and the next allowed approach reaches the boundary. MaxCompensation is a retry-or-abort reason, not a diagnosis of screw setting, surface height or compliance. No changes proposed to any threshold.

Successful fit only: admitRelease limits release Z to releaseStartZ+2*fastRetreatSteps, and finishFit requires fitted Z within [releaseStartZ,freeZ]. The observed loaded-to-fit displacement is therefore bounded above by 2*fastRetreatSteps on an already successful fit under those predicates. At stock scale this is 512 steps (400 um) RF1000/RF2000v2 and 256 steps (200 um) RF2000/X44. The replay verifies the admitRelease equality and next-step rejection; the complete fit implication is derived by source inspection, not a measured physical bound. This retrospective envelope is not a guaranteed future DMS reserve, and must not be blindly subtracted as a selected gap. The relative/absolute digit guards and historical conversion factor do not establish stiffness or future contact depth. Existing research on accuracy/contact/thermal effects retains large error counterexamples and does not establish a universally sufficient lower stiffness or thermal/geometric bound.

### Window width and next decision

For a uniform thermal interval [d-,d+], measured shape relief D, and uniform additional reserves p,k, the conditional width reduces to min(Rp-p,Rk-k)-D-(d+-d-)-c. Uniform absolute reference error translates endpoints, not width (unless it expands the uncertainty interval). A negative width even with p=k=0 rules out that modeled domain; positive optimistic width is only an unallocated budget, not proof that the missing reserves fit. Report a known model contradiction separately from unavailable evidence. A conditional arithmetic estimate may aid diagnosis, but do not label it a proven safe setting. No new physical assumptions or numbers authorized; preserve current assistant and protections, defer new HBS path.

Coordination: [exact hunk release requested](https://github.com/Nibbels/Repetier-Firmware/pull/176#issuecomment-7513962155), [CU-065 notified](https://github.com/Nibbels/Repetier-Firmware/pull/232#issuecomment-7513963121). Production work only on explicit release; no extra CI for these test-only preparations, no flash. 

## 10. Mechanical commissioning and discrete adjustment evidence

[Manufacturer manuals, historical threshold semantics, lattice oracle and minimal result lifecycle](mechanical-commissioning.md). 58560 lattice cases and 81 conversion cases PASS; original M3 and 0.25 mm half-turn granularity distinguished from actual protection. No firmware change. Source links are contextual evidence, not new limits.


## 11. Scanweg und aktueller Hunk-Preflight (2026-12-08)

[scan-distance-oracle.js](scan-distance-oracle.js), commit b54a3239bc3461d9fd6f7ccece0821533de4114e. Executed exact run() in JS: 42 free-approach caps, 50096 absolute approach comparisons, 50096 translated relative approach comparisons and 168 reach-limit controls PASS. Source-derived arithmetic, not the actual firmware binary or a complete pressure/scan replay. Six scale values, seven stable synthetic idle values and all four board reach configurations. Stock unloaded requested cap is 75 steps, but actual digit-budget cap at 1280 steps/mm and idle=0 is 73 (trunc(1280*7488/131072)). At abs(idle)=7500 it is 19 (1988 remaining digits). No new threshold.

In a fixed unloaded approach at start position z and contact h, both admitted and before the travel limit, the number of moves from unloaded sample positions including first strict contact crossing is floor((z-h)/cap)+1 for integer h and zero load exactly at h. The reduction from shortening this gap by n steps is floor(n/cap) or ceil(n/cap), depending on the remainder. Directed cases at stock calibration: 50 um (64 steps) saves 0–1 or 3–4 such moves at idle 0 or abs(idle) 7500 respectively; 250 um (320 steps) saves 4–5 or 16–17. The chosen distances are examples, not screw adjustment recommendations. Actual subsequent contact compression, fit, settling, noise and retry behavior can change; not a bound on complete point time. No linked seconds or ADC-time savings claimed. Actual ScanProbe::approach arms afterStep with the fast settle delay and fresh two-reading acquisition on each admitted move, so fewer moves in this phase can save acquisition work.

HBS path inspection: HeatBedScan::homeForMesh/homeAndLiftForScan uses an absolute lift once initially, retryHomeZ reestablishes it, liftForRevisit uses an absolute lower clearance bound. The ordinary next-point path differs: ScanProbe::beginClearance moves fastRetreatSteps in two relative parts after a free sample; finishFit sets clearanceComplete_; retreat returns Done without another move for that completed point; HeatBedScan::finishMeshPoint then advanceGrid/advanceColumn move XY, not Z. A uniform shift of the previous free Z and the next contact Z leaves their relative distance unchanged. Under identical relative endpoints and admitted guards, the oracle verifies equal free-move counts and translated crossing position. This conditional translation does not prove equal full trajectories when the first contact's quantization/release endpoint or drift changes, when absolute guards intervene or in recovery/revisit. Do not multiply the initial absolute-approach savings by the grid size. Safety/reach remains the primary reason to minimize adequate screw clearance.

Exact source audit at Main d60b9ab03793f307e5cc9fe9ccf3cece9243c2fa: the 16 relevant file blob identities (ZScrewAdjustment.h/.cpp, ZOffsetScan.cpp, UiFormatting.cpp, UiLang.h, tests/z-offset-scan.cpp/.py, tests/ui-formatter-fields.py, HeatBedScan.cpp, ScanProbe.h/.cpp, ScanSettings.cpp, BedCompensation.h, BedMesh.cpp, BedMeshState.h, BedMeshStorage.h) match the pinned analysis base 485720bf. Current open PR file lists inspected; none touches these exact paths. However Task0032's explicitly active *detached* CU-051 Phase B 6d8bac42215ab87ce73146f84af7b336282ab443 differs in three paths among those 16:
- ZOffsetScan.cpp line 115: remove separate GCodeInput::flashScriptActive() condition from existing idle/pause admission, because completion ownership moves into PrintJob.
- HeatBedScan.cpp line 120: same admission change (CU-027 does not touch HBS).
- tests/z-offset-scan.cpp lines 106,175–176,788,791 in Main: completion-aware printJob stub, remove scriptActive/flashScriptActive stub, replace scenario flag writes with printJob.completion. Existing ZScrewAdjustment::calculate stub untouched.
All other 13 blob identities unchanged in detached candidate. Requested advisory measure/commit/init/discard and dedicated UI/fixture hunks remain logically distinct from those admission changes; preserve CU-051 semantics exactly. No implied release or claim of conflict-free future merge. Recheck live Main and active detached candidate after explicit permission. No production diff, no new firmware CI.
