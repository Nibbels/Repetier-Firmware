"""Private host-only probes for the queued period phase, after regular replay.

Use the unmodified generated host harness and selected production source. Add
assertions at its real reuse branch and compare to the old predicate. On every
hit force one extra arm in the harness and prove the prior period is unchanged.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

COUNTS='''
static unsigned armedChecks=0,armedHits=0,armedFallbacks=0;
static bool lastReuse=false,lastLegacy=false;
'''
CHECK='''
        ++armedChecks;
        lastReuse=reuse;
        lastLegacy=legacy;
        assert(!reuse || legacy);
        if (reuse) {
            ++armedHits;
            const auto prior=clock;
            const auto scale=queuedCadenceScale;
            const auto rate=queuedCadencePeriod;
            const auto exit=queuedExitEnergy;
            const auto previous=queuedRate;
            const uint32_t period=stepIntervalTicks;
            assert(period==(16000000UL+completedRate-1)/completedRate);
            assert(armQueuedEnergy(*move)==period && period==stepIntervalTicks);
            assert(prior.ticks==clock.ticks && prior.peak==clock.peak &&
                   prior.steps==clock.steps && prior.epochs==clock.epochs);
            assert(queuedPhase==QueuedPhase::Cruise && previous==queuedRate);
            assert(scale==queuedCadenceScale && rate==queuedCadencePeriod && exit==queuedExitEnergy);
        } else if (legacy) {
            ++armedFallbacks;
        }
'''
EXTRA=r'''
// Synthetic legal local boundaries. The companion is only needed so the
// actual grid reservation code can select both flattened profile sentinels.
enum class Edge { Full, DifferentRoot, Fraction, Horizon, Scale, Stop, Cleared,
                  CapTie, Rising, Falling, Zero };
static void exercise(Edge edge,uint8_t primary) {
    constexpr uint32_t target=25000000;
    reset(primary,100);armed=false;Printer::pause.running=true;
    PrintLine::direct.task=DIRECT_IDLE;
    PrintLine m{},next{};
    m.dir=next.dir=0;m.flags=next.flags=0;
    m.primaryAxis=next.primaryAxis=primary;
    m.joinFlags=next.joinFlags=0;
    next.stepsRemaining=100000;
    const bool flat=edge==Edge::Rising || edge==Edge::Falling;
    m.stepsRemaining=flat?4:edge==Edge::CapTie?11:edge==Edge::Horizon?100001:100002;
    for(auto line:{&m,&next}){
        line->setQueueTaskId(QueueTask::None);
        line->delta[primary]=line->stepsRemaining;
        line->setMoveOfAxis(primary);line->setPositiveDirectionForAxis(primary);
        line->lookahead.accelerationPrim=edge==Edge::CapTie?1250000:500;
        line->stepProfile.vMax=edge==Edge::Zero?1:10000;
        line->markStepProfileReady();
    }
    positive[primary]=true;
    if(flat){
        m.joinFlags=FLAG_JOIN_GRID;
        m.lookahead.setGridExit(edge==Edge::Rising?target+1000:target-1000);
        m.stepProfile.vEnd=5000;next.stepProfile.vStart=5000;
    }
    PrintLine::queue.next=flat?&next:nullptr;
    queueOccupied=candidateMotorReady=true;
    StepExecutor::initializeQueuedPath(m);
    auto& clock=StepExecutor::stepClocks[FOR_QUEUE];
    const uint32_t before=edge==Edge::Fraction?target+1600:
        edge==Edge::DifferentRoot?target-1000:edge==Edge::Cleared?target+1000:
        edge==Edge::Zero?0:target;
    clock.ticks=before;
    Printer::digitCompensation.scale=2048;
    Printer::pause.running=edge!=Edge::Cleared;
    // This would underflow or decelerate if initialization left a stale latch.
    queuedPhase=QueuedPhase::Braking;
    uint32_t first;
    {InterruptProtectedBlock lock;HAL::allowInterrupts();
        first=StepExecutor::initializeQueuedEnergy(m,uint16_t(sqrt(double(before))));}
    const uint32_t expected=edge==Edge::Fraction?target+600:edge==Edge::Zero?0:target;
    assert(clock.ticks==expected && clock.peak==uint16_t(sqrt(double(expected))));
    assert(first==queueExpectedPeriod(before,expected,m.stepProfile.vMax,m.lookahead.accelerationPrim,2048));
    if(flat)assert(clock.steps==(edge==Edge::Rising?0:UINT32_MAX));
    if(edge==Edge::CapTie)assert(queuedPhase==QueuedPhase::Braking);
    if(edge==Edge::Zero || edge==Edge::Fraction || edge==Edge::DifferentRoot || edge==Edge::Cleared)
        assert(queuedPhase==QueuedPhase::Transition);
    if(edge==Edge::Scale)Printer::digitCompensation.scale=4096;
    Printer::pause.running=edge!=Edge::Stop;
    const auto checked=armedChecks;
    uint32_t delay;
    {InterruptProtectedBlock lock;delay=uint32_t(StepExecutor::performMove<FOR_QUEUE>(&m));}
    assert(armedChecks==checked+1 && physical[primary]==101 && pulses==1);
    const bool cached=edge==Edge::Full || edge==Edge::Rising;
    assert(lastReuse==cached && lastLegacy==(cached || edge==Edge::Cleared));
    const uint32_t after=edge==Edge::Zero?0:edge==Edge::Scale || edge==Edge::Stop?target-1000:
        edge==Edge::CapTie?target-2500000:target;
    assert(clock.ticks==after && clock.peak==uint16_t(sqrt(double(after))));
    assert(delay==queueExpectedPeriod(expected,after,m.stepProfile.vMax,m.lookahead.accelerationPrim,
                                      Printer::digitCompensation.scale));
    if(edge==Edge::Cleared)assert(delay==first && queuedPhase==QueuedPhase::Cruise);
    if(edge==Edge::CapTie)assert(queuedPhase==QueuedPhase::Braking);
    Printer::pause.running=true;PrintLine::queue.next=nullptr;
    queueOccupied=false;
}
int main() {
    queueCandidateReplay();
    assert(armedChecks>700000 && armedHits && !armedFallbacks);
    printf("Legacy predicate and re-arm check %u decisions, %u hits, %u misses of legacy hits PASS\n",
            armedChecks,armedHits,armedFallbacks);
    for(auto axis:{X_AXIS,Y_AXIS}) for(auto edge:{Edge::Full,Edge::DifferentRoot,Edge::Fraction,
            Edge::Horizon,Edge::Scale,Edge::Stop,Edge::Cleared,Edge::CapTie,Edge::Rising,Edge::Falling,Edge::Zero})
        exercise(edge,axis);
    assert(armedFallbacks==2);
    printf("22 synthetic guard and phase controls, 2 conservative re-arms PASS\n");
}
'''


def run(root,tree,replay):
    cpp=(replay/'direct-energy-replay.cpp').read_text()
    actual=(replay/'actual.inc').read_text()
    old=(root/'Repetier/StepExecutor.cpp').read_text()
    flag='        const bool reuse='
    anchor='        const uint32_t delay=reuse ? stepIntervalTicks : armQueuedEnergy(*move);'
    assert old.count(flag)==old.count(anchor)==actual.count(flag)==actual.count(anchor)==1
    assert actual[actual.index(flag):actual.index(anchor)] in (tree/'Repetier/StepExecutor.cpp').read_text()
    legacy=old[old.index(flag):old.index(anchor)].replace('bool reuse=','bool legacy=')
    actual=COUNTS+actual.replace(anchor,legacy+CHECK+anchor)
    assert cpp.count('int main(){')==1
    cpp=cpp.replace('int main(){','void directReplay(){')+EXTRA
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        (tmp/'actual.inc').write_text(actual)
        (tmp/'probe.cpp').write_text(cpp)
        exe=tmp/'probe'
        subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
            '-fno-sanitize-recover=all','-I',str(tree/'Repetier'),'-I',str(root/'Repetier'),
            '-DMOTHERBOARD=DEVICE_TYPE_RF2000','-DNUM_EXTRUDER=1',str(tmp/'probe.cpp'),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],check=True,timeout=90)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply clean-source-at-1b16d032 candidate-source-tree generated-replay-dir')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
