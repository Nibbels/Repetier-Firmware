"""X44 #2995. Joint service of both N16 advance pulses before its first X step."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakeend as earlier, wait_rxjoin as join

t,p,s = earlier.t,earlier.p,earlier.s
a,v = t.a,t.v
PINS = {
    'BRAKEEND':'04d56272b316a3cda37a4e3b4a42031a15af738a1c8954e7dc3aee15b22797bd',
    'BRAKETIMER':earlier.PINS['BRAKETIMER'],
    'MOTIONFG':t.PINS['MOTIONFG'],
    'BRAKELATE':t.PINS['BRAKELATE'],
    'JOIN':'d11f63bc84b5bb84bc97a8cea7c46929dbeb53053d02fc37d1b7e417fedd7d20',
    'BRAKEGRID':earlier.PINS['BRAKEGRID'],
}


def impulses(at,distance,delay):
    first = max(a.e.flag(at,distance),at+(8 if distance<2 else 26))+delay
    second = a.e.next_flag(first,'pulse')+delay
    off = a.e.next_flag(second,'pulse')+delay
    return first+115-at,second+115-at,off+a.e.A['off'][2]-at


def delays(delay):
    if type(delay) is not int or not 0<=delay<=1599:
        raise ValueError('Unproved A delay')
    return {str(d):[max(col) for col in zip(*(impulses(v.OP+i,d,delay) for i in range(64)),strict=True)]
            for d in range(3)}


def sample(own,cap,response,b,light,o):
    if not (0<own<cap and cap+response['compb']<2*s.poll.GRID
            and cap+response['overflow']<s.poll.WRAP and 0<light<=b):
        raise ValueError('Out of range for two B and one overflow')
    work = own+(4+cap//v.FRAME)*(s.TX+v.RX)+b+light+o
    if work>=cap:
        raise ValueError('TCNT0 probe not proved within horizon')
    return work


def separation(paths,delay,response,period,calendar):
    b,o = earlier.hot.grid.calendar()
    heavy = max(c for _,_,c in b)
    light = max(c for n,_,c in b if n%32)
    assert (heavy,light)==(563,calendar['ordinary'][0])
    assert max(c for _,_,c in o)==85
    assert all(y-x==s.poll.GRID for (_,x,_),(_,y,_) in zip(b,b[1:]))
    assert all(q['toOpen']==[8,8] for q in paths.values())
    own = max(q['read'][1]-q['anchor'][0] for q in paths.values())
    work = sample(own,4300,response,heavy,light,85)
    times = delays(delay)
    done = work+max(row[-1] for row in times.values())
    if done>=period-4:
        raise ValueError('Advance may overlap the following timer')
    return dict(own=own,probe=work,timing=times,off=done,margin=period-4-done)


def run(*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,clock,fg,brake,graph,grid = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert graph['motion']==join.motion() and pre['through']+1==pre['earliestX1402']
    assert pre['observed']==[946,4364786,4409339] and clock['fourth']['beforeX']<1402
    curve = tuple(t for t,_ in fg['curves']['queued'])
    paths = [*brake['paths'].values(),*graph['paths'].values()]
    prices = p.base.costs(paths,curve)
    response = t.service.responses(prices)
    assert response==clock['service'] and prices==clock['prices']
    wall = t.service.service(max(r['full'] for r in paths),14700,True)
    lag = clock['lag']
    period = graph['motion']['delay']
    for path in graph['paths'].values():
        t.timer.interval(path,period,lag,wall)
    assert grid['start']<pre['earliestX1402'] and v.C+grid['through']+32768<fg['wraps'][-1]
    result = separation(graph['paths'],response['compa'],response,period,grid)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,service=response,wall=wall,lag=lag,credit=result)


if __name__=='__main__':
    print('WAIT_RXJOINSERVICE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
