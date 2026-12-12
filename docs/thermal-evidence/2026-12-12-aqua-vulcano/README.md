# Aqua / Vulcano — physical M105 evidence and heater-policy comparison, 12 December 2026

## Scope and acquisition

Owner-supplied physical measurements, explicitly selected for retention in Git documentation (not generated CI payloads). Both printers use approximately the RF1000/RF2000-size bed and the same heating-mat type, per owner. The larger RF2000v2 bed was NOT measured. Manufacturer-rated RF2000/v2 heater powers 450/560 W and the roughly proportional usable print areas motivate a common conservative stock-bed rule, not proven equal thermal capacitance, power per actual mat area or heating rate.

Both tests had the **part-cooling fan off**. This is NOT a statement that the hotend heatsink fan was off; its exact state was not supplied. These are unloaded heating/holding/cooling measurements, not a loaded print with filament flow or part-fan transitions. Cartridge ratings believed to be 40 W but unconfirmed. Support stock RFx000 beds only; support a broader hotend range, primarily these two and weaker cartridges (20–30 W including the suspected 25 W stock variant). No physical guarantee of reaching every target with every cartridge/fan combination. Firmware build, actual voltage/power, sensor type, PID gains, precise construction and cooling/ambient boundary conditions are not authenticated by M105.

- [m105.csv](m105.csv): 820 genuine unique temperature responses; actual receive timestamps, reported temperature, target, duty and remaining reported fields retained. No inferred rows or interpolation in the stored measurements.
- [target-events.csv](target-events.csv): seven actual observed target acknowledgements, including Aqua's short 122 C bed target before 100 C.
- [source-manifest.json](source-manifest.json): assignment and fragment inventory. Send M105 blocks are Vulcano; receive-only blocks Aqua, including within a mixed paste. Sort by printer and actual receive timestamp, remove identical overlapping records, reject conflicts. 1,598 original report occurrences, 778 duplicates removed; no conflicting same-printer/same-timestamp values. Reconstructed independently from original pastes and numerically identical to all 820 earlier normalized rows.
- [replay.mjs](replay.mjs): standalone Node offline comparative diagnostic; no new firmware/test admission dependency. Exact data column names and cold-start/retarget controls are asserted; an initial private diagnostic with wrong column indices was rejected and corrected, not a firmware or measured failure.

| Continuous observed block | Samples | Start | End |
|---|---:|---|---|
| Aqua | 393 | 21:29:05.844 | 21:36:10.104 |
| Vulcano heat/hold/early cooling | 224 | 21:23:16.596 | 21:27:18.683 |
| Vulcano later cooling | 203 | 21:34:06.049 | 21:37:51.668 |

Vulcano's 407.366 s missing interval is not reconstructed. Aqua includes actual cold start. Host receive times are not ADC/scheduler event times. Screenshot-only extra points, repeated OK/wait lines, duplicate fragments and unselected raw log bulk are not retained. The F field is preserved as reported, not interpreted as fan duty.

## Measured progress

Each row below is the minimum over 12.000 s windows starting at actual M105 samples. Require positive unchanged target and every included and bracketing sampled PWM at 255; interpolate only the end temperature between adjacent observations. This cannot prove continuous physical full power between reports.

| Printer / heater | Windows | Minimum gain (C/12 s) | Start temperature (C) | Start time |
|---|---:|---:|---:|---|
| Aqua hotend | 69 | 21.775 | 19.8 | 21:29:12.869 |
| Aqua bed | 108 | 5.383 | 82.8 | 21:30:59.228 |
| Vulcano hotend | 98 | 14.456 | 219.0 | 21:25:02.087 |
| Vulcano bed | 78 | 5.471 | 90.3 | 21:24:43.989 |

These curves have considerable margin to the existing 1 C/12 s requirement, for the observed stock-size beds and these hotends without part-fan load. Higher bed targets, RF2000v2, weaker cartridge cold starts and actual print disturbance remain unmeasured.

