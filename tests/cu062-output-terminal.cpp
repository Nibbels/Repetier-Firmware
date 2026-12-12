// Actual terminal cut, PrintJob, cancellation/report classes and LCD renderer.
// Only hardware and TX admission are instrumented; no linked timing claim.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include "PrintJob.h"
#include "ThermalEmergencyReport.h"
#include "ThermalEmergencyPanel.h"
#define PSTR(x) x
constexpr int UI_ROWS=4;
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;

static unsigned attempts,thermalVisits,revokes,clears,scans;
static bool blocked,irq=true,heater=true,motorHeld=true,movement=true;
static bool queued=true,direct=true,paused=true,targets=true,eInhibited=false;
static std::vector<std::string> lines;
struct InterruptProtectedBlock {
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
    void unprotect(){irq=saved;}
};
#include "SenseOffsetControl.h"
namespace Printer {
PrintJob printJob;
SenseOffsetControl senseOffsetControl{180};
bool blockAll=false;
enum class ForegroundFault:uint8_t{Transport,DiagnosticStorage,HeatWait};
void stopForTransportFault();void stopForDiagnosticStorageFault();void stopForHeatWaitFault();
void stopForForegroundFault(ForegroundFault);void stopForThermalFault();
void stopTerminalMotionLocked();void discardTerminalMotionLocked();
void latchMotionFault();void finishMotionFault();
bool heatingInhibited(){assert(!irq);return printJob.emergencyLocked();}
void revokeHeaterOutputsLocked(){assert(!irq&&printJob.emergencyLocked());heater=false;++revokes;}
void lockMovement(){assert(!irq&&blockAll&&!heater);movement=false;}
struct Idle{void cancel(){assert(!irq);}} idleStatus;
struct ExtrusionOutput {
    enum class Inhibit{Emergency};
    void inhibit(Inhibit){assert(!irq&&!heater);eInhibited=true;}
} extrusionOutput;
struct Pause{void cancelLocked(){assert(!irq);paused=false;}} pause;
void clearHeaterTargets(){assert(irq&&!heater&&!queued&&!direct&&eInhibited);targets=false;++clears;}
}
using Printer::ExtrusionOutput;
namespace PrintLine {
void abortDirectMoveForEmergency(){assert(!irq&&!heater&&eInhibited);direct=false;}
void discardQueuedMoves(){assert(!irq&&!direct);queued=false;}
}
static void discardScans(){assert(irq&&!queued&&!direct&&!movement);++scans;}
#include "owner.inc"

bool UsbSerial::tryWriteSpan(const char* p,uint8_t n){
    ++attempts;
    assert(irq&&Printer::printJob.emergencyLocked()&&!heater&&!movement&&eInhibited&&motorHeld);
    assert(n<=transmitCapacity&&n>=2&&p[n-2]=='\r'&&p[n-1]=='\n');
    if(blocked)return false;
    lines.emplace_back(p,n);
    return true;
}
namespace ThermalEmergency {
Ledger<3> ledger;
ReportCursor<3> report;
CancellationCursor cancellation;
const Ledger<3>& faultLedger(){return ledger;}
bool liveTemperatureValid(uint8_t){return false;}
#include "report-prefix.inc"
}
struct Temp{float currentTemperatureC=0;} temp;
Temp* tempController[]={&temp,&temp,&temp,&temp};
struct UIDisplay{char before='L',printCols[UI_COLS+1],after='R';void renderEmergencyRow(uint8_t);};
#include "lcd.inc"

