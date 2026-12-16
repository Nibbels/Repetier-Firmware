#!/usr/bin/env python3
"""Replay actual fastAction after the PWM-only key ownership cleanup."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
src=(root/"Repetier/Ui.cpp").read_text()
hal=(root/"Repetier/HAL.cpp").read_text()
callers=[]
for path in (root/"Repetier").iterdir():
    if path.suffix not in (".cpp",".h",".ino"):
        continue
    for line in path.read_text().splitlines():
        if ".fastAction(" in line or "->fastAction(" in line:
            callers.append((path.name,line.strip()))
assert callers==[("HAL.cpp","uid.fastAction();")],callers
assert "ISR(PWM_TIMER_VECTOR)" in hal
assert "UI_FLAG_KEY_TEST_RUNNING" not in src
body=src[src.index("void UIDisplay::fastAction()"):src.index("} // fastAction")]+ "}\n"
timing=src[src.index("// Panel input and status-page timing."):src.index("bool UIMenuEntry::showEntry()")]
harness=r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include "PanelJogKeys.h"
using millis_t=uint32_t;
''' + timing + r'''
static_assert(keyDebounceMs == 10, "unchanged debounce policy");
static uint32_t tick = 0xabcdef01u;
static bool irq,stoppable;
static int16_t rawKey;
static unsigned stops,reads,clockReads;
struct InterruptProtectedBlock {
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
};
namespace HAL {
    uint32_t timeInMilliseconds(){assert(!irq);++clockReads;return tick;}
}
namespace PrintLine {
    bool hasStoppableDirectMove(){assert(!irq);return stoppable;}
    void stopDirectMove(){assert(!irq);++stops;}
}
struct UIDisplay {
    uint8_t flags;
    int16_t lastButtonAction; PanelJogKeys jogKeys_;
    volatile uint32_t lastButtonStart;
    int16_t ui_check_keys()const{assert(!irq);++reads;return rawKey;}
    void fastAction();
};
''' + body + r'''
int main(){
    unsigned count=0;
    for(bool enabled:{false,true})
        for(bool moving:{false,true})
            for(unsigned flags=0;flags<256;++flags)
                for(int16_t old:{0,1,1001,1002})
                    for(int16_t jog:{0,1001,1002})
                        for(int16_t next:{0,1,1001,1002}){
                            irq=enabled;stoppable=moving;rawKey=next;
                            stops=reads=clockReads=0;
                            UIDisplay u{uint8_t(flags),old,{},0x12345678u};
                            if (jog) {
                                u.jogKeys_.enter(0);
                                const uint32_t start=0;
                                u.jogKeys_.edge(0,jog,0,start,keyDebounceMs);
                                bool held=false;assert(u.jogKeys_.take(jog,250,held)==jog && held);
                                if(old!=jog)u.jogKeys_.edge(jog,old,300,start,keyDebounceMs);
                            }
                            u.fastAction();
                            assert(irq==enabled && reads==1 && u.flags==flags);
                            assert(u.lastButtonAction==next);
                            assert(clockReads==unsigned(old!=next));
                            assert(u.lastButtonStart==(old==next?0x12345678u:0xabcdef01u));
                            assert(stops==unsigned(moving && jog && (old!=jog || next!=jog)));
                            ++count;
                        }
    assert(count==49152);
    // Press and release across the millisecond wrap. No extra reads of
    // the clock while held. A late release alone cannot generate a jog.
    for (bool enabled : {false,true})
        for (uint32_t elapsed : {0u,10u,11u,249u,250u,251u,65547u}) {
            UIDisplay u{0,0,{},0};
            u.jogKeys_.enter(0);
            irq=enabled;stoppable=true;rawKey=1001;
            stops=reads=clockReads=0;
            tick=0xfffffff8u;
            u.fastAction();
            tick+=elapsed;
            u.fastAction();
            assert(clockReads==1 && irq==enabled && !stops);
            rawKey=0;u.fastAction();
            bool held=true;
            const int tap=u.jogKeys_.take(0,0,held);
            assert(tap==((elapsed>10 && elapsed<250) ? 1001 : 0));
            assert(!held && !stops && u.lastButtonStart==tick && !u.lastButtonAction);
            assert(irq==enabled && reads==3 && clockReads==2);
            assert(!u.jogKeys_.take(0,0,held) && !held);
        }
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"fast.cpp";exe=Path(d)/"fast"
    p.write_text(harness)
    subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-I",str(root/"Repetier"),str(p),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print("Task0034 fast key ownership: 49152 state combinations, 14 wrap cases, both entry I states PASS")
