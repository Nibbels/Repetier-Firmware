"""X44. How many of the six waiting compares must precede the two E pulses?"""
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_end as end

s = end.supply.shifts
Z = end.z
START,STOP = s.EARLY,s.LATE
SAMPLE = dict(W=110,D=136,P=184)
PRICE = dict(W=156,D=183,P=231)
STATES = tuple(product((2,3),(False,True),(0,36,40)))
MATCHES = {k:40+(k-17)*Z.PERIOD for k in range(12,17)}


def steps(count,change,remaining):
    if (count,change,remaining) not in STATES:
        raise ValueError('Two or three backward steps, fixed interval 36')
    return 'W'*bool(remaining)+'D'*change+'P'*(count-1)


def slots(flag,begin,short):
    """Absolute upper selection cutoffs for a persistent A flag."""
    for k,m in MATCHES.items():
        if k<begin or flag>=m+430:
            continue
        # The first compare has no old B, O or Timer1. A previously
        # due B can reach #13 or #14. At #15 and #16 the next B is
        # later than the guaranteed last opening, old B/O are done.
        rest = 82 if k>=15 else 111 if k==begin else 423
        if flag<m+165 and rest==423:
            # At the first opening A wins. An unfinished B could
            # only be running if it began no later than A became due.
            rest = min(rest,max(111,flag+423-m))
        fg = 163 if k>=short else 381
        first = m+rest+fg+165
        # A previous A cannot still be running at the match if the
        # new flag is due by +430. Only one lower priority service
        # plus one internal gap may cross the arrival at an opening.
        yield first if flag<m+165 else max(first,flag+rest+197+1)


