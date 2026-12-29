"""X44. Source owners and the last productive queue exit before a Z wait."""
from collections import Counter
from itertools import product
from math import isqrt
from pathlib import Path
import json
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_forward, wait_job_e, zqueue_sense as sense

CAPACITY = 40
SPAN = 6 * 3001


def inventory(files):
    """Named occurrences, including declarations. Also count aliased method calls."""
    members = ('addSteps setLeadSteps setStepInterval onIdleTick trackLead drain cancelDrain '
               'armTimer startTimer resetClock inhibit allow setAdvanceEnabled clearSteps '
               'resetDirection serviceTimerCompare timedStep stepWithCount performMove '
               'performQueueMove performDirectMove updateAdvanceSteps activateFront releaseFront '
               'retireFront discardQueuedMoves finishQueuedSegment postponeRelaxation '
               'startQueuedEnergy initializeQueuedEnergy')
    pattern = re.compile(r'\b(?:pendingSteps_|leadSteps_|(?:'+
                         '|'.join(members.split())+r')(?=\s*(?:<\w+>)?\s*\())\b')
    # Keep order, e.g. the two addSteps calls must precede the interior lead publication.
    found = {name:' '.join(hits) for name,body in files.items() if (hits:=pattern.findall(body))}
    assert found=={
        'Commands.cpp':'drain cancelDrain cancelDrain',
        'Extruder.cpp':'inhibit inhibit resetDirection setAdvanceEnabled setStepInterval inhibit',
        'Extruder.h':'timedStep stepWithCount stepWithCount stepWithCount',
        'ExtrusionOutput.h':('setAdvanceEnabled pendingSteps_ inhibit pendingSteps_ clearSteps allow '
            'clearSteps pendingSteps_ leadSteps_ cancelDrain resetClock pendingSteps_ pendingSteps_ '
            'leadSteps_ pendingSteps_ pendingSteps_ leadSteps_ addSteps pendingSteps_ pendingSteps_ '
            'armTimer trackLead leadSteps_ pendingSteps_ setLeadSteps setLeadSteps leadSteps_ leadSteps_ '
            'addSteps drain setLeadSteps pendingSteps_ armTimer cancelDrain postponeRelaxation onIdleTick '
            'leadSteps_ setLeadSteps setStepInterval resetDirection resetClock serviceTimerCompare '
            'armTimer startTimer startTimer resetClock pendingSteps_ leadSteps_'),
        'GCodeInput.cpp':'retireFront retireFront',  # distinct command queue
        'HAL.cpp':('performQueueMove performDirectMove performQueueMove onIdleTick setStepInterval '
            'resetClock armTimer pendingSteps_ startTimer serviceTimerCompare resetClock timedStep '
            'pendingSteps_ serviceTimerCompare'),
        'HAL.h':'stepWithCount',
        'Motion.cpp':'postponeRelaxation',
        'Motion.h':'discardQueuedMoves',
        'MoveQueue.h':'activateFront releaseFront retireFront discardQueuedMoves',
        'PressureFeatures.cpp':'inhibit allow',
        'PrintJob.cpp':'allow drain',
        'PrintPause.cpp':'drain drain cancelDrain',
        'Printer.cpp':'setAdvanceEnabled clearSteps inhibit discardQueuedMoves drain inhibit discardQueuedMoves',
        'RF.cpp':'inhibit discardQueuedMoves',
        'StepExecutor.cpp':('allow updateAdvanceSteps trackLead performQueueMove activateFront retireFront '
            'retireFront retireFront releaseFront releaseFront retireFront releaseFront startQueuedEnergy '
            'finishQueuedSegment startQueuedEnergy performMove performDirectMove updateAdvanceSteps '
            'updateAdvanceSteps performMove startQueuedEnergy initializeQueuedEnergy initializeQueuedEnergy '
            'updateAdvanceSteps retireFront finishQueuedSegment updateAdvanceSteps initializeQueuedEnergy '
            'activateFront updateAdvanceSteps initializeQueuedEnergy updateAdvanceSteps performMove '
            'addSteps addSteps updateAdvanceSteps finishQueuedSegment updateAdvanceSteps updateAdvanceSteps'),
        'StepExecutor.h':('performQueueMove performDirectMove updateAdvanceSteps startQueuedEnergy '
            'initializeQueuedEnergy finishQueuedSegment performMove'),
        'TemperatureControl.cpp':'inhibit'}
    return len(found)


