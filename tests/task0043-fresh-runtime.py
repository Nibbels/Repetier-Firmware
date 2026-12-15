"""Actual fresh SenseOffset service with the installed ADC and output owners.

Supplied machine/temperature inputs are explicit. Real controller, driver,
minimum, E admission, coupled Z publication and physical Z correction bodies
execute here. This is a host behavior gate, not linked ISR timing or hardware
pressure calibration. The older physical motion/home suites remain required.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    begin = source.index(first)
    return source[begin:source.index(last, begin + len(first))]


def replace(source, old, new):
    assert source.count(old) == 1, (old, source.count(old))
    return source.replace(old, new, 1)


def fragments(tests, firmware):
    read = lambda name: (firmware / name).read_text()
    pressure = section(read("PressureFeatures.cpp"), "namespace {", "void handleStrainGaugeFeatures(")
    # Independent counters at the actual numerical consumption/result sites.
    pressure = replace(pressure, "            const auto decision = controller.observe(",
                       "            DriverWitness::consume(sample.startedAtMs, sample.readAtMs, sample.sequence);\n"
                       "            ++acceptedConversions;\n            const auto decision = controller.observe(")
    pressure = replace(pressure, "            if (decision.completed) {",
                       "            if (decision.completed) {\n                ++completedDecisions;\n                if (!decision.increment) ++zeroDecisions;")
    pressure = replace(pressure, "uint32_t lastDigitSampleAt;\n", "")
    device = (tests / "strain-gauge-device.h").read_text()
    device = replace(device, "struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };\n", "")
    device = replace(device, "        adc.nextResult = -2000 + static_cast<int16_t>(adc.triggers.size());",
                     "        adc.nextResult = suppliedPressure;")
    device = replace(device, "        adc.triggers.push_back(now);",
                     "        adc.triggers.push_back(now);\n        DriverWitness::trigger(now);")
    device = replace(device, "void TwiTransfer::service(uint32_t) {",
                     "void TwiTransfer::service(uint32_t) {\n    assert(interruptsEnabled);\n    if (duringDriver) duringDriver();")
    gauge = read("StrainGauge.cpp")
    gauge = replace(gauge, "void StrainGauge::publish(uint32_t now) {",
                    "void StrainGauge::publish(uint32_t now) {\n    if (duringPublication) duringPublication();")
    gauge = replace(gauge, "    history_[next] = {startedAt_, now, ++sequence_, static_cast<int16_t>(raw)};",
                    "    history_[next] = {startedAt_, now, ++sequence_, static_cast<int16_t>(raw)};\n"
                    "    DriverWitness::publish(startedAt_, now, sequence_);")
    # Retain the former adc-commit effect-site interruption matrix against the
    # installed begin/driver/finish owner, without its generated controller.
    for old, new in (
        ("void StrainGauge::publish(uint32_t now) {", "void StrainGauge::publish(uint32_t now) {\n    driverCut(1);"),
        ("            publish(now);", "            publish(now);\n            driverCut(2);"),
        ("        const uint8_t command = startConversion;", "        driverCut(3);\n        const uint8_t command = startConversion;"),
        ("            triggered_ = true;", "            triggered_ = true;\n            driverCut(4);"),
        ("        transfer_.service(now);", "        transfer_.service(now);\n        driverCut(6);"),
    ):
        gauge = replace(gauge, old, new)
    steps = read("StepExecutor.cpp")
    base = section(steps, "            if (doESteps) {", "        if (move->isXMove()) {")
    # The final brace closes the enclosing isEMove branch, supplied by caller.
    base = "    if (move->isEMove()) {\n" + base
    motion = read("Motion.h")
    methods = section(motion, "    inline bool isXPositiveMove()", "    inline bool isNoMove()")
    methods += section(motion, "    inline bool isWarmUp() const", "    inline uint8_t getWaitForXLinesFilled()")
    methods += section(motion, "    inline void fixStartAndEndSpeed()", "    inline bool isEndSpeedFixed()")
    z = read("ZMotion.cpp")
    thermal = read("TemperatureControl.cpp")
    fragments = {
        "fresh-service.inc": pressure,
        "fresh-command.inc": section(read("Commands.cpp"), "void Commands::serviceStrainGauge()", "static void serviceThermalEmergency()"),
        "fresh-device.inc": device,
        "strain-gauge-firmware.inc": gauge[gauge.index("namespace {"):],
        "fresh-base.inc": base,
        "fresh-activation.inc": section(steps, "void StepExecutor::initializeQueuedPath(", "uint32_t StepExecutor::finishQueuedSegment("),
        "fresh-slot-flags.inc": section(motion, "constexpr int FLAG_WARMUP", "enum DirectMovePhase"),
        "fresh-slot-methods.inc": methods,
        "fresh-z.inc": section(z, "void ZMotion::configureTravel(", "#ifdef __AVR__\nuint32_t ZMotion::correctionRetryAt()")
            + section(z, "int32_t ZMotion::stepCorrection()", "bool ZMotion::balanceOpposingCorrection("),
        "fresh-cmp.inc": section(read("BedMesh.cpp"), "void recalculateZCompensation(", "void WorkingBedMesh::clearWorking()"),
        "fresh-thermal.inc": section(thermal, "static bool validTemperatureSample(", "static void stopAllHeaters()")
            + section(thermal, "namespace {\n// Foreground-only metadata", "void Printer::clearHeaterTargets()"),
        "fresh-lifecycle.inc": section(read("Printer.cpp"), "void Printer::beginSenseOffsetSelection()", "void Printer::disableCMPnow(bool wait)"),
        "fresh-direct.inc": section(motion, "    static void reserveDirectMove(", "    static void prepareDirectMove(")
            .replace("    static void reserveDirectMove(", "void PrintLine::reserveDirectMove(", 1),
        "fresh-direct-phases.inc": section(motion, "enum DirectMovePhase", "enum class GuardedStop"),
        "fresh-profile.inc": section(read("BedMeshStorage.h"), "void WorkingBedMesh::abandonProfile()", "bool WorkingBedMesh::loadSector(")
            + section(read("BedMeshStorage.h"), "bool WorkingBedMesh::saveProfileOffset(", "bool WorkingBedMesh::setManualOffset(")
            + section(read("BedMeshStorage.h"), "bool WorkingBedMesh::adjustManualOffset(", "bool WorkingBedMesh::foldManualOffset("),
        "fresh-pressure-stop.inc": "static void applyPressureStopDecision(PressureProtection::StopDecision decision) {\n"
            + section(read("PressureFeatures.cpp"), "    const bool blocked = decision == PressureProtection::StopDecision::LimitExceeded;", "\n}") + "\n}\n",
        "fresh-pressure-type.inc": section(read("PressureProtection.h"), "    enum class StopDecision", "\n"),
    }
    fragments["fresh-command.inc"] = replace(fragments["fresh-command.inc"],
        "    const uint8_t events = Printer::strainGauge.service(now, mode);",
        "    DriverWitness::beginCall();\n    const uint8_t events = Printer::strainGauge.service(now, mode);\n    driverCut(5, events);")
    return fragments


def main(adc_cuts=False):
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    read = lambda name: (firmware / name).read_text()
    files = fragments(tests, firmware)
    pressure = files["fresh-service.inc"]
    control = read("SenseOffsetControl.h")
    mutations = [
        ("selected", pressure, control, files["fresh-thermal.inc"], None),
        ("omit-eligible-thermal-recheck", replace(pressure,
             "before.eligible && senseThermalReady(HAL::timeInMilliseconds())",
             "before.eligible"),
         control, files["fresh-thermal.inc"], "ineligible boundary admitted a trigger"),
        ("reuse-zero-demand", pressure,
         replace(replace(control, "        observation_ = Observation::Collecting;\n        positiveSteps_ = 0;",
                         "        observation_ = Observation::Collecting;"),
                 "        observation_ = Observation::Idle;\n        positiveSteps_ = 0;\n        return valid;",
                 "        observation_ = Observation::Idle;\n        return valid;"),
         files["fresh-thermal.inc"], "old zero-decision demand was reused"),
        ("started-is-confirmed", replace(pressure, "if (events & StrainGauge::Confirmed)", "if (events & StrainGauge::Started)"),
         control, files["fresh-thermal.inc"], "unconfirmed trigger submission authorized positive demand"),
        ("pre-call-debt", replace(replace(replace(pressure, "int32_t demandStartBalance;", "int32_t demandStartBalance;\nint32_t staleEndBalance;"),
             "    return {controller.positiveStepsLocked(), eligible};", "    staleEndBalance = Printer::extrusionOutput.nominalBalanceLocked();\n    return {controller.positiveStepsLocked(), eligible};"),
             "            endBalance = Printer::extrusionOutput.nominalBalanceLocked();", "            endBalance = staleEndBalance;"),
         control, files["fresh-thermal.inc"], "reverse output during final driver call escaped outer debt endpoint"),
        ("zero-gap-history", replace(pressure, "controller.hasNumericHistory() && !controller.confirmedLocked()",
                                    "controller.collectingLocked() && !controller.confirmedLocked()"),
         control, files["fresh-thermal.inc"], "conversion gap retained an old partial or completed-zero half-window"),
        ("lower-taken-at-end", replace(pressure, "        controller.expectOffsetLocked(Printer::zOffset.effectiveSteps());",
                                      "        controller.expectOffsetLocked(Printer::zOffset.effectiveSteps());\n        Printer::senseOffsetMinimum.takeResetLocked();"),
         control, files["fresh-thermal.inc"], "Lower arriving during foreground reset was erased"),
        ("skip-z-publication", pressure, replace(control, "        expectedOffset_ = effectiveSteps;\n        zStage_ = ZStage::Publish;",
                                                "        expectedOffset_ = effectiveSteps;\n        zStage_ = ZStage::Apply;"),
         files["fresh-thermal.inc"], "rounded-same-step logical offset skipped actual CMP publication"),
        ("overwrite-old-thermal-age", pressure, control,
         replace(files["fresh-thermal.inc"], " || now - reading.publishedAt > TemperatureReading::displayMaxAgeMs\n", "\n"),
         "fresh converted metadata concealed expiry of the old converted reading"),
        ("adc-age-before-lock", replace(replace(pressure,
             "                InterruptProtectedBlock lock;\n                // Elapsed age, authorization and S publication",
             "                // Elapsed age, authorization and S publication"),
             "                const bool authorized = controller.takeObservationLocked();",
             "                InterruptProtectedBlock lock;\n                const bool authorized = controller.takeObservationLocked();"),
         control, files["fresh-thermal.inc"], "cached ADC age expired before the final S publication lock"),
        ("omit-final-queued-rate", replace(pressure,
             "                    && StepExecutor::queuedMotionMoving()) {",
             "                    ) {"),
         control, files["fresh-thermal.inc"], "zero queued rate with pending E escaped final commit"),
        ("omit-dirty-footer-revoke", replace(pressure,
             "        // begin may have observed settlement after taking NumericDirty while\n"
             "        // the interrupt's CallInterrupted bit remained. Close that Fresh gate.\n"
             "        controller.revokeObservationLocked();\n",
             "        if (controller.serviceCleanLocked()) controller.revokeObservationLocked();\n"),
         control, files["fresh-thermal.inc"], "dirty call retained its earlier settlement timestamp"),
        ("omit-failed-footer", replace(pressure,
             "        || (events & StrainGauge::Failed) || !senseContextLocked()) {",
             "        || !senseContextLocked()) {"),
         control, files["fresh-thermal.inc"], "failed or interrupted service admitted a successor"),
        ("terminal-before-lock", replace(replace(pressure,
             "    return !Printer::printJob.machineFaulted() && !HAL::heaterLeaseFault()",
             "    return !HAL::heaterLeaseFault()"),
             "    return Printer::printJob.isPrinting()",
             "    return !Printer::printJob.machineFaulted() && Printer::printJob.isPrinting()"),
         control, files["fresh-thermal.inc"], "failed or interrupted service admitted a successor"),
    ]
    with TemporaryDirectory(prefix="rfx-task0043-fresh-runtime-") as temporary:
        build = Path(temporary)
        for name, source in files.items():
            (build / name).write_text(source)
        if adc_cuts:
            outputs = []
            for capacity in (8, 1):
                for wrap in (False, True):
                    header = replace(read("StrainGauge.h"), "    static constexpr uint8_t historyCapacity = 8;",
                                     f"    static constexpr uint8_t historyCapacity = {capacity};")
                    if wrap:
                        header = replace(header, "    uint16_t sequence_ = 0;", "    uint16_t sequence_ = UINT16_MAX - 8;")
                    (build / "StrainGauge.h").write_text(header)
                    executable = build / "adc-cuts"
                    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                                    "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                                    str(tests / "task0043-fresh-runtime.cpp"), "-o", str(executable)], check=True)
                    outputs.append(subprocess.check_output([str(executable), "adc-cuts"], cwd=build, timeout=30))
            assert all(output == outputs[0] for output in outputs), "history/sequence changed actual service-cut admission"
            print(outputs[0].decode(), end="")
            print("ADC cuts: identical 8/1 history plus spare and sequence wrap; 576 actual-driver/context cases PASS")
            # A numeric reset alone can still accumulate ten samples while
            # admitting the interrupted old acquisition. Require the new
            # source witness, not a later numeric mismatch, to reject it.
            numeric_only = section(control, "    void revokeObservationLocked() {", "    bool takeObservationLocked() {")
            (build / "SenseOffsetControl.h").write_text(replace(control, numeric_only,
                "    void revokeObservationLocked() { resetWindow(); }\n"))
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                            str(tests / "task0043-fresh-runtime.cpp"), "-o", str(executable)], check=True)
            rejected = subprocess.run([str(executable), "adc-cuts"], cwd=build, capture_output=True, text=True, timeout=30)
            assert rejected.returncode == -6 and "ADC sample crossed an interrupted driver enclosure" in rejected.stderr, rejected.stderr
            print("ADC cuts: numeric-reset-only early readmission rejected by independent sample witness PASS")
            return
        for name, service, controller, conversion, expected in mutations:
            (build / "fresh-service.inc").write_text(service)
            (build / "SenseOffsetControl.h").write_text(controller)
            (build / "fresh-thermal.inc").write_text(conversion)
            executable = build / "fresh-runtime"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                            str(tests / "task0043-fresh-runtime.cpp"), "-o", str(executable)], check=True)
            result = subprocess.run([str(executable)], cwd=build, capture_output=True, text=True, timeout=30)
            if expected:
                assert result.returncode == -6 and expected in result.stderr, (name, result.returncode, result.stdout, result.stderr)
            else:
                assert result.returncode == 0, (result.stdout, result.stderr)
                print(result.stdout, end="")
        # These callback boundaries are independent of the numerical mutants.
        for name, filename, old, new, expected in [
            ("direct-reservation-aba", "fresh-direct.inc", "        Printer::senseOffsetControl.revokeObservationLocked();\n", "",
             "direct reservation/cancel ABA restored old observation"),
            ("manual-io-learning", "fresh-profile.inc", "        Printer::senseOffsetControl.suspendOffsetEditLocked();", "        (void)0;",
             "live SenseOffset learned while saved manual-transfer snapshot was in flight"),
            ("pressure-inhibit-aba", "fresh-pressure-stop.inc", "            Printer::senseOffsetControl.revokeObservationLocked();", "            (void)0;",
             "pressure inhibit/allow ABA restored old observation"),
        ]:
            (build / "fresh-service.inc").write_text(pressure)
            (build / "SenseOffsetControl.h").write_text(control)
            (build / "fresh-thermal.inc").write_text(files["fresh-thermal.inc"])
            (build / filename).write_text(replace(files[filename], old, new))
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                            str(tests / "task0043-fresh-runtime.cpp"), "-o", str(executable)], check=True)
            result = subprocess.run([str(executable)], cwd=build, capture_output=True, text=True, timeout=30)
            assert result.returncode == -6 and expected in result.stderr, (name, result.returncode, result.stdout, result.stderr)
            (build / filename).write_text(files[filename])
    print("fresh runtime: sixteen compiled demand/confirmation/debt/gap/Lower/Z/thermal/age/queued-rate/dirty-footer/failed-footer/terminal/direct/manual/pressure negative controls rejected PASS")


if __name__ == "__main__":
    main()
