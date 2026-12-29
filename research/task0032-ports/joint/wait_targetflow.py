"""X44. Two foreground publications, the first Lower and the three delayed Z requests."""
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
import json
import runpy
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_age as age, wait_publish as pub

line,mesh,pair = age.line,age.mesh,age.pair
CASES = {'five':(255,20), 'four':(255,0), 'one':(252,0)}
MODEL,OFFSET,GATE,GRID = 0x428,0x8f9,0x43c,0xaa3
ACTIVATE,COMPB = 32769,4096


def sources(root):
    digest = pub.sources(root)
    files = mesh.sense.sources(root)
    mesh.anchors(files)
    order = mesh.ordered
    order(files,'Motion.cpp','FirstModelLayer::hasModelIntent(', 'Printer::senseOffsetMinimum.publish(',
          'Printer::layers.recordPlannedMove(', 'MotionPlanner::updateLookahead(queue);')
    order(files,'SenseOffsetMinimum.h','FLAG_JOIN_FIRST_LAYER = 32;',
          'ordinaryHost&&!prime&&move.isXOrYMove()&&(move.joinFlags&FLAG_JOIN_EXTRUDING)',
          'move.joinFlags|=FLAG_JOIN_FIRST_LAYER;', 'Change activate(',
          'if(!minimum_){minimum_=executedZ;return Change::First;}',
          'if(executedZ<minimum_){minimum_=executedZ;resetPending_=true;return Change::Lower;}',
          'candidate(move)&&move->primaryAxis<=Y_AXIS;')
    order(files,'StepExecutor.cpp','void StepExecutor::initializeQueuedPath(',
          'Printer::senseOffsetMinimum.activate(', 'FirstModelLayer::Change::Lower',
          'if (!Printer::senseOffsetMinimum.continuesAtMinimum(',
          'Printer::senseOffsetControl.revokeObservationLocked();')
    order(files,'PrintLayers.h','if (move.movesZ)','pendingLayerSteps_ = move.zSteps',
          'if (!move.positiveExtrusion)','int32_t layerSteps = pendingLayerSteps_;',
          'previousLayerSteps_ = currentLayerSteps_;','currentLayerSteps_ = layerSteps;',
          'if (previousLayerSteps_ > layerSteps)','previousLayerSteps_ = 0;',
          'if (!previousLayerSteps_)','fadeStartSteps_ = layerSteps;')
    order(files,'PressureFeatures.cpp','Printer::senseOffsetMinimum.activeAtMinimum(',
          '!controller.offsetEditingLocked() && Printer::senseOffsetMinimum.takeResetLocked();',
          'if (clearSense)', 'Printer::zOffset.clearSenseOffset(')
    order(files,'Commands.cpp','if (HAL::takeCompensationTick()) {','recalculateZCompensation();',
          'const bool regulated = serviceTemperatureTick();','serviceStrainGauge();')
    order(files,'HAL.cpp','volatile bool compensationTick = false;', 'PWM_OCR += 64;',
          'compensationCountdown=62;', 'compensationCountdown=longCompensationPeriod?63:62;',
          'compensationTick=true;')
    order(files,'BedCompensation.h','float(riseSteps) / float(spanSteps)',
          'float(uint64_t(uint32_t(rise)) * overlap)', 'float(uint64_t(fadeSpan) * layerSpan)',
          'if (geometry.previousLayerSteps < geometry.fadeEndSteps && geometry.fadeEndSteps <= geometry.currentLayerSteps)',
          'if (geometry.previousLayerSteps < geometry.fadeStartSteps && geometry.fadeStartSteps < geometry.currentLayerSteps)',
          'return {correction, extrusionRatio(rise, fadeSpan)};')
    order(files,'ExtrusionCompensation.h','INT32_C(8388608);','lroundf(ratio * float(unitsPerStep))')
    order(files,'CmpCadence.h','slow = 15;', 'idleTicks = 3001;', 'slowestTicks = (slow + 2U) * idleTicks;')
    order(files,'StepExecutor.cpp','void StepExecutor::serviceCorrectionBetweenSlots()',
          'if (cmpBetweenSlotsAllowed(PrintLine::queue.active()) && motorWake.readyFor(4))',
          'stepSlowedZCompensation();')
    order(files,'ZMotion.cpp','int32_t ZMotion::stepCorrection()', 'if (TIFR1 & _BV(OCF1A))',
          'if (elapsed < CmpCadence::ticks(level))','if (correctionLimited(pending > 0))',
          'startPulse(direction);','appliedCorrection_ += direction;')
    return digest


