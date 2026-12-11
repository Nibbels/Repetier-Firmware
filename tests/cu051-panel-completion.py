#!/usr/bin/env python3
"""Actual UI admission, key handling, confirmations and heater setter.

Use the real PrintJob phase byte. LCD transport, actuators, storage and
command/motion callbacks are seams, not a linked timing or pulse proof.
"""
from pathlib import Path
import os
import re
import subprocess
from tempfile import TemporaryDirectory

fw=Path(__file__).resolve().parents[1]/"Repetier"
ui=(fw/"Ui.cpp").read_text()
header=(fw/"Ui.h").read_text()
settings=(fw/"UiSettings.cpp").read_text()
thermal=(fw/"TemperatureControl.cpp").read_text()
def part(s,a,b):
    start=s.index(a)
    return s[start:s.index(b,start+len(a))]
actions=re.findall(r'^constexpr int UI_ACTION_\w+ = \d+;',header,re.M)
assert len(actions)>100
action_names=[a.split()[2] for a in actions]
constants="\n".join(actions)+"\nstatic const int allActions[]={"+",".join(action_names)+"};\n"
constants+="\n".join(re.findall(r'^constexpr int UI_FLAG_(?:SLOW_ACTION_RUNNING|HOMING) = \d+;',header,re.M))+"\n"
exclusion=part(header,"    class ScopedActionExclusion {","    void slowAction();")
bodies=(part(ui,"static bool isPanelExtrusionKey(","// Physical arrows select")+
        part(ui,"void UIDisplay::slowAction() {","} // slowAction")+"}\n"+
        part(ui,"void UIDisplay::okAction() {","} // okAction")+"}\n"+
        part(settings,"void UIDisplay::finishAction(","} // finishAction")+"}\n"+
        part(settings,"void UIDisplay::changeSwitchCase(","} // changeSwitchCase")+"}\n"+
        part(thermal,"bool TemperatureController::setTargetTemperature(","} // setTargetTemperature")+"}\n")
fixture=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <algorithm>
#include "PrintJob.h"
#include "UiInfoPages.h"
using millis_t=uint32_t;
#define PSTR(x) x
#define UI_STATUS(x) ((void)0)
#define UI_STATUS_UPD(x) ((void)0)
constexpr int keyDebounceMs=10, keyFirstRepeatMs=500,
              keyRepeatReductionMs=50,keyMinRepeatMs=50,statusPageRedrawMs=4000,
              menuAutoReturnDelayMs=10000, NUM_EXTRUDER=1, NUM_TEMPERATURE_LOOPS=2;
