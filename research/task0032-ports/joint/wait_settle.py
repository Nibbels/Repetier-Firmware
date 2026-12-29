"""X44. Settle the old E timer before a stationary release with q <= -2."""
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_release as release

end,span,hand = release.end,release.span,release.hand
LAST,PUBLICATION = 47338,19551
OWN = 262
# (net q, lead, direction) just before release. With negative q a
# physical step has already set a direction, and there is no reset.
STATES = ((-2,1,1),(-2,2,-1),(-2,2,1),(-3,2,1))


def eligible(p,d):
    return p<=-2 or (p==-1 and d==-1)


def cut(remaining=OWN):
    """Move the cut before a possibly running non-nested COMPA."""
    step = (36+2)*64+end.RESPONSE
    service = 42*64+end.RESPONSE
    stop = service+1
    if type(remaining) is not int or not 0<=remaining<LAST-PUBLICATION-stop:
        raise ValueError('Cut outside the final constant interval')
    short = LAST-stop-remaining
    # Use only d >= 2 from the suffix calculation. Its first credited
    # gap was LAST and must now end at the earliest possible cut.
    earlier = end.reverse(36,short,PUBLICATION)
    available = short-PUBLICATION
    # At the last publication A is already enabled if executable.
    # No reset since an earlier physical step, so zero wait word.
    first = 2*service+1
    second = first+step
    return dict(stop=stop,rewind=remaining,last=short,available=available,
                earlier=earlier['earlier'],longSuffix=earlier['longSuffix'],
                first=first,second=second,step=step,margin=available-second)


def idle():
    """States left with the preceding timer off. Advance, no drain."""
    a = cut(OWN)
    assert end.RESPONSE==3963+OWN+9 and end.FIRST==19585
    assert end.end.ceil(2*end.end.CLOCK,end.isqrt(end.end.G))==LAST
    assert LAST-PUBLICATION==release.INNER and end.reverse(36,LAST,PUBLICATION)['maximum']==3
    assert a['stop']==release.stopped()['settle']==6923 and a['step']==6666<a['stop']
    assert a['earlier']==1 and end.due(a['longSuffix'],a['step'])>=end.end.CAP
    assert a['available']==20602 and a['second']==20511 and a['margin']==91
    # A sequence beginning at the final inner publication has -q <= 4.
    # If still eligible at the cut, it already consumed two pulses,
    # leaving -q <= 2. A further pulse then fits before the last X.
    old = end.end.ceil(end.speed(2)*end.end.LARGE,end.end.Q)
    assert old==3 and 1+old-2==2
    assert a['second']+a['step']<LAST-PUBLICATION
    # No reverse eligibility at the cut. In the final constant
    # interval P was nonpositive and can only approach zero.
    states = []
    for q,h,d in product((-2,-3),range(3),(-1,1)):
        assert q+h<=0
        if not eligible(q+h,d):
            states.append((q,h,d))
    assert tuple(states)==STATES
    return dict(cut=a,oldLead=old,states=states)


