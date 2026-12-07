// CU-034: actual source fragments with instrumented downstream owners.
// Independent wire flags and dispatch oracle; no production parser changes.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <initializer_list>
#define PSTR(x) x
#define PROGMEM
#define GCODE_BUFFER_SIZE 2
#include "GCode.h"
#define private public
#include "GCodeInput.h"
#undef private
#include "GCodeCommands.h"
#include "MachineInactivity.h"
#include "DiagnosticHistory.h"
#include "ResendPolicy.h"
#include "ResendEnvelope.h"
#include "ThermalEmergencyReport.h"
using millis_t = uint32_t;

static uint32_t now = 100;
static bool stopped, thermal, transport, legacyRejected, settingsBlocked, loss;
static bool held, panelHeld, maintenance, scanHeld;
static bool queueActive, directActive, jobBusy, motorsOn, heatersOn, allSwitchedOff;
static unsigned stops, resets, requests, liveReports, replayReports;
static const char* effect;
static std::string replies;
static unsigned calls;
static void mark(const char* name) { assert(!effect); effect = name; ++calls; }
static bool same(const char* a, const char* b) {
    return (!a || !b) ? a == b : std::strcmp(a, b) == 0;
}
namespace HAL {
uint32_t timeInMilliseconds() { return now; }
char readFlashByte(const char* p) { return *p; }
}
namespace Com {
#include "strings.inc"
void print(char value) { replies += value; }
void print(const char* value) { replies += value; }
template<class T> void print(T value) { replies += std::to_string(value); }
void print(char* value) { print(static_cast<const char*>(value)); }
void println() { replies += "\r\n"; }
void printFloat(float f, int digits) {
    char text[64]; std::snprintf(text, sizeof(text), "%.*f", digits, double(f)); print(text);
}
void printF(const char* text) { print(text); }
template<class T> void printF(const char* text, T value) { print(text); print(value); }
void printF(const char* text, float f, int digits) { print(text); printFloat(f,digits); }
void printFLN(const char* text) { print(text); println(); }
template<class T> void printFLN(const char* text, T value) { printF(text,value); println(); }
void printErrorFLN(const char* text) { print(tError); printFLN(text); }
}
namespace UsbSerial {
bool tryWriteSpan(const char* p, uint8_t n) { replies.append(p, n); return true; }
}
namespace ThermalEmergency {
void requestLiveReport() { ++liveReports; }
void requestDiagnosticReplay() { ++replayReports; }
}
namespace Printer {
MachineInactivity inactivity(1,1);
struct Job {
    bool emergencyLocked() const { return thermal || transport; }
    bool nonThermalEmergency() const { return transport; }
    bool motionEmergencyPending() const { return false; }
    bool isBusy() const { return jobBusy; }
    bool commandsBlocked() const { return stopped || emergencyLocked(); }
    void servicePendingOutput(uint32_t) {}
} printJob;
struct Pause {
    bool isSettled() const { return held; }
    bool blocksCalibration() const { return held; }
    bool isPaused() const { return held; }
} pause;
struct Start { void run(GCode&) { mark("startLine"); } } startLine;
bool legacySimulationRejected() { return legacyRejected; }
void latchOutputInhibit(bool flag) { assert(!flag); legacyRejected = true; }
void stopPrint() { ++stops; stopped = true; }
void finishMotionFault() { assert(false); }
void stopForTransportFault() { transport = true; }
bool panelJogActive() { return panelHeld; }
void setAccelerationFromGCode(GCode*) { mark("acceleration"); }
void setFeedrate(float f) { assert(f == 1200.0f); mark("feedrate"); }
// Physical outputs are instrumented boundaries, not a hardware proof.
void switchEverythingOff() { allSwitchedOff = true; motorsOn = heatersOn = false; }
void setAllSwitchedOff(bool value) { allSwitchedOff = value; }
bool areAllSteppersDisabled() { return !motorsOn; }
void disableAllSteppersNow() { motorsOn = false; }
}
namespace PrintLine {
bool hasLines() { return queueActive; }
bool directMoveActive() { return directActive; }
}
struct Display {
    bool maintenanceOpen() const { return maintenance; }
    void leaveMaintenanceForHost() { maintenance = false; }
} uid;
namespace Extruder {
void selectExtruderById(uint8_t t, bool wait) { assert(t == 1 && wait); mark("tool"); }
}
namespace EEPROM { bool settingsReady() { return !settingsBlocked; } }
namespace Calibration { bool zOffsetHostCommandPending() { return scanHeld; } }
namespace DiagnosticHistory {
void request() { mark("history"); }
void service() {}
}
namespace Commands {
void executeGCode(GCode*);
void commandLoop();
bool panelJogEntryAllowed();
void checkForPeriodicalActions(FirmwareState) {}
void setFanSpeed(uint8_t speed) { assert(speed == 0); }
}
static void outputObject() { mark("outputObject"); }
namespace GCodeCommands {
#define STUB1(name) void name(GCode*) { mark(#name); }
#define STUB0(name) void name() { mark(#name); }
STUB1(queueLinearMove) STUB1(dwell) STUB1(homeAxes)
STUB1(selectAbsolutePositioning) STUB1(selectRelativePositioning) STUB1(setLogicalPosition)
STUB0(selectAbsoluteExtrusion) STUB0(selectRelativeExtrusion) STUB1(configureStepperShutdown)
STUB1(setFeedrateMultiplier) STUB1(setFlowMultiplier) STUB1(configureAdvance)
STUB0(finishMotion) STUB1(setManualZOffset) STUB1(requestPrintPause) STUB1(setPauseParkingOffsets)
STUB1(setHotendTemperature) STUB1(reportTemperature) STUB1(startPartFan) STUB0(stopPartFan)
STUB1(waitForHotend) STUB0(waitForTemperatures) STUB1(setBedTemperature) STUB1(waitForBed)
STUB1(setCaseLight) STUB0(turnOnCaseFan) STUB1(scheduleCaseFanOff)
STUB1(setAccessoryFet) STUB1(setMainsOutput)
namespace Calibration {
STUB1(selectBedMesh) STUB1(configureZOffsetScan) STUB1(adjustBedMesh) STUB1(reportBedMesh)
}
STUB1(setEmergencyPauseDigits) STUB1(setSenseOffsetParameters) STUB1(setDigitFlowParameters)
STUB0(reportPosition) STUB0(reportFirmware) STUB0(reportEndstops)
void setPanelMessage(GCode* c) {
    if(c->hasString()) assert(std::string(c->text) == "literal M112 G20");
    mark("setPanelMessage");
}
STUB0(reportEeprom) STUB1(setEepromValue) STUB0(reportConfiguration)
STUB0(restoreConfigurationDefaults) STUB1(testHomingRepeatability)
#undef STUB0
#undef STUB1
#include "legacy.inc"
}
#include "print.inc"
#include "state.inc"
#include "emergency-reply.inc"
#include "helpers.inc"
#include "stage.inc"
static void resetFromSerial() { ++resets; }
bool GCodeInput::transportFailed() { return loss || recovery.phase() == ReplayPhase::Fatal; }
#include "keepalive.inc"
void GCodeInput::requestResend(bool replayable) {
    ++requests; recovery.fault(serialReceive.lastLineNumber + 1, replayable, now);
}
void GCodeInput::serviceTransportTx() { pendingAck.service(); }
bool GCodeInput::dispatchDeferred() { return pendingAck.pending || recovery.phase() != ReplayPhase::Healthy; }
void GCodeInput::readFromSerial() {}
void GCodeInput::serviceEmergencyInput() {}
#include "parse.inc"
#include "admit.inc"
#include "retire.inc"
#include "dispatch.inc"
#include "loop.inc"
#include "idle.inc"

