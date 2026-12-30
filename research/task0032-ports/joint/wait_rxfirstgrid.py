"""X44 #2995. Reuse linked Timer0 classes until the next feature tick."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxengage as e, wait_rxfirstfg as fg

s = e.s
v,t = s.v,s.cal
BEGIN,END = 936000,fg.NEXT-1
FG = '20cbdb8e0c87e351e2a2c3cbefd1877a746bbdc161ac03babf813eae1d605fb0'


def signature(n):
    """Match the exclusions of thermal20, allowing both nonzero ADC positions."""
    if type(n) is not int or not t.FIRST<=n<=27174 or n%391 in (0,196):
        raise ValueError('Expected COMPB after B27002 and before B27175')
    pwm = 2*(n-1)%256
    channel = n//32%3
    assert t.pub.CHANNELS[channel]&8
    return (pwm==0,bool(2*n&4),n%39==0,n%125 if n%125 in (0,62) else None,
            None if n%32 else bool(channel))


def same(n,source):
    if signature(n)!=signature(source):
        return False
    # A previous price omitting the 254 equality tests applies only
    # when the new event can omit them too.
    return bool(source%128) or not n%128


def calendar():
    b,o = t.calendar(BEGIN)
    for n in range(t.LAST+1,27175):
        cost = inherited(n)
        b.append((n,v.BP+(n-v.B-1)*s.poll.GRID,cost))
    for n in range(o[-1][0]+1,7423):
        o.append((n,s.wake.flag(n),80+5*int((n-1)*3%125>=122)))
    return b,o


def inherited(n):
    base,_ = t.calendar()
    options = {fee for i,f,fee in base if same(n,i)}
    if not options:
        raise ValueError('No verified timer path for this event')
    return min(options)


def coverage():
    base,_ = t.calendar()
    for i,_,_ in base:
        assert same(i,i)
        for j,_,_ in base:
            if same(i,j):
                assert t.cuts(j)<=t.cuts(i)
    b,o = calendar()
    for items,period in ((b,s.poll.GRID),(o,s.poll.WRAP)):
        assert BEGIN<=items[0][1]<BEGIN+period and END-period<items[-1][1]<=END
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(items,items[1:]))
    assert [f-64 for n,f,_ in b if f%s.poll.WRAP==v.BP]==[f for _,f,_ in o]
    assert [n for n,f,fee in o if fee==85]==[7417]
    assert [(n,f,fee) for n,f,fee in b if fee>400]==[(27136,1016538,493),(27168,1147610,498)]
    assert max(fee for n,f,fee in b if fee<=400)==379
    return b,o


def run(traces,thermal,foreground):
    if not __debug__:
        raise ValueError('Enable assertions')
    a = s.load('THERMAL20',thermal.read_bytes())
    rec = s.load('FIRSTFG',foreground.read_bytes(),FG)
    assert a['through']==t.END and rec['nextFeature']==END+1
    assert v.C+END+t.B_MAX<127771904
    b,o = coverage()
    checks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times = []
        for items,key in ((b,'22'),(o,'23')):
            delays = []
            for n,f,fee in items:
                flag,start,*_,done = data['rows'][key][n-1]
                assert flag-v.C==f and flag<=start<done<=start+fee
                delays.append(done-flag)
            times.append(max(delays))
        checks.append(times)
    assert len(checks)==4 and checks==[checks[0]]*4
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                adc=[x for x in b if not x[0]%32],observedMax=checks[0],
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXFIRSTGRID',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
