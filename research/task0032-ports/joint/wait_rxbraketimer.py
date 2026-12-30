"""X44 #2995. Joint timer service for the N15 ramp with effective exit rate 987."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcruisespan as prev, wait_rxbrakelate as late, wait_rxcruisea as a

timer,s,v = prev.timer,prev.s,prev.v
service,x,brake = timer.service,timer.x,late.b
EXIT = 987
PINS = {
    'CRUISETIMER':prev.PINS['CRUISETIMER'],
    'CRUISEA':'d68ff7808135a6fee7c87067730b9ab58fcacfa4f7c86662cf30a3c1b1d349e8',
    **{k:timer.PINS[k] for k in ('MOTIONFG','FIRSTX','SECONDX','CRUISEX')},
    'BRAKEX':'89886a6a4176213d96ad04dcadc5346abca78d96fd5f583ef700ffa2e0db3f62',
    'BRAKELATE':'a8c3e0ce12945f00579f3d798f10311ea0c8e438ddb7be7bf7a76d5691d5b19a',
    'LATERCUTS':'5dd361a7728a66852aec0dc7feaa2db3a9675b258d195d39972a33a914809208',
    'BRAKEFG':'7f235e2763b5fd4a378b4f04a2b651d1d657648cfcc30222531cd2eb696747ff',
}


def cadence(k):
    if k<=x.LAST:
        return x.period(k)
    d = x.tail_period(k,EXIT)
    lo,hi = (brake if k<late.FIRST else late).period(k)
    assert lo<=d<=hi and 1072<=d<=14659
    return d


def floor(at,completed,stop,lag):
    """The next flag can already be pending at the dispatcher. Drop its whole lag."""
    if not (type(at) is int and at>0 and 490<=completed<stop<=1402 and 0<lag<1600):
        raise ValueError('Expected an interior N15 return and a proved lag')
    return at-lag+sum(575+cadence(k)-4 for k in range(completed+1,stop))


def fourth(paths,previous,delay):
    # The d=0/1/2 proof at X702 is relative to the read, regardless of epoch.
    for d,q in previous['timing'].items():
        name = 'new' if d=='2' else 'old'
        group = [paths[x.p.key(name,long)] for long in (False,True)]
        assert all(p['toOpen']==[79,87] and p['read']==[527,577] for p in group)
        assert min(p['anchor'][0]-p['read'][1] for p in group)>=q['gap']
        assert min(cadence(k) for k in range(1052,1056))>=x.period(702)
    times = a.limits(delay)
    assert times=={k:q['cycles'] for k,q in previous['timing'].items()}
    assert previous['beforeX']==706 and previous['pulseBefore']==704
    return dict(pulseBefore=1054,beforeX=1056,off=max(t[-1] for t in times.values()))


def run(*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    earlier,third,fg,*rest = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    initial,second,cruise,early,final,cuts,hot = rest
    assert cruise['motion']==x.trajectory() and early['motion']==brake.trajectory()
    assert final['motion']==late.trajectory() and late.FIRST==1052 and late.LAST==1401
    curve = tuple(t for t,_ in fg['curves']['queued'])
    assert all(t<=p for (t,_),p in zip(hot['thermal'],curve,strict=True))
    groups = [row['paths'] for row in (initial,second,cruise,early,final)]
    paths = [p for g in groups for p in g.values()]
    prices = prev.base.costs(paths,curve)
    response = service.responses(prices)
    assert response==earlier['service'] and prices==earlier['prices']
    lag = earlier['lag']
    wall = service.service(max(p['full'] for p in paths),9800,True)
    assert lag==service.B+curve[0]+6 and third['delay']==response['compa']
    for k in range(brake.FIRST,late.LAST+1):
        for key,p in groups[3 if k<late.FIRST else 4].items():
            if ('read' in p)!=(k==late.FIRST):
                continue
            assert p['minimum']>4 and p['anchor'][0]>=575
            timer.interval(p,cadence(k),lag,wall)
    assert all(p['anchor'][0]>=575 for p in groups[2].values())
    credit = fourth(groups[4],third,response['compa'])
    after,mid = cuts['cruise'],cuts['brake']
    assert after['steps']==705 and mid['steps']==986 and mid['period']==cadence(986)
    assert after['off'] and mid['off'] and third['beforeX']<brake.FIRST
    limits = {str(n):floor(c['at'],c['steps'],n,lag) for n,c in
              [(913,after),(1052,mid),(1402,mid)]}
    assert limits['913']>earlier['through'] and limits['1052']>mid['at']
    assert limits['913']+sum(571+cadence(k) for k in range(913,1052))>mid['at']
    assert hot['through']+lag+9800+v.C<fg['wraps'][-1]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,exitRate=EXIT,service=response,wall=wall,lag=lag,prices=prices,
                fourth=credit,earliest=limits,through=min(limits['1402']-1,hot['through']))


if __name__=='__main__':
    print('WAIT_RXBRAKETIMER',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
