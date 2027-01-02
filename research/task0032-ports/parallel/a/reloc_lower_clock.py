"""X44. Execute AVR Z clock/cadence bodies against supplied Timer1 phases.
Arguments: firmware at 64cd6eef and the four 3006/1442/3007/1443 archives.
"""
from argparse import Namespace
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import reloc_lower_follow as follow
import reloc_idle_z as idle

REG=r'''
static uint16_t TCNT1=0,OCR1A=0;
static uint8_t TIFR1=0;
constexpr uint8_t OCF1A=1;
static void __builtin_avr_delay_cycles(unsigned n){assert(n==2);}
#define __AVR__ 1
#include "ZMotion.h"
#undef __AVR__
ComparePhaseClock ZMotion::physicalClock_;
CmpCadence ZMotion::correctionCadence_;
'''

MODEL=r'''
static void timed(){
    static_assert(CmpCadence::slowestTicks==51017,"cadence");
    auto& z=Printer::zMotion;
    auto& offset=Printer::zOffset;
    unsigned cases=0,active=0,between=0,idle=0,mixed=0,blocked=0;
    uint32_t maxFirst=0,maxGap=0,maxTotal=0;
    for(int sense:{13,25,100,180})
    for(unsigned slots:{1u,5u,45u,250u,4000u})
    for(uint32_t delay:{1000u,2999u,3000u,51016u,65279u,65280u,200000u})
    for(uint16_t phase:{1000u,10000u,42000u})
    for(bool skip:{false,true})for(bool mid:{false,true}){
        TCNT1=TIFR1=OCR1A=stepperWait=0;
        reset();
        assert(offset.setPersistentOffset({0,0},sense,SCALE));
        activate(192,true);
        z.setMotorReference(192);physicalZ=192;
        recalculateZCompensation();
        int old=z.correctionTarget();
        assert(old==offset.effectiveSteps()&&old>0&&old<=230);
        for(int i=0;i<old;++i){
            TCNT1=40000;
            ZMotion::accountCompare(60000);
            serveZ(false);
        }
        assert(z.correctionSettledLocked()&&physicalZ==192+old);
        baseStep();--segment.stepsRemaining;leaveSlot();visits=0;
        finishMotion();
        assert(!visits&&Printer::senseOffsetMinimum.resetPending());
        Commands::serviceStrainGauge();
        nextXY(slots);
        assert(!offset.effectiveSteps()&&z.correctionTarget()==old);
        recalculateZCompensation();
        assert(!z.correctionTarget()&&Printer::needsCMPwait()&&!z.correctionDelaysQueue());
        // Artificial carry-in for the first vector only. A pending
        // compare must never be treated as permission to pulse.
        TIFR1=_BV(OCF1A);
        serveZ(true);
        assert(physicalZ==192+old&&"pending flag admitted");
        if(skip)ZMotion::observeTopWrite();
        TIFR1=0;
        OCR1A=65279;
        stepperWait=mid?100000:0;
        uint32_t now=0,last=0;
        unsigned left=unsigned(old),used=0,nominal=0,ticks=0;
        const unsigned atEntry=active+between;
        bool startedIdle=false;
        while(left){
            assert(++ticks<100000&&"no progress");
            uint32_t interval=uint32_t(OCR1A)+1;
            assert(interval<=65280);
            now+=interval;
            ZMotion::accountCompare(OCR1A);
            OCR1A=61000;ZMotion::observeTopWrite();
            const uint32_t remaining=stepperWait;
            const bool busy=nominal<slots;
            const int32_t before=physicalZ;
            const auto prior=segment.stepsRemaining;
            TCNT1=phase;
            if(remaining){
                serveZ(true);
                assert(prior==segment.stepsRemaining);
            }else if(busy){
                baseStep();serveZ(false);
                ++nominal;--segment.stepsRemaining;
                if(nominal==slots)leaveSlot();
            }else serveZ(false);
            if(!busy&&!startedIdle){mixed+=active+between>atEntry;startedIdle=true;}
            assert(!zPulse&&physicalZ==z.motorSteps());
            if(physicalZ!=before){
                assert(physicalZ==before-1);
                const uint32_t t=now+phase;
                uint32_t gap=t-last;
                if(last){
                    assert(gap>=6002&&gap<=158797&&"cadence violated");
                    if(gap>maxGap)maxGap=gap;
                }else {
                    assert(gap<=130815+158797&&"first pulse late");
                    if(gap>maxFirst)maxFirst=gap;
                }
                last=t;
                if(!busy)++idle;
                else if(remaining)++between;
                else ++active;
                ++used;--left;
            }else{
                ++blocked;
                assert(now+phase-last<(last?158797u:130815u+158797u)&&"missed service");
            }
            assert(physicalZ==192+int32_t(left));
            assert(z.correctionSettledLocked()==!left);
            assert(Printer::needsCMPwait()==bool(left));
            uint32_t top=remaining?remaining-1:(nominal<slots?delay:3000);
            TCNT1=phase+200;
            {
                InterruptProtectedBlock lock;
                setMotionTimer(top,remaining!=0);
            }
            assert(OCR1A>=TCNT1+128&&OCR1A<=65279&&"wrong compare");
            assert(uint32_t(stepperWait)==(top>OCR1A?top-OCR1A:0U)&&"wrong remainder");
        }
        assert(last<=130815+158797*used);
        if(last>maxTotal)maxTotal=last;
        if(nominal<slots)leaveSlot();
        assert(physicalZ==192&&z.nominalSteps()==192&&!z.correctionTarget());
        ++cases;
    }
    assert(cases==1680&&active==37936&&between==48681&&idle==84323);
    assert(mixed==703&&blocked==182244);
    assert(maxFirst==198298&&maxGap==90017&&maxTotal==10992015);
    std::printf("cases %u nominal %u between %u idle %u mixed %u deferred %u first %u gap %u total %u\n",
                cases,active,between,idle,mixed,blocked,maxFirst,maxGap,maxTotal);
}
'''


