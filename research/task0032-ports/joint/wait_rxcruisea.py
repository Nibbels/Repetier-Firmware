"""X44 #2995. Relative COMPA bounds at X702, conditional on selection latency."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcruisex as x, wait_rxsecondservice as service

e,v = x.e,service.v
DELAY = 1599
PINS = {
    'FIRSTE':service.PINS['FIRSTE'],
    'CRUISEX':'36aa25350f7c6a7a1b7d84cae7751827fe48a814c2abeee24c024166fe720fe2',
}


def chain(at,distance,delay):
    """From the TCNT0 read through the last RETI, including tick ties at IN."""
    if type(at) is not int or type(delay) is not int or not 0<=delay<=3963:
        raise ValueError('Expected integer read time and bounded delay')
    d,jobs = e.chain(False,distance)
    assert jobs==['pulse','off']
    ready = max(e.flag(at,d),at+(8 if d<2 else 26))
    start = ready+delay
    flag = e.next_flag(start,'pulse')
    return (start+115-at,start+e.A['pulse'][2]-at,flag-at,flag+delay+e.A['off'][2]-at)


def limits(delay):
    kinds = {e.chain(False,d)[0] for d in range(256)}
    assert kinds=={0,1,2}
    result = {}
    for d in sorted(kinds):
        samples = [chain(v.OP+phase,d,delay) for phase in range(64)]
        result[str(d)] = [max(col) for col in zip(*samples,strict=True)]
    return result


def compare(paths,delay):
    """For each effective distance compare both A services to the earliest X flags."""
    timing = limits(delay)
    regular = min(paths[key]['anchor'][0] for key in ('long','short'))
    successive = [x.period(k)-4+regular for k in range(x.BOOK+1,x.BOOK+4)]
    if min(successive)<=1600:
        raise ValueError('Following steps too short')
    for key,row in timing.items():
        name = 'new' if key=='2' else 'old'
        group = [paths[x.p.key(name,long)] for long in (False,True)]
        gap = min(p['anchor'][0]-p['read'][1] for p in group)
        if gap<0:
            raise ValueError('Negative anchor gap')
        flags = [gap+x.period(x.BOOK)-4]
        for step in successive:
            flags.append(flags[-1]+step)
        _,pulse_end,off_flag,off_end = row
        if not (pulse_end<flags[1] and off_flag<flags[2] and off_end<flags[3]):
            raise ValueError('Either COMPA may cross the X boundary')
        timing[key] = dict(cycles=row,earliest=flags,gap=gap,margin=flags[3]-off_end)
    return timing

def observed(traces):
    checks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        xs = [t for t,axis,_,high,*_ in data['pulses'] if t>v.C and axis==0 and high]
        timers = data['rows']['17']
        i, = [j for j,(_,t,z) in enumerate(timers) if t<=xs[x.BOOK-1]<z]
        for k in range(5):
            _,t,z = timers[i+k]
            assert t<=xs[x.BOOK-1+k]<z
        pulse,stop = [r for r in data['rows']['21'] if timers[i][0]<=r[1]<timers[i+4][0]]
        assert pulse[-1]-pulse[1]==231 and stop[-1]-stop[1]==145
        assert e.next_flag(pulse[1]-v.C,'pulse')==stop[0]-v.C
        assert pulse[-1]<timers[i+2][0] and stop[0]<timers[i+3][0]
        checks.append([timers[i][0]-v.C,pulse[1]-v.C+115,stop[-1]-v.C,timers[i+2][0]-stop[-1]])
    assert checks==[[2681568,2682587,2685227,195]]*4
    return checks[0]


def run(credit,cruise,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    a,b = [service.s.load(name,f.read_bytes(),pin)
           for (name,pin),f in zip(PINS.items(),(credit,cruise),strict=True)]
    assert a['credits']==[1,351,x.BOOK,1052] and x.BOOK==702
    assert {k:tuple(t) for k,t in a['cycles'].items()}==e.A
    assert b['motion']==x.trajectory() and b['motion']['period']==1072
    timing = compare(b['paths'],DELAY)
    return dict(build=2995,delay=DELAY,timing=timing,beforeX=x.BOOK+4,
                pulseBefore=x.BOOK+2,observed=observed(traces),conditional=True,
                rxProof=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXCRUISEA',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
