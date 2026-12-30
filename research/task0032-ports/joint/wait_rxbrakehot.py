"""X44 #2995. RX with the full temperature path at N50 through N55."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakegap as gap, wait_rxbrakegrid as grid

s,v,p = gap.s,gap.v,gap.p
PINS = {
    'BRAKESPAN':gap.PINS['BRAKESPAN'],
    'BRAKEGAP':'2b5ff9657ac1998486425a16c97d3a996c23da24621adf85fbd5eb0935d050e4',
    'BRAKETIMER':gap.PINS['BRAKETIMER'],
    'BRAKEGRID':'11cd26e7a47ef3d91a89db37976ced75526b6bf83efad653e10219545a8dee2b',
    'BRAKEFG':gap.t.PINS['BRAKEFG'],
    'BRAKEX':gap.PINS['BRAKEX'],
    'BRAKELATE':gap.PINS['BRAKELATE'],
    'BRAKETX':'cfcc3155c5b23e751451e925577275ca1bc6dd98ed68946f4fd0cb2ece644666',
}
FIRST = (3622829,3820795,3952947,4053703,4147371,4222719)


def last(first):
    return first+21*v.FRAME


def selection():
    # A chained read of index k requires k later byte ends in this packet.
    delays = [min(s.poll.LIMIT+k*v.FRAME,p.TAIL)-v.READ-k*v.FRAME for k in range(3)]
    assert delays==[1246,1246,606]
    return max(delays)


def packets(traces,start,times):
    offset = 68+22*(start-15)
    records = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times_rx = [t-v.C for t,b in data['received'][offset-1:offset+22*len(times)+1]]
        expected = [t+i*v.FRAME for t in times for i in range(22)]
        assert times_rx[1:-1]==expected
        for j,t in enumerate(times):
            assert times_rx[22*j]+p.TAIL<t
        assert last(times[-1])+p.TAIL<times_rx[-1]
        records.append([offset-68+len(expected),expected[-1],times_rx[-1]])
    assert len(records)==4 and len(set(tuple(r) for r in records))==1
    return records[0]


def packet(first,off,through,service,prices):
    carry,span = p.horizon(service)
    if not off<first or last(first)+p.TAIL>through:
        raise ValueError('Possible COMPA or segment transition')
    flags = grid.calendar(first-carry,last(first)+selection())
    one,pair = p.bounds(flags,span)
    return dict(first=first,last=last(first),one=one,pair=pair,
                byRun=p.reads(prices,max(one,pair[-1]),one))


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    prefix,done,clock,calendar,fg,early,late,tx = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert prefix['observed']==[770,3278213,FIRST[0]] and done['nextEnd']==FIRST[0]
    limits = done['limits']
    assert (tx['start'],tx['before'])==(limits['begin'],limits['until'])
    assert tx['frame']==v.FRAME and tx['bound']['tx']<=limits['tx']
    saved = limits['tx']*s.TX-tx['bound']['clocks']
    assert saved>0
    off = limits['off']-saved
    assert off<done['limits']['until']==fg['begin']==calendar['ticks'][0][1]
    assert calendar['start']<fg['begin'] and fg['through']<calendar['through']
    assert fg['begin']+p.TAIL<FIRST[0] and fg['eInhibit']==0
    assert clock['earliest']['1052']>prefix['observed'][1]+p.TAIL
    curve = tuple(t for t,_ in fg['thermal'])
    prices = p.base.costs([q for g in (early,late) for q in g['paths'].values()],curve)
    assert prices==[777,779,781,956,1013]
    through = min(fg['through'],clock['through'])
    rows = [packet(t,off,through,clock['service'],prices) for t in FIRST]
    assert {tuple(row['byRun']) for row in rows}=={(1248,1505,1644)}
    assert {row['one'] for row in rows}=={339} and {row['pair'][-1] for row in rows}=={350}
    assert calendar['adc'][0]==[27776,3637978,7573,573]
    assert last(FIRST[0])+selection()<3637978-64
    observed = packets(traces,50,FIRST)
    assert observed==[902,4236159,4289587]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                observed=observed,off=off,first=FIRST,prices=prices,one=339,pair=350,byRun=rows[0]['byRun'],
                overflows=[row['pair'][2] for row in rows],selection=selection())


if __name__=='__main__':
    print('WAIT_RXBRAKEHOT',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