def chains(q,d,n):
    """A services between release and the Z entry, excluding a fresh start."""
    if q not in (-3,-2) or d not in (-1,1) or n not in (2,3):
        raise ValueError('Expected two or three steps, known direction')
    count = -q-n
    if count<0:
        return None
    return 'D'*(d==1)+'P'*count or None


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    settled = idle()
    gate = release.bounds()
    result = []
    for k,options in gate['remaining'].items():
        for n,index in options:
            # At the entry no A may be in flight. If none has run
            # since release, the covered fresh case would apply.
            assert not span.row(k,(n,False,0),fresh=True)['open']
            for start in (2,3):
                paths = {chains(q,d,n) for q,h,d in STATES if -q==start}
                for path in sorted(paths-{None}):
                    assert path in ('D','DP')
                    lo,hi = gate['prior']['at'+str(k)][path[-1]]
                    if path=='D':
                        limit = hi
                    else:
                        # The pulse cannot precede its own flag. Do
                        # not assume there was another Z wait at #15.
                        flag = (hi//64)*64
                        limit = release.older([flag],'D')[1]
                    result.append(dict(entry=k,pending=n,target=index,atRelease=start,
                                       path=path,previous=[lo,hi],directionBy=limit,
                                       age=span.MATCHES[k]-limit))
    assert [(r['entry'],r['pending'],r['path'],r['age']) for r in result]==[
        (15,3,'D',1086),(16,2,'D',1527),(16,2,'DP',4087),(16,3,'D',1527)]
    return dict(settled=settled,paths=result)


def service(c):
    p,h,_,w,d,draining,mask = c.state()
    assert p<=0 and w==draining==0 and mask==7
    expected = 'I' if not eligible(p,d) else 'D' if d==1 else 'P'
    assert end.interval.compare(c,36)==-int(expected=='P')
    assert c.trace[:2]==[(4*21,7,0),(0xd8cc,10,0)]
    assert c.state()[3]==0
    if expected=='I':
        assert c.state()[-1]==5 and not c.samples
    else:
        assert c.samples==[span.SAMPLE[expected]+2] and c.cy==span.PRICE[expected]+2
        assert c.state()[-1]==7 and c.state()[4]==-1
    return expected


def evaluate(root,inputs):
    files = release.motion.sense.sources(root)
    release.motion.anchors(files)
    order = release.motion.mesh.ordered
    order(files,'StepExecutor.cpp','inline void StepExecutor::updateAdvanceSteps(',
          'HAL::forbidInterrupts();','Printer::extrusionOutput.trackLead(lead);',
          'HAL::allowInterrupts();')
    order(files,'StepExecutor.cpp','const uint16_t completedRate=clock.peak;',
          'updateAdvanceSteps(*move,completedRate);','return delay+directAnchor;')
    order(files,'ExtrusionOutput.h','void setLeadSteps(int16_t steps)',
          'leadSteps_ = steps;', 'addSteps(difference);','void armTimer(',
          'if (!(mask & _BV(EXTRUDER_OCIE)))','startTimer(pending, mask);')
    order(files,'HAL.cpp','void ExtrusionOutput::serviceTimerCompare()',
          'if (cooldownRemaining_)','if (direction_ == direction)',
          'Extruder::timedStep(pendingSteps_, remaining);',
          'else if (canChangeDirection(pending))','direction_ = direction;',
          'schedulePhysicalECompare(cooldownRemaining_);','stopTimer();')
    img = inputs[1]
    slot = img.addr('PrintLine::queue')
    pc = img.find('StepExecutor::updateAdvanceSteps(')
    assert (slot,pc)==(0xc63,0x312a8)
    # Include the single remaining pulse after a successful reversal
    # as well as a genuinely held opposite singleton.
    runs = []
    for p,h,d in product(range(-4,1),range(3),(-1,1)):
        c = hand.Cpu(img,q=p-h,lead=h,direction=d,delta=0,armed=True)
        path = ''
        while c.state()[-1]==7:
            assert len(path)<6
            path += service(c)
        assert path==('D'*(p<=-2 and d==1)+'P'*(-p if eligible(p,d) else 0)+'I')
        assert c.state()[0]==(-1 if p==-1 and d==1 else 0)
        runs.append(path)
    # At the old ineligible comparison the timer stops. All old
    # OCR differences are allowed when the final zero is published.
    paths = {}
    for (q,h,d),delta in product(STATES,range(256)):
        c = hand.Cpu(img,q=q,lead=h,direction=d,delta=0,armed=True)
        assert service(c)=='I' and c.state()==(q+h,h,0,0,d,0,5)
        c.mem[0x46] = (c.mem[0x47]-delta)%256
        c.setpair(24,slot)
        c.setpair(22,0)
        c.execute(pc)
        assert c.state()==(q,0,0,0,d,0,7) and len(c.samples)==1
        assert (c.mem[0x47]-c.mem[0x46])%256==min(delta,2)
        word = ''
        while c.state()[-1]==7:
            assert len(word)<5
            word += service(c)
        assert word=='D'*(d==1)+'P'*(-q)+'I'
        assert c.state()==(0,0,0,0,-1,0,5)
        paths[word] = paths.get(word,0)+1
    assert paths=={'DPPI':512,'PPI':256,'DPPPI':256} and len(runs)==30
    return dict(services=len(runs),releases=sum(paths.values()),paths=paths)


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = end.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(end.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0x312a8,0x31314,0x2ee78,0x2edac,0xda80,0xdae8}<=set(pcs)
    return dict(proof=proof,builds=list(end.pair.ORDER),distinctFetchedAddresses=len(pcs),
                perImage=first,conditional=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
