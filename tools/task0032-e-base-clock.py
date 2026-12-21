"""Test the queued-only positive allowance with the Timer0 register adapter.

Use the same production tree and sibling scripts as task0032-e-base-queue.py.
No timer preemption or AVR instruction timings are inferred from this fixture.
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
    for (unsigned interval : {36u,40u,255u}) for (bool known : {false,true}) {
        unsigned cases=0;
        uint64_t fastest=never, slowest=0;
        for (unsigned phase=0;phase<64;++phase) for (unsigned distance=0;distance<256;++distance)
        for (unsigned action=0;action<7;++action) {
            init(4096,0);
            retainOld=false; eventWinsClear=false; accessDelay=12;
            pulses=0; signedPulses=0; dir=0; lastDirection=lastEdge=0;
            physicalPeriod=interval;
            ExtrusionOutput output;
            output.setStepInterval(interval);
            output.setAdvanceEnabled(true);
            const int sign=action==3 ? -1 : 1;
            if (known) {
                output.markBaseOwner(true);
                output.addSteps(-2*sign);
                settle(output);
                assert(!output.pendingSteps() && dir==-sign);
            }
            const unsigned oldCount=pulses;
            const int oldNet=signedPulses;
            const uint64_t begin=(now/64+2)*64+phase;
            init(begin,uint8_t(counter(begin+3)+distance),bool(distance&1));
            retainOld=(distance&2)!=0; eventWinsClear=(distance&4)!=0;
            accessDelay=1+(phase+distance)%59;
            output.markBaseOwner(action!=1);
            if (action==2) { // Positive pressure only, with no nominal debt.
                output.setLeadSteps(1);
                assert(!armed() && output.nominalBalanceLocked()==0);
                output.setLeadSteps(0);
                assert(!armed() && !output.pendingSteps());
            } else {
                output.addSteps(sign);
                if (action==1 || action==3) { // Raw positive and queued negative remain held.
                    assert(!armed() && output.pendingSteps()==sign);
                    assert(!output.drain() && armed());
                    settle(output);
                    assert(output.drain() && signedPulses==oldNet+sign);
                } else if (action==4) { // Cancel before the first compare.
                    assert(armed());
                    output.addSteps(-sign);
                    settle(output);
                    assert(!output.pendingSteps() && signedPulses==oldNet);
                } else if (action==5) { // A pressure release does not lose the positive grant.
                    assert(armed());
                    output.setLeadSteps(1);
                    assert(output.nominalBalanceLocked()==1);
                    output.setLeadSteps(0);
                    settle(output);
                    assert(!output.pendingSteps() && signedPulses==oldNet+1);
                } else if (action==6) { // Terminal policy defeats the queued grant.
                    assert(armed());
                    assert(output.inhibit(ExtrusionOutput::Inhibit::Pressure)==1);
                    assert(!armed() && !output.pendingSteps() && signedPulses==oldNet);
                    output.allow(ExtrusionOutput::Inhibit::Pressure);
                    output.addSteps(1);
                    assert(!armed());
                } else {
                    assert(armed());
                    settle(output);
                    assert(pulses==oldCount+1 && signedPulses==oldNet+1);
                    assert(!output.pendingSteps() && !output.nominalBalanceLocked());
                    fastest=std::min(fastest,lastEdge-begin);
                    slowest=std::max(slowest,lastEdge-begin);
                }
            }
            ++cases;
        }
        std::printf("clock %u known %d cases %u first rise %llu..%llu PASS\n",
            interval,int(known),cases,(unsigned long long)fastest,(unsigned long long)slowest);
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
        (tmp/'Repetier/ExtrusionOutput.h').write_text(probe['single_policy'](source,'queue'))
        (tmp/'tests').mkdir()
        (tmp/'tests/e-clock-timer.h').symlink_to(root/'tests/e-clock-timer.h')
        check=tmp/'tests/e-clock-owner.py'
        original=(root/'tests/e-clock-owner.py').read_text()
        check.write_text(probe['sub'](original,'int main(){',CHECK+'\nint main(){\n    checkQueueBase();'))
        subprocess.run([sys.executable,'-B',check],check=True,cwd=tmp)


if __name__=='__main__':
    main()