static void clearObservations() { effect = nullptr; calls = 0; replies.clear(); }
static void clearEffect() {
    clearObservations();
    Printer::inactivity.recordActivity(0);
}
static bool active() {
    const bool stepper = Printer::inactivity.stepperTimeoutExpired(now);
    assert(stepper == Printer::inactivity.shutdownTimeoutExpired(now));
    return !stepper;
}
static void reset() {
    now = 100;
    Printer::inactivity = MachineInactivity(1,1);
    queueActive = directActive = jobBusy = allSwitchedOff = false;
    motorsOn = heatersOn = true;
    stopped = thermal = transport = legacyRejected = settingsBlocked = loss = false;
    held = panelHeld = maintenance = scanHeld = false;
    stops = resets = requests = liveReports = replayReports = 0;
    commandQueue = CommandQueue{}; frame = ReceiveFrame{}; serialReceive = ReceiveSession{};
    recovery = ResendPolicy{}; checkedStream = ReplayMode::None; pendingAck = PendingAck{};
    clearEffect();
}
struct Case { uint16_t number; const char* effect; };
static const Case gs[] = {{0,"queueLinearMove"},{1,"queueLinearMove"},{4,"dwell"},
    {21,nullptr},{28,"homeAxes"},{90,"selectAbsolutePositioning"},
    {91,"selectRelativePositioning"},{92,"setLogicalPosition"}};
