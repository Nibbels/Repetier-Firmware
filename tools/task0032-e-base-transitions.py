"""Pass FIRMWARE_ROOT. Exercise Timer0 with host and other E transactions.
Include mixed-owner counterexamples for tagging by the most recent writer.
These are owner-level interleavings. Reachability at real G1 cadence is open.
"""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

probe = runpy.run_path(str(Path(__file__).with_name('task0032-e-base-queue.py')))
CHECK = r"""
static void checkQueueBase() {
    using namespace TestTimer;
    for (unsigned interval : {40u,255u}) for (unsigned action=0;action<7;++action) {
        init(4096,0);
        retainOld=false; eventWinsClear=false; accessDelay=12;
        pulses=0; signedPulses=0; dir=0; lastDirection=lastEdge=0;
        physicalPeriod=interval;
        ExtrusionOutput output;
        output.setStepInterval(interval);
        output.setAdvanceEnabled(true);
        output.postponeRelaxation();
        output.addSteps(-2);
        while(output.pendingSteps()) service(output);
        assert(armed() && dir==-1 && !output.pendingSteps());
        const int net=signedPulses;
        auto admit=[&](bool host,int n) {
            TestTimer::advance(now+512);
            assert(pendingSince==never);
            output.mark(host,n>0);
            output.addSteps(n>0?1:-1);
            if(n==2) output.addSteps(1); // ECMP counterpart
        };
        switch(action) {
          case 0: admit(false,2);admit(true,-1);break;
          case 1: admit(true,2);admit(false,-1);break;
          case 2: admit(true,2);admit(true,-1);break;
          case 3: admit(false,2);admit(false,-1);break;
          case 4: admit(true,1);output.setLeadSteps(1);break;
          case 5: admit(true,1);admit(true,-1);output.setLeadSteps(1);break;
          case 6: admit(false,1);admit(true,1);admit(true,-1);break;
        }
        assert(armed());
        std::printf("I%u a%u p%d q%ld ",interval,action,output.pendingSteps(),long(output.nominalBalanceLocked()));
        if(action==4 || action==5) {
            for(int i=0;i<71;++i)output.onIdleTick();
        }
        settle(output);
        for(int i=0;i<100;++i)output.onIdleTick();
        settle(output);
        std::printf("end p%d q%ld net%+d DIR%+d\n",output.pendingSteps(),long(output.nominalBalanceLocked()),signedPulses-net,dir);
    }
}
"""

def main():
    root=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        (tmp/'Repetier').mkdir()
        for name in ('HAL.cpp','PhysicalEClock.h'):
            (tmp/'Repetier'/name).symlink_to(root/'Repetier'/name)
        source=(root/'Repetier/ExtrusionOutput.h').read_text()
        (tmp/'tests').mkdir()
        (tmp/'tests/e-clock-timer.h').symlink_to(root/'tests/e-clock-timer.h')
        check=tmp/'tests/e-clock-owner.py'
        original=(root/'tests/e-clock-owner.py').read_text()
        check.write_text(probe['sub'](original,'int main(){',CHECK+'\nint main(){\n    checkQueueBase();'))
        for method,policy in [
          ('original','queuedBase_ = false;'),
          ('last','queuedBase_ = host;'),
          ('trigger','if (!host) queuedBase_=false; else if (forward && pendingSteps_<=leadSteps_) queuedBase_=true;'),
        ]:
            owner=probe['single_policy'](source,'queue')
            owner=probe['sub'](owner,'    INLINE void markBaseOwner(bool ordinaryHost) {',
            '    INLINE void mark(bool host,bool forward) { (void)host; (void)forward; '+policy+' }\n    INLINE void markBaseOwner(bool ordinaryHost) {')
            (tmp/'Repetier/ExtrusionOutput.h').write_text(owner)
            print(method,flush=True)
            out=subprocess.check_output([sys.executable,'-B',check],cwd=tmp,text=True)
            lines=[s for s in out.splitlines() if s.startswith('I')]
            assert len(lines)==14
            pulses={'original':(), 'last':(0,2,4,6), 'trigger':(2,4)}[method]
            for i,line in enumerate(lines):
                interval,action=(40,255)[i//7],i%7
                paid=int(action in pulses)
                residual=int(action!=5)-paid
                assert line.startswith(f'I{interval} a{action} ')
                assert line.endswith(f'end p{residual} q{residual} net+{paid} DIR{1 if paid else -1:+d}')
            print('\n'.join(lines))
if __name__=='__main__':
    main()
