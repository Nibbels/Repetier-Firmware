# CU-027: Originalmechanik, diskrete Einstellbarkeit und Ergebniskontext

Read-only review on Main 724f09b5ee518db93070daa3e4a7b1c67bb5fa66. No firmware changes, hardware test or additional thermal/mechanical limits.

## Manufacturer evidence (retrieved 2026-12-08)

| Machine | Original setup guidance (not a new firmware guard) | Source |
|---|---|---|
| RF1000 | 0.5 ± 0.2 mm nozzle-to-bed clearance; verify across work area. M3x25 slotted actuator screw and M3 threaded spacer/nut. | [Conrad instructions, p. 34, mirrored HTML](https://www.manualslib.de/manual/351832/Renkforce-Rf1000.html?page=34), [p. 59](https://www.manualslib.de/manual/351832/Renkforce-Rf1000.html?page=59) |
| RF2000 | Original cold setup 0.8–1.0 mm, optical actuator alignment, recheck after half-turn increments. | [Conrad RF2000 manual, p. 66 (mirror)](https://www.manualshelf.com/manual/renkforce/renkforce-rf2000/3-user-manual-german/page-66.html); [calibration distinction, p. 31](https://www.manualslib.de/manual/352592/Renkforce-Rf2000.html?page=31); [actuator alignment, p. 17](https://www.manualslib.de/manual/352592/Renkforce-Rf2000.html?page=17) |
| RF2000v2 | 0.8–1.0 mm cold, reference left nozzle, check entire area and max 0.2 mm relief. M3 Z actuator, M3 nut and threaded spacer (36 mm). | [Conrad RF2000v2 FGD manual, p. 32](https://www.manualslib.de/manual/705801/Renkforce-Rf2000-V2.html?page=32); [1563101 assembly/conversion manual, p. 30 as indexed](https://www.manualslib.de/manual/488186/Renkforce-Rf2000-V2-1563101.html) |

M3 regular pitch is 0.5 mm per full revolution, cf. [ISO metric basic dimensions engineering table](https://www.roymech.co.uk/Useful_Tables/Screws/iso-metric-thread-dimensions/). Original hardware documentation supports the old conversion; no measurement of the installed thread, custom actuation geometry or a modified printer has been performed. RF2000 assembly direct part-list evidence for pitch not independently obtained in this turn. Manufacturer guidance is for original setup, not an endorsement of replacing the selected firmware guards. In particular 0.3 mm in the RF2000 calibration instructions is the separate hot nozzle adjustment, not the cold endstop setting.

## Historical implementation clarifies 0.5-turn threshold

[community_development RF.cpp, pinned 49a60a97, lines 2709–2735](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF.cpp#L2709-L2735) calls the thread M3-Regelgewinde, states a *minimum half-turn adjustment step* (0.25 mm) for RF2000 and explicitly leaves applicability to v2 as TODO. This is adjustment granularity, not a 0.25 mm endstop-overtravel limit. RF2000 optical alignment requires its flag to enter the light barrier without striking it. A common pitch does not imply a common action quantum; retain the historical RF2000 restriction unless changed by owner-supported evidence, do not certify its physical minimum for v2 or retrofit from pitch alone. Manufacturer's half-turn checking procedure is corroboration, not proof of the minimum angular alignment. The old +40 um threshold is an advisory classification tolerance, not a motion guard.

## Continuous interval vs physically reachable adjustment

For a previously derived continuous window [L,U], the realizable shifts may lie on a lattice x=phase+n*q (e.g. historic 250 um half-turn, when current alignment is known). If application uncertainty is [-a,+b], require x-a>=L and x+b<=U. The smallest candidate is phase+q*ceil((L+a-phase)/q); reject if it exceeds U-b. Distinguish:
- no continuous geometric interval,
- execution uncertainty consumes the interval,
- continuous interval exists but no attainable aligned setting,
- smallest attainable setting (zero may be the minimum).
Do not conflate any of these with unknown geometry or tool/thermal domain. An unknown phase or pitch is not a reason to silently substitute a fine adjustment quantum.

Examples, synthetic and not instructions: [-200,180] um with q=250 permits 0 only; [40,180] um permits no aligned setting, even though continuous window is nonempty; [-300,-100] um permits -250. Do not select the midpoint, round toward the unsafe direction or force the next half-turn through the upper bound. The old decimal output (0.1 turn = 50 um at M3 pitch) can show a zero-turn action for a nonzero 24 um distance or 0.1 turn for 39 um. Choose a single canonical actionable displacement only if the declared adjustment interval permits it. Secondary conversions are descriptive unless they reproduce the selected displacement. 250 um steps convert exactly into half-turns and 180 degree increments.

[aligned-adjustment-oracle.js](aligned-adjustment-oracle.js), commit bd78bd1652b7fd6e3967d9bfc7ec3101680676c6: executed exact run() in JS, **58560** bounded lattice/window/phase/execution-error combinations PASS against independent enumeration (28312 feasible, 4880 empty, 12688 uncertainty-emptied, 12680 without aligned setting); 81 conversions PASS plus directed negative/zero/invalid cases. Inputs other than historic pitch/step examples are synthetic. This test is not a production policy and does not qualify AVR rounding or physical adjustment.

## Advice context and minimal lifecycle

Actual-source review: ZOffsetScan's only calculate() call is after successful commit/discard/enableCMPnow, with a timed 30-second message page; UI fields %zs/%zS/%zD/%zF render a static Advice. Ui::showMessage stores static text pointers, normal redraw is row-wise; no active measurement or automatic adjustment. Tool change is blocked during a scan, but after success host tool and profile commands can be admitted before page expiry. Profile edit is similarly scan-guarded. New scan failure and terminal lock use their existing dedicated messages; emergency page overrides normal rows. Physical screw movement, new build surface, changes in heater history, and same-ID profile replacement cannot be inferred from slot/tool IDs.

Proposed narrow context contract: publish one **last-scan snapshot**, not continuously valid proof or authorization. Capture current fit/temperature/slot/tool on the measurement path, not resample the temperature at display time or rebuild from mutable stored offset after S0/partial learning. Invalidate/hide old result for a new scan, failed/aborted measurement and mismatching selected tool/profile; no extra hot-path invalidation hooks in unrelated modules. For physical adjustment, a new observation is required; don't advertise an ongoing safe state. Explicitly label the estimate/result as scan-derived and provisional. Request only advisory-specific lifecycle hunks if required (ZOffsetScan initialization/discard and dedicated rendering). Review actual rendered 16x4/20x4 screens and host outputs; exercise new scan after valid result, failed save, terminal stop, stale-at-measurement vs stale-at-display, T0/T1 and profile selection, S0 and partial learning, same-slot changes and post-adjustment re-observation. Avoid a separate shared UI lifecycle state machine or scanning/heating side effects. Keep single canonical displacement and status/context; measure linked costs rather than promising four saved bytes once context is added.

## Before the first mesh

Current ZOS explicitly requires a readable measured positive-slot profile; no safe pre-mesh one-point entry path exists. Initial commissioning therefore stays conditional on the original mechanical checks and a verified usable geometry; if a full scan hits its reach limit, distinguish unsuccessful/unknown geometry from a proven contradiction. Do not bypass the missing-profile admission or synthesize missing points. A new measurement path or changing HBS output ownership requires separate scope release. Manufacturer instructions supply context for CU-065 documentation; do not make those numbers new firmware limits. No production code change or firmware CI in this preparation.

## Pending decision

0032 hunk release requested on #176. Propose bounded arithmetic with explicit unknown/provisional status, plus discrete action feasibility only for known adjustment quantum/alignment; no new numerical thermal, force, geometric or screw limits. If a concrete new operating limit or v2 half-turn policy is required, submit to owner first. Complete actual-source candidate regression and full CI after release. 
