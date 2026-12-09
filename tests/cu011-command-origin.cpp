// CU-011 independent boundary replay; actual code extracted by companion script.
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>
#include "GCode.h"
#include "GCodeModes.h"
#include "MoveTarget.h"
#include "MotionNumericDomain.h"
#include "PrintJob.h"

using std::isfinite;
#define PSTR(x) x
constexpr uint8_t X_AXIS=0, Y_AXIS=1, Z_AXIS=2, E_AXIS=3;
constexpr float EXTRUDE_MAXLENGTH=100; // fixture only, all test deltas are far below it

namespace Com {
std::string info, error;
void printInfoFLN(const char* x) { info += x; info += '\n'; }
void printErrorFLN(const char* x) { error += x; error += '\n'; }
void printFLN(const char* x) { error += x; error += '\n'; }
}
namespace HAL { uint32_t timeInMilliseconds() { return 123; } }
enum class QueueMoveMode : uint8_t { Ordinary, StopAtEndstop };
enum class QueueMoveResult : uint8_t { Rejected, NoMotion, Published };
namespace Commands {
enum class MotionWait { QueueAndZ };
enum class PauseWait { Resume };
bool waitForMotion(MotionWait, PauseWait) { return true; }
}
struct Extruder {
    struct Temperature { bool pidCalibrationValid() const { return true; } } tempControl;
    static Extruder* current;
    static bool allHeatersCalibrated() { return true; }
};
Extruder tool;
Extruder* Extruder::current=&tool;
bool scan=false, profile=true, homed=true, waitReady=true;
bool isAnyScanRunning() { return scan; }
bool bedCalibrationReady() { return profile; }

namespace Printer {
GCodeModes gcodeModes;
MoveTarget moveTarget;
PrintJob printJob;
float feedrate=10;
uint16_t feedrateMultiply=100;
bool blockAll=false;
bool areAxisHomed() { return homed; }
bool heatingInhibited() { return false; }
float flowMultiplier() { return 1; }
struct Digit { float extrusionFactor() const { return 1; } } digitCompensation;
struct Z { bool compensationEnabled() const { return true; } } zMotion;
struct Sense { bool autoStart() const { return true; } } senseOffsetControl;
struct Inactivity { unsigned calls=0; void recordActivity(uint32_t t) { assert(t==123); ++calls; } } inactivity;
struct Prime { bool skipRequested() const { return false; } } startLine;
unsigned activations=0;
void enableSenseOffsetnow() { ++activations; }
void admitPrintMotion();
bool queueGCodeCoordinates(GCode*);
bool queueRelativeMMCoordinates(float,float,float,float,float,bool,QueueMoveMode,uint16_t);
}
bool isMovingAllowed(const char*) {
    return !Printer::blockAll && !Printer::printJob.hostCommandsBlocked();
}

struct Observation {
    unsigned calls=0;
    QueueMoveMode mode=QueueMoveMode::Ordinary;
    bool ordinaryHost=false, wobble=false;
    uint8_t optimize=0, clear=0;
    uint16_t cap=0;
    float rate=0;
};
Observation observed;
QueueMoveResult result=QueueMoveResult::Published;
struct PrintLine {
    static bool waitForXFreeLines(uint8_t n) { assert(n==1); return waitReady; }
    static QueueMoveResult prepareQueueMove(MoveTarget& draft, QueueMoveMode mode,
        uint8_t pathOptimize, float rate, bool wobble=false, uint8_t clear=0,
        bool ordinaryHost=false, uint16_t cap=0) {
        ++observed.calls;
        observed.mode=mode; observed.optimize=pathOptimize; observed.rate=rate;
        observed.wobble=wobble; observed.clear=clear; observed.ordinaryHost=ordinaryHost; observed.cap=cap;
        if (result==QueueMoveResult::Published) Printer::moveTarget=draft;
        return result;
    }
};

