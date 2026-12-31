"""X44 #2995. First read with a COMPA disable and a paired B/O in a fresh Timer1."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlevelx as x, wait_rxpostpulse as pulse, wait_rxpostgrid as grid
from joint import wait_rxrastergrid as raster, wait_rxbraketx as tx

s,v,rx = pulse.s,pulse.v,pulse.rx
tail = pulse.prev.tail
PINS = {
    'POSTGRID':'f7a6932e0deacc41832f39aada24e258a51877511be82e01dcc7089a0602f98e',
    'BRAKETX':rx.hot.PINS['BRAKETX'],
    'LEVELX':'3dee42ced43554066b4abe4de29a89a1467ee2907569b2ff697107c28cd6ded1',
}
BOOK = {74:1901,76:1993}
FRONT = raster.FRONT
LONG = 3000


def positive(*values):
    if any(type(n) is not int or n<=0 for n in values):
        raise ValueError('Expected positive integer clocks')


def off():
    e = pulse.x.c.e
    assert e.A['pulse']==(183,37,pulse.PULSE)
    assert e.A['off']==(None,None,pulse.OFF)
    delays = sorted(e.next_flag(i,'pulse')-i for i in range(64))
    assert delays==[184+37*64+t for t in range(1,65)]
    return delays[0],delays[-1]


def geometry(third,service,heavy,previous,pair):
    """Necessary F-P window. Only flags used at or after F may displace RX here."""
    b,o = pair
    positive(third,heavy,previous,b,o,*service.values())
    if previous>heavy or b>heavy or service['compb']<=heavy:
        raise ValueError('Missing prior COMPB response')
    lo,hi = off()
    final = third+b+o
    # B can be last only after O and OFF. O's flag precedes B's by 64.
    last_b = third+o+pulse.OFF
    last_any = third+max(b+o,pulse.OFF+max(b,o))
    lower,upper = lo-final,hi+service['compa']
    delay = service['compb']-heavy
    if (lower<=0 or lower>upper or last_b>final
            or upper+last_any+tail.WIDE['compb']>=2*s.poll.GRID
            or upper+last_any+tail.WIDE['overflow']>=s.poll.WRAP):
        raise ValueError('Unproved Timer0 multiplicities or B flag date')
    # Even equality charges the full earlier B. Using final instead of
    # last_b widens the eligibility range in favor of a possible violation.
    threshold = s.poll.GRID-final-delay
    return dict(first=lower,last=upper,offLatest=final,bLatest=last_b,latest=last_any,
                priorDelay=delay,priorFrom=threshold,previous=previous)


def serial(duration):
    """Prior RX selections from P until t and TX selections strictly before t."""
    if type(duration) is not int or duration<0:
        raise ValueError('Expected a non-negative time from P to t')
    received = (duration+rx.hot.selection())//v.FRAME
    writes = 2+(duration+tx.FULL)//v.FRAME
    return dict(rx=received,tx=writes,clocks=received*v.RX+writes*tx.FULL+tx.EMPTY)


def exclude(window,after,front,lag):
    """Check every integer L for which the pulse owner might itself be returning."""
    positive(after,front,lag)
    lower,upper = window['first'],window['last']
    if lower>upper or lower<lag:
        raise ValueError('Inconsistent L or assumed lag')
    fixed = pulse.PULSE+after+front
    minimum = None
    for length in range(lower,upper+1):
        jobs = serial(length-lag)
        prior = window['previous'] if length>=window['priorFrom'] else 0
        work = fixed+jobs['clocks']+prior
        margin = length-work
        if margin<=0:
            raise ValueError('Cannot exclude a returning pulse owner',length,work)
        if minimum is None or margin<minimum['margin']:
            minimum = dict(length=length,margin=margin,work=work,prior=prior,**jobs)
    return dict(lag=lag,tested=upper-lower+1,fixed=fixed,closest=minimum)


def bound(paths,owners,front,previous=339,pair=(270,80),heavy=339,overflow=85,*,period=None):
    """One positive booking, initially inactive A, one OFF and no competing booking."""
    if not owners or not set(owners)<=paths.keys() or tuple(front[:6])!=FRONT:
        raise ValueError('Missing pulse owners or unsupported foreground')
    positive(heavy,overflow,previous,*pair)
    if pair[1]>overflow or min(q['minimum'] for q in paths.values())<=5:
        raise ValueError('Insufficient openings or overflow allowance')
    if set(owners)!={name for name,q in paths.items() if 'arm' in q}:
        raise ValueError('Unclassified pulse owner')
    for q in paths.values():
        positive(q['shortRet'],q['afterProbe'])
        if q['afterProbe']>=128 or q['shortRet']>q['ret'][0]:
            raise ValueError('Unverified short path or final TOP update')
        for key in ('ret','old','fresh'):
            seq = q[key][:6]
            positive(*seq)
            if len(seq)!=6 or list(seq)!=sorted(seq):
                raise ValueError('Expected monotone opening costs')
    owned = [paths[k] for k in owners]
    for q in owned:
        positive(q['afterOpen'])
        if not (q['arm'][1]<=q['firstOpen'][0] and q['afterOpen']<=q['full']):
            raise ValueError('Different enable or first subsequent opening')
    remaining = min(pulse.interior(q)['remaining'] for q in owned)
    after = max(q['afterOpen'] for q in owned)
    if remaining>after:
        raise ValueError('Inconsistent pulse suffix')
    wide = rx.costs(paths,front,True)
    split = raster.costs(paths,front)
    service = tail.n.response(wide,heavy,overflow,rx.GAP)
    if any(service[k]>tail.WIDE[k] for k in tail.WIDE):
        raise ValueError('Unverified Timer0 response')
    third = max(q['fresh'][2] for q in paths.values())
    fresh = max(q['fresh'][3] for q in paths.values())
    window = geometry(third,service,heavy,previous,pair)
    # A previous non-booking Timer1 with the long TOP branch cannot fit.
    long_min = pulse.PULSE+remaining+LONG-4
    if period is not None:
        # Only when every step uses this same verified timer period.
        # The intervening flag cannot predate the pulse owner's RETI.
        positive(period)
        anchor = min(q["anchor"][0] for q in paths.values())
        positive(anchor)
        long_min = max(long_min,pulse.PULSE+remaining+anchor+period-4)
    if long_min<=window['last']:
        raise ValueError('A long intervening Timer1 might fit')
    short = max(q['shortRet'] for q in paths.values())
    prefix = s.TX+front[0]+max(q['ret'][0] for q in paths.values())
    # P precedes t. A pulse reaching t would be a different overlap class.
    if prefix>=window['first']:
        raise ValueError('The pulse may not precede the byte')
    suffix = fresh+pulse.OFF+sum(pair)+v.READ
    trial = exclude(window,after,front[0],s.poll.LIMIT+1-suffix)
    # Recheck at the tighter price. The deadline contradiction alone
    # would not justify returning the split or short-path cost.
    prices = split.copy()
    prices[3] = max(split[3],short+front[0]+fresh)
    first = s.TX+prices[3]+pulse.OFF+sum(pair)+v.READ
    if first>s.poll.LIMIT or prices!=sorted(prices) or prices[3]>wide[3]:
        raise ValueError('Unproved short-path price')
    tight = exclude(window,after,front[0],first+1-suffix)
    return dict(prices=prices,wide=wide,split=split,first=first,shortRet=short,
                remaining=remaining,afterOpen=after,service=service,geometry=window,
                suffix=suffix,longMin=long_min,trial=trial,tight=tight)


def packet(packet_id,calendar,graph,proof):
    booking = BOOK[packet_id]
    first,stop = x.STEPS[packet_id]
    row = graph['motion'][packet_id-73]
    assert row==dict(first=first,stop=stop,booked=[booking],period=[1704]*(stop-first))
    for k in range(first,stop):
        names = {x.name(k,d) for d in range(256)}
        assert names==({'levelNew','levelOld'} if k==booking else {'level'})
        assert x.period(k)==1704
    at = grid.TIMES[packet_id-66]
    assert calendar['first'][packet_id-66]==at
    carry,span = rx.p.horizon(tail.WIDE)
    flags = grid.calendar(at-carry,rx.hot.last(at)+rx.hot.selection())
    one,(i,f,j,fee) = rx.p.bounds(flags,span)
    if [one,i,fee]!=calendar['windows'][packet_id-66] or (one,fee)!=(339,350):
        raise ValueError('Different Timer0 window')
    b,o = grid.calendar(f-s.poll.GRID,f)
    if (b!=[(i-1,f-4096,339),(i,f,270)] or o!=[(j,f-64,80)]
            or len(flags[1])!=1 or not set(b)<=set(flags[0])):
        raise ValueError('Unexpected pair or preceding COMPB')
    window = proof['geometry']
    assert f-window['bLatest']-window['last']>at-carry
    assert proof['first']<=s.poll.LIMIT
    return dict(packet=packet_id,booking=booking,firstByte=at,pair=[i,f,j,fee],previousB=b[0])


def run(*reports):
    if not __debug__:
        raise ValueError('Enable assertions')
    calendar,uart,graph = [s.load(name,f.read_bytes(),sha)
        for (name,sha),f in zip(PINS.items(),reports,strict=True)]
    assert calendar['windows']==grid.windows() and calendar['through']==grid.END
    assert uart['frame']==tx.FRAME==v.FRAME==640 and tx.FULL==s.TX==84
    assert uart['graph']['prices']==[tx.EMPTY,74,78,tx.FULL] and tx.EMPTY==61
    assert uart['ring']['withoutWrite']==127 and (v.RX,v.READ,rx.hot.selection())==(82,33,1246)
    owners = ('levelOld','levelNew')
    paths = {k:graph['paths'][k] for k in ('level',*owners)}
    proof = bound(paths,owners,FRONT)
    assert proof['wide'][3]==734 and proof['split'][3]==560
    assert proof['trial']['lag']==403 and proof['tight']['lag']==362
    assert proof['first']==1238 and proof['geometry']['priorFrom']==2701
    packets = [packet(k,calendar,graph,proof) for k in BOOK]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,packets=packets,owners=owners,**proof)


if __name__=='__main__':
    print('WAIT_RXLEVELTAIL',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
