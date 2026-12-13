// CU-059 independent event oracle. Actual entrypoints are extracted at run time.
// Only hardware, checked Session boundary, irrelevant UI actions and motion wait
// are modeled. No claim about physical bus timing, real storage or linked AVR.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include "BedTemperatureLimit.h"
#include "UiInfoPages.h"

#define PSTR(x) x
#define pgm_read_byte(p) (*(p))
#define pgm_read_word(p) (*(p))
#define UI_TEXT_CONFIGURATION "Configuration"
#if UI_COLS == 16
#define UI_TEXT_RESTORE_DEFAULTS "RestoreDefault"
#else
#define UI_TEXT_RESTORE_DEFAULTS "Restore Defaults"
#endif
#define UI_TEXT_OK "Ok"
constexpr uint8_t UI_ROWS=4, MAX_MENU_LEVELS=6;
constexpr int UI_ACTION_OK=1001, UI_ACTION_RESTORE_DEFAULTS=1126, UI_ACTION_EEPROM_RECOVERY=1677;
constexpr int UI_ACTION_STOP_ACK=1109, UI_ACTION_RF_RESET_ACK=1525;
constexpr int ENABLE_KEY_1=1, ENABLE_KEY_4=4, ENABLE_KEY_E5=5, LCD_CLEAR=1;
using PGM_P=const char*;
using millis_t=uint32_t;
const char versionString[]="version", ui_text_information[]="Information";
const uint8_t bootEyeGlyphs[6][8]={};
constexpr uint8_t Geometry=1, BedSafety=11, Last=21, NUM_TEMPERATURE_LOOPS=NUM_EXTRUDER+1;
constexpr uint32_t blockBit(uint8_t n){return uint32_t(1)<<n;}
constexpr uint32_t AllAlerts=0x3fffff, OrdinaryAlerts=AllAlerts&~blockBit(BedSafety);
enum class Result:uint8_t {Ok,Busy,Invalid,TransportFault,NeedsRecovery,PublishRejected,ReadOnly,AdmissionRejected};
struct Inspection{uint32_t alerts=0;};
struct FactoryDefaults{FactoryDefaults(float,int){}};
namespace ScanSettings {constexpr float defaultLiftMm=5;}
namespace ZOffsetScanPoint {constexpr int defaultIndex=0;}
static bool loaded, outputsAdmitted, settingsFaultLatched;
#if PROPOSAL < 2
static bool lastOk;
#endif
#if PROPOSAL == 2
constexpr uint8_t Hotend0=8, BedPid=10;
enum class Field { F_RF_Z_OFFSET };
constexpr int32_t address(Field){return 123;}
struct GCode {
    int32_t P=123,T=2,S=50;
    bool p=true,t=true,s=true,x=false;
    bool hasP(){return p;} bool hasT(){return t;} bool hasS(){return s;} bool hasX(){return x;}
};
static unsigned pidSaves,pidSuccess,offsetCalls;
static uint32_t savedMask;
static bool offsetOK;
static int32_t savedOffset;
#endif
static uint32_t pending, durableAlerts;
static bool terminal, busy, commandBlocked, completionBlocked, paused, lines, direct, cmp, scan, tune, errorLatch;
static bool keysPressed, waitOK, forceCleanReset, faultThermal;
static int injection;
static unsigned restores, loads, invalidations, acks, reads, finishes, initOutputs, parking;
static std::vector<std::string> host;
namespace Printer {
bool injectedFault;
void stopForSettingsFault(){injectedFault=true;}
struct Job {bool isBusy(){return busy;}bool commandsBlocked(){return commandBlocked||terminal;}
    bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked(){return terminal;}
    bool externalChangesBlocked(){return terminal||commandBlocked||completionBlocked;}} printJob;
struct Pause {bool isPaused(){return paused;}bool isSettled(){return paused;}
    bool parkBlocked=false;bool blocksCalibration(){return paused||parkBlocked;}
    void restoreDefaultParking(){++parking;}} pause;
struct Gauge{void begin(millis_t){}} strainGauge;
bool needsCMPwait(){return cmp;}
void lockMovement(){}
void disableAllSteppersNow(){assert(!terminal);}
void setHomed(bool x,bool y,bool z){assert(!x&&!y&&!z&&!terminal);}
void updateDerivedParameter(){}
void disableCMPnow(bool){}
bool isUIErrorMessage(){return errorLatch;}
void setUIErrorMessage(bool v){errorLatch=v;}
struct Idle {void schedule(millis_t){}} idleStatus;
}
namespace EepromZones {struct AvrDevice {static void enableRuntimeServices(){}};}
namespace PrintLine {bool hasLines(){return lines;}bool directMoveActive(){return direct;}}
bool isAnyScanRunning(){return scan;}
struct TemperatureController {
    float targetTemperatureC=0;
    uint8_t duty=0, cutoff=0;
    void setTargetTemperature(float v){assert(v==0);targetTemperatureC=v;duty=0;}
    bool setBedEmergencyCutoff(uint8_t v){
        if(v&&terminal)return false;
        cutoff=v;return true;
    }
    static bool autotuneActive(){return tune;}
    static uint8_t commissionedBedCutoff();
#if PROPOSAL == 2
    unsigned invalidations=0;
    void invalidatePidCalibration(){++invalidations;targetTemperatureC=0;duty=0;}
#endif
};
TemperatureController controllers[NUM_TEMPERATURE_LOOPS];
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
TemperatureController& heatedBedController=controllers[NUM_EXTRUDER];
uint8_t TemperatureController::commissionedBedCutoff(){return heatedBedController.cutoff;}
namespace HAL {
millis_t timeInMilliseconds(){return 1;}
void delayMilliseconds(unsigned){}
uint8_t outputDuty(uint8_t h){return tempController[h]->duty;}
}
namespace Gpio {template<int> struct Pin{static int read(){return !keysPressed;}};}
namespace Commands {
enum class MotionWait {AllOutputs};
enum class PauseWait {Resume,Cancel};
static PauseWait lastWait;
bool waitForMotion(MotionWait m,PauseWait p){
    assert(m==MotionWait::AllOutputs);lastWait=p;return waitOK&&!terminal&&!Printer::injectedFault;
}}
namespace Com {
void printErrorFLN(const char* s){host.emplace_back(s);}
void printFLN(const char* s){host.emplace_back(s);}
void printFLN(const char* s,uint32_t v){host.emplace_back(std::string(s)+std::to_string(v));}
}
namespace AccessoryOutputs {
void initializeBoardOutputs(){assert(!terminal&&!outputsAdmitted);++initOutputs;}
void initializeCaseLight(){assert(!terminal&&!outputsAdmitted);++initOutputs;}
}
struct EEPROM {
    static bool settingsReady();static bool recoveryPending();static bool acknowledgeRecovery();
#if PROPOSAL < 2
    static bool lastOperationSucceeded();
#else
    static bool storePidCalibration(uint8_t heater);
    static bool update(GCode* com);
#endif
    static const char* recoveryDialogTag();
    static bool commissionBedCutoff(uint8_t);static void init();static void meshTransferFault();
#if PROPOSAL
    static bool restoreEEPROMSettingsFromConfiguration();
    static void showRecovery(bool explicitCheck=false);
#else
    static void restoreEEPROMSettingsFromConfiguration();static void reportRecovery();
#endif
};
enum class MenuPageKind:uint8_t {Information,Submenu,Modification};
struct UIMenu {MenuPageKind pageKind;int id;};
UIMenu ui_menu_message{MenuPageKind::Information,0}, ui_menu_main{MenuPageKind::Submenu,0},
    ui_menu_maintenance{MenuPageKind::Submenu,0}, ui_menu_bed_cutoff_edit{MenuPageKind::Modification,0},
    factoryPage{MenuPageKind::Modification,UI_ACTION_RESTORE_DEFAULTS};
