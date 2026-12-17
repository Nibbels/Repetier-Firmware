"""Isolate PWM phase in the heated warm replay. No production boot claim.

The modeled compare flag follows the equality plateau by one timer edge.
Only the initial OCR0B value changes. Compare A, Timer0, Timer3, Timer5,
ADC, the CPU, wire and acceptance criteria remain on their original clocks.
"""
from pathlib import Path
import os
import runpy
import sys
from unittest.mock import patch

import late_frontier as lf
import g1_stream_linked as stream


# Compare both PWM seeds at the same line n+1 completion. Each adaptive
# search already ran its own maximum wait. Replay the opposite corner.
# Times and credit grants are ordered (64, 95), followed by prefix SHA.
CROSS = {
    ('RF2000',48): ((6143605,4589416), (3657728,3654720),
        '9be8eca493f4ddbceb5114508c1d62e85130691633ce81b036ba39f1a667fa8e'),
    ('RF2000v2',16): ((6422386,4851514), (1989824,1992576),
        'fe135f00390bcccace58ebdfc65460dcc6a2dc2ccd286a24d2ac0c41b44ce41c'),
    ('RF2000v2',32): ((2883449,8390609), (2858369,2859904),
        'd83afa4b5366cd75604811c92918b0bbb9b27c734340d3cd7748729f3a031797'),
    ('RF1000',32): ((6143673,4830842), (2843265,2838657),
        'cbc6a907597eae6ebd22e27bb7da1d8490788b204288418f11c0f46fd6b0ceaa'),
    ('RF2000v2',64): ((5373888,7243692), (4331712,4329921),
        '1c6da1b0970e7e10c4acbd54f198ab15b72b636ef89bf6a49e8b518fa977e742'),
    ('RF2000v2',96): ((9568251,6817764), (6032769,6029441),
        'fad9acde2677ada3fe62807228ca281223bac8027369b4b74b4bc123d4902e2b'),
}


# At each of the two fixed times expect the same peak outstanding E and
# signed net E for both seeds, then the two independent FIFO2 minima.
PAIRS = {
    ('RF2000',48): ((3,118,198,765), (7,118,559,348)),
    ('RF2000v2',16): ((6,123,8,622), (6,123,777,175)),
    ('RF2000v2',32): ((5,120,93,726), (6,120,608,374)),
    ('RF1000',32): ((5,119,262,511), (6,119,422,381)),
    ('RF2000v2',64): ((5,118,296,577), (5,118,710,214)),
    ('RF2000v2',96): ((6,117,294,457), (5,117,403,303)),
}


def separation(row):
    # Compare complete request lifetimes [due, return) including time
    # already pending on entry. Only the nearest preceding unlike event
    # can constrain each direction since same-vector lifetimes are disjoint.
    per=row['actualPeripherals']
    prior={}
    minima={}
    events=per['actualOverflowServices']+per['actualPwmServices']
    for ev in sorted(events,key=lambda e:e['due']):
        v=ev['vector']
        assert v in (22,23) and prior.get(v,0)<=ev['due']<ev['end']
        other=23 if v==22 else 22
        if other in prior:
            gap=ev['due']-prior[other]
            minima[other]=min(minima.get(other,gap),gap)
        prior[v]=ev['end']
    return minima[22],minima[23]


def exercise(source, archive, board, n, seed):
    assert seed in (64, 95)
    class Phase(stream.WarmPeripherals):
        def __init__(self, c, **kwargs):
            super().__init__(c, **kwargs)
            timer=self.t0
            assert timer.now==timer.ticks==timer.phase==timer.counter==timer.flags==0
            assert timer.ocr==self.initial['timer0Ocr']==[0,64] and c.mem[0x48]==64
            assert timer.next_flag(1)==16384 and timer.next_flag(4)==4160
            timer.ocr[1]=self.initial['timer0Ocr'][1]=c.mem[0x48]=seed
            assert timer.next_flag(4)==(seed+1)*64 and timer.next_flag(1)==16384

    # For seed r, compare events recur at tick r+1 modulo 64.
    # Check all possible residues including the zero target.
    distance=lambda r:min((r+1)%64,(-r-1)%64)*64
    assert (distance(64),distance(95))==(64,2048)
    assert max(map(distance,range(256)))==distance(95)
    assert [r for r in range(256) if distance(r)==2048]==[31,95,159,223]
    lf.self_test()
    print('WARM OCR0B',seed,'releaseProof=False',flush=True)
    original=lf.analyze
    def observed(row,board,case):
        stats=original(row,board,case,pwm_target=seed)
        if isinstance(n,str) and n.startswith('pair-'):
            gap=separation(row)
            print('GAPS',board,n,seed,*gap,flush=True)
            if seed==64:
                assert gap[1]<0
            else:
                assert min(gap)>0
        return stats
    with patch.object(stream,'WarmPeripherals',Phase), patch.multiple(
            lf, SHA=os.environ['TARGET_SHA'], DIGEST=os.environ['ZIP_SHA'],
            EXPECTED={}, analyze=observed):
        if n == 'tight':
            assert board == 'RF2000v2' and seed == 95
            test = runpy.run_path(str(Path(__file__).with_name('task0032-tight-unit.py')))
            return test['check'](Path(source),Path(archive),board,centered=True)
        if isinstance(n,str) and n.startswith(('cross-','pair-')):
            from warmup_observer import WarmQueue
            assert hasattr(WarmQueue,'warm_wait'), 'use task0032-planner first on PYTHONPATH'
            mode,suffix=n.split('-')
            count=int(suffix)
            arrivals,credits,digest=CROSS[board,count]
            index=(64,95).index(seed)
            for at in (arrivals if mode=='pair' else (arrivals[1-index],)):
                rows=lf.run(Path(source),Path(archive),board,count,fixed=at)
                assert rows and all(r['prefixHash']==digest and r['complete']==at for r in rows)
                assert all(r['queuedAt']==credits[index] and r['fifoSlack']>0 for r in rows)
                peak,net,*fifo=PAIRS[board,count][arrivals.index(at)]
                assert all((r['peak'],r['net'],r['fifoSlack'])==(peak,net,fifo[index]) for r in rows)
            return
        lf.run(Path(source),Path(archive),board,int(n))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,archive,board,n,seed=sys.argv[1:]
    exercise(source,archive,board,n,int(seed))
