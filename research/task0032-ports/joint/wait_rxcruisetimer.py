"""X44 #2995. Extend both Timer1 and the joint Timer0 response through cruise."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxsecondgap as gap, wait_rxcruisex as x

service,prior,s,v = gap.service,gap.prior,gap.s,gap.v
PINS = {
    'SECONDSERVICE':gap.PINS['SECONDSERVICE'],
    'FIRSTX':gap.PINS['FIRSTX'],
    'SECONDX':gap.PINS['SECONDX'],
    'CRUISEX':'36aa25350f7c6a7a1b7d84cae7751827fe48a814c2abeee24c024166fe720fe2',
    'MOTIONFG':gap.PINS['MOTIONFG'],
}


def group(k):
    if type(k) is not int or not x.FIRST<=k<=x.LAST:
        raise ValueError('Expected X488 through X912')
    kinds = {488:('limit',),489:('steady',),702:('old','new')}.get(k,('plain',))
    return [x.p.key(kind,long) for kind in kinds for long in (True,False)]


def interval(path,period,lag,wall):
    if not (0<path['afterProbe']<128 and lag+path['head']<1600 and path['full']<=wall):
        raise ValueError('Timer1 may miss a TOP update')
    low = path['anchor'][0]+period-4
    high = lag+wall+max(period,160)+5
    if not 1600<low<=high<32768<61000:
        raise ValueError('Invalid compare interval')
    return low,high


def advance(earliest,paths,lag,wall):
    flags = {x.FIRST:earliest}
    distances = {}
    for k in range(x.FIRST,x.LAST+1):
        steps = [interval(paths[key],x.period(k),lag,wall) for key in group(k)]
        low = min(a for a,b in steps)
        flags[k+1] = flags[k]+low
        distances[k] = low
    assert {d for k,d in distances.items() if k!=x.BOOK}=={1643}
    assert distances[x.BOOK]==1755
    return flags


def run(*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    earlier,initial,second,cruise,front = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert cruise['motion']==x.trajectory() and earlier['timer']['clear']['beforeX']<x.FIRST
    assert second['motion']==x.p.trajectory() and x.FIRST==x.p.LAST+1
    curve = tuple(t for t,_ in front['curves']['queued'])
    paths = [p for report in (initial,second,cruise) for p in report['paths'].values()]
    prices = prior.prev.costs(paths,curve)
    assert prices==earlier['prices'] and service.responses(prices)==earlier['service']
    assert min(p['minimum'] for p in paths)>4
    lag = service.B+curve[0]+6
    wall = service.service(max(p['full'] for p in paths),9800,True)
    assert lag==earlier['timer']['lag'] and wall==earlier['timer']['active']
    flags = advance(earlier['timer']['x488'][0],cruise['paths'],lag,wall)
    assert flags[x.LAST+1]+v.C+9800+lag<front['wraps'][-1]==127771904
    early = {str(k):flags[k] for k in (488,489,490,702,703,912,913)}
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,earliest=early,through=flags[x.LAST+1]-1,
                lag=lag,wall=wall,prices=prices,service=earlier['service'])


if __name__=='__main__':
    print('WAIT_RXCRUISETIMER',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
