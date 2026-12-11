# Thermal cache cadence and learning-only freshness — Task0043 (2026-12-10)

## Question and acceptance

Can SenseOffset require the controller's 100ms control-reading age continuously throughout a 500ms observation block, without rejecting otherwise healthy thermal operation? Compare the existing 150ms diagnostic age, not a new heater authorization. The current temperature-control-replay.py display-service-phase and reading-freshness cases already prove the age distinction for real source. The new private test extends the question to a continuous learning interval and explicitly guards the process context.

Actual TemperatureController class, validTemperatureSample, sampleForControl, configureSensor and cachedReadingFresh extracted from Extruder.h / TemperatureControl.cpp; the converted reading, raw batch availability/timestamp and invalidatePidCalibration effects supplied. Use the existing TemperatureReading and TemperatureAdcDomain headers, and actual target/calibration/fault/temperature band predicates. No second temperature converter, no change to safety. The 2C tolerance, 200C target and active hotend fixture are comparison premises, not a chosen material-dependent limit or a new firmware setting. A passive target is deliberately ineligible in this comparison. The actual existing target setters/pause ABA and temperature conversion/lease/protection tests remain independently required.

Nominal schedule follows existing display-service-phase: Timer0 compare-B every 256us, millis update every four ticks, temperature tick every 391 compare-B visits, 32 ADC conversions per channel. Model 2/3/4 channels and all 64/96/128 raw rotation phases; no extra delay or alternating immediate and 63-tick (16.128ms) late temperature service. Each run 12000 ticks (3.072s), stable supplied temperature. Neither actual linked ISR/service response nor physical temperature measured. Independently compute reading age from the converted batch timestamp; assert actual control and diagnostic accessors match their exact inclusive 100/150ms boundaries.

## Local result

C++11/O2/Wall/Wextra/Werror/UBSan/no-recover; exact maintained runner blob 116bfc0a0d848e6cdbf4eb86e0bb0f3acf418c2c. Recompiled successfully directly from #2724 canonical original 16398694712; all source pins match Git after removing the build-generated initial #line directive:

- Extruder.h b4bd575627d101b35b48a4dd2799da337eceba66, TemperatureControl.cpp edfbec8bcb62927b4975d5db6b171d3a60c142c1
- TemperatureReading.h 648ad1d4c2a5cd3308079fea49b7a892a535bc40, TemperatureAdcDomain.h e6c1498c1249c751817b5c994aba365e408165a1, HAL.cpp eeb91bc6832adbbfd78f2cbeb6fc0b106facbdd1
- Configuration.h 9df947fdfd1577db15b6fc8851582df794441809, RFx000Defaults.h 6f1f86b448d0e61232e37b327ebb6813fc22cd0f, BedTemperatureLimit.h 797aceda560c9659272f80fc209b6a06fc9e275c, PidPower.h 2e94e2a62ee4c200a19323347ace627fe9bf32df

576 nominal schedule cases: 0/576 have a continuous 500ms control-age-valid interval; longest 199424us. 576/576 have a continuous diagnostic-age-valid interval; longest 3072000us (full observation). Maximum converted batch age 149ms. 22 directed expiry/wrap/invalid publication/no-known-raw/sensor reconfiguration/target/calibration/defect/decouple/band/cutoff controls PASS. Four locally compiled negative variants rejected: using strict control age for the diagnostic comparison, ignoring expiry, removing calibration check, removing tolerance check. Hosted execution pending.

## Disposition and remaining obligations

Do not use the 100ms heater-control cache age as an always-true learning-window requirement: the nominal schedule alone disproves useful 500ms coverage. The existing diagnostic-age metadata is a promising low-cost *learning-only* age candidate, not an authorization to change heater grants, safety freshness, thermal thresholds or extrusion admission. The 150ms age is not a linked worst-case service guarantee. A missing/invalid converted reading must invalidate learning; a raw publication alone cannot renew it. Sticky target/thermal invalidation at the real writer/temperature-service boundary (including hidden ABA, terminal and lease fault), actual first-layer/owner/physical-settlement gates, and final commit checks still need composition; selected-hotend vs other fitted heater/bed scope and temperature band remain design questions. Preserve independent protection semantics. No new retained controller state selected, no hardware or production authorization, no generated payload committed.
