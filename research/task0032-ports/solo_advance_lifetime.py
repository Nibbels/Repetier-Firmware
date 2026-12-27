"""Force the Settled state across all eligible slots in the ordinary host fixture.

This probes lifetime, not the physical E timer or its lead calculation.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
from solo_lead_host import replace


FIELDS='''
static unsigned marks=0,returns=0,activations=0,arms=0;
static const PrintLine* owner;
static uint16_t speedAtMark,gainAtMark;
'''
SLOT='''
        if(queuedPhase==QueuedPhase::Settled){
            assert(owner==move && speedAtMark==completedRate && completedRate);
            assert(gainAtMark==move->stepProfile.advanceL);
            ++returns;
        }
        // Aggressively certify every eligible cruise even when the real
        // E condition would not qualify. Only test the lifetime implication.
        if(queuedPhase==QueuedPhase::Cruise){
            queuedPhase=QueuedPhase::Settled;
            owner=move;
            gainAtMark=move->stepProfile.advanceL;
            speedAtMark=completedRate;
            ++marks;
        }
'''
EXTRA=r'''
int main(){
    queueCandidateReplay();
    assert(marks>0 && returns>0 && activations>0 && arms>0);
    printf("activations=%u arms=%u marks=%u retained=%u PASS\n",
           activations,arms,marks,returns);
}
'''


def run(root,tree,replay):
    cpp=(replay/'direct-energy-replay.cpp').read_text()
    actual=(replay/'actual.inc').read_text()
    s=(tree/'Repetier/StepExecutor.cpp').read_text()
    assert s[s.index('template <int8_t limitDirection>'):] in actual
    assert 'void StepExecutor::updateAdvanceSteps(const PrintLine&,uint16_t){}' in cpp
    actual=replace(actual,'static QueuedPhase queuedPhase;','static QueuedPhase queuedPhase;'+FIELDS)
    anchor='uint32_t StepExecutor::initializeQueuedEnergy(PrintLine& move, uint16_t entry) {'
    actual=replace(actual,anchor,anchor+'''
    ++activations;
    queuedPhase=QueuedPhase::Settled;
    owner=nullptr;''')
    anchor='    updateAdvanceSteps(move,entry);'
    actual=replace(actual,anchor,'    assert(queuedPhase==QueuedPhase::Transition);\n'+anchor)
    anchor='    clock.ticks=end;\n    clock.peak=nextRoot;\n    stepIntervalTicks=delay;'
    actual=replace(actual,anchor,'    ++arms;assert(queuedPhase!=QueuedPhase::Settled);\n'+anchor)
    anchor='        updateAdvanceSteps(*move,completedRate);'
    actual=replace(actual,anchor,anchor+SLOT)
    # Give the selected trajectories nonzero gains without changing any
    # published slot while it is active.
    anchor='    m.stepProfile.vMax=maximum;\n    StepExecutor::directionOwner'
    cpp=replace(cpp,anchor,'    m.stepProfile.advanceL=mixed?163:96;\n'+anchor)
    cpp=replace(cpp,'int main(){','void directReplay(){')+EXTRA
    with tempfile.TemporaryDirectory() as work:
        d=Path(work)
        (d/'actual.inc').write_text(actual)
        (d/'check.cpp').write_text(cpp)
        exe=d/'check'
        subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                        '-fno-sanitize-recover=all','-I',str(tree/'Repetier'),'-I',str(root/'Repetier'),
                        '-DMOTHERBOARD=DEVICE_TYPE_RF2000','-DNUM_EXTRUDER=1',d/'check.cpp','-o',exe],check=True)
        subprocess.run([exe],check=True,timeout=60)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply clean-source-at-1b16d032, candidate source tree and host replay directory')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
