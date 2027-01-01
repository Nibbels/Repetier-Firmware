"""One comparison for A, B and D. Two distinct refill directories, Arduino then Native."""
import json
from pathlib import Path
import sys

from . import early_b_host, planner, planner_pair, planner_restart, transition


def check(arduino, native):
    assert not arduino.samefile(native) and planner_pair.PINS==transition.PINS
    data={}
    result=dict(program='c48c392c0f0d8cd2fa074e57079126c48d5ed70c', releaseProof=False,
                time='16 MHz, reset = 0', runs=[])
    for s, digest in transition.PINS.items():
        a, b = [root/str(s) for root in (arduino,native)]
        assert not a.samefile(b) and a.read_bytes()==b.read_bytes()
        d = data[s] = planner_pair.load(a,s)
        transport = transition.verify(d)
        plan = planner.check(d)
        restart = planner_restart.refill(d)
        assert s==transport['start']==plan['start']==restart['start']
        stats = transport['stats']
        assert stats['frames']==218 and stats['bytes']==3980
        assert stats['extrusion']['net']==842 and stats['extrusion']['endDifference']==0
        assert plan['contour']['pairs']==(176 if s==transition.EARLY else 173)
        for join, step in zip(plan['joins'],restart['steps'][:2],strict=True):
            for key,other in [('result','result'),('gap','gap'),('admitted','entered'),
                              ('first','first'),('visible','publication'),('rate','plan')]:
                assert join[key]==step[other]
            n = join['n']
            row, = (r for r in transport['commands'] if r[0]==n)
            assert row[1:4]==[join[k] for k in ('wireStart','wireEnd','admitted')]
            assert row[6:8]==[join[k] for k in ('ackEnd','dispatch')]
        ack=transport['ack']
        result['runs'].append(dict(start=s,sha256=digest, joins=plan['joins'],
            at57=transport['snapshots']['n57'],lf58=s+ack['lf58'],lf59=s+ack['lf59'],
            start64=s+ack['actualStart64'],rxAge=stats['wholeMaxRx'],overflowAge=stats['overflow'],
            rxPeak=stats['rxPeak'],txPeak=stats['txPeak'],drains=stats['drains'],
            pairs=plan['contour']['pairs'],missed=plan['contour']['missed'],idle=restart['idle']))
    result['credits']=early_b_host.check(arduino/str(transition.LATE))['credits']
    pair=data[transition.EARLY], data[transition.LATE]
    result['prefix']=transition.prefix(*pair)
    result['motion']=planner_pair.compare(*pair)
    return result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    print(json.dumps(check(*(Path(p) for p in sys.argv[1:])),sort_keys=True))
