"""X44. Complete a five-credit packet before the credited move's last X."""
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_backlog as backlog

wire = backlog.w
flow = wire.flow
slots = backlog.slots
sense = flow.job.sense
PIN = '4ac8ca5104f6ed7da8b4278306610ec69f0033f8a00df853f11d5eed31659fd8'
CPU,GENERAL = 16000000,666


def anchors(files):
    """Check the dispatch, depth sample, cadence ceiling and protected profiles."""
    slots.anchors(files)
    flow.x.anchors(files)
    order = flow.job.mesh.ordered
    order(files,'Motion.cpp','const bool warmup = !queue.count()',
          'const uint8_t occupancy = warmup ? MoveQueue::warmupLines : queue.count();',
          'MotionPlanner::prepareCheckedMove(*p, axisDistanceMM, feedrate, occupancy, ordinaryHost,',
          'if (warmup) PrintLine::publishWarmup();','MotionPlanner::updateLookahead(queue);',
          'MotionPlanner::recordSupply(*p);','!queue.storeRepeat()', 'queue.extendLookahead();')
    order(files,'RFx000Defaults.h','#define MOVE_CACHE_LOW 10','#define LOW_TICKS_PER_MOVE 250000')
    order(files,'MotionNumericDomain.h','inline bool timerTicks(float v, int32_t& result)',
          'result = int32_t(v);')
    order(files,'MotionPlanner.cpp','static float paceShortMove(',
          'if (queuedEntries < MOVE_CACHE_LOW && ticks < LOW_TICKS_PER_MOVE)',
          '((LOW_TICKS_PER_MOVE - ticks) * (queuedEntries - 2)) / (queuedEntries + 1);',
          'static_assert(F_CPU == 16000000UL','const uint32_t primarySteps = move.stepsRemaining;',
          'paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);',
          'if (floorHost) requestedInterval = F_CPU;',
          'timerTicks(timeForMove / primarySteps, requestedInterval)',
          'limitInterval = RMath::max(requestedInterval, int32_t(512));',
          'limitInterval = RMath::max(limitInterval, axisInterval);',
          'const uint16_t q = uint16_t(PreparedDirectProfile::ceilEnergyPeriod(d));',
          'const bool extra = !(q & 1) && uint16_t(uint32_t(q) * d) != uint16_t(2UL * F_CPU);',
          'stepProfile.vMax = uint16_t((q >> 1) - extra);','stepProfile.vMax = F_CPU / limitInterval;',
          'if (refill && refill<stepProfile.vMax) stepProfile.vMax=refill;',
          'newest.stepProfile.vStart=newest.stepProfile.vEnd=0;',
          'if (queue.count()>=3) {','previous->stepProfile.vEnd=exit;')
    # Includes direct writes, excluded from the queued calculation.
    writes = {name:len(m) for name,body in files.items() if (m:=re.findall(r'\.vMax\s*=(?!=)',body))}
    assert writes=={'Motion.cpp':2,'MotionPlanner.cpp':3}
    order(files,'MoveQueue.cpp','if (count_<3) return false;',
          'a.stepProfile.vMax!=b.stepProfile.vMax', 'memcmp(a.delta,b.delta,sizeof(a.delta))',
          'InterruptProtectedBlock lock;','if (count_<3 || Printer::printJob.machineFaulted()) return false;',
          'a.flags=FLAG_REPEAT;', 'void MoveQueue::extendLookahead()', 'if (count_<need) break;',
          'a.lookahead.setGridExit(exit);')
    order(files,'DigitCompensation.h','minimumIntervalScale = 1024;', 'maximumIntervalScale = 20480;',
          'if (scale && scale < minimumIntervalScale)','scale = minimumIntervalScale;',
          'InterruptProtectedBlock lock;', 'intervalScale_ = scale;')
    order(files,'StepExecutor.cpp','uint32_t StepExecutor::reserveQueuedExit(',
          'const bool repeat=(move.flags & (FLAG_REPEAT|FLAG_REPEAT_DONE))==FLAG_REPEAT;',
          'if (!repeat)', 'auto* next=readyQueuedSuccessor();', 'if (repeat && !brake)',
          'uint32_t StepExecutor::initializeQueuedEnergy(', 'queuedOnRamp=false;', 'clock.peak=entry;',
          'maximum<=31250 && entry<=maximum && acceleration', 'clock.steps=(ceiling-1)/(acceleration<<1)+1;',
          'queuedExitEnergy=reserveQueuedExit(move);','const uint32_t delay=armQueuedEnergy(move);',
          'left>=clock.steps ? UINT32_MAX : queuedExitEnergy+drop*left;',
          'if (end==cap && clock.steps && clock.steps!=UINT32_MAX && cap!=UINT32_MAX)',
          'queuedOnRamp=true;', 'queuedFloorRoot(half<ceiling?half:ceiling)', 'return delay<floor?floor:delay;',
          'queuedCadencePeriod=scale ? uint16_t(uint32_t(maximum)*1024UL/scale):maximum;',
          'if (queuedOnRamp)', 'end=clock.ticks-(move.lookahead.accelerationPrim<<1);',
          'end=next<targetEnergy ? next : targetEnergy;', 'end=queuedNextBoundary(move,targetEnergy);',
          'const uint16_t denom=uint16_t(clock.peak+nextRoot);','clock.peak=nextRoot;',
          'stepIntervalTicks=delay;', 'uint32_t StepExecutor::finishQueuedSegment(',
          'move.flags |= FLAG_REPEAT_DONE;', 'move.stepsRemaining=move.delta[move.primaryAxis];',
          'return initializeQueuedEnergy(move,queuedRate)+anchor;', 'PrintLine::queue.activateFront();',
          'return initializeQueuedEnergy(*next,entry)+anchor;',
          'Printer::startXStep(dir);','HAL::forbidInterrupts();','move->primaryAxis==X_AXIS) primaryAnchor=TCNT1;',
          'directAnchor=primaryAnchor?primaryAnchor:TCNT1;', 'if (energyQueued) {',
          'const bool reuse=completedRate',
          'uint32_t(move->stepsRemaining)>clock.steps || clock.ticks<=queuedExitEnergy',
          'const uint32_t delay=reuse ? stepIntervalTicks : armQueuedEnergy(*move);',
          'return delay+directAnchor;')
    order(files,'HAL.cpp','void setMotionTimer(', 'if (!serviceContinuation && delay < 3000U)',
          'stepperWait = delay + 1U;', 'CompareDeadline::firstTop(delay, correction);',
          'const uint16_t actual = setTimer(first);', 'CompareDeadline::remaining(delay, actual,',
          'uint32_t remaining = stepperWait;', 'OCR1A = 61000;', 'if (remaining) {',
          'StepExecutor::serviceCorrectionBetweenSlots();', 'delay = remaining - 1U;',
          'setMotionTimer(delay, remaining != 0);')
    order(files,'CompareDeadline.h','if (pending)', 'return nominalTop + 1UL;',
          'return nominalTop > programmedTop ? nominalTop - programmedTop : 0;')
    order(files,'PreparedQueuedProfile.h','inline uint32_t boundedReducedEnergy(',
          'if(target>cap)target=cap;', 'return diff<=drop?target:before+drop;',
          'const uint32_t end=diff<=drop?target:before-drop;', 'return end<=cap?end:invalidEnergy;')