def source(fw):
    cpp,files=follow.source(fw)
    src=fw/'Repetier'
    steps=(src/'StepExecutor.cpp').read_text()
    hal=(src/'HAL.cpp').read_text()
    z=(src/'ZMotion.cpp').read_text()
    assert 'static uint8_t compensationCountdown=62;' in hal
    assert 'if (!advanceEnabled_) return pendingSteps_ == 0;' in (src/'ExtrusionOutput.h').read_text()
    def cut(s,a,b):return s[s.index(a):s.index(b,s.index(a))]
    def replace(old,new):
        nonlocal cpp
        assert cpp.count(old)==1,old
        cpp=cpp.replace(old,new)
    replace('#include "ZMotion.h"',REG)
    files['fresh-z.inc']='#define __AVR__ 1\n'+cut(z,'void ZMotion::configureTravel(','bool ZMotion::balanceOpposingCorrection(')+'\n#undef __AVR__\n'
    replace('static void serviceCorrectionBetweenSlots();','static uint32_t correctionDeadline(); static void serviceCorrectionBetweenSlots();')
    extra=cut(steps,'uint32_t __attribute__((noinline)) StepExecutor::correctionDeadline()', 'void StepExecutor::serviceCorrectionBetweenSlots()')
    extra+='\nnamespace HAL {static void forbidInterrupts(){assert(!interruptsEnabled);}}\n'
    extra+=cut(hal,'static inline __attribute__((always_inline)) uint16_t setTimer(', 'void HAL::discardMotionWaitLocked()')
    extra+=cut(hal,'#include "CompareDeadline.h"','ISR(TIMER1_COMPA_vect)')
    replace('int main(int argc,char** argv){',extra+MODEL+'\nint main(int argc,char** argv){\n    if(argc==2&&!std::strcmp(argv[1],"timed")){timed();return 0;}')
    return cpp,files


def host(fw):
    cpp,files=source(fw)
    with TemporaryDirectory() as temp:
        b=Path(temp)
        for k,v in files.items():(b/k).write_text(v)
        f=b/'clock.cpp';exe=b/'clock'
        def check(text):
            f.write_text(text)
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(b),'-I',str(fw/'Repetier'),
                            str(f),'-o',str(exe)],check=True)
            return subprocess.run([str(exe),'timed'],capture_output=True,timeout=60,cwd=b)
        res=check(cpp)
        assert not res.returncode,res.stderr.decode()
        print(res.stdout.decode(),end='')
        for old,new,why in [('ZMotion::accountCompare(OCR1A);','',b'missed service'),
                            ('stepperWait = CompareDeadline::remaining(delay, actual, TIFR1 & _BV(OCF1A));',
                             'stepperWait = 1+CompareDeadline::remaining(delay, actual, TIFR1 & _BV(OCF1A));',b'wrong remainder'),
                            ('                serveZ(true);\n                assert(prior', '                assert(prior',b'missed service')]:
            assert cpp.count(old)==1
            bad=check(cpp.replace(old,new))
            assert bad.returncode!=0 and why in bad.stderr,bad.stderr
        print('negative controls rejected',3)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    fw,oa,on,fa,fn=map(Path,sys.argv[1:])
    follow.drain.stream.bind_pair((oa,on),(fa,fn))
    follow.drain.source_check(fw,fa)
    idle.sources(fa)
    idle.h.demand(Namespace(arduino=fa,native_zip=fn))
    idle.h.check_remaining()
    host(fw)
    print('releaseProof=False')
