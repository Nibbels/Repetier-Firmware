"""X44 #2995. Joint RX across fractional Advance decisions in N73..N76."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlevelx as x, wait_rxleveltail as tail, wait_rxpostspan as prev

rx,pulse,grid,s,v = prev.rx,prev.pulse,prev.grid,prev.s,prev.v
PINS = {
    'FASTSPAN':'4f2cf7e5fd47ce6a7f67a0ea4d42468ded8e1db5a05b0e0c7fa1a68a43d267b7',
    'LATECUT':x.PINS['LATECUT'],
    'LEVELX':tail.PINS['LEVELX'],
    'POSTGRID':tail.PINS['POSTGRID'],
    'LEVELTAIL':'a3ffb9b2c990ca83d30057bf810cdc676e8593fc16e592e1d074d8c0ed882b15',
}


def timing_for_packet(row,paths,motion,curve,heavy):
    first,stop = motion['first'],motion['stop']
    wide = rx.costs(paths,curve,True)
    timing = prev.r.tail.n.response(wide,heavy,85,rx.GAP)
    lag = heavy+curve[0]+6
    own = max(q['full'] for q in paths.values())
    wall = prev.r.timer.service.service(own,14700,True)
    flags = [row['nextT']]
    if min(q['minimum'] for q in paths.values())<=5 or not row['at']<flags[0]:
        raise ValueError('Missing admission bound or stale Timer1')
    for k in range(first,stop):
        spans = [prev.r.timer.interval(paths[x.name(k,d)],x.period(k),lag,wall) for d in (0,2)]
        flags.append(flags[-1]+min(span[0] for span in spans))
    if flags[-1]<=prev.hot.last(row['firstByte'])+rx.p.TAIL:
        raise ValueError('Next step may enter RX window')
    return flags,timing,wide


def early(first_flag,pair,service,owners):
    """N73. All three in the fresh Timer1 would put OFF too early."""
    _,b,_,total = pair
    if total!=350 or not owners:
        raise ValueError('Different Timer0 pair or missing booking')
    # The fresh Timer1 must be selected by B's return deadline.
    # Even allowing the complete B and O before the third opening
    # cannot delay the required OFF selection until its first flag.
    due = first_flag+min(q['firstOpen'][0] for q in owners.values())+tail.off()[0]
    latest = b+service['compb']+172+total
    if latest>=due:
        raise ValueError('Late pair might reach OFF')
    return due-latest


def carry(row,timing,b,o):
    """N75. The previous pulse has returned. No new credit before X1952."""
    a = row['nextA']
    if (row['mask']!=519 or a is None or a<=row['at'] or row['pending']
            or a-row['compa'][-1][1]<rx.GAP):
        raise ValueError('Expected exactly one pending disable')
    end = a+timing['compa']+pulse.OFF
    # Only B28478 may compete with the stop. Use the full price of
    # the ADC pair separately for all cases without COMPA.
    if end+rx.p.TAIL-v.READ>=min(b[1][1],o[0][1]) or b[0][2]>339:
        raise ValueError('Disable may reach more than one light service')
    return end


def costs(wide,one,pair,inside,off,carry_in=False):
    """The refined m=3 price applies only to first reads with OFF and the pair."""
    if len(wide)!=6 or wide[2]>off or not one<=pair:
        raise ValueError('Incomplete charge table')
    by = []
    for k in range(3):
        work = [pulse.price(k,wide,0,one,pair)]
        if inside:
            work.append(pulse.price(k,inside,pulse.PULSE,one,pair))
        prior = s.TX+v.READ+k*v.RX+pulse.OFF
        work.append(prior+max(wide[k+1],wide[k+2]+(339 if carry_in else one)))
        if not carry_in:
            work.append(prior+(wide[k+3] if k else off)+pair)
        if max(work)>prev.rank(k):
            raise ValueError('Unproved deadline',k,max(work))
        by.append(max(work))
    return by


def packet(row,graph,curve,calendar,proof):
    n = row['packet']
    first = row['firstByte']
    last = prev.hot.last(first)
    motion = x.trajectory(row)
    assert graph['motion'][n-73]==motion and calendar['first'][n-66]==first
    kinds = {x.name(k,d) for k in range(motion['first'],motion['stop']) for d in (0,2)}
    paths = {q:graph['paths'][q] for q in kinds}
    b,o = grid.calendar(row['at'],last+rx.p.TAIL)
    assert (b[0][1],o[0][1])==(row['nextB'],row['nextO'])
    flags,timing,wide = timing_for_packet(row,paths,motion,curve,max(r[2] for r in b))
    _,width = rx.p.horizon(timing)
    one,pair = rx.p.bounds((b,o),width)
    assert [one,pair[0],pair[-1]]==calendar['windows'][n-66]
    assert len(o)==1 and max(t[2] for t in o)<=85 and width<4032
    extra = {}
    if n==75:
        assert not motion['booked']
        extra['disableEnd'] = carry(row,timing,b,o)
        inside,off = None,wide[3]
    else:
        if row['mask']!=517 or row['nextA'] is not None or not row['compa'][-1][-1]<row['at']:
            raise ValueError('Expected inactive COMPA')
        booked, = motion['booked']
        owners = {x.name(booked,d):paths[x.name(booked,d)] for d in (0,2)}
        inside = pulse.inside(owners)
        assert max(q['fresh'][2] for q in paths.values())<=172
        if n==73:
            assert booked==motion['first']
            extra['earlyMargin'] = early(flags[0],pair,timing,owners)
            off = tail.raster.costs(paths,curve)[3]
        else:
            assert set(paths)=={'level',*proof['owners']} and timing==proof['service']
            assert wide==proof['wide'] and proof['first']<=prev.rank(0)
            ref, = (r for r in proof['packets'] if r['packet']==n)
            assert ref['booking']==booked and ref['pair']==list(pair)
            off = proof['prices'][3]
    by = costs(wide,one,pair[-1],inside,off,n==75)
    return dict(packet=n,first=first,last=last,flags=flags,firstX=motion['first'],
                service=timing,byRun=by,**extra)


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,state,graph,calendar,proof = [s.load(key,f.read_bytes(),sha)
        for (key,sha),f in zip(PINS.items(),reports,strict=True)]
    assert pre['observed']==[1276,6027140,6226451]
    assert calendar['through']==state['through']==grid.END and calendar['windows']==grid.windows()
    records = []
    last = pre['observed'][1]
    for row in state['cuts'][2:]:
        assert last+rx.p.TAIL<row['at']<row['firstByte']
        result = packet(row,graph,state['curve'],calendar,proof)
        records.append(result)
        last = result['last']
    assert len(records)==4 and last+rx.p.TAIL<grid.END
    seen,checks = prev.replay(traces,73,records)
    assert seen==[1364,last,6879041] and last<grid.END<seen[-1]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=seen,checks=checks,nextB=grid.END+1)


if __name__=='__main__':
    print('WAIT_RXLEVELSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
