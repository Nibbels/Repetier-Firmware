"""X44 #2995. Conditional Timer0 response across the second E booking. No RX deadline."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnextspan as prior, wait_rxsecondx as z, wait_activequota as q, wait_rxengage as engage

s,x,v,e = prior.s,prior.x,prior.v,z.e
A,B,O = 231,822,85
QUOTA = 'fb43619bb5ea7619bacf0fe644efd8f479c3f7eee376e74f221fe264f7c1eae4'
PINS = {
    'NEXTSPAN':'a5633b1b8ec8baac7847abadb9bfeb8dc9e83d2cc2624a508d881e1762a1f1cb',
    'ENGAGE':prior.PINS['ENGAGE'],
    'FIRSTE':prior.prev.PINS['FIRSTE'],
    'FIRSTX':prior.PINS['FIRSTX'],
    'SECONDX':'43e3cc5329fbf3c0a00f1dd6481036f323227788021e0489f86a10ed72bc0129',
    'MOTIONFG':engage.PINS['MOTIONFG'],
}


def prices(raw):
    if sha256(raw).hexdigest()!=QUOTA:
        raise ValueError('Expected the checked activequota JSON including LF')
    result = json.loads(raw)
    assert result['pwmBySync'][0]==[576,B] and result['pendingA']==3963
    assert tuple(result['period'])==q.PERIOD==(2470,4096,16384,640)
    assert tuple(result['perSlot'])==q.COST==(A,839,O,v.RX)
    assert max(t[-1] for t in e.A.values())==A
    return result


def responses(own):
    """From visible, enabled flag. For A charge through selection only."""
    a = max(B,O,v.RX,s.TX)+own[0]
    b = max(O,v.RX,s.TX)+own[1]+A+B
    o = max(v.RX,s.TX)+own[2]+A+B+O
    # Admit a full service at the cut, even if its selection was earlier.
    if max(b,o)+A>=q.PERIOD[0] or b+o>=q.PERIOD[1]:
        raise ValueError('A second A or B may interfere')
    assert b<=s.cal.B_MAX and o<=s.cal.O_MAX
    assert a<3963 and a+9+A<255*64
    return dict(compa=a,compb=b,overflow=o)


def service(own,cap,active):
    if type(cap) is not int or cap<1 or type(active) is not bool:
        raise ValueError('Expected a positive horizon and COMPA state')
    (_,_,_,r),(a,b,o,rx) = q.quota(cap,int(active))
    work = own+(a if active else 0)+b+o+rx+r*s.TX
    if work>=cap:
        raise ValueError('No strict Timer1 completion bound')
    return work


def chain(at,distance,delay):
    """Greedy upper times. A later selection never makes the next flag earlier."""
    if type(delay) is not int or not 0<=delay<=3963:
        raise ValueError('Expected a proved COMPA response')
    d,jobs = e.chain(True,distance)
    ready = max(e.flag(at,d),at+(8 if distance<2 else 46))
    reads = []
    for job in jobs:
        selection = ready+delay
        if job=='pulse':
            reads.append(selection+115-at)
        if job=='off':
            return (*reads,selection+e.A[job][-1]-at)
        ready = e.next_flag(selection,job)
    raise AssertionError('Expected the disabling service')


def envelope(delay):
    kinds = {e.chain(True,i)[0] for i in range(256)}
    assert kinds=={0,1,37}
    result = {}
    for d in sorted(kinds):
        scenarios = [chain(v.OP+phase,d,delay) for phase in range(64)]
        result[str(d)] = [max(col) for col in zip(*scenarios,strict=True)]
    assert max(t[-1] for t in result.values())<=e.separation(delay)
    return result


def movement(first,initial,second,front,finish):
    lag = B+front[0]+6
    paths = [*initial.values(),*second.values()]
    assert lag+max(p['head'] for p in paths)<1600
    assert max(p['afterProbe'] for p in paths)<128
    own = max(p['full'] for p in paths)
    early,active = service(own,7400,False),service(own,9800,True)
    lo,hi = first
    relative,clear = None,None
    for k in range(1,z.LAST+1):
        if k<=x.LIMIT:
            step = x.period(k)
            bound = early
            group = [initial['first']] if k==1 else [initial['long'],initial['short']]
        else:
            step = z.period(k)
            bound = active
            group = [t for key,t in second.items() if (key in ('long','short'))==(k!=z.FIRST)]
        if k==z.FIRST:
            assert lo>prior.END and all(t['toOpen']==[79,87] for t in group)
            second_flag = [lo,hi]
            # TCNT0 is read strictly before the anchor. Even charge
            # zero time from the read to the first anchor instruction.
            relative = step-4
        low = min(p['anchor'][0] for p in group)+step-4
        high = lag+bound+step+165
        assert 1600<low<=high<32768<61000
        lo += low
        hi += high
        if k>z.FIRST:
            relative += low
        if relative is not None and clear is None and relative>finish:
            clear = dict(beforeX=k+1,gap=relative)
    assert clear and hi+v.C<127771904
    return dict(lag=lag,early=early,active=active,x351=second_flag,clear=clear,x488=[lo,hi])


def run(quota,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    prices(quota.read_bytes())
    recent,activation,credit,first,second,fg = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert recent['timer']['count']<x.LIMIT and recent['through']==prior.END
    assert first['motion']==x.trajectory() and second['motion']==z.trajectory()
    assert credit['credits']==[1,z.FIRST,702,1052] and z.LAST<702
    curve = tuple(t for t,_ in fg['curves']['queued'])
    assert fg['wraps'][-1]==127771904 and curve[:3]==(392,394,502)
    paths = [*first['paths'].values(),*second['paths'].values()]
    own = prior.prev.costs(paths,curve)
    response = responses(own)
    times = envelope(response['compa'])
    finish = max(t[-1] for t in times.values())
    timer = movement(activation['timer']['firstX'],first['paths'],second['paths'],curve,finish)
    return dict(build=2995,prices=own,service=response,cycles=times,timer=timer,
                conditional=True,rxProof=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXSECONDSERVICE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