struct UIDisplay {
    uint8_t menuLevel=0,menuPos[MAX_MENU_LEVELS]={},menuTop[MAX_MENU_LEVELS]={};
    void* menu[MAX_MENU_LEVELS]={};
    uint8_t confirmationRows_=0,bedCutoffCandidate_=0;
    int confirmation_=1,lastButtonAction=0;
    bool maintenanceFromPause_=false,normalCharacters_=false,bootEyeActive_=false;
    bool autoReturnMessage_=false;
    millis_t autoReturnTime_=0,lastSwitch=0,lastRefresh=0;
    char statusMsg[UI_COLS+1]={};
    const char* messageLine1=nullptr,*messageLine2=nullptr,*messageLine3=nullptr,*messageLine4=nullptr;
    unsigned redraw=0, confirmations=0, animations=0, versionRows=0;
    struct Jog {void enter(int){}} jogKeys_;
    bool maintenanceOpen(){return false;}
    void leaveMaintenanceForHost(){}
    void closeMaintenance(){}
    void captureJogOrigin(){}
    void adjustMenuPos(){}
    void invalidatePage(){refreshPage();}
    void refreshPage(){++redraw;}
    void showConfirmation(){confirmationRows_=UI_ROWS;++confirmations;}
    void lcdCommand(int){}
    void createChar(uint8_t,const uint8_t*){}
    void drawBootEye(uint16_t,uint16_t,bool){++animations;}
    void loadNormalCharacters(){normalCharacters_=true;}
    void printRowP(uint8_t row,PGM_P text){assert(row==UI_ROWS-1&&text==versionString);++versionRows;}
    void setStatusP(PGM_P,bool error=false);
    void showMessage(const char*,const char*,const char*,const char*);
    void pushMenu(void*);void menuEsc();void exitmenu();void okAction();void acknowledgeRecoveryDialog();
    void beginBootEye();void serviceBootEye();void finishBootEye();
    void finishAction(int);void executeMenuCommand(int);void executeCommandAction(int);void mainSwitchCase(int);
#if PROPOSAL
    void dismissRecoveryDialog();
#endif
    bool recoveryDialog() const {return menuLevel&&menu[menuLevel]==&ui_menu_message&&messageLine2==EEPROM::recoveryDialogTag();}
} uid;
namespace Printer {bool canStartPanelJog(){return false;}}
// The real panel pushMenu includes a branch not entered by this replay.
struct InterruptProtectedBlock {InterruptProtectedBlock(){} ~InterruptProtectedBlock(){}};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
// The storage/presentation fixture supplies successful-load selection reset;
// actual P/minimum/offset publication is exercised by eeprom-storage and the
// Task0043 load/job-boundary replays.
void beginSenseOffsetSelection(){assert(!terminal);senseOffsetControl.beginSelection();}
}
#define UI_STATUS(x) uid.setStatusP(PSTR(x));
#define UI_STATUS_UPD(x) {uid.setStatusP(PSTR(x));uid.refreshPage();}
void showInformation(const char*,const char*,const char*);

