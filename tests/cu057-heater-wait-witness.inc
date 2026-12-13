// CU-057 operational wait-abort acceptance and independent thermal controls.
// Included in the canonical actual-source thermal replay. The full terminal
// motion owner and cancellation output have separate actual-source witnesses.
// All raw samples go through the existing ADC conversion, controller, grants,
// watchdog handshake and cooperative wait. No simulated sensor fault is used
// to terminate the plateau witnesses; bed/M116 fixture cancellation is explicit.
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
