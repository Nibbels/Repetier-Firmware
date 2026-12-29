"""X44. Derive the Z age in the active one-step E-primary line from physical Z pulses."""
from functools import lru_cache
from itertools import product
from pathlib import Path
import json
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_singleline as line, wait_mesh as mesh, wait_compare as band

hand,interval,pair = line.hand,line.interval,line.pair
# first correction-only visit, number of negative pulses, extra entry
# phase at each emitting call, first regular wait, ECMP carry, reset.
CASES = dict(five=(17,5,0,15,True,False),one=(22,1,400,15,True,False),
             four=(18,4,190,16,False,False),reset=(19,3,524,15,True,True))
RATIO = 419430
EPOCH,STATE,MOTOR,TARGET,APPLIED = 0x208,0x20d,0x45e,0x46a,0x46e


def targets():
    # An arithmetic consistency check at a deepest point of the profile.
    # No claim that a particular print supplies the edits at the required times.
    depth = mesh.shape(-340,1000,640,340)
    assert depth==-322 and int(mesh.sense.f32(340/6800)*interval.UNIT+0.5)==RATIO
    for n,s,r in ((5,255,20),(4,255,0),(3,254,-10),(1,252,0)):
        assert depth+mesh.offset(s,r)==n and mesh.offset(0,r)==0
    assert depth+mesh.offset(252,-10)==0
    return depth


def stamps(name):
    if name not in CASES:
        raise ValueError('Unknown active history')
    first,n,lag,_,_,reset = CASES[name]
    result = [first*32769+544+lag]
    for j in range(1,n):
        result.append(result[-1]+(17-j)*3001+1+547+lag)
    return result,15 if reset else 128+15-n


def forecast(name,left,delta):
    events,state = stamps(name)
    _,_,_,k,carry,_ = CASES[name]
    price = line.own('carry' if carry else 'fraction',left,delta)+3*(state>=128)
    origin = line.MATCH[k]-price-250
    before = line.TOTAL-events[-1]
    b17 = before+40-origin
    gap = (2+(state&15))*3001-b17
    return price,origin,before,b17,gap


def next_codes(flag):
    """Select the first E pulse by -3321, allowing it to finish by -3090."""
    if flag not in (-4352,-4288):
        raise ValueError('Expected first flag from the two queue exits')
    codes = {}
    for t in range(flag,-3320):
        v = band.following(t)//64+212
        assert band.flag(v)==band.following(t)
        codes.setdefault(v,[t,t])[1] = t
    assert set(codes)==set(range(184+(flag==-4288),201))
    return codes


class Motion(hand.Cpu):
    delay = 0

    def read(self,a):
        if a==0x84:
            self.put(a,self.cy+self.delay,2)
        return super().read(a)

    def boundary(self,pc):
        if pc==68:
            self.cy = 5
        return super().boundary(pc)

    def visit(self,delay=0):
        self.edges,self.delay = [],delay
        self.vector(17)
        assert not self.get(0x20c) and not self.get(0x36)&2 and self.get(0x6f)==2
        assert self.cy+delay<=self.get(0x88,2)


def active(img,slot,name,left):
    """One old exit, two activations, one held step and the actual correction services."""
    first,n,lag,_,carry,reset = CASES[name]
    c = Motion(img,q=0,direction=-1)
    for a,v,w in ((0x6b1,38000,4),(0xa46,1000,4),(0xa4e,1000,4),(line.ACTIVE,line.QUEUE,2),
                  (line.QUEUE+3,0x99,1),(line.COUNT-1,1,1),(line.COUNT,1,1),(0x78b,1,1),
                  (0x88,1000,2),(0x672,13,1),(0x673,13,1),(0x100,2,1),(0x488,1,1),
                  (0x484,320,2),(0x462,1000,4),(MOTOR,1000+n,4),(APPLIED,n,4),(TARGET,n,4),
                  (0x10a,2,1),(0x10b,0,1),(STATE,15,1),(EPOCH,0,4),(hand.E+4,70,1),
                  (interval.ss.RATIO,RATIO,4),(interval.ss.REM,19*RATIO if carry else 0,4)):
        c.put(a,v,w)
    c.symput('Extruder::current',img.addr('extruder'),2)
    line.publish(c,slot,1)
    c.setpair(24,line.QUEUE)
    c.setpair(22,0)
    c.execute(img.find('StepExecutor::finishQueuedSegment('))
    line.arm(c,line.LINE,0)
    line.publish(c,slot,2)
    c.visit()
    assert c.get(line.ACTIVE,2)==0 and c.get(line.COUNT)==1
    assert c.get(interval.ss.REM,4)==RATIO*(20 if carry else 1)
    assert [(a,b) for a,b,t in c.edges]==[('X',1),('X',0)]
    events,state = stamps(name)
    total,observed = 0,[]
    for i in range(30):
        if i==1 and left:
            line.publish(c,slot,3)
        if i==first:
            c.put(TARGET,-322,4)
        settled = reset and i==24
        if settled:
            assert total==760869 and c.get(APPLIED,4)==0 and c.get(STATE)==140
            c.put(TARGET,0,4)
        emitting = i in range(first,first+2*n,2)
        c.visit(lag if emitting else 0)
        assert c.get(line.ACTIVE,2)==line.LINE+65 and c.get(line.LINE+65+60,4)==1
        assert c.state()==(1,0,70,0,-1,0,5)
        assert (line.activation.MOVE in dict((p,t) for p,t,f in c.trace))==(i==0)
        assert [(a,b) for a,b,t in c.edges]==([('Z',1),('Z',0)] if emitting else [])
        age = c.get(EPOCH,4,True)
        if emitting:
            observed.append(total-age)
            assert c.get(STATE)==143-len(observed)
            assert c.get(APPLIED,4)==n-len(observed) and age==-c.edges[0][2]-26-lag
        if settled:
            assert (age,c.cy,c.get(STATE))==(42015,574,15)
            c.put(TARGET,-322,4)
        total += c.get(0x88,2)+1
        remaining = c.symget('stepperWait',4)
        assert total+remaining==line.TOTAL
        if not remaining:
            break
    assert total==line.TOTAL and observed==events and c.get(STATE)==state
    assert c.get(MOTOR,4)==c.get(0x462,4)==1000 and not c.get(APPLIED,4)
    assert c.get(TARGET,4,True)==-322 and c.get(0x10b)&2==0
    assert c.get(EPOCH,4,True)+c.get(0x88,2)+1==total-observed[-1]
    return bytes(c.mem)


