#!/usr/bin/env python3
"""Actual M84 and panel idle-timeout handlers with real GCode/PrintJob/owner.
The wait and EEPROM transaction edges are modeled; actual byte storage and
selected publication are independently covered by the EEPROM session replay.
"""
import os,re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
FW=Path(__file__).resolve().parents[1]/'Repetier'
motion=(FW/'GCodeMotion.cpp').read_text(); settings=(FW/'UiSettings.cpp').read_text()
def section(s,a,b):
    start=s.index(a);return s[start:s.index(b,start+len(a))]
handler=section(motion,'static bool scanOwnsCoordinates()','void setLogicalPosition(')+section(motion,'void configureStepperShutdown(','void setFeedrateMultiplier(')
menu=section(settings,'    case UI_ACTION_MOTOR_IDLE:','    case UI_ACTION_PRINT_ACCEL_X:')
ids='\n'.join(re.findall(r'constexpr int UI_ACTION_(?:MOTOR_IDLE|HEAT_IDLE) = \d+;',(FW/'Ui.h').read_text()));assert len(ids.splitlines())==2
source=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "MachineInactivity.h"
#include "GCode.h"
#include "PrintJob.h"
class GCodeInput {public: static GCode cmd(uint16_t bits,uint16_t extra,int32_t s=0){GCode c{};c.M=84;c.params=bits;c.params2=extra;c.S=s;return c;}};
static bool scan=false,pause=false,saveOK=true;
static unsigned waits=0, motorOff=0, denied=0, syntaxErrors=0,writes=0,waitEffect=0;
static bool storedMotor=false;static uint8_t storedQuanta=0,durableM=6,durableH=6;
bool isAnyScanRunning(){return scan;}
const char* ui_text_operation_denied="Operation denied";
namespace Com {void printErrorFLN(const char* txt){assert(txt==ui_text_operation_denied);++denied;}}
namespace Printer {
MachineInactivity inactivity;PrintJob printJob;
struct Pause {bool blocksCalibration()const{return ::pause;}} pause;
void disableAllSteppersNow(){assert(!printJob.machineFaulted()&&!printJob.emergencyLocked()&&!printJob.completionActive()&&!::pause&&!scan);++motorOff;}
}
namespace Commands {
enum class MotionWait{AllOutputs};enum class PauseWait{Resume};
bool waitForMotion(MotionWait m,PauseWait p){assert(m==MotionWait::AllOutputs&&p==PauseWait::Resume);++waits;
    if(waitEffect==2)scan=true;
    if(waitEffect==3)Printer::printJob.beginMechanicalStop();
    if(waitEffect==4)Printer::printJob.beginThermalEmergency();
    if(waitEffect==5)Printer::printJob.beginCompletion();
    if(waitEffect==6)::pause=true;
    if(waitEffect==7)Printer::printJob.beginStop();
    return waitEffect!=1;
}}
namespace EEPROM {
bool storeInactivity(bool motor,uint8_t q){++writes;storedMotor=motor;storedQuanta=q;
    if(!saveOK)return false;
    if(motor){durableM=q;return Printer::inactivity.setMotorPreference(q);}
    durableH=q;return Printer::inactivity.setHeatPreference(q);
}}
namespace GCodeCommands {void showInvalidSyntax(unsigned m){assert(m==84);++syntaxErrors;}
'''+handler+r'''
}
'''+ids+r'''
void changeTimeout(int action,int8_t increment){switch(action){
'''+menu+r'''
    default:assert(false);
}}
void reset(unsigned m=7,unsigned h=13){using namespace Printer;inactivity=MachineInactivity();assert(inactivity.restorePreferences(m,h));assert(inactivity.setStepperTimeoutSeconds(123));inactivity.recordActivity(1000);printJob=PrintJob();::scan=::pause=false;saveOK=true;waits=motorOff=denied=syntaxErrors=writes=waitEffect=0;durableM=m;durableH=h;}
int main(){using namespace GCodeFields;using namespace GCodeCommands;
    unsigned secondsCases=0,invalidCases=0,maskCases=0,guardCases=0,panelCases=0;
    for(int32_t s=0;s<=21600;++s){reset();auto c=GCodeInput::cmd(MField|SField,0,s);configureStepperShutdown(&c);
        assert(Printer::inactivity.effectiveMotorSeconds()==s&&Printer::inactivity.motorPreference()==7&&Printer::inactivity.heatPreference()==13);
        assert(!waits&&!motorOff&&!writes&&!syntaxErrors);assert(Printer::inactivity.heatTimeoutExpired(3901001));
        assert(Printer::inactivity.stepperTimeoutExpired(1000u+uint32_t(s)*1000u+1u)==(s!=0));++secondsCases;}
    for(int32_t s:{INT32_MIN,int32_t(-2147484),int32_t(-1),int32_t(21601),int32_t(2147483),int32_t(2147484),int32_t(4294967),int32_t(4294968),INT32_MAX}){reset();auto c=GCodeInput::cmd(MField|SField,0,s);configureStepperShutdown(&c);assert(syntaxErrors==1&&!motorOff&&!waits&&!writes&&Printer::inactivity.effectiveMotorSeconds()==123);++invalidCases;}
    // Independent wire oracle: N/M and the two framing bits are metadata, S optional.
    const uint16_t allowed=(1u<<0)|(1u<<1)|(1u<<7)|(1u<<10)|(1u<<12);
    for(uint16_t ext:{uint16_t(0),uint16_t(1),uint16_t(0x8000)})for(unsigned m=0;m<=65535;++m){reset();auto c=GCodeInput::cmd(uint16_t(m),ext,17);configureStepperShutdown(&c);bool valid=!(m&~unsigned(allowed))&&!ext;bool hasS=m&(1u<<10);assert(syntaxErrors==unsigned(!valid));assert(waits==unsigned(valid&&!hasS)&&motorOff==unsigned(valid&&!hasS));assert(Printer::inactivity.effectiveMotorSeconds()==(valid&&hasS?17:123));assert(!writes);++maskCases;}
    for(unsigned mode=0;mode<7;++mode)for(unsigned hasS=0;hasS<2;++hasS){reset();if(mode==1)scan=true;if(mode==2)Printer::printJob.beginMechanicalStop();if(mode==3)Printer::printJob.beginThermalEmergency();if(mode==4)Printer::printJob.beginCompletion();if(mode==5)::pause=true;if(mode==6){Printer::printJob.admitPrintMotion();Printer::printJob.beginStop();}auto c=GCodeInput::cmd(MField|(hasS?SField:0),0,17);configureStepperShutdown(&c);assert(waits==unsigned(!mode&&!hasS)&&motorOff==unsigned(!mode&&!hasS));assert(Printer::inactivity.effectiveMotorSeconds()==(!mode&&hasS?17:123));assert(denied==unsigned(mode==1)&&!writes&&!syntaxErrors);++guardCases;}
    for(unsigned effect=0;effect<8;++effect){reset();waitEffect=effect;if(effect==7)Printer::printJob.admitPrintMotion();auto c=GCodeInput::cmd(MField,0);configureStepperShutdown(&c);assert(waits==1&&motorOff==unsigned(!effect)&&denied==unsigned(effect==2));assert(Printer::inactivity.effectiveMotorSeconds()==123&&!writes);++guardCases;}
    // Exhaust both panel actions, signed increments and persistent write results.
    for(unsigned motor=0;motor<2;++motor)for(unsigned q=0;q<=72;++q)for(int delta=-128;delta<=127;++delta)for(unsigned ok=0;ok<2;++ok){reset(motor?q:7,motor?13:q);saveOK=ok;int expected=int(q)+delta;expected=expected<0?0:expected>72?72:expected;bool changed=unsigned(expected)!=q;unsigned saved=ok?unsigned(expected):q;changeTimeout(motor?UI_ACTION_MOTOR_IDLE:UI_ACTION_HEAT_IDLE,int8_t(delta));assert(writes==unsigned(changed));if(changed)assert(storedMotor==bool(motor)&&storedQuanta==expected);assert(Printer::inactivity.motorPreference()==(motor?saved:7)&&Printer::inactivity.heatPreference()==(motor?13:saved));assert(durableM==(motor?saved:7)&&durableH==(motor?13:saved));assert(Printer::inactivity.effectiveMotorSeconds()==(motor&&ok&&changed?saved*300:123));assert(!waits&&!motorOff&&!syntaxErrors);++panelCases;}
    printf("M84 actual handler %u valid seconds, %u invalid, %u field masks, %u pre/postwait guards; panel %u signed-edit/no-op/failed-store cases PASS\n",secondsCases,invalidCases,maskCases,guardCases,panelCases);
}
'''
with TemporaryDirectory(prefix='rfx-stepper-timeout-') as td:
    cpp=Path(td)/'timeout.cpp';cpp.write_text(source);exe=Path(td)/'timeout'
    subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(FW),str(cpp),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=20)