def ratio_ceiling(depth):
    """Maximal quantized ECMP with local depth strictly below total relief."""
    if type(depth) is not int or not 1<=depth<=65535:
        raise ValueError('Expected positive 16-bit relief')
    # Both ordered crossings scale by overlap/layerSpan <= 1. Allow one
    # relative binary32 ulp for each conversion and the final division.
    eps = Fraction(1,1<<23)
    upper = Fraction(depth-1,20*depth)*(1+eps)**2/(1-eps)
    return int(upper*age.interval.UNIT+Fraction(1,2))


def visits(first_sample,first_store,second_sample,second_store):
    """0 = before the first productive Timer1, 1 = afterwards."""
    events = first_sample,first_store,second_sample,second_store
    if tuple(sorted(events))!=events or not all(v in (0,1) for v in events):
        raise ValueError('Expected two serial foreground calculations')
    if not second_sample:
        # Even if the second STORE straddles the first step, the ratio
        # at that booking is from the first position, after publication 1.
        assert not first_store
        return 'deepest'
    # The second X step is still outstanding at the delayed publication.
    return 'sameXY'


def minimum_sense(change,shape_drop):
    # The two nearest-integer errors together cost at most one step.
    if type(change) is not int or type(shape_drop) is not int or change<0 or shape_drop<0:
        raise ValueError('Expected unsigned step counts')
    return max(0,((change-shape_drop-1)*100+127)//128)


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    assert age.targets()==-322 and line.first_period(42,228570)==line.TOTAL
    assert ratio_ceiling(65535)==419424<age.RATIO
    # For 1 <= fade start <= 1280 and z=1000, the fade can remove
    # at most ceil((1000-1)/20)=50 steps from any local depth.
    reduction = (1000-1+19)//20
    assert max(mesh.shape(-340,1000,start,340)+340 for start in range(1,1281))==reduction
    cuts = [visits(*([0]*i+[1]*(4-i))) for i in range(5)]
    assert cuts.count('sameXY')==3 and cuts.count('deepest')==2
    # First fresh compensation request after activation, the next one,
    # then the deadline of that second request. No missed or merged tick.
    periods = max(sum(row) for row in ((62,63,62),(63,62,63)))
    limit = ACTIVATE+(periods+1)*COMPB
    quiet,required = {},{}
    stock = reduction+(128*180+100)//100
    assert stock==281
    for name in CASES:
        first,n,_,_,_,reset = age.CASES[name]
        assert not reset and n+322>stock
        required[name] = dict(anyFade=minimum_sense(n+322,reduction),fixedFade=minimum_sense(n+322,0))
        assert 180<required[name]['anyFade']<=required[name]['fixedFade']<=CASES[name][0]
        quiet[name] = line.TOTAL+(first-1)*ACTIVATE
        assert quiet[name]>limit
    return dict(nonmaximum=ratio_ceiling(65535),drop=reduction,cuts=cuts,quiet=quiet,
                stock=stock,minimumSense=required,
                periods=periods,limit=limit,margin=min(quiet.values())-limit)


def foreground(c,pc,cost):
    before = c.sp
    c.execute(pc)
    assert c.trace[-1][0]==age.hand.RETURN and c.sp==before and not c.return_stack
    for (p,t,_),(q,u,_) in zip(c.trace,c.trace[1:]):
        assert u-t==(5 if q==age.hand.RETURN else cost(p,q))
    return c.cy


def prepare(img,name,minimum,pending):
    s,r = CASES[name]
    _,n,_,_,carry,_ = age.CASES[name]
    c = age.Motion(img,q=0,direction=-1)
    # Same stationary predecessor and held E clock as wait_age. The measured
    # profile, existing offset and layer state enter instead of a target/ratio.
    for a,v,w in ((0x6b1,38000,4),(0xa46,1000,4),(0xa4e,1000,4),(line.ACTIVE,line.QUEUE,2),
                  (line.QUEUE+3,0x99,1),(line.COUNT-1,1,1),(line.COUNT,1,1),(0x78b,1,1),
                  (0x88,1000,2),(0x672,13,1),(0x673,13,1),(0x100,2,1),(0x488,1,1),
                  (0x484,320,2),(0x462,1000,4),(age.MOTOR,1000+n,4),(age.APPLIED,n,4),
                  (0x10a,2,1),(0x10b,0,1),(age.STATE,15,1),(age.EPOCH,0,4),(age.hand.E+4,70,1),
                  (age.interval.ss.REM,19*age.RATIO if carry else 0,4),
                  (MODEL,minimum,4),(MODEL+4,1280,4),(MODEL+8,pending,1),(MODEL+9,0,1),
                  (0x432,-1,2),(0x434,300,2),(0x436,7500,2),(GATE,4,1),
                  (OFFSET,r,4),(OFFSET+4,0,4),(OFFSET+8,s,2),(OFFSET+10,mesh.offset(s,r),4),
                  (GRID+288,2,1),(GRID+289,2,1),(GRID+290,0,2),(GRID+292,340,2),(GRID+298,1,1)):
        c.put(a,v,w)
    c.symput('Extruder::current',img.addr('extruder'),2)
    for i,steps in enumerate((152.38,152.38,1280,280)):
        c.symput('Printer::axisStepsPerMM_',int.from_bytes(struct.pack('<f',steps),'little'),4,i*4)
    for i,value in enumerate((0,1000,640,640)):
        c.symput('Printer::layers',value,4,i*4)
    for x,row in enumerate(((10,10,30),(10,340,0),(30,0,0))):
        for y,value in enumerate(row):
            c.put(GRID+24*x+2*y,value,2)
    assert c.get(age.TARGET,4)==c.get(age.interval.ss.RATIO,4)==0
    return c


def enqueue(c,slot,index):
    # wait_singleline plus the ordinary supported model mark BEFORE lookahead.
    ptr = line.QUEUE+65*index
    assert c.get(line.COUNT)==1 and c.get(line.ACTIVE,2)==ptr-65
    c.mem[ptr:ptr+65] = slot
    assert c.get(ptr)==8 and c.get(ptr+2)==3
    c.put(ptr,8|32)
    c.setpair(24,line.QUEUE)
    c.execute(c.img.find('MotionPlanner::updateLookahead('))
    assert c.get(ptr)==(13|32)
    c.put(ptr,c.get(ptr)|128)
    c.r[24] = 1
    c.execute(c.img.find('MoveQueue::publish('))
    assert c.r[24]==1 and c.get(line.COUNT)==2
    c.execute(c.img.find('MoveQueue::extendLookahead('))
    assert c.get(ptr+54,4)==0 and c.get(ptr)&32


def replay(img,slot,name,mode,cost,device):
    first,n,lag,_,carry,_ = age.CASES[name]
    minimum = 1000 if mode in ('equal','pending') else 1050
    c = prepare(img,name,minimum,int(mode=='pending'))
    def publish(goal):
        duration = foreground(c,0x7442,cost)
        assert c.get(age.TARGET,4,True)==goal and c.get(age.interval.ss.RATIO,4)==age.RATIO
        assert {0x7498,0x7900,0x7910} <= {p for p,t,f in c.trace}
        return duration
    times = [publish(n)]
    enqueue(c,slot,1)
    c.setpair(24,line.QUEUE)
    c.setpair(22,0)
    c.execute(img.find('StepExecutor::finishQueuedSegment('))
    c.visit()
    activation = c.cy
    assert c.get(0x88,2)+1==ACTIVATE and not c.edges
    assert c.get(line.ACTIVE,2)==line.LINE and c.get(MODEL,4)==1000
    assert c.get(MODEL+8)==(mode!='equal') and c.get(GATE)==4
    times.append(publish(n))
    times.append(foreground(c,img.find('Commands::serviceStrainGauge()'),cost))
    assert not c.get(MODEL+8) and c.get(age.TARGET,4)==n
    assert c.get(OFFSET+8,2)==(CASES[name][0] if mode=='equal' else 0)
    assert c.get(GATE)==(4 if mode=='equal' else 1)
    assert activation+sum(times[1:])<ACTIVATE
    for i in range(1,23):
        if i==3 and mode=='early':
            available = ACTIVATE-c.cy
            times.append(publish(-322))
            assert times[-1]<available
            c.visit()
            assert [v for a,v,_ in c.edges if a=='Z']==[1,0] and c.get(age.APPLIED,4)==n-1
            return dict(own=times,pulseInFirstLine=i)
        c.visit()
        assert not c.edges and c.get(line.ACTIVE,2)==line.LINE
        assert c.get(0x88,2)+1==(40988 if i==22 else ACTIVATE)
        assert i*ACTIVATE+c.get(0x88,2)+1+c.symget('stepperWait',4)==line.TOTAL
    assert c.get(0x88,2)+1==40988 and not c.symget('stepperWait',4)
    enqueue(c,slot,2)
    c.visit()
    assert c.state()==(1,0,70,0,-1,0,5) and c.get(0xa46,4)==1001
    assert c.get(age.interval.ss.REM,4)==age.RATIO*(20 if carry else 1)
    use = first-int(mode=='quiet')
    for i in range(use):
        c.visit()
        assert not c.edges and c.get(line.ACTIVE,2)==line.LINE+65
        assert not c.get(MODEL+8) and c.get(MODEL,4)==1000
        assert c.get(0x88,2)+1==ACTIVATE
    available = ACTIVATE-c.cy
    assert c.get(age.EPOCH,4,True)>=17*3001 and not c.get(0x20c)
    times.append(publish(n if mode=='equal' else -322))
    assert times[-1]<available and c.get(GATE)==(4 if mode=='equal' else 2)
    if mode=='quiet':
        c.visit()
        assert [(a,v) for a,v,_ in c.edges]==[('Z',1),('Z',0)] and c.get(age.APPLIED,4)==n-1
        return dict(own=times,pulseInSecondLine=use)
    if mode=='equal':
        c.visit()
        assert not c.edges and c.get(age.APPLIED,4)==n
        return dict(own=times,pulseInSecondLine=False)
    stamps = []
    total = first*ACTIVATE
    for i in range(first,30):
        pulse = i in range(first,first+2*n,2)
        c.visit(lag if pulse else 0)
        assert [(a,v) for a,v,_ in c.edges]==([('Z',1),('Z',0)] if pulse else [])
        if pulse:
            stamps.append(total-c.get(age.EPOCH,4,True))
        total += c.get(0x88,2)+1
        assert total+c.symget('stepperWait',4)==line.TOTAL
        if total==line.TOTAL:
            break
    assert (stamps,c.get(age.STATE))==age.stamps(name)
    assert not c.get(age.APPLIED,4) and c.get(age.MOTOR,4)==1000
    result = age.timed(img,bytes(c.mem),device,name,0,10,cost)
    return dict(own=times,stamps=stamps,exit=result)


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    @lru_cache(None)
    def cost(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    pub.writers(img)
    assert img.addr('Printer::zOffset')==OFFSET and img.addr('Printer::senseOffsetMinimum')==MODEL
    assert img.addr('Printer::senseOffsetControl')+10==GATE
    assert [img.addr(k) for k in img.symbols if 'workingMeshE.lto_priv' in k]==[GRID]
    path = root/'tools/task0032/avr_peripherals.py'
    pair.base.verify(path,line.prior.g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    slot = line.planned(img)
    rows = {name:{mode:replay(img,slot,name,mode,cost,device)
                  for mode in ('late','early','equal','pending','quiet')} for name in CASES}
    assert all(row['late']==row['pending'] for row in rows.values())
    return rows


def check(root,*paths,jobs=4):
    proof = bounds()
    digest = sources(Path(root).resolve())
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert {0x7442,0x7900,0x7910,0x9034,0x9198,0x2d65e,0xecda}<=set(pcs)
    return dict(builds=list(pair.ORDER),proof=proof,source=digest,perImage=per,
                distinctFetchedAddresses=len(pcs),conditional=True,preparedProfile=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
