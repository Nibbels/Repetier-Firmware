"""Finite Z/E work after queue retirement, exact selected source,
paired archive identity and host endpoint/reset controls (not AVR timing).

Arguments: exact 64cd6eef checkout, old A/N and final A/N.
"""
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys
import os
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import reloc_reg_stream as stream

BUILD='64cd6eefc3847c3d96bcda732c37d0db136f45ec'
FILES='MoveQueue.h StepExecutor.cpp PressureFeatures.cpp SenseOffsetMinimum.h SenseOffsetControl.h ZOffset.h BedMesh.cpp PrintLayers.h Commands.cpp GCodeMotion.cpp GCodeInput.cpp HAL.cpp ExtrusionOutput.h ZMotion.cpp ZMotion.h BedCompensation.h BedMeshInterpolation.h BedMeshState.h BedMeshProfile.h Printer.cpp'.split()
TEST=r'''
#include <cstdlib>
static unsigned resetAt;
static bool pendingReset, earlyPublication;
static unsigned cleared;
static int32_t lowTarget;
static void correctionStep() {
    InterruptProtectedBlock lock;
    auto& z=Printer::zMotion;
    const auto old=z.motorSteps();
    const auto target=z.nominalSteps()+z.correctionTarget();
    assert(z.stepCorrection());
    ZMotion::finishPulse();
    assert(std::abs(z.motorSteps()-target)+1==std::abs(old-target));
}
void Commands::checkForPeriodicalActions(FirmwareState state) {
    assert(!depth && Printer::inactivity.waitActive());
    assert(state==Processing && ++pumps<2500);
    if(Printer::needsCMPwait()) correctionStep();
    // Model only the delivery of the single previously pending Lower.
    // The actual foreground owner and commit predicates are checked
    // separately; do not model another eligible moving observation.
    if(pendingReset && pumps==resetAt) {
        const auto scale=Printer::stepsPerMm(Z_AXIS);
        assert(Printer::zOffset.clearSenseOffset(scale));
        pendingReset=false;
        ++cleared;
        if(earlyPublication) recalculateZCompensation();
    }
}

int main() {
    const uint16_t grid[]={15,35,30,50,0,1,8,9};
    assert(workingMesh.begin({1,2,2,{0,0}}));
    for(unsigned i=0;i<8;++i)assert(workingMesh.word(i,grid[i]));
    assert(workingMesh.finish());
    workingMesh.publishVerifiedGeometry(1);
    assert(getZMeshDepth(5332,0)==-7 && getZMeshDepth(5333,0)==-8);
    auto& z=Printer::zMotion;
    z.configureTravel(ZAXIS_STEPS_PER_MM,Z_MAX_LENGTH);
    z.setHomed(true);
    z.enableCompensation();
    PrintLine::queued=false;
    const float scale=Printer::stepsPerMm(Z_AXIS);
    unsigned tests=0,consumed=0,outstanding=0,maximumPulses=0;
    for(int oldX:{2285,5333}) for(int newX:{2285,5333})
      for(int sense:{0,1,25,100,180,300})
        for(unsigned at:{1u,2u,7u,8u,9u,999u}) for(bool early:{false,true}) {
        z.clearScanAndCorrection();
        z.setNominalSteps(1024);
        z.setMotorReference(1024);
        Gpio::upper=false;
        Printer::xyMotion.x=newX;
        // Discover the actual two possible endpoint targets using real
        // geometry and ZOffset. Then restore the original state before
        // executing the barrier.
        assert(Printer::zOffset.setPersistentOffset({0,0},0,scale));
        recalculateZCompensation();
        lowTarget=z.correctionTarget();
        assert(Printer::zOffset.setPersistentOffset({0,0},sense,scale));
        recalculateZCompensation();
        const int32_t withSense=z.correctionTarget();
        Printer::xyMotion.x=oldX;
        recalculateZCompensation();
        const int32_t oldTarget=z.correctionTarget();
        unsigned setup=0;
        while(Printer::needsCMPwait()){assert(++setup<2000);correctionStep();}
        assert(z.correctionSettledLocked());
        const int32_t applied=z.motorSteps()-z.nominalSteps();
        Printer::xyMotion.x=newX;
        const unsigned work=unsigned(std::abs(oldTarget-applied)+std::abs(withSense-oldTarget)+std::abs(lowTarget-withSense));
        resetAt=at;earlyPublication=early;pendingReset=true;
        const auto publicationBefore=publications;
        pumps=pulses=cleared=0;
        finishMotion();
        assert(!depth&&!Printer::inactivity.waitActive()&&!Printer::needsCMPwait());
        assert(z.nominalSteps()==1024 && z.correctionSettledLocked());
        assert(z.correctionTarget()==(pendingReset?withSense:lowTarget));
        assert(z.motorSteps()==1024+z.correctionTarget());
        assert(pulses<=work&&cleared<=1&&publications>publicationBefore);
        if(pulses>maximumPulses)maximumPulses=pulses;
        if(pendingReset){assert(!cleared);++outstanding;}
        else{assert(cleared==1&&Printer::zOffset.senseMicrometers()==0);++consumed;}
        ++tests;
    }
    assert(tests==288&&consumed&&outstanding);
    std::printf("endpoint/reset host cases %u consumed %u still-pending %u max-pulses %u\n",
                tests,consumed,outstanding,maximumPulses);
}
'''


