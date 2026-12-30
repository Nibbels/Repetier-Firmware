"""X44 #2995. A pending stop, one base pulse or one Advance pulse in N71 and N72."""
from math import isqrt
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostpulse as p, wait_rxpostgrid as grid, wait_rxpostjoin as prior
from joint import wait_rxfastx as x

rx,s,v,timer = p.rx,p.s,p.v,prior.timer
PINS = {
    **{k:prior.PINS[k] for k in ('POSTX','POSTGRID')},
    'POSTPULSE':'ffa7965009e48372af7dd164fd21021d8bd1fa5dbe00c7c4a1f609997018ba28',
    'LATECUT':'fd3bf9769d35975f4bd8a90d678ee57639019e92f2d26a8fd902106a13e647b7',
    'FASTX':'6e06e3166ba7d8aad14f14f5319cee5f68922ed633a85b5046a727dd6543e099',
}
# The first excluded X flag is strictly after the last byte plus three frames minus one.
STOPS = {71:1714,72:1757}


def timing(paths,curve):
    prices = rx.costs(paths,curve,True)
    if min(q['minimum'] for q in paths.values())<=5:
        raise ValueError('Another Timer1 entry may be needed')
    b,o = grid.calendar()
    heavy,wrap = max(t for _,_,t in b),max(t for _,_,t in o)
    service = p.prev.tail.n.response(prices,heavy,wrap,rx.GAP)
    lag = heavy+curve[0]+6
    wall = timer.service.service(max(q['full'] for q in paths.values()),9800,True)
    return dict(prices=prices,service=service,curve=curve,lag=lag,wall=wall)


def clear(cut,first,curve,pair):
    """The cut itself is in the foreground. Include one possible fresh Timer1."""
    at,t = cut['at'],cut['nextT']
    b,o = cut['nextB'],cut['nextO']
    if (cut['irq'] or cut['pending'] or cut['fifo'] or not at<t
            or not cut['enabled'] or cut['skip'] or cut['firstByte']<=at):
        raise ValueError('Not a clean foreground cut')
    if cut['packet']==71:
        if not (cut['flags']&cut['mask']==5 and o+64==b<=at and cut['nextA'] is None):
            raise ValueError('Expected both pending Timer0 flags')
        # B and O are already ready. Neither TX nor RX can displace them.
        if any(q['fresh'][1]>=q['read'][0] for q in first):
            raise ValueError('A could be armed before both pending selections')
        end = at+6+max(s.charge(1,curve,None,q) for q in first)+pair
    elif cut['packet']==72:
        due = cut['nextA']
        if not (cut['mask']==0x207 and not cut['flags']&7 and at<due<t
                and due-cut['compa'][-1][1]>=rx.GAP):
            raise ValueError('Expected an armed stop after the last pulse')
        # No B or O before the return. TX might already be in progress.
        end = due+s.TX+max(s.charge(0,curve,None,q) for q in first)+p.OFF
        if end>=min(b,o):
            raise ValueError('A previous stop can meet B or O')
    else:
        raise ValueError('Expected N71 or N72')
    if end>=cut['firstByte']:
        raise ValueError('Carry reaches RX')
    return end


def motion(cut,paths,clock):
    k = cut['step']
    stop = STOPS[cut['packet']]
    plan = prior.x.z.plan(cut['n'])
    if (not plan['stable'] or not plan['first']<=k+1<stop<=plan['last']
            or cut['energy']!=x.energy(k+1) or cut['completed']!=isqrt(x.energy(k))
            or cut['rate']!=isqrt(x.energy(k+1)) or cut['delay']!=x.period(k)):
        raise ValueError('Different segment or initial velocity')
    low = cut['nextT']
    phase,lead = cut['phase'],cut['lead']
    bookings = []
    for i in range(k+1,stop):
        phase -= plan['de']
        base = phase<0
        if base:
            phase += plan['dx']
        credit = isqrt(x.energy(i))*plan['advance']//65536
        if (base!=(i in x.BASE) or credit-lead!=int(i in x.LEAD) or base and credit!=lead):
            raise ValueError('Unexpected base or Advance change')
        names = {x.name(i,d) for d in (0,2)}
        if base or credit!=lead:
            owners = {key:paths[key] for key in names}
            read = low+min(q['read'][0] for q in owners.values())
            bookings.append((i,read,owners))
        lead = credit
        low += min(timer.interval(paths[key],x.period(i),clock['lag'],clock['wall'])[0]
                   for key in names)
    if len(bookings)!=1 or low<=rx.hot.last(cut['firstByte'])+rx.p.TAIL:
        raise ValueError('Unpriced booking count or following X')
    i,read,owners = bookings[0]
    return dict(startX=k+1,stopX=stop,stop=low,booking=i,pulse=read,
                off=read+rx.GAP,inside=p.inside(owners) if i in x.BASE else None)


