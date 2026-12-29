"""X44. Conditional movement-slot bound for the early V2 commands after M400."""
from hashlib import sha256
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_job as job, zqueue_sense as sense

FIRST,CAP,WARM = 15,40,4


def anchors(files):
    job.anchors(files)
    order = job.mesh.ordered
    order(files,'GCodeCommands.cpp','case 1: queueLinearMove(com); break;',
          'case 400: return finishMotion();','case 114: return reportPosition();')
    order(files,'GCodeSystem.cpp','void reportPosition()','Commands::printCurrentPosition();')
    order(files,'GCodeInput.cpp','if (command.M == GCodeCommands::ResetLineNumber)',
          'Com::printFLN(Com::tOk);','return;','if(admitted)commandQueue.publish();')
    order(files,'Commands.cpp','void Commands::commandLoop()', 'GCodeInput::peekCurrentCommand();',
          'Commands::executeGCode(code);','GCodeInput::popCurrentCommand();',
          'bool Commands::waitForMotion(', 'if (drainingOutputs)','return false;',
          'const bool queueAndZSettled = !PrintLine::hasLines() && !Printer::needsCMPwait();',
          'if (queueAndZSettled && !paused && !PrintLine::directMoveActive())',
          'settled = advance.drain();','return settled;')
    order(files,'Motion.h','static INLINE bool hasLines() { return queuedMoveCount() != 0; }')
    order(files,'GCodeMotion.cpp','void queueLinearMove(', 'Printer::queueGCodeCoordinates(com)')
    order(files,'Printer.cpp','static QueueMoveResult publishGCodeMove(',
          'PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,isXYZMove,0,true)',
          'bool Printer::queueGCodeCoordinates(', 'PrintLine::waitForFreeLine()', 'publishGCodeMove(draft,xyz,e,')
    order(files,'MoveQueue.h',f'capacity = {CAP};',f'warmupLines = {WARM};',
          'bool publish(bool startsMotion)', 'nextIndex(writeIndex_);','++count_;',
          'void publishTask(', 'publish(false);','PrintLine* activateFront()',
          'active_ = &slot(readIndex_);','void retireFront()', 'nextIndex(readIndex_);','--count_;',
          'PrintLine::queuedMoveCount() { return queue.count(); }')
    order(files,'Motion.cpp','void PrintLine::setAxisSteps(', 'steps = -steps;', 'delta[axis] = steps;',
          'QueueMoveResult PrintLine::prepareQueueMove(', 'queue.count() >= MoveQueue::capacity',
          'const bool warmup = !queue.count() && Printer::extrusionOutput.relaxDelayElapsed() && pathOptimize;',
          'p->setAxisSteps(axis, steps);','if (noMotion) return QueueMoveResult::NoMotion;',
          'if (warmup) PrintLine::publishWarmup();','if (pathOptimize)',
          'Printer::extrusionOutput.postponeRelaxation();',
          'if ((!ordinaryHost || !queue.storeRepeat()) && !queue.publish(true))',
          'if (ordinaryHost) queue.extendLookahead();','void PrintLine::publishWarmup()',
          'uint8_t w = MoveQueue::warmupLines;','while (w--)', 'p->flags = FLAG_WARMUP;',
          'p->setWaitForXLinesFilled(w);','if (!queue.publish(true)) return;',
          'bool PrintLine::waitForFreeLine()', 'if (queue.count() < MoveQueue::capacity)',
          'return true;', 'Commands::checkForPeriodicalActions(Processing);')
    order(files,'MoveQueue.cpp','bool MoveQueue::storeRepeat()', 'if (count_<3) return false;',
          'previousIndex(index);', 'if (a.flags || b.flags ||', 'memcmp(a.delta,b.delta,sizeof(a.delta))',
          'a.flags=FLAG_REPEAT;', 'return true;', 'void MoveQueue::extendLookahead()')
    order(files,'StepExecutor.cpp','move = queue.activateFront();','if (move->isWarmUp())',
          'queue.retireFront();','return MoveQueue::warmupDelayTicks;',
          'void StepExecutor::finishMove(', 'if (queued)', 'queue.retireFront();')
    order(files,'ExtrusionOutput.h','bool relaxDelayElapsed() const { return !relaxTicks_; }',
          'void postponeRelaxation() { relaxTicks_ = 70; }','void onIdleTick()', '--relaxTicks_;')
    order(files,'HAL.cpp','if (!cmpWait)', 'delay = StepExecutor::performQueueMove();',
          'Printer::extrusionOutput.onIdleTick();')
    assert files['Motion.cpp'].count('queue.publish(true)')==2
    assert files['MoveQueue.h'].count('++count_')==1
    assert 'publish(' not in files['MoveQueue.cpp']


