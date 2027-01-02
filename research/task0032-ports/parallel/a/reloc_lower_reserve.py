"""X44. E reservation during flat XY and repeated direction reversals.
Arguments: firmware checkout 64cd6eef, 3006 1442 3007 1443 ZIPs.
"""
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import reloc_drain_bound as drain

PRE=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <algorithm>
#include <cstdlib>
#include "PhysicalEClock.h"
#define INLINE inline
#define _BV(n) (1U<<(n))
constexpr unsigned EXTRUDER_OCIE=1,OCF0A=1;
static uint8_t TCNT0,TIFR0,EXTRUDER_TIMSK,EXTRUDER_OCR;
static bool heaterLeaseFailed;
struct InterruptProtectedBlock {InterruptProtectedBlock(){}};
namespace Printer {struct Job {bool machineFaulted(){return false;}} printJob;}
static int dir,net,events;
struct Extruder {
    static void setDirection(bool positive){dir=positive?1:-1;}
    static void timedStep(volatile int16_t& pending,int16_t remaining){
        assert(pending&&dir==(pending>0?1:-1)&&remaining==pending-dir);
        pending=remaining;net+=dir;++events;
    }
};
#include "ExtrusionOutput.h"
'''

TEST=r'''
static bool armed(){return EXTRUDER_TIMSK&_BV(EXTRUDER_OCIE);}
static void compare(ExtrusionOutput& out){
    assert(armed()&&"unarmed debt");
    TCNT0=EXTRUDER_OCR;
    out.serviceTimerCompare();
}
static void prime(ExtrusionOutput& out,int old,int interval,int distance,bool advance){
    EXTRUDER_TIMSK=0;TCNT0=253;dir=0;
    out.setAdvanceEnabled(advance);out.setStepInterval(interval);
    if(old){
        out.addSteps(old>0?2:-2);
        unsigned guard=6;
        while(out.pendingSteps()){assert(guard--);compare(out);}
        assert(dir==(old>0?1:-1));
        if(std::abs(old)==1){compare(out);assert(!armed());}
        else assert(armed());
    }
    if(!armed())EXTRUDER_OCR=uint8_t(TCNT0+distance);
    events=net=0;
}
static void boundaries(){
    unsigned count=0,noAdvance=0;
    int maximum=0;
    for(int old:{-2,-1,0,1,2})for(int period=36;period<=40;++period)
    for(int distance:{0,1,2})for(int direction:{-1,1})for(int need:{1,2}){
        for(int lead=0;lead<=16383;++lead){
            ExtrusionOutput out;
            prime(out,old,period,distance,true);
            const int q=direction>0?16382+need:-32765-need;
            // Deliberate endpoint injection, no reachability claim.
            out.addSteps(int16_t(q));out.setLeadSteps(int16_t(lead));
            assert(out.pendingSteps()==q+lead&&"lead corrupted");
            assert(!out.nominalDebtLocked()&&!out.canAcceptBaseSteps(direction>0)&&"admission boundary");
            int calls=0;
            while(!out.canAcceptBaseSteps(direction>0)){
                assert(++calls<=4&&"reservation stuck");
                assert(direction*out.pendingSteps()>=16383);
                compare(out);
                assert(out.nominalBalanceLocked()==q-net);
                assert(out.pendingSteps()==q-net+lead);
            }
            assert(events==need&&net==direction*need&&"wrong release");
            // A retry can be delayed. Further service cannot consume
            // the reserve again if no fresh nominal work was published.
            compare(out);
            assert(out.canAcceptBaseSteps(direction>0));
            assert(out.nominalBalanceLocked()==q-net);
            maximum=std::max(maximum,calls);
            ++count;
        }
        ExtrusionOutput out;
        prime(out,old,period,distance,false);
        out.addSteps(int16_t(direction*need));
        assert(out.nominalDebtLocked()&&!out.canAcceptBaseSteps(direction>0));
        int calls=0;
        while(out.nominalDebtLocked()){
            assert(++calls<=4);
            compare(out);
        }
        assert(events==need&&net==direction*need&&out.canAcceptBaseSteps(direction>0));
        ++noAdvance;
    }
    assert(maximum==4&&count==4915200&&noAdvance==300);
    std::printf("advance %u ordinary %u max compares %d\n",count,noAdvance,maximum);
}
static void held(){
    unsigned count=0;
    for(int dir0:{-1,1})for(int period=36;period<=40;++period)
    for(int distance:{0,1,2})for(bool resume:{false,true}){
        ExtrusionOutput out;
        prime(out,dir0,period,distance,true);
        out.addSteps(-dir0);
        assert(!armed()&&out.canAcceptBaseSteps(true)&&out.canAcceptBaseSteps(false));
        assert(!out.drain()&&armed());
        out.cancelDrain(); // interruption before the direction decision
        for(unsigned i=0;armed();++i){assert(i<3);compare(out);}
        assert(!events&&out.pendingSteps()==-dir0&&"single reversal released");
        if(resume)out.addSteps(-dir0);
        else assert(!out.drain());
        for(unsigned i=0;armed();++i){assert(i<6);compare(out);}
        assert(out.pendingSteps()==0&&net==(resume?-2:-1)*dir0);
        ++count;
    }
    assert(count==60);std::printf("interrupted %u\n",count);
}
static void mixed(){
    unsigned runs=0,steps=0,turns=0;
    int low=0,high=0;
    for(int old:{-1,0,1})for(int period=36;period<=40;++period)
    for(int pattern=0;pattern<8;++pattern)for(int bound:{842,16382}){
        ExtrusionOutput out;
        prime(out,old,period,pattern%3,true);
        int b=0;
        uint32_t seed=uint32_t(1+period*113+old*3+pattern);
        for(int leg=0;leg<6;++leg){
            const int sign=(leg%2)?-1:1;
            const int goal=sign>0?bound:0;
            while(b!=goal){
                seed=1664525u*seed+1013904223u;
                const int amount=sign>0&&goal-b>1&&(seed&4)?2:1;
                assert(out.canAcceptBaseSteps(sign>0)&&"unexpected stall");
                out.addSteps(int16_t(sign));b+=sign;
                if(amount==2){out.addSteps(1);++b;}
                if(pattern==0)out.setLeadSteps(0);
                else if(pattern==1)out.setLeadSteps(16383);
                else out.trackLead(seed&0x3fffffffu);
                if((seed&63)==0){out.drain();out.cancelDrain();}
                int quota=pattern<2?0:int(seed>>(32-pattern));
                while(armed()&&quota-->0)compare(out);
                const int q=b-net;
                assert(q==out.nominalBalanceLocked()&&q>=-bound-16383&&q<=bound);
                assert(net>=0&&net<=bound+16383);
                low=std::min(q,low);high=std::max(q,high);steps+=amount;
            }
            ++turns;
        }
        out.drain();
        for(unsigned i=0;armed();++i){assert(i<33000);compare(out);}
        assert(!net&&!b&&!out.pendingSteps()&&!out.nominalBalanceLocked());
        ++runs;
    }
    assert(runs==240&&turns==1440&&high==16382);
    std::printf("mixed %u legs %u steps %u q %d %d\n",runs,turns,steps,low,high);
}
int main(){boundaries();held();mixed();}
'''


def host(fw,fa):
    src=fw/'Repetier'
    with TemporaryDirectory() as tmp,ZipFile(fa) as z:
        b=Path(tmp)
        for name in ('ExtrusionOutput.h','HAL.cpp','PhysicalEClock.h','StepExecutor.cpp','StepExecutor.h'):
            tag,raw=z.read('RF2000-X44/build/sketch/'+name).split(b'\n',1)
            assert tag.startswith(b'#line 1 ') and raw==(src/name).read_bytes()
            (b/name).write_bytes(raw)
        step=(b/'StepExecutor.cpp').read_text()
        assert 'minimumStepIntervalTicks = 512;' in (b/'StepExecutor.h').read_text()
        gate=step.split('// Do not partially execute an overflowing E/XYZ transaction.')[1]
        assert gate.index('!Printer::extrusionOutput.canAcceptBaseSteps(')<gate.index('return minimumStepIntervalTicks;')<gate.index('errors.advanceQueued(E_AXIS')
        assert 'if (pendingNominalExtrusion()) return 1280;' in step
        assert 'if (pendingNominalExtrusion()) return 1000;' in step
        hal=(b/'HAL.cpp').read_text()
        timing=hal[hal.index('namespace {\nconstexpr uint8_t advanceCompareGuard'):hal.index('// Inline the direction path')]
        header=(b/'ExtrusionOutput.h').read_text()
        f=b/'reservation.cpp';exe=b/'reservation'
        f.write_text(PRE+timing+TEST)
        def run(body):
            (b/'ExtrusionOutput.h').write_text(body)
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all',str(f),'-o',str(exe)],check=True)
            return subprocess.run([str(exe)],capture_output=True,timeout=60,cwd=b)
        res=run(header)
        assert not res.returncode,res.stderr.decode()
        print(res.stdout.decode(),end='')
        for old,new,why in [('q <= 16384 - count','q <= 16385 - count',b'admission boundary'),
                            ('q >= -32767 + count','q >= -32768 + count',b'admission boundary'),
                            ('pending >= 2 || pending <= -2','pending >= 1 || pending <= -1',b'!armed()'),
                            ('leadSteps_ = steps;', 'leadSteps_ = steps; return;',b'lead corrupted')]:
            assert header.count(old)==1
            bad=run(header.replace(old,new))
            assert bad.returncode!=0 and why in bad.stderr,bad.stderr
        print('negative controls rejected',4)


def bounds():
    # q = B-M. Service moves M towards B+h, one step at a time.
    lead=16383
    for span in (0,842,16382):
        low,high=-span-lead,span
        assert -32767+2<=low<=high<=16384-2
    assert 16383>16384-2 and -16383-lead < -32767+2
    # Once admitted for a sign, further service stays in the admitted
    # range: q moves towards -h which is in both ranges.
    for h in range(lead+1):
        assert -32767+2<=-h<=16384-2
        for p in (-1,1):
            assert -32767+2<=p-h<=16384-2
    wait=4*drain.FOL
    visit=65280+drain.idle.h.H
    step=51017+2*visit+wait
    assert (wait,visit,step)==(27688,107780,294265)
    print('reopen/visit/step',wait,visit,step)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    fw,oa,on,fa,fn=map(Path,sys.argv[1:])
    drain.pump.drain.stream.bind_pair((oa,on),(fa,fn))
    drain.pump.drain.source_check(fw,fa)
    drain.service(fw,fa)
    host(fw,fa)
    bounds()
    print('releaseProof=False')
