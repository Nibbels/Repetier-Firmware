#!/usr/bin/env python3
"""Replay a fine-descent veto through actual HBS/ZOS callers.

Temporary copies of the existing canonical fixtures; no firmware edit.
A one-shot force offset is injected in free space and disappears after
coarse contact is declared. A persistent challenge repeats at each fresh
point baseline. Motion is still instantaneous in these fixtures.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def replace(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)


def instrument_probe(s):
    s = replace(s, "    idleDigits_ = baseline;",
                "    researchArm();\n    idleDigits_ = baseline;")
    s = replace(s, """    if (digits > contactMax_ || digits < contactMin_)
        return ProbeProgress::Done;""", """    if (digits > contactMax_ || digits < contactMin_) {
        if (!fine) {
            researchCoarseZ = currentZ;
            if (researchArmed && researchPulseReading) {
                researchArmed = false;
                ++researchPulses;
            }
        }
        return ProbeProgress::Done;
    }""")
    s = replace(s, "    if (!moveZ(RMath::max(-static_cast<long>(step), limit - currentZ)))",
        """    long floor = limit;
    if (fine && researchCap) {
        floor = RMath::max(floor, researchCoarseZ + long(probeSettings().slowApproachSteps));
        if (currentZ <= floor) {
            ++researchVetoes;
            return travelLimit(ScanAbort::StepDeltaOutOfRange);
        }
    }
    if (fine) researchMaxFine = RMath::max(researchMaxFine,
        researchCoarseZ - currentZ);
    if (!moveZ(RMath::max(-static_cast<long>(step), floor - currentZ)))""")
    return s


def fixture(s, hbs):
    s = '#include <cstdlib>\n' + s
    s = replace(s, "int16_t probeDigits() {", """// Research-only state, separate from the controller.
