"""Add symmetric queued XY phase and braking cases to the unmodified host runner."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CASES=r'''
static void primaryXY(){
    unsigned lines=0,steps=0;
    for(uint8_t primary:{X_AXIS,Y_AXIS}) for(int sx:{1,-1}) for(int sy:{1,-1})
      for(int n=1;n<=64;++n) for(int secondary=0;secondary<=n;++secondary){
        reset(primary,100);armed=false;Printer::pause.running=true;
        PrintLine m{};m.dir=0;m.flags=0;m.primaryAxis=primary;m.stepsRemaining=n;
        for(uint8_t a:{X_AXIS,Y_AXIS}){
            m.delta[a]=a==primary?n:secondary;
            if(m.delta[a])m.setMoveOfAxis(a);
            positive[a]=(a==X_AXIS?sx:sy)>0;
            if(positive[a] && m.delta[a])m.setPositiveDirectionForAxis(a);
        }
        m.lookahead.accelerationPrim=228570;m.stepProfile.vMax=5000;
        StepExecutor::directionOwner=StepExecutor::DirectionOwner::Queued;
        StepExecutor::queuedPrimarySteps=n;StepExecutor::stepErrors[FOR_QUEUE].start(n);
        queueOccupied=true;Printer::digitCompensation.scale=0;
        {InterruptProtectedBlock lock;HAL::allowInterrupts();assert(StepExecutor::startQueuedEnergy(m));}
        for(int k=1;k<=n;++k){
            {InterruptProtectedBlock lock;assert(StepExecutor::performMove<FOR_QUEUE>(&m));}
            assert(m.stepsRemaining==n-k && queueOccupied==(k<n));
            for(uint8_t a:{X_AXIS,Y_AXIS}){
                const int d=a==primary?n:secondary;
                const int moved=(k*d+(n-1)/2)/n;
                assert(!high[a] && physical[a]==100+(a==X_AXIS?sx:sy)*moved);
                assert(StepExecutor::stepErrors[FOR_QUEUE].value[a]==n/2+moved*n-k*d);
            }
            ++steps;
        }
        ++lines;
    }
    for(bool direct:{false,true})for(bool negative:{false,true})
        for(int at:{1,7,30,70,100,140,159})queueBrakeY(direct,at,negative);
    printf("XY primary phase: %u lines, %u slots, 28 mirrored brakes PASS\n",lines,steps);
}
'''


def run(root,tree,target):
    folder=root/'tools/task0032'
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for file in ('current-direct-energy-replay.py','current-stop-tail-replay.cpp'):
            shutil.copyfile(folder/file,tmp/file)
        name='current-direct-energy-cases.inc'
        cases=(folder/name).read_text()
        brake=cases[cases.index('static void queueBrakeTrial('):]
        brake=brake[:brake.index('\n}')+2]
        mirror=brake.replace('queueBrakeTrial','queueBrakeY').replace('X_AXIS','TEMP_AXIS')
        mirror=mirror.replace('Y_AXIS','X_AXIS').replace('TEMP_AXIS','Y_AXIS')
        marker='static void queueCandidateReplay(){'
        assert cases.count(marker)==1
        (tmp/name).write_text(cases.replace(marker,mirror+'\n'+CASES+'\n'+marker+'\n    primaryXY();'))
        subprocess.run([sys.executable,'-B',tmp/'current-direct-energy-replay.py',
                        '--source',root/'Repetier','--candidate',tree/'Repetier','--out',target],check=True)
    logs=list(target.glob('*.log'))
    assert len(logs)==4 and all('28 mirrored brakes PASS' in f.read_text() for f in logs)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply #2995 root, source tree, new output directory')
    src,tree,target=(Path(s).resolve() for s in sys.argv[1:])
    assert not target.exists()
    run(src,tree,target)