def source_check(fw,archive):
    assert subprocess.check_output(['git','-C',str(fw),'rev-parse','HEAD'],text=True).strip()==BUILD
    assert not subprocess.check_output(['git','-C',str(fw),'status','--porcelain','--untracked-files=no'])
    src=fw/'Repetier'
    data={}
    with ZipFile(archive) as z:
        for name in FILES:
            p=src/name
            first,body=z.read('RF2000-X44/build/sketch/'+name).split(b'\n',1)
            assert first.startswith(b'#line 1 ') and body==p.read_bytes(),name
            data[name]=body.decode()
    # Read the actual owners and guards; in particular queue count
    # zero is not inferred from queuedRate alone.
    assert 'active_ = nullptr;\n        --count_;' in data['MoveQueue.h']
    assert 'return PrintLine::queue.active() && directionOwner==DirectionOwner::Queued && queuedRate;' in data['StepExecutor.cpp']
    assert data['SenseOffsetMinimum.h'].count('resetPending_=true')==1
    assert 'minimum_=executedZ;resetPending_=true;return Change::Lower;' in data['SenseOffsetMinimum.h']
    assert 'const bool lower = !controller.offsetEditingLocked() && Printer::senseOffsetMinimum.takeResetLocked();' in data['PressureFeatures.cpp']
    assert '&& StepExecutor::queuedMotionMoving()) {' in data['PressureFeatures.cpp']
    assert 'offset.applySenseIncrement(increment);' in data['PressureFeatures.cpp']
    assert 'Printer::zOffset.clearSenseOffset(Printer::stepsPerMm(Z_AXIS));' in data['PressureFeatures.cpp']
    assert 'return publish(saved_, 0, stepsPerMm);' in data['ZOffset.h']
    assert 'appliedCorrection_ += direction;' in data['ZMotion.cpp']
    assert 'const int8_t direction = pending > 0 ? 1 : -1;' in data['ZMotion.cpp']
    assert 'const int16_t remaining = pending - direction;' in data['HAL.cpp']
    assert 'Extruder::timedStep(pendingSteps_, remaining);' in data['HAL.cpp']
    assert data['ExtrusionOutput.h'].count('setLeadSteps(0);')==2
    assert 'if (!PrintLine::hasActiveQueuedMove()) {' in data['HAL.cpp']
    assert 'Printer::extrusionOutput.onIdleTick();' in data['HAL.cpp']
    assert 'while (Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume))' in data['GCodeMotion.cpp']
    assert 'if (!Printer::needsCMPwait())\n            return;' in data['GCodeMotion.cpp']
    digest=sha256(b''.join(sha256(data[name].encode()).digest() for name in FILES)).hexdigest()
    print('source',BUILD,len(FILES),digest)


def e_arithmetic():
    # Until release, service moves p towards 0. The lead can be
    # released once, before or after any prefix of this service.
    # After release, only movement towards 0 is possible.
    values=list(range(-20,21))+[-32767,-32766,-16384,16384,32766,32767]
    leads=list(range(21))+[16382,16383]
    tests=0;worst=0
    for p in values:
        for h in leads:
            if not -32767<=p-h<=16384:continue
            for emitted in set(range(min(abs(p),24)+1))|{abs(p)//2,abs(p)}:
                direction=(p>0)-(p<0)
                q=p-emitted*direction-h
                assert -32767<=q<=16384
                count=emitted+abs(q)
                assert count<=abs(p)+h<=49150
                assert emitted*direction+q==p-h
                tests+=1;worst=max(worst,count)
    # Opposing step before release: the signed output can be right
    # while the count of physical pulses is larger than |p-h|.
    p=h=1;assert abs(p)+abs(-h)==2>abs(p-h)
    assert 32767+16383==49150
    print('debt arithmetic',tests,'max checked pulses',worst,'bound',49150)


def host(fw):
    model=runpy.run_path(str(fw/'tests/m400-compensation.py'))
    src=fw/'Repetier'
    cpp=model['replay'](src)
    old='void targetPublishedLocked(int32_t offset) { assert(depth == 1 && !offset); ++publications; }'
    assert cpp.count(old)==1
    cpp=cpp.replace(old,'void targetPublishedLocked(int32_t) { assert(depth == 1); ++publications; }')
    at=cpp.index('static int32_t endpoint;')
    cpp=cpp[:at]+TEST
    def compile_run(body,work,name):
        f=work/(name+'.cpp');f.write_text(body);out=work/name
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                        '-fno-sanitize-recover=all','-fsanitize=undefined',
                        '-D__AVR_ATmega2560__','-DMOTHERBOARD=DEVICE_TYPE_RF2000','-DNUM_EXTRUDER=1',
                        '-I',str(src),str(f),'-o',str(out)],check=True)
        return subprocess.run([str(out)],capture_output=True,timeout=10)
    with TemporaryDirectory() as work:
        work=Path(work)
        good=compile_run(cpp,work,'good')
        assert good.returncode==0,good.stderr.decode()
        print(good.stdout.decode(),end='')
        # Negative controls alter the copied host test body only.
        stale='        recalculateZCompensation();\n        if (!Printer::needsCMPwait())'
        assert cpp.count(stale)==1
        reverse='    appliedCorrection_ += direction;'
        assert cpp.count(reverse)==1
        for name,body in [('stale',cpp.replace(stale,'        if (!Printer::needsCMPwait())')),
                          ('reverse',cpp.replace(reverse,'    appliedCorrection_ -= direction;'))]:
            bad=compile_run(body,work,name)
            assert bad.returncode!=0 and b'Assertion' in bad.stderr,(name,bad)
        print('negative controls 2 rejected')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    fw,oa,on,fa,fn=map(Path,sys.argv[1:])
    stream.bind_pair((oa,on),(fa,fn))
    source_check(fw,fa)
    e_arithmetic()
    host(fw)
    print('releaseProof=False')
