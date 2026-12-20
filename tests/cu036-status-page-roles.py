#!/usr/bin/env python3
"""Actual page records, physical keys and status navigation under a permuted list.

External motion, heater, light and persistence effects are recorded at their
API boundaries. The maintained panel/jog, offset, PID, recovery and emergency
replays independently exercise those owners; this test is not a hardware test.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def section(src, first, last):
    start = src.index(first)
    return src[start:src.index(last, start + len(first))]


def end_function(src, first, last):
    return section(src, first, last) + '}\n'


def fragments(fw):
    h, m, u, a, s = [(fw / n).read_text() for n in
                     ('Ui.h', 'UiMenu.h', 'Ui.cpp', 'UiActions.cpp', 'UiSettings.cpp')]
    ids = '\n'.join(re.findall(r'^constexpr int (?:UI_ACTION_\w+|UI_FLAG_SLOW_ACTION_RUNNING) = \d+;', h, re.M))
    ids += '\n' + re.search(r'^#define Z_OFFSET_BUTTON_STEPS\s+\d+', (fw / 'Configuration.h').read_text(), re.M)[0]
    records = (section(h, '#define UI_ROWS 4', 'constexpr int UI_FLAG_SLOW_ACTION_RUNNING').replace('unsigned int action;', 'uintptr_t action;')
               + section(m, '#define UI_STRING(', '#define UI_MENU_ACTION2(')
               + re.search(r'^UI_MENU_ACTION4\(ui_menu_message,.*$', m, re.M)[0] + '\n'
               + section(m, '/* ============= PAGES DEFINITION', '/* ============ MENU definition'))
    binding = section(u, '#define UI_INFO_PAGE_POINTER(', '// A request invalidates all rows.')
    timing = section(u, '// Panel input and status-page timing.', 'bool UIMenuEntry::showEntry()')
    delay = re.search(r'static constexpr millis_t menuAutoReturnDelayMs = \d+;', h)[0]
    finish = section(s, 'void UIDisplay::finishAction(', '} // finishAction')
    assert 'case UI_ACTION_DUMMY:' not in finish and 'default:' not in finish
    bodies = (end_function(u, 'int16_t UIDisplay::ui_check_keys()', '} // ui_check_keys')
              + section(u, 'void UIDisplay::showMessage(', '// These are executed motor coordinates')
              + section(u, 'void UIDisplay::pushMenu(', 'void UIDisplay::menuEsc()')
              + section(u, 'void UIDisplay::closeMaintenance()', 'uint8_t UIDisplay::pidMenuHeater()')
              + end_function(u, 'void UIDisplay::menuEsc()', '} // backAction')
              + end_function(u, 'void UIDisplay::nextPreviousAction(', '} // nextPreviousAction')
              + end_function(u, 'static bool isPanelExtrusionKey(', '} // executeAction')
              + section(u, 'void UIDisplay::executeMenuCommand(', '// Physical arrows select')
              + end_function(u, 'void UIDisplay::slowAction()', '} // slowAction')
              + end_function(u, 'void UIDisplay::exitmenu()', '} // unlock')
              + section(a, 'void UIDisplay::zOffsetPlusAction()', 'void UIDisplay::pressPlay()')
              + section(a, 'void UIDisplay::mainSwitchCase(', 'void UIDisplay::executeCommandAction(')
              + 'void UIDisplay::executeCommandAction(int action) { switch(action) {\n'
              + section(a, '    case UI_ACTION_RF_HEAT_BED_UP:', '    case UI_ACTION_LIGHTS_ONOFF:')
              + 'default: assert(false); }}\n'
              + section(s, 'void UIDisplay::finishAction(', '    case UI_ACTION_RF_RESET_ACK:')
              + section(s, '    case UI_ACTION_CHOOSE_PID_ROBUST:', '\n    }\n} // finishAction')
              + 'default: assert(action==UI_ACTION_DUMMY); }}\n')
    # CU059 adds a recovery-dismiss caller next to exitmenu; test its actual
    # body when present, without pulling a different worker's implementation in.
    dismiss = 'void UIDisplay::dismissRecoveryDialog()' in u
    if dismiss:
        bodies += section(u, 'void UIDisplay::dismissRecoveryDialog()', 'void UIDisplay::exitmenu()')
    return ids, records, binding, timing, delay, bodies, dismiss


PREFIX = r'''
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <vector>
#include "UiInfoPages.h"
#include "PanelJogKeys.h"
#include "BedTemperatureLimit.h"
using millis_t = uint32_t;
#define PROGMEM
#define PSTR(x) x
#define pgm_read_byte(p) (*(p))
#define pgm_read_word(p) (*(p))
#define DEVICE_TYPE_RF1000 13
#define DEVICE_TYPE_RF2000 14
#define DEVICE_TYPE_RF2000v2 15
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#include "UiLang.h"
'''

FIXTURE = r'''
bool UIMenuEntry::showEntry() const { return true; }
const UIMenuEntry item = {"test", MenuEntryKind::Link, 0, 0, 0};
const UIMenuEntry* entries[] = {&item};
const UIMenu ui_menu_main = {MenuPageKind::Submenu,0,1,entries};
constexpr int MAX_MENU_LEVELS=6;
const unsigned ui_menu_maintenance=0,ui_menu_bed_cutoff_edit=0;
static std::vector<int> events;
enum { SenseUp=1, SenseDown, BedUp, BedDown, FeedUp, FeedDown, EOut, EIn,
       Play, Pause, Light, Activity, Ack, Home, Reset, Rejected, Tune };
enum { ENABLE_KEY_1, ENABLE_KEY_2, ENABLE_KEY_3, ENABLE_KEY_4, ENABLE_KEY_5,
       ENABLE_KEY_E1, ENABLE_KEY_E2, ENABLE_KEY_E3, ENABLE_KEY_E4, ENABLE_KEY_E5, ENABLE_KEY_E6 };
static unsigned contacts;
namespace Gpio { template<int N> struct Pin { static bool read(){return !(contacts & (1u<<N));} }; }
static bool scan, light, error, recovery, ackAllowed, homeAllowed, lines;
static unsigned brakes;
struct InterruptProtectedBlock { InterruptProtectedBlock(){} ~InterruptProtectedBlock(){} void protect(){} void unprotect(){} };
namespace HAL { millis_t now; millis_t timeInMilliseconds(){return now;}
uint8_t readFlashByte(const char* p){return uint8_t(*p);} }
namespace Printer {
    bool injectedFault, terminal, completion;
    struct Job {bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked(){return terminal;}bool externalChangesBlocked(){return completion||terminal;}} printJob;
    struct Inactivity {void recordActivity(millis_t t){assert(t==HAL::now);events.push_back(Activity);}} inactivity;
    bool canStartPanelJog(){return false;}
    struct PauseOwner {bool isSettled(){return false;} bool manualExtrusionActive(){return false;}
        void extrudeManually(int steps){assert(steps==37||steps==-37);events.push_back(steps>0?EOut:EIn);}
        void pressPause(){events.push_back(Pause);} } pause;
    bool isUIErrorMessage(){return error;} void setUIErrorMessage(bool e){error=e;}
    bool panelJogActive(){return false;} void releasePanelJog(){++brakes;}
    void allowMovement(){} int feedrateMultiplier(){return 100;} int manualExtrusionSteps(){return 37;}
    void homeAxesAndEnableCompensation(bool x,bool y,bool z){assert(x||y||z);events.push_back(Home);}
}
namespace Commands { void changeFeedrateMultiply(int n){assert(n==99||n==101);events.push_back(n>100?FeedUp:FeedDown);}
void emergencyStop(){events.push_back(Reset);} }
namespace Lighting { bool available(){return light;} }
namespace AccessoryOutputs { enum class Output{CaseLight};void toggle(Output){events.push_back(Light);} }
namespace BedMesh { bool adjustManualOffset(int n){assert(n==5||n==-5);events.push_back(n>0?BedDown:BedUp);return true;} }
namespace EEPROM { static const char tag[]="recovery"; const char* recoveryDialogTag(){return tag;}
bool recoveryPending(){return recovery;} bool acknowledgeRecovery(){events.push_back(Ack);return ackAllowed;} }
namespace PrintLine { bool hasLines(){return lines;} }
namespace Com { const char* tZOffsetRejected="Z-offset edit rejected"; const char* tPrintingIsInProcessError="print";void printFLN(const char*){}void printErrorFLN(const char*){} }
static const char* ui_text_home="home", *ui_text_operation_denied="denied";
static void showError(const char*,const char*){events.push_back(Rejected);}
static bool isHomingAllowed(){return homeAllowed;}
static bool isAnyScanRunning(){return scan;}
struct TemperatureController {static int commissionedBedCutoff(){return 0;}
    enum class AutotuneStyle:uint8_t{Dynamic,Robust}; void autotunePID(AutotuneStyle);};
TemperatureController controllers[NUM_TEMPERATURE_LOOPS];
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
struct UIDisplay {
    uint8_t menuPos[6]={},menuLevel=0,confirmationRows_=0,flags=0;
    void* menu[6]={};uint8_t menuTop[6]={},bedCutoffCandidate_=0;
    bool maintenanceFromPause_=false;
    const char *messageLine1=nullptr,*messageLine2=nullptr,*messageLine3=nullptr,*messageLine4=nullptr;
    int activeAction=0,lastAction=0,lastButtonAction=0,repeatDuration=0,pendingMaintenanceAction_=0;
    int confirmation_=0; uint8_t heater=0;
    millis_t autoReturnTime_=0,lastSwitch=0,lastRefresh=0,lastButtonStart=0,acceptedButtonStart_=0,nextRepeat=0;
    bool autoReturnMessage_=false;PanelJogKeys jogKeys_;
    unsigned invalidations=0,refreshes=0,emergency=0;
    #include "delay.inc"
    bool maintenanceOpen()const{return jogKeys_.active();}
    bool serviceMaintenanceKeys(int,millis_t){return false;} // actual gestures have their own replay
    void invalidatePage(){++invalidations;} void refreshPage(){++refreshes;} void refreshEmergencyPage(){++emergency;}
    void pushMenu(void*); void showMessage(const char*,const char*,const char*,const char*);
    void scheduleMessageReturn(millis_t);
    void captureJogOrigin(){assert(false);} void showConfirmation(){assert(false);}
    void adjustMenuPos(){} void navigateMenuItems(UIMenuEntry**,uint8_t,int8_t){assert(false);}
    void changeSwitchCase(int,int8_t){assert(false);}
    void senseOffsetUpAction(){events.push_back(SenseUp);} void senseOffsetDownAction(){events.push_back(SenseDown);}
    void pressPlay(){events.push_back(Play);} void waitWithEmergencyInput(int){}
    uint8_t pidMenuHeater()const{return heater;}
    int16_t ui_check_keys()const;void closeMaintenance();void leaveMaintenanceForHost();void menuEsc();void exitmenu();
    void acknowledgeRecoveryDialog();void okAction();void rightAction();void backAction();void nextPreviousAction(int8_t);
    void mainSwitchCase(int);void executeCommandAction(int);void executeAction(int);void executeMenuCommand(int);void slowAction();
    void zOffsetPlusAction();void zOffsetMinusAction();void finishAction(int);
    #if HAVE_DISMISS
    void dismissRecoveryDialog();
    #endif
} uid;
// Independent pointer oracle, never generated from UiInfoPage or the X-list.
static const UIMenu* const expected[]={
#if VARIANT == 0
    &ui_page1,&ui_page_mod,&ui_page2,&ui_page3,&ui_page_mod2,&ui_page_mod_wobble
#else
    &ui_page1,
#if VARIANT == 2
    &ui_page_test,
#endif
    &ui_page_mod2,&ui_page3,&ui_page_mod_wobble,&ui_page_mod,&ui_page2
#endif
};
constexpr unsigned n=sizeof(expected)/sizeof(expected[0]);
static unsigned indexOf(const UIMenu* p){for(unsigned i=0;i<n;++i)if(expected[i]==p)return i;assert(false);return 0;}
static bool keep(unsigned i){return i<n&&(expected[i]==&ui_page1||expected[i]==&ui_page2||expected[i]==&ui_page3);}
void TemperatureController::autotunePID(AutotuneStyle){assert(uid.menuLevel==0&&ui_pages[uid.menuPos[0]]==&ui_page3);events.push_back(Tune);}
'''

CHECKS = r'''
static void reset(unsigned page,unsigned level=0){
    uid=UIDisplay{};uid.menuLevel=level;uid.menuPos[0]=page;
    if(level)uid.menu[1]=const_cast<UIMenuData*>(&ui_menu_main);
    uid.menu[2]=const_cast<UIMenuData*>(&ui_menu_main);
    events.clear();brakes=0;scan=error=recovery=lines=false;ackAllowed=homeAllowed=light=true;
    Printer::injectedFault=Printer::terminal=Printer::completion=false;HAL::now=123;contacts=0;
}
// Inject a key edge and release at the ISR/foreground boundary.
static void press(unsigned pin){
    contacts=1u<<pin;uid.lastButtonStart=HAL::now;uid.lastButtonAction=uid.ui_check_keys();
    HAL::now+=11;uid.slowAction();
    contacts=0;uid.lastButtonStart=++HAL::now;uid.lastButtonAction=uid.ui_check_keys();
    uid.slowAction();
}
static void messageLifetime(){
    enum Path { Ordinary, Expired, Dismissed, Replaced };
    auto visible=[](){return uid.menuLevel==1 && uid.menu[1]==&ui_menu_message;};
    for(millis_t start:{123u,UINT32_MAX-15000u})
    for(auto path:{Ordinary,Expired,Dismissed,Replaced})
    for(bool right:{false,true}){
        reset(0); HAL::now=start;
        if(path!=Ordinary){
            uid.showMessage("Z offset","Scan result",nullptr,nullptr);
            uid.scheduleMessageReturn(HAL::now+30000u);
            assert(visible());
            if(path==Dismissed){
                press(ENABLE_KEY_1); // OK
                assert(!uid.menuLevel);
            }else if(path==Expired){
                HAL::now+=30000u;uid.slowAction();assert(visible());
                ++HAL::now;uid.slowAction();assert(!uid.menuLevel);
            }
        }
        // A subsequent warning must not inherit the scan's automatic return,
        // even when Right (inert on messages) restarts the normal menu timer.
        const char* warning="Pause denied";
        uid.showMessage("Warning",warning,nullptr,nullptr);
        assert(visible() && uid.messageLine2==warning);
        if(right){
            press(ENABLE_KEY_3);
            assert(uid.autoReturnTime_==HAL::now+119999u);
        }
        HAL::now+=120000u-right; // release already advanced one millisecond
        uid.slowAction();assert(visible() && uid.messageLine2==warning);
        ++HAL::now;uid.slowAction();assert(visible() && uid.messageLine2==warning);
    }
}
int main(){
    messageLifetime();
    static_assert(UI_COLS==EXPECTED_COLS && UI_ROWS==4,"actual LCD geometry");
    static_assert(panelPageCount==n,"independent page count");
    for(unsigned i=0;i<n;++i){assert(ui_pages[i]==expected[i]);assert(ui_pages[i]->numEntries==4);
        assert(ui_pages[i]->pageKind==MenuPageKind::Information&&ui_pages[i]->id==0);}
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)tempController[i]=&controllers[i];
    unsigned keyCases=0,exitCases=0,otherCases=0;
    const int keys[]={UI_ACTION_OK,UI_ACTION_NEXT,UI_ACTION_RIGHT,UI_ACTION_BACK,UI_ACTION_PREVIOUS,
        UI_ACTION_RF_HEAT_BED_UP,UI_ACTION_RF_HEAT_BED_DOWN,UI_ACTION_RF_EXTRUDER_RETRACT,
        UI_ACTION_RF_EXTRUDER_OUTPUT,UI_ACTION_RF_CONTINUE,UI_ACTION_RF_PAUSE};
    for(unsigned i=0;i<n;++i)for(unsigned k=0;k<11;++k)for(unsigned flags=0;flags<32;++flags){
        reset(i);light=flags&1;scan=flags&2;Printer::completion=flags&4;Printer::terminal=flags&8;Printer::injectedFault=flags&16;
        contacts=1u<<k;const int key=uid.ui_check_keys();assert(key==keys[k]);uid.executeAction(key);
        const bool mod=expected[i]==&ui_page_mod;
        unsigned page=i,level=0;std::vector<int> want;
        if(!Printer::terminal&&Printer::injectedFault){
            if(k==0||k==9)want={Reset};
        }else if(!Printer::terminal){
            if(k==0){assert(uid.menu[1]==&ui_menu_main && uid.invalidations==1);level=1;}
            if(k==1)page=(i+1)%n;
            if(k==4)page=(i+n-1)%n;
            if(!Printer::completion){
                if(k==2&&mod)want={SenseUp};
                if(k==3){if(mod)want={SenseDown};else if(light)want={Light};}
                if(k==5&&mod&&!scan)want={BedUp};
                if(k==6&&mod&&!scan)want={BedDown};
                // CU053: the raw E key does not reset idle timers; the admitted owner does.
                if(k==7)want={mod?FeedDown:EIn};
                if(k==8)want={mod?FeedUp:EOut};
                if(k==9)want={Play};
                if(k==10)want={Pause};
            }
        }
        assert(events==want&&uid.menuPos[0]==page&&uid.menuLevel==level);++keyCases;
    }
    for(unsigned i=0;i<256;++i)for(unsigned level=0;level<6;++level){
        reset(i,level);uid.confirmationRows_=4;uid.exitmenu();
        assert(uid.menuPos[0]==(keep(i)?i:0)&&uid.menuLevel==0&&!uid.confirmationRows_);
        assert(uid.invalidations==unsigned(!keep(i)||level));++exitCases;
        reset(i,level);uid.confirmationRows_=4;uid.menuEsc();
        assert(uid.menuPos[0]==(level==1&&i==indexOf(&ui_page_mod)?0:i));
        assert(uid.menuLevel==(level?level-1:0)&&uid.invalidations==unsigned(level!=0)&&!uid.confirmationRows_);++exitCases;
    }
    for(unsigned i=0;i<n;++i){
        for(unsigned level:{1u,2u,5u}){
            reset(i,level);uid.rightAction();uid.executeCommandAction(UI_ACTION_RF_HEAT_BED_UP);
            uid.executeCommandAction(UI_ACTION_RF_HEAT_BED_DOWN);assert(events.empty());
            uid.executeCommandAction(UI_ACTION_RF_EXTRUDER_RETRACT);uid.executeCommandAction(UI_ACTION_RF_EXTRUDER_OUTPUT);
            assert(events==std::vector<int>({EIn,EOut}));++otherCases;
        }
        // E-key dispatch deliberately uses the global uid receiver, not this.
        reset(i);UIDisplay other;other.menuPos[0]=indexOf(&ui_page_mod);other.menuLevel=1;
        other.executeCommandAction(UI_ACTION_RF_EXTRUDER_OUTPUT);
        assert(events==std::vector<int>({expected[i]==&ui_page_mod?FeedUp:EOut}));++otherCases;
        for(unsigned mode=0;mode<3;++mode){
            reset(i);error=true;uid.executeAction(keys[mode==0?0:mode==1?1:4]);
            assert(!error&&events.empty()&&uid.menuPos[0]==i&&uid.menuLevel==0);++otherCases;
        }
        reset(i);uid.confirmationRows_=4;uid.executeAction(UI_ACTION_OK);assert(events.empty()&&!uid.menuLevel);++otherCases;
        for(unsigned blocked=0;blocked<2;++blocked)for(unsigned ack=0;ack<2;++ack){
            reset(i,1);error=recovery=true;ackAllowed=ack;Printer::completion=blocked;
            uid.menu[1]=const_cast<UIMenuData*>(&ui_menu_message);uid.messageLine2=EEPROM::recoveryDialogTag();uid.okAction();
            assert(error&&events==(blocked?std::vector<int>{}:std::vector<int>{Ack}));
            assert(uid.menuLevel==unsigned(blocked||!ack));
            assert(uid.menuPos[0]==(!blocked&&ack&&expected[i]==&ui_page_mod?0:i));++otherCases;
        }
        for(unsigned allowed=0;allowed<2;++allowed){reset(i,1);homeAllowed=allowed;uid.executeMenuCommand(UI_ACTION_HOME_ALL);
            assert(events==(allowed?std::vector<int>{Home}:std::vector<int>{}));
            assert(uid.menuPos[0]==(allowed&&!keep(i)?0:i));assert(uid.menuLevel==unsigned(!allowed));++otherCases;}
        reset(i,1);lines=true;uid.executeMenuCommand(UI_ACTION_HOME_ALL);
        assert(events==std::vector<int>({Rejected})&&uid.menuLevel==1&&uid.menuPos[0]==i);++otherCases;
        for(unsigned flag=0;flag<4;++flag){reset(i,2);uid.confirmation_=flag&1;uid.heater=(flag&2)?NUM_TEMPERATURE_LOOPS:0;
            uid.finishAction(UI_ACTION_CHOOSE_PID_ROBUST);const bool tuned=flag==1;
            assert(events==(tuned?std::vector<int>{Tune}:std::vector<int>{}));
            assert(uid.menuPos[0]==(tuned?indexOf(&ui_page3):i)&&uid.menuLevel==(tuned?0:2));++otherCases;}
        for(unsigned message=0;message<3;++message)for(uint32_t deadline:{100u,UINT32_MAX})for(int offset:{-1,0,1}){
            reset(i,1);uid.autoReturnTime_=deadline;HAL::now=deadline+offset;
            if(message){uid.menu[1]=const_cast<UIMenuData*>(&ui_menu_message);uid.autoReturnMessage_=message==2;}
            uid.slowAction();const bool expired=offset>0;const bool exits=expired&&message!=1;
            assert(uid.menuLevel==unsigned(!exits));assert(uid.menuPos[0]==(exits&&!keep(i)?0:i));
            assert(uid.autoReturnTime_==(expired?0:deadline));++otherCases;
        }
        reset(i,1);uid.leaveMaintenanceForHost();assert(uid.menuLevel==1&&uid.menuPos[0]==i&&!brakes);++otherCases;
        uid.jogKeys_.enter(0);uid.leaveMaintenanceForHost();assert(!uid.menuLevel&&uid.menuPos[0]==0&&brakes==1&&!uid.maintenanceOpen());++otherCases;
        #if HAVE_DISMISS
        reset(i,1);uid.menu[1]=const_cast<UIMenuData*>(&ui_menu_message);uid.messageLine2=EEPROM::recoveryDialogTag();
        uid.dismissRecoveryDialog();assert(!uid.menuLevel&&uid.menuPos[0]==(keep(i)?i:0));++otherCases;
        #endif
    }
    std::printf("CU036 actual page roles: %u keys + %u returns + %u transitions + 16 message lifetimes PASS (%u pages, %d cols, variant %d)\n",keyCases,exitCases,otherCases,n,UI_COLS,VARIANT);
}
'''


def main():
    fw = Path(__file__).resolve().parents[1] / 'Repetier'
    identity = (fw / 'UiInfoPages.h').read_text()
    ids, records, binding, timing, delay, bodies, dismiss = fragments(fw)
    original = re.search(r'^#define UI_INFO_PAGES\(X\)(?:[^\n]*\\\n)+[^\n]+', identity, re.M)[0]
    # Keep production code identical, vary only the canonical sequence.
    reordered = [('Main','ui_page1'),('Compensation','ui_page_mod2'),('Temperatures','ui_page3'),
                 ('Wobble','ui_page_mod_wobble'),('Adjustment','ui_page_mod'),('Coordinates','ui_page2')]
    def replace_list(pairs):
        return identity.replace(original, '#define UI_INFO_PAGES(X) \\\n' + ' \\\n'.join(f'    X({name}, {obj})' for name,obj in pairs))
    with TemporaryDirectory(prefix='cu036-') as tmp:
        p = Path(tmp); cpp=p/'test.cpp'; exe=p/'test'; header=p/'UiInfoPages.h'
        (p/'delay.inc').write_text(delay+'\n')
        def compile_run(layout, variant, model, tools, width, changed=None, reject=False, compile_fail=False):
            header.write_text(layout)
            extra = '\nUI_PAGE4(ui_page_test,"test","test","test","test")\n' if variant==2 else ''
            cpp.write_text('\n'.join((PREFIX,ids,records,extra,binding,timing,FIXTURE,changed or bodies,CHECKS)))
            cmd=[os.environ.get('CXX','c++'),'-std=c++11','-O1','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                 '-fno-sanitize-recover=all','-I',str(p),'-I',str(fw),f'-DVARIANT={variant}',
                 f'-DMOTHERBOARD={model}',f'-DNUM_EXTRUDER={tools}',f'-DEXPECTED_COLS={width}',f'-DHAVE_DISMISS={int(dismiss)}',str(cpp),'-o',str(exe)]
            r=subprocess.run(cmd,capture_output=True,text=True)
            if compile_fail:
                assert r.returncode and 'Main status page must remain first' in r.stderr;return
            if r.returncode:raise AssertionError(r.stderr)
            r=subprocess.run([str(exe)],cwd=p,capture_output=True,text=True,timeout=10)
            if reject:
                assert r.returncode and 'Assertion' in r.stderr, r.stdout+r.stderr
            else:
                assert not r.returncode,r.stdout+r.stderr
                print(r.stdout.strip(),flush=True)
        variants=[identity,replace_list(reordered),replace_list(reordered[:1]+[('Extra','ui_page_test')]+reordered[1:])]
        for variant,layout in enumerate(variants):
            for model,tools,width in ((13,1,16),(14,2,20),(15,2,20),(14,1,20)):
                compile_run(layout,variant,model,tools,width)
        for before,after in (('menuPos[0] == UiInfoPage::Adjustment','menuPos[0] == 1'),
                             ('!UiInfoPage::keepOnExit(menuPos[0])','(menuPos[0] == 1 || menuPos[0] > 3)'),
                             ('menuPos[0] = UiInfoPage::Temperatures','menuPos[0] = 3'),
                             ('uid.menuPos[0] == UiInfoPage::Adjustment','uid.menuPos[0] == UiInfoPage::Coordinates')):
            assert before in bodies
            compile_run(variants[1],1,13,1,16,bodies.replace(before,after),reject=True)
        # Independently reject reintroduction of raw-key activity before admission.
        raw_key = 'case UI_ACTION_RF_EXTRUDER_RETRACT: {'
        assert bodies.count(raw_key) == 1
        compile_run(variants[1],1,13,1,16,bodies.replace(raw_key, raw_key + '\n        Printer::inactivity.recordActivity(HAL::timeInMilliseconds());'),reject=True)
        compile_run(replace_list(reordered[1:2]+reordered[:1]+reordered[2:]),1,13,1,16,compile_fail=True)
        print('CU036/CU053 negative controls: four role mutations + raw-key activity + moved main compile rejection PASS')


if __name__ == '__main__':
    main()
