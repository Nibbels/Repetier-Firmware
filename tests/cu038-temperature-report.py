#!/usr/bin/env python3
"""CU-038: independent, actual-source temperature-report contract.

Characterization of the EXISTING protocol, not a specification for a new one.
The source fragments include the scheduler, explicit M105 handler, freshness
state, byte formatter, ACK, terminal live-report service and UART TX ring.
Fixtures supply ADC-conversion publications, optional sensor results, scheduler
flags, retained-report priority and register/interrupt progress. No real host,
sensor conversion, linked AVR timing or physical serial service is inferred.
"""
import hashlib
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"


def between(source, first, last):
    a = source.index(first)
    return source[a:source.index(last, a)]


def function(source, first):
    a = source.index(first)
    # These are top-level definitions with a column-zero closing brace.
    end = re.search(r"(?m)^}[^\n]*", source[a:])
    assert end, first
    return source[a:a + end.end()] + "\n"


def make_fragments():
    names = ("Commands.cpp", "Commands.h", "GCodeThermal.cpp", "GCodeCommands.cpp",
             "GCodeInput.cpp", "GCode.h", "GCodeFields.h", "Extruder.h",
             "TemperatureControl.cpp", "TemperatureReading.h",
             "TemperatureAdcDomain.h", "Communication.cpp", "Communication.h",
             "DecimalDigits.h", "ThermalEmergency.h", "ThermalFaultCatalog.h", "ThermalEmergencyReport.h",
             "UsbSerial.cpp", "UsbSerial.h")
    s = {name: (FW / name).read_text() for name in names}
    for name in names:
        print(f"CU038 source SHA256 {name}: {hashlib.sha256((FW / name).read_bytes()).hexdigest()}")
    report = function(s["Commands.cpp"], "void Commands::printTemperatures(")
    assert "case 105: return reportTemperature(com);" in s["GCodeCommands.cpp"]
    assert "static void printTemperatures(bool showRaw = false);" in s["Commands.h"]
    # Audit the receiver boundary independently of the direct dispatch fixture.
    ingress = s["GCodeInput.cpp"]
    admitted = ingress.index("if(admitted)commandQueue.publish();")
    assert admitted < ingress.index("stageAck(serialReceive.currentLineNumber);", admitted)
    assert "if(Printer::printJob.emergencyLocked() && UsbSerial::transmitFree()!=UsbSerial::transmitCapacity)return;" in ingress
    com = s["Communication.cpp"]
    tokens = sorted(set(re.findall(r"Com::(t\w+)", report)) | {"tNAN", "tINF"})
    defs = [re.search(r"(?m)^FSTRINGVALUE\(Com::" + token + r",.*$", com)[0]
            for token in tokens]
    # On LP64 hosts int32_t and int are aliases; omit only the AVR forwarding
    # overloads, NOT any formatter logic. All replay values fit AVR int.
    decl = between(s["Communication.h"], "    static void printNumber(", "}; // Com")
    for line in ("    static void printF(FSTRINGPARAM(text), int value);\n",
                 "    static void printFLN(FSTRINGPARAM(text), int value);\n",
                 "    static inline void print(int value) { print((int32_t)value); }\n"):
        assert decl.count(line) == 1, line
        decl = decl.replace(line, "")
    fmt = com[com.index("void Com::printFLN(FSTRINGPARAM(text))"):]
    for marker in ("void Com::printF(FSTRINGPARAM(text), int value)",
                   "void Com::printFLN(FSTRINGPARAM(text), int value)"):
        part = function(fmt, marker)
        fmt = fmt.replace(part, "", 1)
    control = s["TemperatureControl.cpp"]
    display = re.search(r"(?m)^    bool displayReadingFresh\([^}]+^    }",
                        s["Extruder.h"])[0]
    normal = "\n".join((report,
                        "namespace GCodeCommands {\n" + function(
                            s["GCodeThermal.cpp"], "void reportTemperature(") + "}\n",
                        function(s["Commands.cpp"], "static bool serviceTransportFailure("),
                        function(s["Commands.cpp"], "bool Commands::serviceTemperatureTick("),
                        function(s["Commands.cpp"], "static void serviceThermalEmergency() {"),
                        function(s["Commands.cpp"], "void Commands::checkForPeriodicalActions(")))
    # Execute the real M105 terminal branch after healthy terminal admission;
    # sequencing, replay/rejection and parser coverage remain in receiver tests.
    branch = between(ingress, "if(!command.hasG() && command.hasM() && command.M==105) {",
                     "}else if(!command.hasG() && command.hasM() && command.M==115)")
    return {
        "com.inc": "class Com {\npublic:\n" + "\n".join(
            "static const char " + token + "[];" for token in tokens) + "\n" +
            decl + "};\n" + "\n".join(defs) + "\n" + fmt,
        "display.inc": display + "\n",
        "freshness.inc": between(control, "namespace {\n// Foreground-only metadata",
                                 "bool TemperatureController::sampleForControl(") +
                         function(control, "bool TemperatureController::cachedReadingFresh("),
        "normal.inc": normal,
        "uart.inc": between(s["UsbSerial.cpp"], "UsbSerial::Ring<UsbSerial::receiveBufferSize>",
                            "bool UsbSerial::tryWriteResendSpan(") +
                    between(s["UsbSerial.cpp"], "static inline void armTransmit(",
                            "void UsbSerial::flush(") +
                    function(s["UsbSerial.cpp"], "inline void UsbSerial::transmitInterrupt("),
        "ack.inc": between(ingress, "struct PendingAck {", "using ReplayMode="),
        "terminal.inc": "namespace ThermalEmergency {\n" +
                        function(control, "bool liveTemperatureValid(") +
                        re.search(r"(?m)^void requestLiveReport\([^\n]*$", control)[0] + "\n" +
                        function(control, "static void serviceReport(") + "}\n" +
                        function(ingress, "static void emergencyReply(") +
                        function(ingress, "static void emergencyOk(") +
                        "static void terminalIngress(GCode& command) {\n" + branch + "}\n}\n",
    }


