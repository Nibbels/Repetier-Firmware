# CU057 — upstream heater protection comparison

## Scope and finding — 12 December 2026

Owner-requested source comparison of Repetier, Marlin and Klipper. **The inspected ordinary heater guards use configured progress/time/corridor rules, not limits derived from PID gains. RFx000 has not yet selected a general near-target or cooling convergence bound.** The comparison informs the existing bounded CU057 investigation; it selects no new firmware constants, controller, deadline or recovery policy.

RFx000 was read at Main `41ba6fdcc71325902254d7e6e903ce6c53492601`, a documentation successor of accepted firmware `1ed9569943d63e1a2487bc4e4202c1c1925b1db5`. This is a source review only: no new replay, upstream execution, AVR measurement, physical experiment or CI qualification is claimed. Source-derived counterexamples below are explicitly distinguished from the already maintained RFx000 witnesses. Downloaded upstream sources are not committed.

## Pinned primary sources

| Project / inspected line | Exact revision | Relevant primary files |
|---|---|---|
| RFx000 Main | `41ba6fdcc71325902254d7e6e903ce6c53492601` | [TemperatureControl.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/41ba6fdcc71325902254d7e6e903ce6c53492601/Repetier/TemperatureControl.cpp), [Extruder.h](https://github.com/Nibbels/Repetier-Firmware/blob/41ba6fdcc71325902254d7e6e903ce6c53492601/Repetier/Extruder.h), [Configuration.h](https://github.com/Nibbels/Repetier-Firmware/blob/41ba6fdcc71325902254d7e6e903ce6c53492601/Repetier/Configuration.h) |
| Repetier master, identifying as 1.0.4 | `7cb3741323ba45537eceb4d54e99b1cbdedf2739` | [Extruder.cpp](https://github.com/repetier/RepetierFirmware/blob/7cb3741323ba45537eceb4d54e99b1cbdedf2739/src/ArduinoAVR/Repetier/Extruder.cpp), [Extruder.h](https://github.com/repetier/RepetierFirmware/blob/7cb3741323ba45537eceb4d54e99b1cbdedf2739/src/ArduinoAVR/Repetier/Extruder.h), [sample configuration](https://github.com/repetier/RepetierFirmware/blob/7cb3741323ba45537eceb4d54e99b1cbdedf2739/src/ArduinoAVR/Repetier/Configuration.h) |
| Repetier dev2 | `5f8bba857b0a17ed757063e2952897ef9dbed303` | [heatManager.h](https://github.com/repetier/RepetierFirmware/blob/5f8bba857b0a17ed757063e2952897ef9dbed303/src/Repetier/src/drivers/heatManager.h), [heatManager.cpp](https://github.com/repetier/RepetierFirmware/blob/5f8bba857b0a17ed757063e2952897ef9dbed303/src/Repetier/src/drivers/heatManager.cpp) |
| Marlin bugfix-2.1.x, development snapshot | `e7f30d6958f0f6fdb6abc2e59687c5f8fba67431` | [Configuration_adv.h](https://github.com/MarlinFirmware/Marlin/blob/e7f30d6958f0f6fdb6abc2e59687c5f8fba67431/Marlin/Configuration_adv.h), [temperature.h](https://github.com/MarlinFirmware/Marlin/blob/e7f30d6958f0f6fdb6abc2e59687c5f8fba67431/Marlin/src/module/temperature.h), [temperature.cpp](https://github.com/MarlinFirmware/Marlin/blob/e7f30d6958f0f6fdb6abc2e59687c5f8fba67431/Marlin/src/module/temperature.cpp) |
| Klipper master | `9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247` | [verify_heater.py](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/klippy/extras/verify_heater.py), [heaters.py](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/klippy/extras/heaters.py) |

The exact files were retrieved through the GitHub connector. Official explanatory pages, checked separately, are [Repetier V2 heater configuration](https://docfirmwarev2.repetier.com/config/heater_and_cooler/), [Marlin thermal protection](https://marlinfw.org/docs/features/thermal_protection.html) and [Klipper heater verification](https://www.klipper3d.org/Config_Reference.html#verify_heater). Live documentation can differ from a pinned source revision; the code above controls this comparison.

## What RFx000 actually has

| Existing rule | Scope / limitation |
|---|---|
| Minimum rise 1 C; common observation period 12,000 ms | Regular Full/NoRise observation. Evaluation requires elapsed time strictly greater than the period and existing fault confirmation; 12 s is not a universal shutdown deadline. |
| Hold deviation 20 C; fresh Hold admission within 19 C | Relative protection, separate from print readiness. A fresh None state at positive error in `(19,20] C` with positive duty can enter neither phase. An already active Full observation survives this interval. |
| Fresh active-target readiness within 2 C; pause within 4 C | Does not itself detect a persistent plateau outside readiness. |
| Existing hotend G-code wait limit greater than 300,000 ms | An established operational fallback; no corresponding new bed, pause or M116 limit has been selected. |
| Fresh ADC grants, expiring output/progress permissions, absolute faults and terminal cut | Independent safety layers; they are not derived from PID settling time and are not replaced by this comparison. |

Autotune estimates Ku/Tu from measured relay cycles and computes P/I/D using the selected tuning profile. It does not update the regular NoRise/Hold constants or derive a general wait deadline. Its own fixed heat-up checks (20 s hotend / 60 s bed for 1 C) belong to autotune, not the regular 12-second observer.

PID gains describe control response; by themselves they do not prove a minimum physical temperature slope for every heater power, thermal mass, sensor delay, ambient condition, fan/load disturbance and target. Measured response can inform later qualification, but a successful tune at one operating point is not that whole envelope.

## Comparison of ordinary thermal monitoring

All numerical values below are from the pinned upstream configuration or defaults, **not selected RFx000 limits**.

| Firmware | Heat-up observation | Target-hold observation | Useful idea / limit |
|---|---|---|---|
| Repetier 1.0.4 | 1 C per configured period; checked-in sample 30 s extruder / 300 s bed | Sample absolute deviation 20 C | Simple separate monitor; the same fresh-admission 19/20 C gap exists in the sample topology. |
| Repetier V2 | 1 C per configured decouple period | Configured absolute deviation, checked by the sampled base heat manager | Explicit off/rising/holding/cooling assignment at target admission; the cooling phase has no minimum cooling-rate guard here. |
| Marlin | 2 C in 40 s hotend / 60 s bed, with the final waypoint clipped to the hold boundary | Below target minus 4 C for 40 s hotend; below target minus 2 C for 20 s bed | Heat-up and hold use the same handoff boundary. This is one-sided undershoot monitoring, not an absolute settling band. |
| Klipper | 2 C gain in 20 s hotend / 60 s bed during approach | Default lower boundary target minus 5 C; accumulated deficit budget 120 | Evaluates both deficit magnitude and persistence. Successful progress can continue for many windows; the budget is not a total heat-up timer. |

### Marlin: common boundary, with two contracts not to copy

HeaterWatch stores a next waypoint equal to the smaller of current temperature plus the required increase and target minus the protection margin. When the watch period expires, reaching the waypoint arms the next window or ends the heat-up watch if the common handoff boundary has been reached. Failing the waypoint invokes the heating-failure path. The runaway state machine enters Stable at that same boundary. The actual implementation uses integer Celsius arguments in HeaterWatch, so nominal increments are not a continuous-precision physical rate proof.

Identical effective targets still restart the upstream heat-up watch through the public setters. RFx000 already preserves its observation in that situation; copying those resets would regress it. Marlin's runaway state separately resets on actual target change.

The examined cooling-wait escape stops waiting when cooling is too slow, then can return ordinary success without proving target readiness. RFx000 must retain the distinction between Reached, Cancelled and Unmet and its accepted full-abort handling. A foreign wait-loop exit is not automatically an acceptable RF result.

### Klipper: deficit budget and independent wait readiness

At nominal one-second intervals, the verifier adds the amount below the lower allowed temperature boundary to its error counter. It does not multiply by actual elapsed time: the exact quantity is deficit per observation, approximately degree-seconds under regular service. Default 120 is neither a 120-second deadline nor a 120 C temperature limit. During approach, successful gain milestones reset the counter and renew the gain window; a failed gain window exits approach before the accumulated-error fault is evaluated on a subsequent low-temperature observation.

For PID waits, readiness separately requires absolute error at most 1 C and absolute filtered temperature slope at most 0.1 C/s. These are fixed constants, not formulas from Kp/Ki/Kd; the slope reuses an existing measured PID signal.

**Source-derived counterexample, not an executed test:** with target 200 C and a steady plausible 197 C reading, the default verifier accepts proximity to target, but PID wait readiness remains false. An above-target cooling plateau also is not a low-temperature deficit. Thus this monitor alone cannot close CU057's wait-convergence obligation.

Klipper's separate 3-second MCU output-update permission is another layer, not a thermal-rise bound. Its Python observer runs on the host. A small logical state does not establish an AVR Flash, SRAM or timing cost for our firmware.

## Physical measurement follow-up — 12 December 2026

The owner supplied Aqua/Vulcano M105 evidence with Part-Fan OFF, both RF1000/RF2000-size beds and the same mat type; estimated 40 W cartridges are unconfirmed. [Physical evidence, complete normalized rows, target events, reproducible diagnostic and limitations](../../docs/thermal-evidence/2026-12-12-aqua-vulcano/README.md). The larger RF2000v2 bed was not measured. All six source-derived observers (including the narrow gap-only candidate) show zero violated predicates on 60 sampled trajectories each; old Repetier's 300-s bed period has no completed check. Synthetic plateaus and disturbance controls expose differences, but actual Part-Fan/load and weaker-cartridge tests remain absent. Keep existing numerical protection baseline, qualify the narrow phase repair first; do not import new deadline, PID model or foreign hold numbers without demonstrated need. No firmware change or new release claim.

## Consequences for the existing CU057 investigation

1. **Keep the bounded phase-coverage investigation first.** Cover None/Full/Hold and the existing 19/20 C boundary without erasing Hold hysteresis or fault confirmation. Compare both inherited and Marlin-style handoff logic against positive/zero duty, fresh constant/slow input, identical targets, real retargets and rollover. This source comparison is not approval of a new constant or a particular patch.
2. **Evaluate request completion separately.** Use the existing candidate comparison in [CU057](../cleanup/CU-057.md): a goal-aware fresh progress window versus a justified bound from initial error and an established lower progress requirement. Both need near-target, active-cooling and shared G-code/pause/M116 semantics. Do not equate wider safety tolerance with Ready or create a synthetic thermal fault from an unmet request.
3. **Use the simplest qualified observer.** Marlin's common boundary and bounded waypoint are promising. Consider a Klipper-like deficit budget only if concrete disturbance/plateau cases justify its extra policy and state. If selected, specify units, elapsed-time treatment, saturation and resets explicitly. Do not add a competing PID controller, a second terminal latch or separate timeout heuristics per caller.
4. **Preserve positive controls and existing abort ownership.** The maintained synthetic slow-bed trace succeeds after more than 300 s; normal cooling, legitimate load transients, fresh readiness and repeat-target protection must remain valid. Preserve both host cancellation messages and the permanent motion/heating lock until deliberate restart. Passive cooling to at most 33 C with warmer ambient retains its existing explicitly open-wait contract; no blanket new cooling timeout is chosen here.
5. **Qualify the eventual change at its real scope.** Actual-source negative and healthy-control cases come before the exact four-board build/resource/timing gates on the selected composition. Physical operating limits remain distinct from synthetic replay evidence. This research does not close global 0032/0039 timing, Task0036, hardware or release obligations and does not change Task0044 planner ownership.

Current accepted abort implementation, existing witness limitations and next scope remain in [Task0032 CU057 heat-wait](Task0032-cu057-heatwait.md). The research supports an independent, inexpensive monitor structure; it supplies no universal PID-derived physical thresholds.
