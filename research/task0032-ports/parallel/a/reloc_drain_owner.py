"""Actual foreground SenseOffset owner after modeled queue retirement.

Arguments: exact selected source checkout, old A/N, final A/N.
Real source fragments in the existing task0043-fresh-runtime host.
The fixture supplies queue active/rate transition, not AVR scheduling.
"""
from pathlib import Path
import runpy
import subprocess
import sys
import os
from tempfile import TemporaryDirectory

import reloc_drain_variation as drain

TEST=r'''
static void retireFixture(){
    InterruptProtectedBlock lock;
    PrintLine::selectForFixture(nullptr);
    moving=false;
}
static void drainOwner(){
    unsigned count=0;
    // Leave an already learned offset intact: no new eligible context.
    for(unsigned history:{0u,1u,5u,9u}){
        reset();decisions(1);
        assert(Printer::zOffset.senseMicrometers()==13);
        while(acceptedConversions<10+history)tick();
        const auto n=completedDecisions, a=acceptedConversions;
        retireFixture();
        for(unsigned i=0;i<2500;++i)tick(false);
        assert(completedDecisions==n&&acceptedConversions==a);
        assert(Printer::zOffset.senseMicrometers()==13);
        assert(Printer::zMotion.correctionSettledLocked());
        ++count;
    }
    // Real owner consumes a Lower produced before retirement, exactly
    // once. Subsequent thermally valid publications cannot learn.
    for(unsigned history:{0u,1u,5u,9u}){
        reset();decisions(1);
        while(acceptedConversions<10+history)tick();
        assert(Printer::zOffset.senseMicrometers()==13);
        activate(15);assert(Printer::senseOffsetMinimum.resetPending());
        retireFixture();
        const auto a=acceptedConversions,n=completedDecisions;
        Commands::serviceStrainGauge();
        assert(!Printer::senseOffsetMinimum.resetPending());
        assert(Printer::zOffset.senseMicrometers()==0);
        recalculateZCompensation();settleZ();
        for(unsigned i=0;i<2500;++i)tick(false);
        assert(!Printer::senseOffsetMinimum.resetPending());
        assert(Printer::zOffset.senseMicrometers()==0);
        assert(completedDecisions==n&&acceptedConversions==a);
        assert(Printer::zMotion.correctionSettledLocked());
        ++count;
    }
    // Retire only at the last publication lock, with the old positive
    // observation still authorized. The final queued-motion guard
    // must independently inhibit the prepared increment.
    reset();while(acceptedConversions<9)tick();
    duringScale=+[]{beforeLock=+[]{
        PrintLine::selectForFixture(nullptr);moving=false;
        assert(Printer::senseOffsetControl.serviceCleanLocked()
               &&Printer::senseOffsetControl.positiveStepsLocked());
    };};
    decisions(1);
    assert(!Printer::zOffset.senseMicrometers()&&"retired queue allowed prepared increment");
    for(unsigned i=0;i<2500;++i)tick(false);
    assert(!Printer::zOffset.senseMicrometers()&&completedDecisions==1);
    ++count;
    assert(count==9&&interruptsEnabled&&!zPulse);
    std::printf("retired foreground cases %u incl final commit cut; PASS\n",count);
}
'''

def host(fw):
    tests=fw/'tests';src=fw/'Repetier'
    helper=runpy.run_path(str(tests/'task0043-fresh-runtime.py'))
    files=helper['fragments'](tests,src)
    cpp=(tests/'task0043-fresh-runtime.cpp').read_text()
    old='int main(int argc,char** argv){'
    assert cpp.count(old)==1
    cpp=cpp.replace(old,TEST+old)
    old='    assert(argc==1);basicGainAndFreshness();'
    assert cpp.count(old)==1
    # Retain the existing references to all fixture tests; dispatch a
    # separate argument for our witness without disabling their build.
    cpp=cpp.replace('    if(argc==2){', '    if(argc==2&&!std::strcmp(argv[1],"drain-owner")){drainOwner();return 0;}\n    if(argc==2){',1)
    with TemporaryDirectory() as temp:
        b=Path(temp)
        for k,v in files.items():(b/k).write_text(v)
        f=b/'fixture.cpp';f.write_text(cpp)
        exe=b/'fixture'
        def compile_run():
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(b),'-I',str(src),
                            str(f),'-o',str(exe)],check=True)
            return subprocess.run([str(exe),'drain-owner'],capture_output=True,timeout=30)
        good=compile_run()
        assert good.returncode==0,good.stderr.decode()
        print(good.stdout.decode(),end='')
        # Mutation isolated to the last commit test. Disable only
        # the final queued-rate guard, not the context checks.
        fragment=b/'fresh-service.inc'
        s=fragment.read_text();guard='&& StepExecutor::queuedMotionMoving()) {'
        assert s.count(guard)==1
        fragment.write_text(s.replace(guard,') {'))
        bad=compile_run()
        assert bad.returncode!=0 and b'retired queue allowed prepared increment' in bad.stderr,bad.stderr
        print('negative control rejected')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    fw,oa,on,fa,fn=map(Path,sys.argv[1:])
    drain.stream.bind_pair((oa,on),(fa,fn))
    drain.source_check(fw,fa)
    host(fw)
    print('releaseProof=False')