def anchors(files):
    wait_forward.anchors(files)
    wait_job_e.anchors(files)
    order = wait_forward.mesh.ordered
    order(files,'MoveQueue.h',f'capacity = {CAPACITY};','bool publish(', '++count_;',
          'void retireFront()', 'active_ = nullptr;', '--count_;')
    order(files,'HAL.cpp','if (remaining) {','StepExecutor::serviceCorrectionBetweenSlots();',
          'delay = remaining - 1U;', 'if (!PrintLine::hasActiveQueuedMove())',
          'if (!cmpWait)', 'if (PrintLine::hasLines()', 'delay = StepExecutor::performQueueMove();',
          'Printer::extrusionOutput.onIdleTick();','setMotionTimer(delay, remaining != 0);',
          'const int16_t remaining = pending - direction;', 'Extruder::timedStep(pendingSteps_, remaining);')
    order(files,'ExtrusionOutput.h','pendingSteps_ = pending;', 'armTimer(pending);',
          'if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;',
          'setLeadSteps(steps);','if (difference)', 'addSteps(difference);',
          'if (relaxTicks_)', 'else if (leadSteps_)', 'setLeadSteps(0);')
    order(files,'StepExecutor.cpp','const uint32_t lead = uint32_t(speed) * uint16_t(move.stepProfile.advanceL);',
          'Printer::extrusionOutput.trackLead(lead);', 'if (move == nullptr)', 'move = queue.activateFront();',
          'return startQueuedEnergy(*move);', 'return performMove<FOR_QUEUE>(move);',
          'stepClocks[FOR_QUEUE].ticks=0;', 'return initializeQueuedEnergy(move,0);',
          'queuedOnRamp=false;', 'clock.peak=entry;', 'updateAdvanceSteps(move,entry);',
          'queuedExitEnergy=reserveQueuedExit(move);','const uint32_t delay=armQueuedEnergy(move);',
          'const uint32_t drop=move.lookahead.accelerationPrim<<1;', 'PreparedQueuedProfile::boundedReducedEnergy(',
          'queuedFloorRoot(half<ceiling?half:ceiling)', 'return delay<floor?floor:delay;',
          'if (queuedOnRamp)', 'const uint32_t next=clock.ticks+(move.lookahead.accelerationPrim<<1);',
          'end=next<targetEnergy ? next : targetEnergy;', 'end=queuedNextBoundary(move,targetEnergy);',
          'const uint16_t denom=uint16_t(clock.peak+nextRoot);','clock.peak=nextRoot;',
          'return initializeQueuedEnergy(move,queuedRate)+anchor;', 'finishMove(move,true);',
          'PrintLine::queue.activateFront();','return initializeQueuedEnergy(*next,entry)+anchor;',
          'updateAdvanceSteps(move,0);', 'finishMove(move,true);', 'if (doESteps)',
          'Printer::extrusionOutput.addSteps(dir);','if (forQueue && Printer::extrusionCompensation.addBaseStep(forward))',
          'Printer::extrusionOutput.addSteps(dir);')
    order(files,'PreparedQueuedProfile.h','if(target>cap)target=cap;', 'if(target>=before)',
          'return diff<=drop?target:before+drop;')
    order(files,'Configuration.h','#define RF_MICRO_STEPS_XY                   32',
          'MAX_ACCELERATION_UNITS_PER_SQ_SECOND_X{1500}', 'ACCELERATION_MAX_XY{6000}')
    order(files,'RFx000Defaults.h','XYAXIS_STEPS_PER_MM float(4.761875 * (float)RF_MICRO_STEPS_XY)')
    order(files,'Printer.cpp','maxAccelerationMMPerSquareSecond_[axis] * axisStepsPerMM_[axis]',
          'maxTravelAccelerationMMPerSquareSecond_[axis] * axisStepsPerMM_[axis]',
          'bool Printer::needsCMPwait(void)', '(motorWake.readyFor(4) || zMotion.isHomed()) && zMotion.correctionCanMove();')
    order(files,'MotionPlanner.cpp','uint32_t primaryAcceleration = axisAcceleration[move.primaryAxis];',
          'if (uint64_t(primaryAcceleration) * axisSteps > allowance)',
          'primaryAcceleration = allowance <= UINT32_MAX', 'move.lookahead.accelerationPrim = primaryAcceleration;')
    order(files,'ZMotion.cpp','return pending && !correctionLimited(pending > 0);',
          'if (compensationEnabled && (!target || RMath::absolute(pending) <= queueWaitSteps_))')
    order(files,'CompareDeadline.h','if (pending)', 'return nominalTop + 1UL;',
          'return nominalTop > programmedTop ? nominalTop - programmedTop : 0;')


