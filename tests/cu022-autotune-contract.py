#!/usr/bin/env python3
"""CU-022 preparation: compile actual profile admission/menu/table fragments.

The independent oracle freezes J values, target/cycles/save, coefficients and
admission priority. No relay, ADC, EEPROM or heater simulation is substituted
for the full thermal replay. The legacy adapter is preparation-only.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def section(text, first, last):
    start = text.index(first)
    return text[start:text.index(last, start + len(first))]


def source(fw, completion_owner):
    header = (fw / 'Extruder.h').read_text()
    control = (fw / 'TemperatureControl.cpp').read_text()
    settings = (fw / 'UiSettings.cpp').read_text()
    ui = (fw / 'Ui.h').read_text()
    typed = 'enum class AutotuneProfile' in header
    enums = '\n'.join(re.findall(r'enum class Autotune(?:Style|Profile)\s*:[^{}]+\{[^{}]+\};', header))
    if typed:
        assert enums.count('enum class') == 2
    predicate = section(header, '    static bool autotuneProfileAllowed(', '\n    }') + '\n    }'
    wrapper = section(control, 'void TemperatureController::autotunePID(', '__attribute__((noinline)) void TemperatureController::autotunePIDPrepared(')
    menu_entry = section(settings, 'void UIDisplay::finishAction(int action) {', '    case UI_ACTION_RF_RESET_ACK:')
    # The caller selects the independently expected contract. Never derive
    # the expected admission behavior from the guard that is under test.
    assert ('GCodeInput::flashScriptActive()' in wrapper) != completion_owner
    assert ('Printer::printJob.externalChangesBlocked()' in menu_entry) == completion_owner
    menu = section(settings, '    case UI_ACTION_CHOOSE_PID_ROBUST:', '\n    }\n} // finishAction')
    ids = '\n'.join(re.search(r'^constexpr int UI_ACTION_CHOOSE_PID_' + name + r' = \d+;', ui, re.M)[0] for name in ('DYNAMIC', 'ROBUST'))
    ids += '\n' + '\n'.join(re.search(r'^constexpr int UI_ACTION_' + name + r' = \d+;', ui, re.M)[0] for name in ('RF_RESET_ACK', 'STOP_ACK'))
    rules = re.search(r'static const float rules\[4\]\[3\] PROGMEM\s*=\s*\{.*?\};', control, re.S)[0]
    return '\n'.join((f'#define TYPED {int(typed)}', f'#define COMPLETION_OWNER {int(completion_owner)}',
                       PREFIX, enums, predicate, DECLARATIONS, wrapper, ids, MENU_HEAD,
                       menu_entry, menu, MENU_TAIL, rules, CHECKS))


PREFIX = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#define PSTR(x) x
#define PROGMEM
static uint8_t autotuneIndex=255;
static unsigned flags, calls, clears, exits;
static const char* error;
static float requestedTarget;
static int requestedCycles, requestedJ, requestedHeater;
static bool requestedStore;
namespace Com { void printErrorFLN(const char* msg){error=msg;} }
namespace Printer {
struct Job {
    bool isIdle(){return !(flags&2);}
    bool externalChangesBlocked(){return flags&128;}
} printJob;
struct Pause {bool blocksCalibration(){return flags&4;}} pause;
}
struct PrintLine {
    static bool hasLines(){return flags&8;}
    static bool directMoveActive(){return flags&16;}
};
static bool isAnyScanRunning(){return flags&32;}
namespace GCodeInput {bool flashScriptActive(){return flags&64;}}
struct TemperatureController {
    const uint8_t pwmIndex;
    void clearTargetTemperature(){++clears;}
'''
DECLARATIONS = r'''
#if TYPED
    void autotunePID(AutotuneStyle);
    void autotunePID(float, int, bool, AutotuneProfile);
    void autotunePIDPrepared(float t, int c, bool s, AutotuneProfile p){record(t,pwmIndex,c,s,int(p));}
#else
    void autotunePID(float,uint8_t,int,bool,int);
    void autotunePIDPrepared(float t,uint8_t i,int c,bool s,int p){record(t,i,c,s,p);}
#endif
    void record(float t,uint8_t i,int c,bool s,int p){
        ++calls;requestedTarget=t;requestedHeater=i;requestedCycles=c;requestedStore=s;requestedJ=p;
    }
};
static TemperatureController e0{0}, bed{NUM_EXTRUDER};
#if NUM_EXTRUDER > 1
static TemperatureController e1{1};
#endif
static TemperatureController* tempController[]={&e0,
#if NUM_EXTRUDER > 1
    &e1,
#endif
    &bed};
'''
MENU_HEAD = r'''
struct UIDisplay {
    uint8_t confirmation_, heater, menuPos[1];
    uint8_t pidMenuHeater(){return heater;}
    void exitmenu(){++exits;menuPos[0]=0;}
    void finishAction(int action);
};
'''
MENU_TAIL = r'''
    default:assert(false);}}
'''
CHECKS = r'''
// Literal oracle: rows identify the real configured heater, not enum ordinals
// or results of autotuneProfileAllowed. Columns are Dynamic, Robust.
#if NUM_EXTRUDER == 1
static const int expectedJ[][2]={{0,1},{2,3}};
static const int expectedTarget[]={210,60}, expectedCycles[]={10,16};
#else
static const int expectedJ[][2]={{0,1},{0,1},{2,3}};
static const int expectedTarget[]={210,210,60}, expectedCycles[]={10,10,16};
#endif
static bool allowed(unsigned h,int j){
    return h<NUM_TEMPERATURE_LOOPS && (j==expectedJ[h][0]||j==expectedJ[h][1]);
}
static bool actualAllowed(unsigned h,int j){
#if TYPED
    return TemperatureController::autotuneProfileAllowed(h,static_cast<TemperatureController::AutotuneProfile>(j));
#else
    return TemperatureController::autotuneProfileAllowed(h,j);
#endif
}
static void reset(unsigned f){flags=f;autotuneIndex=f&1?0:255;calls=clears=exits=0;error=nullptr;}
static void attempt(TemperatureController& t,unsigned id,int j,float target,int cycles,bool store){
#if TYPED
    (void)id;
    t.autotunePID(target,cycles,store,static_cast<TemperatureController::AutotuneProfile>(j));
#else
    t.autotunePID(target,id,cycles,store,j);
#endif
}
static void verify(unsigned f,bool registered,unsigned h,int j,float t,int n,bool store){
    const char* expected = f&1 ? "PID autotune already active" :
        !registered ? "PID autotune: invalid heater" :
        f&(COMPLETION_OWNER?62:126) ? "PID autotune requires idle printer" :
        !allowed(h,j) ? "PID autotune: invalid profile for heater" : nullptr;
    assert(bool(error)==bool(expected));
    if(expected)assert(!std::strcmp(error,expected));
    assert(clears==unsigned(!(f&1)&&!registered));
    assert(calls==unsigned(!expected));
    if(!expected){
        assert(requestedHeater==int(h)&&requestedJ==j&&requestedTarget==t);
        assert(requestedCycles==n&&requestedStore==store);
    }
    assert(autotuneIndex==(f&1?0:255));
}
int main(){
    static_assert(UI_ACTION_CHOOSE_PID_ROBUST == 1674, "existing menu action ID");
    static_assert(UI_ACTION_CHOOSE_PID_DYNAMIC == 1675, "existing menu action ID");
    uint32_t profileCases=0, admissionCases=0, menuCases=0, styleCases=0;
    for(unsigned h=0;h<256;++h)
        for(int j=-32768;j<=32767;++j){assert(actualAllowed(h,j)==allowed(h,j));++profileCases;}
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)
        for(unsigned f=0;f<128;++f)
            for(int j:{-32768,-1,0,1,2,3,4,255,256,32767})
                for(bool store:{false,true}){
                    reset(f);float t=store?270.25f:100.0f;int n=store?20:5;
                    attempt(*tempController[h],h,j,t,n,store);
                    verify(f,true,h,j,t,n,store);++admissionCases;
                }
    // Foreign object with same channel, and all out-of-range channel values.
    // No lookup out of bounds; already-active guard wins even here.
    for(unsigned h=0;h<256;++h){
        TemperatureController foreign{uint8_t(h)};
        for(unsigned f:{0u,1u,2u,127u}){
            reset(f);attempt(foreign,h,0,100,5,false);verify(f,false,h,0,100,5,false);++admissionCases;
        }
    }
    // A real registered object must also be refused if its channel slot no
    // longer identifies it. Do not silently drop the pointer-identity check
    // when removing the redundant caller-supplied ID.
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h){
        TemperatureController* const saved=tempController[h];
        for(unsigned f=0;f<128;++f){
            reset(f);tempController[h]=nullptr;
            attempt(*saved,h,expectedJ[h][0],100,5,false);
            verify(f,false,h,expectedJ[h][0],100,5,false);
            tempController[h]=saved;++admissionCases;
        }
    }
#if !TYPED
    // Historical mismatch witness for the removed caller-supplied ID.
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)
        for(unsigned id=0;id<256;++id)if(id!=h){
            reset(0);attempt(*tempController[h],id,0,100,5,false);verify(0,false,h,0,100,5,false);++admissionCases;
        }
#endif
    for(unsigned h=0;h<256;++h)
        for(unsigned confirmation=0;confirmation<256;++confirmation)
            for(unsigned mode=0;mode<2;++mode)
                for(unsigned blocked=0;blocked<=COMPLETION_OWNER;++blocked){
                    reset(blocked*128);UIDisplay panel{uint8_t(confirmation),uint8_t(h),{99}};
                    panel.finishAction(mode?UI_ACTION_CHOOSE_PID_ROBUST:UI_ACTION_CHOOSE_PID_DYNAMIC);
                    bool accepted=h<NUM_TEMPERATURE_LOOPS&&confirmation==1&&!blocked;
                    assert(exits==unsigned(accepted)&&panel.menuPos[0]==(accepted?3:99));
                    if(accepted)verify(0,true,h,expectedJ[h][mode],expectedTarget[h],expectedCycles[h],true);
                    else assert(!calls&&!clears&&!error);
                    ++menuCases;
                }
#if TYPED
    // Even an explicitly forged enum value must not silently select a rule.
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)
        for(unsigned mode=2;mode<256;++mode){
            reset(0);tempController[h]->autotunePID(static_cast<TemperatureController::AutotuneStyle>(mode));
            verify(0,true,h,-1,0,0,true);++styleCases;
        }
#endif
    static_assert(sizeof(float)==sizeof(uint32_t),"binary32 host required");
    // Frozen IEEE binary32 coefficients, independent of production expressions.
    const uint32_t expectedBits[4][3]={{0x3ee66666,0x3fcccccd,0x3da3d70a},
        {0x3ee8ba2e,0x400ccccd,0x3e228a28},{0x3f266666,0x3fcccccd,0x3e23d70a},
        {0x3ee66666,0x40400000,0x3da3d70a}};
    for(unsigned j=0;j<4;++j)for(unsigned k=0;k<3;++k){uint32_t bits;std::memcpy(&bits,&rules[j][k],4);assert(bits==expectedBits[j][k]);}
    std::printf("%s completion-owner=%d tools=%d profile=%lu admission=%lu menu=%lu invalid-style=%lu coefficients=12 PASS\n",
        TYPED?"typed":"baseline",COMPLETION_OWNER,NUM_EXTRUDER,(unsigned long)profileCases,(unsigned long)admissionCases,(unsigned long)menuCases,(unsigned long)styleCases);
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fw', type=Path, default=Path(__file__).resolve().parents[1] / 'Repetier')
    p.add_argument('--completion-owner', action='store_true',
                   help='preparation only: explicitly expect CU-051 script retirement and outer menu guard')
    args = p.parse_args()
    with TemporaryDirectory(prefix='cu022-') as directory:
        cpp = Path(directory) / 'contract.cpp'
        exe = Path(directory) / 'contract'
        cpp.write_text('#include <initializer_list>\n' + source(args.fw, args.completion_owner))
        for tools in (1, 2):
            subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=undefined', '-fno-sanitize-recover=all',
                            f'-DNUM_EXTRUDER={tools}', str(cpp), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    main()
