// Actual target and converted-reading publication sites; supplied DMS
// aperture chronology, temperature values, lease and motion premises.
// This compares a conservative thermal revocation rule, not a shipping
// thermal tolerance, heater grant, state layout or IRQ timing proof.
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "PrintJob.h"
#define private public // fixture access to actual notification enum
#include "PrintPause.h"
#undef private
#include "ZOffset.h"
#include "task0043-observation-fence.inc"
#include "thermal-block.inc"
static Fence aperture;
static volatile bool dirty=true,leaseFault=false;
static TemperatureController other{1,1,260,100,0,1.0f,1.0f,0.0f,100};
static TemperatureController bed{2,1,150,100,0,1.0f,1.0f,0.0f,100};
static TemperatureController* tempController[]={&heater,&other,&bed};
static uint8_t autotuneIndex=255;
static bool autotuneAbortRequested=false;
namespace Printer {
PrintJob printJob;
struct Pause {void hotendTargetChanged(uint8_t,PrintPause::HotendTargetChange){assert(interruptsEnabled);}} pause;
bool heatingInhibited(){return leaseFault||printJob.emergencyLocked();}
}
namespace HAL {void setHeaterDuty(uint8_t channel,uint8_t duty){assert(interruptsEnabled&&channel<NUM_TEMPERATURE_LOOPS&&!duty);}}
namespace HotendCoolers {void refresh(uint8_t){assert(interruptsEnabled);}}
struct Com {static void printErrorFLN(const char*){}};
#define PSTR(x) x
#define UI_STATUS_UPD(x) ((void)0)
static void invalidateLocked(){assert(!interruptsEnabled);aperture.revokeLocked();dirty=true;}
static void invalidate(){InterruptProtectedBlock lock;invalidateLocked();}
static void noteTargetChange(float before,float after){
    assert(interruptsEnabled);
    // All fitted target writers conservatively break the learning window.
    if(before!=after)invalidate();
}
#include "targets.inc"
static void beforeThermalPublication(TemperatureController& t){
    assert(interruptsEnabled);
    // Observe old age BEFORE overwriting its metadata. A recovery cannot
    // erase an invalid interval that occurred between DMS observations.
    if(&t==&heater&&!t.displayReadingFresh())invalidate();
}
static void afterThermalPublication(TemperatureController& t){
    assert(interruptsEnabled);
    if(&t==&heater&&!ready(true))invalidate();
}
static bool eligible(){
    assert(interruptsEnabled);
    return ready(true)&&!Printer::heatingInhibited();
}
static void beginAperture(bool admitted){
    InterruptProtectedBlock lock;
    assert(aperture.beginLocked());
    if(!admitted)invalidateLocked();
}
static void event(unsigned kind){
    assert(interruptsEnabled);
    const auto now=clockNow;
    switch(kind){
    case 0:assert(heater.setTargetTemperature(200));break;
    case 1:publish(now,now);break;
    case 2:assert(heater.setTargetTemperature(210));assert(heater.setTargetTemperature(200));break;
    case 3:measured=197;publish(now,now);measured=200;publish(now,now);break;
    case 4:rawValid=false;publish(now,now);rawValid=true;publish(now,now);break;
    case 5:rawKnown=false;publish(now,now);rawKnown=true;publish(now,now);break;
    case 6:
        heater.configureSensor(2);heater.configureSensor(1);
        heater.tunedSensorType=1;heater.tunedPowerLimit=100;
        assert(heater.setTargetTemperature(200));publish(now,now);break;
    case 7:assert(other.setTargetTemperature(210));assert(other.setTargetTemperature(200));break;
    case 8:assert(bed.setTargetTemperature(70));assert(bed.setTargetTemperature(60));break;
    case 9:publish(now,now-151);publish(now,now);break;
    // Independent fault latches: no candidate notification here. Final
    // commit and new aperture admission must still reject them.
    case 10:{InterruptProtectedBlock lock;assert(Printer::printJob.beginMotionEmergency());break;}
    case 11:{InterruptProtectedBlock lock;assert(Printer::printJob.beginTransportEmergency());break;}
    case 12:{InterruptProtectedBlock lock;assert(Printer::printJob.beginDiagnosticStorageEmergency());break;}
    case 13:{InterruptProtectedBlock lock;assert(Printer::printJob.beginThermalEmergency());break;}
    case 14:leaseFault=true;break;
    case 15:publish(now,now);break; // caller supplies expired old reading, no intervening poll
    case 16:clockNow+=122;break; // old reading age 151 before final lock
    case 17:clockNow+=121;break; // old reading age exactly 150 before final lock
    default:assert(false);
    }
}
static void run(unsigned kind,bool late,bool wrap){
    const uint32_t origin=wrap?UINT32_MAX-400:1000;
    Printer::printJob=PrintJob{};Printer::printJob.admitPrintMotion();leaseFault=false;
    reset();other.tunedSensorType=bed.tunedSensorType=1;other.tunedPowerLimit=bed.tunedPowerLimit=100;
    assert(other.setTargetTemperature(200)&&bed.setTargetTemperature(60));
    assert(!autotuneAbortRequested);
    publish(origin,origin-29);
    {
        InterruptProtectedBlock lock;aperture.discardLocked();dirty=true;
    }
    assert(eligible());beginAperture(true);
    FreshBlock policy;ZOffset offset;
    assert(offset.setPersistentOffset({0,-5},20,1280));
    assert(offset.effectiveSteps()==19);
    const bool permanent=kind>=10&&kind<=14;
    const bool unchanged=kind<=1||kind==17||kind==19;
    unsigned admitted=0,decisions=0,denied=0,firstCommit=0;
    for(unsigned n=1;n<=12;++n){
        const uint32_t end=origin+n*129;
        // Healthy updates leave age 29 at each DMS publication. Scenario
        // 15 omits one thermal update and recovers at age 158. Scenario
        // 16 misses the following early refresh after a delayed commit.
        if(!late&&kind>=18&&n==3){
            // Old reading is still fresh at converter entry; the supplied
            // 1ms conversion delay crosses age 151 or lands at exactly 150.
            const uint32_t entry=end-(kind==18?8:9);
            conversionDelay=1;publish(entry,entry);conversionDelay=0;
        }else if(!(!late&&kind==15&&n==3)&&!(late&&kind==16&&n==5))publish(end-29,end-29);
        clockNow=end;
        if(late&&kind==16&&n==5)publish(end,end);
        if(!late&&n==3&&kind<18)event(kind);
        const bool endpoint=eligible();
        bool accepted,resetWindow=false;
        {
            InterruptProtectedBlock lock;
            if(!endpoint)invalidateLocked();
            aperture.prepareLocked();accepted=aperture.takeLocked();
            if(accepted){resetWindow=dirty;dirty=false;}else dirty=true;
        }
        // Real ADC may start its next conversion before old numeric work.
        // This fixture supplies that ordered chronology, not the bus.
        beginAperture(endpoint);
        const bool truth=unchanged || (late?n<=4||(!permanent&&n>=6):n<3||(!permanent&&n>=4));
        assert(accepted==truth);
        if(!accepted)continue;
        ++admitted;if(resetWindow)policy.revoke();
        const auto before=policy.decisions;
        const auto request=policy.visit({uint16_t(UINT16_MAX-2+n),end-129,end,3000,0,true,false},false);
        const bool decide=policy.decisions!=before;
        const bool expected=unchanged?n==4:late?(n==4||(!permanent&&n==9)):!permanent&&n==7;
        assert(decide==expected&&request==(expected?4:0));
        if(!decide)continue;
        ++decisions;
        const auto increment=offset.prepareSenseIncrement(uint8_t(request),23,1280);
        assert(interruptsEnabled);
        if(late&&decisions==1)event(kind);
        {
            InterruptProtectedBlock lock;
            // Reading metadata is foreground-owned. Check only bounded
            // scalar age and independent latches under the publication
            // lock; no temperature conversion/float arithmetic here.
            if(!dirty&&!Printer::printJob.emergencyLocked()&&!leaseFault&&
                clockNow-controllerReadings[heater.pwmIndex].publishedAt<=TemperatureReading::displayMaxAgeMs){
                offset.applySenseIncrement(increment);firstCommit=n;
            }else{invalidateLocked();++denied;}
        }
        assert(offset.manualMicrometers()==-5&&offset.senseMicrometers()==(firstCommit?23:20));
        if(firstCommit)break;
    }
    assert(firstCommit==(permanent?0:unchanged?4:late?9:7));
    assert(denied==unsigned(late&&!unchanged));
    assert(decisions==(permanent?unsigned(late):1+unsigned(late&&!unchanged)));
    assert(offset.effectiveSteps()==(firstCommit?23:19));
    assert(interruptsEnabled);
    std::printf("Task0043 thermal window: event=%u late=%u wrap=%u accepted=%u decisions=%u veto=%u firstCommit=%u PASS\n",
                kind,unsigned(late),unsigned(wrap),admitted,decisions,denied,firstCommit);
}
int main(){
    unsigned cases=0;
    for(bool wrap:{false,true})for(bool late:{false,true})for(unsigned kind=0;kind<20;++kind){
        if((late&&(kind==15||kind>=18))||(!late&&(kind==16||kind==17)))continue;
        run(kind,late,wrap);++cases;
    }
    assert(cases==70);
    std::printf("Task0043 thermal window: %u actual target/reading-owner cases, supplied ADC chronology PASS\n",cases);
}