static const Case ms[] = {{82,"selectAbsoluteExtrusion"},{83,"selectRelativeExtrusion"},
    {84,"configureStepperShutdown"},{201,"acceleration"},{202,"acceleration"},
    {220,"setFeedrateMultiplier"},{221,"setFlowMultiplier"},{233,"configureAdvance"},
    {400,"finishMotion"},{3006,"setManualZOffset"},{3070,"requestPrintPause"},
    {3079,"outputObject"},{3105,"setPauseParkingOffsets"},{3912,"startLine"},
    {104,"setHotendTemperature"},{105,"reportTemperature"},{106,"startPartFan"},
    {107,"stopPartFan"},{109,"waitForHotend"},{116,"waitForTemperatures"},
    {140,"setBedTemperature"},{190,"waitForBed"},{355,"setCaseLight"},
    {3009,"selectBedMesh"},{3900,"configureZOffsetScan"},{3901,"configureZOffsetScan"},
    {3902,"adjustBedMesh"},{3904,"reportBedMesh"},{3075,"setEmergencyPauseDigits"},
    {3909,"setSenseOffsetParameters"},{3911,"setDigitFlowParameters"},
    {114,"reportPosition"},{115,"reportFirmware"},{117,"setPanelMessage"},
    {119,"reportEndstops"},{205,"reportEeprom"},{206,"setEepromValue"},
    {360,"reportConfiguration"},{3950,"history"},{502,"restoreConfigurationDefaults"},
    {3028,"testHomingRepeatability"}};