static unsigned keyCalls,directCalls,unlocks,stops,resets,stores,tunes,edits,acks,pushes;
static bool irq, maintenance, recovery, uiError;
static millis_t clockMs;
struct InterruptProtectedBlock{
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
    void unprotect(){irq=saved;} void protect(){irq=false;}
};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
struct PrintPause {
    enum class HotendTargetChange : uint8_t { AcceptedPassive, AcceptedActive, Invalidated };
    HotendTargetChange last=HotendTargetChange::Invalidated;
    unsigned notifications=0;
    bool manualExtrusionActive()const{return false;}
    void hotendTargetChanged(uint8_t channel, HotendTargetChange c) {
        assert(channel==0);last=c;++notifications;
    }
};
namespace Printer {
    SenseOffsetControl senseOffsetControl{180};
    PrintJob printJob;
    bool blockAll;
    bool panelJogActive(){return false;}
    void releasePanelJog(){assert(false);}
    PrintPause pause;
    void allowMovement(){assert(irq);++unlocks;}
    bool isUIErrorMessage(){return uiError;}
    void setUIErrorMessage(bool b){uiError=b;}
    bool heatingInhibited(){return false;}
    void stopPrint(){++stops;}
}
namespace HAL {millis_t timeInMilliseconds(){return clockMs;} void setHeaterDuty(int,int){}}
namespace Com {void printFLN(const char*){}void printErrorFLN(const char*){}}
namespace Commands {
    enum class MotionWait{AllOutputs};enum class PauseWait{Cancel};
    bool waitForMotion(MotionWait,PauseWait){return true;}
    void emergencyStop(){++resets;}
}
namespace EEPROM {
    const char* recoveryDialogTag(){return "EEPROM";}
    bool recoveryPending(){return recovery;}
    bool restoreEEPROMSettingsFromConfiguration(){++stores;return true;}
    void showRecovery(){}
}
namespace RMath {template<typename T>T clamp(T a,T lo,T hi){return std::max(lo,std::min(a,hi));}}
namespace UiSettingIncrement {template<typename T>T integer(T a,int b,int,int lo,int hi){return T(RMath::clamp(int(a)+b,lo,hi));}}
struct BedTemperatureLimit{enum{MinimumC=60,AbsoluteC=160};};
static uint8_t autotuneIndex=255;
namespace HotendCoolers{void refresh(uint8_t){}}
struct TemperatureController{
    uint8_t pwmIndex=0;
    float targetTemperatureC=0;
    float maximumTargetC(){return 270;}
    bool pidCalibrationValid(){return true;}
    bool isHeatingTarget(float t){return t>=40;}
    bool heatingRequested(){return isHeatingTarget(targetTemperatureC);}
    void clearTargetTemperatureState(){targetTemperatureC=0;}
    void stopDecouple(){}
    enum class TargetRequest : uint8_t { Ordinary, Pause, Adjusted, ForcedOff };
    bool setTargetTemperature(float target, TargetRequest request=TargetRequest::Ordinary);
    enum class AutotuneStyle : uint8_t { Dynamic, Robust };
    void autotunePID(AutotuneStyle style){assert(style==AutotuneStyle::Robust);++tunes;}
};
static TemperatureController controllers[2];
static TemperatureController* tempController[]={&controllers[0],&controllers[1]};
enum class MenuPageKind:uint8_t{Submenu=1,Modification=2};
enum class MenuEntryKind:uint8_t{Link=2,DirectAction=3,EditAction=4};
struct UIMenuEntry{MenuEntryKind entryKind;uintptr_t action;bool showEntry(){return true;}};
struct UIMenuData{MenuPageKind pageKind;int id;UIMenuEntry** entries;};
using UIMenu=UIMenuData;
static UIMenu ui_menu_main,ui_menu_message;
template<class T>T pgm_read_byte(const T* p){return *p;}
template<class T>T pgm_read_word(const T* p){return *p;}
struct UIDisplay {
    uint8_t flags=0, menuLevel=0, menuPos[4]={},confirmationRows_=0,bedCutoffCandidate_=100;
    int activeAction=0,lastAction=0,lastButtonAction=0,pendingMaintenanceAction_=0,repeatDuration=0;
    char confirmation_=0;
    millis_t autoReturnTime_=0,lastSwitch=0,lastRefresh=0,lastButtonStart=0,acceptedButtonStart_=0,nextRepeat=0;
    bool autoReturnMessage_=false;
    void* menu[4]={};const char* messageLine2=nullptr;
    struct Jog{void disarm(int){}}jogKeys_;
    bool maintenanceOpen(){return maintenance;}
    bool serviceMaintenanceKeys(int,millis_t){return false;}
    void leaveMaintenanceForHost(){maintenance=false;}
    void menuEsc(){if(menuLevel)--menuLevel;}
    void exitmenu(){menuLevel=0;}
    void pushMenu(void* m){++pushes;menu[++menuLevel]=m;}
    void adjustMenuPos(){}
    void refreshPage(){} void refreshEmergencyPage(){}
    void waitWithEmergencyInput(int){}
    void mainSwitchCase(int){++keyCalls;}
    void executeCommandAction(int){++directCalls;}
    void acknowledgeRecoveryDialog(){++acks;}
    void showConfirmation(){confirmationRows_=4;}
    void finishBedCutoff(){++stores;}
    uint8_t pidMenuHeater(){return 0;}
    void changeSetting(int,int8_t){++edits;}
    void executeAction(int);void executeMenuCommand(int);void okAction();
    void finishAction(int);void changeSwitchCase(int,int8_t);void slowAction();
'''
checks=r'''
};
'''
main=r'''
static void state(unsigned s){
    auto& j=Printer::printJob;j=PrintJob{};Printer::blockAll=false;
    irq=true;maintenance=recovery=uiError=false;clockMs=30;
    if(s==1||s==2||s>=5)j.admitPrintMotion();
    if(s==2||s==3||s==4)assert(j.beginCompletion());
    if(s==4)assert(j.beginPresentation());
    if(s==5||s==6)assert(j.beginStop());
    if(s==6)assert(j.finishStop(0));
    if(s==7)assert(j.beginThermalEmergency());
    assert(j.externalChangesBlocked()==(s>=3));
}
int main(){
    unsigned n=0;
    for(unsigned s=0;s<8;++s)for(int action:allActions)for(bool menu:{false,true}){
        state(s);UIDisplay d;d.menuLevel=menu;d.activeAction=99;
        keyCalls=directCalls=0;
        d.executeAction(action);
        const bool nav=action==UI_ACTION_OK||action==UI_ACTION_NEXT||action==UI_ACTION_PREVIOUS||(action==UI_ACTION_BACK&&menu);
        assert(keyCalls==unsigned(s!=7&&action!=UI_ACTION_DUMMY&&(s<3||nav)));
        d.executeMenuCommand(action);
        assert(directCalls==unsigned(s<3));++n;
    }
    for(unsigned s=0;s<7;++s){
        state(s);UIDisplay d;d.lastButtonAction=UI_ACTION_OK;d.lastButtonStart=0;
        unlocks=keyCalls=0;d.slowAction();assert(irq&&!d.flags);
        assert(keyCalls==1&&unlocks==unsigned(s<3));++n;
        // Confirmation, direct and edit actions still obey separate guards.
        for(int action:{UI_ACTION_STOP_ACK,UI_ACTION_RF_RESET_ACK,UI_ACTION_RESTORE_DEFAULTS,
                        UI_ACTION_BED_CUTOFF,UI_ACTION_CHOOSE_PID_ROBUST,UI_ACTION_PREHEAT_A_BED}){
            stops=resets=stores=tunes=edits=0;d.confirmation_=1;d.changeSwitchCase(action,-1);
            if(s>=3&&action!=UI_ACTION_STOP_ACK&&action!=UI_ACTION_RF_RESET_ACK)
                assert(d.confirmation_==1&&!edits&&d.bedCutoffCandidate_==100);
            d.confirmation_=1;d.finishAction(action);
            assert(stops==unsigned(action==UI_ACTION_STOP_ACK));
            assert(resets==unsigned(action==UI_ACTION_RF_RESET_ACK));
            assert(stores==unsigned(s<3&&(action==UI_ACTION_RESTORE_DEFAULTS||action==UI_ACTION_BED_CUTOFF)));
            assert(tunes==unsigned(s<3&&action==UI_ACTION_CHOOSE_PID_ROBUST));
            d.bedCutoffCandidate_=100;++n;
        }
        for(auto kind:{MenuEntryKind::Link,MenuEntryKind::DirectAction,MenuEntryKind::EditAction}){
            state(s);UIDisplay p;UIMenu linked{};UIMenuEntry e{kind,kind==MenuEntryKind::Link?reinterpret_cast<uintptr_t>(&linked):uintptr_t(UI_ACTION_PREHEAT_A_BED)};
            UIMenuEntry* entries[]={&e};UIMenu page{MenuPageKind::Submenu,0,entries};
            p.menuLevel=1;p.menu[1]=&page;pushes=directCalls=0;p.okAction();
            assert(pushes==unsigned(kind==MenuEntryKind::Link));
            assert(directCalls==unsigned(s<3&&kind==MenuEntryKind::DirectAction));
            assert(bool(p.activeAction)==(s<3&&kind==MenuEntryKind::EditAction));++n;
        }
        state(s);UIDisplay p;p.menuLevel=1;p.menu[1]=&ui_menu_message;p.messageLine2=EEPROM::recoveryDialogTag();recovery=true;acks=0;
        p.okAction();assert(acks==unsigned(s<3));++n;
        state(s);for(float target:{0.f,20.f,200.f}){
            controllers[0].targetTemperatureC=210;
            Printer::pause.notifications=0;
            assert(controllers[0].setTargetTemperature(target)==(s<3));
            assert(controllers[0].targetTemperatureC==(s<3?target:0));
            using Change=PrintPause::HotendTargetChange;
            assert(Printer::pause.notifications==1);
            assert(Printer::pause.last==(s>=3?Change::Invalidated:
                target==200.f?Change::AcceptedActive:Change::AcceptedPassive));++n;
        }
    }
    // Ordinary diagnostic exclusion remains nested; output's outer-only
    // exception never clears another actual owner.
    UIDisplay d;{UIDisplay::ScopedActionExclusion a(d);assert(d.flags);{UIDisplay::ScopedActionExclusion b(d,false);assert(d.flags);}assert(d.flags);}assert(!d.flags);
    {UIDisplay::ScopedActionExclusion a(d,false);assert(!d.flags);}assert(!d.flags);
    printf("CU-051 actual panel and heater admission: %u cases PASS\n",n);
}
'''
with TemporaryDirectory(prefix="rfx-completion-ui-") as temp:
    cpp=Path(temp)/"test.cpp"; exe=Path(temp)/"test"
    cpp.write_text(constants+fixture+exclusion+checks+bodies+main)
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(fw),str(cpp),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
