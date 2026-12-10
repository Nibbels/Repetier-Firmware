#!/usr/bin/env python3
"""CU-027: actual-source conditional geometry, publication and wire transcript.

No physical thermal/force/geometry bounds are inferred by this replay. The
oracle checks the two gap inequalities pointwise in exact 1/32 um units,
independently of the implementation's fixed-point extrema and conversion.
Fractional-temperature regressions use exact binary64 products/sums in
20-times-micrometre units, not the production Q30 representation.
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
            ("int64_t(topSteps) * scaledStep * 20", "int64_t(topSteps + 1) * scaledStep * 20"),
            ("wholeMicrometres(lower, true)", "int32_t(ceilf(float(lower) / float(numeratorPerUm)))"),
            ("high != quotient * 5U || uint32_t(magnitude) != 0", "high != quotient * 5U"),
        ):
            assert screw.count(anchor) == 1
            run(screw.replace(anchor, bad), 1, 1024, mutation=True)
        print("CU-027: all four negative geometry controls rejected")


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
    // Actual narrow helper vs independent host-only wide division.
    // The low word is significant even if the high word is a multiple of 5.
    const int64_t D = INT64_C(5) * (INT64_C(1) << 32);
    unsigned roundedCases = 0;
    auto checkRound = [&](int64_t n) {
        for (bool up : {false,true}) {
            const auto expected = n / D + (up && n % D > 0) - (!up && n % D < 0);
            assert(ZScrewAdjustment::wholeMicrometres(n, up) == expected);
            ++roundedCases;
        }
    };
    for (uint32_t q : {0u,1u,2u,65535u,0x123456u,100000000u,107374181u})
        for (uint32_t highRemainder=0;highRemainder<5;++highRemainder)
            for (uint32_t lo : {0u,1u,0x7fffffffu,0x80000000u,UINT32_MAX}) {
                const int64_t n = int64_t((uint64_t(q*5u+highRemainder)<<32) | lo);
                checkRound(n); checkRound(-n);
            }
    checkRound((INT64_C(1)<<61)-1);
    checkRound(-((INT64_C(1)<<61)-1));
    // One representative mantissa at every edge and a deterministic
    // random mantissa per exponent/sign, including subnormal inputs.
    unsigned conversionCases = 0;
    uint32_t mantissaRng=12345678;
    for (uint32_t exponent=0;exponent<=143;++exponent)
        for (unsigned sign=0;sign<2;++sign) {
            mantissaRng=mantissaRng*1664525u+1013904223u;
            for (uint32_t mantissa : {0u,1u,0x3fffffu,0x400000u,0x7ffffeu,0x7fffffu,mantissaRng&0x7fffffu}) {
                const uint32_t bits=(uint32_t(sign)<<31)|(exponent<<23)|mantissa;
                const float v=MotionNumericDomain::floatFromBits(bits);
                if (v < -65536.f || v > 65536.f) continue;
                const auto bound=ZScrewAdjustment::fixedBounds(v);
                const double exact=std::ldexp(double(v),30);
                assert(bound.lo==int64_t(std::floor(exact)) && bound.hi==int64_t(std::ceil(exact)));
                ++conversionCases;
            }
        }
    std::printf("CU-027: %u quotient/remainder and %u binary32-to-Q30 cases PASS\n",
                roundedCases,conversionCases);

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

    // Actual old binary32 counterexamples at stock RF1000 resolution.
    // A one-point false fit, an erroneously wide upper bound and a
    // correction one um short of the exact lower bound.
    struct FractionalCase { int top, relief; float e, b; int lo, hi; };
    const FractionalCase boundaryCases[] = {
        {-961,91,64.20958709716797f,93.47974395751953f,-324,-325},
        {-237,72,30.620582580566406f,71.14864349365234f,307,320},
        {-630,77,43.20658874511719f,21.844152450561523f,62,72},
    };
    stepMm = 1.f / 1280.f;
    correctionReach = 1024;
    for (const auto& c : boundaryCases) {
        tool.tempControl.currentTemperatureC = c.e;
        heatedBedController.currentTemperatureC = c.b;
        capture(c.top,c.relief,1024); publish();
        const auto a = current();
        assert(a.micrometres == c.lo && a.upperMicrometres == c.hi);
        assert(a.status == (c.lo <= c.hi ? Status::Estimate : Status::NoWindow));
        assert(has("Correction: ") == (c.lo <= c.hi));
    }

    // Independent fractional oracle: all generated T values are binary32
    // multiples of 2^-16, and all products/sums below are exact in
    // binary64 (including the cached binary32 um/step conversion).
    uint32_t rng = 12345678;
    auto random = [&]() { rng = rng * UINT32_C(1664525) + UINT32_C(1013904223); return rng; };
    unsigned fractional = 0;
    for (int stepsPerMm : {640,1000,1280,1600,3200,12000,21000}) {
        stepMm = 1.f / float(stepsPerMm);
        const double um = double(stepMm * 1000.f);
        for (unsigned i = 0; i < 8192; ++i) {
            const int32_t top = -int32_t(random() % 32769u);
            const int32_t relief = int32_t(random() % 65536u);
            const uint16_t reach = uint16_t(1u + random() % 32768u);
            correctionReach = uint16_t(random() % 65536u);
            // 20..275.999 C / -20..139.999 C, exact binary fractions.
            const float e = 20.f + float(random() % (256u * 32768u)) / 32768.f;
            const float b = -20.f + float(random() % (160u * 32768u)) / 32768.f;
            tool.tempControl.currentTemperatureC = e;
            heatedBedController.currentTemperatureC = b;
            capture(top,relief,reach); publish();
            const auto a = current();
            assert(a.status != Status::Unmeasured);
            const int32_t travel = std::min<int32_t>(reach-1,correctionReach);
            const double hot = 19.*std::max(0.,260.-double(e)) + 30.*std::max(0.,120.-double(b)) + 4000.;
            const double cold = 19.*std::max(0.,double(e)-20.) + 30.*std::max(0.,double(b)-20.) + 3000.;
            auto clear = [&](int32_t shift) {
                for (int32_t h : {top,top-relief})
                    if (20.*shift < 20.*h*um + hot) return false;
                return true;
            };
            auto accessible = [&](int32_t shift) {
                for (int32_t h : {top,top-relief})
                    if (20.*shift > 20.*(h+travel)*um - cold) return false;
                return true;
            };
            assert(clear(a.micrometres) && !clear(a.micrometres-1));
            assert(accessible(a.upperMicrometres) && !accessible(a.upperMicrometres+1));
            assert((a.status == Status::Estimate) == accessible(a.micrometres));
            ++fractional;
        }
    }

    // The extreme numeric domain is representation, not a physical
    // recommendation. Exercise the signed16-fit + unsigned16-relief
    // endpoints and the maximum uint16 heater reference without overflow.
    tool.tempControl.heaterCutoffC = 65535;
    stepMm = 1.f;
    correctionReach = 32767;
    for (int32_t top : {-32768,98302}) for (float e : {-65536.f,65536.f})
    for (float b : {-65536.f,65536.f}) {
        tool.tempControl.currentTemperatureC = e;
        heatedBedController.currentTemperatureC = b;
        capture(top,65535,32768); publish();
        assert(current().status != Status::Unmeasured);
    }
    tool.tempControl.heaterCutoffC = 260;
    stepMm = .001f;
    correctionReach = 1024;
    heatedBedController.currentTemperatureC = 20.f;
    for (float e : {std::numeric_limits<float>::denorm_min(),-std::numeric_limits<float>::denorm_min()}) {
        tool.tempControl.currentTemperatureC = e;
        capture(-597,0,1024); publish();
        assert(current().micrometres == (e < 0.f ? 1 : 0));
    }
    for (float e : {-65537.f,65537.f}) {
        tool.tempControl.currentTemperatureC = e;
        capture(-597,0,1024); publish();
        assert(current().status == Status::Unmeasured);
    }
    tool.tempControl.currentTemperatureC = 20.f;
    for (int32_t top : {-32769,32768}) {
        capture(top,0,1024); publish();
        assert(current().status == Status::Unmeasured);
    }
    capture(0,65536,1024); publish();
    assert(current().status == Status::Unmeasured);
    for (float badScale : {2.f,1.f/131072.f}) {
        stepMm = badScale;
        capture(0,0,1024); publish();
        assert(current().status == Status::Unmeasured);
    }
    std::printf("CU-027: %u fractional windows, 3 old counterexamples, numeric extrema PASS\n", fractional);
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
