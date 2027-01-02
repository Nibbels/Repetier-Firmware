"""X44 host. Execute the Lower -> M400 -> next XY hand-off using firmware bodies.
Arguments: exact 64cd6eef checkout and 3006, 1442, 3007, 1443.
"""
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import reloc_drain_variation as drain

TEST=r'''
static unsigned visits;
static void leaveSlot(){
    InterruptProtectedBlock lock;
    PrintLine::selectForFixture(nullptr);
    moving=false;
}
static void serveZ(bool between){
    InterruptProtectedBlock lock;
    if(between)StepExecutor::serviceCorrectionBetweenSlots();
    else StepExecutor::stepSlowedZCompensation();
    assert(!zPulse);
}
void Commands::checkForPeriodicalActions(FirmwareState state){
    // No new nominal movement. Supply one eligible correction call per visit.
    assert(state==Processing&&Printer::inactivity.waitActive()&&++visits<500);
    serveZ(false);
    Commands::serviceStrainGauge();
}
static void nextXY(unsigned steps){
    assert(steps>0);
    segment=PrintLine{};
    segment.delta[X_AXIS]=segment.delta[E_AXIS]=segment.stepsRemaining=int32_t(steps);
    {
        InterruptProtectedBlock lock;
        assert(Printer::senseOffsetMinimum.publish(segment,192,true,false,true,SCALE));
        PrintLine::selectForFixture(&segment);moving=true;
    }
    StepExecutor::initializeQueuedPath(segment);
}
static void follow(){
    static_assert(fixedZMicrosteps==16,"RF2000");
    auto& z=Printer::zMotion;
    auto& minimum=Printer::senseOffsetMinimum;
    auto& offset=Printer::zOffset;
    unsigned cases=0,stale=0,preempt=0,learned=0;
    int maximum=0,model=0;
    for(int sense:{0,13,25,100,180})for(int shape:{-8,0,9})
    for(bool tickBefore:{false,true})for(unsigned before:{0u,1u,23u,80u})
    for(bool between:{false,true})for(unsigned avail:{1u,5u,45u,250u}){
        reset();
        // Real learning from supplied ADC samples in the 13 um case.
        if(sense==13){decisions(1);assert(offset.senseMicrometers()==13);++learned;}
        else assert(offset.setPersistentOffset({0,0},sense,SCALE));
        meshShape=shape;
        // The fixture supplies the already executed transition 256 -> 192.
        // Match motor and nominal references without disturbing applied CMP.
        activate(192,true);
        assert(minimum.minimumHeight()==192&&minimum.resetPending());
        recalculateZCompensation();settleZ();
        z.setMotorReference(192+z.correctionTarget());physicalZ=z.motorSteps();
        baseStep();--segment.stepsRemaining;assert(!segment.stepsRemaining);leaveSlot();
        assert(!Printer::extrusionOutput.pendingSteps());
        visits=0;
        finishMotion();
        const int old=z.correctionTarget();
        const int senseSteps=offset.effectiveSteps();
        assert(!visits&&minimum.resetPending()&&z.correctionSettledLocked());
        assert(physicalZ==192+old&&offset.senseMicrometers()==sense);
        // Order in the ordinary Processing pump immediately following M400.
        if(tickBefore)recalculateZCompensation();
        Commands::serviceStrainGauge();
        assert(!minimum.resetPending()&&!offset.senseMicrometers()&&!offset.effectiveSteps());
        assert(z.correctionTarget()==old&&z.correctionSettledLocked());
        // The queued XY continuation may be selected before the next tick.
        if(before){
            nextXY(before+avail);
            for(unsigned k=0;k<before;++k){baseStep();serveZ(between);--segment.stepsRemaining;}
            assert(physicalZ==192+old);
            if(senseSteps)++stale;
        }
        recalculateZCompensation();
        const int target=z.correctionTarget();
        assert(old-target==senseSteps&&"missing new offset at publication");
        assert(Printer::needsCMPwait()==bool(senseSteps));
        assert(!z.correctionDelaysQueue()&&"small correction wrongly held queue");
        if(!before){nextXY(before+avail);}
        if(sense==13)model=senseSteps;
        const unsigned count=unsigned(senseSteps);
        assert(!minimum.resetPending()&&unsigned(segment.stepsRemaining)==avail);
        const unsigned active=avail;
        for(unsigned i=0;i<active;++i){
            baseStep();serveZ(between);--segment.stepsRemaining;
            const int moved=int(i<count?i+1:count);
            assert(physicalZ==192+old-moved&&z.motorSteps()==physicalZ&&"wrong delivery");
        }
        // Supply retirement at the chosen point and hand any residual to
        // the idle service via another real M400. No other updates.
        assert(!segment.stepsRemaining);leaveSlot();visits=0;
        if(active<count)++preempt;
        finishMotion();
        assert(visits==(active<count?count-active:0));
        assert(!Printer::needsCMPwait()&&z.correctionSettledLocked());
        assert(z.nominalSteps()==192&&physicalZ==192+target&&physicalZ==z.motorSteps());
        assert(!offset.senseMicrometers()&&!minimum.resetPending()&&!zPulse&&interruptsEnabled);
        if(senseSteps>maximum)maximum=senseSteps;
        ++cases;
    }
    assert(cases==960&&stale==576&&preempt&&learned==192);
    std::printf("follow %u learned %u active-before-update %u residual %u max-pulses %d learned-steps %d\n",
                cases,learned,stale,preempt,maximum,model);
}
'''


