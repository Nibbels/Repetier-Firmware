// CU-057 operational wait-abort acceptance and independent thermal controls.
// Included in the canonical actual-source thermal replay. The full terminal
// motion owner and cancellation output have separate actual-source witnesses.
// Phase tests drive ADC conversion, controller and grants directly. The wait
// tests also run the cooperative scheduler and watchdog handshake. No sensor fault is used
// to terminate the plateau witnesses; bed/M116 fixture cancellation is explicit.
    } else if (!std::strncmp(name, "cu057-entry-", 12)) {
        // Independent limits in C. Exercise the real setters, calibrated
        // samples and PID, including sub-count duty rounded down to zero.
        const unsigned channel = unsigned(name[12] - '0');
        assert(channel < NUM_TEMPERATURE_LOOPS);
        auto& h = *tempController[channel];
        for (auto* t : tempController) t->setTargetTemperature(0);
        auto& raw = temperatureAdcValues[h.adcIndex()];
        raw = 300;
        service();
        const float initial = h.currentTemperatureC;
        const float inner = initial + 19, outer = initial + 20;
        assert(inner - initial == 19 && outer - initial == 20);
        // The monitor uses integer demand. In the current PWM frame,
        // one count is masked out, two counts give the first high slice.
        struct Probe { float gain; unsigned demand, highSlices; };
        const Probe probes[] = {{0.01f, 0, 0}, {0.075f, 1, 0}, {0.11f, 2, 1}, {20, 255, 128}};
        for (float target : {initial - 20, initial - 19.5f, initial - 19, initial,
                             std::nextafter(inner, initial), inner, std::nextafter(inner, outer),
                             initial + 19.5f, std::nextafter(outer, inner), outer,
                             std::nextafter(outer, outer + 1)}) {
            for (const auto& probe : probes) {
                h.setTargetTemperature(0);
                h.pidPGain = probe.gain;
                h.pidIGain = 0.01f;
                assert(h.setTargetTemperature(target));
                assert(!h.isDecoupleFull() && !h.isDecoupleHold());
                service();
                assert(h.readingFresh() && h.currentTemperatureC == initial);
                const float error = target - initial;
                const auto duty = HAL::outputDuty(channel);
                assert(duty == (error > 0 ? probe.demand : 0));
                unsigned high = 0;
                for (unsigned slice = 0; slice < 128; ++slice) {
                    pwmSlice();
                    high += pins[channel] == HIGH;
                }
                assert(high == (error > 0 ? probe.highSlices : 0));
                assert(h.isDecoupleFull() == (error > 19 && duty > 0));
                assert(h.isDecoupleHold() == (std::fabs(error) <= 19));
                if (h.isDecoupleFull() || h.isDecoupleHold()) assert(h.lastDecoupleTest == now);
            }
        }

        // At fixed +19.5 C the integral raises a sub-count request to one.
        // Neither phase starts until the first positive output.
        h.setTargetTemperature(0);
        h.pidPGain = 0.04f;
        h.pidIGain = 0.02f;
        h.pidDGain = 6; // First ADC increment briefly takes duty back to zero.
        const float target = initial + 19.5f;
        assert(h.setTargetTemperature(target));
        if (std::strstr(name, "-wrap")) now = UINT32_MAX - 5000;
        for (unsigned pass = 1; pass <= 6; ++pass) {
            service();
            // The first pass has no PID history after off.
            assert(!HAL::outputDuty(channel) && !h.isDecoupleFull() && !h.isDecoupleHold());
        }
        service();
        const millis_t started = now;
        assert(HAL::outputDuty(channel) == 1 && h.isDecoupleFull() && h.lastDecoupleTest == started);
        // Three small ADC steps in 9 s reach Hold with <1 C total rise.
        // A return to the entry gap must neither restart Full nor rearm Hold.
        for (unsigned pass = 1; pass <= 220; ++pass) {
            raw = 300 + (pass <= 90 ? pass / 30 : 0);
            assert(h.setTargetTemperature(target));
            service();
            assert(h.readingFresh() && !Printer::heatingInhibited());
            assert(h.isDecoupleFull() == (pass < 90) && h.isDecoupleHold() == (pass >= 90));
            if (pass == 30) assert(!HAL::outputDuty(channel));
            if (pass < 90) assert(h.lastDecoupleTest == started && h.lastDecoupleTemp == initial);
            if (pass == 90) assert(target - h.currentTemperatureC <= 19 && h.currentTemperatureC - initial < 1);
            if (pass >= 90 && pass <= 210) assert(h.lastDecoupleTest == started + 9000);
            if (pass == 211) assert(h.lastDecoupleTest == now - 11000);
        }

        // A fresh Hold after retargeting must accept exactly 20 C drift.
        // The next raw count outside the corridor still needs confirmation.
        raw = 305;
        assert(h.setTargetTemperature(outer));
        service();
        assert(h.isDecoupleHold());
        raw = 300;
        for (unsigned pass = 1; pass <= 121; ++pass) service();
        assert(h.isDecoupleHold() && h.lastDecoupleTest == now - 11000);
        assert(h.targetTemperatureC - h.currentTemperatureC == 20);
        --raw;
        for (unsigned pass = 1; pass <= 20; ++pass) {
            service();
            assert(h.isDecoupleHold() && !Printer::heatingInhibited());
        }
        service();
        const auto& fault = ThermalEmergency::faultLedger().first();
        assert(fault.cause == ThermalEmergency::Cause::HoldFailure && fault.channel == channel);
        assert(fault.evidence.deltaC < -20 && fault.evidence.threshold == 20);
        allOff();
    } else if (!std::strncmp(name, "cu057-cross-", 12)) {
        // A slow handoff can coincide with a pending Full failure. The
        // elapsed window is checked before deciding the next phase.
        const unsigned channel = unsigned(name[12] - '0');
        assert(channel < NUM_TEMPERATURE_LOOPS);
        auto& h = *tempController[channel];
        for (auto* t : tempController) t->setTargetTemperature(0);
        auto& raw = temperatureAdcValues[h.adcIndex()];
        raw = 300;
        now = UINT32_MAX - 10500;
        service();
        const float initial = h.currentTemperatureC;
        const float target = initial + 19.5f;
        assert(h.setTargetTemperature(target));
        service();
        const millis_t started = now;
        const unsigned arrival = std::strstr(name, "-130") ? 130 : 131;
        for (unsigned pass = 1; pass <= arrival; ++pass) {
            assert(h.isDecoupleFull() && h.lastDecoupleTest == started);
            if (pass == arrival) raw += 3;
            service();
        }
        assert(h.readingFresh() && target - h.currentTemperatureC <= 19 && h.currentTemperatureC - initial < 1);
        if (arrival == 130) {
            assert(!Printer::heatingInhibited() && h.isDecoupleHold() && h.lastDecoupleTest == now);
            for (unsigned pass = 0; pass < 145; ++pass) service();
            assert(!Printer::heatingInhibited() && h.isDecoupleHold());
        } else {
            const auto& fault = ThermalEmergency::faultLedger().first();
            assert(fault.cause == ThermalEmergency::Cause::NoRise && fault.channel == channel);
            assert(fault.evidence.windowMs == 13100 && fault.evidence.deltaC < 1);
            allOff();
        }
    } else if (!std::strncmp(name, "cu057-rise-", 11)) {
        // A real retarget from one gap value to another earns a new Full
        // window. Repeats and slow progress still short of Hold do not.
        const unsigned channel = unsigned(name[11] - '0');
        assert(channel < NUM_TEMPERATURE_LOOPS);
        auto& h = *tempController[channel];
        for (auto* t : tempController) t->setTargetTemperature(0);
        auto& raw = temperatureAdcValues[h.adcIndex()];
        raw = 300;
        if (std::strstr(name, "-wrap")) now = UINT32_MAX - 11000;
        service();
        const float initial = h.currentTemperatureC;
        assert(h.setTargetTemperature(initial + 19.5f));
        for (unsigned pass = 0; pass < 50; ++pass) service();
        assert(h.isDecoupleFull() && h.lastDecoupleTest == now - 4900);
        const float target = initial + 20;
        assert(h.setTargetTemperature(target) && !h.isDecoupleFull() && !h.isDecoupleHold());
        service();
        const millis_t started = now;
        for (unsigned pass = 1; pass <= 131; ++pass) {
            assert(h.readingFresh() && HAL::outputDuty(channel) > 0);
            assert(h.isDecoupleFull() && !h.isDecoupleHold() && h.lastDecoupleTest == started);
            if (pass % 40 == 0) ++raw;
            if (pass % 10 == 0) assert(h.setTargetTemperature(target));
            service();
            assert(Printer::heatingInhibited() == (pass == 131));
        }
        const auto& fault = ThermalEmergency::faultLedger().first();
        assert(fault.cause == ThermalEmergency::Cause::NoRise && fault.channel == channel);
        assert(fault.evidence.windowMs == 13100 && now - started == 13100);
        assert(fault.evidence.deltaC > 0 && fault.evidence.deltaC < 1 && fault.evidence.threshold == 1);
        assert(fault.evidence.targetC == target && target - fault.evidence.measuredC > 19);
        allOff();
    } else if (!std::strncmp(name, "cu057-", 6)) {
        using Mode = TemperatureController::WaitMode;
        using Cause = ThermalEmergency::Cause;
        for (auto* t : tempController) t->setTargetTemperature(0);
        stride = 100; // one fresh ADC publication and thermal service per visit
        const bool noRise = !std::strcmp(name, "cu057-no-rise");
        const bool slowBed = !std::strcmp(name, "cu057-slow-bed");
        const bool bedWait = !std::strcmp(name, "cu057-plateau-bed") || slowBed;
        const bool pauseWait = !std::strcmp(name, "cu057-plateau-pause");
        const bool allWait = !std::strcmp(name, "cu057-plateau-all");
        const bool gap = !std::strcmp(name, "cu057-phase-gap");
        const bool cooling = !std::strcmp(name, "cu057-cooling");
        const bool coolingStalled = !std::strcmp(name, "cu057-cooling-stalled");
        const bool wrap = !std::strcmp(name, "cu057-plateau-wrap");
        auto& heater = (bedWait || allWait) ? bed : c;
        temperatureAdcValues[heater.adcIndex()] = (noRise || slowBed) ? 102 :
                                                 (cooling || coolingStalled) ? 410 : 300;
        if (wrap) now = UINT32_MAX - 150000;
        service();
        assert(heater.readingFresh());
        const float initial = heater.currentTemperatureC;
        const float target = noRise ? 100.0f : slowBed ? initial + 55.0f :
                             gap ? initial + 19.5f :
                             (cooling || coolingStalled) ? initial - 35.0f : initial + 12.0f;
        assert(target >= 33 && target <= heater.maximumTargetC());
        heater.setTargetTemperature(target);
        assert(heater.targetTemperatureC == target && heater.pidCalibrationValid());
        if (allWait) {
            // The other active heater is ready throughout. M116 must still
            // wait for the plateau heater, until the fixture cancels it.
            c.setTargetTemperature(c.currentTemperatureC);
            // Room temperature is passive, so use a genuine active target.
            temperatureAdcValues[c.adcIndex()] = 300;
            service();
            c.setTargetTemperature(c.currentTemperatureC);
            assert(c.heatingRequested() && c.withinTargetTolerance(2));
        }
        const millis_t started = now;
        if (gap) {
            // First valid pass must arm Full even at +19.5 C. Confirm the
            // original window survives every fresh sample until the trip.
            duringWait = [] {
                if (visits == 1) return;
                auto& h = extruder[0].tempControl;
                if (visits == 2) {
                    std::printf("CU057 entry: error %.3f, duty %u, full %u, hold %u\n",
                                double(h.targetTemperatureC - h.currentTemperatureC),
                                unsigned(HAL::outputDuty(0)), unsigned(h.isDecoupleFull()),
                                unsigned(h.isDecoupleHold()));
                    std::fflush(stdout);
                }
                assert(h.readingFresh() && HAL::outputDuty(0) > 0);
                assert(h.isDecoupleFull() && !h.isDecoupleHold() && "positive +19.5 C must arm Full");
                assert(now - h.lastDecoupleTest == (visits - 1) * 100);
            };
        } else if (slowBed) {
            // ~0.12 C/s nominal raw slope; each 12 s window has six
            // raw increments. This is a synthetic healthy slow-heating
            // control, not a measured physical RFx000 heat-up curve.
            duringWait = [] {
                if (visits % 20 == 0) ++temperatureAdcValues[bed.adcIndex()];
            };
        } else if (cooling) {
            duringWait = [] {
                if (visits % 2 == 0) --temperatureAdcValues[extruder[0].tempControl.adcIndex()];
            };
        } else if (bedWait || pauseWait || allWait) {
            // No firmware timeout for these paths. At 300.1 s verify they
            // are still waiting with a valid active target, then inject
            // an explicit operator-style cancellation at 300.2 s.
            duringWait = [] {
                if (visits == 3001) {
                    const auto& h = Printer::pause.owned ? extruder[0].tempControl : bed;
                    assert(h.readingFresh() && h.heatingRequested());
                    assert(!h.withinTargetTolerance(4) && !Printer::heatingInhibited());
                }
                if (visits == 3002) {
                    if (Printer::pause.owned) Printer::pause.reheating = false;
                    else bed.setTargetTemperature(0);
                }
            };
            Printer::pause.owned = pauseWait;
        }
        if (pauseWait)
            assert(heater.waitForTargetTemperature(Mode::PauseResume) == TemperatureController::WaitResult::Cancelled);
        else if (allWait)
            waitForTemperatures();
        else if (bedWait) {
            GCode current{};
            waitForBed(&current);
        } else
        {
            GCode current{};
            waitForHotend(&current);
        }

        const millis_t elapsed = now - started;
        std::printf("CU057 %s: %u ms, %u visits, initial %.3f C, target %.3f C, measured %.3f C, duty %u, fault %u, full %u, hold %u\n",
                    name, unsigned(elapsed), visits, double(initial), double(target),
                    double(heater.currentTemperatureC), unsigned(HAL::outputDuty(heater.pwmIndex)),
                    unsigned(ThermalEmergency::faultLedger().first().cause),
                    unsigned(heater.isDecoupleFull()), unsigned(heater.isDecoupleHold()));
        if (noRise || gap) {
            // First service at 100 ms, strict >12 s, eleventh fault at +13.1 s.
            assert(elapsed == 13200 && visits == 132);
            const auto& first = ThermalEmergency::faultLedger().first();
            assert(first.cause == Cause::NoRise && first.channel == heater.pwmIndex);
            assert(first.evidence.windowMs == 13100 && first.evidence.admittedDuty > 0);
            assert(first.evidence.threshold == 1 && first.evidence.deltaC == 0);
            assert(first.evidence.targetC == target && first.evidence.measuredC == initial);
            assert(Printer::heatWaitCalls == 1 && !Printer::heatWaitStops);
            assert(!Printer::printJob.heatWaitEmergency() && !Printer::idleStatus.schedules);
            allOff();
        } else if (slowBed || cooling) {
            assert(heater.readingFresh() && heater.withinTargetTolerance(2));
            assert(!Printer::heatingInhibited() && heater.targetTemperatureC == target);
            assert(!Printer::heatWaitCalls && Printer::idleStatus.schedules == 1);
            if (slowBed) assert(elapsed > 300000 && elapsed < 600000);
            else assert(elapsed < 60000);
        } else {
            assert(std::fabs(heater.currentTemperatureC - target) > 4);
            assert(heater.readingFresh());
            if (bedWait || pauseWait || allWait) {
                assert(elapsed == 300200 && visits == 3002);
                if (pauseWait) {
                    // Pause still returns its typed cancellation to its own
                    // caller; it does not enter the G-code abort adapter.
                    assert(!Printer::pause.isReheating() && heater.targetTemperatureC == target);
                    assert(!Printer::heatingInhibited() && !Printer::printJob.commandsBlocked());
                    assert(!Printer::heatWaitCalls && !Printer::idleStatus.schedules);
                } else {
                    assert(Printer::targetBeforeHeatWaitCut[heater.pwmIndex] == 0);
                    assertHeatWaitAbort();
                }
            } else {
                // Preserve the exact old timeout/phase witness, now observed
                // immediately before the operational terminal cut.
                assert(elapsed == 300100 && visits == 3001);
                assert(Printer::targetBeforeHeatWaitCut[heater.pwmIndex] == target);
                if (coolingStalled) {
                    assert(!Printer::fullBeforeHeatWaitCut[heater.pwmIndex] && !Printer::holdBeforeHeatWaitCut[heater.pwmIndex]);
                    assert(!Printer::dutyBeforeHeatWaitCut[heater.pwmIndex]);
                } else {
                    assert(Printer::holdBeforeHeatWaitCut[heater.pwmIndex] && Printer::dutyBeforeHeatWaitCut[heater.pwmIndex] > 0);
                }
                assertHeatWaitAbort();
            }
            if (!pauseWait) {
                // Fresh sensor/control passes cannot release the terminal
                // owner. Real setters continue to reject positive requests.
                for (unsigned pass=0; pass<3; ++pass) {
                    for (auto* t : tempController) t->setTargetTemperature(80);
                    service();
                    assertHeatWaitAbort();
                }
            }
        }
        // Test teardown, never part of the production wait path.
        for (auto* t : tempController) t->setTargetTemperature(0);
