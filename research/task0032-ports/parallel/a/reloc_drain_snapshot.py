"""Model retirement after the coordinate read but before mesh publication.
Arguments: exact 64cd6eef checkout and both old/final archive pairs.
"""
from pathlib import Path
import os
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import reloc_drain_variation as drain

TEST=r'''
static void correctionStep() {
    InterruptProtectedBlock lock;
    assert(Printer::zMotion.stepCorrection());
    ZMotion::finishPulse();
}

void Commands::checkForPeriodicalActions(FirmwareState state) {
    assert(!depth && Printer::inactivity.waitActive());
    assert(state==Processing && ++pumps<40);
    if (PrintLine::queued) {
        assert(pumps==1);
        carry=true;
        recalculateZCompensation();
        assert(!carry && !PrintLine::queued && !depth);
        middle=Printer::zMotion.correctionTarget();
    } else {
        assert(Printer::needsCMPwait());
        correctionStep();
    }
}

int main() {
    const uint16_t grid[]={15,35,30,50,0,1,8,9};
    assert(workingMesh.begin({1,2,2,{0,0}}));
    for(unsigned i=0;i<8;++i)assert(workingMesh.word(i,grid[i]));
    assert(workingMesh.finish());
    workingMesh.publishVerifiedGeometry(1);
    auto& z=Printer::zMotion;
    z.configureTravel(ZAXIS_STEPS_PER_MM,Z_MAX_LENGTH);
    z.setHomed(true);
    z.enableCompensation();
    unsigned tests=0,under=0,worst=0;
    for(int oldX:{2285,5332,5333}) for(int snapX:{2285,5332,5333})
      for(int endX:{2285,5332,5333}) {
        z.clearScanAndCorrection();z.setNominalSteps(256);z.setMotorReference(256);
        Printer::xyMotion.x=oldX;
        recalculateZCompensation();
        while(Printer::needsCMPwait())correctionStep();
        assert(z.correctionSettledLocked());
        const int before=z.correctionTarget();
        const int expected=getZMeshDepth(endX,0);
        const int interim=getZMeshDepth(snapX,0);
        endpoint=endX;
        Printer::xyMotion.x=snapX;
        PrintLine::queued=true;
        pumps=pulses=publications=0;
        finishMotion();
        assert(!depth&&!Printer::inactivity.waitActive()&&!Printer::needsCMPwait());
        assert(!PrintLine::queued&&publications>=2&&middle==interim);
        assert(z.nominalSteps()==256&&z.motorSteps()==256+expected);
        assert(z.correctionSettledLocked()&&z.correctionTarget()==expected);
        const unsigned shortPath=std::abs(expected-before);
        const unsigned path=std::abs(middle-before)+std::abs(expected-middle);
        assert(pulses==path&&pumps==1+pulses);
        if(pulses>shortPath)++under;
        if(pulses>worst)worst=pulses;
        if(oldX==5332&&snapX==5333&&endX==5332) {
            assert(before==-7&&middle==-8&&expected==-7&&pulses==2&&!shortPath);
            std::printf("same endpoint %d via %d to %d pulses %u old bound %u\n",
                        before,middle,expected,pulses,shortPath);
        }
        ++tests;
    }
    assert(tests==27&&under>0);
    std::printf("snapshot cases %u understated %u max-pulses %u\n",tests,under,worst);
}
'''


def host(fw):
    src=fw/'Repetier'
    cpp=runpy.run_path(str(fw/'tests/m400-compensation.py'))['replay'](src)
    cpp=cpp[:cpp.index('static int32_t endpoint;')]+TEST
    routine='void recalculateZCompensation(void) {'
    marker='        const auto& layers = Printer::layers;'
    assert cpp.count(marker)==cpp.count(routine)==1
    cpp=cpp.replace(routine,'#include <cstdlib>\nstatic int endpoint, middle; static bool carry;\n'+routine)
    hook='''        if(carry){
            assert(!depth&&PrintLine::queued);
            InterruptProtectedBlock lock;
            Printer::xyMotion.x=endpoint;
            PrintLine::queued=false;
            carry=false;
        }
'''
    cpp=cpp.replace(marker,hook+marker)
    with TemporaryDirectory() as b:
        p=Path(b)/'test.cpp';exe=Path(b)/'test'
        def probe(s):
            p.write_text(s)
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all',
                            '-D__AVR_ATmega2560__','-DMOTHERBOARD=DEVICE_TYPE_RF2000','-DNUM_EXTRUDER=1',
                            '-I',str(src),str(p),'-o',str(exe)],check=True)
            return subprocess.run([str(exe)],capture_output=True,timeout=10)
        good=probe(cpp)
        assert not good.returncode,good.stderr
        print(good.stdout.decode(),end='')
        for mutant in (cpp.replace('pulses==path&&','pulses==shortPath&&pulses==path&&'),
                       cpp.replace('        recalculateZCompensation();\n        if (!Printer::needsCMPwait())',
                                   '        if (!Printer::needsCMPwait())')):
            bad=probe(mutant)
            assert bad.returncode and b'Assertion' in bad.stderr,bad.stderr
        print('negative controls 2 rejected')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    fw,oa,on,fa,fn=map(Path,sys.argv[1:])
    drain.stream.bind_pair((oa,on),(fa,fn))
    drain.source_check(fw,fa)
    host(fw)
    print('releaseProof=False')
