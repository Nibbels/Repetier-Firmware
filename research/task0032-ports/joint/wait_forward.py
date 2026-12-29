"""X44 positive E at the stationary Z wait. SOURCE 2995.zip 1431.zip [3000.zip 1436.zip]."""
from itertools import product
from math import isqrt
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from advance import interval
from joint import wait_grant_pair as pair, wait_mesh as mesh, zqueue_sense as sense
import solo_block_terminal as end

hand,age = interval.hand,interval.native.age


def anchors(files):
    order = mesh.ordered
    order(files,'StepExecutor.cpp','uint32_t StepExecutor::finishQueuedSegment(',
          'if (queuedExitEnergy && queuedRate && move.stepsRemaining==0)',
          'finishMove(move,true);','PrintLine::queue.activateFront();','initializeQueuedPath(*next);',
          'queuedRate=0;', 'queuedExitEnergy=0;', 'updateAdvanceSteps(move,0);',
          'finishMove(move,true);','return 1000;')
    order(files,'HAL.cpp','if (!PrintLine::hasActiveQueuedMove())','stepSlowedZCompensation();',
          'cmpWait = StepExecutor::needCmpWait();','if (!cmpWait)',
          'delay = StepExecutor::performQueueMove();','Printer::extrusionOutput.onIdleTick();')
    order(files,'ExtrusionOutput.h','pendingSteps_ - leadSteps_;','int16_t difference = steps - leadSteps_;',
          'leadSteps_ = steps;', 'addSteps(difference);','bool drain()', 'setLeadSteps(0);',
          'draining_ = pending != 0;', 'void onIdleTick()', 'setLeadSteps(0);',
          'return !advanceEnabled_ || pending >= 2 || pending <= -2 || draining_;')
    order(files,'Commands.cpp','const bool queueAndZSettled = !PrintLine::hasLines() && !Printer::needsCMPwait();',
          'if (queueAndZSettled && !paused && !PrintLine::directMoveActive())',
          'settled = advance.drain();','advance.cancelDrain();')
    assert {k:v.count('.drain(') for k,v in files.items() if '.drain(' in v}=={
        'Commands.cpp':1,'PrintJob.cpp':1,'PrintPause.cpp':2,'Printer.cpp':1}


def geometry():
    result = {}
    for name,_,_,lines in age.inputs.inputs():
        for n,e,gain in lines:
            assert n>=2 and 0<=7*e<=n and 0<=gain<=152
            if e:
                last = (e-1)*n//e
                assert last<=n-7 and last<n-2
        result[name] = (len(lines),min(n for n,_,_ in lines),sum(e for _,e,_ in lines))
    assert result=={'short':(256,30,896),'mixed':(256,7,734),'long':(1,12191,896)}
    return result


def margin(gap,publication,lag,first):
    """No pulse at the right boundary is credited."""
    if not all(type(v) is int and v>0 for v in (gap,publication,lag,first)):
        raise ValueError('Expected positive integer clocks')
    return gap-max(publication,lag)-first


def timing(root,arduino,native):
    # Observe the intact native Timer1 graph and all interval calculations.
    published,rows = [],[]
    linked,prices = age.density.linked,interval.service
    def capture(g,entry,ins,irq,*args):
        published.append(end.publication(g,ins,irq['cost'],irq['target']))
        return linked(g,entry,ins,irq,*args)
    def measured(*args):
        result = prices(*args)
        rows.extend(result)
        return result
    with patch.object(age.density,'linked',capture),patch.object(interval,'service',measured):
        interval.run(root,arduino,native)
    own, = published
    with ZipFile(arduino) as z:
        irq,price = end.timing(z)
        assert '65536 exact shared distance-energy period values PASS' in z.read(
            'host/energy-period-exact.txt').decode()
    publication = end.response(irq,own)
    # The last X slot ends at zero energy. The rest triangle has
    # denominator <= sqrt(G/2), the ordinary step <= sqrt(G).
    assert end.G==457140 and end.CLOCK==16000000 and isqrt(end.G)==676
    gap = end.ceil(2*end.CLOCK,isqrt(end.G))
    assert (own,publication,gap,price['first'])==(1284,19551,47338,19585)
    margins = {i:margin(gap,publication,lag,price['first'])
               for i,spacing,_,_,_,_,lag,*_ in rows if spacing==7307}
    assert margins=={36:1502,37:1438,38:1374,39:1310,40:1246}
    return dict(lastGap=gap,publication=publication,first=price['first'],margins=margins)