Last 30 s before the last reported positive target, arithmetic mean of observed PWM (not electrical power measurement): Aqua hotend 34.90%, bed 19.19%; Vulcano hotend 52.04%, bed 36.90%. At nominal 40 W these suggest approximately 14.0/20.8 W hotend hold power. A 25 W cartridge then has only about 11.0/4.2 W spare, and 20 W might not sustain the Vulcano condition. This is a scenario, not an authenticated cartridge rating, thermal specification, or guarantee. Fan transitions and extrusion can increase loss. In Aqua the bed duty continues decreasing while surrounding temperature rises; no settled loss coefficient for either bed is asserted.

Illustrative one-node loss model: with full-power rise s and positive passive cooling magnitude c at the same temperature, the slope at fraction f of original power would be f*(s+c)-c. Vulcano's observed 225–235 C slopes are roughly s=1.208, c=0.995 C/s. If original power is 40 W and all thermal conditions are identical, predicted 30/25/20 W rise is about 0.657/0.382/0.106 C/s, respectively (7.89/4.58/1.28 C per 12 s). Different thermal history, delays, voltage, fan and filament make this **only sensitivity**, not a physical minimum or permission to relax protection. In particular 20 W is already near the current criterion at that temperature in this simplified model.

Passive cooling slows sharply as the component approaches ambient. In the retained Vulcano late block (141.405 s from 57.3/62.7 C to 43.4/58.3 C, followed by further cooling to 38.9/55.2 C), the bed can cool less than 1 C per 12 s normally. No unconditional minimum cooling slope is supportable.

## Replayed source-derived rules

The pinned source comparison is [Task0032 CU057](../../../coordination/tasks/Task0032-cu057-heater-comparison.md). Exact inspected RFx000 source: e2a1b75b2bd776e4799c287cb45121d35152468e; accepted production predecessor 1ed9569943d63e1a2487bc4e4202c1c1925b1db5. This does not identify the firmware running on the measured printers.

Diagnostic algorithm: split intervals at gaps >3 s, interpolate only within contiguous observations, use held reported duty and observed target changes plus exact target acknowledgements. Sweep ten service phases for each observed block and heater (100 ms nominal RF/Repetier/Marlin service, 1 s Klipper service). Each rule sees 60 trajectories (3 blocks x 2 heaters x 10 offsets). These are source-informed policy models replaying prescribed curves, not upstream binaries, actual ADC samples, PID re-simulation or complete firmware/IRQ/fault response proofs. Count **first violated thermal predicate**, not actual terminal output cut. RF's existing additional fault confirmation remains outside the model. Old Repetier 1.0.4 sample config uses PID for both, 20 C control range, 30/300 s intervals. Repetier V2 configured example uses 12/12 s, 20 C variation and non-full-range PID control with 20 C control range as comparison settings, **not V2 universal defaults**. Marlin uses integer watch waypoints and separate 4/2 C lower bound; Klipper uses the actual approach/deficit pattern (nominal one-second observations, 120 budget, 5 C band, 2 C gain in 20/60 s).

| Policy | First violated predicates on measured curves |
|---|---|
| Existing RFx000 1 C/12 s, hold 20 C | 0/60 |
| RFx000 minimal candidate (Full admission above 19 instead of 20 C with positive duty; keep Hold entry and confirmation) | 0/60 |
| Repetier 1.0.4 sample PID 1 C/30 s hotend, 300 s bed | 0/60; **zero completed bed-rise or hold tests** due to long interval |
| Repetier V2 configured example | 0/60 |
| Marlin pinned defaults 2 C/40 or 60 s; hold 4/2 C, 40/20 s | 0/60 |
| Klipper defaults 2 C/20 or 60 s, deficit budget | 0/60 |

360 model trajectories, no violated predicates. These are overlapping phase offsets on just two physical printers, NOT 360 independent physical experiments. No real part-fan disturbance or heater failure was present. RFx000's modeled actual Full-window minima (distinct from the arbitrary sliding windows above) are Aqua hotend/bed 22.039/6.230 C, Vulcano hotend/bed 15.284/6.751 C.

### Negative and disturbance controls (synthetic)

Constant measured value at active target 250 C, maximum reported power, fresh plausible readings; run for 360 s or first violation:

| Temperature | Existing RF | Gap-only candidate | Repetier 1.0.4 sample hotend | V2 example | Marlin | Klipper |
|---|---|---|---|---|---|---|
| 20 C | 12.1 s | 12.1 s | 30.1 s | 12.1 s | 40 s | 21 s |
| 230.5 C | none | 12.1 s | none | 12.1 s | 40 s | 21 s |
| 238 C | none | none | none | 12.1 s | 40 s | 21 s |
| 247 C | none | none | none | none | none | none |