def classify(begin,count,change,remaining,*,fresh=False,short=15):
    """First possible A is pending or scheduled. No A already in execution."""
    if begin not in MATCHES or short not in (14,15) or (fresh and remaining):
        raise ValueError('Unsupported first compare or fresh cooldown')
    m = MATCHES[begin]
    path = steps(count,change,remaining)
    extra = 218 if begin<short else 0
    ticks = dict(W=remaining+2,D=42,P=38)
    flag = m//64*64+64*(2 if remaining else 3 if fresh else 42)
    # Independent additive bound permits only one long foreground gap.
    add = (m+111+163+165 if remaining else flag+1359)+extra
    records = []
    for op in path:
        high = min(add,flag+1359+extra,*slots(flag,begin,short))
        records.append([op,flag,high])
        # Include the adjacent endpoint at the counter read. Rounding
        # down here chooses the last /64 boundary before the sample.
        flag = ((high+SAMPLE[op]+1)//64+ticks[op])*64
        add += PRICE[op]+9+ticks[op]*64+1359+1
    low = m+2470*(len(path)-1)
    why = 'early' if high<START else 'late' if low>STOP else 'open'
    return dict(word=path,earliest=low,latest=high,reason=why,trace=records)


def row(k,state,*,fresh=False,short=14):
    # With three steps left, the following pulse can follow either
    # the first or the second pulse. Test both positions separately.
    n,d,w = state
    choices = [classify(k,p,d,w,short=short,fresh=fresh) for p in range(2,n+1)]
    return dict(pulses=choices,open=any(item['reason']=='open' for item in choices))


def name(state):
    return steps(*state)+'-'+str(state[2])


def table(*,short=14,fresh=False):
    return {k:{name(a):row(k,a,short=short,fresh=fresh)
               for a in STATES if not fresh or not a[2]} for k in MATCHES}


def opened(rows):
    return {k:[key for key,v in cols.items() if v['open']] for k,cols in rows.items()}


def targets():
    # If an A is already pending at #16, it wins by the first
    # opening. Otherwise enumerate all /64 grid points for its flag.
    flags = {v:s.phase.compare_flag(v) for v in range(256)}
    live = {k:v for k,v in flags.items() if min(slots(v,16,14),default=STOP)>=START}
    assert live==dict(zip(range(173,186),range(-2496,-1727,64)))
    return live


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    assert (START,STOP)==(-1785,-1720)
    assert (*Z.grid()['matches'][1:],s.MATCH)==tuple(MATCHES.values())
    assert end.windows()['latestReturn']<0
    assert (end.prices()['gate'],end.prices()['extra'])==(1359,218)
    for _,_,d in Z.MODES:
        t = Z.slots(d)
        assert t[0]==165 and t[-1]>=430 and max(b-a for a,b in zip(t,t[1:]))<=197
    assert all(f-m>430 for m in MATCHES.values()
               for f in (*Z.grid()['pwm'],Z.grid()['overflow'],-1280) if f>=m)
    # If the exceptional foreground gap reached match 14, both
    # subsequent waiting timers and PWM services, and the target
    # pulse itself, would follow it in full before the grant.
    own = min(Z.slots(d)[-1]+608 for _,_,d in Z.MODES)
    limit = -6220-2*own-2*s.BMIN-PRICE['P']
    assert (own,s.BMIN)==(1038,232) and limit==-8991<MATCHES[14]
    rows = table()
    general,profile,fresh = opened(table(short=15)),opened(rows),opened(table(fresh=True))
    assert list(map(len,general.values()))==[0,3,3,3,2]
    assert list(map(len,profile.values()))==[0,2,1,3,2]
    assert not any(fresh.values())
    return dict(exceptionBy=limit,oldTargets=targets(),shortFrom15=general,
                shortFrom14=profile,fresh=fresh,rows=rows)


def services(img):
    hand = end.forward.hand
    profiles = 0
    calls = 0
    for p,d,w in product((-2,-3),(-1,0,1),(0,36,40)):
        c = hand.Cpu(img,q=p,direction=d,delta=0,armed=True)
        c.put(hand.E+9,w,4)
        for op in steps(-p,d!=-1,w):
            was = c.state()[3]
            pulse = end.interval.compare(c,36)
            assert op==('W' if was else 'P' if pulse else 'D')
            assert c.trace[:2]==[(4*21,7,0),(0xd8cc,10,0)]
            assert c.samples==[SAMPLE[op]+2] and c.cy==PRICE[op]+2
            assert c.state()[3]==0 and c.state()[-1]==7
            calls += 1
        assert c.state()==(-1,0,0,0,-1,0,7)
        profiles += 1
    assert profiles==18 and calls==51
    return dict(profiles=profiles,calls=calls,sample=SAMPLE,own=PRICE)


def starts(img):
    hand = end.forward.hand
    pc = img.find('ExtrusionOutput::startTimer(')
    assert pc==0x2edac
    costs = set()
    cases = 0
    for p,d,w,delta in product((-2,-3),(-1,0,1),(0,36,40),range(256)):
        c = hand.Cpu(img,q=p,direction=d,delta=delta,armed=False)
        c.put(hand.E+9,w,4)
        # LTO removed the object argument. pending and mask remain.
        c.setpair(24,p & 0xffff)
        c.r[22] = 5
        c.execute(pc,masked=True)
        assert not any(i for _,_,i in c.trace)
        assert c.state()==(p,0,0,w if delta<2 else 0,d,0,7)
        target = delta if delta<2 else w+1 if w else 2
        assert (c.mem[0x47]-c.mem[0x46])%256==target
        sample, = c.samples
        writes = [(a,t-sample) for _,a,_,t in c.events if a in (0x35,0x47,0x6e)]
        assert [a for a,_ in writes]==([0x35,0x6e] if delta<2 else [0x35,0x47,0x35,0x6e])
        assert writes[0][1]<0<writes[-1][1]<64
        costs.add(writes[-1][1])
        cases += 1
    assert cases==4608 and sorted(costs)==[8,26,46]
    return dict(cases=cases,toEnable=sorted(costs))


def foreground(inputs):
    _,img,ins,irq,edge = inputs
    a = end.supply.ack
    assert a.shortest(img,22,irq['target'])==s.BMIN
    ends = []
    profiles = 0
    for cls,i,_,_ in end.supply.PATHS.values():
        for h in end.supply.PROFILES:
            c = cls(img)
            trace = c.profile(h)
            for u,v in zip(trace,trace[1:]):
                assert v[1]-u[1]==edge(ins,irq['cost'],irq['target'],u,v)
            zero = c.starts[i]-40
            t = [0]+[v for v in a.eligible(img,trace) if v<zero]+[zero]
            long = [(q-zero,q-p) for p,q in zip(t,t[1:]) if q-p>Z.GAP]
            assert len(long)==i
            ends.extend(long)
            profiles += 1
    assert profiles==9 and ends==[(-6220,381),(-6805,381),(-8028,381)]
    return dict(profiles=profiles,exceptions=ends)


def evaluate(root,inputs):
    img = inputs[1]
    return dict(control=foreground(inputs),services=services(img),start=starts(img))


def check(root,*paths,jobs=4):
    rows = end.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(end.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0x2edac,0x2ee12,0xd990,0xdae8,0xda80}<=set(pcs)
    return dict(proof=bounds(),builds=list(end.pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
