"""Reproduce the V1 observations near N57 and M400 from the two refill histories."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import binary_floor, transport, windows_ack

LATE = 146001721
PINS = {LATE:'8c106bb72f0a25e410a53f772e35e8af23906d6c007177d299cbc309b20422e4'}
FLOORS = {58:(4480,5474,5536,10016),59:(16640,17791,17853,22333)}


def verify(d):
    summary, events = transport.ledger(d)
    zero = summary['start']
    binary_floor.compare(d,FLOORS)
    ack = windows_ack.trace(d)
    state = summary['snapshots']
    assert state['start']['motion'] and not any(state['start'][k] for k in
            ('fifo','hardwareRx','unread','txRing','txHardware'))
    last = max(r[-1] for r in d['rows']['26'] if r[1]<zero)
    assert last == 140846273
    assert summary['replies'][1] == ['wait',140842949,140843458,140845632,140846852]
    # The next ACK grants one additional complete packet. A wait grants none.
    rx, tx, commands = (events[k] for k in ('rx','tx','commands'))
    initial = [r for r in rx if 58<=r[0]<=63]
    assert len(initial) == 102 and all(r[4]==zero+640*i for i,r in enumerate(initial,1))
    assert ack['end63']==65280 and ack['actualStart64']==max(65280,ack['lf59']+640)
    assert commands[64-15][1]-zero == ack['actualStart64']
    at = state['n57']['at']
    before = [r for r in rx if r[4]<=at]
    after = [r for r in rx if r[4]>at]
    queued = [r for r in tx if r[1]<=at<r[5]]
    in_flight = [r for r in tx if r[4]<=at<r[6]]
    assert len(queued)==state['n57']['txRing'] and len(in_flight)==state['n57']['txHardware']
    near = [r for r in d['temperatures'] if zero-32000 <= r[0] <= commands[63-15][7]]
    last_old = max(t for t,sign,high,_ in d['extruder'] if high and t<=at)
    next_e = min(t for t,sign,high,_ in d['extruder'] if high and t>at)
    latest = max(rx,key=lambda r:r[8]-r[7])
    assert latest[:2] == [230,1]
    m400 = commands[229-15]
    assert latest[7] < latest[8] and m400[7] < m400[8] < latest[8] < commands[230-15][7]
    summary.update(lastTxReti=last,previousRx=before[-1],nextRx=after[0],
                   txHardwareAt57=[r[0] for r in in_flight],txRingAt57=[r[0] for r in queued],
                   peakAgeThrough63=max((r[6]-r[4],r[:2]) for r in initial),
                   nearestE=[last_old,next_e],grantsNear=near,oldestByte=latest,
                   m400=m400,ack=ack)
    if zero==LATE:
        assert at == 146026834 and summary['stats']['n57'][2:] == [5134,194,717,163,0,0,717,717,0,0,0]
        assert before[-1][:2]==[60,13] and after[0][:2]==[60,14] and not near
        assert state['n57']['unread']==32 and state['n57']['fifo']==1
        assert len(queued)==16 and [r[0] for r in in_flight]==[32,66]
        assert (last_old,next_e)==(146026421,146183092)
        assert [146026112,146026306,146026537] in d['rows']['21']
        assert [146024519,146024519,146027069] in d['rows']['17']
        assert [146026041,146026539,146026621] in d['rows']['25']
        assert [146026623,146026623,146026697] in d['rows']['26']
        assert initial[37][0:2]==[60,12] and initial[37][6]==146026572
        assert not any(at<=t<146159101 for t,*_ in d['book'])
        assert min(t for t,*_ in d['book'] if t>at)==146159101
        assert commands[58-15][7] < initial[25][4] < initial[25][7] < at < initial[25][8]
        assert commands[59-15][3] > at and state['accept59']['unread']==76
        assert ack['middle']==[s.decode() for s in (windows_ack.TEMP[:-2], windows_ack.BUSY[:-2])]
        assert summary['stats']['layer4']==[71,18] and summary['stats']['drains']==1
    return summary


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit(__doc__)
    for name in sys.argv[1:]:
        data = Path(name).read_bytes()
        result = verify(json.loads(data))
        assert sha256(data).hexdigest()==PINS[result['start']]
        print(json.dumps(result,sort_keys=True))
