"""X44 #2995. Joint read deadlines after B28934 including B29024/O7885."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxhighspan as h, wait_rxrepeatx as x
from joint import wait_rxhighgrid as grid, wait_rxhighfg as fg

s,v,rx,prev,tail = h.s,h.v,h.rx,h.prev,h.tail
PINS = {
    'HIGHSPAN':fg.PINS['HIGHSPAN'],
    'HIGHCUT':h.PINS['HIGHCUT'],
    'REPEATX':'4f4fb518621964acd24fd0af6cf1a61513d577abd5de4375ec726941ae0bc85a',
    'HIGHFG':'055af3dbc2866bb479776d949b9bfca7b42b2a4e1daba175c6a1ad1c831fc735',
    'HIGHGRID':'97abc16fb4f7a7891aa4c7fda76673688b1ee23abdc7eadc776d7808e7782b23',
    'ENQUEUE':'4c54ad126095265d3d12795ab613251eb3c225fc4dd051e56fce797195049cac',
}
PAIRS = {92:(28976,7873),94:(29024,7885),95:(29048,7891),96:(29072,7897)}


def floor(first,paths,clock,calendar,minimum):
    """Earliest OFF after the N94 join. Count only complete services
    between the X2743 flag and the earliest possible pulse of X2744."""
    _,bmin,rmin = minimum
    b,o = calendar
    if (clock['booking']!=2744 or clock['flags'][0]!=first+301 or b[0]!=(29023,first+1857,339)
            or b[1]!=(29024,first+5953,495) or o!=[(7885,first+5889,80)]
            or x.trajectory(94)['joins']!=[2743] or (bmin,rmin)!=(232,82)):
        raise ValueError('Different N94 history')
    start = clock['flags'][0]
    own = paths['join']['minFull']+min(paths[k]['read'][0] for k in h.OWNERS)
    ends = [first+i*v.FRAME for i in range(1,5)]
    if not (start<ends[0] and start<b[0][1]
            and max(ends[-1]+prev.rank(0)+v.RX-v.READ,b[0][1]+clock['service']['compb'])<start+own):
        raise ValueError('Cannot credit full earlier RX or COMPB work')
    # Until a first failure, each byte is read within 1279 clocks
    # of its own end, including reads two and three of any run.
    assert max(prev.rank(k)-k*v.FRAME for k in range(3))==1279
    pulse = start+own+len(ends)*rmin+bmin
    delay = tail.off()[0]
    off = pulse+delay
    if off<=first+9*v.FRAME+prev.hot.selection():
        raise ValueError('Disable might precede the ADC pair')
    return dict(own=own,pulse=pulse,off=off,delay=delay)


def triple(n,paths,calendar,front,clock,begin,*,pair=None):
    """Ordinary 350-clock pairs after a single E booking."""
    i,j = PAIRS[n] if pair is None else pair
    b,o = calendar
    (_,g,_), = o
    f = g+64
    if (o!=[(j,g,80)] or (i,f,270) not in b or (i-1,f-4096,339) not in b
            or 'join' in paths):
        raise ValueError('Missing pair, predecessor or straight motion')
    proof = tail.bound(paths,h.OWNERS,front,339,(270,80),max(c for _,_,c in b),85)
    if (proof['wide']!=clock['wide'] or proof['service']!=clock['service']
            or f-proof['geometry']['bLatest']-proof['geometry']['last']<=begin):
        raise ValueError('Different service or predecessor before cut')
    return proof,((i,270),(j,80))


def packet(row,graph,front,cal,minimum):
    n = row['packet']
    first = row['firstByte']
    last = prev.hot.last(first)
    stop = last+rx.p.TAIL
    assert fg.window(row['at'],stop)==0 and first==cal['first'][n-91]
    assert front['packets'][n-91]==[n,row['step'],stop]
    calendar = grid.calendar(row['at'],stop)
    paths,clock = h.motion(row,graph,front['narrow'],calendar,x)
    one,pair = rx.p.bounds(calendar,rx.p.horizon(clock['service'])[1])
    assert [one,pair[0],pair[-1]]==cal['windows'][n-91]
    proof = allowed = lower = None
    if n==94:
        lower = floor(first,paths,clock,calendar,minimum)
        clock.update(pulse=lower['pulse'],off=lower['off'])
        allowed = ((29024,495),(7885,80))
    elif n in PAIRS:
        proof,allowed = triple(n,paths,calendar,front['narrow'],clock,row['at'])
    result = h.step.reads(first,calendar,clock,proof,allowed,carry=n==94)
    if n==94:
        assert result['critical']==[10,11]
    return dict(packet=n,first=first,last=last,stopX=x.WINDOWS[n][1],
                pair=pair,earliest=clock['flags'][-1],service=clock['service'],
                booking=clock['booking'],lower=lower,**result)


def run(traces,*inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,state,graph,front,cal,work = [s.load(key,f.read_bytes(),sha)
        for (key,sha),f in zip(PINS.items(),inputs,strict=True)]
    assert front['prior']['HIGHCUT']==PINS['HIGHCUT'] and graph['table']==state['table']
    assert front['begin']==pre['nextB']==8381146 and front['through']==cal['through']==grid.END
    assert front['arbitraryExtra']==6 and front['intervals'][0]==list(fg.INTERVALS[0])
    assert cal['first']==list(grid.TIMES) and cal['minimumB']<=work['minimum'][1]
    assert (s.TX,v.FRAME,v.RX,v.READ)==(84,640,82,33)
    assert [prev.rank(k) for k in range(3)]==[1279,1919,1919]
    prior = pre['observed']
    assert prior==[1672,8327530,8438956]
    rows = state['extra']
    assert len(rows)==7 and graph['motion']==[x.bind(row) for row in rows]
    records = []
    for n,row in enumerate(rows,91):
        record = packet(row,graph,front,cal,work['minimum'])
        count,end = h.review.check(n,prior,row,record)
        prior = [count,end,cal['first'][n+1-91]]
        records.append(record)
    assert [q['booking'] for q in records if q['booking']] == list(x.BASE)
    observed,checks = prev.replay(traces,91,records)
    assert prior==observed==[1826,9048830,9136425]
    assert observed[1]+rx.p.TAIL<observed[-1]<front['posts'][1][1]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks,nextFeature=front['posts'][1][1])


if __name__=='__main__':
    print('WAIT_RXREPEATSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
