"""Join actual StartLine lifetime to the existing shared ADC session replay.

Private source extraction. Queue, unrelated foreground work, physical wait,
ADC device and clock are fixtures. No rate/force or shipping qualification.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    producer = runpy.run_path(str(tests / "task0043-prime-producer-exit.py"))
    adc = runpy.run_path(str(tests / "task0043-adc-events.py"))
    replace = producer["replace"]

    def read(name):
        return (fw / name).read_text(encoding="utf-8")

    prime = producer["instrument"](read("StartLine.cpp"))
    anchor = "    const bool settled = Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume);"
    prime = replace(prime, anchor, anchor + "\n    lateSessionEvent();")
    fixture = (tests / "task0043-prime-producer-exit.cpp").read_text(encoding="utf-8")
    fixture = fixture[:fixture.index("// Proposed minimal sticky producer witness.")]
    fixture = replace(fixture, "bool recognition, ready;", "bool recognition;")
    fixture = replace(fixture, "commits=0;", "eligibleExits=0;")
    fixture = replace(fixture, "GCode(bool enable,bool valid):recognition(enable),ready(valid){}", "explicit GCode(bool enable):recognition(enable){}")
    fixture = replace(fixture, "struct Tool {", "static bool homed=true,calibrated=true,scan=false,bedReady=true,cmp=true;\nstruct Tool {")
    fixture = replace(fixture, "allHeatersCalibrated(){return true;}", "allHeatersCalibrated(){return calibrated;}")
    fixture = replace(fixture, "compensationEnabled()const{return true;}", "compensationEnabled()const{return cmp;}")
    fixture = replace(fixture, "areAxisHomed(){return true;}", "areAxisHomed(){return homed;}")
    fixture = replace(fixture, "isAnyScanRunning(){return false;}", "isAnyScanRunning(){return scan;}")
    fixture = replace(fixture, "bedCalibrationReady(){return true;}", "bedCalibrationReady(){return bedReady;}")
    fixture = replace(fixture, "struct HAL {static uint32_t timeInMilliseconds(){return services;}};", "static uint32_t clockMs=UINT32_MAX-900;\nnamespace HAL {uint32_t timeInMilliseconds(){return clockMs;}}")
    fixture = replace(fixture, "namespace Commands {", "static bool waitForPrime();\nstatic void servicePrime();\nnamespace Commands {\nvoid serviceStrainGauge();")
    fixture = replace(fixture, "    const bool settled=!printJob.commandsBlocked();", "    const bool settled=waitForPrime();")
    fixture = replace(fixture, "assert(Printer::printJob.beginStop());}\n}", "assert(Printer::printJob.beginStop());servicePrime();}\n}")
    device = (tests / "strain-gauge-device.h").read_text(encoding="utf-8")
    device = replace(device, "struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };\n", "")
    header, driver = (read("StrainGauge.h"), read("StrainGauge.cpp"))
    driver = adc["instrument"](driver[driver.index("namespace {"):])
    anchor = "uint8_t StrainGauge::service(uint32_t now, TriggerMode trigger) {"
    driver = replace(driver, anchor, anchor + "\n    ++oracleVisits;")
    header = replace(header, "    uint16_t sequence_ = 0;", "    uint16_t sequence_ = UINT16_MAX - 1;")
    commands = read("Commands.cpp")
    first = commands.index("void Commands::serviceStrainGauge()")
    delivery = commands[first:commands.index("\nstatic void serviceThermalEmergency() {", first)]
    delivery = replace(delivery,
        "    finishSenseOffsetService(before, now, events);",
        "    finishSenseOffsetService(before, now, events);\n"
        "    if (Printer::startLine.active() && recognitionRequested) deliver(now, events);")
    delivery = (tests / "task0043-delivery-boundary.h").read_text() + "\n" + delivery
    # Reuse the exact session latch and independent serial oracle. Only its
    # artificial entry/exit sweep is replaced by the actual StartLine owner.
    session = (tests / "task0043-adc-session.inc").read_text(encoding="utf-8")
    session = session[:session.index("static void pump(){")] + "} // namespace SessionDelivery\n"
    with TemporaryDirectory(prefix="rfx-task0043-prime-adc-session-") as temp:
        build = Path(temp)
        fragments = {"prime.inc": prime, "gauge-device.inc": device, "StrainGauge.h": header,
                     "e-position.inc": producer["e_position_fragment"](fw),
                     "strain-gauge-firmware.inc": driver, "delivery.inc": delivery, "session-core.inc": session,
                     "lifecycle.cpp": fixture + '#include "task0043-prime-adc-session.inc"\n'}
        for name, content in fragments.items():
            (build / name).write_text(content, encoding="utf-8")
        for tools in (1, 2):
            exe = build / f"lifecycle-{tools}"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), "-I", str(tests), f"-DNUM_EXTRUDER={tools}", str(build / "lifecycle.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