const char* researchMode = std::getenv("RFX_CALLER_PULSE");
bool researchCap = std::getenv("RFX_CALLER_CAP") != nullptr;
bool researchArmed = false, researchPulseReading = false;
unsigned researchPulses = 0, researchVetoes = 0, researchChecked = 0;
long researchCoarseZ = 0, researchMaxFine = 0;
void researchArm() {
    researchArmed = researchMode && (!researchPulses || !std::strcmp(researchMode, "persistent"));
    RESEARCH_THERMAL
}
int16_t probeDigits() {
    researchPulseReading = researchArmed && Printer::zMotion.scanSteps() <= RESEARCH_THRESHOLD;
    if (researchPulseReading)
        return RESEARCH_IDLE - 50;""".replace("RESEARCH_THERMAL",
            'if (researchMode && !std::strcmp(researchMode, "thermal") && !meshPrepared) researchArmed = false;' if hbs else "")
        .replace("RESEARCH_THRESHOLD", "-60" if hbs else "(budgetPhysical ? -1400 : -60)")
        .replace("RESEARCH_IDLE", "500" if hbs else "(budgetPhysical ? budgetIdle : 500)"))
    # The canonical HBS mock counts homing but does not restore XY.
    # This additional challenge exercises the actual retry's relative return.
    if hbs:
        # researchMode is declared after the mock home function.
        s = replace(s, "    if (y)\n        ++homedXY;",
            """    if (y)
        ++homedXY;
    if (std::getenv("RFX_CALLER_PULSE")) {
        if (x) xyMotor[X_AXIS] = cartesianPlanner.steps[X_AXIS] = 0;
        if (y) xyMotor[Y_AXIS] = cartesianPlanner.steps[Y_AXIS] = 0;
    }""")
        s = replace(s, "    assert(!timed || mode == HeatBedScanMode::Standard);",
                    "    assert(!timed || mode == HeatBedScanMode::Standard || researchMode);")
        s = replace(s, "        heatBedScan.tick();\n        if (finalNoise && meshPrepared",
            """        heatBedScan.tick();
        if (researchVetoes != researchChecked) {
            assert(researchVetoes == researchChecked + 1);
            ++researchChecked;
            assert(Calibration::scanSession.aborting() || Calibration::scanSession.retriesRemaining());
            if (!meshPrepared) {
                const auto x = Printer::xyMotor[X_AXIS] / 100 + 1;
                const auto y = Printer::xyMotor[Y_AXIS] / 100 + 1;
                assert(workingMesh.entry(x,y) == 0 || workingMesh.entry(x,y) == BedMesh::missingScanPoint);
            } else {
                assert(!thermalOffsets);
            }
            assert(!meshSaved);
        }
        if (finalNoise && meshPrepared""")
        s = replace(s, "    if (traverse.failedLift) {",
            """    if (researchMode && !std::strcmp(researchMode,"persistent") && researchCap) {
        assert(researchPulses == Calibration::heatBedScanRetries + 1);
        assert(researchVetoes == researchPulses && researchChecked == researchVetoes);
        assert(aborted == ScanAbort::StepDeltaOutOfRange && !meshPrepared && !meshSaved && !completed);
        std::printf("research ticks=%u adc=%u pulses=%u vetoes=%u homedY=%u homedZ=%u maxFine=%ld saved=%d\\n",
            ticks, Printer::strainGauge.conversionsStarted(), researchPulses, researchVetoes,
            homedXY, homedZ, researchMaxFine, meshSaved);
        return 0;
    }
    if (traverse.failedLift) {""")
        s = replace(s, "assert(thermalOffsets == 1 && warmupMessages == 4 && homedXY == 3 && homedZ == 3);",
            """assert(thermalOffsets == 1);
            if (!researchMode) assert(warmupMessages == 4 && homedXY == 3 && homedZ == 3);
            else assert(homedXY == 3 + researchVetoes && homedZ == homedXY);""")
        s = replace(s, "assert(!thermalOffsets && !warmupMessages && homedXY == 2 && homedZ == homedXY);",
            "assert(!thermalOffsets && !warmupMessages && homedXY == 2 + researchVetoes && homedZ == homedXY);")
        s = replace(s, '    std::printf("Heat bed scan replay passed (%s, %u ticks)\\n", argv[1], ticks);',
            '''    if (researchMode || researchCap)
        std::printf("research ticks=%u adc=%u pulses=%u vetoes=%u homedY=%u homedZ=%u maxFine=%ld saved=%d\\n",
            ticks, Printer::strainGauge.conversionsStarted(), researchPulses, researchVetoes,
            homedXY, homedZ, researchMaxFine, meshSaved);
    std::printf("Heat bed scan replay passed (%s, %u ticks)\\n", argv[1], ticks);''')
    else:
        s = replace(s, "        handleScanWorkTasks(true);",
            """        handleScanWorkTasks(true);
        if (researchVetoes != researchChecked) {
            assert(researchVetoes == researchChecked + 1);
            ++researchChecked;
            assert(!corrected && !reported);
            assert(workingMesh.entry(4,4) == -100);
        }""")
        s = replace(s, "    if (budgetCeiling) {\n        assert(abortedWith==ScanAbort::DmsOverload);",
            """    if (researchMode && !std::strcmp(researchMode,"persistent") && researchCap) {
        assert(researchPulses == 21 && researchVetoes == 21 && researchChecked == 21);
        assert(abortedWith == ScanAbort::StepDeltaOutOfRange && !corrected && !reported);
        std::printf("research ticks=%u adc=%u pulses=%u vetoes=%u homedY=%u homedZ=%u maxFine=%ld saved=0\\n",
            tickCount, Printer::strainGauge.conversionsStarted(), researchPulses, researchVetoes,
            homedXY, homedZ, researchMaxFine);
        return 0;
    }
    if (budgetCeiling) {
        assert(abortedWith==ScanAbort::DmsOverload);""")
        s = replace(s, '    std::printf("Z-offset scan replay passed (%s) ticks=%u conversions=%u loadedReleaseMoves=%u\\n",',
            '''    if (researchMode || researchCap)
        std::printf("research ticks=%u adc=%u pulses=%u vetoes=%u homedY=%u homedZ=%u maxFine=%ld saved=%d\\n",
            tickCount, Printer::strainGauge.conversionsStarted(), researchPulses, researchVetoes,
            homedXY, homedZ, researchMaxFine, corrected != 0);
    std::printf("Z-offset scan replay passed (%s) ticks=%u conversions=%u loadedReleaseMoves=%u\\n",''')
    return s


def main():
    with TemporaryDirectory(prefix="rfx-caller-retry-") as directory:
        root = Path(directory)
        shutil.copytree(ROOT / "Repetier", root / "Repetier")
        shutil.copytree(ROOT / "tests", root / "tests")
        probe = root / "Repetier/ScanProbe.cpp"
        probe.write_text(instrument_probe(probe.read_text()))
        for name, hbs in (("heat-bed-scan", True), ("z-offset-scan", False)):
            cpp = root / "tests" / (name + ".cpp")
            cpp.write_text(fixture(cpp.read_text(), hbs))
            runner = root / "tests" / (name + ".py")
            source = runner.read_text()
            marker = '        if sys.argv[1:] == ["--traverse"]:' if hbs else "        for scenario in ("
            index = source.index(marker)
            # Reuse canonical extraction and compile, replacing only the
            # scenario driver. Do not edit the existing canonical fixtures.
            source = source[:index] + """
        cases = %r
        for scenario, pulse, cap in cases:
            env = dict(os.environ)
            if pulse: env["RFX_CALLER_PULSE"] = pulse
            if cap: env["RFX_CALLER_CAP"] = "1"
            print("CASE", scenario, pulse, cap, flush=True)
            result = subprocess.run([str(executable), scenario%s], env=env, text=True,
                                    capture_output=True, timeout=30)
            print(result.stdout, end="", flush=True)
            if result.returncode:
                raise RuntimeError(result.stderr)
""" % ([(s,p,c) for s,p in (
                [("standard",""),("standard","once"),("standard","persistent"),("pla","thermal")]
                if hbs else [("normal",""),("normal","once"),("normal","persistent"),
                             ("budget-physical",""),("budget-physical","once")])
                for c in (False,True) if p != "persistent" or c],
                ', "timed"' if hbs else '') + '\nif __name__ == "__main__":\n    main()\n'
            runner.write_text(source)
            subprocess.run([sys.executable, "-u", str(runner)], check=True)


if __name__ == "__main__":
    main()