def timed(img,mem,device,name,left,delta,cost):
    price,origin,before,b17,gap = forecast(name,left,delta)
    _,_,_,k,carry,_ = CASES[name]
    state = stamps(name)[1]
    c = line.Productive(img)
    c.mem[:] = mem
    c.selection,c.defer = None,True
    old = (213+(origin+581)//64+delta)%256
    b = 128 if k==15 else 192
    c.put(0x47,old)
    c.put(0x48,b)
    c.timer = device(8,64,origin%64,(213+origin//64)%256,(old,b))
    c.timer.flags = 2
    c.timer.pending[2] = 0
    c.vector(17)
    assert c.get(EPOCH,4)==before and c.get(STATE)==state
    assert c.get(line.ACTIVE,2)==0 and c.get(line.COUNT)==left
    assert c.state()==(2+carry,0,70,0,1,0,7) and c.get(interval.ss.REM,4)==(RATIO*(21 if carry else 2))%interval.UNIT
    assert [(a,b) for a,b,_ in c.edges]==[('X',1),('X',0)]
    assert c.samples==[581,c.selection+133] and c.cy==price+180
    assert origin+c.get(0x88,2)+1==line.MATCH[k] and c.phase+160==c.get(0x88,2)
    for (p,t,_),(q,u,_) in zip(c.trace,c.trace[1:]):
        if q==84:
            assert u==c.selection+5
            q,u = c.resume,c.selection
        assert u-t==(5 if q==hand.RETURN else cost(p,q))
    d,flag = origin+c.selection,origin+c.timer.due(2)
    assert flag==((d+133)//64+42)*64
    if k==15:
        assert flag==(-4288 if left else -4352)
    else:
        assert (flag//64+212) in band.BAND
    # Project Timer1 only. No A or other competing interrupt here.
    z = Motion(img)
    z.mem[:] = c.mem
    assert -1<=gap<=290
    for j in range(k,18):
        z.visit()
        assert z.get(0x88,2)==3000 and not z.symget('stepperWait',4)
        assert z.get(line.COUNT)==left and not z.get(line.ACTIVE,2)
        assert any(p==0xecda for p,t,f in z.trace)
        if j<17:
            assert not z.edges and z.get(STATE)==state and z.get(EPOCH,4)==b17-(17-j)*3001
            assert z.cy==1040+6*(state>=128)
        else:
            assert [(a,b) for a,b,_ in z.edges]==[('Z',1),('Z',0)]
            assert z.get(MOTOR,4)==999 and z.get(APPLIED,4,True)==-1
            assert z.get(STATE)==128+(state&15)-1
    return dict(own=price,origin=origin,d=d,flag=flag,age=before,age17=b17,gap=gap)


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    path = root/'tools/task0032/avr_peripherals.py'
    pair.base.verify(path,line.prior.g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    @lru_cache(None)
    def cost(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    slot = line.planned(img)
    rows = {}
    for name,left in product(CASES,(0,1)):
        mem = active(img,slot,name,left)
        rows[name+str(left)] = [timed(img,mem,device,name,left,delta,cost) for delta in (0,10)]
    assert rows['five0'][1]==dict(own=1716,origin=-7928,d=-7160,flag=-4352,age=28039,age17=36007,gap=5)
    assert rows['reset0'][1]['age17']==51017 and rows['four0'][1]['flag']==band.flag(191)
    return dict(cases=16,rows=rows,events={name:stamps(name) for name in CASES})


def check(root,*paths,jobs=4):
    sources = line.activation.owners.check(root)
    assert targets()==-322
    codes = {flag:next_codes(flag) for flag in (-4352,-4288)}
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    per,pcs = rows[0]
    assert {0x3121c,0x2d65e,0x2ee12,0xd8cc,0xe8fa,0xecda}<=set(pcs)
    return dict(source=sources['source'],builds=list(pair.ORDER),perImage=per,codes=codes,
                distinctFetchedAddresses=len(pcs),conditional=True,preparedTargets=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