def reads(prices,inside,one,pair):
    """The Advance pulse and either stop can meet a single B or O only."""
    if list(prices)!=sorted(prices) or rx.p.TAIL-v.READ+p.PULSE>=rx.GAP:
        raise ValueError('Missing monotonicity or a second A is possible')
    rows = []
    for k in range(3):
        single = s.TX+k*v.RX+v.READ+prices[k+2]+one
        pulse = p.price(k,inside,p.PULSE,one,pair) if inside is not None else single+p.PULSE
        wait = max(p.price(k,prices,0,one,pair),pulse,single+p.OFF)
        if wait>min(s.poll.LIMIT+k*v.FRAME,rx.p.TAIL):
            raise ValueError('Unproved RX deadline')
        rows.append(wait)
    return rows


def packet(cut,paths,clock,window):
    first,k = cut['firstByte'],cut['packet']
    last = rx.hot.last(first)
    move = motion(cut,paths,clock)
    start = [paths[x.name(move['startX'],d)] for d in (0,2)]
    service = clock['service']
    carry,span = rx.p.horizon(service)
    flags = grid.calendar(first-carry,last+rx.hot.selection())
    one,pair = rx.p.bounds(flags,span)
    if (len(flags[1])!=1 or [one,pair[0],pair[-1]]!=window
            or (pair[1],flags[1][0][1])!=(cut['nextB'],cut['nextO'])):
        raise ValueError('Expected one verified B/O pair')
    end = clear(cut,start,clock['curve'],pair[-1])
    if k==71:
        if min(cut['nextB']+service['compb'],cut['nextO']+service['overflow'])<end:
            raise ValueError('Pending B or O may overrun')
        old = cut['compa'][-1][-1]
        finish = end
    else:
        old = end
        finish = max(cut['nextB']+service['compb'],cut['nextO']+service['overflow'])
    exclusion = move['off'] if move['inside'] is not None else move['pulse']
    if move['pulse']-old<=rx.GAP or exclusion<=finish+rx.p.TAIL-v.READ:
        raise ValueError('Previous A too close or competing A can coincide with pair')
    return dict(packet=k,first=first,last=last,cleared=end,pairEnd=finish,
                byRun=reads(clock['prices'],move['inside'],one,pair[-1]),**move)


def run(*reports):
    if not __debug__:
        raise ValueError('Enable assertions')
    post,calendar,pulses,states,graph = [s.load(key,f.read_bytes(),pin)
            for (key,pin),f in zip(PINS.items(),reports,strict=True)]
    assert post['motion']==prior.x.trajectory() and graph['motion']==x.trajectory()
    assert states['through']==calendar['through']==grid.END and pulses['firstPairLimit']==582
    cuts = states['cuts'][:2]
    assert [r['packet'] for r in cuts]==list(STOPS)
    assert [r['firstByte'] for r in cuts]==calendar['first'][5:7]
    keys = {x.name(i,d) for r in cuts for i in range(r['step']+1,STOPS[r['packet']]) for d in (0,2)}
    paths = {q:graph['paths'][q] for q in keys}
    for key,row in paths.items():
        name = 'fast' if key=='plain' else 'fast'+key[0].upper()+key[1:]
        earlier = post['paths'][name]
        assert all(row.get(field)==earlier.get(field) for field in ('anchor','read','arm'))
    assert states['curve'][0]==170 and graph['narrow']['lag']==674
    clock = timing(paths,states['curve'])
    packets = [packet(cut,paths,clock,calendar['windows'][cut['packet']-66]) for cut in cuts]
    assert [r['booking'] for r in packets]==[1708,1754]
    assert [r['byRun'] for r in packets]==[[1159,1417,1556],[1245,1503,1642]]
    assert packets[0]['stop']<cuts[1]['at'] and packets[1]['stop']<=grid.END
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                through=packets[-1]['last']+rx.p.TAIL,packets=packets,**clock)


if __name__=='__main__':
    print('WAIT_RXFASTPULSE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