enum Point {None, Restore, Invalidate, LoadBefore, LoadAfter, Finish, Ack, Read, MeshBoot, Commission, PidSave};
// A terminal continuation is injected at the same abstract service boundary;
// actual M112 reset non-return and thermal/ISR semantics are external oracles.
Result point(Point p){
    if(injection!=p)return Result::Ok;
    if(!faultThermal)return Result::TransportFault;
    terminal=true;Printer::injectedFault=true;
    for(auto& c:controllers){c.targetTemperatureC=0;c.duty=0;c.cutoff=0;}
    return Result::Ok;
}
struct LiveSettings {
    bool applyBlock(uint8_t,const uint8_t*,uint8_t,uint32_t){assert(!terminal&&!outputsAdmitted);return true;}
    void finishMotion(){assert(!terminal&&!outputsAdmitted);++finishes;point(Finish);}
    uint8_t bedCutoff(){return durableAlerts&blockBit(BedSafety)?0:100;}
};
struct Session {
#if PROPOSAL == 2
    Result save(uint32_t mask,LiveSettings&){++pidSaves;savedMask=mask;return point(PidSave);}
#endif
    Result restore(FactoryDefaults&,Inspection& s,bool reset){
        ++restores;assert(!outputsAdmitted&&!loaded);
        if(reset) durableAlerts=forceCleanReset?0:AllAlerts;
        s.alerts=durableAlerts;return point(Restore);
    }
    template<class Consumer> Result load(Consumer& consumer,Inspection& s){
        ++loads;s.alerts=durableAlerts;
        auto r=point(LoadBefore);if(r!=Result::Ok)return r;
        for(uint8_t id=1;id<=Last;++id){uint8_t value=0;if(!consumer(id,&value,1,s.alerts))return Result::Invalid;}
        return point(LoadAfter);
    }
    Result acknowledge(uint32_t mask){
        ++acks;assert(mask&&!(mask&blockBit(BedSafety)));auto r=point(Ack);
        if(r==Result::Ok)durableAlerts&=~mask;
        return r;
    }
    Result read(uint8_t id,uint8_t* v,uint8_t n,uint32_t& alerts){
        assert(id==BedSafety&&n==1);++reads;auto r=point(Read);
        alerts=durableAlerts;*v=alerts&blockBit(BedSafety)?0:100;return r;
    }
    Result commission(uint8_t v){
        assert(v>=40&&v<=150);auto r=point(Commission);
        if(r==Result::Ok)durableAlerts&=~blockBit(BedSafety);
        return r;
    }
};
Session session(){return {};}
namespace BedMesh {
#if PROPOSAL == 2
bool setManualOffset(int32_t value){++offsetCalls;if(!offsetOK)return false;savedOffset=value;return true;}
#endif
bool invalidateAllStored(){++invalidations;return point(Invalidate)==Result::Ok&&!terminal;}
void restoreAtStartup(bool bootEye){
    assert(bootEye);
    if(Printer::injectedFault||terminal)return;
    const auto r=point(MeshBoot);
    if(r!=Result::Ok)EEPROM::meshTransferFault();
    if(!terminal)uid.serviceBootEye();
}}
#include "actual.inc"
#if PROPOSAL == 2
#include "direct-result.inc"
#endif

