"""Credit Timer1 on actual, pulse-free Solo V1 prefixes.

CPython 3.11+. Pass one or more pairs of trace path, expected SHA256.
The model detects every OCR1A-low write at a valid CTC phase.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

PERIOD=3001


def credit(rows):
    # Do not charge the first call. Its previous TOP/skip are unknown.
    assert len(rows)>=40
    for i,(due,start,end) in enumerate(rows):
        assert due<=start<end<due+PERIOD
        if i:
            assert due==rows[i-1][0]+PERIOD
    return rows[23][-1],rows[39][-1]


def inspect(data):
    name=data['focus']
    drained,=[t for t,q,*_ in data['retired'][:-1] if q==0]
    if name in ('pause','aligned'):
        n,start,stop=data['packets'][43]
        assert n==58 and stop-start==7*640
        first=data['hold']+640
    else:
        assert name in ('gap','ack')
        early,late=data['waits']
        first=early+640
        start=late+640
    last=start+640
    assert min(t for t,*_ in data['reads'] if t>=first)==last
    assert first<drained<start
    assert not any(drained<=t<=start for t,*_ in data['pulses'])
    assert not any(drained<=t<=start for t,*_ in data['book'])
    calls=[r for r in data['rows']['17'] if drained<r[0] and r[-1]<start]
    short,full=credit(calls)
    assert first<short<full<last
    return dict(name=name,drained=drained,wire=start,periods=len(calls)-1,
                latestRETI=max(b-d for d,_,b in calls),
                after23=short-drained,after39=full-drained,
                idlePositions=last-drained,covered23=last-short,covered39=last-full)


def controls():
    calls=[(i*PERIOD,i*PERIOD+1,i*PERIOD+623) for i in range(40)]
    assert credit(calls)==(69646,117662)
    assert -65535+22*PERIOD<=2507 < -65535+23*PERIOD
    assert -65535+38*PERIOD<51017 <= -65535+39*PERIOD
    for defect in (calls[1:],calls[:3]+calls[4:]+[calls[-1]],
                   [(0,1,PERIOD)]+calls[1:],[(0,1,1)]+calls[1:]):
        try:
            credit(defect)
        except AssertionError:
            continue
        raise AssertionError('accepted missing, short or overrun compare')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)%2!=1:
        raise SystemExit(__doc__)
    controls()
    for path,pin in zip(sys.argv[1::2],sys.argv[2::2],strict=True):
        raw=Path(path).read_bytes()
        assert sha256(raw).hexdigest()==pin
        print(json.dumps(inspect(json.loads(raw))),flush=True)
