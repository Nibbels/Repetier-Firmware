"""X44. Empty queue with remaining Z correction at the last TX and heater CLI."""
from collections import Counter
from functools import partial
from itertools import product
from pathlib import Path
import json
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_clear as clear, wait_pulse as pulse

c,entry = pulse.c,clear.entry
ROUTES = ('zeroTarget','positive','negative')
# Under the empty-queue premises the 3000 exit is common to all routes.
TAIL = clear.idle.IDLE|{0x30f8e:0x30fb0,0xe816:0xe822}
FLAGS = {0xe858:0xe85a,0xe862:0xe864}
READY = {0xec3c:0xec3e,0x31052:0x3105c}
FUTURE = {0x31076:0x31078,0x3108c:0x3108e}
COST = dict(unready=384,limited=466,retry=602,future=595)
FRESH = dict(any=202,credit=199,full=170,fullCredit=167)
ORIGINAL = clear.verify


def verify(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    old = ORIGINAL(g,start,ins,irq)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    c.deadline.anchors(ins,irq)
    assert c.LEVELS==c.deadline.cadence()
    op = partial(c.deadline.slots.axes.op,ins)
    for p,q in ((0xe816,0xe822),(0x31052,0x3105c),(0x3108c,0x31090),(0xe6d8,0xe6e2)):
        assert irq['target'](ins[p][2])==q
    assert [op(p) for p in (0x30fc4,0x31004,0xe858,0xe862,0xec3c,0xe796)]==[
        ('sbrs','r24, 2'),('cpse','r24, r1'),('sbis','0x16, 1'),('sbis','0x16, 1'),
        ('sbrc','r24, 2'),('sbis','0x16, 1')]
    assert [op(p) for p in range(0xecda,0xece6,2)]==[
        ('ldi','r19, 0xb8'),('mov','r12, r19'),('ldi','r19, 0x0b'),
        ('mov','r13, r19'),('mov','r14, r1'),('mov','r15, r1')]
    assert ins[0xe6d8][1]==ins[0x31052][1]=='brlt'
    assert ins[0xe816][1]=='brcs' and ins[0x3108c][1]=='brge'
    source, = (u for u in g if u[0]==0xec26)
    finish, = (u for u in g if u[0]==0xe7a8)
    def suffix(route,extra):
        gates = TAIL|entry.ROUTES[route]|extra
        times = clear.path(g,source,None,gates,cost,0)
        assert set(times)-blocked=={source}
        assert {0xebf0,0xebf4,0xecda,0x30fb0,0xe854}<={u[0] for u in times}
        assert all(any(v in times and gates.get(u[0],v[0])==v[0] for v in g[u])
                   for u in times if g[u])
        last, = (u for u in times if not g[u])
        assert last[0]==0xe6a2
        return times[last]+5
    def fresh(extra):
        choices = clear.idle.FRESH|extra
        times = clear.path(g,start,finish,choices,cost,8)
        opened = sorted((u[0],t) for u,t in times.items() if u not in blocked)
        assert [p for p,t in opened]==[0xe7a4,0xe7a6,0xe7a8]
        assert [t for p,t in opened]==list(range(times[finish]-2,times[finish]+1))
        return opened[0][1]
    groups = dict(unready={0x30fc4:0x30fc6},limited={0x31004:0x31006},
                  retry=READY,future=READY|FUTURE)
    rows = {k:[suffix(r,FLAGS|d) for r in ROUTES] for k,d in groups.items()}
    loose = [suffix(r,{}) for r in ROUTES]
    assert loose==[587,604,610]
    assert {k:max(v) for k,v in rows.items()}==COST
    prefix = dict(any=fresh({}),credit=fresh({0xe6d8:0xe6e2}),full=fresh({0xe716:0xe780}),
                  fullCredit=fresh({0xe716:0xe780,0xe6d8:0xe6e2}))
    assert prefix==FRESH
    return old,dict(routes=ROUTES,old=rows,loose=loose,fresh=prefix)


def level(state,remaining,elapsed):
    """Distinguish a direction reset from the braking steps near the target."""
    if state not in pulse.STATES or not 1<=abs(remaining)<=322:
        raise ValueError('Expected a nonzero signed Z correction')
    same = (state>=128)==(remaining<0)
    current = state&15 if same and elapsed<pulse.IDLE else 15
    return max(current,16-abs(remaining))


def cases():
    for motor,d,amount,zero in product(pulse.MOTORS,(-1,1),(1,2,8,15,16,17,320,321,322),(False,True)):
        if motor in ('pending','start'):
            yield motor,d*amount,zero,15,61001
            continue
        for state in (15,0,128,142):
            # One age on either side of the pulse test and a due retry.
            k = c.LEVELS[level(state,d*amount,0)]
            for age in (1,k-800,61001):
                yield motor,d*amount,zero,state,age


class Empty(pulse.clamp.Probe):
    def visit_empty(self,inputs,motor,delta,zero,state,age):
        self.trace,self.site,self.phase,self.samples = [],None,None,{}
        self.entry_counter,self.extra,self.tx,self.top = 0,0,84,3000
        self.tops,self.slots,self.mask,self.ocf = [],[],5,0
        ready = motor in ('ready','wake')
        for a,v in ((0x6f,2),(0x6e,5),(0x100,2),(0x107,1),(0x108,1),(0x30,8),
                    (0x487,1),(0x488,1),(0x20d,state),(0x168f,0),(0x78b,1),
                    (0x672,8 if motor=='start' else 12),(0x673,12 if motor=='ready' else 8)):
            self.put(a,v)
        for a,v in ((0x88,self.top),(0x484,320),(0x482,1664)):
            self.put(a,v,2)
        target = 0 if zero else delta
        for a,v in ((0x208,age-3001),(0x45e,1000),(0x462,1000-target+delta),
                    (0x46a,target),(0x46e,target-delta),(0x47e,256000),
                    (0x66e,100),(0x4a9,126 if motor=='pending' else 127)):
            self.put(a,v,4)
        sp = self.sp
        self.cy = 5
        self.pushreturn(c.example.RETURN)
        try:
            self.run(17*4,6000)
        except c.example.cold_boot.Done:
            pass
        c.example.verify_cost(self,*inputs[2:])
        pcs = dict(self.trace)
        assert self.trace[-1][0]==0xe6a2 and self.sp==sp and not self.return_stack and self.flag(7)
        assert self.get(0x6f)==2 and not self.get(0x36)&2 and self.accounted==age
        assert self.get(0x168f)==self.get(0x168b,2)==self.get(0xa37,2)==0
        assert self.get(0x673)==(12 if ready else 8) and (0x30d6a in pcs)==(motor=='wake')
        assert {0xec26,0xecda,0xe854,0xe85a,0xe864}<=pcs.keys() and self.slots[-1][0]==0xec26
        fired = False
        if ready:
            first = age+self.samples[0x31128]
            n = level(state,delta,first)
            fired = first>=c.LEVELS[n]
        step = ((delta>0)-(delta<0))*fired
        assert [x for axis,x,_ in self.edges if axis=='Z']==([1,0] if fired else [])
        assert self.get(0x45e,4)==1000+step and self.get(0x46e,4,True)==target-delta+step
        rest = delta-step
        assert self.site['remaining']==rest
        post = (128*(delta<0)+max(0,n-1)) if fired else state
        base = -self.samples[0x3121c] if fired else age
        assert self.site['state']==post and self.site['clock']==base==self.get(0x208,4,True)
        branch = entry.route(target,target-rest,True,320)
        assert (0xebf4 in pcs)==(branch is not None)
        assert (0xed04 in pcs)==(branch is not None)
        retry = ready and rest!=0
        assert (0x31008 in pcs)==retry
        due = c.deadline.retry(base,self.phase,level(post,rest,base+self.phase)) if retry else 0
        assert self.top==max(self.samples[0xe83c]+128,c.deadline.first(due))
        assert self.symget('stepperWait',4)==max(0,3000-self.top)
        if not rest:
            return 'settled'
        if branch is None:
            return 'wait'
        kind = 'unready' if not ready else 'future' if fired else 'retry'
        assert self.cy-pcs[0xec26]<=COST[kind]
        if fired:
            assert self.top==3000 and 0x3108e in pcs
        return kind


def evaluate(root,inputs):
    c.anchors(root)
    rows = Counter()
    for args in cases():
        cpu = Empty(inputs[1])
        kind = cpu.visit_empty(inputs,*args)
        rows[kind] += 1
        rows['split'] += cpu.top<3000
        rows['fallback'] += 0x31090 in dict(cpu.trace)
    return dict(rows)


def limit(old,prefix,service,tx=84):
    """Three RX by the first gap. Allow fresh T1 anywhere, or require its floor."""
    if old not in COST.values() or prefix not in (0,*FRESH.values()) or service not in (
            0,*clear.wait_reverse.COST.values()) or prefix and service or tx not in c.example.GAPS:
        raise ValueError('Bad old path, fresh prefix or E service combination')
    # A and a fresh Timer1 may not both precede the gap in this proof.
    # After TX all openings up to RX3 take either an RX or at most
    # one higher priority service. POP costs two, each fresh NOP one.
    start = tx+old+392+prefix+service+2*bool(service)
    first,last = start+33,start+2*(82+2)
    assert last<1532 and last+82<1920 and last+33<1920
    return dict(first=first,last=last,end=last+82,strictFrom=max(1,first-1279),
                modelFrom=max(1,first-1311),timerFrom=1 if prefix else last+1)


def bounds():
    if not __debug__:
        raise ValueError('Expected active assertions')
    rows = {kind:limit(COST[kind],FRESH[k],0) for kind,k in
            (('unready','any'),('limited','any'),('retry','credit'),('future','full'))}
    rows['unsplit'] = limit(COST['retry'],FRESH['fullCredit'],0)
    assert all(v['modelFrom']==1 for v in rows.values())
    assert [r['first'] for r in rows.values()]==[1095,1177,1310,1274,1278]
    service = {k:limit(COST['future'],0,v) for k,v in clear.wait_reverse.COST.items()}
    last = max(r['timerFrom'] for r in service.values())
    # If C + 4 + last <= 3000 and B + C + 4 + last <= 6002, both
    # the nominal TOP and correction deadline suffice. Even the
    # unrefined old tail returns before P can reach K - B.
    assert last==1473 and 84+610<last
    cap = c.deadline.bound(last)['tx']
    total = c.LEVELS[0]-last-c.deadline.SKEW
    assert (cap,total)==(1523,4525)
    assert service['forward']==service['reverse']
    return dict(off=rows,oneA=service,counter=cap,agePlusCounter=total)


def check(root,*paths,jobs=4):
    result = bounds()
    observed = []
    def observe(*args):
        old,data = verify(*args)
        observed.append(data)
        return old
    with patch.object(clear,'verify',observe):
        settled = clear.check(root,*paths)
    assert clear.wait_replay.digest(settled)=='b23048f41cd7ae498a05f8cb645ee30a4b1f0e816f5e89767db99e7774557d2c'
    assert len(observed)==4 and all(r==observed[0] for r in observed)
    rows = c.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert first==dict(retry=512,split=288,fallback=216,settled=32,future=240,wait=88,unready=64)
    assert {0xec26,0xebf4,0xed04,0x31008,0x31090,0x311e8,0x3121c,0x30d6a}<=set(pcs)
    return dict(builds=list(c.pair.ORDER),graph=observed[0],rx=result,perImage=first,
                vectors=len(list(cases())),distinctFetchedAddresses=len(pcs),conditional=True,
                firstGapOnly=True,prepared=True,syntheticTX=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
