// Actual PrintJob header and Printer entry bodies. Hardware boundaries mocked.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <vector>
#define private public // phase injection for exhaustive phase coverage only
#include "PrintJob.h"
#undef private
using Phase=PrintJob::Phase;
static bool irq,entryIRQ,motors,heat[3],movement,eInhibited,queued,direct,paused,idle,targets;
static unsigned channels,reentry,clears,scans,revokes,normalSteps;
static std::vector<unsigned> order;
static bool thermalDuringClear,settingsBlocked,legacyInhibited;
struct InterruptProtectedBlock{bool old=irq;InterruptProtectedBlock(){irq=false;}~InterruptProtectedBlock(){irq=old;}void unprotect(){irq=old;}};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
enum class ForegroundFault:uint8_t{Transport,DiagnosticStorage,HeatWait};
void stopForTransportFault();void stopForDiagnosticStorageFault();void stopForHeatWaitFault();void stopForForegroundFault(ForegroundFault);
bool heatingInhibited(){assert(!irq);return printJob.emergencyLocked()||settingsBlocked||legacyInhibited;}
void stopTerminalMotionLocked();void discardTerminalMotionLocked();void latchMotionFault();void finishMotionFault();void stopForThermalFault();
}
static void fenced(unsigned e){assert(!irq&&Printer::printJob.emergencyLocked());for(unsigned i=0;i<channels;++i)assert(!heat[i]);order.push_back(e);}
namespace PrintLine {void abortDirectMoveForEmergency(){fenced(5);assert(movement&&eInhibited);direct=false;}void discardQueuedMoves(){fenced(6);assert(!direct);queued=false;}}
struct ExtrusionOutput{enum class Inhibit{Emergency};void inhibit(Inhibit){fenced(3);eInhibited=true;}};
namespace Printer {
void revokeHeaterOutputsLocked(){assert(!irq&&printJob.nonThermalEmergency());++revokes;for(unsigned i=0;i<channels;++i)heat[i]=false;order.push_back(0);if(reentry==1){stopForHeatWaitFault();stopForDiagnosticStorageFault();}}
void lockMovement(){assert(printJob.machineFaulted());fenced(1);movement=true;}
struct Idle{void cancel(){fenced(2);idle=false;}} idleStatus;
ExtrusionOutput extrusionOutput;
struct Pause{void cancelLocked(){fenced(4);paused=false;}} pause;
void clearHeaterTargets(){assert(irq==entryIRQ);assert(!queued&&!direct&&eInhibited);++clears;targets=false;order.push_back(7);if(reentry==2){stopForHeatWaitFault();stopForDiagnosticStorageFault();stopForTransportFault();latchMotionFault();}if(thermalDuringClear){thermalDuringClear=false;stopForThermalFault();}}
}
static void discardScans(){assert(irq==entryIRQ&&!direct&&!queued&&movement&&eInhibited);++scans;order.push_back(8);if(reentry==3){Printer::stopForHeatWaitFault();Printer::stopForDiagnosticStorageFault();Printer::stopForTransportFault();Printer::latchMotionFault();}}
#include "owner.inc"
using namespace Printer;
static void init(Phase phase,bool i,bool m,unsigned n,bool blocked){printJob=PrintJob{};printJob.phase_=phase;irq=entryIRQ=i;motors=m;channels=n;for(unsigned j=0;j<3;++j)heat[j]=true;if(blocked)printJob.beginMechanicalStop();movement=eInhibited=false;queued=direct=paused=idle=targets=true;clears=scans=revokes=normalSteps=reentry=0;thermalDuringClear=settingsBlocked=legacyInhibited=false;order.clear();}
static void cutByThermal(){for(unsigned i=0;i<channels;++i)heat[i]=false;targets=false;stopForThermalFault();}
static void denyOrdinary(){assert(printJob.emergencyLocked()&&printJob.commandsBlocked()&&printJob.hostCommandsBlocked()&&printJob.externalChangesBlocked());printJob.finishPrintMotion();printJob.admitPrintMotion();assert(!printJob.beginStop()&&!printJob.beginCompletion()&&!printJob.beginPresentation()&&!printJob.finishStop(42));printJob.leaveCompletion();assert(!printJob.isIdle()&&!printJob.isBusy()&&!printJob.isPrinting()&&!printJob.outputRequested()&&!printJob.presenting()&&!printJob.completionActive()&&!printJob.finishing()&&!printJob.stopBraking());}
static void disposed(bool m){assert(irq==entryIRQ&&motors==m&&printJob.machineFaulted()&&movement&&eInhibited&&!queued&&!direct&&!paused&&!idle&&!targets);for(unsigned i=0;i<channels;++i)assert(!heat[i]);denyOrdinary();assert(scans==1);}
static bool priorStop(Phase p){
    switch(p){
    case Phase::Braking:case Phase::BrakingOutput:case Phase::Draining:case Phase::DrainingOutput:
    case Phase::CancellingStoppedOutput:case Phase::WaitingToOutput:case Phase::WaitingToIdle:return true;
    default:return false;
    }
}
static void lateHeatWaitKeepsOwner(){
    const auto terminal=printJob.terminal_;
    const auto before=order;
    for(unsigned n=0;n<16;++n){stopForHeatWaitFault();denyOrdinary();}
    assert(printJob.terminal_==terminal&&order==before);
}
int main(){unsigned cases=0;for(Phase p:{Phase::Idle,Phase::Printing,Phase::FinishingPrint,Phase::FinishingIdle,Phase::OutputRequested,Phase::Presenting,Phase::PresentingStopped,Phase::Braking,Phase::BrakingOutput,Phase::Draining,Phase::DrainingOutput,Phase::CancellingStoppedOutput,Phase::WaitingToOutput,Phase::WaitingToIdle})for(bool i:{false,true})for(bool m:{false,true})for(unsigned n:{2u,3u})for(bool blocked:{false,true}){
    for(unsigned r=0;r<4;++r){init(p,i,m,n,blocked);reentry=r;stopForDiagnosticStorageFault();assert(printJob.diagnosticStorageEmergency()&&printJob.nonThermalEmergency()&&!printJob.transportEmergency()&&!printJob.thermalEmergency());disposed(m);assert((order==std::vector<unsigned>{0,1,2,3,4,5,6,7,8}));stopForDiagnosticStorageFault();stopForTransportFault();latchMotionFault();finishMotionFault();assert(revokes==1&&clears==1&&scans==1);cutByThermal();assert(printJob.thermalEmergency()&&!printJob.diagnosticStorageEmergency());stopForDiagnosticStorageFault();disposed(m);assert(revokes==1&&clears==1);++cases;}
    init(p,i,m,n,blocked);thermalDuringClear=true;stopForDiagnosticStorageFault();assert(printJob.thermalEmergency());disposed(m);assert(revokes==1&&clears==1);++cases;
    init(p,i,m,n,blocked);stopForTransportFault();stopForDiagnosticStorageFault();assert(printJob.transportEmergency()&&!printJob.diagnosticStorageEmergency());disposed(m);assert(revokes==1&&clears==1);cutByThermal();disposed(m);++cases;
    for(bool promote:{false,true}){init(p,i,m,n,blocked);latchMotionFault();stopForDiagnosticStorageFault();assert(printJob.motionEmergencyPending()&&direct&&queued&&revokes==1&&scans==0);if(promote)cutByThermal();else finishMotionFault();disposed(m);stopForDiagnosticStorageFault();assert(!printJob.diagnosticStorageEmergency()&&revokes==1&&clears==1);cutByThermal();disposed(m);++cases;}
    init(p,i,m,n,blocked);cutByThermal();stopForDiagnosticStorageFault();assert(printJob.thermalEmergency()&&!printJob.diagnosticStorageEmergency());disposed(m);assert(revokes==0&&clears==0);lateHeatWaitKeepsOwner();++cases;
    // A failed wait cannot acquire an existing Stop/mechanical/settings owner.
    // Healthy Idle/Printing and completion phases instead take the full cut now.
    for(unsigned inhibit:{0u,1u,2u})for(unsigned r=0;r<4;++r){
        init(p,i,m,n,blocked);settingsBlocked=inhibit==1;legacyInhibited=inhibit==2;reentry=r;
        stopForHeatWaitFault();
        if(blocked||priorStop(p)||inhibit){
            assert(!printJob.emergencyLocked()&&printJob.phase_==p&&printJob.machineFaulted()==blocked);
            assert(irq==i&&motors==m&&queued&&direct&&paused&&idle&&targets);
            assert(!movement&&!eInhibited&&!revokes&&!clears&&!scans&&order.empty());
            for(unsigned c=0;c<channels;++c)assert(heat[c]);
        }else{
            assert(printJob.heatWaitEmergency()&&printJob.nonThermalEmergency());disposed(m);
            assert((order==std::vector<unsigned>{0,1,2,3,4,5,6,7,8}));
            lateHeatWaitKeepsOwner();stopForDiagnosticStorageFault();stopForTransportFault();latchMotionFault();finishMotionFault();
            assert(printJob.heatWaitEmergency()&&revokes==1&&clears==1&&scans==1);
            cutByThermal();assert(printJob.thermalEmergency()&&!printJob.heatWaitEmergency());lateHeatWaitKeepsOwner();disposed(m);
        }
        ++cases;
    }
    for(unsigned owner:{0u,1u,2u,3u}){
        init(p,i,m,n,blocked);
        if(owner==0)stopForTransportFault();else if(owner==1)stopForDiagnosticStorageFault();else latchMotionFault();
        if(owner==3)finishMotionFault();
        lateHeatWaitKeepsOwner();++cases;
    }
    if(!blocked&&!priorStop(p)){
        init(p,i,m,n,blocked);thermalDuringClear=true;stopForHeatWaitFault();
        assert(printJob.thermalEmergency()&&!printJob.heatWaitEmergency());disposed(m);
        assert(revokes==1&&clears==1);lateHeatWaitKeepsOwner();++cases;
    }
}std::printf("Owner %u phase/IRQ/holding/2-3-channel/prior-block/reentry/competition cases PASS\n",cases);}