def ceiling(k):
    """Simultaneous slots after k commands, allowing arbitrary retirements."""
    if type(k) is not int or k<0:
        raise ValueError('Expected a nonnegative command count')
    return min(CAP,k+WARM) if k else 0


def append(depth,relaxed):
    """Upper increment for one admitted, nonzero G1 at the warmup decision."""
    if type(depth) is not int or not 0<=depth<CAP or type(relaxed) is not bool:
        raise ValueError('Expected a free slot and a Boolean relaxation state')
    warm = WARM if not depth and relaxed else 0
    return depth+warm+1,warm


def sweep(length):
    """Relax timing and repeat checks. Track maximum cumulative warmups by live count."""
    if type(length) is not int or not 1<=length<=256:
        raise ValueError('Expected a prefix of the 256 binary moves')
    states = {0:0}
    out = []
    for k in range(length):
        before = max(states)
        nxt = {}
        # A previous move may have retired since the last publication. If full,
        # the producer has to wait for at least one retirement before admission.
        for depth,total in states.items():
            for remaining in range(min(depth,CAP-1)+1):
                for relaxed in (False,True):
                    after,warm = append(remaining,relaxed)
                    nxt[after] = max(nxt.get(after,0),total+warm)
        # Rejections, zero moves, merges or further retirements can only
        # lower the live count. No retirement is required for our upper bound.
        states = nxt
        assert before==ceiling(k) and max(states)==ceiling(k+1)
        out.append(dict(line=FIRST+k,before=before,after=max(states),
                        cumulativeWarm=max(states.values()),warmAtPeak=states[max(states)]))
    return out


def retained(deltas):
    """Possible slot counts at N17 publication, conditioned on N15 still being queued."""
    if len(deltas)!=3 or any(type(n) is not int or not n for n in deltas):
        raise ValueError('Need three nonzero X deltas')
    if any(abs(a)==abs(b) for a,b in zip(deltas,deltas[1:])):
        raise ValueError('X alone does not distinguish adjacent slots')
    # No later admission sees an empty queue. FIFO permits only a prefix
    # of the N15 warmups to retire. Once N15 is active all have retired.
    return dict(pending=[3+w for w in range(WARM+1)],active=3,withoutWarmup=3)


def check(root):
    if not __debug__:
        raise ValueError('Use active assertions')
    anchors(sense.sources(Path(root).resolve()))
    xs = job.moves()
    dx = [b-a for a,b in zip(xs,xs[1:])]
    assert len(dx)==256 and dx[:7]==[-1402,31,30,31,30,31,30]
    rows = sweep(len(dx))
    first = next(r['line'] for r in rows if r['before']==CAP)
    assert first==51 and rows[2]['before']==6 and rows[6]['after']==11
    assert rows[6]['cumulativeWarm']==28 and rows[6]['warmAtPeak']==4
    return dict(source=sense.DIGEST,capacity=CAP,warmupLines=WARM,
                packets=sha256(b''.join(job.binary.packets()[:256])).hexdigest(),
                earlyX=dx[:7],prefix=rows[:7],withN15=retained(dx[:3]),
                firstNotExcludedByCount=first,fullObserved=False,conditional=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('wait_occupancy.py SOURCE')
    print(json.dumps(check(sys.argv[1]),sort_keys=True))
