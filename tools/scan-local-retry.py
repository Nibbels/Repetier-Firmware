#!/usr/bin/env python3
"""Compare same-XY HBS recovery after a fresh fine-floor veto.

Research-only actual caller/pressure/probe source extraction. The local
recovery is an injected candidate, not an installed firmware path.
"""
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
prior = runpy.run_path(str(ROOT / "tools/scan-caller-retry.py"))
replace = prior["replace"]


def instrument_probe(source):
    s = prior["instrument_probe"](source)
    s = replace(s, "    researchArm();", "    researchArm(baseline);")
    s = replace(s, "            ++researchVetoes;",
                "            ++researchVetoes;\n            researchLocalPending = researchLocal;")
    s = replace(s, "    const int16_t digits = gauge.correctedDigits(sample);",
        """    const int16_t digits = gauge.correctedDigits(sample);
    if (researchVerifying && contactOverload(digits, researchStartIdle)) {
        measurement.readFailed();
        return ScanAbort::DmsOverload;
    }""")
    return s


def instrument_hbs(s):
    s = replace(s, "    void retryHomeY();",
                "    bool researchTryLocalRetry(Phase next);\n    void retryHomeY();")
    s = replace(s, "void HeatBedScan::retryHomeY() {",
        """// Injected host-only candidate. Retry ownership remains with ScanSession.
bool HeatBedScan::researchTryLocalRetry(Phase next) {
    using namespace Calibration;
    if (!researchLocalPending)
        return false;
    if (!researchVerifying) {
        const long z = Printer::zMotion.scanSteps();
        if (!Printer::areAxisHomed() || PrintLine::hasLines() || PrintLine::directMoveActive() ||
            PrintLine::guardedAxisPosition(X_AXIS) != researchStartX ||
            PrintLine::guardedAxisPosition(Y_AXIS) != researchStartY ||
            z > researchStartZ) {
            researchLocalPending = false;
            ++researchFallbacks;
            return false;
        }
        researchLocalMove = true;
        const bool returned = z == researchStartZ || Calibration::moveZ(researchStartZ - z);
        researchLocalMove = false;
        if (!returned || scanSession.aborting())
            return true;
        assert(Printer::zMotion.scanSteps() == researchStartZ);
        researchVerifying = true;
        if (!std::strcmp(researchMode, "sensor-fault"))
            Printer::strainGauge.disconnected = true;
        return true;
    }

    // Do not call preparePoint or use unloadedBaseline recovery until
    // the old reference is checked. A genuine read/overload fault is fatal.
    short digits = 0;
    const auto result = scanPressure.average(digits, probeSettings().slowStepDelayMs);
    if (result == PressureResult::Pending)
        return true;
    if (scanSession.aborting())
        return true;
    researchVerifying = false;
    researchLocalPending = false;
    if (result != PressureResult::Stable ||
        abs(int32_t(digits) - researchStartIdle) > probeSettings().retryPressureDelta) {
        ++researchFallbacks;
        scanPressure.reset();
        return false; // original lift and homing recovery
    }
    if (!scanSession.consumeRetry()) {
        scanSession.requestAbort(ScanAbort::StepDeltaOutOfRange);
        return true;
    }
    ++researchLocalCount;
    // Same physical frame: retain the previous validated point guard.
    // The existing one-second wait and complete new baseline are retained.
    phase_ = next;
    lastCheckMs_ = HAL::timeInMilliseconds();
    return true;
}

void HeatBedScan::retryHomeY() {
    if (researchTryLocalRetry(Phase::RetryMeasureBaseline))
        return;""")
    return replace(s, "void HeatBedScan::thermalRetryHomeY() {",
        """void HeatBedScan::thermalRetryHomeY() {
    if (researchTryLocalRetry(Phase::ThermalRetryMeasureBaseline))
        return;""")


