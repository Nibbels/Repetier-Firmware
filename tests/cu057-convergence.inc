// CU057: distinguish demand, wait readiness and an actual thermal fault.
// Synthetic fresh input with the real PID, grant, scheduler and wait paths.
// The fixtures prescribe temperature independently of output, not a plant.
    } else if (!std::strcmp(name, "convergence-heat-after-ready") ||
               !std::strcmp(name, "convergence-heat-after-wait")) {
        // A wait-only observer is already gone when a later load arrives.
        // Prescribed inputs, no assumption about why the reading is flat.
        for (auto* t : tempController) t->setTargetTemperature(0);
        const bool delayed = std::strstr(name, "-after-wait");
        setMeasuredTemperature(0, delayed ? 245 : 250);
        if (delayed) {
            now = UINT32_MAX - 200;
            stride = 100;
            duringWait = [] {
                // At 247 C the G-code wait must still own the request.
                assert(visits <= 5);
                if (visits == 2) setMeasuredTemperature(0, 247);
                if (visits == 5) setMeasuredTemperature(0, 250);
            };
        }
        service();
        GCode heat{250, true, 0};
        waitForHotend(&heat);
        assert(visits == (delayed ? 5u : 0u) && !Printer::heatWaitCalls);
        assert(Printer::idleStatus.schedules == 1 && c.targetTemperatureC == 250);
        service();
        assert(c.isDecoupleHold() && c.withinTargetTolerance(2));
        setMeasuredTemperature(0, 247);
        for (unsigned pass = 0; pass < 6000; ++pass) service();
        assert(c.readingFresh() && c.isDecoupleHold() && !c.withinTargetTolerance(2));
        assert(c.withinTargetTolerance(4) && c.targetTemperatureC == 250);
        assert(HAL::outputDuty(0) >= 254 && !Printer::heatingInhibited());
        std::printf("CU057 after ready: 600 s at %.3f C, target 250, duty %u, Hold active\n",
                    double(c.currentTemperatureC), unsigned(HAL::outputDuty(0)));
        // A further decline beyond the corridor still belongs to Hold.
        setMeasuredTemperature(0, 228);
        for (unsigned pass = 0; pass < 22 && !Printer::heatingInhibited(); ++pass) service();
        assert(ThermalEmergency::faultLedger().first().cause == ThermalEmergency::Cause::HoldFailure);
        assert(!Printer::heatWaitCalls);
        allOff();
    } else if (!std::strncmp(name, "convergence-", 12)) {
        using Mode = TemperatureController::WaitMode;
        using Result = TemperatureController::WaitResult;
        for (auto* t : tempController) t->setTargetTemperature(0);
        stride = 100;
        now = UINT32_MAX - 10000;
        const bool cooling = std::strstr(name, "-cool");
        const bool waitAll = std::strstr(name, "-all");
        const bool slow = std::strstr(name, "-slow");
        const bool control = std::strstr(name, "-control");
        const bool hotend = !slow || std::strstr(name, "-hotend");
        auto& h = hotend ? c : bed;
        temperatureAdcValues[h.adcIndex()] = 300;
        service();
        const float initial = h.currentTemperatureC;
        const float target = initial + (cooling ? (slow ? -12 : -3) : 3);
        assert(h.setTargetTemperature(target));
        service();
        assert(h.readingFresh() && h.isDecoupleHold() && !h.withinTargetTolerance(2));
        assert(h.withinTargetTolerance(4) == !(cooling && slow));
        assert((HAL::outputDuty(h.pwmIndex) == 0) == cooling);
        if (waitAll) {
            temperatureAdcValues[c.adcIndex()] = 300;
            service();
            assert(c.setTargetTemperature(c.currentTemperatureC));
        }
        const millis_t started = now;
        GCode command{};
        if (control) {
            // No wait owner. Do not infer a 300 s guard on an ordinary target.
            for (unsigned pass = 0; pass < 6000; ++pass) service();
            assert(h.readingFresh() && h.targetTemperatureC == target && h.isDecoupleHold());
            assert(!h.withinTargetTolerance(2) && HAL::outputDuty(0) == 254);
            assert(!Printer::heatingInhibited() && !ThermalEmergency::faultLedger().active());
        } else if (std::strstr(name, "-pause")) {
            // The identical 3 C error meets pause tolerance.
            Printer::pause.owned = true;
            assert(h.waitForTargetTemperature(Mode::PauseResume) == Result::Reached);
            assert(visits == 1 && h.readingFresh() && !Printer::heatWaitCalls);
            assert(Printer::idleStatus.schedules == 1);
        } else if (!slow) {
            waitForHotend(&command);
            assert(now - started == 300100 && Printer::holdBeforeHeatWaitCut[0]);
            assert(Printer::dutyBeforeHeatWaitCut[0] == (cooling ? 0 : 254));
            assertHeatWaitAbort();
        } else {
            if (cooling) {
                // One raw step every 8 s, close to the observed late bed
                // slope. Same prescribed input for both callers, not a
                // measured active cooling command or a hotend model.
                duringWait = [] {
                    assert(visits <= 3680);
                    for (auto* heater : tempController) {
                        if (!heater->heatingRequested() || heater->withinTargetTolerance(2)) continue;
                        assert(heater->readingFresh() && !HAL::outputDuty(heater->pwmIndex));
                        if (visits % 80 == 0) --temperatureAdcValues[heater->adcIndex()];
                    }
                };
            } else {
                // No change for 20 s, then one count every 10 s.
                duringWait = [] {
                    assert(visits <= 700);
                    if (visits > 200 && visits % 100 == 0) ++temperatureAdcValues[bed.adcIndex()];
                };
            }
            if (hotend) {
                waitForHotend(&command);
                assert(now - started == 300100 && Printer::holdBeforeHeatWaitCut[0]);
                assert(!Printer::dutyBeforeHeatWaitCut[0] && Printer::targetBeforeHeatWaitCut[0] == target);
                assert(h.currentTemperatureC < initial && h.currentTemperatureC > target + 2);
                assertHeatWaitAbort();
            } else {
                if (waitAll) waitForTemperatures();
                else waitForBed(&command);
                assert(cooling ? (visits == 3280 || visits == 3680) : visits == 700);
                assert(h.readingFresh() && h.withinTargetTolerance(2) && h.targetTemperatureC == target);
                if (waitAll) assert(c.readingFresh() && c.withinTargetTolerance(2));
                else assert(Printer::idleStatus.schedules == 1);
                assert(!Printer::heatWaitCalls && !Printer::heatingInhibited());
            }
        }
        std::printf("CU057 %s: %u ms, measured %.3f, target %.3f, duty %u, abort %u\n",
                    name, unsigned(now - started), double(h.currentTemperatureC),
                    double(target), unsigned(HAL::outputDuty(h.pwmIndex)), Printer::heatWaitStops);