def paced(q,edges):
    """Worst case of paceShortMove at the depth sample, before possible merging."""
    if type(q) is not int or type(edges) is not int or not 0<=q<10 or edges not in (30,31):
        raise ValueError('Expected low-fill planner input and 30/31 primary X steps')
    f = sense.f32
    # Below depth two the signed weight is negative. The minimum is
    # reached at the threshold. For the other depths use zero input ticks.
    ticks = f(250000-f(f(250000*max(q-2,0))/(q+1)))
    interval = int(f(ticks/edges))
    vmax = CPU//interval
    return dict(ticks=ticks,interval=interval,vMax=vmax,gap=(CPU+vmax-1)//vmax)


def credit(edges,window,gap,prior,duration):
    """Strict margin to the last X, accounting for both host start constraints."""
    if (any(type(v) is not int for v in (edges,window,gap,prior,duration))
            or edges not in (30,31) or not 1<=window<edges or gap<GENERAL
            or prior<=0 or duration<=0 or duration%wire.FRAME):
        raise ValueError('Expected an interior window and a strict preceding completion')
    tail = prior+(edges-1)*gap
    trigger = (edges-window)*gap-wire.SPAN-3*wire.FRAME
    margin = min(tail,trigger)-duration
    # Edge at which both constraints strictly suffice. Can exceed edges
    # if this choice of parameters fails.
    by = max(window+(duration+wire.SPAN+3*wire.FRAME)//gap+1,
             1+max(0,(duration-prior)//gap+1))
    assert (by<=edges)==(margin>0)
    return dict(window=window,gap=gap,by=by,margin=margin)


def chain(spacing):
    if spacing not in (GENERAL,wire.GAP):
        raise ValueError('Expected a checked X spacing')
    sizes = flow.geometry()
    base = wire.step(15,sizes[15],18,-sum(flow.CLOCK[n] for n in range(16,20)),spacing=GENERAL)
    assert (base['line'],base['packet'],base['end'])==(15,20,862666)
    prior = base['end']
    rows = []
    for i in range(16,269):
        edges,duration = sizes[i],flow.CLOCK[i+5]
        # At most four queued entries, including the synthetic warmup
        # input. The prior packet ended, so a held UDR counts in depth.
        depth = len(flow.ACK[i])+18
        low = credit(edges,flow.drain.windows(depth,initial=False)-1,
                     paced(4,edges)['gap'],prior,duration)
        # More than four queued entries. The old tail i-1 cannot be
        # active. ACK i was armed before *any* of its X windows.
        pair = 63 if i==16 else len(flow.ACK[i-1])+len(flow.ACK[i])+18
        # For i>16 the packet credited by i-2 is already complete at
        # X1 of i-1. Only N15 needs a separate initial UDR. At the
        # handoff admit a busy UDR again, even if the last window of
        # i-1 just loaded it. No spacing across a repeat is charged.
        older = flow.drain.windows(pair,initial=(i==16))-1
        pending = max(0,older-sizes[i-1])
        window = flow.drain.windows(pending)-1
        deep = credit(edges,window,spacing,prior,duration)
        prior = min(low['margin'],deep['margin'])
        assert prior>0
        length = len(flow.PACKETS[i+5])
        done,reads = backlog.arrival.cutoff(prior+duration,length)
        assert done==length and reads==length-3
        rows.append(dict(line=i,packet=i+5,edges=edges,low=low,deep=deep,cleanReads=reads))
    return rows


def summary(rows):
    assert len(rows)==253 and [r['packet'] for r in rows]==list(range(21,274))
    assert all(r[k]['by']<=r['edges'] for r in rows for k in ('low','deep'))
    assert [r['cleanReads'] for r in rows]==[19]*250+[7,7,11]
    return dict(lines=len(rows),perLine=wire.digest(rows),first=rows[0],last=rows[-1],
                lowMargin=min(r['low']['margin'] for r in rows),
                deepMargin=min(r['deep']['margin'] for r in rows),
                maxDeepWindow=max(r['deep']['window'] for r in rows),
                latestX=max(r[k]['by'] for r in rows for k in ('low','deep')))


def proof():
    assert (slots.WARM,slots.CAP,wire.FRAME,wire.SPAN,wire.GAP)==(4,40,640,22,1570)
    assert flow.drain.separation(GENERAL,wire.SPAN)['separated']
    limits = [paced(4,e) for e in (30,31)]
    for e,limit in zip((30,31),limits,strict=True):
        assert all(paced(q,e)['gap']>=limit['gap'] for q in range(5))
    assert [(p['vMax'],p['gap']) for p in limits]==[(3200,5000),(3307,4839)]
    general,regular = (summary(chain(s)) for s in (GENERAL,wire.GAP))
    for report in (general,regular):
        assert report['lowMargin']==3978 and report['maxDeepWindow']==5
        assert report['latestX']==30
    assert (general['deepMargin'],regular['deepMargin'])==(628,23228)
    return dict(paced=limits,general=general,regular=regular)


def run(source,previous):
    if not __debug__:
        raise ValueError('Active assertions required')
    parent = json.loads(Path(previous).read_text())
    if wire.digest(parent)!=PIN:
        raise ValueError('Different wait_backlog report')
    assert parent['source']==sense.DIGEST and parent['bounds']==backlog.proof()
    files = sense.sources(Path(source))
    anchors(files)
    # Controls exercise the local checks independently of the source hash.
    for name,term in [('Motion.cpp','occupancy = warmup ? MoveQueue::warmupLines : queue.count()'),
                      ('MoveQueue.cpp','a.stepProfile.vMax!=b.stepProfile.vMax'),
                      ('StepExecutor.cpp','entry<=maximum && acceleration'),
                      ('DigitCompensation.h','minimumIntervalScale = 1024;')]:
        assert files[name].count(term)==1
        try:
            anchors(files | {name:files[name].replace(term,'')})
        except AssertionError:
            continue
        raise AssertionError(('Missing source control',name,term))
    return dict(source=sense.DIGEST,builds=parent['builds'],backlog=PIN,bounds=proof(),
                conditional=True,prepared=True,firstGapOnly=True,unconditionalPairReduction=0,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