def fixture(s):
    s = prior["fixture"](s, True)
    s = replace(s, "bool injectNoise = false,",
        """bool researchLocal = std::getenv("RFX_CALLER_LOCAL") != nullptr;
bool researchLocalPending = false, researchLocalMove = false, researchVerifying = false;
long researchStartZ = 0, researchStartX = 0, researchStartY = 0;
short researchStartIdle = 0;
unsigned researchLocalCount = 0, researchFallbacks = 0, researchFailedLift = 0;
unsigned long researchZTravel = 0, researchXYTravel = 0;
bool injectNoise = false,""")
    s = replace(s, "void researchArm() {",
        """void researchArm(short baseline) {
    researchStartZ = Printer::zMotion.scanSteps();
    researchStartX = Printer::xyMotor[X_AXIS];
    researchStartY = Printer::xyMotor[Y_AXIS];
    researchStartIdle = baseline;""")
    s = replace(s, "int16_t probeDigits() {\n    researchPulseReading",
        """int16_t probeDigits() {
    if (researchVerifying && !std::strcmp(researchMode, "restore-shift"))
        return researchStartIdle + 40;
    if (researchVerifying && !std::strcmp(researchMode, "restore-overload"))
        return researchStartIdle - 8000;
    researchPulseReading""")
    s = replace(s, "    assertCellNotPublishedBeforeRetreat(distance);",
        """    assertCellNotPublishedBeforeRetreat(distance);
    if (researchLocalMove) {
        assert(distance > 0 && Printer::zMotion.scanSteps() + distance == researchStartZ);
        assert(Printer::xyMotor[X_AXIS] == researchStartX && Printer::xyMotor[Y_AXIS] == researchStartY);
        if (!std::strcmp(std::getenv("RFX_CALLER_PULSE"), "lift-fault")) {
            ++researchFailedLift;
            Printer::zMotion.position += distance / 2;
            Calibration::scanSession.requestAbort(ScanAbort::EndstopProtection);
            return false;
        }
    }
    researchZTravel += std::abs(distance);""")
    s = replace(s, "    cartesianPlanner.steps[X_AXIS]+=dx;cartesianPlanner.steps[Y_AXIS]+=dy;",
        """    assert(!researchVerifying && !researchLocalMove);
    researchXYTravel += std::abs(dx) + std::abs(dy);
    cartesianPlanner.steps[X_AXIS]+=dx;cartesianPlanner.steps[Y_AXIS]+=dy;""")
    # Earlier full caller fixture assumes every veto goes through homing.
    s = replace(s, "homedXY == 3 + researchVetoes && homedZ == homedXY",
                "homedXY == 3 + researchVetoes - researchLocalCount && homedZ == homedXY")
    s = replace(s, "homedXY == 2 + researchVetoes && homedZ == homedXY",
                "homedXY == 2 + researchVetoes - researchLocalCount && homedZ == homedXY")
    # Extra revisit of first cell only if a false-stop retry rehomed.
    s = replace(s, "assert(gridVisits[x][y] == ((x == 0 && y == 1) || (x == 9 && y == 0) ? 2 : 1));",
        """assert(gridVisits[x][y] == (((x == 0 && y == 1) || (x == 9 && y == 0)) ? 2u :
            (x == 0 && y == 0) ? 1u + researchVetoes - researchLocalCount : 1u));""")
    s = replace(s, '    if (researchMode && !std::strcmp(researchMode,"persistent") && researchCap) {',
        """    std::printf("local ticks=%u adc=%u vetoes=%u local=%u fallback=%u homedY=%u homedZ=%u zTravel=%lu xyTravel=%lu saved=%d abort=%u\\n",
        ticks, Printer::strainGauge.conversionsStarted(), researchVetoes, researchLocalCount,
        researchFallbacks, homedXY, homedZ, researchZTravel, researchXYTravel, meshSaved, unsigned(aborted));
    if (researchMode && (!std::strcmp(researchMode, "lift-fault") ||
                         !std::strcmp(researchMode, "sensor-fault") ||
                         !std::strcmp(researchMode, "restore-overload"))) {
        const bool liftFault = !std::strcmp(researchMode, "lift-fault");
        const auto expected = liftFault ? ScanAbort::EndstopProtection :
            !std::strcmp(researchMode, "restore-overload") ? ScanAbort::DmsOverload : ScanAbort::DmsUnavailable;
        assert(aborted == expected && researchVetoes == 1 && researchChecked == 1);
        assert(!meshSaved && !meshPrepared && !completed && !researchLocalCount && !researchFallbacks);
        assert(homedXY == 1 && homedZ == 1 && xyMoveCount == 2);
        assert(researchFailedLift == unsigned(liftFault));
        return 0;
    }
    if (researchMode && !std::strcmp(researchMode,"persistent") && researchCap) {
        if (researchLocal)
            assert(researchLocalCount == Calibration::heatBedScanRetries && !researchFallbacks);
""")
    s = replace(s, "    if (finalNoise)\n        assert(finalRetryObserved",
        """    if (researchMode && !std::strcmp(researchMode, "restore-shift"))
        assert(researchFallbacks == 1 && !researchLocalCount);
    if (researchLocal && researchMode && (!std::strcmp(researchMode, "once") ||
                                          !std::strcmp(researchMode, "thermal")))
        assert(researchLocalCount == 1 && !researchFallbacks);
    if (finalNoise)
        assert(finalRetryObserved""")
    return s


def main():
    with TemporaryDirectory(prefix="rfx-local-retry-") as directory:
        root = Path(directory)
        shutil.copytree(ROOT / "Repetier", root / "Repetier")
        shutil.copytree(ROOT / "tests", root / "tests")
        for path, transform in (("Repetier/ScanProbe.cpp", instrument_probe),
                                ("Repetier/HeatBedScan.cpp", instrument_hbs),
                                ("tests/heat-bed-scan.cpp", fixture)):
            file = root / path
            file.write_text(transform(file.read_text()))
        runner = root / "tests/heat-bed-scan.py"
        source = runner.read_text()
        source = source[:source.index('        if sys.argv[1:] == ["--traverse"]:')]
        cases = [(s,p,mode) for s,p in (("standard",""),("standard","once"),
                    ("defer-grid100","once"),("pla","thermal")) for mode in (0,1,2)]
        cases += [("standard","persistent",m) for m in (1,2)]
        cases += [("standard",p,2) for p in ("restore-shift","lift-fault","sensor-fault","restore-overload")]
        source += """
        for scenario, pulse, mode in %r:
            env = dict(os.environ)
            if pulse: env["RFX_CALLER_PULSE"] = pulse
            if mode: env["RFX_CALLER_CAP"] = "1"
            if mode == 2: env["RFX_CALLER_LOCAL"] = "1"
            print("CASE", scenario, pulse, mode, flush=True)
            result = subprocess.run([str(executable), scenario, "timed"], env=env,
                                    text=True, capture_output=True, timeout=30)
            print(result.stdout, end="", flush=True)
            if result.returncode:
                raise RuntimeError(result.stderr)
""" % cases + '\nif __name__ == "__main__":\n    main()\n'
        runner.write_text(source)
        subprocess.run([sys.executable, "-u", str(runner)], check=True)


if __name__ == "__main__":
    main()