HARNESS = r'''
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <algorithm>
#include "GCode.h"
#include "UsbSerial.h"
#include "TemperatureAdcDomain.h"
#include "TemperatureReading.h"
#include "ThermalEmergencyReport.h"
#define FSTRINGPARAM(n) const char* n
#define FSTRINGVALUE(n,v) const char n[]=v;
#define PSTR(s) (s)
#define _BV(n) (1u<<(n))
using std::isnan;
using std::isinf;
using millis_t = uint32_t;
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)

static uint8_t UCSR0B=0, UDR0=0, SREG=0x80;
static constexpr unsigned UDRIE0=5;
#include "uart.inc"
#include "ack.inc"

static std::string capture;
static millis_t now=0;
static bool temperatureTick=false, ringMode=false;
static unsigned thermalTicks=0, transportStops=0;
static uint8_t duty[NUM_TEMPERATURE_LOOPS];
namespace HAL {
    millis_t timeInMilliseconds(){return now;}
    bool takeTemperatureTick(){bool pending=temperatureTick;temperatureTick=false;return pending;}
    bool serialByteAvailable(){return false;}
    bool temperatureTickPending(){return temperatureTick;}
    bool takeScanTick(){return false;}
    bool takeCompensationTick(){return false;}
    bool takeFeatureTick(){return false;}
    uint8_t outputDuty(uint8_t i){assert(i<NUM_TEMPERATURE_LOOPS);return duty[i];}
    char readFlashByte(const char* p){return *p;}
    void serialWriteByte(char c){if(ringMode)UsbSerial::write(uint8_t(c));else capture+=c;}
}
#include "com.inc"

struct TemperatureController {
    uint8_t pwmIndex;
    int16_t currentTemperature;
    float currentTemperatureC, targetTemperatureC;
    bool cachedReadingFresh(uint32_t now,bool forDisplay) const;
#include "display.inc"
};
#include "freshness.inc"

struct Extruder {
    TemperatureController tempControl;
    static Extruder* current;
    static void manageTemperatures(){++thermalTicks;}
};
static Extruder extruder[NUM_EXTRUDER];
Extruder* Extruder::current=&extruder[0];
static TemperatureController heatedBedController;
static TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
static bool chamberValid=false, gaugeValid=false;
#ifdef X35_ADC_CHANNEL
static bool readOptionalSensorTemperature(float& c){c=23.5f;return chamberValid;}
#endif
namespace Printer {
    struct {
        bool locked=false, nonThermal=false;
        bool motionEmergencyPending() const{return false;}
        bool emergencyLocked() const{return locked;}
        bool nonThermalEmergency() const{return nonThermal;}
        bool transportEmergency() const{return nonThermal;}
        bool diagnosticStorageEmergency() const{return false;}
        bool heatWaitEmergency() const{return false;}
        bool completionActive() const{return false;}
    } printJob;
    struct {bool active() const{return false;}} startLine;
    struct {
        bool readDigits(millis_t,int16_t& d) const{d=-42;return gaugeValid;}
        int16_t effectiveZeroOffset() const{return 7;}
        void settleTerminalTransfer(){gaugeValid=false;}
    } strainGauge;
    bool panelJogActive(){return false;}
    void servicePanelJog(){}
    void finishMotionFault(){assert(false);}
    void stopForTransportFault(){++transportStops;printJob.locked=printJob.nonThermal=true;}
}
struct {
    void slowAction(){}
    void serviceDisplay(){}
    void refreshEmergencyPage(){}
    bool needsFastKeyService(millis_t){return false;}
} uid;
namespace Lighting {void serviceAlarm(millis_t){}}
class GCodeInput {
public:
    static void serviceTransportTx(){}
    static bool transportFailed(){return UsbSerial::transportFailed();}
    static void serviceEmergencyInput(){}
    static void readFromSerial(){}
    static void keepAlive(FirmwareState){} // separate wire busy/receiver tests
    static GCode fixtureM105(bool raw,float x){
        GCode c{};c.params=GCodeFields::MField|(raw?GCodeFields::XField:0);c.M=105;c.X=x;return c;
    }
};
class Commands {
public:
    static void printTemperatures(bool showRaw=false);
    static void checkForPeriodicalActions(FirmwareState);
    static bool serviceTemperatureTick();
    static void serviceStrainGauge(){}
};
void recalculateZCompensation(){}
void loopFeatures(){}
void handleScanWorkTasks(bool){}
#include "normal.inc"

namespace ThermalEmergency {
    struct {bool active() const{return Printer::printJob.locked;}} ledger;
    struct Priority {
        ReportProgress progress=ReportProgress::Idle;
        template<class A,class B> ReportProgress service(A&,B&){return progress;}
        template<class B> ReportProgress service(bool,B&){return progress;}
    } report,cancellation;
    // The actual service consumes these fields, initialized exactly as in
    // TemperatureControl.cpp; retained evidence cursor behavior has its own replay.
    static bool liveRequested=false;
    static uint32_t lastLiveReport=0;
    static uint8_t liveChannel=0;
}
static struct {uint32_t currentLineNumber=0;} serialReceive;
#include "terminal.inc"

static void init(){
    for(unsigned i=0;i<NUM_EXTRUDER;++i)tempController[i]=&extruder[i].tempControl;
    tempController[NUM_EXTRUDER]=&heatedBedController;
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i){
        auto& h=*tempController[i];
        h.pwmIndex=i;h.currentTemperature=int16_t(102+8*i);
        const bool bed=i==NUM_EXTRUDER;
        h.currentTemperatureC=bed?60.5f:i?198.0f:205.5f;
        h.targetTemperatureC=bed?65.0f:i?200.0f:215.0f;
        duty[i]=bed?255:i?0:17;
    }
}
static void publication(unsigned i,int age){
    controllerReadings[i]={now-uint32_t(std::max(age,0)),
                           age<0?ReadingState::Invalid:ReadingState::Control};
}
static void publishAll(){
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)publication(i,0);
}
static void explicitReport(bool raw,float x=0){
    auto c=GCodeInput::fixtureM105(raw,x);
    GCodeCommands::reportTemperature(&c);
}
static void periodic(FirmwareState state,bool tick){
    const unsigned before=thermalTicks;
    temperatureTick=tick;Commands::checkForPeriodicalActions(state);
    assert(thermalTicks==before+unsigned(tick));
}
static std::string drain(){
    std::string result;
    while(UsbSerial::transmitFree()!=63){UsbSerial::transmitInterrupt();result+=char(UDR0);}
    UsbSerial::transmitInterrupt(); // empty UDRE visit
    return result;
}
static void fill(unsigned n){
    for(unsigned i=0;i<n;++i)assert(UsbSerial::tryWrite('p'));
}
static void equal(const std::string& observed,const std::string& expected){
    if(observed!=expected){
        std::fprintf(stderr,"t=%u observed [%s] expected [%s]\n",now,observed.c_str(),expected.c_str());
        std::abort();
    }
}
static void expect(const std::string& expected){
    equal(capture,expected);capture.clear();
}
// Oracle uses independently specified literals and validity masks, not the
// production field constants, formatter, ADC scale or timing predicates.
static std::string golden(unsigned fresh,bool raw,unsigned selected=0,
                          bool chamber=false,bool gauge=false){
    const char* tool[]={"205.5 /215","198.0 /200"};
    const char* pwm[]={"17","0"};
    const char* adc[]={"3990","3982","3974"};
    std::string line;
    if(fresh&(1u<<selected))line=std::string("T:")+tool[selected];
    line+=std::string(" @:")+pwm[selected];
    if(fresh&(1u<<NUM_EXTRUDER)){
        line+=" B:60.5 /65";
        if(raw)line+=" RAW"+std::to_string(NUM_EXTRUDER)+":"+adc[NUM_EXTRUDER];
    }
    line+=" B@:255";
#if NUM_EXTRUDER > 1
    for(unsigned i=0;i<2;++i){
        const std::string id=std::to_string(i);
        if(fresh&(1u<<i))line+=" T"+id+":"+tool[i];
        line+=" @"+id+":"+pwm[i];
        if(raw&&(fresh&(1u<<i)))line+=" RAW"+id+":"+adc[i];
    }
#endif
#ifdef X35_ADC_CHANNEL
    if(chamber)line+=" C:23.5 /0 C@:0";
#else
    (void)chamber;
#endif
    if(gauge)line+="  F:-42 /7 @:0";
    return line+"\r\n";
}
static unsigned allFresh(){return (1u<<NUM_TEMPERATURE_LOOPS)-1;}
static void at(uint32_t t){now=t;publishAll();}
static void timing(){
    const auto normal=golden(allFresh(),false),raw=golden(allFresh(),true);
    at(0);explicitReport(false);expect("");
    at(1);explicitReport(true);expect("");
    at(1000);periodic(WaitHeater,true);expect("");explicitReport(true);expect("");
    at(1001);explicitReport(false,88);expect(normal);
    at(1002);explicitReport(true,0);expect("");periodic(WaitHeater,true);expect("");
    at(2001);explicitReport(false);expect("");periodic(WaitHeater,true);expect("");
    at(2002);periodic(WaitHeater,false);expect("");periodic(WaitHeater,true);expect(normal);
    at(2003);explicitReport(true,-7);expect("");
    at(3002);explicitReport(true,8);expect("");
    at(3003);explicitReport(true,-7);expect(raw);explicitReport(false);expect("");
    at(4003);periodic(WaitHeater,true);expect("");
    at(4004);periodic(WaitHeater,true);expect(normal);
    at(5005);periodic(NotBusy,true);expect("");periodic(Processing,true);expect("");
    periodic(Paused,true);expect("");periodic(Calibrating,true);expect("");
    explicitReport(true,0);expect(raw);
}
static void wrap(){
    const auto normal=golden(allFresh(),false),raw=golden(allFresh(),true);
    at(UINT32_MAX-980);periodic(WaitHeater,true);expect(normal);
    at(19);explicitReport(true);expect("");
    // At 20 ms, age 150 means the ADC publication preceded the wrap.
    at(20);publication(0,150);explicitReport(true);expect(raw);
    at(1020);periodic(WaitHeater,true);expect("");
    at(1021);periodic(WaitHeater,true);expect(normal);
    at(2022);publication(0,151);explicitReport(true);expect(golden(allFresh()&~1u,true));
}
static void matrix(){
    const int ages[]={-1,0,100,101,150,151};
    unsigned combos=1;for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)combos*=6;
    unsigned cases=0;size_t maximum=0;
    for(unsigned s=0;s<NUM_EXTRUDER;++s)for(unsigned bits=0;bits<8;++bits)
        for(unsigned n=0;n<combos;++n){
            now+=1001;
            unsigned v=n,fresh=0;
            for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i){
                const int age=ages[v%6];v/=6;
                publication(i,age);
                if(age>=0&&age<=150)fresh|=1u<<i;
            }
            Extruder::current=&extruder[s];
            const bool raw=bits&1;
            chamberValid=bits&2;gaugeValid=bits&4;
            explicitReport(raw,raw?0.0f:77.0f);
            const auto expected=golden(fresh,raw,s,chamberValid,gaugeValid);
            maximum=std::max(maximum,capture.size());expect(expected);++cases;
        }
    std::printf("freshness/selection/RAW/chamber/gauge cases=%u max_fixture_bytes=%zu\n",cases,maximum);
}
static void ack(){
    // Actual ACK intent and atomic ring publication; decoded command admission
    // itself remains the responsibility of the actual receiver replay.
    PendingAck a;
    fill(60);assert(a.stage(17)&&!a.stage(18));assert(!a.service()&&a.pending);
    equal(drain(),std::string(60,'p'));assert(a.service()&&!a.pending);assert(a.service());
    at(1000);explicitReport(true);expect("");equal(drain(),"ok 17\r\n");
    assert(a.stage(18)&&a.service());equal(drain(),"ok 18\r\n");
    at(1001);explicitReport(false);expect(golden(allFresh(),false));
    at(1002);assert(a.stage(19)&&a.service());explicitReport(true);
    expect("");equal(drain(),"ok 19\r\n");
}
static void blockedNormal(){
    // No ISR retirement during this intentionally starved attempt. This is
    // a transport functional fault witness, NOT a worst-case cycle estimate.
    at(1001);fill(53);ringMode=true;explicitReport(true);
    assert(UsbSerial::blockingTxFailed()&&UsbSerial::transmitFree()==0);
    equal(drain(),std::string(53,'p')+golden(allFresh(),true).substr(0,10));
    assert(!Printer::printJob.locked);
    periodic(WaitHeater,true);assert(Printer::printJob.locked&&transportStops==1);
    equal(drain(),"");
}
static void terminal(){
    using namespace ThermalEmergency;
    Printer::printJob.locked=true;
    at(0);serialReceive.currentLineNumber=42;
    auto c=GCodeInput::fixtureM105(true,0);terminalIngress(c);
    assert(liveRequested);equal(drain(),"ok 42\r\n");
    cancellation.progress=ReportProgress::Blocked;serviceReport();equal(drain(),"");assert(liveChannel==0);
    cancellation.progress=ReportProgress::Idle;report.progress=ReportProgress::Sent;
    serviceReport();equal(drain(),"");assert(liveChannel==0);
    report.progress=ReportProgress::Idle;fill(63);serviceReport();
    assert(liveRequested&&liveChannel==0&&!UsbSerial::blockingTxFailed());
    equal(drain(),std::string(63,'p'));
    serviceReport();equal(drain(),"T:205.5 /0 @:0 B:60.5 /0 B@:0\r\n");
    assert(liveChannel==1);
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i){
        const bool bed=i==NUM_EXTRUDER;
        serviceReport();
        equal(drain(),std::string("Thermal live ")+(bed?"BED":i?"E1":"E0")+" C: "+
              (bed?"60.5":i?"198.0":"205.5")+" commanded PWM:0\r\n");
    }
    assert(!liveRequested&&liveChannel==0);
    at(999);serviceReport();equal(drain(),"");
    at(1000);for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)publication(i,-1);
    serviceReport();equal(drain(),"Thermal live: no valid T/B reading\r\n");
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i){
        serviceReport();equal(drain(),std::string("Thermal live ")+
            (i==NUM_EXTRUDER?"BED":i?"E1":"E0")+" C: unknown commanded PWM:0\r\n");
    }
    assert(!liveRequested&&liveChannel==0);
    // Explicit terminal request bypasses its own periodic threshold. X has
    // no RAW semantics in the terminal path; the normal filter is separate.
    auto plain=GCodeInput::fixtureM105(false,0);serialReceive.currentLineNumber=43;
    terminalIngress(plain);equal(drain(),"ok 43\r\n");
    serviceReport();equal(drain(),"Thermal live: no valid T/B reading\r\n");
    assert(!UsbSerial::blockingTxFailed());
}
int main(int argc,char** argv){
    assert(argc==2);init();
    const std::string mode=argv[1];
    if(mode=="timing")timing();
    else if(mode=="wrap")wrap();
    else if(mode=="matrix")matrix();
    else if(mode=="ack")ack();
    else if(mode=="blocked-normal")blockedNormal();
    else if(mode=="terminal")terminal();
    else assert(false);
    std::printf("CU038 PASS tools=%d chamber=%d %s\n",NUM_EXTRUDER,
#ifdef X35_ADC_CHANNEL
                1,
#else
                0,
#endif
                argv[1]);
}
'''


def main():
    fragments = make_fragments()
    # requestLiveReport is deliberately a one-line definition; do not capture
    # adjacent requestDiagnosticReplay when selecting top-level functions.
    for tools in (1, 2):
        for chamber in (False, True):
            with TemporaryDirectory(prefix="cu038-") as directory:
                d = Path(directory)
                for name, body in fragments.items():
                    (d / name).write_text(body)
                (d / "replay.cpp").write_text(HARNESS)
                exe = d / "replay"
                cmd = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                       "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                       "-fno-sanitize-recover=all", f"-DNUM_EXTRUDER={tools}",
                       "-I", str(FW), "-I", str(d)]
                if chamber:
                    cmd += ["-DX35_ADC_CHANNEL=1"]
                subprocess.run(cmd + [str(d / "replay.cpp"), "-o", str(exe)], check=True)
                for case in ("timing", "wrap", "matrix", "ack", "blocked-normal", "terminal"):
                    subprocess.run([str(exe), case], check=True)


if __name__ == "__main__":
    main()
