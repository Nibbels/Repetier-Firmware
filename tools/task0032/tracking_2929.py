"""Sample physical tracking at each change of the commanded E or Z target
or physical rising edge. No FIFO attribution across changes of direction.
The error is a signed difference of positions, not the AVR debt register.
"""
import json
from pathlib import Path
import sys


def spans(events):
    # No ties may be silently sorted to hide a peak or a zero crossing.
    assert len({x[0] for x in events})==len(events)
    target=actual=peak=longest=volume=prev=0
    opened=None
    for stamp,kind,value in sorted(events):
        volume+=abs(target-actual)*(stamp-prev)
        prev=stamp
        if kind=='actual':
            assert value in (-1,1) and value*(target-actual)>0
            actual+=value
        elif kind=='add':
            target+=value
        else:
            assert kind=='set'
            target=value
        if target!=actual:
            if opened is None:
                opened=stamp
            peak=max(peak,abs(target-actual))
        elif opened is not None:
            longest=max(longest,stamp-opened)
            opened=None
    assert target==actual and opened is None
    return peak,longest,volume


def measure(row):
    e,s=row['extrusion'],row['slope']
    ep,et,ev=spans([(r['cycle'],'add',r['delta']) for r in e['publications']]+
                   [(r['cycle'],'actual',r['sign']) for r in e['pulses']])
    zp,zt,zv=spans([(r['cycle'],'set',r['target']-s['initialTarget']) for r in s['targets']]+
                   [(r['rise'],'actual',r['sign']) for r in s['pulses']])
    assert e['finalLead']==e['finalPending']==0
    assert sum(r['sign'] for r in e['pulses'])==e['nominalSteps']+s.get('extra',0)
    return dict(ePeak=ep,eOff=et,eStepCycles=ev,zPeak=zp,zOff=zt,zStepCycles=zv)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    assert spans([(10,'add',2),(12,'actual',1),(13,'add',-2),(17,'actual',-1)])==(2,7,9)
    for path in sys.argv[1:]:
        for row in json.loads(Path(path).read_bytes()):
            print(Path(path).name,json.dumps(measure(row),sort_keys=True))