// Only construction is simulated here. Real wire decoding is independently
// covered by serial-protocol.py with the shipping GCodeInput.cpp.
class GCodeInput {
public:
    static GCode host(uint16_t g, uint16_t fields=0, float x=0, float e=0, float f=0) {
        GCode c{};
        c.params=uint16_t(0x0004 | fields); // independent literal wire G bit
        c.params2=0;
        c.G=g; c.X=x; c.E=e; c.F=f;
        return c;
    }
};
namespace GCodeCommands {
void dwell(GCode*) { assert(false); }
void homeAxes(GCode*) { assert(false); }
void setLogicalPosition(GCode*) { assert(false); }
}
#include "cu011-actual.inc"

void reset() {
    Printer::printJob=PrintJob{};
    Printer::moveTarget=MoveTarget{};
    Printer::gcodeModes=GCodeModes{};
    Printer::feedrate=10;
    Printer::activations=0;
    Printer::inactivity.calls=0;
    Printer::blockAll=false;
    Com::info.clear(); Com::error.clear();
    observed=Observation{};
    result=QueueMoveResult::Published;
    scan=false; profile=true; homed=true; waitReady=true;
}
void dispatch(GCode code) { GCodeCommands::dispatchMotion(&code); }

int main() {
    unsigned cases=0;
    // Real FIFO allocation/reuse, including wrap; no artificial internal GCode.
    CommandQueue fifo;
    for (unsigned round=0; round<8; ++round) {
        assert(fifo.empty());
        for (unsigned n=0; n<GCODE_BUFFER_SIZE; ++n) {
            assert(!fifo.full());
            fifo.writeSlot()=GCodeInput::host((n+round)%2 ? 90 : 91);
            fifo.publish();
        }
        assert(fifo.full());
        for (unsigned n=0; n<GCODE_BUFFER_SIZE; ++n) {
            assert(fifo.front()->G==((n+round)%2 ? 90 : 91));
            fifo.retireFront();
        }
        ++cases;
    }
    for (bool initial : {false,true}) for (bool eOverride : {false,true})
        for (uint16_t g : {90,91}) {
            reset();
            Printer::gcodeModes.setRelativeXYZ(initial);
            Printer::gcodeModes.setRelativeEOverride(eOverride);
            dispatch(GCodeInput::host(g));
            assert(Printer::gcodeModes.relativeXYZ()==(g==91));
            assert(Printer::gcodeModes.relativeEOverride()==eOverride);
            assert(Printer::gcodeModes.relativeE()==(g==91 || eOverride));
            assert(Com::info.empty() && Com::error.empty());
            assert(!observed.calls && Printer::printJob.isIdle() && !Printer::activations);
            assert(Printer::inactivity.calls==0); // modal state is not machine activity
            ++cases;
        }

    for (uint16_t g : {0,1}) for (bool relative : {false,true})
        for (auto disposition : {QueueMoveResult::Published,QueueMoveResult::NoMotion,QueueMoveResult::Rejected}) {
            reset();
            Printer::gcodeModes.setRelativeXYZ(relative);
            Printer::moveTarget.setMachineMM(X_AXIS,2);
            Printer::moveTarget.setWorkOffsetMM(X_AXIS,3);
            Printer::moveTarget.setMachineMM(E_AXIS,1);
            result=disposition;
            dispatch(GCodeInput::host(g,0x0148,10,2,1200)); // X, E, F
            assert(observed.calls==1 && observed.ordinaryHost && observed.optimize==1 && observed.wobble);
            assert(observed.mode==QueueMoveMode::Ordinary && observed.clear==0 && observed.cap==0);
            assert(std::abs(observed.rate-20)<0.0001f);
            const bool published=disposition==QueueMoveResult::Published;
            assert(Printer::inactivity.calls==unsigned(published));
            assert(Printer::printJob.isPrinting()==published);
            assert(Printer::activations==unsigned(published));
            assert(Printer::feedrate==(disposition==QueueMoveResult::Rejected ? 10 : 20));
            if (published) {
                assert(Printer::moveTarget.machineMM(X_AXIS)==(relative ? 12 : 7));
                assert(Printer::moveTarget.machineMM(E_AXIS)==(relative ? 3 : 2));
                dispatch(GCodeInput::host(g,0x0008,11));
                assert(Printer::activations==1); // only first idle -> print transition
                assert(Printer::inactivity.calls==2);
            }
            ++cases;
        }

    reset();
    dispatch(GCodeInput::host(1,0x0100,0,0,600)); // F-only
    assert(!observed.calls && Printer::printJob.isIdle() && Printer::feedrate==10);
    dispatch(GCodeInput::host(1,0x0100,0,0,1200));
    assert(!observed.calls && Printer::printJob.isIdle() && Printer::feedrate==20);
    assert(Printer::inactivity.calls==0);
    ++cases;
    for (uint16_t g : {21,12345,65535}) {
        reset();
        dispatch(GCodeInput::host(g));
        assert(!observed.calls && Printer::printJob.isIdle() && !Printer::activations);
        assert(Printer::inactivity.calls==0 && Com::info.empty() && Com::error.empty());
        ++cases;
    }
    for (unsigned deny=0; deny<6; ++deny) {
        reset();
        if (deny==0) scan=true;
        if (deny==1) homed=false;
        if (deny==2) profile=false;
        if (deny==3) waitReady=false;
        if (deny==4) Printer::blockAll=true;
        if (deny==5) Printer::printJob.beginTransportEmergency();
        dispatch(GCodeInput::host(1,0x0108,5,0,1200));
        assert(!observed.calls && !Printer::printJob.isPrinting() && !Printer::activations);
        assert(Printer::feedrate==10 && Printer::moveTarget.machineMM(X_AXIS)==0);
        assert(Printer::inactivity.calls==0);
        ++cases;
    }
    reset();
    dispatch(GCodeInput::host(1,0x0008,std::numeric_limits<float>::infinity()));
    assert(!observed.calls && Printer::printJob.isIdle() && !Printer::activations);
    ++cases;
    reset();
    dispatch(GCodeInput::host(1,0x0140,0,2,1200)); // E-only
    assert(observed.calls==1 && observed.ordinaryHost && !observed.wobble);
    assert(Printer::printJob.isPrinting() && Printer::activations==1);
    ++cases;

    // Real typed firmware-relative path: no host admission, no host floor,
    // no modal feedrate overwrite. The motion planner itself is a spy.
    for (auto mode : {QueueMoveMode::Ordinary,QueueMoveMode::StopAtEndstop})
        for (bool wait : {false,true})
            for (auto disposition : {QueueMoveResult::Published,QueueMoveResult::NoMotion,QueueMoveResult::Rejected}) {
                reset();
                Printer::moveTarget.setMachineMM(X_AXIS,4);
                Printer::gcodeModes.setRelativeXYZ(false);
                result=disposition;
                bool ok=Printer::queueRelativeMMCoordinates(2,0,0,0,5,wait,mode,500);
                assert(ok==(disposition!=QueueMoveResult::Rejected));
                assert(observed.calls==1 && !observed.ordinaryHost && !observed.wobble);
                assert(observed.mode==mode && observed.optimize==uint8_t(!wait) && observed.cap==500);
                assert(Printer::printJob.isIdle() && !Printer::activations && Printer::feedrate==10);
                assert(Printer::moveTarget.machineMM(X_AXIS)==(disposition==QueueMoveResult::Published ? 6 : 4));
                assert(Printer::inactivity.calls==unsigned(disposition==QueueMoveResult::Published));
                ++cases;
            }
    // Actual typed prime segment has no implicit job admission. The separate
    // M3912 owner explicitly admits once (covered by start-line-motion.py).
    reset();
    Printer::moveTarget.setMachineMM(Z_AXIS,3);
    queuePrimeCoordinates(PrimeX | PrimeE,10,0,0,2,15);
    assert(observed.calls==1 && !observed.ordinaryHost && !observed.wobble);
    assert(observed.clear==1 && observed.optimize==1);
    assert(Printer::moveTarget.machineMM(X_AXIS)==10 && Printer::moveTarget.machineMM(Z_AXIS)==3);
    assert(Printer::printJob.isIdle() && !Printer::activations && Printer::feedrate==10);
    ++cases;
    std::cout << "CU011 " << cases << " actual-source boundary cases passed\n";
}