static unsigned count(const std::string& line){
    unsigned n=0;for(const auto& actual:lines)n+=actual==line+"\r\n";return n;
}
static void noRelease(){
    auto& job=Printer::printJob;
    job.admitPrintMotion();job.finishPrintMotion();job.leaveCompletion();
    assert(!job.beginStop()&&!job.beginCompletion()&&!job.beginPresentation()&&!job.finishStop(42));
    assert(!job.beginHeatWaitEmergency()&&!job.beginTransportEmergency()&&!job.beginDiagnosticStorageEmergency());
    assert(job.emergencyLocked()&&job.commandsBlocked()&&job.hostCommandsBlocked()&&job.externalChangesBlocked());
    assert(!job.isIdle()&&!job.isPrinting()&&!job.outputRequested()&&!job.completionActive());
    assert(!heater&&!movement&&eInhibited&&motorHeld);
}
static void service(){
    const unsigned before=attempts;
    ThermalEmergency::serviceReport();
    assert(attempts-before<=1); // one whole line per foreground visit
    noRelease();
}
static void promote(){
    // Independent subsequent real thermal evidence; HeatWait itself never
    // populates the ledger or claims a sensor, fire or watchdog failure.
    assert(!ThermalEmergency::ledger.active());
    assert(ThermalEmergency::ledger.record(0,ThermalEmergency::Cause::NoRise,ThermalEmergency::Evidence{}));
    Printer::stopForThermalFault();
    assert(Printer::printJob.thermalEmergency()&&!Printer::printJob.heatWaitEmergency());
    ThermalEmergency::report.requestReplay();
}
int main(int argc,char**argv){
    assert(argc>=2&&argc<=4);
    const int mode=std::atoi(argv[1]);
    const bool printing=argc>=3&&std::atoi(argv[2]);
    const unsigned promoteAfter=argc>=4?unsigned(std::atoi(argv[3])):5;
    assert(mode>=0&&mode<5&&(promoteAfter==0||promoteAfter==1||promoteAfter==5));
    auto& job=Printer::printJob;
    if(printing)job.admitPrintMotion();
    assert(!ThermalEmergency::ledger.active());
    if(mode==0)Printer::stopForDiagnosticStorageFault();
    else if(mode==1)Printer::stopForTransportFault();
    else if(mode==4)Printer::stopForHeatWaitFault();
    else Printer::latchMotionFault();
    if(mode==3)Printer::finishMotionFault();
    assert(revokes==1&&motorHeld&&irq&&!ThermalEmergency::ledger.active());
    if(mode!=2)assert(!queued&&!direct&&!paused&&!targets&&clears==1&&scans==1);
    else assert(queued&&direct&&paused&&targets&&!clears&&!scans);
    const unsigned cause=mode==4?3:mode>=2?2:unsigned(mode);
    const char* labels[]={"DIAGNOSTIC STORAGE FAULT","COMMUNICATION LOST","MOTION FAULT","HEAT WAIT FAILED"};
    const char* lcd[]={"STORAGE FAULT","COMMUNICATION","MOTION FAULT","HEAT WAIT FAILED"};
    const char* hints[]={"CHECK STORAGE","CHECK SERIAL","CHECK MOTION","CHECK HEATING"};
    const char* prefixes[]={"fatal: ","!! ","Error: "};
    UIDisplay u;
    for(int row=0;row<4;++row){
        u.renderEmergencyRow(row);
        assert(u.before=='L'&&u.after=='R');
        const char* expected=row==0?lcd[cause]:row==1?"PRINT STOPPED":row==2?hints[cause]:"RESTART PRINTER";
        assert(std::strcmp(u.printCols,expected)==0);
    }
    for(unsigned n=0;n<5;++n){
        if(n==promoteAfter)promote();
        blocked=true;
        for(unsigned retry=0;retry<32;++retry){service();assert(lines.size()==n);}
        blocked=false;service();assert(lines.size()==n+1);
        if(n==0)assert(lines.back()=="RequestStop:\r\n");
        else if(n==1)assert(lines.back()=="// action:cancel\r\n");
        else if(promoteAfter==5)assert(lines.back()==std::string(prefixes[n-2])+labels[cause]+"\r\n");
        else if(n==2)assert(lines.back()=="Error: THERMAL EMERGENCY\r\n");
        if(n<promoteAfter)assert(!ThermalEmergency::ledger.active());
    }
    if(promoteAfter==5){
        for(unsigned n=0;n<32;++n){service();assert(lines.size()==5);}
        promote();service();assert(lines.back()=="Error: THERMAL EMERGENCY\r\n");
    }
    // Report replay and severity escalation must never restart cancellation.
    for(unsigned n=0;n<160;++n)service();
    ThermalEmergency::report.requestReplay();
    assert(ThermalEmergency::ledger.record(0,ThermalEmergency::Cause::OverTemperature,ThermalEmergency::Evidence{}));
    for(unsigned n=0;n<160;++n)service();
    assert(count("RequestStop:")==1&&count("// action:cancel")==1);
    assert(count("Error: FIRE WARNING")>=1&&revokes==1&&clears==1&&scans==1);
    u.renderEmergencyRow(0);assert(std::strcmp(u.printCols,"FIRE WARNING")==0);
    assert(job.thermalEmergency()&&!queued&&!direct&&!paused&&motorHeld);
    std::printf("LCD%dx4 cause %d/%s promotion-after-%u: real cut/cancellation, atomic TX retry, once-before-diagnosis, no release PASS\n",UI_COLS,mode,printing?"printing":"idle",promoteAfter);
}