Times indicate modeled first violated predicate, not physical cut latency. The 230.5 C row reproduces the fresh 19–20 C admission gap; 238/247 C expose distinct unresolved safety corridor/wait-completion issues. At 247 C, RF's existing individual hotend wait fallback is separate from the relative observer; do not infer general bed/M116/pause deadline coverage from it. Neither the wider safety corridor nor the foreign heater monitor proves successful wait readiness. V2 example's actual mode depends on configuration; the above is not a universal V2 outcome.

After 20 s at 250 C, impose a rectangular downward deviation then restore immediately. This is a deliberately abstract stress trace, not a measured fan step or an assertion that such deviations are healthy.

| Undershoot x duration | RFx000 hold | Marlin hotend | Klipper |
|---|---|---|---|
| 3 C x 120 s | none | none | none |
| 6 C x 60 s | none | 40 s | none |
| 10 C x 10 s | none | none | none |
| 12 C x 20 s | none | none | 17 s |
| 15 C x 20 s | none | none | 11 s |
| 21 C x 5 s | 0.9 s | none | none |
| 21 C x 60 s | 0.9 s | 40 s | 7 s |

RF checks the wide symmetric corridor after its initial window, then roughly once per second; a failed check still needs the actual existing confirmation. Marlin monitors sustained low temperature, Klipper counts deficit below its 5 C lower band once per second. Example 15 C undershoot costs 10 units per observation, crosses 120 at the twelfth observation. Model samples include the instant the step begins, hence 11 s elapsed for 12 observations. The wider RF corridor tolerates ordinary smaller transient deviations but leaves moderate persistent undershoot undetected by relative Hold alone. None of these synthetic inputs authorizes a looser guard. A fan transition must not mask genuine thermal fault, reset an unrelated observation or revoke the independent heater lease. Do not copy upstream repeated-target rearming or false success on cooling wait exit.

### Other architecture: RepRapFirmware

Duet's [heater process model (M307)](https://docs.duet3d.com/User_manual/Reference/Gcodes/M307) estimates heating rate, delay and cooling coefficient, including optional part-fan influence, from measured response; [M570 heater fault detection](https://docs.duet3d.com/User_manual/Reference/Gcodes/M570) configures persistence/excursion (documented defaults 5 s/15 C). This is an interesting model-based approach but cannot be replayed as a complete guard from these M105 traces alone without identified model/parameters and source/runtime semantics. No full RRF pass is claimed. Marlin can optionally compensate for fan/filament load; no such feature or model is selected here. The other three sources and exact revisions are linked in the earlier comparison.

## Disposition for CU057

Keep existing 1 C / 12 s and 20 C relative guard as the **provisional comparison baseline**; no evidence here justifies reducing protection or replacing it with a much longer interval. Do not import PID-derived model, new EEPROM/settings, a parallel fault owner, or Klipper accumulator merely because they exist upstream. Minimal phase-admission repair is a concrete candidate (not merged production): preserve existing Hold entry/confirmation and equal-target behavior, give positive-duty fresh None at 19<error<=20 Full coverage. The sampled comparison supports it; actual-source baseline-failing and repaired witnesses, near-boundary healthy/hysteresis/retarget/rollover cases and exact four-image qualification remain mandatory.

The actual Part-Fan transition during hotend PID holding is not measured. Establish fan-off vs fan-on response at relevant temperatures and power ratings and evaluate persistent moderate deviations, high bed targets, stock v2 and safe controlled cooling separately; do not impose an arbitrary cooling slope. For weaker cartridges an unreachable target must terminate as an unmet request or existing real thermal fault, not quietly resume printing. Existing typed heat-wait and latched abort, host notifications, fresh ADC/absolute checks, heater leases, watchdog and safety acceptance unchanged. Do not conflate an operational failure to meet a target with sensor-fault diagnosis. General joint deadline and hardware qualification remain open.

Research/evidence only: no production change, new protection number, physical experiment by assistant, upstream full execution, global safety or release claim.
