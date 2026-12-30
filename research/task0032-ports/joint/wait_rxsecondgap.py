"""X44 #2995. Account external service once over a block of X steps. No RX claim for N45."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxsecondservice as service, wait_activecredit as ack

prior,s,v = service.prior,service.s,service.v
x = service.x
SPLIT,TX_LIMIT,RX_LIMIT = 237,512,198
CREDIT = '2b3d6c1597590fd4bad5db94b4dd92d510f2d62fbfca5ae9dc2296caf0ad4e0b'
PINS = {
    'SECONDSERVICE':'16814d3874d6be50d912aef0e0298903deba741055b597bc38b03df4dbcf67f8',
    'NEXTSPAN':service.PINS['NEXTSPAN'],
    'ENGAGE':service.PINS['ENGAGE'],
    'FIRSTX':service.PINS['FIRSTX'],
    'SECONDX':service.PINS['SECONDX'],
    'FIRSTREVOKE':prior.PINS['FIRSTREVOKE'],
    'MOTIONFG':service.PINS['MOTIONFG'],
}


def transmit(raw,extra):
    if sha256(raw).hexdigest()!=CREDIT or not raw.startswith(b'WAIT_ACTIVECREDIT '):
        raise ValueError('Expected checked ACK report including LF')
    result = json.loads(raw.split(b' ',1)[1])
    assert result['host']['acks']==259 and result['releaseProof'] is False
    if type(extra) is not int or extra<0:
        raise ValueError('Expected nonnegative additional byte count')
    # One producer, at most one activation per successful publication.
    replies = [ack.ACK[i] for i in range(15,45)]
    assert {len(reply) for reply in replies}=={7}
    return 63+3+sum(len(reply)+1 for reply in replies)+2*extra


def timer0(first,until):
    # Cover all flags from a point preceding even a delayed carry-in.
    assert 940000+service.s.cal.B_MAX<first
    grid,follow = prior.prev.grid,prior.grid
    early = []
    for a,b,period in zip(grid.calendar(),follow.calendar(),(4096,16384),strict=True):
        seq = [r for r in a if 940000<r[1]<follow.BEGIN]+b
        assert seq[0][1]-period<=940000 and seq[-1][1]+period>prior.END
        assert all(y-x==period for (_,x,_),(_,y,_) in zip(seq,seq[1:]))
        early.extend(t for _,_,t in seq)
    # From the next temperature tick until the first byte end of N45.
    clocks = until-1-prior.END
    if clocks<=0 or v.C+until>=127771904:
        raise ValueError('Outside the assessed interval')
    b,o = ((clocks+k-1)//k for k in (4096,16384))
    light = service.q.LIGHT
    return sum(early),light*b+(service.B-light)*((b+31)//32)+service.O*o


def interval(k,paths):
    # Only the later of two paths to the next flag can determine TOP.
    # A clock from selection to the masked final probe is included once.
    def cost(path,guard):
        return max(path['anchor'][1]+x.period(k),path['probe']+guard)+5
    if k==1:
        return cost(paths['first'],128)
    return max(cost(paths['long'],128),cost(paths['short'],160))


def budget(first,until,steps,sample,finish,front,tx=TX_LIMIT):
    if len(steps)!=350 or type(tx) is not int or tx<0:
        raise ValueError('Expected all pre-arm intervals and a TX bound')
    early,late = timer0(first[0],until)
    shared = first[1]+RX_LIMIT*v.RX+tx*s.TX+early
    cut = shared+sum(steps[:SPLIT])+SPLIT*front[0]
    if cut>prior.END:
        raise ValueError('Early foreground may meet the temperature service')
    flag = cut+sum(steps[SPLIT:])+(len(steps)-SPLIT)*front[1]+late
    read = flag+front[1]+sample
    done = read+finish
    if done>=until:
        raise ValueError('Last COMPA return may overlap the following byte')
    return dict(timer0=[early,late],nominal=sum(steps),x238=cut,x351=flag,read=read,
                off=done,reserve=until-done,tx=tx)


def observed(traces,first,until,limits):
    checks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times = [t-v.C for t,b in data['received'][68:]]
        assert times[461]+s.poll.LIMIT+v.RX-v.READ<first
        assert times[462]>=first and times[660]==until
        def rows(vector):
            return [r for r in data['rows'][str(vector)] if r[-1]>v.C+first and r[1]<v.C+until]
        tx,rx = len(rows(26)),len(rows(25))
        flags = [r[0]-v.C for r in rows(17)]
        a = rows(21)
        assert len(a)==4 and flags[350]<a[0][0]-v.C<flags[361]
        assert rx==RX_LIMIT and tx<=TX_LIMIT
        assert flags[237]<=limits['x238'] and flags[350]<=limits['x351']
        assert a[-1][-1]-v.C<=limits['off']
        checks.append([tx,rx,flags[237],flags[350],a[-1][-1]-v.C])
    assert len(checks)==4 and len(set(map(tuple,checks)))==1
    return checks[0]


def run(traces,credit,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    last,recent,active,initial,second,narrow,wide = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert last['rxProof'] is False and last['service']['overflow']<=2109
    first = active['timer']['firstX']
    front = [narrow['queued'][0][0]+6,wide['curves']['queued'][0][0]+6]
    assert front==[176,398] and narrow['end']==prior.END
    until = recent['observed'][-1]
    assert recent['observed'][:2]==[660,1756465] and active['observed'][0]==462
    assert 660-462==RX_LIMIT and recent['lastEnd']>recent['observed'][1]
    assert transmit(credit.read_bytes(),100)<=TX_LIMIT
    steps = [interval(k,initial['paths']) for k in range(1,x.LIMIT+1)]
    read = max(p['read'][1] for p in second['paths'].values() if 'read' in p)
    assert read==586
    finish = max(t[-1] for t in last['cycles'].values())
    limits = budget(first,until,steps,read,finish,front)
    data = observed(traces,first[0],until,limits)
    return dict(build=2995,nextEnd=until,limits=limits,observed=data,
                conditional=True,rxProof=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXSECONDGAP',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