def edges():
    """Queue count includes its active slot. Overapproximate every productive slot as an E writer."""
    for n in range(CAPACITY+1):
        for active in range(1+int(n>0)):
            u = n,active
            yield u,u,'split'
            if n<CAPACITY:
                yield u,(n+1,active),'publish'
            if not active:
                yield u,u,'z-wait'
                if n:
                    yield u,u,'blocked-or-waking'
                    yield u,(n-1,0),'warmup'
                    yield u,(n,1),'start-zero'
                else:
                    yield u,u,'idle'
            else:
                yield u,u,'retry'
                yield u,u,'productive-or-repeat'
                if n>1:
                    yield u,(n-1,1),'seamless'
                yield u,(n-1,0),'stationary-exit'


def suffix(target,links):
    """All possible predecessors *after* the last productive retirement."""
    keep = {target}
    while True:
        prior = keep | {a for a,b,event in links if b in keep and event!='stationary-exit'}
        if prior==keep:
            break
        keep = prior
    assert keep=={(n,0) for n in range(CAPACITY+1)}
    events = Counter(event for a,b,event in links if b in keep and event!='stationary-exit')
    assert events=={'publish':40,'split':41,'z-wait':41,'idle':1,
                    'blocked-or-waking':40,'warmup':40}
    return sum(events.values())


def first_period(acceleration):
    if type(acceleration) is not int or not 62<=acceleration<1023999968:
        raise ValueError('Expected admitted primary acceleration')
    denom = min(31250,isqrt(2*acceleration))
    return (32000000+denom-1)//denom


def gates():
    """Same snapshot, ordinary running printer. Check both wait predicates at sign and threshold boundaries."""
    counts = Counter()
    z = sense.WAIT
    for target,pending in product((0,-1,1),(-z-1,-z,-1,0,1,z,z+1)):
        for enabled,limited,ready,homed,queued in product((False,True),repeat=5):
            mobile = (ready or homed) and not limited and pending!=0
            wait = (ready or homed) and sense.delays(target,target-pending,enabled,limited)
            drain = not queued and not mobile
            assert not (wait and drain)
            counts['wait' if wait else 'drain' if drain else 'neither']+=1
    assert counts=={'wait':132,'drain':228,'neither':312}
    return dict(counts)


def check(root):
    if not __debug__:
        raise ValueError('Use active assertions')
    files = sense.sources(Path(root))
    count = inventory(files)
    anchors(files)
    controls = [('Motion.cpp','postponeRelaxation();','addSteps(1);',inventory),
                ('StepExecutor.cpp','initializeQueuedEnergy(move,0);','initializeQueuedEnergy(move,1);',anchors),
                ('Commands.cpp','!Printer::needsCMPwait();','true;',anchors)]
    for name,old,new,guard in controls:
        assert files[name].count(old)==1
        try:
            guard(files | {name:files[name].replace(old,new)})
        except AssertionError:
            continue
        raise AssertionError(('Undetected source change',name,old))
    links = list(edges())
    totals = {suffix((n,0),links) for n in range(CAPACITY+1)}
    assert totals=={203} and len(links)==481
    stock,maximum = [int(sense.f32(sense.f32(152.38)*v)) for v in (1500,6000)]
    cap = ((1+(32000000-1)//SPAN)**2-1)//2
    periods = {a:first_period(a) for a in (stock,maximum,cap,cap+1)}
    assert periods=={228570:47338,914280:23669,1580641:18008,1580642:17998}
    assert periods[cap+1]<SPAN<periods[cap]
    return dict(source=sense.DIGEST,namedFiles=count,sourceControls=len(controls),
                queueEdges=len(links),suffixEdges=totals.pop(),
                waitGates=gates(),span=SPAN,periodFloor=periods,conditional=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