def projection(img,mode,queue,waiting):
    # Prepared subroutine calls, no elapsed peripheral time between them.
    # (q,lead,direction) at the stationary release.
    q,lead,d = {'held':(1,0,-1),'reverse':(-2,2,-1),'zero':(0,0,1)}[mode]
    count = 2 if queue=='occupied' else 1
    ptr = img.addr('PrintLine::queue')
    assert ptr==0xc63
    c = hand.Cpu(img,q=q,lead=lead,direction=d)
    for a,v,w in ((0x168b,ptr,2),(0x168e,count,1),(0x168f,count,1),(ptr+3,0x99,1),
                  (0x78b,1,1),(0x88,1000,2),(0x672,13,1),(0x673,13,1),(0x100,2,1),
                  (0x488,1,1),(0x484,320,2),(0x46a,-400 if waiting else 0,4),
                  (0x462,1000,4),(0x20d,15,1),(0x208,0,4),(hand.E+4,70,1)):
        c.put(a,v,w)
    c.setpair(24,ptr)
    c.setpair(22,0)
    c.execute(img.find('StepExecutor::finishQueuedSegment('))
    pcs = {pc for pc,_,_ in c.trace}
    assert {0x2d0a2,0x312a8,0x2d0aa,0x2c970,0x2d108}<=pcs
    assert int.from_bytes(c.r[22:26],'little')==1000
    assert c.mem[0x168b:0x1690]==bytes((0,0,1,count,count-1))
    state = (q,0,70,0,d,0,7 if q<0 else 5)
    assert c.state()==state
    if queue=='refill':
        c.r[24] = 1
        c.execute(img.find('MoveQueue::publish('))
        assert c.r[24]==1 and c.mem[0x168b:0x1690]==bytes((0,0,1,2,1)) and c.state()==state
    if waiting:
        c.vector(17)
        assert {0xec26,0xecda} <= {p for p,_,_ in c.trace}
        assert c.get(0x88,2)==3000 and c.state()==state
        assert c.get(0x168b,2)==0 and c.get(0x168f)==int(queue!='empty')
    # One AllOutputs decision up to the instruction after SREG restore.
    c.setpair(24,1)
    c.setpair(22,0)
    c.execute(img.find('Commands::waitForMotion('),stop=(0xa00c,))
    pcs = {p for p,_,_ in c.trace}
    drain = queue=='empty' and not waiting
    assert c.trace[-1][0]==0xa00c and (interval.DRAIN in pcs)==drain
    assert (0x9fee in pcs)==(queue=='empty')
    if not drain:
        assert c.state()==state
    steps = []
    for _ in range(2):
        if c.state()[-1]==7:
            steps.append(interval.compare(c,36))
    expected = [-1,-1] if q<0 else [0,1] if q>0 and drain else []
    assert steps==expected
    return steps


def probes(paths):
    ref = hand.cold_boot.linked.Image(paths[0],interval.BOARD)
    results = []
    for k,path in enumerate(paths):
        img = pair.read(path,k,ref)
        img.code = pair.Instructions(img,ref)
        cases = [projection(img,*case) for case in product(
            ('held','reverse','zero'),('occupied','empty','refill'),(False,True))]
        results.append((cases,img.code.used))
    assert all(v==results[0] for v in results)
    rows,pcs = results[0]
    assert len(rows)==18 and rows.count([0,1])==1 and rows.count([-1,-1])==6
    assert {0xec26,0xecda,0xa046,0x2eeb0,0x17056,0x2cfa6,0xda80} <= pcs
    return dict(cases=len(rows),addresses=len(pcs))


def check(root,*paths):
    if not __debug__ or len(paths) not in (2,4):
        raise ValueError('Expected active assertions and two or four builds')
    root,*paths = (Path(p).resolve() for p in (root,*paths))
    anchors(sense.sources(root))
    if len(paths)==4:
        pair.bind(paths)
    times = timing(root,*paths[:2])
    return dict(builds=pair.ORDER[:len(paths)],timing=times,profiles=geometry(),
                prepared=probes(paths),conditional=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