static const char* expected(bool g, uint16_t n) {
    if(g) { for(const auto& row:gs) if(row.number==n)return row.effect; }
    else {
        for(const auto& row:ms) if(row.number==n)return row.effect;
        if(MOTHERBOARD!=DEVICE_TYPE_RF1000) {
            if(n==3300)return "setAccessoryFet";
            if(n==3301)return "setMainsOutput";
            if(X45_IS_CASE_FAN && n==3120)return "turnOnCaseFan";
            if(X45_IS_CASE_FAN && n==3121)return "scheduleCaseFanOff";
        }
    }
    return nullptr;
}
// Independent policy oracle. Temporary host-only predecessor/proposal comparison;
// after hunk release use only the authorized policy against real production.
static bool expectedActivity(bool g, uint16_t n) {
#if CU034_PROPOSAL
    return g && (n==0 || n==1 || n==4 || n==28);
#else
    (void)n;
    return g;
#endif
}
static void word(std::vector<uint8_t>& b, uint16_t v) {
    b.push_back(uint8_t(v)); b.push_back(uint8_t(v>>8));
}
static std::vector<uint8_t> binary(bool v2, bool g, uint16_t n, uint16_t line = 0) {
    std::vector<uint8_t> b;
    word(b, uint16_t(0x80 | (g?4:2) | (v2?0x1000:0) | (line?1:0)));
    if(v2)word(b,0);
    if(line)word(b,line);
    if(v2)word(b,n);else {assert(n<256);b.push_back(uint8_t(n));}
    unsigned a=0,c=0; for(auto v:b){a=(a+v)%255;c=(c+a)%255;}
    b.push_back(uint8_t(a));b.push_back(uint8_t(c));
    return b;
}
static std::string numbered(unsigned line, const std::string& command) {
    std::string s="N"+std::to_string(line)+" "+command;
    uint8_t sum=0; for(unsigned char c:s)sum^=c;
    return s+"*"+std::to_string(sum);
}
static void decodeBinary(GCode& c,std::vector<uint8_t> b) {
    assert(GCodeInput::parseBinary(c,b.data(),int8_t(b.size())));
}
static void exhaust() {
    for(bool g:{false,true}) for(uint32_t n=0;n<65536;++n) {
        reset();
        GCode c{}; decodeBinary(c,binary(true,g,uint16_t(n)));
        Commands::executeGCode(&c);
        if(g && n==20) {
            assert(stops==1 && legacyRejected && !effect && !active());
            assert(replies=="Error:G20 unsupported; millimeters only; stop host and restart printer.\r\n");
        } else {
            assert(!legacyRejected && !stops && replies.empty());
            assert(same(effect,expected(g,uint16_t(n))));
            assert(calls==unsigned(effect!=nullptr) && active()==expectedActivity(g,uint16_t(n)));
        }
    }
}
static void rawAscii(const std::string& s, bool admit=true) {
    assert(s.size()<sizeof(frame.bytes));
    frame=ReceiveFrame{};
    std::memcpy(frame.bytes,s.c_str(),s.size()+1);
    frame.length=uint8_t(s.size()+1);
    auto e=ResendEnvelope::ascii(frame.bytes,uint8_t(s.size()));
    GCode& c=commandQueue.writeSlot(); c=GCode{};
    assert(GCodeInput::parseAscii(c,reinterpret_cast<char*>(frame.bytes)));
    if(admit)GCodeInput::checkAndPushCommand(c,e);
    else Commands::executeGCode(&c);
    pendingAck.service();
}
static void wire(unsigned format, bool g, uint16_t n, uint16_t line) {
    if(!format){rawAscii(numbered(line,std::string(g?"G":"M")+std::to_string(n)));return;}
    auto b=binary(format==2,g,n,line);
    frame=ReceiveFrame{}; frame.binary=true;
    std::memcpy(frame.bytes,b.data(),b.size()); frame.length=uint8_t(b.size());
    auto e=ResendEnvelope::binary(frame.bytes,frame.length);
    GCode& c=commandQueue.writeSlot();c=GCode{};
    const bool ok=GCodeInput::parseBinary(c,frame.bytes,frame.length);
    assert(ok);e.binaryParsed(ok);
    GCodeInput::checkAndPushCommand(c,e);pendingAck.service();
}
static std::string ack(unsigned n) {return "ok "+std::to_string(n)+"\r\n";}
static void received(unsigned line,bool activity,const char* want=nullptr) {
    assert(replies==ack(line) && GCodeInput::peekCurrentCommand() && !effect && !active());
    Commands::commandLoop();
    assert(!GCodeInput::peekCurrentCommand() && active()==activity && same(effect,want));
    assert(replies==ack(line));
    clearEffect();
}
static void wireContract(unsigned format) {
    reset(); const uint16_t unknownG=format==2?65535:2, unknownM=format==2?65535:85;
    wire(format,true,unknownG,1);received(1,expectedActivity(true,unknownG));
    wire(format,false,unknownM,2);received(2,false);
    wire(format,true,21,3);received(3,expectedActivity(true,21));
    wire(format,true,1,4);received(4,true,"queueLinearMove");
    wire(format,true,unknownG,4); // duplicate must not renew inactivity
    assert(replies=="skip 4\r\nok\r\n" && !GCodeInput::peekCurrentCommand() && !active());
    clearEffect();
    assert(checkedStream==(format?ReplayMode::Binary:ReplayMode::Ascii));
    recovery.fault(5,true,now);recovery.service(now,true,true,[](uint32_t n){return n==5;});
    assert(recovery.phase()==ReplayPhase::Waiting);
    wire(format,true,unknownG,6);
    assert(replies.empty() && !GCodeInput::peekCurrentCommand() && recovery.phase()==ReplayPhase::Waiting);
    wire(format,true,unknownG,5);
    assert(recovery.phase()==ReplayPhase::Healthy);received(5,expectedActivity(true,unknownG));
    // A queued unknown G that becomes blocked before dispatch is retired,
    // but no refresh. A healthy blocked receive drains ACK without publishing.
    wire(format,true,unknownG,6);assert(replies==ack(6));stopped=true;
    Commands::commandLoop();assert(!GCodeInput::peekCurrentCommand()&&!active()&&!effect);
    clearEffect();wire(format,true,unknownG,7);
    assert(replies==ack(7)&&!GCodeInput::peekCurrentCommand()&&!active());
    reset();settingsBlocked=true;wire(format,true,unknownG,1);
    Commands::commandLoop();
    assert(replies==ack(1)+"Error:EEPROM settings not acknowledged\r\n"&&!active()&&!effect);
    reset();thermal=true;wire(format,true,unknownG,1);
    assert(replies=="Error: THERMAL EMERGENCY\r\nok 1\r\n"&&!GCodeInput::peekCurrentCommand()&&!active());
    reset();transport=true;wire(format,false,unknownM,1);
    assert(replies.empty()&&!GCodeInput::peekCurrentCommand()&&!active());
    reset();wire(format,false,110,1);assert(replies=="ok\r\n"&&!GCodeInput::peekCurrentCommand());
    reset();wire(format,false,112,1);assert(resets==1&&!GCodeInput::peekCurrentCommand()&&!active());
    reset();wire(format,true,20,1);
    assert(stops==1&&legacyRejected&&!GCodeInput::peekCurrentCommand()&&!active());
}
static void other() {
    reset();rawAscii("T1",false);assert(same(effect,"tool")&&!active());
    reset();rawAscii("F1200",false);assert(same(effect,"feedrate")&&!active());
    reset();rawAscii("X2",false);assert(replies=="Unknown command: X2.000\r\n"&&!active());
    reset();rawAscii("M117 literal M112 G20",false);assert(same(effect,"setPanelMessage")&&!stops);
    reset();rawAscii("G2 T1 F1200",false);assert(!effect&&active()==expectedActivity(true,2)&&replies.empty());
    reset();rawAscii("M85 T1 F1200",false);assert(!effect&&!active()&&replies.empty());
    reset();rawAscii("M111 S7",false);assert(!effect&&!stops&&!active()&&replies.empty());
    reset();rawAscii("M111 S264",false);assert(stops==1&&legacyRejected&&!active());
    reset();legacyRejected=true;rawAscii("G2",false);
    assert(!active()&&!effect&&replies=="Error:Job rejected; stop host and restart printer.\r\n");
    reset();legacyRejected=true;rawAscii("M105",false);assert(same(effect,"reportTemperature"));
    reset();thermal=true;rawAscii("G2",false);assert(!effect&&!active()&&replies.empty());
    reset();held=true;wire(0,true,2,1);Commands::commandLoop();
    assert(GCodeInput::peekCurrentCommand()&&!active());held=false;received(1,expectedActivity(true,2));
}
// Healthy decoded-frame stream. Unlike clearEffect(), observation clearing
// here never changes the machine timestamp. Actual keepalive and inactivity
// decisions run; report handlers, physical outputs and UART framing are boundaries.
static void onlineContract(unsigned format, uint32_t start) {
    reset();
    Printer::inactivity = MachineInactivity(4000,9000);
    Printer::inactivity.recordActivity(start);
    serialReceive.lastBusySignal = start;
    uint32_t lastBusy = start;
    uint16_t line = 0;
    const auto command = [&](bool g, uint16_t n) {
        ++line;
        wire(format,g,n,line);
        assert(replies==ack(line) && GCodeInput::peekCurrentCommand() && !effect);
        Commands::commandLoop();
        assert(!GCodeInput::peekCurrentCommand() && replies==ack(line));
        assert(same(effect,expected(g,n)) && calls==unsigned(effect!=nullptr));
        assert(recovery.phase()==ReplayPhase::Healthy && !GCodeInput::transportFailed());
        clearObservations();
    };
    for (uint32_t elapsed : {0u,1u,1999u,2000u,3999u,4000u,4001u,
                             5999u,6000u,8999u,9000u,9001u,12000u}) {
        now = start + elapsed;
        for (uint16_t m : {105,114,115,119,205,113,85,82,83}) command(false,m);
        if (format != 1) {
            command(false,360);
            command(false,3904);
        }
        command(false,format==2 ? 65535 : 85);
        command(true,format==2 ? 65535 : 2);
        for (uint16_t g : {21,90,91,92}) command(true,g);
        // Predecessor reproduces the defect, proposal must expire both timers.
        const bool stepperDue = CU034_PROPOSAL && elapsed > 4000;
        const bool heatDue = CU034_PROPOSAL && elapsed > 9000;
        assert(Printer::inactivity.stepperTimeoutExpired(now)==stepperDue);
        assert(Printer::inactivity.shutdownTimeoutExpired(now)==heatDue);

        GCodeInput::keepAlive(Processing);
        if (uint32_t(now-lastBusy) >= 2000) {
            assert(replies=="busy: processing\r\n");
            lastBusy = now;
        } else {
            assert(replies.empty());
        }
        assert(serialReceive.lastBusySignal==lastBusy);
        assert(Printer::inactivity.stepperTimeoutExpired(now)==stepperDue);
        assert(Printer::inactivity.shutdownTimeoutExpired(now)==heatDue);
        clearObservations();

        pollInactivity();
        assert(motorsOn==!stepperDue && heatersOn==!heatDue);
        assert(allSwitchedOff==heatDue);
    }
    for (uint16_t g : {0,1,4,28}) {
        now += 10000;
        assert(Printer::inactivity.stepperTimeoutExpired(now));
        assert(Printer::inactivity.shutdownTimeoutExpired(now));
        command(true,g);
        assert(!Printer::inactivity.stepperTimeoutExpired(now));
        assert(!Printer::inactivity.shutdownTimeoutExpired(now));
    }
}
static void activeOwners(uint32_t start) {
    for (bool* owner : {&queueActive,&directActive,&jobBusy,&held}) {
        reset();
        Printer::inactivity = MachineInactivity(4000,9000);
        Printer::inactivity.recordActivity(start);
        now = start + 9001;
        *owner = true;
        pollInactivity();
        assert(motorsOn && heatersOn && !allSwitchedOff);
        assert(!Printer::inactivity.stepperTimeoutExpired(now));
        assert(!Printer::inactivity.shutdownTimeoutExpired(now));
        *owner = false;
        now += 4000;
        pollInactivity();
        assert(motorsOn && heatersOn);
        ++now;
        pollInactivity();
        assert(!motorsOn && heatersOn);
        now += 5000;
        pollInactivity();
        assert(!motorsOn && !heatersOn && allSwitchedOff);
    }
}
int main() {
    exhaust();
    for(unsigned format=0;format<3;++format) {
        wireContract(format);
        onlineContract(format,1000);
        onlineContract(format,UINT32_MAX-1000);
    }
    other();
    activeOwners(1000);
    activeOwners(UINT32_MAX-1000);
    std::printf("CU-034 %s: online ACK/status/unknown/keepalive, strict idle deadlines, actuator boundaries, active owners and wrap PASS\n",
                CU034_PROPOSAL ? "proposed policy" : "known predecessor reproduction");
    std::printf("CU-034 board=%d X45=%d: 131072 G/M dispatch cases; ASCII/V1/V2, decoded admission, replay, guards and activity PASS\n",MOTHERBOARD,X45_IS_CASE_FAN);
}