def source(fw):
    tests=fw/'tests';src=fw/'Repetier'
    helper=runpy.run_path(str(tests/'task0043-fresh-runtime.py'))
    files=helper['fragments'](tests,src)
    section=helper['section'];replace=helper['replace']
    raw=lambda name:(src/name).read_text()
    assert '#define ZAXIS_STEPS_PER_MM float(80 * fixedZMicrosteps)' in raw('RFx000Defaults.h')
    cpp=(tests/'task0043-fresh-runtime.cpp').read_text()
    for old,new in [
        ('#include "Constants.h"','#include "Constants.h"\n#include "MachineInactivity.h"\nconstexpr int SCALE=80*fixedZMicrosteps;'),
        ('friend class FirstModelLayer;', 'friend class FirstModelLayer; friend struct StepExecutor;'),
        ('static void selectForFixture','static bool hasLines(){return queue.current;}\n    static void selectForFixture'),
        ('ZMotion zMotion{100};','ZMotion zMotion{SCALE};'),
        ('PrintLayers layers{100};','PrintLayers layers{SCALE};'),
        ('return 100.0f;', 'return SCALE;'),
        ('bool machineFaulted()', 'bool stopBraking(){return false;} bool machineFaulted()'),
        ('struct Pause {','MachineInactivity inactivity; bool isAxisHomed(uint8_t a){assert(a==Z_AXIS);return zMotion.isHomed();} bool needsCMPwait();\nstruct MotorWake{bool readyFor(int mask){assert(mask==4);return true;}}motorWake;\nstruct Pause {bool isPaused(){return !ready;}'),
        ('static void initializeQueuedPath(PrintLine&);','''static void initializeQueuedPath(PrintLine&);
    static bool ensureMotorsReady(int){assert(false);return false;}
    static void stepSlowedZCompensation();
    static void serviceCorrectionBetweenSlots();'''),
        ('struct Commands {static void serviceStrainGauge();};','''enum FirmwareState {Processing,Paused};
struct Commands {static void serviceStrainGauge();
    enum class MotionWait { QueueAndZ, AllOutputs };
    enum class PauseWait { Resume, Cancel };
    static bool waitForMotion(MotionWait motion, PauseWait pause);
    static void checkForPeriodicalActions(FirmwareState state);
};'''),
        ('int32_t height=20,bool oneStep','int32_t height=256,bool oneStep'),
        ('segment,height,true,false,true,100','segment,height,true,false,true,SCALE'),
        ('new(&Printer::zMotion)ZMotion{100}', 'new(&Printer::zMotion)ZMotion{SCALE}'),
        ('Printer::zMotion.configureTravel(100,100)', 'Printer::zMotion.configureTravel(SCALE,100)')]:
        cpp=replace(cpp,old,new)
    steps=raw('StepExecutor.cpp')
    extra='\n'.join([
        section(raw('Printer.cpp'),'bool Printer::needsCMPwait(', 'void Printer::beginSenseOffsetSelection()'),
        section(raw('Commands.cpp'),'void MachineInactivity::WaitOwner::admit()', 'void Commands::printCurrentPosition()'),
        section(raw('GCodeMotion.cpp'),'void finishMotion()', 'void setManualZOffset('),
        'using Printer::motorWake;',
        section(steps,'void StepExecutor::stepSlowedZCompensation()', '#ifdef __AVR__'),
        section(steps,'static bool cmpBetweenSlotsAllowed(', 'uint32_t __attribute__((noinline)) StepExecutor::correctionDeadline()'),
        section(steps,'void StepExecutor::serviceCorrectionBetweenSlots()', '#endif'),
        TEST])
    cpp=replace(cpp,'int main(int argc,char** argv){',extra+'\nint main(int argc,char** argv){\n    if(argc==2&&!std::strcmp(argv[1],"follow")){follow();return 0;}')
    return cpp,files


def host(fw):
    cpp,files=source(fw)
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
        for old,new,why in [('recalculateZCompensation();\n        const int target=z.correctionTarget();',
                             'const int target=z.correctionTarget();',b'missing new offset'),
                            ('if(between)StepExecutor::serviceCorrectionBetweenSlots();',
                             'if(between){}',b'wrong delivery'),
                            ('if(active<count)++preempt;\n        finishMotion();',
                             'if(active<count)++preempt;',b'visits==')]:
            assert cpp.count(old)==1
            bad=check(cpp.replace(old,new))
            assert bad.returncode!=0 and why in bad.stderr,bad.stderr
        print('negative controls rejected',3)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    fw,oa,on,fa,fn=map(Path,sys.argv[1:])
    drain.stream.bind_pair((oa,on),(fa,fn))
    drain.source_check(fw,fa)
    host(fw)
    print('releaseProof=False')
