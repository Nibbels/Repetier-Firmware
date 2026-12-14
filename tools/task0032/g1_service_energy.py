#!/usr/bin/env python3
"""Compare the queue energy and locked Z deadline decisions in two checkouts.

Build the real functions with a host C++11 compiler and UBSan. The fixture
substitutes ownership predicates, endstop state and timer reads. It compares
decisions for equal samples. It makes no claim about linked execution time.
"""
from argparse import ArgumentParser
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(path, left, right):
    s = path.read_text()
    i = s.index(left)
    return s[i:s.index(right,i)]


def fragment(folder, name):
    f = folder/'StepExecutor.cpp'
    decision = section(f,'uint32_t StepExecutor::queuedNextBoundary','static uint16_t queuedFloorRoot')
    cmp = section(f,'static bool cmpBetweenSlotsAllowed','void StepExecutor::serviceCorrectionBetweenSlots')
    return ('namespace '+name+' {\n'+decision.replace('StepExecutor::queuedNextBoundary','energy')
            +cmp.replace('StepExecutor::correctionDeadline','deadline')+'}\n')


def source(before, after):
    for f in ('PreparedQueuedProfile.h','ZMotion.h','ZMotion.cpp','ComparePhaseClock.h','CmpCadence.h'):
        assert (after/f).read_bytes() == (before/f).read_bytes()
    z = after/'ZMotion.h'
    def method(name):
        return section(z,name,'\n')
    return r'''#include "PreparedQueuedProfile.h"
#include "ComparePhaseClock.h"
#include "CmpCadence.h"
#include <random>
#include <cassert>
#include <cstdio>
#include <algorithm>
static unsigned flags;
static uint16_t TCNT1;
static uint8_t TIFR1;
#define _BV(bit) (1U<<(bit))
#define OCF1A 1
struct PrintLine {
    int32_t stepsRemaining;
    struct {uint32_t accelerationPrim;} lookahead;
    static bool directMoveActive(){return flags&4;}
    bool isXOrYMove()const{return flags&32;}
    bool isZMove()const{return flags&64;}
    struct Queue { PrintLine* active(); };
    static Queue queue;
};
PrintLine::Queue PrintLine::queue;
PrintLine* PrintLine::Queue::active(){static PrintLine move;return flags&8?&move:nullptr;}
struct Clock { uint32_t ticks,steps; } stepClocks[1];
const int FOR_QUEUE=0;
uint32_t queuedExitEnergy;
struct ZMotion {
    int32_t appliedCorrection_=0,correctionTarget_=0;
    ComparePhaseClock physicalClock_;
    CmpCadence correctionCadence_;
    bool scanInProgress()const{return flags&2;}
    bool correctionLimited(bool positive)const{return flags&(positive?256:512);}
    uint32_t correctionRetryAt() const;
''' + method('bool correctionSettledLocked()')+'\n'+method('int32_t pendingCorrection()')+r'''
};
namespace Printer {
    ZMotion zMotion;
    struct { bool machineFaulted(){return flags&1;} } printJob;
    struct { bool allowsQueueAdvance(){return flags&16;} } pause;
}
struct { bool readyFor(unsigned mask){assert(mask==4);return flags&128;} } motorWake;
''' + section(after/'ZMotion.cpp','uint32_t ZMotion::correctionRetryAt()', '#endif') + (
        fragment(before,'prior')+fragment(after,'current')) + r'''
int main(){
    std::mt19937 rng(170132);
    unsigned long hit=0, flat=0, down=0, invalid=0, n=0;
    for(int k=0;k<2000000;++k) {
        uint32_t rate=k%13==0?31250:1+rng()%31250;
        uint32_t bound=rate*rate;
        uint32_t acc=(k%17==0?1023999999:(k%9==0?1:1+rng()%(bound+1)));
        uint32_t drop=2*acc;
        uint32_t steps=(bound-1)/drop+1;
        uint32_t left=rng()%steps;
        if(k%5==1)left=steps;
        if(k%5==2)left=0;
        if(k%5==3)left=steps-1;
        if(k%5==4)left=2147483646;
        if(k%6==1 && left<steps){steps=UINT32_MAX;down++;}
        else if(k%6==2){steps=0;flat++;}
        uint32_t before=k%7==0?bound:(k%7==1?0:rng()%(bound+1));
        queuedExitEnergy=k%4==0?bound:(k%4==1?0:rng()%(bound+1));
        stepClocks[0]={before,steps};
        PrintLine m={int32_t(left+1),{acc}};
        for(uint32_t v:{0U,1U,rate,uint32_t(rng()%(rate+1))}) {
            uint32_t y=v*v;
            uint32_t was=prior::energy(m,v), is=current::energy(m,y);
            uint64_t cap=queuedExitEnergy+(steps?uint64_t(left)*drop:0);
            if(steps==UINT32_MAX)cap=std::min<uint64_t>(cap,std::max(before,queuedExitEnergy));
            uint64_t lo=before<drop?0:before-drop,hi=std::min(cap,uint64_t(before)+drop);
            uint32_t oracle=lo>hi?UINT32_MAX:std::max(lo,std::min<uint64_t>(hi,y));
            assert(was==oracle && is==was);
            if(before<=y && y<=queuedExitEnergy)++hit;
            if(was==UINT32_MAX)++invalid;
            ++n;
        }
    }
    printf("%lu energy cases, %lu shortcut, %lu flat and %lu falling setups, %lu invalid\n",
           n,hit,flat,down,invalid);
    auto& z=Printer::zMotion;
    unsigned long retries=0,settled=0,total=0;
    for(flags=0;flags<1024;++flags)for(int delta:{-20,-1,0,1,20})
    for(int pos:{-100,0,100})for(unsigned phase:{0,1,6001,6002,51017,60999})
    for(int sticky:{0,2})for(int level:{0,7,15}){
        z.appliedCorrection_=pos;z.correctionTarget_=pos+delta;
        z.physicalClock_=ComparePhaseClock{};
        z.physicalClock_.afterPhysicalEdge(113,false);
        z.correctionCadence_.emitted(pos,level);
        TCNT1=phase;TIFR1=sticky;
        uint32_t was=prior::deadline(),is=current::deadline();
        assert(was==is);
        if(!delta){assert(!is);++settled;}
        if (is)++retries;
        ++total;
    }
    assert(retries && settled);
    printf("%lu Z deadline cases, %lu settled, %lu retries\n",total,settled,retries);
}'''


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--reference',type=Path,required=True,help='checkout of the pre-change firmware')
    args = ap.parse_args()
    live = Path(__file__).resolve().parents[2]/'Repetier'
    with TemporaryDirectory() as temp:
        f=Path(temp)/'compare.cpp'
        f.write_text(source(args.reference/'Repetier',live))
        exe=f.with_suffix('')
        subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                        '-fno-sanitize-recover=all','-I',str(live),str(f),'-o',str(exe)],check=True)
        subprocess.run([exe],check=True)


if __name__=='__main__':
    main()
