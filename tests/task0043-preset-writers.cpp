#include "task0043-selection-settings-fixture.inc"
using Printer::senseOffsetControl;

// Observe authorization only. An automatic P proposal is not installed;
// taking the real observation must not itself write P, S or durable values.
static bool finish(bool admitted=true){
    InterruptProtectedBlock lock;
    const bool authorized=senseOffsetControl.takeObservationLocked();
    return authorized&&admitted;
}
static bool begin(){InterruptProtectedBlock lock;return senseOffsetControl.beginObservationLocked();}
static bool prepare(){InterruptProtectedBlock lock;return senseOffsetControl.prepareObservationLocked();}
struct Event {const char* name;void (*act)();bool revoke;};
const Event events[]={
    {"read",+[]{auto a=senseOffsetControl.limits();assert(senseOffsetControl.limitsMatch(a));senseOffsetControl.storedLimits();},false},
    {"numeric-reset",+[]{senseOffsetControl.resetWindow();},false},
    {"same-P",+[]{assert(senseOffsetControl.setThresholdDigits(senseOffsetControl.limits().thresholdDigits));},true},
    {"P-ABA",+[]{auto p=senseOffsetControl.limits().thresholdDigits;assert(senseOffsetControl.setThresholdDigits(1600));assert(senseOffsetControl.setThresholdDigits(p));},true},
    {"same-cap",+[]{assert(senseOffsetControl.publishStoredLimits(1000,90));},true},
    {"cap-ABA",+[]{assert(senseOffsetControl.publishStoredLimits(1000,100));assert(senseOffsetControl.publishStoredLimits(1000,90));},true},
    {"saved-ABA",+[]{assert(senseOffsetControl.publishStoredLimits(2400,200));assert(senseOffsetControl.publishStoredLimits(1000,90));},true},
    {"selection-boundary",+[]{senseOffsetControl.beginSelection();},true},
    {"up",+[]{UIDisplay::senseOffsetUpAction();},true},
    {"down",+[]{UIDisplay::senseOffsetDownAction();},true},
    {"up-down",+[]{UIDisplay::senseOffsetUpAction();UIDisplay::senseOffsetDownAction();},true},
    {"menu-P",+[]{menu(UI_ACTION_SENSEOFFSET_DIGITS,1);},true},
    {"menu-S",+[]{menu(UI_ACTION_SENSEOFFSET_MAX,1);},true},
    {"menu-same",+[]{menu(UI_ACTION_SENSEOFFSET_DIGITS,0);},true},
    {"menu-failed-write",+[]{writeOK=false;menu(UI_ACTION_SENSEOFFSET_DIGITS,1);},false},
    {"invalid-P",+[]{assert(!senseOffsetControl.setThresholdDigits(0));},false},
    {"invalid-saved-P",+[]{assert(!senseOffsetControl.publishStoredLimits(499,90));},false},
    {"invalid-saved-S",+[]{assert(!senseOffsetControl.publishStoredLimits(1000,301));},false},
    {"store-invalid-pair",+[]{EEPROM::storeSenseOffsetSettings(1600,301,true,true);},false},
    {"store-no-fields",+[]{EEPROM::storeSenseOffsetSettings(0,0,false,false);},false},
    {"store-failed-pair",+[]{writeOK=false;EEPROM::storeSenseOffsetSettings(1600,100,true,true);},false},
    {"zone-load",+[]{assert(loadSenseZone());},true},
    {"zone-invalid",+[]{eeP=499;assert(!loadSenseZone());},false},
};
int main(){
    static_assert(sizeof(events)/sizeof(events[0])==23,"retained actual writer inventory");
    unsigned cases=0,accepted=0,missedByEquality=0;
    for(int16_t p:{500,600,1000,1200,7500,8800,11000})
    for(bool preparedBefore:{false,true})for(bool exitAdmitted:{false,true})
    for(const auto& e:events){
        resetSettings(1000,90,p);assert(begin());
        if(preparedBefore)assert(prepare());
        const auto initial=senseOffsetControl.limits();
        e.act();assert(interruptsEnabled);
        const auto active=senseOffsetControl.limits(),stored=senseOffsetControl.storedLimits();
        if(e.revoke&&senseOffsetControl.limitsMatch(initial))++missedByEquality;
        const auto beforeWrites=writes;
        assert(!begin()); // equal endpoints never revive a live/revoked owner
        if(!preparedBefore)assert(prepare()==!e.revoke);else assert(!prepare());
        const bool expected=!e.revoke&&exitAdmitted;
        if(finish(exitAdmitted)!=expected){std::fprintf(stderr,"writer %s P=%d prepared=%u admitted=%u\n",e.name,int(p),unsigned(preparedBefore),unsigned(exitAdmitted));assert(false);}
        const auto result=senseOffsetControl.limits(),after=senseOffsetControl.storedLimits();
        assert(result.thresholdDigits==active.thresholdDigits&&result.maxMicrometers==active.maxMicrometers);
        assert(after.thresholdDigits==stored.thresholdDigits&&after.maxMicrometers==stored.maxMicrometers&&writes==beforeWrites);
        assert(!finish()); // consumed, even when final external admission fails
        assert(begin()&&prepare()&&finish());
        ++cases;accepted+=expected;
    }
    assert(cases==644&&accepted==140&&missedByEquality>0);
    std::printf("Task0043 installed writers: %u cases, %u valid observations, %u invalidations missed by active equality; no automatic P/store side effect PASS\n",cases,accepted,missedByEquality);
}
