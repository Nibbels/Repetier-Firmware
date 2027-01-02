"""X44 host. M400 cancels and renews a reversed E pulse across Z updates.
Arguments: checkout 64cd6eef, then 3006, 1442, 3007, 1443 ZIPs.
"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import reloc_lower_follow as follow
import reloc_drain_bound as bound

DRIVER=r'''
static int physicalE,dir,writes,edges;
struct Extruder {
    TemperatureController tempControl;
    static Extruder* current;
    static void setDirection(bool positive){
        assert(!interruptsEnabled);
        dir=positive?1:-1;++writes;
    }
    static void timedStep(volatile int16_t& pending,int16_t remaining){
        assert(!interruptsEnabled&&pending&&dir==(pending>0?1:-1));
        assert(remaining==pending-dir);
        pending=remaining;physicalE+=dir;++edges;
    }
};
'''
REG=r'''
#include "PhysicalEClock.h"
#define EXTRUDER_OCR target0
static uint8_t target0,TCNT0,TIFR0;
static constexpr uint8_t OCF0A=1;
static bool heaterLeaseFailed;
'''
TEST=r'''
static int cuts,delayZ,shape,pumps,revoked,restored,visits,nominal,second,released;
static bool later;
static void serviceE(){
    InterruptProtectedBlock lock;
    assert(timerMask==1);
    TCNT0=target0;
    Printer::extrusionOutput.serviceTimerCompare();
}
static void workZ(){
    InterruptProtectedBlock lock;
    StepExecutor::stepSlowedZCompensation();
    assert(!zPulse);
}
void Commands::checkForPeriodicalActions(FirmwareState state){
    // One foreground pump. Supply events at its boundary, CMP before DMS.
    assert(state==Processing&&Printer::inactivity.waitActive()&&interruptsEnabled);
    assert(++pumps<1100&&"drain never resumed");
    auto& out=Printer::extrusionOutput;
    const bool waitingZ=Printer::needsCMPwait();
    if(pumps==1){
        assert(!waitingZ&&out.pendingSteps()==-1&&timerMask&&dir==1&&"initial drain");
        // Enter before DIR, after DIR, or after the last reverse step.
        for(int i=0;i<cuts;++i)serviceE();
        assert(writes==1+(cuts>0)&&edges==nominal+1+(cuts==2));
        meshShape=shape;
        recalculateZCompensation();
        assert(Printer::needsCMPwait()&&"missing endpoint");
        Commands::serviceStrainGauge();
        assert(!Printer::senseOffsetMinimum.resetPending()&&!Printer::zOffset.effectiveSteps());
        return;
    }
    if(waitingZ){
        // waitForMotion has taken the cancellation path. Exercise its
        // next COMPA, including the case where DIR is already negative.
        if(timerMask){
            const int p=out.pendingSteps();
            const int before=dir;
            serviceE();
            if(p==-1&&before>0){
                assert(!timerMask&&out.pendingSteps()==-1&&dir==1&&"not revoked");
                ++revoked;
            }else if(p==-1){
                assert(!out.pendingSteps()&&physicalE==nominal&&"lost aligned pulse");
            }
        }
        if(++visits%delayZ==0)workZ();
    }else{
        assert(cuts==0&&out.pendingSteps()==-1&&timerMask&&"missing renewal");
        if(dir==1)++restored;
        if(later&&!second){
            // A second publication between drain and DIR.
            recalculateZCompensation();
            assert(Printer::needsCMPwait()&&"missing second publication");
            ++second;
        }else{
            serviceE();
            if(!out.pendingSteps())++released;
        }
    }
    if(!later&&pumps==2){
        recalculateZCompensation();
        ++second;
    }
    Commands::serviceStrainGauge();
    assert(physicalE+out.nominalBalanceLocked()==nominal&&"lost ledger");
}
static void resume(){
    unsigned count=0,two=0,stopped=0,aligned=0,emitted=0,maxPumps=0;
    for(int period=36;period<=40;++period)for(int distance:{0,1,2})for(bool armed:{false,true})
    for(int offset:{13,25,100,180})for(int mesh:{-8,9})for(int delay:{1,3})
    for(int c:{0,1,2})for(bool late:{false,true}){
        if(c&&late)continue;
        reset();
        auto& out=Printer::extrusionOutput;
        auto& z=Printer::zMotion;
        assert(Printer::zOffset.setPersistentOffset({0,0},offset,SCALE));
        activate(192,true);recalculateZCompensation();settleZ();
        z.setMotorReference(192+z.correctionTarget());physicalZ=z.motorSteps();
        assert(Printer::senseOffsetMinimum.resetPending());
        physicalE=dir=writes=edges=0;timerMask=0;TCNT0=253;target0=uint8_t(TCNT0+distance);
        out.setAdvanceEnabled(true);out.setStepInterval(period);
        baseStep(false);
        nominal=out.nominalBalanceLocked();
        assert(nominal==1||nominal==2);
        {InterruptProtectedBlock lock;out.setLeadSteps(1);}
        for(int guard=0;out.pendingSteps();++guard){assert(guard<6);serviceE();}
        if(!armed){serviceE();assert(!timerMask);target0=uint8_t(TCNT0+distance);}
        assert(physicalE==nominal+1&&writes==1&&out.nominalBalanceLocked()==-1);
        --segment.stepsRemaining;assert(!segment.stepsRemaining);
        {InterruptProtectedBlock lock;PrintLine::selectForFixture(nullptr);moving=false;}
        shape=mesh;cuts=c;delayZ=delay;later=late;
        pumps=revoked=restored=visits=second=released=0;
        finishMotion();
        assert(interruptsEnabled&&!Printer::inactivity.waitActive());
        assert(physicalE==nominal&&edges==nominal+2&&writes==2&&dir==-1&&"wrong E end");
        assert(out.pendingSteps()==0&&!out.nominalBalanceLocked()&&"debt at M400");
        assert(revoked==(!c?1+int(late):0)&&restored==revoked&&"missing reentry");
        assert(second==1&&released==(!c)&&!Printer::needsCMPwait()&&z.correctionSettledLocked());
        assert(physicalZ==z.motorSteps()&&physicalZ==192+z.correctionTarget()&&"wrong Z end");
        if(timerMask)serviceE();
        assert(!timerMask&&physicalE==nominal&&edges==nominal+2);
        if(c==0){++stopped;if(late)++two;}else if(c==1)++aligned;else ++emitted;
        if(unsigned(pumps)>maxPumps)maxPumps=unsigned(pumps);
        ++count;
    }
    assert(count==1920&&two==480&&stopped==960&&aligned==480&&emitted==480);
    std::printf("M400 %u before-DIR %u twice %u after-DIR %u after-step %u max-pumps %u\n",
                count,stopped,two,aligned,emitted,maxPumps);
}
'''


def source(fw):
    cpp,files=follow.source(fw)
    hal=(fw/'Repetier/HAL.cpp').read_text()
    timing=hal[hal.index('namespace {\nconstexpr uint8_t advanceCompareGuard'):hal.index('// Inline the direction path')]
    for old,new in [
        ('struct Extruder {TemperatureController tempControl;static Extruder* current;};',DRIVER),
        ('void ExtrusionOutput::startTimer(int16_t,uint8_t){timerMask=1;}\nvoid ExtrusionOutput::stopTimer(){timerMask=0;}',REG),
        (follow.TEST,timing+TEST),('follow();return 0;', 'resume();return 0;')]:
        assert cpp.count(old)==1,old[:32]
        cpp=cpp.replace(old,new)
    return cpp,files


def host(fw,generate=source):
    cpp,files=generate(fw)
    with TemporaryDirectory() as temp:
        b=Path(temp)
        for k,v in files.items():(b/k).write_text(v)
        f=b/'fixture.cpp';exe=b/'fixture'
        def check(text):
            f.write_text(text)
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(b),'-I',str(fw/'Repetier'),
                            str(f),'-o',str(exe)],check=True)
            return subprocess.run([str(exe),'follow'],capture_output=True,timeout=45,cwd=b)
        res=check(cpp)
        assert not res.returncode,res.stderr.decode()
        print(res.stdout.decode(),end='')
        for old,new,why in [('else\n                    advance.cancelDrain();','else\n                    (void)0;',b'not revoked'),
                            ('settled = advance.drain();','settled = (!timerMask && advance.pendingSteps()) ? false : advance.drain();',b'missing renewal'),
                            ('const int16_t remaining = pending - direction;', 'const int16_t remaining = pending - (direction<0?0:direction);',b'remaining==pending-dir')]:
            assert cpp.count(old)==1
            bad=check(cpp.replace(old,new))
            assert bad.returncode!=0 and why in bad.stderr,bad.stderr
        print('negative controls rejected',3)


def verify(fw,oa,on,fa,fn):
    follow.drain.stream.bind_pair((oa,on),(fa,fn))
    follow.drain.source_check(fw,fa)
    with ZipFile(fa) as z:
        for name in ('MachineInactivity.h','PhysicalEClock.h'):
            assert z.read('RF2000-X44/build/sketch/'+name).split(b'\n',1)[1]==(fw/'Repetier'/name).read_bytes()
    bound.service(fw,fa)
    return fw


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    host(verify(*map(Path,sys.argv[1:])))
    print('releaseProof=False')
