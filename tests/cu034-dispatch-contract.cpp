// CU-034: actual source fragments with instrumented downstream owners.
// Independent wire flags and dispatch oracle; no production parser changes.
// Real dispatcher, linear admission wrapper, wait lifetime and idle policy;
// other downstream handlers and physical actuator/queue boundaries are mocks.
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
static bool diagnosticActive, diagnosticFault, storageTerminal;
static unsigned diagnosticContinues, diagnosticServices, diagnosticTerminalServices, storageStops;
static bool held, panelHeld, maintenance, scanHeld;
static bool queueActive, directActive, jobBusy, motorsOn, heatersOn, allSwitchedOff;
static bool startActive, scanActive, tuning, motionAllowed, queueAdmitted;
static unsigned queueCalls, motorOffCalls, heatOffCalls, fanOffCalls;
// Exercise both one- and two-tool actuator loop boundaries, not pin behavior.
#define NUM_EXTRUDER (MOTHERBOARD == DEVICE_TYPE_RF1000 ? 1 : 2)
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER + 1)
struct TemperatureController {
    float targetTemperatureC;
    static bool autotuneActive() { return tuning; }
};
static TemperatureController controllers[NUM_TEMPERATURE_LOOPS];
static TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
static uint8_t duty[NUM_TEMPERATURE_LOOPS];
static bool isAnyScanRunning() { return scanActive; }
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
uint8_t outputDuty(uint8_t h) { assert(h < NUM_TEMPERATURE_LOOPS); return duty[h]; }
char readFlashByte(const char* p) { return *p; }
bool takeCompensationTick() { return false; }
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
bool UsbSerial::tryWriteSpan(const char* p, uint8_t n) { replies.append(p, n); return true; }
namespace ThermalEmergency {
void requestLiveReport() { ++liveReports; }
void requestDiagnosticReplay() { ++replayReports; }
}
namespace Printer {
MachineInactivity inactivity;
bool blockAll = false;
bool heatingInhibited() { return thermal || transport || storageTerminal || blockAll; }
struct Job {
    bool emergencyLocked() const { return thermal || transport || storageTerminal; }
    bool nonThermalEmergency() const { return transport || storageTerminal; }
    bool motionEmergencyPending() const { return false; }
    bool isBusy() const { return jobBusy; }
    bool commandsBlocked() const { return stopped || emergencyLocked(); }
    bool hostCommandsBlocked() const { return commandsBlocked(); }
    bool externalChangesBlocked() const { return commandsBlocked() || jobBusy; }
    bool outputRequested() const { return false; }
    void finishAndPresent() { mark("finishAndPresent"); }
    void servicePendingOutput(uint32_t) {}
} printJob;
struct Pause {
    bool isSettled() const { return held; }
    bool blocksCalibration() const { return held; }
    bool isPaused() const { return held; }
} pause;
struct Start {
    void run(GCode&) { mark("startLine"); }
    bool active() const { return startActive; }
} startLine;
bool legacySimulationRejected() { return legacyRejected; }
void latchOutputInhibit(bool flag) { assert(!flag); legacyRejected = true; }
void stopPrint() { ++stops; stopped = true; }
void finishMotionFault() { assert(false); }
void stopForTransportFault() { transport = true; }
void stopForDiagnosticStorageFault() { assert(!printJob.emergencyLocked()); storageTerminal = true; ++storageStops; }
bool panelJogActive() { return panelHeld; }
void setAccelerationFromGCode(GCode*) { mark("acceleration"); }
void setFeedrate(float f) { assert(f == 1200.0f); mark("feedrate"); }
// Physical outputs are instrumented boundaries, not a hardware proof.
void switchEverythingOff() { allSwitchedOff = true; motorsOn = heatersOn = false; }
void setAllSwitchedOff(bool value) { allSwitchedOff = value; }
bool areAllSteppersDisabled() { return !motorsOn; }
void disableAllSteppersNow() { assert(motorsOn); motorsOn = false; ++motorOffCalls; }
bool queueGCodeCoordinates(GCode* c) {
    ++queueCalls;
    if (!c->hasX()) return false;
    assert(c->X == 1.0f);
    return queueAdmitted;
}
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
void setTemperatureForExtruder(float t, uint8_t h) {
    assert(h < NUM_TEMPERATURE_LOOPS && t == 0);
    assert(controllers[h].targetTemperatureC != 0 || duty[h]);
    controllers[h].targetTemperatureC = 0;
    duty[h] = 0;
    ++heatOffCalls;
    heatersOn = false;
    for (uint8_t i=0; i<NUM_TEMPERATURE_LOOPS; ++i)
        heatersOn = heatersOn || controllers[i].targetTemperatureC != 0 || duty[i];
}
void setHeatedBedTemperature(float t) { setTemperatureForExtruder(t, NUM_EXTRUDER); }
}
namespace EEPROM { bool settingsReady() { return !settingsBlocked; } }
namespace Calibration { bool zOffsetHostCommandPending() { return scanHeld; } }
namespace DiagnosticHistory {
void request() { mark("history"); }
// Instrumented diagnostic media boundary; the extracted command loop retains
// admission, terminal selection and FIFO authority.
bool activeUnit() { return diagnosticActive; }
void continueActive() { assert(diagnosticActive); diagnosticActive = false; ++diagnosticContinues; }
bool takeStorageFault() { const bool result = diagnosticFault; diagnosticFault = false; return result; }
void service(bool terminalSettled) {
    ++diagnosticServices;
    if (terminalSettled) {
        assert(Printer::printJob.emergencyLocked());
        ++diagnosticTerminalServices;
    }
}
}
static void recalculateZCompensation() { assert(false); } // no due CMP tick in this dispatch fixture
static void serviceThermalEmergency() { assert(Printer::printJob.emergencyLocked()); }
namespace Commands {
void executeGCode(GCode*);
void commandLoop();
bool panelJogEntryAllowed();
void checkForPeriodicalActions(FirmwareState) {}
bool serviceTemperatureTick() { return false; }
void serviceStrainGauge() { assert(!Printer::printJob.emergencyLocked()); }
void setFanSpeed(uint8_t speed) { assert(speed == 0); ++fanOffCalls; }
}
static bool isMovingAllowed() {
    mark("queueLinearMove");
    return motionAllowed;
}
#include "wait.inc"
namespace GCodeCommands {
#define STUB1(name) void name(GCode*) { mark(#name); }
#define STUB0(name) void name() { mark(#name); }
#include "linear.inc"
STUB1(dwell) STUB1(homeAxes)
STUB0(selectAbsolutePositioning) STUB0(selectRelativePositioning) STUB1(setLogicalPosition)
STUB0(selectAbsoluteExtrusion) STUB0(selectRelativeExtrusion) STUB1(configureStepperShutdown)
STUB1(setFeedrateMultiplier) STUB1(setFlowMultiplier) STUB1(configureAdvance)
STUB0(finishMotion) STUB1(setManualZOffset) STUB1(requestPrintPause) STUB1(setPauseParkingOffsets)
STUB1(setHotendTemperature) STUB1(reportTemperature) STUB1(startPartFan) STUB0(stopPartFan)
STUB1(waitForHotend) STUB0(waitForTemperatures) STUB1(setBedTemperature) STUB1(waitForBed)
STUB1(setCaseLight) STUB0(turnOnCaseFan) STUB1(scheduleCaseFanOff)
STUB1(setAccessoryFet) STUB1(setMainsOutput)
namespace Calibration {
STUB1(selectBedMesh) STUB1(configureZOffsetScan) STUB1(adjustBedMesh)
}
STUB1(setEmergencyPauseDigits) STUB1(setDigitFlowParameters)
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
    assert(stepper == Printer::inactivity.heatTimeoutExpired(now));
    return !stepper;
}
static void reset() {
    now = 300001;
    Printer::inactivity = MachineInactivity{};
    assert(Printer::inactivity.restorePreferences(1,1));
    Printer::blockAll = false;
    startActive = scanActive = tuning = queueAdmitted = false;
    motionAllowed = true;
    queueCalls = motorOffCalls = heatOffCalls = fanOffCalls = 0;
    for (uint8_t h=0; h<NUM_TEMPERATURE_LOOPS; ++h) {
        controllers[h].targetTemperatureC = h == NUM_EXTRUDER ? 0 : 150;
        tempController[h] = &controllers[h];
        duty[h] = 100; // bed duty-only case must also shut down
    }
    queueActive = directActive = jobBusy = allSwitchedOff = false;
    motorsOn = heatersOn = true;
    stopped = thermal = transport = legacyRejected = settingsBlocked = loss = false;
    diagnosticActive = diagnosticFault = storageTerminal = false;
    diagnosticContinues = diagnosticServices = diagnosticTerminalServices = storageStops = 0;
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
    {3079,"finishAndPresent"},{3105,"setPauseParkingOffsets"},{3912,"startLine"},
    {104,"setHotendTemperature"},{105,"reportTemperature"},{106,"startPartFan"},
    {107,"stopPartFan"},{109,"waitForHotend"},{116,"waitForTemperatures"},
    {140,"setBedTemperature"},{190,"waitForBed"},{355,"setCaseLight"},
    {3009,"selectBedMesh"},{3900,"configureZOffsetScan"},{3901,"configureZOffsetScan"},
    {3902,"adjustBedMesh"},{3075,"setEmergencyPauseDigits"},
    {3911,"setDigitFlowParameters"},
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
// No unconditional dispatch-owned activity on the combined layout. Bare G0/1
// reaches the actual linear wrapper but does not append; dwell/home are route
// witnesses only (their actual owners have separate maintained replays).
static bool expectedActivity(bool, uint16_t) { return false; }
static void word(std::vector<uint8_t>& b, uint16_t v) {
    b.push_back(uint8_t(v)); b.push_back(uint8_t(v>>8));
}
static std::vector<uint8_t> binary(bool v2, bool g, uint16_t n, uint16_t line = 0, bool x = false, uint8_t ps = 0, int32_t p = 0, int32_t s = 0) {
    std::vector<uint8_t> b;
    assert(!ps || v2);assert(ps<=3);
    word(b, uint16_t(0x80 | (g?4:2) | (v2?0x1000:0) | (line?1:0) | (x?8:0) | ((ps&1)?0x800:0) | ((ps&2)?0x400:0)));
    if(v2)word(b,0);
    if(line)word(b,line);
    if(v2)word(b,n);else {assert(n<256);b.push_back(uint8_t(n));}
    if(x) b.insert(b.end(), {0x00,0x00,0x80,0x3f}); // wire float 1.0f
    const auto signedWord = [&](int32_t v) {
        word(b,uint16_t(v));word(b,uint16_t(uint32_t(v)>>16));
    };
    if(ps&2)signedWord(s); // Binary V2 S precedes P, independent wire oracle
    if(ps&1)signedWord(p);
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
static void wire(unsigned format, bool g, uint16_t n, uint16_t line, bool x = false, uint8_t ps = 0, int32_t p = 0, int32_t s = 0) {
    if(!format){
        auto cmd=std::string(g?"G":"M")+std::to_string(n)+(x?" X1":"");
        if(ps&1)cmd+=" P"+std::to_string(p);
        if(ps&2)cmd+=" S"+std::to_string(s);
        rawAscii(numbered(line,cmd));return;
    }
    auto b=binary(format==2,g,n,line,x,ps,p,s);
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
static void retiredMeshGridWire() {
    struct Argument { uint8_t flags; int32_t p, s; };
    const Argument variants[]={{0,0,0},{1,0,0},{1,1,0},{2,0,1},{2,0,9},{3,0,1},{3,1,9}};
    for (unsigned format : {0U,2U}) for (const auto& request : variants) {
        reset();
        queueActive=true;
        wire(format,false,3904,1,false,request.flags,request.p,request.s);
        auto* command=GCodeInput::peekCurrentCommand();
        assert(command && command->hasM() && command->M==3904);
        assert(command->hasP()==bool(request.flags&1) && command->hasS()==bool(request.flags&2));
        if (command->hasP()) assert(command->P==request.p);
        if (command->hasS()) assert(command->S==request.s);
        // While motion is queued, unknown M3904 retires just like any other unknown M-code.
        assert(replies==ack(1) && !active());
        Commands::commandLoop();
        assert(replies==ack(1) && !GCodeInput::peekCurrentCommand());
        assert(!effect && !calls && !queueCalls && queueActive && !active());
        assert(!Printer::inactivity.waitActive() && !requests && !stops && !resets);
    }
}
// M3909 is unknown in healthy ordinary dispatch, not a bypass of the
// existing transport, settings, Stop or terminal admission guards.
static void retiredSenseOffsetWire(){
    struct Argument {uint8_t flags;int32_t p,s;};
    const Argument rows[]={{0,0,0},{1,0,0},{1,7500,0},{1,-1,0},{1,32768,0},
        {2,0,1},{2,0,300},{2,0,0},{2,0,301},{3,7500,180},{3,-1,-1},{3,11000,300}};
    unsigned cases=0;
    for(unsigned format:{0U,2U})for(const auto& row:rows){
        reset();
        wire(format,false,3909,1,false,row.flags,row.p,row.s);
        auto* c=GCodeInput::peekCurrentCommand();
        assert(c&&c->hasM()&&c->M==3909&&c->hasP()==bool(row.flags&1)&&c->hasS()==bool(row.flags&2));
        if(row.flags&1)assert(c->P==row.p);
        if(row.flags&2)assert(c->S==row.s);
        received(1,false);
        assert(!queueCalls&&!stops&&motorsOn&&heatersOn&&!allSwitchedOff);
        reset();settingsBlocked=true;
        wire(format,false,3909,1,false,row.flags,row.p,row.s);
        Commands::commandLoop();
        assert(replies==ack(1)+"Error:EEPROM settings not acknowledged\r\n"&&!active()&&!effect&&!GCodeInput::peekCurrentCommand());
        reset();stopped=true;
        wire(format,false,3909,1,false,row.flags,row.p,row.s);
        assert(replies==ack(1)&&!GCodeInput::peekCurrentCommand()&&!effect&&!active());
        cases+=3;
    }
    assert(cases==72);
    std::printf("Task0043 retired M3909: %u ASCII/V2 payload and ordinary/blocked admission cases PASS\n",cases);
}
static void wireContract(unsigned format) {
    reset(); const uint16_t unknownG=format==2?65535:2, unknownM=format==2?65535:85;
    wire(format,true,unknownG,1);received(1,expectedActivity(true,unknownG));
    wire(format,false,unknownM,2);received(2,false);
    wire(format,true,21,3);received(3,expectedActivity(true,21));
    wire(format,true,1,4);received(4,false,"queueLinearMove");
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
// Actual admission wrapper, with only the machine/queue boundary controlled.
static void moveContract(unsigned format) {
    for (uint16_t g : {0,1}) {
        for (bool allowed : {false,true}) for (bool admitted : {false,true}) {
            reset();
            motionAllowed = allowed;
            queueAdmitted = admitted;
            wire(format,true,g,1,true);
            received(1,allowed && admitted,"queueLinearMove");
            assert(queueCalls == unsigned(allowed));
        }
    }
    reset(); queueAdmitted = true;
    wire(format,true,1,1); received(1,false,"queueLinearMove");
    assert(queueCalls == 1); // no X, no actual append at instrumented boundary
    wire(format,true,2,2,true); received(2,false);
    assert(queueCalls == 1); // unknown with an axis must not reach planner
}
// The new outer diagnostic owner may defer command dispatch; it cannot
// refresh inactivity or execute an already admitted command in terminal state.
static void diagnosticContract(unsigned format) {
    reset(); queueAdmitted = true;
    wire(format,true,1,1,true);
    auto* const admitted = GCodeInput::peekCurrentCommand();
    assert(admitted && replies==ack(1) && !active());
    diagnosticActive = true;
    Commands::commandLoop();
    assert(!diagnosticActive && diagnosticContinues==1 && diagnosticServices==0);
    assert(GCodeInput::peekCurrentCommand()==admitted && replies==ack(1));
    assert(!effect && queueCalls==0 && !active());
    received(1,true,"queueLinearMove");
    assert(queueCalls==1);

    reset(); queueAdmitted = true;
    wire(format,true,1,1,true);
    assert(GCodeInput::peekCurrentCommand() && replies==ack(1));
    diagnosticActive = true;
    thermal = true;
    Commands::commandLoop();
    assert(!diagnosticActive && diagnosticContinues==1 && diagnosticServices==0);
    assert(!GCodeInput::peekCurrentCommand() && replies==ack(1));
    assert(!effect && queueCalls==0 && !active());

    reset(); queueAdmitted = true;
    wire(format,true,1,1,true);
    assert(GCodeInput::peekCurrentCommand() && replies==ack(1));
    diagnosticFault = true;
    Commands::commandLoop();
    assert(storageTerminal && !diagnosticFault && storageStops==1);
    assert(!GCodeInput::peekCurrentCommand() && replies==ack(1));
    assert(!effect && queueCalls==0 && !active());
    assert(diagnosticContinues==0 && diagnosticServices==1 && diagnosticTerminalServices==1);
    Commands::commandLoop();
    assert(storageStops==1 && diagnosticServices==2 && diagnosticTerminalServices==2);
    assert(!effect && queueCalls==0 && !active());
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
static void onlineContract(unsigned format, uint32_t start, uint16_t motorSeconds) {
    reset();
    assert(Printer::inactivity.setStepperTimeoutSeconds(motorSeconds));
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
                             5999u,6000u,299999u,300000u,300001u,
                             599999u,600000u,600001u,700000u}) {
        now = start + elapsed;
        for (uint16_t m : {105,114,115,119,205,113,85,82,83}) command(false,m);
        if (format != 1) {
            command(false,360);
            command(false,3904);
            command(false,3909);
        }
        command(false,format==2 ? 65535 : 85);
        command(true,format==2 ? 65535 : 2);
        for (uint16_t g : {21,90,91,92}) command(true,g);
        // Independent strict elapsed-time oracle in both deadline orders.
        const bool stepperDue = elapsed > uint32_t(motorSeconds)*1000u;
        const bool heatDue = elapsed > 300000u;
        assert(Printer::inactivity.stepperTimeoutExpired(now)==stepperDue);
        assert(Printer::inactivity.heatTimeoutExpired(now)==heatDue);

        GCodeInput::keepAlive(Processing);
        if (uint32_t(now-lastBusy) >= 2000) {
            assert(replies=="busy: processing\r\n");
            lastBusy = now;
        } else {
            assert(replies.empty());
        }
        assert(serialReceive.lastBusySignal==lastBusy);
        assert(Printer::inactivity.stepperTimeoutExpired(now)==stepperDue);
        assert(Printer::inactivity.heatTimeoutExpired(now)==heatDue);
        clearObservations();

        pollInactivity();
        assert(motorsOn==!stepperDue && heatersOn==!heatDue);
        assert(!allSwitchedOff);
        assert(motorOffCalls==unsigned(stepperDue) && fanOffCalls==unsigned(stepperDue));
        assert(heatOffCalls==(heatDue ? NUM_TEMPERATURE_LOOPS : 0u));
    }
    // With no admitted append/actual dwell/home behind the boundary, routing
    // these codes cannot recreate the old blanket write.
    for (uint16_t g : {0,1,4,28}) {
        now += 10000;
        assert(Printer::inactivity.stepperTimeoutExpired(now));
        assert(Printer::inactivity.heatTimeoutExpired(now));
        command(true,g);
        assert(Printer::inactivity.stepperTimeoutExpired(now));
        assert(Printer::inactivity.heatTimeoutExpired(now));
    }
}
static void checkRelease() {
    now += 4000;
    pollInactivity();
    assert(motorsOn && heatersOn);
    ++now;
    pollInactivity();
    assert(!motorsOn && heatersOn);
    now += 295999; // exactly 300000 after the last owner refresh
    pollInactivity();
    assert(!motorsOn && heatersOn);
    ++now;
    pollInactivity();
    assert(!motorsOn && !heatersOn && !allSwitchedOff);
    assert(motorOffCalls==1 && fanOffCalls==1 && heatOffCalls==NUM_TEMPERATURE_LOOPS);
}
static void activeOwners(uint32_t start) {
    for (bool* owner : {&queueActive,&directActive,&jobBusy,&held,&startActive,&scanActive,&tuning}) {
        reset();
        assert(Printer::inactivity.setStepperTimeoutSeconds(4));
        Printer::inactivity.recordActivity(start);
        now = start + 300001;
        *owner = true;
        pollInactivity();
        assert(motorsOn && heatersOn && !allSwitchedOff);
        assert(!Printer::inactivity.stepperTimeoutExpired(now));
        assert(!Printer::inactivity.heatTimeoutExpired(now));
        *owner = false;
        checkRelease();
    }
    reset();
    assert(Printer::inactivity.setStepperTimeoutSeconds(4));
    Printer::inactivity.recordActivity(start);
    now = start + 300001;
    {
        MachineInactivity::WaitOwner outer(Printer::inactivity);
        outer.admit();
        now += 300001;
        pollInactivity();
        assert(motorsOn && heatersOn && !allSwitchedOff);
        assert(!Printer::inactivity.stepperTimeoutExpired(now));
        assert(!Printer::inactivity.heatTimeoutExpired(now));
        assert(Printer::inactivity.waitActive());
    }
    assert(!Printer::inactivity.waitActive());
    checkRelease();
}
int main() {
    exhaust();
    retiredMeshGridWire();
    retiredSenseOffsetWire();
    for(unsigned format=0;format<3;++format) {
        wireContract(format);
        moveContract(format);
        diagnosticContract(format);
        for (uint16_t motorSeconds : {4,600}) {
            onlineContract(format,1000,motorSeconds);
            onlineContract(format,UINT32_MAX-1000,motorSeconds);
        }
    }
    other();
    activeOwners(1000);
    activeOwners(UINT32_MAX-1000);
    std::printf("CU-034 actual candidate: online ACK/status/unknown/keepalive, both deadline orders, independent actuator boundaries, active owners and wrap PASS\n");
    std::printf("CU-034 board=%d X45=%d: 131072 G/M dispatch cases; ASCII/V1/V2, decoded admission, replay, guards and activity PASS\n",MOTHERBOARD,X45_IS_CASE_FAN);
}