static void reset(uint32_t alerts,bool runtime=false){
    loaded=outputsAdmitted=runtime;settingsFaultLatched=false;
#if PROPOSAL < 2
    lastOk=runtime;
#else
    pidSaves=pidSuccess=offsetCalls=savedMask=0;offsetOK=true;savedOffset=0;
#endif
    pending=runtime?alerts:AllAlerts;durableAlerts=alerts;
    terminal=busy=commandBlocked=completionBlocked=paused=lines=direct=cmp=scan=tune=errorLatch=false;
    Printer::pause.parkBlocked=false;
    Printer::injectedFault=false;keysPressed=forceCleanReset=faultThermal=false;waitOK=true;
    injection=None;restores=loads=invalidations=acks=reads=finishes=initOutputs=parking=0;
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h){
        tempController[h]=&controllers[h];controllers[h]=TemperatureController{};
    }
    heatedBedController.cutoff=(runtime&&!(alerts&blockBit(BedSafety)))?100:0;
    uid=UIDisplay{};uid.normalCharacters_=runtime;host.clear();
    // Printer::setup initializes the LCD before loading settings. Recovery
    // is not known at this point; later presentation must preempt this eye.
    if(!runtime){
        uid.beginBootEye();
        assert(uid.bootEyeActive_&&!uid.normalCharacters_&&uid.animations==1&&uid.versionRows==1);
    }
}
static const char* ordinaryText="EEPROM recovery: verify defaults; acknowledge settings";
static const char* bedText=PROPOSAL==2
    ? "Bed max. Temp. unset; Configuration > Temperatures > Bed"
    : "Bed cutoff unset; Configuration > Bed cutoff";
