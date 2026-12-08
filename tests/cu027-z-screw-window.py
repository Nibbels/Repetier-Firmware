#!/usr/bin/env python3
"""CU-027: actual-source conditional geometry, publication and wire transcript.

No physical thermal/force/geometry bounds are inferred by this replay. The
oracle checks the two gap inequalities pointwise in exact 1/32 um units,
independently of the implementation's floating extrema and conversion.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"


def extract(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start) + len(last)]


def main():
    screw = (FW / "ZScrewAdjustment.cpp").read_text()
    screw = screw[screw.index("namespace ZScrewAdjustment {"):]
    com = (FW / "Communication.cpp").read_text()
    serial = extract(com, "void Com::printF(FSTRINGPARAM(text), int32_t", "} // printF")
    serial += "\n" + extract(com, "void Com::printFLN(FSTRINGPARAM(text), int32_t", "} // printFLN")
    serial += "\n" + extract(com, "void Com::printFLN(FSTRINGPARAM(text), float", "} // printFloat")
    with TemporaryDirectory(prefix="cu027-window-") as tmp:
        build = Path(tmp)
        cpp = build / "test.cpp"
        exe = build / "test"
        def run(body, board, travel, mutation=False):
            cpp.write_text(PRELUDE + "\n" + serial + "\n" + body + "\n" + DRIVER)
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined,float-cast-overflow",
                "-fno-sanitize-recover=all", "-I", str(FW),
                f"-DMOTHERBOARD={board}", f"-DSTOCK_TRAVEL={travel}",
                str(cpp), "-o", str(exe)
            ], check=True)
            result = subprocess.run([str(exe)], timeout=25,
                                    capture_output=mutation, text=True, cwd=build)
            if mutation:
                assert result.returncode != 0 and "Assertion" in result.stderr, result
            else:
                result.check_returncode()
        for board, travel in ((1, 1024), (2, 1664), (3, 3840), (2, 1664)):
            run(screw, board, travel)
        # Keep independent mutation controls. A widened reach by one step
        # and a one-step reference error must each violate a gap oracle.
        for anchor, bad in (
            ("probeLimit - 1U", "probeLimit"),
            ("float(topSteps) * umPerStep", "float(topSteps + 1) * umPerStep"),
        ):
            assert screw.count(anchor) == 1
            run(screw.replace(anchor, bad), 1, 1024, mutation=True)
        print("CU-027: both negative geometry controls rejected")


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <string>
#include "DecimalDigits.h"
#include "MotionNumericDomain.h"
#include "ZScrewAdjustment.h"
using std::isnan;
using std::isinf;
#define PSTR(x) (x)
#define FSTRINGPARAM(x) const char* x
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
constexpr int Z_AXIS = 2;

std::string transcript;
uint8_t slot = 1;
bool mesh = true, scanning = false, locked = false;
float stepMm = .001f;
uint16_t correctionReach = STOCK_TRAVEL;
namespace HAL {
uint32_t timeInMilliseconds() { return 73; }
void serialWriteByte(char c) { transcript += c; }
}
namespace Calibration {
bool zOffsetScanRunning() { return scanning; }
}
namespace Printer {
float mmPerStep(int axis) { assert(axis == Z_AXIS); return stepMm; }
struct { uint16_t minOvertravel() const { return correctionReach; } } zMotion;
struct { bool emergencyLocked() const { return locked; } } printJob;
}
bool bedMeshAvailable() { return mesh && slot; }
uint8_t activeBedMeshSlot() { return slot; }
struct Controller {
    float currentTemperatureC = 260;
    uint16_t heaterCutoffC = 260;
    bool fresh = true;
    bool readingFresh(uint32_t now) const { assert(now == 73); return fresh; }
};
Controller heatedBedController;
struct Extruder { uint8_t id; Controller tempControl; static Extruder* current; };
Extruder tool{0,{}}, otherTool{1,{}};
Extruder* Extruder::current = &tool;

class Com {
public:
    static constexpr const char* tNAN = "NAN";
    static constexpr const char* tINF = "INF";
    static void print(char c) { HAL::serialWriteByte(c); }
    static void print(const char*);
    static void print(int32_t);
    static void printNumber(uint32_t);
    static void printFloat(float,uint8_t,bool=false);
    static void println() { print('\r'); print('\n'); }
    static void printF(const char* text) { print(text); }
    static void printFLN(const char* text) { printF(text); println(); }
    static void printF(const char*,int32_t);
    static void printFLN(const char*,int32_t);
    static void printF(const char*,float,uint8_t=2,bool=false);
    static void printFLN(const char*,float,uint8_t=2,bool=false);
    static void printSharpLine();
};
'''

DRIVER = r'''
using ZScrewAdjustment::Status;
using ZScrewAdjustment::Advice;
using ZScrewAdjustment::capture;
using ZScrewAdjustment::report;
using ZScrewAdjustment::current;

bool has(const std::string& value) { return transcript.find(value) != std::string::npos; }

std::string fixed(int32_t milli) {
    const bool negative = milli < 0;
    if (negative) milli = -milli;
    const auto fraction = std::to_string(milli % 1000);
    return std::string(negative ? "-" : "") + std::to_string(milli / 1000)
        + "." + std::string(3 - fraction.size(), '0') + fraction;
}

void publish() {
    scanning = false;
    transcript.clear();
    report();
    assert(has("Z screw:\r\n"));
    assert(has(std::string(70, '#') + "\r\n"));
    assert(!has("Z screw OK"));
}

int main() {
    unsigned cases = 0, feasible = 0, impossible = 0;
    assert(current().status == Status::Unmeasured);
    const int tops[] = {-2000,-750,-251,-250,-249,-201,-200,-199,-161,-160,-159,-1,0,1,100,500,2000};
    const int reliefs[] = {0,1,75,300,700,1400,3000};
    const int scales[] = {16,25,32,50,64};
    const int hotends[] = {-20,20,60,200,260,280};
    const int beds[] = {-20,20,60,120,140};
    struct Reach { uint16_t probe, cmp; };
    const Reach reaches[] = {
        {STOCK_TRAVEL,STOCK_TRAVEL}, {STOCK_TRAVEL,500}, {500,STOCK_TRAVEL},
        {1,STOCK_TRAVEL}, {32768,65535}, {65535,65535}, {STOCK_TRAVEL,0}
    };
    for (int scale : scales) for (int top : tops) for (int relief : reliefs)
    for (int e : hotends) for (int b : beds) for (auto limit : reaches) {
        stepMm = float(scale) / 32000.f;
        tool.tempControl.currentTemperatureC = e;
        heatedBedController.currentTemperatureC = b;
        correctionReach = limit.cmp;
        scanning = true;
        capture(top, relief, limit.probe);
        assert(current().status == Status::Unmeasured);
        scanning = false;
        // An abandoned pending capture is not a displayed result.
        assert(current().status == Status::Unmeasured);
        publish();
        const Advice a = current();
        assert(a.status != Status::Unmeasured);
        // All chosen temperatures make the historical coefficients exact
        // integer micrometres (19/20 and 3/2). No floating reference oracle.
        const int hot = std::max(0,260-e)*19/20 + std::max(0,120-b)*3/2 + 150;
        const int cold = -std::max(0,e-20)*19/20 - std::max(0,b-20)*3/2 - 150;
        const int travel = std::min<int>(std::min<int>(limit.probe,32768)-1,limit.cmp);
        auto clears = [&](int32_t s) {
            for (int h : {top,top-relief})
                if (int64_t(s)*32 - (int64_t(h)*scale + hot*32) < 50*32) return false;
            return true;
        };
        auto reachesAll = [&](int32_t s) {
            for (int h : {top,top-relief})
                if (int64_t(s)*32 - (int64_t(h)*scale + cold*32) > int64_t(travel)*scale) return false;
            return true;
        };
        assert(clears(a.micrometres) && !clears(a.micrometres-1));
        assert(reachesAll(a.upperMicrometres) && !reachesAll(a.upperMicrometres+1));
        const bool fit = reachesAll(a.micrometres);
        assert((a.status == Status::Estimate) == fit);
        assert(has("Model window [um]: " + std::to_string(a.micrometres) + " .. " + std::to_string(a.upperMicrometres)));
        assert(has("DMS/CMP, shape, tool and thermal reserves unverified"));
        if (fit) {
            ++feasible;
            assert(has("Correction: ") && has("Turns: "));
        } else {
            ++impossible;
            assert(has("No model fit") && !has("Correction: ") && !has("Turns: "));
        }
        ++cases;
    }
    assert(feasible && impossible);
    stepMm = .001f;
    correctionReach = STOCK_TRAVEL;
    tool.tempControl.currentTemperatureC = 260;
    heatedBedController.currentTemperatureC = 120;
    for (int um : {-251,-250,-249,-40,-1,0,1,39,40,41,249,250,251}) {
        capture(um-200,0,STOCK_TRAVEL);
        publish();
        const auto a = current();
        assert(a.status == Status::Estimate && a.micrometres == um);
        assert(has("Correction: " + std::to_string(um) + " [um] = " + fixed(um) + " [mm]"));
        assert(has("Turns: " + fixed(2*um)));
        assert(has(um > 0 ? "(+ out/CCW, bed down)" : um < 0 ? "(- in/CW, bed up)" : "(zero shift in model)"));
        assert(has("Nominal 0.5 mm/turn; verify screw"));
        assert(has("RF2000: check half-turn setting") == (MOTHERBOARD == DEVICE_TYPE_RF2000));
    }
    // Fit-time temperature, not the later retreat/write-time temperature.
    capture(-200,0,STOCK_TRAVEL);
    tool.tempControl.currentTemperatureC = 20;
    heatedBedController.currentTemperatureC = 20;
    publish();
    assert(current().micrometres == 0);

    // Prior valid estimate cannot survive stale/non-finite capture.
    for (unsigned flags = 0; flags < 3; ++flags) {
        tool.tempControl.fresh = heatedBedController.fresh = true;
        capture(-200,0,STOCK_TRAVEL); publish();
        assert(current().status == Status::Estimate);
        tool.tempControl.fresh = flags & 1;
        heatedBedController.fresh = flags & 2;
        capture(-200,0,STOCK_TRAVEL); publish();
        assert(current().status == Status::Unmeasured);
        assert(has("No scan estimate") && !has("Correction: "));
    }
    tool.tempControl.fresh = heatedBedController.fresh = true;
    for (float bad : {std::numeric_limits<float>::quiet_NaN(),
                      std::numeric_limits<float>::infinity()}) {
        tool.tempControl.currentTemperatureC = bad;
        capture(-200,0,STOCK_TRAVEL); publish();
        assert(current().status == Status::Unmeasured);
        tool.tempControl.currentTemperatureC = 20;
        heatedBedController.currentTemperatureC = bad;
        capture(-200,0,STOCK_TRAVEL); publish();
        assert(current().status == Status::Unmeasured);
        heatedBedController.currentTemperatureC = 20;
        stepMm = bad;
        capture(-200,0,STOCK_TRAVEL); publish();
        assert(current().status == Status::Unmeasured);
        stepMm = .001f;
    }
    for (float bad : {-1.f,0.f}) {
        stepMm = bad;
        capture(-200,0,STOCK_TRAVEL); publish();
        assert(current().status == Status::Unmeasured);
    }
    stepMm = .001f;
    capture(-200,-1,STOCK_TRAVEL); publish();
    assert(current().status == Status::Unmeasured);
    capture(-200,0,0); publish();
    assert(current().status == Status::Unmeasured);

    capture(-200,0,STOCK_TRAVEL);
    slot = 2; publish();
    assert(current().status == Status::Unmeasured);
    slot = 1;
    assert(current().status == Status::Unmeasured); // never published
    capture(-200,0,STOCK_TRAVEL);
    Extruder::current = &otherTool; publish();
    assert(current().status == Status::Unmeasured);
    Extruder::current = &tool;
    assert(current().status == Status::Unmeasured);
    capture(-200,0,STOCK_TRAVEL);
    locked = true; publish();
    assert(current().status == Status::Unmeasured);
    locked = false;
    assert(current().status == Status::Unmeasured);
    capture(-200,0,STOCK_TRAVEL); publish();
    assert(current().status == Status::Estimate);
    slot = 2;
    assert(current().status == Status::Unmeasured);
    slot = 1; Extruder::current = &otherTool;
    assert(current().status == Status::Unmeasured);
    Extruder::current = &tool; mesh = false;
    assert(current().status == Status::Unmeasured);
    mesh = true; scanning = true;
    assert(current().status == Status::Unmeasured);
    scanning = false;
    capture(-200,0,STOCK_TRAVEL); // failed save/cancel before report
    assert(current().status == Status::Unmeasured);
    std::printf("CU-027 board %d travel %d: %u exact pointwise windows (%u feasible, %u impossible), 13 output boundaries and invalid/provenance controls PASS\n",
        MOTHERBOARD, STOCK_TRAVEL, cases, feasible, impossible);
}
'''

if __name__ == "__main__":
    main()
