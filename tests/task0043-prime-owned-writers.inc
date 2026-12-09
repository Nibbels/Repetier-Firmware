// Actual controller writer fence plus real LCD/persistence/activation paths.
// Storage transport and event scheduling remain fixture premises. The old
// UI still persists live edits: do not confuse this with the Stage A proposal.
enum class Field {F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX};
struct Patch {
    Field f;int16_t v;
    static Patch word(Field f,int16_t v){return {f,v};}
};
static unsigned writes=0,writerCalls=0;
static bool writeOK=true;
static int16_t eeP=1000,eeS=180;
static bool persist(const Patch* p,uint8_t n){
    assert(n);++writes;if(!writeOK)return false;
    for(unsigned i=0;i<n;++i){
        if(p[i].f==Field::F_RF_MOD_SENSEOFFSET_DIGITS)eeP=p[i].v;
        else eeS=p[i].v;
    }
    return true;
}
namespace EEPROM {void storeSenseOffsetSettings(int16_t,int16_t,bool,bool);}
#include "persist.inc"
struct UIDisplay {void senseOffsetUpAction();void senseOffsetDownAction();} ui;
#include "actions.inc"
namespace Printer {void enableSenseOffsetnow();}
#include "activate.inc"
#include "QueueTask.h"
static struct RetireFixture {
    unsigned pending=0;
    void retireFront(){assert(pending==1);pending=0;}
} queue;
static void retireActivation(){
    InterruptProtectedBlock lock;queue.pending=1;
    auto dispatch=[]()->int {switch(QueueTask::EnableSenseOffset){
#include "dispatch.inc"
        default:assert(false);return 0;
    }};
    assert(dispatch()==1000&&!queue.pending);
}
struct WriterEvent {
    const char* name;
    void (*act)();
    bool revoke;
    int16_t p=1200,s=90,savedP=1000,savedS=180;
    bool automatic=true;
    unsigned writes=0;
    WriterEvent(const char* name,void (*act)(),bool revoke,int16_t p=1200,int16_t s=90,int16_t savedP=1000,int16_t savedS=180,bool automatic=true,unsigned writes=0)
        :name(name),act(act),revoke(revoke),p(p),s(s),savedP(savedP),savedS(savedS),automatic(automatic),writes(writes){}
};
static const WriterEvent writerEvents[]={
    {"read",+[]{auto a=Printer::senseOffsetControl.limits();assert(Printer::senseOffsetControl.limitsMatch(a));Printer::senseOffsetControl.storedLimits();Printer::senseOffsetControl.autoStart();},false},
    {"sample-reset",+[]{Printer::senseOffsetControl.resetWindow();Printer::senseOffsetControl.leaveLearningRange();},false},
    {"same-P",+[]{Printer::senseOffsetControl.setThresholdDigits(1200);},true},
    {"P-ABA",+[]{Printer::senseOffsetControl.setThresholdDigits(1600);Printer::senseOffsetControl.setThresholdDigits(1200);},true},
    {"S-ABA",+[]{Printer::senseOffsetControl.setMaxMicrometers(100);Printer::senseOffsetControl.setMaxMicrometers(90);},true},
    {"saved-ABA",+[]{EEPROM::storeSenseOffsetSettings(2400,200,true,true);EEPROM::storeSenseOffsetSettings(1000,180,true,true);},true,1200,90,1000,180,true,2},
    {"disable",+[]{assert(Printer::senseOffsetControl.disable());},true,0},
    {"activation",+[]{retireActivation();},true,1000,180},
    {"same-auto",+[]{Printer::senseOffsetControl.setAutoStart(true);},true},
    {"auto-off",+[]{Printer::senseOffsetControl.setAutoStart(false);},true,1200,90,1000,180,false},
    {"panel-up",+[]{ui.senseOffsetUpAction();},true,1300,90,1300,180,true,1},
    {"panel-up-down",+[]{ui.senseOffsetUpAction();ui.senseOffsetDownAction();},true,1200,90,1200,180,true,2},
    {"failed-default",+[]{writeOK=false;EEPROM::storeSenseOffsetSettings(2400,200,true,true);},false,1200,90,1000,180,true,1},
};
static const WriterEvent* writerEvent=nullptr;
static unsigned writerWhen=0;
static void invokeWriter(){
    assert(writerEvent&&interruptsEnabled&&Printer::startLine.active());
    ++writerCalls;writerEvent->act();assert(interruptsEnabled);
    // Independent event effect oracle at the write site, before the auto
    // setter could mask any unexpected modification.
    const auto a=Printer::senseOffsetControl.limits(),saved=Printer::senseOffsetControl.storedLimits();
    assert(a.thresholdDigits==writerEvent->p&&a.maxMicrometers==writerEvent->s);
    assert(saved.thresholdDigits==writerEvent->savedP&&saved.maxMicrometers==writerEvent->savedS);
    assert(eeP==writerEvent->savedP&&eeS==writerEvent->savedS&&writes==writerEvent->writes);
    assert(Printer::senseOffsetControl.autoStart()==writerEvent->automatic);
}