static const char* bedStatus=PROPOSAL==2?"Bed max unset":"Bed cutoff unset";
static std::vector<std::string> warning(uint32_t mask){
    std::vector<std::string> v;
    if(mask&~blockBit(BedSafety)){
        v.emplace_back(ordinaryText);v.emplace_back("EEPROM alert mask: "+std::to_string(mask));
    }
    if(mask&blockBit(BedSafety))v.emplace_back(bedText);
    return v;
}
static void appendWarning(std::vector<std::string>& v,uint32_t mask){
    auto w=warning(mask);v.insert(v.end(),w.begin(),w.end());
}
static void factory(unsigned level){
    assert(level>0&&level<MAX_MENU_LEVELS);
    uid.menuLevel=level;uid.menu[level]=&factoryPage;uid.confirmation_=1;
    uid.mainSwitchCase(UI_ACTION_OK);
}
static void expectWarningState(uint32_t mask){
    assert(loaded&&!settingsFaultLatched);
#if PROPOSAL < 2
    assert(lastOk);
#endif
    assert(EEPROM::recoveryPending()==bool(mask&~blockBit(BedSafety)));
    assert(EEPROM::settingsReady()==!(mask&~blockBit(BedSafety)));
    assert(heatedBedController.cutoff==(mask&blockBit(BedSafety)?0:100));
    if(mask&~blockBit(BedSafety)){
        assert(uid.recoveryDialog()&&uid.confirmationRows_==UI_ROWS);
        assert(!std::strcmp(uid.messageLine3,"Verify defaults")&&!std::strcmp(uid.messageLine4,"OK to confirm"));
        assert(!std::strcmp(uid.statusMsg,"EEPROM check/OK"));
    } else if(mask&blockBit(BedSafety)) {
        assert(!uid.recoveryDialog()&&!std::strcmp(uid.statusMsg,bedStatus));
    }
}
int main(){
    unsigned n=0;
    // Each ordinary bit, with/without BedSafety, plus clean/all-alert states.
    std::vector<uint32_t> masks{0,blockBit(BedSafety),AllAlerts};
    for(uint8_t i=0;i<=Last;++i)if(i!=BedSafety){
        masks.push_back(blockBit(i));masks.push_back(blockBit(i)|blockBit(BedSafety));
    }
    for(auto mask:masks){
        reset(mask);EEPROM::init();initRF();expectWarningState(mask);
        auto expected=warning(mask);if(!PROPOSAL)appendWarning(expected,mask);
        assert(host==expected);
        assert(uid.normalCharacters_&&parking==1&&restores==1&&loads==1);
        assert(invalidations==unsigned(bool(mask&blockBit(Geometry))));
        assert(!uid.bootEyeActive_&&uid.animations==1&&uid.versionRows==1);
        if(mask) {
            assert(uid.menu[uid.menuLevel]!=&ui_menu_main&&uid.autoReturnTime_==0);
            // BedSafety is deliberately excluded from ordinary recovery:
            // preserve its status page without inventing a confirmation.
            if(mask==blockBit(BedSafety))assert(uid.menuLevel==0);
        } else {
            assert(uid.menuLevel==1&&uid.menu[1]==&ui_menu_main);
            assert(uid.autoReturnTime_==HAL::timeInMilliseconds()+120000);
        }
        ++n;
        if(mask&~blockBit(BedSafety)){
            // A deliberate local revisit still requires a full new confirmation.
            uid.menuEsc();uid.executeMenuCommand(UI_ACTION_EEPROM_RECOVERY);
            if(!PROPOSAL)appendWarning(expected,mask);
            assert(host==expected&&uid.recoveryDialog()&&uid.confirmationRows_==UI_ROWS);
            // The real OK dispatch must reject a key until all rows have
            // completed. Model renderer progress only after this check.
            uid.mainSwitchCase(UI_ACTION_OK);
            assert(acks==0&&reads==0&&host==expected&&uid.recoveryDialog());
            uid.confirmationRows_=0;uid.mainSwitchCase(UI_ACTION_OK);
            const auto bed=mask&blockBit(BedSafety);appendWarning(expected,bed);
            assert(host==expected&&acks==1&&reads==1&&!uid.recoveryDialog());
            assert(!EEPROM::recoveryPending()&&EEPROM::settingsReady());
            assert(heatedBedController.cutoff==(bed?0:100));
            assert(durableAlerts==bed);++n;
            if(bed){
                uid.executeMenuCommand(UI_ACTION_EEPROM_RECOVERY);
                assert(host==expected);
                assert(!std::strcmp(uid.statusMsg,PROPOSAL?bedStatus:"EEPROM OK"));
                ++n;
                assert(EEPROM::commissionBedCutoff(100));
                assert(durableAlerts==0&&heatedBedController.cutoff==100);++n;
            }
        } else {
            uid.executeMenuCommand(UI_ACTION_EEPROM_RECOVERY);
            assert(host==expected);
            assert(!std::strcmp(uid.statusMsg,PROPOSAL&&mask?bedStatus:"EEPROM OK"));++n;
        }
    }
    // Real full-reset session always initializes AllAlerts. M502 must not
    // display the success page; local menu exit must reopen the recovery page.
    reset(0,true);restoreConfigurationDefaults();
    assert(Commands::lastWait==Commands::PauseWait::Resume);
    expectWarningState(AllAlerts);assert(host==warning(AllAlerts));++n;
    for(unsigned level:{1u,MAX_MENU_LEVELS-1u}){
        reset(0,true);factory(level);
        assert(Commands::lastWait==Commands::PauseWait::Cancel);
        expectWarningState(AllAlerts);assert(uid.menuLevel==1);
        auto expected=warning(AllAlerts);if(!PROPOSAL)appendWarning(expected,AllAlerts);
        assert(host==expected);++n;
    }
    // Physical boot-key full reset has the same alert semantics.
    reset(0);keysPressed=true;EEPROM::init();initRF();expectWarningState(AllAlerts);
    auto e=warning(AllAlerts);if(!PROPOSAL)appendWarning(e,AllAlerts);assert(host==e);++n;
    // Defensive clean runtime reset branch (synthetic session outcome, not
    // asserted reachable with current real Session::restore(fullReset)).
    for(bool panel:{false,true}){
        reset(0,true);forceCleanReset=true;
        if(panel)factory(1);else restoreConfigurationDefaults();
        assert(EEPROM::settingsReady()&&host.empty());
#if PROPOSAL < 2
        assert(lastOk);
#endif
        assert(!std::strcmp(uid.statusMsg,UI_TEXT_RESTORE_DEFAULTS));++n;
    }
    // A negative local confirmation never drains or touches settings.
    reset(0,true);uid.menuLevel=1;uid.menu[1]=&factoryPage;uid.confirmation_=0;
    uid.mainSwitchCase(UI_ACTION_OK);
    assert(!restores&&!loads&&outputsAdmitted&&host.empty()&&!uid.recoveryDialog());++n;
    // Wait refusal vs load admission: no restore, no revoke, no success.
    for(bool panel:{false,true}){
        for(int condition=0;condition<9;++condition){
            reset(0,true);
            switch(condition){
            case 0: waitOK=false;break;
            case 1: busy=true;break;
            case 2: paused=true;break;
            case 3: lines=true;break;
            case 4: direct=true;break;
            case 5: cmp=true;break;
            case 6: scan=true;break;
            case 7: tune=true;break;
            case 8: controllers[0].targetTemperatureC=5;break;
            }
            if(panel)factory(1);else restoreConfigurationDefaults();
            assert(!restores&&!loads&&outputsAdmitted&&loaded&&!invalidations&&!uid.recoveryDialog());
            assert(host.size()==unsigned(condition!=0));
#if PROPOSAL < 2
            assert(lastOk==(condition==0));
#endif
            ++n;
        }
    }
    // Runtime I/O errors and service-boundary terminal continuation: no
    // ordinary success, no heater/motion publication. Exact store bytes and
    // actual IRQ/service sequencing are separately qualified.
    for(bool panel:{false,true})for(bool thermal:{false,true})
        for(Point p:{Restore,Invalidate,LoadBefore,LoadAfter,Finish}){
            if(!thermal&&p==Finish)continue; // finishMotion has no I/O result
            reset(0,true);injection=p;faultThermal=thermal;
            if(panel)factory(1);else restoreConfigurationDefaults();
            assert(!EEPROM::settingsReady()&&!outputsAdmitted&&!loaded);
#if PROPOSAL < 2
            assert(!lastOk);
#endif
            assert(!uid.recoveryDialog()&&heatedBedController.cutoff==0);
            assert(std::strcmp(uid.statusMsg,UI_TEXT_RESTORE_DEFAULTS)!=0);
            for(const auto& s:host)assert(s!=ordinaryText&&s!=bedText);
            ++n;
        }
    // Failed initial settings load, then RF startup: stale pending began as
    // AllAlerts, not a loaded snapshot. Current reportRecovery falsely emits it.
    reset(0);injection=Restore;EEPROM::init();initRF();
    assert(settingsFaultLatched&&!loaded&&!EEPROM::settingsReady());
    e={"EEPROM settings fault","EEPROM result: 3"};
    if(!PROPOSAL)appendWarning(e,AllAlerts);
    assert(host==e);
    assert(uid.recoveryDialog()==!PROPOSAL);
    assert(!std::strcmp(uid.statusMsg,PROPOSAL?"EEPROM fault":"EEPROM check/OK"));++n;
    assert(!uid.bootEyeActive_&&uid.normalCharacters_&&uid.menu[uid.menuLevel]!=&ui_menu_main);
    // New Mesh integration: a transport failure AFTER a valid ordinary
    // recovery snapshot. The final boot display must not reissue the stale
    // warning or leave the old confirmation masquerading as actionable.
    for(auto mask:{uint32_t(0),blockBit(BedSafety),blockBit(Geometry)|blockBit(BedSafety)}){
        reset(mask);EEPROM::init();injection=MeshBoot;initRF();
        assert(settingsFaultLatched&&!loaded&&!EEPROM::settingsReady()&&Printer::injectedFault);
        e=warning(mask);e.emplace_back("EEPROM settings fault");e.emplace_back("EEPROM result: 3");
        if(!PROPOSAL)appendWarning(e,mask);
        assert(host==e);
        assert(uid.recoveryDialog()==(!PROPOSAL&&bool(mask&~blockBit(BedSafety))));
        if(PROPOSAL)assert(!std::strcmp(uid.statusMsg,"EEPROM fault"));
        assert(!uid.bootEyeActive_&&uid.normalCharacters_&&uid.menu[uid.menuLevel]!=&ui_menu_main);
        // Public direct-menu ingress is already blocked after a latched fault.
        const auto oldHost=host;const auto oldStatus=std::string(uid.statusMsg);
        uid.executeMenuCommand(UI_ACTION_EEPROM_RECOVERY);
        assert(host==oldHost&&uid.statusMsg==oldStatus);
        ++n;
    }
    // A terminal service event DURING external mesh boot must not reissue
    // ordinary recovery diagnostics. The emergency renderer is independently
    // tested; this replay checks only its precedence at the recovery owner.
    for(auto mask:{blockBit(BedSafety),blockBit(Geometry)|blockBit(BedSafety)}){
        reset(mask);EEPROM::init();injection=MeshBoot;faultThermal=true;initRF();
        assert(terminal&&Printer::injectedFault&&!EEPROM::settingsReady());
        e=warning(mask);if(!PROPOSAL)appendWarning(e,mask);
        assert(host==e);
        assert(!uid.bootEyeActive_&&uid.normalCharacters_&&uid.menu[uid.menuLevel]!=&ui_menu_main);++n;
    }
    // Durable ordinary acknowledgement is not reauthorization after service
    // fault. Neither acknowledgement nor UI redisplay may clear BedSafety.
    // Bed commissioning failure is a distinct event, not generic ACK.
    for(bool thermal:{false,true})for(Point p:{Commission,Read}){
        reset(blockBit(BedSafety));EEPROM::init();
        injection=p;faultThermal=thermal;
        assert(!EEPROM::commissionBedCutoff(100));
        assert(!EEPROM::settingsReady()&&heatedBedController.cutoff==0);
        assert(!uid.recoveryDialog());++n;
    }
    for(bool thermal:{false,true})for(Point p:{Ack,Read}){
        reset(AllAlerts);EEPROM::init();injection=p;faultThermal=thermal;
        uid.confirmationRows_=0;uid.mainSwitchCase(UI_ACTION_OK);
        assert(!EEPROM::settingsReady()&&!outputsAdmitted);
        assert(durableAlerts&blockBit(BedSafety));assert(heatedBedController.cutoff==0);
        assert(uid.recoveryDialog()==(thermal||!PROPOSAL));
        if(!thermal&&PROPOSAL)assert(!std::strcmp(uid.statusMsg,"EEPROM fault"));
        ++n;
    }
    // CU051: completion forbids machine-changing confirmation and direct
    // menu action even before a terminal latch. Keep all prior cases.
    reset(0,true);completionBlocked=true;
    factory(1);
    assert(!restores&&!loads&&!parking&&outputsAdmitted&&host.empty());++n;
    reset(AllAlerts);EEPROM::init();completionBlocked=true;
    const auto completionHost=host;uid.confirmationRows_=0;
    uid.mainSwitchCase(UI_ACTION_OK);
    assert(!acks&&!reads&&uid.recoveryDialog()&&host==completionHost);
    assert(!EEPROM::settingsReady()&&durableAlerts==AllAlerts);++n;
    uid.menuEsc();uid.executeMenuCommand(UI_ACTION_EEPROM_RECOVERY);
    assert(!uid.recoveryDialog()&&host==completionHost);++n;
    // Existing error latch remains authoritative over normal status writes.
    reset(blockBit(BedSafety));EEPROM::init();
    uid.setStatusP("prior error",true);initRF();
    assert(errorLatch&&!std::strcmp(uid.statusMsg,"prior error"));
    assert(!uid.bootEyeActive_&&uid.normalCharacters_&&uid.menu[uid.menuLevel]!=&ui_menu_main);++n;
    std::printf("%u independent event/state cases PASS\n",n);
#if PROPOSAL == 2
    unsigned directCases=0;
    // Return true for verified defaults even if ordinary alerts inhibit use.
    reset(0,true);
    assert(EEPROM::restoreEEPROMSettingsFromConfiguration());
    assert(EEPROM::recoveryPending()&&!EEPROM::settingsReady()&&parking==CU050_FACTORY);++directCases;
    reset(0,true);Printer::pause.parkBlocked=true;
    assert(EEPROM::restoreEEPROMSettingsFromConfiguration()&&!parking);++directCases;
    reset(0,true);busy=true;
    assert(!EEPROM::restoreEEPROMSettingsFromConfiguration()&&!restores&&!parking);++directCases;
    reset(0,true);injection=Restore;
    assert(!EEPROM::restoreEEPROMSettingsFromConfiguration()&&settingsFaultLatched&&!parking);++directCases;
    for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h){
        // Compare mapping to independent board geometry, not thermalBlock().
        const auto mask=blockBit(h==NUM_EXTRUDER?BedPid:Hotend0+h);
        reset(0,true);
        assert(EEPROM::storePidCalibration(h));
        assert(pidSaves==1&&savedMask==mask&&!controllers[h].invalidations);
        // A prior success may never be returned for an unrelated invalid ID.
        for(unsigned id=NUM_TEMPERATURE_LOOPS;id<=255;++id){
            assert(!EEPROM::storePidCalibration(uint8_t(id))&&pidSaves==1);
            ++directCases;
        }
        reset(0,true);finishPidSave(h);
        assert(pidSuccess==1&&pidSaves==1&&savedMask==mask&&host.empty());++directCases;
        reset(0);finishPidSave(h);
        assert(!pidSuccess&&!pidSaves&&controllers[h].invalidations==1);
        assert(host.size()==1&&host[0]=="PID determined; EEPROM save failed");
        assert(!std::strcmp(uid.statusMsg,"PID not saved"));++directCases;
        reset(0,true);injection=PidSave;finishPidSave(h);
        assert(!pidSuccess&&pidSaves==1&&controllers[h].invalidations==1&&settingsFaultLatched);
        assert(host.size()==3&&host.back()=="PID determined; EEPROM save failed");++directCases;
        reset(0,true);injection=PidSave;faultThermal=true;finishPidSave(h);
        assert(terminal&&!pidSuccess&&pidSaves==1&&host.empty());++directCases;
        reset(0,true);settingsFaultLatched=true;finishPidSave(h);
        assert(!pidSuccess&&controllers[h].invalidations==1);++directCases;
    }
    // Virtual M206 uses the operation's own return. No prior status may
    // leak into rejection. The full actual host/session replay is separate.
    for(unsigned flags=0;flags<256;++flags){
        reset(0,true);GCode c;
        c.p=!(flags&1);c.t=!(flags&2);c.s=!(flags&4);
        busy=flags&8;controllers[0].targetTemperatureC=flags&16?1:0;
        terminal=flags&32;tune=flags&64;offsetOK=!(flags&128);
        const bool admitted=(flags&127)==0;
        const bool expected=flags==0;
        assert(EEPROM::update(&c)==expected);
        assert(offsetCalls==unsigned(admitted));
        assert(savedOffset==(expected?50:0));
        if((flags&7)==0)assert(host.size()==unsigned(!expected));
        ++directCases;
    }
    reset(0,true);GCode c;c.T=3;c.x=true;
    assert(!EEPROM::update(&c)&&!offsetCalls&&host.size()==1);++directCases;
    reset(0,true);c.T=2;
    assert(EEPROM::update(&c));offsetOK=false;
    assert(!EEPROM::update(&c)&&offsetCalls==2);++directCases;
    std::printf("%u independent direct factory/PID/M206 cases PASS\n",directCases);
#endif
}
